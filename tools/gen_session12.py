"""Session 12 (headless): several targets in one objective, an outcome listed by several objectives, wind settings, and single-airbase landings.

    python tools/gen_session12.py
    python tools/headless.py --session session12
    python tools/check_session.py session12 --log <archive>/headless-logs/NAME.log ...

  s12_a_multi   (130 s) DestroyUnits / ReachWaypoints (the player flies east) / CaptureAirbase with several targets and the orders all, any, some, in order, in the wrong order.
  s12_b_twice   (50 s)  one GiveScore outcome (30) listed by timers at 10, 20 and 30 s: how many times does it fire (rank-up lines in the log)?
  s12_c_once    (50 s)  control: one GiveScore of 90 at 10 s.
  s12_d_wind    (110 s) wind speed 20 from heading 0 at 10 s, from 180 at 30 s, from 90 at 50 s; turbulence at 70 s; weather alone at 90 s: read the aircraft's yaw and roll.
  s12_e_k92 / s12_f_dustbowl / s12_g_south (200 s) only that one native airbase is given to Boscali; one armed Fighter1 starts 5 km west of it.
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, Marks, P, ai, base, center_of, native_entry, player_idle, timers

ORDERS = ("CompleteAll", "CompleteAny", "CompleteSome", "InOrder")


def multi_mission():
    m = base("session 12a: several targets and orders")
    player_idle(m)
    k = Marks(m, 16)
    for n in ("X1", "X2", "X3"):
        k.add(n, "removed at 10, 20 and 30 s", faction=P, note="destroy target")
    d_exp = {"CompleteAll": "30 s (all three gone)", "CompleteAny": "10 s (the first gone)", "CompleteSome": "20 s (half, two of three) or 10 s", "InOrder": "30 s"}
    for o in ORDERS:
        k.add(f"M_D_{o}", "DestroyUnits [X1, X2, X3] " + o + ": " + d_exp[o])
    k.add("M_D_InOrderRev", "DestroyUnits [X3, X1, X2] InOrder (the removals come in the other order): 30 s if the order is not enforced, never if it is")
    r_exp = {"CompleteAll": "about 100 s (all three points)", "CompleteAny": "about 33 s", "CompleteSome": "about 66 s (two of three)", "InOrder": "about 100 s"}
    for o in ORDERS:
        k.add(f"M_R_{o}", "ReachWaypoints A, B, C (x -15000, -10000, -5000 at 9000 m, range 1000) " + o + ": " + r_exp[o])
    k.add("M_R_InOrderRev", "ReachWaypoints C, B, A InOrder (reverse order): about 100 s if the order is not enforced, never if it is")
    pts = [(-15000.0, 9000.0, 0.0), (-10000.0, 9000.0, 0.0), (-5000.0, 9000.0, 0.0)]
    objs, outs, starts = [], [], []
    for n, t in (("X1", 10), ("X2", 20), ("X3", 30)):
        objs.append(mb.wait_seconds(f"T{t}", B, t, [f"Rm {n}"]))
        outs.append(mb.remove_unit(f"Rm {n}", [n]))
        starts.append(f"T{t}")
    tg = ["X1", "X2", "X3"]
    for o in ORDERS:
        objs.append(mb.destroy_units(f"D_{o}", B, tg, [f"Sp D_{o}"], o))
        outs.append(mb.spawn_unit(f"Sp D_{o}", [f"M_D_{o}"]))
        objs.append(mb.reach_waypoints(f"R_{o}", B, pts, 1000.0, [f"Sp R_{o}"], o))
        outs.append(mb.spawn_unit(f"Sp R_{o}", [f"M_R_{o}"]))
        starts += [f"D_{o}", f"R_{o}"]
    objs.append(mb.destroy_units("D_InOrderRev", B, ["X3", "X1", "X2"], ["Sp D_InOrderRev"], "InOrder"))
    outs.append(mb.spawn_unit("Sp D_InOrderRev", ["M_D_InOrderRev"]))
    objs.append(mb.reach_waypoints("R_InOrderRev", B, list(reversed(pts)), 1000.0, ["Sp R_InOrderRev"], "InOrder"))
    outs.append(mb.spawn_unit("Sp R_InOrderRev", ["M_R_InOrderRev"]))
    starts += ["D_InOrderRev", "R_InOrderRev"]
    for key, name in (("K92 Highway Strip", "APC_K92"), ("Dustbowl Highway Strip", "APC_Dust")):
        c = center_of(MAP, key)
        m["airbases"].append(native_entry(key, P, c, defense=1.0, rng=1500.0))
        x, z = c["x"] + 200, c["z"] + 300
        u = mb.vehicle_unit("6x6_1_APC", name, x, terrain.height_at(MAP, x, z) + 3, z)
        u["holdPosition"] = True
        m["vehicles"].append(u)
        k.units.append({"name": name, "type": "6x6_1_APC", "x": x, "z": z, "note": "one APC beside " + key, "expect": "captures it at about 3 s"})
    k.add("M_C_All", "CaptureAirbase [K92, Dustbowl] CompleteAll: when both are captured")
    k.add("M_C_Any", "CaptureAirbase [K92, Dustbowl] CompleteAny: when the first is captured")
    objs += [mb.capture_airbase("C_All", B, ["K92 Highway Strip", "Dustbowl Highway Strip"], ["Sp C_All"], "CompleteAll"),
             mb.capture_airbase("C_Any", B, ["K92 Highway Strip", "Dustbowl Highway Strip"], ["Sp C_Any"], "CompleteAny")]
    outs += [mb.spawn_unit("Sp C_All", ["M_C_All"]), mb.spawn_unit("Sp C_Any", ["M_C_Any"])]
    starts += ["C_All", "C_Any"]
    m["objectives"] += objs
    m["outcomes"] += outs
    timers(m, 130, starts)
    return m, k.units


def score_mission(times, score, text):
    m = base(text)
    player_idle(m)
    for t in times:
        m["objectives"].append(mb.wait_seconds(f"T{t}", B, t, ["Score"]))
    m["outcomes"].append(mb.give_score("Score", player_score=float(score)))
    timers(m, 50, [f"T{t}" for t in times])
    return m


def wind_mission():
    m = base("session 12d: wind and turbulence")
    player_idle(m)
    steps = [(10, dict(wind_speed=20.0, wind_heading=0.0)), (30, dict(wind_speed=20.0, wind_heading=180.0)), (50, dict(wind_speed=20.0, wind_heading=90.0)),
             (70, dict(wind_speed=0.0, wind_turbulence=1.0)), (90, dict(weather=1.0))]
    starts = []
    for t, kw in steps:
        m["objectives"].append(mb.wait_seconds(f"T{t}", B, t, [f"Env{t}"]))
        m["outcomes"].append(mb.modify_environment(f"Env{t}", **kw))
        starts.append(f"T{t}")
    timers(m, 110, starts)
    return m


def base_mission(key):
    m = base("session 12: only " + key)
    player_idle(m)
    c = center_of(MAP, key)
    m["airbases"].append(mb.airbase_entry(key, B))
    x, z = c["x"] - 5000.0, c["z"]
    m["aircraft"].append(ai("Fighter1", "F1", x, c["y"] + 900.0, z, mb.loadout_for("Fighter1", True, False), hdg=90, speed=150.0))
    timers(m, 200)
    return m, [{"name": "F1", "type": "Fighter1", "x": x, "z": z, "note": "5 km west of " + key + ", the only airbase given to Boscali", "expect": "lands there (as at Maris) or ejects; new aircraft later?"}]


STEPS = ["Close the game, then run: python tools/headless.py --session session12 (about 12 minutes), then python tools/check_session.py session12 with the headless logs."]


def main():
    s = session.Session("session12", force="--force" in sys.argv)
    m, u = multi_mission()
    s.add("s12_a_multi", m, "how do DestroyUnits, ReachWaypoints and CaptureAirbase behave with several targets and each order?", "see EXPECTED", units=u)
    s.add("s12_b_twice", score_mission((10, 20, 30), 30, "session 12b: one GiveScore outcome listed by three timers"), "does an outcome listed by several objectives fire each time?", "rank-up lines in the log")
    s.add("s12_c_once", score_mission((10,), 90, "session 12c: one GiveScore of 90"), "control for s12_b: the rank after one GiveScore of 90", "rank-up lines in the log")
    s.add("s12_d_wind", wind_mission(), "what do wind speed, heading, turbulence and weather do to an aircraft?", "yaw and roll in the replay")
    for key, name in (("K92 Highway Strip", "s12_e_k92"), ("Dustbowl Highway Strip", "s12_f_dustbowl"), ("South Boscali General Aviation", "s12_g_south")):
        m, u = base_mission(key)
        s.add(name, m, "does an AI Fighter1 land at " + key + " when it is the only airbase?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
