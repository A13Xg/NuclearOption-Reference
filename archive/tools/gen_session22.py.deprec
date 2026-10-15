"""Session 22 (headless): which aircraft types use Sandrift, Vigil Cay Naval, Agrapol and North Boscali airbases (unk.airbase-types-other)?

    python tools/gen_session22.py
    python tools/session.py run session22 --headless

Same method as session 13: one native airbase given to Boscali per mission, eleven unarmed aircraft of different types 5 km west of it (heading east, 600 m apart in z).
300 s (North Boscali was still rolling at 200 s in the Fighter1 run). A type that comes to rest and is removed can use the airbase; one destroyed at about 18 s cannot.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, ai, base, center_of, player_idle, timers

TYPES = ("AttackHelo1", "CAS1", "COIN", "Darkreach", "EW1", "FastBomber1", "Multirole1", "QuadVTOL1", "SmallFighter1", "VTOLTrainer1", "trainer")
HELIS = ("AttackHelo1", "QuadVTOL1", "VTOLTrainer1")
BASES = (("Sandrift Airbase", "s22_a_sandrift"), ("Vigil Cay Naval Airbase", "s22_b_vigil"), ("Agrapol Airbase", "s22_c_agrapol"), ("North Boscali Airbase", "s22_d_north"))


def mission(key):
    m = base("session 22: aircraft types at " + key)
    player_idle(m)
    c = center_of(MAP, key)
    m["airbases"].append(mb.airbase_entry(key, B))
    units = []
    for i, t in enumerate(TYPES):
        x, z = c["x"] - 5000.0, c["z"] + (i - 5) * 600.0
        spd = 60.0 if t in HELIS else 150.0
        m["aircraft"].append(ai(t, "A_" + t, x, c["y"] + 900.0 + 40.0 * i, z, mb.loadout_for(t, False, False), hdg=90, speed=spd))
        units.append({"name": "A_" + t, "type": t, "x": x, "z": z, "note": "5 km west of " + key + ", the only airbase given to Boscali", "expect": "comes to rest and is removed, or is destroyed at about 18 s"})
    timers(m, 300)
    return m, units


def main():
    s = session.Session("session22", force="--force" in sys.argv)
    for key, name in BASES:
        m, u = mission(key)
        s.add(name, m, "which aircraft types come to rest at " + key + " when it is the only airbase?", "see EXPECTED", units=u)
    s.finish(["Run: python tools/session.py run session22 --headless (about 21 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
