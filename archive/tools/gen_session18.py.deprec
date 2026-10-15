"""Session 18 (headless): does SpawnUnit work for a ship and a container (unk.spawn-ships)?

    python tools/gen_session18.py
    python tools/session.py run session18 --headless

One mission: a Boscali Destroyer1 and a FuelContainer1 exist in the mission but not at the start; a timer at 20 s fires one SpawnUnit outcome naming both. The mission ends
at 60 s. The replay shows the ship (appearance time and whether it sails); it does not record containers, so the container is judged by the log only.
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, base, land_sites, player_idle, timers, water_lines


def spawn_mission():
    m = base("session 18: SpawnUnit for a ship and a container")
    player_idle(m)
    wx, wz = water_lines(MAP, 1)[0]
    ship = mb.place_ship("Destroyer1", "S1", wx, wz, MAP)
    m["ships"].append(ship)
    cx, cz = land_sites(1)[0]
    cont = mb.container_unit("FuelContainer1", "C1", cx, terrain.height_at(MAP, cx, cz) + 1.0, cz)
    m["containers"].append(cont)
    m["objectives"].append(mb.wait_seconds("W_spawn", B, 20, ["Spawn ship and container"]))
    m["outcomes"].append(mb.spawn_unit("Spawn ship and container", ["S1", "C1"]))
    timers(m, 60, ["W_spawn"])
    units = [{"name": "S1", "type": "Destroyer1", "x": wx, "z": wz, "note": "Boscali ship named in a SpawnUnit outcome", "expect": "appears at about 21 s if SpawnUnit works for ships"},
             {"name": "C1", "type": "FuelContainer1", "x": cx, "z": cz, "note": "container named in the same outcome (not recorded in replays)", "expect": "judged by the log: no exception"}]
    return m, units


def main():
    s = session.Session("session18", force="--force" in sys.argv)
    m, units = spawn_mission()
    s.add("s18_a_spawn_ship_container", m, "does SpawnUnit work for a ship and a container?", "the ship appears at about 21 s; the container cannot be seen in the replay", units=units)
    s.finish(["Run: python tools/session.py run session18 --headless (about 1.5 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:28} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
