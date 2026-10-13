"""Session 1: which mistakes and omissions abort a mission load, and which unusual-but-legal shapes load.

    python tools/gen_session1.py           # writes test_cases/session1/ and installs the missions in the game's Missions folder
    python tools/check_session.py session1 # after playing: one table of results

One 'keep' mission carries every omission and unusual value that is expected to load (a successful load answers all of them at once; if it fails,
the omissions are split into halves and run again). Then one mission per mistake that might abort a load (a mission with two mistakes cannot say which one
aborted it). Then three old-format Workshop missions are listed for the user to start (JsonVersion 2, 4 and 5).
"""
import argparse
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import MAP, base, land_sites


# ---- the keep mission -------------------------------------------------------------------------------------------------------------------

KEEP_ITEMS = [  # (unit name, what is unusual about it)
    ("K_control", "normal vehicle (control: proves units spawn)"),
    ("K_no_waypoints", "vehicle without the waypoints field"),
    ("K_no_skill", "vehicle without the skill field"),
    ("K_no_hold", "vehicle without the holdPosition field"),
    ("K_no_capture", "vehicle without CaptureStrength and CaptureDefense"),
    ("K_unknown_field", "vehicle with a field the schema does not know"),
    ("K_neutral", 'vehicle with faction "Neutral"'),
    ("K_none", 'vehicle with faction "None"'),
    ("K_empty", 'vehicle with faction ""'),
    ("K_container_no_capture", "container without capture fields"),
]


def keep_mission():
    m = base("session 1: omissions and unusual values that should load")
    sites = land_sites(len(KEEP_ITEMS))
    units = []
    for (name, note), (x, z) in zip(KEEP_ITEMS, sites):
        h = terrain.height_at(MAP, x, z)
        if name == "K_container_no_capture":
            u = mb.container_unit("FuelContainer1", name, x, h + 1.0, z)
            del u["CaptureStrength"], u["CaptureDefense"]
            m["containers"].append(u)
            units.append({"name": name, "type": "FuelContainer1", "x": x, "z": z, "note": note})
            continue
        u = mb.place_vehicle("MBT1", name, x, z, MAP)
        if name == "K_no_waypoints":
            del u["waypoints"]
        elif name == "K_no_skill":
            del u["skill"]
        elif name == "K_no_hold":
            del u["holdPosition"]
        elif name == "K_no_capture":
            del u["CaptureStrength"], u["CaptureDefense"]
        elif name == "K_unknown_field":
            u["zzUnknownField"] = 1
        elif name == "K_neutral":
            u["faction"] = "Neutral"
        elif name == "K_none":
            u["faction"] = "None"
        elif name == "K_empty":
            u["faction"] = ""
        m["vehicles"].append(u)
        units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": note})
    # a ship and two AI aircraft with omissions; positions apart from the land row
    ship = mb.place_ship("Destroyer1", "K_ship_no_capture", 1500, 1500, MAP)
    del ship["CaptureStrength"], ship["CaptureDefense"], ship["waypoints"]
    m["ships"].append(ship)
    units.append({"name": "K_ship_no_capture", "type": "Destroyer1", "x": 1500, "z": 1500, "note": "ship without capture fields and without waypoints"})
    a1 = mb.aircraft_unit("Fighter1", "K_air_no_loadout", -20000, 6000, 20000, [], player=False)
    del a1["savedLoadout"]
    a2 = mb.aircraft_unit("Fighter1", "K_air_no_capture", 20000, 6000, 20000, mb.PLAYER_LOADOUT, player=False)
    del a2["CaptureStrength"], a2["CaptureDefense"]
    m["aircraft"] += [a1, a2]
    units.append({"name": "K_air_no_loadout", "type": "Fighter1", "x": -20000, "z": 20000, "note": "AI aircraft without savedLoadout"})
    units.append({"name": "K_air_no_capture", "type": "Fighter1", "x": 20000, "z": 20000, "note": "AI aircraft without capture fields"})
    # unknown fields at the other levels, a neutral airbase owner, an objective with an empty faction
    m["zzUnknownRoot"] = True
    m["missionSettings"]["zzUnknown"] = 1
    m["environment"]["zzUnknown"] = 1
    m["airbases"].append({"UniqueName": "Maris Airport", "faction": "Neutral", "IsOverride": True})
    return m, units


# ---- the abort missions -----------------------------------------------------------------------------------------------------------------

def veh(name, i):
    x, z = land_sites(3)[i]
    return mb.place_vehicle("MBT1", name, x, z, MAP)


def abort_missions():
    out = []

    def add(name, text, mutate, predict, encoding="utf-8"):
        m = base(text)
        mutate(m)
        out.append((name, text, m, predict, encoding))

    add("s1_a01_dup_unit", "two vehicles with the same UniqueName", lambda m: m["vehicles"].extend([veh("Dup", 0), veh("Dup", 1)]), "load refused or the second unit missing")

    def dup_obj(m):
        m["objectives"].append(mb.wait_seconds("Dup", "Boscali", 5))
        m["objectives"].append(mb.wait_seconds("Dup", "Boscali", 6))
    add("s1_a02_dup_objective", "two objectives with the same UniqueName", dup_obj, "load refused")

    def dup_out(m):
        m["outcomes"] += [mb.show_message("Dup", "a"), mb.show_message("Dup", "b")]
    add("s1_a03_dup_outcome", "two outcomes with the same UniqueName", dup_out, "load refused")

    def missing_outcome(m):
        m["objectives"][0]["Outcomes"] = ["NoSuchOutcome"]
    add("s1_a04_missing_outcome", "Mission Start names an outcome that does not exist", missing_outcome, "load refused or exception at start")

    def unknown_type(m):
        m["objectives"].append(mb.objective("Bogus", "Odd", "Boscali"))
    add("s1_a05_unknown_objective_type", "objective Type that does not exist", unknown_type, "load refused")

    def unknown_outcome(m):
        m["outcomes"].append({"Type": "Bogus", "UniqueName": "Odd"})
    add("s1_a06_unknown_outcome_type", "outcome Type that does not exist", unknown_outcome, "load refused")

    def no_start(m):
        m["objectives"] = []
    add("s1_a07_no_mission_start", "no Mission Start objective", no_start, "loads; the start fails or nothing happens")

    def ship_in_vehicles(m):
        u = mb.vehicle_unit("Destroyer1", "ShipAsVehicle", 1500, 3, 1500)
        m["vehicles"].append(u)
        m["vehicles"].append(veh("AfterIt", 0))
    add("s1_a08_ship_in_vehicles", "a ship key in vehicles, then a normal vehicle after it", ship_in_vehicles, "exception at spawn; the vehicle after it missing")

    def ship_supply(m):
        m["factions"][0]["supplies"].append({"UnitType": "Destroyer1", "Count": 1})
    add("s1_a09_ship_in_supplies", "a ship key in a faction's starting supply", ship_supply, "exception at load, or the entry ignored")

    def dup_airbase(m):
        m["airbases"] += [{"UniqueName": "Maris Airport", "faction": "Boscali", "IsOverride": True}, {"UniqueName": "Maris Airport", "faction": "Primeva", "IsOverride": True}]
    add("s1_a10_dup_airbase", "two entries for the same airbase", dup_airbase, "load refused or the last entry wins")

    def dangling_spawn(m):
        m["outcomes"].append(mb.spawn_unit("Sp", ["NoSuchUnit"]))
        m["objectives"][0]["Outcomes"] = ["Sp"]
    add("s1_a11_dangling_spawn", "a SpawnUnit outcome naming a unit that does not exist, fired by Mission Start", dangling_spawn, "exception when the outcome fires, or ignored")

    add("s1_a12_utf16", "a valid mission saved as UTF-16 (what PowerShell 5 writes by default)", lambda m: None, "load refused or garbled", encoding="utf-16")
    return out


OLD_VERSION = [  # Workshop items written by the editor in older formats: start them from the game's Workshop list
    ("Area 88", 2), ("Operation Rising Toilet Water 3", 4), ("01. So That Others May Live", 5),
]

PLAY_STEPS = [
    "Start the game once and leave it at the main menu. Open the mission list.",
    "Start each mission named s1_* in the order shown below, one at a time: start it, wait until you are in the cockpit or the spawn screen (or 5 s after the loading screen disappears), then exit to the mission list. If a mission does not start, or the game says it could not load it, just go on to the next. No notes needed.",
    "Then start these three Workshop missions the same way: " + "; ".join(f'"{t}" (JsonVersion {v})' for t, v in OLD_VERSION) + ".",
    "Quit the game and tell me 'done'. I read the log and the replays.",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    s = session.Session("session1", force=a.force)
    m, units = keep_mission()
    s.add("s1_00_keep", m, "do these omissions and unusual values load, and what coalition does the game give a Neutral / None / empty faction?",
          "loads; every unit spawns; Neutral/None/empty vehicles appear with some coalition or none", units=units)
    for name, text, mission, predict, enc in abort_missions():
        s.add(name, mission, text, predict, encoding=enc)
    s.finish(PLAY_STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:32} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
