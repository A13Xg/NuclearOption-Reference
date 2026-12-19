"""Render world/maps/<MAP>.png: a picture of each map for models that can see images.

Maintainer tool; the PNGs are committed, so the product never runs this. Everything the picture shows is also text:
`python tools/catalogUse.py map MAP`, `places MAP` and `where`.

    python tools/extract/render_maps.py

Drawn from world/terrain (relief shading over height colours, the sea by depth), world/features.json (roads, bridges,
built-up areas) and world/places.json (airbases, named sites and region labels: white boxes are the game's own names,
grey italics-free labels in brackets are our labels), with the grid of world/coordinates.json (10 km squares labelled by row
letter and km column, 1 km ticks on the edges). Needs numpy and Pillow: pip install -r requirements-extract.txt.
"""
import json
import os
import sys

try:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ImportError as e:  # pragma: no cover - maintainer tool
    sys.exit(f"tools/extract/render_maps.py needs numpy and Pillow ({e}). pip install -r requirements-extract.txt")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import grid  # noqa: E402
import maps  # noqa: E402
import places  # noqa: E402
import terrain  # noqa: E402

PX_M = {"Terrain1": 80.0, "Terrain_naval": 100.0, "Terrain_inland1": 150.0}   # metres per pixel: 1024 x 1024, 1638 x 819 and 1092 x 1092
MARGIN = 28


def font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(mp):
    data, e, scale = terrain._load(mp)
    h = np.frombuffer(data.tobytes(), dtype="<i2").reshape(e["rows"], e["columns"]).astype(np.float32) * scale
    k = int(PX_M[mp] / e["step_m"])
    h = h[: (h.shape[0] // k) * k, : (h.shape[1] // k) * k].reshape(h.shape[0] // k, k, h.shape[1] // k, k).mean(axis=(1, 3))
    H, W = h.shape
    land = h > 0
    # relief shading (light from the north-west)
    gy, gx = np.gradient(h, PX_M[mp])
    shade = np.clip(0.75 + (-gx * 1.0 + gy * 1.0) * 1.2, 0.35, 1.25)
    t = np.clip(h / max(1.0, float(h[land].max()) if land.any() else 1.0), 0, 1)
    low, mid, high = np.array([120, 160, 90]), np.array([190, 170, 120]), np.array([240, 240, 235])
    col = np.where(t[..., None] < 0.5, low + (mid - low) * (t[..., None] / 0.5), mid + (high - mid) * ((t[..., None] - 0.5) / 0.5))
    col = np.clip(col * shade[..., None], 0, 255)
    depth = np.clip(-h / 200.0, 0, 1)[..., None]
    sea = np.array([150, 200, 230]) * (1 - depth) + np.array([60, 110, 170]) * depth
    rgb = np.where(land[..., None], col, sea).astype(np.uint8)
    w = (json.load(open(os.path.join(ROOT, "world", "features.json"), encoding="utf-8"))["maps"].get(mp) or {}).get("water")
    if w:   # water above sea level (lakes, the reservoir, rivers) in the shallow-sea colour
        wet = np.zeros((e["rows"], e["columns"]), bool)
        for r, c0, c1, _s in w["runs"]:
            wet[r, c0:c1 + 1] = True
        wet = wet[: H * k, : W * k].reshape(H, k, W, k).mean(axis=(1, 3)) >= 0.5
        rgb[wet] = [150, 200, 230]
    img = Image.new("RGB", (W + 2 * MARGIN, H + 2 * MARGIN), (255, 255, 255))
    img.paste(Image.fromarray(rgb), (MARGIN, MARGIN))
    d = ImageDraw.Draw(img)
    x0, z1 = e["x_min"], e["z_max"]

    def px(x, z):
        return MARGIN + (x - x0) / PX_M[mp], MARGIN + (z1 - z) / PX_M[mp]
    f = places.features(mp)
    for t_ in places.towns(mp):
        for pl in t_["polygons"]:
            d.polygon([px(*p) for p in pl], fill=(150, 90, 80), outline=(110, 60, 50))
    for r in f["roads"]:
        d.line([px(p[0], p[1]) for p in r["points"]], fill=(90, 90, 90), width=1)
    for b in f["bridges"]:
        d.line([px(*b["from"]), px(*b["to"])], fill=(20, 20, 20), width=3)
    # the grid: 10 km lines labelled, 1 km ticks on the edges
    g = grid._grid(mp)
    small, mid_f = font(11), font(13)
    for km in range(0, g["columns"] + 1):
        x = g["x_min"] + km * 1000
        if not (e["x_min"] <= x <= e["x_max"]):
            continue
        X = px(x, 0)[0]
        if km % 10 == 0:
            d.line([(X, MARGIN), (X, MARGIN + H)], fill=(255, 255, 255), width=1)
            d.text((X + 2, 4), f"{km:02d}", fill=(0, 0, 0), font=small)
        else:
            d.line([(X, MARGIN - 4), (X, MARGIN)], fill=(0, 0, 0))
            d.line([(X, MARGIN + H), (X, MARGIN + H + 4)], fill=(0, 0, 0))
    for row in range(0, g["rows"] + 1):
        z = g["z_max"] - row * 1000
        if not (e["z_min"] <= z <= e["z_max"]):
            continue
        Y = px(0, z)[1]
        if row % 10 == 0:
            d.line([(MARGIN, Y), (MARGIN + W, Y)], fill=(255, 255, 255), width=1)
            if row // 10 < 26:
                d.text((6, Y + 2), chr(65 + row // 10), fill=(0, 0, 0), font=mid_f)
        else:
            d.line([(MARGIN - 4, Y), (MARGIN, Y)], fill=(0, 0, 0))
            d.line([(MARGIN + W, Y), (MARGIN + W + 4, Y)], fill=(0, 0, 0))
    # labels: regions (our labels, grey, in brackets), then the game's names in white boxes on top
    ps = places.all_places(mp)
    for p in ps:
        if p["source"] != "game" and p["kind"] in ("landmass", "part", "lobe", "island", "inland sea", "high ground", "channel") and p.get("area_km2", 0) >= (20 if mp == "Terrain1" else 5):
            X, Y = px(*p["centre"])
            d.text((X, Y), f"[{p['name']}]", fill=(40, 40, 40), font=small, anchor="mm")
    for p in ps:
        if p["source"] == "game" or p["kind"] == "town":
            X, Y = px(*p["centre"])
            if p["kind"] in ("airbase", "site"):
                d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill=(220, 30, 30) if p["kind"] == "airbase" else (240, 160, 0), outline=(0, 0, 0))
                Y -= 12
            label = p["name"] if p["source"] == "game" else f"[{p['name']}]"
            bb = d.textbbox((X, Y), label, font=mid_f if p["source"] == "game" else small, anchor="mm")
            d.rectangle([bb[0] - 2, bb[1] - 1, bb[2] + 2, bb[3] + 1], fill=(255, 255, 255) if p["source"] == "game" else (235, 235, 235))
            d.text((X, Y), label, fill=(0, 0, 0), font=mid_f if p["source"] == "game" else small, anchor="mm")
    title = (f"{maps.display_name(mp)} ({mp}). Grid: 10 km squares (row letter, km column; 1 km ticks). Red: airbases. Orange: named sites. "
             "Boxed: the game's names. [Brackets]: our labels. Text: catalogUse.py map")
    d.text((MARGIN, H + MARGIN + 8), title, fill=(0, 0, 0), font=small)
    out = os.path.join(ROOT, "world", "maps", f"{mp}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img = img.quantize(colors=128, method=Image.Quantize.MEDIANCUT)   # a palette keeps the file small
    img.save(out, optimize=True)
    print(f"{out}: {img.size[0]} x {img.size[1]}, {os.path.getsize(out) / 1e6:.2f} MB")


if __name__ == "__main__":
    for m in maps.keys():
        render(m)
