"""Helpers for generating missions from the editor's blank Heartland mission (examples/empty-mission-both-factions.json).

new_mission, base_unit, aircraft_unit, vehicle_unit, ship_unit, container_unit, airbase_entry and add_player only need the repo.
install() saves a mission under out/<name>/ (git-ignored) and, with game=True and if the game's data folder exists on this machine, also copies it
into the game's Missions folder: use it to make your own missions. write() saves a new test into test_cases/<name>/ with a manifest and notes and
installs it in the game; it refuses an existing test folder (a played test keeps its manifest and notes) unless force=True, which first moves the
old folder to the archive. Both go through install.py, which never replaces a mission folder it did not generate or one edited since."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "examples", "empty-mission-both-factions.json")
IDENT = {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}
PLAYER_LOADOUT = ("gun_20mm_internal", "AAM2_double_internal", "AAM1_double", "AAM2_single")


def new_mission(description, ai_limit=16, map_name="Terrain1"):
    """The editor's blank Heartland mission with a description. ai_limit sets AIAircraftLimit on both factions (the editor's own default
    is 6; pass ai_limit=None to keep it)."""
    with open(BASE, encoding="utf-8") as f:
        m = json.load(f)
    m["missionSettings"]["description"] = description
    m["MapKey"] = {"Type": "GameWorldPrefab", "Path": map_name}
    if ai_limit is not None:
        for fac in m["factions"]:
            fac["AIAircraftLimit"] = ai_limit
    return m


def base_unit(key, name, faction, x, y, z, rotation=None):
    return {"type": key, "faction": faction, "UniqueName": name,
            "globalPosition": {"x": float(x), "y": float(y), "z": float(z)},
            "rotation": dict(rotation or IDENT),
            "CaptureStrength": {"IsOverride": False, "Value": 0.0}, "CaptureDefense": {"IsOverride": False, "Value": 0.0}}


def aircraft_unit(key, name, x, y, z, loadout_keys, speed=250.0, player=False, faction="Boscali", rotation=None,
                  fuel=1.0, skill=1.0, bravery=0.5):
    u = base_unit(key, name, faction, x, y, z, rotation)
    u.update({"playerControlled": player, "playerControlledPriority": 0,
              "savedLoadout": {"Selected": [{"Key": k} for k in loadout_keys]},
              "livery": 0, "liveryType": "Builtin", "liveryName": "", "fuel": fuel, "skill": skill, "bravery": bravery,
              "startingSpeed": float(speed)})
    return u


def heading(degrees):
    """Rotation quaternion for a heading in degrees clockwise from north (0 = +z, 90 = +x)."""
    import math
    h = math.radians(degrees) / 2
    return {"x": 0.0, "y": round(math.sin(h), 7), "z": 0.0, "w": round(math.cos(h), 7)}


def vehicle_unit(key, name, x, y, z, faction="Boscali", rotation=None):
    u = base_unit(key, name, faction, x, y, z, rotation)
    u.update({"holdPosition": True, "skill": 0.7, "waypoints": []})
    return u


ship_unit = vehicle_unit  # ships have the same fields as ground vehicles


def container_unit(key, name, x, y, z, faction="Boscali", rotation=None):
    return base_unit(key, name, faction, x, y, z, rotation)


def airbase_entry(name, faction):
    """An entry for the mission's `airbases` list that gives a native airbase of the map (registries/airbases.json) to a faction."""
    return {"UniqueName": name, "faction": faction, "IsOverride": True}


def add_player(m):
    m["aircraft"].append(aircraft_unit("Fighter1", "Player", 500, 7000, 500, PLAYER_LOADOUT, speed=200.0, player=True))


def install(name, mission, out_dir=None, game=False, force=False):
    """Save mission as <out_dir>/<name>/<name>.json with its meta.json (default out_dir: out/ in this repo, git-ignored).
    With game=True also install it into the game's Missions folder. Both go through install.install_mission: a folder that was not generated
    here (or was edited since, for example re-saved in the Mission Editor) is never overwritten unless force=True, and then it is moved to the archive."""
    import install as guard
    folder = guard.install_mission(name, mission, out_dir or os.path.join(ROOT, "out"), "mission_builder.install", force)
    target = "(not installed in the game)"
    if game:
        missions = guard.game_missions_dir()
        if missions is None:
            target = "(game folder not found; copy the two files to <game data>/Missions/" + name + "/ yourself)"
        else:
            target = guard.install_mission(name, mission, missions, "mission_builder.install", force)
    print(f"wrote {folder} -> {target}")
    return folder


def write(name, mission, manifest, notes, force=False):
    """For test generators: save a new test folder under test_cases/ (mission, meta.json, manifest.json, TEST_NOTES.md) and install it in the game.
    Refuses an existing test folder (it may have been played; its manifest and notes belong to that run); force=True moves it to the archive first.
    Never overwrites a mission folder it did not generate."""
    import shutil
    import install as guard
    folder = os.path.join(ROOT, "test_cases", name)
    if os.path.isdir(folder):
        if not force:
            raise guard.RefusedOverwrite(f"{folder} already exists; choose a new test name (or pass force=True to archive the old folder and replace it)")
        import datetime
        keep = os.path.join(guard.paths.ARCHIVE, "overwritten", name + "-tests-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        shutil.move(folder, keep)
    guard.install_mission(name, mission, os.path.join(ROOT, "test_cases"), "mission_builder.write", force)
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    with open(os.path.join(folder, "TEST_NOTES.md"), "w", encoding="utf-8") as f:
        f.write(notes)
    missions = guard.game_missions_dir()
    target = guard.install_mission(name, mission, missions, "mission_builder.write", force) if missions else "(game folder not found)"
    n = sum(len(mission[a]) for a in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers"))
    print(f"wrote {name}: {n} units -> {target}")


# ---- placement helpers (use the heightmap the validator uses) ---------------------------------------------------------------------------

def place_vehicle(key, name, x, z, map_name="Terrain1", faction="Boscali", clearance=3.0, min_height=15.0, **kw):
    """A ground vehicle `clearance` m above the heightmap at (x, z). Refuses a spot the heightmap reads as water or as less than min_height
    (a coast: the real ground there can be lower than the heightmap) and a spot outside the terrain data."""
    import terrain
    h = terrain.height_at(map_name, x, z)
    if h is None:
        raise ValueError(f"({x}, {z}) is outside the {map_name} terrain data")
    if h <= min_height:
        raise ValueError(f"heightmap {h:.1f} m at ({x}, {z}) is not inland enough (min_height {min_height}); use terrain.is_flat_land to find a site")
    return vehicle_unit(key, name, x, h + clearance, z, faction, **kw)


def place_ship(key, name, x, z, map_name="Terrain_naval", faction="Boscali", clear=100.0, y=3.0, **kw):
    """A ship at sea level in open water: refuses a spot with land within `clear` m (terrain.is_open_water)."""
    import terrain
    if not terrain.is_open_water(map_name, x, z, clear):
        raise ValueError(f"({x}, {z}) is not open water on {map_name}: land within {clear} m or outside the terrain data")
    return ship_unit(key, name, x, y, z, faction, **kw)


# ---- objective and outcome builders (the fields the Mission Editor writes; see schema/mission.schema.json) ---------------------------------------

def objective(type_, name, faction, outcomes=(), hidden=False, **fields):
    return {"Type": type_, "UniqueName": name, "Faction": faction, "DisplayName": name, "Hidden": hidden, "Outcomes": list(outcomes), **fields}


def reach_waypoints(name, faction, points, range_m=1000.0, outcomes=(), order="InOrder", on_enter=False):
    """points: [(x, y, z), ...]"""
    return objective("ReachWaypoints", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5, completeOnEnterRange=on_enter,
                     waypoints=[{"Position": {"x": float(x), "y": float(y), "z": float(z)}, "Range": float(range_m)} for x, y, z in points])


def wait_seconds(name, faction, seconds, outcomes=()):
    return objective("WaitSeconds", name, faction, outcomes, seconds=float(seconds))


def start_objective(name, objectives_to_start):
    return {"Type": "StartObjective", "UniqueName": name, "objectivesToStart": list(objectives_to_start)}


def spawn_unit(name, units):
    return {"Type": "SpawnUnit", "UniqueName": name, "UnitsToSpawn": list(units)}


def show_message(name, text, play_sound=False):
    return {"Type": "ShowMessage", "UniqueName": name, "Message": text, "PlaySound": play_sound, "ObjectiveFactionOnly": False}


def end_game(name, victory=True, delay=0.0):
    return {"Type": "EndGame", "UniqueName": name, "endType": "Victory" if victory else "Defeat", "endDelay": float(delay)}
