"""Compiler checks that guard against mistakes an agent is likely to make."""
from helpers import END, build, spec_with

TANK = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}


def test_after_cycle_is_reported():
    events = [{"id": "A", "when": {"seconds": 10}, "after": "B", "do": [{"message": "a"}]},
              {"id": "B", "when": {"seconds": 10}, "after": "A", "do": [{"message": "b"}]}, END]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok and "cycle" in detail


def test_ship_key_as_vehicle_is_refused():
    ok, detail = build(spec_with(units=[{**TANK, "type": "Destroyer1"}]))
    assert not ok and "not a vehicle key" in detail


def test_destroyed_trigger_on_unknown_unit_is_refused():
    events = [{"id": "Kill", "when": {"destroyed": ["Nobody"]}, "do": [{"end": {"result": "Victory"}}]}]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok


def test_misspelt_action_field_is_refused():
    events = [{"id": "End", "when": {"seconds": 60}, "do": [{"end": {"result": "Victory", "dealy": 3}}]}]
    ok, detail = build(spec_with(units=[TANK], events=events))
    assert not ok


def test_duplicate_unit_ids_are_refused():
    ok, detail = build(spec_with(units=[TANK, dict(TANK)]))
    assert not ok and "twice" in detail


def test_ship_on_land_is_refused():
    ship = {"kind": "ship", "id": "Boat", "type": "Destroyer1", "faction": "Primeva", "at": {"x": -20000, "z": -30000}}
    ok, detail = build(spec_with(units=[ship], map_name="Terrain1"))
    assert not ok
