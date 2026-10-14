"""Convert between mission (x, z) coordinates and the in-game grid reference. Run directly to self-test."""
import json
import math
import os
import re
import sys

import maps

_COORDS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "world", "coordinates.json")
_GRID_RE = re.compile(r"^([A-P])([a-j])(\d{2}|[1-9]\d\d)\Z")


def _load():
    with open(_COORDS, encoding="utf-8") as f:
        return json.load(f)


def resolve_map(map_key):
    """Accept a map key, display name, alias or MapKey dict and return the canonical map key (tools/maps.py); an unknown name is returned unchanged so the caller can report it."""
    key = maps.canonical(map_key)
    if key is not None:
        return key
    if isinstance(map_key, dict):
        if map_key.get("Type") == "GameWorldPrefab":
            return map_key.get("Path")
        raise ValueError(f"not a known MapKey: {map_key!r}")
    return map_key


def _grid(map_name):
    table = _load()["maps"]
    name = resolve_map(map_name)
    if name not in table:
        raise ValueError(f"unknown map {map_name!r}; use " + ", ".join(maps.keys()) + " or a MapKey")
    return table[name]["grid"]


def encode(x, z, map_name="Terrain1"):
    g = _grid(map_name)
    col = math.floor((x - g["x_min"]) / g["cell_size_m"])
    row = math.floor((g["z_max"] - z) / g["cell_size_m"])
    if not (0 <= col < g["columns"] and 0 <= row < g["rows"]):
        raise ValueError(f"({x}, {z}) is outside the {map_name} grid")
    return f"{chr(65 + row // 10)}{chr(97 + row % 10)}{col:02d}"


def decode(grid, map_name="Terrain1"):
    """Return the (x, z) center of the grid cell."""
    g = _grid(map_name)
    m = _GRID_RE.match(grid)
    if not m:
        raise ValueError(f"invalid grid reference: {grid!r}")
    row = (ord(m.group(1)) - 65) * 10 + (ord(m.group(2)) - 97)
    col = int(m.group(3))
    if col >= g["columns"] or row >= g["rows"]:
        raise ValueError(f"{grid} is outside the {map_name} grid")
    return (g["x_min"] + (col + 0.5) * g["cell_size_m"], g["z_max"] - (row + 0.5) * g["cell_size_m"])


if __name__ == "__main__":
    failures = 0
    for map_name, entry in _load()["maps"].items():
        for e in entry["examples"]:
            got = encode(e["x"], e["z"], map_name)
            center = decode(e["grid"], map_name)
            near = abs(center[0] - e["x"]) <= 500 and abs(center[1] - e["z"]) <= 500
            ok = got == e["grid"] and near
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {map_name} ({e['x']}, {e['z']}) -> {got} (expected {e['grid']}), cell center {center}")
    print("all examples pass" if not failures else f"{failures} failures")
    sys.exit(1 if failures else 0)
