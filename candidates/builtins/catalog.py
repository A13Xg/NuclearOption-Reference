"""Read, validate, query and import observed built-in map-scene instances.

This dataset is context only: NEVER append it to mission JSON. Recorded sides are
single-survey observations, not guaranteed fixed faction ownership.

Usage:
  python candidates/builtins/catalog.py --map Terrain1 --near 1000 2000 --radius 5000 --json
  python candidates/builtins/catalog.py --check
  python candidates/builtins/catalog.py --import-source survey.json --map Terrain1 --output new.json
"""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP_ALIASES = {"Heartland": "Terrain1", "Terrain1": "Terrain1",
               "Ignus": "Terrain_naval", "Ignus Archipelago": "Terrain_naval",
               "Terrain_naval": "Terrain_naval"}
CATEGORIES = ("aircraft", "vehicles", "ships", "buildings")


def normalize_source(source, *, map_key, source_path, game_build=None):
    """Normalize a MASK-format runtime survey without inferring engine behavior."""
    if not isinstance(source, dict) or source.get("_format") != "mask-builtin":
        raise ValueError("expected an object with _format='mask-builtin'")
    if MAP_ALIASES.get(source.get("_map")) != MAP_ALIASES.get(map_key) or map_key not in MAP_ALIASES:
        raise ValueError("survey map does not match requested map")
    entries, seen = [], set()
    for category in CATEGORIES:
        items = source.get(category, [])
        if not isinstance(items, list):
            raise ValueError(f"{category} must be an array")
        for index, o in enumerate(items):
            if not isinstance(o, dict) or not isinstance(o.get("type"), str) or not o["type"]:
                raise ValueError(f"{category}[{index}]: missing type")
            name, pos = o.get("UniqueName"), o.get("globalPosition")
            if not isinstance(name, str) or not name or not isinstance(pos, dict):
                raise ValueError(f"{category}[{index}]: missing name or coordinates")
            if any(type(pos.get(k)) not in (int, float) or not math.isfinite(pos[k]) for k in ("x", "y", "z")):
                raise ValueError(f"{category}[{index}]: x/y/z must be finite numbers")
            if o.get("placement") != "BuiltIn":
                raise ValueError(f"{category}[{index}]: not a built-in object")
            side = o.get("observedSide") or None
            if side not in (None, "Boscali", "Primeva", "Neutral"):
                raise ValueError(f"{category}[{index}]: unrecognized observedSide")
            ident = category + ":" + name
            if ident in seen:
                raise ValueError(f"duplicate catalog ID {ident}")
            seen.add(ident)
            entries.append({"id": ident, "category": category, "type": o["type"],
                            "original_name": name,
                            "position": {k: pos[k] for k in ("x", "y", "z")},
                            "observed_side": side,
                            "attached": o.get("attached") if type(o.get("attached")) is bool else None,
                            "placement": "BuiltIn", "faction_status": "not-established",
                            "mission_authored": False})
    entries.sort(key=lambda o: (o["category"], o["id"]))
    return {"format": "nuclear-option-builtins-v1", "map_key": MAP_ALIASES[map_key],
            "data_kind": "observed-map-scene-instances",
            "status": "external-survey-not-game-verified",
            "source": {"repository": "BlackoutBrannon/nuclear-option-mission-planner",
                       "path": source_path, "source_format": source["_format"],
                       "survey_file": source.get("_from"),
                       "survey_taken_utc": source.get("_surveyTakenUtc"),
                       "game_build": game_build,
                       "notes": "Observed side is from one survey, not a fixed faction assignment."},
            "counts": {c: sum(e["category"] == c for e in entries) for c in CATEGORIES},
            "entities": entries}


def validate_catalog(data):
    if data.get("format") != "nuclear-option-builtins-v1" or data.get("map_key") not in ("Terrain1", "Terrain_naval"):
        raise ValueError("not a supported Nuclear Option built-ins catalog")
    if data.get("status") != "external-survey-not-game-verified":
        raise ValueError("unverified survey status must be preserved")
    rows = data.get("entities")
    if not isinstance(rows, list):
        raise ValueError("entities must be a list")
    seen = set()
    for e in rows:
        if not isinstance(e, dict) or e.get("category") not in CATEGORIES:
            raise ValueError("bad entity/category")
        if e.get("id") != e["category"] + ":" + str(e.get("original_name")) or e["id"] in seen:
            raise ValueError("invalid or duplicate entity ID")
        seen.add(e["id"])
        if e.get("mission_authored") is not False or e.get("faction_status") != "not-established":
            raise ValueError("built-ins must not be promoted to authored/owned units")
        pos = e.get("position", {})
        if any(type(pos.get(k)) not in (int, float) or not math.isfinite(pos[k]) for k in ("x", "y", "z")):
            raise ValueError("nonfinite position")
        if e.get("observed_side") not in (None, "Boscali", "Primeva", "Neutral"):
            raise ValueError("unrecognized observed side")
    actual = {c: sum(x["category"] == c for x in rows) for c in CATEGORIES}
    if data.get("counts") != actual:
        raise ValueError("category counts mismatch")
    return data


def load(map_key):
    name = MAP_ALIASES.get(map_key)
    if not name:
        raise ValueError(f"unknown map {map_key!r}")
    with (HERE / (name + ".json")).open(encoding="utf-8") as f:
        return validate_catalog(json.load(f))


def nearby(map_key, x, z, radius, *, category=None):
    """Sorted nearest-to-farthest built-ins; x/z in mission metres."""
    if not all(math.isfinite(v) for v in (x, z, radius)) or radius < 0:
        raise ValueError("coordinates/radius must be finite and radius >= 0")
    if category is not None and category not in CATEGORIES:
        raise ValueError(f"unknown category {category!r}")
    out = []
    for e in load(map_key)["entities"]:
        if category and e["category"] != category:
            continue
        d = math.hypot(e["position"]["x"] - x, e["position"]["z"] - z)
        if d <= radius:
            out.append(dict(e, distance_m=round(d, 3)))
    return sorted(out, key=lambda e: (e["distance_m"], e["id"]))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--map", default="Terrain1", choices=sorted(MAP_ALIASES))
    p.add_argument("--near", nargs=2, type=float, metavar=("X", "Z"))
    p.add_argument("--radius", type=float, default=5000)
    p.add_argument("--category", choices=CATEGORIES)
    p.add_argument("--json", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--import-source", type=Path, help="MASK-format survey JSON; does not edit game missions")
    p.add_argument("--output", type=Path, help="output of --import-source, never overwrite checked-in data implicitly")
    p.add_argument("--game-build", help="explicit build if independently verified; otherwise null")
    a = p.parse_args()
    if a.import_source:
        if a.output is None:
            p.error("--import-source requires --output")
        src = json.loads(a.import_source.read_text(encoding="utf-8"))
        data = validate_catalog(normalize_source(src, map_key=a.map, source_path=str(a.import_source), game_build=a.game_build))
        if a.output.exists():
            p.error("output exists; choose a new path")
        a.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(a.output)
        return
    if a.check:
        for key in ("Terrain1", "Terrain_naval"):
            d = load(key)
            print(f"{key}: {len(d['entities'])} observed entities ({d['status']})")
        return
    result = nearby(a.map, *a.near, a.radius, category=a.category) if a.near else load(a.map)
    print(json.dumps(result, indent=2) if a.json else
          (f"{len(result)} nearby built-ins" if isinstance(result, list) else
           f"{result['map_key']}: {len(result['entities'])} built-ins ({result['status']})"))


if __name__ == "__main__":
    main()
