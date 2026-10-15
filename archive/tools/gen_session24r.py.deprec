"""Session 24r: rerun of the keep mission of session 24 (chunk HL-1), with the player aircraft unarmed.

The player is unattended and needs no weapons; session 24 ended in Defeat at about 27 s with its armed Fighter1 in the fight, so the destroy objectives after 27 s were never reached. Everything else is session 24's keep mission.

Original session 24 description, chunk HL-1: which kinds of unit does DestroyUnits accept, can a built-in building be named, does a friendly target count, does a hidden objective that nothing starts change anything, and does a duplicate name stop the load?

    python tools/gen_session24r.py          # writes test_cases/session24r/ (plan and mission) and installs it in the game's Missions folder
    python tools/session.py run session24r --headless
    python tools/check_session.py session24r

Keep mission s24_a_targets (300 s, Terrain1). Each DestroyUnits starts at Mission Start. Its target is removed by a RemoveUnit at a known time:
  D_air     enemy Fighter1 (aircraft), removed at 20 s
  D_ship    enemy Frigate1 (ship), removed at 40 s
  D_bld     a built-in shelter, named by its game name <MAP_UNIT>++..., removed at 60 s
  D_friend  a Boscali vehicle (own faction), removed at 80 s
  D_stay    enemy vehicle that is never removed (control: must not complete)
  D_hidden  Hidden objective with no outcomes that nothing starts, aimed at an enemy vehicle that is never removed (control: no effect)
Each completion spawns a marker vehicle at a flat site, so the replay shows which objective completed and when.
"""
import json
import os
import sys

import mission_builder as mb
import paths
import session
import terrain
from sessionlib import B, MAP, P, Marks, ai, player_idle

BUILTINS = os.path.join(paths.REPO, "candidates", "builtins", "game-buildings.json")


def shelter_row():
    """The first built-in shelter on Terrain1 as the game has it (candidates/builtins/game-buildings.json): game name and position."""
    with open(BUILTINS, encoding="utf-8") as f:
        rows = json.load(f)["maps"][MAP]["buildings"]
    return next(r for r in rows if r["type"] == "shelter1")


def open_water_site(clear=100.0):
    for x, z in ((0, 0), (-3000, 3000), (3000, -3000), (0, -8000), (-40000, 0)):
        if terrain.is_open_water(MAP, x, z, clear):
            return x, z
    raise SystemExit("no open-water site found for the ship; choose another")


def keep_mission():
    m = mb.new_mission("session 24 HL-1: DestroyUnits kinds, built-in name, friendly target, hidden control")
    player_idle(m)
    k = Marks(m, 12)
    loadout = mb.loadout_for("Fighter1", armed=False)
    # target: enemy aircraft
    m["aircraft"].append(ai("Fighter1", "TGT_AIR", -12000, 3000, -6000, loadout, faction=P))
    # target: enemy ship on open water
    sx, sz = open_water_site()
    m["ships"].append(mb.place_ship("Frigate1", "TGT_SHIP", sx, sz, map_name=MAP, faction=P))
    # target: own-faction vehicle that the mission removes
    fx, fz = k.sites[k.i]
    k.i += 1
    m["vehicles"].append(mb.place_vehicle("MBT1", "FRIEND", fx, fz, MAP, faction=B))
    # target: enemy vehicle that is never removed (control)
    sx2, sz2 = k.sites[k.i]
    k.i += 1
    m["vehicles"].append(mb.place_vehicle("MBT1", "TGT_STAY", sx2, sz2, MAP, faction=P))
    # target: enemy vehicle for the hidden, never-started objective (control)
    hx, hz = k.sites[k.i]
    k.i += 1
    m["vehicles"].append(mb.place_vehicle("MBT1", "TGT_HID", hx, hz, MAP, faction=P))

    # target: the built-in shelter, named by the game (it is not in the mission file)
    shelter = shelter_row()
    built_in = shelter["map_unit_name"]

    m["objectives"][0]["Outcomes"] = ["Start all"]
    starts = ["W_end", "W20", "W40", "W60", "W80", "D_air", "D_ship", "D_bld", "D_friend", "D_stay"]
    m["outcomes"] += [mb.start_objective("Start all", starts), mb.end_game("End")]
    m["objectives"].append(mb.wait_seconds("W_end", B, 300, ["End"]))

    rows = [("D_air", ["TGT_AIR"], 20, "TGT_AIR", "enemy Fighter1 (aircraft)"),
            ("D_ship", ["TGT_SHIP"], 40, "TGT_SHIP", "enemy Frigate1 (ship)"),
            ("D_bld", [built_in], 60, built_in, "built-in shelter, game name"),
            ("D_friend", ["FRIEND"], 80, "FRIEND", "own-faction vehicle")]
    units = [{"name": "TGT_STAY", "type": "MBT1", "x": sx2, "z": sz2, "note": "enemy vehicle never removed (control)", "expect": "D_stay never completes"},
             {"name": "TGT_HID", "type": "MBT1", "x": hx, "z": hz, "note": "enemy vehicle for the hidden objective (control)", "expect": "no effect on any other objective"},
             ]
    for name, targets, t, removed, note in rows:
        m["objectives"].append(mb.wait_seconds("W" + str(t), B, t, ["Rm " + name]))
        m["outcomes"].append(mb.remove_unit("Rm " + name, targets[:1] if name != "D_bld" else [built_in]))
        m["objectives"].append(mb.destroy_units(name, B, targets, ["Sp " + name]))
        m["outcomes"].append(mb.spawn_unit("Sp " + name, ["M_" + name]))
        k.add("M_" + name, f"{name} completes when the {note} is removed at {t} s", faction=B)
        pos = {"TGT_AIR": (-12000, -6000), "TGT_SHIP": (sx, sz), "FRIEND": (fx, fz), built_in: (shelter["position"]["x"], shelter["position"]["z"])}[removed]
        typ = {"TGT_AIR": "Fighter1", "TGT_SHIP": "Frigate1", "FRIEND": "MBT1"}.get(removed, shelter["type"])
        units.append({"name": removed, "type": typ, "x": pos[0], "z": pos[1], "note": note, "expect": f"removed at {t} s"})
    # the stay target's objective never fires (no removal); the hidden one is never started and has no outcome
    m["objectives"].append(mb.destroy_units("D_stay", B, ["TGT_STAY"], ["Sp D_stay"]))
    m["outcomes"].append(mb.spawn_unit("Sp D_stay", ["M_D_stay"]))
    k.add("M_D_stay", "control: must never appear (the target is never removed)", faction=B)
    hidden = mb.destroy_units("D_hidden", B, ["TGT_HID"], [])
    hidden["Hidden"] = True
    m["objectives"].append(hidden)
    return m, units + k.units


def duplicate_mission():
    m = mb.new_mission("session 24 HL-1 b: a duplicate UniqueName across lists")
    player_idle(m)
    x, z = Marks(m, 1).sites[0]
    m["vehicles"].append(mb.place_vehicle("MBT1", "SAME", x, z, MAP, faction=B))
    m["aircraft"].append(ai("Fighter1", "SAME", -12000, 3000, -6000, mb.loadout_for("Fighter1", armed=False), faction=B))
    m["objectives"][0]["Outcomes"] = ["Start"]
    m["outcomes"] += [mb.start_objective("Start", ["D_same", "W_end"]), mb.end_game("End")]
    m["objectives"] += [mb.destroy_units("D_same", B, ["SAME"], []), mb.wait_seconds("W_end", B, 60, ["End"])]
    return m


def main():
    s = session.Session("session24r", force="--force" in sys.argv)
    m, units = keep_mission()
    m["aircraft"][0] = mb.aircraft_unit("Fighter1", "Player", -20000, 9000, 0, mb.loadout_for("Fighter1", armed=False), speed=150.0, player=True, rotation=mb.heading(90))
    s.add("s24_a_targets", m, "does DestroyUnits complete for an aircraft, a ship, a built-in building (named by the game) and an own-faction vehicle when each is removed; does a never-removed target and a hidden never-started objective change anything?",
          "D_air 20 s, D_ship 40 s, D_bld 60 s, D_friend 80 s; D_stay and the hidden objective never; no other effect", units=units)
    plan = s.finish([])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units {len(e['units'])}")
    print("wrote", os.path.join(s.folder, "plan.json"))


if __name__ == "__main__":
    main()
