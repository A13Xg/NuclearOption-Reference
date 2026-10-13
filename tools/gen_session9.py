"""Session 9: the open objective semantics, endings, effects, relaunch and other airbases. Everything except s9_f_effects needs no input (the aircraft flies by itself).

    python tools/gen_session9.py
    python tools/check_session.py session9

  s9_a_orders      (100 s) CompleteSome, InOrder (right and wrong order), a DestroyUnits whose target is spawned later, a shared outcome, an objective started twice.
  s9_b_sortie      (100 s) SuccessfulSortie after a GiveScore, SpotUnit on a tank under the flight path and on a far tank, each started at 0 and at 60 s.
  s9_c_own_defeat  (20 s)  EndGame Defeat in an objective of the player's faction.
  s9_d_enemy_win   (20 s)  EndGame Victory in an objective of the other faction.
  s9_e_defense     (150 s) the airbase_defense pattern compiled with the flipped end (Primeva takes Maris at about 125 s; the player should see a Defeat).
  s9_f_effects     (60 s)  ModifyEnvironment, GiveScore, ShowMessage at 10 s: screen questions.
  s9_g_relaunch    (360 s) two hooked armed Multirole1 land on a carrier; the enemy appears at 250 s, long after the landings.
  s9_h_bases       (240 s) seven AI Fighter1, each 5 km from a different native airbase of Heartland, all given to Boscali.
"""
import sys

import mission_builder as mb
import session
from nomlib import graph
from nomlib.compile import compile_spec
from sessionlib import B, MAP, Marks, P, ai, base, center_of, flat_near, land_lines, player_idle, set_seconds, timers, units_for, variant


def orders_mission():
    m = base("session 9a: completion orders, a late target, a shared outcome, a double start")
    player_idle(m)
    k = Marks(m, 8)
    k.add("M_some", "CompleteSome 50% over four timers (10, 20, 30, 40 s): at 20 s if 2 of 4 count, at 30 s if more are needed, never if unsupported")
    k.add("M_ioOK", "InOrder over timers 10 then 20 s: at 20 s (the order is met)")
    k.add("M_ioRev", "InOrder over timers 30 then 10 s (the wrong order): appears at 30 s if order is not enforced, never or later if it is")
    k.add("M_dlate", "DestroyUnits on X, spawned at 30 s and removed at 50 s, started at 0: at about 1 s if it completes on a not-yet-spawned unit, at about 50 s if it waits for X")
    k.add("M_ds", "WaitSeconds 30 started at 0 and started again at 10 s: at 30 s if the second start is ignored, at 40 s if it restarts")
    k.add("X", "appears at 30 s and is removed at 50 s", faction=P, note="target of the late DestroyUnits")
    k.add("Y", "outcome 'Shared' (spawn Y) is listed by timers 10 and 20 s; Y is removed at 15 s: appears at 10 s, and again at 20 s only if the outcome fires for the second objective", note="shared outcome")
    t = {n: mb.wait_seconds(f"T{n}", B, n) for n in (10, 15, 20, 30, 40, 50)}
    t[10]["Outcomes"] = ["Shared", "Restart"]
    t[15]["Outcomes"] = ["Rm Y"]
    t[20]["Outcomes"] = ["Shared"]
    t[30]["Outcomes"] = ["Spawn X"]
    t[50]["Outcomes"] = ["Rm X"]
    m["objectives"] += list(t.values()) + [
        mb.complete_other("Some50", B, ["T10", "T20", "T30", "T40"], ["Spawn some"], "CompleteSome"),
        mb.complete_other("IOok", B, ["T10", "T20"], ["Spawn ioOK"], "InOrder"),
        mb.complete_other("IOrev", B, ["T30", "T10"], ["Spawn ioRev"], "InOrder"),
        mb.destroy_units("DLate", B, ["X"], ["Spawn dlate"]),
        mb.wait_seconds("Wds", B, 30, ["Spawn ds"]),
    ]
    m["outcomes"] += [mb.spawn_unit("Shared", ["Y"]), mb.start_objective("Restart", ["Wds"]), mb.remove_unit("Rm Y", ["Y"]), mb.spawn_unit("Spawn X", ["X"]), mb.remove_unit("Rm X", ["X"]),
                      mb.spawn_unit("Spawn some", ["M_some"]), mb.spawn_unit("Spawn ioOK", ["M_ioOK"]), mb.spawn_unit("Spawn ioRev", ["M_ioRev"]), mb.spawn_unit("Spawn dlate", ["M_dlate"]),
                      mb.spawn_unit("Spawn ds", ["M_ds"])]
    timers(m, 100, [f"T{n}" for n in (10, 15, 20, 30, 40, 50)] + ["Some50", "IOok", "IOrev", "DLate", "Wds"])
    return m, k.units


def sortie_mission():
    m = base("session 9b: SuccessfulSortie after a GiveScore, SpotUnit under the flight path")
    player_idle(m)
    near, far = flat_near(-14000, 0), flat_near(-6000, 16000)
    k = Marks(m, 9)
    k.add("E_spot", "enemy tank under the flight path (the aircraft passes overhead at about 40 s, 9,000 m up)", faction=P, pos=near)
    k.add("E_far", "enemy tank 16 km off the flight path", faction=P, pos=far)
    k.add("M_sa", "SuccessfulSortie min 1, additive false, started at 0, after GiveScore at 10 s: appears if ever")
    k.add("M_sb", "SuccessfulSortie min 1, additive true, started at 0")
    k.add("M_sc", "SuccessfulSortie min 1, additive false, started at 60 s (after the score)")
    k.add("M_sd", "SuccessfulSortie min 0, started at 60 s (control; it completed at once in session 7)")
    k.add("M_p1", "SpotUnit E_spot started at 0: at 1 s as in earlier runs, or when the aircraft is overhead (40 s)")
    k.add("M_p2", "SpotUnit E_far started at 0: at 1 s too, or never")
    k.add("M_p3", "SpotUnit E_far started at 60 s: at 61 s, or never")
    k.add("M_p4", "SpotUnit E_spot started at 60 s (after the fly-over): at 61 s, or never")
    m["objectives"] += [mb.successful_sortie("Sa", B, ["Spawn sa"], 1.0, False), mb.successful_sortie("Sb", B, ["Spawn sb"], 1.0, True), mb.successful_sortie("Sc", B, ["Spawn sc"], 1.0, False),
                        mb.successful_sortie("Sd", B, ["Spawn sd"], 0.0, False), mb.spot_unit("P1", B, ["E_spot"], ["Spawn p1"]), mb.spot_unit("P2", B, ["E_far"], ["Spawn p2"]),
                        mb.spot_unit("P3", B, ["E_far"], ["Spawn p3"]), mb.spot_unit("P4", B, ["E_spot"], ["Spawn p4"]), mb.wait_seconds("T10", B, 10, ["Score"]),
                        mb.wait_seconds("T60", B, 60, ["Late"])]
    m["outcomes"] += [mb.give_score("Score", faction_score=5.0, player_score=5.0)] + [mb.spawn_unit(f"Spawn {x}", [f"M_{x}"]) for x in ("sa", "sb", "sc", "sd", "p1", "p2", "p3", "p4")] \
        + [mb.start_objective("Late", ["Sc", "Sd", "P3", "P4"])]
    timers(m, 100, ["Sa", "Sb", "P1", "P2", "T10", "T60"])
    return m, k.units


def ending(name, faction, victory, text):
    m = base(text)
    player_idle(m)
    m["objectives"].append(mb.objective("WaitSeconds", "Ender", faction, ["End"], seconds=15.0))
    m["outcomes"].append(mb.end_game("End", victory))
    m["objectives"][0]["Outcomes"] = ["Go"]
    m["outcomes"].append(mb.start_objective("Go", ["Ender"]))
    return m


def defense_mission():
    spec = variant("airbase_defense", "s9_e_defense", lambda sp: set_seconds(sp, "Timeout", 150))
    r = compile_spec(spec)
    return r["mission"], units_for(r["mission"], graph.analyze(r["mission"])["units"])


def effects_mission():
    m = base("session 9f: GiveScore and ModifyEnvironment, with a message")
    player_idle(m)
    m["objectives"].append(mb.wait_seconds("T10", B, 10, ["Msg", "Env", "Score"]))
    m["outcomes"] += [mb.show_message("Msg", "EFFECTS FIRED: environment and score"), mb.modify_environment("Env", weather=1.0, time_of_day=22.0, cloud_altitude=900.0, wind_speed=25.0),
                      mb.give_score("Score", faction_score=500.0, player_score=500.0, faction_funds=5000.0, player_funds=5000.0)]
    timers(m, 60, ["T10"])
    return m, []


def relaunch_mission():
    m = base("session 9g: is a landed carrier aircraft launched again without an enemy?")
    player_idle(m)
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, MAP, rotation=mb.heading(90)))
    units = [{"name": "CARRIER", "type": "FleetCarrier1", "x": cx, "z": cz, "note": "carrier", "expect": "present"}]
    for i, d in enumerate((3000, 6000)):
        n = f"R{i + 1}_{d // 1000}km"
        x, z = cx + d, cz - 750
        m["aircraft"].append(ai("Multirole1", n, x, 1500 + 60 * i, z, mb.loadout_for("Multirole1", True, True)))
        units.append({"name": n, "type": "Multirole1", "x": x, "z": z, "note": f"armed, tail hook, {d // 1000} km east", "expect": "lands at about 140-170 s; a new aircraft appears on the deck 30-50 s later if no enemy is needed, after 250 s if one is"})
    ex, ez = land_lines(2)[1]
    m["vehicles"].append(mb.place_vehicle("MBT1", "E1", ex, ez, MAP, faction=P))
    units.append({"name": "E1", "type": "MBT1", "x": ex, "z": ez, "note": "enemy vehicle spawned at 250 s", "expect": "appears at about 250 s"})
    m["objectives"].append(mb.wait_seconds("W_enemy", B, 250, ["Spawn E1"]))
    m["outcomes"].append(mb.spawn_unit("Spawn E1", ["E1"]))
    timers(m, 360, ["W_enemy"])
    return m, units


def bases_mission():
    m = base("session 9h: AI landing at native airbases other than Maris")
    player_idle(m)
    units = []
    for key in ("North Boscali Airbase", "South Boscali General Aviation", "Vigil Cay Naval Airbase", "Agrapol Airbase", "Sandrift Airbase", "K92 Highway Strip", "Dustbowl Highway Strip"):
        c = center_of(MAP, key)
        m["airbases"].append(mb.airbase_entry(key, B))
        n = "F_" + key.split()[0]
        x, z = c["x"] - 5000.0, c["z"]
        m["aircraft"].append(ai("Fighter1", n, x, c["y"] + 900.0, z, mb.loadout_for("Fighter1", True, False), hdg=90, speed=150.0))
        units.append({"name": n, "type": "Fighter1", "x": x, "z": z, "note": f"5 km west of {key}, heading east, airbase given to Boscali", "expect": "comes to rest at the airbase, or ejects"})
    timers(m, 240)
    return m, units


STEPS = [
    "Start each s9_* mission in list order and just wait: your aircraft flies by itself in all of them. They end by themselves after about 100, 100, 15, 15, 150, 60, 360 and 240 seconds (s9_c and s9_d end after 15 seconds; just start the next one).",
    "In s9_f_effects watch the screen: at about 10 seconds a message should show. Note only: did the sky or lighting change, did a message appear, and did your score or funds change?",
    "Quit the game and say 'done' with those answers. Tell me only if a mission would not start.",
]


def main():
    s = session.Session("session9", force="--force" in sys.argv)
    m, u = orders_mission()
    s.add("s9_a_orders", m, "CompleteSome, InOrder, DestroyUnits on a late unit, a shared outcome, a double start", "see EXPECTED", units=u)
    m, u = sortie_mission()
    s.add("s9_b_sortie", m, "what do SuccessfulSortie and SpotUnit need?", "see EXPECTED", units=u)
    s.add("s9_c_own_defeat", ending("s9_c_own_defeat", B, False, "session 9c: EndGame Defeat in the player's faction"), "does Defeat in the player's own objective end as a Defeat?", "FinishGame Defeat at about 16 s")
    s.add("s9_d_enemy_win", ending("s9_d_enemy_win", P, True, "session 9d: EndGame Victory in the other faction's objective"), "does Victory in an enemy-faction objective end as a Defeat for the player?", "FinishGame Defeat at about 16 s")
    m, u = defense_mission()
    s.add("s9_e_defense", m, "does the compiled airbase_defense give the player a Defeat when Primeva captures Maris?", "FinishGame Defeat at about 125 s", units=u)
    m, u = effects_mission()
    s.add("s9_f_effects", m, "what do ModifyEnvironment and GiveScore do on screen?", "screen answers", units=u)
    m, u = relaunch_mission()
    s.add("s9_g_relaunch", m, "is a landed carrier aircraft launched again without an enemy?", "see EXPECTED", units=u)
    m, u = bases_mission()
    s.add("s9_h_bases", m, "do AI aircraft land at the other native airbases?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
