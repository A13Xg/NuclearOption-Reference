"""render_banner: draw the README banner (docs/banner.png) from this repository's own terrain grid, with a tactical overlay and the title.

Maintainers only (needs Pillow and numpy: pip install -r requirements-extract.txt); nothing reads the result but the README.
Usage: python tools/extract/render_banner.py [--out docs/banner.png] [--font FILE.ttf]

The picture is generated, not taken from the game: shaded relief of a Heartland crop from world/terrain (the game-derived ground grid
covered by the game content disclaimer in LICENSE), a grid, range rings and a strike route drawn over it. No game artwork or logo.
"""
import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import terrain  # noqa: E402

W, H = 1280, 360
CROP = (-36000, 4000, 36000, 24250)   # x0, z0, x1, z1 metres of Heartland: coast, Maris and the mountains (aspect W:H)
FONTS = ("bahnschrift.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial.ttf")


def font(size, path=None):
    for f in ([path] if path else []) + [os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", n) for n in FONTS] + list(FONTS):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def heights():
    data, e, scale = terrain._load("Terrain1")
    g = np.frombuffer(data, dtype=np.int16).reshape(e["rows"], e["columns"]).astype(np.float32) * scale
    step = e["step_m"]
    c0, c1 = int((CROP[0] - e["x_min"]) / step), int((CROP[2] - e["x_min"]) / step)
    r0, r1 = int((CROP[1] - e["z_min"]) / step), int((CROP[3] - e["z_min"]) / step)
    crop = g[r0:r1, c0:c1][::-1]   # north up
    return np.asarray(Image.fromarray(crop).resize((W, H), Image.BILINEAR))


def shade(h):
    gy, gx = np.gradient(h)
    az, alt = math.radians(315), math.radians(35)
    slope = np.arctan(np.hypot(gx, gy) / 6.0)
    aspect = np.arctan2(-gx, gy)
    hs = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    hs = np.clip(hs, 0, 1)
    land = h > 0.5
    t = np.clip(h / 1400.0, 0, 1)[..., None]
    low, high = np.array([46, 58, 44]), np.array([150, 140, 108])        # olive lowland to dry highland
    sea_deep, sea_shallow = np.array([9, 18, 30]), np.array([20, 44, 62])
    col_land = (low * (1 - t) + high * t) * (0.45 + 0.75 * hs[..., None])
    d = np.clip(-h / 120.0, 0, 1)[..., None]
    col_sea = sea_shallow * (1 - d) + sea_deep * d
    img = np.where(land[..., None], col_land, col_sea)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), land


def overlay(img, land, title_font, sub_font, small_font):
    base = img.convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # coastline glow
    edge = Image.fromarray((land * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES).filter(ImageFilter.MaxFilter(3))
    ov.paste((120, 220, 200, 110), mask=edge)
    # grid every 5 km
    for k in range(int(CROP[0] // 5000) + 1, int(CROP[2] // 5000) + 1):
        x = (k * 5000 - CROP[0]) / (CROP[2] - CROP[0]) * W
        d.line([(x, 0), (x, H)], fill=(160, 220, 200, 38), width=1)
    for k in range(int(CROP[1] // 5000) + 1, int(CROP[3] // 5000) + 1):
        y = H - (k * 5000 - CROP[1]) / (CROP[3] - CROP[1]) * H
        d.line([(0, y), (W, y)], fill=(160, 220, 200, 38), width=1)
    # a defended site with range rings, and a strike route that skirts it
    sx, sy = int(W * 0.78), int(H * 0.42)
    for r, a in ((150, 70), (95, 95), (40, 130)):
        d.ellipse([sx - r, sy - r, sx + r, sy + r], outline=(255, 96, 64, a), width=2)
    d.polygon([(sx, sy - 9), (sx + 8, sy + 6), (sx - 8, sy + 6)], fill=(255, 110, 70, 230))
    route = [(int(W * 0.52), H - 30), (int(W * 0.62), int(H * 0.80)), (int(W * 0.70), int(H * 0.70)), (sx - 18, sy + 14)]
    for (x0, y0), (x1, y1) in zip(route, route[1:]):
        n = int(math.hypot(x1 - x0, y1 - y0) // 14)
        for i in range(n):
            if i % 2 == 0:
                d.line([(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n), (x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n)],
                       fill=(120, 230, 255, 220), width=3)
    for x, y in route[:-1]:
        d.rectangle([x - 5, y - 5, x + 5, y + 5], outline=(120, 230, 255, 230), width=2)
    # the title panel: a dark gradient from the left
    grad = Image.linear_gradient("L").rotate(90, expand=True).resize((W, H))
    grad = grad.point(lambda v: int(max(0, 235 - v * 1.6)))
    shade_panel = Image.new("RGBA", (W, H), (6, 10, 16, 255))
    shade_panel.putalpha(grad)
    out = Image.alpha_composite(Image.alpha_composite(base, ov), shade_panel)
    d = ImageDraw.Draw(out)
    d.text((56, 92), "NUCLEAR OPTION", font=sub_font, fill=(255, 140, 70, 255))
    d.text((52, 122), "Mission Builder", font=title_font, fill=(238, 244, 240, 255))
    d.text((56, 212), "Plain words in, a playable mission.json out.", font=sub_font, fill=(190, 214, 206, 255))
    d.text((56, 246), "catalog  \u00b7  plan  \u00b7  build  \u00b7  verify  \u00b7  play", font=sub_font, fill=(120, 230, 255, 255))
    d.text((56, H - 40), "Unofficial community toolkit  \u00b7  terrain rendered from the game's ground grid", font=small_font, fill=(150, 165, 160, 255))
    d.rectangle([0, H - 4, W, H], fill=(255, 120, 60, 255))
    return out.convert("RGB")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "banner.png"))
    ap.add_argument("--font", help="a .ttf to use instead of the first of: " + ", ".join(FONTS))
    a = ap.parse_args(argv)
    img, land = shade(heights())
    out = overlay(img, land, font(78, a.font), font(26, a.font), font(17, a.font))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    out.save(a.out, optimize=True)
    print(f"wrote {a.out} ({W} x {H})")


if __name__ == "__main__":
    main()
