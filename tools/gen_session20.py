"""Session 20 (headless): CaptureAirbase orders and capture defense, ModifyAirbase capturable / captureDefense.

    python tools/gen_session20.py
    python tools/session.py run session20 --headless

Capture is read from marker vehicles spawned by each CaptureAirbase objective (the replay shows when) and from the 'TOTAL CAPTURE' lines of the log.
  s20_a_any_all   K92 and Dustbowl given to Primeva, ONE Boscali APC beside K92 only: CaptureAirbase CompleteAny against CompleteAll (60 s).
  s20_b_defense   K92, Dustbowl and South Boscali with capture defense 1, 10 and 50, one APC beside each (240 s): how long each capture takes.
  s20_c_modify    ModifyAirbase capturable false at 1 s (K92), ModifyAirbase captureDefense 50 at 1 s (Dustbowl), an entry with Capturable false (South Boscali); an APC beside
                  each, defense 1 otherwise (240 s).
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, P, Marks, base, center_of, land_lines, native_entry, player_idle, timers, wp

KEYS = ("K92 Highway Strip", "Dustbowl Highway Strip", "South Boscali General Aviation")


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


def any_all():
    m = base("session 20a: CaptureAirbase CompleteAny against CompleteAll with one APC")
    player_idle(m)
    k = Marks(m, 6)
    for key, name in ((KEYS[0], "APC_K92"), (KEYS[1], None)):
        airbase_with_apc(m, k, key, name, apc=name is not None)
    k.add("M_Any", "CompleteAny over [K92, Dustbowl]: completes when K92 is captured (about 3 s)")
    k.add("M_All", "CompleteAll over [K92, Dustbowl]: never, Dustbowl has no APC")
    m["objectives"] += [mb.capture_airbase("C_Any", B, list(KEYS[:2]), ["Sp C_Any"], "CompleteAny"), mb.capture_airbase("C_All", B, list(KEYS[:2]), ["Sp C_All"], "CompleteAll")]
    m["outcomes"] += [mb.spawn_unit("Sp C_Any", ["M_Any"]), mb.spawn_unit("Sp C_All", ["M_All"])]
    timers(m, 60, ["C_Any", "C_All"])
    return m, k.units


def defense():
    m = base("session 20b: capture defense 1, 10 and 50 with one APC each")
    player_idle(m)
    k = Marks(m, 6)
    starts = []
    for key, name, d in zip(KEYS, ("APC_1", "APC_10", "APC_50"), (1.0, 10.0, 50.0)):
        airbase_with_apc(m, k, key, name, defense=d)
        starts.append(capture_objective(m, k, f"C_{int(d)}", key, f"M_{int(d)}", f"{key} with capture defense {d:g}: the marker time is the capture time"))
    timers(m, 240, starts)
    return m, k.units


def modify():
    m = base("session 20c: ModifyAirbase capturable and captureDefense, and a non-capturable entry")
    player_idle(m)
    k = Marks(m, 6)
    starts = []
    airbase_with_apc(m, k, KEYS[0], "APC_K92")
    airbase_with_apc(m, k, KEYS[1], "APC_Dust")
    airbase_with_apc(m, k, KEYS[2], "APC_South", capturable=False)
    for key, obj, mk, ex in ((KEYS[0], "C_K92", "M_K92", "ModifyAirbase capturable false at 1 s: never captured if the field is honoured (3 s otherwise)"),
                             (KEYS[1], "C_Dust", "M_Dust", "ModifyAirbase captureDefense 50 at 1 s: later than 3 s if honoured (compare s20_b_defense)"),
                             (KEYS[2], "C_South", "M_South", "entry with Capturable false: never captured if honoured")):
        starts.append(capture_objective(m, k, obj, key, mk, ex))
    m["objectives"].append(mb.wait_seconds("W_mod", B, 1, ["No capture K92", "Defense Dust"]))
    m["outcomes"] += [mb.modify_airbase("No capture K92", KEYS[0], capturable=False), mb.modify_airbase("Defense Dust", KEYS[1], capture_defense=50.0)]
    timers(m, 240, starts + ["W_mod"])
    return m, k.units


def main():
    s = session.Session("session20", force="--force" in sys.argv)
    for name, fn, q in (("s20_a_any_all", any_all, "does CaptureAirbase CompleteAny differ from CompleteAll with one APC for two airbases?"),
                        ("s20_b_defense", defense, "what does capture defense 1, 10 and 50 do to the time to capture?"),
                        ("s20_c_modify", modify, "do ModifyAirbase capturable false and captureDefense 50, and a non-capturable entry, change capture?")):
        m, units = fn()
        s.add(name, m, q, "see EXPECTED", units=units)
    s.finish(["Run: python tools/session.py run session20 --headless (about 9 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
