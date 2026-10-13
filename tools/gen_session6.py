"""Session 6: neutral units, unit orders, roads and sea lanes, airbase capture, what makes the game launch its own aircraft, the sortie objective, and Ignus.

    python tools/gen_session6.py
    python tools/check_session.py session6

Four missions, each ends by itself with EndGame:
  s6_a_orders   (170 s) vehicles and ships with and without waypoints, with and without a road / sea lane, neutral units (faction ""), neutral and Boscali AI aircraft,
                and a CaptureAirbase objective with two capturing vehicles beside a Primeva airbase. Nothing needs the player.
  s6_b_launch   (260 s) a Boscali carrier and Maris Airport, no enemy until an enemy vehicle is spawned at 100 s: does the game launch its own aircraft, from where, and when?
  s6_c_sortie   (360 s) the player buys an aircraft at Maris, takes off and lands again: SuccessfulSortie completes (a marker vehicle appears) or not.
  s6_d_ignus    (150 s) the Ignus map: an airbase given to Boscali, AI aircraft beside it and beside two ships.
"""
import sys

import mission_builder as mb
import session
import terrain
from sessionlib import B, LEN, P, ai, base, center_of, land_lines, native_entry, player_idle, road, timers, water_lines, wp


def orders_mission():
    m = base("session 6a: orders, roads, neutral units, capture")
    player_idle(m)
    L = land_lines(6)
    units = []

    def vehicle(name, line, hold, wps, faction=B, note="", expect=""):
        x, z = line
        h = terrain.height_at("Terrain1", x, z)
        u = mb.vehicle_unit("MBT1", name, x, h + 3, z, faction)
        u["holdPosition"] = hold
        u["waypoints"] = [wp(x + d, z, terrain.height_at("Terrain1", x + d, z) + 1) for d in wps]
        m["vehicles"].append(u)
        units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": note, "expect": expect})

    vehicle("V_wp_go", L[0], False, (500, 1000, 1500), note="holdPosition false, three waypoints east at 500/1000/1500 m", expect="drives to the waypoints (path about 1500 m, net about 1500 m)")
    vehicle("V_wp_hold", L[1], True, (500, 1000, 1500), note="holdPosition true, the same waypoints", expect="stays (net near 0)")
    vehicle("V_road", L[2], False, (1500,), note="one waypoint 1500 m east, a road drawn along the line", expect="arrives sooner or straighter than V_noroad if roads matter")
    vehicle("V_noroad", L[3], False, (1500,), note="the same waypoint, no road", expect="control for V_road")
    vehicle("V_free", L[4], False, (), note="holdPosition false, no waypoints (session 3: drove away)", expect="drives away on its own")
    vehicle("V_neutral", L[5], False, (), faction="", note='faction "" (neutral), holdPosition false, no waypoints', expect="unknown: drives like V_free or stays")
    m["missionSettings"]["missionRoads"] = {"roads": [road([(L[2][0], terrain.height_at("Terrain1", *L[2]) + 1, L[2][1]), (L[2][0] + LEN, terrain.height_at("Terrain1", L[2][0] + LEN, L[2][1]) + 1, L[2][1])])]}

    W = water_lines("Terrain1", 3)
    for name, line, with_lane in (("S_lane", W[0], True), ("S_nolane", W[1], False)):
        s = mb.place_ship("Destroyer1", name, line[0], line[1], "Terrain1")
        s["holdPosition"] = False
        s["waypoints"] = [wp(line[0] + LEN, line[1], 0.0)]
        m["ships"].append(s)
        units.append({"name": name, "type": "Destroyer1", "x": line[0], "z": line[1], "note": "holdPosition false, one waypoint 1500 m east" + (", a sea lane along the line" if with_lane else ""),
                      "expect": "sails to the waypoint" + (" (compare with S_nolane)" if with_lane else "")})
    m["missionSettings"]["missionSeaLanes"] = {"roads": [road([(W[0][0], 0.0, W[0][1]), (W[0][0] + LEN, 0.0, W[0][1])])]}
    sn = mb.place_ship("Destroyer1", "S_neutral", W[2][0], W[2][1], "Terrain1", faction="")
    sn["holdPosition"] = False
    m["ships"].append(sn)
    units.append({"name": "S_neutral", "type": "Destroyer1", "x": W[2][0], "z": W[2][1], "note": 'faction "", holdPosition false, no waypoints', "expect": "unknown"})

    # aircraft: neutral and Boscali, empty loadouts, over the sea far from everything
    for i, (name, fac) in enumerate((("A_neutral", ""), ("A_boscali", B))):
        m["aircraft"].append(ai("Fighter1", name, -20000 + 2000 * i, 3000, -20000, mb.loadout_for("Fighter1", False), faction=fac, hdg=0))
        units.append({"name": name, "type": "Fighter1", "x": -20000 + 2000 * i, "z": -20000, "note": f'AI Fighter1, faction "{fac}", empty loadout, no airbase for anyone',
                      "expect": "Boscali: ejects at about 18-21 s; neutral: unknown"})

    # capture: K92 Highway Strip given to Primeva, two Boscali APCs beside it
    k = center_of("Terrain1", "K92 Highway Strip")
    m["airbases"].append(native_entry("K92 Highway Strip", P, k, defense=1.0, rng=1500.0))
    for name, dz, strength in (("APC_cap", 300, 100.0), ("APC_plain", -300, None)):
        x, z = k["x"] + 200, k["z"] + dz
        u = mb.vehicle_unit("6x6_1_APC", name, x, terrain.height_at("Terrain1", x, z) + 3, z)
        u["holdPosition"] = True
        if strength is not None:
            u["CaptureStrength"] = {"IsOverride": True, "Value": strength}
        m["vehicles"].append(u)
        units.append({"name": name, "type": "6x6_1_APC", "x": x, "z": z, "note": "beside K92 Highway Strip (owned by Primeva, capture defense 1, range 1500 m)" + (", CaptureStrength override 100" if strength else ", default capture strength"),
                      "expect": "the airbase is captured by one of them or by neither"})
    (mx, mz) = land_lines(8)[6]
    m["vehicles"].append(mb.place_vehicle("MBT1", "M_capture", mx, mz, "Terrain1"))
    units.append({"name": "M_capture", "type": "MBT1", "x": mx, "z": mz, "note": "marker spawned when the CaptureAirbase objective completes", "expect": "appears if K92 is captured"})
    m["objectives"].append(mb.capture_airbase("Capture", B, ["K92 Highway Strip"], ["Spawn capture", "Msg capture"]))
    m["outcomes"] += [mb.spawn_unit("Spawn capture", ["M_capture"]), mb.show_message("Msg capture", "K92 CAPTURED")]
    timers(m, 170, ["Capture"])
    return m, units


def launch_mission():
    m = base("session 6b: does the game launch aircraft by itself?")
    player_idle(m)
    cx, cz = -38000.0, -5000.0
    m["ships"].append(mb.place_ship("FleetCarrier1", "CARRIER", cx, cz, "Terrain1", rotation=mb.heading(90)))
    m["airbases"].append(mb.airbase_entry("Maris Airport", B))
    (ex, ez) = land_lines(1)[0]
    m["vehicles"].append(mb.place_vehicle("MBT1", "E1", ex, ez, "Terrain1", faction=P))
    timers(m, 260, ["W_enemy"])
    m["objectives"].append(mb.wait_seconds("W_enemy", B, 100, ["Spawn E1"]))
    m["outcomes"].append(mb.spawn_unit("Spawn E1", ["E1"]))
    units = [{"name": "E1", "type": "MBT1", "x": ex, "z": ez, "note": "enemy vehicle spawned at 100 s", "expect": "appears at about 100 s"}]
    return m, units


def sortie_mission():
    m = base("session 6c: sortie")
    m["aircraft"] = []
    m["airbases"].append(mb.airbase_entry("Maris Airport", B))
    (mx, mz) = land_lines(1)[0]
    m["vehicles"].append(mb.place_vehicle("MBT1", "M_sortie", mx, mz, "Terrain1"))
    m["objectives"].append(mb.successful_sortie("Sortie", B, ["Spawn sortie", "Msg sortie"]))
    m["outcomes"] += [mb.spawn_unit("Spawn sortie", ["M_sortie"]), mb.show_message("Msg sortie", "SORTIE COMPLETE")]
    timers(m, 360, ["Sortie"])
    units = [{"name": "M_sortie", "type": "MBT1", "x": mx, "z": mz, "note": "marker spawned when SuccessfulSortie completes", "expect": "appears after you take off, fly and land back at Maris"}]
    return m, units


def ignus_mission():
    m = mb.new_mission("session 6d: Ignus", map_name="Terrain_naval")
    player_idle(m, x=0, y=9000, z=-10000, heading=90)
    city = center_of("Terrain_naval", "City Airport")
    m["airbases"].append(mb.airbase_entry("City Airport", B))
    units = []
    for i, (name, lo) in enumerate((("IG_fighter_armed", mb.loadout_for("Fighter1")), ("IG_fighter_empty", mb.loadout_for("Fighter1", False)))):
        x, z = city["x"] + 8000, city["z"] + 400 * i
        m["aircraft"].append(ai("Fighter1", name, x, 2500 + 60 * i, z, lo))
        units.append({"name": name, "type": "Fighter1", "x": x, "z": z, "note": "8 km east of City Airport (Ignus), owned by Boscali", "expect": "lands at City Airport (an airbase entry on Ignus works) or ejects"})
    W = water_lines("Terrain_naval", 2, (-20000, 20000), (-30000, -12000))
    for (sx, sz), typ in zip(W, ("FleetCarrier1", "Destroyer1")):
        m["ships"].append(mb.place_ship(typ, "SH_" + typ, sx, sz, "Terrain_naval", rotation=mb.heading(90)))
        units.append({"name": "SH_" + typ, "type": typ, "x": sx, "z": sz, "note": "ship in open water on Ignus", "expect": "survives (not destroyed)"})
        for i, (aname, t, lo) in enumerate((("IG_multirole_hook", "Multirole1", mb.loadout_for("Multirole1", True, True)), ("IG_fighter", "Fighter1", mb.loadout_for("Fighter1")))):
            if typ == "FleetCarrier1":
                x, z = sx + 3000, sz - 750 - 200 * i
                m["aircraft"].append(ai(t, aname, x, 1500 + 60 * i, z, lo))
                units.append({"name": aname, "type": t, "x": x, "z": z, "note": "3 km east of the carrier on Ignus", "expect": "Multirole1 with hook lands on the carrier; Fighter1 does not"})
    timers(m, 150)
    return m, units


STEPS = [
    "Start each s6_* mission in list order and wait for it to end by itself (a Victory/EndGame screen or a return to the list); you need not fly in s6_a, s6_b and s6_d (your aircraft flies on its own). They last about 3, 4.5 and 2.5 minutes.",
    "s6_c_sortie is the one where you act: pick Boscali, buy an aircraft and spawn at Maris Airport, take off, fly a loop for about a minute, land back at Maris and stop on the ground for 30 seconds. A message 'SORTIE COMPLETE' should appear (tell me if it does, or if nothing happens). If you land earlier than 5 minutes you can quit.",
    "In s6_a a message 'K92 CAPTURED' may appear on screen; in s6_c 'SORTIE COMPLETE'. Quit the game and say 'done' with those two yes/no answers.",
]


def main():
    s = session.Session("session6", force="--force" in sys.argv)
    m, u = orders_mission()
    s.add("s6_a_orders", m, "do vehicles and ships follow waypoints, roads and sea lanes; what do neutral units do; can vehicles capture an airbase?", "see EXPECTED", units=u)
    m, u = launch_mission()
    s.add("s6_b_launch", m, "does the game launch its own aircraft, when, and from where, with and without an enemy ground unit?", "none before 100 s; some after if the enemy unit is the cause", units=u)
    m, u = sortie_mission()
    s.add("s6_c_sortie", m, "does SuccessfulSortie complete after take-off and landing?", "marker M_sortie appears and the message shows", units=u)
    m, u = ignus_mission()
    s.add("s6_d_ignus", m, "do an airbase entry, ship placement and AI landing work on Ignus?", "see EXPECTED", units=u)
    s.finish(STEPS)
    for e in s.entries:
        v = e["validator"]
        print(f"{e['mission']:16} schema errors {v['schema_errors']:2}  rule failures {v['rule_failures']}  warnings {v['warnings']}  units read {len(e['units'])}")


if __name__ == "__main__":
    main()
