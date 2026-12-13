"""Numbers that cannot be meant are refused where they enter the compiler (12DecAudit.md item 3): positions off the map, negative speed,
altitude below the ground or sea, event times past 12 hours, and infinity or NaN anywhere in a spec."""
import pytest

from helpers import END, spec_with
from nomlib.compile import SpecError, compile_spec
from nomlib.defaults import MAX_EVENT_S

TANK = {"kind": "vehicle", "id": "T", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 0, "z": 0}}}


def problems(spec):
    try:
        compile_spec(spec)
    except SpecError as e:
        return e.problems
    return []


def rules(spec):
    return {p.rule for p in problems(spec)}


def test_a_valid_spec_still_builds():
    assert problems(spec_with(units=[TANK])) == []


@pytest.mark.parametrize("at", [{"x": 400000, "z": 0}, {"x": 0, "z": 1e9}, {"x": -41000, "z": 0}])
def test_a_position_off_the_map_is_refused_even_with_alt(at):
    s = spec_with(units=[TANK])
    s["player"]["aircraft"]["at"] = at   # alt is given, so no height lookup would have caught it before
    assert "off-map" in rules(s)


def test_a_relative_position_that_lands_off_the_map_is_refused():
    far = {"kind": "vehicle", "id": "F", "type": "MBT1", "faction": "Primeva", "at": {"unit": "T", "range": 90000, "bearing": 90}}
    assert "off-map" in rules(spec_with(units=[TANK, far]))


def test_a_reached_point_off_the_map_is_refused():
    ev = {"id": "Reach", "when": {"reached": [{"x": 500000, "z": 0, "alt": 1000}]}, "do": [{"end": {"result": "Victory"}}]}
    assert "off-map" in rules(spec_with(units=[TANK], events=[ev]))


def test_altitude_below_the_ground_or_sea_is_refused():
    s = spec_with(units=[TANK])
    s["player"]["aircraft"]["alt"] = -500
    assert any("below the" in p for p in problems(s))


def test_negative_agl_is_refused():
    s = spec_with(units=[TANK])
    del s["player"]["aircraft"]["alt"]
    s["player"]["aircraft"]["agl"] = -10
    assert any("agl" in p and "0 or more" in p for p in problems(s))


def test_negative_speed_is_refused():
    s = spec_with(units=[TANK])
    s["player"]["aircraft"]["speed"] = -50
    assert any("speed" in p for p in problems(s))


@pytest.mark.parametrize("seconds", [1e12, MAX_EVENT_S + 1, -1])
def test_event_times_outside_twelve_hours_are_refused(seconds):
    ev = dict(END, when={"seconds": seconds})
    assert any("seconds is" in p for p in problems(spec_with(units=[TANK], events=[ev])))


def test_twelve_hours_exactly_is_accepted():
    assert problems(spec_with(units=[TANK], events=[dict(END, when={"seconds": MAX_EVENT_S})])) == []


def test_an_end_delay_past_twelve_hours_is_refused():
    ev = {"id": "End", "when": {"seconds": 60}, "do": [{"end": {"result": "Victory", "delay": 1e9}}]}
    assert "bad-value" in rules(spec_with(units=[TANK], events=[ev]))


def test_infinity_anywhere_is_refused_by_path():
    s = spec_with(units=[dict(TANK, skill=float("inf"))])
    probs = problems(s)
    assert probs and probs[0].path == "units[0].skill" and "finite" in probs[0]
