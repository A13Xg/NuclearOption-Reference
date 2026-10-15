"""Session 2: which objective and outcome types load, with which fields, and what they do when nothing but the clock drives them.

    python tools/gen_session2.py
    python tools/check_session.py session2

Two missions:
  s2_a_shapes    objective and outcome types that have no editor-written example or no run yet (ReachUnits, CrashAircraft, SuccessfulSortie,
                 CaptureAirbase, SpotUnit, RevealUnit) with the field names the game's code lists; started once, the log's [LoadErrors] lines name
                 every objective the game cannot build. A fields-wrong objective that is only missing a name is ignored silently, so only
                 missing or mistyped required values show here; their behaviour is run later.
  s2_b_catalog   a clock-driven catalog: every outcome that has a visible effect hangs off a WaitSeconds objective, and a SpawnUnit marker (a vehicle
                 held back until the outcome fires) shows in the replay when and whether it fired. The user clicks one dialogue box and says whether
                 a message appeared.
"""
import sys

import mission_builder as mb
import session
from sessionlib import B, MAP, P, base, land_sites


def marker_sites(n):
    return land_sites(n, spacing=600)


def shapes_mission():
    m = base("session 2a: objective types whose fields have not been seen in a run")
    (tx, tz), = marker_sites(1)
    m["vehicles"].append(mb.place_vehicle("MBT1", "T_enemy", tx, tz, MAP, faction=P))
    m["objectives"][0]["Outcomes"] = ["Start"]
    started = ["ReachU", "Crash", "Sortie", "Capture", "Spot", "Reach"]
    m["objectives"] += [
        mb.reach_units("ReachU", B, ["T_enemy"]),
        mb.crash_aircraft("Crash", B),
        mb.successful_sortie("Sortie", B),
        mb.capture_airbase("Capture", B, ["Maris Airport"]),
        mb.spot_unit("Spot", B, ["T_enemy"]),
        mb.reach_waypoints("Reach", B, [(2000, 0, 2000)]),
    ]
    m["outcomes"] += [mb.start_objective("Start", started), mb.reveal_unit("Reveal", ["T_enemy"])]
    m["objectives"][1]["Outcomes"] = ["Reveal"]  # ReachU completes -> Reveal (never expected in this run; only the load matters)
    return m


def catalog_mission():
    m = base("session 2b: clock-driven objectives and outcomes")
    sites = marker_sites(16)
    marker_names = ["M_wait", "M_complete_other", "M_destroy", "M_stop_failed", "M_forced", "M_multi", "M_dialog", "M_hidden"]
    units = []
    for name, (x, z) in zip(marker_names, sites):
        m["vehicles"].append(mb.place_vehicle("MBT1", name, x, z, MAP))
        units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": "marker, held back by a SpawnUnit outcome"})
    (tx, tz), (hx, hz) = sites[8], sites[9]
    m["vehicles"].append(mb.place_vehicle("MBT1", "T_target", tx, tz, MAP, faction=P))
    m["vehicles"].append(mb.place_vehicle("MBT1", "T_hidden", hx, hz, MAP, faction=P))
    units.append({"name": "T_target", "type": "MBT1", "x": tx, "z": tz, "note": "enemy vehicle removed by RemoveUnit at 10 s", "expect": "present from the start, gone at about 10 s"})
    units.append({"name": "T_hidden", "type": "MBT1", "x": hx, "z": hz, "note": "enemy vehicle for RevealUnit", "expect": "present from the start"})
    expect = {"M_wait": "appears at about 5 s (WaitSeconds 5)", "M_complete_other": "appears at about 5 s (CompleteOtherObjective on the 5 s wait)",
              "M_destroy": "appears at about 10 s (DestroyUnits: T_target removed)", "M_stop_failed": "NEVER (its 25 s wait is stopped at 15 s)",
              "M_forced": "appears at about 15 s (its 600 s wait is completed by StopOrComplete)", "M_multi": "appears at about 20 s (it follows 5 other outcomes in the same list)",
              "M_dialog": "appears when you click the dialogue button (shown from about 25 s)", "M_hidden": "NEVER (nothing starts it): a control for stray spawns"}
    for u in units:
        if u["name"] in expect:
            u["expect"] = expect[u["name"]]

    objs, outs = m["objectives"], m["outcomes"]
    objs[0]["Outcomes"] = ["Start all"]
    start = ["W1", "CO1", "W2", "DU1", "W3", "W_stopme", "W_forceme", "W4", "W_dlg_start", "W_end"]
    outs.append(mb.start_objective("Start all", start))
    objs += [
        mb.wait_seconds("W1", B, 5, ["Spawn wait", "Message 1"]),
        mb.complete_other("CO1", B, ["W1"], ["Spawn complete other"]),
        mb.wait_seconds("W2", B, 10, ["Remove target"]),
        mb.destroy_units("DU1", B, ["T_target"], ["Spawn destroy"]),
        mb.wait_seconds("W3", B, 15, ["Stop stopme", "Complete forceme"]),
        mb.wait_seconds("W_stopme", B, 25, ["Spawn stop failed"]),
        mb.wait_seconds("W_forceme", B, 600, ["Spawn forced"]),
        mb.wait_seconds("W4", B, 20, ["Score", "Modify faction", "Modify environment", "Modify airbase", "Reveal hidden", "Spawn multi"]),
        mb.wait_seconds("W_dlg_start", B, 25, ["Start dialog"]),
        mb.dialogue_box("DLG", B, "CATALOG DIALOGUE", "Click the button below.", "CLICK ME", ["Spawn dialog"]),
        mb.wait_seconds("W_end", B, 100, ["End"]),
    ]
    outs += [
        mb.spawn_unit("Spawn wait", ["M_wait"]), mb.spawn_unit("Spawn complete other", ["M_complete_other"]), mb.spawn_unit("Spawn destroy", ["M_destroy"]),
        mb.spawn_unit("Spawn stop failed", ["M_stop_failed"]), mb.spawn_unit("Spawn forced", ["M_forced"]), mb.spawn_unit("Spawn multi", ["M_multi"]),
        mb.spawn_unit("Spawn dialog", ["M_dialog"]), mb.spawn_unit("Spawn hidden", ["M_hidden"]),
        mb.show_message("Message 1", "CATALOG MESSAGE: you should see this at 5 s"),
        mb.remove_unit("Remove target", ["T_target"]),
        mb.stop_or_complete("Stop stopme", ["W_stopme"]), mb.stop_or_complete("Complete forceme", ["W_forceme"], complete=True),
        mb.give_score("Score", faction_score=5000),
        mb.modify_faction("Modify faction", aiAircraftLimit=8.0),
        mb.modify_environment("Modify environment", weather=0.5),
        mb.modify_airbase("Modify airbase", "Maris Airport", capturable=True),
        mb.reveal_unit("Reveal hidden", ["T_hidden"]),
        mb.start_objective("Start dialog", ["DLG"]),
        mb.end_game("End"),
    ]
    return m, units


STEPS = [
    "Start s2_a_shapes. Wait until you are in the cockpit, then exit to the mission list. (If the game refuses it, go on.)",
    "Start s2_b_catalog and stay in it. Do nothing for about 25 seconds. At about 5 s a message 'CATALOG MESSAGE' should appear on screen; around 25 s a dialogue box 'CATALOG DIALOGUE' appears: click its button 'CLICK ME'. The mission ends by itself at about 100 s (Victory). Tell me only two things: did you see the message, and did the dialogue box appear.",
    "Quit the game and say 'done' with those two answers.",
]


def main():
    s = session.Session("session2", force="--force" in sys.argv)
    s.add("s2_a_shapes", shapes_mission(), "do ReachUnits, CrashAircraft, SuccessfulSortie, CaptureAirbase, SpotUnit and RevealUnit load with the fields the game's code lists?",
          "loads; a refusal names the objectives it cannot build")
    m, units = catalog_mission()
    s.add("s2_b_catalog", m, "what do WaitSeconds, CompleteOtherObjective, DestroyUnits, RemoveUnit, StopOrCompleteObjective (both options), SpawnUnit, ShowMessage, "
          "DialogueBox, GiveScore, ModifyFaction, ModifyEnvironment, ModifyAirbase, RevealUnit and EndGame do?", "see the EXPECTED lines for each marker", units=units)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}")


if __name__ == "__main__":
    main()
