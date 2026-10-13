"""Session 21 (headless): what runway length does an AI aircraft need on an author-made airbase (unk.runway-length)?

    python tools/gen_session21.py
    python tools/session.py run session21 --headless

Four missions, one author-made airbase each (Boscali, one flat runway of 600, 900, 1,200 or 2,400 m on Heartland). An unarmed Fighter1, Multirole1 and CAS1 start 5 km east
of the runway end, 900 m up, heading west; the runway is the only airbase. 240 s. A type that comes to rest and is removed can use that length; one destroyed at about
19 s refuses it (as the short native strips refuse Fighter1 and Multirole1).
"""
import sys

import json
import os

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, ai, base, player_idle, timers

TYPES = ("Fighter1", "Multirole1", "CAS1")
LENGTHS = (600, 900, 1200, 2400)


def natives():
    with open(os.path.join(mb.ROOT, "registries", "airbases.json"), encoding="utf-8") as f:
        return [(a["center"]["x"], a["center"]["z"]) for a in json.load(f)["maps"][MAP]]


def flat_strip(length, avoid):
    """(x_start, x_end, z, ground height): the flattest land found (relief 6 m, else 10 m, else 15 m), 6 km from every point in avoid."""
    for relief in (6, 10, 15):
        for x in range(-28000, 20000, 500):
            for z in range(-28000, 28000, 500):
                if any(abs(x - a) < 6000 and abs(z - b) < 6000 for a, b in avoid):
                    continue
                hs = [terrain.height_at(MAP, x + d, z + dz) for d in range(0, length + 1, 100) for dz in (-60, 0, 60)]
                if all(h is not None for h in hs) and min(hs) > 30 and max(hs) - min(hs) < relief:
                    return x, x + length, z, sum(hs) / len(hs)
    raise RuntimeError("no flat strip of %d m" % length)


def mission(length, avoid):
    x0, x1, z, y = flat_strip(length, avoid)
    m = base(f"session 21: author-made runway of {length} m")
    player_idle(m)
    m["airbases"].append(mb.custom_airbase(f"S21 Strip {length}", B, (x0, z), (x1, z), y))
    units = []
    for i, t in enumerate(TYPES):
        az = z + (i - 1) * 400.0
        m["aircraft"].append(ai(t, "A_" + t, x1 + 5000.0, y + 900.0 + 40.0 * i, az, mb.loadout_for(t, False, False), hdg=270))
        units.append({"name": "A_" + t, "type": t, "x": x1 + 5000.0, "z": az, "note": f"5 km east of a {length} m author-made runway, the only airbase",
                      "expect": "comes to rest and is removed, or is destroyed at about 19 s"})
    timers(m, 240)
    return m, units, (x0, z)


def main():
    s = session.Session("session21", force="--force" in sys.argv)
    avoid = natives()
    for length in LENGTHS:
        m, units, site = mission(length, avoid)
        avoid.append(site)
        s.add(f"s21_{length}m", m, f"which aircraft types come to rest on an author-made {length} m runway?", "see EXPECTED", units=units)
    s.finish(["Run: python tools/session.py run session21 --headless (about 17 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:12} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
