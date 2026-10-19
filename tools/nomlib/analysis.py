"""Heuristic playability analysis of a built mission: can the player win, what threatens what, which events can never matter.

    from nomlib.analysis import playability
    findings = playability(mission, graph.analyze(mission))   # [{"check", "text"}]

Everything here is an estimate from the catalog (weapons, ranges, speeds) and the heightmap. A finding never fails a mission; it says where the
mission may not play as intended. Moving units are assumed to drive at top speed from the moment they exist (the earliest they can arrive).
"""
import functools
import json
import math
import os

import terrain
import validate_mission as vm

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LISTS = ("aircraft", "vehicles", "ships", "containers", "buildings", "scenery")
SECTION = {"aircraft": "aircraft", "vehicles": "groundVehicles", "ships": "ships", "containers": "containers", "buildings": "buildings", "scenery": "scenery"}
SURFACE_LISTS = ("vehicles", "ships", "containers", "buildings")
REARM_SHIPS = ("AssaultCarrier1", "Destroyer1", "FleetCarrier1", "Frigate1", "SmallCarrier1")   # ships that registered as an airbase (rules.json)
HORIZON_S = 1800.0   # how far ahead moving units are followed


# ---- catalog ---------------------------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def catalog():
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def _weapons_by_name():
    out = {}
    for k, w in catalog()["weapons"].items():
        out.setdefault(w.get("name"), w)
    return out


def mount(key):
    return catalog()["weapons"].get(key)


def _num(v, default=0.0):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def weapon_profile(w):
    """{name, rounds, range_m, min_range_m, alt_m, max_target_speed, anti_surface, anti_air, guided, armour} for a catalog weapon mount (has "stats") or a unit's
    stats.weapons item (carries its own range, altitude and roles from the game's WeaponInfo)."""
    own = "stats" not in w and "range_m" in w
    ref = w if "stats" in w else (w if own else _weapons_by_name().get(w.get("name")))
    st = w if own else (ref or {}).get("stats", {})
    roles = st.get("roles") or {}
    rng = st.get("range_m") or [0.0, 0.0]
    alt = st.get("target_altitude_m") or [0.0, 100000.0]
    cat = "Gun" if own and w.get("kind") == "gun" else (ref or {}).get("category", w.get("kind", ""))
    rounds = w.get("rounds") if "rounds" in w else st.get("ammo")   # a unit's rounds already total its components
    return {"name": w.get("name") or (ref or {}).get("name"), "category": cat, "rounds": _num(rounds, 0.0),
            "range_m": _num(rng[1]), "min_range_m": _num(rng[0]), "alt_m": (_num(alt[0]), _num(alt[1], 100000.0)), "known": ref is not None,
            "max_target_speed": _num(st.get("target_max_speed_ms"), 100000.0), "armour": _num(st.get("armor_tier_effectiveness"), None),
            "los": bool(st.get("line_of_sight", True)),
            "anti_surface": _num(roles.get("antiSurface")), "anti_radar": _num(roles.get("antiRadar")), "anti_air": _num(roles.get("antiAir")),
            "guided": cat not in ("Gun", "gun", "laser", "Cargo/Utility", "")}


def unit_info(list_name, type_key):
    e = catalog().get(SECTION.get(list_name, ""), {}).get(type_key) or {}
    st = e.get("stats", {})
    return {"armor": _num(st.get("armor_tier")), "sight_m": _num(st.get("sight_range_m")), "speed_ms": _num(st.get("top_speed_kmh")) / 3.6,
            "weapons": [weapon_profile(w) for w in st.get("weapons", []) or []], "name": e.get("name", type_key),
            "air_defence": e.get("type") == "Air Defense" or "SAM" in str(e.get("game_type", "")) or "AA" in str(e.get("game_code", ""))}


# ---- units and motion ------------------------------------------------------------------------------------------------------------------
def units(mission):
    """Every placed unit: {id, list, type, faction, x, y, z, route [(x, z)], player, info}."""
    out = []
    for ln in LISTS:
        for u in mission.get(ln, []) or []:
            if not isinstance(u, dict):
                continue
            p = u.get("globalPosition") or {}
            route = [((w.get("position") or {}).get("x"), (w.get("position") or {}).get("z")) for w in u.get("waypoints", []) or [] if isinstance(w, dict)]
            moves = bool(route) and not u.get("holdPosition", False)
            out.append({"id": u.get("UniqueName"), "list": ln, "type": u.get("type"), "faction": u.get("faction") or "",
                        "x": _num(p.get("x")), "y": _num(p.get("y")), "z": _num(p.get("z")), "route": [r for r in route if None not in r] if moves else [],
                        "player": bool(u.get("playerControlled")), "info": unit_info(ln, u.get("type")),
                        "roams": ln == "vehicles" and not u.get("holdPosition", False) and not route})
    return out


def track(u, t0=0.0, horizon=HORIZON_S, step=10.0):
    """[(t, x, z)] for a unit from its spawn time t0, along its route at top speed (static units: one sample per step at their position)."""
    pts, t, out = [(u["x"], u["z"])] + list(u["route"]), t0, []
    v = u["info"]["speed_ms"] or 10.0
    out.append((t, pts[0][0], pts[0][1]))
    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
        d = math.hypot(bx - ax, bz - az)
        n = max(1, int(d / (v * step)))
        for i in range(1, n + 1):
            out.append((t + d * i / n / v, ax + (bx - ax) * i / n, az + (bz - az) * i / n))
        t += d / v
        if t > horizon:
            break
    if out[-1][0] < horizon:
        out.append((horizon, out[-1][1], out[-1][2]))
    return out


def line_of_sight(map_name, a, b, step=100.0):
    """True when the straight line between a=(x, y, z) and b=(x, y, z) stays above the heightmap (2 m margin)."""
    d = math.hypot(b[0] - a[0], b[2] - a[2])
    n = max(1, int(d / step))
    for i in range(1, n):
        f = i / n
        h = terrain.height_at(map_name, a[0] + (b[0] - a[0]) * f, a[2] + (b[2] - a[2]) * f)
        if h is not None and h > a[1] + (b[1] - a[1]) * f - 2.0:
            return False
    return True


def air_threats(u):
    """Weapons of a unit that can engage aircraft: [(name, range_m, (alt_lo, alt_hi))]. An air-defence unit whose weapons have no range data in the catalog
    is given its sight range (marked 'sight')."""
    known = [(w["name"], w["range_m"], w["alt_m"]) for w in u["info"]["weapons"] if w["anti_air"] >= 0.3 and w["range_m"] > 0 and w["max_target_speed"] >= 60]
    if not known and u["info"]["air_defence"] and u["info"]["sight_m"] > 0:
        names = ", ".join(w["name"] for w in u["info"]["weapons"] if not w["known"]) or "its weapons"
        return [(f"{names}, range unknown: sight", u["info"]["sight_m"], (0.0, 100000.0))]
    return known


STRATOLANCE = ("Truck2-RSAM", "SAMTrailer1")
SAM_RADARS = ("HLT-R", "Truck2-R")
RADAR_NEAR_M = 250.0   # fired with an HLT or MSV radar 40-250 m away; not at 400 m or with none (facts sam.stratolance-radar-distance, sam.stratolance-radar-near)


def overlaps(a, b):
    """Whether two units can exist at the same time (their [spawn, removal] windows meet; an unknown time counts as overlapping)."""
    (a0, a1), (b0, b1) = a.get("window", (0.0, None)), b.get("window", (0.0, None))
    if None in (a0, b0):
        return True
    return (a1 is None or b0 <= a1) and (b1 is None or a0 <= b1)


def radar_near(u, us):
    """Distance from a StratoLance launcher to the nearest radar truck of its faction that exists at the same time (None without one)."""
    ds = [math.hypot(r["x"] - u["x"], r["z"] - u["z"]) for r in us if r["type"] in SAM_RADARS and r["faction"] == u["faction"] and overlaps(u, r)]
    return min(ds) if ds else None


def sam_sites(us):
    """StratoLance launchers that, by the test runs, will not fire: no radar truck of their faction within RADAR_NEAR_M (250 m)."""
    out = []
    for u in us:
        if u["type"] in STRATOLANCE:
            d = radar_near(u, us)
            if d is None or d > RADAR_NEAR_M:
                out.append({"check": "sites", "text": f"{u['id']} ({u['info']['name']}) has " + ("no radar truck of its faction" if d is None else f"its nearest radar truck {d:.0f} m away")
                                                      + f": StratoLance launchers fired with a radar truck (HLT-R or Truck2-R) 40-250 m away and not with one 400 m or more away or none. "
                                                      f"Put an HLT-R within {RADAR_NEAR_M:.0f} m (for example at: {{unit: '{u['id']}', range: 40, bearing: 90}})"})
    return out


def surface_reach(u):
    """How far a unit can hit a surface target: its longest anti-surface weapon, or its sight range for armed units whose weapons have no range data."""
    ws = [w for w in u["info"]["weapons"] if w["anti_surface"] > 0 or not w["known"]]
    if not ws:
        return 0.0
    known = [w["range_m"] for w in ws if w["known"] and w["range_m"] > 0]
    return max(known) if known else u["info"]["sight_m"]


# ---- checks ----------------------------------------------------------------------------------------------------------------------------
def _need(o, n):
    order = o.get("completeOrder", "CompleteAll")
    return 1 if order == "CompleteAny" else max(1, math.ceil(_num(o.get("completeSomePercent"), 0.5) * n)) if order == "CompleteSome" else n


def feasibility(mission, g, us):
    """Count check: the player's guided rounds against the targets the player's DestroyUnits objectives need."""
    out = []
    players = [u for u in us if u["player"] and u["list"] == "aircraft" and not u.get("stand_in")]
    if not players:
        return out
    pl = players[0]
    pf = pl["faction"]
    raw = next(a for a in mission["aircraft"] if a.get("UniqueName") == pl["id"])
    profs = [weapon_profile(m) for m in (mount(s.get("Key")) for s in (raw.get("savedLoadout") or {}).get("Selected", []) if s.get("Key")) if m]
    surf = sum(p["rounds"] for p in profs if p["guided"] and p["anti_surface"] >= 0.3)
    arm = sum(p["rounds"] for p in profs if p["guided"] and p["anti_surface"] < 0.3 and p["anti_radar"] >= 0.3)   # anti-radiation: radars only
    gun = any(p["category"] == "Gun" for p in profs)
    air = sum(p["rounds"] for p in profs if p["guided"] and p["anti_air"] >= 0.3)
    by_id = {u["id"]: u for u in us}
    active = {o["name"] for o in g.get("objectives", []) if o["activated"]}
    need_s, need_a, names, radars = 0, 0, [], 0
    for o in mission.get("objectives", []):
        if o.get("Type") != "DestroyUnits" or o.get("Faction") != pf or o.get("UniqueName") not in active:
            continue
        tg = [by_id[t] for t in o.get("targetUnits", []) if t in by_id and by_id[t]["faction"] not in (pf, "")]   # the player's own units (a "carrier lost" Defeat) are not targets
        if not tg:
            continue
        n_air = sum(1 for t in tg if t["list"] == "aircraft")
        n_surf = len(tg) - n_air
        k = _need(o, len(tg))
        need_a += min(n_air, k)
        need_s += min(n_surf, max(0, k - min(n_air, k)))
        names.append(o["UniqueName"])
        radars += min(sum(1 for t in tg if t["type"] in SAM_RADARS or t["info"]["air_defence"]), k)
        if n_air and not air:
            out.append({"check": "feasibility", "text": f"{o['UniqueName']!r} needs {n_air} aircraft destroyed, but the player's {pl['type']} carries no air-to-air missiles (guns only at best)"})
    best = max((p["armour"] for p in profs if p["anti_surface"] >= 0.3 and p["armour"] is not None), default=None)
    targets = {t for o in mission.get("objectives", []) if o.get("UniqueName") in names for t in o.get("targetUnits", []) if t in by_id and by_id[t]["list"] != "aircraft"}
    over = sorted(t for t in targets if best is not None and by_id[t]["info"]["armor"] > best)
    if over:
        out.append({"check": "feasibility", "text": f"{len(over)} required target(s) ({', '.join(over[:4])}{' ...' if len(over) > 4 else ''}) have a higher armour tier than the best armour-tier effectiveness "
                                                    f"of the player's air-to-ground weapons ({best:g}); they may take little or no damage: seven AGM-1 (rated 7) did nothing to a tier-8 bunker, though a 35 mm gun (rated 5) destroyed a tier-6 hangar (fact combat.armour-tier-observed, unk.weapon-vs-armour)"})
    surf += min(arm, radars)
    rearm = any(a.get("faction") == pf for a in mission.get("airbases", []) if isinstance(a, dict)) or any(u["faction"] == pf and u["type"] in REARM_SHIPS for u in us)
    if need_s and surf < need_s:
        sorties = math.ceil(need_s / surf) if surf else None
        if rearm and sorties:
            out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {need_s} surface targets and the loadout carries {surf:g} guided air-to-ground rounds: "
                                                        f"at least {sorties} sorties with rearming (one hit per target assumed; hardened targets need more; rearming on a ship was not tested)"})
        else:
            hardened = [t for o in mission.get("objectives", []) if o.get("UniqueName") in names for t in o.get("targetUnits", []) if t in by_id and by_id[t]["info"]["armor"] >= 4]
            if gun and not hardened:
                out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {need_s} surface targets; the loadout carries {surf:g} guided air-to-ground rounds, "
                                                            f"so the rest must fall to the gun (the targets are lightly armoured; check the loadout is what was intended)"})
                return out
            out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {need_s} surface targets but the loadout carries only {surf:g} guided air-to-ground rounds "
                                                        f"{'and a gun ' if gun else ''}and the player has nowhere to rearm"
                                                        f"{f' ({len(hardened)} of the targets have armour tier 4 or more)' if hardened else ''}: likely unwinnable. Use order 'some', fewer targets, a heavier loadout or an airbase of {pf} "
                                                        f"(one hit per target assumed; weapon damage against armour is not known, unk.weapon-vs-armour)"})
    return out


def allies(mission, g, us, map_name):
    """Friendly armed units that can destroy the player's required targets on their own (a DestroyUnits objective completes whoever destroys the target)."""
    pl = next((u for u in us if u["player"]), None)
    if not pl:
        return []
    pf = pl["faction"]
    by_id = {u["id"]: u for u in us}
    active = {o["name"] for o in g.get("objectives", []) if o["activated"]}
    reach = {}   # friendly id -> {target id: (weapon, km)}
    for o in mission.get("objectives", []):
        if o.get("Type") != "DestroyUnits" or o.get("Faction") != pf or o.get("UniqueName") not in active:
            continue
        for t in (by_id[x] for x in o.get("targetUnits", []) if x in by_id and by_id[x]["faction"] not in (pf, "")):
            for a in us:
                if a["faction"] != pf or a["player"] or a["list"] == "aircraft":
                    continue
                d = math.hypot(a["x"] - t["x"], a["z"] - t["z"])
                for w in a["info"]["weapons"]:
                    if w["anti_surface"] >= 0.3 and w["min_range_m"] <= d <= w["range_m"] and (
                            not w["los"] or line_of_sight(map_name, (a["x"], a["y"] + 8.0, a["z"]), (t["x"], t["y"] + 3.0, t["z"]))):
                        reach.setdefault(a["id"], {})[t["id"]] = (w["name"], d / 1000)
                        break
    out = []
    for aid, hits in reach.items():
        a = by_id[aid]
        listed = ", ".join(f"{tid} ({w}, {km:.0f} km)" for tid, (w, km) in list(hits.items())[:5]) + (f" and {len(hits) - 5} more" if len(hits) > 5 else "")
        out.append({"check": "allies", "text": f"friendly {aid} ({a['info']['name']}) can reach {len(hits)} of the player's required target(s): {listed}. A destroy objective completes whoever "
                                               f"destroys the target (fact obj.destroy-kinds), so it may finish the player's job; move it out of range if the player must do it"})
    return out


def start_exposure(mission, g, us, map_name):
    """Enemy air defence covering the player's start, or the straight line from it to each group of required targets."""
    out = []
    pl = next((u for u in us if u["player"] and u["list"] == "aircraft"), None)
    if not pl:
        return out
    pf = pl["faction"]
    ad = [(e, w) for e in us if e["faction"] not in ("", pf) and e["list"] != "aircraft"
          and not (e["type"] in STRATOLANCE and (radar_near(e, us) or 1e9) > RADAR_NEAR_M) for w in air_threats(e)]

    def covering(pt):
        agl = pt[1] - (terrain.height_at(map_name, pt[0], pt[2]) or 0.0)
        return sorted({e["id"] for e, (_, rng, alt) in ad if math.dist((e["x"], e["y"], e["z"]), pt) <= rng and alt[0] <= max(agl, 0.0) <= alt[1]
                       and line_of_sight(map_name, (e["x"], e["y"] + 3.0, e["z"]), pt)})
    a = (pl["x"], pl["y"], pl["z"])
    every = ad
    ad = [(e, w) for e, w in every if e.get("window", (0.0, None))[0] == 0.0]   # present at the start
    at_start = covering(a)
    if at_start:
        out.append({"check": "threats", "text": f"{'the player' if not pl.get('stand_in') else 'the ' + pl['id'][:1].lower() + pl['id'][1:]} starts inside enemy air defence ({', '.join(at_start[:4])}) at {pl['y']:.0f} m: move the start out of their reach or lower"})
    by_id = {u["id"]: u for u in us}
    for o in mission.get("objectives", []):
        if o.get("Type") != "DestroyUnits" or o.get("Faction") != pf:
            continue
        tg = [by_id[t] for t in o.get("targetUnits", []) if t in by_id and by_id[t]["faction"] not in (pf, "")]
        if not tg or at_start:
            continue
        ad[:] = [(e, w) for e, w in every if e.get("window", (0.0, None))[0] == 0.0 and overlaps(e, tg[0])]   # present at the start, as the flight in is modelled from it
        b = (sum(t["x"] for t in tg) / len(tg), a[1], sum(t["z"] for t in tg) / len(tg))
        n = max(1, int(math.dist(a, b) / 500))
        inside, who = 0, set()
        for k in range(n + 1):
            hits = covering(tuple(a[j] + (b[j] - a[j]) * k / n for j in range(3)))
            if hits:
                inside += 1
                who.update(hits)
        if inside:
            out.append({"check": "threats", "text": f"the straight line at {a[1]:.0f} m from the start of the {'player' if not pl.get('stand_in') else pl['id'][:1].lower() + pl['id'][1:]} to the targets of {o['UniqueName']!r} spends about {inside * 0.5:.1f} km inside enemy air defence "
                                                    f"({', '.join(sorted(who)[:4])}); fine for a defended target, but say so in the handover"})
    return out


def _spawn_times(g):
    return {u["unit"]: (0.0 if u["present"] == "start" else u.get("at")) for u in g.get("units", []) if u["present"] != "never"}


def _defeat_targets(mission, ends):
    """Units whose destruction ends the mission in Defeat for the player (DestroyUnits -> EndGame seen as Defeat)."""
    defeat_objs = {e["objective"] for e in ends if e.get("player_sees") == "Defeat"}
    return {t: o["UniqueName"] for o in mission.get("objectives", []) if o.get("UniqueName") in defeat_objs and o.get("Type") == "DestroyUnits" for t in o.get("targetUnits", [])}


def threats(mission, g, us, ends, map_name):
    out = []
    spawn = _spawn_times(g)
    protected = _defeat_targets(mission, ends)
    by_id = {u["id"]: u for u in us}
    for pid, obj in sorted(protected.items()):
        p = by_id.get(pid)
        if not p or spawn.get(pid, 0.0) is None:
            continue
        ptrack = track(p, spawn.get(pid) or 0.0)
        for e in us:
            if e["faction"] in ("", p["faction"]) or e["list"] == "aircraft":
                continue
            reach = surface_reach(e)
            if reach <= 0 or e["id"] not in spawn:
                continue
            etrack = track(e, spawn[e["id"]] or 0.0)
            hit = None
            ph = terrain.height_at(map_name, p["x"], p["z"])
            for (t1, x1, z1) in etrack:
                px, pz = min(ptrack, key=lambda s: abs(s[0] - t1))[1:]
                d = math.hypot(x1 - px, z1 - pz)
                if t1 >= (spawn.get(pid) or 0.0) and d <= reach:
                    eh, th = terrain.height_at(map_name, x1, z1), terrain.height_at(map_name, px, pz) or ph
                    # direct fire needs a line of sight: a truck 2.1 km from two MBT1 with none was not attacked (fact ai.vehicle-route-and-sight)
                    if eh is not None and th is not None and line_of_sight(map_name, (x1, eh + 4.0, z1), (px, th + 4.0, pz), 25.0):
                        hit = (t1, d)
                        break
            d0 = math.hypot(e["x"] - p["x"], e["z"] - p["z"])
            if not hit and e.get("roams") and d0 <= 12000:   # fact ai.vehicle-hold-false-advance: such vehicles advanced 3.5-12 km on the enemy
                out.append({"check": "threats", "text": f"{pid} (losing it ends in Defeat via {obj!r}) is {d0 / 1000:.1f} km from enemy {e['id']} ({e['info']['name']}), which has hold false and no route: "
                                                        f"vehicles like that advanced 3.5-12 km on the enemy in the game's mission Altercation. Set hold true if it should stay"})
                continue
            if hit:
                out.append({"check": "threats", "text": f"{pid} (losing it ends in Defeat via {obj!r}) can be engaged by enemy {e['id']} ({e['info']['name']}, reach {reach / 1000:.1f} km) "
                                                        f"from about {hit[0]:.0f} s ({hit[1] / 1000:.1f} km apart at top speed, with a line of sight); ground units may also leave their routes to attack what they see (unk.vehicle-route-following)"})
    # player waypoints inside enemy air defence with line of sight
    pf = next((u["faction"] for u in us if u["player"]), None)
    ad = [(e, w) for e in us if e["faction"] not in ("", pf) and e["list"] != "aircraft"
          and not (e["type"] in STRATOLANCE and (radar_near(e, us) or 1e9) > RADAR_NEAR_M) for w in air_threats(e)]   # a launcher without a near radar did not fire
    active = {o["name"] for o in g.get("objectives", []) if o["activated"]}
    player = next((u for u in us if u["player"]), None)
    first_leg_done = False
    for o in mission.get("objectives", []):
        if o.get("Type") != "ReachWaypoints" or o.get("Faction") != pf or o.get("UniqueName") not in active:
            continue
        wps = o.get("waypoints", []) or []
        if player and wps and ad and not first_leg_done:   # the direct line from the player's start to the first waypoint, sampled every 500 m
            first_leg_done = True
            q = wps[0].get("Position") or {}
            a, b = (player["x"], player["y"], player["z"]), (_num(q.get("x")), _num(q.get("y")), _num(q.get("z")))
            n = max(1, int(math.dist(a, b) / 500))
            inside, who = 0, set()
            for k in range(n + 1):
                pt = tuple(a[j] + (b[j] - a[j]) * k / n for j in range(3))
                hits = [e["id"] for e, (_, rng, _alt) in ad if math.dist((e["x"], e["y"], e["z"]), pt) <= rng and line_of_sight(map_name, (e["x"], e["y"] + 3.0, e["z"]), pt)]
                if hits:
                    inside += 1
                    who.update(hits)
            if inside:
                out.append({"check": "threats", "text": f"the direct line from the player's start to the first waypoint of {o['UniqueName']!r} spends about {inside * 0.5:.1f} km "
                                                        f"inside enemy air defence ({', '.join(sorted(who)[:4])}); fine if intended, otherwise move the start or the waypoint"})
        for i, wp in enumerate(wps):
            q = wp.get("Position") or {}
            pt = (_num(q.get("x")), _num(q.get("y")), _num(q.get("z")))
            seen = []
            for e, (wname, rng, alt) in ad:
                d = math.dist((e["x"], e["y"], e["z"]), pt)
                agl = pt[1] - (terrain.height_at(map_name, pt[0], pt[2]) or 0.0)
                if d <= rng and alt[0] <= max(agl, 0.0) <= alt[1] and line_of_sight(map_name, (e["x"], e["y"] + 3.0, e["z"]), pt):
                    seen.append(f"{e['id']} ({wname}, {d / 1000:.1f} of {rng / 1000:.0f} km" + ")")
            if seen:
                out.append({"check": "threats", "text": f"waypoint {i + 1} of {o['UniqueName']!r} at ({pt[0]:.0f}, {pt[2]:.0f}, alt {pt[1]:.0f}) is inside enemy air defence with line of sight: "
                                                        + ", ".join(sorted(set(seen))[:4]) + (" ..." if len(set(seen)) > 4 else "")})
    return out


def events(mission, g, ends):
    """Events that can never matter: they cannot fire before the mission is certain to have ended. And low, small ReachWaypoints a fly-by completes."""
    out = []
    tl = {r["objective"]: r for r in g.get("timeline", [])}
    stoppable = {t for x in mission.get("outcomes", []) if x.get("Type") == "StopOrCompleteObjective" for t in x.get("objectivesToStart", [])}
    certain_end = [r["fires_at"] + _num(e.get("delay_s")) for e in ends for r in [tl.get(e["objective"])]
                   if r and r.get("certain") and r.get("fires_at") is not None and e["objective"] not in stoppable]
    if certain_end:
        t_end = min(certain_end)
        for name, r in tl.items():
            lo = (r.get("fires_between") or [None])[0]
            if lo is not None and lo > t_end and r.get("type") not in ("None",):
                out.append({"check": "events", "text": f"{name!r} cannot fire before {lo:g} s, but the mission is certain to end by {t_end:g} s: it never happens"})
    mp = vm.map_name_of(mission)
    for o in mission.get("objectives", []):
        if o.get("Type") != "ReachWaypoints":
            continue
        for i, wp in enumerate(o.get("waypoints", []) or []):
            q = wp.get("Position") or {}
            h = terrain.height_at(mp, _num(q.get("x")), _num(q.get("z")))
            if h is not None and _num(q.get("y")) - h < 150 and _num(wp.get("Range"), 1000.0) <= 500:
                out.append({"check": "events", "text": f"{o['UniqueName']!r} waypoint {i + 1} is a small, low point ({_num(wp.get('Range')):.0f} m): the range counts height (fact obj.reachwaypoints-3d), but a fly-by lower than the range still completes it. "
                                                       f"If the player must land or hover there, follow it with a 'sortie' event or check it by eye in play"})
    return out


CARRIERS = ("AssaultCarrier1", "FleetCarrier1", "SmallCarrier1", "Destroyer1", "Frigate1")


def spawn_stand_in(mission, us):
    """With no player aircraft placed, the place the player spawns stands in for their start: a carrier-class ship, else an airbase, of the one joinable faction
    that has one. 500 m above it, no loadout (so the feasibility check stays silent)."""
    joinable = {f.get("factionName") for f in mission.get("factions", []) if isinstance(f, dict) and not f.get("preventJoin")}
    ships = [u for u in us if u["type"] in CARRIERS and u["faction"] in joinable]
    bases = [a for a in mission.get("airbases", []) if isinstance(a, dict) and a.get("faction") in joinable and a.get("faction")]
    facs = {u["faction"] for u in ships} | {a.get("faction") for a in bases}
    if len(facs) != 1:
        return None
    if ships:
        x, z = ships[0]["x"], ships[0]["z"]
        where = ships[0]["id"]
    else:
        c = vm.airbase_center(vm.map_name_of(mission), bases[0].get("UniqueName")) or (bases[0].get("Center") or {})
        if "x" not in c:
            return None
        x, z, where = c["x"], c["z"], bases[0].get("UniqueName")
    return {"id": f"Player (spawning at {where})", "list": "aircraft", "type": "", "faction": facs.pop(), "x": x, "y": 500.0, "z": z, "route": [],
            "player": True, "info": unit_info("aircraft", ""), "roams": False, "stand_in": True}


def playability(mission, g, ends=()):
    """All heuristic findings for a mission. `ends` is verification's metrics['ends'] (who sees Victory or Defeat)."""
    mp = vm.map_name_of(mission)
    if not g or mp is None:
        return []
    us = units(mission)
    if not any(u["player"] for u in us):
        stand_in = spawn_stand_in(mission, us)
        if stand_in:
            us.append(stand_in)
    rows = {r["unit"]: r for r in g.get("units", [])}
    for u in us:   # when each unit exists: from its spawn time (None: unknown) to its removal (None: never or unknown)
        r = rows.get(u["id"], {})
        u["window"] = (r.get("at", 0.0), r.get("removed_at"))
    return (feasibility(mission, g, us) + threats(mission, g, us, list(ends), mp) + start_exposure(mission, g, us, mp) + allies(mission, g, us, mp)
            + events(mission, g, list(ends)) + sam_sites(us))
