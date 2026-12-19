"""Cargo loading (game update of December 2026): a station's {"cargo": [UNIT KEYS]} compiles to the game's saved form,
is checked against the bay read from the game (mass, height, floor), and is listed under RELIES ON (unk.cargo-load)."""
import pytest

import validate_mission as vm
from helpers import PLAYER, spec_with
from nomlib import loadouts
from nomlib.compile import SpecError, compile_spec


def cargo_spec(load, station=0, typ="CargoJet1"):
    n = len(loadouts.stations(typ))
    keys = [""] * n
    keys[station] = {"cargo": load}
    spec = spec_with()
    spec["player"] = dict(PLAYER, aircraft=dict(PLAYER["aircraft"], type=typ, loadout=keys))
    return spec


def test_the_cargo_aircraft_have_their_bays_from_the_game():
    bays = {(a, s["index"]) for a in ("CargoJet1", "QuadVTOL1", "UtilityHelo1") for s in loadouts.stations(a) if "cargo_bay" in s}
    assert ("CargoJet1", 0) in bays and ("UtilityHelo1", 3) in bays and len(bays) == 7
    assert all(loadouts.CARGO_MOUNT in s["options"] for a, i in bays for s in [loadouts.stations(a)[i]])


def test_a_cargo_load_compiles_to_the_games_saved_form_and_is_relied_on():
    r = compile_spec(cargo_spec(["MBT1", "MBT1"]))
    player = next(a for a in r["mission"]["aircraft"] if a.get("playerControlled"))
    assert player["savedLoadout"]["Selected"][0] == {"Type": "Cargo", "Cargo": ["MBT1", "MBT1"]}
    assert vm.selected(player)[0] == {"Key": "UnitCargo", "Cargo": ["MBT1", "MBT1"]}
    assert "unk.cargo-load" in str(r["report"])


def test_the_build_note_names_the_cargo_not_nothing():
    notes = compile_spec(cargo_spec(["HLT-M", "LCV45"]))["report"]["notes"]
    note = next(n for n in notes if n.startswith("the player's CargoJet1 carries"))
    assert "in its cargo bay: HLT-M, LCV45" in note and "nothing" not in note


@pytest.mark.parametrize("load,why", [(["MBT1"] * 3, "no room on the bay floor"), (["NoSuchUnit"], "not unit keys")])
def test_a_load_that_does_not_fit_is_refused(load, why):
    with pytest.raises(SpecError) as e:
        compile_spec(cargo_spec(load))
    assert why in str(e.value)


def test_a_station_without_a_bay_takes_no_cargo():
    with pytest.raises(SpecError) as e:
        compile_spec(cargo_spec(["HLT-R"], station=1))
    assert "takes no cargo" in str(e.value)


def test_floor_packing_finds_the_place_or_reports_it():
    assert loadouts._pack(7.0, 20.5, [(3.4, 10.0)] * 4) == []
    assert loadouts._pack(3.5, 6.0, [(3.0, 5.0), (3.0, 5.0)]) == [1]


def test_the_old_key_form_still_reads():
    assert vm.saved_key({"Key": "UnitCargo"}) == "UnitCargo" and vm.saved_key({"Type": "Empty"}) == ""
