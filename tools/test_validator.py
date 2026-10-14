"""Regression tests for tools/validate_mission.py. Run: python tools/test_validator.py   (exit code 1 on any failure)

Needs only the repo. Covers: editor-saved missions (must be clean), synthetic missions with one deliberate defect each,
malformed input (must not raise), and the generated test missions in test_cases/ against expectations computed from their
manifests rather than from the rules.
"""
import copy
import glob
import json
import os
import sys

import grid
import mission_builder as mb
import terrain
import validate_mission as vm

ROOT = vm.ROOT
BASE = vm._load("examples", "empty-mission-both-factions.json")
LOAD = list(mb.PLAYER_LOADOUT)
failures = []
passed = 0


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(f"{name} {detail}")
        print("FAIL", name, detail)


def ids(entries):
    return {e["id"] for e in entries}


def mission(mutate=None, map_path="Terrain1", player=True):
    m = copy.deepcopy(BASE)
    m["MapKey"] = {"Type": "GameWorldPrefab", "Path": map_path}
    if player:  # a player aircraft far from everything else, so that player-can-spawn does not fire in every case
        m["aircraft"].append(mb.aircraft_unit("Fighter1", "Player0", 0, 8000, 0, LOAD, player=True))
    if mutate:
        mutate(m)
    return m


def find_site(map_name, want_land, clear=150):
    """A point on a 500 m lattice that is land (height > 30) or open water (height < -50 and no land within `clear` m)."""
    h = terrain._load(map_name)[1]
    for x in range(-int(h) + 2000, int(h) - 2000, 500):
        for z in range(-int(h) + 2000, int(h) - 2000, 500):
            here = terrain.height_at(map_name, x, z)
            if not vm.in_grid(map_name, x, z):
                continue
            if want_land and here > 30 and all(terrain.height_at(map_name, x + dx, z + dz) > 30 for dx in (-40, 0, 40) for dz in (-40, 0, 40)):
                return x, z, here
            if not want_land and here < -50 and vm.max_terrain_height_within(map_name, x, z, clear) <= 0:
                return x, z, here
    raise RuntimeError("no site")


LAND = find_site("Terrain1", True)
WATER = find_site("Terrain1", False)
NAVAL_WATER = find_site("Terrain_naval", False)
shore30 = (-37833, -10333)  # open water with land between 10 and 30 m away (checked below)
assert vm.max_terrain_height_within("Terrain1", *shore30, 30) > 0 >= vm.max_terrain_height_within("Terrain1", *shore30, 10)


# ---- 1. editor saves are clean ----------------------------------------------------------------------------------------
files = [os.path.join(ROOT, "examples", "empty-mission-both-factions.json")]
files += [f for f in glob.glob(os.path.join(ROOT, "test_cases", "block01_editor_saves", "*.json")) if "layout" not in f]
files += [f for f in glob.glob(os.path.join(ROOT, "test_cases", "block01_confirm", "*", "*.json")) if "meta" not in os.path.basename(f)]
for f in files:
    if "ClampProbe" in f:
        continue
    r = vm.validate(vm.load_mission(f))
    check("editor save is ok and warns only that a player has nothing to spawn in: " + os.path.basename(f),
          r["ok"] and ids(r["rule_warnings"]) <= {"player-can-spawn"} and not r["range_warnings"] and not r["unverified"],
          str(r["schema_errors"][:2] + r["rule_warnings"][:1]))
for f in glob.glob(os.path.join(ROOT, "test_cases", "block01_extremes", "editor_saved", "*", "*.json")):
    r = vm.validate(vm.load_mission(f))
    check("editor-saved extreme mission is ok with no range warning (editor-ranges.json was read from it): " + os.path.basename(f), r["ok"] and not r["range_warnings"], str(r["range_warnings"][:2]))
for f in [f for f in glob.glob(os.path.join(ROOT, "test_cases", "block01_extremes", "*", "*.json")) if "meta" not in os.path.basename(f)]:
    r = vm.validate(vm.load_mission(f))
    check("extreme editor save: ok with range warnings: " + os.path.basename(f), r["ok"] and len(r["range_warnings"]) >= 9, str(r["range_warnings"][:1]))
r = vm.validate(vm.load_mission(os.path.join(ROOT, "test_cases", "block01_confirm", "Heartland-ClampProbe", "Heartland-ClampProbe.json")))
check("ClampProbe: reversed thresholds warn, still ok", r["ok"] and "nuclear-thresholds-ordered" in ids(r["rule_warnings"]))

# ---- 2. one defect at a time ------------------------------------------------------------------------------------------
def case(name, m, errors=(), warnings=(), ok=None, unverified=0, clean=None):
    r = vm.validate(m)
    check(name + ": error ids", ids(r["rule_failures"]) == set(errors), f"got {sorted(ids(r['rule_failures']))} schema={r['schema_errors'][:2]} rule_errors={r['rule_errors']}")
    check(name + ": warning ids", ids(r["rule_warnings"]) == set(warnings), f"got {sorted(ids(r['rule_warnings']))}")
    check(name + ": no rule errors", not r["rule_errors"], str(r["rule_errors"]))
    if ok is not None:
        check(name + ": ok", r["ok"] == ok, str(r["schema_errors"][:2]))
    if clean is not None:
        check(name + ": clean", r["clean"] == clean)
    check(name + ": unverified count", len(r["unverified"]) == unverified, str(r["unverified"]))
    return r


case("untouched example with a player aircraft added", mission(), ok=True, clean=True)
case("untouched example with no player aircraft and no airbase", mission(player=False), warnings={"player-can-spawn"}, ok=True)
r = vm.validate(mission(lambda m: m.__setitem__("JsonVersion", 7)))
check("a JsonVersion other than 6 is a schema error", not r["ok"] and r["schema_errors"])
r = vm.validate(mission(lambda m: m.pop("outcomes")))
check("missing outcomes is a schema error", not r["ok"] and r["schema_errors"])
r = vm.validate(mission(lambda m: m.__setitem__("extra", 1)))
check("an extra top-level key is ignored by the game: no schema error, one warning", r["ok"] and {w["id"] for w in r["rule_warnings"]} >= {"unknown-fields-ignored"} and not r["schema_errors"], str(r))
case("both factions unjoinable", mission(lambda m: [f.__setitem__("preventJoin", True) for f in m["factions"]]), warnings={"joinable-faction-required"}, ok=True)
case("reversed nuclear thresholds", mission(lambda m: m["missionSettings"].update(nuclearEscalationThreshold=2000, strategicEscalationThreshold=1000)), warnings={"nuclear-thresholds-ordered"}, ok=True)
case("only Boscali in factions", mission(lambda m: m["factions"].pop()), warnings={"factions-boscali-and-primeva"}, ok=True)
case("bogus supply type", mission(lambda m: m["factions"][0]["supplies"].append({"UnitType": "Bogus", "Count": 1})), warnings={"faction-supply-types-known"}, ok=True)
case("bogus restricted aircraft", mission(lambda m: m["factions"][0].__setitem__("restrictions", {"aircraft": ["F99"], "weapons": []})), warnings={"faction-restricted-aircraft-known"}, ok=True)

# synthetic aircraft are player-controlled by default so that the AI-airbase rule does not fire on every case; pass player=False for an AI aircraft
air = lambda key, name, x, y, z, loadout, **kw: mb.aircraft_unit(key, name, x, y, z, loadout, **({"player": True} | kw))
case("valid Fighter1 loadout", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, LOAD, player=True))), clean=True, ok=True)
case("wrong case + disabled mount",
     mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, ["gun_20mm_internal", "aam2_double_internal", "bomb_cluster1_single", ""]))),
     errors={"loadout-key-known", "loadout-no-disabled-mounts"}, ok=False)
case("key valid only on another station", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, ["gun_20mm_internal", "AAM2_double_internal", "AAM1_internalx3", "bomb_500_single"]))),
     warnings={"loadout-key-in-station-options"}, ok=True)
case("short loadout list", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, LOAD[:2]))), warnings={"loadout-length-matches-stations"}, ok=True)
# extra entries beyond the station count are ignored by the game, so a disabled mount there is not reported
case("extra entries beyond the stations", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, LOAD + ["bomb_cluster1_single"]))), warnings={"loadout-length-matches-stations"}, ok=True)
case("UFO without event content", mission(lambda m: m["aircraft"].append(air("UFO", "U", 0, 5000, 0, ["", "", "", ""]))), errors={"aircraft-event-content"})
case("UFO with event content and its mounts", mission(lambda m: (m["missionSettings"].update(allowEventContent=True),
     m["aircraft"].append(air("UFO", "U", 0, 5000, 0, ["turret_ufo", "bomb_ufo_internal", "ufo_shield", "missile_ufo_internal"])))), clean=True, ok=True)
case("Genie without event content", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, ["gun_20mm_internal", "AAM2_double_internal", "AIR-2_Genie_single", ""]))),
     errors={"loadout-event-mounts-need-event-content"})
case("unknown aircraft type (no crash in loadout rules)", mission(lambda m: m["aircraft"].append(air("F99", "P", 0, 5000, 0, ["x"]))), errors={"unit-type-in-registry"})
case("unknown vehicle type", mission(lambda m: m["vehicles"].append(mb.vehicle_unit("NotAVehicle", "V", LAND[0], LAND[2] + 5, LAND[1]))), errors={"unit-type-in-registry"})
case("pilotDismounted as a container", mission(lambda m: m["containers"].append(mb.base_unit("pilotDismounted", "C", "Boscali", LAND[0], LAND[2] + 8, LAND[1]))),
     errors={"unit-type-in-registry"}, warnings=set(), ok=False)
case("empty loadout list", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, []))), warnings={"loadout-length-matches-stations"}, ok=True)
case("a key unknown to the registry in the right station is loadout-key-known only", mission(lambda m: m["aircraft"].append(air("Fighter1", "P", 0, 5000, 0, ["nonsense", "", "", ""]))), errors={"loadout-key-known"}, ok=False)

veh = lambda key, name, x, y, z, **kw: mb.vehicle_unit(key, name, x, y, z, **kw)
lx, lz, lh = LAND
wx, wz, wh = WATER
case("vehicle 3 m above ground on land", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh + 3, lz))), clean=True, ok=True)
case("vehicle 2.5 m above ground is not flagged", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh + 2.5, lz))), clean=True, ok=True)
case("vehicle 2.5 m below ground is not flagged", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh - 2.5, lz))), clean=True, ok=True)
case("vehicle 3.5 m below ground (just past the -3 limit)", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh - 3.5, lz))), warnings={"vehicles-not-buried"}, ok=True)
case("vehicle 1 m above ground is not flagged", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh + 1, lz))), clean=True, ok=True)
case("vehicle 3 m below ground", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, lh - 3, lz))), warnings={"vehicles-not-buried"}, ok=True)
case("vehicle on the sea floor (Hj80)", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 500, terrain.height_at("Terrain1", 500, 500) + 3, 500))), warnings={"vehicles-not-over-water"}, ok=True)
half = terrain._load("Terrain1")[1]
r = case("vehicle exactly on the east terrain edge is evaluated", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", half, terrain.height_at("Terrain1", half, 0) + 3, 0))), warnings={"vehicles-not-over-water"}, ok=True)
case("vehicle outside the terrain data but inside the grid", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 60000, 0, 0))), unverified=1, ok=True)
case("vehicle outside the grid", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 100000, 0, 0))), warnings={"units-inside-map-grid"}, unverified=1, ok=True)
case("vehicle without capture fields", mission(lambda m: m["vehicles"].append({k: v for k, v in veh("MBT1", "V", lx, lh + 3, lz).items() if not k.startswith("Capture")})), clean=True, ok=True)
r = vm.validate(mission(lambda m: m["aircraft"].append({k: v for k, v in air("Fighter1", "P", 0, 5000, 0, LOAD).items() if not k.startswith("Capture")})))
check("aircraft without capture fields loaded and spawned: no schema error", r["ok"] and not r["schema_errors"], str(r["schema_errors"]))
case("duplicate UniqueName", mission(lambda m: [m["vehicles"].append(veh("MBT1", "V", lx + i * 60, lh + 3, lz)) for i in range(2)]), errors={"unique-names"}, ok=False)
case("duplicate UniqueName across two unit lists", mission(lambda m: (m["vehicles"].append(veh("MBT1", "Same", lx, lh + 3, lz)), m["ships"].append(veh("Destroyer1", "Same", wx, 3, wz)))), warnings={"unique-names-across-unit-lists"}, ok=True)
cont = lambda name, y: (lambda m: m["containers"].append(mb.base_unit("FuelContainer1", name, "Boscali", lx, y, lz) | {"CaptureStrength": {"IsOverride": False, "Value": 0.0}, "CaptureDefense": {"IsOverride": False, "Value": 0.0}}))
case("container 30 m above the heightmap", mission(cont("C", lh + 30)), clean=True, ok=True)
case("container 8 m above the heightmap is not flagged", mission(cont("C", lh + 8)), clean=True, ok=True)
case("container 35 m above the heightmap", mission(cont("C", lh + 35)), clean=True, ok=True)
case("container 50.5 m below the heightmap", mission(cont("C", lh - 50.5)), errors={"containers-not-buried"}, warnings=set(), ok=False)
case("container 49 m below the heightmap", mission(cont("C", lh - 49)), clean=True, ok=True)
case("container 51 m below the heightmap", mission(cont("C", lh - 51)), errors={"containers-not-buried"}, warnings=set(), ok=False)

r = vm.validate(mission(lambda m: m["ships"].append({k: v for k, v in veh("Destroyer1", "S", wx, 3, wz).items() if not k.startswith("Capture")})))
check("ship without capture fields loaded and spawned: no schema error", r["ok"] and not r["schema_errors"], str(r["schema_errors"]))
case("destroyer in open water", mission(lambda m: m["ships"].append(veh("Destroyer1", "S", wx, 3, wz))), clean=True, ok=True)
case("destroyer 30 m offshore (land within 30 m)", mission(lambda m: m["ships"].append(veh("Destroyer1", "S", shore30[0], 3, shore30[1]))), warnings={"destroyer-in-water", "ships-clear-of-land"}, ok=True)
case("destroyer on land", mission(lambda m: m["ships"].append(veh("Destroyer1", "S", lx, 3, lz))), warnings={"destroyer-in-water", "ships-clear-of-land"}, ok=True)
case("patrol boat on land is only a warning", mission(lambda m: m["ships"].append(veh("PatrolBoat1", "S", lx, 3, lz))), warnings={"ships-clear-of-land"}, ok=True)
nx, nz, nh = NAVAL_WATER
case("destroyer in open water on Terrain_naval", mission(lambda m: m["ships"].append(veh("Destroyer1", "S", nx, 3, nz)), map_path="Terrain_naval"), clean=True, ok=True)
r = vm.validate(mission(lambda m: m.__setitem__("MapKey", {"Type": "None", "Path": ""})))
check("default MapKey resolves to Terrain1", r["map"] == "Terrain1" and r["ok"])
r = vm.validate(mission(lambda m: m.__setitem__("MapKey", {"Type": "None", "Path": "Terrain_naval"})))
check("mixed MapKey is rejected", not r["ok"] and r["map"] is None)

# ---- 3. malformed input never raises ----------------------------------------------------------------------------------
for name, bad in (("string MapKey", mission(lambda m: m.__setitem__("MapKey", "Terrain1"))), ("top-level list", []), ("top-level null", None),
                  ("string coordinate", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 0, 0, 0) | {"globalPosition": {"x": "a", "y": 0, "z": 0}}))),
                  ("unit that is not an object", mission(lambda m: m["vehicles"].append(5))),
                  ("factions that is not a list", mission(lambda m: m.__setitem__("factions", 3))),
                  ("NaN position", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", float("nan"), 0, 0)))),
                  ("infinite altitude", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, float("inf"), lz))))):
    try:
        r = vm.validate(bad)
        check("malformed input is rejected without raising: " + name, not r["ok"] and not r["rule_errors"], str(r["rule_errors"]))
    except Exception as e:
        check("malformed input is rejected without raising: " + name, False, repr(e))

# file loading
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    p = os.path.join(tmp, "bom.json")
    with open(p, "wb") as f:
        f.write(b"\xef\xbb\xbf" + json.dumps(BASE).encode("utf-8"))
    check("UTF-8 BOM file loads", vm.validate(vm.load_mission(p))["ok"])
    p2 = os.path.join(tmp, "nan.json")
    with open(p2, "w", encoding="utf-8") as f:
        f.write(json.dumps(BASE).replace('"windSpeed": 0.0', '"windSpeed": NaN'))
    try:
        vm.load_mission(p2)
        check("NaN in a file is rejected", False)
    except ValueError:
        check("NaN in a file is rejected", True)

# ---- 4. generated test missions, expectations from the manifests ---------------------------------------------------------
def gen(name):
    with open(os.path.join(ROOT, "test_cases", name, name + ".json"), encoding="utf-8") as f:
        m = json.load(f)
    mp = os.path.join(ROOT, "test_cases", name, "manifest.json")
    manifest = None
    if os.path.exists(mp):
        with open(mp, encoding="utf-8") as f:
            manifest = json.load(f)
    return m, manifest, vm.validate(m)


m, man, r = gen("test_13_identity_containers")
check("test_13: ok, and the only warning is the containers placed 8 m above the measured ground", r["ok"] and not r["rule_failures"] and ids(r["rule_warnings"]) <= {"player-can-spawn"}, str(r["rule_failures"] + r["rule_warnings"]))

m, man, r = gen("test_14_loadout_probe")
unknown = {"probe_B_invalid_key", "probe_G_case_variant"}
other_station = {"probe_C_key_on_wrong_station", "probe_I_multirole_shifted_6"}
bad_len = {"probe_D_too_short", "probe_E_too_long", "probe_F_empty_array", "probe_I_multirole_shifted_6"}
by = {f["id"]: f for f in r["rule_failures"] + r["rule_warnings"]}
check("test_14: keys the registry does not know", set(by["loadout-key-known"]["offenders"]) == unknown, str(by.get("loadout-key-known")))
check("test_14: keys valid only on another station", set(by["loadout-key-in-station-options"]["offenders"]) == other_station, str(by.get("loadout-key-in-station-options")))
check("test_14: wrong-length probes", set(by["loadout-length-matches-stations"]["offenders"]) == bad_len)

for name in ("test_16a_loadouts_all", "test_16b_loadouts_all", "test_17_loadouts_flagged"):
    m, man, r = gen(name)
    mounts = vm._data_init()["mounts"]
    allow = m["missionSettings"]["allowEventContent"]
    expect_disabled, expect_event = set(), set()
    for a in m["aircraft"]:
        n = len(vm._data_init()["stations"][a["type"]])
        for i, s in enumerate(a["savedLoadout"]["Selected"][:n]):
            mt = mounts.get(s["Key"])
            if mt and mt["disabled"]:
                expect_disabled.add(a["UniqueName"])
            if mt and mt["requires_event_content"] and not allow:
                expect_event.add(a["UniqueName"])
    refused = sum(1 for a in m["aircraft"] for s_ in a["savedLoadout"]["Selected"][:len(vm._data_init()["stations"][a["type"]])]
                  if mounts.get(s_["Key"]) and (mounts[s_["Key"]]["disabled"] or (mounts[s_["Key"]]["requires_event_content"] and not allow)))
    # BULK_RESULTS.md: warnings predicted from the flags 20, 22, 46 and logged 20, 22, 46
    check(name + ": refused mounts equal the count predicted from the flags and logged in the game", refused == {"test_16a_loadouts_all": 20, "test_16b_loadouts_all": 22, "test_17_loadouts_flagged": 46}[name], str(refused))
    by = {f["id"]: f for f in r["rule_failures"]}
    check(name + ": disabled-mount offenders", set(by["loadout-no-disabled-mounts"]["offenders"]) == expect_disabled)
    check(name + ": event-mount offenders", set((by.get("loadout-event-mounts-need-event-content") or {"offenders": []})["offenders"]) == expect_event)
    check(name + ": no unknown-key errors", "loadout-key-known" not in by)
    check(name + ": no key-in-station findings", "loadout-key-in-station-options" not in ids(r["rule_warnings"]))

m, man, r = gen("test_15_placement")
manifest = {e["name"]: e for e in man}
buried = {n for n, e in manifest.items() if e["category"] in ("settle", "offset") and e["placed_minus_terrain"] <= -3.0}
by = {f["id"]: f for f in r["rule_failures"] + r["rule_warnings"]}
check("test_15: buried vehicles", set(by["vehicles-not-buried"]["offenders"]) == buried, str(by["vehicles-not-buried"]["offenders"]))
dest_land = {n for n, e in manifest.items() if e["category"] == "ship" and e["type"] == "Destroyer1" and (e["terrain_at"] > 0 or e["name"].endswith("-30"))}  # the -30 m destroyer was destroyed too
check("test_15: destroyers on land", set(by["destroyer-in-water"]["offenders"]) == dest_land, str(by["destroyer-in-water"]["offenders"]))

m, man, r = gen("test_11_identity_standard")
by = {f["id"]: f for f in r["rule_failures"]}
check("test_11: the two disabled vehicles and the UFO are errors",
      any("RadarContainer1" in n for n in by["unit-type-in-registry"]["offenders"]) and any("SAMTurret1" in n for n in by["unit-type-in-registry"]["offenders"])
      and by["aircraft-event-content"]["offenders"] == ["air_UFO"])
m, man, r = gen("test_12_identity_eventcontent")
check("test_12: UFO allowed", "aircraft-event-content" not in ids(r["rule_failures"]))



# older tests that were run in the game and whose replays were read: a vehicle placed below the heightmap fell through and
# was destroyed (test_04); a vehicle given its display name instead of its key did not spawn (test_03, test_05)
m, man, r = gen("test_04_ground_vehicles_multi_type")
by = {f["id"]: f for f in r["rule_failures"] + r["rule_warnings"]}
check("test_04: the vehicle placed below the heightmap is flagged as buried", by["vehicles-not-buried"]["offenders"] == ["Vehicle_Repair_Truck"] and not r["rule_failures"])
for name in ("test_03_unit_destruction_and_spawn", "test_05_visibility_range_test"):
    m, man, r = gen(name)
    by = {f["id"]: f for f in r["rule_failures"]}
    check(name + ": the Spearhead units are unknown types", by["unit-type-in-registry"]["offenders"] and all("Spearhead" in o for o in by["unit-type-in-registry"]["offenders"]))


# found by checking the game's own shipped missions (TODO O31): an aircraft with faction Neutral (14. To Sink a Carrier) and an empty UniqueName (Tutorial 1)
_neutral_air = mission(lambda m: m["aircraft"].append(dict(copy.deepcopy(m["aircraft"][-1]), UniqueName="NeutralAir", faction="Neutral", playerControlled=False)))
check("an aircraft with faction Neutral is not a schema error (the game's own mission 14 has one)", not vm._schema_split(_neutral_air)[0], str(vm._schema_split(_neutral_air)[0]))
_empty_name = mission(lambda m: m["aircraft"][-1].__setitem__("UniqueName", ""))
check("an empty UniqueName is a warning, not a schema error (the game's own Tutorial 1 has one)", not vm._schema_split(_empty_name)[0] and "unit-names-not-empty" in {w["id"] for w in vm.validate(_empty_name)["rule_warnings"]} and vm.validate(_empty_name)["ok"], str(vm.validate(_empty_name)["rule_warnings"]))
check("a mission whose units are all named has no unit-names-not-empty warning", "unit-names-not-empty" not in {w["id"] for w in vm.validate(mission())["rule_warnings"]})

# a misspelt field in buildings, scenery, missiles and pilots is reported (these lists are closed to the fields of the game's SavedBuilding, SavedScenery, SavedMissile and SavedPilot classes; GPT-Audit A03)
_q = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}
_unit = lambda n, **kw: dict({"type": "t", "faction": "", "UniqueName": n, "globalPosition": {"x": 0.0, "y": 0.0, "z": 0.0}, "rotation": _q}, **kw)
for _list, _good, _typo in (("buildings", {"capturable": True, "Airbase": "", "factoryOptions": {"productionType": "", "productionTime": 900.0}, "inventory": {"StoredList": []}}, "capturble"),
                            ("scenery", {"indestructible": True}, "indestructable"),
                            ("missiles", {"startingSpeed": 100.0, "targetUnitName": "A", "guidingUnit": "A"}, "targetUnit"),
                            ("pilots", {"CaptureStrength": {"IsOverride": False, "Value": 0.0}}, "pilotName")):
    _m = mission(lambda m, L=_list, g=_good: m.__setitem__(L, [_unit("U1", **g)]))
    check(f"{_list}: every field of the game's class is known to the schema", not vm.unknown_fields(_m), str(vm.unknown_fields(_m)))
    _m2 = mission(lambda m, L=_list, t=_typo: m.__setitem__(L, [_unit("U1", **{t: True})]))
    check(f"{_list}: a misspelt field ({_typo}) is reported as an unknown field", any(_typo in u for u in vm.unknown_fields(_m2)), str(vm.unknown_fields(_m2)))
    check(f"{_list}: a misspelt field is a warning, never a schema error (the game ignores it)", not vm._schema_split(_m2)[0])
check("a nested misspelt field in factoryOptions is reported", any("productionTim" in u for u in vm.unknown_fields(mission(lambda m: m.__setitem__("buildings", [_unit("U1", factoryOptions={"productionTim": 1.0})])))))

m, man, r = gen("test_19_buildings_scenery")
check("test_19: buildings and scenery in all three shapes are clean", r["clean"] and len(m["buildings"]) == 66 and len(m["scenery"]) == 114, str(r["schema_errors"][:2]))


m, man, r = gen("test_20_ships_shore")
veh_rows = [e for e in man if e["category"] == "vehicle"]
over_water = {e["name"] for e in veh_rows if e["heightmap"] <= 7}  # all of these vanished at spawn (PLACEMENT_RESULTS): 5 over water, 5 at 2.9-6.4 m
near_coast = {e["name"] for e in veh_rows if e["heightmap"] <= 15}
by = {f["id"]: f for f in r["rule_failures"] + r["rule_warnings"]}
check("test_20: the vehicles that vanished are flagged as over water", set(by["vehicles-not-over-water"]["offenders"]) == over_water and len(over_water) == 10, str(by.get("vehicles-not-over-water")))
check("test_20: the vehicles that spawned (heightmap 7.6 m and above) are not errors", all(e["heightmap"] >= 7.6 for e in veh_rows if e["name"] not in over_water))
dest_land = {e["name"] for e in man if e["category"] == "ship" and e["type"] == "Destroyer1" and (e["heightmap"] > 0 or e["name"].endswith("-30"))}  # the -30 m destroyer was destroyed too
check("test_20: destroyer on land", set(by["destroyer-in-water"]["offenders"]) == dest_land)


# exclusive stations (test_21 / test_21b): filling stations that exclude each other empties the group in the editor
m, man, r = gen("test_21_precluding_loadouts")
by = {f["id"]: f for f in r["rule_failures"]}
by = {f["id"]: f for f in r["rule_warnings"]}
check("test_21: the six _all aircraft are flagged, the _compatible ones are not",
      set(by["loadout-exclusive-stations"]["offenders"]) == {e["name"] for e in man if e["name"].endswith("_all")} and len(by["loadout-exclusive-stations"]["offenders"]) == 6)
m, man, r = gen("test_21b_exclusive_singles")
check("test_21b: single exclusive stations and non-conflicting pairs raise no loadout finding", r["ok"] and not (ids(r["rule_warnings"]) & {"loadout-exclusive-stations", "loadout-key-in-station-options"}), str(r["rule_failures"] + r["rule_warnings"]))
dk = vm._data_init()["stations"]["Darkreach"]
pick = lambda i: next(k for k in dk[i]["options"] if k and not vm.mount_flag(k, "disabled") and not vm.mount_flag(k, "requires_event_content"))
case("Darkreach with stations 1 and 2 filled (they do not exclude each other)", mission(lambda m: m["aircraft"].append(air("Darkreach", "D", 0, 5000, 0, ["", pick(1), pick(2), ""]))), clean=True, ok=True)
case("Darkreach with stations 0 and 1 filled (they exclude each other)", mission(lambda m: m["aircraft"].append(air("Darkreach", "D", 0, 5000, 0, [pick(0), pick(1), "", ""]))), warnings={"loadout-exclusive-stations"}, ok=True)
# UtilityHelo1 station 3 excludes 4 and 5; its station 3 offers disabled mounts (RadarContainerx1), so a disabled key there does not conflict
uh = vm._data_init()["stations"]["UtilityHelo1"]
uh_ok = next(k for k in uh[4]["options"] if k and not vm.mount_flag(k, "disabled") and not vm.mount_flag(k, "requires_event_content"))
case("a disabled mount is refused, so it does not conflict with its exclusion partner",
     mission(lambda m: m["aircraft"].append(air("UtilityHelo1", "U", 0, 5000, 0, ["", "", "", "RadarContainerx1", uh_ok] + [""] * (len(uh) - 5)))), errors={"loadout-no-disabled-mounts"}, ok=False)
case("exclusion partner given a key from the wrong station is not loaded, so no conflict", mission(lambda m: m["aircraft"].append(air("Darkreach", "D", 0, 5000, 0, [pick(0), "nonsense", "", ""]))), errors={"loadout-key-known"}, ok=False)


# native airbases (block08): the editor save is clean; an unknown name warns; neutral/other factions are schema errors
r = vm.validate(vm.load_mission(os.path.join(ROOT, "test_cases", "block08_airbases", "Heartland-NativeAirbase.json")))
check("Heartland-NativeAirbase (editor save) is ok, and a joinable faction owns an airbase so the player can spawn", r["clean"], str(r["schema_errors"][:2] + r["rule_warnings"]))


def add_airbase(name, faction="Boscali", override=True):
    return lambda m: m["airbases"].append({"UniqueName": name, "faction": faction, "IsOverride": override})


case("minimal airbase entry (UniqueName, faction, IsOverride true; the entry tested in test_24b)", mission(add_airbase("Maris Airport")), clean=True, ok=True)
case("airbase name that is not a native airbase", mission(add_airbase("Nowhere Field")), warnings={"airbase-names-known"}, ok=True)
r = vm.validate(mission(add_airbase("Maris Airport", "Martians")))
check("airbase with an unknown faction is a schema error", not r["ok"] and r["schema_errors"])
for neutral in ("Neutral", "None", ""):
    r = vm.validate(mission(add_airbase("Maris Airport", neutral)))
    check(f"airbase faction {neutral!r} (written by the Mission Editor) is accepted", r["ok"], str(r["schema_errors"][:1]))
    r = vm.validate(mission(lambda m, n=neutral: m["vehicles"].append(veh("MBT1", "V", lx, lh + 3, lz, faction=n))))
    check(f"vehicle faction {neutral!r} is accepted", r["ok"], str(r["schema_errors"][:1]))
r = vm.validate(mission(lambda m: m["aircraft"].append(air("Fighter1", "A", 0, 5000, 0, LOAD, faction="Neutral"))))
check("an aircraft faction Neutral is accepted (the game's own mission 14 has one); a faction that is not a faction is a schema error", not [e for e in vm._schema_split(mission(lambda m: m["aircraft"].append(air("Fighter1", "A", 0, 5000, 0, LOAD, faction="Neutral"))))[0]]
      and not vm.validate(mission(lambda m: m["aircraft"].append(air("Fighter1", "A", 0, 5000, 0, LOAD, faction="Zorg"))))["ok"])
r = vm.validate(mission(lambda m: m["vehicles"].append({k: v for k, v in veh("MBT1", "V", lx, lh + 3, lz).items() if k != "waypoints"})))
check("a vehicle without waypoints is accepted (the editor omits the field)", r["ok"], str(r["schema_errors"][:1]))
r = vm.validate(mission(lambda m: m["vehicles"].append({k: v for k, v in veh("MBT1", "V", lx, lh + 3, lz).items() if k != "holdPosition"})))
check("a vehicle without holdPosition loaded and spawned: no schema error", r["ok"] and not r["schema_errors"], str(r["schema_errors"]))
custom = lambda name, faction="Boscali", **kw: (lambda m: m["airbases"].append({"UniqueName": name, "faction": faction, "IsOverride": False, **kw}))
rwy = {"runways": [{"Name": "09", "Start": {"x": 0.0, "y": 0.0, "z": 0.0}, "End": {"x": 1000.0, "y": 0.0, "z": 0.0}, "Width": 30.0, "Landing": True, "Takeoff": True,
                    "Arrestor": False, "Reversable": True, "SkiJump": False, "exitPoints": []}]}
case("an author-made airbase with a runway gives the faction a place to land and the player a place to spawn", mission(custom("My Strip", **rwy), player=False), warnings=set(), ok=True)
case("an author-made airbase entry without runways still makes a player spawn possible (air-spawn airbases exist in editor-written missions)", mission(custom("My Strip"), player=False), clean=True, ok=True)
ai_f = lambda m: m["aircraft"].append(air("Fighter1", "A", 0, 5000, 0, LOAD, player=False))
rwy16 = {"runways": [dict(rwy["runways"][0], End={"x": 1600.0, "y": 0.0, "z": 0.0})]}
case("AI Fighter1 beside a 1,600 m author-made runway: Fighter1 came to rest on one", mission(lambda m: (custom("My Strip", **rwy16)(m), ai_f(m))), clean=True, ok=True)
case("AI Fighter1 beside a 1,000 m author-made runway: not seen (destroyed on 600-1,200 m runways)", mission(lambda m: (custom("My Strip", **rwy)(m), ai_f(m))), warnings={"ai-aircraft-landing-not-observed"}, ok=True)
case("AI COIN beside an author-made airbase with a runway: COIN was not seen on one", mission(lambda m: (custom("My Strip", **rwy)(m), m["aircraft"].append(air("COIN", "A", 0, 5000, 0, [""] * vm.station_count("COIN"), player=False)))),
     warnings={"ai-aircraft-landing-not-observed"}, ok=True)


def hooked(hook, ship="FleetCarrier1"):
    def f(m):
        m["ships"].append(veh(ship, "S", wx, 3, wz))
        lo = mb.loadout_for("Multirole1", True, hook)
        m["aircraft"].append(air("Multirole1", "A", wx + 3000, 1500, wz, lo, player=False))
    return f


case("armed Multirole1 with its tail hook beside a FleetCarrier1: seen landing there", mission(hooked(True)), clean=True, ok=True)
case("armed Multirole1 without the hook beside a FleetCarrier1: it did not land there", mission(hooked(False)), warnings={"ai-aircraft-landing-not-observed"}, ok=True)
case("AI Fighter1 whose faction owns only K92 Highway Strip: destroyed at about 19 s in every run, so an error (and not an observed landing)", mission(lambda m: (add_airbase("K92 Highway Strip")(m), ai_f(m))),
     errors={"ai-aircraft-only-refusing-airbase"}, warnings={"ai-aircraft-landing-not-observed"}, ok=False)
case("the same Fighter1 when its faction also owns Maris Airport: no error", mission(lambda m: (add_airbase("K92 Highway Strip")(m), add_airbase("Maris Airport")(m), ai_f(m))), clean=True, ok=True)
case("AI COIN at K92 Highway Strip only: COIN was not seen destroyed there (it was still moving), so no error", mission(lambda m: (add_airbase("K92 Highway Strip")(m), m["aircraft"].append(air("COIN", "A", 0, 5000, 0, [""] * vm.station_count("COIN"), player=False)))),
     warnings={"ai-aircraft-landing-not-observed"}, ok=True)
for _t in ("Darkreach", "FastBomber1", "Multirole1"):
    for _ab in ("K92 Highway Strip", "Dustbowl Highway Strip", "South Boscali General Aviation"):
        case(f"AI {_t} whose faction owns only {_ab} is an error", mission(lambda m, t=_t, ab=_ab: (add_airbase(ab)(m), m["aircraft"].append(air(t, "A", 0, 5000, 0, [""] * vm.station_count(t), player=False)))),
             errors={"ai-aircraft-only-refusing-airbase"}, warnings={"ai-aircraft-landing-not-observed"}, ok=False)
_extra_obj = mission(lambda m: (m["objectives"].append({**mb.wait_seconds("W", "Boscali", 5), "faction": "Primeva"}), m["outcomes"].append({**mb.show_message("M", "x"), "colour": 1})))
_r = vm.validate(_extra_obj)
check("a field the schema does not list on an objective or an outcome is warned about (ops used to write a lowercase faction beside Faction and the file was clean)",
      "unknown-fields-ignored" in ids(_r["rule_warnings"]) and any("objectives/" in o and "faction" in o for o in vm.unknown_fields(_extra_obj)) and any("outcomes/" in o and "colour" in o for o in vm.unknown_fields(_extra_obj)), str(vm.unknown_fields(_extra_obj)))
check("the fields every objective and outcome Type is allowed are not flagged (a mission built from every builder is clean)", not [u for u in vm.unknown_fields(mission(lambda m: (
    m["objectives"].extend([mb.wait_seconds("W", "Boscali", 5), mb.destroy_units("D", "Boscali", ["x"]), mb.reach_waypoints("R", "Boscali", [(0, 0, 0)]), mb.capture_airbase("C", "Boscali", ["Maris Airport"]),
                            mb.complete_other("CO", "Boscali", ["W"]), mb.dialogue_box("DB", "Boscali", "t", "b"), mb.reach_units("RU", "Boscali", ["x"]), mb.crash_aircraft("CA", "Boscali"),
                            mb.spot_unit("SP", "Boscali", ["x"]), mb.successful_sortie("SS", "Boscali")]),
    m["outcomes"].extend([mb.start_objective("o1", ["W"]), mb.spawn_unit("o2", ["x"]), mb.show_message("o3", "x"), mb.end_game("o4"), mb.give_score("o5"), mb.remove_unit("o6", ["x"]), mb.reveal_unit("o7", ["x"]),
                          mb.stop_or_complete("o8", ["W"]), mb.modify_airbase("o9", "Maris Airport", disabled=True), mb.modify_environment("o10", weather=0.5), mb.modify_faction("o11", killReward=1)])))) if "objectives/" in u or "outcomes/" in u])
_rules = {r["id"]: r for r in vm._data_init()["rules"]}
check("rule ai-aircraft-landing-not-observed no longer says Maris Airport is the only native airbase run", "only native airbase run" not in _rules["ai-aircraft-landing-not-observed"]["description"] and "other native airbases were not run" not in _rules["ai-aircraft-landing-not-observed"]["description"])
check("rule ai-aircraft-need-friendly-airbase no longer says the author-made airbase was not run, or that every landing run was empty-loaded", "not run here" not in _rules["ai-aircraft-need-friendly-airbase"]["description"] and "empty loadouts" not in _rules["ai-aircraft-need-friendly-airbase"]["description"])
import ast as _ast
_allowed = set(vm._HELPERS) | {"mission", "map_name", "all", "any", "len", "min", "max", "sum", "enumerate", "range", "abs", "set", "sorted", "not", "True", "False", "None"}
_bad_names = []
for _rid, _r2 in _rules.items():
    _tree = _ast.parse(_r2["expr"], mode="eval")
    _bound = {n.id for c in _ast.walk(_tree) if isinstance(c, _ast.comprehension) for n in _ast.walk(c.target) if isinstance(n, _ast.Name)}
    _bad_names += [(_rid, n.id) for n in _ast.walk(_tree) if isinstance(n, _ast.Name) and n.id not in _allowed | _bound]
check("rules.json names every helper the evaluator provides", all(h in vm._load("rules.json")["helpers"] for h in vm._HELPERS), str([h for h in vm._HELPERS if h not in vm._load("rules.json")["helpers"]]))
check("every rule expression uses only the helpers, the mission and the few builtins the evaluator allows", not _bad_names, str(_bad_names[:5]))
WPOBJ = {"Type": "ReachWaypoints", "UniqueName": "WP", "Faction": "Boscali", "DisplayName": "WP", "Hidden": False, "Outcomes": [], "completeOrder": "InOrder",
         "completeSomePercent": 0.5, "completeOnEnterRange": False, "waypoints": [{"Position": {"x": 0.0, "y": 0.0, "z": 0.0}, "Range": 1000.0}]}


def wp_started(m):
    ai_f(m)
    m["objectives"].append(copy.deepcopy(WPOBJ))
    m["objectives"][0]["Outcomes"] = ["Go"]  # Mission Start -> StartObjective -> WP
    m["outcomes"].append({"Type": "StartObjective", "UniqueName": "Go", "objectivesToStart": ["WP"]})


case("armed Fighter1 with a started Reach Waypoints objective of its faction is not flagged as lost", mission(wp_started), warnings={"ai-aircraft-landing-not-observed"}, ok=True)
case("a player aircraft that only a SpawnUnit outcome brings in is not there at the start", mission(lambda m: (m["outcomes"].append({"Type": "SpawnUnit", "UniqueName": "Sp", "UnitsToSpawn": ["Player0"]})), player=True),
     warnings={"player-can-spawn"}, ok=True)
def du_started(m):
    ai_f(m)
    m["vehicles"].append(veh("MBT1", "Tgt", lx, lh + 3, lz))
    m["objectives"].append({"Type": "DestroyUnits", "UniqueName": "DU", "Faction": "Boscali", "DisplayName": "DU", "Hidden": False, "Outcomes": [], "completeOrder": "CompleteAll",
                            "completeSomePercent": 0.5, "targetUnits": ["Tgt"]})
    m["objectives"][0]["Outcomes"] = ["Go"]
    m["outcomes"].append({"Type": "StartObjective", "UniqueName": "Go", "objectivesToStart": ["DU"]})


case("armed Fighter1 with a started Destroy Units objective of its faction is not flagged as lost (kept flying 60 s in session 14)", mission(du_started), warnings={"ai-aircraft-landing-not-observed"}, ok=True)
case("the same objective that nothing starts does not keep it flying", mission(lambda m: (ai_f(m), m["objectives"].append(copy.deepcopy(WPOBJ)))),
     warnings={"ai-aircraft-need-friendly-airbase", "ai-aircraft-landing-not-observed"}, ok=True)
case("the same objective belonging to the other faction does not keep it flying",
     mission(lambda m: (ai_f(m), m["objectives"].append({"Type": "ReachWaypoints", "UniqueName": "WP", "Faction": "Primeva", "DisplayName": "WP", "Hidden": False, "Outcomes": [], "completeOrder": "InOrder",
                                                         "completeSomePercent": 0.5, "completeOnEnterRange": False, "waypoints": [{"Position": {"x": 0.0, "y": 0.0, "z": 0.0}, "Range": 1000.0}]}))),
     warnings={"ai-aircraft-need-friendly-airbase", "ai-aircraft-landing-not-observed"}, ok=True)
case("a ship's airbase entry has a known name", mission(lambda m: m["airbases"].append({"UniqueName": "<UNIT_AIRBASE>++ship_X", "faction": "Boscali", "IsOverride": True})), warnings=set(), ok=True)
case("aircraft outside the map grid are not reported", mission(lambda m: m["aircraft"][0]["globalPosition"].update(x=500000.0)), clean=True, ok=True)
case("a vehicle outside the map grid is reported", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 500000, 0, 0))), warnings={"units-inside-map-grid"}, unverified=1, ok=True)
case("ModifyAirbase may leave Value out of an override it does not use",
     mission(lambda m: m["outcomes"].append({"Type": "ModifyAirbase", "UniqueName": "MA", "airbase": "Maris Airport", "capturable": {"IsOverride": False, "Value": False},
                                              "captureDefense": {"IsOverride": False, "Value": 0.0}, "disabled": {"IsOverride": False, "Value": False}, "faction": {"IsOverride": True}})),
     clean=True, ok=True)

# missions the Mission Editor saved (Steam Workshop items written by people, not the ones other AI tools wrote): no schema error is allowed
import re
import paths
import survey_missions
WORKSHOP = paths.WORKSHOP
SKIPPED = []
if not os.path.isdir(WORKSHOP):
    SKIPPED.append("Workshop missions (folder not found: " + WORKSHOP + ")")
if os.path.isdir(WORKSHOP):
    seen = 0
    for dp, _, fs in os.walk(WORKSHOP):
        for f in fs:
            if f.endswith(".json") and f not in ("meta.json", "workshop.json") and "layout" not in f and not re.search(survey_missions.AI_AND_TEST, os.path.join(dp, f)) and not survey_missions.generated_here(os.path.join(dp, f)):
                try:
                    mw = vm.load_mission(os.path.join(dp, f))
                except Exception:
                    continue
                if isinstance(mw, dict) and mw.get("JsonVersion") == 6:
                    seen += 1
                    rw = vm.validate(mw)
                    check("Workshop mission has no schema error: " + f[:50], not rw["schema_errors"] and not rw["rule_errors"], str((rw["schema_errors"] + [str(rw["rule_errors"])])[:2]))
    check("Workshop missions were found", seen >= 1)


r = vm.validate(mission(lambda m: m["airbases"].append({"UniqueName": "Maris Airport", "faction": "Boscali"})))
check("airbase entry without IsOverride is a schema error", not r["ok"] and any("IsOverride" in e for e in r["schema_errors"]))
case("player can spawn through an owned airbase: no player aircraft", mission(add_airbase("Maris Airport"), player=False), clean=True, ok=True)


def own_but_unjoinable(m):
    add_airbase("Maris Airport")(m)
    for f in m["factions"]:
        f["preventJoin"] = f["factionName"] == "Boscali"


case("an airbase owned by a faction nobody can join gives the player no place", mission(own_but_unjoinable, player=False), warnings={"player-can-spawn"}, ok=True)
case("a Heartland airbase name on Ignus Archipelago is unknown there and does not count", mission(add_airbase("Maris Airport"), map_path="Terrain_naval", player=False),
     warnings={"airbase-names-known"}, ok=True)
case("an Ignus airbase entry gives the player a place to spawn (an entry on Ignus was run)", mission(add_airbase("City Airport"), map_path="Terrain_naval", player=False), clean=True, ok=True)
case("AI Fighter1 beside City Airport on Ignus: Fighter1 was seen landing there", mission(lambda m: (add_airbase("City Airport")(m), ai_f(m)), map_path="Terrain_naval"), clean=True, ok=True)
IGNUS = {"City Airport", "SE Airbase", "NW Airbase", "Island7 Airstrip", "Island9 Airstrip", "Island14 Airstrip", "SW Airbase", "NE Airbase", "Island5 Airstrip"}
HEARTLAND = {"North Boscali Airbase", "South Boscali General Aviation", "Vigil Cay Naval Airbase", "Agrapol Airbase", "Sandrift Airbase", "Maris Airport",
             "K92 Highway Strip", "Dustbowl Highway Strip"}
check("native airbase names (Player.log RegisterAirbase lines)", vm._data_init()["airbases"]["Terrain_naval"] == IGNUS and vm._data_init()["airbases"]["Terrain1"] == HEARTLAND)
case("airbase names are unique", mission(lambda m: (add_airbase("Maris Airport")(m), add_airbase("Maris Airport", "Primeva")(m))), errors={"unique-names"}, ok=False)


# AI aircraft need a friendly airbase (test_22, 23, 24)
m, man, r = gen("test_24c_no_airbase")
by = {f["id"]: f for f in r["rule_warnings"]}
check("test_24c: the 13 AI aircraft are flagged (no airbase)", len(by["ai-aircraft-need-friendly-airbase"]["offenders"]) == 13)
for n in ("test_24a_maris_full", "test_24b_maris_minimal"):
    m, man, r = gen(n)
    by = {f["id"]: f for f in r["rule_warnings"]}
    check(n + ": the faction owns Maris Airport, no AI-airbase warning", "ai-aircraft-need-friendly-airbase" not in ids(r["rule_warnings"]))
    # UtilityHelo1 ejected at 25 s near Maris in every run; SmallFighter1 landed in one of two runs, so it is not flagged
    want = {e["name"] for e in man if e["type"] == "UtilityHelo1"}
    check(n + ": only UtilityHelo1 is flagged as not seen landing",
          set(by["ai-aircraft-landing-not-observed"]["offenders"]) == want and len(want) == 1, str(by.get("ai-aircraft-landing-not-observed")))
m, man, r = gen("test_23a_ai_ships")
by = {f["id"]: f for f in r["rule_warnings"]}
check("test_23a: the faction owns carriers, a destroyer and a frigate, no AI-airbase warning", "ai-aircraft-need-friendly-airbase" not in ids(r["rule_warnings"]))
fighters = {e["name"] for e in man if e["type"] == "Fighter1"}
check("test_23a: every Fighter1 is flagged as not seen landing (none landed on a ship)",
      len(fighters) == 8 and fighters <= set(by["ai-aircraft-landing-not-observed"]["offenders"]), str(by.get("ai-aircraft-landing-not-observed")))
# which (aircraft, ship) pairs were seen: COIN on carriers, QuadVTOL1 on carriers and Destroyer1, UtilityHelo1 on Destroyer1 and Frigate1, ...
def ai_with(aircraft_type, ship_type=None, airbase=False):
    def f(m):
        stations = vm._data_init()["stations"][aircraft_type]
        ax, az = (wx + 50, wz) if ship_type else (0, 0)  # beside the ship, as in the runs
        m["aircraft"].append(air(aircraft_type, "A", ax, 5000, az, [st["options"][1] if len(st["options"]) > 1 else "" for st in stations][:len(stations)], player=False))
        if ship_type:
            m["ships"].append(veh(ship_type, "S", wx, 3, wz))
        if airbase:
            add_airbase("Maris Airport")(m)
    return f
for t, ship, flagged in (("COIN", "FleetCarrier1", False), ("COIN", "Frigate1", True), ("COIN", "Destroyer1", True), ("QuadVTOL1", "Destroyer1", False), ("QuadVTOL1", "Frigate1", True),
                         ("UtilityHelo1", "Frigate1", False), ("UtilityHelo1", "FleetCarrier1", True), ("UtilityHelo1", "Corvette1", True), ("CAS1", "FleetCarrier1", True),
                         ("Darkreach", "AssaultCarrier1", True), ("EW1", "AssaultCarrier1", False), ("EW1", "Destroyer1", True)):
    r = vm.validate(mission(ai_with(t, ship)))
    got = "ai-aircraft-landing-not-observed" in ids(r["rule_warnings"])
    check(f"AI {t} with a {ship}: {'flagged' if flagged else 'not flagged'} as not seen landing", got == flagged, str(ids(r["rule_warnings"])))
far = lambda m: (ai_with("UtilityHelo1", "Frigate1")(m), m["aircraft"][-1]["globalPosition"].update(x=wx + 5000))
check("UtilityHelo1 5 km from its Frigate1 is flagged (seen only within 150 m)", "ai-aircraft-landing-not-observed" in ids(vm.validate(mission(far))["rule_warnings"]))
check("UtilityHelo1 at a native airbase is flagged unless the faction has a Destroyer1 or Frigate1",
      "ai-aircraft-landing-not-observed" in ids(vm.validate(mission(ai_with("UtilityHelo1", None, True)))["rule_warnings"])
      and "ai-aircraft-landing-not-observed" not in ids(vm.validate(mission(ai_with("UtilityHelo1", "Destroyer1", True)))["rule_warnings"]))
m, man, r = gen("test_22c_ai_single")
check("test_22c: the lone AI aircraft is flagged", "ai-aircraft-need-friendly-airbase" in ids(r["rule_warnings"]))
ai_fighter = lambda m: m["aircraft"].append(air("Fighter1", "A", 0, 5000, 0, LOAD, player=False))
with_ship = lambda t: (lambda m: (m["ships"].append(veh(t, "S", wx, 3, wz)), ai_fighter(m)))
case("AI Fighter1 with a Boscali carrier: a place to land exists, but no Fighter1 landed on a ship", mission(with_ship("FleetCarrier1")), warnings={"ai-aircraft-landing-not-observed"}, ok=True)
for t in ("AssaultCarrier1", "Destroyer1", "FleetCarrier1", "Frigate1", "SmallCarrier1"):
    r = vm.validate(mission(with_ship(t)))
    check("ship type that registers as an airbase counts: " + t, "ai-aircraft-need-friendly-airbase" not in ids(r["rule_warnings"]))
for t in ("Corvette1", "PatrolBoat1", "LandingCraft1"):
    r = vm.validate(mission(with_ship(t)))
    check("ship type that never registered as an airbase does not count: " + t, "ai-aircraft-need-friendly-airbase" in ids(r["rule_warnings"]))
case("AI aircraft with nothing to land on", mission(ai_fighter), warnings={"ai-aircraft-need-friendly-airbase", "ai-aircraft-landing-not-observed"}, ok=True)
case("AI aircraft of the other faction than the airbase owner", mission(lambda m: (add_airbase("Maris Airport", "Primeva")(m), ai_fighter(m))),
     warnings={"ai-aircraft-need-friendly-airbase", "ai-aircraft-landing-not-observed"}, ok=True)
case("AI Fighter1 with a native airbase of its faction", mission(lambda m: (add_airbase("Maris Airport")(m), ai_fighter(m))), clean=True, ok=True)
sf = vm._data_init()["stations"]["SmallFighter1"]
case("AI SmallFighter1 with a native airbase of its faction (landed in one of two runs)",
     mission(lambda m: (add_airbase("Maris Airport")(m), m["aircraft"].append(air("SmallFighter1", "A", 0, 5000, 0, [st["options"][1] for st in sf], player=False)))),
     clean=True, ok=True)

# ---- load-aborting mistakes and the other new rules ---------------------------------------------------------------------------
case("no Mission Start objective", mission(lambda m: m["objectives"].clear()), errors={"mission-start-objective"}, ok=False)
obj = lambda name, outcomes: {"Type": "WaitSeconds", "UniqueName": name, "Faction": "Boscali", "DisplayName": name, "Hidden": False, "Outcomes": outcomes, "seconds": 5.0}
END = lambda n: {"Type": "EndGame", "UniqueName": n, "endType": "Victory", "endDelay": 0.0}
MSG = lambda n: {"Type": "ShowMessage", "UniqueName": n, "Message": "", "PlaySound": False, "ObjectiveFactionOnly": False}
MISSILE = lambda n: {"type": "bomb_250_1", "UniqueName": n, "globalPosition": {"x": 0.0, "y": 0.0, "z": 0.0}, "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}}
case("objective naming an outcome that does not exist", mission(lambda m: m["objectives"][0].__setitem__("Outcomes", ["Nope"])), errors={"objective-outcomes-exist"}, ok=False)
case("objective naming an outcome that exists", mission(lambda m: (m["objectives"][0].__setitem__("Outcomes", ["End"]), m["outcomes"].append(END("End")))), clean=True, ok=True)
case("duplicate objective names", mission(lambda m: m["objectives"].append(obj("Mission Start", []))), errors={"unique-names"}, ok=False)
case("duplicate outcome names", mission(lambda m: m["outcomes"].extend([END("E"), MSG("E")])), errors={"unique-names"}, ok=False)
r = vm.validate(mission(lambda m: m["objectives"].append(dict(obj("O", []), Type="Bogus"))))
check("unknown objective Type is a schema error", not r["ok"] and any("Type" in e for e in r["schema_errors"]))
r = vm.validate(mission(lambda m: m["outcomes"].append({"UniqueName": "X"})))
check("outcome without Type is a schema error", not r["ok"] and any("Type" in e for e in r["schema_errors"]))
r = vm.validate(mission(lambda m: m["outcomes"].append({"Type": "Bogus", "UniqueName": "X"})))
check("unknown outcome Type is a schema error", not r["ok"])
case("supply key of a ship type", mission(lambda m: m["factions"][0]["supplies"].append({"UnitType": "Destroyer1", "Count": 1})),
     warnings={"faction-supply-aircraft-or-vehicle", "faction-supply-types-known"}, ok=True)
case("supply key of a container type", mission(lambda m: m["factions"][0]["supplies"].append({"UnitType": "FuelContainer1", "Count": 1})),
     warnings={"faction-supply-aircraft-or-vehicle", "faction-supply-types-known"}, ok=True)
mounts = vm._data_init()["mounts"]
case("timeFactor 0.5 runs at 1x", mission(lambda m: m["environment"].__setitem__("timeFactor", 0.5)), warnings={"time-factor-is-a-stop"}, ok=True)
for v in (-2, -1, 0, 1, 2, 3):
    check(f"timeFactor {v} is a stop", "time-factor-is-a-stop" not in ids(vm.validate(mission(lambda m: m["environment"].__setitem__("timeFactor", v)))["rule_warnings"]))
# --- boundary and pairing tests added by the mutation run (each kills a change the suite had not noticed)
case("timeFactor 99 (written by the editor, not a stop) warns", mission(lambda m: m["environment"].__setitem__("timeFactor", 99)), warnings={"time-factor-is-a-stop"}, ok=True)


def helo_at(dist, ship_faction="Boscali"):
    def f(m):
        ai_with("UtilityHelo1", "Frigate1")(m)
        m["aircraft"][-1]["globalPosition"].update(x=wx + dist, z=wz)
        m["ships"][-1]["faction"] = ship_faction
    return f


flag = lambda m: "ai-aircraft-landing-not-observed" in ids(vm.validate(m)["rule_warnings"])
check("UtilityHelo1 exactly 150 m from its Frigate1 is inside the seen distance", not flag(mission(helo_at(150.0))))
check("UtilityHelo1 150.5 m from its Frigate1 is outside the seen distance", flag(mission(helo_at(150.5))))
check("an AI helo beside a Frigate1 of the other faction has no ship of its own", flag(mission(helo_at(50.0, "Primeva"))))


def ship_only(faction, joinable):
    def f(m):
        m["ships"].append(veh("FleetCarrier1", "S", wx, 3, wz))
        m["ships"][-1]["faction"] = faction
        for fa in m["factions"]:
            fa["preventJoin"] = fa["factionName"] not in joinable
    return f


case("a joinable faction owning an airbase ship gives the player a place", mission(ship_only("Boscali", {"Boscali"}), player=False), clean=True, ok=True)
case("an airbase ship of a faction nobody can join gives the player no place", mission(ship_only("Boscali", {"Primeva"}), player=False), warnings={"player-can-spawn"}, ok=True)

# player_spawn_status: where the player can start, and how well that is known (GPT-Audit A18; only buying at Maris Airport was run)
def _pss(m):
    return vm.player_spawn_status(m)
def _held_back_player(m):
    m["aircraft"][-1]["UniqueName"] = "Held"
    m["outcomes"].append({"Type": "SpawnUnit", "UniqueName": "SpawnHeld", "UnitsToSpawn": ["Held"]})
_ship_m = mission(ship_only("Boscali", {"Boscali", "Primeva"}), player=False)
for _name, _m, _want in (
        ("a player aircraft present at the start", mission(), "initial"),
        ("a player aircraft that only a SpawnUnit outcome spawns is not there at the start", mission(_held_back_player), "none"),
        ("a joinable faction owning Maris Airport (the one place a player was seen to buy and spawn)", mission(add_airbase("Maris Airport"), player=False), "verified"),
        ("a joinable faction owning a native airbase nobody spawned at", mission(add_airbase("Sandrift Airbase"), player=False), "potential"),
        ("a joinable faction owning City Airport on Ignus (an entry was run there, a player spawn was not)", mission(add_airbase("City Airport"), map_path="Terrain_naval", player=False), "potential"),
        ("an airbase ship of a joinable faction", _ship_m, "potential"),
        ("only a ModifyAirbase outcome", mission(lambda m: m["outcomes"].append({"Type": "ModifyAirbase", "UniqueName": "MA", "airbase": "Maris Airport"}), player=False), "potential"),
        ("an airbase owned by a faction nobody can join", mission(own_but_unjoinable, player=False), "none"),
        ("nothing at all", mission(player=False), "none")):
    _got = _pss(_m)
    check(f"player_spawn_status: {_name} is {_want!r}", _got == _want, repr(_got))
    check(f"player_spawn_possible agrees with the status for: {_name}", vm.player_spawn_possible(_m) == (_want != "none"))
check("Maris Airport is not 'verified' on Ignus Archipelago (the name is unknown there)", _pss(mission(add_airbase("Maris Airport"), map_path="Terrain_naval", player=False)) != "verified")
case("an outcome that modifies an airbase counts as a place for the player", mission(lambda m: m["outcomes"].append(
    {"Type": "ModifyAirbase", "UniqueName": "MA", "airbase": "Maris Airport", "capturable": {"IsOverride": False, "Value": False}, "captureDefense": {"IsOverride": False, "Value": 0.0},
     "disabled": {"IsOverride": False, "Value": False}, "faction": {"IsOverride": True, "Value": "Boscali"}}), player=False), clean=True, ok=True)

hp_all = {a["key"]: {s["index"]: s["excludes"] for s in a["stations"] if s["excludes"]} for a in json.load(open(os.path.join(ROOT, "registries", "aircraft-hardpoints.json"), encoding="utf-8"))["aircraft"]}
hp_all = {k: v for k, v in hp_all.items() if v}
check("exclusive stations per aircraft are the ones the editor showed (pinned)", hp_all == {"CAS1": {1: [2], 2: [1]}, "Darkreach": {0: [1, 2], 1: [0], 2: [0]}, "FastBomber1": {0: [2], 1: [2], 2: [0, 1]},
      "QuadVTOL1": {0: [1, 2], 1: [0], 2: [0]}, "UtilityHelo1": {3: [4, 5], 4: [3], 5: [3]}, "VTOLTrainer1": {0: [1, 2], 1: [0], 2: [0]}}, str(hp_all))
ai_ship = json.load(open(os.path.join(ROOT, "registries", "ai-ship-landings.json"), encoding="utf-8"))["seen_on_ship"]
check("AI aircraft types seen resting on ships are pinned", {k: sorted(v["ships"]) for k, v in ai_ship.items()} == {"COIN": ["AssaultCarrier1", "FleetCarrier1", "SmallCarrier1"],
      "QuadVTOL1": ["Destroyer1", "FleetCarrier1", "SmallCarrier1"], "UtilityHelo1": ["Destroyer1", "Frigate1"], "EW1": ["AssaultCarrier1"], "SmallFighter1": ["AssaultCarrier1"], "VTOLTrainer1": ["AssaultCarrier1"], "Multirole1": ["FleetCarrier1"], "trainer": ["FleetCarrier1"]}, str(ai_ship))

case("strategic warhead rank below tactical", mission(lambda m: m["missionSettings"].update(minRankTacticalWarhead=3, minRankStrategicWarhead=1)), warnings={"warhead-ranks-ordered"}, ok=True)
case("inventory on a unit is accepted",
     mission(lambda m: m["containers"].append(mb.base_unit("FuelContainer1", "C", "Boscali", lx, lh + 30, lz) | {"CaptureStrength": {"IsOverride": False, "Value": 0.0},
                                                                                                           "CaptureDefense": {"IsOverride": False, "Value": 0.0}, "inventory": {"StoredList": []}})), clean=True, ok=True)

# a misleading "unevaluated properties" message must not point at valid fields when one property is wrong
r = vm.validate(mission(lambda m: m["vehicles"].append(veh("MBT1", "V", lx, 0, lz) | {"globalPosition": {"x": lx, "y": None, "z": lz}})))
check("a null coordinate reports the coordinate, not the valid unit fields", r["schema_errors"] and not any("Unevaluated" in e for e in r["schema_errors"]), str(r["schema_errors"]))

# pinned facts the registries must keep (a mutation of the data must fail one of these)
sizes = [len(vm._data_init()["types"][c]) for c in vm.UNIT_CATEGORIES]
dupe = lambda lst: (lambda m: m[lst].extend([MISSILE("same"), MISSILE("same")] if lst == "missiles" else [{"UniqueName": "same"}, {"UniqueName": "same"}]))
case("duplicate names in missiles", mission(dupe("missiles")), errors={"unique-names"}, ok=False)
MISS_REF = lambda **kw: (lambda m: m["missiles"].append(dict(MISSILE("M1"), **kw)))
case("a missile whose targetUnitName names no unit is a dangling reference", mission(MISS_REF(targetUnitName="NoSuchUnit")), warnings={"references-exist"}, ok=True)
case("a missile whose guidingUnit names no unit is a dangling reference", mission(MISS_REF(guidingUnit="NoSuchUnit")), warnings={"references-exist"}, ok=True)
case("a missile whose targetUnitName and guidingUnit name the player aircraft is clean", mission(MISS_REF(targetUnitName="Player0", guidingUnit="Player0")), clean=True, ok=True)
case("a missile naming a map unit ('<' prefix) is not checked", mission(MISS_REF(targetUnitName="<Map Unit>")), clean=True, ok=True)
case("duplicate names in pilots", mission(dupe("pilots")), errors={"unique-names"}, ok=False)
case("an airbase named like a unit is a different list", mission(lambda m: (add_airbase("Maris Airport")(m), m["vehicles"].append(veh("MBT1", "Maris Airport", lx, lh + 3, lz)))), clean=True, ok=True)
case("an objective listing another objective's name as an outcome is dangling", mission(lambda m: (m["objectives"].append(obj("Second", [])), m["objectives"][0].__setitem__("Outcomes", ["Second"]))), errors={"objective-outcomes-exist"}, ok=False)
case("an outcome named like an objective is a different list", mission(lambda m: m["outcomes"].append(END("Mission Start"))), clean=True, ok=True)
case("supply key of a building type", mission(lambda m: m["factions"][0]["supplies"].append({"UnitType": sorted(vm._data_init()["types"]["buildings"])[0], "Count": 1})),
     warnings={"faction-supply-aircraft-or-vehicle", "faction-supply-types-known"}, ok=True)
case("supply key of a scenery type", mission(lambda m: m["factions"][0]["supplies"].append({"UnitType": sorted(vm._data_init()["types"]["scenery"])[0], "Count": 1})),
     warnings={"faction-supply-aircraft-or-vehicle", "faction-supply-types-known"}, ok=True)
OBJECTIVE_TYPES = {"None", "DestroyUnits", "ReachUnits", "ReachWaypoints", "WaitSeconds", "CaptureAirbase", "DialogueBox", "CompleteOtherObjective", "SpotUnit", "CrashAircraft", "SuccessfulSortie"}
OUTCOME_TYPES = {"StartObjective", "StopOrCompleteObjective", "ShowMessage", "GiveScore", "SpawnUnit", "RemoveUnit", "RevealUnit", "EndGame", "ModifyAirbase", "ModifyEnvironment", "ModifyFaction"}
schema_defs = vm._data_init()["schema_root"]["$defs"]
check("objective and outcome Type enums", set(schema_defs["objective"]["properties"]["Type"]["enum"]) == OBJECTIVE_TYPES and set(schema_defs["outcome"]["properties"]["Type"]["enum"]) == OUTCOME_TYPES)
check("registry sizes", sizes == [14, 44, 8, 8, 22, 38] and len(vm._data_init()["supply"]) == 58 and len(mounts) == 221 and sum(v["on_station"] for v in mounts.values()) == 196, str(sizes))
check("13 disabled mounts (2 on no station) and 5 event-content mounts", sum(v["disabled"] for v in mounts.values()) == 13 and sum(v["requires_event_content"] for v in mounts.values()) == 5)
check("pinned disabled mounts", all(mounts[k]["disabled"] for k in ("SpecialFlarePod", "ARM2_single", "57mmSideMount")))
check("pinned event-content mounts", all(mounts[k]["requires_event_content"] for k in ("turret_ufo", "ufo_shield")))
fb = vm._data_init()["stations"]["FastBomber1"]
check("FastBomber1 stations 1 and 2 exclude each other", 2 in fb[1]["excludes"] and 1 in fb[2]["excludes"])
check("AFV8_APC is a vehicle key", "AFV8_APC" in vm._data_init()["types"]["vehicles"])
check("ships that register as airbases", vm._data_init()["airbase_ships"] == {"AssaultCarrier1", "Destroyer1", "FleetCarrier1", "Frigate1", "SmallCarrier1"})

# boundaries with a mocked terrain
real_height, real_bounds = terrain.height_at, terrain.in_bounds


def unmock():
    terrain.height_at, terrain.in_bounds = real_height, real_bounds


try:
    # flat sea at -100 m with land (+50 m) from x >= landx
    for landx, warn in ((25, True), (60, True), (80, True), (99.9, True), (100.1, False), (120, False), (400, False)):
        terrain.height_at = lambda mp, x, z, lx_=landx: 50.0 if x >= lx_ else -100.0
        terrain.in_bounds = lambda mp, x, z: True
        r = vm.validate(mission(lambda m: m["ships"].append(veh("PatrolBoat1", "S", 0, 3, 0))))
        check(f"ships-clear-of-land with land {landx} m away", ("ships-clear-of-land" in ids(r["rule_warnings"])) == warn, str(ids(r["rule_warnings"])))
    for landx, bad in ((10, True), (20, True), (25, True), (29.9, True), (30.1, False), (40, False), (80, False)):
        terrain.height_at = lambda mp, x, z, lx_=landx: 50.0 if x >= lx_ else -100.0
        r = vm.validate(mission(lambda m: m["ships"].append(veh("Destroyer1", "S", 0, 3, 0))))
        check(f"destroyer-in-water with land {landx} m away", ("destroyer-in-water" in ids(r["rule_warnings"])) == bad, str(ids(r["rule_warnings"])))
    # vehicle thresholds on ground of an exact height
    for height, over in ((7.0, True), (7.01, False), (15.0, False), (15.01, False)):
        terrain.height_at = lambda mp, x, z, h=height: h
        r = vm.validate(mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 0, height + 3, 0))))
        check(f"vehicle on {height} m ground: over-water warning {over}", ("vehicles-not-over-water" in ids(r["rule_warnings"])) == over, str(r["rule_warnings"]))
    # narrow strips of land: the lattice must be fine enough to see them and must reach the radius
    for lo, hi, radius_rule, bad in ((40, 60, "ships-clear-of-land", True), (101, 140, "ships-clear-of-land", False)):
        terrain.height_at = lambda mp, x, z, lo_=lo, hi_=hi: 50.0 if lo_ <= x <= hi_ else -100.0
        r = vm.validate(mission(lambda m: m["ships"].append(veh("PatrolBoat1", "S", 0, 3, 0))))
        check(f"ships-clear-of-land sees a strip of land {lo}-{hi} m away: {bad}", ("ships-clear-of-land" in ids(r["rule_warnings"])) == bad, str(ids(r["rule_warnings"])))
    for lo, hi, bad in ((14, 16, True), (26, 34, True), (31, 40, False)):
        terrain.height_at = lambda mp, x, z, lo_=lo, hi_=hi: 50.0 if lo_ <= x <= hi_ else -100.0
        r = vm.validate(mission(lambda m: m["ships"].append(veh("Destroyer1", "S", 0, 3, 0))))
        check(f"destroyer-in-water sees a strip of land {lo}-{hi} m away: {bad}", ("destroyer-in-water" in ids(r["rule_warnings"])) == bad, str(ids(r["rule_warnings"])))
finally:
    unmock()

# the grid is half-open: x_min <= x < x_min + columns * cell and z_max - rows * cell < z <= z_max
for mp in ("Terrain1", "Terrain_naval"):
    g = vm._data_init()["grids"][mp]
    xe, zs = g["x_min"] + g["columns"] * g["cell_size_m"], g["z_max"] - g["rows"] * g["cell_size_m"]
    check(f"{mp}: grid corners", vm.in_grid(mp, g["x_min"], g["z_max"]) and not vm.in_grid(mp, xe, 0) and not vm.in_grid(mp, 0, zs)
          and vm.in_grid(mp, xe - 0.01, zs + 0.01) and not vm.in_grid(mp, g["x_min"] - 0.01, 0) and not vm.in_grid(mp, 0, g["z_max"] + 0.01))

# ---- terrain edges ---------------------------------------------------------------------------------------------------
for mp in ("Terrain1", "Terrain_naval"):
    data, h, n = terrain._load(mp)
    for x, z in ((h, 0), (-h, 0), (0, h), (0, -h), (h, h), (-h, -h), (h, -h), (-h, h)):
        check(f"{mp}: edge point ({x}, {z}) has a height", terrain.height_at(mp, x, z) is not None and terrain.in_bounds(mp, x, z))
    for x, z in ((h + 0.01, 0), (-h - 0.01, 0), (0, h + 0.01), (0, -h - 0.01)):
        check(f"{mp}: point just outside ({x}, {z}) has no height", terrain.height_at(mp, x, z) is None and not terrain.in_bounds(mp, x, z))
    # corners equal the raw pixels: row 0 is the north edge, column 0 the west edge
    check(f"{mp}: corner pixels", (terrain.height_at(mp, -h, h), terrain.height_at(mp, h, h), terrain.height_at(mp, -h, -h), terrain.height_at(mp, h, -h))
          == (data[0], data[n - 1], data[(n - 1) * n], data[n * n - 1]))
    # the last pixel column: a point half a pixel in from the east edge lies between the last two pixels
    px = 2 * h / (n - 1)
    r0 = 1000
    zr = h - r0 * px
    expect = (data[r0 * n + n - 2] + data[r0 * n + n - 1]) / 2
    check(f"{mp}: interpolation next to the east edge", abs(terrain.height_at(mp, h - px / 2, zr) - expect) < 1e-6)

# ---- command line --------------------------------------------------------------------------------------------------------
import subprocess

CLI = [sys.executable, os.path.join(ROOT, "tools", "validate_mission.py")]


def run_cli(*args):
    p = subprocess.run(CLI + list(args), capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


with tempfile.TemporaryDirectory() as tmp:
    def dump(name, m):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(m, f)
        return path

    good = dump("good.json", mission())
    warn = dump("warn.json", mission(player=False))
    bad = dump("bad.json", mission(lambda m: m["vehicles"].append(veh("NotAVehicle", "V", lx, lh + 5, lz))))
    check("CLI: clean file exits 0", run_cli(good)[0] == 0)
    check("CLI: warnings only exit 0, and 1 with --strict", run_cli(warn)[0] == 0 and run_cli(warn, "--strict")[0] == 1)
    check("CLI: an error exits 1", run_cli(bad)[0] == 1)
    check("CLI: every file is validated (clean then error exits 1, error then clean exits 1)", run_cli(good, bad)[0] == 1 and run_cli(bad, good)[0] == 1)
    code, out, _ = run_cli(good, bad)
    check("CLI: both files are reported", good in out and bad in out)
    check("CLI: an unknown option is refused", run_cli(good, "--strcit")[0] == 2 and run_cli("-strict", good)[0] == 2)
    check("CLI: a missing file exits 1", run_cli(os.path.join(tmp, "missing.json"))[0] == 1)
    code, out, _ = run_cli(good, "--json")
    check("CLI: --json parses", json.loads(out)["ok"] is True)
    uni = dump("uni.json", mission(lambda m: m["vehicles"].append(veh("MBT1", "Panzer_M" + chr(252) + "ller_" + chr(1058), lx, lh + 1, lz))))
    code, out, err = run_cli(uni)
    check("CLI: a non-ASCII unit name does not crash when output is piped", code == 0 and "Traceback" not in err, err[-200:])
    # deeply nested input never raises in validate() and does not give a traceback in the CLI
    deep = []
    for _ in range(3000):
        deep = [deep]
    r = vm.validate(mission(lambda m: m["missiles"].append({"x": deep})))
    check("deeply nested input does not raise", isinstance(r, dict))
    p = os.path.join(tmp, "deep.json")
    with open(p, "w") as f:
        f.write("[" * 100000 + "]" * 100000)
    code, out, err = run_cli(p)
    check("CLI: 100000-deep file is reported, not a traceback", code == 1 and "Traceback" not in err, err[-200:])
    big = dump("big.json", mission(lambda m: m["vehicles"].append(veh("MBT1", "V", 0, 0, 0) | {"globalPosition": {"x": 10 ** 400, "y": 0, "z": 0}})))
    code, out, err = run_cli(big)
    check("CLI: an integer too large for a float is reported, not a traceback", code == 1 and "Traceback" not in err, err[-300:])

# acmi_check shows altitude-only records (a falling object keeps updating its altitude): checked on the test_15 replay when it is on this machine
import acmi_objects
if not glob.glob(os.path.join(acmi_objects.REPLAYS, "*test_15_placement*.acmi")):
    SKIPPED.append("acmi_check on the test_15 replay (replay not in the game's Replays folder)")
else:
    p =subprocess.run([sys.executable, os.path.join(ROOT, "tools", "acmi_check.py"), "test_15", "--type", "Ground", "--name", "IFV"], capture_output=True)
    out = p.stdout.decode("utf-8", "replace")
    check("acmi_check shows the final altitude of the IFV placed 3 m under the ground (altitude-only records carried forward)", p.returncode == 0 and "(14800,-19000,24)" in out, out[-300:])

# ---- tools ---------------------------------------------------------------------------------------------------------------
for ref, expect in (("Hj80", (500.0, 500.0)),):
    check("grid.decode " + ref, grid.decode(ref) == expect)
check("grid.resolve_map ignores key order", grid.resolve_map({"Path": "", "Type": "None"}) == "Terrain1" == grid.resolve_map({"Type": "None", "Path": ""}))
for bad_ref in ("Hj080", "Aa000", "Qa10", "Hk10", "H10", "Hj80" + chr(10)):
    try:
        grid.decode(bad_ref)
        check("grid.decode rejects " + bad_ref, False)
    except ValueError:
        check("grid.decode rejects " + bad_ref, True)

check("grid.decode accepts a MapKey dict", grid.decode("Hj80", {"Type": "GameWorldPrefab", "Path": "Terrain_naval"}) == grid.decode("Hj80", "Terrain_naval"))
check("grid.decode accepts the display name and an alias of a map (tools/maps.py)", grid.decode("Hj80", "Heartland") == grid.decode("Hj80", "Terrain1") and grid.decode("Hj80", "ignus") == grid.decode("Hj80", "Terrain_naval"))
for bad_map in ("Atlantis", {"Type": "None", "Path": "Terrain_naval"}, None):
    try:
        grid.decode("Hj80", bad_map)
        check("grid.decode rejects the map " + repr(bad_map), False)
    except ValueError:
        check("grid.decode rejects the map " + repr(bad_map), True)
for mp in ("Terrain1", "Terrain_naval"):
    g = vm._data_init()["grids"][mp]
    for x, z in ((g["x_min"] + g["columns"] * g["cell_size_m"], 0), (0, g["z_max"] - g["rows"] * g["cell_size_m"])):
        try:
            grid.encode(x, z, mp)
            check(f"grid.encode rejects the closed edge ({x}, {z}) on {mp}", False)
        except ValueError:
            check(f"grid.encode rejects the closed edge ({x}, {z}) on {mp}", vm.in_grid(mp, x, z) is False)

# session 1 (played): the missions the game loaded or refused, as the validator sees them
S1 = os.path.join(ROOT, "test_cases", "session1", "missions")
if os.path.isdir(S1):
    def s1(name):
        return vm.validate(vm.load_mission(os.path.join(S1, name + ".json")))
    r = s1("s1_00_keep")
    check("session 1 keep mission (loaded, every unit spawned): no schema error, unknown fields only warned about", r["ok"] and not r["schema_errors"] and "unknown-fields-ignored" in ids(r["rule_warnings"]), str(r["schema_errors"]))
    for name, rule in (("s1_a01_dup_unit", "unique-names"), ("s1_a02_dup_objective", "unique-names"), ("s1_a03_dup_outcome", "unique-names"), ("s1_a10_dup_airbase", "unique-names"),
                       ("s1_a04_missing_outcome", "objective-outcomes-exist"), ("s1_a07_no_mission_start", "mission-start-objective"), ("s1_a08_ship_in_vehicles", "unit-type-in-registry")):
        r = s1(name)
        check(f"session 1 {name} (did not run): the validator fails it with {rule}", not r["ok"] and rule in ids(r["rule_failures"]), str(ids(r["rule_failures"])))
    for name in ("s1_a05_unknown_objective_type", "s1_a06_unknown_outcome_type"):
        r = s1(name)
        check(f"session 1 {name} (refused when the list was read): schema error", not r["ok"] and r["schema_errors"])
    for name, rule in (("s1_a09_ship_in_supplies", "faction-supply-aircraft-or-vehicle"), ("s1_a11_dangling_spawn", "references-exist")):
        r = s1(name)
        check(f"session 1 {name} (ran): ok with the warning {rule}", r["ok"] and rule in ids(r["rule_warnings"]), str(ids(r["rule_warnings"])))
    import tempfile
    with tempfile.TemporaryDirectory() as tmpd:
        fp = os.path.join(tmpd, "u16.json")
        open(fp, "wb").write(json.dumps(mission()).encode("utf-16"))
        check("a UTF-16 mission (the game loaded one) is read by the validator", vm.load_mission(fp)["JsonVersion"] == 6)

# session 5: missions the Mission Editor itself saved (an untouched unit has faction "" and every field written; the new objective types validate)
S5 = os.path.join(ROOT, "test_cases", "session5", "editor_saved")
if os.path.isdir(S5):
    for name in ("e1_untouched", "e2_objectives", "e3_world"):
        r = vm.validate(vm.load_mission(os.path.join(S5, name, name + ".json")))
        check(f"session 5 editor save {name}: no schema error, no rule failure", r["ok"] and not r["schema_errors"], str(r["schema_errors"][:3]))
    r = vm.validate(vm.load_mission(os.path.join(S5, "e1_untouched", "e1_untouched.json")))
    m5 = vm.load_mission(os.path.join(S5, "e1_untouched", "e1_untouched.json"))
    check("session 5: an untouched aircraft is neutral, carries a loadout; an untouched vehicle does not hold position",
          all(a["faction"] == "" and any(k["Key"] for k in a["savedLoadout"]["Selected"]) for a in m5["aircraft"]) and m5["vehicles"][0]["holdPosition"] is False)

# sessions 6 and 7 (played): a vehicle with an empty waypoint label did not move, the same with the editor's label did
def wp_vehicle(label):
    def f(m):
        u = veh("MBT1", "V", lx, lh + 3, lz)
        u["holdPosition"] = False
        u["waypoints"] = [{"position": {"x": lx + 500.0, "y": lh + 1.0, "z": lz}, "objective": label}]
        m["vehicles"].append(u)
    return f


case("a waypoint with an empty objective label made the vehicle stay put and the game throw", mission(wp_vehicle("")), errors={"waypoints-have-a-label"}, ok=False)
case("a waypoint labelled as the editor does (Unit Spawn) works", mission(wp_vehicle("Unit Spawn")), clean=True, ok=True)
S6 = os.path.join(ROOT, "test_cases", "session6", "missions", "s6_a_orders.json")
S7 = os.path.join(ROOT, "test_cases", "session7", "missions", "s7_a_roads.json")
if os.path.exists(S6) and os.path.exists(S7):
    check("session 6 orders mission (nothing moved) fails waypoints-have-a-label", "waypoints-have-a-label" in ids(vm.validate(vm.load_mission(S6))["rule_failures"]))
    check("session 7 roads mission (vehicles moved) passes", vm.validate(vm.load_mission(S7))["ok"])

for what in SKIPPED:
    print("SKIPPED:", what)
print(f"{passed} checks passed, {len(failures)} failed")
sys.exit(1 if failures else 0)
