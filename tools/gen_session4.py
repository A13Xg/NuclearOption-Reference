"""Session 4: what the game mounts in play for loadouts the editor would change, and how weapon restrictions are matched.

    python tools/gen_session4.py
    python tools/check_session.py session4        

Five one-aircraft missions. The player fires everything the aircraft has once; the replay records every weapon launched (type and time), so the mounted
weapons are read from it, not from the player's memory. The first mission also ends with EndGame at 100 s.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, base


def one(text, typ, loadout, speed=200.0, restrict=None, end=False):
    m = base(text)
    m["aircraft"] = [mb.aircraft_unit(typ, "Player", 500, 3000, 500, loadout, speed=speed, player=True, rotation=mb.heading(0))]
    if restrict is not None:
        m["factions"][0]["restrictions"] = {"aircraft": [], "weapons": restrict}
    if end:
        m["objectives"][0]["Outcomes"] = ["Start end"]
        m["objectives"].append(mb.wait_seconds("W_end", B, 100, ["End"]))
        m["outcomes"] += [mb.start_objective("Start end", ["W_end"]), mb.end_game("End")]
    return m


def main():
    s = session.Session("session4", force="--force" in sys.argv)
    s.add("s4_v1a_wrong_station", one("loadout: a missile key on the gun station", "Fighter1", ["AAM1_double", "AAM2_double_internal", "", ""], end=True),
          "does the game mount a key on a station that does not list it?",
          "weapons fired: AAM2 internal missiles; plus AAM1 if the wrong-station key is mounted; no gun burst (station 0 holds no gun)")
    s.add("s4_v1b_short_list", one("loadout: only two entries", "Fighter1", ["gun_20mm_internal", "AAM2_double_internal"]),
          "what does the game mount on stations a short list does not reach?",
          "gun and AAM2 internal; if the stations 2 and 3 get a default loadout, also AAM1 / AAM2 single missiles")
    s.add("s4_v1c_exclusive_pair", one("loadout: two exclusive stations both filled", "CAS1", ["", "gun_30mm_rotary_pod", "bomb_500_single", "", "", "", "", ""]),
          "does the game mount both of two stations that exclude each other?",
          "rotary gun pod and a 500 kg bomb if both are mounted; only one (or none) if the exclusion is applied")
    s.add("s4_v2a_restrict_by_key", one("restriction by loadout key", "AttackHelo1", ["turret_30mmHE_750", "", "RocketPod1_triple", "", ""], speed=30.0, restrict=["turret_30mmHE_750"]),
          "is a restricted weapon matched by loadout key?", "rockets fire; the chin turret fires only if the restriction did not match")
    s.add("s4_v2b_restrict_by_asset_name", one("restriction by asset name", "AttackHelo1", ["turret_30mmHE_750", "", "RocketPod1_triple", "", ""], speed=30.0, restrict=["gun_30mmHE_750_turret"]),
          "is a restricted weapon matched by the mount's asset name?", "rockets fire; the chin turret is stripped if the asset name is what matches")
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:32} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


STEPS = [
    "Start each s4_* mission in list order. In each one you are in the air already. Fire EVERYTHING the aircraft has, once: the gun for a second, then each missile / bomb / rocket type (change weapon with your usual key and fire, repeat until nothing is left to select). Do not worry about hitting anything. If a weapon cannot be selected or does nothing, just go on. Takes about a minute per mission.",
    "In the FIRST mission (s4_v1a_wrong_station) wait after firing until it ends by itself (about 100 s from the start), then go on. In the others quit to the list when you have fired everything.",
    "When all five are done, quit the game and say 'done'. Tell me only if a mission would not let you fire at all, or if the aircraft showed no weapons on its display.",
]

if __name__ == "__main__":
    main()
