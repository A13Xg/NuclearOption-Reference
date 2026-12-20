"""Ground height lookup from world/terrain: grids sampled from the game's own terrain meshes (tools/extract/terrain.py), read by
bilinear interpolation. Run directly for a self-test."""
import array
import gzip
import json
import os

import maps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERRAIN_DIR = os.path.join(ROOT, "world", "terrain")
_cache = {}


def _load(map_name):
    """(data, entry, scale) for a map; entry holds x_min, x_max, z_min, z_max, step_m, columns and rows from terrain.json."""
    map_name = maps.canonical(map_name) or map_name  # a display name or alias also works
    if map_name not in _cache:
        with open(os.path.join(TERRAIN_DIR, "terrain.json"), encoding="utf-8") as f:
            meta = json.load(f)
        entry = meta["maps"][map_name]
        data = array.array("h")
        with gzip.open(os.path.join(TERRAIN_DIR, entry["file"]), "rb") as f:
            data.frombytes(f.read())
        if len(data) != entry["columns"] * entry["rows"]:
            raise ValueError(f"{entry['file']}: {len(data)} values, expected {entry['columns']} x {entry['rows']}")
        _cache[map_name] = (data, entry, meta["format"]["scale_m"])
    return _cache[map_name]


def extent(map_name):
    """(x_min, x_max, z_min, z_max) of the terrain data in metres."""
    _, e, _ = _load(map_name)
    return e["x_min"], e["x_max"], e["z_min"], e["z_max"]


def in_bounds(map_name, x, z):
    """True when (x, z) lies inside the terrain data, edges included."""
    _, e, _ = _load(map_name)
    return e["x_min"] <= x <= e["x_max"] and e["z_min"] <= z <= e["z_max"]


def height_at(map_name, x, z):
    """Ground height in metres above sea level (negative below it); None outside the terrain data (edges are inside)."""
    data, e, scale = _load(map_name)
    if not (e["x_min"] <= x <= e["x_max"] and e["z_min"] <= z <= e["z_max"]):
        return None
    n, rows, step = e["columns"], e["rows"], e["step_m"]
    u = (x - e["x_min"]) / step
    r = (e["z_max"] - z) / step
    c, rr = min(int(u), n - 2), min(int(r), rows - 2)  # on the last row/column, interpolate from the final cell
    fu, fr = u - c, r - rr
    i = rr * n + c
    top = data[i] * (1 - fu) + data[i + 1] * fu
    bottom = data[i + n] * (1 - fu) + data[i + n + 1] * fu
    return (top * (1 - fr) + bottom * fr) * scale


if __name__ == "__main__":
    for name in maps.keys():
        x0, x1, z0, z1 = extent(name)
        print(f"{name}: x {x0:g} to {x1:g} m, z {z0:g} to {z1:g} m | height at (0, 0): {height_at(name, 0, 0):.1f} m | outside: {height_at(name, x1 + 1, 0)}")
    print("Maris Airport area (13045, 19568):", round(height_at("Terrain1", 13045, 19568), 1), "m")


# ---- water above sea level (lakes, a reservoir, rivers: world/features.json "water", written by tools/extract/terrain.py) -----------

_water = {}


def _water_rows(map_name):
    map_name = maps.canonical(map_name) or map_name
    if map_name not in _water:
        with open(os.path.join(ROOT, "world", "features.json"), encoding="utf-8") as f:
            w = (json.load(f).get("maps", {}).get(map_name) or {}).get("water")
        rows = {}
        if w:
            for r, c0, c1, surface in w["runs"]:
                rows.setdefault(r, []).append((c0, c1, surface))
            _water[map_name] = (rows, w["step_m"], w["x_min"], w["z_max"])
        else:
            _water[map_name] = None
    return _water[map_name]


def has_water_layer(map_name):
    """True for a map with a layer of water above sea level (world/features.json; only Inverno has one)."""
    return bool(_water_rows(map_name))


def inland_water_at(map_name, x, z):
    """The surface height in metres of water above sea level (a lake, the reservoir, a river) at (x, z), or None where there is none.
    Read at the nearest point of the map's water layer (world/features.json; only Inverno has one)."""
    w = _water_rows(map_name)
    if not w:
        return None
    rows, step, x_min, z_max = w
    r, c = round((z_max - z) / step), round((x - x_min) / step)
    for c0, c1, surface in rows.get(r, ()):
        if c0 <= c <= c1:
            return surface
    return None


def is_water(map_name, x, z):
    """True over water: the sea (ground at or below 0 m) or water above sea level (inland_water_at). False outside the terrain data."""
    h = height_at(map_name, x, z)
    return h is not None and (h <= 0 or inland_water_at(map_name, x, z) is not None)


def inland_water_within(map_name, x, z, radius, step=30.0):
    """True if water above sea level lies within `radius` metres of (x, z) (a lattice of at most `step` m)."""
    import math
    if not _water_rows(map_name):
        return False
    n = max(1, math.ceil(radius / step))
    sp = radius / n
    return any(inland_water_at(map_name, x + i * sp, z + j * sp) is not None for i in range(-n, n + 1) for j in range(-n, n + 1)
               if (i * i + j * j) * sp * sp <= radius * radius * (1 + 1e-9))


# ---- derived helpers (one definition for the validator, the builder and any generator) ---------------------------------------------

def max_within(map_name, x, z, radius, step=20.0):
    """Highest ground height on a lattice inside the disc of `radius` metres (spacing at most `step`; the lattice always reaches the radius).
    Points outside the terrain data count as very low (-1e9)."""
    import math

    def h(px, pz):
        v = height_at(map_name, px, pz)
        return -1e9 if v is None else v
    best = h(x, z)
    n = max(1, math.ceil(radius / step))
    spacing = radius / n
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            dx, dz = i * spacing, j * spacing
            if dx * dx + dz * dz <= radius * radius * (1 + 1e-9):
                best = max(best, h(x + dx, z + dz))
    return best


def relief(map_name, x, z, radius, step=20.0):
    """Highest minus lowest ground height over a square grid of side 2 x radius (a flatness measure)."""
    lo, hi = 1e9, -1e9
    n = max(1, int(radius // step))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            v = height_at(map_name, x + i * step, z + j * step)
            if v is not None:
                lo, hi = min(lo, v), max(hi, v)
    return hi - lo if hi >= lo else None


def is_open_water(map_name, x, z, clear=100.0):
    """True if the ground is at most 0 m (sea) everywhere within `clear` metres (the validator's ships-clear-of-land test)."""
    return in_bounds(map_name, x, z) and max_within(map_name, x, z, clear) <= 0


def is_flat_land(map_name, x, z, radius=60.0, min_height=15.0, max_relief=6.0):
    """True if the ground is above min_height and flat within radius (relief at most max_relief). The defaults are design margins, kept in December 2026
    when the ground grid was replaced: 15 m keeps auto sites clear of the coast (not a measured limit: vehicles held at 2-7 m in play and the game's own
    missions use lower ground; the compiler warns only below 2 m), and 6 m is the relief of the runway strip that tested fine (tanks on 37-43 m of relief fell or never moved)."""
    if not in_bounds(map_name, x, z):
        return False
    r = relief(map_name, x, z, radius)
    return (r is not None and r <= max_relief and height_at(map_name, x, z) > min_height and max_within(map_name, x, z, radius) > min_height
            and not inland_water_within(map_name, x, z, radius))


def why_not_flat(map_name, x, z, radius=60.0, min_height=15.0, max_relief=6.0):
    """'' when (x, z) is flat land, else the reason in numbers: outside the data, the height under the limit, or the relief over it."""
    if not in_bounds(map_name, x, z):
        return "outside the terrain data"
    h, r = height_at(map_name, x, z), relief(map_name, x, z, radius)
    if h is None or r is None:
        return "no terrain data there"
    if h <= min_height:
        return f"ground at {h:.0f} m, not above the {min_height:g} m a vehicle needs (water or a coast)"
    if inland_water_at(map_name, x, z) is not None:
        return f"water above sea level (a lake, the reservoir or a river; surface {inland_water_at(map_name, x, z):.0f} m)"
    if inland_water_within(map_name, x, z, radius):
        return f"water above sea level (a lake, the reservoir or a river) within {radius:g} m"
    if max_within(map_name, x, z, radius) <= min_height:
        return f"land within {radius:g} m dips to {min_height:g} m or less (a coast)"
    if r > max_relief:
        return f"{r:.0f} m of relief within {radius:g} m, over the {max_relief:g} m allowed"
    return ""


def nearest_flat_land(map_name, x, z, max_r=6000.0, step=200.0, **kw):
    """(x, z, distance_m) of the closest flat-land site found in growing rings around (x, z), or None within max_r."""
    import math
    r = 0.0
    while r <= max_r:
        n = max(1, int(2 * math.pi * r / step)) if r else 1
        for k in range(n):
            a = 2 * math.pi * k / n
            px, pz = x + r * math.cos(a), z + r * math.sin(a)
            if is_flat_land(map_name, px, pz, **kw):
                return round(px), round(pz), round(r)
        r += step
    return None


def distance_to_water(map_name, x, z, max_r=300.0, step=25.0):
    """Distance in metres from (x, z) to the nearest water (ground at or below 0 m, or water above sea level), in growing rings up to max_r; None if none within max_r."""
    import math
    r = 0.0
    while r <= max_r:
        n = max(1, int(2 * math.pi * r / step)) if r else 1
        for k in range(n):
            a = 2 * math.pi * k / n
            px, pz = x + r * math.cos(a), z + r * math.sin(a)
            v = height_at(map_name, px, pz)
            if v is not None and (v <= 0 or inland_water_at(map_name, px, pz) is not None):
                return r
        r += step
    return None


def distance_to_land(map_name, x, z, max_r=2000.0, step=20.0):
    """Distance in metres from (x, z) to the nearest grid point above 0 m (land), searched in growing rings up to max_r; None if none within max_r."""
    import math
    r = 0.0
    while r <= max_r:
        n = max(1, int(2 * math.pi * r / step)) if r else 1
        for k in range(n):
            a = 2 * math.pi * k / n
            v = height_at(map_name, x + r * math.cos(a), z + r * math.sin(a))
            if v is not None and v > 0:
                return r
        r += step
    return None
