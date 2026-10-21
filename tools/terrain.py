"""Terrain height lookup from world/terrain (bilinear). Run directly for a self-test."""
import array
import gzip
import json
import os

import maps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERRAIN_DIR = os.path.join(ROOT, "world", "terrain")
_cache = {}


def _load(map_name):
    map_name = maps.canonical(map_name) or map_name  # a display name or alias also works
    if map_name not in _cache:
        with open(os.path.join(TERRAIN_DIR, "terrain.json"), encoding="utf-8") as f:
            meta = json.load(f)
        entry = meta["maps"][map_name]
        data = array.array("h")
        with gzip.open(os.path.join(TERRAIN_DIR, entry["file"]), "rb") as f:
            data.frombytes(f.read())
        _cache[map_name] = (data, entry["half_extent_m"], meta["format"]["width"])
    return _cache[map_name]


def in_bounds(map_name, x, z):
    """True when (x, z) lies inside the terrain data, edges included."""
    _, half, _ = _load(map_name)
    return -half <= x <= half and -half <= z <= half


def height_at(map_name, x, z):
    """Terrain height in meters (negative below sea level); None outside the terrain data (edges included)."""
    data, half, n = _load(map_name)
    if not (-half <= x <= half and -half <= z <= half):
        return None
    u = (x + half) / (2 * half) * (n - 1)
    r = (n - 1) - (z + half) / (2 * half) * (n - 1)
    c, rr = min(int(u), n - 2), min(int(r), n - 2)  # on the last row/column, interpolate from the final cell
    fu, fr = u - c, r - rr
    top = data[rr * n + c] * (1 - fu) + data[rr * n + c + 1] * fu
    bottom = data[(rr + 1) * n + c] * (1 - fu) + data[(rr + 1) * n + c + 1] * fu
    return top * (1 - fr) + bottom * fr


if __name__ == "__main__":
    for name in maps.keys():
        _, half, _ = _load(name)
        print(f"{name}: half extent {half} m | height at (0, 0): {height_at(name, 0, 0):.1f} m | outside: {height_at(name, half + 1, 0)}")
    print("Maris Airport area (13045, 19568):", round(height_at("Terrain1", 13045, 19568), 1), "m")


# ---- derived helpers (one definition for the validator, the builder and any generator) ---------------------------------------------

def max_within(map_name, x, z, radius, step=20.0):
    """Highest heightmap value on a lattice inside the disc of `radius` metres (spacing at most `step`; the lattice always reaches the radius).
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
    """Highest minus lowest heightmap value over a square grid of side 2 x radius (a flatness measure)."""
    lo, hi = 1e9, -1e9
    n = max(1, int(radius // step))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            v = height_at(map_name, x + i * step, z + j * step)
            if v is not None:
                lo, hi = min(lo, v), max(hi, v)
    return hi - lo if hi >= lo else None


def is_open_water(map_name, x, z, clear=100.0):
    """True if the heightmap is at most 0 m everywhere within `clear` metres (the validator's ships-clear-of-land test)."""
    return in_bounds(map_name, x, z) and max_within(map_name, x, z, clear) <= 0


def is_flat_land(map_name, x, z, radius=60.0, min_height=15.0, max_relief=6.0):
    """True if the ground is above min_height (well inland of a coast) and flat within radius (relief at most max_relief)."""
    if not in_bounds(map_name, x, z):
        return False
    r = relief(map_name, x, z, radius)
    return r is not None and r <= max_relief and height_at(map_name, x, z) > min_height and max_within(map_name, x, z, radius) > min_height


def why_not_flat(map_name, x, z, radius=60.0, min_height=15.0, max_relief=6.0):
    """'' when (x, z) is flat land, else the reason in numbers: outside the data, the height under the limit, or the relief over it."""
    if not in_bounds(map_name, x, z):
        return "outside the terrain data"
    h, r = height_at(map_name, x, z), relief(map_name, x, z, radius)
    if h is None or r is None:
        return "no terrain data there"
    if h <= min_height:
        return f"ground at {h:.0f} m, not above the {min_height:g} m a vehicle needs (water or a coast)"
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
    """Distance in metres from (x, z) to the nearest heightmap point at or below 0 m, in growing rings up to max_r; None if none within max_r."""
    import math
    r = 0.0
    while r <= max_r:
        n = max(1, int(2 * math.pi * r / step)) if r else 1
        for k in range(n):
            a = 2 * math.pi * k / n
            v = height_at(map_name, x + r * math.cos(a), z + r * math.sin(a))
            if v is not None and v <= 0:
                return r
        r += step
    return None


def distance_to_land(map_name, x, z, max_r=2000.0, step=20.0):
    """Distance in metres from (x, z) to the nearest heightmap point above 0 m, searched in growing rings up to max_r; None if none within max_r."""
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
