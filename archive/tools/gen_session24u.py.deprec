"""Session 24u: a building the mission places itself, removed and not removed, with a vehicle control. Chunk HL-1 follow-up to session 24t.

Sessions 24r to 24t showed that a destroy objective on a built-in shelter completes at mission start. This mission asks whether a building the mission places completes only when it is removed.

    python tools/gen_session24u.py          # writes test_cases/session24u/ (plan and mission) and installs it in the game's Missions folder
    python tools/session.py run session24u --headless
    python tools/check_session.py session24u

Mission s24_a_placed, 120 s, the player aircraft unarmed and unattended:
  D_placed  CTRL_REMOVE, a munitions bunker the mission places, removed at 30 s
  D_stay    CTRL_STAY, a munitions bunker the mission places, never removed (must never complete)
  D_friend  FRIEND, an own-faction vehicle, removed at 45 s (control)
Each completion spawns a marker vehicle at a flat site.
"""
import os
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, Marks, player_idle


def placed_building(name, x, z, faction=B):
    """A munitions bunker the mission places itself (SavedBuilding, schema savedBuilding). Height from the terrain data."""
    import terrain
    h = terrain.height_at(MAP, x, z)
    if h is None:
        raise SystemExit(f"({x}, {z}) is outside the {MAP} terrain data")
    return {"type": "ammunitionBunker", "faction": faction, "UniqueName": name, "globalPosition": {"x": x, "y": h, "z": z},
            "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}}


def build():
    m = mb.new_mission("session 24u: a building the mission places, removed and not removed; a vehicle control")
    player_idle(m)
    m["aircraft"][0] = mb.aircraft_unit("Fighter1", "Player", -20000, 9000, 0, mb.loadout_for("Fighter1", armed=False), speed=150.0, player=True, rotation=mb.heading(90))
    k = Marks(m, 6)
    fx, fz = k.sites[k.i]
    k.i += 1
    m["vehicles"].append(mb.place_vehicle("MBT1", "FRIEND", fx, fz, MAP, faction=B))
    rx, rz = k.sites[k.i]
    k.i += 1
    sx, sz = k.sites[k.i]
    k.i += 1
    m.setdefault("buildings", []).append(placed_building("CTRL_REMOVE", rx, rz))
    m["buildings"].append(placed_building("CTRL_STAY", sx, sz))
    rows_out = [("D_placed", ["CTRL_REMOVE"], 30, "CTRL_REMOVE", "placed building, removed (control)"),
                ("D_stay", ["CTRL_STAY"], 60, None, "placed building, never removed (control)"),
                ("D_friend", ["FRIEND"], 45, "FRIEND", "own-faction vehicle (control)")]
    removed_rows = {"D_placed", "D_friend"}
    starts = ["W_end"] + [f"W{t}" for n, _, t, _, _ in rows_out if n in removed_rows] + [n for n, _, _, _, _ in rows_out]
    m["objectives"][0]["Outcomes"] = ["Start all"]
    m["outcomes"] += [mb.start_objective("Start all", starts), mb.end_game("End")]
    m["objectives"].append(mb.wait_seconds("W_end", B, 120, ["End"]))
    units = [{"name": "FRIEND", "type": "MBT1", "x": fx, "z": fz, "note": "own-faction vehicle (control)", "expect": "removed at 45 s; D_friend completes"},
             {"name": "CTRL_REMOVE", "type": "ammunitionBunker", "x": rx, "z": rz, "note": "placed building, removed", "expect": "removed at 30 s; D_placed completes"},
             {"name": "CTRL_STAY", "type": "ammunitionBunker", "x": sx, "z": sz, "note": "placed building, never removed", "expect": "no removal: D_stay never completes"}]
    for name, targets, t, removed, note in rows_out:
        if name in removed_rows:
            m["objectives"].append(mb.wait_seconds("W" + str(t), B, t, ["Rm " + name]))
            m["outcomes"].append(mb.remove_unit("Rm " + name, [removed]))
        m["objectives"].append(mb.destroy_units(name, B, targets, ["Sp " + name]))
        m["outcomes"].append(mb.spawn_unit("Sp " + name, ["M_" + name]))
        k.add("M_" + name, f"{name} completes when the {note} is handled", faction=B)
    return m, units


def main():
    s = session.Session("session24u", force="--force" in sys.argv)
    m, units = build()
    s.add("s24_a_placed", m, "does DestroyUnits complete for a building the mission places itself, when RemoveUnit removes it; does a placed building that is never removed complete at the start?",
          "D_placed 30 s; D_stay never; D_friend 45 s", units=units)
    plan = s.finish([])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units {len(e['units'])}")
    print("wrote " + os.path.join(s.folder, "plan.json"))


if __name__ == "__main__":
    main()
