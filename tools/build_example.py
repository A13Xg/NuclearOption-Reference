"""Build examples/heartland-units.json: a player and an AI aircraft, two vehicles, two ships and a container, placed the way the tests showed to be safe.
Run: python tools/build_example.py [--install]   (--install also copies it to the game's Missions folder as `example_units`)

- player Fighter1 in the air with the verified loadout (a mission needs an aircraft with playerControlled true)
- Maris Airport owned by Boscali, and one AI Fighter1 in the air 8 km east of it heading for it
- two ground vehicles on flat land, 3 m above the heightmap
- a patrol boat and a destroyer in open water at the map center
- a fuel container on the ground at the height verified in test_13
"""
import json
import math
import os
import sys

import mission_builder as mb
import terrain
import validate_mission as vm

MAP = "Terrain1"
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
cont = mb.base_unit("FuelContainer1", "Container_Fuel", "Boscali", cx, 240.9, cz)
m["containers"].append(cont)

r = vm.validate(m)
assert r["clean"], r
out = os.path.join(mb.ROOT, "examples", "heartland-units.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(m, f, indent=2)
    f.write("\n")
print("wrote", out, "- validator: clean")
if "--install" in sys.argv:
    mb.install("example_units", m, game=True)

# a second example: an armed AI Fighter1 kept flying by a Reach Waypoints objective that Mission Start starts, and a reinforcement named in a SpawnUnit outcome
c = mb.new_mission("Example: Mission Start starts a Reach Waypoints objective; an armed AI Fighter1 keeps flying; a SpawnUnit outcome names a reinforcement.")
mb.add_player(c)
load = list(mb.PLAYER_LOADOUT)
c["aircraft"].append(mb.aircraft_unit("Fighter1", "ai_patrol", -20000, 4000, -30000, load, speed=200.0))
c["aircraft"].append(mb.aircraft_unit("Fighter1", "reinforcement", -18000, 4000, -30000, load, speed=200.0, faction="Primeva"))
c["objectives"][0]["Outcomes"] = ["StartWaypoint"]
c["objectives"].append(mb.reach_waypoints("Waypoint", "Boscali", [(-30000, 0, -5000)], outcomes=["SpawnReinforcement"]))
c["outcomes"] += [mb.start_objective("StartWaypoint", ["Waypoint"]), mb.spawn_unit("SpawnReinforcement", ["reinforcement"])]
r = vm.validate(c)
assert r["ok"], r
out2 = os.path.join(mb.ROOT, "examples", "objective-chain.json")
with open(out2, "w", encoding="utf-8") as f:
    json.dump(c, f, indent=2)
    f.write(chr(10))
print("wrote", out2, "- validator ok; warnings:", sorted(w["id"] for w in r["rule_warnings"]))
