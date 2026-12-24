"""tools/compose.py builds layered sites, routed columns, AI-front settings and phase chains; nomlib/depth.py rates how deep a mission is."""
import copy
import json
import math

import pytest

import compose
from helpers import spec_with
from nomlib import analysis
from nomlib.compile import compile_spec
from nomlib.depth import layer
from verification import verify

TARGET = {"x": -30000, "z": 20000}   # rolling ground: at (-30000, 25000) the real ground (world/terrain) has no 10 m-relief core site within 1.5 km


def unit(list_name, key):
    return {"id": key, "list": list_name, "type": key, "faction": "Primeva", "x": 0, "y": 0, "z": 0, "route": [], "player": False, "roams": False,
            "info": analysis.unit_info(list_name, key)}


@pytest.mark.parametrize("faction", ["Boscali", "Primeva"])
def test_each_layer_has_the_range_its_role_promises(faction):
    r = compose.roles(faction)
    assert layer(unit("vehicles", r["LONG"])) == "long"
    assert layer(unit("vehicles", r["MEDIUM"])) == "medium"
    assert layer(unit("vehicles", r["GUN"])) == "gun"
    assert layer(unit("vehicles", r["SHORT"])) == "short"


@pytest.mark.parametrize("faction", ["Boscali", "Primeva"])
def test_site_types_are_the_factions_own(faction):   # B4: the platoon types of the game's FactionDefinition, and types the game's missions give that side
    from nomlib import factions
    r = compose.roles(faction)
    platoon = {k for p in factions.platoons(faction) for k in p["units"]}
    assert {r["SHORT"], r["MEDIUM"], r["GUN"], r["AT"]} <= platoon
    s = compose.site("S", faction, TARGET, 180, belt_intercepts=False)
    for u in s["units"]:
        assert faction in factions.given_to("vehicles", u["type"]), u
    assert compose.roles("Primeva")["GUN"] == "SPAAG1" and compose.roles("Boscali")["GUN"] == "SPAAG2"


def test_site_has_three_layers_and_leaves_the_open_flank_clear():
    s = compose.site("S", "Primeva", TARGET, 180, open_flank=130, pairs=3)
    assert set(s["layers"]) == {"picket", "belt", "core"} and all(s["layers"].values())
    ids = [u["id"] for u in s["units"]]
    assert len(ids) == len(set(ids))
    belts = [u for u in s["units"] if u["id"].startswith("S belt") and not u["id"].endswith("radar")]
    assert len(belts) == 2          # three belt bearings (130, 180, 230); the one at 130 is in the open flank
    for u in belts:
        b = u["at"]["near"]
        brg = (math.degrees(math.atan2(b["x"] - TARGET["x"], b["z"] - TARGET["z"])) + 360) % 360
        assert compose._angle(brg, 130) >= 30


def test_site_compiles_and_every_unit_is_placed():
    s = compose.site("S", "Primeva", TARGET, 180)
    spec = spec_with(units=s["units"] + [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}])
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    assert len(mission["vehicles"]) == len(s["units"]) + 1


def test_column_plans_a_route_or_refuses():
    c = compose.column("C", "Boscali", "MBT1", 3, (13000, 18200), (13300, -6800))
    assert c["kind"] == "convoy" and len(c["route"]) >= 2
    with pytest.raises(ValueError):
        compose.column("C", "Boscali", "MBT1", 3, (13000, 18200), (13300, -6800), max_slope=0.001)


def test_front_supplies_are_known_catalog_keys_and_warheads_are_optional():
    f = compose.front("Primeva", aircraft=4, warheads=0)
    assert f["AIAircraftLimit"] == 4 and f["startingWarheads"] == 0
    assert "startingWarheads" not in compose.front("Primeva")
    spec = spec_with(settings={"factions": {"Primeva": f}})
    assert verify(compile_spec(copy.deepcopy(spec))["mission"])["ok"]


def test_front_ground_is_the_factions_platoons_and_air_fits_the_side():   # B4: the game's platoons, not a hand-picked mix
    from nomlib import factions
    for faction in ("Boscali", "Primeva"):
        sup = {s["UnitType"]: s["Count"] for s in compose.front(faction)["supplies"]}
        want = {}
        for p in factions.platoons(faction):
            for k, n in p["units"].items():
                want[k] = want.get(k, 0) + n
        assert all(sup[k] == n for k, n in want.items())
        assert all(faction in factions.given_to("aircraft", k) for k in sup if k not in want)
    assert "CAS1" not in {s["UnitType"] for s in compose.front("Primeva")["supplies"]}   # the game's missions give CAS1 to Boscali only


def test_phases_chain_and_end_in_victory():
    ev = compose.phases([("One", ["A"], "a", []), ("Two", ["B"], "b", ["Late"]), ("Three", ["C"], "c", [])], defeat_after=900)
    assert ev[1]["after"] == "One" and ev[2]["after"] == "Two" and "after" not in ev[0]
    assert {"spawn": ["Late"]} in ev[1]["do"] and {"end": {"result": "Victory"}} in ev[2]["do"]
    assert ev[-1]["when"] == {"seconds": 900}


def depth_text(units, events):
    s = spec_with(units=units, events=events)
    s["player"]["aircraft"].pop("alt")
    s["player"]["aircraft"].update(at={"x": -30000, "z": 5000}, agl=3000, heading=0, speed=220)
    rep = verify(compile_spec(copy.deepcopy(s))["mission"])
    return [f["text"] for f in rep["playability"] if f["check"] == "depth"]


def kill(ids):
    return [{"id": "Hit", "when": {"destroyed": ids}, "do": [{"end": {"result": "Victory"}}]}, {"id": "Clock", "when": {"seconds": 900}, "do": [{"end": {"result": "Defeat"}}]}]


def test_a_cluster_of_sams_is_flat_and_abrupt_and_static():
    units = [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}]
    for i in range(4):
        units.append({"kind": "vehicle", "id": f"SAM{i}", "type": "RadarSAM1", "faction": "Primeva", "at": {"unit": "HQ", "range": 300 + 100 * i, "bearing": 90 * i}, "hold": True})
    out = depth_text(units, kill(["HQ"]))
    assert out and "FLAT" in out[0] and "STATIC" in out[0]


def test_a_layered_site_is_not_flat():
    s = compose.site("S", "Primeva", TARGET, 180)
    units = s["units"] + [{"kind": "vehicle", "id": "HQ", "type": "LCV45", "faction": "Primeva", "at": {"auto": "land", "near": TARGET}, "hold": True}]
    out = depth_text(units, kill(["HQ"]))
    assert out and "FLAT" not in out[0] and "layers: long, " in out[0]


def test_core_without_interceptors():
    s = compose.site("S", "Primeva", (0, 0), 0, core_intercepts=False)
    types = {u["id"]: u["type"] for u in s["units"] if u["id"] in s["layers"]["core"]}
    assert set(types.values()) == {"Linebreaker_SAM"} and len(types) == 3


def test_sites_places_what_fits_and_says_so():
    full = compose.sites("S", "Primeva", "SAMTrailer1", 4, (13000, 20000), 6000, 1000)
    assert full["placed"] == full["asked"] == 4 and "placed 4 of 4" in full["report"]
    launchers = [u for u in full["units"] if not u["id"].endswith("radar")]
    radars = [u for u in full["units"] if u["id"].endswith("radar")]
    assert len(launchers) == len(radars) == 4 and all(u["at"]["range"] == 40 for u in radars)   # a StratoLance fires only with its radar truck near
    pts = [(s["x"], s["z"]) for s in full["sites"]]
    assert all(math.dist(a, b) >= 1000 for i, a in enumerate(pts) for b in pts[i + 1:])
    short = compose.sites("S", "Primeva", "SAMTrailer1", 8, (13000, 20000), 1500, 1000)
    assert short["placed"] < 8 and f"placed {short['placed']} of 8" in short["report"] and "did not fit" in short["report"]
    assert all(math.dist((s["x"], s["z"]), (13000, 20000)) <= 1500 for s in short["sites"])   # never spread wider than asked


def test_sites_keep_clear_of_what_avoid_names():
    a = compose.sites("S", "Primeva", "MBT1", 3, (13000, 20000), 4000, 800, avoid=[(13000, 20000)], avoid_m=2000)
    assert all(math.dist((s["x"], s["z"]), (13000, 20000)) >= 2000 for s in a["sites"])


def test_site_passes_avoid_to_every_auto_position():
    s = compose.site("S", "Primeva", (0, 0), 0, avoid=["Town"])
    autos = [u["at"] for u in s["units"] if "auto" in u["at"]]
    assert autos and all(at.get("avoid") == ["Town"] for at in autos)


def test_sites_cli_exit_code_reports_a_short_budget(cli):
    r = cli("compose", "sites", "--id", "S", "--faction", "Primeva", "--type", "SAMTrailer1", "--count", "8", "--at", "13000", "20000", "--radius", "1500", "--spacing", "1000")
    assert r.returncode == 1 and "SHORT: placed" in r.stderr


# ---- a site around several objectives ------------------------------------------------------------------------------------------
OBJS = [(-30000, 20000), (-28000, 20500), (-29000, 22000)]


def test_site_around_objectives_puts_picket_and_belt_beyond_the_outermost():
    s = compose.site("S", "Primeva", None, 180, objectives=OBJS)
    c, ext = s["centre"], s["extent_m"]
    assert ext > 1000 and abs(c["x"] - sum(p[0] for p in OBJS) / 3) < 1
    near = {u["id"]: u["at"]["near"] for u in s["units"] if isinstance(u["at"].get("near"), dict) and "x" in u["at"]["near"]}
    for uid, layer_m in (("S picket radar", 10000), ("S belt 1", 5500), ("S belt 2", 5500)):
        p = near[uid]
        assert min(math.dist((p["x"], p["z"]), o) for o in OBJS) >= layer_m - 600, uid   # its usual distance from the nearest objective, give or take the spread
        assert math.dist((p["x"], p["z"]), (c["x"], c["z"])) == pytest.approx(layer_m + ext, abs=2)


def test_site_around_objectives_has_a_gun_outward_of_each():
    s = compose.site("S", "Primeva", None, 180, objectives=OBJS)
    guns = [u for u in s["units"] if " core gun " in u["id"]]
    assert len(guns) == 3 and len([u for u in s["units"] if u["id"] == "S core SAM"]) == 1
    c = s["centre"]
    for g, o in zip(guns, OBJS):
        p = g["at"]["near"]
        assert math.dist((p["x"], p["z"]), o) == pytest.approx(700, abs=2)
        assert math.dist((p["x"], p["z"]), (c["x"], c["z"])) > math.dist(o, (c["x"], c["z"]))   # outward, not among the targets
    two = compose.site("S", "Primeva", None, 180, objectives=OBJS[:2], core_intercepts=False)
    assert len([u for u in two["units"] if " core IR " in u["id"]]) == 3


def test_site_around_objectives_compiles():
    s = compose.site("S", "Primeva", None, 180, objectives=OBJS)
    mission = compile_spec(copy.deepcopy(spec_with(units=s["units"])))["mission"]
    assert len(mission["vehicles"]) == len(s["units"])


def test_site_one_objective_is_unchanged():
    one = compose.site("S", "Primeva", TARGET, 180)
    same = compose.site("S", "Primeva", None, 180, objectives=[(TARGET["x"], TARGET["z"])])
    assert one["units"] == same["units"] and one["extent_m"] == 0


def test_site_cli_takes_targets_from_a_spec(cli, tmp_path):
    spec = spec_with(units=[{"kind": "vehicle", "id": f"Depot {i}", "type": "LCV45", "faction": "Primeva", "at": {"x": x, "z": z}, "hold": True}
                            for i, (x, z) in enumerate(OBJS)])
    f = tmp_path / "s.json"
    f.write_text(json.dumps(spec), encoding="utf-8")
    r = cli("compose", "site", "--id", "S", "--faction", "Primeva", "--from", "180", "--targets", "Depot 0", "Depot 1", "Depot 2", "--spec", str(f))
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["extent_m"] > 1000 and len([u for u in out["units"] if " core gun " in u["id"]]) == 3
    r = cli("compose", "site", "--id", "S", "--faction", "Primeva", "--from", "180", "--targets", "Depot 0")
    assert r.returncode == 1 and "--spec" in r.stderr


def test_sites_can_keep_to_high_ground():
    import terrain
    low = compose.sites("S", "Primeva", "ammunitionBunker", 2, (-14000, 400), 8000, 800, map_name="Terrain_inland1")
    top = max(terrain.height_at("Terrain_inland1", s["x"], s["z"]) for s in low["sites"])
    high = compose.sites("S", "Primeva", "ammunitionBunker", 2, (-14000, 400), 8000, 800, map_name="Terrain_inland1", min_height=1500)
    assert high["placed"] and all(terrain.height_at("Terrain_inland1", s["x"], s["z"]) >= 1500 for s in high["sites"]), top
    none = compose.sites("S", "Primeva", "ammunitionBunker", 2, (-14000, 400), 8000, 800, map_name="Terrain_inland1", min_height=9000)
    assert none["placed"] == 0 and "at 9000 m or higher" in none["report"]
