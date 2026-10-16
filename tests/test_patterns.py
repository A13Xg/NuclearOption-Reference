"""Every starting pattern compiles and passes verification."""
import pytest

from helpers import build
from nomlib import library


@pytest.mark.parametrize("name", sorted(library.patterns()))
def test_pattern_builds_and_passes(name):
    ok, detail = build(library.patterns()[name])
    assert ok, detail
