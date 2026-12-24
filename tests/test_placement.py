"""Placement and playability checks: buildings over water, group footprints, auto moves, what a mission relies on, empty missions."""
import copy

import terrain
from helpers import END, PLAYER, build, spec_with
from nomlib.compile import compile_spec
from verification import verify

TANK = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
SEA = {"x": 0, "z": 0}   # the middle of Heartland's inland sea


def report(spec):
    return compile_spec(copy.deepcopy(spec))["report"]


def test_building_over_water_is_refused():
    hq = {"kind": "building", "id": "HQ", "type": "gabionBunker1", "faction": "Primeva", "at": SEA}
    ok, detail = build(spec_with(units=[TANK, hq]))
    assert not ok and "over water" in detail


def test_cluster_auto_keeps_every_member_on_land():
    site = {"kind": "cluster", "id": "Site", "types": ["gabionBunker1"], "count": 8, "radius": 600, "faction": "Primeva", "at": {"auto": "land", "near": SEA}}
    mission = compile_spec(spec_with(units=[TANK, site]))["mission"]
    members = [b for b in mission["buildings"] if b["UniqueName"].startswith("Site_")]
    assert len(members) == 8
    assert all(terrain.height_at("Terrain1", b["globalPosition"]["x"], b["globalPosition"]["z"]) > 5 for b in members)


def test_long_auto_move_is_reported_and_max_move_refuses_it():
    far = dict(TANK, at={"auto": "land", "near": SEA})
    r = report(spec_with(units=[far]))
    assert r["auto_moves"][0]["moved_m"] > 1000
    assert any("auto moved this" in w for w in r["warnings"])
    ok, detail = build(spec_with(units=[dict(TANK, at={"auto": "land", "near": SEA, "max_move": 500})]))
    assert not ok and "max_move" in detail


def test_misspelt_auto_field_is_refused():
    ok, detail = build(spec_with(units=[dict(TANK, at={"auto": "land", "near": SEA, "radus": 5000})]))
    assert not ok and "radius" in detail


def test_placement_table_lists_units_and_their_objectives():
    events = [{"id": "Kill", "when": {"destroyed": ["Tank"]}, "do": [{"end": {"result": "Victory"}}]}]
    rows = {p["id"]: p for p in report(spec_with(units=[TANK], events=events))["placement"]}
    assert rows["Tank"]["objectives"] == ["Kill"] and rows["Tank"]["grid"] != "-" and rows["Tank"]["ground_m"] > 15


def test_untested_player_aircraft_is_reported_once():
    s = spec_with(units=[TANK])
    s["player"]["aircraft"]["type"] = "Multirole1"
    rel = {x["id"]: x for x in report(s)["relies_on"]}
    assert "unk.player-aircraft-types" in rel
    assert "unk.player-aircraft-types" not in {x["id"] for x in report(spec_with(units=[TANK]))["relies_on"]}
    s["player"]["aircraft"]["type"] = "CargoJet1"   # seen in playtest_s5a (fact ai.player-cargojet-air-start)
    assert "unk.player-aircraft-types" not in {x["id"] for x in report(s)["relies_on"]}


def test_an_inverno_airbase_entry_counts_like_a_heartland_one():
    """playtest_s5a showed Kramenka Airport given to Boscali (fact airbase.entry-inverno), so the entry is no longer listed as unverified."""
    s = spec_with(map_name="Terrain_inland1", airbases=[{"name": "Kramenka Airport", "owner": "Boscali"}])
    r = verify(compile_spec(s)["mission"])
    assert r["ok"] and "giving an airbase to a faction was only run on" not in str(r)


def test_hidden_events_and_bookkeeping_default():
    hidden = lambda out, name: next(o for o in out["mission"]["objectives"] if o["UniqueName"] == name)["Hidden"]
    timer = {"id": "Clock", "when": {"seconds": 900}, "do": [{"end": {"result": "Defeat"}}]}
    told = {"id": "Told", "when": {"seconds": 30}, "do": [{"message": "hello"}]}
    shown = dict(timer, id="Shown clock", hidden=False)
    out = compile_spec(spec_with(units=[TANK], events=[END, timer, told, shown, dict(told, id="Quiet", hidden=True)]))
    assert hidden(out, "Clock") and not hidden(out, "Told") and not hidden(out, "Shown clock") and hidden(out, "Quiet")
    ok, detail = build(spec_with(units=[TANK], events=[dict(END, hidden="yes")]))
    assert not ok and "boolean" in detail


def test_mission_that_never_ends_fails_unless_waived():
    timer = {"id": "Note", "when": {"seconds": 5}, "do": [{"message": "hello"}]}
    mission = compile_spec(spec_with(units=[TANK], events=[timer]))["mission"]
    rep = verify(mission)
    assert not rep["ok"] and "playable" in rep["failed_checks"]
    assert verify(mission, waive=["never-ends"])["ok"]


def test_nobody_to_fly_fails():
    s = spec_with(units=[TANK])
    s["player"] = {"faction": PLAYER["faction"]}
    rep = verify(compile_spec(s)["mission"])
    assert not rep["ok"] and any(p.startswith("nobody-to-fly") for p in rep["checks"]["playable"]["problems"])


def test_pattern_on_a_map_it_was_not_made_for_is_refused(cli):
    r = cli("missionEngine", "new", "pattern_wrong_map", "--pattern", "naval_transit", "--map", "Terrain1", "--force")
    assert r.returncode == 1 and "is made for" in r.stderr + r.stdout


def test_build_prints_relies_on_and_placement(cli):
    assert cli("missionEngine", "new", "placement_cli", "--pattern", "single_tank", "--force").returncode == 0
    out = cli("missionEngine", "build", "placement_cli").stdout
    assert "RELIES ON" in out and "PLACEMENT" in out


def test_steep_route_leg_is_reported():
    t = {"kind": "vehicle", "id": "Climber", "type": "MBT1", "faction": "Primeva", "at": {"x": -29300, "z": -19500}, "hold": False, "route": [{"x": -28800, "z": -19500}]}
    r = report(spec_with(units=[TANK, t]))
    assert any("Climber's route leg" in w and "%" in w for w in r["warnings"])
    assert r["routes"]["Climber"][0]["length_m"] == 500 and r["routes"]["Climber"][0]["arrives_s"] > 0


def test_route_points_take_the_same_forms_as_at():
    mover = {"kind": "vehicle", "id": "Mover", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "hold": False,
             "route": [{"unit": "Tank", "range": 0}, {"auto": "land", "near": {"x": -25000, "z": 25000}}]}
    out = compile_spec(spec_with(units=[TANK, mover]))
    wps = next(v for v in out["mission"]["vehicles"] if v["UniqueName"] == "Mover")["waypoints"]
    assert len(wps) == 2 and len(out["report"]["routes"]["Mover"]) == 2


def test_a_faction_carrier_is_somewhere_to_fly_from():   # the game's own Carrier Duel has no player aircraft and no owned airbase
    s = spec_with(units=[TANK, {"kind": "ship", "id": "Deck", "type": "FleetCarrier1", "faction": "Boscali", "at": {"auto": "water", "near": {"x": 0, "z": 0}}}])
    s["player"] = {"faction": "Boscali"}
    rep = verify(compile_spec(s)["mission"])
    assert "playable" not in rep["failed_checks"]


def test_player_can_start_beside_a_unit_defined_later():   # field test island_strike: a start beside the carrier
    s = spec_with(units=[TANK, {"kind": "ship", "id": "Carrier", "type": "FleetCarrier1", "faction": "Boscali", "at": {"auto": "water", "near": {"x": 0, "z": 0}}}])
    s["player"]["aircraft"]["at"] = {"unit": "Carrier", "range": 2500, "bearing": 180}
    out = compile_spec(s)
    rows = {p["id"]: p for p in out["report"]["placement"]}
    assert abs(rows["Player"]["x"] - rows["Carrier"]["x"]) < 10 and abs(rows["Player"]["z"] - (rows["Carrier"]["z"] - 2500)) < 10


def test_vehicle_on_low_ground_is_warned_and_over_water_refused():   # December 2026: the game's Expedition stands vehicles 1 m above the sea
    low = {"kind": "vehicle", "id": "Low", "type": "MBT1", "faction": "Primeva", "at": {"x": -221, "z": -14137}}
    assert 0 < terrain.height_at("Terrain1", -221, -14137) < 2
    warnings = report(spec_with(units=[low]))["warnings"]
    assert any("Low stands on low ground" in w for w in warnings)
    played = dict(low, id="Shore", at={"x": -41, "z": -14177})   # 9 m: vehicles held at 2-7 m in play (ground.shore-hold, ground.low-ground-hold)
    assert 2 <= terrain.height_at("Terrain1", -41, -14177) < 15
    assert not any("Shore stands on low ground" in w for w in report(spec_with(units=[played]))["warnings"])
    wet = dict(low, id="Wet", at=SEA)
    ok, detail = build(spec_with(units=[wet]))
    assert not ok and "water" in detail


def test_auto_land_keeps_off_taxiways():
    import places
    units = [{"kind": "vehicle", "id": f"T{i}", "type": "MBT1", "faction": "Boscali", "at": {"auto": "land", "near": {"airbase": "Maris Airport"}, "spacing": 200}} for i in range(6)]
    rows = report(spec_with(units=units))["placement"]
    assert not any(places.on_any_taxiway("Terrain1", r["x"], r["z"]) for r in rows if r["list"] == "vehicles")
