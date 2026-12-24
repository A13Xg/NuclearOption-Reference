"""Plan a ground route: python tools/route.py X0 Z0 X1 Z1 [--map Terrain1] [--off-road] [--max-slope 0.25] [--json]

By road first: vehicles path-find over the map's road network (fact ai.vehicle-roads), so when a road joins the two ends (tools/roads.py) the route is
those two points, and the game finds the way between them, bridges included (no bridge crossing was played: unk.vehicle-bridges). A road way steeper than
--max-slope is not used. Without a road, or with --off-road, it searches the ground grid (world/terrain) on a 200 m grid for the shortest path that stays
on land above 15 m and never climbs more than --max-slope between neighbouring cells, then thins it to waypoints (a spec route: [{"x", "z"}, ...]).
15 m is a design margin that keeps routes clear of the coast (the compiler warns only below 2 m, compile.LOW_GROUND_M); check the build's route-leg warnings.
"""
import argparse
import heapq
import json
import math
import sys

import roads
import terrain

STEP = 200.0
MIN_HEIGHT = 15.0   # a design margin away from the sea, not a measured limit (vehicles held at 2-7 m in play; compile.LOW_GROUND_M is 2 m)


def plan(map_name, start, goal, max_slope=0.25, step=STEP):
    """List of (x, z) waypoints from start to goal over land, or None when no path stays under max_slope."""
    def snap(p):
        return (round(p[0] / step), round(p[1] / step))
    s, g = snap(start), snap(goal)
    height = {}

    def h(c):
        if c not in height:
            height[c] = terrain.height_at(map_name, c[0] * step, c[1] * step)
        return height[c]
    dist = {s: 0.0}
    fine = {}
    prev = {}
    heap = [(0.0, s)]
    while heap:
        d, c = heapq.heappop(heap)
        if c == g:
            break
        if d > dist.get(c, 1e18):
            continue
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                if not (dx or dz):
                    continue
                n = (c[0] + dx, c[1] + dz)
                hn, hc = h(n), h(c)
                if hn is None or hn <= MIN_HEIGHT or hc is None:
                    continue
                run = step * math.hypot(dx, dz)
                slope = abs(hn - hc) / run
                if slope > max_slope:
                    continue
                if (c, n) not in fine:   # the build measures grade over 100 m windows sampled every 25 m: a cell-to-cell slope can hide a steeper bump
                    fine[(c, n)] = grade(map_name, (c[0] * step, c[1] * step), (n[0] * step, n[1] * step))
                if fine[(c, n)] is None or fine[(c, n)] > max_slope:
                    continue
                nd = d + run * (1.0 + 4.0 * slope)
                if nd < dist.get(n, 1e18):
                    dist[n] = nd
                    prev[n] = c
                    heapq.heappush(heap, (nd, n))
    if g not in prev and g != s:
        return None
    cells = [g]
    while cells[-1] != s:
        cells.append(prev[cells[-1]])
    cells.reverse()
    pts = [(c[0] * step, c[1] * step) for c in cells]
    return _thin(map_name, pts, max_slope)


def by_road(map_name, start, goal, max_slope=0.25):
    """The road way (roads.path) between two points, or None when no road joins them, it is steeper than max_slope, or the way from an end to the road
    is not drivable straight (on the sea, or too steep)."""
    r = roads.path(map_name, start, goal)
    if r is None or r["max_grade"] > max_slope:
        return None
    for a, b in ((start, r["points"][0]), (r["points"][-1], goal)):
        if math.dist(a, b) > roads.ON_ROAD_M and not _clear(map_name, a, b, max_slope):
            return None
    return r


def grade(map_name, a, b):
    """Steepest grade across any 100 m of the straight leg a-b, sampled every 25 m (the measure missionEngine's route legs report); None when the leg leaves the land."""
    d = math.dist(a, b)
    n = max(2, int(d / 25))
    hs = [terrain.height_at(map_name, a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
    if any(h is None or h <= MIN_HEIGHT for h in hs):
        return None
    w = max(1, int(round(100 / (d / n))))
    return max((abs(hs[i + w] - hs[i]) / (w * d / n) for i in range(len(hs) - w)), default=0.0)


def _clear(map_name, a, b, max_slope):
    """True when the straight leg a-b stays on land and under max_slope over every 100 m (the same measure the build reports)."""
    g = grade(map_name, a, b)
    return g is not None and g <= max_slope


def _thin(map_name, pts, max_slope):
    """Drop waypoints while the straight leg between the kept ones is still drivable."""
    out = [pts[0]]
    i = 0
    while i < len(pts) - 1:
        j = len(pts) - 1
        while j > i + 1 and not _clear(map_name, pts[i], pts[j], max_slope):
            j -= 1
        out.append(pts[j])
        i = j
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("x0", type=float)
    ap.add_argument("z0", type=float)
    ap.add_argument("x1", type=float)
    ap.add_argument("z1", type=float)
    ap.add_argument("--map", default="Terrain1")
    ap.add_argument("--max-slope", type=float, default=0.25)
    ap.add_argument("--off-road", action="store_true", help="search the ground grid even when a road joins the two ends")
    ap.add_argument("--json", action="store_true", help="print the spec route only")
    a = ap.parse_args(argv)
    road = None if a.off_road else by_road(a.map, (a.x0, a.z0), (a.x1, a.z1), a.max_slope)
    path = [(a.x0, a.z0), (a.x1, a.z1)] if road else plan(a.map, (a.x0, a.z0), (a.x1, a.z1), a.max_slope)
    if path is None:
        print("no road joins the two ends and no route stays under the slope limit; raise --max-slope or move an end", file=sys.stderr)
        return 1
    route = [{"x": int(p[0]), "z": int(p[1])} for p in path]
    if a.json:
        print(json.dumps(route))
    else:
        km = sum(math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)) / 1000
        print(f"by road: {road['length_m'] / 1000:.1f} km, steepest {road['max_grade'] * 100:.0f} %" + (f", {road['bridge_m'] / 1000:.1f} km on bridges (not played: unk.vehicle-bridges)" if road["bridge_m"] else "") + ":"
              if road else f"{len(route)} waypoints, {km:.1f} km off the roads:")
        for p in route:
            print(f"  ({p['x']}, {p['z']})  ground {terrain.height_at(a.map, p['x'], p['z']):.0f} m")
        print("spec route:", json.dumps(route))
    return 0


if __name__ == "__main__":
    sys.exit(main())
