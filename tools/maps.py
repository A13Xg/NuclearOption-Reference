"""The one place that knows the maps' names: world/maps.json lists each map's key (the MapKey Path), display name and extra spellings; everything else asks here.

Usage: python tools/maps.py [NAME ...]      # print the canonical key and display name of each NAME (every map when none is given); exit 1 for an unknown name
The canonical key is the prefab name the game also accepts as a key (Terrain1, Terrain_naval, Terrain_inland1); it is what files, registries, terrain data and tool options use.
Display names (Heartland, Ignus Archipelago, Inverno) and aliases (Ignus, Inland, Inverno Highlands) are accepted on input and resolved to the key; match is case-insensitive.
"""
import json
import os
import sys

_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "world", "maps.json")
_cache = {}


def _data():
    if "d" not in _cache:
        with open(_FILE, encoding="utf-8") as f:
            d = json.load(f)
        names, display = {}, {}
        for m in d["maps"]:
            key = m["map_key"]["Path"]
            display[key] = m["name"]
            for spelling in [key, m["name"]] + list(m.get("aliases", [])):
                names[spelling.lower()] = key
        default = d["default_map_key"]
        by_name = {m["name"]: m["map_key"]["Path"] for m in d["maps"]}
        _cache["d"] = {"keys": tuple(m["map_key"]["Path"] for m in d["maps"]), "names": names, "display": display,
                       "default_key": by_name[default["loads"]], "default_map_key": (default["map_key"]["Type"], default["map_key"]["Path"])}
    return _cache["d"]


def keys():
    """The canonical keys, in the order of world/maps.json."""
    return _data()["keys"]


def display_name(key):
    return _data()["display"][key]


def canonical(value):
    """The canonical key for a key, display name, alias or MapKey dict ({"Type": "GameWorldPrefab", "Path": "Terrain1"}); None when unknown.
    A MapKey matches as in the game: by its Path alone, case-insensitively (the Type, a name or a number in editor files, is not compared),
    and an empty Path loads the default map (Heartland)."""
    d = _data()
    if isinstance(value, dict):
        p = value.get("Path")
        if p is None or p == "":
            return d["default_key"]
        return d["names"].get(p.strip().lower()) if isinstance(p, str) else None
    if isinstance(value, str):
        return d["names"].get(value.strip().lower())
    return None


def resolve(value):
    """Like canonical, but raises ValueError listing the valid names."""
    key = canonical(value)
    if key is None:
        raise ValueError(f"unknown map {value!r}; use " + " or ".join(f"{k} ({display_name(k)})" for k in keys()))
    return key


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", nargs="*", help="a map key, display name or alias")
    a = ap.parse_args(argv)
    bad = 0
    for n in a.name or keys():
        k = canonical(n)
        if k is None:
            print(f"{n}: unknown map")
            bad = 1
        else:
            print(f"{n} -> {k} ({display_name(k)})")
    return bad


if __name__ == "__main__":
    sys.exit(main())
