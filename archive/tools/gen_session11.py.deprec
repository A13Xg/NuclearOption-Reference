"""Session 11: SuccessfulSortie with enough time to land and park, a visible sortie bonus, and ModifyFaction (kill reward and income) read from the funds on screen.

    python tools/gen_session11.py
    python tools/check_session.py session11

  s11_a_sortie  (12 min) as s10_a_sortie but the timer is 720 s, the mission's successfulSortieBonus is 1000, and a ModifyFaction at 30 s sets killReward 1 -> 2000 and regularIncome 5 -> 500 for Boscali.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, sortie_s10


def sortie_mission():
    m, units = sortie_s10()
    for o in m["objectives"]:
        if o["UniqueName"] == "W_end":
            o["seconds"] = 720.0
    m["objectives"] = [o for o in m["objectives"] if o["UniqueName"] != "S3"]
    m["objectives"].append(mb.successful_sortie("S3", B, ["Spawn s3"], 0.1, True))
    m["objectives"].append(mb.wait_seconds("T30", B, 30, ["Msg faction", "Faction"]))
    m["outcomes"] += [mb.show_message("Msg faction", "NOW: kill reward and income raised (watch your funds)"), mb.modify_faction("Faction", killReward=2000.0, regularIncome=500.0)]
    for o in m["outcomes"]:
        if o["UniqueName"] == "Start timers":
            o["objectivesToStart"].append("T30")
    m["missionSettings"]["successfulSortieBonus"] = 1000.0
    for u in units:
        if u["name"] == "M_s3":
            u["expect"] = "SuccessfulSortie min 0.1, additive true: appears if ever"
    return m, units


STEPS = [
    "s11_a_sortie (12 minutes, you fly): pick Boscali, buy an aircraft with weapons, spawn at Maris. At about 30 seconds after the mission starts a message says NOW: look at your funds before and after it (they may start rising by themselves).",
    "Take off, find the enemy tank on your map, fly toward it low enough to see it, and destroy it with any weapon. Look at your funds right after the kill.",
    "Fly back, land at Maris, taxi to a parking spot or the hangar and stop completely. Wait 30 seconds. Look at your funds again. Then open the spawn menu and wait for the mission to end at 12 minutes.",
    "Quit the game and say 'done' with: funds right before the message, a minute after it, right after the kill, and after parking (rough numbers are enough).",
]


def main():
    s = session.Session("session11", force="--force" in sys.argv)
    m, u = sortie_mission()
    s.add("s11_a_sortie", m, "what does SuccessfulSortie need, and what do ModifyFaction's kill reward and income do?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
