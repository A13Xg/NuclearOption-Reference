"""Heuristic playability findings, each on a small mission that reproduces a field-test fault."""
import copy

from helpers import END as END_EVENT, spec_with
from nomlib.compile import compile_spec
from verification import verify

NEAR = {"x": -30000, "z": 25000}


def findings(spec, check):
    rep = verify(compile_spec(copy.deepcopy(spec))["mission"])
    return [f["text"] for f in rep["playability"] if f["check"] == check]


def tanks(n, faction="Primeva"):
    return {"kind": "cluster", "id": "Site", "types": ["gabionBunker1"], "count": n, "faction": faction, "at": {"auto": "land", "near": NEAR}}


def kill_all(ids, result="Victory"):
    return [{"id": "Strike", "when": {"destroyed": ids}, "do": [{"end": {"result": result}}]}, {"id": "Clock", "when": {"seconds": 900}, "do": [{"end": {"result": "Defeat"}}]}]


def test_too_few_rounds_and_nowhere_to_rearm():   # Midnight Hammer: 5 bombs against 12 targets, all required
    s = spec_with(units=[tanks(12)], events=kill_all(["Site"]))
    s["player"]["aircraft"]["type"] = "CAS1"
    s["player"]["aircraft"]["loadout"] = "empty"
    s["player"]["aircraft"]["alt"] = 2000
    s["player"]["aircraft"]["speed"] = 150
    out = findings(s, "feasibility")
    assert out and "need 12 surface targets" in out[0] and ("unwinnable" in out[0] or "gun" in out[0])


def test_with_an_airbase_it_counts_sorties():
    s = spec_with(units=[tanks(4)], events=kill_all(["Site"]), airbases=[{"name": "Maris Airport", "owner": "Boscali"}])
    s["player"]["aircraft"].update(type="CAS1", alt=2000, speed=150)
    out = findings(s, "feasibility")
    assert not out or "sorties" in out[0] or "gun" in out[0]


def test_order_some_lowers_the_need():
    ev = kill_all(["Site"])
    ev[0]["when"]["order"] = "some"
    s = spec_with(units=[tanks(12)], events=ev)
    s["player"]["aircraft"]["loadout"] = "empty"
    out = findings(s, "feasibility")
    assert not out or "need 6 surface targets" in out[0]


def test_protected_unit_within_enemy_reach():   # Night Rescue: the pilot stand-in sat on armed enemy routes
    pilot = {"kind": "vehicle", "id": "Pilot", "type": "Truck2-T", "faction": "Boscali", "at": {"auto": "land", "near": NEAR}}
    tank = {"kind": "vehicle", "id": "Hunter", "type": "MBT1", "faction": "Primeva", "at": {"unit": "Pilot", "range": 300, "bearing": 270}}
    out = findings(spec_with(units=[pilot, tank], events=kill_all(["Pilot"], result="Defeat")), "threats")
    assert any("Pilot" in t and "Hunter" in t for t in out)


def test_player_waypoint_inside_enemy_sam():
    sam = {"kind": "vehicle", "id": "SAM", "type": "Truck2-RSAM", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    radar = {"kind": "vehicle", "id": "SAM radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "SAM", "range": 40, "bearing": 270}}
    s = spec_with(units=[sam, radar])
    pos = compile_spec(copy.deepcopy(s))["report"]["placement"]
    p = next(r for r in pos if r["id"] == "SAM")
    s["events"] = [{"id": "Fly over", "when": {"reached": [{"x": p["x"] + 2000, "z": p["z"], "alt": p["ground_m"] + 500, "range": 1000}]}, "do": [{"end": {"result": "Victory"}}]}]
    out = findings(s, "threats")
    assert any("inside enemy air defence" in t and "SAM" in t for t in out)
    assert any("direct line from the player's start" in t for t in out)


def test_event_after_a_certain_end_never_happens():
    ev = [{"id": "Late", "when": {"seconds": 1200}, "do": [{"message": "too late"}]}, {"id": "End", "when": {"seconds": 600}, "do": [{"end": {"result": "Victory"}}]}]
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    out = findings(spec_with(units=[tank], events=ev), "events")
    assert any("'Late'" in t and "never happens" in t for t in out)


def test_small_low_pickup_point_is_flagged():
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    ev = [{"id": "Pickup", "when": {"reached": [{"x": -30000, "z": 25000, "alt": 100, "range": 250}]}, "do": [{"end": {"result": "Victory"}}]}]
    out = findings(spec_with(units=[tank], events=ev), "events")
    assert any("fly-by" in t for t in out)


def test_no_line_of_sight_no_threat():   # fact ai.vehicle-route-and-sight: the truck the MBT1 could not see was left alone
    pilot = {"kind": "vehicle", "id": "Pilot", "type": "Truck2-T", "faction": "Boscali", "at": {"x": -30000, "z": 25000}}
    tank = {"kind": "vehicle", "id": "Hunter", "type": "MBT1", "faction": "Primeva", "at": {"x": -29250, "z": 24250}}   # on the plateau above, ridge between
    out = findings(spec_with(units=[pilot, tank], events=kill_all(["Pilot"], result="Defeat")), "threats")
    assert not any("Hunter" in t for t in out)


def test_roaming_enemy_vehicle_is_a_threat():   # fact ai.vehicle-hold-false-advance
    pilot = {"kind": "vehicle", "id": "Pilot", "type": "Truck2-T", "faction": "Boscali", "at": {"x": -30000, "z": 25000}}
    tank = {"kind": "vehicle", "id": "Rover", "type": "MBT1", "faction": "Primeva", "hold": False, "at": {"auto": "land", "near": {"x": -22000, "z": 25000}}}
    out = findings(spec_with(units=[pilot, tank], events=kill_all(["Pilot"], result="Defeat")), "threats")
    assert any("Rover" in t and "hold false and no route" in t for t in out)


def test_stratolance_needs_a_near_radar():   # facts sam.stratolance-radar-near, sam.stratolance-no-launch
    launcher = {"kind": "vehicle", "id": "SAM", "type": "SAMTrailer1", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    far = {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "SAM", "range": 600, "bearing": 270}}
    assert any("SAM" in t for t in findings(spec_with(units=[launcher, far]), "sites"))
    near = dict(far, at={"unit": "SAM", "range": 40, "bearing": 270})
    assert not findings(spec_with(units=[launcher, near]), "sites")


def test_radar_must_exist_with_the_launcher():   # a radar removed before the launcher appears does not count
    launcher = {"kind": "vehicle", "id": "SAM", "type": "SAMTrailer1", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    radar = {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "SAM", "range": 40, "bearing": 270}}
    events = [{"id": "Radar gone", "when": {"seconds": 10}, "do": [{"remove": ["Radar"]}]},
              {"id": "SAM up", "when": {"seconds": 60}, "do": [{"spawn": ["SAM"]}]}, END_EVENT]
    assert any("SAM" in t for t in findings(spec_with(units=[launcher, radar], events=events), "sites"))


def test_own_units_in_a_defeat_objective_are_not_targets():   # field test island_strike: "carrier lost" counted as a target
    own = {"kind": "vehicle", "id": "Base truck", "type": "Truck2-T", "faction": "Boscali", "at": {"auto": "land", "near": NEAR}}
    s = spec_with(units=[own], events=[{"id": "Base lost", "when": {"destroyed": ["Base truck"]}, "do": [{"end": {"result": "Defeat"}}]}, END_EVENT])
    s["player"]["aircraft"]["loadout"] = "empty"
    assert not findings(s, "feasibility")


def test_friendly_units_that_can_do_the_players_job():   # field test island_strike: escort frigates within reach of the required corvettes
    target = {"kind": "ship", "id": "Picket", "type": "Corvette1", "faction": "Primeva", "at": {"auto": "water", "near": {"x": 0, "z": 0}}}
    friend = {"kind": "ship", "id": "Escort", "type": "Frigate1", "faction": "Boscali", "at": {"auto": "water", "near": {"x": 0, "z": 0}, "spacing": 5000}}
    s = spec_with(units=[target, friend], events=[{"id": "Sink it", "when": {"destroyed": ["Picket"]}, "do": [{"end": {"result": "Victory"}}]}])
    out = findings(s, "allies")
    assert len(out) == 1 and "Escort" in out[0] and "Picket" in out[0]


def test_air_defence_that_spawns_later_is_not_on_the_way_in():   # field test last_stand: wave 2-4 SAMs counted against wave 1
    target = {"kind": "vehicle", "id": "Wave1", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    sam = {"kind": "vehicle", "id": "LaterSAM", "type": "RadarSAM1", "faction": "Primeva", "at": {"unit": "Wave1", "range": 300, "bearing": 270}}
    events = [{"id": "Wave 1", "when": {"destroyed": ["Wave1"]}, "do": [{"spawn": ["LaterSAM"]}]}, END_EVENT]
    assert not any("LaterSAM" in t for t in findings(spec_with(units=[target, sam], events=events), "threats"))


def test_no_player_aircraft_uses_the_spawn_carrier_as_the_start():   # field test island_strike v2: checks went silent
    deck = {"kind": "ship", "id": "Deck", "type": "AssaultCarrier1", "faction": "Boscali", "at": {"auto": "water", "near": {"x": 0, "z": 0}}}
    picket = {"kind": "ship", "id": "Picket", "type": "Corvette1", "faction": "Primeva", "at": {"unit": "Deck", "range": 6000, "bearing": 90}}
    s = spec_with(units=[deck, picket], events=[{"id": "Sink it", "when": {"destroyed": ["Picket"]}, "do": [{"end": {"result": "Victory"}}]}])
    s["player"] = {"faction": "Boscali"}
    out = compile_spec(copy.deepcopy(s))
    assert "unk.spawn-points" in {r["id"] for r in out["report"]["relies_on"]}
    assert not any("needs a player aircraft" in w for w in out["report"]["warnings"])
    assert any("spawning at Deck" in t for t in findings(s, "threats"))
