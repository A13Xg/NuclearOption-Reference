"""Run from the repository root: python examples/column_hunt/generate_spec.py OUT.json, then missionEngine.py build column_hunt --spec OUT.json.
'Column Hunt' (Heartland): a Primeva armoured column drives 21 km from Dustbowl to its headquarters, behind a Linebreaker SAM escort (same speed; infrared missiles, which did not shoot down the player's rounds), on a planned road. One Ifrit with plenty of rounds
has to stop it before it arrives. Where to hit it is the player's choice: far from the headquarters there is only the column's own escort, near it there is an air-defence umbrella
(compose.site along the road: a picket, a belt and a core), and a timer sends two fighters. Built after the deep_strike flights: a gauntlet that the player must
cross to reach a fixed target was hard to fly however it was tuned, so here the target comes to the player and the air defence is something to stay out of, not to get through."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compose  # noqa: E402
from nomlib import analysis  # noqa: E402
from nomlib.defaults import ROUTE_PACE  # noqa: E402

OUT = sys.argv[1]
HQ = {"x": 3000, "z": -18000}
COLUMN_FROM = (13300, -6800)                # Dustbowl Highway Strip
SPEED = analysis.unit_info("vehicles", "Linebreaker_IFV")["speed_ms"] * ROUTE_PACE   # the pace the compiler times the route at (pace: drive)
START = {"x": 13500, "z": 12000}            # over open ground between Maris and the road, about 19 km from the column's start
DISPATCH = 300                               # the fighters

col = compose.column("Column", "Primeva", "Linebreaker_IFV", 4, COLUMN_FROM, (HQ["x"], HQ["z"] + 1500), max_slope=0.15)
length = sum(math.dist((a["x"], a["z"]), (b["x"], b["z"])) for a, b in zip(col["route"], col["route"][1:]))
ETA = int(length / SPEED) + 60
BRG = (math.degrees(math.atan2(COLUMN_FROM[0] - HQ["x"], COLUMN_FROM[1] - HQ["z"])) + 360) % 360   # from the headquarters toward the road it arrives on
site = compose.site("Umbrella", "Primeva", HQ, BRG, pairs=2, core_intercepts=True, belt_intercepts=False)
units = site["units"] + [
    {"kind": "cluster", "id": "HQ", "types": ["VehicleDepot1", "factory_tall"], "count": 4, "faction": "Primeva", "at": {"auto": "land", "near": HQ, "radius": 4000}, "radius": 120},
    dict(col, count=4, pace="drive"),
    {"kind": "convoy", "id": "Escort", "type": "Linebreaker_SAM", "faction": "Primeva", "count": 2, "spacing": 70, "pace": "drive", "route": col["route"]},
]
for i in range(2):
    units.append({"kind": "aircraft", "id": f"Scramble {i + 1}", "type": "Fighter1", "faction": "Primeva", "at": {"airbase": "Sandrift Airbase", "range": 1500, "bearing": 90 * i},
                  "agl": 1500, "heading": 250, "speed": 220, "loadout": "air"})

events = [
    {"id": "Stop the column", "when": {"destroyed": ["Column"]}, "do": [{"message": "Ghost 1-1, the column is destroyed. Return to base."}, {"end": {"result": "Victory"}}]},
    {"id": "Kill the escort", "when": {"destroyed": ["Escort"]}, "do": [{"message": "Ghost 1-1, the air-defence escort is down."}]},
    {"id": "Dispatch", "hidden": True, "when": {"seconds": DISPATCH}, "do": [{"message": "Ghost 1-1, Primeva is scrambling two fighters from Sandrift."}, {"spawn": ["Scramble 1", "Scramble 2"]}]},
    {"id": "Column warning", "hidden": True, "when": {"seconds": max(ETA - 300, 60)}, "do": [{"message": "Ghost 1-1, the column is five minutes from the headquarters, under its air-defence umbrella."}]},
    {"id": "Column arrives", "hidden": True, "when": {"seconds": ETA}, "do": [{"message": "The column has reached the headquarters."}, {"end": {"result": "Defeat"}}]},
]
spec = {
    "map": "Terrain1",
    "description": "Column Hunt: stop a Primeva armoured column, with an SAM escort, before it reaches its headquarters",
    "settings": {"environment": {"time_of_day": 9.5}, "missionSettings": {"playerStartingRank": 4}, "factions": {"Primeva": {"preventJoin": True}}},
    "player": {"faction": "Boscali", "aircraft": {"type": "Multirole1", "at": START, "agl": 3000, "heading": 170, "speed": 230,
                                                  "loadout": ["", "AGM_heavy_internalx2", "AGM_heavy_internalx2", "AAM3_single_internal", "AGM_heavyx2", "AAM2_double", ""]}},
    "airbases": [{"name": "Maris Airport", "owner": "Boscali"}, {"name": "Dustbowl Highway Strip", "owner": "Primeva"}, {"name": "Sandrift Airbase", "owner": "Primeva"}],
    "units": units, "events": events,
    "intent": {"map": "Terrain1", "player": {"faction": "Boscali", "aircraft": ["Multirole1"], "air_start": True},
               "units": {"Primeva": {"types": {"Linebreaker_IFV": 6, "Linebreaker_SAM": 5, "Fighter1": 2}}},
               "triggers": {"DestroyUnits": 2}, "ends": ["Victory", "Defeat"], "time_s": {"max": ETA + 60},
               "waive": {"playable.threats": "the umbrella is at the end of the road and is met only if the player waits for the column to reach it"}},
}
json.dump(spec, open(OUT, "w"), indent=1)
print(f"column {length / 1000:.1f} km, arrives {ETA} s after the start; the umbrella is on bearing {BRG:.0f} from the headquarters")
