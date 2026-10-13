"""Session 7: why nothing moved in session 6, whether landed aircraft are launched again only against an enemy, and what SuccessfulSortie needs.

    python tools/gen_session7.py
    python tools/check_session.py session7

  s7_a_roads     (100 s) vehicles and ships with waypoints (the editor's label "Unit Spawn"), a road and a sea lane; no capture, no neutral units.
  s7_b_capture   (100 s) K92 Highway Strip with ONE default APC beside it, plus a free vehicle and a vehicle with waypoints.
  s7_c_relaunch  (260 s) four armed Multirole1 with tail hooks reach a carrier at different times; an enemy vehicle appears at 110 s; baseline vehicles and a ship with
                 waypoints (labelled, and with an empty label) are in the same mission.
  s7_d_sortie    (360 s) the player flies a sortie from Maris: three SuccessfulSortie objectives with different values, a DestroyUnits objective on an enemy tank near Maris.
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, LEN, MAP, P, ai, base, center_of, land_lines, native_entry, player_idle, road, sortie_s7, timers, water_lines

LABEL = "Unit Spawn"  # the objective label the Mission Editor writes on waypoints


def wp(x, z, y, label=LABEL):
    return {"position": {"x": float(x), "y": float(y), "z": float(z)}, "objective": label}


def add_vehicle(m, units, name, line, hold, offsets, label=LABEL, faction=B, note="", expect=""):
    x, z = line
    h = terrain.height_at(MAP, x, z)
    u = mb.vehicle_unit("MBT1", name, x, h + 3, z, faction)
    u["holdPosition"] = hold
    u["waypoints"] = [wp(x + d, z, terrain.height_at(MAP, x + d, z) + 1, label) for d in offsets]
    m["vehicles"].append(u)
    units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": note, "expect": expect})


def add_ship(m, units, name, line, with_wp, label=LABEL, note=""):
    s = mb.place_ship("Destroyer1", name, line[0], line[1], MAP)
    s["holdPosition"] = False
    s["waypoints"] = [wp(line[0] + LEN, line[1], 0.0, label)] if with_wp else []
    m["ships"].append(s)
    units.append({"name": name, "type": "Destroyer1", "x": line[0], "z": line[1], "note": note, "expect": "sails to its waypoint" if with_wp else "unknown"})


def roads_mission():
    m = base("session 7a: orders with a road and a sea lane")
    player_idle(m)
    L = land_lines(4)
    W = water_lines(MAP, 2)
    units = []
    add_vehicle(m, units, "V_free", L[0], False, (), note="holdPosition false, no waypoints", expect="drives away (it did in session 3)")
    add_vehicle(m, units, "V_wp", L[1], False, (500, 1000, 1500), note="three waypoints east, no road", expect="drives to the waypoints")
    add_vehicle(m, units, "V_road", L[2], False, (1500,), note="one waypoint 1500 m east, a road drawn along the line", expect="drives; compare with V_noroad")
    add_vehicle(m, units, "V_noroad", L[3], False, (1500,), note="the same, no road", expect="drives")
    add_ship(m, units, "S_lane", W[0], True, note="waypoint 1500 m east and a sea lane along the line")
    add_ship(m, units, "S_nolane", W[1], True, note="the same waypoint, no sea lane")
    h = lambda p: terrain.height_at(MAP, *p) + 1
    m["missionSettings"]["missionRoads"] = {"roads": [road([(L[2][0], h(L[2]), L[2][1]), (L[2][0] + LEN, h((L[2][0] + LEN, L[2][1])), L[2][1])])]}
    m["missionSettings"]["missionSeaLanes"] = {"roads": [road([(W[0][0], 0.0, W[0][1]), (W[0][0] + LEN, 0.0, W[0][1])])]}
    timers(m, 100)
    return m, units


def capture_mission():
    m = base("session 7b: capture with one default APC")
    player_idle(m)
    L = land_lines(3)
    units = []
    add_vehicle(m, units, "V_free", L[0], False, (), note="holdPosition false, no waypoints", expect="drives away unless capturing freezes vehicles")
    add_vehicle(m, units, "V_wp", L[1], False, (500, 1000, 1500), note="three waypoints east", expect="drives to the waypoints unless capturing freezes vehicles")
    k = center_of(MAP, "K92 Highway Strip")
    m["airbases"].append(native_entry("K92 Highway Strip", P, k, defense=1.0, rng=1500.0))
    x, z = k["x"] + 200, k["z"] + 300
    u = mb.vehicle_unit("6x6_1_APC", "APC_plain", x, terrain.height_at(MAP, x, z) + 3, z)
    u["holdPosition"] = True
    m["vehicles"].append(u)
    units.append({"name": "APC_plain", "type": "6x6_1_APC", "x": x, "z": z, "note": "one APC with the default capture strength beside K92 (Primeva, defense 1, range 1500 m)", "expect": "captures the airbase or not"})
    (mx, mz) = land_lines(5)[4]
    m["vehicles"].append(mb.place_vehicle("MBT1", "M_capture", mx, mz, MAP))
    units.append({"name": "M_capture", "type": "MBT1", "x": mx, "z": mz, "note": "marker of the CaptureAirbase objective", "expect": "appears if a default APC captures K92"})
    m["objectives"].append(mb.capture_airbase("Capture", B, ["K92 Highway Strip"], ["Spawn capture"]))
    m["outcomes"].append(mb.spawn_unit("Spawn capture", ["M_capture"]))
    timers(m, 100, ["Capture"])
    return m, units


def relaunch_mission():
    m = base("session 7c: are landed aircraft launched again, and does an enemy matter?")
    player_idle(m)
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, MAP, rotation=mb.heading(90)))
    units = []
    for i, d in enumerate((3000, 9000, 15000, 21000)):
        n = f"R{i + 1}_{d // 1000}km"
        x, z = cx + d, cz - 750
        m["aircraft"].append(ai("Multirole1", n, x, 1500 + 60 * i, z, mb.loadout_for("Multirole1", True, True)))
        units.append({"name": n, "type": "Multirole1", "x": x, "z": z, "note": f"armed, tail hook, {d // 1000} km east of the carrier", "expect": "lands on the carrier; then is launched again 30-40 s later?"})
    L = land_lines(6)
    W = water_lines(MAP, 2, x_range=(-10000, 30000))
    add_vehicle(m, units, "V_free", L[0], False, (), note="baseline: holdPosition false, no waypoints", expect="drives away")
    add_vehicle(m, units, "V_wp", L[1], False, (500, 1000, 1500), note="baseline: three labelled waypoints", expect="drives to the waypoints")
    add_vehicle(m, units, "V_wp_empty", L[2], False, (500, 1000, 1500), label="", note='three waypoints with an empty label (session 6 used this)', expect="unknown: drives or not")
    add_ship(m, units, "S_wp", W[0], True, note="baseline: one labelled waypoint")
    ex, ez = L[3]
    m["vehicles"].append(mb.place_vehicle("MBT1", "E1", ex, ez, MAP, faction=P))
    units.append({"name": "E1", "type": "MBT1", "x": ex, "z": ez, "note": "enemy vehicle spawned at 110 s", "expect": "appears at about 110 s"})
    m["objectives"].append(mb.wait_seconds("W_enemy", B, 110, ["Spawn E1"]))
    m["outcomes"].append(mb.spawn_unit("Spawn E1", ["E1"]))
    timers(m, 260, ["W_enemy"])
    return m, units


STEPS = [
    "Start each s7_* mission in list order. s7_a_roads and s7_b_capture last about 100 seconds, s7_c_relaunch about 4.5 minutes; in those three your aircraft flies by itself, so just wait for each to end by itself.",
    "s7_d_sortie: pick Boscali, buy any aircraft with bombs or guns and spawn at Maris. Take off, destroy the enemy tank shown on your map (any weapon), fly back, land at Maris and stop; the mission ends by itself at 6 minutes. If you cannot kill it, still fly a loop and land.",
    "Quit the game and say 'done'. Tell me only if something went wrong (a mission would not start, the aircraft could not take off).",
]


def main():
    s = session.Session("session7", force="--force" in sys.argv)
    m, u = roads_mission()
    s.add("s7_a_roads", m, "do vehicles and ships follow waypoints when a road and a sea lane exist?", "see EXPECTED", units=u)
    m, u = capture_mission()
    s.add("s7_b_capture", m, "does one default APC capture an airbase, and do vehicles still move afterwards?", "see EXPECTED", units=u)
    m, u = relaunch_mission()
    s.add("s7_c_relaunch", m, "are aircraft that landed on a carrier launched again, with or without an enemy; do baseline vehicles move?", "see EXPECTED", units=u)
    m, u = sortie_s7()
    s.add("s7_d_sortie", m, "what does SuccessfulSortie need?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
