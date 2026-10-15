"""The built-in (map-provided) buildings of the two maps, read from candidates/builtins/game-buildings.json (extracted from the game's scene data by tools/extract_builtins.py).

Context only: these are not mission objects and must never be written into a mission's buildings. The file is a candidate (read from the game's files, not seen in play).
"""
import json
import math
import os

import maps
import paths

FILE = os.path.join(paths.REPO, "candidates", "builtins", "game-buildings.json")


def load(path=None):
    """The extracted document, checked: both maps present, counts match, names unique and `<`-prefixed, positions finite. Raises ValueError otherwise."""
    with open(path or FILE, encoding="utf-8") as f:
        doc = json.load(f)
    for key in maps.keys():
        entry = doc.get("maps", {}).get(key)
        if entry is None:
            raise ValueError(f"{key} is missing from the built-in buildings")
        rows = entry["buildings"]
        if entry.get("total") != len(rows):
            raise ValueError(f"{key}: total does not match the number of buildings")
        names = [r["map_unit_name"] for r in rows]
        if len(set(names)) != len(names) or not all(isinstance(n, str) and n.startswith("<") for n in names):
            raise ValueError(f"{key}: map unit names must be unique and start with '<'")
        for r in rows:
            p = r["position"]
            if not all(isinstance(p.get(k), (int, float)) and math.isfinite(p[k]) for k in ("x", "y", "z")):
                raise ValueError(f"{key}: {r['map_unit_name']} has a position that is not finite")
    return doc


def nearby(map_name, x, z, radius, type=None, path=None):
    """Buildings within `radius` m of mission (x, z), nearest first, each with distance_m. `type` limits to one building type; map_name may be a key, display name or alias."""
    key = maps.resolve(map_name)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (x, z, radius)) or radius < 0:
        raise ValueError("x, z and radius must be finite and the radius not negative")
    out = []
    for r in load(path)["maps"][key]["buildings"]:
        if type is not None and r["type"] != type:
            continue
        d = math.hypot(r["position"]["x"] - x, r["position"]["z"] - z)
        if d <= radius:
            out.append(dict(r, distance_m=round(d, 1)))
    return sorted(out, key=lambda r: (r["distance_m"], r["map_unit_name"]))


def build_note(doc=None):
    """A sentence when the installed game is not the build the file was extracted from, else None (also None when the game is not installed)."""
    doc = doc or load()
    now = paths.build_stamp()
    if now is not None and now != doc.get("assembly_csharp_sha256"):
        return "the game was updated after candidates/builtins/game-buildings.json was extracted: run python tools/extract_builtins.py --check"
    return None
