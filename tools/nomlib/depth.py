"""How deep a mission is: layers of air defence, how fast the player runs into them, and whether anything moves or reacts.

    from nomlib.depth import depth
    findings = depth(mission, g, us, map_name)    # [{"check": "depth", "text"}], called by analysis.playability

An estimate, like the rest of analysis.py: it never fails a mission. It exists because a mission can pass every check and still be one cluster of
air defence that shoots the player down on arrival. The numbers come from the catalog (weapon ranges, altitude bands) and the straight line from the
player's start to the deepest group of required targets, flown at the height above ground it starts at, and its start speed; line of sight is ignored, so contact is the earliest it can happen.
Layers by longest air range in the catalog: long 30 km or more (StratoLance, 50 km), medium 12-30 km (Boltstrike, 15 km), short under 12 km (infrared missiles, 10 km), gun (cannon-only units, 5.5 km).
"""
import math

import terrain
from nomlib.analysis import STRATOLANCE, _player_targets, air_threats, radar_too_far, sight_line

LONG_M, MEDIUM_M = 30000.0, 12000.0
CLUSTER_M = 3000.0
ABRUPT_S = 45.0


def layer(u):
    """long / medium / short / gun for an air-defence unit (None when it cannot engage aircraft)."""
    th = air_threats(u)
    if not th:
        return None
    rng = max(r for _, r, _ in th)
    if all(w["category"] in ("Gun", "gun") for w in u["info"]["weapons"] if w["anti_air"] >= 0.3):
        return "gun"
    return "long" if rng >= LONG_M else "medium" if rng >= MEDIUM_M else "short"


def clusters(points, radius):
    """Single-linkage groups of (x, z) points, as lists of indices."""
    parent = list(range(len(points)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if math.dist(points[i], points[j]) <= radius:
                parent[find(i)] = find(j)
    out = {}
    for i in range(len(points)):
        out.setdefault(find(i), []).append(i)
    return list(out.values())


def chain_depth(g):
    """The longest run of player-facing objectives, each started by the completion of the one before (Mission Start excluded)."""
    objs = {o["name"]: o for o in g.get("objectives", [])}
    real = {n for n, o in objs.items() if o["type"] in ("DestroyUnits", "ReachWaypoints", "ReachUnits", "CaptureAirbase", "SpotUnit", "SuccessfulSortie", "DialogueBox", "CompleteOtherObjective")}
    best = {}

    def walk(n, seen):
        if n in best:
            return best[n]
        seen = seen | {n}
        d = max([walk(c, seen) for c in objs[n].get("starts", []) if c in objs and c not in seen] or [0])
        best[n] = d + (1 if n in real else 0)
        return best[n]
    root = next((n for n, o in objs.items() if o["type"] == "None"), None)
    return walk(root, frozenset()) if root else 0


def depth(mission, g, us, map_name):
    pl = next((u for u in us if u["player"] and u["list"] == "aircraft"), None)
    pf = pl["faction"] if pl else None
    if pf is None:
        return []
    enemy = [u for u in us if u["faction"] not in ("", pf)]
    ad = [(u, layer(u)) for u in enemy if u["list"] != "aircraft" and not (u["type"] in STRATOLANCE and radar_too_far(u, us))]
    ad = [(u, l) for u, l in ad if l]
    notes, flags = [], []
    flat = 0.0   # the share of the air defence in its biggest group (the intent check's depth.max_flat)

    # ---- air defence layout
    layers = sorted({l for _, l in ad}, key=["long", "medium", "short", "gun"].index)
    if ad:
        groups = clusters([(u["x"], u["z"]) for u, _ in ad], CLUSTER_M)
        biggest = max(len(x) for x in groups) / len(ad)
        flat = biggest
        notes.append(f"{len(ad)} air-defence units in {len(groups)} group(s) (units within {CLUSTER_M / 1000:g} km of each other), layers: {', '.join(layers)}")
        if len(ad) >= 4 and (len(groups) == 1 or biggest >= 0.8):
            flags.append(f"FLAT: {biggest:.0%} of the air defence sits in one group; spread it in depth (an outer radar picket, a belt on the approach, point defence at the targets: tools/compose.py site)")
        elif len(ad) >= 4 and len(layers) < 2:
            flags.append(f"SINGLE LAYER: all air defence is {layers[0]}; mix ranges so that no one tactic beats all of it")
    else:
        notes.append("no enemy air defence that can engage aircraft")

    # ---- the way in
    by_obj = _player_targets(mission, g, us, pf)
    ac = next((a for a in mission.get("aircraft", []) or [] if a.get("playerControlled")), None)
    if ac and by_obj and ad and pl.get("y") and (ac.get("startingSpeed") or 0) > 0:
        tg = max(by_obj, key=lambda b: min(math.hypot(t["x"] - pl["x"], t["z"] - pl["z"]) for t in b[1]))[1]   # the deepest target group
        a = (pl["x"], pl["y"], pl["z"])
        b = (sum(t["x"] for t in tg) / len(tg), pl["y"], sum(t["z"] for t in tg) / len(tg))
        speed = max(float(ac["startingSpeed"]), 100.0)
        agl0 = max(a[1] - (terrain.height_at(map_name, a[0], a[2]) or 0.0), 0.0)
        dist = math.dist(a, b)
        n = max(1, int(dist / 250))
        first, peak, layers_hit = None, 0, set()
        for k in range(n + 1):
            px, pz = a[0] + (b[0] - a[0]) * k / n, a[2] + (b[2] - a[2]) * k / n
            agl = agl0
            p = (px, (terrain.height_at(map_name, px, pz) or 0.0) + agl0, pz)   # terrain-following: the height above ground it started at
            hit = [(u, l) for u, l in ad if overlaps_present(u) and any(math.dist((u["x"], u["y"], u["z"]), p) <= r and lo <= agl <= hi for _, r, (lo, hi) in air_threats(u))
                   and sight_line(map_name, u, p)]   # and it sees the aircraft over the game terrain
            if hit:
                if first is None:
                    first = k
                peak = max(peak, len(hit))
                layers_hit.update(l for _, l in hit)
        t_total = dist / speed
        if first is None:
            notes.append(f"the straight line to the nearest targets ({dist / 1000:.0f} km at {speed:.0f} m/s, {t_total / 60:.1f} min) meets no air defence")
        else:
            t_contact = (dist * first / n) / speed
            warn = t_total - t_contact
            notes.append(f"first air-defence contact {t_contact / 60:.1f} min after the start, {warn:.0f} s before the targets; up to {peak} units engage at once; layers met: {', '.join(sorted(layers_hit))}")
            if warn < ABRUPT_S:
                flags.append(f"ABRUPT: only {warn:.0f} s from the first air-defence contact to the targets (under {ABRUPT_S:.0f} s); give the player a picket to find and time to react, or approach from outside the belt")

    # ---- does anything move, arrive or react
    movers = [u for u in enemy if (u["route"] or u["roams"] or (u["list"] == "aircraft" and not u["player"]))]
    held = {r["unit"] for r in g.get("units", []) if r.get("present") not in ("start", "never")}   # spawned by an event, or by a timer
    timed = [u for u in enemy if u["id"] in held]
    phases = chain_depth(g)
    kinds = len({u["type"] for u in enemy}), len({u["list"] for u in enemy})
    notes.append(f"{len(movers)} moving or flying enemy unit(s), {len(timed)} arriving later, {phases} linked objective step(s), {kinds[0]} enemy unit types over {kinds[1]} kind(s) of unit")
    if enemy and not movers and not timed and phases <= 1:
        flags.append("STATIC: nothing moves, arrives or reacts and there is a single objective step; add a reaction (a column or flight that responds, reinforcements on a timer, a second phase)")
    return [{"check": "depth", "flat": round(flat, 3), "text": "; ".join(notes) + ("".join(f". {f}" for f in flags) if flags else "")}]


def overlaps_present(u):
    """Present from the start (the way in is flown from the start)."""
    return (u.get("window") or (0.0, None))[0] in (0.0, None)
