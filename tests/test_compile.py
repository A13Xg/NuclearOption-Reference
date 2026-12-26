"""Compiler checks that guard against mistakes an agent is likely to make."""
import pytest
from helpers import END, build, spec_with

TANK = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}


def test_after_cycle_is_reported():
    events = [{"id": "A", "when": {"seconds": 10}, "after": "B", "do": [{"message": "a"}]},
              {"id": "B", "when": {"seconds": 10}, "after": "A", "do": [{"message": "b"}]}, END]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok and "cycle" in detail


def test_ship_key_as_vehicle_is_refused():
    ok, detail = build(spec_with(units=[{**TANK, "type": "Destroyer1"}]))
    assert not ok and "not a vehicle key" in detail


def test_destroyed_trigger_on_unknown_unit_is_refused():
    events = [{"id": "Kill", "when": {"destroyed": ["Nobody"]}, "do": [{"end": {"result": "Victory"}}]}]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok


def test_misspelt_action_field_is_refused():
    events = [{"id": "End", "when": {"seconds": 60}, "do": [{"end": {"result": "Victory", "dealy": 3}}]}]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok


def test_duplicate_unit_ids_are_refused():
    ok, detail = build(spec_with(units=[TANK, dict(TANK)]))
    assert not ok and "twice" in detail


def test_ship_on_land_is_refused():
    ship = {"kind": "ship", "id": "Boat", "type": "Destroyer1", "faction": "Primeva", "at": {"x": -20000, "z": -30000}}
    ok, detail = build(spec_with(units=[ship], map_name="Terrain1"))
    assert not ok


# ---- aircraft altitude: agl is looked up from the ground grid; the default is 5000 m above the ground ---------------------------------------------
def _air(extra):
    import copy
    spec = {"spec": 1, "name": "air", "map": "Terrain1", "description": "", "player": {"faction": "Boscali"}, "airbases": [{"name": "Maris Airport", "owner": "Boscali"}],
            "units": [dict({"kind": "aircraft", "id": "A", "type": "Fighter1", "faction": "Boscali", "at": {"x": -20000, "z": 0}}, **extra)],
            "events": [{"id": "End", "when": {"seconds": 600}, "do": [{"end": {"result": "Victory"}}]}]}
    return copy.deepcopy(spec)


def test_agl_adds_the_ground_height_and_alt_stays_absolute():
    import terrain
    from nomlib.compile import compile_spec
    h = max(terrain.height_at("Terrain1", -20000, 0), 0.0)
    y = lambda extra: next(u for u in compile_spec(_air(extra))["mission"]["aircraft"] if u["UniqueName"] == "A")["globalPosition"]["y"]
    assert abs(y({"agl": 800}) - (h + 800)) < 1
    assert abs(y({"alt": 3000}) - 3000) < 1
    assert abs(y({}) - (h + 5000)) < 1                      # neither: 5000 m above the ground


def test_the_default_altitude_is_reported_and_both_is_refused():
    import pytest
    from nomlib.compile import SpecError, compile_spec
    out = compile_spec(_air({}))
    assert any("no alt or agl" in w for w in out["report"].get("warnings", []))
    row = next(r for r in out["report"]["placement"] if r["id"] == "A")
    assert row["air"]["source"].startswith("default") and row["air"]["agl_m"] == 5000
    with pytest.raises(SpecError, match="not both"):
        compile_spec(_air({"alt": 3000, "agl": 500}))


def test_reached_points_take_agl():
    import terrain
    from nomlib.compile import compile_spec
    spec = _air({"alt": 3000})
    spec["events"].insert(0, {"id": "Fly by", "when": {"reached": [{"x": -20000, "z": 5000, "agl": 500}]}, "do": [{"end": {"result": "Victory"}}]})
    wp = compile_spec(spec)["mission"]["objectives"]
    pos = next(o for o in wp if o.get("Type") == "ReachWaypoints")["waypoints"][0]["Position"]
    assert abs(pos["y"] - (max(terrain.height_at("Terrain1", -20000, 5000), 0.0) + 500)) < 1


def test_an_aircraft_at_an_airbase_is_not_given_the_air_default():
    from nomlib.compile import compile_spec
    spec = _air({"at": {"airbase": "Maris Airport", "range": 300, "bearing": 90}})
    out = compile_spec(spec)
    row = next(r for r in out["report"]["placement"] if r["id"] == "A")
    assert row["air"]["source"] == "on the ground at the base" and row["air"]["agl_m"] <= 3
    assert any("untested" in w for w in out["report"].get("warnings", []))
    spec = _air({"at": {"airbase": "Maris Airport", "range": 300, "bearing": 90}, "agl": 400})
    row = next(r for r in compile_spec(spec)["report"]["placement"] if r["id"] == "A")
    assert row["air"]["source"] == "agl" and row["air"]["agl_m"] == 400          # given altitude is used as is


def test_a_native_airbase_can_be_made_not_capturable():
    from nomlib.compile import compile_spec
    spec = spec_with(airbases=[{"name": "Maris Airport", "owner": "Boscali", "capturable": False}, {"name": "Sandrift Airbase", "owner": "Boscali"}])
    entries = {a["UniqueName"]: a for a in compile_spec(spec)["mission"]["airbases"]}
    assert entries["Maris Airport"]["Capturable"] is False and "Capturable" not in entries["Sandrift Airbase"]


def test_an_airbase_named_as_the_game_shows_it_resolves_to_its_key():
    # the game shows City Airport as "Feldspar International Airport" and Island5 Airstrip as "Opal Airport"
    from nomlib.compile import compile_spec
    spec = spec_with(map_name="Terrain_naval", airbases=[{"name": "Feldspar International Airport", "owner": "Boscali"}])
    spec["player"]["aircraft"]["at"] = {"airbase": "Opal Airport", "range": 0}
    spec["player"]["aircraft"]["alt"] = 3000
    m = compile_spec(spec)["mission"]
    assert [a["UniqueName"] for a in m["airbases"]] == ["City Airport"]
    p = next(a for a in m["aircraft"] if a.get("UniqueName") == "Player")["globalPosition"]
    assert (round(p["x"]), round(p["z"])) == (42140, -213)  # Island5 Airstrip's centre


def test_a_spec_has_one_spelling_for_a_map_and_an_airbase():
    """R1: a map by its key, a native airbase exactly as the game shows it; every other form is refused, naming the accepted one."""
    from nomlib.compile import SpecError, check_entry, compile_spec

    def refused(spec):
        with pytest.raises(SpecError) as e:
            compile_spec(spec)
        return [p for p in e.value.problems if p.rule == "name-form"]
    for alias in ("Ignus Archipelago", "Ignus", "terrain_naval"):
        [p] = refused(spec_with(map_name=alias))
        assert p.path == "map" and "'Terrain_naval'" in p
    spec = spec_with(map_name="Terrain_naval", airbases=[{"name": "City Airport", "owner": "Boscali"}])
    spec["player"]["aircraft"]["at"] = {"airbase": "opal airport", "range": 0}
    spec["player"]["aircraft"]["alt"] = 3000
    spec["units"].append({"kind": "vehicle", "id": "V", "type": "Truck2-M", "faction": "Boscali", "at": {"from": "Island5 Airstrip", "bearing": 90, "km": 1}})
    got = {p.path: str(p) for p in refused(spec)}
    assert "game's key for 'Feldspar International Airport'" in got["airbases[0].name"]
    assert "spelt differently from 'Opal Airport'" in got["player.aircraft.at.airbase"]
    assert "'Opal Airport'" in got["units[0].at.from"]
    custom = spec_with(airbases=[{"name": "Forward Strip", "owner": "Boscali", "start": {"x": 5000, "z": 20000}, "end": {"x": 5000, "z": 21800}}])
    assert compile_spec(custom)["mission"]
    assert [p.rule for p in check_entry("map", "Inverno")] == ["name-form"]
    assert check_entry("map", "Terrain_inland1") == []


# ---- warnings from the December 2026 play tests ------------------------------------------------------------------------------------------
def _rule_warnings(spec):
    from nomlib.compile import compile_spec
    r = compile_spec(spec)
    return {w["id"]: w["offenders"] for w in r["report"]["validator"]["warnings"]}, r["report"]


def test_a_reveal_in_a_start_event_is_warned():   # fact out.reveal-needs-faction: Mission Start has no faction and reveals nothing
    start = {"id": "Show", "when": {"start": True}, "do": [{"reveal": ["Tank"]}]}
    warned, _ = _rule_warnings(spec_with(units=[TANK], events=[start, END]))
    assert warned.get("reveal-needs-a-faction") == ["Mission Start -> Show.1"]
    at_once = {"id": "Show", "when": {"seconds": 1}, "do": [{"reveal": ["Tank"]}]}   # the fix: a faction's event at 1 s
    assert "reveal-needs-a-faction" not in _rule_warnings(spec_with(units=[TANK], events=[at_once, END]))[0]


def test_a_supply_the_faction_never_deploys_is_warned():   # facts econ.reserve-vehicles, econ.ai-aircraft
    def warned(**over):
        fac = {"AIAircraftLimit": 4, "extraReservesPerPlayer": 1, "supplies": [{"UnitType": "MBT", "Count": 2}, {"UnitType": "COIN", "Count": 1}], **over}
        return _rule_warnings(spec_with(events=[END], settings={"factions": {"Boscali": fac}}))[0].get("supply-held-back")
    assert warned() == ["Boscali: MBT x2 (holds back 2)", "Boscali: COIN x1 (holds back 1)"]
    assert warned(reserveVehicles=0, extraReservesPerPlayer=0) is None   # the new field passes the schema and frees the vehicles
    assert warned(supplies=[{"UnitType": "MBT", "Count": 3}, {"UnitType": "COIN", "Count": 2}]) is None


def test_a_vehicle_route_past_its_first_point_is_warned():   # facts ai.route-first-point-stop, ai.route-first-point-only
    two = {**TANK, "at": {"x": -30000, "z": 25000}, "hold": False, "route": [{"x": -29500, "z": 25000}, {"x": -29000, "z": 25000}]}
    warned, report = _rule_warnings(spec_with(units=[two]))
    assert warned.get("vehicle-route-first-point") == ["Tank: 2 route points"]
    assert "unk.vehicle-route-following" in {r["id"] for r in report["relies_on"]}
    one = {**two, "route": two["route"][:1]}
    warned, report = _rule_warnings(spec_with(units=[one]))
    assert "vehicle-route-first-point" not in warned and "unk.vehicle-route-following" not in {r["id"] for r in report["relies_on"]}


def test_every_waypoint_is_labelled_unit_spawn():   # the premise of rule vehicle-route-first-point (the route code read, December 2026):
    # the game drives a vehicle only to a first waypoint labelled 'Unit Spawn'; a later one waits for an objective of its label's name to start
    from nomlib.compile import compile_spec
    tank = {**TANK, "at": {"x": -30000, "z": 25000}, "hold": False, "route": [{"x": -29500, "z": 25000}, {"x": -29000, "z": 25000}]}
    m = compile_spec(spec_with(units=[tank]))["mission"]
    labels = [w["objective"] for w in m["vehicles"][0]["waypoints"]]
    assert labels == ["Unit Spawn", "Unit Spawn"]
    assert "Unit Spawn" not in {o["UniqueName"] for o in m["objectives"]}   # so the second point is never driven to


def test_a_route_point_after_an_event_is_labelled_with_its_objective():   # fact ai.route-labelled-waypoint
    from nomlib.compile import compile_spec
    go = {"id": "Go", "when": {"seconds": 120}, "do": [{"message": "go"}]}
    tank = {**TANK, "at": {"x": -30000, "z": 25000}, "hold": False, "route": [{"x": -29500, "z": 25000}, {"x": -29000, "z": 25000, "after": "Go"}]}
    r = compile_spec(spec_with(units=[tank], events=[go, END]))
    labels = [w["objective"] for w in r["mission"]["vehicles"][0]["waypoints"]]
    assert labels == ["Unit Spawn", "Go route wait"]   # a hidden helper started when Go completes: a timer's own objective starts at once
    helper = next(o for o in r["mission"]["objectives"] if o["UniqueName"] == "Go route wait")
    starter = next(o for o in r["mission"]["objectives"] if o["UniqueName"] == "Go")
    started = {n for x in r["mission"]["outcomes"] if x["UniqueName"] in starter["Outcomes"] for n in x.get("objectivesToStart", [])}
    assert "Go route wait" in started and helper["Hidden"] and helper["Type"] == "WaitSeconds"
    warned = {w["id"] for w in r["report"]["validator"]["warnings"]}
    assert "vehicle-route-first-point" not in warned   # every later point waits for an event
    assert r["report"]["routes"]["Tank"][1]["after"] == "Go" and r["report"]["routes"]["Tank"][1]["arrives_s"] is None
    three = {**tank, "route": tank["route"] + [{"x": -28500, "z": 25000}]}   # a later point with no event is still warned about
    warned, _ = _rule_warnings(spec_with(units=[three], events=[go, END]))
    assert warned.get("vehicle-route-first-point") == ["Tank: 3 route points, 1 waiting for no event"]


def test_a_route_point_after_a_bad_event_is_refused():
    tank = {**TANK, "at": {"x": -30000, "z": 25000}, "hold": False, "route": [{"x": -29500, "z": 25000}, {"x": -29000, "z": 25000, "after": "Nope"}]}
    ok, detail = build(spec_with(units=[tank], events=[END]))
    assert not ok and "route[1]" in detail and "not an event id" in detail
    start = {"id": "Begin", "when": {"start": True}, "do": [{"message": "hi"}]}
    tank["route"][1]["after"] = "Begin"
    ok, detail = build(spec_with(units=[tank], events=[start, END]))
    assert not ok and "start event" in detail
    ship = {"kind": "ship", "id": "Boat", "type": "Destroyer1", "faction": "Primeva", "at": {"x": -30000, "z": -18000}, "hold": False,
            "route": [{"x": -30000, "z": -17000, "after": "End"}]}
    ok, detail = build(spec_with(units=[ship]))
    assert not ok and "for vehicles" in detail


def test_a_convoy_keeps_its_route_waits():
    from nomlib.compile import compile_spec
    go = {"id": "Go", "when": {"seconds": 60}, "do": [{"message": "go"}]}
    col = {"kind": "convoy", "id": "Col", "type": "MBT1", "faction": "Primeva", "count": 2,
           "route": [{"x": -30000, "z": 25000}, {"x": -29500, "z": 25000}, {"x": -29000, "z": 25000, "after": "Go"}]}
    m = compile_spec(spec_with(units=[col], events=[go, END]))["mission"]
    assert [w["objective"] for w in m["vehicles"][0]["waypoints"]] == ["Unit Spawn", "Go route wait"]


def test_two_route_points_cannot_wait_for_one_event():   # the game sends the vehicle only to the earliest point an objective labels
    go = {"id": "Go", "when": {"seconds": 60}, "do": [{"message": "go"}]}
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"x": -30000, "z": 25000}, "hold": False,
            "route": [{"x": -29500, "z": 25000}, {"x": -29000, "z": 25000, "after": "Go"}, {"x": -28500, "z": 25000, "after": "Go"}]}
    ok, detail = build(spec_with(units=[tank], events=[go, END]))
    assert not ok and "route[2]" in detail and "earliest point" in detail


def test_a_paced_route_gives_each_point_its_own_timer():
    from nomlib.compile import compile_spec
    from nomlib.defaults import ROUTE_PACE
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"x": -30000, "z": 25000}, "hold": False, "pace": "drive",
            "route": [{"x": -29000, "z": 25000}, {"x": -28000, "z": 25000}, {"x": -27000, "z": 25000}]}
    out = compile_spec(spec_with(units=[tank], events=[END]))
    m = out["mission"]
    assert [w["objective"] for w in m["vehicles"][0]["waypoints"]] == ["Unit Spawn", "Tank pace 2", "Tank pace 3"]
    obj = {o["UniqueName"]: o for o in m["objectives"]}
    leg = round(1000 / (18.6111 * ROUTE_PACE))
    assert obj["Tank pace 1"]["Hidden"] and abs(obj["Tank pace 1"]["seconds"] - leg) <= 1   # spawn to point 1
    assert abs(obj["Tank pace 2"]["seconds"] - leg) <= 1                                       # point 1 to point 2
    starts = {oc["UniqueName"]: oc.get("objectivesToStart", []) for oc in m["outcomes"]}
    assert "Tank pace 2" in starts["Tank pace 1.activate"] and "Tank pace 3" in starts["Tank pace 2.activate"]


def test_a_paced_convoy_spawned_by_an_event_counts_from_its_spawn():
    from nomlib.compile import compile_spec
    go = {"id": "Go", "when": {"seconds": 60}, "do": [{"spawn": ["Col"]}]}
    col = {"kind": "convoy", "id": "Col", "type": "MBT1", "faction": "Primeva", "count": 3, "pace": "drive",
           "route": [{"x": -30000, "z": 25000}, {"x": -29500, "z": 25000}, {"x": -29000, "z": 25000}, {"x": -28500, "z": 25000}]}
    spec = spec_with(units=[col], events=[go, END])
    m = compile_spec(spec)["mission"]
    for v in m["vehicles"]:
        assert [w["objective"] for w in v["waypoints"]] == ["Unit Spawn", "Col pace 2", "Col pace 3"]
    names = [o["UniqueName"] for o in m["objectives"]]
    assert sum(n.startswith("Col pace") for n in names) == 3
    starts = {oc["UniqueName"]: oc.get("objectivesToStart", []) for oc in m["outcomes"]}
    assert "Col pace 1" in starts["Go.activate"] and "Col pace 1" not in starts["Mission Start.activate"]
    ok, detail = build(dict(spec, units=[dict(col, route=col["route"][:3] + [dict(col["route"][3], after="Go")])]))
    assert not ok and "pace 'drive'" in detail
