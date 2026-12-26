"""Build the parts of a spec that are tedious to place by hand: python tools/compose.py {site,sites,column,patrol,front} ...  (or import it from a spec generator)

  site    --id ID --faction F (--at X Z [--at X Z ...] | --targets ID ... --spec FILE) --from BEARING [--open-flank B] [--pairs N] [--avoid ID ...]
              Air defence in depth around a point, as spec units: an outer radar picket 10 km out on the approach, a StratoLance belt 5.5 km out, point defence at the
              centre. Several objectives (repeated --at, or --targets: units, groups or events of the spec) are defended as one site: picket and belt that
              far beyond the outermost objective, a gun outward of each objective. Bearings are compass degrees (0 north, 90 east); --from is where the attacker comes from. --open-flank leaves that side without a belt.
              The unit types are the faction's own: roles() takes them from the game's platoons (registries/faction-use.json). --avoid puts `avoid: [IDS]` in every
              auto site, so the compiler keeps each one clear (avoid_m, default nomlib/defaults.py AVOID_M) of those units, groups or events' points.
  sites   --id ID --faction F --type T --count N --at X Z --radius R --spacing D [--map M] [--relief R] [--min-height M] [--spec FILE --avoid ID ...] [--avoid-m M]
              A budget: N sites of one type inside the circle, each at least D m from the others, on flat land (open water for a ship). It places what fits
              and reports placed against asked (exit 1 when fewer fit); it never widens the area or the spacing by itself. A StratoLance launcher (SAMTrailer1,
              Truck2-RSAM) gets the faction's radar truck 40 m away. --avoid keeps every site avoid-m from those units, groups or events of the spec FILE.
  column  --id ID --faction F --type T --count N X0 Z0 X1 Z1 [--map M]
              A convoy whose route is planned by tools/route.py: by road (bridges included) when one joins the ends, else over drivable ground.
  patrol  --id ID --faction F --type T --leg X Z HEADING [--leg ...] [--agl M] [--speed MS] [--every S] [--loadout L]
              A "patrol" of AI aircraft is only a set of spawns: the game gives an AI aircraft no waypoints, only a spawn position and a heading, so
              each --leg is one aircraft spawned at X Z flying HEADING (compass degrees); where it flies after that is the game's AI. --every S holds
              every leg after the first and spawns leg k at k*S seconds (timed spawn events), so the legs appear one after another.
  front   --faction F [--aircraft N] [--warheads N]
              The faction settings that make the game's own AI keep a war going: supplies, an aircraft limit, a warhead count. The ground supplies are the
              faction's own platoons from the game's files; the aircraft are nomlib/defaults.py FRONT_AIR, less any type the game's missions never give the faction.

What the layers rest on: tests/test_compose.py checks that each layer's weapons have the range the layer name promises. The faction-AI facts behind `front` come from
five hands-off recordings of Area 88 (up to 101 minutes, kept outside this repository) and are candidates, not verified facts (library/unknowns.json
`unk.economy`): `build` does not list them under RELIES ON, so say so in the handover.
"""
import argparse
import json
import math
import sys

import route as _route
import terrain
import validate_mission as vm
from nomlib import analysis, factions
from nomlib.defaults import AVOID_M, FRONT_AIR

# The belt launcher is not in any platoon. SAMTrailer1 is the StratoLance launcher seen firing (with an HLT-R or a Truck2-R 40-275 m away, facts
# sam.stratolance-radar-near and sam.stratolance-radar-distance; a Truck2-RSAM never fired in play), and the game's own missions give it to both sides.
LONG = "SAMTrailer1"
PLATOON_ROLES = {"SHORT": "IR_SAM", "MEDIUM": "R_SAM", "GUN": "AAA"}   # role -> the game's VehicleType of the platoon unit that fills it


def _anti_surface_range(key):
    return max((w["range_m"] for w in analysis.unit_info("vehicles", key)["weapons"] if w["category"] not in ("Gun", "gun") and w["anti_surface"] >= 0.5), default=0.0)


def roles(faction):
    """{role: vehicle key} for a faction. SHORT (infrared SAM), MEDIUM (radar SAM) and GUN (anti-air gun) are the units of those classes in the faction's own
    platoons, AT the platoon's armoured vehicle with the longest anti-surface launcher (the IFV), all from the game's FactionDefinition (registries/faction-use.json).
    EARLY, the radar truck beside each belt launcher, is the radar truck the game's own missions give the faction most often; LONG is SAMTrailer1 for both sides."""
    units = [k for p in factions.platoons(faction) for k in p["units"]]
    if not units:
        raise ValueError(f"no platoons for faction {faction!r} in registries/faction-use.json (Boscali, Primeva)")
    cat = analysis.catalog()["groundVehicles"]
    out = {}
    for role, cls in PLATOON_ROLES.items():
        out[role] = next(k for k in units if cat.get(k, {}).get("game_type") == cls)
    afv = [k for k in units if cat.get(k, {}).get("game_type") == "AFV" and _anti_surface_range(k) > 0]
    out["AT"] = max(afv, key=_anti_surface_range)
    radars = [(n, k) for k, o in cat.items() if o.get("game_type") == "RDR" for n in [(factions.sides("vehicles", k) or {}).get(faction, 0)] if n > 0]
    out["EARLY"] = max(radars)[1]
    out["LONG"] = LONG
    return out


def polar(centre, bearing, metres):
    """The point `metres` from `centre` on a compass bearing (0 north = +z, 90 east = +x)."""
    b = math.radians(bearing)
    return {"x": int(round(centre["x"] + math.sin(b) * metres)), "z": int(round(centre["z"] + math.cos(b) * metres))}


def _near(pt, radius=4000, relief=12, avoid=None):
    return dict({"auto": "land", "near": pt, "radius": radius, "relief": relief}, **({"avoid": list(avoid)} if avoid else {}))


def _angle(a, b):
    return abs((a - b + 180) % 360 - 180)


def _objective_points(centre, objectives):
    """(centre dict, [objective (x, z)], extent m): the objectives' centroid and how far the outermost lies from it; one objective (or none) is the centre."""
    if objectives:
        pts = [(float(p["x"]), float(p["z"])) if isinstance(p, dict) else (float(p[0]), float(p[1])) for p in objectives]
        cx, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        return {"x": int(round(cx)), "z": int(round(cz))}, pts, max(math.hypot(x - cx, z - cz) for x, z in pts)
    c = {"x": centre[0], "z": centre[1]} if not isinstance(centre, dict) else centre
    return c, [(float(c["x"]), float(c["z"]))], 0.0


def _outward(c, pt, fallback):
    """The compass bearing from the centre to an objective, or `fallback` when the objective is the centre."""
    dx, dz = pt[0] - c["x"], pt[1] - c["z"]
    return fallback if math.hypot(dx, dz) < 1 else (math.degrees(math.atan2(dx, dz)) + 360) % 360


def site(id, faction, centre, from_bearing, open_flank=None, pairs=2, picket_m=10000, belt_m=5500, core_m=700, core_intercepts=True, belt_intercepts=True, avoid=None,
         objectives=None):
    """Air defence in depth around `centre`, of the faction's own types (roles()). Returns {"units": [spec units], "layers": {"picket": [ids], "belt": [ids], "core": [ids]}}.
    The picket is a radar truck and an infrared SAM, far out and weak. The belt is `pairs` StratoLance launchers each with a radar truck 40 m away, spread across the
    approach (never within 30 degrees of `open_flank`, so that side is a way round). Returns also "centre" and "extent_m" (0 for one objective). The core is the faction's platoon radar SAM (Boltstrike) and two of its platoon
    anti-air guns beside the centre; those three shoot down the player's guided rounds (antiMissile 0.4 or more). `core_intercepts=False` makes the core three of the
    faction's infrared SAMs instead. They intercept less: the game rates their IRM-S2 antiMissile 0.45 too, and in deep_strike belt Linebreaker SAMs fired
    at the player's AGM-68s (sam.ir-sam-in-town-short), but in the island_strike runs they engaged only the aircraft (combat.point-defence), so more of the
    missiles and bombs reach the centre; the feasibility estimate counts them as point defence. A StratoLance (50 km) shoots down the player's guided rounds anywhere in its
    range, so a belt of them covers the centre too (flown in deep_strike: every round fired ended in the air next to a StratoLance missile). `belt_intercepts=False`
    makes the belt an infrared SAM and the faction's platoon IFV at each position, which intercept less (the infrared SAM only at short range, as in the core). `avoid` (unit, group or event ids of the spec) goes into
    every auto site, so the compiler keeps them clear of those (auto `avoid`).
    `objectives` (two or more (x, z) points; `centre` is then ignored and may be None) defends a group of objectives as one site: the picket and the belt
    stand their usual distances beyond the outermost objective (measured from the objectives' centroid), the core radar SAM stands behind the centroid,
    and the core guns (or infrared SAMs) stand core_m outward of each objective in turn, at least two guns (three infrared SAMs) and one per objective."""
    c, objs, extent = _objective_points(centre, objectives)
    near = lambda pt, radius=4000, relief=12: _near(pt, radius, relief, avoid)
    units, layers = [], {"picket": [], "belt": [], "core": []}
    r = roles(faction)
    EARLY, MEDIUM, SHORT, GUN, AT = r["EARLY"], r["MEDIUM"], r["SHORT"], r["GUN"], r["AT"]

    def add(layer, u):
        units.append(dict(u, faction=faction, hold=True))
        layers[layer].append(u["id"])

    p = polar(c, from_bearing, picket_m + extent)
    add("picket", {"kind": "vehicle", "id": f"{id} picket radar", "type": EARLY, "at": near(p)})
    add("picket", {"kind": "vehicle", "id": f"{id} picket SAM", "type": SHORT, "at": dict({"auto": "land", "near": {"unit": f"{id} picket radar", "range": 350, "bearing": (from_bearing + 90) % 360},
                                                                                  "radius": 2000, "relief": 12}, **({"avoid": list(avoid)} if avoid else {}))})
    spread = [0] if pairs == 1 else [(-50 + 100 * i / (pairs - 1)) for i in range(pairs)]
    k = 0
    for off in spread:
        brg = (from_bearing + off) % 360
        if open_flank is not None and _angle(brg, open_flank) < 30:
            continue
        k += 1
        q = polar(c, brg, belt_m + extent)
        if belt_intercepts:
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k}", "type": LONG, "at": near(q)})
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k} radar", "type": EARLY, "at": {"unit": f"{id} belt {k}", "range": 40, "bearing": 90}})
        else:
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k}", "type": SHORT, "at": near(q)})
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k} AT", "type": AT, "at": {"unit": f"{id} belt {k}", "range": 60, "bearing": 90}})
    if len(objs) == 1:
        if core_intercepts:
            add("core", {"kind": "vehicle", "id": f"{id} core SAM", "type": MEDIUM, "at": near(polar(c, (from_bearing + 180) % 360, core_m), 1500, 10)})
            for i in range(2):
                add("core", {"kind": "vehicle", "id": f"{id} core gun {i + 1}", "type": GUN, "at": near(polar(c, (from_bearing + 90 + 180 * i) % 360, core_m), 1500, 10)})
        else:
            for i, off in enumerate((180, 90, 270)):
                add("core", {"kind": "vehicle", "id": f"{id} core IR {i + 1}", "type": SHORT, "at": near(polar(c, (from_bearing + off) % 360, core_m), 1500, 10)})
        return {"units": units, "layers": layers, "centre": c, "extent_m": 0}
    # several objectives: the guns go outward of each objective in turn, so none stands among the targets
    if core_intercepts:
        add("core", {"kind": "vehicle", "id": f"{id} core SAM", "type": MEDIUM, "at": near(polar(c, (from_bearing + 180) % 360, core_m), 1500, 10)})
        n, kind, label = max(2, len(objs)), GUN, "gun"
    else:
        n, kind, label = max(3, len(objs)), SHORT, "IR"
    for i in range(n):
        o = objs[i % len(objs)]
        brg = (_outward(c, o, from_bearing + 90) + 60 * (i // len(objs))) % 360   # a second gun at one objective stands 60 degrees round from the first
        add("core", {"kind": "vehicle", "id": f"{id} core {label} {i + 1}", "type": kind, "at": near(polar({"x": o[0], "z": o[1]}, brg, core_m), 1500, 10)})
    return {"units": units, "layers": layers, "centre": c, "extent_m": round(extent)}


RADAR_NEEDED = ("SAMTrailer1", "Truck2-RSAM")   # StratoLance launchers: fired only with a radar truck of their faction within 275 m (facts sam.stratolance-radar-*)


def avoid_points(spec, ids):
    """{id: [(x, z)]} for unit, group and event ids of a spec: the placed units (compiled, so auto sites are where the build puts them), a group's members,
    an event's reached points or its destroyed targets. ValueError for an id the spec does not have, or a spec that does not build."""
    from nomlib.compile import SpecError, compile_spec
    try:
        rep = compile_spec(spec)["report"]
    except SpecError as e:
        raise ValueError(f"the spec does not build, so its units cannot be avoided yet: {e.problems[0]}")
    pos = {r["id"]: (r["x"], r["z"]) for r in rep["placement"]}
    out = {}
    events = {e.get("id"): e for e in spec.get("events", []) if isinstance(e, dict)}
    for i in ids:
        if i in pos:
            out[i] = [pos[i]]
        elif any(k.startswith(f"{i}_") for k in pos):
            out[i] = [p for k, p in pos.items() if k.startswith(f"{i}_") and k[len(i) + 1:].isdigit()]
        elif i in events:
            w = events[i].get("when") or {}
            out[i] = [(float(p["x"]), float(p["z"])) for p in w.get("reached", []) if isinstance(p, dict) and "x" in p and "z" in p] \
                + [pos[t] for t in w.get("destroyed", []) if t in pos] + [p for t in w.get("destroyed", []) for k, p in pos.items() if k.startswith(f"{t}_")]
        else:
            raise ValueError(f"avoid: {i!r} is not a unit, group or event of the spec")
    return out


def sites(id, faction, type, count, centre, radius, spacing, map_name="Terrain1", avoid=None, avoid_m=AVOID_M, relief=12.0, airbase_clear=1000.0, step=250, min_height=None):
    """A placement budget: up to `count` sites of `type` inside the circle (centre, radius), each at least `spacing` m from the others, on flat land (open water
    for a ship type). Places what fits, nearest the centre first, and never widens the area or relaxes the spacing. `avoid` is a list of (x, z) points (or
    {id: [(x, z)]} from avoid_points) every site keeps `avoid_m` from. A StratoLance launcher gets the faction's radar truck 40 m away (roles()["EARLY"]).
    Returns {"asked", "placed", "units", "sites", "report"}: report says placed against asked and, when short, why."""
    c = (centre["x"], centre["z"]) if isinstance(centre, dict) else tuple(centre)
    cat = analysis.catalog()
    kind = "ship" if type in cat["ships"] else "vehicle" if type in cat["groundVehicles"] else "building" if type in cat["buildings"] else None
    if kind is None:
        raise ValueError(f"{type!r} is not a ground vehicle, ship or building key of the catalog")
    pts = [p for ps in (avoid.values() if isinstance(avoid, dict) else [avoid or []]) for p in ps]
    bases = [(b["x"], b["z"]) for b in (vm.airbase_center(map_name, n) for n in sorted(vm._data_init()["airbases"].get(map_name, set()))) if b]
    cands, n_ground, n_clear = [], 0, 0
    r_steps = int(radius // step)
    for i in range(-r_steps, r_steps + 1):
        for j in range(-r_steps, r_steps + 1):
            x, z = c[0] + i * step, c[1] + j * step
            d = math.hypot(x - c[0], z - c[1])
            if d > radius or not terrain.in_bounds(map_name, x, z):
                continue
            ok = terrain.is_open_water(map_name, x, z, 100.0) if kind == "ship" else terrain.is_flat_land(map_name, x, z, max_relief=relief)
            if not ok or (min_height is not None and terrain.height_at(map_name, x, z) < min_height):
                continue
            n_ground += 1
            if any(math.hypot(x - a, z - b) < avoid_m for a, b in pts) or any(math.hypot(x - a, z - b) < airbase_clear for a, b in bases):
                continue
            n_clear += 1
            cands.append((d, x, z))
    chosen = []
    for _, x, z in sorted(cands):
        if len(chosen) >= count:
            break
        if all(math.hypot(x - a, z - b) >= spacing for a, b in chosen):
            chosen.append((x, z))
    radar = roles(faction)["EARLY"] if type in RADAR_NEEDED and kind == "vehicle" else None
    units = []
    for k, (x, z) in enumerate(chosen, 1):
        u = {"kind": kind, "id": f"{id} {k}", "type": type, "faction": faction, "at": {"x": int(x), "z": int(z)}}
        if kind != "building":
            u["hold"] = True
        units.append(u)
        if radar:
            units.append({"kind": "vehicle", "id": f"{id} {k} radar", "type": radar, "faction": faction, "at": {"unit": f"{id} {k}", "range": 40, "bearing": 90}, "hold": True})
    where = f"within {radius:.0f} m of ({c[0]:.0f}, {c[1]:.0f}), at least {spacing:.0f} m apart"
    report = f"placed {len(chosen)} of {count} {type} sites {where}" + (f", each with a {radar} radar truck 40 m away" if radar else "")
    if len(chosen) < count:
        report += (f"; {count - len(chosen)} did not fit: {n_ground} {'open-water' if kind == 'ship' else 'flat-land'} points"
                   f"{f' at {min_height:g} m or higher' if min_height is not None else ''} in the area (on a {step} m grid), "
                   f"{n_clear} of them clear of airbases" + (f" and {avoid_m:.0f} m from what avoid names" if pts else "") +
                   ". Widen the area, lower the spacing or ask for fewer: the tool does not do it for you")
    return {"asked": count, "placed": len(chosen), "units": units, "sites": [{"x": int(x), "z": int(z)} for x, z in chosen], "report": report}


def column(id, faction, type, count, start, goal, map_name="Terrain1", spacing=70, max_slope=0.25):
    """A convoy unit with a planned route; ValueError when no drivable route exists between the two points."""
    by_road = _route.by_road(map_name, tuple(start), tuple(goal), max_slope)
    path = [tuple(start), tuple(goal)] if by_road else _route.plan(map_name, tuple(start), tuple(goal), max_slope)
    if path is None:
        raise ValueError(f"no route from {tuple(start)} to {tuple(goal)} stays under a slope of {max_slope}")
    return {"kind": "convoy", "id": id, "type": type, "faction": faction, "count": count, "spacing": spacing,
            "route": [{"x": int(x), "z": int(z)} for x, z in path]}


def patrol(id, faction, type, legs, agl=None, speed=None, every=None, loadout=None):
    """AI aircraft spawns standing in for a patrol, from legs [(x, z, heading)]: AI aircraft take no waypoints, only a spawn position and a heading,
    so each leg is one aircraft spawned there on that heading. `every` (seconds) spawns leg k at k*every through a timer event (leg 0 from the start).
    Returns {"units": spec units, "events": spec events}."""
    if not legs:
        raise ValueError("a patrol needs at least one leg (x, z, heading)")
    units, events = [], []
    for k, (x, z, hd) in enumerate(legs):
        u = {"kind": "aircraft", "id": f"{id} {k + 1}", "type": type, "faction": faction, "at": {"x": int(x), "z": int(z)}, "heading": float(hd) % 360}
        if agl is not None:
            u["agl"] = float(agl)
        if speed is not None:
            u["speed"] = float(speed)
        if loadout:
            u["loadout"] = loadout
        units.append(u)
        if every and k:
            events.append({"id": f"{id} {k + 1} spawns", "when": {"seconds": int(every * k)}, "do": [{"spawn": [u["id"]]}]})
    return {"units": units, "events": events}


def platoon_ground(faction):
    """[(vehicle key, count)]: every unit of the faction's own platoons (the game's FactionDefinition), counts summed, in the game's order."""
    out = {}
    for p in factions.platoons(faction):
        for k, n in p["units"].items():
            out[k] = out.get(k, 0) + int(n)
    if not out:
        raise ValueError(f"no platoons for faction {faction!r} in registries/faction-use.json (Boscali, Primeva)")
    return list(out.items())


def front_air(faction, air=FRONT_AIR):
    """The aircraft mix (nomlib/defaults.py FRONT_AIR) less the types the game's own missions never give the faction."""
    return [(t, n) for t, n in air if faction in factions.given_to("aircraft", t)]


def front(faction, aircraft=6, warheads=None, air=None, ground=None, balance=None, income=None):
    """Faction settings (spec `settings.factions[F]`) that keep the game's AI sending aircraft and ground units: a supplies list (the opening ground fill is exactly this list,
    in order, and the aircraft are chosen by the AI), an aircraft limit (never exceeded in five recordings) and, when given, a warhead count (the AI fired 33 nuclear weapons
    in 101 minutes from a faction with 50; `warheads=0` is the test of whether that number is what allows them). The ground supplies default to the faction's own platoons
    (platoon_ground), the aircraft to front_air."""
    air = front_air(faction) if air is None else air
    ground = platoon_ground(faction) if ground is None else ground
    f = {"supplies": [{"UnitType": t, "Count": n} for t, n in list(air) + list(ground)], "AIAircraftLimit": int(aircraft)}
    if warheads is not None:
        f["startingWarheads"] = int(warheads)
    if balance is not None:
        f["startingBalance"] = float(balance)
    if income is not None:
        f["regularIncome"] = float(income)
    return f


def phases(steps, final_message="Mission complete.", defeat_after=None):
    """Chained events from [(id, [ids to destroy], message, [ids to spawn on completion])]: each starts when the one before completes; the last also ends the mission in Victory.
    `defeat_after` (seconds) adds a Defeat timer. Returns spec events."""
    ev, prev = [], None
    for i, (eid, ids, msg, spawn) in enumerate(steps):
        do = [{"message": msg}] if msg else []
        if spawn:
            do.append({"spawn": list(spawn)})
        if i == len(steps) - 1:
            do += [{"message": final_message}, {"end": {"result": "Victory"}}]
        e = {"id": eid, "when": {"destroyed": list(ids)}, "do": do}
        if prev:
            e["after"] = prev
        ev.append(e)
        prev = eid
    if defeat_after:
        ev.append({"id": "Out of time", "when": {"seconds": int(defeat_after)}, "do": [{"end": {"result": "Defeat"}}]})
    return ev


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("site")
    s.add_argument("--id", required=True)
    s.add_argument("--faction", required=True)
    s.add_argument("--at", type=float, nargs=2, action="append", metavar=("X", "Z"),
                   help="the objective; repeat for a group of objectives defended as one site")
    s.add_argument("--targets", nargs="+", metavar="ID", default=[], help="objectives by unit, group or event id of the --spec FILE (their placed positions)")
    s.add_argument("--spec", help="the spec whose units, groups or events --targets and --avoid name")
    s.add_argument("--from", dest="frm", type=float, required=True)
    s.add_argument("--open-flank", type=float)
    s.add_argument("--pairs", type=int, default=2)
    s.add_argument("--avoid", nargs="+", metavar="ID", help="unit, group or event ids every auto site keeps clear of (auto avoid)")
    b = sub.add_parser("sites")
    b.add_argument("--id", required=True)
    b.add_argument("--faction", required=True)
    b.add_argument("--type", required=True)
    b.add_argument("--count", type=int, required=True)
    b.add_argument("--at", type=float, nargs=2, required=True, metavar=("X", "Z"))
    b.add_argument("--radius", type=float, required=True, help="the area: a circle of this radius (m) around --at")
    b.add_argument("--spacing", type=float, required=True, help="the least distance (m) between two sites")
    b.add_argument("--map", default="Terrain1")
    b.add_argument("--relief", type=float, default=12.0, help="the relief allowed within 60 m (default 12)")
    b.add_argument("--min-height", type=float, metavar="M", help="only ground at least this high above the sea (a site on a mountain)")
    b.add_argument("--spec", help="the spec whose units, groups or events --avoid names")
    b.add_argument("--avoid", nargs="+", metavar="ID", default=[])
    b.add_argument("--avoid-m", type=float, default=AVOID_M)
    c = sub.add_parser("column")
    c.add_argument("--id", required=True)
    c.add_argument("--faction", required=True)
    c.add_argument("--type", required=True)
    c.add_argument("--count", type=int, default=3)
    c.add_argument("--map", default="Terrain1")
    c.add_argument("coords", type=float, nargs=4, metavar=("X0", "Z0", "X1", "Z1"))
    p = sub.add_parser("patrol", help="AI aircraft spawns with headings (AI aircraft take no waypoints: only a spawn position and a heading)")
    p.add_argument("--id", required=True)
    p.add_argument("--faction", required=True)
    p.add_argument("--type", required=True)
    p.add_argument("--leg", type=float, nargs=3, action="append", required=True, metavar=("X", "Z", "HEADING"),
                   help="one aircraft spawned at X Z on HEADING; repeat for each leg. Where it flies next is the game's AI: it takes no waypoints")
    p.add_argument("--agl", type=float)
    p.add_argument("--speed", type=float)
    p.add_argument("--every", type=float, help="spawn leg k at k*EVERY seconds through timer events (leg 1 from the start)")
    p.add_argument("--loadout")
    f = sub.add_parser("front")
    f.add_argument("--faction", required=True)
    f.add_argument("--aircraft", type=int, default=6)
    f.add_argument("--warheads", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "site":
        try:
            pts = list(map(tuple, a.at or []))
            if a.targets:
                if not a.spec:
                    raise ValueError("--targets names ids of a spec: pass --spec FILE too")
                with open(a.spec, encoding="utf-8-sig") as fh:
                    pts += [p for ps in avoid_points(json.load(fh), a.targets).values() for p in ps]
            if not pts:
                raise ValueError("give the objective: --at X Z (repeat for several) or --targets ID ... --spec FILE")
        except (ValueError, OSError) as e:
            print(e, file=sys.stderr)
            return 1
        out = site(a.id, a.faction, {"x": pts[0][0], "z": pts[0][1]}, a.frm, a.open_flank, a.pairs, avoid=a.avoid,
                   objectives=pts if len(pts) > 1 else None)
    elif a.cmd == "sites":
        try:
            if a.avoid and not a.spec:
                raise ValueError("--avoid names ids of a spec: pass --spec FILE too")
            pts = {}
            if a.avoid:
                with open(a.spec, encoding="utf-8-sig") as fh:
                    pts = avoid_points(json.load(fh), a.avoid)
            out = sites(a.id, a.faction, a.type, a.count, (a.at[0], a.at[1]), a.radius, a.spacing, a.map, pts, a.avoid_m, a.relief, min_height=a.min_height)
        except (ValueError, OSError) as e:
            print(e, file=sys.stderr)
            return 1
        print(json.dumps(out, indent=1))
        print(("PLACED ALL: " if out["placed"] == out["asked"] else "SHORT: ") + out["report"], file=sys.stderr)
        return 0 if out["placed"] == out["asked"] else 1
    elif a.cmd == "patrol":
        out = patrol(a.id, a.faction, a.type, a.leg, a.agl, a.speed, a.every, a.loadout)
    elif a.cmd == "column":
        try:
            out = column(a.id, a.faction, a.type, a.count, a.coords[:2], a.coords[2:], a.map)
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
    else:
        out = {a.faction: front(a.faction, a.aircraft, a.warheads)}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
