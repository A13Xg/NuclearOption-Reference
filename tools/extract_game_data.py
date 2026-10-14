"""Extract the weapon mounts, the aircraft hardpoint sets and the unit definitions (with their services) from the installed game into candidates/weapon-mounts.json, candidates/aircraft-hardpoints.json and candidates/unit-definitions.json.

Usage: python tools/extract_game_data.py           # extract and write both files and candidates/extraction-build.json
       python tools/extract_game_data.py --check   # extract again and compare with the files and the stamp; exit 1 on a difference, 2 when the game or UnityPy is missing
The stamp records the sha256 of the game's Assembly-CSharp.dll (the game build) and the sha256 of each written file, so a game update shows up as a failed --check.
Requires UnityPy (pip install UnityPy). Reads NuclearOption_Data/resources.assets and globalgamemanagers.assets.
"""
import hashlib
import json
import os
import sys

import paths

GAME = paths.GAME_INSTALL
UNITY_VERSION = "2022.3.62f2"
ROOT = paths.REPO
OUT = os.path.join(ROOT, "candidates")
STAMP = "extraction-build.json"

DEFINITION_CLASSES = {
    "AircraftDefinition": "aircraft", "VehicleDefinition": "vehicles", "ShipDefinition": "ships",
    "BuildingDefinition": "buildings", "SceneryDefinition": "scenery", "UnitDefinition": "containers",
    "MissileDefinition": "weapon-types", "WeaponMount": "weapon-mounts",
}


# components that give a unit a service, with the serialized fields kept (names as the game's classes have them)
SERVICE_CLASSES = {"Rearmer": ("Range", "Capacity", "singleUse"), "Refueler": ("range", "singleUse"), "UnitStorage": ("MassLimit", "dimensions"), "WarheadStorage": ("number",)}
SERVICE_KEYS = {"Rearmer": "rearmer", "Refueler": "refueler", "UnitStorage": "unit_storage", "WarheadStorage": "warhead_storage"}
DEFINITION_STATS = {"length": "length", "width": "width", "height": "height", "cost": "value", "mass": "mass", "manpower": "manpower", "armor_tier": "armorTier", "damage_tolerance": "damageTolerance",
                    "can_sling_load": "CanSlingLoad", "capture_capacity": "captureCapacity", "capture_strength": "captureStrength", "capture_defense": "captureDefense",
                    "visible_range": "visibleRange", "radar_size": "radarSize", "min_editor_height": "minEditorHeight", "max_editor_height": "maxEditorHeight"}


def pptr_path(p):
    return p.get("m_PathID", 0) if isinstance(p, dict) else 0


def vec(v):
    if isinstance(v, dict) and {"x", "y", "z"} <= set(v):
        return {"x": v["x"], "y": v["y"], "z": v["z"]}
    return v


def extract(game=None):
    """{file name: data} for the two candidate files, read from the installed game. Raises SystemExit(2) when UnityPy or the game is missing."""
    game = game or GAME
    try:
        import UnityPy
        from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    except ImportError:
        print("UnityPy is not installed (pip install UnityPy)")
        raise SystemExit(2)
    if not os.path.isdir(os.path.join(game, "NuclearOption_Data")):
        print(f"the game was not found at {game}; set NUCLEAR_OPTION_DIR to its install folder")
        raise SystemExit(2)
    UnityPy.config.FALLBACK_UNITY_VERSION = UNITY_VERSION
    data = os.path.join(game, "NuclearOption_Data")
    ggm = UnityPy.load(os.path.join(data, "globalgamemanagers.assets"))
    class_by_script = {}
    for obj in ggm.objects:
        if obj.type.name == "MonoScript":
            try:
                class_by_script[obj.path_id] = obj.read().m_ClassName
            except Exception:
                pass

    env = UnityPy.load(os.path.join(data, "resources.assets"))
    gen = TypeTreeGenerator(UNITY_VERSION)
    gen.load_local_game(game)
    env.typetree_generator = gen

    wanted = set(DEFINITION_CLASSES) | {"WeaponManager"} | set(SERVICE_CLASSES)
    trees = {}
    game_object_names = {}
    transform_of_go, father_of, go_of_transform = {}, {}, {}
    for obj in env.objects:
        if obj.type.name == "Transform":
            try:
                t = obj.read()
                transform_of_go[t.m_GameObject.path_id] = obj.path_id
                father_of[obj.path_id] = t.m_Father.path_id
                go_of_transform[obj.path_id] = t.m_GameObject.path_id
            except Exception:
                pass
            continue
        if obj.type.name == "GameObject":
            try:
                game_object_names[obj.path_id] = obj.read().m_Name
            except Exception:
                pass
            continue
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            raw = obj.get_raw_data()
        except Exception:
            continue
        cls = class_by_script.get(int.from_bytes(raw[20:28], "little", signed=True))
        if cls in wanted:
            try:
                trees.setdefault(cls, []).append((obj.path_id, obj.read_typetree()))
            except Exception as ex:
                print("read failed", cls, obj.path_id, type(ex).__name__, file=sys.stderr)

    outputs = {}
    mount_key_by_path = {}
    for path_id, d in trees.get("WeaponMount", []):
        mount_key_by_path[path_id] = d["jsonKey"]
    prefab_to_key = {}

    for cls, filename in DEFINITION_CLASSES.items():
        rows = []
        for path_id, d in trees.get(cls, []):
            if cls == "WeaponMount":
                row = {
                    "key": d["jsonKey"], "display_name": d.get("mountName", ""), "internal_name": d["m_Name"],
                    "disabled": bool(d.get("disabled")), "is_event_content": bool(d.get("isEventContent")),
                    "ammo": d.get("ammo"), "mass": d.get("mass"), "empty_mass": d.get("emptyMass"),
                    "empty_cost": d.get("emptyCost"),
                }
            else:
                row = {
                    "key": d["jsonKey"], "display_name": d.get("unitName", ""), "internal_name": d["m_Name"],
                    "disabled": bool(d.get("disabled")), "is_event_content": bool(d.get("isEventContent")),
                    "length": d.get("length"), "width": d.get("width"), "height": d.get("height"),
                    "cost": d.get("value"), "spawn_offset": vec(d.get("spawnOffset")),
                    "min_editor_height": d.get("minEditorHeight"), "max_editor_height": d.get("maxEditorHeight"),
                }
                prefab_to_key[pptr_path(d.get("unitPrefab"))] = d["jsonKey"]
            rows.append(row)
        rows.sort(key=lambda r: r["key"])
        if cls != "WeaponMount":  # the other definitions only supply the aircraft keys for the hardpoint sets below
            continue
        outputs[filename + ".json"] = {cls: rows}
        print(f"{filename}: {len(rows)}")

    # unit definitions with the services their prefab carries, and the keys defined more than once
    def root_of(go_id):
        t = transform_of_go.get(go_id)
        while t and father_of.get(t):
            t = father_of[t]
        return go_of_transform.get(t, go_id) if t else go_id

    services_of = {}
    for cls, fields in SERVICE_CLASSES.items():
        for path_id, d in trees.get(cls, []):
            services_of.setdefault(root_of(pptr_path(d.get("m_GameObject"))), {}).setdefault(SERVICE_KEYS[cls], []).append(
                {k: (bool(d[k]) if k == "singleUse" and k in d else vec(d[k]) if k in d else None) for k in fields})
    definitions, seen = [], {}
    for cls, group in DEFINITION_CLASSES.items():
        if cls == "WeaponMount" or cls == "MissileDefinition":
            continue
        for path_id, d in trees.get(cls, []):
            prefab = pptr_path(d.get("unitPrefab"))
            row = {"key": d["jsonKey"], "group": group, "definition_class": cls, "asset_name": d["m_Name"], "display_name": d.get("unitName", ""),
                   "flags": {"disabled": bool(d.get("disabled")), "event_content": bool(d.get("isEventContent")), "hidden_from_encyclopedia": bool(d.get("dontAutomaticallyAddToEncyclopedia"))},
                   "stats": {k: (vec(d[src]) if src in d else None) for k, src in DEFINITION_STATS.items()},
                   "services": services_of.get(prefab, {}) if prefab else None}
            definitions.append(row)
            seen.setdefault(d["jsonKey"], []).append(f"{group}:{d['m_Name']}")
    definitions.sort(key=lambda r: (r["group"], r["key"], r["asset_name"]))
    outputs["unit-definitions.json"] = {
        "description": "Every unit definition of the game (aircraft, vehicles, ships, buildings, scenery, containers) with its flags, stats and the services its prefab carries (Rearmer, Refueler, UnitStorage, WarheadStorage components), read from the game's assets. "
                       "services is null when the definition has no prefab reference, {} when the prefab has none of these components. Not seen in play. key_collisions lists a jsonKey that more than one definition uses.",
        "definitions": definitions,
        "key_collisions": {k: v for k, v in sorted(seen.items()) if len(v) > 1}}
    print("unit definitions:", len(definitions), "| with a service:", sum(1 for r in definitions if r["services"]), "| key collisions:", len(outputs["unit-definitions.json"]["key_collisions"]))

    # aircraft hardpoint sets (Selected[i] in a saved loadout corresponds to hardpointSets[i])
    aircraft = {}
    unresolved = 0
    objects_by_path = {o.path_id: o for o in env.objects}
    for path_id, d in trees.get("WeaponManager", []):
        aircraft_component = objects_by_path.get(pptr_path(d["aircraft"]))
        owner_go = pptr_path(aircraft_component.read_typetree()["m_GameObject"]) if aircraft_component else 0
        key = prefab_to_key.get(owner_go) or game_object_names.get(owner_go) or f"UNRESOLVED:{path_id}"
        sets = []
        for i, hs in enumerate(d["hardpointSets"]):
            options = []
            for opt in hs["weaponOptions"]:
                pid = pptr_path(opt)
                if pid == 0:
                    options.append("")
                elif pid in mount_key_by_path:
                    options.append(mount_key_by_path[pid])
                else:
                    options.append(f"UNRESOLVED:{opt.get('m_FileID')}:{pid}")
                    unresolved += 1
            sets.append({
                "index": i, "name": hs["name"], "symmetry_name": hs["SymmetryName"],
                "symmetry_with_prev": bool(hs["SymmetryWithPrev"]),
                "default_mount": mount_key_by_path.get(pptr_path(hs["weaponMount"]), ""),
                "options": options, "hardpoint_count": len(hs["hardpoints"]),
                "precluding_hardpoint_sets": hs["precludingHardpointSets"],
            })
        aircraft[key] = sets
    outputs["aircraft-hardpoints.json"] = {"WeaponManager": {k: aircraft[k] for k in sorted(aircraft, key=str)}}
    print("aircraft hardpoint sets:", {k: len(v) for k, v in sorted(aircraft.items(), key=lambda x: str(x[0]))})
    print("unresolved weapon option references:", unresolved)
    return outputs


def file_text(data):
    return json.dumps(data, indent=1)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stamp_document(build, outputs):
    return {"assembly_csharp_sha256": build, "unity_version": UNITY_VERSION, "files": {name: digest(file_text(d)) for name, d in sorted(outputs.items())}}


def main(argv=None, extractor=None, build=None, out_dir=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="extract again and compare with the files and the stamp; exit 1 on a difference, 2 when the game or UnityPy is missing")
    a = ap.parse_args(argv)
    extractor, build, out_dir = extractor or extract, build or paths.build_stamp, out_dir or OUT
    now = build()
    if now is None:
        print(f"the game was not found at {GAME}: no Assembly-CSharp.dll to stamp the extraction with; set NUCLEAR_OPTION_DIR")
        return 2
    outputs = extractor(GAME)
    if a.check:
        problems = []
        for name, data in sorted(outputs.items()):
            try:
                with open(os.path.join(out_dir, name), encoding="utf-8", newline=None) as f:
                    if f.read() != file_text(data):
                        problems.append(f"{name} differs from a fresh extraction")
            except OSError:
                problems.append(f"{name} is missing")
        try:
            with open(os.path.join(out_dir, STAMP), encoding="utf-8") as f:
                stamp = json.load(f)
            if stamp.get("assembly_csharp_sha256") != now:
                problems.append("the game build differs from the one the files were extracted from (the game was updated): " + str(stamp.get("assembly_csharp_sha256"))[:12] + " -> " + now[:12])
        except (OSError, ValueError):
            problems.append(f"{STAMP} is missing: run without --check once to write the files and the stamp")
        for p in problems:
            print("STALE", p)
        print("candidates are current for this game build" if not problems else "run python tools/extract_game_data.py to refresh them (then python tools/promote_loadout_registries.py to see whether the registries still match)")
        return 1 if problems else 0
    os.makedirs(out_dir, exist_ok=True)
    for name, data in outputs.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline=chr(10)) as f:
            f.write(file_text(data))
    with open(os.path.join(out_dir, STAMP), "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(json.dumps(stamp_document(now, outputs), indent=1) + chr(10))
    print("wrote", ", ".join(sorted(outputs)), "and", STAMP)
    return 0


if __name__ == "__main__":
    sys.exit(main())
