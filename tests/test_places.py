"""Named places (world/places.json), place positions and the road and town auto sites."""
import copy
import math

import places
import pytest
import validate_mission as vm
from helpers import build, spec_with
from nomlib.compile import SpecError, check_entry, compile_spec

V = {"kind": "vehicle", "type": "MBT1", "faction": "Primeva"}


def positions(spec):
    out = compile_spec(copy.deepcopy(spec))
    m = out["mission"]
    return {v["UniqueName"]: (v["globalPosition"]["x"], v["globalPosition"]["z"]) for v in m["vehicles"]}


def test_every_place_has_a_source_and_game_names_are_marked():
    for mp in ("Terrain1", "Terrain_naval", "Terrain_inland1"):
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
    for mp in ("Heartland", "Ignus", "Inverno"):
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


# ---- auto: "apron" -----------------------------------------------------------------------------------------------------------
TRUCK = {"kind": "vehicle", "type": "Truck2-M", "faction": "Boscali"}


@pytest.mark.parametrize("mp", ["Terrain1", "Terrain_naval", "Terrain_inland1"])
def test_auto_apron_at_every_native_airbase_is_off_runways_and_near_the_field(mp):
    for f in places.features(mp)["airbases"]:
        s = spec_with(units=[{**TRUCK, "id": f"T{i}", "at": {"auto": "apron", "near": {"airbase": vm.airbase_display_name(mp, f["unique_name"])}}} for i in range(2)])
        s["map"] = mp
        pos = list(positions(s).values())
        cx, cz = f["center"][:2]
        for x, z in pos:
            assert not places.on_airfield_paths(f, x, z), (f["unique_name"], x, z)
            assert math.hypot(x - cx, z - cz) < places.APRON_FIELD_M, (f["unique_name"], x, z)
        assert math.hypot(pos[0][0] - pos[1][0], pos[0][1] - pos[1][1]) >= 40


@pytest.mark.parametrize("mp", ["Terrain1", "Terrain_naval", "Terrain_inland1"])
def test_auto_apron_sites_at_one_airbase_share_one_stop(mp):
    """Play put Maris's index-0 and index-1 sites 628 m apart, across the runway (fact placement.auto-apron-played): the player had to
    stop twice. Every apron site at one airfield now stays beside the first, within the 300 m rearm and refuel range of one stop."""
    for f in places.features(mp)["airbases"]:
        ab = vm.airbase_display_name(mp, f["unique_name"])
        s = spec_with(units=[{**TRUCK, "id": "M", "at": {"auto": "apron", "near": {"airbase": ab}}},
                             {**TRUCK, "id": "F", "type": "Truck2-FT", "at": {"auto": "apron", "near": {"airbase": ab}, "index": 1}},
                             {**TRUCK, "id": "G", "type": "Truck2-FT", "at": {"auto": "apron", "near": {"airbase": ab}}}])
        s["map"] = mp
        try:
            pos = positions(s)
        except SpecError:
            continue   # an airfield with fewer than three free apron sites is covered by the test above
        for other in ("F", "G"):
            assert math.hypot(pos["M"][0] - pos[other][0], pos["M"][1] - pos[other][1]) <= 150, (ab, pos)


def test_auto_apron_is_beside_maris_service_points_and_relies_on_the_unknown():
    s = spec_with(units=[{**TRUCK, "id": "T", "at": {"auto": "apron", "near": {"airbase": "Maris Airport"}}}])
    x, z = positions(s)["T"]
    sps = places.field_points(places.airfield("Terrain1", "Maris Airport"))
    assert 30 <= min(math.hypot(x - a, z - b) for a, b in sps) <= 100
    assert "unk.auto-apron" in {r["id"] for r in compile_spec(copy.deepcopy(s))["report"]["relies_on"]}


def test_auto_apron_ignores_a_service_point_far_from_its_field():
    f = places.airfield("Terrain_naval", "Island5 Airstrip")   # its one service point lies 33 km away, at Ashwood Airbase
    assert f["service_points"] and not places.field_points(f)
    s = spec_with(units=[{**TRUCK, "id": "T", "at": {"auto": "apron", "near": {"airbase": "Opal Airport"}}}])
    s["map"] = "Terrain_naval"
    x, z = positions(s)["T"]
    assert math.hypot(x - f["center"][0], z - f["center"][1]) < 1000


def test_auto_apron_needs_a_native_airbase():
    ok, detail = build(spec_with(units=[{**TRUCK, "id": "T", "at": {"auto": "apron", "near": {"x": 13000, "z": 19500}}}]))
    assert not ok and "near: {airbase: NAME}" in detail
    custom = {"name": "Forward Strip", "owner": "Boscali", "start": {"x": 5000, "z": 20000}, "end": {"x": 5000, "z": 21800}}
    s = spec_with(units=[{**TRUCK, "id": "T", "at": {"auto": "apron", "near": {"airbase": "Forward Strip"}}}])
    s["airbases"] = [custom]
    ok, detail = build(s)
    assert not ok and "native airbases only" in detail


@pytest.mark.parametrize("base", ["North Boscali Airbase", "South Boscali General Aviation", "K92 Highway Strip"])
def test_auto_land_beside_an_airbase_keeps_off_its_runways(base):
    # before the runway check, six such sites put one or two defenders on the runway at each of these
    s = spec_with(units=[{**V, "id": f"D{i}", "at": {"auto": "land", "near": {"airbase": base}, "spacing": 250}} for i in range(6)])
    for x, z in positions(s).values():
        assert not places.on_any_runway("Terrain1", x, z)


def test_inverno_inland_water_refuses_vehicles_and_reads_as_water():
    """Inverno's water above sea level (world/features.json water): a vehicle in the reservoir is refused, as over the sea (owner's decision, December 2026)."""
    import terrain
    from nomlib import builder
    x, z = -23150.0, -8110.0   # in the reservoir (surface 268 m, ground about 134 m)
    assert terrain.inland_water_at("Inverno", x, z) == pytest.approx(268.2, abs=1)
    assert terrain.is_water("Inverno", x, z) and not terrain.is_flat_land("Inverno", x, z)
    with pytest.raises(ValueError, match="water above sea level"):
        builder.place_vehicle("MBT1", "T", x, z, "Terrain_inland1")
    assert terrain.inland_water_at("Heartland", 13045, 19568) is None


def test_map_keys_match_as_the_game_matches_them():
    """The game matches a MapKey by its Path alone, case-insensitively, and accepts its own keys and the prefab names."""
    import maps
    assert maps.canonical({"Type": 1, "TypeName": "GameWorldPrefab", "Path": "Terrain_naval"}) == "Terrain_naval"
    assert maps.canonical({"Type": "GameWorldPrefab", "Path": "Inland"}) == "Terrain_inland1"
    assert maps.canonical({"Type": "GameWorldPrefab", "Path": "heartland"}) == "Terrain1"
    assert maps.canonical({"Type": "None", "Path": ""}) == "Terrain1"
