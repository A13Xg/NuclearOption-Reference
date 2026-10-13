"""Session 19 (headless): does a ModifyAirbase outcome that changes the owner act on aircraft already flying (unk.modifyairbase-fields)?

    python tools/gen_session19.py
    python tools/session.py run session19 --headless

Sandrift Airbase is given to Primeva. An armed Boscali AI Fighter1 starts 5 km west of it. Predicted: with no Boscali place to land it ejects at 18-21 s (ai.eject); the
control did not (it circled the airbase for 210 s).
  s19_a_owner_change  a ModifyAirbase outcome at 5 s sets the owner to Boscali. If the game honours it, the Fighter1 should survive past 21 s and land there.
  s19_b_control       the same without the outcome, 200 s.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, ai, base, center_of, player_idle, timers

BASE = "Sandrift Airbase"


def mission(change):
    m = base("session 19: " + ("owner changed to Boscali at 5 s" if change else "control, owner stays Primeva"))
    player_idle(m)
    c = center_of(MAP, BASE)
    m["airbases"].append(mb.airbase_entry(BASE, P))
    x, z = c["x"] - 5000.0, c["z"]
    m["aircraft"].append(ai("Fighter1", "F1", x, c["y"] + 900.0, z, mb.loadout_for("Fighter1", True, False), hdg=90, speed=150.0))
    if change:
        m["objectives"].append(mb.wait_seconds("W_owner", B, 5, ["Give Sandrift to Boscali"]))
        m["outcomes"].append(mb.modify_airbase("Give Sandrift to Boscali", BASE, faction=B))
        timers(m, 200, ["W_owner"])
    else:
        timers(m, 200)
    return m, [{"name": "F1", "type": "Fighter1", "x": x, "z": z, "note": "armed Boscali AI Fighter1 5 km west of Sandrift",
                "expect": "with the owner change: survives past 21 s, lands; control: ejects at 18-21 s"}]


def main():
    s = session.Session("session19", force="--force" in sys.argv)
    m, u = mission(True)
    s.add("s19_a_owner_change", m, "does ModifyAirbase with a new owner let a Boscali AI aircraft land at a Primeva airbase?", "F1 survives 21 s and comes to rest at Sandrift", units=u)
    m, u = mission(False)
    s.add("s19_b_control", m, "control: does the Boscali AI Fighter1 eject when Sandrift stays Primeva?", "F1 ejects at 18-21 s", units=u)
    s.finish(["Run: python tools/session.py run session19 --headless (about 4.5 minutes), hands off the keyboard and nothing else running."])
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:20} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
