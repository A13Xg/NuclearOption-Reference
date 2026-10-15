"""Session 23 (headless, not yet run): what does the game assume for fields omitted from a unit (unk.omitted-defaults)?

    python tools/gen_session23.py
    python tools/session.py run session23 --headless

One mission, 120 s: MBT1 with holdPosition or waypoints omitted next to the written defaults (with and without three waypoints), and a Boscali APC with its CaptureStrength and
CaptureDefense omitted beside K92 Highway Strip (a Primeva airbase, capture defense 1): a marker is spawned when the capture completes. Markers sit on sites of their own.
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, P, Marks, base, center_of, land_lines, native_entry, player_idle, timers, wp

KEYS = ("K92 Highway Strip",)


def airbase_with_apc(m, k, key, name, defense=1.0, capturable=True, apc=True, strip=()):
    c = center_of(MAP, key)
    e = native_entry(key, P, c, defense=defense, rng=1500.0)
    e["Capturable"] = capturable
    m["airbases"].append(e)
    if not apc:
        return c
    x, z = c["x"] + 200, c["z"] + 300
    u = mb.vehicle_unit("6x6_1_APC", name, x, terrain.height_at(MAP, x, z) + 3, z)
    for f in strip:
        del u[f]
    u["holdPosition"] = True
    m["vehicles"].append(u)
    k.units.append({"name": name, "type": "6x6_1_APC", "x": x, "z": z, "note": "Boscali APC beside " + key, "expect": "captures it unless the airbase refuses"})
    return c


def capture_objective(m, k, obj, key, marker, expect, order="CompleteAll"):
    k.add(marker, expect)
    m["objectives"].append(mb.capture_airbase(obj, B, [key], ["Sp " + obj], order))
    m["outcomes"].append(mb.spawn_unit("Sp " + obj, [marker]))
    return obj


def omitted():
    m = base("session 20d: fields omitted from a unit")
    player_idle(m)
    L = land_lines(8)
    k = Marks(m, 8)
    k.i = 6   # markers on the last two sites, away from the test vehicles on the first five
    cases = (("V_hold_omit_wp", "holdPosition", True, True), ("V_hold_false_wp", None, False, True), ("V_hold_omit_nowp", "holdPosition", True, False),
             ("V_hold_false_nowp", None, False, False), ("V_wpkey_omit", "waypoints", False, True))
    for i, (name, omit, hold, with_wp) in enumerate(cases):
        x, z = L[i]
        h = terrain.height_at(MAP, x, z)
        u = mb.vehicle_unit("MBT1", name, x, h + 3, z)
        u["holdPosition"] = hold
        u["waypoints"] = [wp(x + d, z, terrain.height_at(MAP, x + d, z) + 1, "Unit Spawn") for d in (500, 1000, 1500)] if with_wp else []
        if omit:
            del u[omit]
        m["vehicles"].append(u)
        k.units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": ("key omitted: " + omit if omit else "written: holdPosition false") + (", three waypoints" if with_wp else ", no waypoints"),
                        "expect": "unknown: drives or stays"})
    airbase_with_apc(m, k, KEYS[0], "APC_omit", strip=("CaptureStrength", "CaptureDefense"))
    capture_objective(m, k, "C_omit", KEYS[0], "M_omit", "APC with CaptureStrength and CaptureDefense omitted: captures at about 3 s as the default APC did, or not")
    timers(m, 120, ["C_omit"])
    return m, k.units


def main():
    s = session.Session("session23", force="--force" in sys.argv)
    m, units = omitted()
    s.add("s23_omitted", m, "what do vehicles do with holdPosition or waypoints omitted, and does an APC with its capture fields omitted capture?", "see EXPECTED", units=units)
    s.finish(["Run: python tools/session.py run session23 --headless (about 2.5 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
