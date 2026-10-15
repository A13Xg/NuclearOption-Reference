"""Read a played session: one row per mission from the game log and the replay, next to the prediction; unit fates for missions that list units.

Usage: python tools/check_session.py <session> [--log PATH ...] [--replay MISSION=FILE ...] [--tol M] [--json]
  <session> is a folder under test_cases/ with a plan.json written by tools/session.py. A headless.json next to it (written by tools/headless.py) names the
  log and the replay of each run; without --log the latest run's log is read. An explicit --log overrides the record for log and replay selection.
  Result: refused (list read / load) | started, threw, no replay | ran with exceptions | unconfirmed load | ran clean. AfterLoad alone does not mean the mission ran.
  Log:    gamelog verdict (loaded / header failed / attempted, never reached AfterLoad / no attempt), exception lines of the load.
  Replay: one replay whose mission name is exactly the mission's name: duration, object count, air objects. Which one: --replay MISSION=FILE, else the
          latest run in headless.json (including a run with no replay), else the largest replay in an explicit --log's time window, else the newest
          substantial replay (a replay under 10% of the longest is a restart and is skipped). The row says which rule chose it.
  Weapons: every weapon object in the replay by name and count (what a player or AI launched).
  Units:  each unit in the plan paired with the replay object whose first position is nearest (check_run.pair): fate, coalition, final altitude.
Run  python tools/evidence.py archive  first when the game has been started again since the session (it rotates its log files).
"""
import argparse
import json
import math
import os
import re
import sys

import acmi_objects as ac
import check_run
import gamelog
import headless
import paths

TINY = 0.1      # a replay smaller than this share of the largest replay of the mission is a restart, not the run
SLACK = 120.0   # seconds of slack around a log's time window (the replay is closed when the game exits)


def log_window(log_path):
    """(from, to) in file-time seconds in which the game that wrote this log could have written a replay: the log's last modification minus the
    seconds the game ran (its last time stamp) minus slack, up to the modification plus slack."""
    end = os.path.getmtime(log_path)
    with open(log_path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - 65536))
        tail = f.read().decode("utf-8", errors="replace")
    stamps = re.findall(r"^(\d+(?:\.\d+)?):", tail, re.M)
    return end - (float(stamps[-1]) if stamps else 0.0) - SLACK, end + SLACK


def load_record(session, root=None):
    """The runs written by headless.py for this session ({'runs': [...]}), or None. root: the folder that holds the session folder (default test_cases/)."""
    path = os.path.join(root or os.path.join(paths.REPO, "test_cases"), session, "headless.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def record_logs(record, mission):
    """The latest run's log. A missing file must not cause fallback to older global logs."""
    runs = [r for r in (record or {}).get("runs", []) if r.get("mission") == mission]
    if not runs:
        return []
    if not runs[-1].get("log"):
        raise FileNotFoundError(f"the latest headless run of {mission!r} recorded no log")
    p = os.path.join(headless.LOGS, runs[-1]["log"].replace("/", os.sep))
    if not os.path.isfile(p):
        raise FileNotFoundError(f"the latest headless run of {mission!r} names a missing log: {p}")
    return [p]


def choose_replay(name, override=None, record=None, windows=None):
    """(path, how) of the replay to read for one mission; raises FileNotFoundError when there is none that can be read."""
    if override:
        if not os.path.isfile(override):
            raise FileNotFoundError(f"--replay {name}={override}: no such file")
        return override, "--replay"
    runs = [r for r in (record or {}).get("runs", []) if r.get("mission") == name]
    if runs:
        filename = runs[-1].get("replay")
        if not filename:
            raise FileNotFoundError(f"the latest headless run of {name!r} recorded no replay")
        path = os.path.join(paths.REPLAYS, filename)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"the latest headless run of {name!r} names a missing replay: {filename}")
        ac.read_text(path)
        return path, "latest headless run"
    readable = []
    for p in reversed(ac.replays(name)):  # newest first
        if (ac.mission_of(p) or "").lower() != name.lower():
            continue
        try:
            ac.read_text(p)
        except ValueError:
            continue
        readable.append(p)
    if not readable:
        raise FileNotFoundError(f"no readable replay named {name!r} in {paths.REPLAYS}")
    if windows:
        inside = [p for p in readable if any(lo <= os.path.getmtime(p) <= hi for lo, hi in windows)]
        if inside:
            return max(inside, key=lambda p: (os.path.getsize(p), os.path.getmtime(p))), "log time window"
    biggest = max(os.path.getsize(p) for p in readable)
    return next(p for p in readable if os.path.getsize(p) >= TINY * biggest), "newest (restarts under 10% of the longest skipped)"


def read_mission(entry, logs, tol, record=None, override=None, windows=None):
    name = entry["mission"]
    record_runs = [r for r in (record or {}).get("runs", []) if r.get("mission") == name]
    row = {"mission": name, "predict": entry["predict"], "question": entry["question"]}
    row["player_altitude_drops"] = []
    row["log"] = gamelog.verdict(name, logs)
    latest_run = record_runs[-1] if record_runs and not override else None
    exc = []
    for ld in gamelog.all_loads(logs):
        if ld["mission"] == name:
            exc += [l.strip()[:160] for l in ld["lines"] if "Exception" in l]
    for p in logs or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]:
        for at in gamelog.attempts(p):
            if at["mission"] == name:
                exc += at["exceptions"]
    if latest_run:
        exc += [line for line in latest_run.get("exceptions", []) if line not in exc]
    row["exceptions"] = exc
    parse_err = any(at["kind"] == "ParseError" and at["mission"] == name for lp in (logs or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]) for at in gamelog.attempts(lp))
    load_err = any(ld["mission"] == name and any("MissionLoadException" in l or "Failed to load mission" in l for l in ld["lines"]) for ld in gamelog.all_loads(logs))
    started = any(ld["mission"] == name and any("OnSceneLoaded for mission" in l for l in ld["lines"]) for ld in gamelog.all_loads(logs))
    try:
        path, how = choose_replay(name, override, record, windows)
        runs = [r for r in record_runs if r.get("replay") == os.path.basename(path)]
        if runs:
            row["player_altitude_drops"] = runs[-1].get("player_altitude_drops", [])
        objs, events = ac.parse(ac.read_text(path))
        fa = ac.fates(objs, events)
        if not fa:
            row["error"] = f"selected replay {os.path.basename(path)} recorded no objects"
        row["replay"] = {"file": os.path.basename(path), "choice": how, "seconds": max((f["end"] for f in fa.values()), default=0.0), "objects": len(objs),
                         "air": sum(1 for o in objs.values() if o["props"].get("Type", "").startswith("Air"))}
        wc = {}
        for o in objs.values():
            if o["props"].get("Type", "").startswith("Weapon"):
                key = f"{o['props'].get('Name', '?')} ({o['props'].get('Type')})"
                w = wc.setdefault(key, {"count": 0, "first_t": round(o["t_first"], 1)})
                w["count"] += 1
        row["weapons"] = wc
        row["units"] = []
        pairs = check_run.pair(entry["units"], objs, tol) if entry["units"] else {}
        for i, u in enumerate(entry["units"]):
            if i in pairs:
                oid, d = pairs[i]
                o = objs[oid]
                pts = [(x[1], x[2]) for x in o["samples"] if x[1] is not None and x[2] is not None]
                plen = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
                net = math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]) if len(pts) > 1 else 0.0
                row["units"].append({"name": u["name"], "note": u.get("note", ""), "found": True, "status": fa[oid]["status"], "coalition": o["props"].get("Coalition"),
                                     "type": o["props"].get("Type"), "off_m": round(d), "t_first": round(o["t_first"], 1), "removed": fa[oid]["removed"], "path_m": round(plen), "net_m": round(net), "end": [round(pts[-1][0]), round(pts[-1][1])] if pts else None, "expect": u.get("expect", ""), "final_alt": round(o["last"][2]) if o["last"] else None,
                                     "placeholder": o["t_first"] <= 1.1 and "completes when" in u.get("expect", "")})
            else:
                row["units"].append({"name": u["name"], "note": u.get("note", ""), "found": False, "expect": u.get("expect", "")})
        paired_ids = {oid for oid, _ in pairs.values()}
        row["unplanned_air"] = [{"name": o["props"].get("Name"), "t_first": round(o["t_first"], 1), "at": [round(o["first"][0]), round(o["first"][1]), round(o["first"][2])] if o["first"] else None,
                                 "status": fa[k]["status"], "removed": fa[k]["removed"]}
                                for k, o in objs.items() if k not in paired_ids and o["props"].get("Type", "").startswith("Air")]
    except (FileNotFoundError, ValueError) as ex:
        row["replay"] = None
        if override or (record_runs and record_runs[-1].get("replay")):
            row["error"] = f"{type(ex).__name__}: {ex}"
    if "error" in row:
        row["result"] = "error while reading the selected replay"
    elif parse_err:
        row["result"] = "refused when the mission list was read (JSON does not convert)"
    elif load_err:
        row["result"] = "refused at load (MissionLoadException)"
    elif row["replay"] is None and started and exc:
        row["result"] = "started, threw, no replay: the mission did not run"
    elif row["replay"] is None:
        row["result"] = "no sign of a run"
    elif latest_run and latest_run.get("loaded") is False:
        row["result"] = "headless run did not load"
    elif exc:
        row["result"] = f"ran, with {len(exc)} exception lines"
    elif row["log"] != "loaded":
        row["result"] = "replay exists, but the available logs do not confirm a load"
    else:
        row["result"] = "ran clean"
    return row


def read_rows(entries, logs, tol, record=None, overrides=None):
    """One row per plan entry. A mission whose reading fails gets a row with 'error' (the others are still read). Logs: a mission's headless logs if
    headless.json names them, else the game's two logs. Explicit --log takes precedence over the headless record."""
    overrides = overrides or {}
    windows = [log_window(p) for p in (logs or []) if os.path.exists(p)]
    rows = []
    for e in entries:
        name = e.get("mission", "?")
        try:
            missing = [p for p in (logs or []) if not os.path.isfile(p)]
            if missing:
                raise FileNotFoundError(f"--log file not found: {missing[0]}")
            rows.append(read_mission(e, logs if logs else record_logs(record, name), tol, None if logs else record, overrides.get(name), windows))
        except Exception as ex:  # one broken mission must not hide the rest of the session
            rows.append({"mission": name, "predict": e.get("predict", ""), "question": e.get("question", ""), "replay": None, "log": "not read", "exceptions": [],
                         "result": "error while reading this mission", "error": f"{type(ex).__name__}: {ex}"})
    return rows


def has_problem(rows):
    """A missing, refused or exception-bearing run is a failed check, even without a parser error."""
    return not rows or any("error" in row or row.get("result") != "ran clean" for row in rows)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session")
    ap.add_argument("--log", action="append")
    ap.add_argument("--replay", action="append", default=[], metavar="MISSION=FILE", help="read this replay file for that mission (repeatable)")
    ap.add_argument("--tol", type=float, default=400.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    plan = json.load(open(os.path.join(paths.REPO, "test_cases", a.session, "plan.json"), encoding="utf-8"))
    overrides = {}
    for item in a.replay:
        if "=" not in item:
            ap.error(f"--replay wants MISSION=FILE, got {item!r}")
        k, v = item.split("=", 1)
        overrides[k] = v
    rows = read_rows(plan["missions"], a.log, a.tol, load_record(a.session), overrides)
    failed = has_problem(rows)
    if a.json:
        print(json.dumps(rows, indent=1))
        return 1 if failed else 0
    for r in rows:
        if "error" in r:
            print(f"{r['mission']:32} ERROR: {r['error']}")
            continue
        rp = r["replay"]
        rep = f"replay {rp['seconds']:.0f} s, {rp['objects']} objects, {rp['air']} air ({rp['choice']})" if rp else "no replay"
        print(f"{r['mission']:32} {r['result']}")
        print(f"{'':32} log: {r['log']}; exceptions {len(r['exceptions'])}; {rep}")
        for drop in r.get("player_altitude_drops", []):
            print(f"{'':32} ! player aircraft {drop['name']} fell {drop['drop_m']} m from {drop['from_s']} to {drop['to_s']} s; inspect this run")
        print(f"{'':32} predicted: {r['predict']}")
        for ua in r.get("unplanned_air", []):
            print(f"{'':36}aircraft not in the plan: {ua['name']} first at {ua['t_first']} s at {ua['at']}; {ua['status']}" + (f", gone at {ua['removed']:.1f} s" if ua.get("removed") else ""))
        for k, w in sorted(r.get("weapons", {}).items()):
            print(f"{'':36}weapon launched: {k} x{w['count']}, first at {w['first_t']} s")
        for e in r["exceptions"][:3]:
            print(f"{'':36}! {e}")
        for u in r.get("units", []):
            if u["found"]:
                gone = f", gone at {u['removed']:.1f} s" if u.get("removed") is not None else ""
                print(f"{'':36}{u['name']:26} appears at {u['t_first']:6.1f} s{gone}; {u['status']}; coalition {u['coalition']}; path {u['path_m']} m, net {u['net_m']} m  ({u['note']})" + (f"  EXPECTED: {u['expect']}" if u.get("expect") else "") + ("  [present from the start: may be a completion at mission start, see session 24t]" if u.get("placeholder") else ""))
            else:
                print(f"{'':36}{u['name']:26} NOT IN THE REPLAY  ({u['note']})" + (f"  EXPECTED: {u['expect']}" if u.get("expect") else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
