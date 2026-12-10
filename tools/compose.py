"""Build the parts of a spec that are tedious to place by hand: python tools/compose.py {site,column,front} ...  (or import it from a spec generator)

  site    --id ID --faction F --at X Z --from BEARING [--open-flank B] [--pairs N]
              Air defence in depth around a point, as spec units: an outer radar picket 10 km out on the approach, a StratoLance belt 5.5 km out, point defence at the
              centre. Bearings are compass degrees (0 north, 90 east); --from is where the attacker comes from. --open-flank leaves that side without a belt.
  column  --id ID --faction F --type T --count N X0 Z0 X1 Z1 [--map M]
              A convoy whose route is planned over drivable ground (tools/route.py), so it arrives instead of stopping at a coast.
  front   --faction F [--aircraft N] [--warheads N]
              The faction settings that make the game's own AI keep a war going: supplies, an aircraft limit, a warhead count.

What the layers rest on: tests/test_compose.py checks that each layer's weapons have the range the layer name promises. The faction-AI facts behind `front` come from
analysis/area88 (five hands-off recordings, up to 101 minutes) and are candidates, not verified facts: `build` does not list them under RELIES ON, so say so in the handover.
"""
import argparse
import json
import math
import sys

import route as _route

# role -> catalog key
EARLY, LONG, MEDIUM, SHORT, GUN = "Truck2-R", "SAMTrailer1", "RadarSAM1", "Linebreaker_SAM", "SPAAG2"
AT = "6x6_1_AT"   # AFV6 AT: AGM-48 optical missile, 10 km, antiAir 0.5, antiMissile 0


def polar(centre, bearing, metres):
    """The point `metres` from `centre` on a compass bearing (0 north = +z, 90 east = +x)."""
    b = math.radians(bearing)
    return {"x": int(round(centre["x"] + math.sin(b) * metres)), "z": int(round(centre["z"] + math.cos(b) * metres))}


def _near(pt, radius=4000, relief=12):
    return {"auto": "land", "near": pt, "radius": radius, "relief": relief}


def _angle(a, b):
    return abs((a - b + 180) % 360 - 180)


def site(id, faction, centre, from_bearing, open_flank=None, pairs=2, picket_m=10000, belt_m=5500, core_m=700, core_intercepts=True, belt_intercepts=True):
    """Air defence in depth around `centre`. Returns {"units": [spec units], "layers": {"picket": [ids], "belt": [ids], "core": [ids]}}.
    The picket is a radar truck and an infrared SAM, far out and weak. The belt is `pairs` StratoLance launchers each with a radar truck 40 m away, spread across the
    approach (never within 30 degrees of `open_flank`, so that side is a way round). The core is a Boltstrike and two Anvil guns beside the centre; those three shoot down the
    player's guided rounds (antiMissile 0.4 or more). `core_intercepts=False` makes the core three Linebreaker infrared SAMs instead, which do not, so missiles and bombs reach the centre.
    A StratoLance (50 km) shoots down the player's guided rounds anywhere in its range, so a belt of them covers the centre too (flown: deep_strike b3, every round fired ended in the air next to a
    StratoLance missile). `belt_intercepts=False` makes the belt a Linebreaker SAM and an AFV6 AT at each position, which reach 10 km and do not intercept."""
    c = {"x": centre[0], "z": centre[1]} if not isinstance(centre, dict) else centre
    units, layers = [], {"picket": [], "belt": [], "core": []}

    def add(layer, u):
        units.append(dict(u, faction=faction, hold=True))
        layers[layer].append(u["id"])

    p = polar(c, from_bearing, picket_m)
    add("picket", {"kind": "vehicle", "id": f"{id} picket radar", "type": EARLY, "at": _near(p)})
    add("picket", {"kind": "vehicle", "id": f"{id} picket SAM", "type": SHORT, "at": {"auto": "land", "near": {"unit": f"{id} picket radar", "range": 350, "bearing": (from_bearing + 90) % 360},
                                                                                  "radius": 2000, "relief": 12}})
    spread = [0] if pairs == 1 else [(-50 + 100 * i / (pairs - 1)) for i in range(pairs)]
    k = 0
    for off in spread:
        brg = (from_bearing + off) % 360
        if open_flank is not None and _angle(brg, open_flank) < 30:
            continue
        k += 1
        q = polar(c, brg, belt_m)
        if belt_intercepts:
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k}", "type": LONG, "at": _near(q)})
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k} radar", "type": EARLY, "at": {"unit": f"{id} belt {k}", "range": 40, "bearing": 90}})
        else:
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k}", "type": SHORT, "at": _near(q)})
            add("belt", {"kind": "vehicle", "id": f"{id} belt {k} AT", "type": AT, "at": {"unit": f"{id} belt {k}", "range": 60, "bearing": 90}})
    if core_intercepts:
        add("core", {"kind": "vehicle", "id": f"{id} core SAM", "type": MEDIUM, "at": _near(polar(c, (from_bearing + 180) % 360, core_m), 1500, 10)})
        for i in range(2):
            add("core", {"kind": "vehicle", "id": f"{id} core gun {i + 1}", "type": GUN, "at": _near(polar(c, (from_bearing + 90 + 180 * i) % 360, core_m), 1500, 10)})
    else:
        for i, off in enumerate((180, 90, 270)):
            add("core", {"kind": "vehicle", "id": f"{id} core IR {i + 1}", "type": SHORT, "at": _near(polar(c, (from_bearing + off) % 360, core_m), 1500, 10)})
    return {"units": units, "layers": layers}


def column(id, faction, type, count, start, goal, map_name="Terrain1", spacing=70, max_slope=0.25):
    """A convoy unit with a planned route; ValueError when no drivable route exists between the two points."""
    path = _route.plan(map_name, tuple(start), tuple(goal), max_slope)
    if path is None:
        raise ValueError(f"no route from {tuple(start)} to {tuple(goal)} stays under a slope of {max_slope}")
    return {"kind": "convoy", "id": id, "type": type, "faction": faction, "count": count, "spacing": spacing,
            "route": [{"x": int(x), "z": int(z)} for x, z in path]}


AIR = (("Fighter1", 4), ("Multirole1", 3), ("CAS1", 3), ("AttackHelo1", 2))
GROUND = (("MBT1", 5), ("6x6_1_AA", 2), ("6x6_1_APC", 4), ("LCV45", 4))


def front(aircraft=6, warheads=None, air=AIR, ground=GROUND, balance=None, income=None):
    """Faction settings (spec `settings.factions[F]`) that keep the game's AI sending aircraft and ground units: a supplies list (the opening ground fill is exactly this list,
    in order, and the aircraft are chosen by the AI), an aircraft limit (never exceeded in five recordings) and, when given, a warhead count (the AI fired 33 nuclear weapons
    in 101 minutes from a faction with 50; `warheads=0` is the test of whether that number is what allows them)."""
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
    s.add_argument("--at", type=float, nargs=2, required=True, metavar=("X", "Z"))
    s.add_argument("--from", dest="frm", type=float, required=True)
    s.add_argument("--open-flank", type=float)
    s.add_argument("--pairs", type=int, default=2)
    c = sub.add_parser("column")
    c.add_argument("--id", required=True)
    c.add_argument("--faction", required=True)
    c.add_argument("--type", required=True)
    c.add_argument("--count", type=int, default=3)
    c.add_argument("--map", default="Terrain1")
    c.add_argument("coords", type=float, nargs=4, metavar=("X0", "Z0", "X1", "Z1"))
    f = sub.add_parser("front")
    f.add_argument("--faction", required=True)
    f.add_argument("--aircraft", type=int, default=6)
    f.add_argument("--warheads", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "site":
        out = site(a.id, a.faction, {"x": a.at[0], "z": a.at[1]}, a.frm, a.open_flank, a.pairs)
    elif a.cmd == "column":
        try:
            out = column(a.id, a.faction, a.type, a.count, a.coords[:2], a.coords[2:], a.map)
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
    else:
        out = {a.faction: front(a.aircraft, a.warheads)}
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
