"""The game's road network as a graph (world/features.json roads): the way a ground vehicle drives between two points near roads.

    import roads
    roads.path("Terrain1", (-9895, -6310), (13042, 19565))
    # {"points": [(x, z), ...], "length_m", "max_grade", "bridge_m"} or None when no road joins the two ends
    roads.trail("Terrain1", start, goal, 40.0, 4)   # where a column of 4 stands on the road behind `start`, driving to `goal`: [(x, z, heading)] or None

In play vehicles kept to the map's roads between their route points, and the game's code path-finds every destination over the road network (fact
ai.vehicle-roads). The shortest way over the centrelines is this module's estimate of that path; whether vehicles cross the bridges was not played
(unk.vehicle-bridges).
"""
import collections
import heapq
import math

import places

OFF_ROAD_M = 1000.0    # design margin: an end up to this far from a road is taken to be driven to over it (played: route points 30-150 m off the road, ai.vehicle-roads)
MIN_LEG_M = 1000.0     # design margin: a shorter leg is judged as a straight line (300 m legs on open ground were driven straight: ai.route-paced-drive)
ON_ROAD_M = 30.0       # a column whose first vehicle starts this close to a centreline is lined up along the road
JOIN_M = 10.0          # road ends this close to another road meet it: of the ends that share no point with one, nearly all lie within 5 m, the rest over 40 m
GRADE_M = 100.0        # grades are measured over this distance, as the build measures straight legs

_cache = {}


def _on(p, q, x, z):
    """(metres from the point to the segment p-q, metres along the line of the nearest point)."""
    dx, dz = q[0] - p[0], q[2] - p[2]
    t = max(0.0, min(1.0, ((x - p[0]) * dx + (z - p[2]) * dz) / (dx * dx + dz * dz or 1.0)))
    return math.hypot(x - p[0] - t * dx, z - p[2] - t * dz), p[3] + t * (q[3] - p[3])


def _measured(points):
    """[(x, y, z)] with the metres from the first point added to each."""
    out, s = [], 0.0
    for p in points:
        if out:
            s += math.hypot(p[0] - out[-1][0], p[2] - out[-1][2])
        out.append((*p, s))
    return out


def _split(raw):
    """The lines cut wherever another line's end meets their middle (within JOIN_M), so that every junction is at line ends."""
    size = 500.0
    cells = collections.defaultdict(set)   # which lines pass a 500 m square, so each end is compared with its neighbours only
    for i, (pts, _) in enumerate(raw):
        for p, q in zip(pts, pts[1:]):
            for cx in range(int((min(p[0], q[0]) - JOIN_M) // size), int((max(p[0], q[0]) + JOIN_M) // size) + 1):
                for cz in range(int((min(p[2], q[2]) - JOIN_M) // size), int((max(p[2], q[2]) + JOIN_M) // size) + 1):
                    cells[cx, cz].add(i)
    cuts = collections.defaultdict(set)
    for i, (pts, _) in enumerate(raw):
        for x, _y, z, _s in (pts[0], pts[-1]):
            for j in cells[x // size, z // size] - {i}:
                line = raw[j][0]
                d, s = min(_on(p, q, x, z) for p, q in zip(line, line[1:]))
                if d <= JOIN_M and JOIN_M < s < line[-1][3] - JOIN_M:
                    cuts[j].add(round(s, 1))
    out = []
    for j, (line, bridge) in enumerate(raw):
        at = [0.0]
        for s in sorted(cuts[j]):
            if s - at[-1] > JOIN_M:
                at.append(s)
        at.append(line[-1][3])
        out += [(_measured(_cut(line, s0, s1)), bridge) for s0, s1 in zip(at, at[1:])] if len(at) > 2 else [(line, bridge)]
    return out


def _network(map_name):
    """{"lines": [[(x, y, z, metres from the line's start)]], "bridge": [bool], "ends": [(node, node)], "adj": {node: [(node, metres, line)]}, "part": {node: n}}"""
    if map_name in _cache:
        return _cache[map_name]
    lines, bridge, ends, adj, nodes = [], [], [], collections.defaultdict(list), collections.defaultdict(list)

    def node(x, z):   # one node for all line ends within JOIN_M of the first of them
        cx, cz = int(x // JOIN_M), int(z // JOIN_M)
        near = [n for i in (-1, 0, 1) for j in (-1, 0, 1) for n in nodes[cx + i, cz + j] if math.hypot(n[0] - x, n[1] - z) <= JOIN_M]
        if near:
            return min(near, key=lambda n: math.hypot(n[0] - x, n[1] - z))
        nodes[cx, cz].append((x, z))
        return x, z
    raw = [(_measured([(x, y, z) for x, z, y in r["points"]]), bool(r["bridge"])) for r in places.features(map_name)["roads"]]
    for pts, on_bridge in _split([r for r in raw if r[0][-1][3] > 0]):
        s = pts[-1][3]
        a, b = node(pts[0][0], pts[0][2]), node(pts[-1][0], pts[-1][2])
        adj[a].append((b, s, len(lines)))
        adj[b].append((a, s, len(lines)))
        lines.append(pts)
        bridge.append(on_bridge)
        ends.append((a, b))
    part = {}
    for n in adj:
        if n in part:
            continue
        part[n], todo = len(part), [n]
        while todo:
            u = todo.pop()
            for v, _, _ in adj[u]:
                if v not in part:
                    part[v] = part[n]
                    todo.append(v)
    _cache[map_name] = {"lines": lines, "bridge": bridge, "ends": ends, "adj": adj, "part": part}
    return _cache[map_name]


def _nearest(net, x, z, limit):
    """{part of the network: (metres off the road, line, metres along it)} for every part with a road within `limit` of the point."""
    out = {}
    for i, pts in enumerate(net["lines"]):
        part = net["part"][net["ends"][i][0]]
        for p, q in zip(pts, pts[1:]):
            if min(p[0], q[0]) - limit > x or max(p[0], q[0]) + limit < x or min(p[2], q[2]) - limit > z or max(p[2], q[2]) + limit < z:
                continue
            d, s = _on(p, q, x, z)
            if d <= limit and d < out.get(part, (math.inf,))[0]:
                out[part] = (d, i, s)
    return out


def _cut(pts, s0, s1):
    """The points of a line from s0 to s1 metres along it (backwards when s1 < s0), as (x, y, z)."""
    def at(s):
        for p, q in zip(pts, pts[1:]):
            if s <= q[3]:
                t = (s - p[3]) / ((q[3] - p[3]) or 1.0)
                return tuple(p[k] + t * (q[k] - p[k]) for k in range(3))
        return pts[-1][:3]
    lo, hi = min(s0, s1), max(s0, s1)
    out = [at(lo)] + [p[:3] for p in pts if lo < p[3] < hi] + [at(hi)]
    return out if s0 <= s1 else out[::-1]


def _way(map_name, start, goal):
    """[(line, from metre, to metre)] of the shortest way over the roads between the road points nearest to the two ends, or None."""
    net = _network(map_name)
    a, b = _nearest(net, *start, OFF_ROAD_M), _nearest(net, *goal, OFF_ROAD_M)
    both = [p for p in a if p in b]
    if not both:
        return None
    part = min(both, key=lambda p: a[p][0] + b[p][0])
    (_, la, sa), (_, lb, sb) = a[part], b[part]
    len_a, len_b = net["lines"][la][-1][3], net["lines"][lb][-1][3]
    dist, prev, heap = {}, {}, []
    for node, d, to in ((net["ends"][la][0], sa, 0.0), (net["ends"][la][1], len_a - sa, len_a)):
        if d < dist.get(node, math.inf):
            dist[node], prev[node] = d, (None, (la, sa, to))
            heapq.heappush(heap, (d, node))
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w, i in net["adj"][u]:
            if d + w < dist.get(v, math.inf):
                full = net["lines"][i][-1][3]
                dist[v], prev[v] = d + w, (u, (i, 0.0, full) if net["ends"][i][0] == u else (i, full, 0.0))
                heapq.heappush(heap, (d + w, v))
    best = (abs(sb - sa), None, [(la, sa, sb)]) if la == lb else (math.inf, None, None)
    for node, d, frm in ((net["ends"][lb][0], sb, 0.0), (net["ends"][lb][1], len_b - sb, len_b)):
        if dist.get(node, math.inf) + d < best[0]:
            best = (dist[node] + d, node, [(lb, frm, sb)])
    _, node, way = best
    if way is None:
        return None
    while node is not None:
        node, step = prev[node]
        way.insert(0, step)
    return [s for s in way if s[1] != s[2]]


def path(map_name, start, goal):
    """The shortest way over the game's roads between two (x, z) points, each within OFF_ROAD_M of a road: {"points", "length_m" (with the way to and
    from the road), "max_grade" (over GRADE_M, along the road), "bridge_m" (metres on bridges)}; None when no road joins them. The way between an end
    and the road is a straight line the caller checks: start to points[0], points[-1] to goal."""
    way = _way(map_name, start, goal)
    if not way:
        return None
    net = _network(map_name)
    pts = []
    for i, s0, s1 in way:
        pts += _cut(net["lines"][i], s0, s1)[1 if pts else 0:]
    on_road = sum(abs(s1 - s0) for _, s0, s1 in way)
    run, along = [0.0], 0.0
    for p, q in zip(pts, pts[1:]):
        along += math.hypot(q[0] - p[0], q[2] - p[2])
        run.append(along)
    grade, j = 0.0, 0
    for k in range(len(pts)):
        while j < k and run[k] - run[j + 1] >= GRADE_M:
            j += 1
        if run[k] - run[j] >= GRADE_M:
            grade = max(grade, abs(pts[k][1] - pts[j][1]) / (run[k] - run[j]))
    return {"points": [(p[0], p[2]) for p in pts],
            "length_m": on_road + math.hypot(pts[0][0] - start[0], pts[0][2] - start[1]) + math.hypot(pts[-1][0] - goal[0], pts[-1][2] - goal[1]),
            "max_grade": grade, "bridge_m": sum(abs(s1 - s0) for i, s0, s1 in way if net["bridge"][i])}


def trail(map_name, start, goal, spacing, count):
    """[(x, z, heading)] for a column of `count` vehicles standing on the road one behind the other, the first at `start`, facing the way it drives to
    `goal`. At a junction the column's tail follows the straightest road. None when `start` is not on a road, no road joins the two, or the road ends first."""
    way = _way(map_name, start, goal)
    if not way:
        return None
    net = _network(map_name)
    i, s0, s1 = way[0]
    here = _cut(net["lines"][i], s0, s1)
    if math.hypot(here[0][0] - start[0], here[0][2] - start[1]) > ON_ROAD_M:
        return None
    need = spacing * (count - 1)
    back = _cut(net["lines"][i], s0, 0.0 if s1 > s0 else net["lines"][i][-1][3])   # from the start, away from the goal
    node = net["ends"][i][0 if s1 > s0 else 1]
    used = {i}

    def length(ps):
        return sum(math.hypot(q[0] - p[0], q[2] - p[2]) for p, q in zip(ps, ps[1:]))

    def head(p, q):
        return math.degrees(math.atan2(q[0] - p[0], q[2] - p[2])) % 360
    while length(back) < need:
        was = head(back[-2], back[-1]) if length(back) > 0 else head(here[1], here[0])
        turns = []
        for v, w, k in net["adj"][node]:
            if k not in used:
                ps = _cut(net["lines"][k], *((0.0, w) if net["ends"][k][0] == node else (w, 0.0)))
                turns.append((abs((head(ps[0], ps[1]) - was + 180) % 360 - 180), k, v, ps))
        if not turns:
            return None
        _, k, node, ps = min(turns)
        used.add(k)
        back = (back if length(back) > 0 else []) + ps[1 if length(back) > 0 else 0:]
    out = [(start[0], start[1], head(here[0], here[1]))]
    seg, s = 0, 0.0
    for n in range(1, count):
        want = spacing * n
        while True:
            p, q = back[seg], back[seg + 1]
            d = math.hypot(q[0] - p[0], q[2] - p[2])
            if s + d >= want - 1e-6 and d > 0:
                t = min(1.0, (want - s) / d)
                out.append((p[0] + t * (q[0] - p[0]), p[2] + t * (q[2] - p[2]), head(q, p)))
                break
            s += d
            seg += 1
    return out
