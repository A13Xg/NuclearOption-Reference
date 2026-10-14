"""Extract the built-in (map-provided) buildings of both maps from the installed game into candidates/builtins/game-buildings.json, and compare them with the third-party survey.

Usage: python tools/extract_builtins.py            # extract and write candidates/builtins/game-buildings.json (stamped with the game build)
       python tools/extract_builtins.py --check    # extract again and compare with the file and the stamp; exit 1 on a difference, 2 when the game or UnityPy is missing
       python tools/extract_builtins.py --compare [--json]   # compare the file with the survey in candidates/builtins/Terrain1.json and Terrain_naval.json; exit 1 on a difference
Reads NuclearOption_Data/sharedassets1.assets (the scene objects Terrain1/NetworkBuildings and Terrain_naval/NetworkBuildings) and the scripts in globalgamemanagers.assets.
Each row: the scene object name, the type (the name without " (n)"), the game's own MapUniqueName (the name an objective or outcome can use; the game requires one on every map unit),
the world position in mission metres (the scene transforms composed up to the root) and the heading. Requires UnityPy (pip install UnityPy).
Nothing here was seen in play: it is read from the game's files, like the other candidates.
"""
import collections
import json
import math
import os
import re
import sys

import paths

GAME = paths.GAME_INSTALL
UNITY_VERSION = "2022.3.62f2"
OUT = os.path.join(paths.REPO, "candidates", "builtins")
FILE = "game-buildings.json"
MAPS = ("Terrain1", "Terrain_naval")
SURVEY_TOLERANCE_M = 1.0


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qrot(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    cx, cy, cz = y * vz - z * vy, z * vx - x * vz, x * vy - y * vx
    dx, dy, dz = y * cz - z * cy, z * cx - x * cz, x * cy - y * cx
    return (vx + 2 * (w * cx + dx), vy + 2 * (w * cy + dy), vz + 2 * (w * cz + dz))


def world_transform(nodes, t):
    """(position, rotation) of transform t in the scene root frame; nodes[t] = {father, pos, rot, scl}. Parents are applied after the child."""
    pos, rot = (0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0)
    while t:
        n = nodes[t]
        pos = qrot(n["rot"], tuple(a * b for a, b in zip(pos, n["scl"])))
        pos = tuple(a + b for a, b in zip(pos, n["pos"]))
        rot = qmul(n["rot"], rot)
        t = n["father"]
    return pos, rot


def heading_deg(rot):
    fx, _, fz = qrot(rot, (0.0, 0.0, 1.0))
    return round(math.degrees(math.atan2(fx, fz)) % 360.0, 2)


def extract(game=None):
    """{map key: [row]} read from the installed game. Raises SystemExit(2) when UnityPy or the game is missing."""
    game = game or GAME
    try:
        import UnityPy
        from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    except ImportError:
        print("UnityPy is not installed (pip install UnityPy)")
        raise SystemExit(2)
    data = os.path.join(game, "NuclearOption_Data")
    if not os.path.isdir(data):
        print(f"the game was not found at {game}; set NUCLEAR_OPTION_DIR to its install folder")
        raise SystemExit(2)
    UnityPy.config.FALLBACK_UNITY_VERSION = UNITY_VERSION
    class_by_script = {}
    for obj in UnityPy.load(os.path.join(data, "globalgamemanagers.assets")).objects:
        if obj.type.name == "MonoScript":
            try:
                class_by_script[obj.path_id] = obj.read().m_ClassName
            except Exception:
                pass
    env = UnityPy.load(os.path.join(data, "sharedassets1.assets"))
    gen = TypeTreeGenerator(UNITY_VERSION)
    gen.load_local_game(game)
    env.typetree_generator = gen
    objects = {o.path_id: o for o in env.objects}
    game_objects, nodes = {}, {}
    for o in objects.values():
        if o.type.name == "GameObject":
            r = o.read()
            game_objects[o.path_id] = (r.m_Name, [c.path_id for c in r.m_Components])
        elif o.type.name == "Transform":
            r = o.read()
            nodes[o.path_id] = {"go": r.m_GameObject.path_id, "father": r.m_Father.path_id,
                                "pos": (r.m_LocalPosition.x, r.m_LocalPosition.y, r.m_LocalPosition.z),
                                "rot": (r.m_LocalRotation.x, r.m_LocalRotation.y, r.m_LocalRotation.z, r.m_LocalRotation.w),
                                "scl": (r.m_LocalScale.x, r.m_LocalScale.y, r.m_LocalScale.z)}
    name = lambda t: game_objects[nodes[t]["go"]][0]
    children = collections.defaultdict(list)
    for t, n in nodes.items():
        children[n["father"]].append(t)
    out = {}
    for map_key in MAPS:
        roots = [t for t, n in nodes.items() if n["father"] == 0 and name(t) == map_key]
        holders = [c for r in roots for c in children[r] if name(c) == "NetworkBuildings"]
        if len(roots) != 1 or len(holders) != 1:
            print(f"the scene object {map_key}/NetworkBuildings was not found exactly once: the game's layout changed")
            raise SystemExit(2)
        rows = []
        for t in children[holders[0]]:
            scene_name = name(t)
            map_unit_name, script = None, None
            for comp in game_objects[nodes[t]["go"]][1]:
                o = objects.get(comp)
                if o is None or o.type.name != "MonoBehaviour":
                    continue
                try:
                    tree = o.read_typetree()
                except Exception:
                    continue
                if "MapUniqueName" in tree:
                    map_unit_name = tree["MapUniqueName"]
                    script = class_by_script.get(int.from_bytes(o.get_raw_data()[20:28], "little", signed=True))
                    break
            pos, rot = world_transform(nodes, t)
            rows.append({"map_unit_name": map_unit_name, "scene_name": scene_name, "type": re.sub(r" \(\d+\)$", "", scene_name), "script": script,
                         "position": {"x": round(pos[0], 3), "y": round(pos[1], 3), "z": round(pos[2], 3)}, "heading_deg": heading_deg(rot)})
        rows.sort(key=lambda r: (r["type"], r["map_unit_name"] or "", r["scene_name"]))
        out[map_key] = rows
    return out


def document(build, rows_by_map):
    return {"description": "Built-in buildings of both maps read from the game's scene data (sharedassets1.assets: <map>/NetworkBuildings). Not seen in play; the game's own MapUniqueName is the name objectives can use. "
                           "Positions are mission metres (x east, z north). Regenerate with python tools/extract_builtins.py; --check compares with the installed game.",
            "assembly_csharp_sha256": build, "unity_version": UNITY_VERSION,
            "maps": {m: {"counts": dict(sorted(collections.Counter(r["type"] for r in rows).items())), "total": len(rows), "buildings": rows} for m, rows in sorted(rows_by_map.items())}}


def file_text(doc):
    return json.dumps(doc, indent=1) + chr(10)


def compare(game_doc, survey_by_map):
    """Match the survey's buildings to the game's by type and nearest position. {map: {...}} with the counts, the unmatched on each side, the largest distance and how many names agree."""
    result = {}
    for map_key, survey in survey_by_map.items():
        rows = game_doc["maps"][map_key]["buildings"]
        free = list(range(len(survey)))
        matched, far, dists, same_name = 0, [], [], 0
        missing_in_survey = []
        for g in rows:
            best = None
            for i in free:
                s = survey[i]
                if s["type"] != g["type"]:
                    continue
                d = math.hypot(s["position"]["x"] - g["position"]["x"], s["position"]["z"] - g["position"]["z"])
                if best is None or d < best[0]:
                    best = (d, i)
            if best is None or best[0] > SURVEY_TOLERANCE_M:
                missing_in_survey.append(g["map_unit_name"] or g["scene_name"])
                if best is not None:
                    far.append((g["map_unit_name"], round(best[0], 1)))
                continue
            free.remove(best[1])
            matched += 1
            dists.append(best[0])
            same_name += survey[best[1]].get("original_name") == g["map_unit_name"]
        dists.sort()
        result[map_key] = {"game": len(rows), "survey": len(survey), "matched": matched, "in_game_not_in_survey": missing_in_survey,
                           "in_survey_not_in_game": [survey[i]["id"] for i in free], "nearest_but_too_far": far,
                           "max_distance_m": round(dists[-1], 3) if dists else None, "median_distance_m": round(dists[len(dists) // 2], 3) if dists else None,
                           "names_equal": same_name}
    return result


def load_survey():
    out = {}
    for m in MAPS:
        with open(os.path.join(OUT, m + ".json"), encoding="utf-8") as f:
            out[m] = json.load(f)["entities"]
    return out


def main(argv=None, extractor=None, build=None, out_dir=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="extract again and compare with the file and the stamp; exit 1 on a difference, 2 when the game or UnityPy is missing")
    ap.add_argument("--compare", action="store_true", help="compare the extracted file with the third-party survey; exit 1 on a difference")
    ap.add_argument("--json", action="store_true", help="with --compare: print the comparison as JSON")
    a = ap.parse_args(argv)
    out_dir = out_dir or OUT
    path = os.path.join(out_dir, FILE)
    if a.compare:
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except (OSError, ValueError):
            print(f"{FILE} is missing: run python tools/extract_builtins.py first")
            return 2
        survey = load_survey() if out_dir == OUT else {m: json.load(open(os.path.join(out_dir, m + ".json"), encoding="utf-8"))["entities"] for m in MAPS}
        res = compare(doc, survey)
        if a.json:
            print(json.dumps(res, indent=1))
        else:
            for m, r in res.items():
                print(f"{m}: game {r['game']}, survey {r['survey']}, matched {r['matched']} (median {r['median_distance_m']} m, max {r['max_distance_m']} m), "
                      f"only in game {len(r['in_game_not_in_survey'])}, only in survey {len(r['in_survey_not_in_game'])}, same name {r['names_equal']}")
        return 0 if all(r["game"] == r["survey"] == r["matched"] for r in res.values()) else 1
    build, extractor = build or paths.build_stamp, extractor or extract
    now = build()
    if now is None:
        print(f"the game was not found at {GAME}: no Assembly-CSharp.dll to stamp the extraction with; set NUCLEAR_OPTION_DIR")
        return 2
    doc = document(now, extractor(GAME))
    if a.check:
        try:
            with open(path, encoding="utf-8", newline=None) as f:
                text = f.read()
        except OSError:
            print(f"STALE {FILE} is missing")
            return 1
        problems = []
        try:
            old = json.loads(text)
            if old.get("assembly_csharp_sha256") != now:
                problems.append("the game build differs from the one the file was extracted from (the game was updated): " + str(old.get("assembly_csharp_sha256"))[:12] + " -> " + now[:12])
            if old.get("maps") != doc["maps"]:
                problems.append(f"{FILE} differs from a fresh extraction")
        except ValueError:
            problems.append(f"{FILE} is not valid JSON")
        for p in problems:
            print("STALE", p)
        print("the built-in buildings are current for this game build" if not problems else "run python tools/extract_builtins.py to refresh them")
        return 1 if problems else 0
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(file_text(doc))
    print("wrote", FILE, {m: v["total"] for m, v in doc["maps"].items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
