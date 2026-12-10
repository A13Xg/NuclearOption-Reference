"""The game data the tools read beyond units and mounts: the missile and pilot types (catalog sections missiles, pilots), the weapons units carry
(derived 'armament' entries with their envelopes), the sides the game's own missions give each type (registries/faction-use.json) and the design
defaults (nomlib/defaults.py)."""
import contextlib
import copy
import io
import json

import catalogUse
import validate_mission as vm
from helpers import spec_with
from nomlib import catalog, defaults, factions
from nomlib.compile import compile_spec
from nomlib.ops import Mission

CAT = catalog.Catalog()


def use_output(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        catalogUse.main(list(args))
    return buf.getvalue()


def mission_with(missiles=(), pilots=()):
    m = compile_spec(copy.deepcopy(spec_with()))["mission"]
    pos = {"globalPosition": {"x": 0.0, "y": 3000.0, "z": 0.0}, "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}}
    m["missiles"] = [dict(pos, type=t, UniqueName=f"M{i}") for i, t in enumerate(missiles)]
    m["pilots"] = [dict(pos, type=t, UniqueName=f"P{i}") for i, t in enumerate(pilots)]
    return m


# ---- B2: missile and pilot keys ---------------------------------------------------------------------------------------------------------------
def test_catalog_counts_match_its_sections():
    doc = CAT.doc
    for kind, n in doc["counts"].items():
        assert len(doc[catalog.SECTIONS[kind]]) == n, kind
    assert "AAM1" in doc["missiles"] and "bomb500" in doc["missiles"] and list(doc["pilots"]) == ["pilotDismounted"]


def failures(m):
    r = vm.validate(m)
    return {f["id"]: f["offenders"] for f in r["rule_failures"]}


def test_a_misspelt_missile_key_fails_with_a_suggestion():
    assert not {"missile-type-known", "pilot-type-known"} & set(failures(mission_with(["AAM1", "bomb500"], ["pilotDismounted"])))
    bad = failures(mission_with(["AAM_1", "Bomb500"], ["pilotDismount"]))
    assert bad["missile-type-known"] == ["M0 (missiles: AAM_1; did you mean AAM1, SAM_IR1, ARM1?)", "M1 (missiles: Bomb500; did you mean bomb500?)"]
    assert bad["pilot-type-known"] == ["P0 (pilots: pilotDismount; did you mean pilotDismounted?)"]


def test_an_edited_mission_with_a_misspelt_missile_is_reported(tmp_path):
    m = Mission(mission_with(["AAM1"]))
    m.data["missiles"][0]["type"] = "AAM9"
    rep = m.check()
    assert any("missile-type-known" in json.dumps(x) for x in rep["new"]), rep


def test_use_a_missile_names_what_fires_it():
    out = use_output("use", "AAM1")
    assert "# missile AAM1: MMR-S3" in out and "AAM1_single" in out and "Destroyer1: MMR-S3 range 1-15 km" in out and "missiles[].type" in out
    assert "pilots[].type" in use_output("use", "pilotDismounted")


# ---- B6: weapons units carry ------------------------------------------------------------------------------------------------------------------
def test_use_unit_prints_each_weapons_envelope():
    out = use_output("use", "RadarSAM1")
    assert "RAM-45 (launcher, 16 rounds): range 0.7-15 km, target altitude 2-20,000 m, target speed up to 100,000 m/s" in out
    out = use_output("use", "MBT1")
    assert "130mm Cannon (gun, 46 rounds): range 0-4.5 km, target altitude 0-200 m, target speed up to 30 m/s" in out


def test_unit_weapon_names_resolve_in_use():
    out = use_output("use", "RAM-45")
    assert out.startswith("# weapon carried by units: RAM-45") and "Corvette1 (ship" in out and "SAM_Radar1" in out
    out = use_output("use", "StratoLance R9")
    assert "SAMTrailer1 (vehicle" in out and "range 2-50 km, target altitude 500-100,000 m" in out
    out = use_output("use", "57mm Cannon")   # one name, two envelopes
    assert "SPAAG2 (vehicle" in out and "range 0-5.5 km" in out and "Corvette1 (ship" in out and "range 0-9 km" in out


def test_find_indexes_the_weapons_units_carry():
    hits = CAT.find("RAM-45", ["armament"])
    assert [e["key"] for _, e in hits] == ["RAM-45"]
    assert any(e["key"] == "StratoLance R9" for _, e in CAT.find("stratolance", ["armament"]))
    out = json.loads(use_output("find", "RAM-45", "--json"))
    assert {"armament", "missile"} <= set(out["by_kind"])


def test_threats_lists_what_reaches_a_point(tmp_path):
    units = [{"kind": "vehicle", "id": "Bolt", "type": "RadarSAM1", "faction": "Primeva", "at": {"x": -30000, "z": 20000}, "hold": True},
             {"kind": "vehicle", "id": "Lance", "type": "SAMTrailer1", "faction": "Primeva", "at": {"x": -30000, "z": 30000}, "hold": True},
             {"kind": "vehicle", "id": "Lance radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "Lance", "range": 40, "bearing": 90}, "hold": True}]
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(spec_with(units=units)), encoding="utf-8")
    low = json.loads(use_output("threats", "-30000", "21000", "300", "--spec", str(p), "--json"))
    by = {(r["unit"], r["weapon"]) for r in low["reach"]}
    assert ("Bolt", "RAM-45") in by and ("Lance", "StratoLance R9") not in by   # 300 m is under the StratoLance's 500 m floor
    high = json.loads(use_output("threats", "-30000", "21000", "3000", "--spec", str(p), "--json"))
    assert {("Bolt", "RAM-45"), ("Lance", "StratoLance R9")} <= {(r["unit"], r["weapon"]) for r in high["reach"]}
    far = json.loads(use_output("threats", "30000", "-30000", "3000", "--spec", str(p), "--json"))
    assert not far["reach"]
    area = json.loads(use_output("threats", "30000", "-30000", "3000", "--spec", str(p), "--radius", "40000", "--json"))
    assert any(r["unit"] == "Lance" for r in area["reach"])


# ---- B4: faction fit ---------------------------------------------------------------------------------------------------------------------------
def test_use_shows_the_sides_and_platoons():
    out = use_output("use", "MBT1")
    assert "give it to Primeva (missions placing it: Boscali 0, Primeva 7)" in out and "PALA Tank Platoon (Primeva, 3)" in out
    assert "Boscali and Primeva" in use_output("use", "RadarSAM1")


def test_build_warns_when_the_side_never_gets_the_type():
    tank = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Boscali", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
    warns = compile_spec(spec_with(units=[tank]))["report"]["warnings"]
    fit = [w for w in warns if w.startswith("faction fit:")]
    assert len(fit) == 1 and "never give MBT1 to Boscali" in fit[0] and "Primeva (7 missions)" in fit[0]
    tank["faction"] = "Primeva"
    assert not [w for w in compile_spec(spec_with(units=[tank]))["report"]["warnings"] if w.startswith("faction fit:")]


def test_use_fragments_take_a_side_the_game_gives():
    assert '"faction":"Primeva"' in use_output("use", "Truck2-M").replace(" ", "")
    assert factions.misfit("vehicles", "MBT", "Boscali") is None and factions.misfit("buildings", "bunker", "Boscali") is None


# ---- B5: design defaults ----------------------------------------------------------------------------------------------------------------------
def test_design_defaults_live_in_one_module():
    from nomlib import analysis
    from nomlib.compile import Compiler
    assert defaults.TURN_GROUND_S == 300.0 and analysis.TURN_GROUND_S is defaults.TURN_GROUND_S
    assert analysis.ATTACK_AGL_M == defaults.ATTACK_AGL_M and analysis.CRUISE_MS == defaults.CRUISE_MS
    assert Compiler.DEFAULT_AGL_M == defaults.AIR_START_AGL_M == 5000.0
