"""A map overview in text: size, regions, airbases, named sites, towns, roads and bridges, and a small ASCII map.
What `catalogUse.py map MAP` prints. Standard library only; the text stands alone (the PNGs in world/maps add only a picture).

    import overview; print(overview.text("Heartland"))
"""
import math

import grid
import maps
import places
import terrain

SITES = "abcdefghijklmnopqrstuvwxyz"


def _g(mp, x, z):
    try:
        return grid.encode(x, z, mp)
    except ValueError:
        return "off-grid"


def _tag(p):
    return "" if p["source"] == "game" else "  [our label]"


def markers(mp):
    """{place id: one character} for the airbases (1-9) and named sites (a-z) drawn on the ASCII map."""
    out, n, s = {}, 0, 0
    for p in places.all_places(mp):
        if p["kind"] == "airbase" and n < 9:
            n += 1
            out[p["id"]] = str(n)
        elif p["kind"] == "site" and s < len(SITES):
            out[p["id"]] = SITES[s]
            s += 1
    return out


def ascii_map(mp, width=None):
    """The map as text: ~ sea, . land, : high land (over half the highest), ^ high ground, # town, + road, = bridge, digits airbases, letters named sites.
    Rows carry the grid's row letters (10 km squares), the top line its column numbers (km)."""
    mp = maps.resolve(mp)
    x0, x1, z0, z1 = terrain.extent(mp)
    width = width or (72 if x1 - x0 <= z1 - z0 else 80)
    cw = (x1 - x0) / width                 # metres per column
    ch = cw * 2.0                          # a character is about twice as tall as wide
    rows = int(math.ceil((z1 - z0) / ch))
    hi = [p for p in places.all_places(mp) if p["kind"] == "high ground"]
    top = max((p.get("highest_m", 0) for p in hi), default=1000)
    canvas = []
    for r in range(rows):
        z = z1 - (r + 0.5) * ch
        line = []
        for c in range(width):
            x = x0 + (c + 0.5) * cw
            hs = [terrain.height_at(mp, x + i * cw / 3, z + j * ch / 3) for i in (-1, 0, 1) for j in (-1, 0, 1)]
            hs = [v for v in hs if v is not None and v > 0]
            if not hs:   # land anywhere in the cell marks it land, so small islands show
                line.append("~")
                continue
            ch_ = ":" if max(hs) > top / 2 else "."
            if any(places.contains(mp, p, x, z) for p in hi):
                ch_ = "^"
            line.append(ch_)
        canvas.append(line)

    def put(x, z, sym, over=None):
        c, r = int((x - x0) / cw), int((z1 - z) / ch)
        if 0 <= r < rows and 0 <= c < width and (over is None or canvas[r][c] in over):
            canvas[r][c] = sym
    step = max(1, int(cw / places.ROAD_STEP_M / 2))
    for x, z, _ in places.road_points(mp, bridges=False)[::step]:
        put(x, z, "+", over=".:^")
    for p in places.all_places(mp):
        if p["kind"] == "town":
            for pl in p["polygons"]:
                xs, zs = [q[0] for q in pl], [q[1] for q in pl]
                put(sum(xs) / len(xs), sum(zs) / len(zs), "#")
        elif p["kind"] == "bridge":
            (ax, az), (bx, bz) = p["segment"]
            n = max(1, int(math.hypot(bx - ax, bz - az) / cw))
            for i in range(n + 1):
                put(ax + (bx - ax) * i / n, az + (bz - az) * i / n, "=")
    for pid, sym in markers(mp).items():
        p = places.all_places(mp)[pid]
        put(p["centre"][0], p["centre"][1], sym)
    # axes: grid column numbers every 10 km on top, the row letter of each 10 km band on the left
    head = [" "] * width
    gx0 = grid._grid(mp)["x_min"]
    for c in range(width):
        k0, k1 = (x0 + c * cw - gx0) / 1000.0, (x0 + (c + 1) * cw - gx0) / 1000.0
        tens = [k for k in range(int(math.ceil(k0)), int(math.ceil(k1))) if k % 10 == 0]
        if tens:
            km = f"{tens[0]:02d}"
            if c + len(km) <= width and all(v == " " for v in head[max(0, c - 1):c + len(km) + 1]):
                for i, d in enumerate(km):
                    if c + i < width:
                        head[c + i] = d
    out = ["    " + "".join(head)]
    last = None
    for r, line in enumerate(canvas):
        letter = _g(mp, x0 + 1, z1 - (r + 0.5) * ch)[0]
        out.append((f" {letter}  " if letter != last else "    ") + "".join(line))
        last = letter
    return "\n".join(out), cw


def text(mp, width=None):
    mp = maps.resolve(mp)
    ps = places.all_places(mp)
    x0, x1, z0, z1 = terrain.extent(mp)
    land = sum(p.get("area_km2", 0) for p in ps if p["kind"] in ("landmass", "island"))
    by = lambda *k: [p for p in ps if p["kind"] in k]
    game = sum(p["source"] == "game" for p in ps)
    L = [f"{maps.display_name(mp)} ({mp}): {(x1 - x0) / 1000:.2f} x {(z1 - z0) / 1000:.2f} km, x {x0:g} to {x1:g} m, z {z0:g} to {z1:g} m; "
         f"land about {land:,.0f} km2 (sea level 0 m).",
         f"Grid: 1 km cells named like {_g(mp, 0, 0)} (row letters A-P in 10 km bands, then a-j per km; then the km column); "
         f"python tools/catalogUse.py where X Z --map {maps.display_name(mp)} gives any point's cell and place.",
         f"{len(ps)} places: {game} named by the game, the rest our labels (marked [our label]; not names a player will see in the game).", ""]
    L.append("LAND")
    for p in by("landmass", "island", "lobe", "part"):
        extra = f", highest {p['highest_m']} m" if "highest_m" in p else ""
        part = f" (part of {p['part_of']})" if p.get("part_of") else ""
        L.append(f"  {p['kind']:<9} {p['name']}{part}: {p.get('area_km2', 0):g} km2, centre {_g(mp, *p['centre'])}{extra}{_tag(p)}")
    L.append("WATER")
    for p in by("sea", "inland sea", "channel", "inlet"):
        L.append(f"  {p['kind']:<10} {p['name']}: {p.get('area_km2', 0):g} km2, centre {_g(mp, *p['centre'])}{_tag(p)}")
    L.append("RELIEF")
    for p in by("high ground", "flat zone"):
        extra = f", peak {p['highest_m']} m at {_g(mp, *p['highest_at'])}" if "highest_m" in p else ""
        L.append(f"  {p['kind']:<11} {p['name']}: {p.get('area_km2', 0):g} km2, centre {_g(mp, *p['centre'])}{extra}{_tag(p)}")
    mk = markers(mp)
    L.append("AIRBASES (native; the number is its mark on the map below)")
    for p in by("airbase"):
        al = f" (also {', '.join(p['aliases'])})" if p.get("aliases") else ""
        L.append(f"  {mk.get(p['id'], ' ')} {p['name']}{al}: ({p['centre'][0]}, {p['centre'][1]}) {_g(mp, *p['centre'])}, capture radius {p['radius_m']} m, in {_region(mp, p)}")
    if by("site"):
        L.append("NAMED SITES (custom airbases of the game's own missions; the letter is the mark)")
        for p in by("site"):
            L.append(f"  {mk.get(p['id'], ' ')} {p['name']}: ({p['centre'][0]}, {p['centre'][1]}) {_g(mp, *p['centre'])}, in {_region(mp, p)}")
    L.append("TOWNS (the map's built-up areas; # on the map)")
    for p in by("town"):
        L.append(f"  {p['name']}: {p['area_km2']:g} km2, centre ({p['centre'][0]}, {p['centre'][1]}) {_g(mp, *p['centre'])}{_tag(p)}")
    L.append("ROADS (the game's road centrelines; + on the map)")
    for p in by("road network"):
        sv = f"; passes {', '.join(p['serves'][:8])}" if p.get("serves") else ""
        br = f", {p['bridges']} bridge segments" if p.get("bridges") else ""
        L.append(f"  {p['name']}: {p['length_km']:g} km{br}{sv}{_tag(p)}")
    L.append("BRIDGES (= on the map; ground units avoid them unless asked)")
    for p in by("bridge"):
        (ax, az), (bx, bz) = p["segment"]
        L.append(f"  {p['name']} ({', '.join(p.get('aliases', []))}): {_g(mp, ax, az)} to {_g(mp, bx, bz)}, {p['length_m']} m, deck {p['deck_top_m']} m{_tag(p)}")
    art, cw = ascii_map(mp, width)
    L += ["", f"MAP (one column = {cw / 1000:.1f} km, one row = {2 * cw / 1000:.1f} km; north up): ~ sea  . land  : high land  ^ high ground  # town  + road  = bridge  "
          "1-9 airbases  a-z named sites", art]
    return "\n".join(L)


def _region(mp, p):
    x, z = p["centre"]
    for r in (0, 500, 1000, 2000):   # a coastal site's centre may sit on a sea cell: look a little around it
        for dx, dz in ((0, 0),) if r == 0 else ((r, 0), (-r, 0), (0, r), (0, -r)):
            inside = [q["name"] for q, rel, _ in places.where(mp, x + dx, z + dz) if rel == "in" and q["kind"] in ("part", "lobe", "island", "landmass")]
            if inside:
                return inside[-1] + ("" if r == 0 else " (on its coast)")
    return "the sea"
