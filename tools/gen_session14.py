"""Session 14 (headless): test whether active Boscali objectives keep an armed AI Fighter1 airborne without a Boscali airbase.

    python tools/gen_session14.py
    python tools/headless.py session14
    python tools/check_session.py session14

One ReachWaypoints control and one mission each for DestroyUnits, CaptureAirbase and ReachUnits. Each runs for 60 s, beyond the usual 18-21 s ejection
window. The only native airbase listed is K92 for Primeva; Fighter1 starts 5 km west of it. Targets for unit objectives are distant to keep them active
during the initial ejection window.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, ai, base, center_of, flat_near, player_idle, timers


END_SECONDS = 60
BASE = "K92 Highway Strip"


def mission(kind):
    m = base("session 14: keepalive with " + kind)
    player_idle(m)
    c = center_of(MAP, BASE)
    m["airbases"].append(mb.airbase_entry(BASE, P))
    x, z = c["x"] - 5000.0, c["z"]
    m["aircraft"].append(ai("Fighter1", "F1", x, c["y"] + 900.0, z, mb.loadout_for("Fighter1", True), hdg=90, speed=150.0))
    units = [{"name": "F1", "type": "Fighter1", "x": x, "z": z, "note": "armed Boscali AI Fighter1, no friendly airbase", "expect": "stays airborne past 21 s while its objective is active"}]

    if kind == "ReachWaypoints":
        m["objectives"].append(mb.reach_waypoints("O_ReachWaypoints", B, [(x + 25000, c["y"] + 900, z)], 1500.0))
        active = "O_ReachWaypoints"
    elif kind in ("DestroyUnits", "ReachUnits"):
        tx, tz = flat_near(x - 30000.0, z - 15000.0)
        m["vehicles"].append(mb.place_vehicle("MBT1", "E_target", tx, tz, MAP, faction=P))
        units.append({"name": "E_target", "type": "MBT1", "x": tx, "z": tz, "note": "distant Primeva target; objective remains active through the 21 s check"})
        if kind == "DestroyUnits":
            m["objectives"].append(mb.destroy_units("O_DestroyUnits", B, ["E_target"]))
            active = "O_DestroyUnits"
        else:
            m["objectives"].append(mb.reach_units("O_ReachUnits", B, ["E_target"], range_m=1000.0))
            active = "O_ReachUnits"
    elif kind == "CaptureAirbase":
        m["objectives"].append(mb.capture_airbase("O_CaptureAirbase", B, [BASE]))
        active = "O_CaptureAirbase"
    else:
        raise ValueError(kind)

    timers(m, END_SECONDS, [active])
    return m, units


CASES = (("control", "ReachWaypoints"), ("destroy", "DestroyUnits"), ("capture", "CaptureAirbase"), ("reach", "ReachUnits"))


def main():
    s = session.Session("session14", force="--force" in sys.argv)
    for suffix, kind in CASES:
        m, units = mission(kind)
        s.add(f"s14_{suffix}", m, f"does an active {kind} objective keep armed Boscali AI Fighter1 airborne without a Boscali airbase?", "F1 should remain present and airborne beyond 21 s if the objective keeps it active", units=units)
    s.finish(["Run: python tools/headless.py session14 (about 5 minutes), hands off the keyboard; then review session14 replays and logs."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
