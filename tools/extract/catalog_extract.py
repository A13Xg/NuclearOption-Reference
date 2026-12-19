"""Build catalog/catalog.json's unit, mount, missile and pilot entries from a local Nuclear Option install.

Maintainer tool, run after a game update (never in CI or the tests). It reads the game's asset files read-only with
UnityPy (the reader of tools/extract/catalog_check.py) and holds no game code: it reads field values only.

    python tools/extract/catalog_extract.py [--game DIR] [--snapshot FILE] [--compare] [--write] [--json]

Two layers: `read_snapshot` walks the game (the Encyclopedia's lists, each unit's and mount's prefab components and
the data assets they point at) into a plain dict, which `--snapshot FILE` caches (keep the file outside the
repository: it is game data); `build` turns a snapshot into catalog sections, a pure function.

--compare (the default) prints, field by field, how the built entries differ from the catalog's;
--write replaces the catalog's aircraft, groundVehicles, ships, containers, buildings, scenery, missiles, pilots
and weapons sections and its counts with the built ones. Airbases come from the maps (tools/extract/places.py and
registries/airbases.json) and are kept as they are.

What it writes follows the catalog's rules: only values the game's files give; a field the game does not give is
left out (no placeholder); the game's disabled content is left out entirely. Each entry's composed `description`
line restates the values beside it.
"""
import argparse
import gzip
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CATALOG = os.path.join(ROOT, "catalog", "catalog.json")

# Encyclopedia list -> catalog section (otherUnits splits: the pilot goes to pilots, the rest are containers)
SECTION = {"aircraft": "aircraft", "vehicles": "groundVehicles", "ships": "ships", "buildings": "buildings",
           "scenery": "scenery", "otherUnits": "containers", "missiles": "missiles"}
UNIT_SECTIONS = ("aircraft", "groundVehicles", "ships", "containers", "buildings", "scenery", "missiles", "pilots")
COUNT_KEY = {"aircraft": "aircraft", "groundVehicles": "vehicle", "ships": "ship", "containers": "container",
             "buildings": "building", "scenery": "scenery", "missiles": "missile", "pilots": "pilot", "weapons": "mount"}
SPEC_KIND = {"aircraft": "aircraft", "groundVehicles": "vehicle", "ships": "ship", "containers": "container",
             "buildings": "building", "scenery": "scenery"}
MISSION_LIST = {"aircraft": "aircraft", "groundVehicles": "vehicles", "ships": "ships", "containers": "containers",
                "buildings": "buildings", "scenery": "scenery", "missiles": "missiles", "pilots": "pilots"}
# the game's class enums (ShipType, VehicleType, BuildingType), in their declared order
SHIP_TYPES = ["CV", "LHA", "LFD", "DDG", "FFG", "FFL", "LC", "PB"]
VEHICLE_TYPES = ["TRUCK", "UGV", "LCV", "AFV", "MBT", "ART", "AAA", "IR_SAM", "R_SAM", "RDR"]
BUILDING_TYPES = ["CIV", "FAC", "RDR", "DEP", "HGR", "DEF", "AMMO"]
ROLES = ("antiSurface", "antiAir", "antiMissile", "antiRadar")
# WeaponInfo flags, then mount flags, as the catalog's game_flags (the order they are listed in)
INFO_FLAGS = ("laserGuided", "missile", "bomb", "glideBomb", "gun", "nuclear", "overHorizon", "strategic", "energy",
              "jammer", "troops", "cargo", "mountedUnit", "sling", "jato")
NO_RANGE_FLAGS = {"cargo", "troops", "sling", "mountedUnit"}   # a load, not a weapon: the catalog gives it no envelope
MOUNT_FLAGS = (("turret", "turret"), ("radar", "radar"), ("tailHook", "tailHook"), ("slingloadHook", "slingloadHook"),
               ("countermeasure", "countermeasure"))
SEEKERS = ("IRSeeker", "ARHSeeker", "ARMSeeker", "SARHSeeker", "LaserSeeker", "OpticalSeekerCruiseMissile",
           "OpticalSeekerBomb", "OpticalSeeker", "BallisticMissileGuidance", "TVSeeker")
UNIT_WEAPON_KIND = {"Gun": "gun", "MissileLauncher": "launcher", "Laser": "laser", "RotaryLauncher": "launcher",
                    "BombBay": "launcher", "VLSLauncher": "launcher"}
SERVICES = (("Rearmer", "rearmer", ("Range", "Capacity", "singleUse")), ("Refueler", "refueler", ("range", "singleUse")),
            ("UnitStorage", "unit_storage", ("MassLimit", "dimensions")), ("WarheadStorage", "warhead_storage", ("number",)))


# ---------------------------------------------------------------- numbers

def f32(x):
    """A float the game stores as float32, written with the fewest digits that read back as the same float32."""
    if isinstance(x, bool) or not isinstance(x, float):
        return x
    try:
        want = struct.pack("<f", x)
    except (OverflowError, struct.error):
        return x
    for n in range(1, 10):
        y = float(f"{x:.{n}g}")
        if struct.pack("<f", y) == want:
            return y
    return x


def num(x):
    """A game float as the catalog stores it (always a float: 31.0, not 31)."""
    return float(f32(float(x)))


def txt(x):
    """A number for a description line: whole numbers bare, others with their own digits."""
    v = num(x)
    return str(int(v)) if v == int(v) else f"{v:g}"


# ---------------------------------------------------------------- reading the game

def read_snapshot(game_dir):
    """Walk the game's Encyclopedia into a plain dict: per list, each entry's fields, its prefab's components (all
    MonoBehaviours under it) and the data assets (ScriptableObjects) their pointers name, keyed "file:path id"."""
    sys.path.insert(0, HERE)
    import catalog_check   # the shared UnityPy reader (needs requirements-extract.txt)
    g = catalog_check.Game(game_dir)
    enc_o, E = g.encyclopedia()
    SO = {}

    def pid(o):
        return f"{o.assets_file.name}:{o.path_id}"

    def walk(af, v, depth):
        if depth > 3:
            return v
        if isinstance(v, dict):
            if set(v) == {"m_FileID", "m_PathID"}:
                if not v["m_PathID"]:
                    return None
                o = g.obj(af, v)
                if o is None:
                    return {"ref": "?"}
                if o.type.name != "MonoBehaviour":
                    return {"ref": pid(o), "type": o.type.name}
                k = pid(o)
                if k not in SO:
                    SO[k] = None
                    try:
                        t = g.tt(o)
                        if (t.get("m_GameObject") or {}).get("m_PathID"):
                            SO[k] = {"script": g.script_name(o), "component": True}
                        else:
                            SO[k] = {"script": g.script_name(o), "tt": walk(o.assets_file, t, depth + 1)}
                    except Exception as e:  # pragma: no cover - a type tree the generator cannot read
                        SO[k] = {"error": str(e)}
                return {"ref": k}
            return {kk: walk(af, vv, depth) for kk, vv in v.items()}
        if isinstance(v, list):
            if len(v) > 300 and all(isinstance(x, (int, float)) for x in v[:50]):
                return v[:5]
            return [walk(af, x, depth) for x in v]
        return v

    def prefab(o, pp):
        pre = g.obj(o.assets_file, pp) if isinstance(pp, dict) else None
        if pre is None:
            return None
        return {"id": pid(pre), "monos": [{"script": n, "id": pid(co), "tt": walk(co.assets_file, t, 0)} for n, t, co in g.monos(pre)]}

    snap = {"unity_version": g.unity_version, "lists": {}, "SO": SO}
    for lst, ptrs in E.items():
        if not isinstance(ptrs, list):
            continue
        rows = []
        for pp in ptrs:
            o = g.obj(enc_o.assets_file, pp)
            if o is None:
                continue
            t = g.tt(o)
            row = {"id": pid(o), "script": g.script_name(o), "tt": walk(o.assets_file, t, 0)}
            for f in ("unitPrefab", "prefab"):
                if f in t:
                    row[f + "_dump"] = prefab(o, t[f])
            if lst == "weaponMounts" and (t.get("info") or {}).get("m_PathID"):
                wi = g.obj(o.assets_file, t["info"])
                it = g.tt(wi) if wi is not None else {}
                if (it.get("weaponPrefab") or {}).get("m_PathID"):
                    row["weaponPrefab_dump"] = prefab(wi, it["weaponPrefab"])
            rows.append(row)
        snap["lists"][lst] = rows
    return snap


# ---------------------------------------------------------------- building entries

class Builder:
    def __init__(self, snap):
        self.snap, self.SO = snap, snap["SO"]
        self.lists = snap["lists"]

    def so(self, ref):
        """The data asset a dumped pointer names ({"ref": id}), as its fields, or {}."""
        if isinstance(ref, dict) and ref.get("ref") in self.SO and self.SO[ref["ref"]]:
            return self.SO[ref["ref"]].get("tt") or {}
        return {}

    @staticmethod
    def monos(row, f="unitPrefab_dump"):
        return (row.get(f) or {}).get("monos") or []

    # ---- weapon mounts

    def mounts(self):
        out, prefab_of = {}, {}
        for row in self.lists.get("weaponMounts", []):
            m = row["tt"]
            if m.get("disabled"):
                continue
            info = self.so(m.get("info"))
            key = m["jsonKey"]
            out[key] = self.mount_entry(m, info, row)
            wp = (row.get("weaponPrefab_dump") or {}).get("id")
            if wp:
                prefab_of[key] = wp
        return out, prefab_of

    def seeker(self, row):
        names = [x["script"] for x in self.monos(row, "weaponPrefab_dump")]
        return next((s for s in SEEKERS if s in names), None)

    def mount_entry(self, m, info, row):
        flags = [f for f in INFO_FLAGS if info.get(f)] + [name for f, name in MOUNT_FLAGS if m.get(f)]
        tr = info.get("targetRequirements") or {}
        e = {"name": m.get("mountName") or m["jsonKey"], "game_flags": flags}
        sk = self.seeker(row)
        if sk:
            e["seeker"] = sk
        rng = None
        if m.get("radar"):
            radar = next((x["tt"].get("RadarParameters", {}).get("maxRange") for x in self.monos(row, "prefab_dump") if x["script"] == "Radar"), None)
            if radar is not None:
                rng = [0.0, num(radar)]
        elif tr and tr.get("maxRange") and not NO_RANGE_FLAGS & set(flags):
            rng = [num(tr.get("minRange", 0.0)), num(tr["maxRange"])]
        if rng:
            e["range_km"] = [num(r / 1000) for r in rng]
        e["summary"] = info.get("description") if (info.get("description") or "").strip() else self.composed_summary(m, row)
        st = {"ammo": m.get("ammo"), "mass": num(m.get("mass", 0.0)), "empty_cost": num(m.get("emptyCost", 0.0))}
        if rng:
            st["range_m"] = [float(r) for r in rng]
            if tr and not m.get("radar"):
                st["target_altitude_m"] = [num(tr.get("minAltitude", 0.0)), num(tr.get("maxAltitude", 0.0))]
        if info:
            st["roles"] = {r: round(float((info.get("effectiveness") or {}).get(r, 0.0)), 2) for r in ROLES}
            st["pierce_damage"] = num(info.get("pierceDamage", 0.0))
            st["blast_damage"] = num(info.get("blastDamage", 0.0))
            st["pk"] = num(info.get("pK", 0.0))
            st["cost_per_round"] = round(float(info.get("costPerRound", 0.0)), 4)
            st["needs_ir_signature"] = bool(tr.get("minIR"))
            st["needs_radar_signature"] = bool(tr.get("minRadar"))
            st["armor_tier_effectiveness"] = num(info.get("armorTierEffectiveness", 0.0))
            st["target_max_speed_ms"] = num(tr.get("maxSpeed", 0.0))
        e["description"] = ""
        e["stats"] = floats(st)
        e["flags"] = {"event_content": bool(m.get("isEventContent"))}
        e["reference"] = {}
        if m.get("isEventContent"):
            e["status"] = "Event"
        return e

    def composed_summary(self, m, row):
        """A mount the game gives no description (the ECM pod, the tail hooks): composed from its prefab components."""
        names = sorted({x["script"] for x in self.monos(row, "prefab_dump")})
        return f"{m.get('mountName') or m['jsonKey']}: " + ", ".join(names) if names else ""

    # ---- units

    def units(self, mount_keys):
        out = {s: {} for s in UNIT_SECTIONS}
        for lst, section in SECTION.items():
            for row in self.lists.get(lst, []):
                t = row["tt"]
                if t.get("disabled"):
                    continue
                sec = "pilots" if lst == "otherUnits" and t.get("code") == "PILOT" else section
                out[sec][t["jsonKey"]] = self.unit_entry(lst, sec, t, row, mount_keys)
        return out

    def unit_entry(self, lst, sec, t, row, mount_keys):
        monos = self.monos(row)
        e = {"name": t.get("unitName") or ""}
        gt = self.game_type(lst, t)
        if gt:
            e["game_type"] = gt
        e["game_code"] = t.get("code")
        if sec != "scenery":
            e["cost_musd"] = num(t["value"])
        ap = self.so(t.get("aircraftParameters")) if lst == "aircraft" else {}
        if lst == "aircraft":
            e["rank"] = ap.get("rankRequired")
        if lst == "ships":
            e["airbase"] = any(x["script"] == "Airbase" for x in monos)
        if sec not in ("aircraft", "scenery"):
            e["armor_tier"] = num(t["armorTier"])
        speed = self.top_speed(lst, t, monos)
        if sec in ("aircraft", "groundVehicles", "ships"):
            e["speed_kmh"] = speed
            e["sight_range_km"] = num(t["visibleRange"] / 1000)
        e["summary"] = t.get("description") or ""
        e["description"] = ""
        st = {"armor_tier": num(t["armorTier"]), "damage_tolerance": num(t["damageTolerance"]),
              "sight_range_m": num(t["visibleRange"]), "radar_signature": num(t["radarSize"]), "cost": round(float(t["value"]), 2) if sec == "scenery" else num(t["value"]),
              "mass": round(float(t["mass"]), 1) if lst == "aircraft" else num(t["mass"]), "size_m": [round(t["length"], 1), round(t["width"], 1), round(t["height"], 1)]}
        if speed is not None and sec in ("aircraft", "groundVehicles", "ships"):
            st["top_speed_kmh"] = speed
        if lst == "aircraft":
            st["rank_required"] = ap.get("rankRequired")
        st["editor_height_m"] = [num(t["minEditorHeight"]), num(t["maxEditorHeight"])]
        weapons = self.unit_weapons(monos) if lst in ("aircraft", "vehicles", "ships", "buildings") else []
        if weapons:
            st["weapons"] = weapons
        if lst == "aircraft":
            self.aircraft_stats(st, t, ap, monos, mount_keys)
        services = self.services(monos)
        if services:
            st["services"] = services
        e["stats"] = floats(st)
        e["flags"] = {"event_content": bool(t.get("isEventContent"))}
        e["reference"] = {}
        if t.get("isEventContent") and sec == "aircraft":
            e["status"] = "Event"
        return e

    @staticmethod
    def game_type(lst, t):
        for field, names, l in (("shipType", SHIP_TYPES, "ships"), ("vehicleType", VEHICLE_TYPES, "vehicles"), ("buildingType", BUILDING_TYPES, "buildings")):
            if lst == l and isinstance(t.get(field), int) and 0 <= t[field] < len(names):
                return names[t[field]]
        return None

    def top_speed(self, lst, t, monos):
        if lst == "aircraft":
            return num((t.get("aircraftInfo") or {}).get("maxSpeed", 0.0))
        if lst == "vehicles":
            gv = next((x["tt"] for x in monos if x["script"] == "GroundVehicle"), None)
            return num(gv["topSpeedOnroad"]) if gv and "topSpeedOnroad" in gv else None
        if lst == "ships":
            si = t.get("shipInfo") or {}
            return num(si["topSpeed"]) if "topSpeed" in si else None
        return None

    def unit_weapons(self, monos):
        """What the unit shoots: one row per weapon name, its components counted and their rounds summed."""
        rows = {}
        for x in monos:
            kind = UNIT_WEAPON_KIND.get(x["script"])
            info = self.so(x["tt"].get("info")) if kind else {}
            if not info or not info.get("weaponName"):
                continue
            name = info["weaponName"]
            w = x["tt"]
            if kind == "gun":
                rounds = int(w.get("magazineCapacity", 0)) * (int(w.get("magazines", 0)) + 1)
            elif kind == "launcher":
                rounds = int(w.get("ammo", 0))
            else:
                rounds = None
            r = rows.get(name)
            if r is None:
                tr = info.get("targetRequirements") or {}
                rows[name] = r = {"name": name, "kind": kind, "count": 0, "rounds": rounds if rounds is None else 0,
                                  "range_m": [num(tr.get("minRange", 0.0)), num(tr.get("maxRange", 0.0))],
                                  "target_altitude_m": [num(tr.get("minAltitude", 0.0)), num(tr.get("maxAltitude", 0.0))],
                                  "target_max_speed_ms": num(tr.get("maxSpeed", 0.0)), "line_of_sight": bool(tr.get("lineOfSight")),
                                  "roles": {k: num((info.get("effectiveness") or {}).get(k, 0.0)) for k in ROLES},
                                  "pierce_damage": num(info.get("pierceDamage", 0.0)), "blast_damage": num(info.get("blastDamage", 0.0)),
                                  "armor_tier_effectiveness": num(info.get("armorTierEffectiveness", 0.0))}
            r["count"] += 1
            if rounds is not None:
                r["rounds"] = (r["rounds"] or 0) + rounds
        return [rows[k] for k in sorted(rows)]

    def services(self, monos):
        out = {}
        for script, name, fields in SERVICES:
            for x in monos:
                if x["script"] == script:
                    out.setdefault(name, []).append({f: x["tt"].get(f) for f in fields})
        return out

    def aircraft_stats(self, st, t, ap, monos, mount_keys):
        wm = next((x["tt"] for x in monos if x["script"] == "WeaponManager"), None)
        stations = []
        for i, hs in enumerate((wm or {}).get("hardpointSets") or []):
            opts = []
            for j, wo in enumerate(hs.get("weaponOptions") or []):
                k = (self.mount_row(wo) or {}).get("jsonKey", "")
                if (j == 0 and k == "") or k in mount_keys:   # the leading empty option, then each enabled mount
                    opts.append(k)
            s = {"index": i, "name": hs.get("name"), "options": opts,
                 "excludes": list(hs.get("precludingHardpointSets") or []), "pylons": len(hs.get("hardpoints") or [])}
            dims, mass = hs.get("dimensions") or {}, hs.get("massLimit") or 0.0
            if mass and any(dims.get(a) for a in ("x", "y", "z")):
                s["cargo_bay"] = {"width_m": num(dims["x"]), "height_m": num(dims["y"]), "length_m": num(dims["z"]), "mass_kg": num(mass)}
            stations.append(s)
        st["stations"] = stations
        st["vertical_landing"] = bool(ap.get("verticalLanding"))
        st["rotorcraft"] = any(x["script"] in ("RotorShaft", "SwashRotor") for x in monos)
        st["fuel_kg"] = round(sum(x["tt"].get("fuelCapacity", 0.0) for x in monos if x["script"] == "FuelTank"), 1)
        fl = [x["tt"].get("ammo") for x in monos if x["script"] == "FlareEjector"]
        if fl:
            st["flares"] = sum(fl)
        radar = [x["tt"].get("RadarParameters", {}).get("maxRange") for x in monos if x["script"] == "Radar"]
        radar = [r for r in radar if r]
        if radar:
            st["radar_range_m"] = num(max(radar))

    def mount_row(self, ptr):
        """A station option's mount fields, from the Encyclopedia's mounts by its dumped id."""
        if not isinstance(ptr, dict):
            return None
        if not hasattr(self, "_mount_by_id"):
            self._mount_by_id = {r["id"]: r["tt"] for r in self.lists.get("weaponMounts", [])}
        return self._mount_by_id.get(ptr.get("ref"))


def floats(v):
    """Numbers inside stats as the catalog writes them: floats stay floats (1.0), ints stay ints."""
    if isinstance(v, dict):
        return {k: floats(x) for k, x in v.items()}
    if isinstance(v, list):
        return [floats(x) for x in v]
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if isinstance(v, int):
        return v
    return float(f32(v))


def build(snap, old=None):
    """Catalog sections built from a snapshot: {section: {key: entry}}, with the composed fields (description, use,
    the links between mounts, aircraft and missiles) filled in. `old` is the current catalog: a mount the game gives no
    description keeps the summary composed for it there."""
    b = Builder(snap)
    mounts, prefab_of = b.mounts()
    out = b.units(set(mounts))
    out["weapons"] = mounts
    compose(out, b, prefab_of, old or {})
    return out


BEST = (("antiAir", "air targets"), ("antiSurface", "surface targets"), ("antiMissile", "missiles"), ("antiRadar", "radar emitters"))


def best_against(roles):
    top = max(roles.values() or [0])
    return [w for r, w in BEST if roles.get(r, 0) >= 0.5 and roles.get(r, 0) >= top - 0.1]


def km(m):
    return txt(m / 1000)


def mount_description(e, label):
    st, parts = e["stats"], [f"{e['name']}: {label}."]
    if e.get("seeker"):
        parts.append(f"Seeker: {e['seeker']}.")
    if e.get("range_km"):
        parts.append(f"Range {txt(e['range_km'][0])}-{txt(e['range_km'][1])} km.")
    alt = st.get("target_altitude_m")
    if alt and alt[1] < 100000:
        parts.append(f"Targets below {txt(alt[1])} m.")
    best = best_against(st.get("roles") or {})
    if best:
        parts.append("Best against " + ", ".join(best) + ".")
    if st.get("pierce_damage") or st.get("blast_damage"):
        parts.append(f"Pierce {txt(st.get('pierce_damage', 0))}, blast {txt(st.get('blast_damage', 0))}.")
    if (st.get("ammo") or 0) > 1 and not {"cargo", "troops", "sling", "slingloadHook", "mountedUnit"} & set(e.get("game_flags") or ()):
        parts.append(f"Rounds: {st['ammo']}.")
    if e.get("status") == "Event":
        parts.append("Needs event content.")
    return " ".join(parts)


def weapons_text(ws):
    return ", ".join((f"{w['count']}x " if w["count"] > 1 else "") + w["name"] + (f" ({w['rounds']} rounds)" if w.get("rounds") is not None else "") for w in ws)


def unit_description(sec, e):
    st = e["stats"]
    head = e.get("game_type") or e.get("game_code")
    if sec == "scenery":
        return f"{e['name']}: {head}. "
    parts = [f"{e['name'].strip()}: {head}.", f"${txt(e['cost_musd'])}m."]
    if sec == "missiles":
        if st.get("mass"):
            parts.append(f"Mass {txt(st['mass'])} kg.")
        fb = e["use"]["fired_by"]
        if fb["mounts"]:
            parts.append("Fired from mounts: " + ", ".join(fb["mounts"]) + ".")
        if fb["units"]:
            parts.append("Fired by units: " + ", ".join(fb["units"]) + ".")
        if e["flags"]["event_content"]:
            parts.append("Needs event content.")
        return " ".join(parts)
    if sec == "pilots":
        return " ".join(parts)
    parts.append(f"Armor tier {txt(e['armor_tier'])}.")
    if sec in ("groundVehicles", "ships"):
        parts.append(f"Sees {txt(e['sight_range_km'])} km.")
    if st.get("weapons"):
        parts.append("Weapons: " + weapons_text(st["weapons"]) + ".")
    if sec in ("groundVehicles", "ships") and e.get("speed_kmh") is not None:
        parts.append(f"Speed {txt(e['speed_kmh'])} km/h.")
        if not e["speed_kmh"]:
            parts.append("Stationary.")
    sv = st.get("services") or {}
    if sv.get("rearmer"):
        parts.append("Rearms units nearby.")
    if sv.get("refueler"):
        parts.append("Refuels units nearby.")
    if e.get("airbase"):
        parts.append("Registers as an airbase of its faction.")
    return " ".join(parts)


def aircraft_description(e, mounts, label):
    st = e["stats"]
    event = e.get("status") == "Event"   # an event aircraft lists nothing it carries; the others list every mount
    opts = [mounts[k] for s in st["stations"] for k in s["options"] if k in mounts and not event]
    labels = sorted({label(m) for m in opts} - {"Other"})
    radar = f"onboard radar {km(st['radar_range_m'])} km" if st.get("radar_range_m") else "no onboard radar"
    parts = [f"{e['name']}: {e['game_code']}.", f"${txt(e['cost_musd'])}m, rank {e['rank']}.",
             f"Max speed {txt(e['speed_kmh'])} km/h, {radar}, RCS {txt(st['radar_signature'])}.", f"Sees {txt(e['sight_range_km'])} km."]
    if labels:
        parts.append("Carries: " + ", ".join(labels) + ".")
    if "Nuclear bomb" in labels:
        parts.append("Nuclear weapons available.")
    lr = st.get("longest_weapon_range_m")
    if lr:
        parts.append("Longest weapon range: " + ", ".join(f"{k} {km(lr[k])} km" for k in sorted(lr)) + ".")
    parts.append("Tail hook: available (carrier landings)." if "Tail hook" in labels else "Tail hook: none.")
    if e.get("status") == "Event":
        parts.append("Needs event content.")
    parts.append(f"Fuel {txt(st['fuel_kg'])} kg" + (f", {st['flares']} flares." if st.get("flares") else "."))
    return " ".join(parts)


def longest_ranges(stations, mounts, label):
    out = {}
    for s in stations:
        for k in s["options"]:
            m = mounts.get(k)
            if not m or m.get("status") == "Event" or not (m["stats"].get("range_m") or [0, 0])[1]:
                continue
            lab = label(m)
            cat = "radar" if lab == "Anti-radiation missile" else "air" if lab == "Anti-air missile" else \
                "surface" if lab in ("Anti-surface missile", "Bomb", "Glide bomb", "Cruise missile", "Ballistic missile", "Nuclear bomb", "Nuclear missile") else None
            if cat:
                out[cat] = max(out.get(cat, 0.0), float(m["stats"]["range_m"][1]))
    return out


def compose(out, b, prefab_of, old):
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from nomlib.catalog import weapon_label as label
    mounts = out["weapons"]
    for k, m in mounts.items():   # a mount the game gives no description keeps the one composed for it
        o = (old.get("weapons") or {}).get(k)
        if o and not (b.so({"ref": next((r["tt"]["info"].get("ref") for r in b.lists["weaponMounts"] if r["tt"]["jsonKey"] == k and isinstance(r["tt"].get("info"), dict)), None)}).get("description") or "").strip():
            m["summary"] = o.get("summary", m["summary"])
    # missiles: the mounts and units that fire each one (Encyclopedia order)
    missile_by_prefab = {}
    for row in b.lists.get("missiles", []):
        pf = (row.get("unitPrefab_dump") or {}).get("id")
        if pf:
            missile_by_prefab[pf] = row["tt"]["jsonKey"]
    fired = {k: {"mounts": [], "units": []} for k in out["missiles"]}
    for row in b.lists.get("weaponMounts", []):
        mk = row["tt"]["jsonKey"]
        ms = missile_by_prefab.get(prefab_of.get(mk))
        if ms in fired and mk in mounts:
            fired[ms]["mounts"].append(mk)
    for lst, sec in (("vehicles", "groundVehicles"), ("ships", "ships"), ("buildings", "buildings")):
        for row in b.lists.get(lst, []):
            uk = row["tt"]["jsonKey"]
            if uk not in out[sec]:
                continue
            for x in b.monos(row):
                info = b.so(x["tt"].get("info")) if isinstance(x["tt"].get("info"), dict) else {}
                ms = missile_by_prefab.get((info.get("weaponPrefab") or {}).get("ref"))
                if ms in fired and uk not in fired[ms]["units"]:
                    fired[ms]["units"].append(uk)
    # aircraft stations -> mounts' carried_by
    carried = {k: [] for k in mounts}
    for ak in sorted(out["aircraft"]):
        for s in out["aircraft"][ak]["stats"]["stations"]:
            for k in s["options"]:
                if k in carried:
                    carried[k].append({"aircraft": ak, "station": s["index"]})
    for k, m in mounts.items():
        m["description"] = mount_description(m, label(m))
        m["use"] = {"mission_field": "aircraft[].savedLoadout.Selected[].Key",
                    "spec": "a key on a station of the aircraft's loadout list (one key per station), or a loadout preset",
                    "lookup": f"python tools/catalogUse.py use {k}",
                    "carried_by": sorted({c["aircraft"] for c in carried[k]}), "stations": carried[k]}
    for sec in UNIT_SECTIONS:
        for k, e in out[sec].items():
            u = {"mission_list": MISSION_LIST[sec], "type_field": "type"}
            if sec in SPEC_KIND:
                u["spec_kind"] = SPEC_KIND[sec]
            u["section"] = sec
            u["lookup"] = f"python tools/catalogUse.py use {k}"
            if sec == "missiles":
                u["fired_by"] = fired[k]
            e["use"] = u
            if sec == "aircraft":
                lr = longest_ranges(e["stats"]["stations"], mounts, label)
                if lr:   # the catalog lists it just before the stations
                    st, e["stats"] = e["stats"], {}
                    for kk, vv in st.items():
                        if kk == "stations":
                            e["stats"]["longest_weapon_range_m"] = lr
                        e["stats"][kk] = vv
                e["description"] = aircraft_description(e, mounts, label)
            else:
                e["description"] = unit_description(sec, e)
    presets(out)


def presets(out):
    """Each aircraft's loadout presets, from tools/nomlib/loadouts.py run on the built sections."""
    from nomlib import loadouts
    doc = {"weapons": out["weapons"], "aircraft": out["aircraft"]}
    real = loadouts._catalog
    loadouts._catalog = lambda: doc
    loadouts.mount_roles.cache_clear()
    try:
        hooked = set(loadouts.hooked())
        for ak, e in out["aircraft"].items():
            roles = loadouts.fillable(ak)
            p = ["mixed"] + roles + ["empty"]
            if ak in hooked:
                p += ["hook", "mixed_hook"] + [f"{r}_hook" for r in roles]
            e["use"]["loadout_presets"] = p
            e["use"]["stations"] = len(e["stats"]["stations"])
    finally:
        loadouts._catalog = real
        loadouts.mount_roles.cache_clear()


# ---------------------------------------------------------------- comparing and writing

def diff(a, b, path=""):
    """Field-by-field differences between two JSON values: [(path, a, b)]."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in list(a) + [k for k in b if k not in a]:
            if k not in a:
                out.append((f"{path}.{k}", "<absent>", b[k]))
            elif k not in b:
                out.append((f"{path}.{k}", a[k], "<absent>"))
            else:
                out += diff(a[k], b[k], f"{path}.{k}")
        return out
    if a != b:
        return [(path, a, b)]
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=r"C:/Program Files (x86)/Steam/steamapps/common/Nuclear Option", help="the game's install folder (read only)")
    ap.add_argument("--snapshot", help="cache the game snapshot in this gzipped JSON file (read it when it exists); keep it outside the repository")
    ap.add_argument("--compare", action="store_true", help="print the differences from the catalog (the default)")
    ap.add_argument("--write", action="store_true", help="write the built sections into catalog/catalog.json")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.snapshot and os.path.exists(args.snapshot):
        with gzip.open(args.snapshot, "rt", encoding="utf-8") as f:   # plain JSON data, never code
            snap = json.load(f)
    else:
        snap = read_snapshot(args.game)
        if args.snapshot:
            with gzip.open(args.snapshot, "wt", encoding="utf-8") as f:
                json.dump(snap, f)
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    built = build(snap, cat)
    rows = []
    for sec, entries in built.items():
        for key in sorted(set(entries) | set(cat.get(sec, {}))):
            if key not in entries:
                rows.append({"where": f"{sec}.{key}", "change": "removed"})
            elif key not in cat.get(sec, {}):
                rows.append({"where": f"{sec}.{key}", "change": "new"})
            else:
                for p, x, y in diff(cat[sec][key], entries[key]):
                    rows.append({"where": f"{sec}.{key}{p}", "change": "value", "catalog": x, "game": y})
    if args.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False, default=str))
    else:
        for r in rows:
            print(r["change"].upper(), r["where"], *(() if r["change"] != "value" else (json.dumps(r["catalog"], ensure_ascii=False)[:160], "->", json.dumps(r["game"], ensure_ascii=False)[:160])))
        print(f"catalog_extract: {sum(r['change'] == 'new' for r in rows)} new, {sum(r['change'] == 'removed' for r in rows)} removed, {sum(r['change'] == 'value' for r in rows)} changed value(s)")
    if args.write:
        write(cat, built)
    return 0


def write(cat, built):
    """Replace the built sections and the counts in catalog/catalog.json; airbases and the description stay."""
    out = {}
    for k, v in cat.items():
        out[k] = {key: built[k][key] for key in sorted(built[k])} if k in built else v
    out["counts"] = {COUNT_KEY[s]: len(built[s]) for s in UNIT_SECTIONS[:6] + ("missiles", "pilots", "weapons")}
    out["counts"]["airbase"] = len(cat.get("airbases", {}))
    tmp = CATALOG + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, CATALOG)
    print(f"wrote {CATALOG}")


if __name__ == "__main__":
    sys.exit(main())
