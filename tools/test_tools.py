"""Tests for the tools other than the validator (replay reader, game-log reader, install guard, mission builder, survey, diff).
Run: python tools/test_tools.py   (exit code 1 on any failure). Uses small synthetic fixtures in a temp folder; touches no game or repo file.
"""
import copy
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile

import acmi_objects as ac
import gamelog
import install
import mission_builder as mb
import paths
import terrain
import validate_mission as vm

passed, failures = 0, []


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(name)
        print("FAIL", name, detail)


ACMI = "\n".join([
    "FileType=text/acmi/tacview", "0,ReferenceTime=2026-01-01T00:00:00Z,DataRecorder=recorder,Title=fixture",
    "#0.0",
    "A1,T=0.001|0.002|100|||||,Name=Mover,Type=Air+FixedWing,Coalition=Boscali",
    "B2,T=0.003|0.004|50,Name=Sinker,Type=Ground+Vehicle,Coalition=Primeva",
    "C3,Name=Ghost,Type=Sea+Warship,Coalition=Boscali",
    "#1.0",
    "A1,T=0.0015|||||",            # only the longitude changed: latitude and altitude must be carried forward
    "B2,T=||40",                    # altitude only: position carried forward
    "#2.0",
    "B2,T=||24",
    "-C3",                          # removal line
    "#3.0",
    "A1,T=0.002|0.003|120",
    "0,Event=Message|A1|Has been destroyed.",
    "#10.0",
    "B2,T=||24",
])

# ---- acmi_objects ----------------------------------------------------------------------------------------------------------------
objs, events = ac.parse(ACMI)
a1 = objs["A1"]["samples"]
check("delta records carry the unchanged fields forward", a1[1][2] == a1[0][2] and a1[1][3] == 100.0 and a1[1][1] != a1[0][1], str(a1))
b2 = objs["B2"]
check("altitude-only records keep the position and update the altitude", b2["samples"][-1][1] == b2["samples"][0][1] and b2["samples"][-1][3] == 24.0, str(b2["samples"]))
check("'-id' marks an object removed", objs["C3"]["removed"] == 2.0)
fa = ac.fates(objs, events)
check("fates: destroyed, removed, still moving", fa["A1"]["status"] == "destroyed" and fa["C3"]["status"].startswith("removed"), str({k: v["status"] for k, v in fa.items()}))
import acmi_check
_replay_report = acmi_check.report("fixture.acmi", objs, events, objs)
check("acmi --json report includes structured sufficiency counts", _replay_report["sufficiency"]["shown"] == 3 and "C3" in _replay_report["sufficiency"]["no_position"] and _replay_report["replay"] == "fixture.acmi")
check("fates: an object whose last update is long before the end is stopped", fa["B2"]["status"] in ("still moving at the end", "stopped moving before the end"))
with tempfile.TemporaryDirectory() as tmp:
    raw = os.path.join(tmp, "a_Terrain1.acmi")
    open(raw, "w", encoding="utf-8", newline=chr(10)).write(ACMI)
    zp = os.path.join(tmp, "a_Terrain1.zip.acmi")
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("a.txt.acmi", ACMI)
    check("read_text reads a zip and a raw file", ac.read_text(zp) == ACMI and ac.read_text(raw) == ACMI)
    broken = os.path.join(tmp, "b_Terrain1.zip.acmi")
    open(broken, "wb").write(b"PK\x03\x04truncated")
    open(os.path.join(tmp, "b_Terrain1.acmi"), "w", encoding="utf-8", newline=chr(10)).write(ACMI)
    check("a truncated zip falls back to its raw sibling", ac.read_text(broken) == ACMI)
    empty = os.path.join(tmp, "e_Terrain1.zip.acmi")
    open(empty, "wb").close()
    open(os.path.join(tmp, "e_Terrain1.acmi"), "w", encoding="utf-8", newline=chr(10)).write(ACMI)
    check("an empty zip (game closed before it finished) falls back to its raw sibling", ac.read_text(empty) == ACMI)
    lone = os.path.join(tmp, "c_Terrain1.zip.acmi")
    open(lone, "wb").write(b"PK\x03\x04truncated")
    try:
        ac.read_text(lone)
        check("a truncated zip without a sibling is an error", False)
    except ValueError:
        check("a truncated zip without a sibling is an error", True)

# ---- gamelog ----------------------------------------------------------------------------------------------------------------------
LOG = "\n".join(["1.0: [MissionManager] AfterLoad for mission m_one", "2.0: Could not find bogus in HardpointSet:Bays.", "3.0: [Airbase] RegisterAirbase Maris Airport",
                 "4.0: [MissionManager] Setting CurrentMission, old:m_one new:NULL", "5.0: [MissionManager] AfterLoad for mission m_two", "6.0: NullReferenceException: x"])
with tempfile.TemporaryDirectory() as tmp:
    lp = os.path.join(tmp, "Player.log")
    open(lp, "w", encoding="utf-8").write(LOG)
    ls = gamelog.loads(lp)
    check("gamelog finds both loads", [x["mission"] for x in ls] == ["m_one", "m_two"], str(ls))
    check("gamelog collects the refusal and the airbase line", len(ls[0]["interesting"]) == 2 and ls[1]["exceptions"] == 1)

LOG2 = nl.join(["1.0: [MissionEditorLoadMenuV2] SelectMission: [User,bad_one]", "1.1: [MissionEditorLoadMenuV2] LoadMission: [User,bad_one]", "1.2: JsonReaderException: boom",
                "Failed to quick load mission header: [User,bad_one]", "5.0: [MissionManager] AfterLoad for mission good_one"]) if (nl := chr(10)) else ""
with tempfile.TemporaryDirectory() as tmp:
    lp2 = os.path.join(tmp, "Player.log")
    open(lp2, "w", encoding="utf-8").write(LOG2)
    at = gamelog.attempts(lp2)
    check("gamelog sees a load that failed before AfterLoad, with its exception", any(x["failed"] for x in at) and any(x["exceptions"] for x in at), str(at))
    check("gamelog verdicts", gamelog.verdict("bad_one", [lp2]) == "header failed" and gamelog.verdict("good_one", [lp2]) == "loaded" and gamelog.verdict("nope", [lp2]) == "no attempt in these logs")

LOG3 = nl.join(["1.0: [MissionEditorLoadMenuV2] SelectMission: [User,x_ab]", "1.1: Failed to quick load mission header: [User,x_ab]", "5.0: [MissionManager] AfterLoad for mission x_abc"])
with tempfile.TemporaryDirectory() as tmp:
    lp3 = os.path.join(tmp, "Player.log")
    open(lp3, "w", encoding="utf-8").write(LOG3)
    check("gamelog verdict matches the mission name exactly: x_a is not x_abc (loaded) and not x_ab (header failed)", gamelog.verdict("x_a", [lp3]) == "no attempt in these logs", gamelog.verdict("x_a", [lp3]))
    check("gamelog verdict still finds the exact names", gamelog.verdict("x_abc", [lp3]) == "loaded" and gamelog.verdict("x_ab", [lp3]) == "header failed")
    check("gamelog verdict ignores case differences only", gamelog.verdict("X_ABC", [lp3]) == "loaded")

# ---- check_session: which replay is read ------------------------------------------------------------------------------------------------
import check_session

_rp = tempfile.mkdtemp()
_old_replays = (paths.REPLAYS, ac.REPLAYS)
paths.REPLAYS = ac.REPLAYS = _rp


def put_replay(stamp, mission, copies, mtime):
    name = f"2026-10-12T{stamp}_{mission}_Terrain1.acmi"
    with open(os.path.join(_rp, name), "w", encoding="utf-8") as fh:
        fh.write(ACMI + (nl + "#3.0" + nl + "B2,T=||10") * copies)
    os.utime(os.path.join(_rp, name), (mtime, mtime))
    return name


_ra = put_replay("10-00-00", "m", 2000, 1_000_000)   # the real run: oldest, longest
_rb = put_replay("10-05-00", "m", 1000, 2_000_000)   # a rerun
_rc = put_replay("10-06-00", "m", 0, 3_000_000)     # a restart: newest, tiny
put_replay("10-07-00", "m_other", 1000, 4_000_000)    # another mission whose name starts with m
_p = lambda n: os.path.join(_rp, n)
check("replay choice: with no record the newest replay that is not a tiny restart is read (the old rule read the tiny newest one)", check_session.choose_replay("m")[0] == _p(_rb), check_session.choose_replay("m")[0])
check("replay choice: the replay named in the headless record wins over a newer one", check_session.choose_replay("m", record={"runs": [{"mission": "m", "replay": _ra}]})[0] == _p(_ra))
for _title, _record in [
    ("latest run without a replay", {"runs": [{"mission": "m", "replay": _ra}, {"mission": "m", "replay": None}]}),
    ("latest run whose replay is missing", {"runs": [{"mission": "m", "replay": "gone.acmi"}]}),
]:
    try:
        check_session.choose_replay("m", record=_record)
        check(f"replay choice: {_title} fails instead of reading stale evidence", False)
    except FileNotFoundError:
        check(f"replay choice: {_title} fails instead of reading stale evidence", True)
check("replay choice: --replay NAME=path overrides everything", check_session.choose_replay("m", override=_p(_rc), record={"runs": [{"mission": "m", "replay": _ra}]})[0] == _p(_rc))
_drop_record = {"runs": [{"mission": "m", "replay": _rb, "player_altitude_drops": [{"name": "Player", "drop_m": 700, "from_s": 0, "to_s": 8}]},
                         {"mission": "m", "replay": _ra, "player_altitude_drops": []}]}
_drop_row = check_session.read_mission({"mission": "m", "predict": "p", "question": "q", "units": []}, logs=[], tol=400.0, record=_drop_record, override=_p(_rb))
check("check_session shows altitude drops for the selected replay's run", _drop_row.get("player_altitude_drops", [{}])[0].get("drop_m") == 700, str(_drop_row.get("player_altitude_drops")))
check("replay choice: the log's time window picks the replay recorded during that log (the largest in it)", check_session.choose_replay("m", windows=[(1_999_000, 2_001_000)])[0] == _p(_rb))
check("replay choice: a window that holds no replay falls back to the newest non-tiny", check_session.choose_replay("m", windows=[(10, 20)])[0] == _p(_rb))
check("replay choice: says how it chose", check_session.choose_replay("m", record={"runs": [{"mission": "m", "replay": _ra}]})[1] == "latest headless run" and check_session.choose_replay("m")[1].startswith("newest"))
try:
    check_session.choose_replay("nothing_here")
    check("replay choice: a mission with no replay is FileNotFoundError", False)
except FileNotFoundError:
    check("replay choice: a mission with no replay is FileNotFoundError", True)
_lg = os.path.join(_rp, "run.log")
open(_lg, "w", encoding="utf-8").write(nl.join(["0.5: start", "100.0: end"]))
os.utime(_lg, (5_000_000, 5_000_000))
_old_logs = check_session.headless.LOGS
check_session.headless.LOGS = _rp
check("check_session: only the latest run's log is selected", check_session.record_logs({"runs": [{"mission": "m", "log": "old.log"}, {"mission": "m", "log": "run.log"}]}, "m") == [_lg])
_good_log = os.path.join(_rp, "loaded.log")
open(_good_log, "w", encoding="utf-8").write("1.0: [MissionManager] AfterLoad for mission m\n2.0: [MissionManager] OnSceneLoaded for mission m\n")
_entry = {"mission": "m", "predict": "p", "question": "q", "units": []}
_run_record = {"runs": [{"mission": "m", "replay": _ra, "log": "loaded.log", "loaded": False, "exceptions": []}]}
_failed_load_row = check_session.read_rows([_entry], logs=None, tol=400.0, record=_run_record)[0]
check("check_session: headless loaded=false prevents a clean result even with replay and log", _failed_load_row["result"] == "headless run did not load")
_run_record["runs"][0]["loaded"] = True
_run_record["runs"][0]["exceptions"] = ["recorded exception after load"]
_record_exception_row = check_session.read_rows([_entry], logs=None, tol=400.0, record=_run_record)[0]
check("check_session: headless record exceptions prevent a clean result", "with 1 exception" in _record_exception_row["result"])
_run_record["runs"][0]["exceptions"] = []
_clean_record_row = check_session.read_rows([_entry], logs=None, tol=400.0, record=_run_record)[0]
check("check_session: a matching replay and loaded log are clean", _clean_record_row["result"] == "ran clean")
_cli_root = tempfile.mkdtemp()
_cli_dir = os.path.join(_cli_root, "test_cases", "cli_session")
os.makedirs(_cli_dir)
open(os.path.join(_cli_dir, "plan.json"), "w", encoding="utf-8").write(json.dumps({"missions": [_entry]}))
_run_record["runs"][0]["loaded"] = False
open(os.path.join(_cli_dir, "headless.json"), "w", encoding="utf-8").write(json.dumps(_run_record))
_old_repo, _old_argv = paths.REPO, sys.argv
import session as session_for_cli
paths.REPO = _cli_root
sys.argv = ["check_session.py", "cli_session", "--json"]
with contextlib.redirect_stdout(io.StringIO()) as _cli_output:
    _check_exit = check_session.main()
    _read_exit = session_for_cli.main(["read", "cli_session", "--json"])
sys.argv, paths.REPO = _old_argv, _old_repo
_saved_rows = json.load(open(os.path.join(_cli_dir, "results.json"), encoding="utf-8"))
check("check_session and session read CLIs both fail and preserve the failed result", _check_exit == 1 and _read_exit == 1 and _saved_rows[0]["result"] == "headless run did not load")
for _title, _record in [("no log", {"runs": [{"mission": "m", "log": None}]}),
                        ("missing log", {"runs": [{"mission": "m", "log": "gone.log"}]})]:
    try:
        check_session.record_logs(_record, "m")
        check(f"check_session: latest headless run with {_title} fails", False)
    except FileNotFoundError:
        check(f"check_session: latest headless run with {_title} fails", True)
check_session.headless.LOGS = _old_logs
_explicit_row = check_session.read_rows([{"mission": "m", "predict": "p", "question": "q", "units": []}], logs=[_lg], tol=400.0,
                                        record={"runs": [{"mission": "m", "replay": _ra, "log": "old.log"}]})[0]
check("check_session: explicit --log selects evidence independently of the headless record", _explicit_row["replay"]["choice"] != "latest headless run", str(_explicit_row.get("replay")))
check("check_session: a replay without logged load is not classified clean", _explicit_row["result"] == "replay exists, but the available logs do not confirm a load")
_missing_log_row = check_session.read_rows([{"mission": "m", "predict": "p", "question": "q", "units": []}], logs=[os.path.join(_rp, "gone.log")], tol=400.0)[0]
check("check_session: missing explicit log fails instead of reading another replay", "--log file not found" in _missing_log_row.get("error", ""))
check("check_session: missing or non-clean results fail the command", check_session.has_problem([]) and check_session.has_problem([{"result": "refused"}]) and not check_session.has_problem([{"result": "ran clean"}]))
_empty_replay = _p("empty.acmi")
open(_empty_replay, "w", encoding="utf-8").write("FileType=text/acmi/tacview\nFileVersion=2.2\n")
_empty_row = check_session.read_mission({"mission": "m", "predict": "p", "question": "q", "units": []}, logs=[], tol=400.0, override=_empty_replay)
check("check_session: a replay with no objects is an error", "recorded no objects" in _empty_row.get("error", ""))
_w = check_session.log_window(_lg)
check("replay choice: a log's window runs from (its end - its duration - slack) to (its end + slack)", _w[0] < 5_000_000 - 100 and _w[1] >= 5_000_000, str(_w))
_plan_rows = check_session.read_rows([{"mission": "m"}, {"mission": "m", "predict": "p", "question": "q", "units": []}], logs=[_lg], tol=400.0, record=None, overrides={})
check("check_session: one mission's error is recorded on its row and the others are still read", _plan_rows[0].get("error", "").startswith("KeyError") and "error" not in _plan_rows[1] and _plan_rows[1]["replay"] is not None, str(_plan_rows))
paths.REPLAYS, ac.REPLAYS = _old_replays

# ---- evidence: headless logs are archived and hashed; the replay file-name pattern and the generated-marker name are shared (review 13, T11) ----------------------------------
import evidence

_ev = tempfile.mkdtemp()
_saved = (paths.PLAYER_LOG, paths.PLAYER_LOG_PREV, paths.REPLAYS, paths.MISSIONS, paths.HEADLESS_LOGS if hasattr(paths, "HEADLESS_LOGS") else None, evidence.DEST, evidence.MANIFEST)
paths.PLAYER_LOG, paths.PLAYER_LOG_PREV = os.path.join(_ev, "none.log"), os.path.join(_ev, "none-prev.log")
paths.REPLAYS, paths.MISSIONS = os.path.join(_ev, "Replays"), os.path.join(_ev, "Missions")
paths.HEADLESS_LOGS = os.path.join(_ev, "headless-logs")
evidence.DEST, evidence.MANIFEST = os.path.join(_ev, "dest"), os.path.join(_ev, "manifest.json")
for d in (paths.REPLAYS, paths.MISSIONS, os.path.join(paths.HEADLESS_LOGS, "sessZ")):
    os.makedirs(d)
open(os.path.join(paths.HEADLESS_LOGS, "sessZ", "mZ-20261012T101010.log"), "w").write("0.1: log" + nl)
open(os.path.join(paths.HEADLESS_LOGS, "old_flat.log"), "w").write("0.2: log" + nl)
open(os.path.join(paths.REPLAYS, "2026-10-12T10-10-10_mZ_Terrain1.zip.acmi"), "wb").write(b"x" * 10)
with contextlib.redirect_stdout(io.StringIO()):
    evidence.archive()
_man = json.load(open(evidence.MANIFEST, encoding="utf-8"))["files"]
_hl = {k: v for k, v in _man.items() if v.get("kind") == "headless-log"}
check("evidence archive copies and hashes the headless logs (the folder per session and the old flat logs)", set(_hl) == {"headless-logs/sessZ/mZ-20261012T101010.log", "headless-logs/old_flat.log"}, str(sorted(_man)))
check("a headless log entry names its session and mission", _hl.get("headless-logs/sessZ/mZ-20261012T101010.log", {}).get("session") == "sessZ" and _hl.get("headless-logs/sessZ/mZ-20261012T101010.log", {}).get("mission") == "mZ", str(_hl))
with contextlib.redirect_stdout(io.StringIO()):
    _ok = evidence.verify()
check("evidence verify passes on the untouched archive", _ok == 0)
open(os.path.join(evidence.DEST, "headless-logs", "old_flat.log"), "a").write("tampered")
with contextlib.redirect_stdout(io.StringIO()):
    _bad = evidence.verify()
check("evidence verify notices a changed headless log", _bad == 1)
check("evidence reads a replay's mission with the pattern of acmi_objects.mission_of", all(evidence._replay_info(n)["mission"] == ac.mission_of(n) for n in ("2026-10-07T21-45-47_test_25c_objective_primeva_Terrain1.zip.acmi", "2026-10-12T10-10-10_mZ_Terrain_naval.acmi")))
os.makedirs(os.path.join(paths.MISSIONS, "mG"))
open(os.path.join(paths.MISSIONS, "mG", install.MARKER), "w").write("x")
_replay = "2026-10-12T10-10-10_mG_Terrain1.zip.acmi"
check("a replay of a mission that carries the install marker is a test", evidence._replay_info(_replay)["kind"] == "test")
_old_marker, install.MARKER = install.MARKER, ".other-marker"
check("the marker name is install.MARKER, not a copy of it", evidence._replay_info(_replay)["kind"] == "other")
install.MARKER = _old_marker
paths.PLAYER_LOG, paths.PLAYER_LOG_PREV, paths.REPLAYS, paths.MISSIONS, _hlogs, evidence.DEST, evidence.MANIFEST = _saved
if _hlogs is not None:
    paths.HEADLESS_LOGS = _hlogs

# ---- session generators: shared helpers, no generator imports another, regeneration is byte-identical (review 13, T12) -----------------------------------------------------
import glob
import importlib
import re
import session as session_mod

import sessionlib as sl

check("sessionlib holds the helpers the generators share", all(hasattr(sl, n) for n in ("MAP", "B", "P", "LEN", "land_sites", "land_lines", "water_lines", "flat_near", "center_of", "base", "wp", "road", "native_entry",
      "timers", "player_idle", "ai", "Marks", "variant", "set_seconds", "units_for", "sortie_s7", "sortie_s10")))
_gens = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_session*.py")))
_cross = [os.path.basename(g) for g in _gens if re.search(r"^\s*(import|from)\s+gen_session", open(g, encoding="utf-8").read(), re.M)]
check("no generator imports another generator (they import sessionlib)", not _cross, str(_cross))
check("vm.airbase_center reads the registry (one reader instead of three)", vm.airbase_center("Terrain1", "Maris Airport") == {"x": 13045.3, "y": vm.airbase_center("Terrain1", "Maris Airport")["y"], "z": 19568.5} and vm.airbase_center("Terrain1", "Nowhere") is None, str(vm.airbase_center("Terrain1", "Maris Airport")))

# Sessions 8 and 9 compile some missions from patterns; the patterns were corrected after those sessions were played (a convoy on rough ground, an airbase Fighter1 does not use), so
# those four missions are expected to differ from the as-played files; every other mission must regenerate byte for byte.
_PATTERN_FIXED = {"session8": {"s8_b_waves.json", "s8_c_carrier.json", "s8_e_defense.json"}, "session9": {"s9_e_defense.json"}}
_orig_session = session_mod.Session
_regen = tempfile.mkdtemp()


class _TempSession(_orig_session):
    def __init__(self, name, force=False, root=None, game=True):
        super().__init__(name, force=True, root=_regen, game=False)


session_mod.Session = _TempSession
_diff, _count, _skipped = [], 0, []
_old_argv = sys.argv
for _g in _gens:
    _n = re.search(r"gen_session(\d+)\.py$", _g).group(1)
    if not os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_cases", f"session{_n}")):
        _skipped.append(_n)   # a generator whose session has not been played yet
        continue
    _mod = importlib.import_module(f"gen_session{_n}")
    sys.argv = [_g]
    with contextlib.redirect_stdout(io.StringIO()):
        _mod.main()
    _played = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "test_cases", f"session{_n}", "missions")
    for _f in sorted(os.listdir(os.path.join(_regen, f"session{_n}", "missions"))):
        _count += 1
        if _f in _PATTERN_FIXED.get(f"session{_n}", ()):
            continue
        if open(os.path.join(_regen, f"session{_n}", "missions", _f), "rb").read() != open(os.path.join(_played, _f), "rb").read():
            _diff.append(f"session{_n}/{_f}")
sys.argv = _old_argv
session_mod.Session = _orig_session
check("every generator regenerates its as-played missions byte for byte (checked %d missions)" % _count, not _diff and _count >= 50, str(_diff))
check("only generator 23 (not yet run) is skipped by the regeneration check", _skipped == ["23"], str(_skipped))

# ---- session runner: stage, run headless, record, read, results.json ---------------------------------------------------------------------------------------------------------
import check_session
import headless as hl

_rt = tempfile.mkdtemp()
_calls = []


def _stage(name, force):
    _calls.append("stage")
    s = session_mod.Session(name, root=_rt, game=False)
    s.add("rA", mb.new_mission("a"), "qa", "pa")
    s.add("rB", mb.new_mission("b"), "qb", "pb")
    s.finish(["play it"])


def _runner(mission, cap=None, session=None, **kw):
    _calls.append(f"run {mission} cap={cap}")
    return {"mission": mission, "session": session, "stamp": "20261012T100000", "cap": 99.0, "log": os.path.join(hl.LOGS, session, mission + "-x.log"), "seconds": 1.0, "loaded": True,
            "finish": "Victory", "finish_at": 5.0, "exceptions": [], "exit": 1, "replay": None, "replays": []}


_old_logs = hl.LOGS
hl.LOGS = os.path.join(_rt, "hl")
_removed = []
with contextlib.redirect_stdout(io.StringIO()):
    _rows = session_mod.run_session("sessT", root=_rt, cap=77.0, stage=_stage, runner=_runner, archive=lambda: _calls.append("archive"), remover=lambda names: _removed.append(names))
check("run_session: archive, stage, one headless run per planned mission with the cap, archive, then remove the missions from the game", _calls == ["archive", "stage", "run rA cap=77.0", "run rB cap=77.0", "archive"] and _removed == [["rA", "rB"]], str(_calls) + str(_removed))
_res = json.load(open(os.path.join(_rt, "sessT", "results.json"), encoding="utf-8"))
check("run_session: results.json has one row per mission, as check_session would write it", [r["mission"] for r in _res] == ["rA", "rB"] and _rows == _res and all("result" in r for r in _res), str(_res)[:300])
_rec = json.load(open(os.path.join(_rt, "sessT", "headless.json"), encoding="utf-8"))
check("run_session: headless.json holds both runs", [r["mission"] for r in _rec["runs"]] == ["rA", "rB"])
try:
    session_mod.run_session("sessT", root=_rt, stage=_stage, runner=_runner, archive=lambda: None, remover=lambda names: None)
    check("run_session refuses a session that already has results unless forced", False)
except install.RefusedOverwrite:
    check("run_session refuses a session that already has results unless forced", True)
_calls.clear()
with contextlib.redirect_stdout(io.StringIO()):
    _flown = session_mod.run_session("sessF", root=_rt, headless=False, stage=lambda n, f: (_stage(n, f)), runner=_runner, archive=lambda: None, remover=lambda names: None)
check("run_session without headless only stages the session (the owner plays it)", _flown is None and _calls == ["stage"] and not os.path.exists(os.path.join(_rt, "sessF", "results.json")), str(_calls))
hl.LOGS = _old_logs

# ---- generated data: mission_builder.write is gone; build_example and extract_game_data have a check mode and a build stamp (review 13, T14 and T15) ---------------------------------
import build_example
import extract_game_data
import subprocess as _subp

check("mission_builder.write (the old test_cases writer) is removed; install is the one install path", not hasattr(mb, "write") and "write()" not in (mb.__doc__ or ""))
_ex = build_example.build_examples()
check("build_example builds both examples without writing anything", set(_ex) == {"heartland-units.json", "objective-chain.json"} and all(isinstance(v, dict) for v in _ex.values()))
_old_validate = build_example.vm.validate
build_example.vm.validate = lambda m: {"clean": False, "ok": False, "schema_errors": ["x"], "rule_failures": [], "rule_warnings": []}
try:
    build_example.build_examples()
    check("build_example refuses an invalid example with an explicit error (an assert vanishes under python -O)", False)
except build_example.ExampleInvalid:
    check("build_example refuses an invalid example with an explicit error (an assert vanishes under python -O)", True)
except AssertionError:
    check("build_example refuses an invalid example with an explicit error (an assert vanishes under python -O)", False, "AssertionError")
build_example.vm.validate = _old_validate
_exd = tempfile.mkdtemp()
with contextlib.redirect_stdout(io.StringIO()):
    check("build_example --check passes after the examples were written", build_example.main(["--write"], out_dir=_exd) == 0 and build_example.main(["--check"], out_dir=_exd) == 0)
    _p = os.path.join(_exd, "objective-chain.json")
    open(_p, "a", encoding="utf-8").write(" ")
    _bad = build_example.main(["--check"], out_dir=_exd)
    os.remove(os.path.join(_exd, "heartland-units.json"))
    _gone = build_example.main(["--check"], out_dir=_exd)
check("build_example --check fails when a committed example differs from what the script builds, or is missing", _bad == 1 and _gone == 1)
with contextlib.redirect_stdout(io.StringIO()):
    check("the committed examples are what build_example builds (python tools/build_example.py --write to refresh)", build_example.main(["--check"]) == 0)

_fake_out = {"weapon-mounts.json": {"WeaponMount": [{"key": "a"}]}, "aircraft-hardpoints.json": {"WeaponManager": {"X": []}}}
_cd = tempfile.mkdtemp()
with contextlib.redirect_stdout(io.StringIO()) as _buf:
    _w = extract_game_data.main([], extractor=lambda game: copy.deepcopy(_fake_out), build=lambda: "b" * 64, out_dir=_cd)
    _stamp = json.load(open(os.path.join(_cd, "extraction-build.json"), encoding="utf-8"))
    _c0 = extract_game_data.main(["--check"], extractor=lambda game: copy.deepcopy(_fake_out), build=lambda: "b" * 64, out_dir=_cd)
    _changed = copy.deepcopy(_fake_out)
    _changed["weapon-mounts.json"]["WeaponMount"].append({"key": "b"})
    _c1 = extract_game_data.main(["--check"], extractor=lambda game: _changed, build=lambda: "b" * 64, out_dir=_cd)
    _c2 = extract_game_data.main(["--check"], extractor=lambda game: copy.deepcopy(_fake_out), build=lambda: "c" * 64, out_dir=_cd)
    os.remove(os.path.join(_cd, "extraction-build.json"))
    _c3 = extract_game_data.main(["--check"], extractor=lambda game: copy.deepcopy(_fake_out), build=lambda: "b" * 64, out_dir=_cd)
check("extract_game_data writes the files and a build stamp (Assembly-CSharp.dll sha256, the sha256 of each file)", _w == 0 and _stamp["assembly_csharp_sha256"] == "b" * 64 and set(_stamp["files"]) == set(_fake_out), str(_stamp))
check("extract_game_data --check passes when nothing changed", _c0 == 0)
check("extract_game_data --check fails when the extraction differs from the files", _c1 == 1)
check("extract_game_data --check fails when the game build differs from the stamp, even if the data is equal", _c2 == 1)
check("extract_game_data --check fails when there is no stamp yet", _c3 == 1)
_env = dict(os.environ, NUCLEAR_OPTION_DIR=os.path.join(tempfile.gettempdir(), "no_such_game_folder_xyz"))
_r = _subp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_game_data.py"), "--check"], capture_output=True, text=True, env=_env)
check("extract_game_data --check without the game exits 2 with a message (no traceback)", _r.returncode == 2 and "Traceback" not in _r.stderr and "game" in (_r.stdout + _r.stderr).lower(), _r.stdout + _r.stderr)

# ---- extract_builtins: scene transforms, the comparison with the survey, write / --check / --compare with a fake extractor ----------------------------------------------------
import extract_builtins as eb
_nodes = {1: {"father": 0, "pos": (100.0, 0.0, 0.0), "rot": (0.0, 1.0, 0.0, 0.0), "scl": (1.0, 1.0, 1.0)},   # a parent turned 180 degrees about y
          2: {"father": 1, "pos": (10.0, 5.0, 0.0), "rot": (0.0, 0.0, 0.0, 1.0), "scl": (1.0, 1.0, 1.0)}}
_wp, _wr = eb.world_transform(_nodes, 2)
check("extract_builtins composes a child under a rotated parent (10 m east of a parent turned 180 degrees is 10 m west of it)", abs(_wp[0] - 90.0) < 1e-6 and abs(_wp[1] - 5.0) < 1e-6 and abs(_wp[2]) < 1e-6, str(_wp))
check("extract_builtins heading: an object under a parent turned 180 degrees faces 180, an unrotated one faces 0", eb.heading_deg(_wr) == 180.0 and eb.heading_deg((0.0, 0.0, 0.0, 1.0)) == 0.0, str(eb.heading_deg(_wr)))
_row = lambda n, t, x, z: {"map_unit_name": n, "scene_name": t, "type": t, "script": "Building", "position": {"x": x, "y": 1.0, "z": z}, "heading_deg": 0.0}
_fake_rows = {"Terrain1": [_row("<MAP_UNIT>++shelter1", "shelter1", 10.0, 20.0), _row("<MAP_UNIT>++shelter1_1", "shelter1", 500.0, 600.0)], "Terrain_naval": [_row("<MAP_UNIT>++Helipad", "Helipad", 1.0, 2.0)]}
_doc = eb.document("a" * 64, _fake_rows)
check("extract_builtins document: counts per type and totals per map", _doc["maps"]["Terrain1"]["counts"] == {"shelter1": 2} and _doc["maps"]["Terrain1"]["total"] == 2 and _doc["assembly_csharp_sha256"] == "a" * 64)
_sv = lambda i, t, x, z: {"id": "buildings:" + i, "type": t, "original_name": i, "position": {"x": x, "y": 1.0, "z": z}}
_cmp = eb.compare(_doc, {"Terrain1": [_sv("s@2,4", "shelter1", 10.4, 20.0), _sv("far", "shelter1", 900.0, 900.0)], "Terrain_naval": [_sv("h", "Helipad", 1.0, 2.0)]})
check("extract_builtins compare: a match within a metre, one building only in the game, one only in the survey, names counted separately",
      _cmp["Terrain1"]["matched"] == 1 and _cmp["Terrain1"]["in_game_not_in_survey"] == ["<MAP_UNIT>++shelter1_1"] and _cmp["Terrain1"]["in_survey_not_in_game"] == ["buildings:far"]
      and _cmp["Terrain1"]["names_equal"] == 0 and _cmp["Terrain_naval"]["matched"] == 1, str(_cmp))
check("extract_builtins compare: the same type nearby but not within the tolerance is not a match", eb.compare(_doc, {"Terrain1": [_sv("n", "shelter1", 14.0, 20.0)], "Terrain_naval": []})["Terrain1"]["matched"] == 0)
import tempfile as _tf2
with _tf2.TemporaryDirectory() as _bd:
    _w = eb.main([], extractor=lambda g: copy.deepcopy(_fake_rows), build=lambda: "b" * 64, out_dir=_bd)
    _c0 = eb.main(["--check"], extractor=lambda g: copy.deepcopy(_fake_rows), build=lambda: "b" * 64, out_dir=_bd)
    _ch = copy.deepcopy(_fake_rows); _ch["Terrain1"][0]["position"]["x"] = 11.0
    _c1 = eb.main(["--check"], extractor=lambda g: _ch, build=lambda: "b" * 64, out_dir=_bd)
    _c2 = eb.main(["--check"], extractor=lambda g: copy.deepcopy(_fake_rows), build=lambda: "c" * 64, out_dir=_bd)
    _c3 = eb.main(["--check"], extractor=lambda g: copy.deepcopy(_fake_rows), build=lambda: "b" * 64, out_dir=os.path.join(_bd, "none"))
    check("extract_builtins writes the file with the game build stamp", _w == 0 and json.load(open(os.path.join(_bd, eb.FILE)))["assembly_csharp_sha256"] == "b" * 64)
    check("extract_builtins --check passes when nothing changed", _c0 == 0)
    check("extract_builtins --check fails when a position differs", _c1 == 1)
    check("extract_builtins --check fails when the game build differs, even if the data is equal", _c2 == 1)
    check("extract_builtins --check fails when there is no file yet", _c3 == 1)
    for _m, _list in (("Terrain1", [_sv("a", "shelter1", 10.0, 20.0), _sv("b", "shelter1", 500.0, 600.0)]), ("Terrain_naval", [_sv("h", "Helipad", 1.0, 2.0)])):
        json.dump({"entities": _list}, open(os.path.join(_bd, _m + ".json"), "w"))
    check("extract_builtins --compare exits 0 when every building matches", eb.main(["--compare"], out_dir=_bd) == 0)
    json.dump({"entities": [_sv("a", "shelter1", 10.0, 20.0)]}, open(os.path.join(_bd, "Terrain1.json"), "w"))
    check("extract_builtins --compare exits 1 when a building is missing from the survey", eb.main(["--compare"], out_dir=_bd) == 1)
_r = _subp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "extract_builtins.py"), "--check"], capture_output=True, text=True, env=_env)
check("extract_builtins --check without the game exits 2 with a message (no traceback)", _r.returncode == 2 and "Traceback" not in _r.stderr and "game" in (_r.stdout + _r.stderr).lower(), _r.stdout + _r.stderr)

# ---- compat: the manifest, the stamps in the data files, the installed game ----------------------------------------------------------------------------------------
import compat
_man = compat.read_json("compatibility.json")
check("compat: the stamps in the data files agree with compatibility.json", all(r["ok"] for r in compat.check()), str(compat.check()))
check("compat: an installed game with another build is reported, the same build is not", not all(r["ok"] for r in compat.check("f" * 64)) and all(r["ok"] for r in compat.check(_man["game"]["assembly_csharp_sha256"])))
_bad = copy.deepcopy(_man); _bad["game"]["assembly_csharp_sha256"] = "0" * 64
check("compat: a manifest that names another build than the stamps fails for every stamped file", [r["ok"] for r in compat.check(manifest=_bad)] == [False] * len(_man["stamped_files"]))
_bad2 = copy.deepcopy(_man); _bad2["stamped_files"].append({"file": "candidates/no-such-file.json", "key": "assembly_csharp_sha256", "covers": "x"})
check("compat: a stamped file that is missing fails instead of raising", compat.check(manifest=_bad2)[-1]["ok"] is False)
_r = _subp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compat.py"), "--installed"], capture_output=True, text=True, env=dict(os.environ, NUCLEAR_OPTION_DIR=os.path.join(tempfile.gettempdir(), "no_such_game_folder_xyz")))
check("compat --installed without the game exits 2 with a message (no traceback)", _r.returncode == 2 and "Traceback" not in _r.stderr and "game" in (_r.stdout + _r.stderr).lower(), _r.stdout + _r.stderr)

# ---- schema_coverage: reading the fields of a game class, the report, --check ---------------------------------------------------------------------------------------
import schema_coverage as sc
_cs = """using System;
[Serializable]
public class Outer
{
	public string a;

	[NonSerialized]
	public string skipped;

	[JsonProperty("Renamed")]
	public string private_name = "";

	public int Computed => 3;

	public static int Counter;

	public List<string> items = new List<string>();

	[Serializable]
	public struct Inner
	{
		public string innerField;

		public void Method()
		{
			int local = 1;
		}
	}

	public float afterInner;

	public string Method2()
	{
		return a;
	}
}
"""
with tempfile.TemporaryDirectory() as _sd:
    _cp = os.path.join(_sd, "Outer.cs")
    open(_cp, "w", encoding="utf-8").write(_cs)
    check("schema_coverage reads the serialized fields of a class: not NonSerialized, not computed, not static, the JsonProperty name, and not those of a nested type",
          sc.class_fields(_cp, "Outer") == ["a", "Renamed", "items", "afterInner"], str(sc.class_fields(_cp, "Outer")))
    check("schema_coverage reads the fields of a nested struct apart from its owner", sc.class_fields(_cp, "Inner") == ["innerField"], str(sc.class_fields(_cp, "Inner")))
_cdoc = json.load(open(sc.FILE, encoding="utf-8"))
check("schema_coverage --report prints the committed file without the game and exits 0", sc.main(["--report"]) == 0)
check("schema_coverage: the schema half of schema/coverage.json is what the schema says now", sc.schema_side(_cdoc) == [], str(sc.schema_side(_cdoc)))
_bad = copy.deepcopy(_cdoc); _bad["sections"][0]["schema_properties"].append("invented")
check("schema_coverage: a coverage file that no longer matches the schema is reported by section", sc.schema_side(_bad) == [_bad["sections"][0]["path"]])
with tempfile.TemporaryDirectory() as _cd2:
    _cf = os.path.join(_cd2, "coverage.json")
    _same = lambda: copy.deepcopy(_cdoc["sections"])
    _w2 = sc.main([], computer=_same, build=lambda: "b" * 64, path=_cf)
    _k0 = sc.main(["--check"], computer=_same, build=lambda: "b" * 64, path=_cf)
    _chg = copy.deepcopy(_cdoc["sections"]); _chg[0]["game_fields"].append("NewField")
    _k1 = sc.main(["--check"], computer=lambda: _chg, build=lambda: "b" * 64, path=_cf)
    _k2 = sc.main(["--check"], computer=_same, build=lambda: "c" * 64, path=_cf)
    check("schema_coverage writes the file with the build stamp", _w2 == 0 and json.load(open(_cf))["assembly_csharp_sha256"] == "b" * 64)
    check("schema_coverage --check passes when nothing changed", _k0 == 0)
    check("schema_coverage --check fails when a game class gained a field", _k1 == 1)
    check("schema_coverage --check fails when the game build differs", _k2 == 1)
    check("schema_coverage --check without the game exits 2", sc.main(["--check"], computer=_same, build=lambda: None, path=_cf) == 2)

# ---- matrix: passed / failed / not run, by the tools' exit codes ------------------------------------------------------------------------------------------------------
import matrix as mx
check("matrix: exit 0 is passed, 1 is failed, 2 is not run only for a check that needs the game (a hermetic check that exits 2 failed)",
      mx.status_of(0, False) == "passed" and mx.status_of(1, True) == "failed" and mx.status_of(2, True) == "not run" and mx.status_of(2, False) == "failed" and mx.status_of(124, True) == "failed")
_fake = [("h-ok", ["x"], False), ("h-bad", ["y"], False), ("g-missing", ["z"], True), ("g-ok", ["w"], True)]
_codes = {"x": 0, "y": 1, "z": 2, "w": 0}
_rep = mx.collect(_fake, runner=lambda cmd: (_codes[cmd[0]], "line one last line"), build=lambda: None)
check("matrix: the report tallies passed, failed and not run, and records the game block and the commit", _rep["summary"] == {"passed": 2, "failed": 1, "not run": 1} and _rep["game"]["installed_matches_manifest"] is None
      and _rep["game"]["manifest_version"] and "commit" in _rep and [r["status"] for r in _rep["checks"]] == ["passed", "failed", "not run", "passed"], str(_rep["summary"]))
_same = mx.collect(_fake[:1], runner=lambda cmd: (0, ""), build=lambda: _rep["game"]["manifest_assembly_csharp_sha256"])
check("matrix: an installed build equal to the manifest's is reported as matching, another as not", _same["game"]["installed_matches_manifest"] is True and mx.collect(_fake[:1], runner=lambda cmd: (0, ""), build=lambda: "f" * 64)["game"]["installed_matches_manifest"] is False)
_orig = mx.CHECKS
import contextlib as _cl, io as _io
try:
  with _cl.redirect_stdout(_io.StringIO()):
    mx.CHECKS = _fake
    with tempfile.TemporaryDirectory() as _md:
        _out = os.path.join(_md, "r.json")
        _e1 = mx.main(["--output", _out], runner=lambda cmd: (_codes[cmd[0]], ""), build=lambda: None)
        _saved = json.load(open(_out))
    mx.CHECKS = [c for c in _fake if c[0] != "h-bad"]
    _e2 = mx.main([], runner=lambda cmd: (_codes[cmd[0]], ""), build=lambda: None)
    _e3 = mx.main(["--require-game"], runner=lambda cmd: (_codes[cmd[0]], ""), build=lambda: None)
    _e4 = mx.main(["--only", "nope"], runner=lambda cmd: (0, ""), build=lambda: None)
finally:
    mx.CHECKS = _orig
check("matrix: exit 1 when something failed, and --output writes the report", _e1 == 1 and _saved["summary"]["failed"] == 1)
check("matrix: a check that was not run is not a failure unless --require-game (then exit 2)", _e2 == 0 and _e3 == 2)
check("matrix: an unknown check id is a usage error (exit 2)", _e4 == 2)
check("matrix: every check id is unique and the hermetic ones come first", len({c[0] for c in _orig}) == len(_orig) and [c[2] for c in _orig] == sorted(c[2] for c in _orig))

# ---- survey_builtin_missions: summary of a mission text, write / --check / --export with a fake extractor --------------------------------------------------------------
import survey_builtin_missions as sbm
_ex = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "examples", "objective-chain.json"), encoding="utf-8-sig").read()
_sr = sbm.summarize("chain", _ex)
check("survey_builtin_missions: a JsonVersion 6 mission gets counts, the types used, a validator verdict and a graph summary", _sr["json_version"] == 6 and _sr["counts"]["aircraft"] == 3 and "ReachWaypoints" in _sr["objective_types"] and isinstance(_sr["verdict"], dict) and _sr["verdict"]["ok"] is True and "problems" in _sr["graph"], str(_sr)[:300])
_old = json.loads(_ex); _old["JsonVersion"] = 5
check("survey_builtin_missions: an older JsonVersion is recorded as one the game converts, not validated", "converts" in sbm.summarize("old", json.dumps(_old))["verdict"] and "graph" not in sbm.summarize("old", json.dumps(_old)))
check("survey_builtin_missions: text that is not JSON, or has NaN, is recorded as unreadable and does not raise", "parse_error" in sbm.summarize("bad", "{") and "parse_error" in sbm.summarize("nan", '{"JsonVersion": NaN}') and "parse_error" in sbm.summarize("list", "[1]"))
_texts = [("b", _ex), ("a", json.dumps(_old))]
import contextlib as _cl2, io as _io2
with tempfile.TemporaryDirectory() as _bd2, tempfile.TemporaryDirectory() as _ed, _cl2.redirect_stdout(_io2.StringIO()):
    _w3 = sbm.main([], extractor=lambda g: _texts, build=lambda: "b" * 64, out_dir=_bd2, resources_hash="r" * 64)
    _saved3 = json.load(open(os.path.join(_bd2, sbm.FILE)))
    _k3 = sbm.main(["--check"], extractor=lambda g: _texts, build=lambda: "b" * 64, out_dir=_bd2, resources_hash="r" * 64)
    _k4 = sbm.main(["--check"], extractor=lambda g: _texts[:1], build=lambda: "b" * 64, out_dir=_bd2, resources_hash="r" * 64)
    _k5 = sbm.main(["--check"], extractor=lambda g: _texts, build=lambda: "c" * 64, out_dir=_bd2, resources_hash="r" * 64)
    _x = sbm.main(["--export", _ed], extractor=lambda g: _texts, build=lambda: "b" * 64, out_dir=_bd2, resources_hash="r" * 64)
    _exported = sorted(os.listdir(_ed))
check("survey_builtin_missions writes a summary with totals, stamped with the build and sorted by name", _w3 == 0 and _saved3["totals"] == {"missions": 2, "json_version_6": 1, "older_json_version": 1, "unreadable": 0, "valid": 1, "with_schema_errors": 0, "with_unknown_fields": 0, "with_graph_problems": 0} and [m["name"] for m in _saved3["missions"]] == ["a", "b"] and _saved3["assembly_csharp_sha256"] == "b" * 64, str(_saved3["totals"]))
check("survey_builtin_missions --check passes when nothing changed and fails when a mission or the build differs", _k3 == 0 and _k4 == 1 and _k5 == 1)
check("survey_builtin_missions --export writes the mission files outside the repository", _x == 0 and _exported == ["a.json", "b.json"], str(_exported))
check("survey_builtin_missions --export into the repository is refused (the missions are the game developer's content)", sbm.main(["--export", os.path.join(os.path.dirname(os.path.abspath(__file__)), "exported")], extractor=lambda g: _texts, build=lambda: "b" * 64) == 2 and not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "exported")))
_r2 = _subp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_builtin_missions.py"), "--check"], capture_output=True, text=True, env=_env)
check("survey_builtin_missions --check without the game exits 2 with a message (no traceback)", _r2.returncode == 2 and "Traceback" not in _r2.stderr and "game" in (_r2.stdout + _r2.stderr).lower(), _r2.stdout + _r2.stderr)

# ---- one command-line convention (review 13, T16): Usage line, argparse (--help exits 0, a bad flag exits 2), --json where results are printed, positional session ------------------
import ast as _ast
_HERE = os.path.dirname(os.path.abspath(__file__))
CLI_TOOLS = ("acmi_check", "acmi_objects", "build_example", "check_run", "check_session", "compat", "decompile_game", "evidence", "extract_builtins", "extract_game_data", "gamelog", "headless", "index", "maps", "matrix", "mission_diff",
             "nom", "paths", "promote_loadout_registries", "schema_coverage", "session", "survey_builtin_missions", "survey_missions", "validate_mission")


def cli(tool, *args):
    return _subp.run([sys.executable, os.path.join(_HERE, tool + ".py")] + list(args), capture_output=True, text=True, timeout=120)


for _t in CLI_TOOLS:
    _doc = _ast.get_docstring(_ast.parse(open(os.path.join(_HERE, _t + ".py"), encoding="utf-8").read())) or ""
    check(f"{_t}: the docstring has a 'Usage: python tools/{_t}.py' line", re.search(r"^\s*(Usage|CLI):\s+python tools/" + _t + r"\.py", _doc, re.M) is not None, _doc[:120])
    _h = cli(_t, "--help")
    check(f"{_t}: --help exits 0 and prints usage (argparse)", _h.returncode == 0 and "usage:" in _h.stdout.lower(), _h.stdout[:100] + _h.stderr[:200])
    _b = cli(_t, "--no-such-flag-xyz")
    check(f"{_t}: an unknown flag is a usage error (exit 2) without a traceback", _b.returncode == 2 and "Traceback" not in _b.stderr, f"{_b.returncode} {_b.stderr[-200:]}")
for _t in ("acmi_objects", "check_session", "evidence", "gamelog", "headless", "mission_diff", "nom", "paths", "survey_missions", "validate_mission", "session"):
    _sub = {"evidence": ["list"], "nom": ["list"], "session": ["read"]}.get(_t, [])
    check(f"{_t}: --json is a documented flag", "--json" in cli(_t, *_sub, "--help").stdout)
_pj = cli("paths", "--json")
check("paths --json prints the folders as JSON", _pj.returncode == 0 and {"REPO", "GAME_DATA", "ARCHIVE"} <= {r["name"] for r in json.loads(_pj.stdout)}, _pj.stdout[:200] + _pj.stderr[:200])
_ej = cli("evidence", "list", "--json")
check("evidence list --json prints the manifest rows as JSON", _ej.returncode == 0 and isinstance(json.loads(_ej.stdout), list) and json.loads(_ej.stdout), _ej.stderr[:200])
with tempfile.TemporaryDirectory() as _tj:
    _lg = os.path.join(_tj, "Player.log")
    open(_lg, "w", encoding="utf-8").write("1.0: [MissionManager] AfterLoad for mission m_one" + nl + "2.0: Could not find bogus" + nl)
    _gj = cli("gamelog", "m_one", "--log", _lg, "--json")
    _gd = json.loads(_gj.stdout) if _gj.stdout.strip().startswith(("{", "[")) else {}
    check("gamelog MISSION --log FILE --json prints the verdict and the loads as JSON", _gj.returncode == 0 and _gd.get("verdicts", {}).get("m_one") == "loaded" and _gd.get("loads"), _gj.stdout[:200] + _gj.stderr[:200])
    _gl = cli("gamelog", "--log", _lg, "--json")
    check("gamelog --log FILE --json lists the loads", _gl.returncode == 0 and json.loads(_gl.stdout)["loads"][0]["mission"] == "m_one", _gl.stdout[:200] + _gl.stderr[:200])
    _rp = os.path.join(_tj, "x_Terrain1.acmi")
    open(_rp, "w", encoding="utf-8").write(ACMI)
    _oj = cli("acmi_objects", _rp, "--json")
    check("acmi_objects PATH --json prints one row per object", _oj.returncode == 0 and len(json.loads(_oj.stdout)) == 3, _oj.stdout[:200] + _oj.stderr[:200])
import headless as _hl2
check("headless takes the session name as a positional argument (like check_session) and still accepts --session", _hl2.resolve_targets(["session9"], None)[0] == "session9" and _hl2.resolve_targets(["session9"], None)[1] == [e["mission"] for e in json.load(open(os.path.join(_HERE, "..", "test_cases", "session9", "plan.json"), encoding="utf-8"))["missions"]]
      and _hl2.resolve_targets([], "session9") == _hl2.resolve_targets(["session9"], None) and _hl2.resolve_targets(["some_mission", "other"], None) == (None, ["some_mission", "other"]))
check("a headless target that is neither a session nor given as a mission name list stays a mission name", _hl2.resolve_targets(["session999_nonexistent"], None) == (None, ["session999_nonexistent"]))

# ---- install guard -----------------------------------------------------------------------------------------------------------------------
m1, m2 = mb.new_mission("one"), mb.new_mission("two")
with tempfile.TemporaryDirectory() as tmp:
    f = install.install_mission("t", m1, tmp)
    check("install writes the mission, meta and marker", all(os.path.exists(os.path.join(f, n)) for n in ("t.json", "meta.json", install.MARKER)))
    install.install_mission("t", m2, tmp)  # ours and unchanged: replaced
    check("a generated, unchanged folder is replaced", json.load(open(os.path.join(f, "t.json")))["missionSettings"]["description"] == "two")
    with open(os.path.join(f, "t.json"), "a") as fh:  # the user re-saves it in the editor
        fh.write(" ")
    try:
        install.install_mission("t", m1, tmp)
        check("an edited folder is refused", False)
    except install.RefusedOverwrite:
        check("an edited folder is refused", True)
    os.makedirs(os.path.join(tmp, "user"))
    open(os.path.join(tmp, "user", "user.json"), "w").write("{}")
    try:
        install.install_mission("user", m1, tmp)
        check("a folder without the marker is refused", False)
    except install.RefusedOverwrite:
        check("a folder without the marker is refused", True)

# ---- mission_builder ----------------------------------------------------------------------------------------------------------------------
LAND = None
for x in range(-30000, 30000, 1000):
    for z in range(-30000, 30000, 1000):
        if terrain.is_flat_land("Terrain1", x, z):
            LAND = (x, z)
            break
    if LAND:
        break
v = mb.place_vehicle("MBT1", "V", LAND[0], LAND[1])
h = terrain.height_at("Terrain1", *LAND)
check("place_vehicle puts the vehicle 3 m above the heightmap", abs(v["globalPosition"]["y"] - (h + 3)) < 1e-6)
try:
    mb.place_vehicle("MBT1", "V", 500, 500)
    check("place_vehicle refuses water", False)
except ValueError:
    check("place_vehicle refuses water", True)
try:
    mb.place_ship("Destroyer1", "S", LAND[0], LAND[1], map_name="Terrain1")
    check("place_ship refuses land", False)
except ValueError:
    check("place_ship refuses land", True)
c = mb.new_mission("chain")
mb.add_player(c)
c["objectives"][0]["Outcomes"] = ["Go"]
c["objectives"].append(mb.reach_waypoints("W", "Boscali", [(0, 0, 0)]))
c["outcomes"].append(mb.start_objective("Go", ["W"]))
r = vm.validate(c)
check("builder objective chain validates with no schema error or dangling reference", r["ok"] and "references-exist" not in {w["id"] for w in r["rule_warnings"]}, str(r["schema_errors"]))
check("new_mission can build for Ignus", mb.new_mission("n", map_name="Terrain_naval")["MapKey"]["Path"] == "Terrain_naval")
check("terrain.is_open_water agrees with the validator rule on open sea", terrain.is_open_water("Terrain_naval", -90000, -50000, 100) is True or terrain.in_bounds("Terrain_naval", -90000, -50000) is False)

# ---- session staging and reading ------------------------------------------------------------------------------------------------------
import session
import check_session
with tempfile.TemporaryDirectory() as tmp:
    ss = session.Session("sx", root=tmp, game=False)
    ent = ss.add("sx_a", mb.new_mission("one"), "q", "p", units=[{"name": "U", "type": "MBT1", "x": 0, "z": 0, "note": "n"}])
    ss.finish(["step"])
    plan = json.load(open(os.path.join(tmp, "sx", "plan.json")))
    check("session plan lists the mission with the validator's findings", plan["missions"][0]["mission"] == "sx_a" and "warnings" in plan["missions"][0]["validator"] and os.path.exists(os.path.join(tmp, "sx", "missions", "sx_a.json")))
    check("session plan records creation time, Git commit and installed game build hash", bool(plan.get("created_utc")) and len(plan.get("git_commit") or "") == 40 and "game_assembly_sha256" in plan)
    open(os.path.join(tmp, "sx", "results.json"), "w").write("{}")
    try:
        session.Session("sx", root=tmp, game=False)
        check("a session with results is not rewritten", False)
    except install.RefusedOverwrite:
        check("a session with results is not rewritten", True)
    row = check_session.read_mission(ent, [lp], 400.0)
    check("check_session reports 'no attempt' and no replay for a mission that was never played", row["log"] == "no attempt in these logs" and row["replay"] is None, str(row))
    install.install_mission("u16", m1, tmp, encoding="utf-16")
    check("a mission written as UTF-16 is installed as UTF-16", open(os.path.join(tmp, "u16", "u16.json"), "rb").read(2) in (bytes([255, 254]), bytes([254, 255])))

# ---- every objective and outcome builder produces a mission the schema accepts ----------------------------------------------------------------------
mt = mb.new_mission("all builders")
mb.add_player(mt)
mt["objectives"] += [mb.destroy_units("a", "Boscali", []), mb.spot_unit("b", "Boscali", []), mb.capture_airbase("c", "Boscali", ["Maris Airport"]), mb.complete_other("d", "Boscali", ["a"]),
                     mb.dialogue_box("e", "Boscali", "t", "b"), mb.reach_units("f", "Boscali", ["x"]), mb.crash_aircraft("g", "Boscali"), mb.successful_sortie("h", "Boscali"),
                     mb.wait_seconds("w", "Boscali", 1), mb.reach_waypoints("r", "Boscali", [(0, 0, 0)])]
mt["outcomes"] += [mb.stop_or_complete("o1", ["a"]), mb.remove_unit("o2", []), mb.reveal_unit("o3", []), mb.give_score("o4", 5000), mb.modify_airbase("o5", "Maris Airport", capturable=True),
                   mb.modify_environment("o6", weather=0.5), mb.modify_faction("o7", aiAircraftLimit=8.0), mb.show_message("o8", "hi"), mb.end_game("o9"), mb.spawn_unit("o10", []),
                   mb.start_objective("o11", ["a"])]
rt = vm.validate(mt)
check("every builder's objective and outcome passes the schema", rt["ok"] and not rt["schema_errors"], str(rt["schema_errors"]))
try:
    mb.modify_faction("bad", notAField=1.0)
    check("modify_faction refuses an unknown field", False)
except ValueError:
    check("modify_faction refuses an unknown field", True)

try:
    mb.waypoint(0, 0, 0, "")
    check("mission_builder.waypoint refuses an empty label", False)
except ValueError:
    check("mission_builder.waypoint refuses an empty label", True)
check("mission_builder.waypoint writes the editor's label by default", mb.waypoint(1, 2, 3)["objective"] == "Unit Spawn")

# ---- survey and diff -----------------------------------------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    for name in ("good", "x_claude"):
        d = os.path.join(tmp, name)
        os.makedirs(d)
        json.dump(m1, open(os.path.join(d, name + ".json"), "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_missions.py"), tmp], capture_output=True).stdout.decode("utf-8", "replace")
    check("survey skips AI-written missions by default", out.startswith("missions read: 1 "), out[:60])
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_missions.py"), tmp, "--include-ai"], capture_output=True).stdout.decode("utf-8", "replace")
    check("survey --include-ai reads them", out.startswith("missions read: 2 "), out[:60])
    a, b = os.path.join(tmp, "a.json"), os.path.join(tmp, "b.json")
    ma, mb2 = mb.new_mission("d"), mb.new_mission("d")
    ma["vehicles"].append(mb.vehicle_unit("MBT1", "V1", 0, 0, 0))
    mb2["vehicles"] = [mb.vehicle_unit("MBT1", "V0", 5, 0, 5), mb.vehicle_unit("MBT1", "V1", 0, 0, 0)]  # a unit inserted in front of V1
    json.dump(ma, open(a, "w"))
    json.dump(mb2, open(b, "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "mission_diff.py"), a, b], capture_output=True).stdout.decode("utf-8", "replace")
    check("mission_diff pairs list items by name: one added unit is one difference", "1 difference(s)" in out, out[-200:])

    dup_a, dup_b = os.path.join(tmp, "da.json"), os.path.join(tmp, "db.json")
    md1, md2 = mb.new_mission("d"), mb.new_mission("d")
    md1["vehicles"] = [mb.vehicle_unit("MBT1", "V", 0, 0, 0), mb.vehicle_unit("MBT1", "V", 9, 0, 9)]
    md2["vehicles"] = [mb.vehicle_unit("MBT1", "V", 0, 0, 0)]
    json.dump(md1, open(dup_a, "w"))
    json.dump(md2, open(dup_b, "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "mission_diff.py"), dup_a, dup_b], capture_output=True).stdout.decode("utf-8", "replace")
    check("mission_diff does not hide a duplicated name", "difference(s)" in out and "0 difference(s)" not in out, out[-200:])

# ---- names, replay selection ----------------------------------------------------------------------------------------------------------
for bad in ("..", "a/b", "a:b", "x..y", ""):
    try:
        install.install_mission(bad, m1, tempfile.gettempdir())
        check(f"install refuses the name {bad!r}", False)
    except ValueError:
        check(f"install refuses the name {bad!r}", True)
try:
    ac.find("anything", 0)
    check("replay selection refuses nth 0", False)
except ValueError:
    check("replay selection refuses nth 0", True)
check("mission_of reads the mission from a replay file name", ac.mission_of("2026-10-07T21-45-47_test_25c_objective_primeva_Terrain1.zip.acmi") == "test_25c_objective_primeva")

import headless
import io
import contextlib
from nomlib import graph as ngraph


def chain_mission(n=3, secs=20.0, delay=0.0, end_after_last=True):
    """Mission Start -> W1 -> W2 -> ... -> Wn (each WaitSeconds secs), the last one lists an EndGame outcome."""
    m = mb.new_mission("chain fixture")
    names = [f"W{i + 1}" for i in range(n)]
    m["objectives"][0]["Outcomes"] = ["start W1"]
    m["outcomes"].append(mb.start_objective("start W1", ["W1"]))
    for i, w in enumerate(names):
        outs = []
        if i + 1 < n:
            m["outcomes"].append(mb.start_objective(f"start {names[i + 1]}", [names[i + 1]]))
            outs = [f"start {names[i + 1]}"]
        elif end_after_last:
            m["outcomes"].append(mb.end_game("end", True, delay))
            outs = ["end"]
        m["objectives"].append(mb.wait_seconds(w, "Boscali", secs, outs))
    return m


check("headless: the end time of a 3 x 20 s chain is 60 s, not 20 s (the old cap used the longest single timer)", headless.mission_end_time(chain_mission()) == 60.0)
check("headless: the end time adds the EndGame delay", headless.mission_end_time(chain_mission(delay=7.0)) == 67.0)
_complete = chain_mission(2, 20.0, end_after_last=False)
_complete["objectives"].append(mb.complete_other("Both", "Boscali", ["W1", "W2"], ["end"]))
_complete["objectives"][0]["Outcomes"].append("start both")
_complete["outcomes"].extend([mb.start_objective("start both", ["Both"]), mb.end_game("end", True)])
check("headless: CompleteOtherObjective with timed targets gives an automatic cap", headless.mission_end_time(_complete) == 40.0)
_fall = {"a": {"props": {"Name": "display name", "Type": "Air+FixedWing"}, "first": (100, 200, 1000, 0), "samples": [(0, 100, 200, 1000), (4, 100, 200, 700), (8, 100, 200, 300)]}}
_player = [{"UniqueName": "Player", "globalPosition": {"x": 100, "z": 200}}]
check("headless: replay flags a steep player altitude drop by spawn position, even when its display name differs", headless.player_altitude_drops(_fall, _player)[0]["drop_m"] == 700)
check("headless: no EndGame outcome means the end time is unknown (None), so a cap is required", headless.mission_end_time(chain_mission(end_after_last=False)) is None)
_player_end = chain_mission(2, 10.0, end_after_last=False)
_player_end["objectives"].append(mb.reach_waypoints("R", "Boscali", [(0, 0, 0)], outcomes=["end"]))
_player_end["outcomes"].append(mb.start_objective("start R", ["R"]))
_player_end["outcomes"].append(mb.end_game("end", True, 0.0))
_player_end["objectives"][2]["Outcomes"].append("start R")
check("headless: an EndGame that only a player can fire (time unknown) makes the end time None", headless.mission_end_time(_player_end) is None)
_player_end["objectives"].append(mb.wait_seconds("Failsafe", "Boscali", 90.0, ["end"]))
_player_end["objectives"][0]["Outcomes"].append("start failsafe")
_player_end["outcomes"].append(mb.start_objective("start failsafe", ["Failsafe"]))
check("headless: a timed EndGame path bounds the end even when a player path also exists (the first one that fires ends the game)", headless.mission_end_time(_player_end) == 90.0)

_tmp = tempfile.mkdtemp()
_old = (paths.MISSIONS, paths.REPLAYS, headless.LOGS)
paths.MISSIONS, paths.REPLAYS, headless.LOGS = (os.path.join(_tmp, "Missions"), os.path.join(_tmp, "Replays"), os.path.join(_tmp, "logs"))
os.makedirs(paths.MISSIONS)
os.makedirs(paths.REPLAYS)


def put_mission(name, m):
    os.makedirs(os.path.join(paths.MISSIONS, name), exist_ok=True)
    with open(os.path.join(paths.MISSIONS, name, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(m, f)


put_mission("chain3", chain_mission())
check("headless: the cap for the 3 x 20 s chain is 60 + 30 = 90 s", headless.cap_for("chain3", None) == 90.0)
check("headless: an explicit cap wins", headless.cap_for("chain3", 200.0) == 200.0)
put_mission("noend", chain_mission(end_after_last=False))
try:
    headless.cap_for("noend", None)
    check("headless: a mission whose end time is unknown needs --cap", False)
except SystemExit as e:
    check("headless: a mission whose end time is unknown needs --cap", "--cap" in str(e))
try:
    headless.cap_for("no_such_mission_xyz", None)
    check("headless: a mission that is not in the Missions folder is refused", False)
except SystemExit as e:
    check("headless: a mission that is not in the Missions folder is refused", "not in the game's Missions folder" in str(e))
if os.name == "nt":
    check("headless: it can tell whether a process runs", isinstance(headless.process_running("NuclearOption.exe"), bool))
else:
    try:
        headless.process_running("NuclearOption.exe")
        check("headless: a non-Windows host gets an explicit prerequisite error", False)
    except SystemExit as ex:
        check("headless: a non-Windows host gets an explicit prerequisite error", "Windows" in str(ex))


class FakeProc:
    """Stands in for the game: writes the log and a replay the way a finished run would, and can refuse to die."""
    hang = False
    finish = True
    count = 0

    def __init__(self, cmd, **kw):
        self.cmd = cmd
        self.log = cmd[cmd.index("-logFile") + 1]
        self.mission = cmd[cmd.index("-mission") + 1]
        os.makedirs(os.path.dirname(self.log), exist_ok=True)
        lines = [f"1.0: [MissionManager] OnSceneLoaded for mission {self.mission}"]
        if self.finish:
            lines.append("61.5: [GameResolution] FinishGame Victory")
        with open(self.log, "w", encoding="utf-8") as f:
            f.write(chr(10).join(lines) + chr(10))
        FakeProc.count += 1
        self.replay = os.path.join(paths.REPLAYS, f"2026-10-12T10-{FakeProc.count:02d}-00_{self.mission}_Terrain1.zip.acmi")
        with open(self.replay, "wb") as f:
            f.write(b"x" * 5000)
        with open(os.path.join(paths.REPLAYS, f"2026-10-12T10-{FakeProc.count:02d}-01_{self.mission}_Terrain1.zip.acmi"), "wb") as f:  # a restart makes a tiny second replay
            f.write(b"x" * 10)
        self.returncode = None
        self.killed = False
        self.term_calls = 0

    def poll(self):
        return self.returncode

    def terminate(self):
        self.term_calls += 1

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        if self.hang and not self.killed:
            raise subprocess.TimeoutExpired("game", timeout)
        self.returncode = -9 if self.killed else 1
        return self.returncode


def fake_run(mission, **kw):
    box = {}

    def popen(cmd, **k):
        box["p"] = FakeProc(cmd, **k)
        return box["p"]
    res = headless.run(mission, session=kw.pop("session", "sessX"), quiet=True, popen=popen, running=lambda image: image == "steam.exe", poll=0.01, settle=0.0, grace=kw.pop("grace", 0.0), **kw)
    return res, box["p"]


FakeProc.hang = True
_res, _p = fake_run("chain3")
check("headless: a game that does not exit after terminate is killed, waited for, and has an exit code (no TimeoutExpired escapes)", _p.killed and _res["exit"] == -9, str(_res))
FakeProc.hang = False
_res1, _p1 = fake_run("chain3")
_res2, _p2 = fake_run("chain3")
check("headless: a rerun never deletes the earlier log (the log name carries a time stamp)", os.path.exists(_res1["log"]) and os.path.exists(_res2["log"]) and _res1["log"] != _res2["log"])
check("headless: the log sits under the session's folder", os.path.basename(os.path.dirname(_res1["log"])) == "sessX")
FakeProc.finish = False
_res3, _p3 = fake_run("chain3", cap=1.0, grace=0.05)
check("headless: a run that never logs FinishGame is killed at the cap and still gets an exit code", _p3.killed and _res3["exit"] == -9 and _res3["finish"] is None, str(_res3))
FakeProc.finish = True
check("headless: the replay of the run is recorded by diffing the Replays folder (the larger one, not the restart stub)", _res1["replay"] == os.path.basename(_p1.replay), str(_res1.get("replay")))
check("headless: every new replay of the mission is listed", len(_res1["replays"]) == 2)
check("headless: the finish and its time are read from the log", _res1["finish"] == "Victory" and _res1["finish_at"] == 60.5, str(_res1))
rec_dir = os.path.join(_tmp, "rec")
os.makedirs(rec_dir)
headless.write_record(rec_dir, [_res1])
headless.write_record(rec_dir, [_res2])
_rec = json.load(open(os.path.join(rec_dir, "headless.json"), encoding="utf-8"))
check("headless: headless.json keeps every run (a rerun appends)", len(_rec["runs"]) == 2 and _rec["runs"][0]["mission"] == "chain3")
check("headless: headless.json holds no absolute path (the repo is public)", ":" + chr(92) not in json.dumps(_rec) and _tmp not in json.dumps(_rec), json.dumps(_rec)[:300])
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    try:
        headless.main(["no_such_mission_xyz"])
    except SystemExit:
        pass
check("headless: the keyboard warning is printed before anything else", "KEYBOARD" in _buf.getvalue().upper() and "hands off" in _buf.getvalue())
_saved_headless_cli = (headless.cap_for, headless.run)
headless.cap_for = lambda mission, cap: 90.0
_headless_row = {"mission": "chain3", "loaded": True, "replay": "run.acmi", "exceptions": [], "finish": "Victory", "finish_at": 60.0, "exit": 0}
headless.run = lambda mission, cap, session=None, quiet=True: dict(_headless_row)
with contextlib.redirect_stdout(io.StringIO()):
    _headless_clean_exit = headless.main(["chain3"])
    _headless_row["replay"] = None
    _headless_missing_exit = headless.main(["chain3"])
    _headless_row["replay"] = "run.acmi"
    _headless_row["exceptions"] = ["Exception: test"]
    _headless_exception_exit = headless.main(["chain3"])
headless.cap_for, headless.run = _saved_headless_cli
check("headless CLI exits 1 for missing replay or exceptions and 0 for a complete run", (_headless_clean_exit, _headless_missing_exit, _headless_exception_exit) == (0, 1, 1))
paths.MISSIONS, paths.REPLAYS, headless.LOGS = _old

_cleanup_root = tempfile.mkdtemp()
_old_game_dir = install.game_missions_dir
install.game_missions_dir = lambda: _cleanup_root
install.install_mission("staged", mb.new_mission("staged"), _cleanup_root, generator="session.test")
_staged_file = os.path.join(_cleanup_root, "staged", "staged.json")
with open(_staged_file, "a", encoding="utf-8") as _f:
    _f.write("\n")
check("session cleanup preserves a staged mission edited since installation", session.Session.remove_from_game(["staged"]) == [] and os.path.exists(_staged_file))
install.install_mission("with_note", mb.new_mission("with_note"), _cleanup_root, generator="session.test")
_note = os.path.join(_cleanup_root, "with_note", "owner-note.txt")
open(_note, "w", encoding="utf-8").write("keep")
check("session cleanup preserves a staged folder with an added file", session.Session.remove_from_game(["with_note"]) == [] and os.path.exists(_note))
install.install_mission("untouched", mb.new_mission("untouched"), _cleanup_root, generator="session.test")
check("session cleanup reports and removes an unchanged session mission", session.Session.remove_from_game(["untouched"]) == ["untouched"] and not os.path.exists(os.path.join(_cleanup_root, "untouched")))
install.game_missions_dir = _old_game_dir

print(f"{passed} checks passed, {len(failures)} failed")
sys.exit(1 if failures else 0)
