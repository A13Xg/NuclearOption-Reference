"""Run missions in the game without a window or any input, one after the other, and keep the log and the replay.

Usage:  python tools/headless.py MISSION [MISSION ...]       # missions in the game's Missions folder (by folder name)
        python tools/headless.py session9 [--cap SECONDS] [--json]   # every mission in test_cases/session9/plan.json; writes test_cases/session9/headless.json
                                                              # (a name that has a test_cases/<name>/plan.json is a session; --session NAME also works)
        add  --cap SECONDS  to cap each run (default: the mission's end time from the graph analysis (nomlib.graph: chains of timers,
        timed CompleteOther objectives, plus the EndGame delay) + 30 s; a mission whose end depends on a player or an event needs --cap)

How: the game's own launch options  -batchmode -nographics -autoHost -mission NAME -closeafter N -logFile PATH. The local player joins Boscali and
takes the mission's player-controlled aircraft, which flies on by itself (no input), exactly as in a played session without touching the controls.
A run ends 8 s after the game logs FinishGame, or at the cap. Run time is real time (a 100 s mission takes about 110 s).

KEEP YOUR HANDS OFF THE KEYBOARD AND RUN NOTHING ELSE while it runs: stray keystrokes crashed the unattended aircraft (session 12).
Needs Windows (tasklist), the game closed (it refuses to start while NuclearOption.exe runs) and Steam running.
Logs go to <archive>/headless-logs/<session or adhoc>/<mission>-<time stamp>.log (outside the repo, they name the Steam user; an old log is never
deleted); read them with  python tools/check_session.py <session> --log <that log>  or, simply, python tools/check_session.py <session> (it uses headless.json).
headless.json holds one entry per run: {mission, log, replay, replays, player_altitude_drops, finish, finish_at, exceptions, exit, cap, stamp}: names only, no absolute path.
Replays go to the game's Replays folder as always; the run's replay is the largest new replay of that mission (a restart makes a tiny extra one); the raw
.acmi is complete when the zip is empty (acmi_objects reads it).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

import paths
from nomlib import graph

LOGS = paths.HEADLESS_LOGS
GAME_IMAGE = "NuclearOption.exe"
STEAM_IMAGE = "steam.exe"
MARGIN = 30.0
KEYBOARD_WARNING = ("KEYBOARD: keep your hands off the keyboard and the mouse and run nothing else while the game runs; "
                    "stray keystrokes crashed the unattended aircraft in session 12 (rerun any mission whose player altitude falls off a cliff).")


def process_running(image):
    """Whether a process with this image name runs. Windows only (tasklist)."""
    if os.name != "nt":
        raise SystemExit("headless runs need Windows (this check uses tasklist)")
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}"], capture_output=True, text=True).stdout
    return image.lower() in out.lower()


def game_running():
    return process_running(GAME_IMAGE)


def mission_path(name):
    return os.path.join(paths.MISSIONS, name, name + ".json")


def load_mission(path):
    """The mission file as a dict; the editor's files are UTF-8 (with or without BOM), a session may install UTF-16."""
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
    return json.loads(text)


def mission_end_time(mission):
    """Seconds from mission start at which the game ends, from the graph analysis: the earliest (time an objective that lists an EndGame outcome fires +
    that outcome's endDelay). The first EndGame to fire ends the game, so a timed path bounds the end even when a player path also exists. None when no
    EndGame outcome can be timed (it depends on a player or an event, or there is none)."""
    ends = {o["UniqueName"]: float(o.get("endDelay") or 0.0) for o in mission.get("outcomes", []) if isinstance(o, dict) and o.get("Type") == "EndGame" and "UniqueName" in o}
    best = None
    for row in graph.analyze(mission)["timeline"]:
        delays = [ends[oc] for oc in row["outcomes"] if oc in ends]
        if delays and row["fires_at"] is not None:
            t = row["fires_at"] + min(delays)
            best = t if best is None else min(best, t)
    return best


def cap_for(name, cap=None):
    """The time cap of one run: --cap if given, else the mission's end time + 30 s. Refuses a mission that is not installed."""
    path = mission_path(name)
    if not os.path.isfile(path):
        raise SystemExit(f"{name}: not in the game's Missions folder ({paths.MISSIONS}); stage it first (session.py / install.py)")
    if cap is not None:
        return float(cap)
    try:
        end = mission_end_time(load_mission(path))
    except (OSError, ValueError) as e:
        raise SystemExit(f"{name}: the mission file cannot be read ({e}); pass --cap SECONDS")
    if end is None:
        raise SystemExit(f"{name}: its end depends on a player or an event (or it has no EndGame), so the time cannot be computed; pass --cap SECONDS")
    return end + MARGIN


def _replay_sizes():
    try:
        return {fn: os.path.getsize(os.path.join(paths.REPLAYS, fn)) for fn in os.listdir(paths.REPLAYS) if fn.endswith(".acmi")}
    except OSError:
        return {}


def new_replays(before, mission):
    """Replay files of the mission that were not in the Replays folder before the run, largest first."""
    import acmi_objects
    after = _replay_sizes()
    new = [fn for fn in after if fn not in before and acmi_objects.mission_of(fn) == mission]
    return sorted(new, key=lambda fn: (-after[fn], fn))


def player_altitude_drops(objects, player_aircraft, window=10.0, threshold=500.0):
    """Steep falls by a player aircraft paired by spawn position; a warning, not a crash verdict."""
    found = []
    selected = set()
    for aircraft in player_aircraft:
        pos = aircraft.get("globalPosition", {})
        near = [(abs(obj["first"][0] - pos.get("x", float("inf"))) + abs(obj["first"][1] - pos.get("z", float("inf"))), oid)
                for oid, obj in objects.items() if obj["first"] and obj["props"].get("Type", "").startswith("Air")]
        if near:
            distance, oid = min(near)
            if distance <= 1000:
                selected.add(oid)
    for oid in selected:
        obj = objects[oid]
        name = obj["props"].get("Name")
        samples = [(t, alt) for t, _, _, alt in obj["samples"] if alt is not None]
        worst = (0.0, None, None)
        for i, (start, high) in enumerate(samples):
            for end, low in samples[i + 1:]:
                if end - start > window:
                    break
                if high - low > worst[0]:
                    worst = (high - low, start, end)
        if worst[0] >= threshold:
            found.append({"name": name, "drop_m": round(worst[0]), "from_s": round(worst[1], 1), "to_s": round(worst[2], 1)})
    return found


def _unique_log(session, mission, stamp):
    folder = os.path.join(LOGS, session or "adhoc")
    os.makedirs(folder, exist_ok=True)
    log, n = os.path.join(folder, f"{mission}-{stamp}.log"), 1
    while os.path.exists(log):
        n += 1
        log = os.path.join(folder, f"{mission}-{stamp}-{n}.log")
    return log


def _clean(line):
    return line.strip()[:140].replace(paths.HOME, "~")


def run(mission, cap=None, quiet=False, session=None, popen=subprocess.Popen, running=process_running, poll=1.0, settle=8.0, grace=60.0):
    """Run one mission; returns {mission, session, stamp, cap, log, seconds, loaded, finish, finish_at, exceptions, exit, replay, replays}.
    popen / running / poll / settle / grace are the process, the process check and the timings (the tests replace them)."""
    if running(GAME_IMAGE):
        raise SystemExit(f"{GAME_IMAGE} is running; close the game first")
    if not running(STEAM_IMAGE):
        raise SystemExit("Steam is not running; start it first (the game needs it to start)")
    cap = cap_for(mission, cap)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    log = _unique_log(session, mission, stamp)
    before = _replay_sizes()
    exe = os.path.join(paths.game_install(), GAME_IMAGE)
    cmd = [exe, "-batchmode", "-nographics", "-autoHost", "-mission", mission, "-closeafter", str(int(cap)), "-logFile", log]
    t0 = time.time()
    p = popen(cmd, cwd=os.path.dirname(exe), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finish_seen = None
    while p.poll() is None:
        time.sleep(poll)
        if finish_seen is None:
            try:
                with open(log, encoding="utf-8", errors="replace") as f:
                    if "FinishGame" in f.read():
                        finish_seen = time.time()
            except OSError:
                pass
        elif time.time() - finish_seen > settle:
            p.terminate()
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=30)
            break
        if time.time() - t0 > cap + grace:
            p.kill()
            p.wait(timeout=30)
            break
    text = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
    fin = re.search(r"^([\d.]+): \[GameResolution\] FinishGame (\w+)", text, re.M)
    loaded = re.search(r"^([\d.]+): \[MissionManager\] OnSceneLoaded for mission " + re.escape(mission) + r"\s*$", text, re.M)
    replays = new_replays(before, mission)
    drops = []
    if replays:
        try:
            import acmi_objects as ac
            player_aircraft = [a for a in load_mission(mission_path(mission)).get("aircraft", []) if a.get("playerControlled")]
            objects, _ = ac.parse(ac.read_text(os.path.join(paths.REPLAYS, replays[0])))
            drops = player_altitude_drops(objects, player_aircraft)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    res = {"mission": mission, "session": session, "stamp": stamp, "cap": cap, "log": log, "seconds": round(time.time() - t0, 1), "loaded": bool(loaded),
           "finish": fin.group(2) if fin else None, "finish_at": round(float(fin.group(1)) - float(loaded.group(1)), 1) if fin and loaded else None,
           "exceptions": [_clean(l) for l in text.splitlines() if "Exception" in l][:5], "exit": p.returncode,
           "replay": replays[0] if replays else None, "replays": replays, "player_altitude_drops": drops}
    if not quiet:
        print(json.dumps(res))
    return res


def write_record(folder, runs):
    """Append the runs to <folder>/headless.json (every run is kept). Logs are stored relative to the headless-logs folder, replays by file name."""
    path = os.path.join(folder, "headless.json")
    doc = {"runs": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    for r in runs:
        entry = dict(r)
        try:
            entry["log"] = os.path.relpath(r["log"], LOGS).replace(os.sep, "/")
        except ValueError:
            entry["log"] = os.path.basename(r["log"])
        doc["runs"].append(entry)
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    return path


def resolve_targets(targets, session_flag):
    """(session or None, [mission names]) from the positional names and the --session flag. One name that has a test_cases/<name>/plan.json is a session."""
    if session_flag:
        targets = [session_flag] + list(targets)
    if len(targets) == 1 and os.path.exists(os.path.join(paths.REPO, "test_cases", targets[0], "plan.json")):
        with open(os.path.join(paths.REPO, "test_cases", targets[0], "plan.json"), encoding="utf-8") as f:
            return targets[0], [e["mission"] for e in json.load(f)["missions"]]
    return None, list(targets)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="*", metavar="SESSION|MISSION")
    ap.add_argument("--session", help="the session name (same as giving it positionally)")
    ap.add_argument("--cap", type=float)
    ap.add_argument("--json", action="store_true", help="print one JSON object per run instead of a summary line")
    a = ap.parse_args(argv)
    print(KEYBOARD_WARNING, file=sys.stderr if a.json else sys.stdout)
    session, names = resolve_targets(a.targets, a.session)
    if not names:
        ap.error("name a session or a mission")
    for n in names:  # fail before the first run, not in the middle of the session
        cap_for(n, a.cap)
    folder = os.path.join(paths.REPO, "test_cases", session) if session else None
    failed = False
    for n in names:
        r = run(n, a.cap, session=session, quiet=True)
        failed |= not r["loaded"] or not r["replay"] or bool(r["exceptions"])
        print(json.dumps(r) if a.json else f"{r['mission']}: {r['finish'] or 'no FinishGame'} at {r['finish_at']} s, replay {r['replay']}, exceptions {len(r['exceptions'])}, exit {r['exit']}")
        if folder:
            write_record(folder, [r])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
