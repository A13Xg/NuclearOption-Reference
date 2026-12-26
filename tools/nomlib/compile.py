"""Compile a mission spec into a JsonVersion 6 mission (see library/components/).

    from nomlib.compile import compile_spec, SpecError
    result = compile_spec(spec)          # raises SpecError(problems) when the spec cannot be built
    result["mission"]                    # the mission dict
    result["report"]                     # warnings, notes, event -> objective map, validator result

A spec: {"name", "description", "map", "settings", "player", "airbases", "units", "events"}. Units and groups share the "units" list (the kind decides);
events are {"id", "after"?, "dormant"?, "for"?, "when": {<trigger>}, "do": [{<action>}, ...]}. `dormant: true` waits for an explicit `start` action.
Every parameter is defined in library/components/*.json.
"""
import copy
import difflib
import math
import re

import grid
import maps
import places
import roads
import terrain
import validate_mission as vm
from nomlib import analysis, factions, graph, intent, library, loadouts, ops
from nomlib import plan as plan_mod
from nomlib import builder as mb
from nomlib.defaults import AIR_START_AGL_M, AVOID_M, MAX_EVENT_S, ROUTE_PACE
from nomlib.problems import Problem

NAME_RE = ops.NAME_RE
FACTIONS = {"Boscali": "Boscali", "Primeva": "Primeva", "Neutral": ""}
TRIGGERS = ("start", "seconds", "destroyed", "captured", "reached", "events_done", "dialogue", "near_units", "crash", "spot", "sortie")
ACTIONS = ("spawn", "remove", "message", "score", "airbase", "environment", "faction", "reveal", "stop", "complete", "start", "end")
ORDER = {"all": "CompleteAll", "any": "CompleteAny", "some": "CompleteSome", "in_order": "InOrder"}
UNIT_KINDS = ("aircraft", "vehicle", "ship", "building", "scenery", "container")
GROUP_KINDS = ("formation", "convoy", "fleet", "cluster")
SECTION_WORD = {"building": "buildings", "vehicle": "vehicle", "scenery": "scenery"}   # what a group's unknown type is told it is not
LIST_OF = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "building": "buildings", "scenery": "scenery", "container": "containers"}
POSITION_TRIGGERS = ("destroyed", "captured", "reached", "near_units")
AGL_IN_AT = ("alt and agl go on the unit beside 'at', not inside it: {\"at\": {\"x\": X, \"z\": Z}, \"agl\": 300}; "
             "inside 'at' they would be ignored and an aircraft would start at the default height")
PLAYER_TRIGGERS = ("reached", "near_units", "dialogue", "crash", "spot", "sortie")   # objectives only a player's aircraft can complete (graph.PLAYER_TYPES)


SECTION_OF = {"aircraft": "aircraft", "vehicle": "groundVehicles"}  # catalog.json section of a registry kind, where it is not the kind + "s"


class SpecError(Exception):
    """problems: a list of nomlib.problems.Problem (each a str carrying path, rule and fix)."""
    def __init__(self, problems):
        self.problems = [p if isinstance(p, Problem) else Problem("", str(p)) for p in problems]
        super().__init__("; ".join(self.problems[:8]) + (f" (+{len(self.problems) - 8} more)" if len(self.problems) > 8 else ""))


class PlaceError(ValueError):
    """A position that cannot be resolved, with the rule id of the problem (nomlib/problems.py)."""
    def __init__(self, msg, rule=None):
        super().__init__(msg)
        self.rule = rule


def _near(word, options):
    m = difflib.get_close_matches(str(word), [str(o) for o in options], n=3)
    return f" Did you mean: {', '.join(m)}?" if m else ""


class Compiler:
    def __init__(self, spec):
        self.spec = spec
        self.problems, self.warnings, self.notes = [], [], []
        self.comps = library.components()
        self.map = maps.canonical(spec.get("map", "Terrain1")) or spec.get("map", "Terrain1")  # build() reports an unknown name
        self.positions = {}      # unit id -> (x, z)
        self.alt_info = {}       # aircraft id -> {alt_m, agl_m, source}
        self.members = {}        # group id -> [member ids]
        self.unit_kind = {}      # unit id -> list name
        self.airbase_pos = {}    # airbase name -> (x, z)
        self.custom_airbases = set()
        self.auto_used = []
        self.leg_warned = set()  # (where, leg end, what) already warned about
        self.routes = {}         # unit id -> [{to, length_m, max_grade, arrives_s, after?}]
        self.route_waits = []    # (where, unit id, waypoint dict, event id) for every route point with `after`, resolved before the events compile
        self.route_paces = []    # (where, owner id, unit id, waypoint dicts, leg seconds) for every route with pace 'drive' (pace_events)
        self.auto_moves = []     # {"where", "want", "near": (x, z), "site": (x, z), "moved_m"} per auto site
        self.relies = {}         # untested mechanic or unknown id -> one line (shown once per build)
        self.player_faction = "Boscali"
        self.lists = {k: [] for k in ("aircraft", "vehicles", "ships", "containers", "buildings", "scenery")}
        self.misfits = {}        # (type, faction) -> [unit ids] the game's own missions never give that side (registries/faction-use.json)
        self.headings = {}       # unit id -> heading in degrees (for {from: id, ahead|behind|left|right})
        self.path_ids = {}       # "units[3]" -> the unit id, so a problem names both
        self.plan = {}           # plan entry id -> entry (intent.plan)
        self.links = {}          # plan entry id -> [{id, type, faction, list}] of the units that name it with `for`
        self.unit_for = {}       # unit id -> plan entry id
        self.loadout_note = {}   # unit id -> how its loadout was chosen when the spec gave none
        self.declared_role = {}  # unit id -> the role its loadout preset or plan entry declares
        self.event_points = {}   # event id -> [(x, z)] of its reached points (for auto `avoid`)

    # ---- parameter checking against library/components ----------------------------------------------------------------------------
    def err(self, where, msg, rule=None, fix=None, id=None):
        m = re.match(r"^(\w+(?:\.\w+)?\[\d+\])", where or "")
        p = Problem(where, msg, rule, fix, id or (self.path_ids.get(m.group(1)) if m else None))
        if p not in self.problems:   # a group's members share its fields: one problem, not one per member
            self.problems.append(p)

    def check(self, obj, comp_id, where, allow=()):
        comp = self.comps[comp_id]
        names = {p["name"] for p in comp["params"]} | set(allow)
        if not isinstance(obj, dict):
            self.err(where, f"expected an object for {comp_id}", "wrong-type")
            return False
        ok = True
        for k in obj:
            if k not in names:
                self.err(where, f"unknown parameter {k!r} for {comp_id}.{_near(k, sorted(names))} Parameters: {', '.join(sorted(names))}", "unknown-field")
                ok = False
        for p in comp["params"]:
            n = p["name"]
            if n not in obj:
                if p.get("required"):
                    self.err(where, f"missing required parameter {n!r} ({p['doc']})", "missing-field")
                    ok = False
                continue
            if not self._type_ok(obj[n], p, where):
                ok = False
            elif p.get("keys") and isinstance(obj[n], dict):   # the object's documented fields: a misspelt one would be ignored silently
                for bad in sorted(set(obj[n]) - set(p["keys"])):
                    if bad in self.ENV_OLD and self.ENV_OLD[bad] in p["keys"]:
                        self.err(f"{where}.{n}.{bad}", f"{bad!r} is the game's own name; the spec spells it {self.ENV_OLD[bad]!r} (in settings and in the environment action alike)",
                                 "old-spelling", f"rename {bad} to {self.ENV_OLD[bad]}")
                        ok = False
                        continue
                    self.err(where, f"{n}: unknown field {bad!r}.{_near(bad, p['keys'])} Fields: {', '.join(p['keys'])}", "unknown-field")
                    ok = False
        return ok

    def _type_ok(self, v, p, where):
        t, n = p["type"], p["name"]
        good = {"string": lambda x: isinstance(x, str) and x != "", "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
                "integer": lambda x: isinstance(x, int) and not isinstance(x, bool), "boolean": lambda x: isinstance(x, bool), "array": lambda x: isinstance(x, list) and len(x) > 0,
                "object": lambda x: isinstance(x, dict), "position": lambda x: isinstance(x, (dict, str)), "route": lambda x: isinstance(x, list) and all(isinstance(e, (dict, str)) for e in x),
                "loadout": lambda x: isinstance(x, (str, list)), "const": lambda x: True, "enum": lambda x: True}
        if t.startswith("ref:"):
            reg = t[4:]
            keys = self._registry(reg)
            if v not in keys:
                self.err(where, f"{n}={v!r} is not a {reg} key.{_near(v, keys)} See catalog/catalog.json ({SECTION_OF.get(reg, reg + 's')} section)" if reg != "scenery" else f"{n}={v!r} is not a scenery key.{_near(v, keys)}",
                         "unknown-airbase" if reg == "airbase" else "unknown-key", "use an airbase of the map (catalogUse.py list airbases)" if reg == "airbase" else f"use a {reg} key of the catalog (catalogUse.py find WORDS)")
                return False
            return True
        if t in ("enum", "const") and v not in p.get("enum", []):
            self.err(where, f"{n}={v!r} must be one of {p.get('enum')}", "bad-value")
            return False
        if t in good and not good[t](v):
            self.err(where, f"{n}={v!r} must be a {t}", "wrong-type")
            return False
        return True

    def _registry(self, reg):
        d = vm._data_init()
        if reg == "airbase":
            return sorted(d["airbases"].get(self.map, set()))
        cat = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "building": "buildings", "scenery": "scenery", "container": "containers"}[reg]
        return sorted(d["types"][cat])

    # ---- positions -------------------------------------------------------------------------------------------------------------------
    def center_of_airbase(self, name):
        if name in self.airbase_pos:
            return self.airbase_pos[name]
        c = vm.airbase_center(self.map, name)
        return (c["x"], c["z"]) if c else None

    def resolve(self, at, where):
        """(x, z) for an `at` value, or None after recording a problem. Every position form ends here, so this is where a position is checked to be a
        finite number inside the map's terrain data."""
        try:
            xz = self._resolve(at, where)
            return self.check_xz(xz) if xz is not None else None
        except ValueError as e:
            self.err(where, str(e), getattr(e, "rule", None))
            return None

    def check_xz(self, xz):
        """(x, z) unchanged when it is finite and inside the map's terrain data, else a PlaceError (off-map)."""
        x, z = xz
        if not (math.isfinite(x) and math.isfinite(z)):
            raise PlaceError(f"position ({x}, {z}) is not a finite number", "off-map")
        if not terrain.in_bounds(self.map, x, z):
            x0, x1, z0, z1 = terrain.extent(self.map)
            raise PlaceError(f"({x:.0f}, {z:.0f}) is outside the {self.map} map (x {x0:.0f} to {x1:.0f}, z {z0:.0f} to {z1:.0f})", "off-map")
        return x, z

    def _resolve(self, at, where):
        """(x, z) for one position form, before the bounds check."""
        if isinstance(at, str):
            try:
                return grid.decode(at, self.map)
            except (ValueError, KeyError) as e:
                raise PlaceError(str(e), "position-form")
        if not isinstance(at, dict):
            raise PlaceError("position must be {x, z}, a grid reference, or a reference form", "position-form")
        if "agl" in at or "alt" in at:
            raise PlaceError(AGL_IN_AT, "agl-in-at")
        if "x" in at and "z" in at:
            return float(at["x"]), float(at["z"])
        polar = lambda base: (base[0] + at.get("range", 0.0) * math.sin(math.radians(at.get("bearing", 0.0))), base[1] + at.get("range", 0.0) * math.cos(math.radians(at.get("bearing", 0.0))))
        if "from" in at:
            return self.relative(at)
        if "unit" in at:
            if at["unit"] not in self.positions:
                raise PlaceError(f"unit {at['unit']!r} is not defined before this entry (define it earlier in 'units')", "defined-later")
            return polar(self.positions[at["unit"]])
        if "airbase" in at:
            c = self.center_of_airbase(at["airbase"])
            if c is None:
                raise PlaceError(f"airbase {at['airbase']!r} is not a native airbase of {self.map} nor a custom one defined earlier", "unknown-airbase")
            return polar(c)
        if "auto" in at:
            return self.auto_site(at, where)
        if "place" in at:
            bad = sorted(set(at) - {"place"})
            if bad:
                raise PlaceError(f"unknown field {bad[0]!r} in a place position. Use {{place: NAME}} for its centre, {{place: NAME, auto: land|water|road|town}} "
                                 f"for a site inside it, or {{from: NAME, bearing, km}}", "unknown-field")
            p = self.place(at["place"])
            return float(p["centre"][0]), float(p["centre"][1])
        raise PlaceError("unknown position form; use x/z, a grid reference, unit, airbase, place, from or auto", "position-form")

    def place(self, name):
        """A named place of this map (world/places.json), case-insensitive, or a PlaceError with suggestions."""
        try:
            return places.find(self.map, name)
        except places.PlaceNotFound as e:
            raise PlaceError(str(e), "unknown-place")

    REL_KEYS = ("from", "bearing", "km", "ahead", "behind", "left", "right")
    OFFSETS = ("ahead", "behind", "left", "right")

    def relative(self, at):
        """{from: AIRBASE | UNIT ID, bearing: DEG, km: N}: `bearing` is absolute (degrees clockwise from north) from the airbase's centre or the unit.
        {from: UNIT ID, ahead|behind|left|right: KM}: offsets along and across the heading of that unit (the player is "Player")."""
        bad = sorted(set(at) - set(self.REL_KEYS))
        if bad:
            raise PlaceError(f"unknown field {bad[0]!r} in a 'from' position.{_near(bad[0], self.REL_KEYS)} Use from, bearing and km (bearing is absolute: degrees clockwise "
                             f"from north), or from and ahead/behind/left/right in km (relative to the heading of the unit in from)", "unknown-field")
        src = at["from"]
        if not isinstance(src, str) or not src:
            raise PlaceError("'from' must name an airbase, a place or a unit id defined earlier", "wrong-type")
        head = None
        if src in self.positions:
            base, head = self.positions[src], self.headings.get(src)
        elif src in self.members and self.members[src] and self.members[src][0] in self.positions:
            base, head = self.positions[self.members[src][0]], self.headings.get(self.members[src][0])
        else:
            c = self.center_of_airbase(vm.airbase_key(self.map, src))
            if c is None:
                try:
                    p = places.find(self.map, src)
                    c = (float(p["centre"][0]), float(p["centre"][1]))
                except places.PlaceNotFound:
                    pass
            if c is None:
                raise PlaceError(f"from {src!r} is not a unit defined before this entry, an airbase or a place of {self.map}.{_near(src, list(self.positions) + self._registry('airbase') + [p['name'] for p in places.all_places(self.map)])}",
                                 "defined-later" if src not in self._registry("airbase") else "unknown-airbase")
            base = c
        rel = [k for k in self.OFFSETS if k in at]
        nums = lambda k: isinstance(at.get(k), (int, float)) and not isinstance(at.get(k), bool)
        if ("bearing" in at or "km" in at) and rel:
            raise PlaceError("give bearing and km (absolute: degrees clockwise from north) or ahead/behind/left/right (km, relative to the heading of from), not both", "position-form")
        if "bearing" in at or "km" in at:
            if not (nums("bearing") and nums("km")):
                raise PlaceError("a 'from' position needs bearing (degrees clockwise from north: absolute, not relative to any heading) and km, both numbers", "position-form")
            if at["km"] < 0 or at["km"] > 200:
                raise PlaceError(f"km is {at['km']}: the distance is in km, 0-200, not metres (the largest map is about 164 km across)", "bad-value")
            b, d = math.radians(at["bearing"]), float(at["km"]) * 1000.0
            return base[0] + d * math.sin(b), base[1] + d * math.cos(b)
        if not rel:
            raise PlaceError("a 'from' position needs bearing and km (absolute), or ahead/behind/left/right in km (relative to the heading of from)", "position-form")
        for k in rel:
            if not nums(k) or at[k] < 0:
                raise PlaceError(f"{k} must be a distance in km, 0 or more", "wrong-type")
            if at[k] > 200:
                raise PlaceError(f"{k} is {at[k]} km: ahead, behind, left and right are in km, not metres (the largest map is about 164 km across)", "bad-value")
        if head is None:
            raise PlaceError(f"{src} is an airbase or a place and has no heading: use bearing (absolute, degrees clockwise from north) and km", "position-form")
        fwd = (at.get("ahead", 0.0) - at.get("behind", 0.0)) * 1000.0
        side = (at.get("right", 0.0) - at.get("left", 0.0)) * 1000.0
        h = math.radians(head)
        return base[0] + fwd * math.sin(h) + side * math.cos(h), base[1] + fwd * math.cos(h) - side * math.sin(h)

    AUTO_KEYS = ("auto", "near", "place", "radius", "clear", "index", "spacing", "max_move", "airbase_clear", "prefer", "relief", "avoid", "avoid_m", "bridges")
    ROUGH_M = 25.0   # relief within 60 m over which a vehicle's ground is reported as rough
    AUTO_SITES = ("land", "water", "road", "town", "apron")

    def avoid_points(self, ids):
        """(x, z) of everything an auto site must keep clear of: units and groups placed earlier, and the reached points or the placed targets of events."""
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise PlaceError("avoid must be a list of unit, group or event ids", "wrong-type")
        pts = []
        for i in ids:
            if i in self.positions:
                pts.append(self.positions[i])
            elif i in self.members:
                pts += [self.positions[m] for m in self.members[i] if m in self.positions]
            elif i in self.event_points:
                pts += [p if isinstance(p, tuple) else self.positions[p] for p in self.event_points[i] if isinstance(p, tuple) or p in self.positions]
            else:
                raise PlaceError(f"avoid: {i!r} is not a unit or group defined before this entry, nor an event id.{_near(i, list(self.positions) + list(self.members) + list(self.event_points))}",
                                 "defined-later")
        return pts

    def auto_site(self, at, where="auto", fits=None):
        """The nearest free site of the kind asked to `near` (or to the centre of `place`, and inside it when the place is an area):
        land (flat dry ground), water (open water), road (a point on one of the game's road centrelines, off bridges unless bridges: true)
        or town (a road point inside one of the map's built-up areas). `fits(x, z)` is an extra test (a group's footprint).
        Every site is recorded in self.auto_moves; a move over 1 km is a warning, one over `max_move` an error."""
        want = at["auto"]
        if want not in self.AUTO_SITES:
            raise PlaceError("auto must be 'land', 'water', 'road', 'town' or 'apron'", "bad-value")
        bad = sorted(set(at) - set(self.AUTO_KEYS))
        if bad:
            raise PlaceError(f"unknown auto field {bad[0]!r}.{_near(bad[0], self.AUTO_KEYS)} Fields: {', '.join(self.AUTO_KEYS)}", "unknown-field")
        keep_clear = self.avoid_points(at["avoid"]) if "avoid" in at else []
        avoid_m = float(at.get("avoid_m", AVOID_M))
        area = None
        if "place" in at:
            if "near" in at:
                raise PlaceError("give place or near, not both (place already sets the centre)", "position-form")
            area = self.place(at["place"])
            near = {"x": area["centre"][0], "z": area["centre"][1]}
        else:
            near = at.get("near", {"x": 0, "z": 0})
        base = self.resolve(near, f"{where}.near") if not (isinstance(near, dict) and "x" in near) else (float(near["x"]), float(near["z"]))
        if base is None:
            raise PlaceError("auto.near could not be resolved (see the problem for its .near)", "defined-later")
        cx, cz = base
        field = None
        if want == "apron":
            named_ab = near.get("airbase") if isinstance(near, dict) else None
            if not named_ab or len(near) != 1:
                raise PlaceError("auto: 'apron' needs near: {airbase: NAME} (a native airbase: its service points, runways and taxi lines are the game's own)", "position-form")
            field = places.airfield(self.map, named_ab)
            if field is None:
                raise PlaceError(f"auto: 'apron' works at the map's native airbases only; {named_ab!r} is not one of {', '.join(places.airfield_names(self.map))}", "bad-value")
        if area is not None and area["kind"] in places.LAYER_OF or (area is not None and area["kind"] == "town"):
            inside = lambda x, z, _a=area: places.contains(self.map, _a, x, z)
        else:
            inside = None
        radius = float(at.get("radius", 600.0 if field else max(15000.0, places.radius_m(area) + 2000.0) if area else 15000.0))
        clear = float(at.get("clear", 300.0))
        index = int(at.get("index", 0))
        spacing = float(at.get("spacing", 40.0 if field else 600.0))
        if at.get("prefer", "near") not in ("near", "high", "low"):
            raise PlaceError("auto prefer must be near, high or low", "bad-value")
        # native and custom airbases other than the one named as `near` are kept at a distance
        ab_clear = float(at.get("airbase_clear", 1000.0))
        named = near.get("airbase") if isinstance(near, dict) else None
        bases = [c for nm, c in ((nm, self.center_of_airbase(nm)) for nm in list(self._registry("airbase")) + sorted(self.custom_airbases)) if c and nm != named]
        step = 250
        found = []

        def free(x, z):
            if any(math.hypot(x - a, z - b) < spacing for a, b in self.auto_used) or any(math.hypot(x - a, z - b) < spacing for a, b in found):
                return False
            if ab_clear > 0 and any(math.hypot(x - a, z - b) < ab_clear for a, b in bases):
                return False
            if keep_clear and any(math.hypot(x - a, z - b) < avoid_m for a, b in keep_clear):
                return False
            if inside and not inside(x, z):
                return False
            if want != "water" and places.on_any_runway(self.map, x, z):   # the game's own runways (world/features.json): never a site on one
                return False
            if want == "land" and places.on_any_taxiway(self.map, x, z):   # nor where aircraft taxi
                return False
            return not fits or fits(x, z)
        if want in ("road", "town"):
            pts = places.road_points(self.map, bridges=bool(at.get("bridges", False)))
            steep = []   # sites on rough ground (the unit warning's own limit), used only when no other is free
            for x, z, _h in sorted(pts, key=lambda p: math.hypot(p[0] - cx, p[1] - cz)):
                if math.hypot(x - cx, z - cz) > radius:
                    break
                if (terrain.height_at(self.map, x, z) or 0) <= 0 or terrain.inland_water_at(self.map, x, z) is not None:
                    continue
                if want == "town" and places.in_town(self.map, x, z) is None:
                    continue
                if free(x, z):
                    if (terrain.relief(self.map, x, z, 60.0) or 0.0) > self.ROUGH_M:
                        steep.append((x, z))
                        continue
                    found.append((x, z))
                    if at.get("prefer", "near") == "near" and len(found) > index:
                        break
            if len(found) <= index:
                found += [p for p in steep if all(math.hypot(p[0] - a, p[1] - b) >= spacing for a, b in found)]
        if field is not None:   # flat dry ground near the airfield's service points, off its runways and taxi lines
            # Every apron site at one airfield is kept beside the first one placed there, so a munitions truck and a fuel tanker
            # share one stop (in play the first two Maris sites were 628 m apart, across the runway: fact placement.auto-apron-played).
            aprons = self.__dict__.setdefault("apron_sites", {})
            anchor = aprons.get(named_ab)
            cands = places.apron_candidates(self.map, field, radius)

            def apron_ok(x, z):
                if (terrain.height_at(self.map, x, z) or 0) <= 0.5 or not terrain.is_flat_land(self.map, x, z, radius=30.0, min_height=0.5,
                                                                                            max_relief=float(at.get("relief", 6.0))):
                    return False
                return not places.on_airfield_paths(field, x, z) and free(x, z)
            for _pass in range(2):
                ordered = cands if anchor is None else sorted(cands, key=lambda p, _a=anchor: math.hypot(p[0] - _a[0], p[1] - _a[1]))
                for x, z, _d in ordered:
                    if (x, z) in found or not apron_ok(x, z):
                        continue
                    found.append((x, z))
                    if anchor is None or (at.get("prefer", "near") == "near" and len(found) > index):
                        break
                if anchor is None and found:
                    anchor = found[0]
                    if len(found) > index:
                        break
                    continue
                break
            if found and named_ab not in aprons:
                aprons[named_ab] = found[min(index, len(found) - 1)]
        for r in range(0, int(radius) + 1, step) if want in ("land", "water") else ():
            pts = [(cx, cz)] if r == 0 else [(cx + r * math.cos(a * math.pi / 18), cz + r * math.sin(a * math.pi / 18)) for a in range(36)]
            for x, z in pts:
                x, z = round(x / 250) * 250, round(z / 250) * 250
                if (x, z) in found or not terrain.in_bounds(self.map, x, z):
                    continue
                if want == "land" and not terrain.is_flat_land(self.map, x, z, max_relief=float(at.get("relief", 6.0))):
                    continue
                if want == "water" and not terrain.is_open_water(self.map, x, z, clear):
                    continue
                if not free(x, z):
                    continue
                found.append((x, z))
            if at.get("prefer", "near") == "near" and len(found) > index:
                break
        if len(found) <= index:
            raise PlaceError(f"no free {want} site found within {int(radius)} m of ({cx:.0f}, {cz:.0f})" + (f" inside {area['name']}" if inside else "")
                             + (f" at least {avoid_m:.0f} m from {', '.join(at['avoid'])}" if keep_clear else "")
                             + "; raise radius or move 'near'", "no-site")
        if at.get("prefer") in ("high", "low"):
            found.sort(key=lambda p: terrain.height_at(self.map, *p), reverse=at["prefer"] == "high")
        site = found[index]
        moved = math.hypot(site[0] - cx, site[1] - cz)
        if "max_move" in at and moved > float(at["max_move"]):
            raise PlaceError(f"the nearest free {want} site is {moved:.0f} m from 'near' ({cx:.0f}, {cz:.0f}), more than max_move {float(at['max_move']):.0f} m", "max-move")
        if want == "town":
            self.rely(None, where, "unk.auto-town")
        if want == "apron":
            self.rely(None, where, "unk.auto-apron")
        self.auto_used.append(site)
        self.auto_moves.append({"where": where, "want": want, "near": (cx, cz), "site": site, "moved_m": round(moved), **({"place": area["name"]} if area else {})})
        if moved > 1000:
            self.warnings.append(f"{where}: auto moved this {moved / 1000:.1f} km from 'near' ({cx:.0f}, {cz:.0f}) to ({site[0]:.0f}, {site[1]:.0f}) {self._grid(*site)}; "
                                 f"check it still fits the plan (max_move limits it)")
        return site

    PLAYER_AIR_START_SEEN = ("Fighter1", "CAS1", "AttackHelo1", "CargoJet1", "Darkreach")

    # unknowns that apply only in a case the build checks for itself (an aircraft on the ground, an Ignus airbase, ...): not listed for every use of the component
    CONDITIONAL_UNKNOWNS = ("unk.ground-start", "unk.player-aircraft-types", "unk.spawn-points", "unk.ignus-airbase-owner", "unk.sam-network", "unk.auto-town", "unk.auto-apron",
                            "unk.neutral-units", "unk.roads", "unk.spawn-ships", "unk.cargo-load")

    def rely(self, comp_id, where, unknown=None):
        """Record, once per build, that the mission depends on a component that is not verified or on an unknown."""
        if unknown:
            u = library.unknowns().get(unknown, {})
            self.relies.setdefault(unknown, {"what": u.get("text", unknown), "where": []})["where"].append(where)
            return
        c = self.comps.get(comp_id, {})
        if c.get("status", "verified") != "verified":
            self.relies.setdefault(comp_id, {"what": f"{comp_id} is {c['status']}" + (f" ({', '.join(c.get('unknowns', []))})" if c.get("unknowns") else ""), "where": []})["where"].append(where)
        else:   # a verified component is verified for what was tested; the open questions it lists still apply
            for u in c.get("unknowns", []):
                if u not in self.CONDITIONAL_UNKNOWNS:
                    self.rely(None, f"{where} ({comp_id})", u)

    DEFAULT_AGL_M = AIR_START_AGL_M   # an aircraft with neither alt nor agl starts this high above the ground (nomlib/defaults.py)
    ALT_SLACK_M = 5.0   # an alt this far below the ground grid is still accepted: the grid reads about 1.5 m off the game's own heights

    @staticmethod
    def at_base(d):
        """True when the aircraft is placed relative to an airbase: it spawns there, not in the air."""
        return isinstance(d.get("at"), dict) and "airbase" in d["at"]

    def air_alt(self, d, x, z, where, step=0.0):
        """Altitude above sea level for an aircraft or waypoint at (x, z): `alt` (absolute) or `agl` (metres above the ground there; the ground height
        is looked up here). Neither: an aircraft spawned in the air gets DEFAULT_AGL_M AGL; one placed at an airbase stays on the ground there
        (whatever alt or agl it is given is used as is). Both is an error. Returns (alt_m, how) where how says which was used."""
        if "alt" in d and "agl" in d:
            raise ValueError("give alt (above sea level) or agl (above the ground), not both")
        h = terrain.height_at(self.map, x, z)
        if "alt" in d:
            alt = float(d["alt"]) + step
            floor = max(h, 0.0) if h is not None else 0.0
            if not math.isfinite(alt) or alt < floor - self.ALT_SLACK_M:
                raise ValueError(f"alt {d['alt']} m is below the {'ground' if h is not None and h > 0 else 'sea'} there ({floor:.0f} m above sea level): "
                                 f"alt is metres above sea level; give at least {floor:.0f}, or agl (metres above the ground)")
            return alt, "alt"
        if h is None:
            raise ValueError(f"({x:.0f}, {z:.0f}) is outside the {self.map} terrain data, so agl cannot be looked up: give alt")
        if "agl" in d and not (math.isfinite(float(d["agl"])) and float(d["agl"]) >= 0):
            raise ValueError(f"agl {d['agl']} must be 0 or more (metres above the ground)")
        if "agl" not in d and self.at_base(d):
            return max(h, 0.0) + 2.0, "on the ground at the base"
        agl = float(d.get("agl", self.DEFAULT_AGL_M)) + step
        return max(h, 0.0) + agl, ("agl" if "agl" in d else f"default {self.DEFAULT_AGL_M:g} m agl")

    def _speed(self, kind, typ):
        return analysis.unit_info("vehicles" if kind == "vehicle" else "ships", typ)["speed_ms"]

    def _grid(self, x, z):
        try:
            return grid.encode(x, z, self.map)
        except (ValueError, KeyError):
            return "-"

    def heading_of(self, d, x, z, where):
        if "toward" in d:
            t = self.resolve(d["toward"], where)
            if t is None:
                return 0.0
            return math.degrees(math.atan2(t[0] - x, t[1] - z)) % 360
        return float(d.get("heading", 0.0))

    def loadout(self, typ, spec, where, uid=None):
        """One key per station for a loadout: a preset (nomlib/loadouts.py: mixed, air, strike, sead, antiship, ROLE_hook, empty, hook) or a list of keys.
        No loadout (spec None): the unit's plan entry's loadout, else `mixed` (loadouts.default_role), noted in the build."""
        try:
            if spec is None:
                pe = self.plan.get(self.unit_for.get(uid)) if uid else None
                if pe and pe.get("loadout") is not None:
                    spec, how = pe["loadout"], f"from its plan entry {self.unit_for[uid]}"
                else:
                    spec, how = loadouts.default_role(typ) or "empty", "the default: some air-to-air and some air-to-ground where the type can carry both"
                self.loadout_note[uid] = f"{spec if isinstance(spec, str) else 'station keys'} ({how})"
            if isinstance(spec, str) and spec in loadouts.ROLES + tuple(f"{r}_hook" for r in loadouts.ROLES):
                self.declared_role[uid] = spec.replace("_hook", "")
            keys = loadouts.resolve(typ, spec)
            cargo = [(i, k) for i, k in enumerate(keys) if isinstance(k, dict)]
            for i, k in cargo:
                if not loadouts.is_cargo(k):
                    self.err(f"{where}[{i}]", f"a loadout entry is a mount key or {{\"cargo\": [UNIT KEYS]}}, not {k}", "loadout",
                             f"catalogUse.py use {typ} lists each station's options and cargo bay")
                    return None
            flat = [loadouts.station_key(k) for k in keys]
            n = vm.station_count(typ)
            if len(keys) != n:
                self.err(where, f"{typ} has {n} stations; the loadout has {len(keys)} entries", "loadout-length",
                         f"give {n} keys, one per station ('' for an empty one), or a preset (catalogUse.py use {typ})")
                return None
            bad = [k for k in flat if k and not vm.known_mount(k)]
            if bad:
                self.err(where, f"not weapon mounts: {bad}.{_near(bad[0], sorted(vm._data_init()['mounts']))}", "unknown-mount",
                         f"use keys from {typ}'s station options (catalogUse.py use {typ})")
                return None
            for i, k in cargo:
                self.rely(None, f"{where}[{i}] (a cargo load: {', '.join(k['cargo']) or 'empty'})", "unk.cargo-load")
                probs = loadouts.cargo_problems(typ, i, k["cargo"])
                if probs:
                    self.err(f"{where}[{i}]", "cargo: " + "; ".join(probs), "cargo-fit",
                             f"load fewer or smaller units (catalogUse.py use {typ} gives each bay's size and mass limit)")
                    return None
            if uid == "Player" and any(flat):
                weapons = loadouts.carried(typ, flat)
                text = ", ".join(f"{n:g} {w}" for w, n in weapons)
                loads = [", ".join(k["cargo"]) for _, k in cargo if k["cargo"]]
                if loads:
                    text = (text + "; " if text else "") + "in its cargo bay: " + "; ".join(loads)
                elif not text and cargo:
                    text = "an empty cargo bay"
                self.player_carries = f"the player's {typ} carries {text or 'nothing'}" + (" (a station of 2 pylons carries its mount on each: fact loadout.paired-pylons)" if weapons else "")
            return keys
        except loadouts.LoadoutError as e:
            can = loadouts.fillable(typ) if typ in vm._data_init()["stations"] else []
            self.err(where, str(e) if str(e).startswith("loadout") else f"loadout: {e}", "loadout", f"use one of {', '.join(can + ['empty'])} or station keys (catalogUse.py use {typ})" if can else None)
            return None
        except KeyError:
            self.err(where, f"{typ} has no stations in catalog/catalog.json (aircraft section)", "unknown-key")
            return None

    def route_xy(self, route, where):
        """(x, z) for every route point; a point takes the same forms as `at` ({x, z}, grid, {unit}, {airbase}, {auto}), plus `after` (route_afters).
        None after a problem."""
        out = []
        for j, p in enumerate(route or []):
            xy = self.resolve({k: v for k, v in p.items() if k != "after"} if isinstance(p, dict) else p, f"{where}.route[{j}]")
            if xy is None:
                return None
            out.append(xy)
        return out

    def route_afters(self, route, where):
        """The event id each route point waits for (its `after`), or None. A vehicle drives to a waypoint labelled with an objective's name only when
        that objective starts (fact ai.route-labelled-waypoint), so the point is labelled with a hidden helper objective that the event's completion
        starts (check_route_waits); a point without `after` is labelled 'Unit Spawn', which the game drives to only as the first point (rule
        vehicle-route-first-point)."""
        out = []
        for j, p in enumerate(route or []):
            a = p.get("after") if isinstance(p, dict) else None
            if a is not None and not isinstance(a, str):
                self.err(f"{where}.route[{j}]", "'after' must be an event id (a string)", "wrong-type")
                a = None
            out.append(a)
        return out

    STEEP = 0.4   # a grade over 40 % across 100 m is reported
    WET_LEG_M = 100.0     # a leg over this much water is reported (the ground grid is 20-30 m, so a shore clipped by a sample or two is not)
    LOW_GROUND_M = 2.0    # vehicles on ground below this height are warned about, not refused: the lowest ground played (HLT-L trucks held at 2 and 5 m,
                          # 100 m from the water, and at 6-7 m for 21 minutes: facts ground.shore-hold, ground.low-ground-hold; owner's decision, December 2026)

    def straight(self, a, b):
        """(steepest grade over 100 m, metres over water) of the straight line a-b on the ground grid, sampled every 25 m."""
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d <= 0:
            return 0.0, 0
        n = max(2, int(d / 25))
        pts = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
        hs = [terrain.height_at(self.map, x, z) for x, z in pts]
        w = max(1, int(round(100 / (d / n))))
        grade = max((abs(hs[i + w] - hs[i]) / (w * d / n) for i in range(len(hs) - w) if hs[i] is not None and hs[i + w] is not None), default=0.0)
        wet = sum(1 for (x, z), h in zip(pts, hs) if h is None or h <= 0.0 or terrain.inland_water_at(self.map, x, z) is not None)
        return grade, round(wet * d / n)

    def drive(self, a, b):
        """How a ground vehicle gets from a to b: (metres, steepest grade, metres over water, metres on bridges, by road). Vehicles path-find over the
        map's road network (fact ai.vehicle-roads), so a leg whose ends a road joins is measured along the road; any other leg as a straight line."""
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        r = roads.path(self.map, a, b) if d >= roads.MIN_LEG_M else None
        if r is None:
            return (d, *self.straight(a, b), 0, False)
        ends = [self.straight(a, r["points"][0]), self.straight(r["points"][-1], b)]   # to the road and from it
        return r["length_m"], max(r["max_grade"], *(g for g, _ in ends)), sum(w for _, w in ends), round(r["bridge_m"]), True

    def leg_warning(self, where, to, uid, text):
        """One warning per leg: the vehicles of a convoy share their route."""
        if (where, to, text[:6]) not in self.leg_warned:
            self.leg_warned.add((where, to, text[:6]))
            self.warnings.append(f"{where}: {uid}'s route leg to ({to[0]:.0f}, {to[1]:.0f}) {text}")

    def route_legs(self, start, pts, kind, speed_ms, uid, where, afters=None):
        """Length, steepest grade and travel time of each leg (a vehicle's by road where a road joins its ends: drive); a steep leg and one over water are
        warnings. Recorded in self.routes for the report. Travel time stops counting at the first leg that waits for an event (`after`), since the wait
        is not known here."""
        legs, prev, t = [], start, 0.0
        afters = afters or [None] * len(pts)
        for (x, z), a in zip(pts, afters):
            d, grade, wet, bridge, by_road = (math.hypot(x - prev[0], z - prev[1]), 0.0, 0, 0, False) if kind == "ship" else self.drive(prev, (x, z))
            if a is not None:
                speed_ms = 0.0   # the departure time is the event's start: no arrival times from here on
            t += d / speed_ms if speed_ms > 0 else 0.0
            legs.append({"to": (round(x), round(z)), "length_m": round(d), "max_grade": round(grade, 2), "arrives_s": round(t) if speed_ms > 0 else None,
                         **({"road": True} if by_road else {}), **({"bridge_m": bridge} if bridge else {}), **({"after": a} if a is not None else {})})
            if bridge:
                self.rely(None, f"{where} ({uid})", "unk.vehicle-bridges")
            if grade > self.STEEP:
                self.leg_warning(where, (x, z), uid, f"climbs {grade * 100:.0f} % over 100 m; vehicles on steep ground fell or never moved. Add a point around it")
            if wet >= self.WET_LEG_M:
                self.leg_warning(where, (x, z), uid, f"crosses {wet / 1000:.1f} km of water" + (" on the way to or from the road" if by_road else " and no road joins its ends")
                                 + ": vehicles cannot drive over water. Move an end, or plan the way with route.py")
            prev = (x, z)
        self.routes[uid] = legs

    def route_points(self, route, kind, where, uid=None, start=None, speed_ms=0.0):
        out = []
        pts = self.route_xy(route, where)
        if pts is None:
            return out
        afters = self.route_afters(route, where)
        if kind == "ship" and any(a is not None for a in afters):
            self.err(where, "'after' on a route point is for vehicles: ship routes waiting for an event have not been played", "unknown-field",
                     "leave 'after' out of the ship's route, or move the ship with an event that spawns it")
            afters = [None] * len(pts)
        seen = {}
        for j, a in enumerate(afters):
            if a is not None and a in seen:   # GroundVehicle.Vehicle_OnObjectiveStarted: one objective sends the vehicle to the earliest point it labels
                self.err(f"{where}.route[{j}]", f"after={a!r} is also on route[{seen[a]}]: the game sends a vehicle only to the earliest point waiting for an event and drops the rest",
                         "event-graph", "give each point its own event (a chain of timers, each after the one before), or pace: 'drive'")
            elif a is not None:
                seen[a] = j
        if uid and start and pts:
            self.route_legs(start, pts, kind, speed_ms, uid, where, afters)
        for j, ((x, z), a) in enumerate(zip(pts, afters)):
            h = terrain.height_at(self.map, x, z)
            if kind == "ship" and not terrain.is_open_water(self.map, x, z, 100.0):
                self.err(where, f"route point ({x:.0f}, {z:.0f}) is not open water (land within 100 m or outside the terrain data)", "not-open-water")
            if kind != "ship" and (h is None or h <= 0.0):
                self.err(where, f"route point ({x:.0f}, {z:.0f}) is not on land (ground {h if h is None else round(h, 1)} m); a vehicle cannot drive over water", "not-on-land",
                         "move the point onto land, or plan the route with route.py / compose.py column")
            elif kind != "ship" and terrain.inland_water_at(self.map, x, z) is not None:
                self.err(where, f"route point ({x:.0f}, {z:.0f}) is in water above sea level (a lake, the reservoir or a river); a vehicle cannot drive through it", "not-on-land",
                         "move the point onto land, or plan the route with route.py / compose.py column")
            elif kind != "ship" and h < self.LOW_GROUND_M:
                self.warnings.append(f"{where}: route point ({x:.0f}, {z:.0f}) is on ground {h:.1f} m above the sea, below the lowest ground played ({self.LOW_GROUND_M:g} m; facts ground.shore-hold, ground.low-ground-hold)")
            if kind == "ship":
                y = 0.0
            else:
                y = (h if h is not None else 0.0) + 1.0
            out.append(mb.waypoint(x, y, z, a) if a is not None else mb.waypoint(x, y, z))
            if a is not None:
                self.route_waits.append((f"{where}.route[{j}]", uid, out[-1], a))
        return out

    # ---- units -------------------------------------------------------------------------------------------------------------------------
    def name_ok(self, name, where):
        if not isinstance(name, str) or not NAME_RE.match(name) or name == "Mission Start":
            self.err(where, f"id {name!r} must start with a letter or digit, use letters, digits, space, _ . - and be at most 60 characters", "bad-id")
            return False
        if name in self.unit_kind or name in self.members:
            self.err(where, f"id {name!r} is used twice", "duplicate-id")
            return False
        return True

    def add_unit(self, kind, d, where, uid=None, at_override=None):
        uid = uid or d["id"]
        if kind == "scenery":
            fac = ""
        else:
            fname = d.get("faction", "Neutral" if kind == "building" else None)
            if fname not in FACTIONS:
                self.err(where, f"faction {fname!r} must be Boscali, Primeva or Neutral", "bad-value")
                return
            fac = FACTIONS[fname]
        if "speed" in d and not (isinstance(d["speed"], (int, float)) and not isinstance(d["speed"], bool) and math.isfinite(d["speed"]) and d["speed"] >= 0):
            self.err(where, f"speed {d['speed']!r} must be a number, 0 or more (m/s)", "bad-value")
            return
        pos = at_override or self.resolve(d["at"], where + ".at")
        if pos is None:
            return
        x, z = pos
        hdg = self.heading_of(d, x, z, where)
        rot = mb.heading(hdg)
        mp = self.map
        try:
            if kind == "aircraft":
                keys = self.loadout(d["type"], d.get("loadout"), where, uid)
                if keys is None:
                    return
                alt, how = self.air_alt(d, x, z, where)
                self.alt_info[uid] = {"alt_m": round(alt), "agl_m": round(alt - max(terrain.height_at(mp, x, z) or 0.0, 0.0)), "source": how}
                if how.startswith("on the ground") and not d.get("player"):
                    self.rely(None, f"{where} ({uid})", "unk.ground-start")
                if how.startswith("on the ground"):
                    self.warnings.append(f"{where}: {uid} is placed at an airbase with no alt or agl: it stands on the ground there (untested for AI aircraft; give alt or agl to put it in the air)")
                if how.startswith("default"):
                    self.warnings.append(f"{where}: {uid} has no alt or agl: started {self.DEFAULT_AGL_M:g} m above the ground ({alt:.0f} m); say agl or alt if that is not what you want")
                u = mb.aircraft_unit(d["type"], uid, x, alt, z, keys, speed=float(d.get("speed", 0.0 if self.at_base(d) else 200.0)), player=bool(d.get("player", False)), faction=fac, rotation=rot,
                                     fuel=float(d.get("fuel", 1.0)), skill=float(d.get("skill", 1.0)))
            elif kind == "vehicle":
                u = mb.place_vehicle(d["type"], uid, x, z, mp, faction=fac, rotation=rot)
                gh = terrain.height_at(mp, x, z)
                if gh is not None and gh < self.LOW_GROUND_M:
                    self.warnings.append(f"{where}: {uid} stands on low ground ({gh:.1f} m above sea level, {terrain.distance_to_water(mp, x, z, 300.0) or 'over 300'} m from the water). "
                                         f"Vehicles held at 2-7 m in play (facts ground.shore-hold, ground.low-ground-hold) and the game's own missions go lower, but ground below {self.LOW_GROUND_M:g} m "
                                         f"has not been played; use at: {{auto: 'land', near: {{x, z}}}} for higher ground")
                u["holdPosition"] = bool(d.get("hold", True))
                u["skill"] = float(d.get("skill", 0.7))
                rough = terrain.relief(mp, x, z, 60.0)
                if rough is not None and rough > self.ROUGH_M:
                    self.warnings.append(f"{where}: {uid} stands on rough ground ({rough:.0f} m of relief within 60 m); in one run a tank on 43 m was lost within 4 s and one on 37 m never moved. Use at: {{auto: 'land', near: {{x, z}}}} for a flat site")
                pace = d.get("pace")
                speed = d.get("_speed", self._speed("vehicle", d["type"])) * (ROUTE_PACE if pace else 1.0)
                u["waypoints"] = self.route_points(d.get("route"), "vehicle", where, uid, (x, z), speed)
                if pace and u["waypoints"]:
                    if any(isinstance(p, dict) and p.get("after") is not None for p in d.get("route") or []):
                        self.err(where, "pace 'drive' times every route point itself: leave 'after' out of the route's points, or leave pace out", "event-graph")
                    elif speed > 0:
                        for leg in self.routes.get(uid, []):
                            leg["paced"] = True
                        self.route_paces.append((where, d.get("_owner", uid), uid, u["waypoints"], [leg["length_m"] / speed for leg in self.routes.get(uid, [])]))
                if u["waypoints"] and u["holdPosition"]:
                    self.warnings.append(f"{where}: {uid} has a route but hold is true, so it will not move (set hold false)")
                elif len(u["waypoints"] or []) > 1:   # rule vehicle-route-first-point warns; only the MBT1 was played
                    self.rely(None, where, "unk.vehicle-route-following")
            elif kind == "ship":
                u = mb.place_ship(d["type"], uid, x, z, mp, faction=fac, rotation=rot)
                u["holdPosition"] = bool(d.get("hold", True))
                u["waypoints"] = self.route_points(d.get("route"), "ship", where, uid, (x, z), self._speed("ship", d["type"]))
                if u["waypoints"] and u["holdPosition"]:
                    self.warnings.append(f"{where}: {uid} has a route but hold is true, so it will not move (set hold false)")
            else:
                h = terrain.height_at(mp, x, z)
                if h is None:
                    raise ValueError(f"({x:.0f}, {z:.0f}) is outside the {mp} terrain data")
                if h <= 0 and kind in ("building", "container"):
                    raise ValueError(f"{uid} at ({x:.0f}, {z:.0f}) is over water (ground {h:.0f} m): it would be placed on the sea bed")
                if kind in ("building", "container") and terrain.inland_water_at(mp, x, z) is not None:
                    raise ValueError(f"{uid} at ({x:.0f}, {z:.0f}) is in water above sea level (a lake, the reservoir or a river): it would be placed on its bed")
                if h <= 0:
                    self.warnings.append(f"{where}: {uid} is scenery over water (ground {h:.0f} m); it is placed on the sea bed")
                elif h <= 5 and kind in ("building", "container"):
                    self.warnings.append(f"{where}: {uid} is at the water's edge (ground {h:.0f} m)")
                elif kind in ("building", "container"):
                    # a building cannot be levelled: relief under it and the sea nearby
                    rel, sea = terrain.relief(mp, x, z, 30.0), terrain.distance_to_water(mp, x, z, 150.0)
                    if rel is not None and rel > 12:
                        self.warnings.append(f"{where}: {uid} stands on {rel:.0f} m of relief within 30 m (a building is not levelled; use at: {{auto: 'land', relief: 8}})")
                    if sea is not None and h <= 15:
                        self.warnings.append(f"{where}: {uid} is {sea:.0f} m from the sea at {h:.0f} m; a building is placed at exactly this height, so check the shore by eye")
                if kind == "container":
                    u = mb.container_unit(d["type"], uid, x, h + float(d.get("above_ground", 8.0)), z, fac, rot)
                    self.warnings.append(f"{where}: containers are not recorded in replays; check {uid} by eye")
                elif kind == "building":
                    u = mb.base_unit(d["type"], uid, fac, x, h + 2.0, z, rot)
                    u["capturable"] = bool(d.get("capturable", False))
                else:
                    u = {"type": d["type"], "UniqueName": uid, "globalPosition": {"x": x, "y": h + 2.0, "z": z}, "rotation": rot}
        except ValueError as e:
            msg = str(e)
            self.err(where, f"{e}. Use at: {{auto: 'land'|'water', near: {{x, z}}}} to let the compiler choose a site",
                     "off-map" if "terrain data" in msg else "not-open-water" if "open water" in msg else "not-on-land" if re.search(r"water|sea bed", msg) else "bad-value",
                     "use at: {auto: 'land'|'water', near: {x, z}} to let the compiler choose a site")
            return
        if fac == "" and kind in ("aircraft", "vehicle", "ship"):
            self.rely(None, f"{where} ({uid})", "unk.neutral-units")
        if kind == "ship" and u.get("waypoints"):   # vehicles drive over the map's own roads (ai.vehicle-roads); sea lanes are not known
            self.rely(None, f"{where} ({uid})", "unk.roads")
        self.positions[uid] = (x, z)
        self.headings[uid] = hdg
        self.unit_kind[uid] = LIST_OF[kind]
        self.lists[LIST_OF[kind]].append(u)
        pid = self.unit_for.get(uid)
        if pid is not None:
            self.links.setdefault(pid, []).append({"id": uid, "type": d["type"], "faction": fac, "list": LIST_OF[kind]})
        if fac and factions.misfit(LIST_OF[kind], d["type"], fac):
            self.misfits.setdefault((LIST_OF[kind], d["type"], fac), []).append(uid)

    # ---- the plan (intent.plan, nomlib/plan.py) -----------------------------------------------------------------------------------------------
    def check_plan(self, spec):
        """The plan check of missionEngine.py plan, inside the build: a key, side or loadout problem is an error; a missing or malformed where, a missing why and a side that
        does not fit the game's missions are warnings (an old spec without a plan is not affected)."""
        res = plan_mod.check(spec, strict_where=False)
        for p in res["problems"]:
            if p.rule == "missing-field" and "'why'" in p.message:
                self.warnings.append(p)
            else:
                self.problems.append(p)
        for w in res["warnings"]:
            self.warnings.append(w)
        self.plan = {e["id"]: e for e in spec["intent"]["plan"] if isinstance(e, dict) and isinstance(e.get("id"), str)}

    @staticmethod
    def group_types(d):
        """The type of each member of a group: `types` used in turn over `count` (default: each once), or `type` for all; None without either."""
        types = d.get("types") if isinstance(d.get("types"), list) and d.get("types") else [d["type"]] if "type" in d else None
        if not types or not all(isinstance(t, str) for t in types):
            return None
        n = d.get("count", len(types or []))
        return [types[i % len(types)] for i in range(n)] if isinstance(n, int) and not isinstance(n, bool) and 0 < n <= 60 else None

    def group_size(self, d):
        """The number of members of a group (count, else one per entry of `types`), or 0 when it cannot be told."""
        n = d.get("count", len(d["types"]) if isinstance(d.get("types"), list) else 1)
        return n if isinstance(n, int) and not isinstance(n, bool) else 0

    def link(self, d, where, ids):
        """Record the plan entry a unit, group or the player names with `for`; False after a problem."""
        if "for" not in d:
            return True
        pid = d["for"]
        if isinstance(pid, dict):   # a group of several types: {TYPE: plan id}, one entry per type
            types = self.group_types(d)
            if not types or set(pid) != set(types):
                self.err(where, f"for={pid!r} must name one intent.plan id for each type of the group: {', '.join(dict.fromkeys(types or [])) or 'give the group types'}", "unknown-plan-entry")
                return False
            return all([self.link({"for": pid[t]}, where, [u for u, ut in zip(ids, types) if ut == t]) for t in dict.fromkeys(types)])
        if not isinstance(pid, str) or pid not in self.plan:
            self.err(where, f"for={pid!r} is not an id of intent.plan" + (f".{_near(pid, list(self.plan))} Plan ids: {', '.join(self.plan)}" if self.plan else " (the spec has no intent.plan)"),
                     "unknown-plan-entry")
            return False
        for u in ids:
            self.unit_for[u] = pid
        return True

    def plan_warnings(self):
        """With a plan: units that name no entry, units whose type or side differs from their entry's, and friendly strike aircraft that carry no anti-surface weapon."""
        if self.plan:
            spec_units = [d for d in self.spec.get("units", []) if isinstance(d, dict) and isinstance(d.get("id"), str)]
            unlinked = [d["id"] for d in spec_units if "for" not in d]
            if unlinked:
                self.warnings.append(Problem("units", f"{len(unlinked)} unit(s) name no plan entry: {', '.join(unlinked[:6])}" + (f" and {len(unlinked) - 6} more" if len(unlinked) > 6 else "")
                                             + ". Add for: ID (an intent.plan id) to each, so INTENT, PLACEMENT and the briefing trace it back to the request", "plan-link"))
            for pid, us in self.links.items():
                e = self.plan[pid]
                fac = FACTIONS.get(e.get("side"), e.get("side"))
                off = [u["id"] for u in us if u["type"] != e.get("type") or u["faction"] != fac]
                if off:
                    self.warnings.append(Problem(pid, f"plan entry {pid} is {e.get('type')} for {e.get('side')}, but {', '.join(off[:4])} name it and differ", "plan-link"))
        for line in analysis.strike_without_surface(self.lists["aircraft"], self.declared_role, self.unit_for, self.plan, self.player_faction):
            self.warnings.append(Problem("units", line, "strike-no-surface"))

    def faction_fit(self):
        """One warning per type and side that the game's own missions never pair (registries/faction-use.json): a design choice to confirm, never an error."""
        for (lst, typ, fac), ids in self.misfits.items():
            self.warnings.append(f"faction fit: {', '.join(ids[:4])}" + (f" and {len(ids) - 4} more" if len(ids) > 4 else "") + f" ({fac} {typ}): {factions.misfit(lst, typ, fac)}. "
                                 f"Fine if intended; otherwise give it to the other side or pick a {fac} type (catalogUse.py use {typ} shows the sides and platoons)")

    def convoy_types(self, d, where):
        """The vehicle type of each member of a convoy, lead first (`type` for all, or `types` in turn); None after a problem."""
        if ("type" in d) == ("types" in d):
            self.err(where, "a convoy takes either type (one vehicle type for all) or types (a list, lead vehicle first, used in turn over count)", "missing-field",
                     "give type, or types such as [\"MBT1\", \"MBT1\", \"Linebreaker_SAM\"]")
            return None
        return self.group_types(d) if self.known_types(d.get("types", [d.get("type")]), "vehicle", where) else None

    def known_types(self, types, reg, where):
        ok = True
        for key in types:
            if key not in self._registry(reg):
                self.err(where, f"{key!r} is not a {SECTION_WORD[reg]} key.{_near(key, self._registry(reg))}", "unknown-key")
                ok = False
        return ok

    def cluster_kind(self, d):
        """The unit kind of a cluster: its `category`, else the kind its first type belongs to (building before vehicle and scenery)."""
        kinds = {"buildings": "building", "vehicles": "vehicle", "scenery": "scenery"}
        if d.get("category") in kinds:
            return kinds[d["category"]]
        first = (d.get("types") or [None])[0]
        return next((k for k in ("building", "vehicle") if first in self._registry(k)), "building")

    def add_group(self, kind, d, where):
        gid = d["id"]
        comp_ok = self.check(d, f"group.{kind}", where)
        if not comp_ok:
            return
        n = int(self.group_size(d))
        if n < 1 or n > 60:
            self.err(where, "count must be 1-60", "bad-value")
            return
        ids = [f"{gid}_{i + 1}" for i in range(n)]
        for i in ids:
            if not self.name_ok(i, where):
                return
        fac = d.get("faction", "Neutral")
        self.members[gid] = ids
        if kind == "formation":
            pos = self.resolve(d["at"], where + ".at")
            if pos is None:
                return
            hd = self.heading_of(d, pos[0], pos[1], where)
            if "alt" in d and "agl" in d:
                self.err(where, "give alt (above sea level) or agl (above the ground), not both", "bad-value")
                return
            across = (math.cos(math.radians(hd)), -math.sin(math.radians(hd)))
            for i, uid in enumerate(ids):
                x, z = pos[0] + across[0] * d.get("spacing", 400.0) * i, pos[1] + across[1] * d.get("spacing", 400.0) * i
                self.add_unit("aircraft", {"type": d["type"], "faction": fac, "at": d["at"], **({"alt": d["alt"] + d.get("alt_step", 60.0) * i} if "alt" in d else {"agl": float(d["agl"]) + d.get("alt_step", 60.0) * i} if "agl" in d else {} if self.at_base(d) else {"agl": self.DEFAULT_AGL_M + d.get("alt_step", 60.0) * i}), "heading": hd, "speed": d.get("speed", 0.0 if self.at_base(d) else 150.0), **({"loadout": d["loadout"]} if "loadout" in d else {})}, where, uid, (x, z))
        elif kind == "fleet":
            pos = self.resolve(d["at"], where + ".at")
            if pos is None:
                return
            hd = self.heading_of(d, pos[0], pos[1], where)
            across = (math.cos(math.radians(hd)), -math.sin(math.radians(hd)))
            for i, uid in enumerate(ids):
                x, z = pos[0] + across[0] * d.get("spacing", 800.0) * i, pos[1] + across[1] * d.get("spacing", 800.0) * i
                self.add_unit("ship", {"type": d["type"], "faction": fac, "heading": hd, "hold": not d.get("route"), "route": d.get("route")}, where, uid, (x, z))
        elif kind == "convoy":
            if len(d["route"]) < 2:
                self.err(where, "a convoy route needs at least 2 points", "missing-field")
                return
            xy = self.route_xy(d["route"], where)
            if xy is None:
                return
            afters = self.route_afters(d["route"], where)
            route = [{"x": x, "z": z, **({"after": a} if a is not None else {})} for (x, z), a in zip(xy, afters)]
            types = self.convoy_types(d, where)
            if types is None:
                return
            spacing = float(d.get("spacing", 40.0))
            start, goal = (route[0]["x"], route[0]["z"]), (route[1]["x"], route[1]["z"])
            line = roads.trail(self.map, start, goal, spacing, n)   # on a road, the column stands along it
            if line is None or any((terrain.height_at(self.map, x, z) or 0.0) <= 0.0 for x, z, _ in line):
                ln = math.hypot(goal[0] - start[0], goal[1] - start[1]) or 1.0
                ux, uz = (goal[0] - start[0]) / ln, (goal[1] - start[1]) / ln
                hd = math.degrees(math.atan2(ux, uz)) % 360
                line = [(start[0] - ux * spacing * i, start[1] - uz * spacing * i, hd) for i in range(n)]
            slowest = min(self._speed("vehicle", t) for t in types)
            for uid, typ, (x, z, hd) in zip(ids, types, line):
                self.add_unit("vehicle", {"type": typ, "faction": fac, "heading": hd, "hold": False, "route": route[1:],
                                         **({"pace": d["pace"], "_owner": gid, "_speed": slowest} if d.get("pace") else {})}, where, uid, (x, z))
        elif kind == "cluster":
            rad = d.get("radius", 150.0)
            ring = [(rad * math.cos(2 * math.pi * i / n), rad * math.sin(2 * math.pi * i / n)) for i in range(n)]

            def on_land(cx, cz):   # every member on dry ground, not only the centre
                return all((terrain.height_at(self.map, cx + dx, cz + dz) or 0) > 5 for dx, dz in ring)
            at = d["at"]
            if isinstance(at, dict) and "auto" in at:
                try:
                    pos = self.auto_site(at, where + ".at", fits=on_land if at["auto"] in ("land", "road", "town", "apron") else None)
                except ValueError as e:
                    self.err(where + ".at", str(e), getattr(e, "rule", None))
                    return
            else:
                pos = self.resolve(at, where + ".at")
            if pos is None:
                return
            reg = self.cluster_kind(d)
            if not self.known_types(d["types"], reg, where):
                return
            for i, (uid, key) in enumerate(zip(ids, self.group_types(d))):
                self.add_unit(reg, {"type": key, "faction": fac, "heading": math.degrees(2 * math.pi * i / n) % 360}, where, uid, (pos[0] + ring[i][0], pos[1] + ring[i][1]))

    # ---- environment: one snake_case spelling in the spec (weather, time_of_day, wind_speed, ...), the game's names in the file ----------------------------------------
    # every field snake_case in the spec (settings and the action alike); the game's names (schema/environment.schema.json) are refused as old-spelling
    ENV_SPEC = {"weather": "weatherIntensity", "time_of_day": "timeOfDay", "cloud_altitude": "cloudAltitude", "wind_speed": "windSpeed",
                "wind_turbulence": "windTurbulence", "wind_heading": "windHeading", "wind_random_heading": "windRandomHeading",
                "moon_phase": "moonPhase", "time_factor": "timeFactor"}
    ENV_OLD = {g: s for s, g in ENV_SPEC.items()}

    def environment(self, env, where):
        """settings.environment in the spec's spelling -> the game's environment fields. The game's own (camelCase) names are refused,
        naming the spec's field; values outside the editor's ranges (schema/editor-ranges.json) are a warning (the editor keeps them: fact settings.ranges)."""
        if not isinstance(env, dict):
            self.err(where, "must be an object", "wrong-type")
            return {}
        out = {}
        ranges = _editor_ranges().get("environment", {})
        for k, v in env.items():
            if k in self.ENV_OLD:
                self.err(f"{where}.{k}", f"{k!r} is the game's own name; the spec spells it {self.ENV_OLD[k]!r} (in settings and in the environment action alike)", "old-spelling",
                         f"rename {k} to {self.ENV_OLD[k]}")
                continue
            game = self.ENV_SPEC.get(k)
            if game is None:
                self.err(f"{where}.{k}", f"unknown environment field {k!r}.{_near(k, list(self.ENV_SPEC))} Fields: {', '.join(self.ENV_SPEC)}", "unknown-field")
                continue
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                self.err(f"{where}.{k}", f"{k} must be a number", "wrong-type")
                continue
            r = ranges.get(game, {})
            if ("min" in r and v < r["min"]) or ("max" in r and v > r["max"]):
                self.warnings.append(f"{where}.{k}: {v} is outside the editor's range ({r.get('min', '-')}..{r.get('max', '-')}); the editor keeps such values (fact settings.ranges) but their effect is not known")
            out[game] = v
        return out

    # ---- build -------------------------------------------------------------------------------------------------------------------------
    def check_shape(self):
        """Every section has the container type the build code iterates (a null or a string where a list belongs would be a traceback)."""
        spec = self.spec
        for key, kind in (("settings", dict), ("player", dict), ("airbases", list), ("units", list), ("events", list)):
            if key in spec and not isinstance(spec[key], kind):
                self.err(key, f"must be {'an object' if kind is dict else 'a list'}, not {type(spec[key]).__name__}", "wrong-type")
        for key in ("airbases", "units", "events"):
            if isinstance(spec.get(key), list):
                for i, item in enumerate(spec[key]):
                    if not isinstance(item, dict):
                        self.err(f"{key}[{i}]", f"must be an object, not {type(item).__name__}", "wrong-type")
        for i, e in enumerate(spec.get("events") if isinstance(spec.get("events"), list) else []):
            if not isinstance(e, dict):
                continue
            w = f"events[{i}]"
            if "when" in e and not isinstance(e["when"], dict):
                self.err(w, "'when' must be an object with one trigger", "event-trigger")
            if "do" in e and (not isinstance(e["do"], list) or not all(isinstance(a, dict) for a in e["do"])):
                self.err(w, "'do' must be a list of action objects", "event-action")
            if e.get("after") is not None and not isinstance(e["after"], str):
                self.err(w, "'after' must be an event id (a string)", "wrong-type")
            if "for" in e and not isinstance(e["for"], str):
                self.err(w, "'for' must be Boscali or Primeva", "bad-value")
        if self.problems:
            raise SpecError(self.problems)

    def build(self):
        spec = self.spec
        self.check_shape()
        map_key = maps.canonical(spec.get("map", "Terrain1"))
        if map_key is None:
            self.err("map", "must be " + " or ".join(f"{k} ({maps.display_name(k)})" for k in maps.keys()), "bad-value")
            raise SpecError(self.problems)
        if spec.get("map", map_key) != map_key:   # one spelling: the key; a display name or alias is refused, naming the key
            self.err("map", map_form_message(spec["map"], map_key), "name-form", f"write \"map\": \"{map_key}\"")
        for where, given, shown in airbase_form_problems(spec, map_key):
            what = "is the game's key for" if vm.airbase_key(map_key, given).lower() == given.lower() else "is spelt differently from"
            self.err(where, f"{given!r} {what} {shown!r}; a spec names a native airbase exactly as the game shows it", "name-form", f"write {shown!r}")
        self.spec = spec = dict(spec, map=map_key)
        self.spec = spec = _canon_airbases(spec, map_key)  # an airbase named as the game shows it ("Feldspar International Airport") is its key from here on
        for k in spec:
            if k not in ("spec", "name", "description", "map", "settings", "player", "airbases", "units", "events", "notes", "intent"):
                self.err("spec", f"unknown top-level key {k!r}.{_near(k, ['name', 'description', 'map', 'settings', 'player', 'airbases', 'units', 'events', 'intent'])}", "unknown-field")
        if "intent" in spec:
            for p in intent.check_shape(spec["intent"]):
                self.err("intent", p, "intent-shape")
            if isinstance(spec["intent"], dict) and isinstance(spec["intent"].get("plan"), list):
                self.check_plan(spec)
        for i, e in enumerate(spec.get("events") or []):   # where each event's reached points are, for auto `avoid` (placed before the events compile)
            if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("when"), dict):
                w = e["when"]
                if isinstance(w.get("reached"), list):
                    self.event_points[e["id"]] = [(float(p["x"]), float(p["z"])) for p in w["reached"] if isinstance(p, dict) and isinstance(p.get("x"), (int, float)) and isinstance(p.get("z"), (int, float))]
                elif isinstance(w.get("destroyed"), list):
                    self.event_points[e["id"]] = [t for t in w["destroyed"] if isinstance(t, str)]
        name = spec.get("name", "")
        if not NAME_RE.match(name or ""):
            self.err("name", "required: the mission/folder name (letters, digits, space, _ . -)", "missing-field")
        m = mb.new_mission(spec.get("description", ""), ai_limit=16, map_name=self.map)
        st = spec.get("settings", {})
        if st:
            self.check(st, "settings", "settings")
            m["missionSettings"].update(st.get("missionSettings", {}))
            m["environment"].update(self.environment(st.get("environment", {}), "settings.environment"))
            for fname, over in st.get("factions", {}).items():
                for f in m["factions"]:
                    if f["factionName"] == fname:
                        f.update(over)
                        break
                else:
                    self.err("settings.factions", f"{fname!r} is not a faction (Boscali, Primeva)", "bad-value")
        pl = spec.get("player")
        if pl is not None:
            if self.check(pl, "player", "player"):
                self.player_faction = pl["faction"]
        # airbases
        for i, a in enumerate(spec.get("airbases", [])):
            w = f"airbases[{i}]"
            if "start" in a:
                if not self.check(a, "airbase.custom", w):
                    continue
                s, e = self.resolve(a["start"], w + ".start"), self.resolve(a["end"], w + ".end")
                if s is None or e is None:
                    continue
                y = terrain.height_at(self.map, (s[0] + e[0]) / 2, (s[1] + e[1]) / 2)
                if y is None:
                    self.err(w, "the runway is outside the terrain data", "runway")
                    continue
                length = math.hypot(e[0] - s[0], e[1] - s[1])
                hs = [terrain.height_at(self.map, s[0] + (e[0] - s[0]) * k / 20 + dz * (e[1] - s[1]) / (length or 1), s[1] + (e[1] - s[1]) * k / 20 - dz * (e[0] - s[0]) / (length or 1)) for k in range(21) for dz in (-40, 0, 40)]
                if any(h is None for h in hs):
                    self.err(w, "part of the runway is outside the terrain data", "runway")
                    continue
                if max(hs) - min(hs) > 6.0:
                    self.warnings.append(f"{w}: the ground varies by {max(hs) - min(hs):.0f} m along and beside this runway; the tested strip varied by under 6 m")
                if min(hs) <= 0.0:
                    self.warnings.append(f"{w}: part of the runway or the 40 m beside it is over water (ground at or below 0 m)")
                elif any(terrain.inland_water_at(self.map, s[0] + (e[0] - s[0]) * k / 20, s[1] + (e[1] - s[1]) * k / 20) is not None for k in range(21)):
                    self.warnings.append(f"{w}: part of the runway crosses water above sea level (a lake, the reservoir or a river)")
                if length < 1600:
                    self.warnings.append(f"{w}: the runway is under 1,600 m long; Fighter1 and Multirole1 were destroyed on 600-1,200 m runways and came to rest on 1,600 m and 2,400 m ones (CAS1 came to rest from 600 m)")
                m["airbases"].append(mb.custom_airbase(a["name"], FACTIONS[a["owner"]], s, e, y, a.get("width", 40.0), capturable=a.get("capturable", True)))
                self.airbase_pos[a["name"]] = ((s[0] + e[0]) / 2, (s[1] + e[1]) / 2)
                self.custom_airbases.add(a["name"])
            else:
                if not self.check(a, "airbase.native", w):
                    continue
                entry = mb.airbase_entry(a["name"], FACTIONS[a["owner"]])
                if "capturable" in a:
                    entry["Capturable"] = bool(a["capturable"])
                m["airbases"].append(entry)
        # player aircraft: placed first so units can be placed relative to "Player", or after the units when its own position names a unit (a start beside the carrier)
        def add_player():
            d = dict(pl["aircraft"])
            d.setdefault("id", "Player")
            d.setdefault("kind", "aircraft")
            d.setdefault("faction", pl["faction"])
            d["player"] = True
            if self.link(d, "player.aircraft", ["Player"]) and self.check(d, "unit.aircraft", "player.aircraft"):
                self.add_unit("aircraft", d, "player.aircraft", "Player")
                if d["type"] not in self.PLAYER_AIR_START_SEEN:
                    self.rely(None, f"player.aircraft ({d['type']})", "unk.player-aircraft-types")
        has_player = pl is not None and isinstance(pl.get("aircraft"), dict)
        at = pl["aircraft"].get("at") if has_player else None
        player_after = isinstance(at, dict) and ("unit" in at or (isinstance(at.get("near"), dict) and "unit" in at["near"]))
        if has_player and not player_after:
            add_player()
        # units and groups
        for i, d in enumerate(spec.get("units", [])):
            w = f"units[{i}]"
            if isinstance(d, dict) and isinstance(d.get("id"), str):
                self.path_ids[w] = d["id"]
            if not isinstance(d, dict) or "kind" not in d:
                self.err(w, f"needs a 'kind': {', '.join(UNIT_KINDS + GROUP_KINDS)}", "missing-field")
                continue
            if isinstance(d.get("id"), str) and not self.link(d, w, [d["id"]] if d.get("kind") in UNIT_KINDS else [f"{d['id']}_{n + 1}" for n in range(self.group_size(d))]):
                continue
            k = d["kind"]
            if k in UNIT_KINDS + GROUP_KINDS:
                self.rely(f"{'unit' if k in UNIT_KINDS else 'group'}.{k}", w)
            if {"SAMTrailer1", "Truck2-RSAM"} & set(self.group_types(d) or []):
                self.rely(None, f"{w} ({d.get('id')})", "unk.sam-network")
            if k in UNIT_KINDS:
                if self.check(d, f"unit.{k}", w) and self.name_ok(d["id"], w):
                    self.add_unit(k, d, w)
            elif k in GROUP_KINDS:
                if "id" in d and self.name_ok(d["id"], w):
                    self.add_group(k, d, w)
            else:
                self.err(w, f"unknown kind {k!r}.{_near(k, UNIT_KINDS + GROUP_KINDS)}", "bad-value")
        if has_player and player_after:
            add_player()
        if self.problems:
            raise SpecError(self.problems)
        self.faction_fit()
        self.plan_warnings()
        for k, lst in self.lists.items():
            m[k] = lst
        self.pace_events()
        self.route_wait_events()
        if self.problems:
            raise SpecError(self.problems)
        self.compile_events(m)
        if self.map == "Terrain_naval":
            native = set(self._registry("airbase"))
            used = sorted({n for n in _airbase_names(spec) if n in native})
            if used:
                self.rely(None, ", ".join(used), "unk.ignus-airbase-owner")
        self.rely_on_settings(spec, has_player, pl)
        if pl is not None and not has_player and vm.player_spawn_status(m) == "potential":
            self.rely(None, "player (no aircraft placed: the player spawns at an airbase or ship of their faction that was never tested as a spawn)", "unk.spawn-points")
        if self.problems:
            raise SpecError(self.problems)
        return m

    ECONOMY_FIELDS = ("startingBalance", "regularIncome", "killReward", "AIAircraftLimit", "supplies", "extraReservesPerPlayer", "reserveAirframes", "reserveVehicles", "playerJoinAllowance")

    def rely_on_settings(self, spec, has_player, pl):
        """What the faction settings and a player who picks an aircraft rest on: open questions no single unit or event carries."""
        for fac, s in ((spec.get("settings") or {}).get("factions") or {}).items():
            if not isinstance(s, dict):
                continue
            used = [k for k in self.ECONOMY_FIELDS if s.get(k)]
            if used:
                self.rely(None, f"settings.factions.{fac} ({', '.join(used)})", "unk.economy")
            if any((s.get("restrictions") or {}).values()):
                self.rely(None, f"settings.factions.{fac}.restrictions", "unk.restrictions-purchase")
            if {"airSkillMultiplier", "surfaceSkillMultiplier"} & set(s):
                self.rely(None, f"settings.factions.{fac} (skill multipliers)", "unk.ai-skill")
        if pl is None or has_player:
            return
        self.rely(None, "player (no aircraft placed: the player picks one at a spawn)", "unk.player-aircraft-choice")
        side = pl.get("faction")
        for ab in spec.get("airbases", []):
            if isinstance(ab, dict) and ab.get("owner") not in (side, None) and any(
                    ab.get("name") in (e.get("when") or {}).get("captured", []) for e in spec.get("events", []) if isinstance(e, dict) and isinstance((e.get("when") or {}).get("captured"), list)):
                self.rely(None, f"player (spawning at {ab['name']} once it is captured)", "unk.spawn-points")

    def placement_rows(self, objectives):
        """One row per placed unit: final position, grid, ground height, relief, and the distance to the nearest objective that names it."""
        named = {}
        for ob in objectives:
            for u in ob.get("targetUnits", []) + [t.get("TargetUnit") for t in ob.get("targets", [])]:
                named.setdefault(u, []).append(ob["UniqueName"])
        pts = [((wp.get("Position") or {}).get("x", 0.0), (wp.get("Position") or {}).get("z", 0.0), ob["UniqueName"]) for ob in objectives if ob.get("Type") == "ReachWaypoints" for wp in ob.get("waypoints", [])]
        rows = []
        for uid, (x, z) in self.positions.items():
            near = min(((math.hypot(x - px, z - pz), on) for px, pz, on in pts), default=None)
            h = terrain.height_at(self.map, x, z)
            rel = terrain.relief(self.map, x, z, 60.0)
            pid = self.unit_for.get(uid)
            rows.append({"id": uid, "list": self.unit_kind.get(uid), "x": round(x), "z": round(z), "grid": self._grid(x, z), **({"air": self.alt_info[uid]} if uid in self.alt_info else {}),
                         "ground_m": None if h is None else round(h), "relief_m": None if rel is None else round(rel), "objectives": named.get(uid, []),
                         "nearest_point": None if near is None else {"objective": near[1], "distance_m": round(near[0])},
                         **({"plan": pid, "plan_where": self.plan_where(pid, x, z)} if pid else {})})
        return rows

    def plan_where(self, pid, x, z):
        """A plan entry's where in words and, for a relation from an airbase or a placed unit, how far the unit stands from the planned point."""
        w = self.plan.get(pid, {}).get("where")
        text = plan_mod.where_text(w)
        if isinstance(w, dict) and "from" in w:
            try:
                px, pz = self.relative(w)
                text += f"; {math.hypot(x - px, z - pz) / 1000:.1f} km from that point"
            except (ValueError, TypeError, KeyError):
                pass
        return text

    # ---- events ----------------------------------------------------------------------------------------------------------------------------
    def expand(self, ids, where):
        out = []
        for i in ids:
            if i in self.members:
                out += self.members[i]
            elif i in self.unit_kind:
                out.append(i)
            else:
                self.err(where, f"{i!r} is not a unit or group id.{_near(i, list(self.unit_kind) + list(self.members))}", "unknown-id")
        return out

    def pace_events(self):
        """Time every route with pace 'drive': the game sends a vehicle to a waypoint when the objective its label names starts, and one objective
        sends it only to the earliest point it labels (GroundVehicle.Vehicle_OnObjectiveStarted), so each point after the first gets its own hidden
        timer in a chain: '<owner> pace 1' counts the planned time to the first point from the spawn (from the mission start, or after the event
        that spawns the unit), and '<owner> pace k+1', which starts when '<owner> pace k' completes, labels point k and runs for the leg after it.
        A convoy shares one chain, timed by its lead vehicle."""
        if not self.route_paces:
            return
        events = self.spec.setdefault("events", [])
        ev = {e["id"]: e for e in events if isinstance(e, dict) and isinstance(e.get("id"), str)}
        done = set()
        for where, owner, uid, wps, secs in self.route_paces:
            if owner in done or len(wps) < 2:
                continue
            done.add(owner)
            spawners = [e for e in events if isinstance(e, dict) for a in e.get("do") or [] if isinstance(a, dict)
                        and any(n in (owner, uid) for n in (a.get("spawn") if isinstance(a.get("spawn"), list) else [a.get("spawn")]))]
            if len(spawners) > 1:
                self.err(where, f"pace 'drive': {owner} is spawned by more than one event ({', '.join(str(e.get('id')) for e in spawners)}), so the route's clock has no one start", "event-graph")
                continue
            parent = spawners[0]["id"] if spawners and not (spawners[0].get("when") or {}).get("start") else None
            ids = []
            for k in range(len(wps)):
                hid = f"{owner[:44]} pace {k + 1}"
                while hid in ev:
                    hid += "+"
                ids.append(hid)
                last = k == len(wps) - 1
                e = {"id": hid, "when": {"seconds": MAX_EVENT_S if last else max(1, round(secs[k]))}, "do": [], "hidden": True,
                     "note": f"compiler helper: pace 'drive' for {owner}" + ("" if k == 0 else f", sends it on to route point {k + 1}")}
                prev = ids[k - 1] if k else parent
                if prev is not None:
                    e["after"] = prev
                ev[hid] = e
                events.append(e)
            for k in range(1, len(wps)):
                for o_where, o_owner, o_uid, o_wps, _ in self.route_paces:
                    if o_owner == owner:
                        o_wps[k]["objective"] = ids[k]
            self.route_helpers = getattr(self, "route_helpers", set()) | set(ids)

    def route_wait_events(self):
        """Resolve every route point's `after: EVENT`: the vehicle drives on to the point once EVENT completes, as an event's own `after` means. The
        game sends a vehicle on when the objective its waypoint's label names STARTS (fact ai.route-labelled-waypoint), and a timer's objective
        starts at once, so the label names a hidden helper event ('EVENT route wait') that EVENT's completion starts and that never completes in
        play (MAX_EVENT_S), as the played playtest_s2 labels did. A start event is refused: it is Mission Start, which has no completion to wait for."""
        if not self.route_waits:
            return
        events = self.spec.setdefault("events", [])
        ev = {e["id"]: e for e in events if isinstance(e, dict) and isinstance(e.get("id"), str)}
        helpers = {}
        for where, uid, wp, a in self.route_waits:
            if a not in ev:
                self.err(where, f"after={a!r} is not an event id.{_near(a, list(ev))}", "unknown-id")
                continue
            if (ev[a].get("when") or {}).get("start"):
                self.err(where, f"after={a!r} is a start event, which completes as the mission starts: there is nothing to wait for", "event-graph",
                         "leave 'after' out: a first route point is driven to at spawn; or name an event that completes later (a timer)")
                continue
            if a not in helpers:
                hid = f"{a[:48]} route wait"
                while hid in ev:
                    hid += "+"
                helpers[a] = hid
                ev[hid] = {"id": hid, "after": a, "when": {"seconds": MAX_EVENT_S}, "do": [], "hidden": True,
                           "note": f"compiler helper: starts when {a} completes, so vehicles waiting on route points labelled with it drive on"}
                events.append(ev[hid])
            wp["objective"] = helpers[a]
        self.route_helpers = getattr(self, "route_helpers", set()) | set(helpers.values())

    def compile_events(self, m):
        evs = self.spec.get("events", [])
        by = {}
        idx = {}   # event id -> its index in 'events', for the problem paths

        def ep(eid):
            return f"events[{idx[eid]}]" if eid in idx else str(eid)
        for i, e in enumerate(evs):
            w = f"events[{i}]"
            if isinstance(e, dict) and isinstance(e.get("id"), str):
                self.path_ids[w] = e["id"]
                idx.setdefault(e["id"], i)
            if not isinstance(e, dict) or not isinstance(e.get("id"), str):
                self.err(w, "needs an 'id'", "missing-field")
                continue
            if not NAME_RE.match(e["id"]) or e["id"] == "Mission Start" or e["id"] in by:
                why = "is used twice" if e["id"] in by else ("is reserved" if e["id"] == "Mission Start" else "may use only letters, digits, spaces and _ . - (at most 60 characters)")
                self.err(w, f"event id {e['id']!r} {why}", "duplicate-id" if e["id"] in by else "bad-id")
                continue
            for k in e:
                if k not in ("id", "after", "dormant", "hidden", "for", "about", "when", "do", "note"):
                    self.err(w, f"unknown key {k!r} in an event.{_near(k, ['id', 'after', 'dormant', 'hidden', 'for', 'about', 'when', 'do'])}", "unknown-field")
            for flag in ("dormant", "hidden"):
                if flag in e and not isinstance(e[flag], bool):
                    self.err(w, f"{flag} must be a boolean", "wrong-type")
            tk = [k for k in (e.get("when") or {}) if k in TRIGGERS]
            if len(tk) != 1:
                self.err(w, f"'when' needs exactly one trigger of: {', '.join(TRIGGERS)}", "event-trigger")
                continue
            e["_trigger"] = tk[0]
            by[e["id"]] = e
        if self.problems:
            return
        for eid, e in by.items():
            a = e.get("after")
            if a is not None and a not in by:
                self.err(ep(eid), f"after={a!r} is not an event id.{_near(a, list(by))}", "unknown-id", id=eid)
            if a is not None and e["_trigger"] == "start":
                self.err(ep(eid), "a 'start' event cannot have 'after'", "event-graph", id=eid)
            if e.get("dormant") and (a is not None or e["_trigger"] == "start"):
                self.err(ep(eid), "dormant cannot be combined with after or a start trigger", "event-graph", id=eid)
        if self.problems:
            return

        started_by = {}
        for eid, e in by.items():
            if e.get("after") is not None and by[e["after"]]["_trigger"] != "start":
                started_by.setdefault(eid, []).append(e["after"])
            elif e["_trigger"] != "start" and not e.get("dormant"):
                started_by.setdefault(eid, []).append("Mission Start")
            for a in e.get("do", []):
                for t in (a.get("start") or []) if isinstance(a.get("start"), list) else []:
                    started_by.setdefault(t, []).append(eid)
                if "complete" in a and eid in (a["complete"] if isinstance(a["complete"], list) else []):
                    self.err(ep(eid), "an event cannot 'complete' itself", "event-graph", id=eid)
        for eid, srcs in started_by.items():
            if len(srcs) > 1:
                self.notes.append(f"event {eid} is started more than once ({', '.join(srcs)}); starting an objective that is already active does nothing (fact obj.double-start), so only the first start counts")
        for eid, e in by.items():
            if e["_trigger"] == "events_done" and eid in (e["when"].get("events_done") or []):
                self.err(ep(eid), "events_done lists the event itself", "event-graph", id=eid)

        def ancestors(eid):
            seen, cur = [], by[eid].get("after")
            while cur is not None:
                if cur in seen or cur == eid:
                    self.err(ep(eid), f"'after' forms a cycle through {cur!r}", "event-graph", id=eid)
                    return seen
                seen.append(cur)
                cur = by[cur].get("after")
            return seen
        for eid in by:
            ancestors(eid)  # reports any cycle in the after chains
        if self.problems:
            return
        pf = self.player_faction
        mission_start = m["objectives"][0]
        spawners = {}
        for eid, e in by.items():
            for a in e.get("do", []):
                if "spawn" in a:
                    for u in self.expand(a["spawn"], eid):
                        spawners.setdefault(u, set()).add(eid)
        for u, evs in sorted(spawners.items()):
            if len(evs) > 1:
                self.warnings.append(f"unit {u} is spawned by more than one event ({', '.join(sorted(evs))}); a second SpawnUnit for a unit that is already present was not tested")
        has_player_aircraft = any(a.get("playerControlled") for a in m["aircraft"])
        owners = {a.get("owner") for a in self.spec.get("airbases", []) if isinstance(a, dict)} | {
            s.get("faction") for s in m["ships"] if s.get("type") in ("AssaultCarrier1", "Destroyer1", "FleetCarrier1", "Frigate1", "SmallCarrier1")}
        oc = {}      # event id -> list of outcome names
        outcomes = []
        objectives = []
        objname = {eid: ("Mission Start" if e["_trigger"] == "start" else eid) for eid, e in by.items()}
        children = {None: []}
        for eid, e in by.items():
            if e["_trigger"] == "start":
                continue
            parent = e.get("after")
            if parent is not None and by[parent]["_trigger"] == "start":
                parent = None
            if not e.get("dormant"):
                children.setdefault(parent, []).append(eid)
        for eid, e in by.items():
            w = ep(eid)
            if e.get("for", pf) not in ("Boscali", "Primeva"):
                self.err(w, f"for={e.get('for')!r} must be Boscali or Primeva (the faction the objective is for)", "bad-value")
                continue
            fac = e.get("for", pf)
            trig, wh = e["_trigger"], e["when"]
            if not self.check(wh, f"trigger.{trig}", w):
                continue
            self.rely(f"trigger.{trig}", w)
            outs = []
            n = 0
            ew = w
            for j, a in enumerate(e.get("do", [])):
                w = f"{ew}.do[{j}]"
                ak = [k for k in a if k in ACTIONS]
                if len(ak) != 1:
                    self.err(w, f"each action needs exactly one of: {', '.join(ACTIONS)}", "event-action")
                    continue
                k = ak[0]
                if not self.check(a, f"action.{k}", w):
                    continue
                self.rely(f"action.{k}", ew)
                n += 1
                oname = f"{eid}.{n}"
                v = a[k]
                if k == "spawn":
                    spawned = self.expand(v, w)
                    for cu in (u for u in spawned if self.unit_kind.get(u) == "containers"):   # the unknown is about containers only (a ship was seen spawning)
                        self.rely(None, f"{ew} ({cu})", "unk.spawn-ships")
                    outcomes.append(mb.spawn_unit(oname, spawned))
                elif k == "remove":
                    outcomes.append(mb.remove_unit(oname, self.expand(v, w)))
                elif k == "message":
                    outcomes.append(mb.show_message(oname, v))
                elif k == "score":
                    outcomes.append(mb.give_score(oname, v.get("faction_score", 0.0), v.get("player_score", 0.0), v.get("faction_funds", 0.0), v.get("player_funds", 0.0), v.get("rank", 0), v.get("both_factions", False)))
                elif k == "airbase":
                    if v.get("name") not in self._registry("airbase") and v.get("name") not in self.custom_airbases:
                        self.err(w, f"airbase {v.get('name')!r} is not a native airbase or a custom one.{_near(v.get('name'), self._registry('airbase') + sorted(self.custom_airbases))}", "unknown-airbase")
                        continue
                    outcomes.append(mb.modify_airbase(oname, v["name"], faction=(None if "owner" not in v else FACTIONS.get(v["owner"], v["owner"]) or "Neutral"), disabled=v.get("disabled"), capturable=v.get("capturable"), capture_defense=v.get("capture_defense")))
                elif k == "environment":
                    outcomes.append(mb.modify_environment(oname, v.get("weather"), v.get("time_of_day"), v.get("cloud_altitude"), v.get("wind_speed"), v.get("wind_turbulence"), v.get("wind_heading")))
                elif k == "faction":
                    try:
                        fields = {kk: vv for kk, vv in v.items() if kk != "both_factions"}
                        outcomes.append(mb.modify_faction(oname, v.get("both_factions", False), **fields))
                    except ValueError as ex:
                        self.err(w, str(ex), "unknown-field")
                        continue
                elif k == "reveal":
                    outcomes.append(mb.reveal_unit(oname, self.expand(v, w)))
                elif k in ("stop", "complete"):
                    bad = [x for x in v if x not in by or by[x]["_trigger"] == "start"]
                    if bad:
                        self.err(w, f"{k}: {bad} are not events with an objective", "unknown-id")
                        continue
                    outcomes.append(mb.stop_or_complete(oname, [objname[x] for x in v], complete=(k == "complete")))
                elif k == "start":
                    bad = [x for x in v if x not in by or by[x]["_trigger"] == "start"]
                    if bad:
                        self.err(w, f"start: {bad} are not events with an objective", "unknown-id")
                        continue
                    outcomes.append(mb.start_objective(oname, [objname[x] for x in v]))
                elif k == "end":
                    delay = v.get("delay", 0)
                    if v.get("result", "Victory") not in ("Victory", "Defeat") or not isinstance(delay, (int, float)) or isinstance(delay, bool) or not 0 <= delay <= MAX_EVENT_S:
                        self.err(w, f"end: result must be Victory or Defeat and delay 0 to {MAX_EVENT_S:.0f} s (12 hours)", "bad-value")
                        continue
                    result = v.get("result", "Victory")
                    if fac != pf:
                        # observed both ways: Defeat in a Primeva objective gave the Boscali player a Victory, Victory in one a Defeat
                        self.warnings.append(f"{w}: the event is for {fac}, so the game reads the end from {fac}'s side; the compiler writes {'Defeat' if result == 'Victory' else 'Victory'} so that the player sees {result}")
                        result = "Defeat" if result == "Victory" else "Victory"
                    outcomes.append(mb.end_game(oname, result == "Victory", v.get("delay", 0.0)))
                outs.append(oname)
            w = ew
            oc[eid] = outs
            # the objective that implements the trigger
            if trig == "start":
                continue
            order = ORDER[wh.get("order", "in_order" if trig == "reached" else "all")]
            if trig == "seconds":
                if not 0 <= wh["seconds"] <= MAX_EVENT_S:
                    self.err(w, f"seconds is {wh['seconds']}: it must be 0 to {MAX_EVENT_S:.0f} (12 hours; the value is in seconds)", "bad-value")
                    continue
            if trig == "seconds":
                ob = mb.wait_seconds(eid, fac, wh["seconds"], outs)
            elif trig == "destroyed":
                tg = self.expand(wh["destroyed"], w)
                ob = mb.destroy_units(eid, fac, tg, outs, order)
            elif trig == "captured":
                ob = mb.capture_airbase(eid, fac, wh["captured"], outs, order)
                for ab in wh["captured"]:
                    if ab not in self._registry("airbase") and ab not in self.custom_airbases:
                        self.err(w, f"captured: {ab!r} is not a native airbase of {self.map} or a custom one", "unknown-airbase")
            elif trig == "reached":
                pts = []
                for j, p in enumerate(wh["reached"]):
                    if not isinstance(p, dict) or ("alt" not in p and "agl" not in p) or "x" not in p or "z" not in p:
                        self.err(w, f"reached[{j}] needs x, z, alt (metres above sea level) or agl (metres above the ground there), and optionally range", "missing-field")
                        break
                    try:
                        self.check_xz((float(p["x"]), float(p["z"])))
                        pts.append((p["x"], self.air_alt(p, p["x"], p["z"], w)[0], p["z"], p.get("range", 1000.0)))
                    except ValueError as e:
                        self.err(w, f"reached[{j}]: {e}", getattr(e, "rule", None) or ("off-map" if "terrain data" in str(e) else "bad-value"))
                        break
                if len(pts) != len(wh["reached"]):
                    continue
                ob = mb.reach_waypoints(eid, fac, [(x, y, z) for x, y, z, _ in pts], range_m=pts[0][3], outcomes=outs, order=order)
                for wp_, (_, _, _, r) in zip(ob["waypoints"], pts):
                    wp_["Range"] = float(r)
            elif trig == "events_done":
                bad = [x for x in wh["events_done"] if x not in by or by[x]["_trigger"] == "start"]
                if bad:
                    self.err(w, f"events_done: {bad} are not events with an objective", "unknown-id")
                    continue
                ob = mb.complete_other(eid, fac, [objname[x] for x in wh["events_done"]], outs, order)
            elif trig == "dialogue":
                dd = wh["dialogue"]
                ob = mb.dialogue_box(eid, fac, dd.get("title", ""), dd.get("body", ""), dd.get("button", "OK"), outs)
            elif trig == "near_units":
                nu = wh["near_units"]
                ob = mb.reach_units(eid, fac, self.expand(nu.get("units", []), w), nu.get("range", 4000.0), outs)
                self.arrival_check(e, nu, w)
            elif trig == "crash":
                ob = mb.crash_aircraft(eid, fac, outs)
            elif trig == "spot":
                ob = mb.spot_unit(eid, fac, self.expand(wh["spot"], w), outs)
            elif trig == "sortie":
                so = wh["sortie"]
                ob = mb.successful_sortie(eid, fac, outs, so.get("minimum_score", 0.0), so.get("additive", False))
            if trig in PLAYER_TRIGGERS:
                if isinstance(self.spec.get("player"), dict) and fac != pf:
                    self.warnings.append(f"{w}: '{trig}' is for {fac} but the player flies for {pf}; ReachWaypoints is completed only by a player of the objective's faction (fact obj.reachwaypoints), "
                                         f"and for the other player triggers a player of the other faction was not tested")
                if not has_player_aircraft and fac not in owners:
                    self.warnings.append(f"{w}: '{trig}' needs a player aircraft of {fac} to complete it; the spec places no player aircraft and {fac} owns no airbase to spawn at")
            if trig == "sortie" and not wh["sortie"].get("minimum_score", 0.0) > 0:
                self.warnings.append(f"{w}: a sortie with minimum_score 0 (the default) completes at the start of the mission (fact obj.sortie-default); set minimum_score above 0")
            # bookkeeping (a timer or an events_done that shows no message) is hidden unless the event says otherwise; hidden objectives still run (fact obj.hidden-started)
            bookkeeping = trig in ("seconds", "events_done") and not any("message" in act for act in e.get("do", []))
            if e.get("hidden", bookkeeping):
                ob["Hidden"] = True
            objectives.append(ob)
        if self.problems:
            return
        # activation: Mission Start (and start events) start the root events; every parent starts its children
        def start_outcome(parent):
            kids = [objname[c] for c in children.get(parent, [])]
            if not kids:
                return None
            nm = ("Mission Start" if parent is None else parent) + ".activate"
            return mb.start_objective(nm, kids)
        ms_outs = []
        for eid, e in by.items():
            if e["_trigger"] == "start":
                ms_outs += oc[eid]
        so = start_outcome(None)
        if so:
            outcomes.append(so)
            ms_outs.append(so["UniqueName"])
        mission_start["Outcomes"] = ms_outs
        for ob in objectives:
            so = start_outcome(ob["UniqueName"])
            if so:
                outcomes.append(so)
                ob["Outcomes"].append(so["UniqueName"])
        m["objectives"] += objectives
        m["outcomes"] += outcomes
        # units that an event spawns but that nothing activates
        self.placement = self.placement_rows(objectives)
        self.report_events = {eid: {"objective": objname[eid], "outcomes": oc.get(eid, []), "after": by[eid].get("after"), "trigger": by[eid]["_trigger"]} for eid in by}
        unreachable = [eid for eid in by if eid not in oc]
        if unreachable:
            self.err("events", f"not compiled: {unreachable}", "event-graph")
        self.stale_checks(by, started_by, ep)

    def arrival_check(self, e, nu, w):
        """A win on near_units of moving vehicles: it completes when the player is near them wherever they are, so it cannot stand for "the convoy arrives"."""
        moving = [u for u in self.expand(nu.get("units", []), w) if self.routes.get(u) and self.unit_kind.get(u) == "vehicles"]
        if not moving or not any(isinstance(a, dict) and isinstance(a.get("end"), dict) and a["end"].get("result") == "Victory" for a in e.get("do") or []):
            return
        due = self.routes[moving[0]][-1]["arrives_s"]
        self.warnings.append(Problem(w, f"{e['id']} ends the mission in Victory when the player is within {nu.get('range', 4000.0):g} m of {moving[0]}, wherever it is on its route, not when it arrives: "
                                        f"no trigger fires on an AI vehicle's arrival", "near-units-arrival",
                                     "for an arrival use a timer: {\"seconds\": N}" + (f", N about {due} (the planned arrival, counted from its spawn) plus a margin" if due else " past its planned arrival")
                                     + "; its loss ends in Defeat and stops the timer"))

    def stale_checks(self, by, started_by, ep):
        """`about: ID` on an event names the unit, group or event its message refers to. Warn when the message can fire after that unit is destroyed
        or removed, or after that event has completed, and when a reached or near_units zone lies beyond the unit's sight and weapon reach (catalog)."""
        def stops(k, eid):   # event k's actions stop or complete eid
            return any(eid in (a.get(s) or []) for a in by[k].get("do", []) for s in ("stop", "complete") if isinstance(a.get(s), list))
        memo = {}

        def required(eid, seen=()):   # events that must have completed before eid can start
            if eid in memo:
                return memo[eid]
            if eid in seen:
                return set()
            sets = [({s} | required(s, seen + (eid,))) if s in by else set() for s in started_by.get(eid, ["Mission Start"])]
            memo[eid] = set.intersection(*sets) if sets else set()
            return memo[eid]
        types = {u["UniqueName"]: (lst, u["type"]) for lst, us in self.lists.items() for u in us}
        for eid, e in by.items():
            if "about" not in e:
                continue
            ab, w = e["about"], ep(eid)
            if not isinstance(ab, str) or (ab not in by and ab not in self.unit_kind and ab not in self.members):
                self.err(w, f"about={ab!r} is not a unit, group or event id.{_near(ab, list(self.unit_kind) + list(self.members) + list(by))}", "unknown-id", id=eid)
                continue
            msg = any("message" in a for a in e.get("do", []))
            req = required(eid)
            if ab in by:
                if msg and ab != eid and e["_trigger"] != "start":
                    if ab in req:
                        self.warnings.append(Problem(w, f"{eid} is about {ab} but can start only after {ab} has completed, so its message is stale when it shows", "stale-event",
                                                     f"start {eid} earlier, or reword it for after {ab}"))
                    elif eid not in required(ab) and not stops(ab, eid) and by[ab]["_trigger"] != "start":
                        self.warnings.append(Problem(w, f"{eid} is about {ab} but can still fire after {ab} has completed: {ab} does not stop it", "stale-event",
                                                     f"add {{\"stop\": [\"{eid}\"]}} to {ab}'s do"))
                continue
            members = set(self.members.get(ab, [ab]))
            killers = [k for k, ke in by.items() if (ke["_trigger"] == "destroyed" and members & set(self.expand(ke["when"]["destroyed"], ep(k))))
                       or any(isinstance(a.get("remove"), list) and members & set(self.expand(a["remove"], ep(k))) for a in ke.get("do", []))]
            if msg and e["_trigger"] != "start":
                for k in killers:
                    if k == eid:
                        continue
                    if k in req:
                        self.warnings.append(Problem(w, f"{eid} is about {ab} but can start only after {k}, which needs {ab} destroyed or removed: its message is stale", "stale-event",
                                                     f"start {eid} before {k}, or reword it"))
                    elif eid not in required(k) and not stops(k, eid):
                        self.warnings.append(Problem(w, f"{eid} is about {ab} but can still fire after {ab} is destroyed or removed ({k} does not stop it)", "stale-event",
                                                     f"add {{\"stop\": [\"{eid}\"]}} to {k}'s do"))
            if e["_trigger"] in ("reached", "near_units"):
                wh = e["when"][e["_trigger"]]
                zone = ([(float(p["x"]), float(p["z"]), float(p.get("range", 1000.0))) for p in wh if isinstance(p, dict) and "x" in p and "z" in p] if e["_trigger"] == "reached"
                        else [(*self.positions[u], float(wh.get("range", 4000.0))) for u in self.expand(wh.get("units", []), w) if u in self.positions])
                for m_ in sorted(members):
                    if m_ not in self.positions or m_ not in types or not zone:
                        continue
                    info = analysis.unit_info(*types[m_])
                    reach = max([info["sight_m"]] + [wp["range_m"] for wp in info["weapons"]])
                    x, z = self.positions[m_]
                    gap = min(math.hypot(x - zx, z - zz) - r for zx, zz, r in zone)
                    if reach > 0 and gap > reach:
                        self.warnings.append(Problem(w, f"{eid} is about {ab}, but its zone is {gap / 1000:.1f} km beyond {m_}'s reach ({reach / 1000:.1f} km: its sight and weapon range in the catalog)",
                                                     "stale-event", f"move the zone toward {ab}, or name the unit it warns about"))
                        break


def _position_problems(c, at, where):
    """Problems with a position's own form (its field names), without resolving it against the rest of the spec."""
    if isinstance(at, str):
        try:
            grid.decode(at, c.map)
        except (ValueError, KeyError) as e:
            c.err(where, str(e), "position-form")
        return
    if not isinstance(at, dict):
        c.err(where, "position must be {x, z}, a grid reference, or a reference form", "position-form")
        return
    if "auto" in at:
        allowed = Compiler.AUTO_KEYS
    elif "from" in at:
        allowed = Compiler.REL_KEYS
    elif "unit" in at or "airbase" in at:
        allowed = ("unit", "airbase", "range", "bearing")
    elif "x" in at and "z" in at:
        allowed = ("x", "z")
    elif "place" in at:
        allowed = ("place",)
    else:
        c.err(where, "unknown position form; use x/z, a grid reference, unit, airbase, place, from or auto", "position-form")
        return
    if "agl" in at or "alt" in at:
        c.err(where, AGL_IN_AT, "agl-in-at")
        allowed = tuple(allowed) + ("agl", "alt")
    for k in sorted(set(at) - set(allowed)):
        c.err(where, f"unknown field {k!r} in this position.{_near(k, allowed)} Fields: {', '.join(allowed)}", "unknown-field")
    if "auto" in at and isinstance(at.get("near"), (dict, str)):
        _position_problems(c, at["near"], where + ".near")
    if "auto" in at and at["auto"] not in Compiler.AUTO_SITES:
        c.err(where, f"auto must be one of {', '.join(Compiler.AUTO_SITES)}", "bad-value")
    if "place" in at:
        try:
            places.find(c.map, at["place"])
        except places.PlaceNotFound as e:
            c.err(where, str(e), "unknown-place")


def check_entry(section, entry, map_name="Terrain1", where=None):
    """Problems local to one entry of a spec (missionEngine.py add and set refuse an entry that has any): unknown fields, wrong types, unknown unit, weapon,
    preset or catalog keys, a position's own form. Nothing that depends on the rest of the spec (ids it names, places relative to other units) is checked:
    build does that. Returns a list of Problem."""
    c = Compiler({"map": map_name})
    w = where or section
    if section in ("units", "events", "airbases") and not isinstance(entry, dict):
        c.err(w, f"must be an object, not {type(entry).__name__}", "wrong-type")
        return c.problems
    if section == "units":
        k = entry.get("kind")
        if k in UNIT_KINDS:
            if c.check(entry, f"unit.{k}", w) and k == "aircraft" and "loadout" in entry:
                c.loadout(entry["type"], entry["loadout"], w, entry.get("id"))
            if "at" in entry:
                _position_problems(c, entry["at"], w + ".at")
        elif k in GROUP_KINDS:
            if c.check(entry, f"group.{k}", w):
                if k == "formation" and "loadout" in entry:
                    c.loadout(entry["type"], entry["loadout"], w, entry.get("id"))
                if k == "cluster":
                    c.known_types(entry["types"], c.cluster_kind(entry), w)
                if k == "convoy":
                    c.convoy_types(entry, w)
            if "at" in entry:
                _position_problems(c, entry["at"], w + ".at")
        else:
            c.err(w, f"needs a 'kind' of: {', '.join(UNIT_KINDS + GROUP_KINDS)}" if k is None else f"unknown kind {k!r}.{_near(k, UNIT_KINDS + GROUP_KINDS)}", "missing-field" if k is None else "bad-value")
        if "id" in entry and isinstance(entry["id"], str):
            c.name_ok(entry["id"], w)
    elif section == "events":
        for k in entry:
            if k not in ("id", "after", "dormant", "hidden", "for", "about", "when", "do", "note"):
                c.err(w, f"unknown key {k!r} in an event.{_near(k, ['id', 'after', 'dormant', 'hidden', 'for', 'about', 'when', 'do'])}", "unknown-field")
        if not isinstance(entry.get("id"), str) or not NAME_RE.match(entry["id"]) or entry["id"] == "Mission Start":
            c.err(w, "needs an 'id': a short player-facing title (letters, digits, space, _ . -), not 'Mission Start'", "bad-id")
        when = entry.get("when")
        tk = [k for k in (when or {}) if k in TRIGGERS] if isinstance(when, dict) else []
        if len(tk) != 1:
            c.err(w, f"'when' needs exactly one trigger of: {', '.join(TRIGGERS)}", "event-trigger")
        else:
            c.check(when, f"trigger.{tk[0]}", w + ".when")
        do = entry.get("do", [])
        if not isinstance(do, list):
            c.err(w, "'do' must be a list of action objects", "event-action")
        else:
            for j, a in enumerate(do):
                ak = [k for k in a if k in ACTIONS] if isinstance(a, dict) else []
                if len(ak) != 1:
                    c.err(f"{w}.do[{j}]", f"each action needs exactly one of: {', '.join(ACTIONS)}", "event-action")
                else:
                    c.check(a, f"action.{ak[0]}", f"{w}.do[{j}]")
        for flag in ("dormant", "hidden"):
            if flag in entry and not isinstance(entry[flag], bool):
                c.err(w, f"{flag} must be a boolean", "wrong-type")
    elif section == "airbases":
        c.check(entry, "airbase.custom" if "start" in entry else "airbase.native", w)
    elif section == "player":
        if not isinstance(entry, dict):
            c.err(w, "must be an object", "wrong-type")
        elif c.check(entry, "player", w) and isinstance(entry.get("aircraft"), dict):
            d = dict(entry["aircraft"], id="Player", kind="aircraft", faction=entry.get("faction", "Boscali"), player=True)
            if c.check(d, "unit.aircraft", w + ".aircraft") and "loadout" in d:
                c.loadout(d["type"], d["loadout"], w + ".aircraft", "Player")
            if "at" in d:
                _position_problems(c, d["at"], w + ".aircraft.at")
    elif section == "settings":
        if c.check(entry, "settings", w) and "environment" in entry:
            c.environment(entry["environment"], w + ".environment")
    elif section == "intent":
        for p in intent.check_shape(entry):
            c.err(w, p, "intent-shape")
    elif section == "map":
        key = maps.canonical(entry)
        if key is None:
            c.err(w, "must be " + " or ".join(f"{k} ({maps.display_name(k)})" for k in maps.keys()), "bad-value")
        elif entry != key:
            c.err(w, map_form_message(entry, key), "name-form", f"write \"map\": \"{key}\"")
    return c.problems


def map_form_message(given, key):
    """The message for a map named in a spec by anything but its key."""
    return f"{given!r} names {maps.display_name(key)}; a spec names a map by its key, {key!r}"


def airbase_form_problems(spec, map_key):
    """[(path, name given, name the game shows)] for every native airbase a spec names by anything but the name the game shows: its key
    (Airport3) or another case. Places airbases are named in: airbases[].name, at/near {airbase}, from, the airbase action's name, captured lists.
    A custom airbase (one with a start) and a ship's airbase keep their own names."""
    out = []

    def check(where, n):
        if not isinstance(n, str):
            return
        key = vm.airbase_key(map_key, n)
        if key == n and not vm.known_airbase(map_key, n):
            return   # not a native airbase name: a custom airbase, a place, a unit, or a typo the other checks report
        shown = vm.airbase_display_name(map_key, key)
        if vm.known_airbase(map_key, key) and n != shown and not n.startswith("<UNIT_AIRBASE>++"):
            out.append((where, n, shown))

    def walk(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("airbase", "from") and isinstance(v, str):
                    check(f"{where}.{k}", v)
                elif k == "airbase" and isinstance(v, dict):
                    check(f"{where}.{k}.name", v.get("name"))
                    walk(v, f"{where}.{k}")
                elif k == "captured" and isinstance(v, list):
                    for i, n in enumerate(v):
                        check(f"{where}.{k}[{i}]", n)
                else:
                    walk(v, f"{where}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{where}[{i}]")
    custom = set()
    for i, a in enumerate(spec.get("airbases") or []):
        if isinstance(a, dict) and isinstance(a.get("name"), str):
            if "start" in a:
                custom.add(a["name"])
            else:
                check(f"airbases[{i}].name", a["name"])
    for sect in ("player", "units", "events"):
        walk(spec.get(sect), sect)
    return [p for p in out if p[1] not in custom]


def _airbase_names(spec):
    """Every airbase name a spec uses: airbases[].name, at/near {airbase}, from, the airbase action's name and captured lists."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("airbase", "from") and isinstance(v, str):
                    out.append(v)
                elif k == "airbase" and isinstance(v, dict) and isinstance(v.get("name"), str):
                    out.append(v["name"])
                elif k == "captured" and isinstance(v, list):
                    out.extend(n for n in v if isinstance(n, str))
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    out += [a["name"] for a in spec.get("airbases") or [] if isinstance(a, dict) and isinstance(a.get("name"), str)]
    for sect in ("player", "units", "events"):
        walk(spec.get(sect))
    return out


def _editor_ranges():
    import json
    import os
    import paths
    with open(os.path.join(paths.REPO, "schema", "editor-ranges.json"), encoding="utf-8") as f:
        return json.load(f)


def _canon_airbases(spec, map_key):
    """A copy of the spec with every native airbase name (airbases[].name, at/near "airbase", the airbase action's name, captured lists)
    turned into the key the mission file uses; vm.airbase_key leaves other names (custom airbases, typos) unchanged for the checks to report."""
    import copy
    spec = copy.deepcopy(spec)

    def key(n):
        return vm.airbase_key(map_key, n)

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "airbase" and isinstance(v, str):
                    o[k] = key(v)
                elif k == "airbase" and isinstance(v, dict) and isinstance(v.get("name"), str):
                    v["name"] = key(v["name"])
                    walk(v)
                elif k == "captured" and isinstance(v, list):
                    o[k] = [key(n) for n in v]
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for a in spec.get("airbases") or []:
        if isinstance(a, dict) and isinstance(a.get("name"), str) and "start" not in a:
            a["name"] = key(a["name"])
    for sect in ("player", "units", "events"):
        walk(spec.get(sect))
    return spec


def non_finite(obj, path="spec"):
    """[(path, value)] of every infinite or NaN number in a parsed JSON value."""
    if isinstance(obj, float):
        return [] if math.isfinite(obj) else [(path, obj)]
    if isinstance(obj, dict):
        return [x for k, v in obj.items() for x in non_finite(v, k if path == "spec" else f"{path}.{k}")]
    if isinstance(obj, list):
        return [x for i, v in enumerate(obj) for x in non_finite(v, f"{path}[{i}]")]
    return []


def compile_spec(spec):
    """Compile a spec. Returns {"mission", "report"}; raises SpecError listing every problem found (spec problems, a failed validation, or graph problems:
    something that can never start or complete). Each problem is a nomlib.problems.Problem: a str with a path, a rule id and a one-line fix."""
    if not isinstance(spec, dict):
        raise SpecError([Problem("spec", f"the spec must be an object (a JSON object with name, map, player, units, events), not {type(spec).__name__}", "wrong-type")])
    bad = non_finite(spec)
    if bad:   # 1e999 reads as infinity: refuse it here, by path, before any arithmetic trips on it
        raise SpecError([Problem(path, f"{v} is not a finite number (a typo such as 1e999?)", "bad-value", "give an ordinary number") for path, v in bad])
    c = Compiler(copy.deepcopy(spec))
    try:
        m = c.build()
    except SpecError:
        raise
    except (AttributeError, TypeError, KeyError, IndexError, ValueError) as ex:  # a shape the explicit checks did not foresee: a message, not a traceback
        raise SpecError(c.problems + [Problem("spec", f"the spec has a shape the compiler did not expect ({type(ex).__name__}: {ex}); check each section against library/components/", "compiler")])
    res = vm.validate(m)
    g = graph.analyze(m)
    air = {uid: a for uid, a in c.alt_info.items() if str(a.get("source", "")).startswith("default")}
    report = {"warnings": c.warnings, "notes": c.notes + ([c.player_carries] if getattr(c, "player_carries", None) else []) + [f"{uid} has no loadout: given {how}; declare one (in the unit or its plan entry) if that is not the role you want"
                                                           for uid, how in c.loadout_note.items() if uid == "Player" or not re.search(r"_\d+$", uid) or uid.endswith("_1")],
              "relies_on": [{"id": k, **v} for k, v in c.relies.items()],
              "auto_moves": c.auto_moves, "routes": c.routes, "placement": getattr(c, "placement", []), "graph_notes": g["notes"], "events": getattr(c, "report_events", {}),
              "plan_links": {pid: c.links.get(pid, []) for pid in c.plan} if c.plan else None, "default_air_starts": air,
              "validator": {"ok": res["ok"], "schema_errors": res["schema_errors"],
              "errors": [{"id": f["id"], "offenders": f["offenders"]} for f in res["rule_failures"]], "warnings": [{"id": w["id"], "offenders": w["offenders"]} for w in res["rule_warnings"]],
              "unverified": res["unverified"]}}
    if not res["ok"]:
        raise SpecError([Problem("mission", "the compiled mission failed validation (schema): " + e, "schema") for e in res["schema_errors"][:3]]
                        + [Problem(", ".join(map(str, (f["offenders"] or [])[:6])) or "mission", f"the compiled mission failed rule {f['id']}: {f['description']}"
                                   + (f" Offenders: {', '.join(map(str, f['offenders'][:6]))}." if f["offenders"] else ""), f["id"], f.get("fix") or None) for f in res["rule_failures"]]
                        + [Problem("mission", f"the validator could not run rule {e['id']}: {e['error']}", e["id"]) for e in res["rule_errors"]])
    if g["problems"]:
        raise SpecError([Problem("events", "graph: " + p, "event-graph") for p in g["problems"]])
    return {"mission": m, "report": report}
