"""Compare catalog/catalog.json (and the platoons in registries/faction-use.json) with a local Nuclear Option install.

Maintainer tool. It reads the game's asset files read-only with UnityPy and writes nothing: it reports the
differences. It never runs in CI or in the tests, and it holds no game code: it reads the Encyclopedia asset,
the WeaponInfo and WeaponMount assets and the unit prefabs' components (field values only).

    python tools/extract/catalog_check.py [--game "C:/.../Nuclear Option"] [--all] [--json]

Needs UnityPy: pip install -r requirements-extract.txt (the product does not need it). Run it after a game update:
exit status 0 means only the expected differences were found, 1 that something in the catalog no longer matches.

What it compares
1. Every unit of the Encyclopedia (aircraft, vehicles, ships, buildings, scenery, containers and the pilot, missiles)
   with its catalog entry: name, code, description, value, armour tier, damage tolerance, radar size, mass, sight range,
   size, editor height and event-content flag; an aircraft's top speed, rank and stations (hardpoint sets, options and
   the sets each one precludes, its pylon count); a ground vehicle's on-road top speed; a missile's firing mounts and units.
2. The weapons each unit prefab carries (its WeaponInfo assets by weapon name): range, target altitude and speed limits,
   line of sight, roles, pierce and blast damage, armour-tier effectiveness.
3. Every weapon mount with its catalog entry: name, description, ammo, mass, empty cost, and its WeaponInfo (damage, pK,
   cost per round, armour-tier effectiveness, roles, range, target altitude, speed limit); a radar mount's range is its
   Radar component's maximum range.
4. Coverage: every game unit and mount that is not disabled is in the catalog, nothing else is.
5. The two FactionDefinition assets' convoy platoons with registries/faction-use.json.

Expected differences (reported as a count, listed with --all):
- a mount the game gives no description (the ECM pod, the tail hooks) has one composed from its prefab components;
- scenery has its value only as stats.cost, not cost_musd;
- the game's disabled content is left out of the catalog on purpose.
"""
import argparse
import json
import os
import struct
import sys
import warnings

try:
    import UnityPy
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
except ImportError as e:  # pragma: no cover - maintainer tool
    sys.exit(f"tools/extract/catalog_check.py needs UnityPy ({e}). pip install -r requirements-extract.txt")

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_GAME = r"C:/Program Files (x86)/Steam/steamapps/common/Nuclear Option"
UNITY_VERSION = "6000.3.28f1"   # used only when the game's own files do not say (Game.unity_version)
ENCYCLOPEDIA = ("resources.assets", "Encyclopedia")   # the Encyclopedia MonoBehaviour (file, object name)
# Encyclopedia list -> catalog section (otherUnits splits: the pilot code goes to pilots, the rest are containers)
SECTION = {"aircraft": "aircraft", "vehicles": "groundVehicles", "ships": "ships", "buildings": "buildings", "scenery": "scenery", "otherUnits": "containers", "missiles": "missiles"}
UNIT_STATS = (("armor_tier", "armorTier"), ("damage_tolerance", "damageTolerance"), ("radar_signature", "radarSize"), ("mass", "mass"), ("sight_range_m", "visibleRange"), ("cost", "value"))
MOUNT_INFO = (("pierce_damage", "pierceDamage"), ("blast_damage", "blastDamage"), ("pk", "pK"), ("cost_per_round", "costPerRound"), ("armor_tier_effectiveness", "armorTierEffectiveness"))


def unity_version(data_dir):
    """The engine version the game was built with, from the header of its globalgamemanagers file."""
    try:
        env = UnityPy.load(os.path.join(data_dir, "globalgamemanagers"))
        v = next(iter(env.files.values())).unity_version
        if v and v[0].isdigit():
            return v
    except Exception:
        pass
    return UNITY_VERSION


class Game:
    def __init__(self, game_dir):
        self.data = os.path.join(game_dir, "NuclearOption_Data")
        if not os.path.isdir(self.data):
            sys.exit(f"no NuclearOption_Data under {game_dir}")
        self.unity_version = unity_version(self.data)
        UnityPy.config.FALLBACK_UNITY_VERSION = self.unity_version
        gen = TypeTreeGenerator(self.unity_version)
        gen.load_local_dll_folder(os.path.join(self.data, "Managed"))
        self.env = UnityPy.load(self.data)
        self.env.typetree_generator = gen
        self.files = {}
        for k, v in self.env.files.items():
            self.files[os.path.basename(str(k)).lower()] = v
            for k2, v2 in (getattr(v, "files", None) or {}).items():
                if isinstance(k2, str):
                    self.files[os.path.basename(k2).lower()] = v2
        self._cls, self._tt, self._enc = {}, {}, None

    def obj(self, af, pp):
        """The object a pointer names, or None (no pointer, or a file id this asset file does not list)."""
        if not isinstance(pp, dict) or not pp.get("m_PathID"):
            return None
        fid = pp["m_FileID"]
        if fid == 0:
            f = af
        elif 0 < fid <= len(af.externals):
            f = self.files.get(os.path.basename(af.externals[fid - 1].path).lower())
        else:
            return None
        return f.objects.get(pp["m_PathID"]) if f else None

    def tt(self, o):
        key = (o.assets_file.name, o.path_id)
        if key not in self._tt:
            self._tt[key] = o.read_typetree()
        return self._tt[key]

    def script_name(self, o):
        """Class name of a MonoBehaviour, from its m_Script pointer (FileID, PathID at byte 16 of the raw data)."""
        fid, pid = struct.unpack_from("<iq", o.get_raw_data(), 16)
        key = (o.assets_file.name, fid, pid)
        if key not in self._cls:
            s = self.obj(o.assets_file, {"m_FileID": fid, "m_PathID": pid})
            try:
                self._cls[key] = s.read().m_ClassName if s else "?"
            except Exception:
                self._cls[key] = "?"
        return self._cls[key]

    def encyclopedia(self):
        """The Encyclopedia MonoBehaviour: found by name (its path id changes between game builds)."""
        if self._enc is None:
            f = self.files[ENCYCLOPEDIA[0]]
            for o in f.objects.values():
                if o.type.name == "MonoBehaviour" and o.peek_name() == ENCYCLOPEDIA[1]:
                    t = self.tt(o)
                    if "weaponMounts" in t and "aircraft" in t:
                        self._enc = (o, t)
                        break
            else:
                sys.exit(f"no Encyclopedia MonoBehaviour in {ENCYCLOPEDIA[0]}")
        return self._enc

    def monos(self, go, depth=0, out=None):
        """[(class name, typetree, object)] for every MonoBehaviour under a GameObject (children followed)."""
        out = [] if out is None else out
        for c in self.tt(go)["m_Component"]:
            co = self.obj(go.assets_file, c["component"])
            if co is None:
                continue
            if co.type.name == "MonoBehaviour":
                try:
                    out.append((self.script_name(co), self.tt(co), co))
                except Exception:
                    pass
            elif co.type.name in ("Transform", "RectTransform") and depth < 12:
                for ch in self.tt(co).get("m_Children", []):
                    t = self.obj(co.assets_file, ch)
                    if t is not None:
                        g = self.obj(t.assets_file, self.tt(t)["m_GameObject"])
                        if g is not None:
                            self.monos(g, depth + 1, out)
        return out

    def ident(self, o, pp):
        x = self.obj(o.assets_file, pp)
        return (x.assets_file.name, x.path_id) if x is not None else None


def close(a, b):
    """The catalog's rounding of a game float: equal, within 0.6 %, or the game value rounded to 1-4 decimals or 6 significant digits."""
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or abs(a - b) <= 0.006 * max(1.0, abs(b)) or any(round(b, n) == a for n in (1, 2, 3, 4)) or float(f"{b:.6g}") == a
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return a == b


class Report:
    def __init__(self):
        self.checked, self.diffs, self.expected = 0, [], []

    def eq(self, where, field, have, want, expected=None):
        self.checked += 1
        if not close(have, want):
            (self.expected if expected else self.diffs).append({"where": where, "field": field, "catalog": have, "game": want, **({"why": expected} if expected else {})})

    def missing(self, where, what, expected=None):
        (self.expected if expected else self.diffs).append({"where": where, "field": what, **({"why": expected} if expected else {})})


def check_units(g, E, cat, rep, mount_keys):
    """Encyclopedia units against the catalog's unit, missile and pilot sections. Returns {(file, path id) of a missile prefab: key} for the missile links."""
    enc_o, _ = g.encyclopedia()
    seen = {s: set() for s in set(SECTION.values()) | {"pilots"}}
    missile_prefabs, rows = {}, []
    for lst, section in SECTION.items():
        for pp in E[lst]:
            o = g.obj(enc_o.assets_file, pp)
            if o is None:
                continue
            t = g.tt(o)
            sec = "pilots" if lst == "otherUnits" and t.get("code") == "PILOT" else section
            rows.append((lst, sec, o, t))
            if lst == "missiles" and t.get("unitPrefab", {}).get("m_PathID"):
                missile_prefabs[g.ident(o, t["unitPrefab"])] = t["jsonKey"]
    for lst, sec, o, t in rows:
        key = t["jsonKey"]
        e = cat.get(sec, {}).get(key)
        if t.get("disabled"):
            if e is not None:
                rep.missing(f"{sec}.{key}", "disabled in the game but in the catalog")
            else:
                rep.missing(f"{sec}.{key}", "not in the catalog", "disabled in the game: left out on purpose")
            continue
        if e is None:
            rep.missing(f"{sec}.{key}", "in the game's Encyclopedia but not in the catalog")
            continue
        seen[sec].add(key)
        w, st = f"{sec}.{key}", e.get("stats", {})
        rep.eq(w, "name", e["name"], t.get("unitName") or "")
        rep.eq(w, "game_code", e.get("game_code"), t.get("code"))
        desc = t.get("description") or ""
        rep.eq(w, "summary", e.get("summary"), desc)
        rep.eq(w, "cost_musd", e.get("cost_musd"), t["value"], "scenery keeps its value as stats.cost only" if sec == "scenery" and "cost_musd" not in e else None)
        for f, gf in UNIT_STATS:
            if f in st:
                rep.eq(w, "stats." + f, st[f], t[gf])
        if "armor_tier" in e:
            rep.eq(w, "armor_tier", e["armor_tier"], t["armorTier"])
        if "sight_range_km" in e:
            rep.eq(w, "sight_range_km", e["sight_range_km"], t["visibleRange"] / 1000)
        if "size_m" in st:
            rep.eq(w, "stats.size_m", st["size_m"], [round(t["length"], 1), round(t["width"], 1), round(t["height"], 1)])
        if "editor_height_m" in st:
            rep.eq(w, "stats.editor_height_m", st["editor_height_m"], [t["minEditorHeight"], t["maxEditorHeight"]])
        rep.eq(w, "flags.event_content", (e.get("flags") or {}).get("event_content"), bool(t.get("isEventContent")))
        prefab = g.obj(o.assets_file, t.get("unitPrefab")) if t.get("unitPrefab", {}).get("m_PathID") else None
        monos = g.monos(prefab) if prefab is not None else []
        if lst == "aircraft":
            check_aircraft(g, o, t, e, monos, rep, mount_keys)
        if lst == "vehicles":
            gv = next((x for n, x, _ in monos if n == "GroundVehicle"), None)
            if gv is not None and "top_speed_kmh" in st:
                rep.eq(w, "stats.top_speed_kmh", st["top_speed_kmh"], gv.get("topSpeedOnroad"))
        if lst in ("aircraft", "vehicles", "ships", "buildings"):
            check_unit_weapons(g, w, st, monos, rep)
    for sec, keys in seen.items():
        for key in set(cat.get(sec, {})) - keys:
            rep.missing(f"{sec}.{key}", "in the catalog but not a unit of the game's Encyclopedia")
    return missile_prefabs


def check_aircraft(g, o, t, e, monos, rep, mount_keys):
    w, st = f"aircraft.{t['jsonKey']}", e.get("stats", {})
    rep.eq(w, "speed_kmh", e.get("speed_kmh"), t["aircraftInfo"]["maxSpeed"])
    ap = g.obj(o.assets_file, t.get("aircraftParameters"))
    if ap is not None and "rank_required" in st:
        rep.eq(w, "stats.rank_required", st["rank_required"], g.tt(ap).get("rankRequired"))
        rep.eq(w, "rank", e.get("rank"), g.tt(ap).get("rankRequired"))
    for name, x, co in monos:
        if name != "WeaponManager":
            continue
        sets = x.get("hardpointSets", [])
        have = st.get("stations", [])
        rep.eq(w, "stations (count)", len(have), len(sets))
        for i, (hs, s) in enumerate(zip(sets, have)):
            opts = []
            for wo in hs.get("weaponOptions", []):
                mo = g.obj(co.assets_file, wo)
                k = g.tt(mo)["jsonKey"] if mo is not None else ""
                if k == "" or k in mount_keys:   # a disabled mount is left out of the catalog, and so of the station's options
                    opts.append(k)
            rep.eq(w, f"stations[{i}].name", s.get("name"), hs.get("name"))
            rep.eq(w, f"stations[{i}].options", s.get("options"), opts)
            rep.eq(w, f"stations[{i}].excludes", s.get("excludes"), list(hs.get("precludingHardpointSets") or []))
            rep.eq(w, f"stations[{i}].pylons", s.get("pylons"), len(hs.get("hardpoints") or []))   # written by tools/extract/pylons.py
        break


def check_unit_weapons(g, where, st, monos, rep):
    """The unit's stats.weapons against the WeaponInfo assets its prefab components point at (by weapon name)."""
    infos = {}
    for name, x, co in monos:
        for k, v in x.items():
            if k in ("info", "weaponInfo") and isinstance(v, dict) and v.get("m_PathID"):
                wi = g.obj(co.assets_file, v)
                if wi is not None and wi.type.name == "MonoBehaviour":
                    wt = g.tt(wi)
                    if "weaponName" in wt:
                        infos.setdefault(wt["weaponName"], wt)
    for wpn in st.get("weapons") or []:
        n, wt = wpn["name"], infos.get(wpn["name"])
        w = f"{where}.weapons[{n}]"
        if wt is None:
            rep.missing(w, "no WeaponInfo of this name on the unit's prefab")
            continue
        tr = wt.get("targetRequirements") or {}
        if "range_m" in wpn:
            rep.eq(w, "range_m", wpn["range_m"], [tr.get("minRange"), tr.get("maxRange")])
        if "target_altitude_m" in wpn:
            rep.eq(w, "target_altitude_m", wpn["target_altitude_m"], [tr.get("minAltitude"), tr.get("maxAltitude")])
        if "target_max_speed_ms" in wpn:
            rep.eq(w, "target_max_speed_ms", wpn["target_max_speed_ms"], tr.get("maxSpeed"))
        if "line_of_sight" in wpn:
            rep.eq(w, "line_of_sight", wpn["line_of_sight"], bool(tr.get("lineOfSight")))
        for r, v in (wpn.get("roles") or {}).items():
            rep.eq(w, "roles." + r, v, (wt.get("effectiveness") or {}).get(r))
        for f, gf in (("pierce_damage", "pierceDamage"), ("blast_damage", "blastDamage"), ("armor_tier_effectiveness", "armorTierEffectiveness")):
            if f in wpn:
                rep.eq(w, f, wpn[f], wt.get(gf))


def check_mounts(g, E, cat, rep):
    """Encyclopedia weapon mounts against the catalog's weapons section. Returns ({mount key: missile prefab id}, the catalog's mount keys present in the game)."""
    enc_o, _ = g.encyclopedia()
    fires, seen = {}, set()
    for pp in E["weaponMounts"]:
        o = g.obj(enc_o.assets_file, pp)
        if o is None:
            continue
        m = g.tt(o)
        key = m["jsonKey"]
        e = cat["weapons"].get(key)
        if m.get("disabled"):
            if e is not None:
                rep.missing(f"weapons.{key}", "disabled in the game but in the catalog")
            else:
                rep.missing(f"weapons.{key}", "not in the catalog", "disabled in the game: left out on purpose")
            continue
        if e is None:
            rep.missing(f"weapons.{key}", "in the game's Encyclopedia but not in the catalog")
            continue
        seen.add(key)
        w, st = f"weapons.{key}", e.get("stats", {})
        wi = g.obj(o.assets_file, m.get("info")) if m.get("info", {}).get("m_PathID") else None
        i = g.tt(wi) if wi is not None else {}
        if i.get("weaponPrefab", {}).get("m_PathID"):
            fires[key] = g.ident(wi, i["weaponPrefab"])
        rep.eq(w, "name", e["name"], m.get("mountName"))
        desc = i.get("description") or ""
        rep.eq(w, "summary", e.get("summary"), desc, "the game gives no description; the catalog's is composed from the prefab's components" if not desc.strip() else None)
        rep.eq(w, "stats.ammo", st.get("ammo"), m.get("ammo"))
        rep.eq(w, "stats.mass", st.get("mass"), m.get("mass"))
        rep.eq(w, "stats.empty_cost", st.get("empty_cost"), m.get("emptyCost"))
        rep.eq(w, "flags.event_content", (e.get("flags") or {}).get("event_content"), bool(m.get("isEventContent")))
        for f, gf in MOUNT_INFO:
            if f in st:
                rep.eq(w, "stats." + f, st[f], i.get(gf))
        for r, v in (st.get("roles") or {}).items():
            rep.eq(w, "stats.roles." + r, v, (i.get("effectiveness") or {}).get(r))
        tr = i.get("targetRequirements") or {}
        if "range_m" in st:
            radar = None
            if "radar" in (e.get("game_flags") or []):
                pre = g.obj(o.assets_file, m.get("prefab")) if m.get("prefab", {}).get("m_PathID") else None
                radar = next((x.get("RadarParameters", {}).get("maxRange") for n, x, _ in (g.monos(pre) if pre is not None else []) if n == "Radar"), None)
            rep.eq(w, "stats.range_m", st["range_m"], [0.0, radar] if radar is not None else [tr.get("minRange"), tr.get("maxRange")])
        if "target_altitude_m" in st and tr:
            rep.eq(w, "stats.target_altitude_m", st["target_altitude_m"], [tr.get("minAltitude"), tr.get("maxAltitude")])
        if "target_max_speed_ms" in st and tr:
            rep.eq(w, "stats.target_max_speed_ms", st["target_max_speed_ms"], tr.get("maxSpeed"))
    for key in set(cat["weapons"]) - seen:
        rep.missing(f"weapons.{key}", "in the catalog but not a mount of the game's Encyclopedia")
    return fires, seen


def check_missile_links(g, E, cat, rep, missile_prefabs, mount_fires):
    """Each missile's use.fired_by against the mounts and unit weapons whose WeaponInfo fires its prefab."""
    enc_o, _ = g.encyclopedia()
    mounts, units = {}, {}
    for mk, pid in mount_fires.items():
        k = missile_prefabs.get(pid)
        if k:
            mounts.setdefault(k, []).append(mk)
    for lst, sec in (("vehicles", "groundVehicles"), ("ships", "ships"), ("buildings", "buildings")):
        for pp in E[lst]:
            o = g.obj(enc_o.assets_file, pp)
            t = g.tt(o) if o is not None else {}
            if t.get("jsonKey") not in cat[sec] or not t.get("unitPrefab", {}).get("m_PathID"):
                continue
            for name, x, co in g.monos(g.obj(o.assets_file, t["unitPrefab"])):
                for f, v in x.items():
                    if f in ("info", "weaponInfo") and isinstance(v, dict) and v.get("m_PathID"):
                        wi = g.obj(co.assets_file, v)
                        wt = g.tt(wi) if wi is not None and wi.type.name == "MonoBehaviour" else {}
                        k = missile_prefabs.get(g.ident(wi, wt["weaponPrefab"])) if wt.get("weaponPrefab", {}).get("m_PathID") else None
                        if k and t["jsonKey"] not in units.setdefault(k, []):
                            units[k].append(t["jsonKey"])
    for key, e in cat.get("missiles", {}).items():
        fb = (e.get("use") or {}).get("fired_by") or {}
        rep.eq(f"missiles.{key}", "use.fired_by.mounts", sorted(fb.get("mounts", [])), sorted(mounts.get(key, [])))
        rep.eq(f"missiles.{key}", "use.fired_by.units", sorted(fb.get("units", [])), sorted(units.get(key, [])))


def check_platoons(g, E, rep):
    enc_o, _ = g.encyclopedia()
    with open(os.path.join(ROOT, "registries", "faction-use.json"), encoding="utf-8") as f:
        reg = json.load(f)["platoons"]
    for pp in E["factions"]:
        o = g.obj(enc_o.assets_file, pp)
        t = g.tt(o)
        name = t["factionName"]
        game = [{"name": c["Name"], "units": {g.tt(g.obj(o.assets_file, x["Type"]))["jsonKey"]: x["Count"] for x in c["Constituents"]}} for c in t.get("convoyGroups", [])]
        rep.eq(f"faction-use.platoons.{name}", "platoons", reg.get(name), game)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=DEFAULT_GAME, help="the game's install folder (read only)")
    ap.add_argument("--all", action="store_true", help="also list the expected differences one by one")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        cat = json.load(f)
    g = Game(args.game)
    _, E = g.encyclopedia()
    rep = Report()
    mount_fires, mount_keys = check_mounts(g, E, cat, rep)
    missile_prefabs = check_units(g, E, cat, rep, mount_keys)
    check_missile_links(g, E, cat, rep, missile_prefabs, mount_fires)
    check_platoons(g, E, rep)
    why = {}
    for d in rep.expected:
        why[d["why"]] = why.get(d["why"], 0) + 1
    if args.json:
        print(json.dumps({"checked": rep.checked, "differences": rep.diffs, "expected": rep.expected if args.all else why}, indent=1, ensure_ascii=False, default=str))
    else:
        print(f"catalog_check: {rep.checked} values compared; {len(rep.diffs)} unexpected difference(s); {len(rep.expected)} expected")
        for reason, n in why.items():
            print(f"  expected ({n}): {reason}")
            if args.all:
                for d in rep.expected:
                    if d["why"] == reason:
                        print(f"    {d['where']}: {d['field']}")
        for d in rep.diffs:
            print(f"  DIFFERENT {d['where']} {d['field']}" + (f": catalog {json.dumps(d.get('catalog'), ensure_ascii=False)[:200]}, game {json.dumps(d.get('game'), ensure_ascii=False, default=str)[:200]}" if "catalog" in d else ""))
    return 1 if rep.diffs else 0


if __name__ == "__main__":
    sys.exit(main())
