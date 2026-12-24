"""Heuristic playability analysis of a built mission: can the player win, what threatens what, which events can never matter.

    from nomlib.analysis import playability
    findings = playability(mission, graph.analyze(mission))   # [{"check", "text"}]

Everything here is an estimate from the catalog (weapons, ranges, speeds) and the ground grid (world/terrain). A finding never fails a mission; it says where the
mission may not play as intended. Moving units are assumed to drive at top speed from the moment they exist (the earliest they can arrive).
"""
import functools
import json
import math
import os
import re

import grid
from nomlib.catalog import weapon_label
from nomlib.defaults import ALLY_EYE_M, ATTACK_AGL_M, CRUISE_MS, DENSE_SAM_COUNT, DENSE_SAM_M, SAM_MAST_M, STRIKE_SLACK_S, TURN_GROUND_S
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
    cat = "Gun" if own and w.get("kind") == "gun" else (weapon_label(ref) if ref else w.get("kind", ""))
    rounds = w.get("rounds") if "rounds" in w else st.get("ammo")   # a unit's rounds already total its components
    return {"name": w.get("name") or (ref or {}).get("name"), "category": cat, "kind": w.get("kind") if own else None, "rounds": _num(rounds, 0.0),
            "range_m": _num(rng[1]), "min_range_m": _num(rng[0]), "alt_m": (_num(alt[0]), _num(alt[1], 100000.0)), "known": ref is not None,
            "max_target_speed": _num(st.get("target_max_speed_ms"), 100000.0), "armour": _num(st.get("armor_tier_effectiveness"), None),
            "pierce": _num(st.get("pierce_damage")), "blast": _num(st.get("blast_damage")),
            "los": bool(st.get("line_of_sight", True)),
            "anti_surface": _num(roles.get("antiSurface")), "anti_radar": _num(roles.get("antiRadar")), "anti_air": _num(roles.get("antiAir")),
            "anti_missile": _num(roles.get("antiMissile")), "seeker": ((ref if not own else _weapons_by_name().get(w.get("name"))) or {}).get("seeker"),
            "guided": cat not in ("Gun", "gun", "laser", "Cargo/Utility", "")}


def loadout_profiles(aircraft_type, keys):
    """weapon_profile of each mount in a loadout (one key per station), its rounds counted on every pylon of the station: the game puts a station's
    mount on each of its pylons (catalog stations[i].pylons; fact loadout.paired-pylons), so two bomb_250_triple stations of two pylons carry 12 PAB-250."""
    sts = (catalog()["aircraft"].get(aircraft_type) or {}).get("stats", {}).get("stations", [])
    out = []
    for i, key in enumerate(keys or []):
        m = mount(key) if key else None
        if not m:
            continue
        p = weapon_profile(m)
        p["rounds"] *= (sts[i].get("pylons") or 1) if i < len(sts) else 1
        out.append(p)
    return out


def unit_info(list_name, type_key):
    e = catalog().get(SECTION.get(list_name, ""), {}).get(type_key) or {}
    st = e.get("stats", {})
    sv = st.get("services") or {}
    return {"armor": _num(st.get("armor_tier")), "tolerance": _num(st.get("damage_tolerance"), None), "sight_m": _num(st.get("sight_range_m")), "speed_ms": _num(st.get("top_speed_kmh")) / 3.6,
            "weapons": [weapon_profile(w) for w in st.get("weapons", []) or []], "name": e.get("name", type_key), "height_m": _num((st.get("size_m") or [0.0, 0.0])[1]),
            "rearm_m": max((_num(r.get("Range")) for r in sv.get("rearmer", [])), default=0.0), "refuel_m": max((_num(r.get("range")) for r in sv.get("refueler", [])), default=0.0),
            # the game's anti-air classes (VehicleType AAA, IR_SAM, R_SAM), or a ground vehicle with a launcher the game scores mainly anti-air (the Hexhound SAM is class UGV)
            "air_defence": e.get("game_type") in ("AAA", "IR_SAM", "R_SAM") or "AA" in str(e.get("game_code", "")) or (list_name == "vehicles" and any(
                w.get("kind") == "launcher" and _num((w.get("roles") or {}).get("antiAir")) >= 0.75 for w in st.get("weapons", []) or []))}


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
    """True when the straight line between a=(x, y, z) and b=(x, y, z) stays above the ground (2 m margin)."""
    d = math.hypot(b[0] - a[0], b[2] - a[2])
    n = max(1, int(d / step))
    for i in range(1, n):
        f = i / n
        h = terrain.height_at(map_name, a[0] + (b[0] - a[0]) * f, a[2] + (b[2] - a[2]) * f)
        if h is not None and h > a[1] + (b[1] - a[1]) * f - 2.0:
            return False
    return True


def sight_line(map_name, u, p):
    """True when an air-defence unit u sees the point p=(x, y, z) over the game terrain: a sight line sampled from SAM_MAST_M above the unit."""
    return line_of_sight(map_name, (u["x"], u["y"] + SAM_MAST_M, u["z"]), p)


def approach_agl(mission, us, map_name):
    """The attack height above the targets: the player's declared start height above the ground when it starts in the air (its `agl`, or its `alt`
    less the ground, as built), else ATTACK_AGL_M. Returns (metres, where it came from)."""
    pl = next((u for u in us if u["player"] and u["list"] == "aircraft"), None)
    ac = next((a for a in mission.get("aircraft", []) or [] if isinstance(a, dict) and a.get("playerControlled")), None)
    if pl and ac and (ac.get("startingSpeed") or 0) > 0:
        ground = terrain.height_at(map_name, pl["x"], pl["z"])
        agl = pl["y"] - max(ground if ground is not None else 0.0, 0.0)
        if agl > 0:
            return agl, "the player's start height"
    return ATTACK_AGL_M, "the default ATTACK_AGL_M"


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
RADAR_NEAR_M = 275.0   # the SAMTrailer1 fired with an HLT radar 40-275 m away (no Truck2-RSAM run had one that near: unknown); not at 300 m or more or with none (facts sam.stratolance-radar-275, sam.stratolance-radar-300, sam.stratolance-radar-distance, sam.stratolance-radar-near)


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


def radar_too_far(u, us):
    """True when a StratoLance launcher has no radar truck of its faction within RADAR_NEAR_M (a radar at 0 m is near)."""
    d = radar_near(u, us)
    return d is None or d > RADAR_NEAR_M


def blind_launchers(us):
    """Ids of the StratoLance launchers without a radar truck of their faction within RADAR_NEAR_M: none like it ever fired."""
    return {u["id"] for u in us if u["type"] in STRATOLANCE and radar_too_far(u, us)}


def sam_sites(us):
    """StratoLance launchers that, by the test runs, will not fire: no radar truck of their faction within RADAR_NEAR_M (275 m)."""
    out = []
    for u in us:
        if u["type"] in STRATOLANCE:
            d = radar_near(u, us)
            if d is None or d > RADAR_NEAR_M:
                out.append({"check": "sites", "text": f"{u['id']} ({u['info']['name']}) has " + ("no radar truck of its faction" if d is None else f"its nearest radar truck {d:.0f} m away")
                                                      + f": StratoLance launchers fired with a radar truck (HLT-R or Truck2-R) 40-275 m away and not with one 300 m or more away or none. "
                                                      f"Put an HLT-R within {RADAR_NEAR_M:.0f} m (for example at: {{unit: '{u['id']}', range: 40, bearing: 90}})"})
    return out


DRONE_RADAR_M = 50000.0   # a UCAV1 fired with a radar truck a few km away; those 60 km or more from one, or without one, never fired (facts air.q4d-radar-lock, air.q4d-radar-lanes)


def drone_radar(mission, us):
    """AI Q-4Ds (UCAV1, no radar of their own) with only air-to-air missiles that, by the test runs, will not fire at aircraft: no radar truck of their faction near."""
    from nomlib import loadouts
    keys = {a.get("UniqueName"): [s.get("Key", "") for s in (a.get("savedLoadout") or {}).get("Selected", []) if isinstance(s, dict)]
            for a in mission.get("aircraft", []) if not a.get("playerControlled")}
    out = []
    for u in us:
        roles = loadouts.roles_of_keys(keys.get(u["id"], [])) if u["type"] == "UCAV1" else ()
        if "air" not in roles or "strike" in roles:   # with AGM-48 too it still has its ground task
            continue
        d = radar_near(u, us)
        if d is None or d > DRONE_RADAR_M:
            out.append({"check": "drones", "text": f"{u['id']} ({u['info']['name']}) carries only air-to-air missiles and has " + ("no radar truck of its faction" if d is None else f"its nearest radar truck {d / 1000:.0f} km away")
                                                   + ": it has no radar, and in play such a Q-4D saw an enemy aircraft only when passing it and never fired. Put an HLT-R or Truck2-R of its faction near where it "
                                                   "fights, give the air task to a Fighter1 (it has its own radar), or give the Q-4D its strike loadout"})
    return out


def _is_sam(u):
    """A vehicle or ship with a missile launcher the game scores anti-air (0.3 or more): SAMs, not guns."""
    return u["list"] != "aircraft" and any(w["kind"] == "launcher" and w["anti_air"] >= 0.3 for w in u["info"]["weapons"])


def sam_density(mission, g, us, map_name):
    """Enemy SAMs inside a built-up area, and groups of DENSE_SAM_COUNT or more each within DENSE_SAM_M of another (nomlib/defaults.py). Both shoot down
    more of the player's guided rounds than the armour count alone suggests (facts combat.point-defence, sam.ir-sam-in-town-short); among buildings,
    sixteen of eighteen IRM-S2 fired at the player's aircraft also ended 1-6 km short (sam.ir-sam-in-town-short)."""
    import places
    pl = next((u for u in us if u["player"]), None)
    if not pl:
        return []
    sams = [u for u in us if u["faction"] not in (pl["faction"], "") and _is_sam(u)]
    required = {t["id"]: t for _, tg, _ in _player_targets(mission, g, us, pl["faction"]) for t in tg}
    out = []
    town = {}
    for u in sams:
        if u["list"] == "vehicles":
            t = places.in_town(map_name, u["x"], u["z"])
            if t:
                town.setdefault(t["name"], []).append(u["id"])
    for name, ids in sorted(town.items()):
        out.append({"check": "sam-density", "text": f"{len(ids)} SAM(s) inside the built-up area {name} ({', '.join(ids[:4])}{' ...' if len(ids) > 4 else ''}): among buildings, "
                                                   f"16 of 18 IRM-S2 fired at the player's aircraft ended 1-6 km short, while Linebreaker SAMs still fired at the player's AGM-68s "
                                                   f"(fact sam.ir-sam-in-town-short). Expect more of the player's rounds shot down near them, whatever the targets' armour"})
    groups, left = [], list(sams)
    while left:
        grp, todo = [], [left.pop()]
        while todo:
            a = todo.pop()
            grp.append(a)
            near = [b for b in left if overlaps(a, b) and math.hypot(a["x"] - b["x"], a["z"] - b["z"]) <= DENSE_SAM_M]
            left = [b for b in left if b not in near]
            todo += near
        if len(grp) >= DENSE_SAM_COUNT:
            groups.append(grp)
    for grp in groups:
        cx, cz = sum(u["x"] for u in grp) / len(grp), sum(u["z"] for u in grp) / len(grp)
        covered = sorted(t for t, u in required.items() if any(math.hypot(u["x"] - s["x"], u["z"] - s["z"]) <= DENSE_SAM_M for s in grp))
        ids = sorted(u["id"] for u in grp)
        out.append({"check": "sam-density", "text": f"{len(grp)} SAMs stand within {DENSE_SAM_M / 1000:g} km of one another around grid {grid.encode(cx, cz, map_name)} "
                                                   f"({', '.join(ids[:4])}{' ...' if len(ids) > 4 else ''})"
                                                   + (f", covering {len(covered)} of the player's required target(s) ({', '.join(covered[:4])}{' ...' if len(covered) > 4 else ''})" if covered else "")
                                                   + ": packed SAMs cover each other and shoot down more of the player's guided rounds (fact combat.point-defence). "
                                                     "Plan more munitions than the armour count, whatever the targets' tier, or spread the SAMs"})
    return out


POINT_DEFENCE = 0.4   # antiMissile role at or above which a weapon may shoot down the player's guided rounds (fact combat.point-defence)


_PD_MEMO = {}


def point_defence(t, us, map_name):
    """Memoised for one playability() run (cleared there): feasibility and difficulty ask the same targets."""
    key = (id(us), t["id"], map_name)
    if key not in _PD_MEMO:
        _PD_MEMO[key] = _point_defence(t, us, map_name)
    return _PD_MEMO[key]


def _point_defence(t, us, map_name):
    """Ids of the units of t's faction (t included) that may shoot down guided rounds aimed at t: a weapon with an antiMissile role of 0.4 or more
    that reaches t, with a line of sight. RAM-45 (Boltstrike, Shard corvette) and StratoLance did so against ARAD-116s in play (combat.point-defence).
    Infrared launchers count too: the game rates the IRM-S2 antiMissile 0.45, and in deep_strike belt Linebreaker SAMs fired IRM-S2 that ended
    54-125 m from the player's AGM-68s in flight (sam.ir-sam-in-town-short), though in the island_strike runs they engaged only the aircraft."""
    out = []
    for e in us:
        if e["faction"] != t["faction"] or e["list"] == "aircraft" or not overlaps(e, t):
            continue
        if e["type"] in STRATOLANCE and radar_too_far(e, us):
            continue
        d = math.hypot(e["x"] - t["x"], e["z"] - t["z"])
        for w in e["info"]["weapons"]:
            if w["anti_missile"] >= POINT_DEFENCE and d <= w["range_m"] and (
                    e is t or not w["los"] or w["category"] == "launcher" or line_of_sight(map_name, (e["x"], e["y"] + 4.0, e["z"]), (t["x"], t["y"] + 30.0, t["z"]))):   # a missile launcher shoots a round down in the air, wherever the target stands (deep_strike b3)
                out.append(e["id"])
                break
    return out


def support_points(mission, us, faction, map_name):
    """Where the faction's aircraft can rearm or refuel: [{kind: rearm|refuel, where, x, z, range_m}]. An owned airbase's native Munitions Bunkers
    (registries/airbases.json) rearm; no native building refuels. Placed units with a rearmer or refueler (catalog services) do both jobs they have."""
    out = []
    owned = {a.get("UniqueName") for a in mission.get("airbases", []) if isinstance(a, dict) and a.get("faction") == faction}
    for a in vm.airbase_registry().get(map_name, []):
        if a["key"] in owned:
            out += [{"kind": "rearm", "where": f"a Munitions Bunker of {a.get('display') or a['key']}", "x": p["x"], "z": p["z"], "range_m": 300.0} for p in a.get("rearm_points", [])]
    for u in us:
        if u["faction"] == faction and not u.get("stand_in"):
            for kind in ("rearm", "refuel"):
                if u["info"].get(f"{kind}_m"):
                    out.append({"kind": kind, "where": f"{u['id']} ({u['info']['name']})", "x": u["x"], "z": u["z"], "range_m": u["info"][f"{kind}_m"], "window": u.get("window")})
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


ARMOURED_TIER = 4.0   # the targets of the played armour pairs were tier 4 to 8 (facts combat.armour-pairs-2, combat.armour-pairs-3)
HARD_TIER = 8.0       # a weapon rated below tier 8 never destroyed a tier-8 bunker, in three tries (AGM-48, AGM-68, PAB-250)
NEAR_GAP = 1.0        # a weapon rated up to this far below a lighter target's tier counts as one tier below (played: AGR-18, 5.1, against tier 6)
NEAR_HITS = 4         # one tier below: two to six rounds destroyed a tier-6 target (fact combat.armour-one-tier-below); counted as four
BELOW_HITS = 6        # further below a lighter target's tier: not yet played (unk.weapon-vs-armour); counted as six, the most one tier below took
PAIR_HITS = 2         # a weapon rated at or above an armoured target's tier: one or two hits every time; counted as two


def hits_needed(t, profs):
    """(hits, why) the estimate counts for one surface target with the player's guided air-to-ground weapons `profs`. The catalog holds no hit points,
    so the count comes from what play showed (facts combat.armour-pairs-2, combat.armour-pairs-3, combat.armour-tier-observed):
    - the best weapon rated at or above the target's armour tier: two hits for a target of tier 4 or more (one or two did it every time; two PAB-250
      or two Kingpins released together destroyed an MBT1), one for a lighter target ('pair', 'one');
    - rated below a target of tier 8 or more: None, it cannot be destroyed (AGM-48, AGM-68 and PAB-250 each failed against a tier-8 bunker) ('cannot');
    - rated up to NEAR_GAP (one tier) below a lighter target: four hits (two to six AGR-18 rounds, rated 5.1, destroyed tier-6 targets:
      combat.armour-one-tier-below) ('near');
    - rated further below a lighter target: six hits, not yet played (unk.weapon-vs-armour) ('below').
    No rated weapon counts one hit ('one')."""
    rated = [p["armour"] for p in profs if p["armour"] is not None]
    if not rated:
        return 1, "one"
    best, tier = max(rated), t["info"]["armor"]
    if best >= tier:
        return (PAIR_HITS, "pair") if tier >= ARMOURED_TIER else (1, "one")
    if tier >= HARD_TIER:
        return None, "cannot"
    if tier - best <= NEAR_GAP:
        return NEAR_HITS, "near"
    return BELOW_HITS, "below"


def relies_of(findings):
    """The unknowns the findings rest on, in the build report's relies_on shape: [{id, what, where}]."""
    from nomlib import library
    out = {}
    for f in findings:
        for u in f.get("relies", []):
            out.setdefault(u, {"id": u, "what": library.unknowns().get(u, {}).get("text", u), "where": []})["where"].append(f"playability {f['check']}")
    return list(out.values())


def strikers(mission, us, faction, targets):
    """Ids of the faction's AI aircraft that carry an anti-surface weapon rated for the armour of every target and exist at the same time as one."""
    if not targets:
        return []
    need = max(t["info"]["armor"] for t in targets)
    by_id = {u["id"]: u for u in us}
    out = []
    for a in mission.get("aircraft", []):
        u = by_id.get(a.get("UniqueName")) if isinstance(a, dict) else None
        if not u or u["player"] or u["faction"] != faction or not any(overlaps(u, t) for t in targets):
            continue
        keys = [s.get("Key", "") for s in (a.get("savedLoadout") or {}).get("Selected", []) if isinstance(s, dict)]
        if any(p["anti_surface"] >= 0.3 and (p["armour"] or 0.0) >= need for p in loadout_profiles(u["type"], keys)):
            out.append(u["id"])
    return sorted(out)


def feasibility(mission, g, us, map_name=None):
    """Count check: the player's guided rounds against the targets the player's DestroyUnits objectives need. A target that point defence covers
    is counted as needing up to two more rounds (one per defending unit)."""
    out = []
    players = [u for u in us if u["player"] and u["list"] == "aircraft" and not u.get("stand_in")]
    if not players:
        return out
    pl = players[0]
    pf = pl["faction"]
    raw = next(a for a in mission["aircraft"] if a.get("UniqueName") == pl["id"])
    profs = loadout_profiles(pl["type"], [s.get("Key", "") for s in (raw.get("savedLoadout") or {}).get("Selected", []) if isinstance(s, dict)])
    surf = sum(p["rounds"] for p in profs if p["guided"] and p["anti_surface"] >= 0.3)
    arm = sum(p["rounds"] for p in profs if p["guided"] and p["anti_surface"] < 0.3 and p["anti_radar"] >= 0.3)   # anti-radiation: radars only
    gun = any(p["category"] == "Gun" for p in profs)
    air = sum(p["rounds"] for p in profs if p["guided"] and p["anti_air"] >= 0.3)
    by_id = {u["id"]: u for u in us}
    need_s, need_a, names, radars, extra, targets_s, cannot, unplayed = 0, 0, [], 0, 0, 0, [], False
    ag = [p for p in profs if p["guided"] and (p["anti_surface"] >= 0.3 or p["anti_radar"] >= 0.3)]
    for name, tg, o in _player_targets(mission, g, us, pf, surface_only=False):   # the player's own units (a "carrier lost" Defeat) are not targets
        n_air = sum(1 for t in tg if t["list"] == "aircraft")
        n_surf = len(tg) - n_air
        k = _need(o, len(tg))
        need_a += min(n_air, k)
        k_s = min(n_surf, max(0, k - min(n_air, k)))
        targets_s += k_s
        hits = sorted(((*hits_needed(t, ag), t["id"]) for t in tg if t["list"] != "aircraft"), key=lambda h: (h[0] is None, h[0] or 0))[:k_s]   # the k_s targets that need the fewest hits
        need_s += sum(h for h, _, _ in hits if h is not None)
        cannot += [tid for h, _, tid in hits if h is None]   # required even at the cheapest: a tier-8 target the loadout cannot destroy
        unplayed = unplayed or any(why == "below" for _, why, _ in hits)
        if map_name and k_s:   # the cheapest k_s surface targets, each with up to two extra rounds for point defence
            extra += sum(sorted(min(len(point_defence(t, us, map_name)), 2) for t in tg if t["list"] != "aircraft")[:k_s])
        names.append(name)
        radars += min(sum(1 for t in tg if t["type"] in SAM_RADARS or t["info"]["air_defence"]), k)
        if n_air and not air:
            out.append({"check": "feasibility", "text": f"{name!r} needs {n_air} aircraft destroyed, but the player's {pl['type']} carries no air-to-air missiles (guns only at best)"})
    best = max((p["armour"] for p in profs if p["anti_surface"] >= 0.3 and p["armour"] is not None), default=None)
    targets = {t for o in mission.get("objectives", []) if o.get("UniqueName") in names for t in o.get("targetUnits", []) if t in by_id and by_id[t]["list"] != "aircraft"}
    helpers = strikers(mission, us, pf, [by_id[t] for t in cannot])
    if cannot and helpers:   # the story's bombers carry what the player does not: AI aircraft choose their own targets
        out.append({"check": "allies", "text": f"{len(cannot)} required target(s) ({', '.join(sorted(cannot)[:4])}{' ...' if len(cannot) > 4 else ''}) have armour tier {HARD_TIER:g} or more, beyond the player's weapons, and are left to "
                                               f"friendly {', '.join(helpers[:4])}{' ...' if len(helpers) > 4 else ''}, which carry a weapon rated for them. AI aircraft choose their own targets and cannot be ordered to these: "
                                               f"do not end the mission only on their hits (give another way to win, or the player a weapon rated {HARD_TIER:g} or more)"})
    elif cannot:
        out.append({"check": "feasibility", "text": f"{len(cannot)} required target(s) ({', '.join(sorted(cannot)[:4])}{' ...' if len(cannot) > 4 else ''}) have armour tier {HARD_TIER:g} or more and the player's best "
                                                    f"air-to-ground weapon is rated {max(p['armour'] for p in ag if p['armour'] is not None):g}: a weapon rated below tier {HARD_TIER:g} never destroyed a tier-8 bunker in three tries (AGM-48, AGM-68, PAB-250; "
                                                    f"facts combat.armour-pairs-2, combat.armour-pairs-3), so the objective likely cannot be completed. Give the player a weapon rated {HARD_TIER:g} or more "
                                                    f"(GPO-500, GPO-2P Auger) or other targets"})
    below = sorted(t for t in targets if best is not None and best + NEAR_GAP < by_id[t]["info"]["armor"] < HARD_TIER)
    if below:
        out.append({"check": "feasibility", "text": f"{len(below)} required target(s) ({', '.join(below[:4])}{' ...' if len(below) > 4 else ''}) have an armour tier more than {NEAR_GAP:g} above the best armour-tier effectiveness "
                                                    f"of the player's air-to-ground weapons ({best:g}); counted as {BELOW_HITS} hits each, but a weapon two or more tiers below its target has not been played "
                                                    f"(one tier below took two to six rounds: combat.armour-one-tier-below; unk.weapon-vs-armour)", "relies": ["unk.weapon-vs-armour"]})
    surf += min(arm, radars)
    rearm = any(p["kind"] == "rearm" for p in support_points(mission, us, pf, map_name)) if map_name else (
        any(a.get("faction") == pf for a in mission.get("airbases", []) if isinstance(a, dict)) or any(u["faction"] == pf and u["type"] in REARM_SHIPS for u in us))
    rounds = need_s + extra
    multi = need_s > targets_s - len(cannot)
    relies = {"relies": ["unk.weapon-vs-armour"]} if unplayed else {}
    armour = (f"{need_s} hits for {targets_s - len(cannot)} targets: a target of armour tier {ARMOURED_TIER:g} or more counts {PAIR_HITS} hits when the best weapon is rated at or above its tier "
              f"(one or two did it every time: facts combat.armour-pairs-2, combat.armour-pairs-3), {NEAR_HITS} when it is rated up to one tier below (two to six rounds: "
              f"combat.armour-one-tier-below) and {BELOW_HITS} when it is rated further below (not yet played; unk.weapon-vs-armour)") if multi else "one hit per target"
    if need_s and surf < rounds:
        sorties = math.ceil(rounds / surf) if surf else None
        pd = f" plus about {extra} for point defence, which shoots down guided rounds" if extra else ""
        if rearm and sorties:
            out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {targets_s} surface targets{' (' + str(need_s) + ' hits)' if multi else ''}{pd}, and the loadout carries {surf:g} guided air-to-ground rounds: "
                                                        f"at least {sorties} sorties with rearming ({armour})", **relies})
        else:
            hardened = [t for o in mission.get("objectives", []) if o.get("UniqueName") in names for t in o.get("targetUnits", []) if t in by_id and by_id[t]["info"]["armor"] >= 4]
            if gun and not hardened:
                out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {targets_s} surface targets{' (' + str(need_s) + ' hits)' if multi else ''}{pd}; the loadout carries {surf:g} guided air-to-ground rounds, "
                                                            f"so the rest must fall to the gun (the targets are lightly armoured; check the loadout is what was intended)"})
                return out
            out.append({"check": "feasibility", "text": f"the player's DestroyUnits objectives ({', '.join(names)}) need {targets_s} surface targets{' (' + str(need_s) + ' hits)' if multi else ''}{pd} but the loadout carries only {surf:g} guided air-to-ground rounds "
                                                        f"{'and a gun ' if gun else ''}and the player has nowhere to rearm"
                                                        f"{f' ({len(hardened)} of the targets have armour tier 4 or more)' if hardened else ''}: likely unwinnable. Use order 'some', fewer targets, a heavier loadout or an airbase of {pf} "
                                                        f"({armour})", **relies})
    return out


def allies(mission, g, us, map_name):
    """Friendly armed units that can destroy the player's required targets on their own (a DestroyUnits objective completes whoever destroys the target).
    A weapon with a sight requirement needs a line of sight from the unit's ALLY_EYE_M or half its height (catalog size), whichever is higher: from 8 m a
    Hyperion carrier (48 m tall) 3.3 km off a 20 m shore was hidden by the shore, yet its 30 mm guns shot the player's targets there (playtest_s2)."""
    pl = next((u for u in us if u["player"]), None)
    if not pl:
        return []
    pf = pl["faction"]
    by_id = {u["id"]: u for u in us}
    reach = {}   # friendly id -> {target id: (weapon, km)}
    for _, tg, _o in _player_targets(mission, g, us, pf, surface_only=False):
        for t in tg:
            for a in us:
                if a["faction"] != pf or a["player"] or a["list"] == "aircraft":
                    continue
                d = math.hypot(a["x"] - t["x"], a["z"] - t["z"])
                for w in a["info"]["weapons"]:
                    if w["anti_surface"] >= 0.3 and w["min_range_m"] <= d <= w["range_m"] and (
                            not w["los"] or line_of_sight(map_name, (a["x"], a["y"] + max(ALLY_EYE_M, a["info"]["height_m"] / 2), a["z"]), (t["x"], t["y"] + 3.0, t["z"]))):
                        reach.setdefault(a["id"], {})[t["id"]] = (w["name"], d / 1000)
                        break
    out = []
    for aid, hits in reach.items():
        a = by_id[aid]
        listed = ", ".join(f"{tid} ({w}, {km:.0f} km)" for tid, (w, km) in list(hits.items())[:5]) + (f" and {len(hits) - 5} more" if len(hits) > 5 else "")
        out.append({"check": "allies", "text": f"friendly {aid} ({a['info']['name']}) can reach {len(hits)} of the player's required target(s): {listed}. A destroy objective completes whoever "
                                               f"destroys the target (fact obj.destroy-kinds), so it may finish the player's job; move it out of range if the player must do it"})
    return out


ROLE_NEEDS = {"strike": "an anti-surface weapon", "sead": "an anti-radar weapon", "antiship": "an anti-ship weapon"}


def strike_without_surface(aircraft, declared, unit_for=None, plan=None, faction="Boscali"):
    """Friendly AI aircraft declared a strike, SEAD or anti-ship role (by their loadout preset or their plan entry's loadout or role) whose loadout keys carry
    no weapon of that role: a strike group that cannot hit the ground. One line per role and plan entry (or unit). `aircraft` is the mission's aircraft list."""
    from nomlib import loadouts
    groups = {}
    for a in aircraft:
        if not isinstance(a, dict) or a.get("playerControlled") or a.get("faction") != faction:
            continue
        uid = a.get("UniqueName")
        pe = (plan or {}).get((unit_for or {}).get(uid)) or {}
        lo = pe.get("loadout")
        role = declared.get(uid) or pe.get("role") or (lo.replace("_hook", "") if isinstance(lo, str) and lo.replace("_hook", "") in loadouts.ROLES else None)
        if role not in ROLE_NEEDS:
            continue
        keys = [k.get("Key", "") for k in (a.get("savedLoadout") or {}).get("Selected", []) if isinstance(k, dict)]
        if role in loadouts.roles_of_keys(keys) or (role == "strike" and "antiship" in loadouts.roles_of_keys(keys)):
            continue
        groups.setdefault((role, (unit_for or {}).get(uid) or uid), []).append(f"{uid} ({a.get('type')})")
    return [f"friendly {role} {'group' if len(ids) > 1 else 'aircraft'} {key} carries no {ROLE_NEEDS[role].split(' ', 1)[1]}: "
            f"{', '.join(ids[:4])}" + (f" and {len(ids) - 4} more" if len(ids) > 4 else "") + f". Give it the {role} preset or keys that include {ROLE_NEEDS[role]} (catalogUse.py use TYPE)"
            for (role, key), ids in groups.items()]


def start_exposure(mission, g, us, map_name):
    """Enemy air defence covering the player's start, or the straight line from it to each group of required targets."""
    out = []
    pl = next((u for u in us if u["player"] and u["list"] == "aircraft"), None)
    if not pl:
        return out
    pf = pl["faction"]
    ad = [(e, w) for e in us if e["faction"] not in ("", pf) and e["list"] != "aircraft"
          and not (e["type"] in STRATOLANCE and radar_too_far(e, us)) for w in air_threats(e)]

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
          and not (e["type"] in STRATOLANCE and radar_too_far(e, us)) for w in air_threats(e)]   # a launcher without a near radar did not fire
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
    # an objective a vehicle's waypoint names matters when it starts, not when it fires (fact ai.route-labelled-waypoint; the compiler's route waits)
    labels = {w.get("objective") for ln in ("vehicles", "ships") for u in mission.get(ln, []) or [] if isinstance(u, dict)
              for w in u.get("waypoints", []) or [] if isinstance(w, dict)}
    if certain_end:
        t_end = min(certain_end)
        for name, r in tl.items():
            lo = (r.get("fires_between") or [None])[0]
            if lo is not None and lo > t_end and r.get("type") not in ("None",) and name not in labels:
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


DIFFICULTY = ((2.0, "easy"), (4.0, "normal"), (7.0, "hard"), (float("inf"), "very hard"))


def _player_targets(mission, g, us, pf, surface_only=True):
    """[(objective name, [target units], objective)] for the player's active DestroyUnits objectives: surface targets only unless surface_only is False."""
    by_id = {u["id"]: u for u in us}
    active = {o["name"] for o in g.get("objectives", []) if o["activated"]}
    out = []
    for o in mission.get("objectives", []):
        if o.get("Type") == "DestroyUnits" and o.get("Faction") == pf and o.get("UniqueName") in active:
            tg = [by_id[t] for t in o.get("targetUnits", []) if t in by_id and by_id[t]["faction"] not in (pf, "") and (by_id[t]["list"] != "aircraft" or not surface_only)]
            if tg:
                out.append((o["UniqueName"], tg, o))
    return out


def raids(us, faction):
    """The difficulty of a mission in which the player has nothing to destroy (an escort, a defence): one point per enemy aircraft of the largest raid,
    the aircraft that appear at the same time (earlier raids are taken as dealt with). Nothing without enemy aircraft."""
    waves = {}
    for u in us:
        if u["list"] == "aircraft" and u["faction"] not in ("", faction) and (u.get("earliest") or 0.0) < math.inf:
            waves.setdefault(u.get("earliest") or 0.0, []).append(u["id"])
    if not waves:
        return []
    ids = max(waves.values(), key=len)
    rating = next(r for lim, r in DIFFICULTY if len(ids) < lim)
    return [{"check": "difficulty", "rating": rating, "score": len(ids),
             "text": f"about {rating.upper()} (score {len(ids)}; below 2 easy, 4 normal, 7 hard): the player has nothing to destroy, so the rating counts the enemy aircraft of the largest of {len(waves)} raid(s) "
                     f"({', '.join(sorted(ids)[:5])}{' ...' if len(ids) > 5 else ''}). It does not count how hard the protected units are to keep alive"}]


def difficulty(mission, g, us, map_name):
    """A rough rating of the hardest player DestroyUnits objective: one point per enemy air-defence unit that can engage an aircraft at the approach
    height above a target (approach_agl: the player's declared start height, else ATTACK_AGL_M; the weapon's target altitude band from the catalog, so a
    StratoLance does not count below its floor; a sight line on the game terrain from SAM_MAST_M; half for guns), one per enemy aircraft that exists at the same time, half a point per unit of point defence covering
    the targets. Waves: targets of an objective whose targets all spawn earlier are taken as gone, and units that spawn with a later wave as not yet there.
    Below 2 easy, below 4 normal, below 7 hard."""
    pl = next((u for u in us if u["player"]), None)
    if not pl:
        return []
    pf = pl["faction"]
    ad = [(e, w) for e in us if e["faction"] not in ("", pf) and e["list"] != "aircraft"
          and not (e["type"] in STRATOLANCE and radar_too_far(e, us)) for w in air_threats(e)]
    groups = _player_targets(mission, g, us, pf)
    h, h_src = approach_agl(mission, us, map_name)

    def t_spawn(u):
        return u.get("earliest") or 0.0
    worst = None
    for name, tg, _ in groups:
        t0 = min(t_spawn(t) for t in tg)
        if t0 == math.inf:   # every target is held back forever (the graph check reports it): nothing to fight
            continue
        gone = {t["id"] for n2, tg2, _ in groups if n2 != name and max(t_spawn(t) for t in tg2) < t0 for t in tg2}   # earlier waves
        later = min((t_spawn(t) for n2, tg2, _ in groups for t in tg2 if t0 < t_spawn(t) < math.inf), default=None)   # the next wave and what comes with it
        gone |= {u["id"] for u in us if later is not None and t_spawn(u) >= later}
        gone |= {u["id"] for u in us if t_spawn(u) == math.inf}   # units that never appear
        sams, pds = {}, set()
        for t in tg:
            ground = terrain.height_at(map_name, t["x"], t["z"])
            pt = (t["x"], (ground if ground is not None else t["y"]) + h, t["z"])
            for e, (wname, rng, alt) in ad:
                if e["id"] not in gone and e["id"] not in sams and overlaps(e, t) and math.dist((e["x"], e["y"], e["z"]), pt) <= rng and alt[0] <= h <= alt[1] \
                        and sight_line(map_name, e, pt):
                    ws = [w for w in e["info"]["weapons"] if w["name"] == wname]
                    sams[e["id"]] = 0.5 if ws and all(w["category"] in ("Gun", "gun") for w in ws) else 1.0   # guns count half; an unknown range counts whole
            pds.update(x for x in point_defence(t, us, map_name) if x not in gone)
        air = {e["id"] for e in us if e["list"] == "aircraft" and e["faction"] not in ("", pf) and e["id"] not in gone and overlaps(e, tg[0])
               and (t_spawn(e) == 0.0 or t_spawn(e) >= t0)}   # from the start or with this wave (an earlier wave's are taken as dealt with)
        score = sum(sams.values()) + len(air) + 0.5 * len(pds)
        if worst is None or score > worst[0]:
            worst = (score, name, sams, air, pds)
    if worst is None:
        return [] if groups else raids(us, pf)
    score, name, sams, air, pds = worst
    rating = next(r for lim, r in DIFFICULTY if score < lim)

    def ids(s):
        return ", ".join(sorted(s)[:5]) + (f" and {len(s) - 5} more" if len(s) > 5 else "") if s else "none"
    return [{"check": "difficulty", "rating": rating, "score": score, "approach_agl": h,
             "text": f"about {rating.upper()} (score {score:g}; below 2 easy, 4 normal, 7 hard) at {name!r}, the hardest objective, attacked {h:.0f} m above "
                     f"the targets ({h_src}): air defence over the targets {ids(sams)}; "
                     f"enemy aircraft {ids(air)}; point defence that may shoot down guided rounds {ids(pds)} (half a point each). One player, one aircraft at a time: "
                     f"'hard' took several attempts in play and 'very hard' was called nearly impossible"}]


def support(mission, g, us, map_name):
    """Where the player can rearm and refuel, for the handover; and the gaps (nowhere to refuel)."""
    pl = next((u for u in us if u["player"]), None)
    if not pl or not _player_targets(mission, g, us, pl["faction"]):
        return []
    pts = support_points(mission, us, pl["faction"], map_name)

    def at(p):
        return f"{p['where']} at ({p['x']:.0f}, {p['z']:.0f}; grid {grid.encode(p['x'], p['z'], map_name)})"
    rearm = sorted((p for p in pts if p["kind"] == "rearm"), key=lambda p: ("window" not in p, math.hypot(p["x"] - pl["x"], p["z"] - pl["z"])))   # placed units first
    refuel = [p for p in pts if p["kind"] == "refuel"]
    allowance = next((f.get("playerJoinAllowance") for f in mission.get("factions", []) if isinstance(f, dict) and f.get("factionName") == pl["faction"]), None)
    if not rearm:
        return [{"check": "support", "text": f"the player ({pl['faction']}) has nowhere to rearm: no owned airbase, carrier or munitions truck; one sortie is all they get"}]
    text = (f"to rearm, the player lands and stops (under 1 m/s) within {rearm[0]['range_m']:.0f} m of {at(rearm[0])}"
            + (f" (or {len(rearm) - 1} other point(s))" if len(rearm) > 1 else "")
            + ": every 5 s the game rearms a stopped aircraft whose weapon station is below half its rounds, paid from the player's funds (fact rearm.player-stop-near; "
            + (f"{pl['faction']} gives a joining player {allowance:g}" if allowance is not None else "the join allowance is the game's default") + "). Say so in the handover; ")
    if refuel:
        text += f"to refuel, within {refuel[0]['range_m']:.0f} m of {at(refuel[0])}"
    else:
        text += ("nothing refuels the player (no native airbase building does): if sorties are long, place an MSV Fuel Tanker (Truck2-FT, 300 m) beside the rearm point, "
                 "for example at {unit: '<a munitions truck>', range: 30, bearing: 90}, or a Truck2-M with it where the player parks")
    return [{"check": "support", "text": text}]


def turnaround(mission, g, us, map_name):
    """Lulls between waves: a WaitSeconds that a player DestroyUnits objective starts and that spawns enemies. If the player must rearm in it, the lull
    must cover the flight back to the nearest rearm point, the turnaround and the flight out again. Enemy aircraft of the next wave that reach the rearm point
    while the player is on the ground are named."""
    pl = next((u for u in us if u["player"]), None)
    if not pl:
        return []
    pf = pl["faction"]
    pts = [p for p in support_points(mission, us, pf, map_name) if p["kind"] == "rearm"]
    if not pts:
        return []
    objs = {o["UniqueName"]: o for o in mission.get("objectives", []) if isinstance(o, dict)}
    outs = {o["UniqueName"]: o for o in mission.get("outcomes", []) if isinstance(o, dict)}
    by_id = {u["id"]: u for u in us}
    out, seen = [], set()   # several objectives that start the same wait report it once
    for name, tg, _ in _player_targets(mission, g, us, pf):
        for on in objs[name].get("Outcomes", []):
            x = outs.get(on) or {}
            for wn in (x.get("objectivesToStart", []) if x.get("Type") == "StartObjective" else []):
                w = objs.get(wn) or {}
                if w.get("Type") != "WaitSeconds":
                    continue
                spawned = [by_id[s] for sn in w.get("Outcomes", []) if (outs.get(sn) or {}).get("Type") == "SpawnUnit" for s in outs[sn].get("UnitsToSpawn", []) if s in by_id]
                hostile = [s for s in spawned if s["faction"] not in ("", pf)]
                if not hostile:
                    continue
                cx, cz = sum(t["x"] for t in tg) / len(tg), sum(t["z"] for t in tg) / len(tg)
                p = min(pts, key=lambda q: math.hypot(q["x"] - cx, q["z"] - cz))
                leg = math.hypot(p["x"] - cx, p["z"] - cz) / CRUISE_MS
                lull, need = _num(w.get("seconds")), TURN_GROUND_S + 2 * leg
                if lull < need and (wn, "lull") not in seen:
                    seen.add((wn, "lull"))
                    out.append({"check": "turnaround", "text": f"after {name!r} the next enemies come in {lull:g} s ({wn!r}), but flying back to {p['where']} ({leg * CRUISE_MS / 1000:.1f} km), "
                                                               f"rearming and returning takes about {need:.0f} s: make the lull at least {math.ceil(need / 30) * 30} s if the player is meant to rearm in it"})
                for a in (s for s in hostile if s["list"] == "aircraft"):
                    eta = lull + math.hypot(a["x"] - p["x"], a["z"] - p["z"]) / min(a["info"]["speed_ms"] or 200.0, 250.0)
                    if eta < leg + TURN_GROUND_S and (wn, a["id"]) not in seen:
                        seen.add((wn, a["id"]))
                        out.append({"check": "turnaround", "text": f"{a['id']} ({a['info']['name']}), spawned by {wn!r}, can reach {p['where']} about {eta:.0f} s after {name!r} completes, "
                                                                   f"while a player who went to rearm is still on the ground (until about {leg + TURN_GROUND_S:.0f} s): spawn it later or farther out"})
    return out


OTHER_SHOOTER = re.compile(r"\b(missiles?|tomahawks?|submarine|ships?|destroyer|frigate|corvette|carrier|artillery|howitzers?|rockets?)\b", re.I)   # a report that credits these is not about an aircraft


def _start_speed(aircraft, info):
    """The speed an aircraft is assumed to fly at: the one it starts with, else its top speed up to 250 m/s."""
    return _num(aircraft.get("startingSpeed")) or min(info["speed_ms"] or 200.0, 250.0)


def _expected(mission, us):
    """fires(objective name) -> (seconds from mission start, player x, player z) when a player who flies straight from task to task completes it, or None when
    that cannot be estimated. Timers add their seconds; DestroyUnits and ReachWaypoints of the player's faction add the flight there at the start speed."""
    pl = next(u for u in us if u["player"])
    speed = _start_speed(next(a for a in mission["aircraft"] if a.get("playerControlled")), pl["info"])
    objs = {o["UniqueName"]: o for o in mission.get("objectives", []) if isinstance(o, dict)}
    by_id = {u["id"]: u for u in us}
    starts = {x["UniqueName"]: x.get("objectivesToStart", []) for x in mission.get("outcomes", []) if isinstance(x, dict) and x.get("Type") == "StartObjective"}
    starters = {}
    for name, o in objs.items():
        for on in o.get("Outcomes", []):
            for t in starts.get(on, []):
                starters.setdefault(t, []).append(name)

    def fires(name, path=()):
        o = objs.get(name)
        if o is None or name in path:
            return None
        if o.get("Type") == "None":
            return (0.0, pl["x"], pl["z"]) if not starters.get(name) else None
        before = [r for r in (fires(s, path + (name,)) for s in starters.get(name, [])) if r]
        if not before:
            return None
        t, x, z = min(before)
        if o.get("Type") == "WaitSeconds":
            return t + _num(o.get("seconds")), x, z
        if o.get("Faction") != pl["faction"]:
            return None
        if o.get("Type") == "DestroyUnits":
            stops = [(by_id[i]["x"], by_id[i]["z"]) for i in o.get("targetUnits", []) if i in by_id]
        elif o.get("Type") == "ReachWaypoints":
            stops = [(_num(p.get("x")), _num(p.get("z"))) for p in ((w.get("position") or w.get("globalPosition") or {}) for w in o.get("waypoints", []))]
        else:
            return None
        while stops:   # the nearest next, each time
            n = min(stops, key=lambda q: math.hypot(q[0] - x, q[1] - z))
            stops.remove(n)
            t, x, z = t + math.hypot(n[0] - x, n[1] - z) / speed, n[0], n[1]
        return t, x, z
    return fires


def strike_reports(mission, us):
    """Scripted strikes reported before the aircraft they credit can be in range: a timer that removes enemy ground units and whose message names a group of
    friendly AI aircraft (a word of its id) that carries a weapon for them. Everyone is assumed to fly straight at the start speed."""
    pl = next((u for u in us if u["player"] and not u.get("stand_in")), None)
    if not pl:
        return []
    outs = {o["UniqueName"]: o for o in mission.get("outcomes", []) if isinstance(o, dict)}
    placed = {a.get("UniqueName"): a for a in mission.get("aircraft", []) if isinstance(a, dict)}
    by_id = {u["id"]: u for u in us}
    fires = _expected(mission, us)
    out = []
    for o in mission.get("objectives", []):
        if o.get("Type") != "WaitSeconds":
            continue
        did = [outs[n] for n in o.get("Outcomes", []) if n in outs]
        text = " ".join(str(x.get("Message", "")) for x in did if x.get("Type") == "ShowMessage")
        gone = [by_id[i] for x in did if x.get("Type") == "RemoveUnit" for i in x.get("UnitsToRemove", []) if i in by_id]
        gone = [u for u in gone if u["faction"] not in ("", pl["faction"]) and u["list"] in SURFACE_LISTS]
        if not gone or not text or OTHER_SHOOTER.search(text):
            continue
        said = {w.lower() for w in re.findall(r"[^\W\d_]{4,}", text)}
        when = fires(o["UniqueName"])
        if when is None:
            continue
        best = None
        for t in gone:
            for sid in strikers(mission, us, pl["faction"], [t]):
                u = by_id[sid]
                if u["window"][0] is None or not said & {w.lower() for w in re.findall(r"[^\W\d_]{4,}", sid)}:
                    continue
                keys = [s.get("Key", "") for s in placed[sid]["savedLoadout"]["Selected"] if isinstance(s, dict)]
                reach = max(p["range_m"] for p in loadout_profiles(u["type"], keys) if p["anti_surface"] >= 0.3 and (p["armour"] or 0.0) >= t["info"]["armor"])
                speed = _start_speed(placed[sid], u["info"])
                left = math.hypot(u["x"] - t["x"], u["z"] - t["z"]) - speed * max(0.0, when[0] - u["window"][0])
                late = max(0.0, u["window"][0] - when[0]) + max(0.0, left - reach) / speed
                if best is None or late < best[0]:
                    best = (late, sid, t["id"], left, reach)
        if best and best[0] > STRIKE_SLACK_S:
            late, sid, tid, left, reach = best
            need = math.ceil((_num(o.get("seconds")) + late) / 5) * 5
            out.append({"check": "strike-report", "text": f"{o['UniqueName']!r} removes {tid} and reports the strike about {when[0]:.0f} s into the mission, but the nearest aircraft it names, {sid}, "
                                                          f"is then still about {left / 1000:.0f} km away with a reach of {reach / 1000:g} km (everyone flying straight at the start speed). Word the report so that it "
                                                          f"credits something off the map (missiles, another package). `seconds` of at least {need} only makes it possible, not true: in play six AI bombers sent at such "
                                                          f"targets turned for home without a drop (fact ai.bombers-turned-home)"})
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
    _PD_MEMO.clear()
    us = units(mission)
    if not any(u["player"] for u in us):
        stand_in = spawn_stand_in(mission, us)
        if stand_in:
            us.append(stand_in)
    rows = {r["unit"]: r for r in g.get("units", [])}
    for u in us:   # when each unit exists: from its spawn time (None: unknown) to its removal (None: never or unknown)
        r = rows.get(u["id"], {})
        u["window"] = (r.get("at", 0.0), r.get("removed_at"))
        if r.get("present") == "never":
            u["earliest"] = math.inf
        else:
            u["earliest"] = r.get("at") if r.get("at") is not None else r.get("earliest", 0.0)
    return (feasibility(mission, g, us, mp) + threats(mission, g, us, list(ends), mp) + start_exposure(mission, g, us, mp) + allies(mission, g, us, mp)
            + events(mission, g, list(ends)) + sam_sites(us) + drone_radar(mission, us) + turnaround(mission, g, us, mp) + strike_reports(mission, us) + support(mission, g, us, mp) + difficulty(mission, g, us, mp)
            + sam_density(mission, g, us, mp) + _depth(mission, g, us, mp))


def _depth(mission, g, us, mp):
    from nomlib.depth import depth   # depth.py imports this module
    return depth(mission, g, us, mp)
