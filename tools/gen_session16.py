"""Session 16 (headless): what triggers a carrier's replacement-aircraft launch (unk.relaunch-enemy)?

    python tools/gen_session16.py
    python tools/session.py run session16 --headless

Same carrier and aircraft as session 15: one armed, hooked Boscali Multirole1 lands on a FleetCarrier1 (about 138 s). Each mission then runs to 330 s.
  s16_a_enemy_vehicle  a stationary armed Primeva MBT1 is spawned at 160 s and stays for the rest of the run.
  s16_b_enemy_air      a Primeva Fighter1 is spawned at 160 s with an active Primeva ReachWaypoints objective (started at the same time) so that it is not ejected
                       at 18-21 s (ai.keepalive); the waypoints are a long loop around the carrier so the objective is not completed within the run.
  s16_c_control        the same mission with no enemy.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, ai, base, land_lines, player_idle, timers

SPAWN_S, END_S = 160, 330


def carrier_mission(text):
    m = base(text)
    player_idle(m)
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, MAP, rotation=mb.heading(90)))
    rx, rz = cx + 3000.0, cz - 750.0
    m["aircraft"].append(ai("Multirole1", "R1", rx, 1500.0, rz, mb.loadout_for("Multirole1", True, True)))
    units = [
        {"name": "CARRIER", "type": "FleetCarrier1", "x": cx, "z": cz, "note": "Boscali carrier", "expect": "present throughout"},
        {"name": "R1", "type": "Multirole1", "x": rx, "z": rz, "note": "armed, hooked Boscali aircraft",
         "expect": "lands about 138 s (session 15); then does a replacement appear on the deck, when?"},
    ]
    return m, units


def enemy_vehicle():
    m, units = carrier_mission("session 16a: does a stationary armed enemy vehicle spawned after a carrier landing trigger a relaunch?")
    ex, ez = land_lines(6)[3]   # the site session 7's E1 used
    e = mb.place_vehicle("MBT1", "E_tank", ex, ez, MAP, faction=P)
    e["holdPosition"] = True
    m["vehicles"].append(e)
    m["objectives"].append(mb.wait_seconds("W_enemy", B, SPAWN_S, ["Spawn enemy"]))
    m["outcomes"].append(mb.spawn_unit("Spawn enemy", ["E_tank"]))
    timers(m, END_S, ["W_enemy"])
    units.append({"name": "E_tank", "type": "MBT1", "x": ex, "z": ez, "note": "Primeva MBT1, holdPosition true, spawned at 160 s",
                  "expect": "appears at about 160 s and stays to the end"})
    return m, units


def enemy_air():
    m, units = carrier_mission("session 16b: does a persistent enemy aircraft spawned after a carrier landing trigger a relaunch?")
    ex, ez, ey = -18000.0, 8000.0, 6000.0
    m["aircraft"].append(ai("Fighter1", "E_air", ex, ey, ez, mb.loadout_for("Fighter1", True, False), faction=P, hdg=270, speed=150.0))
    loop = [(-38000.0, ey, 8000.0), (-20000.0, ey, 22000.0), (-38000.0, ey, -22000.0), (-20000.0, ey, 0.0)]
    m["objectives"].append(mb.reach_waypoints("O_keep", P, loop, 1000.0))
    m["objectives"].append(mb.wait_seconds("W_enemy", B, SPAWN_S, ["Spawn enemy", "Start keepalive"]))
    m["outcomes"] += [mb.spawn_unit("Spawn enemy", ["E_air"]), mb.start_objective("Start keepalive", ["O_keep"])]
    timers(m, END_S, ["W_enemy"])
    units.append({"name": "E_air", "type": "Fighter1", "x": ex, "z": ez, "note": "Primeva armed Fighter1 spawned at 160 s with an active Primeva ReachWaypoints objective",
                  "expect": "appears at about 160 s and stays airborne for at least 120 s (ejects at 18-21 s if the keepalive does not hold for Primeva)"})
    return m, units


def control():
    m, units = carrier_mission("session 16c: control, no enemy after the carrier landing")
    timers(m, END_S)
    return m, units


def main():
    s = session.Session("session16", force="--force" in sys.argv)
    for name, fn, q in (
        ("s16_a_enemy_vehicle", enemy_vehicle, "does a stationary armed enemy vehicle that appears after a carrier landing trigger a replacement launch?"),
        ("s16_b_enemy_air", enemy_air, "does an enemy aircraft that stays alive 120+ s after a carrier landing trigger a replacement launch?"),
        ("s16_c_control", control, "does the carrier launch a replacement with no enemy at all?"),
    ):
        mission, units = fn()
        s.add(name, mission, q, "record the landing time, any new aircraft on the deck (time, type, loadout) and the enemy's lifetime", units=units)
    s.finish(["Run: python tools/session.py run session16 --headless (about 17 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:22} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
