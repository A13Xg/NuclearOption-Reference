"""Run from the repository root: python examples/joint_probe/generate_spec.py OUT.json, then missionEngine.py build joint_probe_b<BUILD> --spec OUT.json.
'Joint Probe' (Heartland): a test mission, not a scenario. It asks what the AI does when it flies the roles a player would otherwise fly, one variable per time window:
  phase 1 (0 s):    two AI A-19 Brawlers (CAS1) with bombs and missiles, spawned 23 km north of a Primeva depot behind a layered SAM site. Do they attack, which target, how many are lost?
  phase 2 (700 s):  the same site and strikers are replaced by identical ones, plus an AI EW-25 Medusa with two jamming pods 2 km behind them. Same questions, plus: do SAM shots drop?
  phase 3 (1400 s): two Boscali Fighter1 and two Primeva Fighter1 head-on, 30 km apart. Do AI fighters engage?
  always:           the player flies a VL-49 Tarantula carrying a munitions container (front bay) and a SAM truck (rear bay) to a drop point beside South Boscali General Aviation, and an AI Tarantula with the same
                    cargo flies to the same base. Does cargo unload, who can do it, and what appears in the replay when it does? The `reached` event only says the player was there.
Read the replay for the units and windows in question (see ONBOARDING, 'Checking a behaviour in the game'); nothing here is a fact until it has been seen."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compose  # noqa: E402

OUT = sys.argv[1]
BUILD = 1   # raise on every change that is flown; install as joint_probe_b<BUILD> so a replay's file name says which build it recorded
SITE = {"x": -14000, "z": -18000}   # flat land, 103 m
FROM_BEARING = 5                     # the site faces north, towards South Boscali General Aviation (-10055, -6506)
PHASE2, PHASE3, END = 700, 1400, 2000
DROP = {"x": -10055, "z": -4500}     # flat land, 2 km north of South Boscali General Aviation
MARIS = {"x": 13045, "z": 19568}
PLAYER_START = {"x": 13000, "z": 17000}
BEARING_TO_DROP = (math.degrees(math.atan2(DROP["x"] - PLAYER_START["x"], DROP["z"] - PLAYER_START["z"])) + 360) % 360

CAS = ["gun_ammo_35mm_720", "", "bomb_500_single", "bomb_500_single", "AGM_heavyx2", "AGM_heavyx2", "AAM3_double", "AAM3_double"]
EW = ["", "", "", "JammingPod1", "JammingPod1"]
CARGO = ["", "MunitionsContainerx1", "LightTruck1_SAMx1", "", "", "", ""]   # station 0 (cargo bay) excludes the two bays; station 6 is the slingload hook


def package(prefix, with_ew):
    """Two CAS1 (and an EW1) spawned north of the site, heading south at it."""
    out = []
    for i in range(2):
        out.append({"kind": "aircraft", "id": f"{prefix} striker {i + 1}", "type": "CAS1", "faction": "Boscali", "at": {"x": SITE["x"] + 300 * i - 150, "z": 5000 + 400 * i},
                    "agl": 3000, "heading": 178, "speed": 200, "loadout": CAS})
    if with_ew:
        out.append({"kind": "aircraft", "id": f"{prefix} jammer", "type": "EW1", "faction": "Boscali", "at": {"x": SITE["x"], "z": 7000}, "agl": 4000, "heading": 178, "speed": 210, "loadout": EW})
    return out


DEPOT = [("VehicleDepot1", 0, 0), ("factory_tall", 120, 0), ("VehicleDepot1", 0, 120), ("factory_tall", 120, 120)]   # type, dx, dz from the site centre


def site_units(prefix):
    site = compose.site(f"{prefix} site", "Primeva", SITE, FROM_BEARING, pairs=2, picket_m=3000, core_intercepts=True, belt_intercepts=True)
    units = list(site["units"])
    for i, (t, dx, dz) in enumerate(DEPOT):
        units.append({"kind": "building", "id": f"{prefix} depot {i + 1}", "type": t, "faction": "Primeva", "at": {"x": SITE["x"] + dx, "z": SITE["z"] + dz}})
    return units


def block_a():
    return site_units("A") + package("A", False)


def block_b(a_units):
    """Site B stands where site A did: every unit is placed 15 m from its A counterpart (resolved once, by A), so the two windows differ only in the jammer."""
    out = []
    for u in a_units:
        if u["kind"] != "vehicle" and u["kind"] != "building":
            continue
        out.append(dict(u, id="B" + u["id"][1:], at={"unit": u["id"], "range": 15, "bearing": 0}))
    return out + package("B", True)


unitsA = block_a()
unitsB = block_b(unitsA)
idsA, idsB = [u["id"] for u in unitsA], [u["id"] for u in unitsB]
fighters = [
    {"kind": "formation", "id": "C blue", "type": "Fighter1", "faction": "Boscali", "count": 2, "at": {"x": -20000, "z": -6000}, "agl": 3000, "heading": 90, "speed": 220, "loadout": "armed"},
    {"kind": "formation", "id": "C red", "type": "Fighter1", "faction": "Primeva", "count": 2, "at": {"x": 10000, "z": -6000}, "agl": 3000, "heading": 270, "speed": 220, "loadout": "armed"},
]
tarantula = {"kind": "aircraft", "id": "AI Tarantula", "type": "QuadVTOL1", "faction": "Boscali", "at": {"x": -10055, "z": 2500}, "agl": 1200, "heading": 180, "speed": 90, "loadout": CARGO}

events = [
    {"id": "Phase 1", "hidden": True, "when": {"start": True}, "do": [{"message": "Probe phase 1: two strikers against the SAM site and depot. Fly the Tarantula to the drop point beside South Boscali General Aviation."}]},
    {"id": "Phase 2", "hidden": True, "when": {"seconds": PHASE2}, "do": [{"remove": idsA}, {"spawn": idsB}, {"message": "Probe phase 2: the same site and strikers again, with a jammer."}]},
    {"id": "Phase 3", "hidden": True, "when": {"seconds": PHASE3}, "do": [{"remove": idsB}, {"spawn": ["C blue", "C red"]}, {"message": "Probe phase 3: two fighters head-on against two fighters."}]},
    {"id": "Drop point", "hidden": True, "when": {"reached": [{"x": DROP["x"], "z": DROP["z"], "agl": 10, "range": 250}]}, "do": [{"message": "Probe: the Tarantula is at the drop point."}]},
    {"id": "End of probe", "hidden": True, "when": {"seconds": END}, "do": [{"message": "Probe over."}, {"end": {"result": "Victory"}}]},
]

spec = {
    "map": "Terrain1",
    "description": f"Joint Probe build {BUILD}: what the AI does in the roles a player would fly (striker, jammer, fighter, transport), one variable per time window",
    "settings": {"environment": {"timeOfDay": 9.5}, "missionSettings": {"playerStartingRank": 4}, "factions": {"Primeva": {"preventJoin": True}}},
    "player": {"faction": "Boscali", "aircraft": {"type": "QuadVTOL1", "at": PLAYER_START, "agl": 300, "heading": round(BEARING_TO_DROP), "speed": 100, "loadout": CARGO}},
    "airbases": [{"name": "Maris Airport", "owner": "Boscali"}, {"name": "South Boscali General Aviation", "owner": "Boscali"},
                 {"name": "Dustbowl Highway Strip", "owner": "Primeva"}, {"name": "Sandrift Airbase", "owner": "Primeva"}],
    "units": unitsA + unitsB + fighters + [tarantula], "events": events,
    "intent": {"map": "Terrain1", "player": {"faction": "Boscali", "aircraft": ["QuadVTOL1"], "air_start": True},
               "ends": ["Victory"], "time_s": {"max": END + 60},
               "waive": {"playable": "a probe, not a scenario: there is nothing to win, only behaviour to record",
                         "playable.feasibility": "the strikers are AI; the player's job is the delivery",
                         "playable.threats": "the site is aimed at the AI strikers, not at the player"}},
}
json.dump(spec, open(OUT, "w"), indent=1)
print(f"wrote {OUT}: {len(spec['units'])} units, {len(events)} events")
