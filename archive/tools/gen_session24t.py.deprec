"""Session 24t: built-in shelters by game name with NO removal at all. Chunk HL-1 follow-up to session 24s.

Session 24s removed the shelters by RemoveUnit and saw no completion at 30 s or 60 s, with markers at the start. This mission removes nothing for the shelter and missing-name objectives: if a marker still appears at about 1 s, the destroy completes at mission start.

Session 24s: built-in shelters referenced by game name, with a positive and a negative control. Chunk HL-1 follow-up.

Session 24r showed that the built-in shelter's destroy objective never completed (no completion marker at 60 s). This mission isolates it:

    python tools/gen_session24t.py          # writes test_cases/session24t/ (plan and mission) and installs it in the game's Missions folder
    python tools/session.py run session24t --headless
    python tools/check_session.py session24t

Mission s24_a_shelter, 120 s, the player aircraft unarmed and unattended (as in session 24r):
  D_shelter1    built-in shelter "<MAP_UNIT>++shelter1", no removal at any time
  D_shelter1_1  built-in shelter "<MAP_UNIT>++shelter1_1" (a second instance), no removal at any time
  D_friend      own-faction vehicle FRIEND, removed at 45 s (positive control: known to complete)
  D_missing     a name that does not exist in the game, no removal at any time (negative control)
Each completion spawns a marker vehicle at a flat site, so the replay shows which objective completed and when.
"""
import json
import os
import sys

import mission_builder as mb
import paths
import session
from sessionlib import B, MAP, Marks, player_idle

BUILTINS = os.path.join(paths.REPO, "candidates", "builtins", "game-buildings.json")
MISSING = "<MAP_UNIT>++shelter1_nonexistent"


def shelter_rows():
    """The built-in shelters on Terrain1 by game name (candidates/builtins/game-buildings.json): name and position of the first two."""
    with open(BUILTINS, encoding="utf-8") as f:
        rows = json.load(f)["maps"][MAP]["buildings"]
    picked = [r for r in rows if r["type"] == "shelter1"]
    names = {"<MAP_UNIT>++shelter1": None, "<MAP_UNIT>++shelter1_1": None}
    for r in picked:
        if r["map_unit_name"] in names:
            names[r["map_unit_name"]] = r
    if any(v is None for v in names.values()):
        raise SystemExit("the built-in shelters <MAP_UNIT>++shelter1 and ++shelter1_1 are not in the building list")
    return names


def build():
    m = mb.new_mission("session 24t: built-in shelters by game name, no removal")
    player_idle(m)
    m["aircraft"][0] = mb.aircraft_unit("Fighter1", "Player", -20000, 9000, 0, mb.loadout_for("Fighter1", armed=False), speed=150.0, player=True, rotation=mb.heading(90))
    k = Marks(m, 6)
    fx, fz = k.sites[k.i]
    k.i += 1
    m["vehicles"].append(mb.place_vehicle("MBT1", "FRIEND", fx, fz, MAP, faction=B))
    rows = shelter_rows()
    rows_out = [("D_shelter1", ["<MAP_UNIT>++shelter1"], 30, "<MAP_UNIT>++shelter1", "built-in shelter, game name"),
                ("D_shelter1_1", ["<MAP_UNIT>++shelter1_1"], 60, "<MAP_UNIT>++shelter1_1", "second built-in shelter, game name"),
                ("D_friend", ["FRIEND"], 45, "FRIEND", "own-faction vehicle (control)"),
                ("D_missing", [MISSING], 90, MISSING, "name that does not exist (negative control)")]
    removed_rows = {"D_friend"}
    starts = ["W_end"] + [f"W{t}" for n, _, t, _, _ in rows_out if n in removed_rows] + [n for n, _, _, _, _ in rows_out]
    m["objectives"][0]["Outcomes"] = ["Start all"]
    m["outcomes"] += [mb.start_objective("Start all", starts), mb.end_game("End")]
    m["objectives"].append(mb.wait_seconds("W_end", B, 120, ["End"]))
    units = [{"name": "FRIEND", "type": "MBT1", "x": fx, "z": fz, "note": "own-faction vehicle (control)", "expect": "removed at 45 s; D_friend completes"}]
    for name, targets, t, removed, note in rows_out:
        if name in removed_rows:
            m["objectives"].append(mb.wait_seconds("W" + str(t), B, t, ["Rm " + name]))
            m["outcomes"].append(mb.remove_unit("Rm " + name, [removed]))
        m["objectives"].append(mb.destroy_units(name, B, targets, ["Sp " + name]))
        m["outcomes"].append(mb.spawn_unit("Sp " + name, ["M_" + name]))
        k.add("M_" + name, f"{name} completes when the {note} is removed at {t} s", faction=B)
    for key, name in (("<MAP_UNIT>++shelter1", "D_shelter1"), ("<MAP_UNIT>++shelter1_1", "D_shelter1_1")):
        r = rows[key]
        units.append({"name": key, "type": r["type"], "x": r["position"]["x"], "z": r["position"]["z"], "note": "built-in shelter, game name", "expect": "no removal: completes at start only if the built-in name counts as destroyed"})
    units.append({"name": MISSING, "type": None, "note": "name that does not exist (negative control)", "expect": "no removal: never completes"})
    return m, units


def main():
    s = session.Session("session24t", force="--force" in sys.argv)
    m, units = build()
    s.add("s24_a_shelter", m, "does DestroyUnits complete for a built-in shelter named by its game name (<MAP_UNIT>++shelter1 and ++shelter1_1) when RemoveUnit removes it; does a friendly-vehicle control complete; does a name that does not exist complete?",
          "D_friend 45 s; D_shelter1 30 s and D_shelter1_1 60 s only if the game name resolves; D_missing never", units=units)
    plan = s.finish([])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units {len(e['units'])}")
    print(f"wrote {s.folder}" + chr(92) + "plan.json")


if __name__ == "__main__":
    main()
