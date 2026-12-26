"""Intent blocks in specs and the evaluation cases share one format and one comparer."""
import copy
import json

import evaluate
from helpers import build
from nomlib import intent
from nomlib.compile import compile_spec

SAM_STRIKE = {"spec": 1, "name": "sam_strike", "description": "Destroy the SAM truck before the clock runs out", "map": "Terrain1",
              "player": {"faction": "Boscali", "aircraft": {"type": "Fighter1", "at": {"x": -20000, "z": 0}, "alt": 9000, "heading": 90, "speed": 150}},
              "airbases": [{"name": "Maris Airport", "owner": "Boscali"}],
              "units": [{"kind": "vehicle", "id": "SAM Truck", "type": "Truck2-RSAM", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "heading": 90}],
              "events": [{"id": "Destroy the SAM truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "SAM destroyed"}, {"end": {"result": "Victory"}}]},
                         {"id": "Out of time", "when": {"seconds": 600}, "do": [{"end": {"result": "Defeat"}}]}]}


def test_every_case_is_well_formed():
    ids = evaluate.case_ids()
    assert {"midnight_hammer", "night_rescue"} <= set(ids)
    for cid in ids:
        c = evaluate.load_case(cid)
        assert c["request"] and c["expect"] and not intent.check_shape(c["expect"])


def test_worked_example_meets_its_case():
    out = compile_spec(copy.deepcopy(SAM_STRIKE))
    res = evaluate.evaluate(evaluate.load_case("sam_strike"), out["mission"], out["report"])
    assert res["pass"], [r for r in res["rows"] if not r["ok"]]


def test_a_mismatch_is_reported_and_scored():
    case = evaluate.load_case("sam_strike")
    case["expect"]["units"]["Primeva"]["total"] = 3
    res = evaluate.evaluate(case, compile_spec(copy.deepcopy(SAM_STRIKE))["mission"])
    assert not res["pass"] and 0 < res["score"] < 1


def test_unknown_intent_key_is_refused():
    ok, detail = build(dict(SAM_STRIKE, intent={"unitz": {}}))
    assert not ok and "intent" in detail


def test_build_fails_on_intent_mismatch_unless_waived(cli, tmp_path):
    spec = dict(SAM_STRIKE, intent={"units": {"Primeva": {"total": 2}}})
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    r = cli("missionEngine", "build", "intent_a", "--spec", str(p))
    assert r.returncode == 1 and "MISS" in r.stdout
    spec["intent"]["waive"] = {"units.Primeva.total": "the second truck was dropped at the user's request"}
    p.write_text(json.dumps(spec), encoding="utf-8")
    r = cli("missionEngine", "build", "intent_a", "--spec", str(p))
    assert r.returncode == 0 and "WAIV" in r.stdout


def test_evaluate_cli(cli, tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(SAM_STRIKE), encoding="utf-8")
    assert cli("missionEngine", "new", "eval_a", "--spec", str(p), "--force").returncode == 0
    r = cli("evaluate", "sam_strike", "eval_a")
    assert r.returncode == 0 and "score 1.00" in r.stdout
    assert cli("evaluate", "night_rescue", "eval_a").returncode == 1


def test_build_json_holds_every_section(cli, tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps(dict(SAM_STRIKE, intent={"units": {"Primeva": {"total": 1}}})), encoding="utf-8")
    r = cli("missionEngine", "build", "json_a", "--spec", str(p), "--json")
    out = json.loads(r.stdout)
    assert r.returncode == 0 and out["verification_status"] == "PASS" and out["intent_ok"]
    assert {"relies_on", "placement", "routes", "auto_moves"} <= set(out["build"]) and "playability" in out["verification"]


def test_intent_sections_of_the_wrong_shape_are_refused_not_a_crash():   # field test last_stand: actions given as a list crashed build
    ok, detail = build(dict(SAM_STRIKE, intent={"actions": ["SpawnUnit"]}))
    assert not ok and "intent.actions must be an object" in detail


def test_playable_findings_are_waived_one_check_at_a_time():
    from nomlib import intent
    rep = {"playability": [{"check": "threats", "text": "a threat"}, {"check": "feasibility", "text": "too few rounds"}]}
    rows = intent.compare({"playable": True, "waive": {"playable.threats": "by design"}}, {}, rep)
    by = {r["item"]: r for r in rows}
    assert by["playable.threats"]["ok"] and "waived" in by["playable.threats"]
    assert not by["playable.feasibility"]["ok"] and by["playable.turnaround"]["ok"]
    rows = intent.compare({"playable": True, "waive": {"playable": "all accepted"}}, {}, rep)
    assert all(r["ok"] for r in rows)


def test_air_start_means_airborne_not_has_a_player():   # ew_medusa: a ground start at Maris read as an air start
    from verification import verify
    ground = copy.deepcopy(SAM_STRIKE)
    ground["airbases"] = [{"name": "Maris Airport", "owner": "Boscali"}]
    ground["player"]["aircraft"] = {"type": "Fighter1", "at": {"airbase": "Maris Airport", "range": 200, "bearing": 0}, "heading": 90}
    for spec, want in ((ground, False), (SAM_STRIKE, True)):
        mission = compile_spec(copy.deepcopy(spec))["mission"]
        rows = intent.compare({"player": {"air_start": want}}, mission, verify(mission))
        assert [r["ok"] for r in rows if r["item"] == "player.air_start"] == [True]
        rows = intent.compare({"player": {"air_start": not want}}, mission, verify(mission))
        assert [r["ok"] for r in rows if r["item"] == "player.air_start"] == [False]


def test_a_miss_says_the_players_aircraft_is_not_counted():
    from helpers import spec_with
    from nomlib.compile import compile_spec
    from verification import verify
    mission = compile_spec(spec_with(units=[]))["mission"]
    rows = intent.compare({"units": {"Boscali": {"types": {"Fighter1": 1}}}}, mission, verify(mission))
    assert not rows[0]["ok"] and "player's own aircraft is not counted" in rows[0]["got"]


def _pick_at_maris():
    """No player aircraft placed, one side joinable, faction money set, a base to capture and a convoy whose last pace timer outlives the mission."""
    from helpers import spec_with
    s = spec_with(units=[{"kind": "vehicle", "id": "Truck", "type": "Truck2-T", "faction": "Primeva", "pace": "drive", "at": {"auto": "land", "near": {"x": 12000, "z": 25000}},
                          "route": [{"x": 12500, "z": 25500}, {"x": 13000, "z": 26000}]}],
                  airbases=[{"name": "Maris Airport", "owner": "Boscali"}, {"name": "Sandrift Airbase", "owner": "Primeva"}],
                  events=[{"id": "Base", "when": {"captured": ["Sandrift Airbase"]}, "do": [{"end": {"result": "Victory"}}]},
                          {"id": "Clock", "when": {"seconds": 1200}, "do": [{"end": {"result": "Defeat"}}]}],
                  settings={"factions": {"Boscali": {"startingBalance": 100, "preventJoin": False}, "Primeva": {"preventJoin": True, "restrictions": {"aircraft": ["Darkreach"], "weapons": []}}}})
    s["player"] = {"faction": "Boscali"}
    return s


def test_a_player_who_picks_an_aircraft_has_a_side_and_an_end():
    from verification import to_text, verify
    out = compile_spec(_pick_at_maris())
    rep = verify(out["mission"])
    rows = {r["item"]: r for r in intent.compare({"player": {"faction": "Boscali"}, "time_s": {"max": 1300}}, out["mission"], rep)}
    assert rows["player.faction"]["ok"] and rows["time_s"]["ok"], rows
    assert "the player picks one at a spawn" in to_text(rep) and "nobody to fly" not in to_text(rep)


def test_the_economy_and_the_shop_are_relied_on():
    ids = {r["id"] for r in compile_spec(_pick_at_maris())["report"]["relies_on"]}
    assert {"unk.economy", "unk.restrictions-purchase", "unk.player-aircraft-choice", "unk.spawn-points"} <= ids, ids
