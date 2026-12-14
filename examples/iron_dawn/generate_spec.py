"""Run from the repository root: python examples/iron_dawn/generate_spec.py OUT.json, then missionEngine.py build iron_dawn --spec OUT.json. Generates the spec for 'iron_dawn' (Heartland): a layered Primeva (OPFOR) defence, a Boscali (BLUFOR) base with AI, staggered triggered waves,
per-kill economy, and four hardened bunkers (two clusters of two, within 1 km, 25 km from the main OPFOR airbase)."""
import json
import sys

OUT = sys.argv[1]
B, P = "Boscali", "Primeva"
units, events = [], []
kills = {}   # id -> (player_funds $m, player_score, text) awarded when the id is destroyed


def land(x, z, radius=1500, idx=0, **kw):
    return dict({"auto": "land", "near": {"x": x, "z": z}, "radius": radius, "index": idx}, **kw)


def veh(id_, typ, fac, at, **kw):
    units.append(dict({"kind": "vehicle", "id": id_, "type": typ, "faction": fac, "at": at}, **kw))


members = {}   # group id -> member unit ids (vehicles are placed one by one)


def vehs(id_, typ, fac, n, x, z, radius=1500):
    members[id_] = [f"{id_}_{i}" for i in range(1, n + 1)]
    for i, m in enumerate(members[id_]):
        veh(m, typ, fac, land(x, z, radius, i), hold=True)


def ids(gid):
    return members.get(gid, [gid])


def convoy(id_, typ, fac, count, route, spacing=60):
    units.append({"kind": "convoy", "id": id_, "type": typ, "faction": fac, "count": count, "spacing": spacing, "pace": "drive",   # drives the whole route
                  "route": [{"x": x, "z": z} for x, z in route]})


def air(id_, typ, fac, count, at, alt, heading, loadout="air", speed=200):
    d = {"kind": "formation" if count > 1 else "aircraft", "id": id_, "type": typ, "faction": fac, "at": at, "alt": alt, "heading": heading, "loadout": loadout, "speed": speed}
    if count > 1:
        d.update(count=count, spacing=300)
    units.append(d)


def site(id_, fac, x, z, launcher="SAMTrailer1", radius=800):
    """A StratoLance site: the launcher with its radar truck 40 m away (fact sam.stratolance-radar-near)."""
    veh(id_, launcher, fac, land(x, z, radius), hold=True)
    veh(id_ + " Radar", "HLT-R", fac, {"unit": id_, "range": 40, "bearing": 90}, hold=True)


def award(gid, funds, score, text):
    kills[gid] = (funds, score, text)


# ---- BLUFOR: main base Maris Airport, forward post at K92 Highway Strip ---------------------------------------------------------------
import os
sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import terrain  # noqa: E402


def fl(x, z):
    """The nearest flat land to a wished point (routes need real ground)."""
    r = terrain.nearest_flat_land("Terrain1", x, z, max_r=9000)
    return (r[0], r[1]) if r else (x, z)


import heapq  # noqa: E402
import math  # noqa: E402

STEEP = 0.30   # compile.STEEP: a leg climbing more than this over 100 m is reported
_H = {}


def hgt(ix, iz):
    k = (ix, iz)
    if k not in _H:
        _H[k] = terrain.height_at("Terrain1", ix * 100.0, iz * 100.0)
    return _H[k]


def ok_cell(ix, iz):
    h = hgt(ix, iz)
    return h is not None and h >= 15


def route_between(a, b):
    """A drivable path (A* over a 100 m grid: land above 15 m, no step steeper than 15 % per 100 m) from the point nearest a to the point nearest b, thinned to a waypoint every ~300 m."""
    a, b = fl(*a), fl(*b)
    s, g = (round(a[0] / 100), round(a[1] / 100)), (round(b[0] / 100), round(b[1] / 100))
    if not ok_cell(*s) or not ok_cell(*g):
        raise SystemExit(f"route end not on land: {a} {b}")
    open_, came, cost = [(0, s)], {}, {s: 0.0}
    while open_:
        _, cur = heapq.heappop(open_)
        if cur == g:
            break
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if not (dx or dz):
                    continue
                nb = (cur[0] + dx, cur[1] + dz)
                if not ok_cell(*nb):
                    continue
                d = math.hypot(dx, dz)
                if abs(hgt(*nb) - hgt(*cur)) / (d * 100.0) > 0.15:
                    continue
                c = cost[cur] + d * (1 + 3 * abs(hgt(*nb) - hgt(*cur)) / (d * 100.0))
                if nb not in cost or c < cost[nb]:
                    cost[nb], came[nb] = c, cur
                    heapq.heappush(open_, (c + math.hypot(g[0] - nb[0], g[1] - nb[1]), nb))
    if g not in came and g != s:
        raise SystemExit(f"no drivable path from {a} to {b}")
    path, cur = [g], g
    while cur != s:
        cur = came[cur]
        path.append(cur)
    path.reverse()
    pts = [(p[0] * 100, p[1] * 100) for p in path]
    out = [pts[0]]
    for p in pts[1:-1]:
        if math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= 200:
            out.append(p)
    out.append(pts[-1])
    return out


def snap(route):
    """A drivable route through the wished points (A* between each pair)."""
    pts = []
    for p, q in zip(route, route[1:]):
        seg = route_between(p, q)
        pts += seg if not pts else seg[1:]
    return pts


units.append({"kind": "building", "id": "Maris Radar", "type": "radarStation1", "faction": B, "at": land(12500, 17800, 2500, 0, relief=8)})
units.append({"kind": "building", "id": "Maris Command", "type": "controlTower1", "faction": B, "at": land(13300, 19000, 2500, 0, relief=8)})
units.append({"kind": "building", "id": "Forward Radar", "type": "radarStation1", "faction": B, "at": land(18500, 12000, 2500, 0, relief=8)})
veh("Maris SAM", "RadarSAM1", B, land(12000, 18500, 3000), hold=True)
veh("Maris SAM 2", "RadarSAM1", B, land(14500, 17500, 3000), hold=True)
vehs("Maris AAA", "6x6_1_AA", B, 2, 13800, 20500, 3000)
vehs("Maris Armor", "MBT", B, 3, 11500, 20500, 3500)
vehs("Forward AAA", "6x6_1_AA", B, 2, 19000, 13000, 3000)
vehs("Forward Armor", "MBT", B, 3, 18500, 11500, 3500)
air("Blue CAP", "Fighter1", B, 2, {"airbase": "Maris Airport", "range": 6000, "bearing": 180}, 5500, 180)
air("Blue Picket", "Fighter1", B, 2, {"x": 16000, "z": 9000}, 6000, 180)
convoy("Blue Advance", "MBT", B, 3, snap([(13500, 16000), (13500, 13000), (14500, 10000)]), 70)
convoy("Blue Supply", "HLT-M", B, 3, snap([(15000, 16500), (15500, 13500), (15500, 11000)]), 60)

# ---- OPFOR (Primeva): everything below exists at the start and is revealed -----------------------------------------------------------------
# layer 1, outer screen
veh("Outer Boltstrike East", "RadarSAM1", P, land(16500, 8500, 4000), hold=True)
veh("Outer Boltstrike West", "RadarSAM1", P, land(10000, 9000, 4000), hold=True)
vehs("Outer AAA", "6x6_1_AA", P, 2, 13000, 8500, 4000)
# layer 2, mid belt
site("StratoLance Alpha", P, 16500, 4500, radius=3500)
site("StratoLance Bravo", P, 10000, 3500, radius=3500)
units.append({"kind": "building", "id": "Early Warning Radar", "type": "radarStation1", "faction": P, "at": land(13000, 5500, 3000, 0, relief=8)})
vehs("Mid AAA", "LightTruck1_AA", P, 2, 13000, 4000, 3000)
# layer 3, bunker ring
veh("Ring Boltstrike North", "RadarSAM1", P, land(13500, 3500, 2500), hold=True)
veh("Ring Boltstrike South", "RadarSAM1", P, land(14500, -1500, 2500), hold=True)
site("StratoLance Ring", P, 11500, 500, radius=2500)
vehs("Ring AAA", "6x6_1_AA", P, 3, 13500, 1200, 2500)
# the four hardened shelters: two clusters of two, each about 150 m across, the clusters about 700 m apart, ~25 km from Sandrift Airbase
units.append({"kind": "cluster", "id": "Bunker Cluster A", "types": ["shelter1"], "faction": P, "count": 2, "radius": 75, "at": land(13700, 2050, 300, 0, relief=12)})
units.append({"kind": "cluster", "id": "Bunker Cluster B", "types": ["shelter1"], "faction": P, "count": 2, "radius": 75, "at": land(14250, 1900, 350, 0, relief=12)})
# ground forces
convoy("Convoy Alpha", "MBT1", P, 4, snap([(25000, -13000), (21000, -8000), (17000, -3000)]), 70)
convoy("Convoy Bravo", "Truck2-M", P, 3, snap([(26000, -15500), (22500, -11500), (19000, -6000)]), 60)
vehs("Dustbowl Garrison", "Linebreaker_IFV", P, 2, 13326, -7450, 2500)
vehs("Dustbowl Armor", "MBT1", P, 3, 14800, -6800, 2500)
vehs("Sandrift Armor", "MBT1", P, 3, 27811, -19056, 3000)
vehs("Sandrift AAA", "6x6_1_AA", P, 2, 26500, -18000, 2000)
# air patrols
air("CAP Alpha", "Fighter1", P, 2, {"x": 14000, "z": 7500}, 6000, 0)
air("CAP Bravo", "Fighter1", P, 2, {"x": 12500, "z": 800}, 5000, 90)

# ---- held back, triggered ---------------------------------------------------------------------------------------------------------------
air("Strike Wave 1", "Fighter1", P, 3, {"airbase": "Sandrift Airbase", "range": 9000, "bearing": 330}, 4500, 340, loadout="strike")
air("Strike Wave 2", "Fighter1", P, 4, {"airbase": "Sandrift Airbase", "range": 9000, "bearing": 300}, 4500, 330, loadout="strike")
air("Scramble South", "Fighter1", P, 2, {"airbase": "Dustbowl Highway Strip", "range": 7000, "bearing": 90}, 3500, 300)
air("Last Stand CAP", "Fighter1", P, 2, {"x": 12500, "z": -1500}, 4000, 0)
convoy("Counter Armor", "MBT1", P, 4, snap([(23000, -10000), (19000, -5000), (15500, 0)]), 70)
convoy("SAM Reserve", "Truck2-RSAM", P, 2, snap([(22000, -9500), (18000, -5500), (15000, -1500)]), 90)
convoy("SAM Reserve Radar", "Truck2-R", P, 1, snap([(22150, -9650), (18150, -5650), (15150, -1650)]), 90)
air("Blue Intercept", "Fighter1", B, 2, {"airbase": "Maris Airport", "range": 5000, "bearing": 150}, 5000, 170)
air("Blue CAS", "CAS1", B, 2, {"airbase": "Maris Airport", "range": 4000, "bearing": 200}, 3500, 180, loadout="strike")
convoy("Blue Counterattack", "MBT", B, 4, snap([(14000, 15000), (14500, 11500), (15500, 8500)]), 70)
air("Blue Reserve CAP", "Fighter1", B, 2, {"airbase": "Maris Airport", "range": 5000, "bearing": 90}, 5500, 180)

START_REVEAL = ["Outer Boltstrike East", "Outer Boltstrike West", "Outer AAA", "StratoLance Alpha", "StratoLance Alpha Radar", "StratoLance Bravo", "StratoLance Bravo Radar",
                "Early Warning Radar", "Mid AAA", "Ring Boltstrike North", "Ring Boltstrike South", "StratoLance Ring", "StratoLance Ring Radar", "Ring AAA",
                "Bunker Cluster A", "Bunker Cluster B", "Convoy Alpha", "Convoy Bravo", "Dustbowl Garrison", "Dustbowl Armor", "Sandrift Armor", "Sandrift AAA",
                "CAP Alpha", "CAP Bravo"]
# kills: id -> ($m, rank score, label)
for gid, f, s in (("Outer Boltstrike East", 20, 3), ("Outer Boltstrike West", 20, 3), ("Outer AAA", 8, 2), ("StratoLance Alpha", 25, 4), ("StratoLance Bravo", 25, 4),
                  ("Early Warning Radar", 30, 4), ("Mid AAA", 6, 1), ("Ring Boltstrike North", 25, 4), ("Ring Boltstrike South", 25, 4), ("StratoLance Ring", 30, 4),
                  ("Ring AAA", 10, 2), ("Convoy Alpha", 30, 3), ("Convoy Bravo", 15, 2), ("Dustbowl Garrison", 8, 2), ("Dustbowl Armor", 12, 2), ("Sandrift Armor", 12, 2),
                  ("Sandrift AAA", 8, 2), ("CAP Alpha", 30, 4), ("CAP Bravo", 30, 4), ("Strike Wave 1", 45, 5), ("Strike Wave 2", 60, 6), ("Scramble South", 30, 4),
                  ("Last Stand CAP", 30, 4), ("Counter Armor", 35, 4), ("SAM Reserve", 30, 4)):
    award(gid, f, s, gid)

ev = events.append
ev({"id": "Briefing", "when": {"start": True}, "do": [
    {"message": "TRIDENT flight, WARDEN. Iron Dawn is go. Primeva keeps four hardened shelters about 25 km out from Sandrift Airbase. Take them down; how you get there is yours to decide."}]})
# a reveal shows units to the faction of the event that fires it: a start event has none (fact out.reveal-needs-faction), so it goes in a Boscali event at 1 s
ev({"id": "Reveal", "hidden": True, "when": {"seconds": 1}, "do": [{"reveal": [m for g in START_REVEAL for m in ids(g)]}]})
for gid, (f, s, text) in kills.items():
    ev({"id": f"Kill {gid}", "hidden": True, "when": {"destroyed": ids(gid)}, "do": [{"score": {"player_funds": f, "player_score": s, "faction_score": s * 5}}]})

# staggered, deterministic waves
ev({"id": "Strike Wave 1 launches", "hidden": True, "when": {"seconds": 420}, "do": [
    {"message": "WARDEN: Multiple fast movers lifting from Sandrift, bearing 330 toward Maris."}, {"spawn": ["Strike Wave 1"]}]})
ev({"id": "Blue Intercept launches", "hidden": True, "after": "Strike Wave 1 launches", "when": {"seconds": 45}, "do": [
    {"message": "WARDEN: Intercept flight scrambled from Maris."}, {"spawn": ["Blue Intercept"]}]})
ev({"id": "Blue Counterattack rolls", "hidden": True, "when": {"destroyed": ["Strike Wave 1"]}, "do": [
    {"message": "WARDEN: Raid broken. Ground command is pushing armour forward."}, {"spawn": ["Blue Counterattack"]}]})
ev({"id": "Scramble South launches", "hidden": True, "when": {"destroyed": ["StratoLance Alpha"]}, "do": [
    {"message": "WARDEN: Primeva fighters rolling from Dustbowl in response to the strike on the mid belt."}, {"spawn": ["Scramble South"]}]})
ev({"id": "Counter Armor moves", "hidden": True, "when": {"destroyed": ["Convoy Alpha"]}, "do": [
    {"message": "WARDEN: Lead armour column is gone; a second column is rolling from Sandrift."}, {"spawn": ["Counter Armor"]}]})
ev({"id": "Blue CAS launches", "hidden": True, "when": {"events_done": ["Kill Outer Boltstrike East", "Kill Outer Boltstrike West"]}, "do": [
    {"message": "WARDEN: Outer screen is open. Close air support is airborne for the ground columns."}, {"spawn": ["Blue CAS"]}]})
ev({"id": "SAM Reserve moves", "hidden": True, "when": {"events_done": ["Kill StratoLance Alpha", "Kill StratoLance Bravo"]}, "do": [
    {"message": "WARDEN: Mid belt is down. Expect Primeva to shift mobile air defence toward the shelters."}, {"spawn": ["SAM Reserve", "SAM Reserve Radar"]}]})
ev({"id": "Strike Wave 2 launches", "hidden": True, "when": {"seconds": 1200}, "do": [
    {"message": "WARDEN: Second raid forming at Sandrift. Four aircraft."}, {"spawn": ["Strike Wave 2"]}]})
ev({"id": "Blue Reserve CAP launches", "hidden": True, "when": {"seconds": 1500}, "do": [
    {"message": "WARDEN: Reserve CAP is up over Maris."}, {"spawn": ["Blue Reserve CAP"]}]})
ev({"id": "Cluster A down", "when": {"destroyed": ["Bunker Cluster A"]}, "do": [
    {"score": {"player_funds": 150, "player_score": 12, "faction_score": 150}},
    {"message": "WARDEN: First pair of shelters destroyed. Bounty $150m. Primeva is scrambling a last-ditch patrol."}, {"spawn": ["Last Stand CAP"]}]})
ev({"id": "Cluster B down", "when": {"destroyed": ["Bunker Cluster B"]}, "do": [
    {"score": {"player_funds": 150, "player_score": 12, "faction_score": 150}},
    {"message": "WARDEN: Second pair of shelters destroyed. Bounty $150m."}]})
ev({"id": "Shelters destroyed", "when": {"events_done": ["Cluster A down", "Cluster B down"]}, "do": [
    {"message": "WARDEN: All four hardened shelters destroyed. Iron Dawn is complete."}, {"end": {"result": "Victory", "delay": 5}}]})
ev({"id": "Command lost", "when": {"destroyed": ["Maris Command"]}, "do": [
    {"message": "WARDEN: Maris command tower is lost. Operation compromised."}, {"end": {"result": "Defeat", "delay": 5}}]})
ev({"id": "Out of time", "when": {"seconds": 3600}, "do": [{"message": "WARDEN: Window closed. Operation abandoned."}, {"end": {"result": "Defeat", "delay": 5}}]})

spec = {
    "spec": 1, "name": "iron_dawn", "map": "Terrain1",
    "description": "Iron Dawn: an ongoing conflict between Boscali and Primeva. Break a layered air defence, fight off staggered raids, and destroy four hardened shelters 25 km from Sandrift Airbase.",
    "settings": {"missionSettings": {"playerStartingRank": 4}, "factions": {B: {"playerJoinAllowance": 250.0, "regularIncome": 10.0}, P: {"preventJoin": True}}},
    "player": {"faction": B},
    "airbases": [{"name": "Maris Airport", "owner": B}, {"name": "K92 Highway Strip", "owner": B},
                 {"name": "Sandrift Airbase", "owner": P}, {"name": "Dustbowl Highway Strip", "owner": P}],
    "units": units, "events": events,
    # what the request asked for, written from the request and not from the build
    "intent": {
        "map": "Terrain1",
        "player": {"faction": B, "air_start": False},
        "units": {
            "Primeva": {"types": {"shelter1": 4, "RadarSAM1": {"min": 4}, "SAMTrailer1": {"min": 3}, "MBT1": {"min": 8}}, "aircraft": {"min": 10}, "vehicles": {"min": 30}},
            "Boscali": {"aircraft": {"min": 6}, "vehicles": {"min": 15}},
        },
        "triggers": {"DestroyUnits": {"min": 20}, "WaitSeconds": {"min": 3}},
        "actions": {"SpawnUnit": {"min": 6}, "GiveScore": {"min": 20}, "RevealUnit": 1},
        "ends": ["Victory", "Defeat"],
        "time_s": {"max": 3600},
        "difficulty": ["hard", "very hard"],
        "waive": {"player.faction": "the player spawns at Maris Airport and chooses the aircraft there; none is placed", "playable": "the defended approach is the point of the mission; the threats are the content"},
    },
}
units.sort(key=lambda u: 0 if u.get("kind") == "cluster" else 1)   # the shelters claim the flat ground first
json.dump(spec, open(OUT, "w"), indent=1)
print(len(units), "unit entries,", len(events), "events")
