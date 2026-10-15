"""Session 3: one 7-minute run with several independent observations.

    python tools/gen_session3.py
    python tools/check_session.py session3

Independent groups, far apart, each read separately from the replay (no objective that gives the AI a position is active before 190 s, because an active
position objective keeps armed AI Fighter1 flying and would hide the landing behaviour):
  Maris    armed Fighter1, armed Multirole1 and trainer with tail hooks, an empty control; Maris Airport owned by Boscali. At 130 s the airbase is disabled
           (ModifyAirbase) and at 135 s a second wave (armed Fighter1 and an empty control) is spawned: do they still land?
  Carrier  a FleetCarrier1 with Multirole1 (hook only / armed with hook / armed without hook), a trainer with hook, an armed Fighter1.
  Strip    an airbase the author makes (one runway) with an armed and an empty Fighter1.
  Drop     vehicles placed 60 m above the ground, two with holdPosition and two without.
  Tasks    from 190 s: ReachWaypoints, then ReachUnits, then SpotUnit, then CrashAircraft, each started by the previous one and each spawning a marker; messages
           on screen tell the player what to do. EndGame (Victory) at 420 s.
"""
import json
import os
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, MAP, P, base, land_sites, wp

SPEED = 150.0


def flat_strip(avoid, length=1600.0):
    """A flat piece of land long enough for a runway: returns (x_start, x_end, z, ground height); at least 6 km from every point in avoid."""
    for x in range(-28000, 28000, 500):
        for z in range(-28000, 28000, 500):
            if any(abs(x - a) < 6000 and abs(z - b) < 6000 for a, b in avoid):
                continue
            hs = [terrain.height_at(MAP, x + d, z + dz) for d in range(0, int(length) + 1, 100) for dz in (-60, 0, 60)]
            if all(h is not None for h in hs) and min(hs) > 30 and max(hs) - min(hs) < 6:
                return x, x + length, z, sum(hs) / len(hs)
    raise RuntimeError("no flat strip")


def ai(typ, name, x, y, z, loadout, held=False):
    return mb.aircraft_unit(typ, name, x, y, z, loadout, speed=SPEED, player=False, rotation=mb.heading(270))


def build():
    m = base("session 3: AI landing, disabled airbase, author airbase, drop, tasks")
    m["aircraft"] = []  # the base player is replaced below
    sites = land_sites(14, 800)
    vf, es = sites[0], sites[1]
    markers = {"M_wp": sites[2], "M_reachu": sites[3], "M_spot": sites[4], "M_crash": sites[5]}
    units = []

    # player: 6 km west of the friendly vehicle, 3000 m up, flying east
    m["aircraft"].append(mb.aircraft_unit("Fighter1", "Player", vf[0] - 6000, 3000, vf[1], mb.PLAYER_LOADOUT, speed=200.0, player=True, rotation=mb.heading(90)))

    # Maris
    m["airbases"].append(mb.airbase_entry("Maris Airport", B))
    mx, mz = 21045.3, 17000.0
    wave1 = [("MA_fighter_armed", "Fighter1", mb.loadout_for("Fighter1")), ("MA_multirole_armed_hook", "Multirole1", mb.loadout_for("Multirole1", True, True)),
             ("MA_trainer_armed_hook", "trainer", mb.loadout_for("trainer", True, True)), ("MA_fighter_empty", "Fighter1", mb.loadout_for("Fighter1", False))]
    for i, (n, t, lo) in enumerate(wave1):
        m["aircraft"].append(ai(t, n, mx, 2500 + 60 * i, mz + 400 * i, lo))
        units.append({"name": n, "type": t, "x": mx, "z": mz + 400 * i, "note": "wave 1 at Maris (enabled)", "expect": "unknown: lands at Maris (stops at about 136 m, then is removed) or ejects"})
    wave2 = [("MB_fighter_armed", "Fighter1", mb.loadout_for("Fighter1")), ("MB_fighter_empty", "Fighter1", mb.loadout_for("Fighter1", False))]
    held = []
    for i, (n, t, lo) in enumerate(wave2):
        m["aircraft"].append(ai(t, n, mx, 2500 + 60 * i, 14800 + 400 * i, lo))
        held.append(n)
        units.append({"name": n, "type": t, "x": mx, "z": 14800 + 400 * i, "note": "wave 2 at Maris, spawned at 135 s after the airbase is disabled at 130 s",
                      "expect": "if the disabled airbase refuses them, they eject at about 18-21 s after appearing; otherwise they land as wave 1 did"})

    # carrier
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, MAP, rotation=mb.heading(90)))
    car = [("CA_multirole_hook_only", "Multirole1", mb.loadout_for("Multirole1", False, True)), ("CA_multirole_armed_hook", "Multirole1", mb.loadout_for("Multirole1", True, True)),
           ("CA_multirole_armed_nohook", "Multirole1", mb.loadout_for("Multirole1", True, False)), ("CA_trainer_armed_hook", "trainer", mb.loadout_for("trainer", True, True)),
           ("CA_fighter_armed", "Fighter1", mb.loadout_for("Fighter1"))]
    for i, (n, t, lo) in enumerate(car):
        m["aircraft"].append(ai(t, n, -35000.0, 1500 + 60 * i, cz - 750 - 200 * i, lo))
        units.append({"name": n, "type": t, "x": -35000.0, "z": cz - 750 - 200 * i, "note": "beside a FleetCarrier1 (3 km east of it)",
                      "expect": "unknown: lands on the carrier (stops at deck height, then is removed) or ejects; the tail hook may decide"})

    # author-made strip
    natives = [(a["center"]["x"], a["center"]["z"]) for a in json.load(open(os.path.join(mb.ROOT, "registries", "airbases.json"), encoding="utf-8"))["maps"][MAP]]
    x0, x1, sz, sy = flat_strip([vf, es] + list(markers.values()) + [(mx, mz)] + natives)
    m["airbases"].append(mb.custom_airbase("S3 Strip", B, (x0, sz), (x1, sz), sy))
    for i, (n, lo) in enumerate((("ST_fighter_armed", mb.loadout_for("Fighter1")), ("ST_fighter_empty", mb.loadout_for("Fighter1", False)))):
        m["aircraft"].append(ai("Fighter1", n, x1 + 6000, 1500 + 60 * i, sz + 400 * i, lo))
        units.append({"name": n, "type": "Fighter1", "x": x1 + 6000, "z": sz + 400 * i, "note": f"6 km east of an author-made runway at height {sy:.0f} m",
                      "expect": "unknown: lands on the runway or ejects"})

    # drop
    for i, (n, hold) in enumerate((("DR_hold_1", True), ("DR_hold_2", True), ("DR_free_1", False), ("DR_free_2", False))):
        x, z = sites[6 + i]
        h = terrain.height_at(MAP, x, z)
        u = mb.vehicle_unit("MBT1", n, x, h + 60.0, z)
        u["holdPosition"] = hold
        m["vehicles"].append(u)
        units.append({"name": n, "type": "MBT1", "x": x, "z": z, "note": f"placed 60 m above the ground (ground {h:.0f} m), holdPosition {hold}",
                      "expect": "falls (a parachute may slow it); final altitude near ground+3 if it survives"})

    # task targets and markers
    m["vehicles"].append(mb.place_vehicle("MBT1", "V_friend", vf[0], vf[1], MAP))
    m["vehicles"].append(mb.place_vehicle("MBT1", "E_spot", es[0], es[1], MAP, faction=P))
    for n, (x, z) in markers.items():
        m["vehicles"].append(mb.place_vehicle("MBT1", n, x, z, MAP))
        units.append({"name": n, "type": "MBT1", "x": x, "z": z, "note": "marker spawned when the task is completed", "expect": "appears when you complete the task (never, if not)"})

    # objectives
    o = m["objectives"]
    o[0]["Outcomes"] = ["Start timers"]
    wp = vf[0] - 3000, 3000, vf[1]
    o += [mb.wait_seconds("W_disable", B, 130, ["Disable Maris"]), mb.wait_seconds("W_wave2", B, 135, ["Spawn wave2"]), mb.wait_seconds("W_tasks", B, 190, ["Msg tasks", "Start WP"]),
          mb.wait_seconds("W_end", B, 420, ["End"]),
          mb.reach_waypoints("WP", B, [wp], range_m=1500, outcomes=["Spawn M_wp", "Msg reachu", "Start ReachU"]),
          mb.reach_units("ReachU", B, ["V_friend"], range_m=4000, outcomes=["Spawn M_reachu", "Msg spot", "Start Spot"]),
          mb.spot_unit("Spot", B, ["E_spot"], outcomes=["Spawn M_spot", "Msg crash", "Start Crash"]),
          mb.crash_aircraft("Crash", B, outcomes=["Spawn M_crash"])]
    out = m["outcomes"]
    out += [mb.start_objective("Start timers", ["W_disable", "W_wave2", "W_tasks", "W_end"]), mb.modify_airbase("Disable Maris", "Maris Airport", disabled=True), mb.spawn_unit("Spawn wave2", held),
            mb.show_message("Msg tasks", "TASKS START: TASK 1 - fly to the waypoint marked on your map (west of the friendly tank)"), mb.start_objective("Start WP", ["WP"]),
            mb.show_message("Msg reachu", "TASK 2 - fly over the friendly tank (it is the green marker on your map)"), mb.start_objective("Start ReachU", ["ReachU"]),
            mb.show_message("Msg spot", "TASK 3 - find and identify the enemy tank just east of it (use your radar or targeting pod)"), mb.start_objective("Start Spot", ["Spot"]),
            mb.show_message("Msg crash", "TASK 4 - crash into the ground now, once"), mb.start_objective("Start Crash", ["Crash"]),
            mb.end_game("End")]
    for n in markers:
        out.append(mb.spawn_unit("Spawn " + n, [n]))
    return m, units


STEPS = [
    "Start s3_run and spawn in the Fighter1 (it is already placed in the air). Fly lazy circles near where you spawned for about 3 minutes and do not fly east or west for more than a few km. Nothing else is needed until a message 'TASKS START' appears on screen (at about 190 s).",
    "When 'TASKS START' appears, follow the four task messages one after the other: (1) fly to the waypoint, (2) fly over the friendly tank, (3) find and identify the enemy tank, (4) crash into the ground. Do each as soon as its message shows; if a task seems stuck after about a minute, go on to the next one anyway and tell me which.",
    "The mission ends by itself at about 7 minutes (Victory). Quit the game and say 'done'. Tell me only: which tasks showed a message, and whether any task seemed not to complete.",
]


def main():
    s = session.Session("session3", force="--force" in sys.argv)
    m, units = build()
    s.add("s3_run", m, "armed and tail-hook AI landing at an airbase, on a carrier and at an author-made airbase; does a disabled airbase refuse AI; vehicles dropped from 60 m; "
          "ReachUnits, SpotUnit, CrashAircraft and EndGame in play", "see the EXPECTED lines", units=units)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:10} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
