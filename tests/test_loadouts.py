"""Loadout role presets (December 2026): built from each aircraft's own stations, refused when the aircraft cannot fill the role, 'armed' retired."""
import pytest

import validate_mission as vm
from helpers import END, PLAYER, spec_with
from nomlib import builder, loadouts
from nomlib.compile import SpecError, compile_spec

AIRCRAFT = sorted(vm._data_init()["stations"])


@pytest.mark.parametrize("typ", AIRCRAFT)
def test_every_preset_it_offers_fills_its_role_from_its_own_stations(typ):
    stations = vm._data_init()["stations"][typ]
    for role in loadouts.fillable(typ):
        keys = loadouts.preset(typ, role)
        assert len(keys) == len(stations)
        assert all(k == "" or k in st["options"] for k, st in zip(keys, stations))
        assert role in loadouts.roles_of_keys(keys)
    for role in set(loadouts.ROLES) - set(loadouts.fillable(typ)):
        with pytest.raises(loadouts.LoadoutError) as e:
            loadouts.preset(typ, role)
        assert all(r in str(e.value) for r in loadouts.fillable(typ))   # the refusal lists the roles it can fill


@pytest.mark.parametrize("name", ["armed", "armed_hook"])
def test_armed_is_retired_with_a_pointer_to_the_roles(name):
    with pytest.raises(loadouts.LoadoutError) as e:
        loadouts.preset("Fighter1", name)
    assert "pick a role" in str(e.value) and "air" in str(e.value) and "strike" in str(e.value)
    spec = spec_with(units=[{"kind": "aircraft", "id": "F", "type": "Fighter1", "faction": "Primeva", "at": {"x": 0, "z": 0}, "alt": 3000, "loadout": name}])
    with pytest.raises(SpecError) as e:
        compile_spec(spec)
    p = e.value.problems[0]
    assert p.rule == "loadout" and p.path == "units[0]" and "pick a role" in p.message


def test_a_role_the_aircraft_cannot_fill_is_refused_with_the_roles_it_can():
    assert "antiship" not in loadouts.fillable("CAS1")
    with pytest.raises(loadouts.LoadoutError) as e:
        loadouts.preset("CAS1", "antiship")
    assert "air, strike, sead" in str(e.value)


def test_hook_presets_need_a_tail_hook():
    assert "TailHook" in "".join(loadouts.preset("Multirole1", "air_hook"))
    with pytest.raises(loadouts.LoadoutError) as e:
        loadouts.preset("Fighter1", "air_hook")
    assert "Multirole1" in str(e.value)


def test_builder_needs_a_preset_and_uses_the_role_presets():
    assert builder.loadout_for("Fighter1", "air") == loadouts.preset("Fighter1", "air")
    with pytest.raises(TypeError):
        builder.loadout_for("Fighter1")


def test_catalog_use_leads_with_stations_and_prints_every_preset(cli):
    r = cli("catalogUse", "use", "Fighter1")
    assert r.returncode == 0
    out = r.stdout
    assert out.index("LOADOUT:") < out.index("PRESETS") < out.index("sides:")
    for role in ("air", "strike", "sead", "antiship", "empty"):
        assert f"\n  {role} " in out
    assert '"loadout":"mixed"' in out.replace(" ", "") and "armed\"" not in out


def test_a_friendly_strike_group_without_ground_weapons_is_warned():
    aa = loadouts.preset("Fighter1", "air")
    plan = [{"id": "Strikers", "side": "Boscali", "type": "Fighter1", "count": 2, "where": "over the front", "why": "strike", "loadout": "strike"}]
    units = [{"kind": "formation", "id": "Wave", "for": "Strikers", "type": "Fighter1", "faction": "Boscali", "count": 2, "at": {"x": 0, "z": 0}, "alt": 3000, "loadout": aa}]
    spec = spec_with(units=units)
    spec["player"] = dict(PLAYER, aircraft=dict(PLAYER["aircraft"], loadout="air"))
    spec["intent"] = {"plan": plan}
    r = compile_spec(spec)
    warns = [w for w in r["report"]["warnings"] if getattr(w, "rule", None) == "strike-no-surface"]
    assert warns and "Strikers" in warns[0]
    units[0]["loadout"] = "strike"
    assert not [w for w in compile_spec(spec)["report"]["warnings"] if getattr(w, "rule", None) == "strike-no-surface"]


def test_intent_checks_loadout_roles():
    from nomlib import intent
    units = [{"kind": "formation", "id": "Wave", "type": "CAS1", "faction": "Boscali", "count": 2, "at": {"x": 0, "z": 0}, "alt": 3000, "loadout": "strike"}]
    spec = spec_with(units=units, events=[END])
    spec["intent"] = {"loadouts": {"Boscali": {"strike": {"min": 2}, "antiship": {"max": 0}}}}
    from verification import verify
    r = compile_spec(spec)
    rows = intent.compare(spec["intent"], r["mission"], verify(r["mission"]), r["report"])
    got = {x["item"]: x["ok"] for x in rows}
    assert got == {"loadouts.Boscali.strike": True, "loadouts.Boscali.antiship": True}
    spec["intent"]["loadouts"]["Boscali"]["sead"] = {"min": 1}
    assert not intent.check_shape(spec["intent"])
    spec["intent"]["loadouts"]["Boscali"]["armed"] = {"min": 1}
    assert intent.check_shape(spec["intent"])


def test_mixed_carries_air_and_ground_where_it_can():
    for a in ("Fighter1", "Multirole1", "CAS1", "SmallFighter1", "trainer"):
        roles = loadouts.roles_of_keys(loadouts.preset(a, "mixed"))
        assert {"air", "strike"} <= roles, a
    assert loadouts.roles_of_keys(loadouts.preset("Darkreach", "mixed")) == {"strike"}   # cannot carry anti-air: gets what it can
    assert loadouts.preset("Multirole1", "mixed_hook")[-1].startswith("TailHook")
    with pytest.raises(loadouts.LoadoutError):
        loadouts.preset("Fighter1", "mixed_hook")


def test_mixed_is_the_default():
    assert loadouts.default_role("Fighter1") == "mixed" and loadouts.default_role("CAS1") == "mixed"
    from helpers import spec_with
    from nomlib.compile import compile_spec
    s = spec_with(units=[{"kind": "aircraft", "id": "F", "type": "Fighter1", "faction": "Primeva", "at": {"x": 0, "z": 0}, "alt": 3000}])
    m = compile_spec(s)["mission"]
    a = next(a for a in m["aircraft"] if a["UniqueName"] == "F")
    keys = [k["Key"] for k in a["savedLoadout"]["Selected"]]
    assert keys == loadouts.preset("Fighter1", "mixed")


# Paired pylons (fact loadout.paired-pylons): the game puts a station's mount on each of its pylons (catalog stations[i].pylons, tools/extract/pylons.py).
PAB_PAIR = ["", "", "", "", "bomb_250_triple", "bomb_250_triple", "", ""]   # CAS1 Inner and Middle Wing Pylons: two stations of two pylons


@pytest.mark.parametrize("typ", AIRCRAFT)
def test_every_station_records_its_pylon_count(typ):
    assert all(isinstance(st.get("pylons"), int) and st["pylons"] >= 1 for st in loadouts.stations(typ))


def test_cas1_plural_stations_have_two_pylons():
    by_name = {st["name"]: st["pylons"] for st in loadouts.stations("CAS1")}
    assert by_name["Inner Wing Pylons"] == by_name["Middle Wing Pylons"] == by_name["Outer Fuselage Pylons"] == 2
    assert by_name["Center Pylon"] == by_name["Outer Left Wing Pylon"] == 1


def test_two_paired_pab250_stations_carry_twelve():   # played: two bomb_250_triple stations released 12 PAB-250, not 6
    assert loadouts.carried("CAS1", PAB_PAIR) == [("PAB-250", 12)]
    assert loadouts.carried_text("CAS1", [""] * 8) == "nothing"


def test_feasibility_counts_rounds_per_pylon():
    from nomlib.analysis import loadout_profiles
    assert sum(p["rounds"] for p in loadout_profiles("CAS1", PAB_PAIR)) == 12
    one = ["", "", "", "", "", "", "bomb_250_single", ""]   # a single-pylon station
    assert sum(p["rounds"] for p in loadout_profiles("CAS1", one)) == 1


def test_catalog_use_shows_pylons_and_what_a_preset_carries(cli):
    out = cli("catalogUse", "use", "CAS1").stdout
    assert "station 4 Inner Wing Pylons (2 pylons):" in out and "station 6 Outer Left Wing Pylon:" in out
    assert "carries " in out.split("PRESETS", 1)[1]


def test_build_notes_what_the_player_carries():
    s = spec_with()
    s["player"]["aircraft"].update(type="CAS1", loadout=PAB_PAIR, alt=2000, speed=150)
    notes = compile_spec(s)["report"]["notes"]
    assert any("carries 12 PAB-250" in n for n in notes)
