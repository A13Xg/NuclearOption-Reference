"""Rebuild world/terrain and world/features.json from a local Nuclear Option install.

Maintainer tool. It reads the game's asset files read-only with UnityPy and writes only into this
repository. It never runs in CI or in the tests, and it holds no game code: it walks the scene data
(GameObjects, Transforms, MeshColliders, the MapSettings, Airbase and RoadNetworkSO components) and
samples the collision meshes.

    python tools/extract/terrain.py [--game "C:/.../Nuclear Option"] [--no-measure]

Needs UnityPy, numpy and scipy: pip install -r requirements-extract.txt (the product does not need them).

What it does
1. Finds the three GameWorldPrefab roots (Terrain1, Terrain_naval, Terrain_inland1; the scene files level6-8, their
   meshes in sharedassets6-8 since the Unity 6 update of December 2026) by their MapSettings component and
   reads MapSize, OffsetX/OffsetY and GridSizeX/GridSizeY from it.
2. Walks each root, multiplying the local transforms down the parent chain, and takes every
   enabled MeshCollider mesh in world coordinates. Buildings (NetworkBuildings, MapBuildings,
   building sets) are not ground.
3. Ground = the base meshes (Heartland quadrants, Ignus islands, Inverno tiles) and the meshes that fill the holes cut
   in them (airbase pads, fields, city bases, roads, city blocks). Bridges, tunnels and exclusion
   volumes are not ground. In each group the base mesh wins where it exists; a fill mesh counts only
   inside a hole of the base (so a road viaduct does not replace the valley floor under it). Ignus
   groups are per island; Heartland and Inverno are one group each.
4. Samples the top surface of those triangles at the grid points by exact barycentric
   interpolation (no smoothing). Holes left inside land (cut for dug-in buildings) take the nearest
   ground value. Points with no mesh at all (Ignus away from the islands, Inverno's northern sea) are open sea and get SEA_NO_MESH_DM.
5. Writes the grids (int16 decimetres, gzip) and terrain.json (format, extents, source). The
   'accuracy' block is carried over from the existing terrain.json: it is measured against replays,
   missions and the map's buildings, which this script does not read.
6. With measuring on (the default), rasterises sample windows at 1 m and records the grid's
   interpolation error against the triangles in terrain.json ("grid_error").
7. Writes world/features.json: road centrelines and sea lanes (the maps' RoadNetworkSO assets),
   built-up footprints (the map building sets; on Inverno the city-block meshes), bridges (bridge meshes as
   segments, one per group of parts), the native airbases (runways, service points, vertical landing points, taxi
   lines) and water above sea level (water: lakes, the reservoir, rivers switched on at load; flood: the dam breach).
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
import re
import struct
import sys
import warnings

try:
    import numpy as np
    import UnityPy
    from scipy import ndimage
    from UnityPy.helpers.MeshHelper import MeshHandler
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
except ImportError as e:  # pragma: no cover - maintainer tool
    sys.exit(f"tools/extract/terrain.py needs UnityPy, numpy and scipy ({e}). pip install UnityPy numpy scipy")

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_GAME = r"C:/Program Files (x86)/Steam/steamapps/common/Nuclear Option"
UNITY_VERSION = "6000.3.28f1"  # used only when the game's own files do not say (unity_version)
MAPS = ("Terrain1", "Terrain_naval", "Terrain_inland1")
STEP_M = {"Terrain1": 20.0, "Terrain_naval": 20.0, "Terrain_inland1": 30.0}  # chosen by measurement (see terrain.json grid_error);
# Inverno at 20 m would be a 92 MB file (p99 0.8 m); 30 m is 42 MB with p99 1.8 m, like Ignus at 20 m (owner's choice, December 2026)
SCALE_M = 0.1  # stored unit: decimetres
SEA_NO_MESH_DM = -1600  # Ignus open sea, where the game has no ground mesh at all (-160.0 m)
BASE = {"Terrain1": re.compile(r"^terrain2_quadrant\d+$"), "Terrain_naval": re.compile(r"^terrain_naval_island\d+$"),
        "Terrain_inland1": re.compile(r"^(farlands_)?x\d+y\d+$")}
FILL = {
    "Terrain1": re.compile(r"^(airbase_boscali_north|airbase_city|field|airstrip_city\d+|navalbase|airbase_mountains|airbase\d+|fields\d+"
                           r"|terrain2_city\d+_base|terrain2_city\d+_roads|terrain2_citybase\d+|terrain2_fields\d+|terrain2_fields_x\d+y\d+|terrain2_roads.*)$"),
    "Terrain_naval": re.compile(r"^terrain_naval_island\d+_(cityblocks|cityBlocks|blocks|roads)$"),
    "Terrain_inland1": re.compile(r"^(airbase\d+(_roads)?|airport\d+(_roads)?|roads(_x\d+y\d+)?|fields\d+|blocks_city\d+|industrial|mine|mineFacilities"
                                  r"|habitats_blockout)$"),
}
BRIDGE = re.compile(r"^(bridge\d+|bridge_north|terrain_naval_bridge\d*a?|bridges)$")
NOT_GROUND_SUBTREES = ("NetworkBuildings", "MapBuildings")
CITY_BLOCKS = {"Terrain_inland1": re.compile(r"^blocks_city\d+$")}  # ground meshes that are a town's streets and blocks
WATER = re.compile(r"water|reservoir|river|flood", re.I)  # water surface objects: the visible meshes and the WaterBlock volumes
WATER_MIN_DEPTH_M = 0.1  # a grid point is under water where a water surface lies more than this above the ground


# ---- reading the asset files -------------------------------------------------------------------------------------

def unity_version(data_dir):
    """The engine version the game was built with, from the header of its globalgamemanagers file."""
    try:
        env = UnityPy.load(os.path.join(data_dir, "globalgamemanagers"))
        v = next(iter(env.files.values())).unity_version
        if v and v[0].isdigit():
            return v
    except Exception:
        pass
    return UNITY_VERSION


class Game:
    def __init__(self, game_dir):
        self.data = os.path.join(game_dir, "NuclearOption_Data")
        if not os.path.isdir(self.data):
            sys.exit(f"no NuclearOption_Data under {game_dir}")
        self.unity_version = unity_version(self.data)
        UnityPy.config.FALLBACK_UNITY_VERSION = self.unity_version
        gen = TypeTreeGenerator(self.unity_version)
        gen.load_local_dll_folder(os.path.join(self.data, "Managed"))
        self.env = UnityPy.load(self.data)
        self.env.typetree_generator = gen
        self.files = {}
        for k, v in self.env.files.items():
            self.files[os.path.basename(str(k)).lower()] = v
            for k2, v2 in (getattr(v, "files", None) or {}).items():
                if isinstance(k2, str):
                    self.files[os.path.basename(k2).lower()] = v2
        self._cls = {}

    def obj(self, af, pp):
        if not pp or not pp.get("m_PathID"):
            return None
        fid = pp["m_FileID"]
        f = af if fid == 0 else self.files.get(os.path.basename(af.externals[fid - 1].path).lower())
        return f.objects.get(pp["m_PathID"]) if f else None

    def script_name(self, o):
        """Class name of a MonoBehaviour, from its m_Script pointer (FileID, PathID at byte 16 of the raw data)."""
        fid, pid = struct.unpack_from("<iq", o.get_raw_data(), 16)
        key = (o.assets_file.name, fid, pid)
        if key not in self._cls:
            s = self.obj(o.assets_file, {"m_FileID": fid, "m_PathID": pid})
            try:
                self._cls[key] = s.read().m_ClassName if s else "?"
            except Exception:
                self._cls[key] = "?"
        return self._cls[key]

    def components(self, go):
        out = []
        for c in go.read_typetree()["m_Component"]:
            co = self.obj(go.assets_file, c["component"])
            if co is not None:
                out.append(co)
        return out

    def game_version(self):
        for o in self.env.objects:
            if o.type.name == "PlayerSettings":
                try:
                    return o.read_typetree().get("bundleVersion")
                except Exception:
                    return None
        return None


def trs(t):
    p, r, s = t["m_LocalPosition"], t["m_LocalRotation"], t["m_LocalScale"]
    x, y, z, w = r["x"], r["y"], r["z"], r["w"]
    rot = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = rot * np.array([s["x"], s["y"], s["z"]])
    m[:3, 3] = [p["x"], p["y"], p["z"]]
    return m


def world_of(g, transform):
    """World matrix of a Transform, following m_Father to the top."""
    m = np.eye(4)
    t = transform
    while t is not None:
        tt = t.read_typetree()
        m = trs(tt) @ m
        t = g.obj(t.assets_file, tt["m_Father"])
    return m


def find_roots(g):
    roots = {}
    for o in g.env.objects:
        if o.type.name != "GameObject":
            continue
        try:
            name = o.peek_name() if hasattr(o, "peek_name") else o.read_typetree()["m_Name"]
        except Exception:
            continue
        if name not in MAPS:
            continue
        for co in g.components(o):
            if co.type.name == "MonoBehaviour" and g.script_name(co) == "MapSettings":
                roots[name] = (o, co.read_typetree())
    missing = [m for m in MAPS if m not in roots]
    if missing:
        sys.exit(f"map prefabs not found: {missing}")
    return roots


def walk(g, go, parent, path, out, mono):
    """Collect (name, path, world matrix, collider mesh object) for every enabled MeshCollider, and MonoBehaviours by class."""
    tt = go.read_typetree()
    name = tt["m_Name"]
    trn, colliders = None, []
    for co in g.components(go):
        n = co.type.name
        if n in ("Transform", "RectTransform"):
            trn = co
        elif n == "MeshCollider":
            c = co.read_typetree()
            mesh = g.obj(co.assets_file, c.get("m_Mesh"))
            if mesh is not None and c.get("m_Enabled", 1):
                colliders.append(mesh)
        elif n == "MonoBehaviour":
            mono.append((g.script_name(co), co, go, path + "/" + name))
    w = parent @ trs(trn.read_typetree())
    p = path + "/" + name
    for mesh in colliders[:1]:
        out.append({"name": name, "path": p, "world": w, "mesh": mesh, "layer": tt["m_Layer"]})
    for ch in trn.read_typetree()["m_Children"]:
        c = g.obj(trn.assets_file, ch)
        if c is not None:
            walk(g, g.obj(c.assets_file, c.read_typetree()["m_GameObject"]), w, p, out, mono)


def mesh_world(piece):
    m = piece["mesh"].read()
    h = MeshHandler(m)
    h.process()
    v = np.array(h.m_Vertices, dtype=np.float64)
    t = np.concatenate([np.array(x, dtype=np.int64).reshape(-1, 3) for x in h.get_triangles()])
    w = piece["world"]
    return v @ w[:3, :3].T + w[:3, 3], t, m.m_Name


# ---- rasterising ---------------------------------------------------------------------------------------------------

def raster(v, t, x0, z0, step, nx, nz, out, budget=8_000_000):
    """Top surface of the triangles sampled at (x0 + i*step, z0 + j*step), max into out[j, i]. Exact barycentric."""
    p = v[t]
    ax, az, bx, bz, cx, cz = p[:, 0, 0], p[:, 0, 2], p[:, 1, 0], p[:, 1, 2], p[:, 2, 0], p[:, 2, 2]
    det = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
    keep = np.abs(det) > 1e-6  # vertical faces have no top surface
    p, det = p[keep], det[keep]
    i0 = np.maximum(np.ceil((p[:, :, 0].min(1) - x0) / step - 1e-9).astype(np.int64), 0)
    i1 = np.minimum(np.floor((p[:, :, 0].max(1) - x0) / step + 1e-9).astype(np.int64), nx - 1)
    j0 = np.maximum(np.ceil((p[:, :, 2].min(1) - z0) / step - 1e-9).astype(np.int64), 0)
    j1 = np.minimum(np.floor((p[:, :, 2].max(1) - z0) / step + 1e-9).astype(np.int64), nz - 1)
    w, h = i1 - i0 + 1, j1 - j0 + 1
    ok = (w > 0) & (h > 0)
    p, det, i0, j0, w, h = p[ok], det[ok], i0[ok], j0[ok], w[ok], h[ok]
    order = np.argsort(w * h)
    p, det, i0, j0, w, h = p[order], det[order], i0[order], j0[order], w[order], h[order]
    s, n = 0, len(p)
    while s < n:
        e = min(n, s + max(1, budget // max(1, int(w[s] * h[s]))))
        wm, hm = int(w[s:e].max()), int(h[s:e].max())
        while (e - s) * wm * hm > budget and e - s > 1:
            e = s + max(1, (e - s) // 2)
            wm, hm = int(w[s:e].max()), int(h[s:e].max())
        q, d = p[s:e], det[s:e][:, None, None]
        di, dj = np.arange(wm)[None, None, :], np.arange(hm)[None, :, None]
        ii, jj = i0[s:e, None, None] + di, j0[s:e, None, None] + dj
        valid = (di < w[s:e, None, None]) & (dj < h[s:e, None, None])
        x, z = x0 + ii * step, z0 + jj * step
        ax, ay, az = (q[:, 0, k, None, None] for k in range(3))
        bx, by, bz = (q[:, 1, k, None, None] for k in range(3))
        cx, cy, cz = (q[:, 2, k, None, None] for k in range(3))
        l1 = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
        l2 = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
        l3 = 1 - l1 - l2
        m = valid & (l1 >= -1e-7) & (l2 >= -1e-7) & (l3 >= -1e-7)
        y = l1 * ay + l2 * by + l3 * cy
        np.maximum.at(out, (np.broadcast_to(jj, m.shape)[m], np.broadcast_to(ii, m.shape)[m]), y[m])
        s = e


def groups(mp, pieces):
    base = [p for p in pieces if BASE[mp].match(p["name"])]
    fill = [p for p in pieces if FILL[mp].match(p["name"])]
    if mp == "Terrain1":
        return [(base, fill)]
    out, used = [], set()
    for b in base:
        f = [p for p in fill if p["name"].startswith(b["name"] + "_")]
        used |= {id(p) for p in f}
        out.append(([b], f))
    rest = [p for p in fill if id(p) not in used]
    return out + ([([], rest)] if rest else [])


def build(mp, pieces, x0, z0, step, nx, nz):
    out = np.full((nz, nx), -np.inf, np.float32)
    for base, fill in groups(mp, pieces):
        allp = base + fill
        lo = np.min([p["v"].min(0) for p in allp], 0)
        hi = np.max([p["v"].max(0) for p in allp], 0)
        a0 = max(0, int(np.floor((lo[0] - x0) / step)) - 1)
        a1 = min(nx - 1, int(np.ceil((hi[0] - x0) / step)) + 1)
        b0 = max(0, int(np.floor((lo[2] - z0) / step)) - 1)
        b1 = min(nz - 1, int(np.ceil((hi[2] - z0) / step)) + 1)
        if a1 < a0 or b1 < b0:
            continue
        wx, wz, wnx, wnz = x0 + a0 * step, z0 + b0 * step, a1 - a0 + 1, b1 - b0 + 1
        bb = np.full((wnz, wnx), -np.inf, np.float32)
        ff = np.full((wnz, wnx), -np.inf, np.float32)
        for p in base:
            raster(p["v"], p["t"], wx, wz, step, wnx, wnz, bb)
        for p in fill:
            raster(p["v"], p["t"], wx, wz, step, wnx, wnz, ff)
        np.maximum(out[b0:b1 + 1, a0:a1 + 1], np.where(np.isfinite(bb), bb, ff), out=out[b0:b1 + 1, a0:a1 + 1])
    h = out.astype(np.float64)
    h[~np.isfinite(h)] = np.nan
    return h


def fill_holes(h):
    """NaN areas not connected to the grid edge are holes cut for buildings: give them the nearest ground value."""
    n = np.isnan(h)
    lab, _ = ndimage.label(n)
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    hole = n & ~np.isin(lab, list(edge))
    if hole.any():
        idx = ndimage.distance_transform_edt(n, return_distances=False, return_indices=True)
        h = np.where(hole, h[tuple(idx)], h)
    return h, int(hole.sum())


def measure(mp, pieces, x_min, z_min, nx, nz, rng, windows=12, size=1280):
    """Interpolation error of the chosen grid against the triangles, on land, in windows rasterised at 1 m."""
    step = int(STEP_M[mp])
    errs = []
    land = [p for p in pieces if BASE[mp].match(p["name"])]
    for _ in range(windows):
        p = land[rng.integers(len(land))]
        c = (p["v"].min(0) + p["v"].max(0)) / 2
        x = x_min + step * round((c[0] - size / 2 - x_min) / step)
        z = z_min + step * round((c[2] - size / 2 - z_min) / step)
        x = min(max(x, x_min), x_min + (nx - 1) * step - size)
        z = min(max(z, z_min), z_min + (nz - 1) * step - size)
        ref = build(mp, pieces, x, z, 1.0, size + 1, size + 1)
        coarse = ref[::step, ::step]
        k = coarse.shape[0] - 1
        u = np.arange(size + 1) / step
        i = np.minimum(u.astype(int), k - 1)
        f = u - i
        a, b, cc, d = coarse[i][:, i], coarse[i][:, i + 1], coarse[i + 1][:, i], coarse[i + 1][:, i + 1]
        fx, fz = f[None, :], f[:, None]
        interp = (a * (1 - fx) + b * fx) * (1 - fz) + (cc * (1 - fx) + d * fx) * fz
        e = np.round(interp * 10) / 10 - ref  # as stored (decimetres)
        ok = np.isfinite(e) & (ref > 0)
        errs.append(e[ok])
    e = np.abs(np.concatenate(errs))
    return {"windows": windows, "window_m": size, "points": int(len(e)), "reference": "the same triangles sampled every 1 m, on land",
            "median_m": round(float(np.median(e)), 2), "p95_m": round(float(np.percentile(e, 95)), 2),
            "p99_m": round(float(np.percentile(e, 99)), 2), "max_m": round(float(e.max()), 2)}


# ---- features ------------------------------------------------------------------------------------------------------

def road_lines(rn):
    out = []
    for r in (rn or {}).get("roads", []):
        pts = [[round(p["x"], 1), round(p["z"], 1), round(p["y"], 1)] for p in r.get("points", [])]
        if len(pts) >= 2:
            out.append({"bridge": bool(r.get("bridge")), "length_m": round(r.get("length", 0.0), 1), "points": pts})
    return out


def split_pieces(p):
    """A bridge mesh split into its connected parts (one mesh can hold every bridge of a map); vertices welded at 1 cm."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, inv = np.unique(np.round(p["v"] * 100).astype(np.int64), axis=0, return_inverse=True)
    t = inv.reshape(-1)[p["t"]]
    n = int(inv.max()) + 1
    a = coo_matrix((np.ones(2 * len(t)), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(n, n))
    k, lab = connected_components(a, directed=False)
    if k == 1:
        return [p]
    # one bridge is often several unconnected parts (deck, arches, piers): parts whose plan boxes lie within 30 m are one bridge
    vlab = lab[inv.reshape(-1)]
    boxes = np.array([np.r_[p["v"][vlab == i][:, [0, 2]].min(0), p["v"][vlab == i][:, [0, 2]].max(0)] for i in range(k)])
    root = list(range(k))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i
    for i in range(k):
        near = np.flatnonzero((boxes[:, 0] <= boxes[i, 2] + 30) & (boxes[:, 2] >= boxes[i, 0] - 30)
                              & (boxes[:, 1] <= boxes[i, 3] + 30) & (boxes[:, 3] >= boxes[i, 1] - 30))
        for j in near:
            root[find(int(j))] = find(i)
    groups = {}
    for i in range(k):
        groups.setdefault(find(i), []).append(i)
    if len(groups) == 1:
        return [p]
    out = []
    for members in groups.values():
        v = p["v"][np.isin(vlab, members)]
        if np.ptp(v[:, [0, 2]], axis=0).max() < 20:  # a lone railing or pier: not a span
            continue
        out.append({"name": p["name"], "v": v})
    out.sort(key=lambda q: (round(q["v"][:, 0].mean()), round(q["v"][:, 2].mean())))
    for i, q in enumerate(out, 1):
        q["name"] = f"{p['name']}#{i}"
    return out


def bridge_segment(p):
    v = p["v"]
    xz = v[:, [0, 2]]
    c = xz.mean(0)
    _, _, vt = np.linalg.svd(xz - c, full_matrices=False)
    proj = (xz - c) @ vt[0]
    a, b = c + vt[0] * proj.min(), c + vt[0] * proj.max()
    return {"name": p["name"], "from": [round(a[0]), round(a[1])], "to": [round(b[0]), round(b[1])],
            "length_m": round(float(proj.max() - proj.min())), "deck_top_m": round(float(np.percentile(v[:, 1], 95)), 1)}


def footprints(g, mono):
    """Built-up areas: every map building set, as its buildings' positions closed into areas (buffer 150 m, then shrink 110 m)."""
    try:
        from shapely.geometry import MultiPoint
    except ImportError:
        return None
    sets = {}
    for cls, co, go, path in mono:
        if cls != "MapBuilding":
            continue
        parts = path.split("/")
        key = parts[3] if len(parts) > 3 and parts[2] == "MapBuildings" else (parts[-2] if len(parts) > 1 else path)
        for c in g.components(go):
            if c.type.name == "Transform":
                w = world_of(g, c)
                sets.setdefault(key, []).append((w[0, 3], w[2, 3]))
                break
    out = []
    for key, pts in sorted(sets.items()):
        if re.search(r"tree|pylon|turbine|pipeline|lighthouse|solar", key, re.I):
            continue
        geom = MultiPoint(pts).buffer(150, resolution=4).buffer(-110, resolution=4).simplify(20)
        polys = list(getattr(geom, "geoms", [geom]))
        for poly in polys:
            if poly.area < 50000:
                continue
            out.append({"set": key, "buildings": len(pts), "area_km2": round(poly.area / 1e6, 2),
                        "polygon": [[round(x), round(z)] for x, z in poly.exterior.coords]})
    return out


def block_footprints(pieces, mono, g):
    """Built-up areas from a map's city-block ground meshes (CITY_BLOCKS; Inverno's towns are large building clusters on
    them, too sparse for footprints()): the meshes' plan outline, closed by 40 m, simplified by 20 m; areas under 0.05 km2 dropped."""
    try:
        from shapely.geometry import Point, Polygon
        from shapely.ops import unary_union
    except ImportError:
        return None
    pts = []
    for cls, co, go, path in mono:
        if cls == "MapBuilding":
            for c in g.components(go):
                if c.type.name == "Transform":
                    w = world_of(g, c)
                    pts.append(Point(w[0, 3], w[2, 3]))
                    break
    out = []
    for p in pieces:
        tris = [Polygon(p["v"][t][:, [0, 2]]) for t in p["t"]]
        geom = unary_union([q for q in tris if q.is_valid and q.area > 0.01]).buffer(40, resolution=4).buffer(-40, resolution=4).simplify(20)
        polys = [q for q in sorted(getattr(geom, "geoms", [geom]), key=lambda q: -q.area) if q.area >= 50000]
        for i, poly in enumerate(polys, 1):   # each separate area is a town of its own (blocks_city1_1 is the largest)
            out.append({"set": f"{p['name']}_{i}", "buildings": sum(1 for b in pts if poly.contains(b)), "area_km2": round(poly.area / 1e6, 2),
                        "polygon": [[round(x), round(z)] for x, z in poly.exterior.coords]})
    return out


def airbases(g, mono):
    out = []

    def pos(pp, af):
        t = g.obj(af, pp)
        if t is None:
            return None
        w = world_of(g, t)
        return [round(w[0, 3], 1), round(w[2, 3], 1), round(w[1, 3], 1)]
    for cls, co, go, path in mono:
        if cls != "Airbase":
            continue
        a = co.read_typetree()
        af = co.assets_file
        s = a.get("airbaseSettings", {})
        rws = []
        for r in a.get("runways", []):
            st, en = pos(r.get("Start"), af), pos(r.get("End"), af)
            if st and en:
                rws.append({"start": st, "end": en, "width_m": r.get("width"), "takeoff": bool(r.get("Takeoff")),
                            "landing": bool(r.get("Landing")), "reversible": bool(r.get("Reversable")), "arrestor": bool(r.get("Arrestor"))})
        out.append({"unique_name": s.get("UniqueName"), "display_name": s.get("DisplayName"), "object": go.read_typetree()["m_Name"],
                    "center": pos(a.get("center"), af), "capture_range_m": s.get("CaptureRange"), "runways": rws,
                    "service_points": [p for p in (pos(x, af) for x in a.get("servicePoints", [])) if p],
                    "vertical_landing_points": [p for p in (pos(x.get("point"), af) for x in a.get("verticalLandingPoints", [])) if p],
                    "taxi_lines": [r["points"] for r in road_lines(a.get("taxiNetwork"))]})
    return out


# ---- water above sea level -----------------------------------------------------------------------------------------

def water_meshes(g, go, parent=None, active=True, out=None):
    """(name, world vertices, triangles, active) of every water surface object under a map root: meshes named for water
    (WATER) that are not map buildings (a water tower). active is False when the object or a parent is switched off at load."""
    out = [] if out is None else out
    parent = np.eye(4) if parent is None else parent
    tt = go.read_typetree()
    comps = g.components(go)
    trn = next(c for c in comps if c.type.name in ("Transform", "RectTransform"))
    w = parent @ trs(trn.read_typetree())
    act = active and bool(tt.get("m_IsActive", 1))
    scripts = {g.script_name(c) for c in comps if c.type.name == "MonoBehaviour"}
    if WATER.search(tt["m_Name"]) and "MapBuilding" not in scripts:
        for c in comps:
            if c.type.name == "MeshFilter":
                m = g.obj(c.assets_file, c.read_typetree().get("m_Mesh"))
                if m is None:
                    continue
                mo = m.read()
                h = MeshHandler(mo)
                h.process()
                v = np.array(h.m_Vertices, dtype=np.float64) @ w[:3, :3].T + w[:3, 3]
                t = np.concatenate([np.array(x, dtype=np.int64).reshape(-1, 3) for x in h.get_triangles()])
                out.append({"name": tt["m_Name"], "v": v, "t": t, "active": act, "waterblock": "WaterBlock" in scripts})
    for ch in trn.read_typetree()["m_Children"]:
        c = g.obj(trn.assets_file, ch)
        if c is not None:
            water_meshes(g, g.obj(c.assets_file, c.read_typetree()["m_GameObject"]), w, act, out)
    return out


def water_runs(meshes, ground, x0, z0, step):
    """Grid points where one of the meshes' top surface lies above the ground, as runs along each grid row:
    [row, first column, last column, water surface m] with row 0 the north edge (terrain.json's layout); a run is split
    where the surface changes by more than 1 m. ground is south-up (build()'s layout), NaN where there is no ground."""
    nz, nx = ground.shape
    top = np.full((nz, nx), -np.inf, np.float32)
    for m in meshes:
        raster(m["v"], m["t"], x0, z0, step, nx, nz, top)
    wet = np.isfinite(top) & np.isfinite(ground) & (top > ground + WATER_MIN_DEPTH_M)
    runs = []
    for j in np.flatnonzero(wet.any(1)):
        row = nz - 1 - int(j)
        cols = np.flatnonzero(wet[j])
        start = prev = int(cols[0])
        ref = float(top[j, start])
        for c in list(cols[1:]) + [None]:
            if c is not None and c == prev + 1 and abs(float(top[j, c]) - ref) <= 1.0:
                prev = int(c)
                continue
            runs.append([row, start, prev, round(float(top[j, start:prev + 1].max()), 1)])
            if c is not None:
                start = prev = int(c)
                ref = float(top[j, start])
    runs.sort()
    return runs, int(wet.sum())


# ---- main ----------------------------------------------------------------------------------------------------------

def sea_level(g):
    for o in g.env.objects:
        if o.type.name == "GameObject" and o.assets_file.name.startswith("level"):
            try:
                if o.read_typetree()["m_Name"] != "oceanPlane":
                    continue
            except Exception:
                continue
            for c in g.components(o):
                if c.type.name in ("Transform", "RectTransform"):
                    return round(float(world_of(g, c)[1, 3]), 3), o.assets_file.name
    return None, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=DEFAULT_GAME, help="the game's install folder (read only)")
    ap.add_argument("--out", default=ROOT, help="repository root to write world/ into")
    ap.add_argument("--no-measure", action="store_true", help="skip the 1 m grid-error measurement")
    args = ap.parse_args()
    g = Game(args.game)
    terrain_dir = os.path.join(args.out, "world", "terrain")
    os.makedirs(terrain_dir, exist_ok=True)
    old_meta_path = os.path.join(terrain_dir, "terrain.json")
    old_meta = json.load(open(old_meta_path, encoding="utf-8")) if os.path.exists(old_meta_path) else {}
    level_y, level_file = sea_level(g)
    roots = find_roots(g)
    def file_info(name):
        path = os.path.join(g.data, name)
        return {"file": f"NuclearOption_Data/{name}", "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
                "modified": datetime.datetime.fromtimestamp(os.path.getmtime(path), datetime.timezone.utc).strftime("%Y-%m-%d")}
    meta = {
        "format": {
            "type": "int16", "byte_order": "little", "unit": "decimetres (value x 0.1 = metres)", "scale_m": SCALE_M,
            "row_order": "north_to_south",
            "sampling": "Point (column c, row r) is x = x_min + c * step_m, z = z_max - r * step_m; columns run west to east. Read between points by bilinear interpolation. Points on the edges are inside the data.",
            "compression": "gzip",
        },
        "maps": {},
        "source": {
            "game_files": "per map, under maps.MAP.source: the scene file that holds the map prefab and the files that hold its ground meshes",
            "game_version": g.game_version(),
            "unity_version": g.unity_version,
            "extracted": datetime.date.today().isoformat(),
            "tool": "tools/extract/terrain.py",
            "method": "World-space MeshCollider triangles of each map prefab (local transforms multiplied down the parent chain), top surface sampled at each grid point by exact barycentric interpolation. Base meshes (Heartland quadrants, Ignus islands, Inverno tiles) win where present; airbase pads, fields, city bases, city blocks and roads fill the holes cut in them. Bridges, tunnels, exclusion volumes and buildings are not ground. Holes left inside land (cut for dug-in buildings) take the nearest ground value.",
            "sea_level": {"y_m": level_y, "from": f"the oceanPlane GameObject in {level_file} (world y)" if level_file else "not found"},
        },
    }
    if "accuracy" in old_meta:
        meta["accuracy"] = old_meta["accuracy"]
    features = {"description": "Map features read from the game's own scene data by tools/extract/terrain.py. Coordinates are world metres: x east, z north, y up.",
                "source": dict(meta["source"]), "maps": {}}
    rng = np.random.default_rng(1)
    for mp in MAPS:
        go, ms = roots[mp]
        pieces, mono = [], []
        walk(g, go, np.eye(4), "", pieces, mono)
        ground = [p for p in pieces if not any("/" + s + "/" in p["path"] + "/" for s in NOT_GROUND_SUBTREES)
                  and (BASE[mp].match(p["name"]) or FILL[mp].match(p["name"]))]
        counts = {}
        for p in ground:
            p["v"], p["t"], p["mesh_name"] = mesh_world(p)
            k = re.sub(r"\d+", "#", p["name"])
            c = counts.setdefault(k, {"meshes": 0, "triangles": 0})
            c["meshes"] += 1
            c["triangles"] += int(len(p["t"]))
        half_x, half_z = ms["MapSize"]["x"] / 2, ms["MapSize"]["y"] / 2
        step = STEP_M[mp]
        nx, nz = int(round(2 * half_x / step)) + 1, int(round(2 * half_z / step)) + 1
        lo = np.min([p["v"].min(0) for p in ground], 0)
        hi = np.max([p["v"].max(0) for p in ground], 0)
        h = build(mp, ground, -half_x, -half_z, step, nx, nz)
        h, holes = fill_holes(h)
        sea = np.isnan(h)
        dm = np.where(sea, SEA_NO_MESH_DM, np.round(np.nan_to_num(h) / SCALE_M)).astype("<i2")[::-1]  # row 0 = north
        fname = f"{mp}.grid.i16.gz"
        with gzip.open(os.path.join(terrain_dir, fname), "wb", compresslevel=9) as f:
            f.write(dm.tobytes())
        entry = {
            "file": fname, "x_min": -half_x, "x_max": half_x, "z_min": -half_z, "z_max": half_z, "step_m": step,
            "columns": nx, "rows": nz,
            "extent_from": f"MapSettings.MapSize {ms['MapSize']['x']:g} x {ms['MapSize']['y']:g} m, centred on (0, 0)",
            "mesh_bounds": {"x": [round(lo[0], 1), round(hi[0], 1)], "z": [round(lo[2], 1), round(hi[2], 1)], "y": [round(lo[1], 1), round(hi[1], 1)]},
            "meshes": counts,
            "sea_level_m": level_y,
            "holes_filled_points": holes,
        }
        files = sorted({go.assets_file.name} | {p["mesh"].assets_file.name for p in ground})
        entry["source"] = [file_info(f) for f in files]
        if sea.any():
            entry["sea_no_mesh"] = {"stored_dm": SEA_NO_MESH_DM, "reads_m": SEA_NO_MESH_DM * SCALE_M, "points": int(sea.sum()),
                                    "meaning": "Open sea with no ground mesh: the game models no sea floor there. A marker below every ground vertex, not a depth."}
        if lo[1] < 0 and np.nanmin(h) < 0:
            entry["below_sea_level"] = f"Where a ground mesh models the sea floor, values below 0 m are its real depth (down to {np.nanmin(h):.0f} m)."
        entry["grid"] = {"offset_x": ms["OffsetX"], "offset_y": ms["OffsetY"], "grid_size_x": ms["GridSizeX"], "grid_size_y": ms["GridSizeY"]}
        if not args.no_measure:
            entry["grid_error"] = measure(mp, ground, -half_x, -half_z, nx, nz, rng)
        meta["maps"][mp] = entry
        rn = g.obj(ms_obj_file(roots, mp), ms.get("RoadNetwork"))
        sl = g.obj(ms_obj_file(roots, mp), ms.get("SeaLanes"))
        bridges = [p for p in pieces if BRIDGE.match(p["name"])]
        for p in bridges:
            if "v" not in p:
                p["v"], p["t"], p["mesh_name"] = mesh_world(p)
        bridges = [q for p in bridges for q in split_pieces(p)]
        wm = water_meshes(g, go)
        water, wet = water_runs([m for m in wm if m["active"]], h, -half_x, -half_z, step)
        flood, flooded = water_runs([m for m in wm if not m["active"] and m["waterblock"]], h, -half_x, -half_z, step)
        features["maps"][mp] = {
            "roads": road_lines(rn.read_typetree().get("RoadNetwork")) if rn else [],
            "sea_lanes": road_lines(sl.read_typetree().get("RoadNetwork")) if sl else [],
            "bridges": [bridge_segment(p) for p in bridges],
            "built_up": (block_footprints([p for p in ground if CITY_BLOCKS[mp].match(p["name"])], mono, g) if mp in CITY_BLOCKS
                         else footprints(g, mono)),
            "airbases": airbases(g, mono),
        }
        if water:
            features["maps"][mp]["water"] = {"step_m": step, "x_min": -half_x, "z_max": half_z, "points": wet, "runs": water}
        if flood:
            features["maps"][mp]["flood"] = {"step_m": step, "x_min": -half_x, "z_max": half_z, "points": flooded, "runs": flood}
        print(f"{mp}: {nx} x {nz} points at {step:g} m, {sum(c['triangles'] for c in counts.values())} triangles, {holes} hole points filled, "
              f"{int(sea.sum())} sea points; {len(features['maps'][mp]['roads'])} roads, {len(features['maps'][mp]['airbases'])} airbases")
    features["layers"] = {
        "roads": "MapSettings.RoadNetwork (a RoadNetworkSO asset): the game's road centrelines, [x, z, y] points; bridge marks a bridge section.",
        "sea_lanes": "MapSettings.SeaLanes (a RoadNetworkSO asset): the game's sea lanes, [x, z, y] points.",
        "bridges": "Bridge collision meshes, reduced to their long axis in plan; deck_top_m is the 95th percentile of the mesh's heights.",
        "built_up": "Each MapBuildingSet (towns, suburbs, city blocks): its buildings' positions closed into areas (buffered by 150 m, shrunk by 110 m, simplified by 20 m); areas under 0.05 km2 dropped. Wind turbines, pylons, pipelines, lighthouses, solar panels and tree rows are left out. On Inverno, whose towns are a few large building clusters, the outline of the city-block ground meshes instead (closed by 40 m, simplified by 20 m), with the map buildings standing inside each area.",
        "airbases": "Airbase components in the map prefab: runways (Start and End transforms, width), service points, vertical landing points and taxi lines ([x, z, y]).",
        "water": "Water above sea level (lakes, a reservoir, rivers): every water surface object of the map prefab that is switched on at load (visible water meshes and WaterBlock volumes, not map buildings), its top surface sampled on the map's ground grid. runs: [row, first column, last column, surface m], row 0 at z_max, column 0 at x_min, every step_m; a point is water where the surface lies more than 0.1 m above the ground. The sea (ground at or below 0 m) is not listed.",
        "flood": "Water that appears only when something switches it on (Inverno's dam breach: WaterBlock volumes off at load), in the same form as water. Not water at the start of a mission.",
    }
    with open(os.path.join(terrain_dir, "terrain.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    with open(os.path.join(args.out, "world", "features.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(features, f, separators=(",", ":"))
        f.write("\n")


def ms_obj_file(roots, mp):
    return roots[mp][0].assets_file


if __name__ == "__main__":
    main()
