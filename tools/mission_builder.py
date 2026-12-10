"""Helpers for generating missions from the editor's blank Heartland mission (examples/empty-mission-both-factions.json).

new_mission, base_unit, aircraft_unit, vehicle_unit, ship_unit, container_unit, airbase_entry and add_player only need the repo.
install() saves a mission under exportedMissions/<name>/ (git-ignored) and, with game=True and if the game's data folder exists on this machine, also copies it
into the game's Missions folder: use it to make your own missions. It goes through install.py, which never replaces a mission folder it did not generate
or one edited since. Played test sessions are staged by session.py."""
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
    """Save mission as <out_dir>/<name>/<name>.json with its meta.json (default out_dir: exportedMissions/ in this repo, git-ignored).
    With game=True also install it into the game's Missions folder. Both go through install.install_mission: a folder that was not generated
    here (or was edited since, for example re-saved in the Mission Editor) is never overwritten unless force=True, and then it is moved to the backup folder (paths.BACKUP)."""
    import install as guard
    import paths
    folder = guard.install_mission(name, mission, out_dir or paths.OUT, "mission_builder.install", force)
    target = "(not installed in the game)"
    if game:
        missions = guard.game_missions_dir()
        if missions is None:
            target = "(game folder not found; copy the two files to <game data>/Missions/" + name + "/ yourself)"
        else:
            target = guard.install_mission(name, mission, missions, "mission_builder.install", force)
    print(f"wrote {folder} -> {target}")
    return folder


# ---- placement helpers (use the ground grid the validator uses) ---------------------------------------------------------------------------

def place_vehicle(key, name, x, z, map_name="Terrain1", faction="Boscali", clearance=3.0, min_height=0.0, **kw):
    """A ground vehicle `clearance` m above the ground at (x, z) (world/terrain). Refuses a spot where the ground is at or below min_height
    (default 0 m: the sea) and a spot outside the terrain data. Low ground near the sea is allowed: the game's own missions stand vehicles
    down to 1 m above sea level; the compiler warns there (LOW_GROUND_M)."""
    import terrain
    h = terrain.height_at(map_name, x, z)
    if h is None:
        raise ValueError(f"({x}, {z}) is outside the {map_name} terrain data")
    if h <= min_height:
        near = terrain.nearest_flat_land(map_name, x, z)   # its defaults: above 15 m, relief 6 m
        raise ValueError(f"the ground at ({x}, {z}) is {h:.1f} m, not above {min_height:g} m (water)"
                         + (f"; the nearest flat land is at ({near[0]}, {near[1]}), {near[2]} m away" if near else "; no flat land within 6 km")
                         + ", or place it with {\"auto\": \"land\", \"near\": {...}}")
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


# ---- the remaining objective and outcome types (field sets as the editor writes them; the schema checks them) --------------------------------------

def destroy_units(name, faction, targets, outcomes=(), order="CompleteAll"):
    return objective("DestroyUnits", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5, targetUnits=list(targets))


def spot_unit(name, faction, targets, outcomes=(), order="InOrder"):
    return objective("SpotUnit", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5, targetUnits=list(targets))


def capture_airbase(name, faction, airbases, outcomes=(), order="CompleteAll"):
    return objective("CaptureAirbase", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5, targetAirbases=list(airbases))


def complete_other(name, faction, targets, outcomes=(), order="CompleteAll"):
    return objective("CompleteOtherObjective", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5, targetObjectives=list(targets))


def dialogue_box(name, faction, title, body, button="OK", outcomes=(), faction_only=False):
    return objective("DialogueBox", name, faction, outcomes, title=title, body=body, button=button, factionOnly=faction_only)


def reach_units(name, faction, targets, range_m=500.0, outcomes=(), order="InOrder"):
    """Fields from the game's code, not from an editor-written mission (none exists): targets [{TargetUnit, Range}]."""
    return objective("ReachUnits", name, faction, outcomes, completeOrder=order, completeSomePercent=0.5,
                     targets=[{"TargetUnit": t, "Range": float(range_m)} for t in targets])


def crash_aircraft(name, faction, outcomes=(), extra_lives=1, lives_per_player=0):
    """Fields from the game's code (no editor-written example)."""
    return objective("CrashAircraft", name, faction, outcomes, livesPerPlayer=lives_per_player, extraLives=extra_lives, includeDestroy=True, includeEject=True)


def successful_sortie(name, faction, outcomes=(), minimum_score=0.0, additive=False):
    """Fields from the game's code (no editor-written example)."""
    return objective("SuccessfulSortie", name, faction, outcomes, minimumScore=minimum_score, additive=additive)


def stop_or_complete(name, objectives, complete=False):
    return {"Type": "StopOrCompleteObjective", "UniqueName": name, "options": "Complete" if complete else "Stop", "objectivesToStart": list(objectives)}


def remove_unit(name, units):
    return {"Type": "RemoveUnit", "UniqueName": name, "UnitsToRemove": list(units)}


def reveal_unit(name, units):
    """Field from the game's code (no editor-written example)."""
    return {"Type": "RevealUnit", "UniqueName": name, "UnitsToReveal": list(units)}


def give_score(name, faction_score=0.0, player_score=0.0, faction_funds=0.0, player_funds=0.0, rank=0, both_factions=False):
    return {"Type": "GiveScore", "UniqueName": name, "bothFactions": both_factions, "playerFundsType": "Add", "playerFunds": float(player_funds),
            "factionFundsType": "Add", "factionFunds": float(faction_funds), "playerScoreType": "Add", "playerScore": float(player_score),
            "rankType": "Add", "rank": int(rank), "factionScoreType": "Add", "factionScore": float(faction_score)}


def _ov(value=None, override=False):
    return {"IsOverride": override} if value is None else {"IsOverride": override, "Value": value}


def modify_airbase(name, airbase, faction=None, disabled=None, capturable=None, capture_defense=None):
    """Each argument left as None stays unchanged (IsOverride false)."""
    return {"Type": "ModifyAirbase", "UniqueName": name, "airbase": airbase,
            "faction": _ov(faction, faction is not None), "disabled": _ov(False if disabled is None else disabled, disabled is not None),
            "capturable": _ov(False if capturable is None else capturable, capturable is not None),
            "captureDefense": _ov(0.0 if capture_defense is None else capture_defense, capture_defense is not None)}


def modify_environment(name, weather=None, time_of_day=None, cloud_altitude=None, wind_speed=None, wind_turbulence=None, wind_heading=None):
    vals = {"timeOfDay": (time_of_day, 10.0), "weather": (weather, 0.5), "cloudAltitude": (cloud_altitude, 1800.0), "windSpeed": (wind_speed, 8.0),
            "windTurbulence": (wind_turbulence, 0.0), "windHeading": (wind_heading, 0.0)}
    return {"Type": "ModifyEnvironment", "UniqueName": name, **{k: _ov(v if v is not None else d, v is not None) for k, (v, d) in vals.items()}}


def modify_faction(name, both_factions=False, **overrides):
    """Fields not named stay unchanged. Names: excessFundsThreshold, playerJoinAllowance, playerTaxRate, regularIncome, killReward, preventDonation,
    aiAircraftLimit, reduceAIPerFriendlyPlayer, addAIPerEnemyPlayer, warheadsReserve, reserveAirframes, extraReservesPerPlayer,
    excessFundsDistributePercent, preventJoin."""
    base = {"excessFundsThreshold": 0.0, "playerJoinAllowance": 20.0, "playerTaxRate": 0.2, "regularIncome": 5.0, "killReward": 1.0, "preventDonation": False,
            "aiAircraftLimit": 6.0, "reduceAIPerFriendlyPlayer": 1.0, "addAIPerEnemyPlayer": 1.0, "warheadsReserve": 0.0, "reserveAirframes": 0.0,
            "extraReservesPerPlayer": 1.0, "excessFundsDistributePercent": 0.25, "preventJoin": False}
    unknown = set(overrides) - set(base)
    if unknown:
        raise ValueError(f"unknown ModifyFaction field(s): {sorted(unknown)}")
    return {"Type": "ModifyFaction", "UniqueName": name, "bothFactions": both_factions, **{k: _ov(overrides.get(k, v), k in overrides) for k, v in base.items()}}


# ---- loadouts from the registry -------------------------------------------------------------------------------------------------------------------

def loadout_for(aircraft_type, armed=True, hook=False):
    """A full-length list of loadout keys for an aircraft type, built from the stations in catalog/catalog.json: every station takes its first non-empty option
    when armed (a tail hook station only when hook is true; a station that an already filled station excludes stays empty), else empty. With armed=False and
    hook=True only the tail hook is mounted."""
    import validate_mission as vm  # lazily: only the loadout helpers need the catalog and jsonschema
    stations = vm._data_init()["stations"][aircraft_type]  # KeyError for a type that is not an aircraft
    out, filled = [], set()
    for st in stations:
        opts = [o for o in st["options"] if o]
        pick = ""
        is_hook = bool(opts) and opts[0].startswith("TailHook")
        if opts and not (set(st["excludes"]) & filled) and ((is_hook and hook) or (not is_hook and armed)):
            pick = opts[0]
            filled.add(st["index"])
        out.append(pick)
    return out


def custom_airbase(name, faction, start, end, y, width=40.0, display_name=None, capturable=True):
    """An airbase the author makes (IsOverride false) with one runway from start (x, z) to end (x, z) at height y, in the form the Mission Editor writes."""
    (sx, sz), (ex, ez) = start, end
    cx, cz = (sx + ex) / 2, (sz + ez) / 2
    v = lambda x, z: {"x": float(x), "y": float(y), "z": float(z)}
    return {"IsOverride": False, "faction": faction, "UniqueName": name, "DisplayName": display_name or name, "Disabled": False, "Capturable": capturable,
            "CaptureDefense": 10.0, "CaptureRange": 1000.0, "Center": v(cx, cz), "SelectionPosition": v(cx, cz - 100), "Tower": "", "VerticalLandingPoints": [],
            "ServicePoints": [], "roads": {"roads": []},
            "runways": [{"Name": "", "Reversable": True, "Takeoff": True, "Landing": True, "Arrestor": False, "SkiJump": False, "Width": float(width),
                         "Start": v(sx, sz), "End": v(ex, ez), "exitPoints": []}]}


def waypoint(x, y, z, label="Unit Spawn"):
    """One entry of a vehicle's or ship's `waypoints`. The label is the editor's own (\"Unit Spawn\"); an empty label made the vehicle stay put and made the game throw."""
    if not label:
        raise ValueError("a waypoint needs a non-empty objective label")
    return {"position": {"x": float(x), "y": float(y), "z": float(z)}, "objective": label}
