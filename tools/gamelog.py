"""Read the game's Player.log: which missions were loaded and what the game said while loading them.
Usage: python tools/gamelog.py [mission name fragment] [--log PATH ...] [--all]
  With no fragment it lists every mission load found in Player-prev.log and Player.log (or in the given logs, for example archived ones).
  With a fragment it prints the lines of the matching loads that matter: exceptions, 'Could not find', weapon-mount refusals, SavedLoadout warnings,
  airbase registration, 'not found in Encyclopedia', mission load errors. --all prints every line of the load.
Importable: loads(log_path) -> [ {mission, log, first_line, lines, exceptions, interesting} ]  (loads that reached 'AfterLoad');
            attempts(log_path) -> [ {mission, log, line, kind, failed, exceptions} ]  (menu selects/loads, including ones that failed before AfterLoad);
            verdict(mission_fragment, log_paths) -> 'loaded' | 'header failed' | 'attempted, never reached AfterLoad' | 'no attempt in these logs'.
The game keeps only two logs (Player.log and Player-prev.log) and deletes the older one at each launch: run tools/evidence.py archive first.
"""
import argparse
import os
import re
import sys

import paths

INTERESTING = re.compile(r"Exception|Could not find|is disabled or blocked|\[SavedLoadout\]|RegisterAirbase|Adding airbase|not found in Encyclopedia|"
                         r"MissionLoadException|LoadErrors|Found .* in scene|not found in scene|\[Mission\]", re.I)


def loads(log_path):
    """Every mission load in one log: from 'AfterLoad for mission X' to 'Setting CurrentMission, old:X new:NULL'."""
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    out, cur = [], None
    for i, line in enumerate(lines):
        m = re.search(r"\[MissionManager\] AfterLoad for mission (.+)$", line)
        if m:
            if cur:
                out.append(cur)
            cur = {"mission": m.group(1).strip(), "log": log_path, "first_line": i + 1, "lines": [], "exceptions": 0, "interesting": []}
        if cur is not None:
            cur["lines"].append(line)
            if re.search(r"Exception", line):
                cur["exceptions"] += 1
            if INTERESTING.search(line):
                cur["interesting"].append(line)
            if re.search(r"Setting CurrentMission, old:" + re.escape(cur["mission"]) + r" new:NULL", line):
                out.append(cur)
                cur = None
    if cur:
        out.append(cur)
    return out


ATTEMPT = re.compile(r"\[MissionEditorLoadMenuV2\] (SelectMission|LoadMission): \[[^,\]]+,([^\]]+)\]|Failed to quick load mission header: \[[^,\]]+,([^\]]+)\]")


def attempts(log_path):
    """Every time a mission was selected or loaded from the menu, and every 'Failed to quick load mission header' line, with the exception lines
    that follow before the next attempt or the next AfterLoad. A mission that fails to parse never reaches AfterLoad, so loads() does not see it."""
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    out, reached = [], False
    for i, line in enumerate(lines):
        m = ATTEMPT.search(line)
        if re.search(r"\[MissionManager\] AfterLoad", line):
            reached = True
        if m:
            reached = False
            out.append({"mission": (m.group(2) or m.group(3)).strip(), "log": log_path, "line": i + 1, "kind": m.group(1) or "FailedQuickLoadHeader",
                        "failed": m.group(1) is None, "exceptions": []})
        elif out and not reached and re.search(r"Exception", line):
            out[-1]["exceptions"].append(line.strip()[:220])
    return out


def verdict(fragment, log_paths=None):
    """What the logs say about one mission: whether it loaded, was refused at the header, or was selected and never reached AfterLoad."""
    log_paths = log_paths or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]
    f = fragment.lower()
    if any(f in ld["mission"].lower() for p in log_paths for ld in loads(p)):
        return "loaded"
    att = [a for p in log_paths for a in attempts(p) if f in a["mission"].lower()]
    if any(a["failed"] for a in att):
        return "header failed"
    return "attempted, never reached AfterLoad" if att else "no attempt in these logs"


def all_loads(log_paths=None):
    log_paths = log_paths or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]
    return [ld for p in log_paths for ld in loads(p)]


nl = chr(10)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fragment", nargs="?")
    ap.add_argument("--log", action="append", help="a log file (repeatable); default Player-prev.log and Player.log")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    found = all_loads(a.log)
    if not a.fragment:
        for ld in found:
            print(f"{os.path.basename(ld['log'])}:{ld['first_line']:<7} {ld['mission']:45} lines {len(ld['lines']):5}  exceptions {ld['exceptions']}")
        return
    hits = [ld for ld in found if a.fragment.lower() in ld["mission"].lower()]
    print("verdict:", verdict(a.fragment, a.log))
    for p in (a.log or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]):
        for at in attempts(p):
            if a.fragment.lower() in at["mission"].lower() and (at["failed"] or at["exceptions"]):
                print(f"  {os.path.basename(p)}:{at['line']} {at['kind']} {at['mission']}" + "".join(nl + "    " + e for e in at["exceptions"][:5]))
    if not hits:
        sys.exit(1)
    for ld in hits:
        print(f"== {ld['mission']}  ({os.path.basename(ld['log'])} line {ld['first_line']}, {len(ld['lines'])} lines, {ld['exceptions']} exception lines)")
        for line in (ld["lines"] if a.all else ld["interesting"]):
            print("  " + line[:220])


if __name__ == "__main__":
    main()
