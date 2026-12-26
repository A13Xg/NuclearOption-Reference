"""briefmap: the briefing's map. Real ground from world/terrain (relief, coast, lakes), roads, towns and the game's own place names from
world/, with the mission drawn over it: start, numbered targets, assets to protect, other enemies and air-defence rings.

Standard library only (tools/extract/render_maps.py, which needs numpy and Pillow, draws the maintainer's overview maps).

  draw(map_name, size, ...)     the SVG on the page as text, the grid spacing as text ("grid 10 km") and the rings in the frame
  large(map_name, ...)          the pop-out map: the ground and its lines as SVG text, and the marks, names and grid as data that
                                shared.js draws at every zoom (labels keep their size and are placed afresh)
"""
import base64
import functools
import html
import math
import struct
import zlib

import grid
import maps
import places
import terrain

SEA, LAND, SHADES = 4, 6, 8                      # depth bands, height bands, relief-shading steps of the palette
COAST, LAKE = 1 + SEA + LAND * SHADES, 2 + SEA + LAND * SHADES
STEPS_KM = (1, 2, 5, 10, 20, 50, 100)            # grid spacings
LARGE = (1400, 940)                              # the pop-out map: drawing units, and pixels of ground
JOIN_M = 1500                                    # marks closer than this share one dot
esc = html.escape


# ---- the ground: an indexed PNG of exactly the area shown ---------------------------------------------------------------------------------------
def _palette():
    """Dark colours in the page's own blue-grey; print mode inverts the picture (shared.css)."""
    mix = lambda a, b, t: [a[i] + (b[i] - a[i]) * t for i in range(3)]
    out = [[26, 27, 38]]                                                              # 0: outside the terrain data
    out += [mix((30, 45, 74), (20, 28, 50), i / (SEA - 1)) for i in range(SEA)]       # shallow to deep
    for band in range(LAND):
        base = mix((58, 66, 70), (116, 112, 116), band / (LAND - 1))
        out += [[v * (0.62 + 0.68 * s / (SHADES - 1)) for v in base] for s in range(SHADES)]
    out += [[124, 142, 172], [34, 52, 86]]                                            # the coast line, water above sea level
    return b"".join(bytes(max(0, min(255, round(v))) for v in c) for c in out)


def _png(rows, width):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = b"".join(b"\0" + bytes(r) for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, len(rows), 8, 3, 0, 0, 0)) + chunk(b"PLTE", _palette())
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


@functools.lru_cache(maxsize=16)
def ground(map_name, x0, z1, px_m, width, height):
    """The PNG (bytes) of width x height pixels, px_m metres each, whose top left corner is (x0, z1)."""
    data, e, scale = terrain._load(map_name)
    n, rows, step = e["columns"], e["rows"], e["step_m"]
    d = max(1, round(px_m / step))               # the slope is taken over about one pixel each way
    cols = [round((x0 + (i + 0.5) * px_m - e["x_min"]) / step) for i in range(width)]
    lakes = terrain._water_rows(map_name)
    gain = scale / (2 * d * step) * 9 * SHADES / 2
    out, above = [], None
    for j in range(height):
        z = z1 - (j + 0.5) * px_m
        r = round((e["z_max"] - z) / step)
        line = [0] * width
        if d <= r < rows - d:
            o, up, down = r * n, (r - d) * n, (r + d) * n
            for i, c in enumerate(cols):
                if not d <= c < n - d:
                    continue
                h = data[o + c] * scale
                if h <= 0:
                    line[i] = 1 + min(SEA - 1, int(-h / 40))
                    continue
                slope = (data[o + c + d] - data[o + c - d]) - (data[up + c] - data[down + c])    # light from the north-west: ground rising to the south-east is lit
                s = max(0, min(SHADES - 1, int(SHADES * 0.55 + slope * gain)))
                line[i] = 1 + SEA + min(LAND - 1, int(h / 200)) * SHADES + s
            if lakes:
                runs, lstep, lx, lz = lakes
                for c0, c1, _surface in runs.get(round((lz - z) / lstep), ()):
                    a = math.ceil((lx + c0 * lstep - x0) / px_m - 0.5)
                    b = math.floor((lx + c1 * lstep - x0) / px_m - 0.5)
                    for i in range(max(0, a), min(width - 1, b) + 1):
                        line[i] = LAKE
        wet = [0 < v <= SEA for v in line]
        shown = [COAST if v > SEA and v != LAKE and ((i and wet[i - 1]) or (i + 1 < width and wet[i + 1]) or (above and above[i])) else v for i, v in enumerate(line)]
        out.append(shown)
        above = wet
    return _png(out, width)


# ---- labels that keep clear of one another ------------------------------------------------------------------------------------------------------
class Labels:
    def __init__(self, width, height):
        self.w, self.h, self.boxes = width, height, []

    def block(self, x, y, r):
        self.boxes.append((x - r, y - r, x + r, y + r))

    def put(self, text, x, y, fs, cls, gap, must=True, parts=None):
        """The <text> element for a label beside the mark at (x, y): the first free side, else (must) the least crowded one; '' when dropped.
        parts: [(text, class, data-keys)] to write the same text in pieces, each in its own colour."""
        w, h = len(text) * fs * 0.61, fs
        best = None
        for dx, dy in ((gap, -h - gap * .2), (-gap - w, -h - gap * .2), (gap, gap * .2), (-gap - w, gap * .2), (-w / 2, -h - gap), (-w / 2, gap), (gap, -h / 2), (-gap - w, -h / 2)):
            a, b = x + dx, y + dy
            if a < 2 or b < 2 or a + w > self.w - 2 or b + h > self.h - 2:
                continue
            hit = sum(max(0, min(a + w, q[2]) - max(a, q[0])) * max(0, min(b + h, q[3]) - max(b, q[1])) for q in self.boxes)
            if best is None or hit < best[0]:
                best = (hit, a, b)
            if not hit:
                break
        if best is None:
            if not must:
                return ""
            best = (0, min(max(2, x - w / 2), max(2, self.w - w - 2)), min(max(2, y + gap), self.h - h - 2))
        if best[0] and not must:
            return ""
        _hit, a, b = best
        self.boxes.append((a, b, a + w, b + h))
        return f'<text class="{cls}" x="{a:.1f}" y="{b + h * .82:.1f}" font-size="{fs:.1f}">' + (esc(text) if not parts else "".join(
            f'<tspan class="{c}" data-keys="{esc(k)}">{esc(t)}</tspan>' if k else f'<tspan class="{c}">{esc(t)}</tspan>' for t, c, k in parts)) + "</text>"


def _dot(x, y, r, parts):
    """A target's mark: a dot in its objective's colour, or, where objectives share the spot, one slice for each. parts: [(classes, data-keys)]."""
    if len(parts) == 1 and parts[0][0].startswith("m-opt"):   # optional: a hollow diamond, so that it is not taken for an airbase
        q = r * 1.25
        return f'<path class="{parts[0][0]}" data-keys="{esc(parts[0][1])}" d="M{x:.1f} {y - q:.1f}L{x + q:.1f} {y:.1f}L{x:.1f} {y + q:.1f}L{x - q:.1f} {y:.1f}Z"/>'
    if len(parts) == 1:
        return f'<circle class="{parts[0][0]}" data-keys="{esc(parts[0][1])}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>'
    out, n = [], len(parts)
    for i, (cls, keys) in enumerate(parts):
        a, b = (2 * math.pi * k / n - math.pi / 2 for k in (i, i + 1))
        out.append(f'<path class="{cls}" data-keys="{esc(keys)}" d="M{x:.1f} {y:.1f}L{x + r * math.cos(a):.1f} {y + r * math.sin(a):.1f}'
                   f'A{r:.1f} {r:.1f} 0 0 1 {x + r * math.cos(b):.1f} {y + r * math.sin(b):.1f}Z"/>')
    return "".join(out)


# ---- the drawing ----------------------------------------------------------------------------------------------------------------------------------
def _frame(marks, start, W, H, margin):
    """(left, top, k): the map coordinates of the top left corner and the drawing units per metre of a W x H drawing that holds what the player flies for."""
    pts = [(m["x"], m["z"]) for m in marks if m["cls"] != "other" or m.get("frame") or not any(q["cls"] != "other" for q in marks)] + ([(start["x"], start["z"])] if start else [])   # what the player flies for sets the frame
    pts = pts or [(0.0, 0.0)]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    z0, z1 = min(p[1] for p in pts), max(p[1] for p in pts)
    span = max(x1 - x0, z1 - z0, 10000.0)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    k = min((W - 2 * margin) / max(x1 - x0, span * 0.3), (H - 2 * margin) / max(z1 - z0, span * 0.3)) / 1.08   # drawing units per metre
    return cx - W / 2 / k, cz + H / 2 / k, k


def frame_of(marks, start, size):
    """The small map's frame as {left, top, k}, for the script that moves its route line."""
    left, top, k = _frame(marks, start, size[0], size[1], size[2] * 2.2)
    return {"left": left, "top": top, "k": k}


def _ring(r, x, y, k):
    keys = f' data-keys="{esc(" ".join(r["keys"]))}"' if r.get("keys") and all(r["keys"]) else ""   # cleared when every launcher under it is ticked
    return f'<circle class="m-ring{" ir" if r["ir"] else ""}{" long" if r["r"] > 25000 else ""}"{keys} cx="{x:.1f}" cy="{y:.1f}" r="{r["r"] * k:.1f}"/>'


def _land(key, sx, sy, W, H, gap, digits):
    """The towns and roads in the frame as SVG elements; road points closer than `gap` drawing units are left out."""
    el = []
    for t in places.towns(key):
        for poly in t["polygons"]:
            if any(0 <= sx(p[0]) <= W and 0 <= sy(p[1]) <= H for p in poly):
                el.append('<path class="m-town" d="M' + "L".join(f"{sx(p[0]):.1f} {sy(p[1]):.1f}" for p in poly) + 'Z"/>')
    roads = []
    for road in places.features(key)["roads"]:
        line, last = [], None
        for p in road["points"]:
            q = (sx(p[0]), sy(p[1]))
            if last is None or math.dist(q, last) >= gap or p is road["points"][-1]:
                line.append(q)
                last = q
        if any(-20 <= q[0] <= W + 20 and -20 <= q[1] <= H + 20 for q in line):
            roads.append("M" + "L".join(f"{a:.{digits}f} {b:.{digits}f}" for a, b in line))
    if roads:
        el.append(f'<path class="m-road" d="{"".join(roads)}"/>')
    return el


def _label_parts(s):
    """A site's label in pieces, each number in its objective's colour: the same text as names, a space, the numbers with dots between."""
    every = " ".join(k for ks in s["objs"].values() for k, _ in ks)
    out = [(" ".join(s["names"]), next(iter(s["objs"]))[1], every)] if s["names"] else []
    numbers = [(t, c, k) for (_, c), ks in s["objs"].items() for k, t in ks if t]
    for i, (t, c, k) in enumerate(numbers):
        out.append((("\u00b7" if i else " " if out else "") + t, c, k))
    return out


def draw(map_name, size, marks, start, rings, airbases):
    """marks: [{x, z, cls: tgt|opt|prot|other, text, name}] in the order they matter; start: {x, z, short} or None;
    rings: [{x, z, r, ir}] in metres; airbases: {name the game shows: "own" | "enemy"}. A mark of class "other" with frame: True also sets the frame.
    Returns (svg, grid text, the rings that reach into the frame)."""
    W, H, fs = size
    key = maps.canonical(map_name)
    left, top, k = _frame(marks, start, W, H, fs * 2.2)
    sx, sy = (lambda x: (x - left) * k), (lambda z: (top - z) * k)
    seen = lambda x, z, pad=0: -pad <= sx(x) <= W + pad and -pad <= sy(z) <= H + pad
    el = [f'<svg class="map-svg" viewBox="0 0 {W} {H}" role="img" aria-label="Map of the operating area">',
          f'<defs><clipPath id="mclip"><rect width="{W}" height="{H}"/></clipPath></defs>', f'<rect class="m-bg" width="{W}" height="{H}"/>', '<g clip-path="url(#mclip)">']
    step = next((s for s in STEPS_KM if W / (s * 1000 * k) <= 8), STEPS_KM[-1])
    lab = Labels(W, H)
    axes = []
    if key:
        png = base64.b64encode(ground(key, left, top, 1 / k, W, H)).decode("ascii")
        el.append(f'<image class="m-ground" width="{W}" height="{H}" href="data:image/png;base64,{png}"/>')
        el += _land(key, sx, sy, W, H, 3, 0)
        # the game's own grid: a column number every km from the west edge, a row letter pair every km from the north edge
        g = grid._grid(key)
        for c in range(0, g["columns"] + 1, step):
            x = sx(g["x_min"] + c * 1000)
            if 0 <= x <= W:
                el.append(f'<path class="m-grid" d="M{x:.1f} 0V{H}"/>')
                axes.append(f'<text class="m-axis" x="{x + 2:.1f}" y="{H - 3}" font-size="{fs * .72:.1f}">{c:02d}</text>')
        for r in range(0, g["rows"] + 1, step):
            y = sy(g["z_max"] - r * 1000)
            if 0 <= y <= H:
                el.append(f'<path class="m-grid" d="M0 {y:.1f}H{W}"/>')
                axes.append(f'<text class="m-axis" x="2" y="{y + fs * .72:.1f}" font-size="{fs * .72:.1f}">{chr(65 + r // 10)}{chr(97 + r % 10)}</text>')
    for r in rings:
        el.append(_ring(r, sx(r["x"]), sy(r["z"]), k))
    first = next((m for m in marks if m["cls"] == "tgt"), None)
    if start and first:
        el.append(f'<path class="m-route" d="M{sx(start["x"]):.1f} {sy(start["z"]):.1f}L{sx(first["x"]):.1f} {sy(first["z"]):.1f}"/>')
    el += axes
    # marks that stand together share one dot and list their numbers
    sites = []
    for m in marks:
        s = next((s for s in sites if s["cls"] == m["cls"] and math.dist((s["x"], s["z"]), (m["x"], m["z"])) < JOIN_M), None)
        if s is None:
            s = {"x": m["x"], "z": m["z"], "cls": m["cls"], "texts": [], "names": [], "objs": {}}
            sites.append(s)
        if m.get("key"):   # which targets of which objective stand here
            obj = "x" if m["key"][0] == "x" else m["key"].split("_")[0]   # the enemies that are no objective count as one
            s["objs"].setdefault((obj, m["color"]), []).append((m["key"], m.get("text", "")))
        for value, into in ((m.get("text"), s["texts"]), (m.get("name"), s["names"])):
            if value and value not in into:
                into.append(value)
    for s in sites:
        lab.block(sx(s["x"]), sy(s["z"]), fs * .42)
    if start:
        lab.block(sx(start["x"]), sy(start["z"]), fs * .6)
    bar = step * 1000 * k
    lab.boxes += [(0, H - fs * 3.2, fs * 1.5 + bar, H), (W - fs * 2.6, 0, W, fs * 3.4)]    # the scale bar and the north arrow
    top_layer = []
    sites = [s for s in sites if seen(s["x"], s["z"])]
    for s in reversed(sites):
        x, y, r = sx(s["x"]), sy(s["z"]), fs * (.24 if s["cls"] == "other" else .4)
        el.append(f'<rect class="m-prot" x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}"/>' if s["cls"] == "prot"
                  else _dot(x, y, r, [(f"m-{s['cls']} {c}", " ".join(k for k, _ in ks)) for (_, c), ks in s["objs"].items()]) if s["objs"]
                  else f'<circle class="m-{s["cls"]}" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}"/>')
    if start:
        x, y = sx(start["x"]), sy(start["z"])
        el.append(f'<rect class="m-start" x="{x - fs * .6:.1f}" y="{y - fs * .35:.1f}" width="{fs * 1.2:.1f}" height="{fs * .7:.1f}"/>')
    for s in sites:
        text = " ".join(s["names"] + (["\u00b7".join(s["texts"])] if s["texts"] else []))
        if text:
            top_layer.append(lab.put(text, sx(s["x"]), sy(s["z"]), fs, f"m-{s['cls']}-t", fs * .6, parts=_label_parts(s) if s["objs"] else None))
    if start:
        top_layer.append(lab.put(start["short"], sx(start["x"]), sy(start["z"]), fs * .85, "m-start-t", fs * .7))
    if key:   # the names the game itself shows, where there is room: airbases first
        for p in sorted((p for p in places.all_places(key) if p["source"] == "game" and p["kind"] in ("airbase", "site", "town", "island")), key=lambda p: ("airbase", "site", "town", "island").index(p["kind"])):
            x, z = p["centre"]
            if not seen(x, z, -4):
                continue
            side = {"own": " own", "enemy": " enemy"}.get(airbases.get(p["name"]), "")
            if p["kind"] == "airbase":
                el.append(f'<circle class="m-base{side}" cx="{sx(x):.1f}" cy="{sy(z):.1f}" r="{fs * .5:.1f}"/>')
            top_layer.append(lab.put(p["name"], sx(x), sy(z), fs * .78, "m-place" + side, fs * .7, must=False))
    el += top_layer
    el.append("</g>")
    el.append(f'<g><path class="m-inkline" d="M{fs:.1f} {H - fs * 1.6:.1f}h{bar:.1f}M{fs:.1f} {H - fs * 1.9:.1f}v{fs * .6:.1f}M{fs + bar:.1f} {H - fs * 1.9:.1f}v{fs * .6:.1f}"/>'
              f'<text class="m-ink" x="{fs + bar / 2:.1f}" y="{H - fs * 2.1:.1f}" font-size="{fs * .8:.1f}" text-anchor="middle">{step} km</text></g>')
    el.append(f'<g transform="translate({W - fs * 1.4:.1f} {fs * 1.9:.1f})"><path class="m-ink" d="M0 {-fs * 1.4:.1f}L{fs * .45:.1f} 0H{-fs * .45:.1f}Z"/>'
              f'<text class="m-ink" x="0" y="{fs:.1f}" font-size="{fs * .85:.1f}" text-anchor="middle">N</text></g></svg>')
    inside = [r for r in rings if math.hypot(max(0.0, -sx(r["x"]), sx(r["x"]) - W), max(0.0, -sy(r["z"]), sy(r["z"]) - H)) <= r["r"] * k]
    return "".join(el), f"grid {step} km", inside


def large(map_name, marks, start, rings, airbases):
    """The pop-out map, same arguments as draw (a mark may also hold title, what the pointer shows, and key, its row on the page).
    Returns (world, data): world is the ground, towns, roads and rings as SVG text in LARGE units; data is what shared.js draws over it."""
    W, H = LARGE
    key = maps.canonical(map_name)
    left, top, k = _frame(marks, start, W, H, 110)
    if key:   # as much land and as little of the void outside the terrain data as the marks allow
        x0, x1, z0, z1 = terrain.extent(key)
        left = min(max(left, x0), x1 - W / k) if W / k < x1 - x0 else (x0 + x1 - W / k) / 2
        top = max(min(top, z1), z0 + H / k) if H / k < z1 - z0 else (z0 + z1 + H / k) / 2
    sx, sy = (lambda x: round((x - left) * k, 1)), (lambda z: round((top - z) * k, 1))
    el = []
    data = {"w": W, "h": H, "left": left, "top": top, "k": k, "grid": None, "places": [], "start": None,
            "pins": [{"x": sx(m["x"]), "y": sy(m["z"]), "cls": m["cls"], "text": m.get("text", ""), "name": m.get("name", ""), "title": m.get("title", ""), "key": m.get("key", ""),
                      "ref": m.get("ref", ""), "color": m.get("color", "")} for m in marks]}
    if start:
        data["start"] = {"x": sx(start["x"]), "y": sy(start["z"]), "short": start["short"], "title": start.get("label", "")}
    if key:
        png = base64.b64encode(ground(key, left, top, 1 / k, W, H)).decode("ascii")
        el.append(f'<image class="m-ground" width="{W}" height="{H}" href="data:image/png;base64,{png}"/>')
        el.append(f'<defs><clipPath id="mbclip"><rect width="{W}" height="{H}"/></clipPath></defs><g clip-path="url(#mbclip)">')
        el += _land(key, sx, sy, W, H, 1.5, 1) + ["</g>"]
        g = grid._grid(key)
        data["grid"] = {"x": g["x_min"], "z": g["z_max"], "cols": g["columns"], "rows": g["rows"]}
        kinds = ("airbase", "site", "town", "island")
        for p in sorted((p for p in places.all_places(key) if p["source"] == "game" and p["kind"] in kinds), key=lambda p: kinds.index(p["kind"])):
            x, y = sx(p["centre"][0]), sy(p["centre"][1])
            if 0 <= x <= W and 0 <= y <= H:
                data["places"].append({"x": x, "y": y, "name": p["name"], "base": p["kind"] == "airbase", "side": airbases.get(p["name"], "")})
    for r in rings:
        el.append(_ring(r, sx(r["x"]), sy(r["z"]), k))
    return "".join(el), data
