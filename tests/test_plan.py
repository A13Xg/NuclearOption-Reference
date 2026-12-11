"""The plan (intent.plan), reference positions, structured problems and the local checks of add and set (decFixUpdate E1, E2, E5, E6, E7, E8)."""
import copy
import json
import math
import os

import pytest

from helpers import END, PLAYER, spec_with
from nomlib import plan as plan_mod
from nomlib.compile import SpecError, check_entry, compile_spec

TANK = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "for": "Armour"}
PLAN = [{"id": "Armour", "side": "Primeva", "type": "MBT1", "where": "on the plain north-west of Maris", "why": "a tank to kill"}]


def planned(units=(TANK,), plan=PLAN, request=None):
    s = spec_with(units=[copy.deepcopy(u) for u in units])
    s["intent"] = {"plan": copy.deepcopy(plan), **({"request": request} if request else {})}
    return s


def rules(probs):
    return {getattr(p, "rule", None) for p in probs}


# ---- the plan check -------------------------------------------------------------------------------------------------------------------------
def test_a_clean_plan_checks():
    res = plan_mod.check(planned())
    assert not res["problems"] and not res["warnings"] and res["entries"][0]["where"] == PLAN[0]["where"]


def test_plan_needs_why_and_known_keys_and_warns_without_where():
    bad = [{"id": "A", "side": "Primeva", "type": "MBT9"}, {"id": "B", "side": "Primeva", "type": "MBT1", "why": "x", "loadout": "air"},
           {"id": "C", "side": "Boscali", "type": "Fighter1", "why": "cover", "where": "over Maris", "loadout": "armed"}]
    res = plan_mod.check(planned(plan=bad))
    msgs = [str(p) for p in res["problems"]]
    assert any("MBT9" in m for m in msgs) and any("needs 'why'" in m for m in msgs)
    assert any("aircraft only" in m for m in msgs) and any("pick a role" in m for m in msgs)
    assert "plan-where" in rules(res["warnings"])


def test_why_must_quote_the_request_when_it_is_given():
    res = plan_mod.check(planned(request="I want a tank to kill near Maris"))
    assert not res["warnings"]
    res = plan_mod.check(planned(plan=[dict(PLAN[0], why="armour column")], request="I want a tank to kill near Maris"))
    assert "plan-why" in rules(res["warnings"])


def test_raw_coordinates_are_not_a_where():
    res = plan_mod.check(planned(plan=[dict(PLAN[0], where={"x": 1000, "z": 2000})]))
    assert res["problems"] and "relation" in str(res["problems"][0])


def test_plan_command_checks_without_writing(cli, tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps(planned(plan=[dict(PLAN[0], why="")])))
    r = cli("missionEngine", "plan", "plan_only", "--spec", str(f), "--json")
    assert r.returncode == 1
    out = json.loads(r.stdout)
    assert out["problems"][0]["rule"] == "missing-field" and out["problems"][0]["path"] == "intent.plan[0]" and out["problems"][0]["fix"]
    assert not os.path.exists(os.path.join(os.environ["NO_WORK"], "plan_only"))
    f.write_text(json.dumps(planned()))
    r = cli("missionEngine", "plan", "plan_only", "--spec", str(f))
    assert r.returncode == 0 and "The plan checks" in r.stdout


def test_build_warns_for_units_without_for_and_links_the_rest():
    other = {"kind": "vehicle", "id": "Spare", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -28000, "z": 25000}}}
    r = compile_spec(planned(units=(TANK, other)))
    assert "plan-link" in rules(r["report"]["warnings"])
    assert [u["id"] for u in r["report"]["plan_links"]["Armour"]] == ["Tank"]
    row = next(p for p in r["report"]["placement"] if p["id"] == "Tank")
    assert row["plan"] == "Armour" and row["plan_where"] == PLAN[0]["where"]


def test_build_still_builds_an_entry_missing_where_but_refuses_an_unknown_for():
    r = compile_spec(planned(plan=[{k: v for k, v in PLAN[0].items() if k != "where"}]))
    assert "plan-where" in rules(r["report"]["warnings"])
    with pytest.raises(SpecError) as e:
        compile_spec(planned(units=(dict(TANK, **{"for": "Nobody"}),)))
    assert e.value.problems[0].rule == "unknown-plan-entry"


def test_intent_rows_trace_each_plan_entry():
    from nomlib import intent
    from verification import verify
    s = planned()
    r = compile_spec(s)
    rows = intent.compare(s["intent"], r["mission"], verify(r["mission"]), r["report"])
    assert [(x["item"], x["ok"]) for x in rows] == [("plan.Armour", True)]
    s["intent"]["plan"][0]["count"] = {"min": 2}
    r = compile_spec(s)
    assert not intent.compare(s["intent"], r["mission"], verify(r["mission"]), r["report"])[0]["ok"]


def test_the_brief_draft_says_why_each_threat_is_there():
    import briefing
    s = planned(units=(dict(TANK, type="Linebreaker_SAM"),), plan=[dict(PLAN[0], type="Linebreaker_SAM", why="air defence over the target")])
    m = compile_spec(s)["mission"]
    d = briefing.draft(s, m)
    assert d["_plan"][0]["why"] == "air defence over the target"
    assert briefing.Facts(s, m).plan_of("Tank")["id"] == "Armour"


# ---- reference positions (E2) ---------------------------------------------------------------------------------------------------------------
def placed(spec, uid):
    return next((p["x"], p["z"]) for p in compile_spec(spec)["report"]["placement"] if p["id"] == uid)


def test_from_an_airbase_by_display_name_with_an_absolute_bearing():
    u = {"kind": "vehicle", "id": "V", "type": "MBT1", "faction": "Boscali", "at": {"from": "Maris Airport", "bearing": 90, "km": 3}}
    v = {"kind": "vehicle", "id": "W", "type": "MBT1", "faction": "Boscali", "at": {"from": "Maris Airport", "bearing": 0, "km": 3}}
    s = spec_with(units=[u, v])
    (x1, z1), (x2, z2) = placed(s, "V"), placed(s, "W")
    assert x1 - x2 == pytest.approx(3000, abs=2) and z2 - z1 == pytest.approx(3000, abs=2)   # east, then north


def test_ahead_and_right_follow_the_named_units_heading():
    lead = {"kind": "vehicle", "id": "Lead", "type": "MBT1", "faction": "Boscali", "at": {"x": -30000, "z": 25000}, "heading": 90}
    ahead = {"kind": "vehicle", "id": "Ahead", "type": "MBT1", "faction": "Boscali", "at": {"from": "Lead", "ahead": 2}}
    right = {"kind": "vehicle", "id": "Right", "type": "MBT1", "faction": "Boscali", "at": {"from": "Lead", "right": 1}}
    s = spec_with(units=[lead, ahead, right])
    assert placed(s, "Ahead") == pytest.approx((-28000, 25000), abs=2)    # heading 90: ahead is east
    assert placed(s, "Right") == pytest.approx((-30000, 24000), abs=2)    # and right is south


@pytest.mark.parametrize("at, words", [({"from": "Maris Airport", "ahead": 2}, "heading"), ({"from": "Maris Airport", "bearing": 90, "km": 3000}, "in km"),
                                       ({"from": "Nowhere", "bearing": 90, "km": 3}, "Nowhere")])
def test_reference_positions_explain_their_mistakes(at, words):
    s = spec_with(units=[{"kind": "vehicle", "id": "V", "type": "MBT1", "faction": "Boscali", "at": at}])
    with pytest.raises(SpecError) as e:
        compile_spec(s)
    assert words in str(e.value.problems[0])


def test_auto_avoid_keeps_clear_of_named_units():
    near = {"x": -30000, "z": 25000}
    a = {"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": near}}
    b = {"kind": "vehicle", "id": "B", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": near, "avoid": ["A"], "avoid_m": 1500}}
    s = spec_with(units=[a, b])
    pa, pb = placed(s, "A"), placed(s, "B")
    assert math.dist(pa, pb) >= 1500


# ---- structured problems and the local checks of add and set (E5, E6) ------------------------------------------------------------------------
def test_compile_problems_carry_path_rule_and_fix():
    bad = spec_with(units=[dict(TANK, type="MBT9"), {"kind": "vehicle", "id": "X", "type": "MBT1", "faction": "Primeva", "at": {"x": 0, "z": 0}, "hdg": 3}],
                    events=[{"id": "E", "when": {"seconds": 5}, "do": [{"bogus": 1}]}, END])
    bad["units"][0].pop("for")
    with pytest.raises(SpecError) as e:
        compile_spec(bad)
    d = {p.path: p for p in e.value.problems}
    assert d["units[0]"].rule == "unknown-key" and d["units[0]"].id == "Tank"
    assert d["units[1]"].rule == "unknown-field" and "heading" in str(d["units[1]"])
    assert all(p.fix for p in e.value.problems)
    with pytest.raises(SpecError) as e:   # events are compiled once the units are
        compile_spec(spec_with(events=[{"id": "E", "when": {"seconds": 5}, "do": [{"bogus": 1}]}, END]))
    p = e.value.problems[0]
    assert (p.path, p.rule, p.id) == ("events[0].do[0]", "event-action", "E") and p.fix


def test_build_json_lists_structured_problems(cli, tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps(spec_with(units=[dict(TANK, type="MBT9", **{"for": None})])))
    r = cli("missionEngine", "build", "struct", "--spec", str(f), "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 1 and out["verification_status"] == "CANNOT BUILD"
    assert {"path", "id", "rule", "message", "fix", "bucket"} <= set(out["problems"][0])


def test_add_refuses_only_problems_of_the_entry_itself(cli):
    assert cli("missionEngine", "new", "local", "--pattern", "single_tank", "--force").returncode == 0
    r = cli("missionEngine", "add", "local", "units", '{"kind":"aircraft","id":"F","type":"Fighter1","faction":"Boscali","at":{"x":0,"z":0},"loadout":"armed"}', "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 1 and not out["ok"] and out["problems"][0]["rule"] == "loadout"
    # a reference to a unit that is not there yet is left to build: add accepts it
    r = cli("missionEngine", "add", "local", "units", '{"kind":"vehicle","id":"V","type":"MBT1","faction":"Boscali","at":{"unit":"Later","range":100,"bearing":0}}', "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["ok"] and not out["builds"]
    r = cli("missionEngine", "set", "local", "units.0.type", '"MBT9"')
    assert r.returncode != 0 and "REFUSED" in r.stderr and "MBT9" in r.stderr
    r = cli("missionEngine", "set", "local", "description", '"still fine"', "--json")
    assert json.loads(r.stdout)["ok"]


def test_check_entry_ignores_what_depends_on_the_rest_of_the_spec():
    assert not check_entry("events", {"id": "Kill", "when": {"destroyed": ["Nobody"]}, "do": [{"end": {"result": "Victory"}}]})
    assert rules(check_entry("events", {"id": "Kill", "when": {"destroyed": ["X"]}, "do": [{"bogus": 1}]})) == {"event-action"}
    assert rules(check_entry("player", dict(PLAYER, aircraft=dict(PLAYER["aircraft"], loadout="sead_hook")))) == {"loadout"}


# ---- the default air start (E8) -------------------------------------------------------------------------------------------------------------
def test_default_air_start_is_named_in_placement_and_the_handover(cli, tmp_path):
    s = spec_with(units=[{"kind": "aircraft", "id": "CAP", "type": "Fighter1", "faction": "Primeva", "at": {"x": 0, "z": 20000}, "loadout": "air"}])
    s["player"] = copy.deepcopy(PLAYER)
    s["player"]["aircraft"]["loadout"] = "air"
    assert "CAP" in compile_spec(s)["report"]["default_air_starts"]
    f = tmp_path / "s.json"
    f.write_text(json.dumps(s))
    r = cli("missionEngine", "build", "airstart", "--spec", str(f))
    assert "AIR START DEFAULT: CAP" in r.stdout and "FOR THE HANDOVER: AIR START DEFAULT" in r.stdout
