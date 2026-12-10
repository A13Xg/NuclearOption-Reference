"""Run from the repository root: python examples/area88_probe/generate_spec.py OUT.json, then missionEngine.py build area88_probe --spec OUT.json.
One combined test for the Area 88 'one base at a time' variant (Heartland). Three independent probes in one run; read the replay afterwards.
 P1 faction action: Primeva AIAircraftLimit 3 at the start, 6 at 300 s (ModifyFaction), 9 when Maris is captured. Count Primeva AI aircraft over time.
 P2 airbase disabled: Sandrift Airbase (Boscali) is disabled at 300 s. Do Boscali aircraft still launch from or land at it afterwards?
 P3 staged capture, flown by a player (v2: Maris is not natively capturable, the marker is not an APC, repair pulses follow the capture): clear the Boscali vehicles at Maris Airport -> a marker truck and a second wave spawn -> land, stop and leave the aircraft
    (sortie) with the marker within 1 km -> Maris becomes Primeva's (ModifyAirbase owner) and a garrison spawns."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compose  # noqa: E402

OUT = sys.argv[1]
AT = lambda rng, brg: {"airbase": "Maris Airport", "range": rng, "bearing": brg}  # noqa: E731

alpha = [
    {"kind": "vehicle", "id": "Alpha tank 1", "type": "MBT1", "faction": "Boscali", "at": AT(700, 20), "hold": True},
    {"kind": "vehicle", "id": "Alpha tank 2", "type": "MBT1", "faction": "Boscali", "at": AT(800, 140), "hold": True},
    {"kind": "vehicle", "id": "Alpha AA", "type": "6x6_1_AA", "faction": "Boscali", "at": AT(600, 260), "hold": True},
]
held = [
    {"kind": "vehicle", "id": "Marker", "type": "6x6_1_AA", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 13100, "z": 19350}, "radius": 900}, "hold": True},
    {"kind": "vehicle", "id": "Beta tank 1", "type": "MBT1", "faction": "Boscali", "at": {"auto": "land", "near": {"x": 10300, "z": 21400}, "radius": 1000}, "hold": True},
    {"kind": "vehicle", "id": "Beta tank 2", "type": "MBT1", "faction": "Boscali", "at": {"auto": "land", "near": {"x": 10300, "z": 21400}, "radius": 1500}, "hold": True},
    {"kind": "vehicle", "id": "Garrison 1", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 13200, "z": 18300}, "radius": 800}, "hold": True},
    {"kind": "vehicle", "id": "Garrison 2", "type": "6x6_1_AA", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 12500, "z": 19500}, "radius": 800}, "hold": True},
]
events = [
    {"id": "Step up", "hidden": True, "for": "Primeva", "when": {"seconds": 300},
     "do": [{"faction": {"aiAircraftLimit": 6}}, {"airbase": {"name": "Sandrift Airbase", "disabled": True}},
            {"message": "Control, Sandrift is closed and the friendly sortie rate is raised. Proceed to Maris."}]},
    {"id": "Clear Maris", "for": "Primeva", "when": {"destroyed": [u["id"] for u in alpha]},
     "do": [{"message": "Control, the defenders at Maris are down. A second element is moving up; set down at Maris and shut down to take the field."},
            {"spawn": ["Marker", "Beta tank 1", "Beta tank 2"]}]},
    {"id": "Land at Maris", "for": "Primeva", "after": "Clear Maris", "when": {"sortie": {"minimum_score": 1}}, "do": []},
    {"id": "Hold Maris", "for": "Primeva", "after": "Clear Maris", "when": {"near_units": {"units": ["Marker"], "range": 1500}}, "do": []},
    {"id": "Maris captured", "for": "Primeva", "when": {"events_done": ["Land at Maris", "Hold Maris"]},
     "do": [{"airbase": {"name": "Maris Airport", "owner": "Primeva"}}, {"faction": {"aiAircraftLimit": 9}},
            {"spawn": ["Garrison 1", "Garrison 2"]}, {"message": "Control, Maris is ours. Friendly sorties are stepped up."},
            {"end": {"result": "Victory", "delay": 420}}]},
    # repair pulses: the same forced capture again re-enables every building the enemy has destroyed since (the game does it 5 s after each call)
    {"id": "Pulse 1", "hidden": True, "for": "Primeva", "after": "Maris captured", "when": {"seconds": 10}, "do": [{"airbase": {"name": "Maris Airport", "owner": "Primeva"}}]},
    {"id": "Pulse 2", "hidden": True, "for": "Primeva", "after": "Pulse 1", "when": {"seconds": 150}, "do": [{"airbase": {"name": "Maris Airport", "owner": "Primeva"}}]},
    {"id": "Pulse 3", "hidden": True, "for": "Primeva", "after": "Pulse 2", "when": {"seconds": 150}, "do": [{"airbase": {"name": "Maris Airport", "owner": "Primeva"}}]},
    {"id": "Out of time", "hidden": True, "when": {"seconds": 1500}, "do": [{"end": {"result": "Defeat"}}]},
]
spec = {
    "map": "Terrain1",
    "description": "Test sortie: take Maris Airport from a small Boscali garrison while the AI fights its own war",
    # Boscali: 2 aircraft at most, a small purse and no income, so it cannot keep refilling the sky; Primeva starts at 3 and is raised by the probe events
    "settings": {"factions": {"Boscali": dict(compose.front("Boscali", aircraft=2, balance=40, income=0), addAIPerEnemyPlayer=0.0, reduceAIPerFriendlyPlayer=0.0), "Primeva": dict(compose.front("Primeva", aircraft=3), addAIPerEnemyPlayer=0.0, reduceAIPerFriendlyPlayer=0.0)}},
    "player": {"faction": "Primeva", "aircraft": {"type": "CAS1", "at": {"x": 5000, "z": 19600}, "agl": 2000, "heading": 90, "speed": 150,
                                "loadout": ["gun_ammo_35mm_720", "", "Rocket2_4Pod", "AGM1_triple", "AGM1_triple", "AGM1_triple", "AGM1_double", "AGM1_double"]}},
    "airbases": [{"name": "Agrapol Airbase", "owner": "Primeva"}, {"name": "Maris Airport", "owner": "Boscali", "capturable": False},
                 {"name": "Sandrift Airbase", "owner": "Boscali"}, {"name": "Vigil Cay Naval Airbase", "owner": "Boscali"}],
    "units": alpha + held,
    "events": events,
    "intent": {"map": "Terrain1", "player": {"faction": "Primeva"}, "ends": ["Victory", "Defeat"], "playable": True,
               "waive": {"playable.feasibility": "a test sortie: the guns and rockets are enough for three weak vehicles", "playable.threats": "one AA vehicle is the only defence and the player starts 8 km out"}},
}
with open(OUT, "w") as f:
    json.dump(spec, f, indent=1)
