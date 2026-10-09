"""Collect terrain-height samples from every ACMI replay: terrain = aircraft altitude (ASL) minus its radar altitude (AGL).

Writes candidates/terrain-samples-<map>.json (x, z, terrain), decimated to one sample per 100 m cell.
Run: python tools/extract_terrain_samples.py [--replays GLOB] [--out FOLDER]   (writes to out/ unless --out candidates; the repo's file came from the test replays only)
"""
import argparse
import collections
import glob
import json
import os
import re

import acmi_objects as ac
import paths

ROOT = paths.REPO
REPLAYS = paths.REPLAYS
M_PER_DEG = 111319.49
MAX_AGL = 1500.0
MAX_AGL_AGE = 0.3
MIN_TERRAIN = -20.0
MAX_TERRAIN = 1600.0


read = ac.read_text


def samples(text):
    state = {}
    out = []
    now = 0.0
    for line in text.splitlines():
        if line.startswith("#"):
            try:
                now = float(line[1:])
            except ValueError:
                pass
            continue
        m = re.match(r"^([0-9A-Fa-f]+),(.*)$", line)
        if not m:
            continue
        oid, body = m.groups()
        st = state.setdefault(oid, {"t": [None] * 9, "agl": None, "agl_time": -1e9})
        am = re.search(r"(?:^|,)AGL=([-0-9.]+)", body)
        if am:
            st["agl"] = float(am.group(1))
            st["agl_time"] = now
        tm = re.search(r"(?:^|,)T=([^,]*)", body)
        if tm:
            q = tm.group(1).split("|") + [""] * 9
            for i in range(9):
                if q[i] != "":
                    st["t"][i] = q[i]
            t = st["t"]
            try:
                x = float(t[6]) if t[6] is not None else float(t[0]) * M_PER_DEG
                z = float(t[7]) if t[7] is not None else float(t[1]) * M_PER_DEG
                alt = float(t[2])
            except (TypeError, ValueError):
                continue
            if st["agl"] is not None and 0 <= st["agl"] <= MAX_AGL and abs(now - st["agl_time"]) <= MAX_AGL_AGE:
                terrain = alt - st["agl"]
                if MIN_TERRAIN <= terrain <= MAX_TERRAIN:
                    out.append((x, z, terrain))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replays", default="*.acmi", help="glob (inside the Replays folder) of the replays to read; default all. Replays of other missions "
                    "than the ones that made the published samples change the result: say which with this option")
    ap.add_argument("--out", default=os.path.join(paths.REPO, "out"), help="folder for terrain-samples-<map>.json (default out/, git-ignored); "
                    "pass candidates to replace the repo's file")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    by_map = collections.defaultdict(dict)
    counts = collections.Counter()
    for path in sorted(glob.glob(os.path.join(REPLAYS, a.replays))):
        try:
            text = read(path)
        except ValueError as e:
            print("skipped:", e)
            continue
        m = re.search(r"MapId=NuclearOption\.([A-Za-z0-9_]+)", text[:600])
        if not m:
            continue
        for x, z, terrain in samples(text):
            by_map[m.group(1)][(round(x / 100), round(z / 100))] = (round(x), round(z), round(terrain, 1))
            counts[m.group(1)] += 1
    out_dir = os.path.join(ROOT, "candidates") if a.out == "candidates" else a.out
    for name, cells in by_map.items():
        rows = sorted(cells.values())
        with open(os.path.join(out_dir, f"terrain-samples-{name}.json"), "w", encoding="utf-8") as f:
            json.dump({"map": name, "note": "terrain = ASL - radar AGL from replays; one sample per 100 m cell",
                       "samples": [{"x": r[0], "z": r[1], "terrain": r[2]} for r in rows]}, f)
        xs = [r[0] for r in rows]
        zs = [r[1] for r in rows]
        print(f"{name}: {counts[name]} raw samples -> {len(rows)} cells | x {min(xs)}..{max(xs)} | z {min(zs)}..{max(zs)} | "
              f"terrain {min(r[2] for r in rows)}..{max(r[2] for r in rows)}")


if __name__ == "__main__":
    main()
