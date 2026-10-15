"""Session 10: the two things that need a person. A sortie with SuccessfulSortie and SpotUnit variants, and the on-screen effects of ModifyEnvironment, RevealUnit and GiveScore.

    python tools/gen_session10.py
    python tools/check_session.py session10

  s10_a_sortie   (420 s) the player flies from Maris: spots and destroys an enemy tank, lands and parks; SuccessfulSortie (minimum 1, additive false / true, minimum 0.1) and SpotUnit.
  s10_b_effects  (90 s)  the aircraft flies by itself; messages say when ModifyEnvironment, RevealUnit and GiveScore fire; the player watches the screen and the map.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, base, land_lines, player_idle, sortie_s10, timers


def effects_mission():
    m = base("session 10b: environment, reveal and funds")
    player_idle(m)
    x, z = land_lines(3)[2]
    m["vehicles"].append(mb.place_vehicle("MBT1", "Hidden", x, z, MAP, faction=P))
    units = [{"name": "Hidden", "type": "MBT1", "x": x, "z": z, "note": "enemy tank; RevealUnit at 30 s", "expect": "on your map from 30 s if reveal does anything"}]
    m["objectives"] += [mb.wait_seconds("T10", B, 10, ["Msg env", "Env"]), mb.wait_seconds("T30", B, 30, ["Msg reveal", "Reveal"]), mb.wait_seconds("T50", B, 50, ["Msg funds", "Funds"])]
    m["outcomes"] += [mb.show_message("Msg env", "NOW: environment changes (night, storm wind, low cloud)"), mb.modify_environment("Env", weather=1.0, time_of_day=22.0, cloud_altitude=900.0, wind_speed=25.0),
                      mb.show_message("Msg reveal", "NOW: an enemy tank is revealed"), mb.reveal_unit("Reveal", ["Hidden"]),
                      mb.show_message("Msg funds", "NOW: +5000 funds for you and your faction"), mb.give_score("Funds", player_funds=5000.0, faction_funds=5000.0)]
    timers(m, 90, ["T10", "T30", "T50"])
    return m, units


STEPS = [
    "s10_a_sortie (7 minutes, you fly): pick Boscali, buy an aircraft with weapons, spawn at Maris. Take off. Find the enemy tank on your map (2 to 3.5 km from Maris). Before attacking, fly toward it and keep it in view / lock or mark it for about 10 seconds, then destroy it with any weapon.",
    "Fly back, land at Maris, taxi to a parking spot or the hangar and stop. If a rearm or refuel menu is available, use it once. Then wait for the mission to end at 7 minutes.",
    "s10_b_effects (90 seconds, the aircraft flies itself): watch the screen. Messages say NOW at 10 s, 30 s and 50 s. Open the map at the start, and again after 30 s.",
    "Quit the game and say 'done' with four answers: (1) did the sky, light or clouds change after the first message; (2) did the enemy tank show on the map after the second message (it was not there before); (3) did your funds change after the third message (look at the top of the screen or the spawn menu); (4) could you take off and land in s10_a (tell me only if not).",
]


def main():
    s = session.Session("session10", force="--force" in sys.argv)
    m, u = sortie_s10()
    s.add("s10_a_sortie", m, "what do SuccessfulSortie (3 variants) and SpotUnit need?", "see EXPECTED", units=u)
    m, u = effects_mission()
    s.add("s10_b_effects", m, "what do ModifyEnvironment, RevealUnit and GiveScore funds do on screen?", "screen answers", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
