"""Extract the weapon mounts and the aircraft hardpoint sets from the installed game into candidates/weapon-mounts.json and candidates/aircraft-hardpoints.json.

Requires UnityPy (pip install UnityPy). Reads NuclearOption_Data/resources.assets and globalgamemanagers.assets.
Run: python tools/extract_game_data.py
"""
import json
import os
import sys

import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

import paths

GAME = paths.GAME_INSTALL
UNITY_VERSION = "2022.3.62f2"
ROOT = paths.REPO
OUT = os.path.join(ROOT, "candidates")
UnityPy.config.FALLBACK_UNITY_VERSION = UNITY_VERSION

DEFINITION_CLASSES = {
    "AircraftDefinition": "aircraft", "VehicleDefinition": "vehicles", "ShipDefinition": "ships",
    "BuildingDefinition": "buildings", "SceneryDefinition": "scenery", "UnitDefinition": "containers",
    "MissileDefinition": "weapon-types", "WeaponMount": "weapon-mounts",
}


def pptr_path(p):
    return p.get("m_PathID", 0) if isinstance(p, dict) else 0


def vec(v):
    if isinstance(v, dict) and {"x", "y", "z"} <= set(v):
        return {"x": v["x"], "y": v["y"], "z": v["z"]}
    return v


def main():
    data = os.path.join(GAME, "NuclearOption_Data")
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
    gen.load_local_game(GAME)
    env.typetree_generator = gen

    wanted = set(DEFINITION_CLASSES) | {"WeaponManager"}
    trees = {}
    game_object_names = {}
    for obj in env.objects:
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

    os.makedirs(OUT, exist_ok=True)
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
        with open(os.path.join(OUT, filename + ".json"), "w", encoding="utf-8") as f:
            json.dump({cls: rows}, f, indent=1)
        print(f"{filename}: {len(rows)}")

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
    with open(os.path.join(OUT, "aircraft-hardpoints.json"), "w", encoding="utf-8") as f:
        json.dump({"WeaponManager": {k: aircraft[k] for k in sorted(aircraft, key=str)}}, f, indent=1)
    print("aircraft hardpoint sets:", {k: len(v) for k, v in sorted(aircraft.items(), key=lambda x: str(x[0]))})
    print("unresolved weapon option references:", unresolved)


if __name__ == "__main__":
    main()
