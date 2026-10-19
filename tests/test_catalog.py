"""Every unit and weapon mount in the catalog: the add command that `catalogUse.py use KEY` prints compiles and passes verification."""
import contextlib
import io
import json
import re

import pytest

import catalogUse
from helpers import spec_with, build
from nomlib import catalog

CAT = catalog.Catalog()
ADD = re.compile(r"missionEngine\.py add NAME units '(.+?)'")


def use_output(key):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        catalogUse.main(["use", key])
    return buf.getvalue()


def entries(kinds):
    return [e for e in CAT.entries if e["kind"] in kinds]


@pytest.mark.parametrize("entry", entries(catalog.UNIT_KINDS + ["mount"]), ids=lambda e: e["id"])
def test_use_prints_a_fragment_that_passes(entry):
    out = use_output(entry["key"])
    m = ADD.search(out)
    if (entry.get("flags") or {}).get("disabled"):
        assert not m and "do not use" in out, out
        return
    if entry["kind"] == "mount" and not m:
        assert "no station lists it" in out, out
        return
    assert m, out
    frag = json.loads(m.group(1))
    settings = {"missionSettings": {"allowEventContent": True}} if "allowEventContent true" in out else None
    ok, detail = build(spec_with(units=[frag], settings=settings))
    assert ok, detail


@pytest.mark.parametrize("map_name", ["Terrain1", "Terrain_naval"])
@pytest.mark.parametrize("cid", ["group.fleet", "group.convoy", "group.cluster", "unit.ship"])
def test_guide_examples_that_hold_their_own_position(cid, map_name):
    """Unit and group examples printed by `guide` that give coordinates must work on both maps."""
    frag = catalogUse.examples()[cid]
    if map_name == "Terrain_naval" and cid in ("group.convoy", "group.cluster"):
        pytest.skip("land examples are placed for Heartland")
    ok, detail = build(spec_with(units=[frag], map_name=map_name))
    assert ok, detail


def test_guide_ids_are_neutral():
    text = json.dumps(catalogUse.examples())
    for old in catalogUse.RENAME:
        assert f'"{old}"' not in text


def test_find_suggests_substitutes_for_what_the_game_lacks(cli):
    r = cli("catalogUse", "find", "submarine")
    assert r.returncode == 0 and "not a unit in the game" in r.stdout and "Destroyer1" in r.stdout
    import json
    out = json.loads(cli("catalogUse", "find", "jeep", "--json").stdout)
    assert out["substitutes"] and "LCV" in out["substitutes"][0]["instead"]
