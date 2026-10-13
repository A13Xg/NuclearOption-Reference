"""Helpers shared by the session generators (tools/gen_session*.py): placement on flat land and water, the standard idle player and end timer, AI aircraft, spec variants,
and the two sortie missions that later sessions build on. Every generator imports this module; none imports another generator.

Regenerating any session into a temporary folder must give back the as-played missions byte for byte (tools/test_tools.py checks this), so change a helper only together with
the sessions that use it.
"""
import copy
import functools
import math

import mission_builder as mb
import terrain
import validate_mission as vm
from nomlib import library

MAP = "Terrain1"
B, P = "Boscali", "Primeva"
LEN = 1500.0   # length of a marker line along +x


@functools.lru_cache(maxsize=None)
def land_sites(n, spacing=500):
    """n flat land points on Heartland at least `spacing` m apart."""
    out = []
    for x in range(-30000, 30001, 250):
        for z in range(-30000, 30001, 250):
            if terrain.is_flat_land(MAP, x, z) and all(abs(x - a) >= spacing or abs(z - b) >= spacing for a, b in out):
                out.append((x, z))
                if len(out) == n:
                    return out
    raise RuntimeError("not enough flat land")


def base(text):
    m = mb.new_mission(text)
    mb.add_player(m)
    return m


@functools.lru_cache(maxsize=None)
def land_lines(n, step=500.0):
    """n disjoint flat land lines 1500 m long along +x (start points), on Heartland, at least 800 m apart."""
    out = []
    for x in range(-30000, 28000, 250):
        for z in range(-30000, 30001, 250):
            if all(terrain.is_flat_land("Terrain1", x + d, z) for d in (0, 500, 1000, 1500)) and all(abs(x - a) > 2200 or abs(z - b) > 800 for a, b in out):
                out.append((x, z))
                if len(out) == n:
                    return tuple(out)
    raise RuntimeError("no flat lines")


def water_lines(map_name, n, x_range=(-30000, 30000), z_range=(-30000, 30000)):
    out = []
    for x in range(x_range[0], x_range[1], 500):
        for z in range(z_range[0], z_range[1], 500):
            if all(terrain.is_open_water(map_name, x + d, z, 300.0) for d in (0, 500, 1000, 1500)) and all(abs(x - a) > 2500 or abs(z - b) > 1500 for a, b in out):
                out.append((x, z))
                if len(out) == n:
                    return out
    raise RuntimeError("no open water lines")


def flat_near(x, z):
    for r in range(0, 12000, 250):
        for k in range(0, 24):
            a = k * math.pi / 12
            px, pz = round((x + r * math.cos(a)) / 250) * 250, round((z + r * math.sin(a)) / 250) * 250
            if terrain.is_flat_land(MAP, px, pz):
                return px, pz
    raise RuntimeError("no flat land near")


def center_of(map_name, key):
    """The centre {x, y, z} of a native airbase (registries/airbases.json)."""
    c = vm.airbase_center(map_name, key)
    if c is None:
        raise KeyError(key)
    return c


def wp(x, z, y, label=""):
    """One entry of a vehicle's or ship's waypoints. The default empty label is what session 6 wrote; sessions that need the editor's own label pass "Unit Spawn"."""
    return {"position": {"x": float(x), "y": float(y), "z": float(z)}, "objective": label}


def road(points):
    pts = [{"x": float(x), "y": float(y), "z": float(z)} for x, y, z in points]
    length = sum(((b["x"] - a["x"]) ** 2 + (b["z"] - a["z"]) ** 2) ** 0.5 for a, b in zip(pts, pts[1:]))
    return {"points": pts, "length": round(length, 4), "bounds": {}, "bridge": False}


def native_entry(name, faction, center, defense=10.0, rng=1473.0):
    c = {"x": center["x"], "y": center["y"], "z": center["z"]}
    return {"IsOverride": True, "faction": faction, "UniqueName": name, "DisplayName": name, "Disabled": False, "Capturable": True, "CaptureDefense": defense, "CaptureRange": rng,
            "Center": c, "SelectionPosition": dict(c), "Tower": "", "VerticalLandingPoints": [], "ServicePoints": [], "roads": {"roads": []}, "runways": []}


def timers(m, end_s, extra=()):
    m["objectives"][0]["Outcomes"] = ["Start timers"]
    m["objectives"].append(mb.wait_seconds("W_end", B, end_s, ["End"]))
    m["outcomes"] += [mb.start_objective("Start timers", ["W_end"] + list(extra)), mb.end_game("End")]


def player_idle(m, x=-20000, y=9000, z=0, heading=90):
    m["aircraft"] = [mb.aircraft_unit("Fighter1", "Player", x, y, z, mb.PLAYER_LOADOUT, speed=150.0, player=True, rotation=mb.heading(heading))]


def ai(typ, name, x, y, z, loadout, faction=B, speed=150.0, hdg=270):
    return mb.aircraft_unit(typ, name, x, y, z, loadout, speed=speed, player=False, faction=faction, rotation=mb.heading(hdg))


class Marks:
    """Vehicles on disjoint flat land, each with a plan entry."""

    def __init__(self, m, n):
        self.m, self.units, self.sites, self.i = m, [], list(land_lines(n)), 0

    def add(self, name, expect, faction=B, note="", pos=None):
        x, z = pos or self.sites[self.i]
        if pos is None:
            self.i += 1
        self.m["vehicles"].append(mb.place_vehicle("MBT1", name, x, z, MAP, faction=faction))
        self.units.append({"name": name, "type": "MBT1", "x": x, "z": z, "note": note or "marker", "expect": expect})


def variant(pattern, name, edit):
    s = copy.deepcopy(library.patterns()[pattern])
    s["name"] = name
    edit(s)
    return s


def set_seconds(s, ev_id, seconds):
    for e in s["events"]:
        if e["id"] == ev_id:
            e["when"]["seconds"] = seconds


def units_for(mission, graph_units):
    when = {u["unit"]: u for u in graph_units}
    out = []
    for lst in ("aircraft", "vehicles", "ships"):
        for u in mission[lst]:
            row = when.get(u["UniqueName"], {})
            at = row.get("at")
            exp = "present from the start" if row.get("present") == "start" else (f"appears at about {at:g} s (+1 s recorder offset)" if at is not None else "appears when its event fires")
            out.append({"name": u["UniqueName"], "type": u["type"], "x": u["globalPosition"]["x"], "z": u["globalPosition"]["z"], "note": "compiled unit", "expect": exp})
    return out


def sortie_s7():
    m = base("session 7d: sortie")
    m["aircraft"] = []
    m["airbases"].append(mb.airbase_entry("Maris Airport", B))
    maris = center_of(MAP, "Maris Airport")
    site = None
    for dx in range(-3500, 3501, 250):
        for dz in range(-3500, 3501, 250):
            if 1800 <= (dx * dx + dz * dz) ** 0.5 <= 3500 and terrain.is_flat_land(MAP, maris["x"] + dx, maris["z"] + dz):
                site = (maris["x"] + dx, maris["z"] + dz)
                break
        if site:
            break
    m["vehicles"].append(mb.place_vehicle("MBT1", "E_target", site[0], site[1], MAP, faction=P))
    marks = land_lines(4)
    names = ["M_s0", "M_s1", "M_s2", "M_kill"]
    units = []
    for n, (x, z) in zip(names, marks):
        m["vehicles"].append(mb.place_vehicle("MBT1", n, x, z, MAP))
        units.append({"name": n, "type": "MBT1", "x": x, "z": z, "note": "marker", "expect": {"M_s0": "appears at the start (sortie with minimum 0)", "M_s1": "appears after a sortie that scored at least 1, if ever",
                      "M_s2": "appears if an additive sortie reaches 1", "M_kill": "appears when you destroy E_target"}[n]})
    units.append({"name": "E_target", "type": "MBT1", "x": site[0], "z": site[1], "note": "enemy tank 2-3.5 km from Maris", "expect": "destroyed by you"})
    m["objectives"] += [mb.successful_sortie("S0", B, ["Spawn s0"], 0.0, False), mb.successful_sortie("S1", B, ["Spawn s1"], 1.0, False), mb.successful_sortie("S2", B, ["Spawn s2"], 1.0, True),
                        mb.destroy_units("Kill", B, ["E_target"], ["Spawn kill"])]
    m["outcomes"] += [mb.spawn_unit("Spawn s0", ["M_s0"]), mb.spawn_unit("Spawn s1", ["M_s1"]), mb.spawn_unit("Spawn s2", ["M_s2"]), mb.spawn_unit("Spawn kill", ["M_kill"]),
                      mb.show_message("Msg start", "SORTIE: take off from Maris, destroy the enemy tank on your map, return and land at Maris and stop")]
    m["objectives"][0]["Outcomes"] = ["Start timers", "Msg start"]
    m["objectives"].append(mb.wait_seconds("W_end", B, 360, ["End"]))
    m["outcomes"] += [mb.start_objective("Start timers", ["W_end", "S0", "S1", "S2", "Kill"]), mb.end_game("End")]
    return m, units


def sortie_s10():
    m, units = sortie_s7()
    # replace the session-7 sortie objectives with the new variants; keep the tank, the kill objective and the end timer
    keep = [o for o in m["objectives"] if o["UniqueName"] in ("Mission Start", "Kill", "W_end")]
    marks = land_lines(8)
    names = ["M_s1", "M_s2", "M_s3", "M_sp"]
    expects = {"M_s1": "SuccessfulSortie min 1, additive false: appears if ever", "M_s2": "SuccessfulSortie min 1, additive true: appears if ever",
               "M_s3": "SuccessfulSortie min 0.1, additive false: appears if ever", "M_sp": "SpotUnit on the enemy tank: appears when you spot it, if ever"}
    m["vehicles"] = [v for v in m["vehicles"] if v["UniqueName"] == "E_target"]
    units = [u for u in units if u["name"] == "E_target"]
    for n, (x, z) in zip(names, marks[4:]):
        m["vehicles"].append(mb.place_vehicle("MBT1", n, x, z, MAP))
        units.append({"name": n, "type": "MBT1", "x": x, "z": z, "note": "marker", "expect": expects[n]})
    m["objectives"] = keep + [mb.successful_sortie("S1", B, ["Spawn s1"], 1.0, False), mb.successful_sortie("S2", B, ["Spawn s2"], 1.0, True),
                              mb.successful_sortie("S3", B, ["Spawn s3"], 0.1, False), mb.spot_unit("Sp", B, ["E_target"], ["Spawn sp"])]
    m["objectives"][0]["Outcomes"] = ["Start timers", "Msg start"]
    for o in m["objectives"]:
        if o["UniqueName"] == "Kill":
            o["Outcomes"] = []
    m["outcomes"] = [o for o in m["outcomes"] if o["UniqueName"] in ("Msg start", "End")] + [mb.start_objective("Start timers", ["W_end", "S1", "S2", "S3", "Sp", "Kill"])] \
        + [mb.spawn_unit(f"Spawn {x}", [f"M_{x}"]) for x in ("s1", "s2", "s3", "sp")]
    return m, units
