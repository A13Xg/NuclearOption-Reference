"""Session 15: does an enemy aircraft trigger a carrier's replacement-aircraft launch?

    python tools/gen_session15.py
    python tools/session.py run session15 --headless --keep

The carrier is tested with one hooked Multirole1 that lands before a Primeva
Fighter1 is spawned at 250 s. The game runs through 320 s to observe a launch.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, ai, base, player_idle, timers


def enemy_air_relaunch():
    m = base("session 15: does a newly appearing enemy aircraft trigger a carrier replacement launch?")
    player_idle(m)
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, MAP, rotation=mb.heading(90)))
    rx, rz = cx + 3000.0, cz - 750.0
    m["aircraft"].append(ai("Multirole1", "R1", rx, 1500.0, rz, mb.loadout_for("Multirole1", True, True)))

    # The hostile aircraft is in the mission roster but does not exist until
    # the timed SpawnUnit outcome, leaving the carrier without enemies first.
    ex, ez = -18000.0, 5000.0
    m["aircraft"].append(ai("Fighter1", "E_air", ex, 6000.0, ez,
                            mb.loadout_for("Fighter1", True, False), faction=P, hdg=270))
    m["objectives"].append(mb.wait_seconds("W_enemy", B, 250, ["Spawn enemy aircraft"]))
    m["outcomes"].append(mb.spawn_unit("Spawn enemy aircraft", ["E_air"]))
    timers(m, 320, ["W_enemy"])

    units = [
        {"name": "CARRIER", "type": "FleetCarrier1", "x": cx, "z": cz,
         "note": "Boscali carrier", "expect": "present throughout"},
        {"name": "R1", "type": "Multirole1", "x": rx, "z": rz,
         "note": "armed, hooked Boscali aircraft; should land before the enemy appears",
         "expect": "lands about 140-170 s; note any replacement aircraft appearing on deck"},
        {"name": "E_air", "type": "Fighter1", "x": ex, "z": ez,
         "note": "Primeva Fighter1 spawned at 250 s; no hostile unit exists earlier",
         "expect": "appears around 250 s"},
    ]
    return m, units


def main():
    s = session.Session("session15", force="--force" in sys.argv)
    mission, units = enemy_air_relaunch()
    s.add("s15_a_enemy_air_relaunch", mission,
          "does a newly appearing enemy aircraft trigger a carrier replacement-aircraft launch?",
          "the carrier should launch only if aircraft can trigger its enemy response; record launch time, type, and payload evidence",
          units=units)
    s.finish(["Start the headless mission and leave all controls untouched; it ends at 320 s."])
    for entry in s.entries:
        v = entry["validator"]
        print(f"{entry['mission']}: schema errors {v['schema_errors']}, rule failures {v['rule_failures']}, warnings {v['warnings']}")


if __name__ == "__main__":
    main()
