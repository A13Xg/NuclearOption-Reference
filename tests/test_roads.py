"""tools/roads.py (the road network as a graph) and what the compiler, route.py and the groups do with it."""
import copy
import math

import pytest

import places
import roads
import route
from nomlib.compile import SpecError, compile_spec

SOUTH_BOSCALI, MARIS, AGRAPOL = (-9895, -6310), (13042, 19565), (-1178, -26941)


def spec(units, events=None, **kw):
    return {"name": "roads", "map": "Terrain1", "player": {"faction": "Boscali", "aircraft": {"type": "CAS1", "at": {"x": -20000, "z": 0}, "alt": 3000, "loadout": "strike"}},
            "airbases": [{"name": "Maris Airport", "owner": "Boscali"}], "units": units,
            "events": events or [{"id": "Out of time", "when": {"seconds": 600}, "do": [{"end": {"result": "Defeat"}}]}], **kw}


def convoy(a, b, **kw):
    return {"kind": "convoy", "id": "Col", "type": "MBT1", "faction": "Primeva", "count": 3, "route": [{"x": a[0], "z": a[1]}, {"x": b[0], "z": b[1]}], **kw}


def build(units, events=None, **kw):
    return compile_spec(copy.deepcopy(spec(units, events, **kw)))


@pytest.mark.parametrize("map_name,km", [("Terrain1", 698.6), ("Terrain_inland1", 2229.2)])
def test_the_roads_join_into_the_networks_the_place_index_lists(map_name, km):
    net = roads._network(map_name)
    size = {}
    for line, (a, _) in zip(net["lines"], net["ends"]):
        size[net["part"][a]] = size.get(net["part"][a], 0.0) + line[-1][3] / 1000
    assert max(size.values()) == pytest.approx(km, rel=0.01)


def test_the_way_from_boscali_island_to_the_mainland_uses_the_bridge():
    p = roads.path("Terrain1", SOUTH_BOSCALI, MARIS)
    assert p["bridge_m"] > 3000 and p["length_m"] > 2 * math.dist(SOUTH_BOSCALI, MARIS)
    assert roads.path("Terrain1", MARIS, SOUTH_BOSCALI)["length_m"] == pytest.approx(p["length_m"])


def test_no_way_where_no_road_joins_the_ends():
    assert roads.path("Terrain1", (-33994, -12111), MARIS) is None   # Vigil Cay has its own roads and no bridge


def test_a_column_stands_on_the_road_behind_its_first_vehicle():
    pts = [p[:2] for p in places.road_points("Terrain1")]
    a, b = pts[100], pts[4000]
    line = roads.trail("Terrain1", a, b, 40.0, 5)
    assert line[0][:2] == a and all(math.dist(p[:2], q[:2]) <= 40.5 for p, q in zip(line, line[1:]))
    net = roads._network("Terrain1")
    assert all(min(v[0] for v in roads._nearest(net, x, z, 50).values()) < 1 for x, z, _ in line)


def test_route_goes_by_road_unless_told_not_to(capsys):
    assert route.main([str(v) for v in (*SOUTH_BOSCALI, *AGRAPOL)]) == 0
    assert "by road" in capsys.readouterr().out
    assert route.main([str(v) for v in (*SOUTH_BOSCALI, *AGRAPOL)] + ["--off-road"]) == 1   # the island: no way over land


def test_a_leg_by_road_is_measured_along_the_road_and_names_the_bridge_unknown():
    r = build([convoy(SOUTH_BOSCALI, MARIS, pace="drive")])
    leg = r["report"]["routes"]["Col_1"][0]
    assert leg["road"] and leg["length_m"] > 70000 and leg["bridge_m"] > 3000
    assert any(x["id"] == "unk.vehicle-bridges" for x in r["report"]["relies_on"])


def test_a_leg_over_water_that_no_road_spans_is_one_warning_for_the_convoy():
    r = build([convoy((-33460, -11614), AGRAPOL)])
    assert sum("km of water" in w for w in r["report"]["warnings"]) == 1


def test_a_convoy_of_several_types_links_each_to_its_plan_entry():
    plan = [{"id": "Tanks", "side": "Primeva", "type": "MBT1", "count": 2, "where": "south", "why": "tanks"},
            {"id": "Escort", "side": "Primeva", "type": "Linebreaker_SAM", "count": 1, "where": "with the tanks", "why": "AA"}]
    col = convoy((13000, 18200), (13300, -6800), pace="drive")
    del col["type"], col["count"]
    col.update(types=["MBT1", "MBT1", "Linebreaker_SAM"], **{"for": {"MBT1": "Tanks", "Linebreaker_SAM": "Escort"}})
    r = build([col], intent={"request": "tanks with AA", "plan": plan})
    assert [v["type"] for v in r["mission"]["vehicles"]] == ["MBT1", "MBT1", "Linebreaker_SAM"]
    assert {k: len(v) for k, v in r["report"]["plan_links"].items()} == {"Tanks": 2, "Escort": 1}
    col["for"] = {"MBT1": "Tanks"}
    with pytest.raises(SpecError, match="for each type"):
        build([col], intent={"request": "tanks with AA", "plan": plan})


@pytest.mark.parametrize("change", [{"types": ["MBT1"]}, {"type": None}])
def test_a_convoy_takes_type_or_types(change):
    col = {**convoy((13000, 18200), (13300, -6800)), **change}
    if col["type"] is None:
        del col["type"]
    with pytest.raises(SpecError, match="either type"):
        build([col])


def test_a_cluster_of_vehicles_is_parked():
    r = build([{"kind": "cluster", "id": "Park", "types": ["Truck2-M", "Truck2-FT"], "count": 4, "radius": 60, "faction": "Primeva", "at": {"place": "The Farm", "auto": "land"}}])
    assert [v["type"] for v in r["mission"]["vehicles"]] == ["Truck2-M", "Truck2-FT"] * 2 and all(v["holdPosition"] for v in r["mission"]["vehicles"])


def test_a_win_near_a_moving_convoy_is_reported():
    win = [{"id": "Arrived", "when": {"near_units": {"units": ["Col"], "range": 1500}}, "do": [{"end": {"result": "Victory"}}]}]
    assert any(getattr(w, "rule", None) == "near-units-arrival" for w in build([convoy((13000, 18200), (13300, -6800))], win)["report"]["warnings"])
    win[0]["when"] = {"seconds": 900}
    assert not any(getattr(w, "rule", None) == "near-units-arrival" for w in build([convoy((13000, 18200), (13300, -6800))], win)["report"]["warnings"])
