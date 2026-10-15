"""Session 17 (headless): can a carrier launch be triggered on purpose (unk.relaunch-enemy)?

    python tools/gen_session17.py
    python tools/session.py run session17 --headless

Sessions 7 and 9 saw a new aircraft 8.7-8.8 s after a second hooked aircraft landed with an enemy tank present; sessions 8 (two landings, no enemy) and 15, 16
(one landing) saw none. Same carrier and Multirole1 as session 16; the tank is spawned by a timer at 60 s, before any landing.
  s17_a_two_landings  tank (spawned 60 s) and two landings (aircraft starting 3 km and 9 km out). Predicted: a new aircraft about 9 s after the second landing.
  s17_b_one_landing   tank (spawned 60 s) and one landing. Predicted: no launch if the second landing is the trigger; a launch some 50 s after the landing
                      if it is a turnaround.
  s17_c_deck_spawn    no enemy, no landing: a hooked Multirole1 is named in a SpawnUnit outcome at 60 s and placed on the deck. Abort candidate: ground placement
                      is unverified (unk.ground-start). Read whether it appears, stays, takes off or falls into the sea.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, ai, base, land_lines, player_idle, timers

SPAWN_S, END_S = 60, 330
CX, CZ = -38000.0, -5000.0


def carrier_mission(text, distances_km):
    m = base(text)
    player_idle(m)
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", CX, CZ, MAP, rotation=mb.heading(90)))
    units = [{"name": "CARRIER", "type": "FleetCarrier1", "x": CX, "z": CZ, "note": "Boscali carrier", "expect": "present throughout"}]
    for i, d in enumerate(distances_km):
        name = f"R{i + 1}_{d}km"
        x, z = CX + d * 1000.0, CZ - 750.0
        m["aircraft"].append(ai("Multirole1", name, x, 1500.0 + 60 * i, z, mb.loadout_for("Multirole1", True, True)))
        units.append({"name": name, "type": "Multirole1", "x": x, "z": z, "note": f"armed, hooked Boscali aircraft {d} km east of the carrier",
                      "expect": "lands on the carrier (138-170 s for the 3 km one)"})
    return m, units


def with_tank(m, units):
    ex, ez = land_lines(6)[3]   # the site sessions 7 and 16 used
    e = mb.place_vehicle("MBT1", "E_tank", ex, ez, MAP, faction=P)
    e["holdPosition"] = True
    m["vehicles"].append(e)
    m["objectives"].append(mb.wait_seconds("W_enemy", B, SPAWN_S, ["Spawn enemy"]))
    m["outcomes"].append(mb.spawn_unit("Spawn enemy", ["E_tank"]))
    timers(m, END_S, ["W_enemy"])
    units.append({"name": "E_tank", "type": "MBT1", "x": ex, "z": ez, "note": "Primeva MBT1, holdPosition true, spawned at 60 s", "expect": "appears at about 61 s"})


def two_landings():
    m, units = carrier_mission("session 17a: enemy tank present and two carrier landings", (3, 9))
    with_tank(m, units)
    return m, units


def one_landing():
    m, units = carrier_mission("session 17b: enemy tank present and one carrier landing", (3,))
    with_tank(m, units)
    return m, units


def deck_spawn():
    m = base("session 17c: an aircraft spawned on the carrier deck at 60 s")
    player_idle(m)
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", CX, CZ, MAP, rotation=mb.heading(90)))
    dx, dz = CX - 67.0, CZ - 19.0   # where the relaunched aircraft of sessions 7 and 9 first appeared; landed aircraft rest at 18-19 m
    m["aircraft"].append(ai("Multirole1", "D1", dx, 19.0, dz, mb.loadout_for("Multirole1", True, True), hdg=90, speed=0.0))
    m["objectives"].append(mb.wait_seconds("W_spawn", B, SPAWN_S, ["Spawn deck aircraft"]))
    m["outcomes"].append(mb.spawn_unit("Spawn deck aircraft", ["D1"]))
    timers(m, 200, ["W_spawn"])
    units = [{"name": "CARRIER", "type": "FleetCarrier1", "x": CX, "z": CZ, "note": "Boscali carrier", "expect": "present throughout"},
             {"name": "D1", "type": "Multirole1", "x": dx, "z": dz, "note": "armed, hooked Boscali aircraft named in a SpawnUnit outcome, placed at the deck position of the relaunched aircraft, 19 m (the deck height of landed aircraft)",
              "expect": "appears at about 61 s; unknown whether it stays, takes off, or falls"}]
    return m, units


def main():
    s = session.Session("session17", force="--force" in sys.argv)
    for name, fn, q, pred in (
        ("s17_a_two_landings", two_landings, "with an enemy tank present, does a second carrier landing launch a new aircraft?",
         "a new aircraft about 9 s after the second landing"),
        ("s17_b_one_landing", one_landing, "with an enemy tank present, does a single carrier landing launch a new aircraft (a turnaround)?",
         "no launch if the second landing is the trigger"),
        ("s17_c_deck_spawn", deck_spawn, "does an aircraft spawned on the carrier deck by a timer appear and launch?", "appears at 61 s; the rest is unknown"),
    ):
        mission, units = fn()
        s.add(name, mission, q, pred, units=units)
    s.finish(["Run: python tools/session.py run session17 --headless (about 15 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:20} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
