"""The mission corpus (tests/corpus): verdicts on the awkward cases, and a lossless load and save of every editor-written and generated mission."""
import copy
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "tests", "corpus")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
import make_corpus  # noqa: E402
import validate_mission as vm  # noqa: E402
from nomlib import library  # noqa: E402
from nomlib.compile import compile_spec  # noqa: E402
from nomlib.ops import Mission  # noqa: E402

EXPECTED = json.load(open(os.path.join(HERE, "expected.json"), encoding="utf-8"))["fixtures"]
FIXTURES = make_corpus.fixtures()


def verdict(m):
    r = vm.validate(m)
    return {"ok": r["ok"], "clean": r["clean"], "schema": len(r["schema_errors"]), "errors": sorted(f["id"] for f in r["rule_failures"]), "warnings": sorted(f["id"] for f in r["rule_warnings"])}


def test_every_fixture_has_an_expectation_and_the_files_are_what_make_corpus_writes():
    assert set(FIXTURES) == set(EXPECTED)
    on_disk = {os.path.basename(p) for p in glob.glob(os.path.join(HERE, "*.json")) if os.path.basename(p) != "expected.json"}
    assert on_disk == set(FIXTURES)
    for name, (data, _) in FIXTURES.items():
        with open(os.path.join(HERE, name), "rb") as f:
            assert f.read() == data, f"{name} differs from make_corpus.py: run python tests/corpus/make_corpus.py"


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_fixture_verdict(name):
    want = EXPECTED[name]
    path = os.path.join(HERE, name)
    if not want["load"]:
        with pytest.raises(ValueError):
            vm.load_mission(path)
        return
    assert verdict(vm.load_mission(path)) == {k: want[k] for k in ("ok", "clean", "schema", "errors", "warnings")}


def test_the_three_encodings_of_one_save_are_the_same_mission():
    plain = json.load(open(os.path.join(ROOT, "examples", "heartland-units.json"), encoding="utf-8-sig"))
    assert vm.load_mission(os.path.join(HERE, "encoded_utf16.json")) == plain == vm.load_mission(os.path.join(HERE, "encoded_utf8_bom.json"))


def editor_saves():
    files = sorted(glob.glob(os.path.join(ROOT, "examples", "*.json")))
    files += sorted(p for p in glob.glob(os.path.join(ROOT, "test_cases", "session5", "editor_saved", "*", "*.json")) if os.path.basename(p) != "meta.json")
    return files


def generated():
    return [(name, compile_spec(copy.deepcopy(spec))["mission"]) for name, spec in sorted(library.patterns().items())]


def roundtrip(tmp_path, mission):
    p = tmp_path / "m.json"
    p.write_text(json.dumps(mission), encoding="utf-8")
    Mission.load(str(p)).save(str(tmp_path / "out.json"))
    return vm.load_mission(str(tmp_path / "out.json"))


@pytest.mark.parametrize("path", editor_saves(), ids=lambda p: os.path.relpath(p, ROOT))
def test_editor_save_survives_load_and_save_unchanged(tmp_path, path):
    m = vm.load_mission(path)
    again = roundtrip(tmp_path, m)
    assert again == m
    assert verdict(again) == verdict(m)


@pytest.mark.parametrize("name,mission", generated(), ids=lambda v: v if isinstance(v, str) else "")
def test_generated_mission_survives_load_and_save_unchanged(tmp_path, name, mission):
    again = roundtrip(tmp_path, mission)
    assert again == mission and verdict(again) == verdict(mission)


@pytest.mark.parametrize("name", ["unknown_field_in_unit.json", "unknown_field_at_root.json", "unicode_names.json"])
def test_unknown_fields_and_unicode_are_preserved_by_a_save(tmp_path, name):
    m = vm.load_mission(os.path.join(HERE, name))
    assert roundtrip(tmp_path, m) == m
