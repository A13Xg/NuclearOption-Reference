"""Session 13 (headless): which aircraft types can use K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation (Fighter1 could not).

    python tools/gen_session13.py
    python tools/headless.py --session session13
    python tools/check_session.py session13 --log <archive>/headless-logs/NAME.log ...

Each mission gives ONE of the three airbases to Boscali and places eleven unarmed aircraft of different types 5 km west of it (heading east, 600 m apart in z); 240 s.
A type that comes to rest and is removed can use the airbase; one that is destroyed at about 18 s cannot.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, ai, base, center_of, player_idle, timers

TYPES = ("AttackHelo1", "CAS1", "COIN", "Darkreach", "EW1", "FastBomber1", "Multirole1", "QuadVTOL1", "SmallFighter1", "VTOLTrainer1", "trainer")
HELIS = ("AttackHelo1", "QuadVTOL1", "VTOLTrainer1")


def mission(key):
    m = base("session 13: aircraft types at " + key)
    player_idle(m)
    c = center_of(MAP, key)
    m["airbases"].append(mb.airbase_entry(key, B))
    units = []
    for i, t in enumerate(TYPES):
        x, z = c["x"] - 5000.0, c["z"] + (i - 5) * 600.0
        spd = 60.0 if t in HELIS else 150.0
        m["aircraft"].append(ai(t, "A_" + t, x, c["y"] + 900.0 + 40.0 * i, z, mb.loadout_for(t, False, False), hdg=90, speed=spd))
        units.append({"name": "A_" + t, "type": t, "x": x, "z": z, "note": "5 km west of " + key + ", the only airbase given to Boscali", "expect": "comes to rest and is removed, or is destroyed at about 18 s"})
    timers(m, 240)
    return m, units


STEPS = ["Close the game, then run: python tools/headless.py --session session13 (about 13 minutes), hands off the keyboard."]


def main():
    s = session.Session("session13", force="--force" in sys.argv)
    for key, name in (("K92 Highway Strip", "s13_a_k92"), ("Dustbowl Highway Strip", "s13_b_dustbowl"), ("South Boscali General Aviation", "s13_c_south")):
        m, u = mission(key)
        s.add(name, m, "which aircraft types come to rest at " + key + " when it is the only airbase?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
