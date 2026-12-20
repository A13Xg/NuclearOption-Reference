"""The evaluation ladder (eval/cases), its fixtures (eval/fixtures), the failure buckets and batch mode of tools/evaluate.py,
and the model-agnostic runner eval/run.py, offline: a scripted fake provider and canned HTTP answers, no network and no keys."""
import copy
import importlib.util
import json
import os

import pytest

import evaluate
from nomlib.compile import compile_spec

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "eval", "fixtures")


def _runner():
    spec = importlib.util.spec_from_file_location("eval_run", os.path.join(ROOT, "eval", "run.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


runner = _runner()


def fixture(name):
    with open(os.path.join(FIXTURES, name + ".spec.json"), encoding="utf-8") as f:
        return json.load(f)


# ---- the ladder ---------------------------------------------------------------------------------------------------------------------------
def test_the_ladder_is_5_trivial_10_mixed_10_hard():
    rungs = [evaluate.load_case(c)["rung"] for c in evaluate.case_ids()]
    assert (rungs.count("trivial"), rungs.count("mixed"), rungs.count("hard")) == (5, 10, 10)


def test_every_case_names_itself_and_drafts_are_marked():
    for cid in evaluate.case_ids():
        c = evaluate.load_case(cid)
        assert c["id"] == cid and not evaluate.case_problems(c)
        assert c.get("status") in (None, "draft")
    assert "iraqi_freedom" in evaluate.select_cases(rung="hard") and "iraqi_freedom" not in evaluate.select_cases(rung="hard", drafts=False)


def test_iraqi_freedom_expects_a_second_wave_that_strikes_the_ground():
    exp = evaluate.load_case("iraqi_freedom")["expect"]
    assert exp["loadouts"]["Boscali"]["strike"]["min"] >= 2 and exp["actions"]["SpawnUnit"]["min"] >= 1
    assert "Boscali" not in exp["units"]   # no aircraft type stands in for the strike role any more (December 2026)


@pytest.mark.parametrize("name", sorted(f[:-10] for f in os.listdir(FIXTURES) if f.endswith(".spec.json")))
def test_fixture_meets_its_case(name):
    out = compile_spec(copy.deepcopy(fixture(name)))
    res = evaluate.evaluate(evaluate.load_case(name), out["mission"], out["report"])
    assert res["pass"] and res["bucket"] is None, [r for r in res["rows"] if not r["ok"]]


def test_fixtures_cover_every_rung():
    rungs = {evaluate.load_case(f[:-10])["rung"] for f in os.listdir(FIXTURES) if f.endswith(".spec.json")}
    assert rungs == set(evaluate.RUNGS)


# ---- buckets --------------------------------------------------------------------------------------------------------------------------------
def _score_spec(spec, tmp_path, case="tank_hunt"):
    d = tmp_path / spec["name"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    return evaluate.evaluate_ref(evaluate.load_case(case), spec["name"], str(tmp_path))


def test_buckets_of_specs_that_do_not_compile(tmp_path):
    base = fixture("tank_hunt")
    shape = dict(copy.deepcopy(base), name="b_schema")
    shape["units"][0]["colour"] = "red"
    ref = dict(copy.deepcopy(base), name="b_ref")
    ref["units"][0]["type"] = "MBT9"
    ref["events"][0]["when"]["destroyed"] = ["Tank 9"]
    water = dict(copy.deepcopy(base), name="b_water")
    water["units"][0]["at"] = {"x": -38000, "z": -5000}   # open water off Vigil Cay; Tank 2 and 3 are placed near it, so their references fail too
    for spec, want in ((shape, "schema"), (ref, "referential"), (water, "spatial")):
        res = _score_spec(spec, tmp_path)
        assert not res["pass"] and res["problems"] and res["bucket"] == want, (want, res["problems"])
    both = copy.deepcopy(water)
    both["name"], both["units"][1]["colour"] = "b_both", "red"   # a shape problem wins over a spatial one
    assert _score_spec(both, tmp_path)["bucket"] == "schema"


def test_no_mission_is_schema_and_a_missed_expectation_is_intent(tmp_path):
    res = evaluate.evaluate_ref(evaluate.load_case("tank_hunt"), "nothing_here", str(tmp_path))
    assert res["bucket"] == "schema" and res["mission_found"] is False
    res = _score_spec(fixture("tank_hunt"), tmp_path, case="sam_strike")
    assert not res["pass"] and res["bucket"] == "intent"


def test_buckets_of_verification_failures():
    def rep(failed, errors=()):
        return {"failed_checks": failed, "checks": {"rules": {"errors": [{"id": e} for e in errors]}}}
    assert evaluate.bucket_of_verification(rep(["rules"], ["containers-not-buried"])) == "spatial"
    assert evaluate.bucket_of_verification(rep(["rules"], ["unit-type-in-registry"])) == "referential"
    assert evaluate.bucket_of_verification(rep(["references"])) == "referential"
    assert evaluate.bucket_of_verification(rep(["schema", "references"])) == "schema"
    assert evaluate.bucket_of_verification(rep(["playable"])) == "schema"


# ---- batch --------------------------------------------------------------------------------------------------------------------------------
def _result(folder, case, ok, bucket=None, model="m1"):
    d = folder / model / case
    d.mkdir(parents=True)
    (d / "result.json").write_text(json.dumps({"case": case, "pass": ok, "score": 1.0 if ok else 0.5, "bucket": bucket,
                                               "provider": "script", "model": model, "cost_usd": 0.01}), encoding="utf-8")


def test_batch_reports_rungs_buckets_and_drafts_apart(tmp_path, cli):
    _result(tmp_path, "sam_strike", True)
    _result(tmp_path, "naval_strike", False, "spatial")
    _result(tmp_path, "island_sam_strike", False, "intent")
    _result(tmp_path, "recon_spot", True)                # a draft
    b = evaluate.batch(str(tmp_path))
    g = b["groups"]["script m1"]
    assert g["counted"]["runs"] == 3 and g["counted"]["pass"] == 1
    assert g["counted"]["rungs"]["trivial"] == {"runs": 1, "pass": 1, "rate": 1.0} and g["counted"]["rungs"]["hard"]["pass"] == 0
    assert g["counted"]["buckets"]["spatial"]["failures"] == 1 and g["counted"]["buckets"]["intent"]["failures"] == 1
    assert g["drafts"]["runs"] == 1 and g["cost_usd"] == 0.04
    assert "drafts" not in evaluate.batch(str(tmp_path), drafts=False)["groups"]["script m1"]
    r = cli("evaluate", "--batch", str(tmp_path))
    assert r.returncode == 0 and "COUNTED: 1/3 pass" in r.stdout and "DRAFTS: 1/1 pass" in r.stdout and "[spatial]" in r.stdout
    assert "DRAFTS" not in cli("evaluate", "--batch", str(tmp_path), "--no-drafts").stdout


# ---- the runner ---------------------------------------------------------------------------------------------------------------------------
def _script(tmp_path, name="tank_hunt"):
    turns = [
        {"text": "Looking things up.", "tool_calls": [{"name": "catalogUse", "input": {"command": "find", "args": ["tank"]}},
                                                      {"name": "read_file", "input": {"path": "skills/nuclear-option-missions/REFERENCE.md", "limit": 5}}]},
        {"tool_calls": [{"name": "write_file", "input": {"path": "spec.json", "content": json.dumps(fixture(name))}}]},
        {"tool_calls": [{"name": "missionEngine", "input": {"command": "build", "args": [name, "--spec", "spec.json"]}}]},
        {"text": "Built it."},
    ]
    p = tmp_path / "script.json"
    p.write_text(json.dumps(turns), encoding="utf-8")
    return p


def test_fake_provider_builds_a_fixture_case_to_pass(tmp_path, cli):
    out = tmp_path / "run"
    r = cli("../eval/run", "--provider", "script", "--script", str(_script(tmp_path)), "--cases", "tank_hunt", "--out", str(out))
    assert r.returncode == 0, r.stderr
    res = json.loads((out / "tank_hunt" / "result.json").read_text(encoding="utf-8"))
    assert res["pass"] and res["bucket"] is None and res["stopped"] == "done" and res["turns"] == 4 and res["tool_calls"] == 4
    events = [json.loads(line) for line in (out / "tank_hunt" / "transcript.jsonl").read_text(encoding="utf-8").splitlines()]
    kinds = [e["type"] for e in events]
    assert kinds[0] == "system" and kinds[1] == "user" and kinds.count("tool_result") == 4 and kinds[-1] == "end"
    assert "VERIFICATION" not in events[0]["content"] and "# Building Nuclear Option missions" in events[0]["content"]
    assert (out / "tank_hunt" / "work" / "tank_hunt" / "tank_hunt.json").is_file()
    assert "COUNTED: 1/1 pass" in r.stdout
    assert "COUNTED: 1/1 pass" in cli("evaluate", "--batch", str(out)).stdout


def test_process_stats_come_from_the_session_log_and_sit_beside_the_score(tmp_path, cli):
    name = "tank_hunt"
    turns = [
        {"tool_calls": [{"name": "missionEngine", "input": {"command": "log", "args": ["start", "tank hunt"]}},
                        {"name": "write_file", "input": {"path": "request.txt", "content": "a tank hunt"}},
                        {"name": "missionEngine", "input": {"command": "log", "args": ["user", "@request.txt"]}}]},
        {"tool_calls": [{"name": "catalogUse", "input": {"command": "find", "args": ["tank", "--why", "pick the target"]}},
                        {"name": "catalogUse", "input": {"command": "use", "args": ["NoSuchUnit"]}}]},
        {"tool_calls": [{"name": "write_file", "input": {"path": "spec.json", "content": json.dumps(fixture(name))}},
                        {"name": "missionEngine", "input": {"command": "build", "args": [name, "--spec", "spec.json", "--why", "build it"]}}]},
        {"tool_calls": [{"name": "write_file", "input": {"path": "handover.md", "content": "Built the tank hunt."}},
                        {"name": "missionEngine", "input": {"command": "log", "args": ["final", "@handover.md"]}}]},
        {"text": "Built it."},
    ]
    script = tmp_path / "script.json"
    script.write_text(json.dumps(turns), encoding="utf-8")
    out = tmp_path / "run"
    r = cli("../eval/run", "--provider", "script", "--script", str(script), "--cases", name, "--out", str(out))
    assert r.returncode == 0, r.stderr
    res = json.loads((out / name / "result.json").read_text(encoding="utf-8"))
    p = res["process"]
    assert p["logged"] and p["calls"] == 3 and p["why"] == 2 and p["failed"] == 1 and p["why_rate"] == round(2 / 3, 3)
    assert p["request_logged"] and p["final_logged"] and p["passing_build"] and p["last_build"] == "PASS"
    assert res["pass"] and res["score"] == 1.0   # the process does not change the score
    s = evaluate.batch(str(out))["groups"]["script script"]["counted"]["process"]
    assert s["runs"] == 1 and s["request_logged"] == 1 and s["final_logged"] == 1 and s["passing_build"] == 1
    assert "process (session log, beside the score): --why on" in r.stdout


def test_process_stats_without_a_log(tmp_path):
    assert runner.process_stats(str(tmp_path)) == {"logged": False, "calls": 0, "failed": 0, "why": 0, "why_rate": None, "request_logged": False,
                                                   "final_logged": False, "builds": 0, "passing_build": False, "last_build": None}
    assert evaluate.summarise_process([{"case": "x"}]) is None


def test_loop_limits(tmp_path):
    class Opts:
        max_turns, max_tool_calls, max_seconds, tool_timeout, max_output = 10, 1, 600, 60, 4000
    case = evaluate.load_case("tank_hunt")
    turns = [{"tool_calls": [{"name": "catalogUse", "input": {"command": "guide"}}, {"name": "catalogUse", "input": {"command": "guide"}}]}]
    stats = runner.run_loop(case, runner.ScriptProvider(turns), str(tmp_path / "a"), Opts)
    assert stats["stopped"] == "max_tool_calls" and stats["tool_calls"] == 1
    Opts.max_turns, Opts.max_tool_calls = 2, 50
    stats = runner.run_loop(case, runner.ScriptProvider([{"tool_calls": [{"name": "read_file", "input": {"path": "README.md", "limit": 1}}]}] * 5),
                            str(tmp_path / "b"), Opts)
    assert stats["stopped"] == "max_turns" and stats["turns"] == 2


def test_sandbox_confines_reads_writes_and_commands(tmp_path):
    box = runner.Sandbox(str(tmp_path / "case"), timeout=60, max_output=2000)
    assert box.call("write_file", {"path": "../escape.json", "content": "{}"}).startswith("ERROR")
    assert box.call("write_file", {"path": os.path.join(ROOT, "x.json"), "content": "{}"}).startswith("ERROR")
    assert box.call("write_file", {"path": "spec.json", "content": "{}"}).startswith("wrote")
    assert "not part of the toolkit" in box.call("read_file", {"path": "eval/cases/tank_hunt.json"})
    assert "not part of the toolkit" in box.call("read_file", {"path": "eval/fixtures/tank_hunt.spec.json"})
    assert "outside the repository" in box.call("read_file", {"path": os.path.dirname(ROOT)})
    assert box.call("read_file", {"path": "spec.json"}) == "{}"
    assert box.call("missionEngine", {"command": "install", "args": ["x"]}).startswith("ERROR")
    assert box.call("catalogUse", {"command": "rm", "args": []}).startswith("ERROR")
    outside = os.path.join(os.path.dirname(ROOT), "secret.json")
    for args in (["x", "--spec=" + outside], ["x", "--spe", outside], ["x", "--spec", "../../secret.json"],
                 ["x", "--spec", "@" + outside], ["x", outside]):
        assert box.call("missionEngine", {"command": "build", "args": args}).startswith("ERROR"), args
    assert box.call("missionEngine", {"command": "build", "args": ["x", "--spec", "../../secret.json"]}).startswith("ERROR")
    assert box.call("missionEngine", {"command": "build", "args": ["x", "--spec", "-"]}).startswith("ERROR")
    assert box.call("shell", {}).startswith("ERROR")
    assert len(runner.clip("x" * 10000, 300)) < 400 and "characters cut" in runner.clip("x" * 10000, 300)


def test_a_case_cannot_read_the_pattern_of_its_own_name(tmp_path):
    case = evaluate.load_case("branch_recover")
    box = runner.Sandbox(str(tmp_path / "case"), timeout=120, max_output=20000, hide_patterns=[case["id"]])
    listed = box.call("catalogUse", {"command": "list", "args": ["patterns"]})
    assert "timed_waves" in listed and "branch_recover" not in listed
    assert box.call("catalogUse", {"command": "use", "args": ["branch_recover"]}).startswith("[exit 1]")
    assert "hidden in this evaluation run" in box.call("read_file", {"path": "library/patterns/branch_recover.json"})
    assert "pattern branch_recover" not in box.call("catalogUse", {"command": "guide", "args": []})
    out = box.call("missionEngine", {"command": "new", "args": ["x", "--pattern", "branch_recover"]})
    assert "no pattern 'branch_recover'" in out
    # the other case's pattern stays open, and an unhidden box sees both
    assert "timed_waves" in box.call("catalogUse", {"command": "use", "args": ["timed_waves"]})
    open_box = runner.Sandbox(str(tmp_path / "open"), timeout=120, max_output=20000)
    assert "branch_recover" in open_box.call("catalogUse", {"command": "list", "args": ["patterns"]})


def test_sandbox_offers_the_map_in_text_and_refuses_image_bytes(tmp_path):
    box = runner.Sandbox(str(tmp_path / "case"), timeout=120, max_output=20000)
    for cmd in ("map", "places"):
        assert cmd in runner.CATALOG_COMMANDS
    assert "overview" not in runner.CATALOG_COMMANDS
    desc = next(t for t in runner.TOOLS if t["name"] == "catalogUse")["description"]
    assert "map MAP" in desc and "places MAP" in desc
    out = box.call("catalogUse", {"command": "map", "args": ["Heartland"]})
    assert "Maris Airport" in out and "MAP (one column" in out
    assert "Agrapol City" in box.call("catalogUse", {"command": "places", "args": ["Heartland", "--kind", "town"]})
    img = box.call("read_file", {"path": "world/maps/Terrain1.png"})
    assert "binary image" in img and "catalogUse map" in img and len(img) < 300


def test_anthropic_adapter_round_trip():
    sent = []

    def post(url, body, headers):
        sent.append((url, copy.deepcopy(body), headers))
        if len(sent) == 1:
            return {"content": [{"type": "text", "text": "hi"}, {"type": "tool_use", "id": "tu1", "name": "catalogUse", "input": {"command": "guide"}}],
                    "stop_reason": "tool_use", "usage": {"input_tokens": 10, "output_tokens": 3}}
        return {"content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn", "usage": {"input_tokens": 20, "output_tokens": 1}}
    p = runner.AnthropicProvider("m", "https://example.invalid", "k", post=post)
    p.start("SYS", "REQ")
    r = p.step()
    assert r.calls == [{"id": "tu1", "name": "catalogUse", "input": {"command": "guide"}}] and r.usage == {"input": 10, "output": 3}
    p.add_results([(r.calls[0], "OUT")])
    assert p.step().text == "done"
    url, body, headers = sent[1]
    assert url == "https://example.invalid/v1/messages" and headers["x-api-key"] == "k" and body["system"] == "SYS"
    assert body["messages"][-1] == {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "tu1", "content": "OUT"}]}
    assert {t["name"] for t in body["tools"]} == {"catalogUse", "missionEngine", "read_file", "write_file"} and "input_schema" in body["tools"][0]


def test_openai_adapter_round_trip():
    sent = []

    def post(url, body, headers):
        sent.append((url, copy.deepcopy(body), headers))
        if len(sent) == 1:
            return {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": "{\"path\": \"README.md\"}"}},
                {"id": "c2", "type": "function", "function": {"name": "catalogUse", "arguments": "not json"}}]}, "finish_reason": "tool_calls"}],
                    "usage": {"prompt_tokens": 7, "completion_tokens": 2, "cost": 0.001}}
        return {"choices": [{"message": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 9, "completion_tokens": 1}}
    p = runner.OpenAIProvider("m", "http://localhost:11434/v1", None, post=post)
    p.start("SYS", "REQ")
    r = p.step()
    assert [c["name"] for c in r.calls] == ["read_file", "catalogUse"] and r.calls[1]["input"] == {"_unparsed": "not json"} and r.cost == 0.001
    p.add_results([(r.calls[0], "A"), (r.calls[1], "B")])
    assert p.step().text == "done"
    url, body, headers = sent[1]
    assert url == "http://localhost:11434/v1/chat/completions" and headers == {} and "usage" not in body
    assert body["messages"][0] == {"role": "system", "content": "SYS"} and body["messages"][-1] == {"role": "tool", "tool_call_id": "c2", "content": "B"}
    assert body["tools"][0]["type"] == "function" and body["tools"][0]["function"]["parameters"]["type"] == "object"


def test_run_help_and_show_prompt(cli):
    assert cli("../eval/run", "--help").returncode == 0
    r = cli("../eval/run", "--show-prompt", "--cases", "sam_strike")
    assert r.returncode == 0 and "Name the mission `sam_strike`" in r.stdout and "=== TOOLS ===" in r.stdout
    assert '"expect"' not in r.stdout   # the answers never reach the model


def test_buckets_come_from_rule_ids_with_text_as_the_fallback():
    from nomlib.problems import RULES, Problem
    assert evaluate.bucket_of_problem(Problem("units[0]", "is outside the terrain", "off-map")) == "spatial"
    assert evaluate.bucket_of_problem({"rule": "unknown-key", "message": "anything"}) == "referential"
    assert evaluate.bucket_of_problem({"rule": "unknown-field", "message": "is not a vehicle key"}) == "schema"   # the rule wins over the words
    assert evaluate.bucket_of_problem("units[0]: 'MBT9' is not a vehicle key") == "referential"                   # plain text of an older result
    assert all(evaluate.bucket_of_problem({"rule": r}) in ("schema", "spatial", "referential") for r in RULES)


def test_runner_feeds_structured_problems_back_first():
    rep = {"problems": [{"path": "units[2]", "id": "SAM 1", "rule": "not-on-land", "message": "stands in water", "fix": "use at: {auto: 'land'}"}]}
    text = runner.problems_first(json.dumps(rep))
    assert text.startswith("PROBLEMS (1)") and "units[2] (SAM 1) [not-on-land] stands in water -> fix: use at: {auto: 'land'}" in text
    assert runner.problems_first("not json") == "" and runner.problems_first(json.dumps({"problems": []})) == ""
    assert "plan" in runner.ENGINE_COMMANDS and "plan" in runner.JSON_COMMANDS
