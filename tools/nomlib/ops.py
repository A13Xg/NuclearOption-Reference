"""Edit operations on a mission (a parsed JsonVersion 6 file) that keep every name reference consistent.

    from nomlib.ops import Mission
    m = Mission.load("a.json")
    m.rename("vehicles", "V1", "Lead tank")            # also rewrites every objective / outcome that named V1
    m.clone("vehicles", "Lead tank", count=3, dx=50)   # Lead tank_1 .. _3
    m.move({"kind": "vehicles", "faction": "Primeva"}, dx=100, dz=-200)
    m.set_loadout({"kind": "aircraft", "type": "Fighter1"}, "armed")
    report = m.check()                                  # validator + findings that are new compared with the file as loaded
    m.save("b.json")

Selectors: a name or a glob (`"V*"`), or a dict with any of `kind` (a list name), `type`, `faction`, `name` (glob).
The reference table is library/relations.json. Operations raise OpError with a message that says what to do instead.
"""
import copy
import fnmatch
import json
import os
import re

import mission_builder as mb
import validate_mission as vm

ROOT = vm.ROOT
UNIT_LISTS = ("aircraft", "vehicles", "ships", "containers", "buildings", "scenery", "missiles", "pilots")
NAMED_LISTS = UNIT_LISTS + ("objectives", "outcomes", "airbases")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.\-]{0,59}$")   # what the compiler writes for ids; a name the editor made may differ, but a new name must fit
FACTION_VALUES = ("Boscali", "Primeva", "Neutral")
_REL = None


class OpError(Exception):
    pass


def relations():
    global _REL
    if _REL is None:
        with open(os.path.join(ROOT, "library", "relations.json"), encoding="utf-8") as f:
            _REL = json.load(f)
    return _REL


def _targets(rel):
    out = set()
    for t in rel["to"]:
        out |= set(UNIT_LISTS) if t == "units" else {t}
    return out & set(NAMED_LISTS)


def _entries(obj, rel):
    """Yield (container, key_or_index, name) for each name the object holds in the relation's field."""
    v = obj.get(rel["field"])
    if v is None:
        return
    if rel.get("scalar"):
        if isinstance(v, str):
            yield obj, rel["field"], v
        return
    if not isinstance(v, list):
        return
    for i, e in enumerate(v):
        if rel.get("item"):
            if isinstance(e, dict) and isinstance(e.get(rel["item"]), str):
                yield e, rel["item"], e[rel["item"]]
        elif isinstance(e, str):
            yield v, i, e


class Mission:
    def __init__(self, data, path=None):
        if not isinstance(data, dict):
            raise OpError("a mission must be a JSON object")
        self.data = data
        self.path = path
        self._baseline = None
        self.baseline()

    # ---- file -----------------------------------------------------------------------------------------------------------------------
    @classmethod
    def load(cls, path):
        return cls(vm.load_mission(path), path)

    def save(self, path=None, force=False):
        """Write the mission as UTF-8 JSON. Refuses to overwrite a file that is not a mission this tool loaded (pass force=True)."""
        path = path or self.path
        if path is None:
            raise OpError("no path to save to")
        if os.path.exists(path) and path != self.path and not force:
            raise OpError(f"{path} exists; pass force=True (or choose another name)")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(self.data, f, indent=2)
        self.path = path
        return path

    def copy(self):
        return Mission(copy.deepcopy(self.data), self.path)

    # ---- reading --------------------------------------------------------------------------------------------------------------------
    def names(self, kind):
        return [o.get("UniqueName") for o in self.data.get(kind, []) if isinstance(o, dict)]

    def all_unit_names(self):
        return {n for k in UNIT_LISTS for n in self.names(k)}

    def get(self, kind, name):
        if kind not in NAMED_LISTS:
            near = [k for k in NAMED_LISTS if k.rstrip("s") == str(kind).rstrip("s")]
            raise OpError(f"unknown list {kind!r}" + (f"; did you mean {near[0]!r}?" if near else "") + f" Lists: {', '.join(NAMED_LISTS)}")
        for o in self.data.get(kind, []):
            if isinstance(o, dict) and o.get("UniqueName") == name:
                return o
        raise OpError(f"no {kind} entry named {name!r}; names are: {', '.join(map(str, self.names(kind)[:20]))}")

    def find(self, name):
        """[(kind, object)] for every list that holds the name (a name may appear in several lists)."""
        return [(k, o) for k in NAMED_LISTS for o in self.data.get(k, []) if isinstance(o, dict) and o.get("UniqueName") == name]

    def select(self, selector):
        """[(kind, object)] matching a selector (a name, a glob, or a dict of kind / type / faction / name)."""
        if isinstance(selector, str):
            selector = {"name": selector}
        kinds = [selector["kind"]] if selector.get("kind") else list(UNIT_LISTS)
        out = []
        for k in kinds:
            if k not in NAMED_LISTS:
                raise OpError(f"unknown list {k!r}; lists: {', '.join(NAMED_LISTS)}")
            for o in self.data.get(k, []):
                if not isinstance(o, dict):
                    continue
                if "name" in selector and not fnmatch.fnmatchcase(str(o.get("UniqueName")), selector["name"]):
                    continue
                if "type" in selector and o.get("type", o.get("Type")) != selector["type"]:
                    continue
                if "faction" in selector and o.get("faction", o.get("Faction")) != selector["faction"]:
                    continue
                out.append((k, o))
        return out

    def _require(self, selector):
        sel = self.select(selector)
        if not sel:
            raise OpError(f"nothing matches {selector!r}")
        return sel

    def refs_to(self, kind, name):
        """[{relation, owner_kind, owner, field}] for every object that names (kind, name)."""
        out = []
        for rel in relations()["relations"]:
            if kind not in _targets(rel):
                continue
            for o in self.data.get(rel["owner"], []):
                if not isinstance(o, dict) or any(o.get(k) != v for k, v in rel.get("where", {}).items()):
                    continue
                for _, _, n in _entries(o, rel):
                    if n == name:
                        out.append({"relation": rel["id"], "owner_kind": rel["owner"], "owner": o.get("UniqueName"), "field": rel["field"]})
        return out

    def dangling(self):
        """[{relation, owner, field, name}] for names that no list holds (map objects and native airbases are not checked)."""
        natives = vm._data_init()["airbases"].get(vm.map_name_of(self.data), set())
        out = []
        for rel in relations()["relations"]:
            have = set()
            for t in _targets(rel):
                have |= set(self.names(t))
            if "native_airbases" in rel["to"]:
                have |= natives
            for o in self.data.get(rel["owner"], []):
                if not isinstance(o, dict) or any(o.get(k) != v for k, v in rel.get("where", {}).items()):
                    continue
                for _, _, n in _entries(o, rel):
                    if n and n not in have and not n.startswith("<"):
                        out.append({"relation": rel["id"], "owner": o.get("UniqueName"), "field": rel["field"], "name": n})
        return out

    # ---- editing --------------------------------------------------------------------------------------------------------------------
    def add(self, kind, obj):
        if kind not in NAMED_LISTS:
            raise OpError(f"unknown list {kind!r}")
        name = obj.get("UniqueName")
        if not isinstance(name, str) or not name:
            raise OpError("the object needs a UniqueName")
        if name in self.names(kind):
            raise OpError(f"{kind} already has {name!r}; names must be unique inside a list")
        self.data.setdefault(kind, []).append(obj)
        return obj

    def rename(self, kind, old, new):
        """Rename an object and every reference to it. The new name must fit the pattern the compiler uses (letters, digits, space, _ . -, at most 60 characters), be
        free in the list, and for a unit be free in every unit list; 'Mission Start' can neither be given nor taken away."""
        obj = self.get(kind, old)
        if not isinstance(new, str) or not NAME_RE.match(new):
            raise OpError(f"the name {new!r} must start with a letter or digit, use only letters, digits, space, _ . - and be at most 60 characters")
        if "Mission Start" in (old, new) and kind == "objectives":
            raise OpError("'Mission Start' is the objective the game starts from: it cannot be renamed and no other objective can take its name")
        if new in self.names(kind):
            raise OpError(f"{kind} already has {new!r}")
        if kind in UNIT_LISTS:
            other = [k for k in UNIT_LISTS if k != kind and new in self.names(k)]
            if other:
                raise OpError(f"the name {new!r} is already used in {', '.join(other)}; unit names should be unique across the unit lists")
        n = 0
        for rel in relations()["relations"]:
            if kind not in _targets(rel):
                continue
            for o in self.data.get(rel["owner"], []):
                if not isinstance(o, dict) or any(o.get(k) != v for k, v in rel.get("where", {}).items()):
                    continue
                for container, key, name in list(_entries(o, rel)):
                    if name == old:
                        container[key] = new
                        n += 1
        obj["UniqueName"] = new
        return n

    def remove(self, kind, name, cascade=False):
        """Remove an object. If something refers to it: refuse, or with cascade=True drop the name from those lists (an emptied list is left empty)."""
        obj = self.get(kind, name)
        refs = self.refs_to(kind, name)
        if kind == "airbases" and obj.get("IsOverride") and name in vm._data_init()["airbases"].get(vm.map_name_of(self.data), set()):
            refs = []  # a native airbase still exists on the map; names that refer to it stay valid
        if refs and not cascade:
            who = ", ".join(sorted({f"{r['owner_kind']}:{r['owner']}.{r['field']}" for r in refs}))
            raise OpError(f"{name!r} is named by {who}; remove those names first or pass cascade=True")
        if refs:
            for r in refs:
                rel = next(x for x in relations()["relations"] if x["id"] == r["relation"])
                if rel["owner"] == "objectives" and rel["field"] != "Outcomes":
                    o = self.get("objectives", r["owner"])
                    v = o.get(rel["field"], [])
                    left = [e for e in v if not ((e.get(rel["item"]) if rel.get("item") and isinstance(e, dict) else e) == name)]
                    if not left:
                        raise OpError(f"removing {name!r} would leave objective {r['owner']!r} with no {rel['field']}; remove or change that objective first")
        for rel in relations()["relations"] if refs else []:
            if kind not in _targets(rel):
                continue
            for o in self.data.get(rel["owner"], []):
                if not isinstance(o, dict) or any(o.get(k) != v for k, v in rel.get("where", {}).items()):
                    continue
                v = o.get(rel["field"])
                if rel.get("scalar"):
                    continue
                if isinstance(v, list):
                    if rel.get("item"):
                        o[rel["field"]] = [e for e in v if not (isinstance(e, dict) and e.get(rel["item"]) == name)]
                    else:
                        o[rel["field"]] = [e for e in v if e != name]
        self.data[kind].remove(obj)
        return len(refs)

    def clone(self, kind, name, count=1, dx=0.0, dy=0.0, dz=0.0, pattern="{name}_{i}"):
        """Copy a unit `count` times; copy i is moved by i*(dx, dy, dz). Returns the new names."""
        if kind not in UNIT_LISTS:
            raise OpError("only units can be cloned")
        src = self.get(kind, name)
        out = []
        for i in range(1, count + 1):
            c = copy.deepcopy(src)
            if c.get("playerControlled"):
                c["playerControlled"] = False  # a copy is never a second player aircraft
            c["UniqueName"] = pattern.format(name=name, i=i)
            if c["UniqueName"] in self.names(kind):
                raise OpError(f"{kind} already has {c['UniqueName']!r}")
            p = c["globalPosition"]
            p["x"], p["y"], p["z"] = p["x"] + i * dx, p["y"] + i * dy, p["z"] + i * dz
            self.data[kind].append(c)
            out.append(c["UniqueName"])
        return out

    def move(self, selector, dx=0.0, dy=0.0, dz=0.0, reground=True):
        """Translate the selected units by (dx, dy, dz) metres. Vehicles (3 m), buildings and scenery (2 m) are put back on the heightmap at the new place when dy is 0
        and reground is true; ships keep their y; aircraft and containers keep theirs (plus dy). Returns the number of units moved."""
        import terrain
        sel = self._require(selector)
        mp = vm.map_name_of(self.data)
        offs = {"vehicles": 3.0, "buildings": 2.0, "scenery": 2.0}
        for k, o in sel:
            p = o.get("globalPosition")
            if isinstance(p, dict):
                p["x"], p["y"], p["z"] = p["x"] + dx, p["y"] + dy, p["z"] + dz
                if reground and dy == 0 and k in offs:
                    h = terrain.height_at(mp, p["x"], p["z"])
                    if h is not None:
                        p["y"] = h + offs[k]
            for w in o.get("waypoints") or []:  # orders move with the unit
                q = w.get("position") if isinstance(w, dict) else None
                if isinstance(q, dict):
                    q["x"], q["z"] = q["x"] + dx, q["z"] + dz
        return len(sel)

    def set_height(self, selector, y=None, above_ground=None):
        """Set the altitude `y` of the selected units, or `above_ground` metres over the heightmap."""
        import terrain
        sel = self._require(selector)
        mp = vm.map_name_of(self.data)
        for _, o in sel:
            p = o["globalPosition"]
            if y is not None:
                p["y"] = float(y)
            else:
                h = terrain.height_at(mp, p["x"], p["z"])
                if h is None:
                    raise OpError(f"{o.get('UniqueName')} is outside the terrain data")
                p["y"] = h + float(above_ground)
        return len(sel)

    def set_heading(self, selector, degrees):
        """Point the selected units along a compass heading (0 = north/+z, 90 = east/+x)."""
        sel = self._require(selector)
        for _, o in sel:
            o["rotation"] = mb.heading(degrees)
        return len(sel)

    def set_faction(self, selector, faction):
        """Boscali, Primeva or Neutral (the editor's empty faction) on units and airbases; objectives get Boscali or Primeva in their Faction field. Nothing is
        changed when any selected object cannot take the value."""
        if faction not in FACTION_VALUES:
            raise OpError(f"faction must be one of {', '.join(FACTION_VALUES)}, not {faction!r}")
        sel = self._require(selector)
        for k, _ in sel:
            if k == "outcomes":
                raise OpError("outcomes have no faction (the objective that lists them has one)")
            if k == "scenery":
                raise OpError("scenery has no faction")
            if k == "objectives" and faction == "Neutral":
                raise OpError("an objective is for Boscali or Primeva")
        for k, o in sel:
            if k == "objectives":
                o["Faction"] = faction
            else:
                o["faction"] = "" if faction == "Neutral" else faction
        return len(sel)

    def set_field(self, selector, path, value):
        """Set a field (dotted path, e.g. 'startingSpeed' or 'CaptureStrength.Value') on every selected object."""
        sel = self._require(selector)
        for _, o in sel:
            cur = o
            parts = path.split(".")
            for p in parts[:-1]:
                if p not in cur or not isinstance(cur[p], dict):
                    raise OpError(f"{o.get('UniqueName')}: no object at {p!r} in {path!r}")
                cur = cur[p]
            cur[parts[-1]] = value
        return len(sel)

    def set_loadout(self, selector, loadout):
        """loadout: 'armed', 'empty', 'hook' (hook only), 'armed_hook', or a full list of keys. Registry-checked."""
        sel = [(k, o) for k, o in self._require(selector) if k == "aircraft"]
        if not sel:
            raise OpError("the selector matched no aircraft")
        for _, o in sel:
            if isinstance(loadout, str):
                keys = {"armed": (True, False), "empty": (False, False), "hook": (False, True), "armed_hook": (True, True)}.get(loadout)
                if keys is None:
                    raise OpError("loadout must be armed, empty, hook, armed_hook or a list of keys")
                try:
                    lst = mb.loadout_for(o["type"], *keys)
                except KeyError:
                    raise OpError(f"{o['type']} is not an aircraft type in catalog/catalog.json")
            else:
                lst = list(loadout)
            n = vm.station_count(o["type"])
            if len(lst) != n:
                raise OpError(f"{o['UniqueName']} ({o['type']}) has {n} stations; the loadout has {len(lst)} entries")
            bad = [k for k in lst if k and not vm.known_mount(k)]
            if bad:
                raise OpError(f"not mounts in catalog/catalog.json (weapons section): {bad}")
            o["savedLoadout"] = {"Selected": [{"Key": k} for k in lst]}
        return len(sel)

    def translate_all(self, dx=0.0, dz=0.0):
        """Move the whole mission: every unit, airbase point, waypoint and road point."""
        def shift(v):
            if isinstance(v, dict):
                if {"x", "y", "z"} <= set(v) and all(isinstance(v[k], (int, float)) for k in "xyz") and len(v) == 3:
                    v["x"] += dx
                    v["z"] += dz
                else:
                    for e in v.values():
                        shift(e)
            elif isinstance(v, list):
                for e in v:
                    shift(e)
        for k in UNIT_LISTS + ("airbases", "objectives"):
            shift(self.data.get(k, []))
        shift(self.data.get("missionSettings", {}).get("missionRoads", {}))
        shift(self.data.get("missionSettings", {}).get("missionSeaLanes", {}))

    # ---- checking -------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _keys(result):
        return ({("schema", e) for e in result["schema_errors"]} | {("error", f["id"], tuple(f["offenders"] or ())) for f in result["rule_failures"]}
                | {("warning", w["id"], tuple(w["offenders"] or ())) for w in result["rule_warnings"]})

    def baseline(self):
        """Remember the current findings; check() reports what is new compared with this."""
        self._baseline = self._keys(vm.validate(copy.deepcopy(self.data)))
        self._baseline_dangling = len(self.dangling())

    def check(self):
        r = vm.validate(copy.deepcopy(self.data))
        new = self._keys(r) - self._baseline
        return {"ok": r["ok"], "schema_errors": r["schema_errors"], "errors": [f["id"] for f in r["rule_failures"]], "warnings": [w["id"] for w in r["rule_warnings"]],
                "blocking": [n for n in sorted(f"{k[0]}: {k[1]}" for k in new) if n.startswith(("schema", "error"))] + (["dangling references: %d new" % (len(self.dangling()) - self._baseline_dangling)] if len(self.dangling()) > self._baseline_dangling else []),
                "new": sorted(f"{k[0]}: {k[1]}" + (f" [{', '.join(map(str, k[2][:5]))}]" if len(k) > 2 and k[2] else "") for k in new), "dangling": self.dangling(), "result": r}
