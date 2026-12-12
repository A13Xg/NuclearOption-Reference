"""Named places (world/places.json), place positions and the road and town auto sites."""
import copy
import math

import places
import pytest
from helpers import build, spec_with
from nomlib.compile import SpecError, check_entry, compile_spec

V = {"kind": "vehicle", "type": "MBT1", "faction": "Primeva"}


def positions(spec):
    out = compile_spec(copy.deepcopy(spec))
    m = out["mission"]
    return {v["UniqueName"]: (v["globalPosition"]["x"], v["globalPosition"]["z"]) for v in m["vehicles"]}


def test_every_place_has_a_source_and_game_names_are_marked():
    for mp in ("Terrain1", "Terrain_naval"):
        ps = places.all_places(mp)
        assert ps and all(p["source"] in ("game", "repository label") for p in ps)
        assert all("evidence" in p and "centre" in p for p in ps)
        names = [n.lower() for p in ps for n in [p["name"]] + p.get("aliases", [])]
        assert len(names) == len(set(names)), "a name is used twice on one map"
    game = {p["name"] for p in places.all_places("Terrain1") if p["source"] == "game"}
    assert {"Maris Airport", "Agrapol City", "Vigil Cay", "Boscali Island", "North Coast Enrichment Plant"} <= game
    assert {"Camp Westpoint", "Broken Atoll", "Central Inlet"} <= {p["name"] for p in places.all_places("Ignus") if p["source"] == "game"}


def test_find_is_case_insensitive_and_suggests():
    assert places.find("Heartland", "  agrapol  CITY ")["name"] == "Agrapol City"
    assert places.find("Terrain_naval", "the atoll")["name"] == "Broken Atoll"   # an alias
    with pytest.raises(places.PlaceNotFound) as e:
        places.find("Terrain1", "Agrapol Cty")
    assert "Agrapol City" in e.value.suggestions and "Did you mean" in str(e.value)


def test_where_names_the_place_a_point_is_in():
    rows = places.where("Terrain1", 13045, 19568)
    inside = [p["name"] for p, rel, _ in rows if rel == "in"]
    assert "Maris Airport" in inside and "main landmass" in inside
    sea = places.find("Terrain1", "inland sea")
    assert places.contains("Terrain1", sea, *sea["centre"]) or places.where("Terrain1", *sea["centre"])


def test_nearby_filters_by_kind():
    got = places.nearby("Terrain1", 1000, -15400, km=15, kind="airbase")
    assert got and all(p["kind"] == "airbase" for p, _ in got)
    assert [d for _, d in got] == sorted(d for _, d in got)


def test_place_centre_and_from_place():
    s = spec_with(units=[{**V, "id": "A", "at": {"place": "agrapol city"}},
                         {**V, "id": "B", "at": {"from": "Agrapol City", "bearing": 90, "km": 1}}])
    pos = positions(s)
    c = places.find("Terrain1", "Agrapol City")["centre"]
    assert math.hypot(pos["A"][0] - c[0], pos["A"][1] - c[1]) < 1
    assert abs(pos["B"][0] - c[0] - 1000) < 1


def test_unknown_place_is_refused_with_a_suggestion():
    with pytest.raises(SpecError) as e:
        compile_spec(spec_with(units=[{**V, "id": "A", "at": {"place": "Agrapol Cty"}}]))
    assert "Agrapol City" in "; ".join(e.value.problems)
    probs = check_entry("units", {**V, "id": "A", "at": {"place": "Nowhere Town"}})
    assert any("no place" in str(p) for p in probs)


def test_auto_land_inside_a_place():
    s = spec_with(units=[{**V, "id": "A", "at": {"place": "Vigil Cay", "auto": "land", "airbase_clear": 0}}])
    x, z = positions(s)["A"]
    assert places.contains("Terrain1", places.find("Terrain1", "Vigil Cay"), x, z)


def test_auto_road_site_is_on_a_road_off_bridges():
    s = spec_with(units=[{**V, "id": "A", "at": {"auto": "road", "near": {"x": -7377, "z": -9814}}}])
    x, z = positions(s)["A"]
    pts = places.road_points("Terrain1")
    assert any(abs(px - x) < 2 and abs(pz - z) < 2 for px, pz, _ in pts)
    bridge = places.find("Terrain1", "central bridge")
    assert places.distance_m(bridge, x, z) >= places.BRIDGE_CLEAR_M


def test_auto_town_site_is_inside_a_town():
    s = spec_with(units=[{**V, "id": "A", "at": {"place": "Agrapol City", "auto": "town"}},
                         {**V, "id": "B", "at": {"auto": "town", "near": {"place": "Maris Heliport"}}}])
    pos = positions(s)
    assert places.contains("Terrain1", places.find("Terrain1", "Agrapol City"), *pos["A"])
    assert places.in_town("Terrain1", *pos["B"]) is not None


def test_bad_auto_kind_and_place_with_near():
    ok, detail = build(spec_with(units=[{**V, "id": "A", "at": {"auto": "forest", "near": {"x": 0, "z": 0}}}]))
    assert not ok and "road" in detail
    ok, detail = build(spec_with(units=[{**V, "id": "A", "at": {"auto": "land", "place": "Agrapol City", "near": {"x": 0, "z": 0}}}]))
    assert not ok and "not both" in detail


def test_map_overview_text_stands_alone():
    import overview
    for mp in ("Heartland", "Ignus"):
        t = overview.text(mp)
        for p in places.all_places(mp):
            if p["kind"] in ("airbase", "site", "town", "bridge", "road network"):
                assert p["name"] in t, p["name"]
        art = t.split("MAP (one column", 1)[1].splitlines()[1:]
        assert 15 <= len(art) <= 45 and all(len(line) <= 84 for line in art)
        assert "~" in t and "1" in "".join(art)


def test_catalog_use_map_places_and_where(cli):
    r = cli("catalogUse", "map", "Heartland")
    assert r.returncode == 0 and "AIRBASES" in r.stdout and "[our label]" in r.stdout
    r = cli("catalogUse", "places", "Ignus", "--near", "Camp", "Westpoint", "--km", "3")
    assert r.returncode == 0 and "Camp Westpoint" in r.stdout and "[game ]" in r.stdout
    r = cli("catalogUse", "where", "Agrapol", "City", "--map", "Heartland")
    assert "in Agrapol City (town)" in r.stdout
    r = cli("catalogUse", "where", "Agrapl", "--map", "Heartland")
    assert r.returncode != 0 and "Did you mean" in (r.stdout + r.stderr)
