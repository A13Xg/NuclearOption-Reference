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

import grid
import maps
import terrain
import validate_mission as vm
from nomlib import analysis, factions, graph, intent, library, ops
from nomlib import builder as mb
from nomlib.defaults import AIR_START_AGL_M

NAME_RE = ops.NAME_RE
FACTIONS = {"Boscali": "Boscali", "Primeva": "Primeva", "Neutral": ""}
TRIGGERS = ("start", "seconds", "destroyed", "captured", "reached", "events_done", "dialogue", "near_units", "crash", "spot", "sortie")
ACTIONS = ("spawn", "remove", "message", "score", "airbase", "environment", "faction", "reveal", "stop", "complete", "start", "end")
ORDER = {"all": "CompleteAll", "any": "CompleteAny", "some": "CompleteSome", "in_order": "InOrder"}
UNIT_KINDS = ("aircraft", "vehicle", "ship", "building", "scenery", "container")
GROUP_KINDS = ("formation", "convoy", "fleet", "cluster")
LIST_OF = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "building": "buildings", "scenery": "scenery", "container": "containers"}
POSITION_TRIGGERS = ("destroyed", "captured", "reached", "near_units")
PLAYER_TRIGGERS = ("reached", "near_units", "dialogue", "crash", "spot", "sortie")   # objectives only a player's aircraft can complete (graph.PLAYER_TYPES)


SECTION_OF = {"aircraft": "aircraft", "vehicle": "groundVehicles"}  # catalog.json section of a registry kind, where it is not the kind + "s"


class SpecError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems[:8]) + (f" (+{len(self.problems) - 8} more)" if len(self.problems) > 8 else ""))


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
        self.routes = {}         # unit id -> [{to, length_m, max_grade, arrives_s}]
        self.auto_moves = []     # {"where", "want", "near": (x, z), "site": (x, z), "moved_m"} per auto site
        self.relies = {}         # untested mechanic or unknown id -> one line (shown once per build)
        self.player_faction = "Boscali"
        self.lists = {k: [] for k in ("aircraft", "vehicles", "ships", "containers", "buildings", "scenery")}
        self.misfits = {}        # (type, faction) -> [unit ids] the game's own missions never give that side (registries/faction-use.json)

    # ---- parameter checking against library/components ----------------------------------------------------------------------------
    def err(self, where, msg):
        self.problems.append(f"{where}: {msg}")

    def check(self, obj, comp_id, where, allow=()):
        comp = self.comps[comp_id]
        names = {p["name"] for p in comp["params"]} | set(allow)
        if not isinstance(obj, dict):
            self.err(where, f"expected an object for {comp_id}")
            return False
        ok = True
        for k in obj:
            if k not in names:
                self.err(where, f"unknown parameter {k!r} for {comp_id}.{_near(k, sorted(names))} Parameters: {', '.join(sorted(names))}")
                ok = False
        for p in comp["params"]:
            n = p["name"]
            if n not in obj:
                if p.get("required"):
                    self.err(where, f"missing required parameter {n!r} ({p['doc']})")
                    ok = False
                continue
            if not self._type_ok(obj[n], p, where):
                ok = False
            elif p.get("keys") and isinstance(obj[n], dict):   # the object's documented fields: a misspelt one would be ignored silently
                for bad in sorted(set(obj[n]) - set(p["keys"])):
                    self.err(where, f"{n}: unknown field {bad!r}.{_near(bad, p['keys'])} Fields: {', '.join(p['keys'])}")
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
                self.err(where, f"{n}={v!r} is not a {reg} key.{_near(v, keys)} See catalog/catalog.json ({SECTION_OF.get(reg, reg + 's')} section)" if reg != "scenery" else f"{n}={v!r} is not a scenery key.{_near(v, keys)}")
                return False
            return True
        if t in ("enum", "const") and v not in p.get("enum", []):
            self.err(where, f"{n}={v!r} must be one of {p.get('enum')}")
            return False
        if t in good and not good[t](v):
            self.err(where, f"{n}={v!r} must be a {t}")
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
        """(x, z) for an `at` value, or None after recording a problem."""
        try:
            if isinstance(at, str):
                return grid.decode(at, self.map)
            if not isinstance(at, dict):
                raise ValueError("position must be {x, z}, a grid reference, or a reference form")
            if "x" in at and "z" in at:
                return float(at["x"]), float(at["z"])
            polar = lambda base: (base[0] + at.get("range", 0.0) * math.sin(math.radians(at.get("bearing", 0.0))), base[1] + at.get("range", 0.0) * math.cos(math.radians(at.get("bearing", 0.0))))
            if "unit" in at:
                if at["unit"] not in self.positions:
                    raise ValueError(f"unit {at['unit']!r} is not defined before this entry (define it earlier in 'units')")
                return polar(self.positions[at["unit"]])
            if "airbase" in at:
                c = self.center_of_airbase(at["airbase"])
                if c is None:
                    raise ValueError(f"airbase {at['airbase']!r} is not a native airbase of {self.map} nor a custom one defined earlier")
                return polar(c)
            if "auto" in at:
                return self.auto_site(at, where)
            raise ValueError("unknown position form; use x/z, a grid reference, unit, airbase or auto")
        except ValueError as e:
            self.err(where, str(e))
            return None

    AUTO_KEYS = ("auto", "near", "radius", "clear", "index", "spacing", "max_move", "airbase_clear", "prefer", "relief")

    def auto_site(self, at, where="auto", fits=None):
        """The nearest free flat-land or open-water site to `near`. `fits(x, z)` is an extra test (a group's footprint).
        Every site is recorded in self.auto_moves; a move over 1 km is a warning, one over `max_move` an error."""
        want = at["auto"]
        if want not in ("land", "water"):
            raise ValueError("auto must be 'land' or 'water'")
        bad = sorted(set(at) - set(self.AUTO_KEYS))
        if bad:
            raise ValueError(f"unknown auto field {bad[0]!r}.{_near(bad[0], self.AUTO_KEYS)} Fields: {', '.join(self.AUTO_KEYS)}")
        near = at.get("near", {"x": 0, "z": 0})
        base = self.resolve(near, "auto.near") if not (isinstance(near, dict) and "x" in near) else (float(near["x"]), float(near["z"]))
        if base is None:
            raise ValueError("auto.near could not be resolved (see the problem named auto.near)")
        cx, cz = base
        radius = float(at.get("radius", 15000.0))
        clear = float(at.get("clear", 300.0))
        index = int(at.get("index", 0))
        spacing = float(at.get("spacing", 600.0))
        if at.get("prefer", "near") not in ("near", "high", "low"):
            raise ValueError("auto prefer must be near, high or low")
        # native and custom airbases other than the one named as `near` are kept at a distance
        ab_clear = float(at.get("airbase_clear", 1000.0))
        named = near.get("airbase") if isinstance(near, dict) else None
        bases = [c for nm, c in ((nm, self.center_of_airbase(nm)) for nm in list(self._registry("airbase")) + sorted(self.custom_airbases)) if c and nm != named]
        step = 250
        found = []
        for r in range(0, int(radius) + 1, step):
            pts = [(cx, cz)] if r == 0 else [(cx + r * math.cos(a * math.pi / 18), cz + r * math.sin(a * math.pi / 18)) for a in range(36)]
            for x, z in pts:
                x, z = round(x / 250) * 250, round(z / 250) * 250
                if (x, z) in found or not terrain.in_bounds(self.map, x, z):
                    continue
                if want == "land" and not terrain.is_flat_land(self.map, x, z, max_relief=float(at.get("relief", 6.0))):
                    continue
                if want == "water" and not terrain.is_open_water(self.map, x, z, clear):
                    continue
                if any(math.hypot(x - a, z - b) < spacing for a, b in self.auto_used) or any(math.hypot(x - a, z - b) < spacing for a, b in found):
                    continue
                if ab_clear > 0 and any(math.hypot(x - a, z - b) < ab_clear for a, b in bases):
                    continue
                if fits and not fits(x, z):
                    continue
                found.append((x, z))
            if at.get("prefer", "near") == "near" and len(found) > index:
                break
        if len(found) <= index:
            raise ValueError(f"no free {want} site found within {int(radius)} m of ({cx:.0f}, {cz:.0f}); raise radius or move 'near'")
        if at.get("prefer") in ("high", "low"):
            found.sort(key=lambda p: terrain.height_at(self.map, *p), reverse=at["prefer"] == "high")
        site = found[index]
        moved = math.hypot(site[0] - cx, site[1] - cz)
        if "max_move" in at and moved > float(at["max_move"]):
            raise ValueError(f"the nearest free {want} site is {moved:.0f} m from 'near' ({cx:.0f}, {cz:.0f}), more than max_move {float(at['max_move']):.0f} m")
        self.auto_used.append(site)
        self.auto_moves.append({"where": where, "want": want, "near": (cx, cz), "site": site, "moved_m": round(moved)})
        if moved > 1000:
            self.warnings.append(f"{where}: auto moved this {moved / 1000:.1f} km from 'near' ({cx:.0f}, {cz:.0f}) to ({site[0]:.0f}, {site[1]:.0f}) {self._grid(*site)}; "
                                 f"check it still fits the plan (max_move limits it)")
        return site

    PLAYER_AIR_START_SEEN = ("Fighter1", "CAS1", "AttackHelo1")

    def rely(self, comp_id, where, unknown=None):
        """Record, once per build, that the mission depends on a component that is not verified or on an unknown."""
        if unknown:
            u = library.unknowns().get(unknown, {})
            self.relies.setdefault(unknown, {"what": u.get("text", unknown), "where": []})["where"].append(where)
            return
        c = self.comps.get(comp_id, {})
        if c.get("status", "verified") != "verified":
            self.relies.setdefault(comp_id, {"what": f"{comp_id} is {c['status']}" + (f" ({', '.join(c.get('unknowns', []))})" if c.get("unknowns") else ""), "where": []})["where"].append(where)

    DEFAULT_AGL_M = AIR_START_AGL_M   # an aircraft with neither alt nor agl starts this high above the ground (nomlib/defaults.py)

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
        if "alt" in d:
            return float(d["alt"]) + step, "alt"
        h = terrain.height_at(self.map, x, z)
        if h is None:
            raise ValueError(f"({x:.0f}, {z:.0f}) is outside the {self.map} terrain data, so agl cannot be looked up: give alt")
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

    def loadout(self, typ, spec, where):
        try:
            if isinstance(spec, list):
                keys = spec
            else:
                armed, hook = {"armed": (True, False), "empty": (False, False), "hook": (False, True), "armed_hook": (True, True)}.get(spec, (None, None))
                if armed is None:
                    self.err(where, f"loadout {spec!r} must be armed, empty, hook, armed_hook or a list of keys")
                    return None
                keys = mb.loadout_for(typ, armed, hook)
            n = vm.station_count(typ)
            if len(keys) != n:
                self.err(where, f"{typ} has {n} stations; the loadout has {len(keys)} entries")
                return None
            bad = [k for k in keys if k and not vm.known_mount(k)]
            if bad:
                self.err(where, f"not weapon mounts: {bad}.{_near(bad[0], sorted(vm._data_init()['mounts']))}")
                return None
            return keys
        except KeyError:
            self.err(where, f"{typ} has no stations in catalog/catalog.json (aircraft section)")
            return None

    def route_xy(self, route, where):
        """(x, z) for every route point; a point takes the same forms as `at` ({x, z}, grid, {unit}, {airbase}, {auto}). None after a problem."""
        out = []
        for j, p in enumerate(route or []):
            xy = self.resolve(p, f"{where}.route[{j}]")
            if xy is None:
                return None
            out.append(xy)
        return out

    STEEP = 0.4   # a grade over 40 % across 100 m is reported
    LOW_GROUND_M = 15.0   # vehicles on ground at or below this height are warned about, not refused (decFixUpdate A7: the game's own missions
                          # stand vehicles down to 1 m above sea level, 20 m from the water; no play test of such spots yet)

    def route_legs(self, start, pts, kind, speed_ms, uid, where):
        """Length, steepest grade and travel time of each leg; a steep leg is a warning. Recorded in self.routes for the report."""
        legs, prev, t = [], start, 0.0
        for x, z in pts:
            d = math.hypot(x - prev[0], z - prev[1])
            grade = 0.0
            if kind != "ship" and d > 0:
                n = max(2, int(d / 25))
                hs = [terrain.height_at(self.map, prev[0] + (x - prev[0]) * i / n, prev[1] + (z - prev[1]) * i / n) for i in range(n + 1)]
                w = max(1, int(round(100 / (d / n))))
                grade = max((abs(hs[i + w] - hs[i]) / (w * d / n) for i in range(len(hs) - w) if hs[i] is not None and hs[i + w] is not None), default=0.0)
            t += d / speed_ms if speed_ms > 0 else 0.0
            legs.append({"to": (round(x), round(z)), "length_m": round(d), "max_grade": round(grade, 2), "arrives_s": round(t) if speed_ms > 0 else None})
            if grade > self.STEEP:
                self.warnings.append(f"{where}: {uid}'s route leg to ({x:.0f}, {z:.0f}) climbs {grade * 100:.0f} % over 100 m; vehicles on steep ground fell or never moved. Add a point around it")
            prev = (x, z)
        self.routes[uid] = legs

    def route_points(self, route, kind, where, uid=None, start=None, speed_ms=0.0):
        out = []
        pts = self.route_xy(route, where)
        if pts is None:
            return out
        if uid and start and pts:
            self.route_legs(start, pts, kind, speed_ms, uid, where)
        for x, z in pts:
            h = terrain.height_at(self.map, x, z)
            if kind == "ship" and not terrain.is_open_water(self.map, x, z, 100.0):
                self.err(where, f"route point ({x:.0f}, {z:.0f}) is not open water (land within 100 m or outside the terrain data)")
            if kind != "ship" and (h is None or h <= 0.0):
                self.err(where, f"route point ({x:.0f}, {z:.0f}) is not on land (ground {h if h is None else round(h, 1)} m); a vehicle cannot drive over water")
            elif kind != "ship" and h <= self.LOW_GROUND_M:
                self.warnings.append(f"{where}: route point ({x:.0f}, {z:.0f}) is on low ground ({h:.0f} m, near the sea); the game's own missions use ground this low, but it is not tested here")
            if kind == "ship":
                y = 0.0
            else:
                y = (h if h is not None else 0.0) + 1.0
            out.append(mb.waypoint(x, y, z))
        return out

    # ---- units -------------------------------------------------------------------------------------------------------------------------
    def name_ok(self, name, where):
        if not isinstance(name, str) or not NAME_RE.match(name) or name == "Mission Start":
            self.err(where, f"id {name!r} must start with a letter or digit, use letters, digits, space, _ . - and be at most 60 characters")
            return False
        if name in self.unit_kind or name in self.members:
            self.err(where, f"id {name!r} is used twice")
            return False
        return True

    def add_unit(self, kind, d, where, uid=None, at_override=None):
        uid = uid or d["id"]
        if kind == "scenery":
            fac = ""
        else:
            fname = d.get("faction", "Neutral" if kind == "building" else None)
            if fname not in FACTIONS:
                self.err(where, f"faction {fname!r} must be Boscali, Primeva or Neutral")
                return
            fac = FACTIONS[fname]
        pos = at_override or self.resolve(d["at"], where + ".at")
        if pos is None:
            return
        x, z = pos
        rot = mb.heading(self.heading_of(d, x, z, where))
        mp = self.map
        try:
            if kind == "aircraft":
                keys = self.loadout(d["type"], d.get("loadout", "armed"), where)
                if keys is None:
                    return
                alt, how = self.air_alt(d, x, z, where)
                self.alt_info[uid] = {"alt_m": round(alt), "agl_m": round(alt - max(terrain.height_at(mp, x, z) or 0.0, 0.0)), "source": how}
                if how.startswith("on the ground"):
                    self.warnings.append(f"{where}: {uid} is placed at an airbase with no alt or agl: it stands on the ground there (untested for AI aircraft; give alt or agl to put it in the air)")
                if how.startswith("default"):
                    self.warnings.append(f"{where}: {uid} has no alt or agl: started {self.DEFAULT_AGL_M:g} m above the ground ({alt:.0f} m); say agl or alt if that is not what you want")
                u = mb.aircraft_unit(d["type"], uid, x, alt, z, keys, speed=float(d.get("speed", 0.0 if self.at_base(d) else 200.0)), player=bool(d.get("player", False)), faction=fac, rotation=rot,
                                     fuel=float(d.get("fuel", 1.0)), skill=float(d.get("skill", 1.0)))
            elif kind == "vehicle":
                u = mb.place_vehicle(d["type"], uid, x, z, mp, faction=fac, rotation=rot)
                gh = terrain.height_at(mp, x, z)
                if gh is not None and gh <= self.LOW_GROUND_M:
                    self.warnings.append(f"{where}: {uid} stands on low ground ({gh:.0f} m above sea level, {terrain.distance_to_water(mp, x, z, 300.0) or 'over 300'} m from the water). "
                                         f"The game's own missions place vehicles this low, but a spot like it has not been play-tested; use at: {{auto: 'land', near: {{x, z}}}} for ground above {self.LOW_GROUND_M:g} m")
                u["holdPosition"] = bool(d.get("hold", True))
                u["skill"] = float(d.get("skill", 0.7))
                rough = terrain.relief(mp, x, z, 60.0)
                if rough is not None and rough > 25.0:
                    self.warnings.append(f"{where}: {uid} stands on rough ground ({rough:.0f} m of relief within 60 m); in one run a tank on 43 m was lost within 4 s and one on 37 m never moved. Use at: {{auto: 'land', near: {{x, z}}}} for a flat site")
                u["waypoints"] = self.route_points(d.get("route"), "vehicle", where, uid, (x, z), self._speed("vehicle", d["type"]))
                if u["waypoints"] and u["holdPosition"]:
                    self.warnings.append(f"{where}: {uid} has a route but hold is true, so it will not move (set hold false)")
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
            self.err(where, f"{e}. Use at: {{auto: 'land'|'water', near: {{x, z}}}} to let the compiler choose a site")
            return
        self.positions[uid] = (x, z)
        self.unit_kind[uid] = LIST_OF[kind]
        self.lists[LIST_OF[kind]].append(u)
        if fac and factions.misfit(LIST_OF[kind], d["type"], fac):
            self.misfits.setdefault((LIST_OF[kind], d["type"], fac), []).append(uid)

    def faction_fit(self):
        """One warning per type and side that the game's own missions never pair (registries/faction-use.json): a design choice to confirm, never an error."""
        for (lst, typ, fac), ids in self.misfits.items():
            self.warnings.append(f"faction fit: {', '.join(ids[:4])}" + (f" and {len(ids) - 4} more" if len(ids) > 4 else "") + f" ({fac} {typ}): {factions.misfit(lst, typ, fac)}. "
                                 f"Fine if intended; otherwise give it to the other side or pick a {fac} type (catalogUse.py use {typ} shows the sides and platoons)")

    def add_group(self, kind, d, where):
        gid = d["id"]
        comp_ok = self.check(d, f"group.{kind}", where)
        if not comp_ok:
            return
        n = int(d.get("count", 1))
        if n < 1 or n > 60:
            self.err(where, "count must be 1-60")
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
                self.err(where, "give alt (above sea level) or agl (above the ground), not both")
                return
            across = (math.cos(math.radians(hd)), -math.sin(math.radians(hd)))
            for i, uid in enumerate(ids):
                x, z = pos[0] + across[0] * d.get("spacing", 400.0) * i, pos[1] + across[1] * d.get("spacing", 400.0) * i
                self.add_unit("aircraft", {"type": d["type"], "faction": fac, "at": d["at"], **({"alt": d["alt"] + d.get("alt_step", 60.0) * i} if "alt" in d else {"agl": float(d["agl"]) + d.get("alt_step", 60.0) * i} if "agl" in d else {} if self.at_base(d) else {"agl": self.DEFAULT_AGL_M + d.get("alt_step", 60.0) * i}), "heading": hd, "speed": d.get("speed", 0.0 if self.at_base(d) else 150.0), "loadout": d.get("loadout", "armed")}, where, uid, (x, z))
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
                self.err(where, "a convoy route needs at least 2 points")
                return
            xy = self.route_xy(d["route"], where)
            if xy is None:
                return
            route = [{"x": x, "z": z} for x, z in xy]
            dx, dz = route[1]["x"] - route[0]["x"], route[1]["z"] - route[0]["z"]
            ln = math.hypot(dx, dz) or 1.0
            ux, uz = dx / ln, dz / ln
            hd = math.degrees(math.atan2(ux, uz)) % 360
            for i, uid in enumerate(ids):
                x, z = route[0]["x"] - ux * d.get("spacing", 40.0) * i, route[0]["z"] - uz * d.get("spacing", 40.0) * i
                self.add_unit("vehicle", {"type": d["type"], "faction": fac, "heading": hd, "hold": False, "route": route[1:]}, where, uid, (x, z))
        elif kind == "cluster":
            rad = d.get("radius", 150.0)
            ring = [(rad * math.cos(2 * math.pi * i / n), rad * math.sin(2 * math.pi * i / n)) for i in range(n)]

            def on_land(cx, cz):   # every member on dry ground, not only the centre
                return all((terrain.height_at(self.map, cx + dx, cz + dz) or 0) > 5 for dx, dz in ring)
            at = d["at"]
            if isinstance(at, dict) and "auto" in at:
                try:
                    pos = self.auto_site(at, where + ".at", fits=on_land if at["auto"] == "land" else None)
                except ValueError as e:
                    self.err(where + ".at", str(e))
                    return
            else:
                pos = self.resolve(at, where + ".at")
            if pos is None:
                return
            cat = d.get("category", "buildings")
            for i, uid in enumerate(ids):
                a = 2 * math.pi * i / n
                x, z = pos[0] + ring[i][0], pos[1] + ring[i][1]
                key = d["types"][i % len(d["types"])]
                if key not in self._registry("building" if cat == "buildings" else "scenery"):
                    self.err(where, f"{key!r} is not a {cat} key.{_near(key, self._registry('building' if cat == 'buildings' else 'scenery'))}")
                    return
                self.add_unit("building" if cat == "buildings" else "scenery", {"type": key, "faction": fac, "heading": math.degrees(a) % 360}, where, uid, (x, z))

    # ---- build -------------------------------------------------------------------------------------------------------------------------
    def check_shape(self):
        """Every section has the container type the build code iterates (a null or a string where a list belongs would be a traceback)."""
        spec = self.spec
        for key, kind in (("settings", dict), ("player", dict), ("airbases", list), ("units", list), ("events", list)):
            if key in spec and not isinstance(spec[key], kind):
                self.err(key, f"must be {'an object' if kind is dict else 'a list'}, not {type(spec[key]).__name__}")
        for key in ("airbases", "units", "events"):
            if isinstance(spec.get(key), list):
                for i, item in enumerate(spec[key]):
                    if not isinstance(item, dict):
                        self.err(f"{key}[{i}]", f"must be an object, not {type(item).__name__}")
        for i, e in enumerate(spec.get("events") if isinstance(spec.get("events"), list) else []):
            if not isinstance(e, dict):
                continue
            w = f"events[{i}]"
            if "when" in e and not isinstance(e["when"], dict):
                self.err(w, "'when' must be an object with one trigger")
            if "do" in e and (not isinstance(e["do"], list) or not all(isinstance(a, dict) for a in e["do"])):
                self.err(w, "'do' must be a list of action objects")
            if e.get("after") is not None and not isinstance(e["after"], str):
                self.err(w, "'after' must be an event id (a string)")
            if "for" in e and not isinstance(e["for"], str):
                self.err(w, "'for' must be Boscali or Primeva")
        if self.problems:
            raise SpecError(self.problems)

    def build(self):
        spec = self.spec
        self.check_shape()
        map_key = maps.canonical(spec.get("map", "Terrain1"))
        if map_key is None:
            self.err("map", "must be " + " or ".join(f"{k} ({maps.display_name(k)})" for k in maps.keys()))
            raise SpecError(self.problems)
        self.spec = spec = dict(spec, map=map_key)  # a display name or alias in the spec is the canonical key from here on
        self.spec = spec = _canon_airbases(spec, map_key)  # an airbase named as the game shows it ("Feldspar International Airport") is its key from here on
        for k in spec:
            if k not in ("spec", "name", "description", "map", "settings", "player", "airbases", "units", "events", "notes", "intent"):
                self.err("spec", f"unknown top-level key {k!r}.{_near(k, ['name', 'description', 'map', 'settings', 'player', 'airbases', 'units', 'events', 'intent'])}")
        if "intent" in spec:
            for p in intent.check_shape(spec["intent"]):
                self.err("intent", p)
        name = spec.get("name", "")
        if not NAME_RE.match(name or ""):
            self.err("name", "required: the mission/folder name (letters, digits, space, _ . -)")
        m = mb.new_mission(spec.get("description", ""), ai_limit=16, map_name=self.map)
        st = spec.get("settings", {})
        if st:
            self.check(st, "settings", "settings")
            m["missionSettings"].update(st.get("missionSettings", {}))
            m["environment"].update(st.get("environment", {}))
            for fname, over in st.get("factions", {}).items():
                for f in m["factions"]:
                    if f["factionName"] == fname:
                        f.update(over)
                        break
                else:
                    self.err("settings.factions", f"{fname!r} is not a faction (Boscali, Primeva)")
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
                    self.err(w, "the runway is outside the terrain data")
                    continue
                length = math.hypot(e[0] - s[0], e[1] - s[1])
                hs = [terrain.height_at(self.map, s[0] + (e[0] - s[0]) * k / 20 + dz * (e[1] - s[1]) / (length or 1), s[1] + (e[1] - s[1]) * k / 20 - dz * (e[0] - s[0]) / (length or 1)) for k in range(21) for dz in (-40, 0, 40)]
                if any(h is None for h in hs):
                    self.err(w, "part of the runway is outside the terrain data")
                    continue
                if max(hs) - min(hs) > 6.0:
                    self.warnings.append(f"{w}: the ground varies by {max(hs) - min(hs):.0f} m along and beside this runway; the tested strip varied by under 6 m")
                if min(hs) <= 0.0:
                    self.warnings.append(f"{w}: part of the runway or the 40 m beside it is over water (ground at or below 0 m)")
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
            d.setdefault("loadout", "armed")
            if self.check(d, "unit.aircraft", "player.aircraft"):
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
            if not isinstance(d, dict) or "kind" not in d:
                self.err(w, f"needs a 'kind': {', '.join(UNIT_KINDS + GROUP_KINDS)}")
                continue
            k = d["kind"]
            if k in UNIT_KINDS + GROUP_KINDS:
                self.rely(f"{'unit' if k in UNIT_KINDS else 'group'}.{k}", w)
            if d.get("type") in ("SAMTrailer1", "Truck2-RSAM"):
                self.rely(None, f"{w} ({d.get('id')})", "unk.sam-network")
            if k in UNIT_KINDS:
                if self.check(d, f"unit.{k}", w) and self.name_ok(d["id"], w):
                    self.add_unit(k, d, w)
            elif k in GROUP_KINDS:
                if "id" in d and self.name_ok(d["id"], w):
                    self.add_group(k, d, w)
            else:
                self.err(w, f"unknown kind {k!r}.{_near(k, UNIT_KINDS + GROUP_KINDS)}")
        if has_player and player_after:
            add_player()
        if self.problems:
            raise SpecError(self.problems)
        self.faction_fit()
        for k, lst in self.lists.items():
            m[k] = lst
        self.compile_events(m)
        if pl is not None and not has_player and vm.player_spawn_status(m) == "potential":
            self.rely(None, "player (no aircraft placed: the player spawns at an airbase or ship of their faction that was never tested as a spawn)", "unk.spawn-points")
        if self.problems:
            raise SpecError(self.problems)
        return m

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
            rows.append({"id": uid, "list": self.unit_kind.get(uid), "x": round(x), "z": round(z), "grid": self._grid(x, z), **({"air": self.alt_info[uid]} if uid in self.alt_info else {}),
                         "ground_m": None if h is None else round(h), "relief_m": None if rel is None else round(rel), "objectives": named.get(uid, []),
                         "nearest_point": None if near is None else {"objective": near[1], "distance_m": round(near[0])}})
        return rows

    # ---- events ----------------------------------------------------------------------------------------------------------------------------
    def expand(self, ids, where):
        out = []
        for i in ids:
            if i in self.members:
                out += self.members[i]
            elif i in self.unit_kind:
                out.append(i)
            else:
                self.err(where, f"{i!r} is not a unit or group id.{_near(i, list(self.unit_kind) + list(self.members))}")
        return out

    def compile_events(self, m):
        evs = self.spec.get("events", [])
        by = {}
        for i, e in enumerate(evs):
            w = f"events[{i}]"
            if not isinstance(e, dict) or not isinstance(e.get("id"), str):
                self.err(w, "needs an 'id'")
                continue
            if not NAME_RE.match(e["id"]) or e["id"] == "Mission Start" or e["id"] in by:
                why = "is used twice" if e["id"] in by else ("is reserved" if e["id"] == "Mission Start" else "may use only letters, digits, spaces and _ . - (at most 60 characters)")
                self.err(w, f"event id {e['id']!r} {why}")
                continue
            for k in e:
                if k not in ("id", "after", "dormant", "hidden", "for", "when", "do", "note"):
                    self.err(w, f"unknown key {k!r} in an event.{_near(k, ['id', 'after', 'dormant', 'hidden', 'for', 'when', 'do'])}")
            for flag in ("dormant", "hidden"):
                if flag in e and not isinstance(e[flag], bool):
                    self.err(w, f"{flag} must be a boolean")
            tk = [k for k in (e.get("when") or {}) if k in TRIGGERS]
            if len(tk) != 1:
                self.err(w, f"'when' needs exactly one trigger of: {', '.join(TRIGGERS)}")
                continue
            e["_trigger"] = tk[0]
            by[e["id"]] = e
        if self.problems:
            return
        for eid, e in by.items():
            a = e.get("after")
            if a is not None and a not in by:
                self.err(eid, f"after={a!r} is not an event id.{_near(a, list(by))}")
            if a is not None and e["_trigger"] == "start":
                self.err(eid, "a 'start' event cannot have 'after'")
            if e.get("dormant") and (a is not None or e["_trigger"] == "start"):
                self.err(eid, "dormant cannot be combined with after or a start trigger")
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
                    self.err(eid, "an event cannot 'complete' itself")
        for eid, srcs in started_by.items():
            if len(srcs) > 1:
                self.notes.append(f"event {eid} is started more than once ({', '.join(srcs)}); starting an objective that is already active does nothing (fact obj.double-start), so only the first start counts")
        for eid, e in by.items():
            if e["_trigger"] == "events_done" and eid in (e["when"].get("events_done") or []):
                self.err(eid, "events_done lists the event itself")

        def ancestors(eid):
            seen, cur = [], by[eid].get("after")
            while cur is not None:
                if cur in seen or cur == eid:
                    self.err(eid, f"'after' forms a cycle through {cur!r}")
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
            w = f"event {eid}"
            if e.get("for", pf) not in ("Boscali", "Primeva"):
                self.err(w, f"for={e.get('for')!r} must be Boscali or Primeva (the faction the objective is for)")
                continue
            fac = e.get("for", pf)
            trig, wh = e["_trigger"], e["when"]
            if not self.check(wh, f"trigger.{trig}", w):
                continue
            self.rely(f"trigger.{trig}", w)
            outs = []
            n = 0
            for a in e.get("do", []):
                ak = [k for k in a if k in ACTIONS]
                if len(ak) != 1:
                    self.err(w, f"each action needs exactly one of: {', '.join(ACTIONS)}")
                    continue
                k = ak[0]
                if not self.check(a, f"action.{k}", w):
                    continue
                self.rely(f"action.{k}", w)
                n += 1
                oname = f"{eid}.{n}"
                v = a[k]
                if k == "spawn":
                    outcomes.append(mb.spawn_unit(oname, self.expand(v, w)))
                elif k == "remove":
                    outcomes.append(mb.remove_unit(oname, self.expand(v, w)))
                elif k == "message":
                    outcomes.append(mb.show_message(oname, v))
                elif k == "score":
                    outcomes.append(mb.give_score(oname, v.get("faction_score", 0.0), v.get("player_score", 0.0), v.get("faction_funds", 0.0), v.get("player_funds", 0.0), v.get("rank", 0), v.get("both_factions", False)))
                elif k == "airbase":
                    if v.get("name") not in self._registry("airbase") and v.get("name") not in self.custom_airbases:
                        self.err(w, f"airbase {v.get('name')!r} is not a native airbase or a custom one.{_near(v.get('name'), self._registry('airbase') + sorted(self.custom_airbases))}")
                        continue
                    outcomes.append(mb.modify_airbase(oname, v["name"], faction=(None if "owner" not in v else FACTIONS.get(v["owner"], v["owner"]) or "Neutral"), disabled=v.get("disabled"), capturable=v.get("capturable"), capture_defense=v.get("capture_defense")))
                elif k == "environment":
                    outcomes.append(mb.modify_environment(oname, v.get("weather"), v.get("time_of_day"), v.get("cloud_altitude"), v.get("wind_speed"), v.get("wind_turbulence"), v.get("wind_heading")))
                elif k == "faction":
                    try:
                        fields = {kk: vv for kk, vv in v.items() if kk != "both_factions"}
                        outcomes.append(mb.modify_faction(oname, v.get("both_factions", False), **fields))
                    except ValueError as ex:
                        self.err(w, str(ex))
                        continue
                elif k == "reveal":
                    outcomes.append(mb.reveal_unit(oname, self.expand(v, w)))
                elif k in ("stop", "complete"):
                    bad = [x for x in v if x not in by or by[x]["_trigger"] == "start"]
                    if bad:
                        self.err(w, f"{k}: {bad} are not events with an objective")
                        continue
                    outcomes.append(mb.stop_or_complete(oname, [objname[x] for x in v], complete=(k == "complete")))
                elif k == "start":
                    bad = [x for x in v if x not in by or by[x]["_trigger"] == "start"]
                    if bad:
                        self.err(w, f"start: {bad} are not events with an objective")
                        continue
                    outcomes.append(mb.start_objective(oname, [objname[x] for x in v]))
                elif k == "end":
                    delay = v.get("delay", 0)
                    if v.get("result", "Victory") not in ("Victory", "Defeat") or not isinstance(delay, (int, float)) or isinstance(delay, bool) or delay < 0:
                        self.err(w, "end: result must be Victory or Defeat and delay >= 0")
                        continue
                    result = v.get("result", "Victory")
                    if fac != pf:
                        # observed both ways: Defeat in a Primeva objective gave the Boscali player a Victory, Victory in one a Defeat
                        self.warnings.append(f"{w}: the event is for {fac}, so the game reads the end from {fac}'s side; the compiler writes {'Defeat' if result == 'Victory' else 'Victory'} so that the player sees {result}")
                        result = "Defeat" if result == "Victory" else "Victory"
                    outcomes.append(mb.end_game(oname, result == "Victory", v.get("delay", 0.0)))
                outs.append(oname)
            oc[eid] = outs
            # the objective that implements the trigger
            if trig == "start":
                continue
            order = ORDER[wh.get("order", "in_order" if trig == "reached" else "all")]
            if trig == "seconds":
                if wh["seconds"] < 0:
                    self.err(w, "seconds must be >= 0")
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
                        self.err(w, f"captured: {ab!r} is not a native airbase of {self.map} or a custom one")
            elif trig == "reached":
                pts = []
                for j, p in enumerate(wh["reached"]):
                    if not isinstance(p, dict) or ("alt" not in p and "agl" not in p) or "x" not in p or "z" not in p:
                        self.err(w, f"reached[{j}] needs x, z, alt (metres above sea level) or agl (metres above the ground there), and optionally range")
                        break
                    try:
                        pts.append((p["x"], self.air_alt(p, p["x"], p["z"], w)[0], p["z"], p.get("range", 1000.0)))
                    except ValueError as e:
                        self.err(w, f"reached[{j}]: {e}")
                        break
                if len(pts) != len(wh["reached"]):
                    continue
                ob = mb.reach_waypoints(eid, fac, [(x, y, z) for x, y, z, _ in pts], range_m=pts[0][3], outcomes=outs, order=order)
                for wp_, (_, _, _, r) in zip(ob["waypoints"], pts):
                    wp_["Range"] = float(r)
            elif trig == "events_done":
                bad = [x for x in wh["events_done"] if x not in by or by[x]["_trigger"] == "start"]
                if bad:
                    self.err(w, f"events_done: {bad} are not events with an objective")
                    continue
                ob = mb.complete_other(eid, fac, [objname[x] for x in wh["events_done"]], outs, order)
            elif trig == "dialogue":
                dd = wh["dialogue"]
                ob = mb.dialogue_box(eid, fac, dd.get("title", ""), dd.get("body", ""), dd.get("button", "OK"), outs)
            elif trig == "near_units":
                nu = wh["near_units"]
                ob = mb.reach_units(eid, fac, self.expand(nu.get("units", []), w), nu.get("range", 4000.0), outs)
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
            self.err("events", f"not compiled: {unreachable}")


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


def compile_spec(spec):
    """Compile a spec. Returns {"mission", "report"}; raises SpecError listing every problem found (spec problems, a failed validation, or graph problems:
    something that can never start or complete)."""
    if not isinstance(spec, dict):
        raise SpecError([f"the spec must be an object (a JSON object with name, map, player, units, events), not {type(spec).__name__}"])
    c = Compiler(copy.deepcopy(spec))
    try:
        m = c.build()
    except SpecError:
        raise
    except (AttributeError, TypeError, KeyError, IndexError, ValueError) as ex:  # a shape the explicit checks did not foresee: a message, not a traceback
        raise SpecError(c.problems + [f"the spec has a shape the compiler did not expect ({type(ex).__name__}: {ex}); check each section against library/components/"])
    res = vm.validate(m)
    g = graph.analyze(m)
    report = {"warnings": c.warnings, "notes": c.notes, "relies_on": [{"id": k, **v} for k, v in c.relies.items()],
              "auto_moves": c.auto_moves, "routes": c.routes, "placement": getattr(c, "placement", []), "graph_notes": g["notes"], "events": getattr(c, "report_events", {}), "validator": {"ok": res["ok"], "schema_errors": res["schema_errors"],
              "errors": [{"id": f["id"], "offenders": f["offenders"]} for f in res["rule_failures"]], "warnings": [{"id": w["id"], "offenders": w["offenders"]} for w in res["rule_warnings"]],
              "unverified": res["unverified"]}}
    if not res["ok"]:
        raise SpecError(["the compiled mission failed validation (schema): " + e for e in res["schema_errors"][:3]]
                        + [f"the compiled mission failed rule {f['id']}: {f['description']}" + (f" Offenders: {', '.join(map(str, f['offenders'][:6]))}." if f["offenders"] else "") for f in res["rule_failures"]]
                        + [f"the validator could not run rule {e['id']}: {e['error']}" for e in res["rule_errors"]])
    if g["problems"]:
        raise SpecError(["graph: " + p for p in g["problems"]])
    return {"mission": m, "report": report}
