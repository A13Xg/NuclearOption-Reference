"""Validate a Nuclear Option mission file (JsonVersion 6) against the schemas, registries and rules in this repo.

Library only (the command line is tools/verification.py): put tools/ on sys.path, then  from validate_mission import validate; result = validate(mission_dict)
Needs:   Python 3.10+, jsonschema 4.18+ (it installs `referencing`). Reads only files in this repo; no game install needed.

validate() never raises. It returns a dict:
  ok             no schema error, no error-level rule failure, no rule that could not run
  clean          ok, and no warnings, range warnings or unverified notes
  map            Terrain1, Terrain_naval or Terrain_inland1 (None if MapKey is not a known map key)
  schema_errors  structure that does not match schema/mission.schema.json (and non-finite numbers)
  rule_failures  error-level rules from rules.json that the mission breaks: {"id", "description", "offenders"}
  rule_warnings  warning-level rules that the mission breaks, same shape
  range_warnings settings/environment/faction values outside the editor's control ranges (schema/editor-ranges.json)
  rule_errors    rules that raised while running; rules_skipped lists rules not run because the structure is wrong
  unverified     things outside the terrain data (their terrain rules are skipped)
offenders names the units (UniqueName) that break a rule, or is None when the rule is not about a list of units.
"""
import ast
import collections
import difflib
import json
import math
import os

import jsonschema
from referencing import Registry, Resource

import maps
import terrain

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_URI = "https://nuclearoption-reference/schema/"
FLOAT32_MAX = 3.4028235e38  # the game reads numbers into 32-bit floats
OUTSIDE = -1e9  # terrain_height outside the terrain data; rules guard with terrain_known so this never decides a result
UNIT_CATEGORIES = ("aircraft", "vehicles", "ships", "containers", "buildings", "scenery")
CATALOG_SECTION = {"aircraft": "aircraft", "vehicles": "groundVehicles", "ships": "ships", "containers": "containers", "buildings": "buildings", "scenery": "scenery"}  # the sections of catalog/catalog.json
OTHER_UNIT_LISTS = ("missiles", "pilots")   # unit lists a spec never fills (an editor-saved mission may); their types are the catalog sections of the same name


def _load(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


# ---- data ---------------------------------------------------------------------------------------------------------

_data = {}


def airbase_registry():
    """The native airbases of every map (registries/airbases.json "maps"): {map: [airbase entries]}. The one cached reader of that list."""
    return _data_init()["airbase_maps"]


def _data_init():
    if _data:
        return _data
    _data["rules"] = _load("rules.json")["rules"]
    doc = _load("catalog", "catalog.json")
    _data["types"] = {cat: {k: {"key": k, "display_name": o["name"], "requires_event_content": o["flags"]["event_content"]} for k, o in doc[CATALOG_SECTION[cat]].items()} for cat in UNIT_CATEGORIES}
    _data["other_types"] = {lst: set(doc[lst]) for lst in OTHER_UNIT_LISTS}   # the missile and pilot unit types (catalog sections missiles, pilots)
    _data["airbase_maps"] = _load("registries", "airbases.json")["maps"]
    _data["airbases"] = {m: {a["key"] for a in lst} for m, lst in _data["airbase_maps"].items()}
    _data["airbase_centers"] = {m: {a["key"]: a["center"] for a in lst} for m, lst in _load("registries", "airbases.json")["maps"].items()}
    # the game shows some airbases under another name than the key the mission file uses (City Airport is "Feldspar International Airport"): either resolves to the key
    _data["airbase_alias"] = {m: {n.lower(): a["key"] for a in lst for n in (a["key"], a.get("display_name") or a["key"])} for m, lst in _data["airbase_maps"].items()}
    _data["supply"] = set(doc["aircraft"]) | set(doc["groundVehicles"])  # a faction supply may name an aircraft or a ground vehicle
    _data["airbase_ships"] = {k for k, o in doc["ships"].items() if o["airbase"]}
    _data["ship_landings"] = _load("registries", "ai-ship-landings.json")["seen_on_ship"]
    _data["entries_supported"] = set(_load("registries", "airbases.json")["ownership_entries_supported"])
    _data["spawn_seen"] = {m: set(names) for m, names in _load("registries", "airbases.json")["player_spawn_seen"]["airbases"].items()}
    _data["spawn_seen_ships"] = set(_load("registries", "airbases.json")["player_spawn_seen"].get("ship_types", []))
    _data["airbase_landings"] = _load("registries", "ai-airbase-landings.json")["seen_at_rest"]
    _data["airbase_refusals"] = _load("registries", "ai-airbase-landings.json")["seen_destroyed_when_only_airbase"]["types_by_airbase"]
    _data["author_runway_types"] = set(_load("registries", "ai-airbase-landings.json")["seen_at_author_runway"]["types"])
    _data["author_runway_min"] = _load("registries", "ai-airbase-landings.json")["seen_at_author_runway"].get("min_length_m", {})
    _data["stations"] = {k: o["stats"]["stations"] for k, o in doc["aircraft"].items()}
    _data["mounts"] = {k: {"key": k, "display_name": o["name"], "requires_event_content": o["flags"]["event_content"], "on_station": bool(o["use"]["stations"])} for k, o in doc["weapons"].items()}
    _data["grids"] = {name: m["grid"] for name, m in _load("world", "coordinates.json")["maps"].items()}
    _data["ranges"] = _load("schema", "editor-ranges.json")
    resources = {}
    for name in ("mission", "mission-settings", "environment", "faction"):
        resources[BASE_URI + name + ".schema.json"] = Resource.from_contents(_load("schema", name + ".schema.json"))
    _data["schema_registry"] = Registry().with_resources(resources.items())
    _data["schema_root"] = _load("schema", "mission.schema.json")
    return _data


def map_name_of(mission):
    """The canonical map key (Terrain1, Terrain_naval, Terrain_inland1) for a mission's MapKey, matched as the game does (tools/maps.py),
    or None if the MapKey names no known map."""
    key = mission.get("MapKey") if isinstance(mission, dict) else None
    if not isinstance(key, dict) or not isinstance(key.get("Path", ""), str):
        return None
    return maps.canonical(key)


# ---- helper functions available to rules.json expressions ---------------------------------------------------------------

def terrain_known(map_name, x, z):
    return terrain.in_bounds(map_name, x, z)


def terrain_height(map_name, x, z):
    h = terrain.height_at(map_name, x, z)
    return OUTSIDE if h is None else h


def terrain_water(map_name, x, z):
    """True over water: the sea (ground at or below 0 m) or water above sea level (a lake, the reservoir, a river; terrain.is_water)."""
    return terrain.is_water(map_name, x, z)


def max_terrain_height_within(map_name, x, z, radius, step=20.0):
    """Highest ground height within radius metres (see terrain.max_within); outside the terrain data counts as OUTSIDE."""
    best = terrain.max_within(map_name, x, z, radius, step)
    return OUTSIDE if best <= -1e9 else best


def in_grid(map_name, x, z):
    g = _data_init()["grids"][map_name]
    return g["x_min"] <= x < g["x_min"] + g["columns"] * g["cell_size_m"] and \
        g["z_max"] - g["rows"] * g["cell_size_m"] < z <= g["z_max"]


def station_count(aircraft_type):
    return len(_data_init()["stations"][aircraft_type])


def station_options(aircraft_type, index):
    return _data_init()["stations"][aircraft_type][index]["options"]


def mount_flag(key, flag):
    m = _data_init()["mounts"].get(key)
    return bool(m and m[flag])


def aircraft_requires_event_content(aircraft_type):
    u = _data_init()["types"]["aircraft"].get(aircraft_type)
    return bool(u and u.get("requires_event_content"))


def known_type(category, type_key):
    return isinstance(type_key, str) and type_key in _data_init()["types"][category]


def known_supply(key):
    return isinstance(key, str) and key in _data_init()["supply"]


def exclusive_station_conflicts(mission):
    """UniqueNames of aircraft that load mounts on two stations that exclude each other (catalog/catalog.json (aircraft stations)).
    A station counts as loaded when its key is in that station's option list and the mount is allowed in this mission."""
    allow = mission.get("missionSettings", {}).get("allowEventContent") is True
    out = []
    for a in mission.get("aircraft", []):
        if not isinstance(a, dict) or not known_type("aircraft", a.get("type")):
            continue
        stations = _data_init()["stations"][a["type"]]
        keys = [saved_key(k) for k in a.get("savedLoadout", {}).get("Selected", [])][:len(stations)]
        def loaded(i):
            k = keys[i] if i < len(keys) else None
            return bool(k) and k in stations[i]["options"] and (allow or not mount_flag(k, "requires_event_content"))
        if any(loaded(i) and loaded(j) for i in range(len(keys)) for j in stations[i]["excludes"] if j < len(keys)):
            out.append(str(a.get("UniqueName")))
    return out


def airbase_key(map_name, name):
    """The key (UniqueName) of a native airbase of the map given its key or the name the game shows (case ignored); the name unchanged if it is neither."""
    if not isinstance(name, str):
        return name
    return _data_init()["airbase_alias"].get(map_name, {}).get(name.strip().lower(), name)


def airbase_display_name(map_name, key):
    """The name the game shows for a native airbase key (the key itself when the game shows the same name)."""
    for a in _data_init()["airbase_maps"].get(map_name, []):
        if a["key"] == key:
            return a.get("display_name") or key
    return key


def airbase_center(map_name, name):
    """The centre {x, y, z} of a native airbase of the map (registries/airbases.json), or None. The one reader of the centres (compile, nom and the session generators use it)."""
    c = _data_init()["airbase_centers"].get(map_name, {}).get(airbase_key(map_name, name))
    return dict(c) if c else None


def known_airbase(map_name, name):
    """True if the name is a native airbase of the map, or the airbase of a ship (<UNIT_AIRBASE>++ plus the ship's name, as the editor writes it);
    True for maps with no airbase list (cannot tell)."""
    names = _data_init()["airbases"].get(map_name)
    return names is None or name in names or (isinstance(name, str) and name.startswith("<UNIT_AIRBASE>++"))


def _own_airbase_entry(a, names):
    """An airbases entry that gives its faction a place to land: a native airbase of the map, or an airbase the author made
    (IsOverride false) that has runways or vertical landing points."""
    if not isinstance(a, dict):
        return False
    if a.get("UniqueName") in names:
        return True
    return a.get("IsOverride") is False and bool(a.get("runways") or a.get("VerticalLandingPoints"))


def airbase_entry_factions(mission):
    """Factions that own an airbases entry that gives a place to land (see _own_airbase_entry). Only maps on which an entry was run count
    (registries/airbases.json ownership_entries_supported)."""
    d = _data_init()
    name = map_name_of(mission)
    if name not in d["entries_supported"] or name not in d["airbases"]:
        return set()
    return {a.get("faction") for a in mission.get("airbases", []) if _own_airbase_entry(a, d["airbases"][name])}


def ship_factions(mission, types=None):
    """Factions that own a ship (of one of `types`, or of a type that registers as an airbase when types is None)."""
    types = _data_init()["airbase_ships"] if types is None else set(types)
    return {s.get("faction") for s in mission.get("ships", []) if isinstance(s, dict) and s.get("type") in types}


def factions_with_airbase(mission):
    """Factions that own a native airbase entry (on a map where entries were run) or a ship of a type that registers as an airbase."""
    return airbase_entry_factions(mission) | ship_factions(mission)


def started_objectives(mission):
    """Names of the objectives that become active: 'Mission Start' and every objective reached from it through objective Outcomes -> StartObjective
    outcomes (objectivesToStart), followed transitively."""
    objs = {o.get("UniqueName"): o for o in mission.get("objectives", []) if isinstance(o, dict)}
    outs = {o.get("UniqueName"): o for o in mission.get("outcomes", []) if isinstance(o, dict)}
    active, todo = set(), ["Mission Start"] if "Mission Start" in objs else []
    while todo:
        name = todo.pop()
        if name in active:
            continue
        active.add(name)
        for oc in (objs.get(name) or {}).get("Outcomes") or []:
            o = outs.get(oc)
            if o and o.get("Type") == "StartObjective":
                todo.extend(n for n in o.get("objectivesToStart") or [] if n in objs)
    return active


_KEEP_ALIVE_FIELD = {"ReachWaypoints": "waypoints", "DestroyUnits": "targetUnits", "ReachUnits": "targets", "CaptureAirbase": "targetAirbases"}


def _objectives_keep_alive(mission, faction):
    """True if the faction has a started objective of a kind seen to keep an armed Fighter1 flying while it was active (Reach Waypoints, and for 60 s
    Destroy Units, Capture Airbase and Reach Units) with something in its list of waypoints, targets or airbases."""
    active = started_objectives(mission)
    return any(isinstance(o, dict) and o.get("Faction") == faction and o.get(_KEEP_ALIVE_FIELD.get(o.get("Type"), "")) and o.get("UniqueName") in active
               for o in mission.get("objectives", []))


def saved_key(k):
    """The mount key of a saved station: its Key, or UnitCargo for the game's cargo form {"Type": "Cargo", "Cargo": [...]}
    (the game reads a bare {"Key": "UnitCargo"} as an empty bay); None for anything else."""
    if not isinstance(k, dict):
        return None
    if k.get("Type") == "Cargo":
        return "UnitCargo"
    if k.get("Type") == "Empty":
        return ""
    return k.get("Key")


def _armed(a):
    sel = (a.get("savedLoadout") or {}).get("Selected") or []
    return any(saved_key(k) for k in sel)


def ai_without_place(mission):
    """UniqueNames of AI aircraft whose faction has no place to land (airbase or airbase ship) and no objective that keeps them flying
    (an armed Fighter1 with a Reach Waypoints objective of its faction)."""
    places = factions_with_airbase(mission)
    out = []
    for a in mission.get("aircraft", []):
        if not isinstance(a, dict) or a.get("playerControlled") or a.get("faction") in places:
            continue
        if a.get("type") == "Fighter1" and _armed(a) and _objectives_keep_alive(mission, a.get("faction")):
            continue
        out.append(str(a.get("UniqueName")))
    return out


def _runway_length(r):
    try:
        return math.hypot(r["End"]["x"] - r["Start"]["x"], r["End"]["z"] - r["Start"]["z"])
    except (KeyError, TypeError):
        return 0.0


def ai_landing_unobserved(mission):
    """UniqueNames of AI aircraft whose type was not seen coming to rest at the places the mission gives its faction:
    a native airbase it was seen at (registries/ai-airbase-landings.json), an author-made airbase with a runway (types listed there), or a ship
    (registries/ai-ship-landings.json; UtilityHelo1 only within the listed distance; Multirole1 and trainer only with their tail hook mounted)."""
    d = _data_init()
    name = map_name_of(mission)
    natives = d["airbases"].get(name, set())
    out = []
    for a in mission.get("aircraft", []):
        if not isinstance(a, dict) or a.get("playerControlled"):
            continue
        t, f = a.get("type"), a.get("faction")
        seen = d["ship_landings"].get(t) or {"ships": [], "within_m": None}
        pos = a.get("globalPosition") or {}
        near = seen["within_m"]

        def close(ship):
            sp = ship.get("globalPosition") or {}
            try:
                return math.hypot(pos["x"] - sp["x"], pos["z"] - sp["z"]) <= near
            except (KeyError, TypeError):
                return False
        need = seen.get("needs_loadout_key")
        has_need = need is None or any(isinstance(k, dict) and k.get("Key") == need for k in selected(a))
        on_ship = has_need and any(isinstance(s, dict) and s.get("faction") == f and s.get("type") in seen["ships"] and (near is None or close(s))
                                   for s in mission.get("ships", []))
        at_airbase = name in d["entries_supported"] and any(
            isinstance(b, dict) and b.get("faction") == f and b.get("UniqueName") in natives and t in d["airbase_landings"].get(b.get("UniqueName"), ())
            for b in mission.get("airbases", []))
        at_author = t in d["author_runway_types"] and any(
            isinstance(b, dict) and b.get("faction") == f and b.get("IsOverride") is False and any(_runway_length(r) >= d["author_runway_min"].get(t, 0) for r in b.get("runways") or [])
            for b in mission.get("airbases", []))
        if not (on_ship or at_airbase or at_author):
            out.append(str(a.get("UniqueName")))
    return out


def ai_at_refusing_airbase(mission):
    """'UniqueName: Type at Airbase[, Airbase]' for AI aircraft whose faction's only places to land are native airbases that this type was seen destroyed
    at (about 19 s after the start) when it was its faction's only airbase (registries/ai-airbase-landings.json seen_destroyed_when_only_airbase).
    A faction with a ship that registers as an airbase, an author-made airbase, or any native airbase that is not listed for the type is not flagged."""
    d = _data_init()
    name = map_name_of(mission)
    if name not in d["entries_supported"] or name not in d["airbases"]:
        return []
    natives, refused, ships = d["airbases"][name], d["airbase_refusals"], ship_factions(mission)
    out = []
    for a in mission.get("aircraft", []):
        if not isinstance(a, dict) or a.get("playerControlled") or a.get("faction") in ships:
            continue
        entries = [b for b in mission.get("airbases", []) if isinstance(b, dict) and b.get("faction") == a.get("faction") and _own_airbase_entry(b, natives)]
        if entries and all(b.get("UniqueName") in natives and a.get("type") in refused.get(b.get("UniqueName"), ()) for b in entries):
            out.append(f"{a.get('UniqueName')}: {a.get('type')} at {', '.join(str(b.get('UniqueName')) for b in entries)}")
    return out


def player_spawn_status(mission):
    """Where the player can start and how well that is known:
    "initial"   a player aircraft exists at the start (not one that only a SpawnUnit outcome spawns);
    "verified"  a joinable faction owns (airbases entry) a native airbase, or has a ship of a type, at which a player was seen to buy an airframe and spawn
                (registries/airbases.json player_spawn_seen: Maris Airport, the Annex carrier AssaultCarrier1);
    "potential" a joinable faction owns another airbase entry or an airbase ship, or an outcome modifies an airbase: a place the player might spawn, never tested;
    "none"      nothing of these (the player has nowhere to start)."""
    held_back = {n for o in mission.get("outcomes", []) if isinstance(o, dict) for n in o.get("UnitsToSpawn") or []}  # absent until a SpawnUnit outcome fires
    if any(isinstance(a, dict) and a.get("playerControlled") and a.get("UniqueName") not in held_back for a in mission.get("aircraft", [])):
        return "initial"
    joinable = {f.get("factionName") for f in mission.get("factions", []) if isinstance(f, dict) and not f.get("preventJoin")}
    owned = [b for b in mission.get("airbases", []) if isinstance(b, dict) and b.get("faction") in joinable]
    seen = _data_init()["spawn_seen"].get(map_name_of(mission), set())
    if any(b.get("UniqueName") in seen and b.get("IsOverride") is True for b in owned):
        return "verified"
    if any(isinstance(s, dict) and s.get("type") in _data_init()["spawn_seen_ships"] and s.get("faction") in joinable and s.get("UniqueName") not in held_back
           for s in mission.get("ships", [])):
        return "verified"
    if owned or joinable & ship_factions(mission) or any(isinstance(o, dict) and o.get("Type") == "ModifyAirbase" for o in mission.get("outcomes", [])):
        return "potential"
    return "none"


def player_spawn_possible(mission):
    """True unless the player has nowhere to start (player_spawn_status is not "none"); a "potential" place counts because the validator only warns."""
    return player_spawn_status(mission) != "none"


def empty_unit_names(mission):
    """'list[index]' for every placed unit whose UniqueName is empty (the game's own Tutorial 1 has one; the Mission Editor names every unit)."""
    return [f"{c}[{i}]" for c in UNIT_CATEGORIES + ("missiles", "pilots") for i, u in enumerate(mission.get(c, [])) if isinstance(u, dict) and u.get("UniqueName") == ""]


def dangling_references(mission):
    """'owner -> name' for names that objectives and outcomes refer to and that the mission does not define: objectives (objectivesToStart,
    targetObjectives), units (UnitsToSpawn, UnitsToRemove, UnitsToReveal, targetUnits; missiles: targetUnitName, guidingUnit) and airbases (targetAirbases, ModifyAirbase.airbase).
    Names of the map's own units and airbases (they start with '<' or are native airbase names) are not checked."""
    objs = set(_names(mission.get("objectives", [])))
    units = {n for c in UNIT_CATEGORIES + ("missiles", "pilots") for n in _names(mission.get(c, []))}
    natives = _data_init()["airbases"].get(map_name_of(mission), set())
    bases = set(_names(mission.get("airbases", []))) | set(natives)
    out = []

    def check(owner, names, known, what):
        for n in names or []:
            if isinstance(n, str) and n and n not in known and not n.startswith("<"):
                out.append(f"{owner} -> {what} {n}")
    for o in mission.get("objectives", []):
        if isinstance(o, dict):
            check(o.get("UniqueName"), o.get("targetObjectives"), objs, "objective")
            check(o.get("UniqueName"), o.get("targetUnits"), units, "unit")
            check(o.get("UniqueName"), o.get("targetAirbases"), bases, "airbase")
    for o in mission.get("outcomes", []):
        if isinstance(o, dict):
            check(o.get("UniqueName"), o.get("objectivesToStart"), objs, "objective")
            for key in ("UnitsToSpawn", "UnitsToRemove", "UnitsToReveal"):
                check(o.get("UniqueName"), o.get(key), units, "unit")
            if isinstance(o.get("airbase"), str):
                check(o.get("UniqueName"), [o["airbase"]], bases, "airbase")
    for m in mission.get("missiles", []):
        if isinstance(m, dict):
            for key in ("targetUnitName", "guidingUnit"):
                if isinstance(m.get(key), str):
                    check(m.get("UniqueName"), [m[key]], units, "unit")
    return out


def known_mount(key):
    return isinstance(key, str) and key in _data_init()["mounts"]


def all_units(mission):
    return [u for c in UNIT_CATEGORIES for u in mission.get(c, []) if isinstance(u, dict)]


def unknown_types(mission):
    out = []
    for c in UNIT_CATEGORIES:
        for u in mission.get(c, []):
            if isinstance(u, dict) and not known_type(c, u.get("type")):
                out.append(f"{u.get('UniqueName')} ({c}: {u.get('type')})")
    return out


def unknown_other_types(mission, list_name):
    """Entries of the missiles or pilots list whose type is not a key of the catalog section of that name: 'NAME (missiles: TYPE; did you mean AAM1?)'."""
    keys = _data_init()["other_types"][list_name]
    out = []
    for u in mission.get(list_name, []) or []:
        if isinstance(u, dict) and not (isinstance(u.get("type"), str) and u["type"] in keys):
            t = u.get("type")
            near = [k for k in sorted(keys) if k.lower() == str(t).lower()] or difflib.get_close_matches(str(t), sorted(keys), 3, 0.5)   # a wrong case first
            out.append(f"{u.get('UniqueName')} ({list_name}: {t}" + (f"; did you mean {', '.join(near)}?" if near else "") + ")")
    return out


def _names(items):
    return [u.get("UniqueName") for u in items if isinstance(u, dict) and isinstance(u.get("UniqueName"), str) and u.get("UniqueName") != ""]


def selected(aircraft):
    """The Selected list of an aircraft's savedLoadout ([] when the aircraft has no savedLoadout: it loaded and spawned without one), each entry
    as {"Key": the mount key it stands for} (saved_key: a cargo load is UnitCargo, an empty one ""), its Cargo list kept."""
    out = []
    for k in (aircraft.get("savedLoadout") or {}).get("Selected") or []:
        e = {"Key": saved_key(k) or ""}
        if isinstance(k, dict) and isinstance(k.get("Cargo"), list):
            e["Cargo"] = k["Cargo"]
        out.append(e)
    return out


def duplicate_names(mission):
    """Names used more than once within one unit list (aircraft, vehicles, ships, containers, buildings, scenery, missiles, pilots) or within
    airbases, objectives or outcomes. The game skips empty names."""
    groups = [_names(mission.get(c, [])) for c in UNIT_CATEGORIES + ("missiles", "pilots", "airbases", "objectives", "outcomes")]
    out = []
    for g in groups:
        out += [str(n) for n, c in collections.Counter(g).items() if c > 1]
    return sorted(out)


def waypoints_without_label(mission):
    """'unit: waypoint index' for every waypoint of a vehicle or ship whose objective label is empty (such a unit did not move and the game threw)."""
    out = []
    for cat in ("vehicles", "ships"):
        for u in mission.get(cat, []) if isinstance(mission.get(cat), list) else []:
            for i, w in enumerate(u.get("waypoints") or [] if isinstance(u, dict) else []):
                if isinstance(w, dict) and w.get("objective") == "":
                    out.append(f"{u.get('UniqueName')}: waypoint {i}")
    return out


def duplicate_names_across_lists(mission):
    """Names that appear in two or more different unit lists (and not repeated inside a single list: duplicate_names reports those)."""
    seen = collections.defaultdict(set)
    for c in UNIT_CATEGORIES + ("missiles", "pilots"):
        for n in set(_names(mission.get(c, []))):
            seen[n].add(c)
    return sorted(str(n) for n, cats in seen.items() if len(cats) > 1)


def _typed_item_fields(mission):
    """Fields an objective or an outcome has that the schema lists for neither all objectives (outcomes) nor its Type. The schema checks these through if/then
    clauses, which do not report unknown properties, so they are compared here."""
    defs = _data_init()["schema_root"]["$defs"]
    out = []
    for key, name in (("objectives", "objective"), ("outcomes", "outcome")):
        base = set(defs[name]["properties"])
        by_type = {}
        for clause in defs[name].get("allOf", []):
            t = clause.get("if", {}).get("properties", {}).get("Type", {}).get("const")
            if t:
                by_type.setdefault(t, set()).update(clause.get("then", {}).get("properties", {}))
        items = mission.get(key)
        for i, o in enumerate(items if isinstance(items, list) else []):
            if isinstance(o, dict):
                allowed = base | by_type.get(o.get("Type"), set())
                out += [f"{key}/{i}: Additional properties are not allowed ({k!r} was unexpected)" for k in o if k not in allowed]
    return out


def unknown_fields(mission):
    """'path: property' for every field the schema does not list (the game ignored such fields in the mission it loaded), including fields of objectives and
    outcomes that their Type does not have."""
    return _schema_split(mission)[1] + _typed_item_fields(mission)


def reveal_without_faction(mission):
    """'objective -> outcome' for every RevealUnit outcome fired by an objective with no faction (Mission Start): it reveals to nobody (fact out.reveal-needs-faction)."""
    reveals = {o.get("UniqueName") for o in mission.get("outcomes", []) if isinstance(o, dict) and o.get("Type") == "RevealUnit"}
    return [f"{o.get('UniqueName')} -> {n}" for o in mission.get("objectives", []) if isinstance(o, dict) and not o.get("Faction")
            for n in o.get("Outcomes", []) if n in reveals]


def routes_past_first_point(mission):
    """'unit: N route points' for every ground vehicle free to move (holdPosition false) with a waypoint after its first whose label names no
    objective of the mission: five of five route tanks whose points were all labelled 'Unit Spawn' ended at their first point (facts
    ai.route-first-point-stop, ai.route-first-point-only), while a waypoint labelled with an objective's name was driven to when that objective
    started (fact ai.route-labelled-waypoint)."""
    names = {o.get("UniqueName") for o in mission.get("objectives", []) if isinstance(o, dict)} - {"Mission Start"}
    out = []
    for u in mission.get("vehicles", []) if isinstance(mission.get("vehicles"), list) else []:
        if not isinstance(u, dict) or u.get("holdPosition", True) or not isinstance(u.get("waypoints"), list) or len(u["waypoints"]) < 2:
            continue
        idle = [w for w in u["waypoints"][1:] if not isinstance(w, dict) or w.get("objective") not in names]
        if idle:
            out.append(f"{u.get('UniqueName')}: {len(u['waypoints'])} route points" + (f", {len(idle)} waiting for no event" if len(idle) < len(u["waypoints"]) - 1 else ""))
    return out


def missing_outcomes(mission):
    """'objective -> outcome' for every outcome name an objective lists that is not in the top-level outcomes array."""
    have = set(_names(mission.get("outcomes", [])))
    return [f"{o.get('UniqueName')} -> {n}" for o in mission.get("objectives", []) if isinstance(o, dict)
            for n in o.get("Outcomes", []) if n not in have]


def supply_in_other_category(mission):
    """Starting-supply keys that are a key of a category other than aircraft and vehicles (the game throws on these)."""
    other = {k for c in ("ships", "containers", "buildings", "scenery") for k in _data_init()["types"][c]}
    return [f"{f.get('factionName')}: {s.get('UnitType')}" for f in mission.get("factions", []) if isinstance(f, dict)
            for s in f.get("supplies", []) if isinstance(s, dict) and s.get("UnitType") in other]


def supplies_held_back(mission):
    """Starting supplies the faction AI never uses because their count does not exceed what it holds back (facts econ.reserve-vehicles, econ.ai-aircraft)."""
    types, out = _data_init()["types"], []
    for f in mission.get("factions", []):
        if not isinstance(f, dict):
            continue
        air = (f.get("reserveAirframes") or 0) + (0 if f.get("preventJoin") else f.get("extraReservesPerPlayer", 1))
        for s in f.get("supplies") or []:
            key, n = (s.get("UnitType"), s.get("Count")) if isinstance(s, dict) else (None, None)
            if not isinstance(n, int):
                continue
            if key in types["vehicles"] and n <= f.get("reserveVehicles", 2):
                out.append(f"{f.get('factionName')}: {key} x{n} (holds back {f.get('reserveVehicles', 2)})")
            elif key in types["aircraft"] and f.get("AIAircraftLimit", 6) > 0 and n <= air:
                out.append(f"{f.get('factionName')}: {key} x{n} (holds back {air})")
    return out


_HELPERS = {f.__name__: f for f in (
    terrain_known, terrain_height, terrain_water, max_terrain_height_within, in_grid, station_count, station_options, mount_flag,
    aircraft_requires_event_content, known_type, known_supply, all_units, unknown_types, selected, waypoints_without_label, duplicate_names, duplicate_names_across_lists, unknown_fields,
    exclusive_station_conflicts, known_airbase, factions_with_airbase, airbase_entry_factions, known_mount, missing_outcomes,
    supply_in_other_category, ai_landing_unobserved, ai_without_place, ai_at_refusing_airbase, player_spawn_possible, dangling_references, empty_unit_names,
    unknown_other_types, reveal_without_faction, routes_past_first_point, supplies_held_back)}


# ---- rule evaluation ---------------------------------------------------------------------------------------------

def _eval(node, env):
    # eval is intentional: it runs only the expressions in this repo's rules.json (repo-authored, never taken from a
    # mission file); the mission is passed in as data. Builtins are limited to the few the rules use.
    expr = ast.Expression(body=node)
    ast.fix_missing_locations(expr)
    # env goes in as globals, not locals: names used inside generator expressions are looked up in globals
    scope = dict(env, __builtins__={"all": all, "any": any, "len": len, "min": min, "max": max, "sum": sum,
                                    "enumerate": enumerate, "range": range, "abs": abs, "set": set, "sorted": sorted})
    return eval(compile(expr, "<rule>", "eval"), scope)


def _label(v):
    if isinstance(v, dict):
        return str(v.get("UniqueName") or v.get("factionName") or v.get("DisplayName") or json.dumps(v)[:60])
    return str(v)


def _offenders(node, env):
    """Names of the items that make `node` false, or None if the expression has a shape this cannot explain."""
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        if _eval(node.values[0], env):
            return []
        return _offenders(node.values[-1], env) if len(node.values) == 2 else None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = node.operand
        if isinstance(inner, ast.Call) and getattr(inner.func, "id", "") == "any" and inner.args \
                and isinstance(inner.args[0], ast.GeneratorExp):
            return _gen_items(inner.args[0], env, want=True)
        if isinstance(inner, ast.Call) and getattr(inner.func, "id", "") in _HELPERS:
            value = _eval(inner, env)
            return [str(v) for v in value] if isinstance(value, (list, tuple)) else None
        return None
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "all" and node.args \
            and isinstance(node.args[0], ast.GeneratorExp):
        return _gen_items(node.args[0], env, want=False)
    return None


def _gen_items(gen, env, want):
    first = gen.generators[0].target
    if not isinstance(first, ast.Name):
        return None
    pair = ast.Tuple(elts=[ast.Name(id=first.id, ctx=ast.Load()), gen.elt], ctx=ast.Load())
    comp = ast.ListComp(elt=pair, generators=gen.generators)
    names = []
    for item, value in _eval(comp, env):
        if bool(value) == want and _label(item) not in names:
            names.append(_label(item))
    return names


def _run_rules(mission, map_name, structure_ok):
    env = dict(_HELPERS, mission=mission, map_name=map_name)
    failures, warnings, errors, skipped = [], [], [], []
    for rule in _data_init()["rules"]:
        try:
            node = ast.parse(rule["expr"], mode="eval").body
            if _eval(node, env):
                continue
            try:
                offenders = _offenders(node, env)
            except Exception:
                offenders = None
            entry = {"id": rule["id"], "description": rule["description"], "fix": rule.get("fix", ""), "offenders": offenders}
            (warnings if rule.get("level") == "warning" else failures).append(entry)
        except Exception as e:  # a rule that cannot run on this mission (usually because the structure is wrong)
            if structure_ok:
                errors.append({"id": rule["id"], "error": f"{type(e).__name__}: {e}"})
            else:
                skipped.append(rule["id"])
    return failures, warnings, errors, skipped


# ---- the rest ----------------------------------------------------------------------------------------------------

def _path(err):
    return "/".join(str(p) for p in err.absolute_path) or "(root)"


def _non_finite(obj, path="", out=None):
    out = [] if out is None else out
    if isinstance(obj, float) and not math.isfinite(obj):
        out.append(f"{path or '(root)'}: {obj} is not a finite number")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool) and abs(obj) > FLOAT32_MAX:
        out.append(f"{path or '(root)'}: a number beyond the range of the game's 32-bit floats")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _non_finite(v, f"{path}/{k}", out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _non_finite(v, f"{path}/{i}", out)
    return out


def _is_num(v):
    try:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    except OverflowError:  # an integer too large for a float
        return False


def _range_warnings(mission):
    ranges = _data_init()["ranges"]
    out = []

    def check(label, value, r):
        if not _is_num(value):
            return
        if "min" in r and value < r["min"] or "max" in r and value > r["max"]:
            lo, hi = r.get("min", "-inf"), r.get("max", "inf")
            out.append(f"{label} = {value} is outside the editor's range {lo} to {hi}")

    for section in ("missionSettings", "environment"):
        obj = mission.get(section)
        if isinstance(obj, dict):
            for field, r in ranges[section].items():
                check(f"{section}.{field}", obj.get(field), r)
    for i, fac in enumerate(mission.get("factions", []) if isinstance(mission.get("factions"), list) else []):
        if not isinstance(fac, dict):
            continue
        name = fac.get("factionName", i)
        for field, r in ranges["factions"].items():
            if field.startswith("supplies[]"):
                for s in fac.get("supplies", []) if isinstance(fac.get("supplies"), list) else []:
                    if isinstance(s, dict):
                        check(f"factions[{name}].supplies[{s.get('UnitType')}].Count", s.get("Count"), r)
            else:
                check(f"factions[{name}].{field}", fac.get(field), r)
    return out


def _schema_split(mission):
    """(schema errors, unknown fields): both as 'path: message' lists. Unknown fields (additionalProperties / unevaluatedProperties) are reported apart because the
    game ignores them."""
    d = _data_init()
    validator = jsonschema.Draft202012Validator(d["schema_root"], registry=d["schema_registry"])
    errs = sorted(validator.iter_errors(mission), key=lambda e: list(map(str, e.absolute_path)))
    # a failing property inside a unit makes jsonschema also report that unit's valid properties as "unevaluated"; drop those
    # when something else is wrong at or below the same place, so the message does not point at valid fields
    errs = [e for e in errs if not (e.validator == "unevaluatedProperties" and any(
        o is not e and o.validator != "unevaluatedProperties" and list(o.absolute_path)[:len(e.absolute_path)] == list(e.absolute_path)
        for o in errs))]
    msg = lambda e: f"{_path(e)}: {e.message[:200]}"
    unknown = [msg(e) for e in errs if e.validator in ("additionalProperties", "unevaluatedProperties")]
    return [msg(e) for e in errs if e.validator not in ("additionalProperties", "unevaluatedProperties")], unknown


def _validate(mission):
    d = _data_init()
    result = {"ok": False, "clean": False, "map": None, "schema_errors": [], "rule_failures": [], "rule_warnings": [],
              "range_warnings": [], "rule_errors": [], "rules_skipped": [], "unverified": []}
    if not isinstance(mission, dict):
        result["schema_errors"].append("(root): a mission must be a JSON object")
        return result
    result["schema_errors"] = _schema_split(mission)[0] + _non_finite(mission)
    map_name = map_name_of(mission)
    result["map"] = map_name
    structure_ok = not result["schema_errors"]
    result["range_warnings"] = _range_warnings(mission)
    if map_name is not None:
        for c in UNIT_CATEGORIES:
            if c == "aircraft":  # aircraft are not checked against the terrain
                continue
            for u in mission.get(c, []) if isinstance(mission.get(c), list) else []:
                p = u.get("globalPosition") if isinstance(u, dict) else None
                if isinstance(p, dict) and _is_num(p.get("x")) and _is_num(p.get("z")) and \
                        not terrain.in_bounds(map_name, p["x"], p["z"]):
                    result["unverified"].append(
                        f"{c}: {u.get('UniqueName')!r} at ({p['x']}, {p['z']}) is outside the {map_name} terrain data; "
                        "terrain rules are not applied to it")
        if map_name not in d["entries_supported"]:
            for a in mission.get("airbases", []) if isinstance(mission.get("airbases"), list) else []:
                if isinstance(a, dict):
                    result["unverified"].append(
                        f"airbases: {a.get('UniqueName')!r} on {map_name}: giving an airbase to a faction was only run on "
                        f"{', '.join(sorted(d['entries_supported']))}, so the entry is not counted as a place for AI aircraft to land or the player to spawn")
        f, w, e, s = _run_rules(mission, map_name, structure_ok)
        result["rule_failures"], result["rule_warnings"], result["rule_errors"], result["rules_skipped"] = f, w, e, s
    else:
        result["rules_skipped"] = [r["id"] for r in d["rules"]]
        if structure_ok:
            result["schema_errors"].append("MapKey: not a known map key")
    result["ok"] = not (result["schema_errors"] or result["rule_failures"] or result["rule_errors"])
    result["clean"] = result["ok"] and not (result["rule_warnings"] or result["range_warnings"] or result["unverified"])
    return result


def validate(mission):
    """Validate a parsed mission. Never raises; an internal failure is reported as a rule error."""
    try:
        return _validate(mission)
    except Exception as e:
        return {"ok": False, "clean": False, "map": None, "schema_errors": [], "rule_failures": [], "rule_warnings": [],
                "range_warnings": [], "rule_errors": [{"id": "*", "error": f"{type(e).__name__}: {e}"}],
                "rules_skipped": [], "unverified": []}


def _reject_constant(name):
    raise ValueError(f"{name} is not valid JSON")


def load_mission(path):
    """Parse a mission file (UTF-8 with or without BOM, or UTF-16 with a BOM: the game loaded a UTF-16 mission); NaN and Infinity are rejected."""
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
    return json.loads(text, parse_constant=_reject_constant)
