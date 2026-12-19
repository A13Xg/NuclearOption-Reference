"""Rebuild world/places.json: the regions and named places of each map.

Maintainer tool, like tools/extract/terrain.py. It never runs in CI or in the tests.

    python tools/extract/places.py [--missions DIR] [--game "C:/.../Nuclear Option"]

Inputs, all from the game:
- world/terrain (the ground grids) and world/features.json (roads, bridges, built-up areas, native airbases),
  both written by tools/extract/terrain.py;
- the game's 45 built-in missions: a folder of their JSON (--missions), or read from resources.assets
  with UnityPy when no folder is given.

What it writes, per map:
- regions derived from the ground grid (no names in the game): landmasses, lobes (parts of a landmass
  joined by necks under 4 km wide), islands, seas, channels and inlets, high ground and flat zones;
- towns (the map's building sets), bridges, road networks and the native airbases;
- every place the game names with a position: native airbases (the map prefab), the custom airbases of
  the built-in missions (supply points, plants, camps), and the few places named in mission text whose
  position follows from a named anchor (MENTIONS below; each quote is checked against the mission text).
Each place carries "source": "game" (the game's own name) or "repository label" (our descriptive label;
never the game's name), and its evidence. Where the game names a region, that name is used.
The game's map assets name only the airbases (a byte search of sharedassets1.assets finds no other
place names); every other game name here comes from the missions.

Needs numpy and scipy (and UnityPy without --missions): pip install -r requirements-extract.txt.
"""
import argparse
import glob
import json
import math
import os
import re
import sys

try:
    import numpy as np
    from scipy import ndimage
except ImportError as e:  # pragma: no cover - maintainer tool
    sys.exit(f"tools/extract/places.py needs numpy and scipy ({e}). pip install -r requirements-extract.txt")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import maps  # noqa: E402
import terrain  # noqa: E402  (the product's grid reader)

DEFAULT_GAME = r"C:/Program Files (x86)/Steam/steamapps/common/Nuclear Option"
UNITY_VERSION = "6000.3.28f1"
MAPS = ("Terrain1", "Terrain_naval", "Terrain_inland1")
CELL = 0.2           # km per analysed cell
LAYER_SUB = 2        # the lookup layers: every 2nd analysed cell, 400 m
NECK_CELLS = 10      # erosion of 10 cells (2 km) cuts necks under 4 km wide into lobes
SEA_ERODE = 7        # water necks under about 3 km are channels
GAME = "game"
LABEL = "repository label"

# Places named in mission text whose position follows from an anchor the game also names.
MENTIONS = [
    {"name": "Boscali Island", "map": "Terrain1", "kind": "island", "mission": "06. Bridge Defense",
     "quote": "the bridge to Boscali Island", "anchor": "South Boscali General Aviation",
     "how": "the land the mission's civilian airstrip (South Boscali General Aviation) stands on; the same message names the bridge to it"},
    {"name": "Vigil Cay", "map": "Terrain1", "kind": "island", "mission": "Breakout",
     "quote": "surrendering Vigil Cay", "anchor": "Vigil Cay Naval Airbase",
     "how": "the land Vigil Cay Naval Airbase stands on"},
    {"name": "Broken Atoll", "map": "Terrain_naval", "kind": "island", "mission": "15. Breaking the Atoll",
     "quote": "fortified Broken Atoll", "anchor": "Broken Atoll Airbase", "aliases": ["The Atoll"],
     "how": "the land Broken Atoll Airbase stands on"},
    {"name": "Central Inlet", "map": "Terrain_naval", "kind": "inlet", "mission": "15. Breaking the Atoll",
     "quote": "Central Inlet", "anchor_units": "Priority Target Inlet Base",
     "how": "the mission's 'Priority Target Inlet Base' units (its naval garrison 'near the central inlet'); centre = their mean"},
    {"name": "Agrapol City", "map": "Terrain1", "kind": "town", "mission": "11. Expedition",
     "quote": "Agrapol City Supply Point", "anchor": "Agrapol City Supply Point",
     "how": "the built-up area nearest the game's 'Agrapol City Supply Point' (within 3 km)"},
]


# ---- the missions ----------------------------------------------------------------------------------------------------

def missions(folder, game):
    """{name: mission dict} of the built-in missions."""
    out = {}
    if folder:
        for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
            with open(f, encoding="utf-8") as fh:
                out[os.path.basename(f)[:-5]] = json.load(fh)
        return out
    import UnityPy  # pragma: no cover - maintainer path
    UnityPy.config.FALLBACK_UNITY_VERSION = UNITY_VERSION
    env = UnityPy.load(os.path.join(game, "NuclearOption_Data", "resources.assets"))
    for o in env.objects:
        if o.type.name == "TextAsset":
            d = o.read()
            text = d.m_Script if isinstance(d.m_Script, str) else d.m_Script.decode("utf-8", "replace")
            if '"JsonVersion"' in text[:200]:
                out[d.m_Name] = json.loads(text)
    return out


def map_of(m):
    """The canonical key of a mission's map, matched as the game does (tools/maps.py): Path alone, an empty Path is Heartland."""
    return maps.canonical(m.get("MapKey") or {"Path": ""})


def mission_text(m):
    bits = []

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            bits.append(o)
    walk(m)
    return "\n".join(bits)


def mission_airbases(ms):
    """Custom airbases of the built-in missions: {(map, display name): {...}} (carriers excluded)."""
    out = {}
    for mis, m in ms.items():
        for a in m.get("airbases") or []:
            if a.get("UniqueName", "").startswith("<UNIT_AIRBASE>") or not a.get("DisplayName"):
                continue
            c = a.get("Center") or {}
            r = out.setdefault((map_of(m), a["DisplayName"]), {"unique": set(), "missions": set(), "centres": [], "range": a.get("CaptureRange") or 0})
            r["unique"].add(a["UniqueName"])
            r["missions"].add(mis)
            r["centres"].append((c.get("x", 0.0), c.get("z", 0.0)))
    return out


# ---- geometry helpers ------------------------------------------------------------------------------------------------

def compass(x, z, ext):
    x0, x1, z0, z1 = ext
    fx, fz = (x - x0) / (x1 - x0), (z - z0) / (z1 - z0)
    ns = "north" if fz > 2 / 3 else "south" if fz < 1 / 3 else ""
    ew = "east" if fx > 2 / 3 else "west" if fx < 1 / 3 else ""
    return "-".join(p for p in (ns, ew) if p) or "central"


def poly_contains(poly, x, z):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, z1 = poly[i]
        x2, z2 = poly[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            inside = not inside
    return inside


class Grid:
    def __init__(self, mp):
        data, e, scale = terrain._load(mp)
        full = np.frombuffer(data.tobytes(), dtype="<i2").reshape(e["rows"], e["columns"]).astype(np.float32) * scale
        self.step = CELL * 1000   # every analysed cell is 200 m on every map
        k = self.step / e["step_m"]
        if k == int(k):
            self.h = full[::int(k), ::int(k)]
        else:   # a grid whose step does not divide 200 m (Inverno, 30 m): read it at 200 m by bilinear interpolation
            rows, cols = int((e["rows"] - 1) / k) + 1, int((e["columns"] - 1) / k) + 1
            rr, cc = np.meshgrid(np.arange(rows) * k, np.arange(cols) * k, indexing="ij")
            self.h = ndimage.map_coordinates(full, [rr, cc], order=1).astype(np.float32)
        self.e = e
        self.ext = (e["x_min"], e["x_max"], e["z_min"], e["z_max"])

    def xz(self, r, c):
        return self.e["x_min"] + c * self.step, self.e["z_max"] - r * self.step

    def rc(self, x, z):
        return int(round((self.e["z_max"] - z) / self.step)), int(round((x - self.e["x_min"]) / self.step))

    def describe(self, mask):
        rr, cc = np.nonzero(mask)
        xs, zs = self.e["x_min"] + cc * self.step, self.e["z_max"] - rr * self.step
        return {"centre": [int(round(xs.mean())), int(round(zs.mean()))],
                "extent": [int(xs.min()), int(zs.min()), int(xs.max()), int(zs.max())],
                "area_km2": round(float(mask.sum()) * CELL * CELL, 1)}


def label(mask):
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    return lab, n


# ---- the derivation --------------------------------------------------------------------------------------------------

def derive(mp, feats, ms, mab):
    g = Grid(mp)
    h = g.h
    land = h > 0
    places, layers = [], {k: np.full(h.shape, -1, dtype=np.int32) for k in ("land", "water", "relief")}

    def add(p, layer=None, mask=None):
        p["id"] = len(places)
        places.append(p)
        if layer is not None:
            free = mask if p["kind"] in ("part", "lobe") else mask & (layers[layer] < 0)   # a part or lobe takes its cells from its landmass
            layers[layer][free] = p["id"]
        return p

    # named anchors: native airbases first (the map prefab names them)
    anchors = {}
    for a in feats["airbases"]:
        anchors[a["display_name"]] = (a["center"][0], a["center"][1])
    for (m, name), r in mab.items():
        if m == mp and name not in anchors:
            cx = sum(c[0] for c in r["centres"]) / len(r["centres"])
            cz = sum(c[1] for c in r["centres"]) / len(r["centres"])
            anchors[name] = (cx, cz)
    mention = {mm["anchor"]: mm for mm in MENTIONS if mm["map"] == mp and "anchor" in mm and mm["kind"] == "island"}

    def compname(cmask, kind):
        """A game name for a land piece when a MENTION's anchor stands on it."""
        for an, mm in mention.items():
            if an in anchors:
                r, c = g.rc(*anchors[an])
                rr = [(r + dr, c + dc) for dr in range(-3, 4) for dc in range(-3, 4)]
                if any(0 <= a < h.shape[0] and 0 <= b < h.shape[1] and cmask[a, b] for a, b in rr):
                    return mm
        return None

    # land: landmasses (over 300 km2), their lobes, islands (0.5-300 km2)
    lab, n = label(land)
    sizes = ndimage.sum(land, lab, range(1, n + 1)) * CELL * CELL
    order = sorted(range(1, n + 1), key=lambda i: -sizes[i - 1])
    used = {}
    game_names = set()

    for gn in list(anchors) + [mm["name"] for mm in MENTIONS if mm["map"] == mp]:
        used[gn.lower()] = 1   # a label never repeats a game name, in any case
        game_names.add(gn.lower())

    def uniq(base):
        if base.lower() in game_names:   # not a numbered twin of a game name ("central inlet 2" beside the game's Central Inlet)
            base = re.sub(r"^central\b", "mid-island", base) if base.lower().startswith("central") else f"other {base}"
        k = base.lower()
        used[k] = used.get(k, 0) + 1
        return base if used[k] == 1 else f"{base} {used[k]}"
    for i in order:
        if sizes[i - 1] < 0.5:
            continue
        cm = lab == i
        d = g.describe(cm)
        big = sizes[i - 1] >= 300
        kind = "landmass" if big else "island"
        mm = compname(cm, kind)
        hi = float(h[cm].max())
        rr, cc = np.unravel_index(np.argmax(np.where(cm, h, -1e9)), h.shape)
        d["highest_m"], d["highest_at"] = round(hi), [int(v) for v in g.xz(rr, cc)]
        on = sorted(nm for nm, (x, z) in anchors.items() if 0 <= g.rc(x, z)[0] < h.shape[0] and 0 <= g.rc(x, z)[1] < h.shape[1] and cm[g.rc(x, z)])
        ev = {"derived": f"connected land above 0 m on the 200 m sample of the ground grid, {d['area_km2']} km2"}
        if on:
            ev["named_places_on_it"] = on
        if mm:
            p = {"name": mm["name"], "source": GAME, "kind": kind, **d,
                 "evidence": {**ev, "game_text": {"mission": mm["mission"], "quote": mm["quote"]}, "position_from": mm["how"]}}
            if mm.get("aliases"):
                p["aliases"] = mm["aliases"]
        else:
            nm = uniq("main landmass" if i == order[0] and big else f"{compass(*d['centre'], g.ext)} {kind}")
            p = {"name": nm, "source": LABEL, "kind": kind, **d, "evidence": ev}
        p = add(p, "land", cm)
        if big:   # lobes: erode the necks away, then give every cell to the nearest core
            core = ndimage.binary_erosion(cm, iterations=NECK_CELLS)
            cl, cn = label(core)
            keep = [j for j in range(1, cn + 1) if (cl == j).sum() * CELL * CELL >= 80]
            if len(keep) > 1:
                cores = np.isin(cl, keep)
                _, (ir, ic) = ndimage.distance_transform_edt(~cores, return_indices=True)
                owner = cl[ir, ic]
                for j in keep:
                    lm = cm & (owner == j)
                    ld = g.describe(lm)
                    add({"name": uniq(f"{compass(*ld['centre'], g.ext)} lobe"), "source": LABEL, "kind": "lobe", "part_of": p["name"], **ld,
                         "evidence": {"derived": "part of the landmass joined to the rest by necks under 4 km wide (erosion by 2 km), each cell given to the nearest core"}},
                        "land", lm)
            elif sizes[i - 1] >= 1000:   # one compact mass (no necks under 4 km): name its parts by the thirds of its own extent
                x0, z0, x1, z1 = d["extent"]
                rr, cc = np.indices(h.shape)
                xs, zs = g.e["x_min"] + cc * g.step, g.e["z_max"] - rr * g.step
                for part in ("north-west", "north", "north-east", "west", "central", "east", "south-west", "south", "south-east"):
                    fx, fz = (xs - x0) / max(1, x1 - x0), (zs - z0) / max(1, z1 - z0)
                    ns = np.where(fz > 2 / 3, "north", np.where(fz < 1 / 3, "south", ""))
                    ew = np.where(fx > 2 / 3, "east", np.where(fx < 1 / 3, "west", ""))
                    want_ns = "north" if part.startswith("north") else "south" if part.startswith("south") else ""
                    want_ew = "east" if part.endswith("east") else "west" if part.endswith("west") else ""
                    lm = cm & (ns == want_ns) & (ew == want_ew)
                    if lm.sum() * CELL * CELL < 100:
                        continue
                    ld = g.describe(lm)
                    add({"name": uniq(f"{part} part of the {p['name']}" if p["source"] == LABEL else f"{part} part of {p['name']}"), "source": LABEL, "kind": "part",
                         "part_of": p["name"], **ld,
                         "evidence": {"derived": "a third of the landmass's own extent each way (it has no necks under 4 km wide to split it into lobes)"}}, "land", lm)
    # water: seas (wide water), channels (narrow water joining two of them) and inlets (narrow water off one)
    inb = np.ones(h.shape, bool)
    water = (h <= 0) & inb
    wide = ndimage.binary_erosion(water, iterations=SEA_ERODE, border_value=1)
    wl, wn = label(wide)
    bodies = []
    for j in range(1, wn + 1):
        core = wl == j
        if core.sum() * CELL * CELL < 30:
            continue
        body = water & ndimage.binary_dilation(core, iterations=SEA_ERODE + 1)
        edge = body[0, :].any() or body[-1, :].any() or body[:, 0].any() or body[:, -1].any()
        bodies.append((body, edge))
    bodies.sort(key=lambda b: -b[0].sum())
    for k, (body, edge) in enumerate(bodies):
        d = g.describe(body)
        kind = "sea" if edge else "inland sea"
        nm = uniq("open sea" if edge and mp == "Terrain_naval" else f"{compass(*d['centre'], g.ext)} sea" if edge else "inland sea")
        bid = add({"name": nm, "source": LABEL, "kind": kind, **d,
                   "evidence": {"derived": "water (ground at or below 0 m) wider than about 3 km" + (", reaching the map's edge" if edge else ", enclosed by land")}},
                  "water", body)["id"]
        bodies[k] = (body, edge, bid)
    rest = water & (layers["water"] < 0)
    rl, rn = label(rest)
    for j in range(1, rn + 1):
        m = rl == j
        if m.sum() * CELL * CELL < 0.5:
            continue
        near = ndimage.binary_dilation(m, iterations=2)
        touch = sorted({b[2] for b in bodies if (near & b[0]).any()})
        d = g.describe(m)
        mm = next((x for x in MENTIONS if x["map"] == mp and x["kind"] == "inlet"), None)
        if mm and len(touch) < 2:
            pts = [u for x in ms.values() if map_of(x) == mp for cat in ("vehicles", "ships", "buildings") for u in x.get(cat) or []
                   if re.sub(r"_\d+$", "", u.get("UniqueName", "")) == mm["anchor_units"]]
            if pts:
                cx = sum(u["globalPosition"]["x"] for u in pts) / len(pts)
                cz = sum(u["globalPosition"]["z"] for u in pts) / len(pts)
                r, c = g.rc(cx, cz)
                win = m[max(0, r - 10):r + 11, max(0, c - 10):c + 11]
                if win.any():
                    add({"name": mm["name"], "source": GAME, "kind": "inlet", **d,
                         "evidence": {"derived": "narrow water off one sea", "game_text": {"mission": mm["mission"], "quote": mm["quote"]},
                                      "position_from": mm["how"], "anchor_centre": [round(cx), round(cz)]}}, "water", m)
                    continue
        kind = "channel" if len(touch) >= 2 else "inlet"
        if kind == "inlet" and m.sum() * CELL * CELL < 3:
            continue
        add({"name": uniq(f"{compass(*d['centre'], g.ext)} {kind}"), "source": LABEL, "kind": kind, **d,
             "evidence": {"derived": "water narrower than about 3 km" + (f" joining {', '.join(places[t]['name'] for t in touch)}" if len(touch) >= 2 else "")}},
            "water", m)
    # relief: high ground (the top 15 % of the land) and flat zones (relief within 200 m at most 10 m, above 15 m)
    hl = h[land]
    thr = float(np.percentile(hl, 85))
    high = land & (h >= thr)
    hlab, hn = label(high)
    min_hi = 15 if mp == "Terrain1" else 3
    for j in sorted(range(1, hn + 1), key=lambda j: -(hlab == j).sum()):
        m = hlab == j
        if m.sum() * CELL * CELL < min_hi:
            continue
        d = g.describe(m)
        rr, cc = np.unravel_index(np.argmax(np.where(m, h, -1e9)), h.shape)
        d["highest_m"], d["highest_at"] = round(float(h[rr, cc])), [int(v) for v in g.xz(rr, cc)]
        add({"name": uniq(f"{compass(*d['centre'], g.ext)} high ground"), "source": LABEL, "kind": "high ground", **d,
             "evidence": {"derived": f"land at or above {thr:.0f} m (the map's top 15 % of land heights), {d['area_km2']} km2"}}, "relief", m)
    rel = ndimage.maximum_filter(h, size=3) - ndimage.minimum_filter(h, size=3)
    flat = land & (h > 15) & (rel <= 10) & (layers["relief"] < 0)
    flat = ndimage.binary_opening(flat, iterations=1)
    fl, fn = label(flat)
    for j in sorted(range(1, fn + 1), key=lambda j: -(fl == j).sum()):
        m = fl == j
        if m.sum() * CELL * CELL < (10 if mp == "Terrain1" else 2):
            continue
        d = g.describe(m)
        add({"name": uniq(f"{compass(*d['centre'], g.ext)} flats"), "source": LABEL, "kind": "flat zone", **d,
             "evidence": {"derived": "ground above 15 m whose relief within 200 m is at most 10 m (a coarse survey; auto 'land' still checks each site)"}}, "relief", m)
    # towns: the map's building sets, grouped by set (city1, suburb3, island12, ...)
    towns = {}
    for b in feats["built_up"]:
        key = re.sub(r"_(buildings|houses|commercial|highrise)$", "", b["set"])
        towns.setdefault(key, []).append(b)
    agra = next((x for x in MENTIONS if x["map"] == mp and x["kind"] == "town"), None)
    agra_pt = anchors.get(agra["anchor"]) if agra else None
    tplaces = []
    for key, bs in towns.items():
        polys = [b["polygon"] for b in bs]
        pts = [p for poly in polys for p in poly]
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        sets = sorted({b["set"] for b in bs})
        area = round(sum(b["area_km2"] for b in bs), 2)
        cx = sum(b["area_km2"] * sum(p[0] for p in b["polygon"]) / len(b["polygon"]) for b in bs) / max(1e-9, sum(b["area_km2"] for b in bs))
        cz = sum(b["area_km2"] * sum(p[1] for p in b["polygon"]) / len(b["polygon"]) for b in bs) / max(1e-9, sum(b["area_km2"] for b in bs))
        inside = sorted(nm for nm, (x, z) in anchors.items() if any(poly_contains(pl, x, z) for pl in polys))
        ev = {"derived": "the map's building sets " + ", ".join(sets) + " (game object names), closed into areas in world/features.json",
              "buildings": sum({b['set']: b['buildings'] for b in bs}.values())}
        if inside:
            ev["named_places_inside"] = inside
        tplaces.append({"name": f"{key} town", "source": LABEL, "kind": "town", "centre": [round(cx), round(cz)],
                        "extent": [min(xs), min(zs), max(xs), max(zs)], "area_km2": area, "polygons": polys, "evidence": ev, "_set": key})
    if agra_pt and tplaces:
        best = min(tplaces, key=lambda t: min(math.hypot(p[0] - agra_pt[0], p[1] - agra_pt[1]) for poly in t["polygons"] for p in poly))
        dist = min(math.hypot(p[0] - agra_pt[0], p[1] - agra_pt[1]) for poly in best["polygons"] for p in poly)
        if dist <= 3000 or any(poly_contains(pl, *agra_pt) for pl in best["polygons"]):
            best.update({"name": agra["name"], "source": GAME, "aliases": [best["name"]]})
            best["evidence"].update({"game_text": {"mission": agra["mission"], "quote": agra["quote"]}, "position_from": agra["how"],
                                     "anchor_distance_m": round(dist)})
    for t in sorted(tplaces, key=lambda t: -t["area_km2"]):
        t.pop("_set")
        add(t)
    # bridges
    for b in feats["bridges"]:
        cx, cz = (b["from"][0] + b["to"][0]) / 2, (b["from"][1] + b["to"][1]) / 2
        add({"name": uniq(f"{compass(cx, cz, g.ext)} bridge"), "source": LABEL, "kind": "bridge", "aliases": [b["name"]],
             "centre": [round(cx), round(cz)], "extent": [min(b["from"][0], b["to"][0]), min(b["from"][1], b["to"][1]), max(b["from"][0], b["to"][0]), max(b["from"][1], b["to"][1])],
             "segment": [b["from"], b["to"]], "length_m": b["length_m"], "deck_top_m": b["deck_top_m"],
             "evidence": {"derived": f"the game's bridge mesh {b['name']} (world/features.json)"}})
    # airbases (native: the map prefab) and the named sites of the built-in missions
    native = set()
    for a in feats["airbases"]:
        native |= {a["display_name"], a["unique_name"]}
        add({"name": a["display_name"], "source": GAME, "kind": "airbase", "centre": [round(a["center"][0]), round(a["center"][1])],
             "radius_m": round(a["capture_range_m"]), **({"aliases": [a["unique_name"]]} if a["unique_name"] != a["display_name"] else {}),
             "evidence": {"game": f"Airbase component {a['object']} in the {mp} map prefab (display name)"}})
    for (m, name), r in sorted(mab.items()):
        if m != mp or name in native or r["unique"] & native or r["range"] < 100:
            continue
        cx = sum(c[0] for c in r["centres"]) / len(r["centres"])
        cz = sum(c[1] for c in r["centres"]) / len(r["centres"])
        add({"name": name, "source": GAME, "kind": "site", "centre": [round(cx), round(cz)], "radius_m": round(r["range"]),
             "evidence": {"game": "a custom airbase's DisplayName in the built-in missions " + ", ".join(sorted(r["missions"])),
                          "unique_name": sorted(r["unique"])}})
    # road networks: the game's road polylines joined where their ends meet (within 30 m)
    roads = feats["roads"]
    parent = list(range(len(roads)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    ends = {}
    for i, r in enumerate(roads):
        for p in (r["points"][0], r["points"][-1]):
            ends.setdefault((round(p[0] / 30), round(p[1] / 30)), []).append(i)
    for (kx, kz), ids in ends.items():
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for j in ends.get((kx + dx, kz + dz), []):
                    parent[find(ids[0])] = find(j)
    nets = {}
    for i in range(len(roads)):
        nets.setdefault(find(i), []).append(i)
    named = [p for p in places if p["kind"] in ("airbase", "site", "town")]
    for k, ids in enumerate(sorted(nets.values(), key=lambda v: -sum(roads[i]["length_m"] for i in v))):
        km = sum(roads[i]["length_m"] for i in ids) / 1000
        if km < 10:
            break
        pts = [p for i in ids for p in roads[i]["points"]]
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        serves = [p["name"] for p in named if any(math.hypot(q[0] - p["centre"][0], q[1] - p["centre"][1]) < max(1500, p.get("radius_m", 0)) for q in pts[::3])]
        add({"name": f"road network {k + 1}", "source": LABEL, "kind": "road network", "centre": [round(sum(xs) / len(xs)), round(sum(zs) / len(zs))],
             "extent": [round(min(xs)), round(min(zs)), round(max(xs)), round(max(zs))], "length_km": round(km, 1), "polylines": len(ids),
             "bridges": sum(1 for i in ids if roads[i]["bridge"]), "serves": serves,
             "evidence": {"derived": "the game's road centrelines (world/features.json roads) joined where their ends meet within 30 m"}})
    # lookup layers at 400 m: the id of the land piece, water body and relief zone under each cell
    out_layers = {}
    for k, arr in layers.items():
        a = arr[::LAYER_SUB, ::LAYER_SUB]
        rows = []
        for row in a:
            runs, prev, cnt = [], None, 0
            for v in row.tolist():
                if v == prev:
                    cnt += 1
                else:
                    if prev is not None:
                        runs.append(f"{prev}*{cnt}" if cnt > 1 else str(prev))
                    prev, cnt = v, 1
            runs.append(f"{prev}*{cnt}" if cnt > 1 else str(prev))
            rows.append(",".join(runs))
        out_layers[k] = rows
    cell_m = g.step * LAYER_SUB
    return {"x_min": g.e["x_min"], "x_max": g.e["x_max"], "z_min": g.e["z_min"], "z_max": g.e["z_max"],
            "layers": {"cell_m": cell_m, "meaning": "rows north to south from z_max, columns west to east from x_min; each cell holds the id of the place "
                       "under the cell's point (x_min + column * cell_m, z_max - row * cell_m), -1 for none; runs written id*count",
                       **out_layers},
            "places": places}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--missions", help="a folder of the built-in missions' JSON (else read from the game with UnityPy)")
    ap.add_argument("--game", default=DEFAULT_GAME)
    a = ap.parse_args(argv)
    with open(os.path.join(ROOT, "world", "features.json"), encoding="utf-8") as f:
        feats = json.load(f)
    ms = missions(a.missions, a.game)
    if len(ms) < 45:
        print(f"warning: {len(ms)} missions read, expected the 45 built-in ones")
    text = {k: mission_text(v) for k, v in ms.items()}
    for mm in MENTIONS:
        if mm["quote"] not in text.get(mm["mission"], ""):
            sys.exit(f"{mm['name']}: the quote {mm['quote']!r} is not in mission {mm['mission']!r}")
    mab = mission_airbases(ms)
    out = {"description": "Regions and named places of each map. 'source': 'game' marks a name the game itself uses (its map prefab or its built-in missions); "
                          "'repository label' marks a descriptive label of this repository, never the game's name. Written by tools/extract/places.py from "
                          "world/terrain, world/features.json and the game's 45 built-in missions.",
           "source": {"tool": "tools/extract/places.py", "missions": len(ms), "terrain": "world/terrain/terrain.json", "features": "world/features.json",
                      "map_labels": "The game's map assets name only the airbases (byte search of sharedassets1.assets); other game names come from the built-in missions."},
           "kinds": {"landmass": "land over 300 km2", "lobe": "part of a landmass joined by necks under 4 km wide",
                     "part": "a third each way of a compact landmass over 1,000 km2 (no lobes)", "island": "land 0.5-300 km2",
                     "sea": "wide water reaching the map edge", "inland sea": "wide water enclosed by land", "channel": "narrow water joining two seas",
                     "inlet": "narrow water off one sea, 3 km2 or more", "high ground": "the top 15 % of the map's land heights", "flat zone": "a coarse survey of flat ground above 15 m",
                     "town": "a building set of the map", "bridge": "a bridge mesh", "airbase": "a native airbase", "site": "a named custom airbase of the built-in missions",
                     "road network": "connected road centrelines over 10 km"},
           "maps": {}}
    for mp in MAPS:
        out["maps"][mp] = derive(mp, feats["maps"][mp], ms, mab)
        ps = out["maps"][mp]["places"]
        print(f"{mp}: {len(ps)} places, {sum(p['source'] == GAME for p in ps)} game names")
    with open(os.path.join(ROOT, "world", "places.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


if __name__ == "__main__":
    main()
