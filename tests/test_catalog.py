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
    out = json.loads(cli("catalogUse", "find", "jeep", "--json").stdout)
    assert out["substitutes"] and "LCV" in out["substitutes"][0]["instead"]


def test_airbases_live_in_the_registry_alone():
    """R4: catalog.json holds no airbases; the catalog composes them at load from registries/airbases.json, so a name, centre or map lives in one file."""
    import os
    from conftest import ROOT
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        doc = json.load(f)
    assert "airbases" not in doc and "airbase" not in doc["counts"]
    with open(os.path.join(ROOT, "registries", "airbases.json"), encoding="utf-8") as f:
        reg = json.load(f)["maps"]
    cat = catalog.Catalog()
    keys = {a["key"] for bases in reg.values() for a in bases}
    assert {e["key"] for e in cat.entries if e["kind"] == "airbase"} == keys and len(keys) == 33
    for mp, bases in reg.items():
        for a in bases:
            e = cat.get("airbase", a["key"])
            assert e["name"] == (a.get("display_name") or a["key"]) and e["stats"]["center"] == a["center"] and e["use"]["map"] == mp
    kram = cat.get("airbase", "Airport3")
    assert kram["summary"] == "Shown in the game as Kramenka Airport. Native airbase on Terrain_inland1 (Inverno)." and "ai_types_seen_at_rest" not in kram["stats"]
    assert cat.get("airbase", "Maris Airport")["summary"].endswith("AI aircraft seen at rest here: 12 types. Player spawn verified.")


def test_descriptions_are_composed_at_load_not_stored():
    """R5: catalog.json stores no description sentence; the catalog composes it from the entry's own values, after its summary."""
    import os
    from conftest import ROOT
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        doc = json.load(f)
    assert not [k for sec in catalog.DESCRIBED for k, e in doc[sec].items() if "description" in e]
    cat = catalog.Catalog()
    assert all(e["description"] for e in cat.entries)
    f1 = cat.get("aircraft", "Fighter1")
    assert list(f1).index("description") == list(f1).index("summary") + 1
    assert f1["description"].startswith(f"{f1['name']}: {f1['game_code']}. ${catalog.txt(f1['cost_musd'])}m, rank {f1['rank']}.")
    assert "Armor tier" in cat.get("vehicle", "MBT1")["description"]
    # the same top results as when the sentences were stored (rearm and stationary match through description words alone)
    for q, top in (("anti-air", ["RadarSAM1", "AAM1_double", "AAM1_double_internal"]), ("rearm", ["HLT-M", "Truck2-M", "AssaultCarrier1"]),
                   ("stationary", ["CRAMTrailer1", "LaserTrailer1", "SAMTrailer1"]), ("tail hook", ["TailHook_Multirole1", "TailHook_Trainer"])):
        assert [e["key"] for _, e in cat.find(q)[:len(top)]] == top, q


def test_use_airbase_prints_the_spelling_a_spec_accepts():
    """R1 follow-up: `use AIRBASE` gives its spec lines with the name the game shows, the only form a spec accepts."""
    from nomlib.compile import airbase_form_problems
    cat = catalog.Catalog()
    for e in (x for x in cat.entries if x["kind"] == "airbase"):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            catalogUse.use_airbase(e)
        line = next(ln for ln in buf.getvalue().splitlines() if "add NAME airbases" in ln)
        frag = json.loads(re.search(r"'(\{.*\})'", line).group(1))
        assert frag["name"] == e["name"], e["key"]
        assert not airbase_form_problems({"airbases": [frag]}, e["use"]["map"]), e["key"]
