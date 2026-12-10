"""tools/compose.py builds layered sites, routed columns, AI-front settings and phase chains; nomlib/depth.py rates how deep a mission is."""
import copy
import math

import pytest

import compose
from helpers import spec_with
from nomlib import analysis
from nomlib.compile import compile_spec
from nomlib.depth import layer
from verification import verify

TARGET = {"x": -30000, "z": 20000}   # rolling ground: at (-30000, 25000) the real ground (world/terrain) has no 10 m-relief core site within 1.5 km


def unit(list_name, key):
    return {"id": key, "list": list_name, "type": key, "faction": "Primeva", "x": 0, "y": 0, "z": 0, "route": [], "player": False, "roams": False,
            "info": analysis.unit_info(list_name, key)}


def test_each_layer_has_the_range_its_role_promises():
    assert layer(unit("vehicles", compose.LONG)) == "long"
    assert layer(unit("vehicles", compose.MEDIUM)) == "medium"
    assert layer(unit("vehicles", compose.GUN)) == "gun"
    assert layer(unit("vehicles", compose.SHORT)) == "short"


def test_site_has_three_layers_and_leaves_the_open_flank_clear():
    s = compose.site("S", "Primeva", TARGET, 180, open_flank=130, pairs=3)
    assert set(s["layers"]) == {"picket", "belt", "core"} and all(s["layers"].values())
    ids = [u["id"] for u in s["units"]]
    assert len(ids) == len(set(ids))
    belts = [u for u in s["units"] if u["id"].startswith("S belt") and not u["id"].endswith("radar")]
    assert len(belts) == 2          # three belt bearings (130, 180, 230); the one at 130 is in the open flank
    for u in belts:
        b = u["at"]["near"]
        brg = (math.degrees(math.atan2(b["x"] - TARGET["x"], b["z"] - TARGET["z"])) + 360) % 360
        assert compose._angle(brg, 130) >= 30


def test_site_compiles_and_every_unit_is_placed():
    s = compose.site("S", "Primeva", TARGET, 180)
    spec = spec_with(units=s["units"] + [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}])
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    assert len(mission["vehicles"]) == len(s["units"]) + 1


def test_column_plans_a_route_or_refuses():
    c = compose.column("C", "Boscali", "MBT1", 3, (13000, 18200), (13300, -6800))
    assert c["kind"] == "convoy" and len(c["route"]) >= 2
    with pytest.raises(ValueError):
        compose.column("C", "Boscali", "MBT1", 3, (13000, 18200), (13300, -6800), max_slope=0.001)


def test_front_supplies_are_known_catalog_keys_and_warheads_are_optional():
    f = compose.front(aircraft=4, warheads=0)
    assert f["AIAircraftLimit"] == 4 and f["startingWarheads"] == 0
    assert "startingWarheads" not in compose.front()
    spec = spec_with(settings={"factions": {"Primeva": f}})
    assert verify(compile_spec(copy.deepcopy(spec))["mission"])["ok"]


def test_phases_chain_and_end_in_victory():
    ev = compose.phases([("One", ["A"], "a", []), ("Two", ["B"], "b", ["Late"]), ("Three", ["C"], "c", [])], defeat_after=900)
    assert ev[1]["after"] == "One" and ev[2]["after"] == "Two" and "after" not in ev[0]
    assert {"spawn": ["Late"]} in ev[1]["do"] and {"end": {"result": "Victory"}} in ev[2]["do"]
    assert ev[-1]["when"] == {"seconds": 900}


def depth_text(units, events):
    s = spec_with(units=units, events=events)
    s["player"]["aircraft"].pop("alt")
    s["player"]["aircraft"].update(at={"x": -30000, "z": 5000}, agl=3000, heading=0, speed=220)
    rep = verify(compile_spec(copy.deepcopy(s))["mission"])
    return [f["text"] for f in rep["playability"] if f["check"] == "depth"]


def kill(ids):
    return [{"id": "Hit", "when": {"destroyed": ids}, "do": [{"end": {"result": "Victory"}}]}, {"id": "Clock", "when": {"seconds": 900}, "do": [{"end": {"result": "Defeat"}}]}]


def test_a_cluster_of_sams_is_flat_and_abrupt_and_static():
    units = [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}]
    for i in range(4):
        units.append({"kind": "vehicle", "id": f"SAM{i}", "type": "RadarSAM1", "faction": "Primeva", "at": {"unit": "HQ", "range": 300 + 100 * i, "bearing": 90 * i}, "hold": True})
    out = depth_text(units, kill(["HQ"]))
    assert out and "FLAT" in out[0] and "STATIC" in out[0]


def test_a_layered_site_is_not_flat():
    s = compose.site("S", "Primeva", TARGET, 180)
    units = s["units"] + [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}]
    out = depth_text(units, kill(["HQ"]))
    assert out and "FLAT" not in out[0] and "layers: long, " in out[0]


def test_core_without_interceptors():
    s = compose.site("S", "Primeva", (0, 0), 0, core_intercepts=False)
    types = {u["id"]: u["type"] for u in s["units"] if u["id"] in s["layers"]["core"]}
    assert set(types.values()) == {"Linebreaker_SAM"} and len(types) == 3
