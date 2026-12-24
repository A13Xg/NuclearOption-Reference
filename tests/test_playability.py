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
    # bearing 90: open ground to the pilot (at 270 a crest 2 m above the sight line hides them from each other)
    tank = {"kind": "vehicle", "id": "Hunter", "type": "MBT1", "faction": "Primeva", "at": {"unit": "Pilot", "range": 300, "bearing": 90}}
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


def test_air_q4d_needs_a_radar_truck():   # facts air.q4d-radar-lock, air.q4d-radar-lanes
    drone = {"kind": "aircraft", "id": "Drone", "type": "UCAV1", "faction": "Primeva", "loadout": "air", "at": NEAR, "agl": 3000}
    truck = {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}}
    assert any("Drone" in t for t in findings(spec_with(units=[drone]), "drones"))
    assert not findings(spec_with(units=[drone, truck]), "drones")
    assert findings(spec_with(units=[drone, dict(truck, faction="Boscali")]), "drones")   # the other side's radar does not count
    assert not findings(spec_with(units=[dict(drone, loadout="strike")]), "drones")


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


def test_no_player_aircraft_uses_the_spawn_carrier_as_the_start():   # island_strike field test: checks went silent
    deck = {"kind": "ship", "id": "Deck", "type": "AssaultCarrier1", "faction": "Boscali", "at": {"auto": "water", "near": {"x": 0, "z": 0}}}
    picket = {"kind": "ship", "id": "Picket", "type": "Corvette1", "faction": "Primeva", "at": {"unit": "Deck", "range": 6000, "bearing": 90}}
    s = spec_with(units=[deck, picket], events=[{"id": "Sink it", "when": {"destroyed": ["Picket"]}, "do": [{"end": {"result": "Victory"}}]}])
    s["player"] = {"faction": "Boscali"}
    out = compile_spec(copy.deepcopy(s))
    assert "unk.spawn-points" not in {r["id"] for r in out["report"]["relies_on"]}   # spawning on an Annex carrier was seen in play (island_strike field test)
    assert not any("needs a player aircraft" in w for w in out["report"]["warnings"])
    assert any("spawning at Deck" in t for t in findings(s, "threats"))
    deck["type"] = "FleetCarrier1"   # never tested as a spawn
    assert "unk.spawn-points" in {r["id"] for r in compile_spec(copy.deepcopy(s))["report"]["relies_on"]}


MARIS = [{"name": "Maris Airport", "owner": "Boscali"}]
EAST = {"x": 21000, "z": 16500}   # about 9 km east of Maris Airport


def test_point_defence_adds_rounds():   # island_strike field test: RAM-45 from Boltstrikes and corvettes shot down ARAD-116s
    sam = {"kind": "vehicle", "id": "Guard", "type": "RadarSAM1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    tgt = {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "hold": True, "at": {"unit": "Guard", "range": 200, "bearing": 90}}
    s = spec_with(units=[sam, tgt], events=kill_all(["Guard", "Radar"]), airbases=MARIS)
    s["player"]["aircraft"].update(type="CAS1", alt=2000, speed=150, loadout=["", "", "", "AGM1_single", "", "", "", ""])
    out = findings(s, "feasibility")
    assert out and "point defence" in out[0]


def test_an_infrared_sam_counts_as_point_defence():   # IRM-S2 antiMissile 0.45 in the game's data; fired at AGM-68s in deep_strike (sam.ir-sam-in-town-short)
    from nomlib import analysis
    from nomlib.compile import compile_spec
    sam = {"kind": "vehicle", "id": "Guard", "type": "Linebreaker_SAM", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    tgt = {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "hold": True, "at": {"unit": "Guard", "range": 200, "bearing": 90}}
    s = spec_with(units=[sam, tgt], events=kill_all(["Radar"]), airbases=MARIS)
    m = compile_spec(copy.deepcopy(s))["mission"]
    us = analysis.units(m)
    t = next(u for u in us if u["id"] == "Radar")
    assert "Guard" in analysis.point_defence(t, us, "Terrain1")


def test_packed_sams_are_reported():   # owner, 2026-12-13: SAMs in a town or within 5 km of each other intercept more (sam-density)
    sams = [{"kind": "vehicle", "id": f"S{i}", "type": "Linebreaker_SAM", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST, "index": i}} for i in range(3)]
    tgt = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"unit": "S0", "range": 300, "bearing": 90}}
    s = spec_with(units=sams + [tgt], events=kill_all(["Tank"]), airbases=MARIS)
    out = findings(s, "sam-density")
    assert any("3 SAMs stand within 5 km" in t and "Tank" in t for t in out)
    out = findings(spec_with(units=sams[:2] + [tgt], events=kill_all(["Tank"]), airbases=MARIS), "sam-density")
    assert not any("stand within" in t for t in out)   # two are not a dense group
    town = {**sams[0], "at": {"auto": "town", "near": EAST}}
    out = findings(spec_with(units=[town, tgt], events=kill_all(["Tank"]), airbases=MARIS), "sam-density")
    assert any("inside the built-up area" in t for t in out)


def test_allies_sees_from_a_tall_ship():   # playtest_s2: a carrier's 30 mm guns shot the player's targets 3.3 km inland over a 20 m shore
    deck = {"kind": "ship", "id": "Deck", "type": "FleetCarrier1", "faction": "Boscali", "at": {"x": 28000, "z": 39500}}
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"x": 28000, "z": 36500}}
    out = findings(spec_with(units=[deck, tank], events=kill_all(["Tank"])), "allies")
    assert out and "Deck" in out[0] and "30mm Cannon" in out[0]


def test_difficulty_rating_and_intent():
    sam = {"kind": "vehicle", "id": "Guard", "type": "RadarSAM1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    s = spec_with(units=[sam], events=kill_all(["Guard"]), airbases=MARIS)
    rep = verify(compile_spec(copy.deepcopy(s))["mission"])
    rated = [f for f in rep["playability"] if f["check"] == "difficulty"]
    assert rated and rated[0]["rating"] in ("easy", "normal")
    from nomlib import intent
    rows = intent.compare({"difficulty": ["easy", "normal"]}, compile_spec(copy.deepcopy(s))["mission"], rep)
    assert rows[0]["ok"]
    assert intent.check_shape({"difficulty": "brutal"})


def test_support_names_the_rearm_point_and_missing_fuel():   # last_stand field test: stopped 850 m from the bunkers, no rearm
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    s = spec_with(units=[tank], events=kill_all(["Tank"]), airbases=MARIS)
    out = findings(s, "support")
    assert out and "Munitions Bunker of Maris Airport" in out[0] and "nothing refuels" in out[0]
    fuel = {"kind": "vehicle", "id": "Fuel", "type": "Truck2-FT", "faction": "Boscali", "hold": True, "at": {"auto": "land", "near": {"airbase": "Maris Airport", "range": 400, "bearing": 0}}}
    s = spec_with(units=[tank, fuel], events=kill_all(["Tank"]), airbases=MARIS)
    assert "to refuel, within 300 m of Fuel" in findings(s, "support")[0]


def test_turnaround_flags_a_short_lull():   # last_stand field test: 120 s between waves was not enough to land, rearm and return
    w1 = {"kind": "vehicle", "id": "W1", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    w2 = {"kind": "vehicle", "id": "W2", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST, "index": 1}}
    jet = {"kind": "aircraft", "id": "Jet", "type": "Fighter1", "faction": "Primeva", "at": {"x": 26000, "z": 19000}, "alt": 3000, "heading": 270, "speed": 200}
    ev = [{"id": "Wave 1", "when": {"destroyed": ["W1"]}, "do": [{"message": "next"}]},
          {"id": "Wave 2", "after": "Wave 1", "when": {"seconds": 120}, "do": [{"spawn": ["W2", "Jet"]}]},
          {"id": "Win", "after": "Wave 2", "when": {"destroyed": ["W2"]}, "do": [{"end": {"result": "Victory"}}]}]
    s = spec_with(units=[w1, w2, jet], events=ev, airbases=MARIS)
    out = findings(s, "turnaround")
    assert any("make the lull at least" in t for t in out) and any("Jet" in t for t in out)
    ev[1]["when"]["seconds"] = 600
    jet["at"] = {"x": 40500, "z": 19000}   # the map's east edge, far from the fight
    assert not findings(s, "turnaround")


def test_difficulty_takes_waves_in_turn():   # last_stand: a later wave's SAM is not over the first wave's targets
    w1 = {"kind": "vehicle", "id": "W1", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    sam = {"kind": "vehicle", "id": "W2 SAM", "type": "RadarSAM1", "faction": "Primeva", "hold": True, "at": {"unit": "W1", "range": 300, "bearing": 0}}
    ev = [{"id": "Wave 1", "when": {"destroyed": ["W1"]}, "do": [{"message": "next"}]},
          {"id": "Wave 2", "after": "Wave 1", "when": {"seconds": 400}, "do": [{"spawn": ["W2 SAM"]}]},
          {"id": "Win", "after": "Wave 2", "when": {"destroyed": ["W2 SAM"]}, "do": [{"end": {"result": "Victory"}}]}]
    s = spec_with(units=[w1, sam], events=ev, airbases=MARIS)
    rep = verify(compile_spec(copy.deepcopy(s))["mission"])
    rated = next(f for f in rep["playability"] if f["check"] == "difficulty")
    assert "'Win'" in rated["text"] and "W2 SAM" in rated["text"]   # the hardest is wave 2, with its own SAM
    assert rated["score"] < 3


def test_a_unit_that_never_appears_adds_no_difficulty():   # review: a never-spawning SAM read as present from the start (earliest 0.0)
    from nomlib import analysis, graph
    w1 = {"kind": "vehicle", "id": "W1", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": EAST}}
    sam = {"kind": "vehicle", "id": "W2 SAM", "type": "RadarSAM1", "faction": "Primeva", "hold": True, "at": {"unit": "W1", "range": 300, "bearing": 0}}
    ev = [{"id": "Wave 1", "when": {"destroyed": ["W1"]}, "do": [{"message": "next"}]},
          {"id": "Wave 2", "after": "Wave 1", "when": {"seconds": 400}, "do": [{"spawn": ["W2 SAM"]}]},
          {"id": "Win", "after": "Wave 2", "when": {"destroyed": ["W2 SAM"]}, "do": [{"end": {"result": "Victory"}}]}]
    m = compile_spec(copy.deepcopy(spec_with(units=[w1, sam], events=ev, airbases=MARIS)))["mission"]
    g = graph.analyze(m)
    for row in g["units"]:
        if row["unit"] == "W2 SAM":
            row.update(present="never", at=None, removed_at=None)   # as if nothing that can fire reaches its SpawnUnit
    rated = [f for f in analysis.playability(m, g, ()) if f["check"] == "difficulty"]
    assert rated and "W2 SAM" not in rated[0]["text"]


def test_a_radar_at_zero_metres_is_near():   # review: `radar_near(...) or 1e9` read 0.0 m as no radar
    from nomlib import analysis
    launcher = {"type": "Truck2-RSAM", "faction": "Primeva", "x": 0.0, "y": 0.0, "z": 0.0}
    radar = {"type": "HLT-R", "faction": "Primeva", "x": 0.0, "y": 0.0, "z": 0.0}
    assert analysis.radar_too_far(launcher, [launcher, radar]) is False
    assert analysis.radar_too_far(launcher, [launcher]) is True


def test_a_weapon_missing_from_the_catalog_has_no_seeker_crash():   # review: .get on None for a unit weapon with no range data and no catalog entry
    from nomlib import analysis
    assert analysis.weapon_profile({"name": "Not A Real Missile"})["seeker"] is None


def test_an_escort_is_rated_by_its_largest_raid():
    from nomlib import analysis
    ac = {"list": "aircraft", "faction": "Primeva"}
    us = [{**ac, "id": "A", "earliest": 60.0}, {**ac, "id": "B", "earliest": 60.0}, {**ac, "id": "C", "earliest": 600.0}, {**ac, "id": "P", "faction": "Boscali"}]
    (row,) = analysis.raids(us, "Boscali")
    assert row["score"] == 2 and row["rating"] == "normal"
    assert analysis.raids(us[3:], "Boscali") == []


def _wingman_strike(seconds, message="Hammer Trail. Two weapons on the depot, good impacts.", trail=True):
    """The player destroys a truck 25 km ahead; `seconds` later the script removes a bunker beside it and credits a bomber 40 km behind the player."""
    s = spec_with(units=[
        {"kind": "vehicle", "id": "Truck", "type": "Truck2-T", "faction": "Primeva", "at": {"auto": "land", "near": NEAR}},
        {"kind": "building", "id": "Depot", "type": "ammunitionBunker", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -29000, "z": 25000}}}],
        events=[{"id": "Kill the truck", "when": {"destroyed": ["Truck"]}, "do": [{"message": "Good hit."}]},
                {"id": "Depot strike", "after": "Kill the truck", "when": {"seconds": seconds}, "do": [{"remove": ["Depot"]}, {"message": message}]},
                {"id": "Clock", "when": {"seconds": 1200}, "do": [{"end": {"result": "Defeat"}}]}])
    s["player"]["aircraft"].update(at={"x": -30000, "z": 0}, speed=200)
    if trail:
        s["units"].append({"kind": "aircraft", "id": "Hammer Trail", "type": "Darkreach", "faction": "Boscali", "at": {"x": -30000, "z": -40000}, "alt": 6000, "heading": 0,
                           "speed": 200, "loadout": ["bomb_penetrator1_internalx3", "", "", ""]})
    return findings(s, "strike-report")


def test_a_strike_report_before_its_aircraft_can_be_in_range():   # control test: "ten more weapons" while the bombers were 11 km short
    out = _wingman_strike(45)
    assert len(out) == 1 and "'Depot strike'" in out[0] and "Hammer Trail" in out[0]
    need = int(out[0].split("at least ")[1].split(",")[0])
    assert 160 <= need <= 200   # 40 km more than the player flew, less the bomb's 5 km, at 200 m/s
    assert _wingman_strike(need) == []


def test_a_strike_report_that_credits_no_aircraft_is_left_alone():
    assert _wingman_strike(45, "Overlord to all. Tomahawks are impacting at the depot.") == []
    assert _wingman_strike(45, "Hammer Trail, Overlord. Cruise missiles are impacting at the depot.") == []
    assert _wingman_strike(45, trail=False) == []
