"""Damaged files, typos and odd input end in a message, not a traceback or a silent wrong answer (12DecAudit.md items 5, 6, 7, 8, 9, 11, 18, 19)."""
import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT, TOOLS


def work(name):
    return os.path.join(os.environ["NO_WORK"], name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def no_traceback(r):
    assert "Traceback" not in r.stderr, r.stderr
    return r


# ---- the session log (items 5 and 8) --------------------------------------------------------------------------------------------------------
def test_a_failed_export_is_not_logged_as_exported():
    import sessionlog
    write(os.path.join(work("logged"), "logged.json"), "{}")
    failed = sessionlog._result("missionEngine", ["install", "logged"], "not exported to the game: the folder exists\n", "logged")
    done = sessionlog._result("missionEngine", ["install", "logged"], "exported to the local folder: out/logged\n", "logged")
    assert failed["status"] == "not exported" and done["status"] == "exported"


def test_one_bad_line_in_run_jsonl_costs_only_that_line(tmp_path):
    import sessionlog
    lines = [json.dumps({"type": "tool", "exit": 0, "why": "a"}), "{not json", json.dumps({"type": "tool", "exit": 1}), "[1, 2]"]
    (tmp_path / "run.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    s = sessionlog.stats(str(tmp_path))
    assert s["calls"] == 2 and s["failed"] == 1 and s["why"] == 1


# ---- damaged specs and builds (item 8) ------------------------------------------------------------------------------------------------------
def test_list_show_and_remove_survive_damaged_files(cli):
    assert cli("missionEngine", "new", "healthy", "--pattern", "single_tank", "--force").returncode == 0
    write(os.path.join(work("broken_json"), "spec.json"), "{ not json")
    write(os.path.join(work("broken_list"), "spec.json"), "[1, 2, 3]")
    r = no_traceback(cli("missionEngine", "list"))
    assert r.returncode == 0 and "healthy" in r.stdout and r.stdout.count("DAMAGED") >= 2
    for name in ("broken_json", "broken_list"):
        r = no_traceback(cli("missionEngine", "show", name))
        assert r.returncode != 0 and "spec.json" in r.stderr
    write(os.path.join(work("odd_entries"), "spec.json"), json.dumps({"name": "odd_entries", "units": [1, "x", {"id": "T"}], "events": "nope", "player": []}))
    r = no_traceback(cli("missionEngine", "show", "odd_entries"))
    assert "units (1)" in r.stdout
    r = no_traceback(cli("missionEngine", "remove", "odd_entries", "units", "T"))
    assert r.returncode == 0 and "removed unit T" in r.stdout


def test_show_reports_a_damaged_build(cli):
    assert cli("missionEngine", "new", "bad_build", "--pattern", "single_tank", "--force").returncode == 0
    write(os.path.join(work("bad_build"), "bad_build.json"), "{ truncated")
    r = no_traceback(cli("missionEngine", "show", "bad_build"))
    assert "damaged" in r.stdout
    r = no_traceback(cli("missionEngine", "install", "bad_build", "--export", "local"))
    assert r.returncode != 0


# ---- typos in set and parse_json (item 9) ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("word", ["True", "tru", "nul", "None", "NaN", "Infinity", "flase"])
def test_set_refuses_bare_words_that_look_like_json_values(cli, word):
    assert cli("missionEngine", "new", "typos", "--force").returncode == 0
    r = no_traceback(cli("missionEngine", "set", "typos", "description", word))
    assert r.returncode != 0 and "looks like the JSON value" in r.stderr


def test_set_takes_ordinary_bare_words_and_quoted_lookalikes(cli):
    assert cli("missionEngine", "new", "words", "--force").returncode == 0
    assert cli("missionEngine", "set", "words", "map", "Terrain1").returncode == 0
    assert cli("missionEngine", "set", "words", "description", '"True"').returncode == 0
    spec = json.load(open(os.path.join(work("words"), "spec.json"), encoding="utf-8"))
    assert spec["description"] == "True"


def test_set_refuses_infinity_from_an_overflowing_number(cli):
    assert cli("missionEngine", "new", "huge", "--force").returncode == 0
    r = no_traceback(cli("missionEngine", "set", "huge", "description", "1e999"))
    assert r.returncode != 0 and "not a finite number" in r.stderr


def test_set_refuses_a_misspelt_branch_instead_of_creating_it(cli):
    assert cli("missionEngine", "new", "branches", "--force").returncode == 0
    r = no_traceback(cli("missionEngine", "set", "branches", "player.aircrat.type", '"Fighter1"'))
    assert r.returncode != 0 and "has no 'aircrat'" in r.stderr
    spec = json.load(open(os.path.join(work("branches"), "spec.json"), encoding="utf-8"))
    assert "aircrat" not in spec["player"]


def test_set_reaches_intent_on_a_spec_without_one(cli):
    assert cli("missionEngine", "new", "intent_top", "--force").returncode == 0
    r = cli("missionEngine", "set", "intent_top", "notes", '"kept for the handover"')
    assert r.returncode == 0, r.stderr


# ---- sweep and the catalog (item 11) --------------------------------------------------------------------------------------------------------
def test_a_smaller_sweep_leaves_no_files_of_a_larger_one(cli):
    assert cli("missionEngine", "new", "swept", "--pattern", "single_tank", "--force").returncode == 0
    assert cli("missionEngine", "sweep", "swept", "--vary", "units.0.heading=0;90;180").returncode == 0
    assert cli("missionEngine", "sweep", "swept", "--vary", "units.0.heading=45").returncode == 0
    assert sorted(os.listdir(os.path.join(work("swept"), "sweep"))) == ["index.json", "swept_001.json"]


def test_sweep_refuses_an_empty_value_and_keeps_commas_in_text(cli):
    assert cli("missionEngine", "new", "swept_text", "--pattern", "single_tank", "--force").returncode == 0
    r = no_traceback(cli("missionEngine", "sweep", "swept_text", "--vary", "description="))
    assert r.returncode != 0 and "no values" in r.stderr
    import missionEngine
    assert missionEngine.sweep_values("Hello, world") == ["Hello, world"]
    assert missionEngine.sweep_values("1,2,3") == [1, 2, 3]
    assert missionEngine.sweep_values("a;b, c") == ["a", "b, c"]


def test_an_unreadable_catalog_rules_file_is_reported_not_ignored(tmp_path, monkeypatch):
    from nomlib import catalog
    root = tmp_path / "repo"
    (root / "catalog").mkdir(parents=True)
    (root / "catalog" / "catalog-rules.json").write_text("{ broken", encoding="utf-8")
    monkeypatch.setattr(catalog, "ROOT", str(root))
    with pytest.raises(catalog.CatalogUnreadable, match="catalog-rules.json is not valid JSON"):
        catalog.Catalog(doc={"counts": {}})


# ---- a damaged ledger or VERSION (item 7) ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("tool,var,content,args", [("ledger", "NO_LEDGER_FILE", "{ half", ["list"]), ("version", "NO_VERSION_FILE", "1.x\n", ["show"])])
def test_a_damaged_ledger_or_version_file_gives_a_message(tmp_path, tool, var, content, args):
    f = tmp_path / "file"
    f.write_text(content, encoding="utf-8")
    r = subprocess.run([sys.executable, os.path.join(TOOLS, tool + ".py"), *args], cwd=ROOT, env=dict(os.environ, **{var: str(f)}),
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode != 0 and "Traceback" not in r.stderr and "fix it by hand" in r.stderr
    assert f.read_text(encoding="utf-8") == content   # never reset


# ---- the verifier and its explanations (items 6 and 18) -------------------------------------------------------------------------------------
def test_a_crash_in_the_playability_analysis_is_a_warning_with_its_reason(monkeypatch):
    import verification
    from helpers import spec_with
    from nomlib import analysis
    from nomlib.compile import compile_spec
    mission = compile_spec(spec_with(units=[{"kind": "vehicle", "id": "T", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 0, "z": 0}}}]))["mission"]

    def boom(*a, **k):
        raise KeyError("missing")
    monkeypatch.setattr(analysis, "playability", boom)
    rep = verification.verify(mission)
    assert rep["ok"] and rep["warnings"] >= 1 and "crashed" in rep["analysis_error"] and "UNCHECKED" in rep["analysis_error"]
    assert "WARNING: the playability analysis crashed" in verification.to_text(rep)
    assert not verification.verify(mission, strict=True)["ok"]


def test_the_playability_analysis_runs_cleanly_on_every_pattern_example_and_fixture():
    import glob
    import verification
    from nomlib import library
    from nomlib.compile import SpecError, compile_spec
    specs = [(f"pattern {k}", v) for k, v in library.patterns().items()]
    for f in glob.glob(os.path.join(ROOT, "examples", "*", "*.spec.json")) + glob.glob(os.path.join(ROOT, "eval", "fixtures", "*.json")):
        specs.append((os.path.relpath(f, ROOT), json.load(open(f, encoding="utf-8"))))
    assert len(specs) >= 15
    ran = 0
    for label, spec in specs:
        try:
            mission = compile_spec(spec)["mission"]
        except SpecError:
            continue   # a fixture that is meant not to build: nothing for the analysis to run on
        assert not verification.verify(mission).get("analysis_error"), label
        ran += 1
    assert ran >= 10


def test_explain_knows_spec_problem_rules(cli):
    r = cli("verification", "--explain", "stale-event")
    assert r.returncode == 0 and '"bucket": "intent"' in r.stdout
    assert cli("verification", "--explain", "no-such-rule").returncode == 2


# ---- the two agent instruction files (item 19) ----------------------------------------------------------------------------------------------
def test_claude_md_and_agents_md_match_after_the_title_line():
    def body(name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return f.read().split("\n", 1)[1]
    assert body("CLAUDE.md") == body("AGENTS.md")
