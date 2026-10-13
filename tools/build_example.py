"""Build the two example missions in examples/ (heartland-units.json and objective-chain.json) and check that the files in the repo are what this script builds.

Usage: python tools/build_example.py --check      # exit 1 when an example in the repo differs from what is built here, or is missing (the tests run this)
       python tools/build_example.py --write      # rewrite the examples
       add  --install  to copy the first example into the game's Missions folder as `example_units`

heartland-units.json: a player and an AI aircraft, two vehicles, two ships and a container, placed the way the tests showed to be safe.
- player Fighter1 in the air with the verified loadout (a mission needs an aircraft with playerControlled true)
- Maris Airport owned by Boscali, and one AI Fighter1 in the air 8 km east of it heading for it
- two ground vehicles on flat land, 3 m above the heightmap
- a patrol boat and a destroyer in open water at the map center
- a fuel container on the ground at the height verified in test_13
objective-chain.json: Mission Start starts a Reach Waypoints objective; an armed AI Fighter1 keeps flying; a SpawnUnit outcome names a reinforcement.
"""
import argparse
import json
import math
import os
import sys

import mission_builder as mb
import terrain
import validate_mission as vm

MAP = "Terrain1"
EXAMPLES = os.path.join(mb.ROOT, "examples")


class ExampleInvalid(Exception):
    pass


def _require(mission, name, key):
    r = vm.validate(mission)
    if not r[key]:
        raise ExampleInvalid(f"example {name} is not {key}: schema {r['schema_errors'][:2]} rules {[f['id'] for f in r['rule_failures']][:3]}")
    return r


def build_examples():
    """{file name: mission dict} for both examples. Raises ExampleInvalid when the validator does not accept one."""
    H = lambda x, z: terrain.height_at(MAP, x, z)
    m = mb.new_mission("Example: a player and an AI aircraft, two vehicles, two ships and a container on Heartland. Player Fighter1 in the air, vehicles on flat land, ships in open water, a container on the ground.")
    mb.add_player(m)
    # Boscali owns Maris Airport (minimal entry) so the AI fighter has somewhere to land instead of ejecting after about 19 s
    m["airbases"].append({"IsOverride": True, "faction": "Boscali", "UniqueName": "Maris Airport"})
    m["aircraft"].append(mb.aircraft_unit("Fighter1", "AI_Fighter", 21000, 2500, 19568, mb.PLAYER_LOADOUT, speed=150.0, rotation=mb.heading(270)))
    for i, key in enumerate(("MBT1", "Truck2-FT")):
        x, z = 7940 + i * 60, -21530
        m["vehicles"].append(mb.vehicle_unit(key, f"Vehicle_{key}", x, math.ceil((H(x, z) + 3) * 10) / 10, z))
    m["ships"].append(mb.vehicle_unit("PatrolBoat1", "Ship_PatrolBoat", 0, 3.0, 0))
    m["ships"].append(mb.vehicle_unit("Destroyer1", "Ship_Destroyer", 2000, 3.0, 0))
    cx, cz = 16000, -10950
    # y = 240.9 is the height verified in test_13: 8 m above the terrain measured in a replay. The heightmap reads 24 m lower here (208.9 against about 233).
    m["containers"].append(mb.base_unit("FuelContainer1", "Container_Fuel", "Boscali", cx, 240.9, cz))
    _require(m, "heartland-units.json", "clean")

    # a second example: an armed AI Fighter1 kept flying by a Reach Waypoints objective that Mission Start starts, and a reinforcement named in a SpawnUnit outcome
    c = mb.new_mission("Example: Mission Start starts a Reach Waypoints objective; an armed AI Fighter1 keeps flying; a SpawnUnit outcome names a reinforcement.")
    mb.add_player(c)
    load = list(mb.PLAYER_LOADOUT)
    c["aircraft"].append(mb.aircraft_unit("Fighter1", "ai_patrol", -20000, 4000, -30000, load, speed=200.0))
    c["aircraft"].append(mb.aircraft_unit("Fighter1", "reinforcement", -18000, 4000, -30000, load, speed=200.0, faction="Primeva"))
    c["objectives"][0]["Outcomes"] = ["StartWaypoint"]
    c["objectives"].append(mb.reach_waypoints("Waypoint", "Boscali", [(-30000, 0, -5000)], outcomes=["SpawnReinforcement"]))
    c["outcomes"] += [mb.start_objective("StartWaypoint", ["Waypoint"]), mb.spawn_unit("SpawnReinforcement", ["reinforcement"])]
    _require(c, "objective-chain.json", "ok")
    return {"heartland-units.json": m, "objective-chain.json": c}


def text_of(mission):
    return json.dumps(mission, indent=2) + chr(10)


def main(argv=None, out_dir=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="exit 1 when an example in the repo differs from what is built here")
    mode.add_argument("--write", action="store_true", help="rewrite the examples")
    ap.add_argument("--install", action="store_true", help="with --write: also copy the first example into the game's Missions folder as example_units")
    a = ap.parse_args(argv)
    out_dir = out_dir or EXAMPLES
    try:
        built = build_examples()
    except ExampleInvalid as e:
        print("ERROR:", e)
        return 1
    if a.check:
        bad = []
        for name, mission in built.items():
            path = os.path.join(out_dir, name)
            try:
                with open(path, encoding="utf-8", newline=None) as f:   # universal newlines: a CRLF checkout is the same file
                    current = f.read()
            except OSError:
                bad.append(f"{name}: missing")
                continue
            if current != text_of(mission):
                bad.append(f"{name}: differs from what build_example.py builds")
        for b in bad:
            print("STALE", b)
        print("examples are current" if not bad else "run python tools/build_example.py --write")
        return 1 if bad else 0
    os.makedirs(out_dir, exist_ok=True)
    for name, mission in built.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline=chr(10)) as f:
            f.write(text_of(mission))
        print("wrote", os.path.join(out_dir, name), "- validator ok")
    if a.install:
        mb.install("example_units", built["heartland-units.json"], game=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
