"""Named places and regions of each map (world/places.json, written by tools/extract/places.py) and the road and town sites
of world/features.json. Standard library only.

A place has a name, a source ("game": the game's own name; "repository label": our descriptive label, never the game's name),
a kind (landmass, part, lobe, island, sea, inland sea, channel, inlet, high ground, flat zone, town, bridge, airbase, site,
road network), a centre [x, z] and an extent or radius. Names resolve case-insensitively; aliases count.
"""
import difflib
import json
import math
import os

import maps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLACES_FILE = os.path.join(ROOT, "world", "places.json")
FEATURES_FILE = os.path.join(ROOT, "world", "features.json")
ROAD_STEP_M = 100.0     # road sites are offered every 100 m along the game's road centrelines
BRIDGE_CLEAR_M = 150.0  # a road site this close to a bridge counts as on the bridge
_cache = {}


def _json(path):
    if path not in _cache:
        with open(path, encoding="utf-8") as f:
            _cache[path] = json.load(f)
    return _cache[path]


def _map(map_name):
    return maps.canonical(map_name) or map_name


def data(map_name):
    """The world/places.json entry of a map (places and lookup layers)."""
    return _json(PLACES_FILE)["maps"][_map(map_name)]


def all_places(map_name):
    return data(map_name)["places"]


def _names(p):
    return [p["name"]] + list(p.get("aliases", []))


class PlaceNotFound(ValueError):
    def __init__(self, msg, suggestions=()):
        super().__init__(msg)
        self.suggestions = list(suggestions)


def find(map_name, name):
    """The place called `name` (case-insensitive; aliases count) on a map. Raises PlaceNotFound with 'did you mean' suggestions."""
    if not isinstance(name, str) or not name.strip():
        raise PlaceNotFound("a place name must be a non-empty string")
    want = " ".join(name.split()).lower()
    ps = all_places(map_name)
    for p in ps:
        if want in (n.lower() for n in _names(p)):
            return p
    every = [n for p in ps for n in _names(p)]
    low = {n.lower(): n for n in every}
    close = [low[c] for c in difflib.get_close_matches(want, list(low), n=4, cutoff=0.5)]
    close += [n for n in every if want in n.lower() and n not in close][:4 - len(close)] if len(close) < 4 else []
    hint = f" Did you mean {', '.join(repr(c) for c in close)}?" if close else ""
    raise PlaceNotFound(f"no place {name!r} on {_map(map_name)}.{hint} List them with: python tools/catalogUse.py places {_map(map_name)}", close)


def _layer_id(map_name, layer, x, z):
    d = data(map_name)
    L = d["layers"]
    cell = L["cell_m"]
    c, r = int(round((x - d["x_min"]) / cell)), int(round((d["z_max"] - z) / cell))
    key = ("rows", _map(map_name), layer)
    if key not in _cache:
        rows = []
        for s in L[layer]:
            row = []
            for run in s.split(","):
                v, _, n = run.partition("*")
                row += [int(v)] * (int(n) if n else 1)
            rows.append(row)
        _cache[key] = rows
    rows = _cache[key]
    if 0 <= r < len(rows) and 0 <= c < len(rows[r]):
        v = rows[r][c]
        return v if v >= 0 else None
    return None


def _poly_contains(poly, x, z):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            inside = not inside
    return inside


LAYER_OF = {"landmass": "land", "part": "land", "lobe": "land", "island": "land", "sea": "water", "inland sea": "water", "channel": "water",
            "inlet": "water", "high ground": "relief", "flat zone": "relief"}


def contains(map_name, place, x, z):
    """True when (x, z) is inside the place: its cells (regions, about 400 m), its polygons (towns) or its radius (airbases, sites)."""
    k = place["kind"]
    if k in LAYER_OF:
        ps = all_places(map_name)
        pid = _layer_id(map_name, LAYER_OF[k], x, z)
        while pid is not None:
            if pid == place["id"]:
                return True
            parent = ps[pid].get("part_of")   # a part or lobe lies inside its landmass
            pid = next((q["id"] for q in ps if q["name"] == parent), None) if parent else None
        return False
    if k == "town":
        return any(_poly_contains(pl, x, z) for pl in place["polygons"])
    if "radius_m" in place:
        return math.hypot(x - place["centre"][0], z - place["centre"][1]) <= place["radius_m"]
    return False   # bridges and road networks are lines: use distance_m


def radius_m(place):
    """About how far the place reaches from its centre, in metres."""
    if "radius_m" in place:
        return float(place["radius_m"])
    e = place.get("extent")
    if not e:
        return 1000.0
    return max(500.0, 0.5 * math.hypot(e[2] - e[0], e[3] - e[1]))


def where(map_name, x, z):
    """[(place, 'in' | 'near', distance_m)] for (x, z): every place it is in (largest first), then the nearest named places within 5 km."""
    ps = all_places(map_name)
    inside = [p for p in ps if p["kind"] not in ("road network",) and contains(map_name, p, x, z)]
    inside.sort(key=lambda p: -p.get("area_km2", 0))
    out = [(p, "in", 0) for p in inside]
    near = []
    for p in ps:
        if p in inside or p["kind"] in ("landmass", "part", "lobe", "sea", "inland sea", "road network", "high ground", "flat zone"):
            continue
        d = distance_m(p, x, z)
        if d <= 5000:
            near.append((p, "near", round(d)))
    near.sort(key=lambda t: t[2])
    return out + near[:6]


def distance_m(place, x, z):
    """Distance from (x, z) to the place: to its edge for towns and bridges, to its centre otherwise."""
    if place["kind"] == "town":
        return min(math.hypot(x - a, z - b) for pl in place["polygons"] for a, b in pl)
    if place["kind"] == "bridge":
        (ax, az), (bx, bz) = place["segment"]
        dx, dz = bx - ax, bz - az
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz or 1)))
        return math.hypot(x - ax - t * dx, z - az - t * dz)
    return math.hypot(x - place["centre"][0], z - place["centre"][1])


def nearby(map_name, x, z, km=10.0, kind=None):
    """[(place, distance_m)] within km of (x, z), nearest first; kind filters (e.g. 'town', 'airbase')."""
    out = []
    for p in all_places(map_name):
        if kind and p["kind"] != kind:
            continue
        d = 0.0 if p["kind"] in LAYER_OF and contains(map_name, p, x, z) else distance_m(p, x, z)
        if d <= km * 1000:
            out.append((p, round(d)))
    return sorted(out, key=lambda t: t[1])


# ---- road and town sites (world/features.json) ---------------------------------------------------------------------

def features(map_name):
    return _json(FEATURES_FILE)["maps"][_map(map_name)]


def road_points(map_name, bridges=False):
    """[(x, z, heading_deg)] every ROAD_STEP_M along the game's road centrelines; points on or within BRIDGE_CLEAR_M of a bridge are left out
    unless bridges is True."""
    key = ("road", _map(map_name), bool(bridges))
    if key in _cache:
        return _cache[key]
    f = features(map_name)
    segs = [(b["from"], b["to"]) for b in f["bridges"]]

    def on_bridge(x, z):
        for (ax, az), (bx, bz) in segs:
            dx, dz = bx - ax, bz - az
            t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz or 1)))
            if math.hypot(x - ax - t * dx, z - az - t * dz) < BRIDGE_CLEAR_M:
                return True
        return False
    pts = []
    for r in f["roads"]:
        if r["bridge"] and not bridges:
            continue
        carry = 0.0
        for (x1, z1, *_), (x2, z2, *_) in zip(r["points"], r["points"][1:]):
            L = math.hypot(x2 - x1, z2 - z1)
            if L <= 0:
                continue
            head = math.degrees(math.atan2(x2 - x1, z2 - z1)) % 360
            s = carry
            while s < L:
                x, z = x1 + (x2 - x1) * s / L, z1 + (z2 - z1) * s / L
                if bridges or not on_bridge(x, z):
                    pts.append((round(x), round(z), round(head)))
                s += ROAD_STEP_M
            carry = s - L
    _cache[key] = pts
    return pts


def towns(map_name):
    return [p for p in all_places(map_name) if p["kind"] == "town"]


def in_town(map_name, x, z):
    """The town place (x, z) stands in, or None."""
    return next((t for t in towns(map_name) if _poly_contains_any(t, x, z)), None)


def _poly_contains_any(t, x, z):
    e = t["extent"]
    return e[0] <= x <= e[2] and e[1] <= z <= e[3] and any(_poly_contains(pl, x, z) for pl in t["polygons"])


# ---- airfield sites (world/features.json airbases) -----------------------------------------------------------------
APRON_RUNWAY_CLEAR_M = 40.0   # design margin beyond each runway's half width: wingtips of an aircraft on the centreline (not measured)
APRON_TAXI_CLEAR_M = 30.0     # design margin from each taxi line (not measured)
APRON_STEP_M = 20.0           # the ground grid's own step
APRON_POINT_CLEAR_M = 30.0    # design margin from each service point and vertical landing point, where aircraft stop (not measured)


def _seg_dist(x, z, a, b):
    (ax, az), (bx, bz) = a[:2], b[:2]
    dx, dz = bx - ax, bz - az
    t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz or 1)))
    return math.hypot(x - ax - t * dx, z - az - t * dz)


def airfield(map_name, name):
    """The game's own layout of a native airbase (runways, service points, taxi lines) by its registry or display name, or None."""
    for a in features(map_name)["airbases"]:
        if name in (a["unique_name"], a["display_name"]):
            return a
    return None


def airfield_names(map_name):
    return sorted(a["unique_name"] for a in features(map_name)["airbases"])


APRON_FIELD_M = 3000.0        # a service point farther than this from its airbase's centre is not that airfield's (Island5 Airstrip lists Ashwood's, 42.7 km away: airbase.opal-service-point)


def field_points(field):
    """[(x, z)] of the airfield's own service points: those within APRON_FIELD_M of its centre."""
    cx, cz = field["center"][:2]
    return [(p[0], p[1]) for p in field["service_points"] if math.hypot(p[0] - cx, p[1] - cz) <= APRON_FIELD_M]


def on_any_runway(map_name, x, z, clear=APRON_RUNWAY_CLEAR_M):
    """True if (x, z) is on one of the map's native runways (its width plus `clear` each side)."""
    return any(_seg_dist(x, z, r["start"][:2], r["end"][:2]) < r["width_m"] / 2 + clear for f in features(map_name)["airbases"] for r in f["runways"])


def on_any_taxiway(map_name, x, z, clear=APRON_TAXI_CLEAR_M):
    """True if (x, z) is within `clear` of a taxi line of one of the map's native airbases."""
    return any(_seg_dist(x, z, p[:2], q[:2]) < clear for f in features(map_name)["airbases"] if math.hypot(x - f["center"][0], z - f["center"][1]) < 6000
               for line in f["taxi_lines"] for p, q in zip(line, line[1:]))


def on_airfield_paths(field, x, z, runway_clear=APRON_RUNWAY_CLEAR_M, taxi_clear=APRON_TAXI_CLEAR_M, point_clear=APRON_POINT_CLEAR_M):
    """True if (x, z) is on a runway (its width plus runway_clear each side), within taxi_clear of a taxi line, or within point_clear of a service
    point or vertical landing point of the airfield: everywhere its aircraft move or stop."""
    if any(math.hypot(x - p[0], z - p[1]) < point_clear for p in field["service_points"] + field["vertical_landing_points"]):
        return True
    if any(_seg_dist(x, z, r["start"][:2], r["end"][:2]) < r["width_m"] / 2 + runway_clear for r in field["runways"]):
        return True
    return any(_seg_dist(x, z, (p[0], p[1]), (q[0], q[1])) < taxi_clear for line in field["taxi_lines"] for p, q in zip(line, line[1:]))


def apron_candidates(map_name, field, radius=600.0, step=APRON_STEP_M):
    """[(x, z, d)] grid points within `radius` of any of the airfield's service points, nearest service point first (d metres from it).
    Callers filter for flat ground, runways and taxi lines and occupied spots."""
    sps = field_points(field) or [tuple(field["center"][:2])]
    seen, out = set(), []
    n = int(radius // step)
    for sx, sz in sps:
        bx, bz = round(sx / step) * step, round(sz / step) * step
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x, z = bx + i * step, bz + j * step
                if (x, z) in seen:
                    continue
                d = min(math.hypot(x - a, z - b) for a, b in sps)
                if d <= radius:
                    seen.add((x, z))
                    out.append((x, z, d))
    out.sort(key=lambda p: p[2])
    return out
