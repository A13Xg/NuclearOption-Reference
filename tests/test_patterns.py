"""Every starting pattern compiles and passes verification."""
import pytest

from helpers import build
from nomlib import library


@pytest.mark.parametrize("name", sorted(library.patterns()))
def test_pattern_builds_and_passes(name):
    ok, detail = build(library.patterns()[name])
    assert ok, detail


def test_wave_lull_leaves_time_to_land_rearm_and_refuel():
    """The pattern exists for its lulls: the turnaround estimate finds none too short, and the support check finds a rearmer and a refueller."""
    from nomlib.compile import compile_spec
    from verification import verify
    rep = verify(compile_spec(library.patterns()["wave_lull"])["mission"])
    checks = [f["check"] for f in rep["playability"]]
    assert "turnaround" not in checks
    support = " ".join(f["text"] for f in rep["playability"] if f["check"] == "support")
    assert "to rearm" in support and "to refuel" in support
