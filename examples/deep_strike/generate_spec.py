"""Run from the repository root: python examples/deep_strike/generate_spec.py OUT.json, then missionEngine.py build deep_strike_b<BUILD> --spec OUT.json (BUILD is set below; its number goes in the mission name).
'Deep Strike' (Heartland): one Ifrit against a Primeva headquarters defended in depth. Built with tools/compose.py: an outer radar picket, a StratoLance belt with an open
eastern flank, point defence at the headquarters, and a relief column that is planned over drivable ground. Nothing around the headquarters shoots down missiles: the belt is Linebreaker infrared SAMs with Linebreaker IFVs (the Primeva platoon types compose.site uses), the core is Linebreakers (a StratoLance, Boltstrike or Anvil would intercept every round). The headquarters can be struck at any time and is the only required objective: suppress the air defence with ARMs, drop, get out. Picket and belt are optional. A timer dispatches two fighters and the relief column; the headquarters must fall before the column arrives."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compose  # noqa: E402

OUT = sys.argv[1]
BUILD = 6   # raise on every change that is flown; install as deep_strike_b<BUILD> so a replay's file name says which build it recorded (see BUILDS.md)
HQ = {"x": 3000, "z": -18000}
START = {"x": 14000, "z": 32000}
APPROACH = (math.degrees(math.atan2(START["x"] - HQ["x"], START["z"] - HQ["z"])) + 360) % 360   # bearing from the HQ to the player's start
COLUMN_FROM, SPEED = (13300, -6800), 15.0   # Dustbowl Highway Strip; the AI's columns drove 15-19 m/s in the Area 88 recordings

site = compose.site("Defence", "Primeva", HQ, APPROACH, open_flank=90, pairs=3, core_intercepts=False, belt_intercepts=False)
col = compose.column("Relief", "Primeva", "MBT1", 3, COLUMN_FROM, (HQ["x"], HQ["z"] + 1500), max_slope=0.15)
length = sum(math.dist((a["x"], a["z"]), (b["x"], b["z"])) for a, b in zip(col["route"], col["route"][1:]))
ETA = int(length / SPEED) + 60
DISPATCH = 240   # seconds after the start
units = site["units"] + [
    {"kind": "cluster", "id": "HQ", "types": ["VehicleDepot1", "factory_tall"], "count": 4, "faction": "Primeva", "at": {"auto": "land", "near": HQ, "radius": 4000}, "radius": 120},
    dict(col, count=3),
    {"kind": "convoy", "id": "Relief AA", "type": "6x6_1_AA", "faction": "Primeva", "count": 2, "spacing": 70, "route": col["route"]},
]
for i in range(2):
    units.append({"kind": "aircraft", "id": f"Scramble {i + 1}", "type": "Fighter1", "faction": "Primeva", "at": {"airbase": "Sandrift Airbase", "range": 1500, "bearing": 90 * i},
                  "agl": 1500, "heading": 250, "speed": 220, "loadout": "armed"})

picket, belt = site["layers"]["picket"], [i for i in site["layers"]["belt"] if not i.endswith("radar")]
events = [
    # the main objective is open from the start: suppress the air defence long enough to drop on the headquarters, then get out
    {"id": "Destroy the HQ", "when": {"destroyed": ["HQ"]}, "do": [{"message": "Ghost 1-1, headquarters destroyed. Return to base."}, {"end": {"result": "Victory"}}]},
    # side objectives: each one that falls thins the defence, none is required
    {"id": "Blind the picket", "when": {"destroyed": picket}, "do": [{"message": "Ghost 1-1, picket radar and SAM are down."}]},
    {"id": "Break the belt", "when": {"destroyed": belt}, "do": [{"message": "Ghost 1-1, the StratoLance belt is broken. Headquarters is open."}]},
    # the clock (hidden: a visible timer objective has no target, so the map showed a marker with nothing at it, b1-b3): the fighters and the relief column are dispatched on a timer, not when the player has done something
    {"id": "Dispatch", "hidden": True, "when": {"seconds": DISPATCH}, "do": [{"message": "Ghost 1-1, Primeva is scrambling two fighters and a relief column is rolling from Dustbowl."}, {"spawn": ["Scramble 1", "Scramble 2", "Relief", "Relief AA"]}]},
    {"id": "Out of time", "when": {"seconds": 2400}, "do": [{"end": {"result": "Defeat"}}]},
]
events.append({"id": "Relief arrives", "hidden": True, "after": "Dispatch", "when": {"seconds": ETA}, "do": [{"message": "The relief column has reached the headquarters."}, {"end": {"result": "Defeat"}}]})
events.append({"id": "Relief warning", "after": "Dispatch", "when": {"seconds": max(ETA - 180, 30)}, "hidden": True, "do": [{"message": "Ghost 1-1, the relief column is three minutes from the headquarters."}]})
# eyes (b6): the defences and the headquarters are put on the player's map at the start (RevealUnit, verified to show an enemy that was not on the map); they do not move
events.append({"id": "Intel", "hidden": True, "when": {"seconds": 3}, "do": [{"reveal": [u["id"] for u in site["units"]] + ["HQ"]}, {"message": "Ghost 1-1, the Primeva picket, belt and headquarters are on your map."}]})
# the column and the fighters start paused and spawn at DISPATCH
spec = {
    "map": "Terrain1",
    "description": f"Deep Strike build {BUILD}: one Ifrit against a Primeva headquarters defended in depth, with a relief column dispatched on a timer; the headquarters can be struck at any time",
    "settings": {"environment": {"timeOfDay": 9.5}, "missionSettings": {"playerStartingRank": 4}, "factions": {"Primeva": {"preventJoin": True}}},
    "player": {"faction": "Boscali", "aircraft": {"type": "Multirole1", "at": START, "agl": 350, "heading": round(APPROACH + 180) % 360, "speed": 230,
                                                  "loadout": ["", "AGM_heavy_internalx2", "AGM_heavy_internalx2", "AAM3_single_internal", "AGM_heavyx2", "ARM1_single", ""]}},
    "airbases": [{"name": "Maris Airport", "owner": "Boscali"}, {"name": "Dustbowl Highway Strip", "owner": "Primeva"}, {"name": "Sandrift Airbase", "owner": "Primeva"}],
    "units": units, "events": events,
    "intent": {"map": "Terrain1", "player": {"faction": "Boscali", "aircraft": ["Multirole1"], "air_start": True},
               "units": {"Primeva": {"types": {"Linebreaker_SAM": 6, "Linebreaker_IFV": 2, "Fighter1": 2, "MBT1": 3}}},
               "triggers": {"DestroyUnits": 3}, "ends": ["Victory", "Defeat"], "time_s": {"max": 2400},
               "waive": {"playable.feasibility": "one required target (the headquarters), the air defence is suppressed with the ARMs and need not be destroyed", "playable.threats": "the layered defence is the point; the belt is met on the way in"}},
}
json.dump(spec, open(OUT, "w"), indent=1)
print(f"approach from {APPROACH:.0f} deg, column {length / 1000:.1f} km, ETA {ETA} s after the dispatch at {DISPATCH} s")
