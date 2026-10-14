"""Tests for the mission framework (library/, tools/nomlib, tools/nom.py). Run: python tools/test_framework.py   (exit code 1 on any failure).

Checks: the library is consistent (ids resolve, evidence files exist, cards equal a rebuild), the patterns compile and pass the graph analysis, the compiler refuses what
the evidence says fails, the edit operations keep references intact, the graph analysis finds what it should, and the command line works.
"""
import copy
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

import terrain
import validate_mission as vm
from nomlib import cards as cardmod, graph, library
from nomlib.compile import SpecError, compile_spec
from nomlib.ops import Mission, OpError

ROOT = vm.ROOT
passed, failures = 0, []


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(name)
        print("FAIL", name, detail)


def raises(fn, exc, contains=None):
    try:
        fn()
    except exc as e:
        return contains is None or contains in str(e)
    return False


# ---- library consistency ------------------------------------------------------------------------------------------------------------------------
facts, unknowns, comps = library.facts(), library.unknowns(), library.components()
check("facts have unique ids and every evidence file exists", all(f["evidence"] and all(os.path.exists(os.path.join(ROOT, p)) for p in f["evidence"]) for f in facts.values()),
      str([f["id"] for f in facts.values() if not all(os.path.exists(os.path.join(ROOT, p)) for p in f["evidence"])]))
rule_ids = {r["id"] for r in vm._data_init()["rules"]}
check("every rule named by a fact exists in rules.json", all(f.get("rule") in rule_ids for f in facts.values() if f.get("rule")), str([f["rule"] for f in facts.values() if f.get("rule") and f["rule"] not in rule_ids]))
check("every rule named by a relation exists", all(r["rule"] in rule_ids for r in json.load(open(os.path.join(ROOT, "library", "relations.json"), encoding="utf-8"))["relations"]))
bad = [(c["id"], x) for c in comps.values() for x in c["facts"] if x not in facts] + [(c["id"], x) for c in comps.values() for x in c["unknowns"] if x not in unknowns]
check("every fact and unknown a component names exists", not bad, str(bad))
check("every component has the fields a spec author needs", all({"id", "kind", "summary", "status", "params", "compiles_to"} <= set(c) and c["status"] in ("verified", "not tested") for c in comps.values()))
over = json.load(open(os.path.join(ROOT, "library", "overlay.json"), encoding="utf-8"))["entities"]
check("every component an overlay entry names exists", all(x in comps for e in over for x in e["components"]), str([x for e in over for x in e["components"] if x not in comps]))
fresh = cardmod.build()
on_disk = library.cards()
check("the committed entity cards equal a rebuild (run python tools/nomlib/cards.py)", fresh == on_disk, str(set(fresh) ^ set(on_disk) or [k for k in fresh if fresh[k] != on_disk.get(k)][:5]))
check("every objective and outcome Type of the schema has a card", all(f"objective.{t}" in on_disk for t in ("None", "WaitSeconds", "DestroyUnits", "CaptureAirbase", "ReachWaypoints", "CompleteOtherObjective", "DialogueBox", "ReachUnits", "CrashAircraft", "SpotUnit", "SuccessfulSortie"))
      and all(f"outcome.{t}" in on_disk for t in ("StartObjective", "StopOrCompleteObjective", "ShowMessage", "GiveScore", "SpawnUnit", "RemoveUnit", "RevealUnit", "EndGame", "ModifyAirbase", "ModifyEnvironment", "ModifyFaction")))
check("a card lists the fields of its schema (DestroyUnits has targetUnits)", "targetUnits" in [f["name"] for f in on_disk["objective.DestroyUnits"]["fields"]])

# ---- patterns ---------------------------------------------------------------------------------------------------------------------------------------
for name, spec in library.patterns().items():
    try:
        r = compile_spec(copy.deepcopy(spec))
        g = graph.analyze(r["mission"])
        check(f"pattern {name} compiles and has no graph problem", r["report"]["validator"]["ok"] and not g["problems"], str(g["problems"]))
        check(f"pattern {name} has no vehicle on rough ground (a tank on 37 to 43 m of relief was lost or never moved)", not any("rough ground" in w for w in r["report"]["warnings"]), str([w for w in r["report"]["warnings"] if "rough" in w]))
        check(f"pattern {name} gives no AI aircraft a known eject case (compile would refuse it) and has no warning about a player needing an aircraft", not any("needs a player aircraft" in w for w in r["report"]["warnings"]))
        r2 = compile_spec(copy.deepcopy(spec))
        check(f"pattern {name} compiles to the same mission twice", r["mission"] == r2["mission"])
    except SpecError as e:
        check(f"pattern {name} compiles", False, str(e))

# ---- compiler semantics -------------------------------------------------------------------------------------------------------------------------------
base = {"name": "t", "map": "Terrain1", "player": {"faction": "Boscali", "aircraft": {"type": "Fighter1", "at": {"x": -20000, "z": 0}, "alt": 9000}},
        "units": [{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}},
                  {"kind": "vehicle", "id": "B", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}, "index": 1}}],
        "events": [{"id": "Go", "when": {"start": True}, "do": [{"message": "hi"}]}]}


def spec(**kw):
    s = copy.deepcopy(base)
    s.update(kw)
    return s


def problems(s):
    try:
        compile_spec(s)
        return []
    except SpecError as e:
        return e.problems


def has(ps, text):
    return any(text in p for p in ps)


import maps as _maps
check("maps.canonical resolves keys, display names, aliases (any case) and MapKey dicts; unknown names give None and resolve raises", _maps.canonical("Terrain1") == _maps.canonical("heartland") == _maps.canonical({"Type": "None", "Path": ""}) == "Terrain1" and _maps.canonical("Ignus") == _maps.canonical("IGNUS ARCHIPELAGO") == _maps.canonical({"Type": "GameWorldPrefab", "Path": "Terrain_naval"}) == "Terrain_naval" and _maps.canonical("Atlantis") is None and _maps.canonical({"Type": "GameWorldPrefab", "Path": "Atlantis"}) is None and _maps.canonical(None) is None and raises(lambda: _maps.resolve("Atlantis"), ValueError, "Terrain_naval"))
_ig = compile_spec(spec(map="Ignus", units=[]))["mission"]
check("a spec may name its map by display name or alias; the mission carries the canonical MapKey", _ig["MapKey"]["Path"] == "Terrain_naval" and compile_spec(spec(map="Heartland"))["mission"]["MapKey"]["Path"] == "Terrain1", _ig["MapKey"]["Path"])
check("an unknown map in a spec lists the valid maps with their display names", any("Terrain_naval (Ignus Archipelago)" in x for x in problems(spec(map="Atlantis"))), str(problems(spec(map="Atlantis"))))
import glob as _glob
_tables = []
for _f in _glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "**", "*.py"), recursive=True):
    _b = os.path.basename(_f)
    if _b.startswith(("gen_session", "test_")) or _b == "maps.py":
        continue
    for _n, _line in enumerate(open(_f, encoding="utf-8"), 1):
        if re.search(r"""["']Terrain1["'][^
]*["']Terrain_naval["']|["']Terrain_naval["'][^
]*["']Terrain1["']""", _line):
            _tables.append(f"{_b}:{_n}")
check("no tool keeps its own table of the two maps (tools/maps.py and world/maps.json are the one place)", not _tables, str(_tables))
check("a minimal spec compiles", compile_spec(spec())["report"]["validator"]["ok"])
_real_validate = vm.validate
def _rule_error_only(m):  # a validator that fails only because a rule raised
    r = _real_validate(m)
    r["ok"] = False
    r["rule_errors"] = [{"id": "boom-rule", "error": "KeyError: 'x'"}]
    return r
vm.validate = _rule_error_only
try:
    _msg = []
    try:
        compile_spec(spec())
    except SpecError as e:
        _msg = e.problems if hasattr(e, "problems") else list(e.args[0])
finally:
    vm.validate = _real_validate
check("a validator that failed because a rule raised gives a SpecError that names the rule and the error", any("boom-rule" in str(x) and "KeyError" in str(x) for x in _msg), str(_msg))
check("an unknown parameter is refused with the parameter list", has(problems(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"x": 0, "z": 0}, "colour": 1}])), "unknown parameter 'colour'"))
check("a wrong unit key is refused with a suggestion", has(problems(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT2", "faction": "Primeva", "at": {"auto": "land"}}])), "MBT1"))
check("a ship key as a vehicle is refused", has(problems(spec(units=[{"kind": "vehicle", "id": "A", "type": "Destroyer1", "faction": "Primeva", "at": {"auto": "land"}}])), "not a vehicle key"))
check("a duplicate id is refused", has(problems(spec(units=[base["units"][0], dict(base["units"][0])])), "used twice"))
check("a vehicle over water is refused", has(problems(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"x": 500, "z": 500}}])), "not inland enough"))
check("an event naming an unknown unit is refused", has(problems(spec(events=[{"id": "E", "when": {"seconds": 5}, "do": [{"spawn": ["Nope"]}]}])), "not a unit or group id"))
check("an event with two triggers is refused", has(problems(spec(events=[{"id": "E", "when": {"seconds": 5, "start": True}, "do": []}])), "exactly one trigger"))
check("an 'after' cycle is refused", has(problems(spec(events=[{"id": "E", "after": "F", "when": {"seconds": 5}, "do": []}, {"id": "F", "after": "E", "when": {"seconds": 5}, "do": []}])), "cycle"))
check("a destroy trigger on a unit spawned later needs no 'after' (session 9: it waited for the unit)", compile_spec(spec(events=[
    {"id": "S", "when": {"seconds": 10}, "do": [{"spawn": ["A"]}]}, {"id": "D", "when": {"destroyed": ["A"]}, "do": []}]))["report"]["validator"]["ok"])
r = compile_spec(spec(events=[{"id": "S", "when": {"seconds": 10}, "do": [{"spawn": ["A"]}]}, {"id": "D", "after": "S", "when": {"destroyed": ["A"]}, "do": [{"end": {"result": "Victory"}}]}]))
m = r["mission"]
check("a spawned unit is named in a SpawnUnit outcome (held back)", any(o["Type"] == "SpawnUnit" and o["UnitsToSpawn"] == ["A"] for o in m["outcomes"]))
check("an 'after' event is started by its parent's completion, not by Mission Start", "D" not in next(o for o in m["outcomes"] if o["UniqueName"] == "Mission Start.activate")["objectivesToStart"]
      and "D" in next(o for o in m["outcomes"] if o["UniqueName"] == "S.activate")["objectivesToStart"])
check("start-event actions are outcomes of Mission Start", any("Go.1" in o["Outcomes"] for o in compile_spec(spec())["mission"]["objectives"] if o["UniqueName"] == "Mission Start"))
g = graph.analyze(m)
check("the graph timeline puts the 10 s timer's spawn at 10 s", any(u["unit"] == "A" and u["at"] == 10.0 for u in g["units"]), str(g["units"]))
mv = compile_spec(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "hold": False,
                               "route": [{"x": -29500, "z": 25000}]}]))["mission"]
check("compiled waypoints carry the editor's label", mv["vehicles"][0]["waypoints"][0]["objective"] == "Unit Spawn" and mv["vehicles"][0]["holdPosition"] is False)
conv = compile_spec(spec(units=[{"kind": "convoy", "id": "C", "type": "MBT1", "faction": "Primeva", "count": 3, "route": [{"x": -29000, "z": 25000}, {"x": -28500, "z": 25000}]}]))["mission"]
check("a convoy has one vehicle per count, all moving", len(conv["vehicles"]) == 3 and all(not v["holdPosition"] and v["waypoints"] for v in conv["vehicles"]))
fm = compile_spec(spec(units=[{"kind": "formation", "id": "F", "type": "Fighter1", "faction": "Boscali", "count": 2, "at": {"x": 0, "z": 0}, "alt": 2000, "loadout": "armed"}],
                       airbases=[{"name": "Maris Airport", "owner": "Boscali"}]))["mission"]
check("a formation has distinct altitudes and the armed loadout of the registry", len({a["globalPosition"]["y"] for a in fm["aircraft"] if a["UniqueName"].startswith("F_")}) == 2)
check("the Ignus map compiles with a native airbase", compile_spec({"name": "ig", "map": "Terrain_naval", "airbases": [{"name": "City Airport", "owner": "Boscali"}], "units": [], "events": []})["report"]["validator"]["ok"])

# ---- compiler: malformed input is a message, never a traceback (review 13, T06) ----------------------------------------------------------------------------
def safe_problems(s):
    """problems of a spec; 'CRASH ...' when compile_spec raised anything but SpecError."""
    try:
        compile_spec(s)
        return []
    except SpecError as e:
        return e.problems
    except Exception as e:  # the point of these tests
        return [f"CRASH {type(e).__name__}: {e}"]


_tank = {"kind": "vehicle", "id": "T", "type": "MBT1", "faction": "Primeva"}
_malformed = {
    "spec is a list": [1, 2], "spec is a string": "x", "spec is null": None,
    "units is null": spec(units=None), "settings is a list": spec(settings=[1]), "player is a string": spec(player="x"),
    "airbases entries are numbers": spec(airbases=[1]), "events is null": spec(events=None),
    "do is a string": spec(events=[{"id": "E", "when": {"seconds": 1}, "do": "x"}]), "do entries are numbers": spec(events=[{"id": "E", "when": {"seconds": 1}, "do": [1]}]),
    "end delay is a string": spec(events=[{"id": "E", "when": {"seconds": 1}, "do": [{"end": {"delay": "x"}}]}]),
    "after is a list": spec(events=[{"id": "E", "after": ["x"], "when": {"seconds": 1}, "do": []}]),
    "auto.near names an unknown unit": spec(units=[dict(_tank, at={"auto": "land", "near": {"unit": "nope"}})]),
    "auto.near is a bad grid reference": spec(units=[dict(_tank, at={"auto": "land", "near": "zz"})]),
}
for _label, _s in _malformed.items():
    _ps = safe_problems(_s)
    check(f"malformed spec ({_label}) gives a problem message, not a traceback", _ps and not any(p.startswith("CRASH") for p in _ps), str(_ps))
check("auto.near that names an unknown unit says which unit", has(safe_problems(_malformed["auto.near names an unknown unit"]), "nope"))
check("a spec that is not an object says so", has(safe_problems([1, 2]), "must be an object"))

# ---- compiler: warnings for verified traps (review 13, T06) ------------------------------------------------------------------------------------------
def warns(s):
    return compile_spec(s)["report"]["warnings"]


def notes(s):
    return compile_spec(s)["report"]["notes"]


_two_starts = spec(events=[{"id": "E", "when": {"seconds": 5}, "do": [{"start": ["F"]}]}, {"id": "F", "when": {"seconds": 9}, "do": []}])
check("starting an event that Mission Start already starts is a note that says it does nothing (fact obj.double-start), not an 'unknown' warning",
      any("does nothing" in n and "F" in n for n in notes(_two_starts)) and not any("not known" in w for w in warns(_two_starts)), str(notes(_two_starts)))
_dormant = spec(events=[{"id": "Kick", "when": {"seconds": 1}, "do": [{"start": ["Later"]}]},
                        {"id": "Later", "dormant": True, "when": {"seconds": 5}, "do": [{"end": {}}]}])
_dormant_compiled = compile_spec(_dormant)
check("a dormant event waits for an explicit start action", next(t for t in graph.analyze(_dormant_compiled["mission"])["timeline"] if t["objective"] == "Later")["starts_at"] == 1.0)
check("dormant requires a boolean", has(safe_problems(spec(events=[{"id": "E", "dormant": "yes", "when": {"seconds": 1}, "do": []}])), "dormant must be a boolean"))
check("a sortie with the default minimum score warns that it completes at the start", has(warns(spec(events=[{"id": "So", "when": {"sortie": {}}, "do": []}])), "minimum_score"))
check("a sortie with a positive minimum score does not warn about the minimum", not has(warns(spec(events=[{"id": "So", "when": {"sortie": {"minimum_score": 0.1}}, "do": []}])), "minimum_score"))
for _t, _w in (("reached", [{"x": 0, "z": 0, "alt": 1000}]), ("sortie", {"minimum_score": 1}), ("crash", True), ("spot", ["A"]), ("dialogue", {"title": "t", "body": "b"}), ("near_units", {"units": ["A"]})):
    _ev = spec(events=[{"id": "P", "for": "Primeva", "when": {_t: _w}, "do": []}])
    check(f"a '{_t}' event for Primeva with a Boscali player warns that only a Primeva player can complete it", has(warns(_ev), "Primeva player") or has(warns(_ev), "the player flies for Boscali"), str(warns(_ev)))
    _ok = spec(events=[{"id": "P", "for": "Boscali", "when": {_t: _w}, "do": []}])
    check(f"a '{_t}' event for the player's own faction has no faction warning", not has(warns(_ok), "player flies for"), str(warns(_ok)))
    _noplayer = spec(player={"faction": "Boscali"}, airbases=[{"name": "Maris Airport", "owner": "Primeva"}], events=[{"id": "P", "when": {_t: _w}, "do": []}])
    try:
        _wn = warns(_noplayer)
    except SpecError as e:
        _wn = e.problems
    check(f"a '{_t}' event with no player aircraft and no airbase of its faction is reported", has(_wn, "player aircraft"), str(_wn))
_twice = spec(events=[{"id": "S1", "when": {"seconds": 5}, "do": [{"spawn": ["A"]}]}, {"id": "S2", "when": {"seconds": 9}, "do": [{"spawn": ["A"]}]}])
check("a unit that two events spawn is reported with both events", has(warns(_twice), "A") and any("S1" in w and "S2" in w for w in warns(_twice)), str(warns(_twice)))
_jets = lambda ab: spec(player={"faction": "Boscali"}, airbases=ab, units=[{"kind": "formation", "id": "F", "type": "Fighter1", "faction": "Primeva", "count": 1, "at": {"x": 30000, "z": 0}, "alt": 2000, "loadout": "armed"}], events=[])
_jps = safe_problems(_jets([{"name": "K92 Highway Strip", "owner": "Primeva"}]))
check("a Fighter1 whose faction owns only K92 Highway Strip is refused with the unit, the airbase and the rule's reason (destroyed at about 19 s in every run)", has(_jps, "F_1: Fighter1 at K92 Highway Strip") and has(_jps, "destroyed about 19 s"), str(_jps))
check("the same Fighter1 compiles when its faction also owns Maris Airport", compile_spec(_jets([{"name": "K92 Highway Strip", "owner": "Primeva"}, {"name": "Maris Airport", "owner": "Primeva"}]))["report"]["validator"]["ok"])
_ng = spec(player={"faction": "Boscali"}, units=[], events=[{"id": "R", "when": {"reached": [{"x": 0, "z": 0, "alt": 1000}]}, "do": []}])
check("compile_spec runs the graph analysis: a reached event that nothing can complete is refused", has(safe_problems(_ng), "needs a player aircraft"), str(safe_problems(_ng)))
check("compile_spec reports the graph's notes", isinstance(compile_spec(spec())["report"].get("graph_notes"), list))

# ---- graph analysis ----------------------------------------------------------------------------------------------------------------------------------
gm = copy.deepcopy(m)
gm["objectives"].append({"Type": "WaitSeconds", "UniqueName": "Orphan", "Faction": "Boscali", "DisplayName": "Orphan", "Hidden": False, "Outcomes": ["Lonely"], "seconds": 5.0})
gm["outcomes"].append({"Type": "SpawnUnit", "UniqueName": "Lonely", "UnitsToSpawn": ["B"]})
gg = graph.analyze(gm)
check("an objective nothing starts is reported", any("'Orphan' is never started" in p for p in gg["problems"]))
check("a unit held back by an outcome that can never fire is reported", any("'B'" in p and "never appears" in p for p in gg["problems"]), str(gg["problems"]))
# review 13, T09
import mission_builder as mb
_gt = mb.new_mission("graph fixture")
_gt["objectives"][0]["Outcomes"] = ["start both"]
_gt["outcomes"].append(mb.start_objective("start both", ["Early", "Late"]))
_gt["objectives"] += [mb.wait_seconds("Late", "Boscali", 30), mb.wait_seconds("Early", "Boscali", 5)]
_times = [t["fires_at"] for t in graph.analyze(_gt)["timeline"]]
check("the graph timeline is in time order (it was in depth-first order: 0, 30, 5)", _times == sorted(_times), str(_times))
_gc = copy.deepcopy(_gt)
_gc["objectives"].append(mb.complete_other("Both", "Boscali", ["Early", "Late"], ["End"], order="CompleteAll"))
_gc["outcomes"].append(mb.end_game("End", True))
_gc["outcomes"][0]["objectivesToStart"].append("Both")
check("CompleteOtherObjective all fires with the last timed target", next(t for t in graph.analyze(_gc)["timeline"] if t["objective"] == "Both")["fires_at"] == 30.0)
_gc["objectives"][-1]["completeOrder"] = "CompleteAny"
check("CompleteOtherObjective any fires with the first timed target", next(t for t in graph.analyze(_gc)["timeline"] if t["objective"] == "Both")["fires_at"] == 5.0)
_gc["objectives"][-1]["completeOrder"] = "CompleteSome"
check("CompleteOtherObjective some uses the completion percentage", next(t for t in graph.analyze(_gc)["timeline"] if t["objective"] == "Both")["fires_at"] == 5.0)
check("the timeline rows carry no 'time_basis' (it was always 'measured') and the text no '[time assumed]'", all("time_basis" not in t for t in graph.analyze(_gt)["timeline"]) and "[time assumed]" not in graph.to_text(graph.analyze(_gt)))
# TODO O29: intervals instead of exact-or-unknown, certainty, a ceiling on units, a conditional end
_row = lambda g, n: next(t for t in g["timeline"] if t["objective"] == n)
_g1 = graph.analyze(_gc)
_gc["objectives"][-1]["completeOrder"] = "CompleteAll"
_g1 = graph.analyze(_gc)
check("timer chains have exact intervals and are certain: Early 5, Late 30, Both(all) 30", _row(_g1, "Early")["fires_between"] == [5.0, 5.0] and _row(_g1, "Late")["fires_between"] == [30.0, 30.0] and _row(_g1, "Both")["fires_between"] == [30.0, 30.0] and all(_row(_g1, n)["certain"] for n in ("Early", "Late", "Both")), str([_row(_g1, n) for n in ("Early", "Late", "Both")]))
_ge = mb.new_mission("event fixture")
_ge["objectives"][0]["Outcomes"] = ["go"]
_ge["outcomes"].append(mb.start_objective("go", ["Kill", "Quick"]))
_ge["objectives"] += [mb.destroy_units("Kill", "Boscali", ["T"], ["after"]), mb.wait_seconds("Quick", "Boscali", 5), mb.wait_seconds("After", "Boscali", 10)]
_ge["outcomes"] += [mb.start_objective("after", ["After"])]
_ge["objectives"][-1]["Outcomes"] = ["finish"]
_ge["outcomes"].append(mb.end_game("finish", True))
_g2 = graph.analyze(_ge)
check("an objective that waits for an event has a lower bound and no upper bound, and is not certain", _row(_g2, "Kill")["fires_between"] == [0.0, None] and _row(_g2, "Kill")["certain"] is False, str(_row(_g2, "Kill")))
check("a timer started by an event keeps its seconds in the lower bound: After starts 0.. and fires 10..", _row(_g2, "After")["starts_between"] == [0.0, None] and _row(_g2, "After")["fires_between"] == [10.0, None] and _row(_g2, "After")["certain"] is False, str(_row(_g2, "After")))
check("an EndGame that only an event path reaches is noted as one that may never end the mission", any("ends only if 'After'" in n for n in _g2["notes"]), str(_g2["notes"]))
_ge2 = copy.deepcopy(_ge)
_ge2["objectives"][_ge2["objectives"].index(next(o for o in _ge2["objectives"] if o["UniqueName"] == "Quick"))]["Outcomes"] = ["finish"]
check("an EndGame that a timer path also reaches has no conditional-end note", not any("ends only if" in n for n in graph.analyze(_ge2)["notes"]), str(graph.analyze(_ge2)["notes"]))
_gm = copy.deepcopy(_ge)
_gm["objectives"].append(mb.complete_other("Mixed", "Boscali", ["Quick", "Kill"], ["finish"], order="CompleteAll"))
next(o for o in _gm["outcomes"] if o["UniqueName"] == "go")["objectivesToStart"].append("Mixed")
check("CompleteAll of a timer and an event: lower bound is the later lower bound, no upper bound", _row(graph.analyze(_gm), "Mixed")["fires_between"] == [5.0, None], str(_row(graph.analyze(_gm), "Mixed")))
_gm["objectives"][-1]["completeOrder"] = "CompleteAny"
check("CompleteAny of a timer and an event: fires between the timer's lower bound and the timer's time", _row(graph.analyze(_gm), "Mixed")["fires_between"] == [0.0, 5.0], str(_row(graph.analyze(_gm), "Mixed")))
_uc = graph.analyze(gm)["unit_counts"]
check("unit_counts: a ceiling that adds the units spawned at a known and at an unknown time to those at the start", _uc["max_simultaneous"] == _uc["at_start"] + _uc["spawned_at_known_time"] + _uc["spawned_at_unknown_time"] and sum(_uc["max_simultaneous_by_faction"].values()) == _uc["max_simultaneous"] and "RemoveUnit" in _uc["ignores"], str(_uc))
check("graph text shows an interval and (conditional) for an event objective and the unit ceiling", "0..?" in graph.to_text(_g2) and "(conditional)" in graph.to_text(_g2) and "AT MOST" in graph.to_text(_g2))

# the game's own missions carry hidden DestroyUnits objectives that nothing starts and that have no outcomes (18 of 19 never-started objectives in its JsonVersion 6 missions)
_gh = mb.new_mission("hidden fixture")
_gh["objectives"].append(mb.destroy_units("Ground targets", "Boscali", ["T"], []))
_gh["objectives"][-1]["Hidden"] = True
_gh["objectives"][0]["Outcomes"] = []
_gh1 = graph.analyze(_gh)
check("a hidden objective with no outcomes that nothing starts is a note (the game's own missions have them), not a problem", not any("Ground targets" in p for p in _gh1["problems"]) and any("Ground targets" in n and "hidden" in n for n in _gh1["notes"]), str(_gh1["problems"]) + str(_gh1["notes"]))
_gh["objectives"][-1]["Hidden"] = False
check("the same objective not hidden is still a problem", any("Ground targets" in p and "never started" in p for p in graph.analyze(_gh)["problems"]))
_gh["objectives"][-1]["Hidden"] = True
_gh["objectives"][-1]["Outcomes"] = ["end"]
_gh["outcomes"].append(mb.end_game("end", True))
check("a hidden objective that has outcomes and is never started is still a problem (they never fire)", any("Ground targets" in p for p in graph.analyze(_gh)["problems"]))
_gd = copy.deepcopy(gm)
_gd["objectives"].append(mb.destroy_units("Kill B", "Boscali", ["B"], ["Win"]))
_gd["outcomes"].append(mb.end_game("Win", True))
_gd["objectives"][0]["Outcomes"].append("Go kill")
_gd["outcomes"].append(mb.start_objective("Go kill", ["Kill B"]))
check("a DestroyUnits whose only target is never spawned is reported as one that never completes", any("Kill B" in p and "never" in p and "DestroyUnits" in p for p in graph.analyze(_gd)["problems"]), str(graph.analyze(_gd)["problems"]))
_gq = mb.new_mission("quote fixture")
_gq["objectives"].append(mb.wait_seconds('say "hi"', "Boscali", 1))
check("DOT labels escape double quotes", 'say \\"hi\\"' in graph.to_dot(graph.analyze(_gq)), graph.to_dot(graph.analyze(_gq))[:300])
_gj = mb.new_mission("joinable fixture")
_gj["objectives"][0]["Outcomes"] = ["go"]
_gj["outcomes"].append(mb.start_objective("go", ["R"]))
_gj["objectives"].append(mb.reach_waypoints("R", "Boscali", [(0, 100, 0)]))
_gj["airbases"] = [mb.airbase_entry("Maris Airport", "Boscali")]
check("an airbase of a faction that can join gives the player a place to spawn (no graph problem)", not any("needs a player aircraft" in p for p in graph.analyze(_gj)["problems"]))
for _f in _gj["factions"]:
    _f["preventJoin"] = True
check("an airbase of a faction nobody can join does not (the old check accepted any airbases entry)", any("needs a player aircraft" in p for p in graph.analyze(_gj)["problems"]), str(graph.analyze(_gj)["problems"]))
_gf = mb.new_mission("faction fixture")
_gf["aircraft"].append(mb.aircraft_unit("Fighter1", "Player", 0, 3000, 0, mb.loadout_for("Fighter1", True), player=True, faction="Boscali"))
_gf["objectives"][0]["Outcomes"] = ["go"]
_gf["outcomes"].append(mb.start_objective("go", ["R"]))
_gf["objectives"].append(mb.reach_waypoints("R", "Primeva", [(0, 100, 0)]))
check("a player objective for the faction no player flies for, with no airbase of it, is noted", any("'R'" in n and "Primeva" in n for n in graph.analyze(_gf)["notes"]), str(graph.analyze(_gf)["notes"]))
_gf["objectives"][1]["Faction"] = "Boscali"
check("a player objective for the player's own faction has no such note", not any("only a player of" in n for n in graph.analyze(_gf)["notes"]))
check("the graph reports no problem for a clean compiled mission", not graph.analyze(compile_spec(spec())["mission"])["problems"])

# ---- edit operations -------------------------------------------------------------------------------------------------------------------------------------
ap = compile_spec(library.patterns()["assault_phases"])["mission"]
e = Mission(copy.deepcopy(ap))
n = e.rename("objectives", "ConvoyDown", "Convoy gone")
check("rename updates every reference", n >= 2 and not e.dangling() and "Convoy gone" in e.names("objectives"), str(e.dangling()))
check("rename onto an existing name is refused", raises(lambda: e.rename("objectives", "Wave", "Win"), OpError, "already has"))
check("remove refuses while something refers to the object, cascade drops the names", raises(lambda: e.remove("objectives", "Taken"), OpError, "is named by") and e.remove("objectives", "Taken", cascade=True) >= 1 and not e.dangling())
cl = e.clone("vehicles", "Defender1", 2, dx=30)
check("clone adds numbered copies shifted by dx", cl == ["Defender1_1", "Defender1_2"] and abs(e.get("vehicles", "Defender1_2")["globalPosition"]["x"] - e.get("vehicles", "Defender1")["globalPosition"]["x"] - 60) < 1e-6)
x0 = e.get("vehicles", "Defender1")["globalPosition"]["x"]
e.move({"kind": "vehicles", "name": "Defender1"}, dx=100)
check("move shifts the selected units", abs(e.get("vehicles", "Defender1")["globalPosition"]["x"] - x0 - 100) < 1e-6)
check("set_loadout validates the length and keys", raises(lambda: e.set_loadout({"kind": "aircraft", "name": "Reinforcement_1"}, ["x"]), OpError, "stations") and e.set_loadout({"kind": "aircraft", "name": "Reinforcement_1"}, "empty") == 1)
check("a ship key in the loadout is refused", raises(lambda: e.set_loadout({"kind": "aircraft", "name": "Reinforcement_1"}, ["", "", "", "Nope"]), OpError, "not mounts"))
f2 = Mission(copy.deepcopy(ap))
f2.set_faction({"kind": "objectives", "name": "Wave"}, "Boscali")
check("set_faction on an objective writes Faction (not a lowercase faction beside it)", f2.get("objectives", "Wave")["Faction"] == "Boscali" and "faction" not in f2.get("objectives", "Wave"))
f2.set_faction({"kind": "vehicles", "name": "Defender1"}, "Neutral")
check("set_faction Neutral writes the editor's empty faction on a unit", f2.get("vehicles", "Defender1")["faction"] == "")
check("set_faction refuses a value that is not a faction, changing nothing", raises(lambda: f2.set_faction({"kind": "vehicles", "name": "Defender2"}, "Prime"), OpError, "Boscali") and f2.get("vehicles", "Defender2")["faction"] == "Primeva")
check("set_faction refuses outcomes, scenery and a Neutral objective", raises(lambda: f2.set_faction({"kind": "outcomes"}, "Boscali"), OpError, "no faction") and raises(lambda: f2.set_faction({"kind": "objectives", "name": "Wave"}, "Neutral"), OpError, "Boscali or Primeva"))
f3 = Mission(copy.deepcopy(ap))
check("rename refuses a name the game's editor would not write (empty, slash, over 60 characters)", all(raises(lambda n=n: f3.rename("vehicles", "Defender1", n), OpError, "name") for n in ("", "a/b", "x" * 61)))
check("rename refuses a name that another unit list already uses", raises(lambda: f3.rename("vehicles", "Defender1", "Player"), OpError, "already used"))
check("rename refuses Mission Start in either direction", raises(lambda: f3.rename("objectives", "Wave", "Mission Start"), OpError, "Mission Start") and raises(lambda: f3.rename("objectives", "Mission Start", "Begin"), OpError, "Mission Start"))
check("rename still renames a unit to a free name with a space", f3.rename("vehicles", "Defender1", "Lead tank") >= 0 and "Lead tank" in f3.names("vehicles"))

t = Mission(copy.deepcopy(ap))
p0 = t.get("vehicles", "Defender1")["globalPosition"]["x"]
t.translate_all(500, -250)
check("translate_all moves units, airbase points and waypoints", abs(t.get("vehicles", "Defender1")["globalPosition"]["x"] - p0 - 500) < 1e-6)
chk = e.check()
check("check() reports only findings that are new compared with the file as loaded", isinstance(chk["new"], list) and chk["ok"])
bad_m = Mission(copy.deepcopy(ap))
bad_m.data["objectives"][1]["Outcomes"].append("NoSuchOutcome")
check("dangling() finds a name no list holds", any(d["name"] == "NoSuchOutcome" for d in bad_m.dangling()))
with tempfile.TemporaryDirectory() as tmp:
    pth = os.path.join(tmp, "a.json")
    Mission(copy.deepcopy(ap)).save(pth)
    check("save refuses to replace another file unless forced", raises(lambda: Mission(copy.deepcopy(ap)).save(pth), OpError, "exists") and Mission(copy.deepcopy(ap)).save(pth, force=True))

# ---- command line -------------------------------------------------------------------------------------------------------------------------------------------
def run(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "nom.py")] + list(args), capture_output=True, cwd=ROOT)


with tempfile.TemporaryDirectory() as tmp:
    p = run("list", "patterns")
    check("nom list patterns names the patterns", p.returncode == 0 and b"assault_phases" in p.stdout)
    p = run("search", "assault_phases")
    check("nom text search includes patterns", p.returncode == 0 and b"pattern" in p.stdout and b"assault_phases" in p.stdout)
    p = run("search", "ai-aircraft-only-refusing-airbase")
    check("nom text search includes rules", p.returncode == 0 and b"rule" in p.stdout and b"ai-aircraft-only-refusing-airbase" in p.stdout)
    p = run("show", "objective.ReachWaypoints")
    check("nom show prints a card with its facts", p.returncode == 0 and b"obj.reachwaypoints" in p.stdout)
    p = run("show", "nonsense")
    check("nom show of an unknown id fails with suggestions", p.returncode != 0 and b"Did you mean" in p.stderr)
    out_path = os.path.join(tmp, "m.json")
    p = run("compile", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "-o", out_path)
    check("nom compile writes a mission", p.returncode == 0 and os.path.exists(out_path), p.stderr.decode("utf-8", "replace"))
    p = run("check", out_path)
    check("nom check passes a compiled mission", p.returncode == 0, p.stdout.decode("utf-8", "replace"))
    p = run("graph", out_path, "--json")
    check("nom graph --json is JSON", p.returncode == 0 and "timeline" in json.loads(p.stdout))
    p = run("ops", out_path, "rename", "vehicles", "Tank", "Lead", "-o", os.path.join(tmp, "m2.json"))
    check("nom ops rename writes the changed mission", p.returncode == 0 and os.path.exists(os.path.join(tmp, "m2.json")), p.stderr.decode("utf-8", "replace"))
    p = run("ops", out_path, "rename", "vehicles", "Nope", "X")
    check("nom ops reports an impossible edit without a traceback", p.returncode != 0 and b"Traceback" not in p.stderr)
    p = run("sweep", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "--vary", "units.0.heading=0;90", "-o", os.path.join(tmp, "sw"))
    check("nom sweep writes one mission per value and an index", p.returncode == 0 and len([f for f in os.listdir(os.path.join(tmp, "sw")) if f.endswith(".json")]) == 3)
    bad_spec = os.path.join(tmp, "bad.json")
    json.dump(spec(units=[{"kind": "vehicle", "id": "A", "type": "Nope", "faction": "Primeva", "at": {"auto": "land"}}]), open(bad_spec, "w"))
    p = run("compile", bad_spec, "-o", os.path.join(tmp, "x.json"))
    check("nom compile of a bad spec lists the problems and writes nothing", p.returncode != 0 and not os.path.exists(os.path.join(tmp, "x.json")) and b"not a vehicle key" in p.stdout)

# ---- the graph says when the player's only start is a place that was never tested (GPT-Audit A18) -------------------------------------------------------------------
_np = spec(player=None); _np.pop("player")
_np["airbases"] = [{"name": "Sandrift Airbase", "owner": "Boscali"}]
_pn = [n for n in compile_spec(_np)["report"]["graph_notes"] if "unk.spawn-points" in n]
_mn = copy.deepcopy(_np); _mn["airbases"] = [{"name": "Maris Airport", "owner": "Boscali"}]
check("a spec whose player can only spawn at an untested airbase gets a graph note naming unk.spawn-points; Maris Airport and a player aircraft do not",
      len(_pn) == 1 and not [n for n in compile_spec(_mn)["report"]["graph_notes"] if "unk.spawn-points" in n] and not [n for n in compile_spec(spec())["report"]["graph_notes"] if "unk.spawn-points" in n], str(_pn))

# ---- an authored building on top of a built-in one is a second building (TODO O25) -------------------------------------------------------------------------------------
from nomlib import builtins as _bi
_b0 = _bi.load()["maps"]["Terrain1"]["buildings"][0]
_bm = compile_spec(spec())["mission"]
_unit_b = lambda n, t, x, z: {"type": t, "faction": "", "UniqueName": n, "globalPosition": {"x": x, "y": _b0["position"]["y"], "z": z}, "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0}}
_bm["buildings"] = [_unit_b("Dup", _b0["type"], _b0["position"]["x"] + 1.0, _b0["position"]["z"]), _unit_b("OtherType", "no_such_type", _b0["position"]["x"], _b0["position"]["z"]), _unit_b("Far", _b0["type"], _b0["position"]["x"] + 400.0, _b0["position"]["z"])]
_dn = [n for n in graph.analyze(_bm)["notes"] if "built-in" in n]
check("graph: an authored building within 5 m of a built-in building of the same type is noted (with the built-in's name); another type or a building far away is not", len(_dn) == 1 and "Dup" in _dn[0] and _b0["map_unit_name"] in _dn[0], str(_dn))
check("graph: a mission without buildings has no built-in note", not [n for n in graph.analyze(compile_spec(spec())["mission"])["notes"] if "built-in" in n])

# ---- built-in buildings: nom near (candidates/builtins/game-buildings.json) and the map names ------------------------------------------------------------------
_nr = run("near", "13045", "19568", "--radius", "400")
check("nom near lists the control tower at Maris Airport with the game's own name", _nr.returncode == 0 and b"controlTower1" in _nr.stdout and b"<MAP_UNIT>++controlTower1_1" in _nr.stdout, _nr.stdout[:300].decode())
_nj = run("near", "0", "0", "--map", "Ignus", "--radius", "100000", "--type", "radarStation1", "--json")
_nd = json.loads(_nj.stdout) if _nj.returncode == 0 else {}
check("nom near --map Ignus --type --json: two radar stations, all of the requested type, nearest first", len(_nd.get("buildings", [])) == 2 and all(b["type"] == "radarStation1" for b in _nd["buildings"]) and _nd["buildings"][0]["distance_m"] <= _nd["buildings"][1]["distance_m"], str(_nd)[:200])
check("nom near with an unknown map is a usage error (exit 2)", run("near", "0", "0", "--map", "Atlantis").returncode == 2)
check("nom where accepts a display name for --map", run("where", "0", "0", "--map", "Ignus").returncode == 0)

# ---- compatibility.json: the game build the documents state, and the paths it names -----------------------------------------------------------------------------
_cm = json.load(open(os.path.join(ROOT, "compatibility.json"), encoding="utf-8"))
_vtxt = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in ("README.md", "ONBOARDING.md", "skills/nuclear-option-missions/SKILL.md")}
check("README, ONBOARDING and SKILL state the game version of compatibility.json", all(_cm["game"]["version"] in t for t in _vtxt.values()), _cm["game"]["version"])
check("README states the build label and Unity version of compatibility.json", _cm["game"]["build_label"] in _vtxt["README.md"] and _cm["game"]["unity_version"].rsplit(".", 1)[0] in _vtxt["README.md"])
check("every path a compatibility.json family names exists", all(os.path.exists(os.path.join(ROOT, p)) for fam in _cm["families"] for p in fam["paths"]), str([p for fam in _cm["families"] for p in fam["paths"] if not os.path.exists(os.path.join(ROOT, p))]))
check("the manifest's JsonVersion is the one the schema accepts", json.load(open(os.path.join(ROOT, "schema", "mission.schema.json"), encoding="utf-8"))["properties"]["JsonVersion"].get("const") == _cm["json_version"])

# ---- schema/coverage.json: every section of the mission schema lists the game class's fields -----------------------------------------------------------------------
import schema_coverage as _sc
_cov = json.load(open(os.path.join(ROOT, "schema", "coverage.json"), encoding="utf-8"))
check("schema/coverage.json describes every section tools/schema_coverage.py compares", [s["path"] for s in _cov["sections"]] == [p for p, _, _ in _sc.SECTIONS])
check("the schema half of schema/coverage.json is what schema/mission.schema.json says (rerun python tools/schema_coverage.py after a schema edit)", _sc.schema_side(_cov) == [], str(_sc.schema_side(_cov)))
check("every section of the mission schema is complete (closed, no game field missing) apart from the two polymorphic lists", all(s["status"] == "complete" for s in _cov["sections"] if s["path"] not in _sc.PER_TYPE) and {s["path"] for s in _cov["sections"] if s["status"] == "per-type"} == _sc.PER_TYPE,
      str([(s["path"], s["status"], s["missing_in_schema"]) for s in _cov["sections"] if s["status"] not in ("complete", "per-type")]))
check("every property only the schema has is explained", all(why != "not reviewed" for s in _cov["sections"] for why in s["schema_only"].values()), str([(s["path"], k) for s in _cov["sections"] for k, v in s["schema_only"].items() if v == "not reviewed"]))
check("schema/coverage.json carries the game build stamp of compatibility.json", _cov["assembly_csharp_sha256"] == json.load(open(os.path.join(ROOT, "compatibility.json"), encoding="utf-8"))["game"]["assembly_csharp_sha256"])

# ---- candidates/unit-definitions.json: the game's definitions against the registries, and the services (TODO O26) --------------------------------------------------------
_defs = json.load(open(os.path.join(ROOT, "candidates", "unit-definitions.json"), encoding="utf-8"))
_dk = {}
for _r in _defs["definitions"]:
    _dk.setdefault(_r["group"], {})[_r["key"]] = _r
_diff = {}
for _g in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers"):
    _reg = {u["key"] for u in json.load(open(os.path.join(ROOT, "registries", _g + ".json"), encoding="utf-8"))["unit_types"]}
    _have = {k for k, r in _dk[_g].items() if not r["flags"]["disabled"] and k != "pilotDismounted"}
    if _reg != _have:
        _diff[_g] = {"registry_only": sorted(_reg - _have), "definitions_only": sorted(_have - _reg)}
check("each registry lists exactly the game's definitions of its group, apart from the disabled ones and the dismounted pilot", not _diff, str(_diff))
check("the registry's requires_event_content equals the definition's event flag for every aircraft", all(u["requires_event_content"] == _dk["aircraft"][u["key"]]["flags"]["event_content"] for u in json.load(open(os.path.join(ROOT, "registries", "aircraft.json"), encoding="utf-8"))["unit_types"]))
check("no jsonKey is used by two definitions, and every definition has its prefab's services recorded (an object, empty when it has none)", not _defs["key_collisions"] and all(isinstance(r["services"], dict) for r in _defs["definitions"]))
check("the services are the ones a player sees: the carriers rearm, refuel and store units; a fuel container refuels once; a shelter only stores warheads",
      {"rearmer", "refueler", "unit_storage"} <= set(_dk["ships"]["FleetCarrier1"]["services"]) and _dk["containers"]["FuelContainer1"]["services"]["refueler"][0]["singleUse"] is True and set(_dk["buildings"]["shelter1"]["services"]) == {"warhead_storage"})
_nu = run("unit", "FleetCarrier1")
check("nom unit prints the definition and the services of a ship", _nu.returncode == 0 and b"services:" in _nu.stdout and b"refueler" in _nu.stdout and b"unit storage" in _nu.stdout, _nu.stdout[-300:].decode())
check("nom unit says a unit without services has none", b"none (no rearmer" in run("unit", "Fighter1").stdout)

# ---- capabilities per airbase and type: four questions, never one inferred from another (TODO O21, GPT-Audit A11) -----------------------------------------------------
from nomlib import capability as _cap
_vt = _cap.airbase_capabilities("Heartland", "South Boscali General Aviation", "VTOLTrainer1")
check("VT-7 at South Boscali: an AI landing was seen, a player spawn was not (the two are separate answers)", _vt["can_ai_land"]["answer"] == "yes" and _vt["can_player_spawn"]["answer"] == "unknown", str(_vt))
check("a type destroyed when its airbase was its faction's only one cannot land there; Maris Airport has both a landing and a player spawn on record",
      _cap.airbase_capabilities("Terrain1", "K92 Highway Strip", "Fighter1")["can_ai_land"]["answer"] == "no" and {_cap.airbase_capabilities("Terrain1", "Maris Airport", "Fighter1")[k]["answer"] for k in ("can_ai_land", "can_player_spawn")} == {"yes"})
check("a type nobody placed near an airbase is unknown, and launch and service are unknown everywhere", _cap.airbase_capabilities("Ignus", "City Airport", "Darkreach")["can_ai_land"]["answer"] == "unknown" and all(_cap.airbase_capabilities("Terrain1", "Maris Airport", "Fighter1")[k]["answer"] == "unknown" for k in ("can_ai_launch", "can_service")))
check("an airbase of the other map is refused with the valid names", raises(lambda: _cap.airbase_capabilities("Terrain_naval", "Maris Airport", "Fighter1"), ValueError, "City Airport"))
_unk_ids = {u["id"] for u in json.load(open(os.path.join(ROOT, "library", "unknowns.json"), encoding="utf-8"))["unknowns"]}
check("every evidence file a capability answer names exists, and every unknown it names is in unknowns.json", all(os.path.exists(os.path.join(ROOT, v["evidence"].split(" ")[0])) for v in _vt.values()) and all(w in _unk_ids for v in _vt.values() for w in re.findall(r"unk\.[\w-]+", v["basis"])), str(_vt))
_cj = run("can", "South Boscali General Aviation", "VTOLTrainer1", "--json")
check("nom can --json prints the four capabilities", _cj.returncode == 0 and set(json.loads(_cj.stdout)["capabilities"]) == {"can_ai_land", "can_player_spawn", "can_ai_launch", "can_service"})
check("nom can with an unknown airbase fails with a message", run("can", "Nowhere", "Fighter1").returncode != 0)

# ---- candidates/builtin-missions.json: the game's own missions are a corpus this repository's schema and validator accept (TODO O31) ----------------------------------------------
_bmj = json.load(open(os.path.join(ROOT, "candidates", "builtin-missions.json"), encoding="utf-8"))
_t = _bmj["totals"]
check("every mission that ships in the game is valid here, with no schema error and no unknown field", _t["missions"] >= 30 and _t["valid"] == _t["missions"] and _t["with_schema_errors"] == 0 and _t["with_unknown_fields"] == 0 and _t["unreadable"] == 0, str(_t))
check("the summary stores no mission content: only counts, type names and verdicts", set(_bmj["missions"][0]) <= {"name", "json_version", "map", "counts", "objective_types", "outcome_types", "verdict", "graph"})
check("the objective and outcome types the game's own missions use are all in the schema", set(_bmj["objective_types_used"]) <= set(json.load(open(os.path.join(ROOT, "schema", "mission.schema.json"), encoding="utf-8"))["$defs"]["objective"]["properties"]["Type"]["enum"]) and set(_bmj["outcome_types_used"]) <= set(json.load(open(os.path.join(ROOT, "schema", "mission.schema.json"), encoding="utf-8"))["$defs"]["outcome"]["properties"]["Type"]["enum"]))

# ---- no reference to any old format, and the minimum versions are stated (the latest verified: game 0.34.1, JsonVersion 6) ------------------------------------------
_old_pat = re.compile(r"JsonVersion\s*[2-5]|older JsonVersion|legacy|NO_MissionGen|V5_|_V5|_OLD|converted step by step|old-format|old format|old version|version ?[2-5] mission", re.I)
_old_hits = []
for _dp, _dn, _fn in os.walk(ROOT):
    _dn[:] = [d for d in _dn if d not in (".git", "out", "__pycache__", ".pytest_cache")]
    for _f in _fn:
        if _f.endswith((".gz", ".zip", ".acmi", ".pyc", ".dll", ".bundle", ".png", ".jpg")) or _f in ("EVIDENCE_MANIFEST.json", "test_framework.py"):
            continue
        _path = os.path.join(_dp, _f)
        try:
            _text = open(_path, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for _m in _old_pat.finditer(_text):
            _old_hits.append(f"{os.path.relpath(_path, ROOT)}: {_m.group(0)!r}")
check("no file in the repository refers to an old mission format or an older JsonVersion", not _old_hits, str(_old_hits[:8]))
_cmin = json.load(open(os.path.join(ROOT, "compatibility.json"), encoding="utf-8"))["minimum"]
check("compatibility.json states the minimum game version and JsonVersion (the latest verified)", _cmin["game_version"] == "0.34.1" and _cmin["json_version"] == 6, str(_cmin))
_min_docs = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in ("README.md", "ONBOARDING.md", "skills/nuclear-option-missions/SKILL.md")}
check("README, ONBOARDING and SKILL state the minimum game version and that JsonVersion 6 is the only format", all("0.34.1" in t and "JsonVersion" in t and "6" in t and "minimum" in t.lower() for t in _min_docs.values()), str({f: "minimum" in t.lower() for f, t in _min_docs.items()}))
check("the UI specification is gone from the repository", not os.path.exists(os.path.join(ROOT, "GUI-BuildSpec.md")))

# ---- command line (review 13, T07) -------------------------------------------------------------------------------------------------------------------------
def text(p):
    return p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


with tempfile.TemporaryDirectory() as tmp:
    for _id in ("fact:ai.single-airbase", "component:trigger.reached", "entity:objective.ReachWaypoints", "pattern:single_tank", "unknown:unk.spot", "rule:ai-aircraft-need-friendly-airbase"):
        p = run("show", _id)
        check(f"nom show accepts the index id {_id}", p.returncode == 0 and b"Traceback" not in p.stderr, text(p)[:200])
    p = run("show", "fact:objective.ReachWaypoints")
    check("nom show with a kind that does not match the id fails", p.returncode != 0)
    bad_json = os.path.join(tmp, "bad.json")
    open(bad_json, "w").write("{bad")
    for cmd in (("compile", bad_json), ("check", bad_json), ("graph", bad_json), ("ops", bad_json, "list"), ("compile", os.path.join(tmp, "missing.json"))):
        p = run(*cmd)
        check(f"nom {cmd[0]} of an unreadable or invalid JSON file gives a message, not a traceback", p.returncode != 0 and b"Traceback" not in p.stderr and p.stderr.strip(), text(p)[:300])
    m_path = os.path.join(tmp, "m.json")
    run("compile", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "-o", m_path)
    pos0 = Mission.load(m_path).get("vehicles", "Tank")["globalPosition"]
    p = run("ops", m_path, "move", "Tank", "100", "200", "-o", os.path.join(tmp, "mv.json"))
    pos1 = Mission.load(os.path.join(tmp, "mv.json")).get("vehicles", "Tank")["globalPosition"] if p.returncode == 0 else {}
    check("nom ops move SELECTOR DX DZ moves east and north and puts the vehicle back on the ground (it used to raise the unit by DZ and leave Z alone)",
          p.returncode == 0 and abs(pos1["x"] - pos0["x"] - 100) < 1e-6 and abs(pos1["z"] - pos0["z"] - 200) < 1e-6 and abs(pos1["y"] - (terrain.height_at("Terrain1", pos1["x"], pos1["z"]) + 3.0)) < 1e-6, text(p)[:300] + str(pos1))
    p = run("ops", m_path, "move", "Tank", "0", "0", "--dy", "5", "-o", os.path.join(tmp, "mv2.json"))
    pos2 = Mission.load(os.path.join(tmp, "mv2.json")).get("vehicles", "Tank")["globalPosition"] if p.returncode == 0 else {}
    check("nom ops move --dy raises the unit", p.returncode == 0 and abs(pos2["y"] - pos0["y"] - 5) < 1e-6, text(p)[:300])
    for cmd in (("height", "Tank"), ("heading", "Tank"), ("faction", "Tank"), ("move", "Tank", "5"), ("clone", "vehicles", "Tank"), ("rename", "vehicles", "Tank"), ("height", "Tank", "abc")):
        p = run("ops", m_path, *cmd)
        check(f"nom ops {' '.join(cmd)} with a missing or bad argument is a message, not a traceback", p.returncode != 0 and b"Traceback" not in p.stderr and p.stderr.strip(), text(p)[:300])
    p = run("compile", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "--json")
    j = json.loads(p.stdout) if p.stdout.strip().startswith(b"{") else {}
    check("nom compile --json prints the report as JSON", p.returncode == 0 and j.get("ok") is True and "warnings" in j and "notes" in j and "graph_notes" in j, text(p)[:300])
    p = run("check", m_path, "--json")
    j = json.loads(p.stdout) if p.stdout.strip().startswith(b"[") else []
    check("nom check --json prints one object per mission with ok, schema_errors, errors, warnings, dangling, graph", p.returncode == 0 and j and j[0]["ok"] is True and {"mission", "schema_errors", "errors", "warnings", "dangling", "graph_problems"} <= set(j[0]), text(p)[:300])
    sp_bad = os.path.join(tmp, "sp_bad.json")
    json.dump(spec(units=[{"kind": "vehicle", "id": "A", "type": "Nope", "faction": "Primeva", "at": {"auto": "land"}}]), open(sp_bad, "w"))
    p = run("compile", sp_bad, "--json")
    j = json.loads(p.stdout) if p.stdout.strip().startswith(b"{") else {}
    check("nom compile --json of a bad spec prints ok false and the problems, and exits 1", p.returncode == 1 and j.get("ok") is False and j.get("problems"), text(p)[:300])
    p = run("sweep", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "--vary", "units.0.heading=0,90", "-o", os.path.join(tmp, "sw2"))
    check("nom sweep accepts commas between values as the docstring says (and semicolons)", p.returncode == 0 and len([f for f in os.listdir(os.path.join(tmp, "sw2")) if f.endswith(".json")]) == 3, text(p)[:300])
    nom_doc = open(os.path.join(ROOT, "tools", "nom.py"), encoding="utf-8").read().split('"""')[1]
    check("the nom docstring describes the sweep separator the code uses", "v1,v2" in nom_doc or "v1;v2" in nom_doc)

# ---- review fixes (review_11) ------------------------------------------------------------------------------------------------------------------------------
check("a bad 'for' faction is refused", has(problems(spec(events=[{"id": "E", "for": "Bogus", "when": {"seconds": 5}, "do": []}])), "must be Boscali or Primeva"))
check("an EndGame result other than Victory/Defeat is refused", has(problems(spec(events=[{"id": "E", "when": {"seconds": 5}, "do": [{"end": {"result": "Draw"}}]}])), "Victory or Defeat"))
check("a negative timer is refused", has(problems(spec(events=[{"id": "E", "when": {"seconds": -1}, "do": []}])), "seconds must be >= 0"))
check("a player aircraft without a position is refused", has(problems(spec(player={"faction": "Boscali", "aircraft": {"type": "Fighter1", "alt": 9000}})), "missing required parameter 'at'"))
check("a vehicle route into water is refused", has(problems(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "hold": False, "route": [{"x": 500, "z": 500}]}])), "not inland enough"))
rr = compile_spec(spec(events=[{"id": "S", "when": {"seconds": 10}, "do": [{"spawn": ["A"]}]}, {"id": "T", "after": "S", "when": {"seconds": 5}, "do": []}]))
check("a timer started by another event has no 'assumed' warning (session 8 timed it)", not any("assumed" in w for w in rr["report"]["warnings"]))
check("the graph starts that timer at its parent's time", next(t for t in graph.analyze(rr["mission"])["timeline"] if t["objective"] == "T")["fires_at"] == 15.0)
ap2 = compile_spec(library.patterns()["assault_phases"])["mission"]
check("in assault_phases the capturing APC is spawned by the phase-2 event, not present at the start", any(o["Type"] == "SpawnUnit" and "Capturer" in o["UnitsToSpawn"] for o in ap2["outcomes"]))
mm = Mission(copy.deepcopy(ap2))
check("remove --cascade refuses to leave an objective with no targets", raises(lambda: [mm.remove("vehicles", n, cascade=True) for n in ("Convoy_1", "Convoy_2", "Convoy_3")], OpError, "no targetUnits"))
mm2 = Mission(copy.deepcopy(ap2))
mm2.data["objectives"][0]["UniqueName"] = "Renamed start"
check("check() blocks a change that removes Mission Start", any(b.startswith(("schema", "error")) for b in mm2.check()["blocking"]) or mm2.check()["blocking"] != [], str(mm2.check()["blocking"]))
mm3 = Mission(copy.deepcopy(ap2))
mm3.clone("aircraft", "Player", 1)
check("a cloned player aircraft is not a second player aircraft", sum(1 for a in mm3.data["aircraft"] if a.get("playerControlled")) == 1)
with tempfile.TemporaryDirectory() as tmp:
    pth = os.path.join(tmp, "a.json")
    Mission(copy.deepcopy(ap2)).save(pth)
    p = run("ops", pth, "field", '{"kind":"vehicles","name":"Defender1"}', "faction", '"Bogus"', "-o", os.path.join(tmp, "b.json"))
    check("nom ops refuses to write a change that leaves the mission invalid", p.returncode != 0 and not os.path.exists(os.path.join(tmp, "b.json")) and b"NOT WRITTEN" in (p.stdout + p.stderr), (p.stdout + p.stderr).decode("utf-8", "replace")[-300:])
    p = run("ops", pth, "faction", '{"kind":"vehicles","name":"Defender1"}', "Bogus", "-o", os.path.join(tmp, "c.json"))
    check("nom ops faction with a value that is not a faction says which values exist and writes nothing", p.returncode != 0 and not os.path.exists(os.path.join(tmp, "c.json")) and b"Boscali, Primeva, Neutral" in (p.stdout + p.stderr))
    p = run("ops", pth, "get", "vehicles")
    check("nom ops get without a name says what to type", p.returncode != 0 and b"Traceback" not in p.stderr)
    p = run("compile", os.path.join(ROOT, "library", "patterns", "single_tank.json"), "-o", os.path.join(tmp, "newdir", "m.json"))
    check("nom compile creates the output folder", p.returncode == 0 and os.path.exists(os.path.join(tmp, "newdir", "m.json")))

# ---- evidence arrays, runway flatness, re-grounding -----------------------------------------------------------------------------------------------------------
check("every fact's evidence is an array of paths", all(isinstance(f["evidence"], list) and f["evidence"] for f in facts.values()))
rw = compile_spec(spec(airbases=[{"name": "Strip", "owner": "Boscali", "start": {"x": 2000, "z": -19000}, "end": {"x": 3600, "z": -19000}}]))
check("a flat runway compiles without a flatness warning", not any("varies" in w for w in rw["report"]["warnings"]), str(rw["report"]["warnings"]))
rw12 = compile_spec(spec(airbases=[{"name": "Strip", "owner": "Boscali", "start": {"x": 2000, "z": -19000}, "end": {"x": 3200, "z": -19000}}]))
check("a 1,200 m runway gets the under-1,600 m warning (Fighter1 and Multirole1 were destroyed on 600-1,200 m runways), a 1,600 m one does not", any("under 1,600 m" in w for w in rw12["report"]["warnings"]) and not any("under 1,600 m" in w for w in rw["report"]["warnings"]), str(rw12["report"]["warnings"]))
rb = compile_spec(spec(airbases=[{"name": "Strip", "owner": "Boscali", "start": {"x": -30000, "z": 28000}, "end": {"x": -28500, "z": 28000}}]))
check("a runway over uneven terrain gets a flatness warning", any("varies" in w or "below 15 m" in w for w in rb["report"]["warnings"]), str(rb["report"]["warnings"]))
mg = Mission(copy.deepcopy(ap2))
v0 = mg.get("vehicles", "Defender1")
mg.move({"kind": "vehicles", "name": "Defender1"}, dx=300, dz=0)
import terrain as _t
check("ops move puts a vehicle back on the heightmap at its new place", abs(mg.get("vehicles", "Defender1")["globalPosition"]["y"] - (_t.height_at("Terrain1", mg.get("vehicles", "Defender1")["globalPosition"]["x"], mg.get("vehicles", "Defender1")["globalPosition"]["z"]) + 3.0)) < 1e-6)
# ---- session 8 pins ---------------------------------------------------------------------------------------------------------------------------------------
dfe = compile_spec(spec(events=[{"id": "L", "for": "Primeva", "when": {"seconds": 5}, "do": [{"end": {"result": "Defeat"}}]}, {"id": "W", "when": {"seconds": 6}, "do": [{"end": {"result": "Victory"}}]}]))
eg = {o["UniqueName"]: o["endType"] for o in dfe["mission"]["outcomes"] if o["Type"] == "EndGame"}
check("end result in an enemy-faction event is written as the opposite type (session 8)", eg["L.1"] == "Victory" and eg["W.1"] == "Victory", str(eg))
check("that flip is reported as a warning", any("reads the end from Primeva" in w for w in dfe["report"]["warnings"]))
rg = compile_spec(spec(units=[{"kind": "vehicle", "id": "R", "type": "MBT1", "faction": "Primeva", "at": {"x": -29040, "z": 25000}}]))
check("a vehicle on rough ground gets a warning (session 8)", any("rough ground" in w for w in rg["report"]["warnings"]), str(rg["report"]["warnings"]))
tw = compile_spec(library.patterns()["timed_waves"])
check("timed_waves stands on flat ground (no rough-ground warning)", not any("rough ground" in w for w in tw["report"]["warnings"]))
check("a destroy objective started with the spawn of its target has no graph note", not any("same objective that spawns" in n for n in graph.analyze(tw["mission"])["notes"]))
s8 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session8", "results.json"), encoding="utf-8"))}
check("session 8: all five missions loaded without an exception", len(s8) == 5 and all(r["log"] == "loaded" and not r["exceptions"] for r in s8.values()))
s8t = {u["name"]: u["t_first"] for u in s8["s8_a_chain"]["units"]}
check("session 8: chained timers spawned at 20, 40 and 60 s on the replay drift (1 s + 2%)", all(abs(s8t[n] - (1.0 + 1.02 * t)) < 0.6 for n, t in (("M_a", 20), ("M_b", 40), ("M_c", 60))), str(s8t))
check("session 8: events_done any fired with the first timer and all with the last", abs(s8t["M_any"] - (1.0 + 1.02 * 15)) < 0.6 and abs(s8t["M_all"] - (1.0 + 1.02 * 45)) < 0.6, str(s8t))
s9 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session9", "results.json"), encoding="utf-8"))}
check("session 9: all eight missions loaded without an exception", len(s9) == 8 and all(r["log"] == "loaded" and not r["exceptions"] for r in s9.values()))
s9t = {u["name"]: u["t_first"] for u in s9["s9_a_orders"]["units"]}
check("session 9: CompleteSome fired with the second of four timers, InOrder with the last", abs(s9t["M_some"] - 21.4) < 0.6 and abs(s9t["M_ioOK"] - 21.4) < 0.6 and abs(s9t["M_ioRev"] - 31.6) < 0.6, str(s9t))
check("session 9: a DestroyUnits on a later-spawned unit waited for the unit (marker after its removal at about 51 s)", s9t["M_dlate"] > 51.0, str(s9t))
check("session 9: a second start of an active objective was ignored (marker at 30 s, not 40 s)", abs(s9t["M_ds"] - 30.6) < 0.6, str(s9t))
s9b = {u["name"]: u["found"] for u in s9["s9_b_sortie"]["units"]}
check("session 9: SpotUnit and SuccessfulSortie with minimum 1 never completed; minimum 0 did", not any(s9b[k] for k in ("M_sa", "M_sb", "M_sc", "M_p1", "M_p2", "M_p3", "M_p4")) and s9b["M_sd"])
s10 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session10", "results.json"), encoding="utf-8"))}
s10a = {u["name"]: u for u in s10["s10_a_sortie"]["units"]}
check("session 10: SpotUnit completed once the player was near (marker at about 194 s); SuccessfulSortie did not complete", s10a["M_sp"]["found"] and abs(s10a["M_sp"]["t_first"] - 193.8) < 1.0 and not any(s10a[k]["found"] for k in ("M_s1", "M_s2", "M_s3")))
s11 = json.load(open(os.path.join(ROOT, "test_cases", "session11", "results.json"), encoding="utf-8"))[0]
s11u = {u["name"]: u for u in s11["units"]}
check("session 11: SuccessfulSortie completed 1 s after the pilot left the stopped aircraft, all three variants", all(abs(s11u[k]["t_first"] - (s11["player"]["left_aircraft"] + 1.0)) < 0.6 for k in ("M_s1", "M_s2", "M_s3")))
s12 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session12", "results.json"), encoding="utf-8"))}
s12t = {u["name"]: u for u in s12["s12_a_multi"]["units"]}
check("session 12: destroy orders any 10 s, some 20 s, all and in-order 30 s, reverse order not enforced", abs(s12t["M_D_CompleteAny"]["t_first"] - 10.2) < 0.6 and abs(s12t["M_D_CompleteSome"]["t_first"] - 20.5) < 0.6 and all(abs(s12t[k]["t_first"] - 30.7) < 0.6 for k in ("M_D_CompleteAll", "M_D_InOrder", "M_D_InOrderRev")))
check("session 12: reach orders any, some, all in turn; reverse in-order never completed", s12t["M_R_CompleteAny"]["t_first"] < s12t["M_R_CompleteSome"]["t_first"] < s12t["M_R_CompleteAll"]["t_first"] and not s12t["M_R_InOrderRev"]["found"])
check("session 12: Fighter1 was destroyed at 18 s at each of K92, Dustbowl and South Boscali when it was the only airbase", all(next(u for u in s12[m]["units"] if u["name"] == "F1")["status"] == "destroyed" for m in ("s12_e_k92", "s12_f_dustbowl", "s12_g_south")))
s15 = json.load(open(os.path.join(ROOT, "test_cases", "session15", "results.json"), encoding="utf-8"))[0]
s15u = {u["name"]: u for u in s15["units"]}
check("session 15: enemy Fighter1 spawned after carrier landing; no replacement aircraft appeared by replay end", s15["result"] == "ran clean" and s15["player_altitude_drops"] == [] and abs(s15u["E_air"]["t_first"] - 255.0) < 0.2 and abs(s15u["E_air"]["removed"] - 273.845) < 0.2 and not any("KR-67" in a["name"] for a in s15["unplanned_air"]))
s16 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session16", "results.json"), encoding="utf-8"))}
s16u = {m: {u["name"]: u for u in r["units"]} for m, r in s16.items()}
check("session 16: stationary tank, Fighter1 that lived 99 s and the control all ran clean with no replacement aircraft on the carrier",
      all(r["result"] == "ran clean" and r["player_altitude_drops"] == [] and not any("KR-67" in a["name"] for a in r["unplanned_air"]) for r in s16.values())
      and abs(s16u["s16_b_enemy_air"]["E_air"]["removed"] - s16u["s16_b_enemy_air"]["E_air"]["t_first"] - 99.3) < 0.5
      and s16u["s16_a_enemy_vehicle"]["E_tank"]["removed"] is None
      and all(s16u[m]["R1"]["removed"] is not None and 150 < s16u[m]["R1"]["removed"] < 175 for m in s16))
s17 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session17", "results.json"), encoding="utf-8"))}
s17u = {m: {u["name"]: u for u in r["units"]} for m, r in s17.items()}
_launch = next(a for a in s17["s17_a_two_landings"]["unplanned_air"] if "KR-67" in a["name"])
check("session 17: a carrier launch followed the second landing by 8.8 s with a tank present; none followed a single landing; a deck spawn stayed put",
      all(r["result"] == "ran clean" and r["player_altitude_drops"] == [] for r in s17.values())
      and abs(_launch["t_first"] - s17u["s17_a_two_landings"]["R2_9km"]["removed"] - 8.8) < 0.5
      and not any("KR-67" in a["name"] for a in s17["s17_b_one_landing"]["unplanned_air"])
      and s17u["s17_c_deck_spawn"]["D1"]["status"] == "destroyed" and s17u["s17_c_deck_spawn"]["D1"]["final_alt"] > 10)
s18 = json.load(open(os.path.join(ROOT, "test_cases", "session18", "results.json"), encoding="utf-8"))[0]
s18u = {u["name"]: u for u in s18["units"]}
s19 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session19", "results.json"), encoding="utf-8"))}
s19u = {m: {u["name"]: u for u in r["units"]} for m, r in s19.items()}
check("session 18: a spawned Destroyer1 appeared at 21.4 s and stayed (the container is not in the replay)",
      s18["result"] == "ran clean" and s18["player_altitude_drops"] == [] and abs(s18u["S1"]["t_first"] - 21.4) < 0.6 and s18u["S1"]["status"] == "still moving at the end")
check("session 19: the owner change let the flying Fighter1 land at 116.7 s; with the airbase left Primeva's it was still flying at the end",
      all(r["result"] == "ran clean" and r["player_altitude_drops"] == [] for r in s19.values())
      and abs(s19u["s19_a_owner_change"]["F1"]["removed"] - 116.7) < 0.6 and s19u["s19_b_control"]["F1"]["status"] == "still moving at the end")
s20 = {r["mission"]: {u["name"]: u for u in r["units"]} for r in json.load(open(os.path.join(ROOT, "test_cases", "session20", "results.json"), encoding="utf-8"))}
check("session 20: CompleteAny completed at 3.1 s and CompleteAll never; defense 1, 10 and 50 all captured at 3.1 s; capturable false (ModifyAirbase and entry) prevented capture, captureDefense 50 did not",
      abs(s20["s20_a_any_all"]["M_Any"]["t_first"] - 3.1) < 0.6 and not s20["s20_a_any_all"]["M_All"]["found"]
      and all(abs(s20["s20_b_defense"][m]["t_first"] - 3.1) < 0.6 for m in ("M_1", "M_10", "M_50"))
      and not s20["s20_c_modify"]["M_K92"]["found"] and not s20["s20_c_modify"]["M_South"]["found"] and abs(s20["s20_c_modify"]["M_Dust"]["t_first"] - 3.1) < 0.6)
s21 = {r["mission"]: {u["name"]: u for u in r["units"]} for r in json.load(open(os.path.join(ROOT, "test_cases", "session21", "results.json"), encoding="utf-8"))}
check("session 21: Fighter1 and Multirole1 destroyed at about 19 s on 600, 900 and 1,200 m runways, Fighter1 came to rest on 2,400 m, CAS1 on 600, 1,200 and 2,400 m",
      all(s21[m][t]["status"] == "destroyed" and 18 < s21[m][t]["removed"] < 20 for m in ("s21_600m", "s21_900m", "s21_1200m") for t in ("A_Fighter1", "A_Multirole1"))
      and s21["s21_2400m"]["A_Fighter1"]["status"].startswith("removed") and all(s21[m]["A_CAS1"]["status"].startswith("removed") for m in ("s21_600m", "s21_1200m", "s21_2400m")))
s22 = {r["mission"]: {u["name"]: u for u in r["units"] if u["name"].startswith("A_")} for r in json.load(open(os.path.join(ROOT, "test_cases", "session22", "results.json"), encoding="utf-8"))}
_rest = {m: sorted(n[2:] for n, u in us.items() if u["status"].startswith("removed")) for m, us in s22.items()}
_reg = json.load(open(os.path.join(ROOT, "registries", "ai-airbase-landings.json"), encoding="utf-8"))["seen_at_rest"]
check("session 22: nine, eight, five and four types came to rest at Sandrift, Vigil Cay, Agrapol and North Boscali, Darkreach at none, and the registry lists exactly those",
      [len(_rest[m]) for m in ("s22_a_sandrift", "s22_b_vigil", "s22_c_agrapol", "s22_d_north")] == [9, 8, 5, 4] and not any("Darkreach" in v for v in _rest.values())
      and all(set(_rest[m]) <= set(_reg[a]) for m, a in (("s22_a_sandrift", "Sandrift Airbase"), ("s22_b_vigil", "Vigil Cay Naval Airbase"), ("s22_c_agrapol", "Agrapol Airbase"), ("s22_d_north", "North Boscali Airbase"))))
rs = compile_spec(spec(units=[{"kind": "vehicle", "id": "A", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land"}}, {"kind": "vehicle", "id": "B", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land"}}],
                       events=[{"id": "E", "when": {"destroyed": ["A", "B"], "order": "some"}, "do": []}]))
check("the order 'some' compiles to CompleteSome without a warning about unrun orders", any(o.get("completeOrder") == "CompleteSome" for o in rs["mission"]["objectives"]) and not any("was not run" in w for w in rs["report"]["warnings"]))
s13 = {r["mission"]: r for r in json.load(open(os.path.join(ROOT, "test_cases", "session13", "results.json"), encoding="utf-8"))}
check("session 13: Darkreach, FastBomber1 and Multirole1 were destroyed at all three short airbases, CAS1/EW1/trainer came to rest at all three",
      all(next(u for u in s13[m]["units"] if u["name"] == "A_" + t)["status"] == "destroyed" for m in s13 for t in ("Darkreach", "FastBomber1", "Multirole1"))
      and all(next(u for u in s13[m]["units"] if u["name"] == "A_" + t)["status"].startswith("removed") for m in s13 for t in ("CAS1", "EW1", "trainer")))
# ---- documentation and index ------------------------------------------------------------------------------------------------------------------------------
import subprocess as _sp
_ix = _sp.run([sys.executable, os.path.join(ROOT, "tools", "index.py"), "--check"], capture_output=True, text=True)
check("INDEX.md and library/index.json are current (run python tools/index.py)", _ix.returncode == 0, _ix.stdout + _ix.stderr)
_road = open(os.path.join(ROOT, "ROADMAP.md"), encoding="utf-8").read()
_unk = json.load(open(os.path.join(ROOT, "library", "unknowns.json"), encoding="utf-8"))["unknowns"]
_sec2 = _road.split("## 2.", 1)[1].split("\n## ", 1)[0]
_rows = {}
for _line in _sec2.splitlines():
    _parts = [p.strip().strip("`") for p in _line.strip().strip("|").split("|")]
    if len(_parts) >= 4 and re.fullmatch(r"unk\.[a-z0-9-]+", _parts[0]):
        _rows[_parts[0]] = (_parts[2], _parts[3])
_expected = {u["id"]: (u["test"], u["value"]) for u in _unk}
check("ROADMAP section 2 table has exactly the unknown ids, tests and values in unknowns.json", _rows == _expected, str({"missing": sorted(_expected.keys() - _rows.keys()), "extra": sorted(_rows.keys() - _expected.keys()), "mismatch": {k: (_rows[k], v) for k, v in _expected.items() if k in _rows and _rows[k] != v}}))
check("every unknown says how it could be settled (test, value, how)", all(u.get("test") in ("headless", "player", "mixed") and u.get("value") in ("high", "medium", "low") and u.get("how") for u in _unk))
_onb = open(os.path.join(ROOT, "ONBOARDING.md"), encoding="utf-8").read()
check("ONBOARDING points to the index and to headless runs", "INDEX.md" in _onb and "tools/index.py" in _onb and "headless.py" in _onb)
_ixj = json.load(open(os.path.join(ROOT, "library", "index.json"), encoding="utf-8"))
check("every index entry has an id of the form kind:name, a path that exists and a summary or title", all(re.match(r"^[a-z]+:.+", e["id"]) and os.path.exists(os.path.join(ROOT, e["path"])) and (e["summary"] or e["title"]) for e in _ixj["entries"] if e["id"] != "doc:INDEX"))
check("every tool and every test_cases folder is indexed", all(("tool:" + os.path.basename(f)[:-3]) in {e["id"] for e in _ixj["entries"]} for f in glob.glob(os.path.join(ROOT, "tools", "*.py"))) and all(("evidence:" + d) in {e["id"] for e in _ixj["entries"]} for d in os.listdir(os.path.join(ROOT, "test_cases")) if os.path.isdir(os.path.join(ROOT, "test_cases", d))))
_guide = open(os.path.join(ROOT, "GUIDE.md"), encoding="utf-8").read()
check("GUIDE no longer says only Maris Airport was run, and states what the other native airbases and the short strips showed", "Only Maris Airport was run" not in _guide and "Sandrift" in _guide and "Dustbowl Highway Strip" in _guide and "destroyed" in _guide[_guide.index("Sandrift") - 600:_guide.index("Sandrift") + 900])
check("GUIDE keeps speculation out: no 'probably' about what the game assumes for an omitted field", "is probably not held in place" not in _guide)
_over = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "library", "overlay.json"), encoding="utf-8"))["entities"]}
_dp = " ".join(_over["objective.DestroyUnits"]["pitfalls"] + _over["objective.DestroyUnits"]["requires"])
check("the DestroyUnits card does not call a not-yet-spawned target unknown or required to exist (it waits: obj.destroy-late)", "unknown" not in _dp and "does not exist yet" in _dp and "targets exist when it is started" not in _dp, _dp)
check("the DestroyUnits entity card carries that fact", "obj.destroy-late" in library.cards()["objective.DestroyUnits"]["facts"])
_skill = open(os.path.join(ROOT, "skills", "nuclear-option-missions", "SKILL.md"), encoding="utf-8").read()
_human = [f for f in ("skills/nuclear-option-missions/SKILL.md", "ONBOARDING.md", "library/overlay.json", "library/components/trigger/reached.json", "library/components/trigger/dialogue.json", "library/components/trigger/sortie.json",
                      "library/components/shell/player.json", "tools/nomlib/graph.py") if "human" in open(os.path.join(ROOT, f), encoding="utf-8").read().lower()]
check("player-only triggers are described as needing a player aircraft, not a human (a headless run's unattended player aircraft completed ReachWaypoints)", not _human, str(_human))
check("SKILL and ONBOARDING say a headless run completed ReachWaypoints and that SpotUnit and SuccessfulSortie headless are not tested", "unattended" in _skill and "headless" in _skill and "not tested" in _skill[_skill.index("need a player"):_skill.index("need a player") + 700]
      and all(w in next(l for l in _onb.splitlines() if "SpotUnit" in l) for w in ("ReachWaypoints", "headless", "not tested")), _skill[_skill.index("need a player") - 100:_skill.index("need a player") + 300] if "need a player" in _skill else "no 'need a player' in SKILL")
_nk = _skill[_skill.index("## Not known"):_skill.index("## Adding knowledge")]
check("the SKILL 'Not known' list names every unknown of unknowns.json and nothing verified (no K92 strip types, no funds scale)", all(f"`{u['id']}`" in _nk for u in _unk) and "K92" not in _nk and "millions" not in _nk and "3.3 km" not in _nk, str([u["id"] for u in _unk if f"`{u['id']}`" not in _nk]))
check("the verified items that used to sit in that list are in the hard requirements instead (short strips, funds in millions)", "Dustbowl Highway Strip" in _skill[:_skill.index("## Not known")] and "millions" in _skill[:_skill.index("## Not known")])
_new_unknowns = ("unk.strip-armed-types", "unk.airbase-types-other", "unk.runway-length", "unk.duplicate-names", "unk.ignus-airbase-owner", "unk.givescore-faction", "unk.reachunits-range",
                 "unk.short-loadout-default", "unk.container-height", "unk.hold-false-drive", "unk.double-spawn", "unk.headless-primeva", "unk.player-triggers-headless")
check("the not-tested items that product files state (review 13 section 2) are unknowns, and each is a row of ROADMAP section 2", all(i in {u["id"] for u in _unk} for i in _new_unknowns) and all(f"`{i}`" in _road[_road.index("## 2."):] for i in _new_unknowns),
      str([i for i in _new_unknowns if i not in {u["id"] for u in _unk}]))
check("the unknowns' entities all resolve to a card or alias", all(e in library.cards() or any(e in c["aliases"] for c in library.cards().values()) for u in _unk for e in u["entities"]))
_readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
check("the counts of unknowns in prose match unknowns.json", f"({len(_unk)} edge items" in _onb and f"the {len(_unk)} unconfirmed items" in _readme, str(len(_unk)))
_sec12 = _road[_road.index("### 1.2"):_road.index("### 1.3")]
_row_car = next(l for l in _sec12.splitlines() if l.startswith("| Carriers"))
_row_air = next(l for l in _sec12.splitlines() if l.startswith("| Airbases by type"))
_row_player = next(l for l in _sec12.splitlines() if l.startswith("| Player objectives"))
check("ROADMAP 1.2 states the carrier launch rule and the airbases used", "second landing" in _row_car and "enemy" in _row_car and "unk.relaunch-enemy" in _row_car and "not settled" in _row_car and "Sandrift" in _row_air and "K92" in _row_air, _row_car + _row_air)
check("ROADMAP 1.2 player-objectives row states the SpotUnit completion and points at unk.spot", "needs the player within about 3.4 km" not in _row_player and "unk.spot" in _row_player and "9,000 m" in _row_player, _row_player)
_cards_now = library.cards()
_known_ent = set(_cards_now) | {a for c in _cards_now.values() for a in c["aliases"]}
_unresolved = [(f["id"], e) for f in facts.values() for e in f["entities"] if e not in _known_ent]
check("every entity a fact names resolves to a card or an alias (objective, outcome and replay matched nothing)", not _unresolved, str(_unresolved))
_attached = {fid for c in _cards_now.values() for fid in c["facts"]}
check("every fact is attached to at least one entity card", set(facts) <= _attached, str(sorted(set(facts) - _attached)))
_entries = _ixj["entries"]
check("doc ids follow one rule: doc:<path without .md> (two README files, so a bare name would clash)", all(e["id"] == "doc:" + e["path"][:-3] for e in _entries if e["kind"] == "doc") and len({e["id"] for e in _entries}) == len(_entries), str([e["id"] for e in _entries if e["kind"] == "doc"]))
check("no index id has more than one colon (kind:name)", all(e["id"].count(":") == 1 for e in _entries), str([e["id"] for e in _entries if e["id"].count(":") != 1][:5]))
_need = ("library/relations.json", "library/overlay.json", "tests/test_suites.py", ".github/workflows/tests.yml", "pytest.ini", "requirements.txt", "world/terrain/Terrain1.heightmap.raw.gz", "world/terrain/Terrain_naval.heightmap.raw.gz")
check("the index covers the framework data, the pytest entry, the CI file and the heightmaps", all(any(e["path"] == p for e in _entries) for p in _need), str([p for p in _need if not any(e["path"] == p for e in _entries)]))
check("the ROADMAP is described as what is verified and not tested, not as a list of tool items", "tool items" not in next(e["summary"] for e in _entries if e["id"] == "doc:ROADMAP").lower())
check("nom index finds a heightmap and the CI file", all(_sp.run([sys.executable, os.path.join(ROOT, "tools", "nom.py"), "index", w], capture_output=True, text=True).stdout.count("match") and "0 match" not in _sp.run([sys.executable, os.path.join(ROOT, "tools", "nom.py"), "index", w], capture_output=True, text=True).stdout for w in ("heightmap", "workflows")))
_todo = open(os.path.join(ROOT, "TODO.md"), encoding="utf-8").read().splitlines()
_items = [l for l in _todo if l.startswith("- [")]
_tids = [re.match(r"- \[[ x-]\] ([TOP]\d+) ", l).group(1) if re.match(r"- \[[ x-]\] ([TOP]\d+) ", l) else None for l in _items]
check("TODO.md: every item is a checkbox with a unique id (T, O or P number)", _items and None not in _tids and len(set(_tids)) == len(_tids), str([l for l, t in zip(_items, _tids) if t is None]))
check("ONBOARDING names TODO.md as the task list", "TODO.md" in _onb)
print(f"{passed} checks passed, {len(failures)} failed")
sys.exit(1 if failures else 0)
