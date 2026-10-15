"""Read one game run: the replay, the game log and (if there is one) the test's manifest, and say what happened. Replaces the per-test checkers.

Usage: python tools/check_run.py <mission name or fragment> [--replay PATH|FRAGMENT] [--nth N] [--log PATH ...] [--manifest PATH] [--type REGEX] [--all] [--json]
  Log:      the load of the mission in Player-prev.log / Player.log (exceptions, refusals, warnings), see tools/gamelog.py
  Replay:   fates of the objects (destroyed / removed / stopped / still moving), with the sufficiency report: what the recording cannot show
  Manifest: test_cases/<mission>/manifest.json when its entries have x and z: each entry is paired with the replay object whose first position is
            nearest (one-to-one, closest pair first, within --tol meters) and its fate and final altitude are printed; unmatched entries are listed.
Pass archived files with --replay PATH and --log PATH (tools/evidence.py keeps them). Nothing is written.
"""
import argparse
import json
import math
import os
import re
import sys

import acmi_objects as ac
import gamelog
import paths


def load_manifest(path, mission):
    """The manifest named by --manifest, else test_cases/<mission>/manifest.json, else the only test folder whose name contains the fragment."""
    import glob
    if path:
        candidates = [path]
    else:
        exact = os.path.join(paths.REPO, "test_cases", mission, "manifest.json")
        found = sorted(glob.glob(os.path.join(paths.REPO, "test_cases", f"*{glob.escape(mission)}*", "manifest.json")))
        candidates = [exact] if os.path.exists(exact) else (found if len(found) == 1 else [])
    for p in candidates:
        if p and os.path.exists(p):
            try:
                data = json.load(open(p, encoding="utf-8"))
            except ValueError:
                return None
            return data if isinstance(data, list) else None
    return None


def pair(entries, objs, tol):
    """One-to-one pairing of manifest entries with replay objects by distance between the entry's (x, z) and the object's first position."""
    cands = []
    for i, e in enumerate(entries):
        if not all(k in e for k in ("x", "z")):
            continue
        for oid, o in objs.items():
            if o["first"] and not o["props"].get("Type", "").startswith("Weapon"):
                d = math.hypot(o["first"][0] - e["x"], o["first"][1] - e["z"])
                if d <= tol:
                    cands.append((d, i, oid))
    cands.sort()
    used_e, used_o, out = set(), set(), {}
    for d, i, oid in cands:
        if i not in used_e and oid not in used_o:
            used_e.add(i)
            used_o.add(oid)
            out[i] = (oid, d)
    return out


def json_report(a):
    """Structured log, replay, manifest and recording-limit report."""
    log = {"verdict": gamelog.verdict(a.mission, a.log),
           "loads": [{"mission": ld["mission"], "file": os.path.basename(ld["log"]), "first_line": ld["first_line"],
                      "exceptions": ld["exceptions"]} for ld in gamelog.all_loads(a.log)
                     if a.mission.lower() in ld["mission"].lower()]}
    try:
        path = ac.find(a.replay or a.mission, a.nth)
        objs, events = ac.parse(ac.read_text(path))
    except (FileNotFoundError, ValueError) as ex:
        return {"mission": a.mission, "log": log, "error": str(ex)}, 1
    fa = ac.fates(objs, events)
    ty = re.compile(a.type, re.I) if a.type else None
    shown = {k: o for k, o in objs.items() if (not ty or ty.search(o["props"].get("Type", ""))) and not o["props"].get("Type", "").startswith(("Ground+Static", "Misc"))}
    manifest = load_manifest(a.manifest, ac.mission_of(path) or a.mission) or []
    matches = pair(manifest, objs, a.tol)
    entries = []
    for i, e in enumerate(manifest):
        hit = matches.get(i)
        entries.append({"name": e.get("name") or e.get("UniqueName") or f"#{i}", "object_id": hit[0] if hit else None,
                        "distance_m": hit[1] if hit else None, "status": fa[hit[0]]["status"] if hit else None,
                        "final_altitude_m": objs[hit[0]]["last"][2] if hit and objs[hit[0]]["last"] else None})
    return {"mission": a.mission, "log": log,
            "replay": {"file": os.path.basename(path), "seconds": max((f["end"] for f in fa.values()), default=0.0),
                       "objects": len(objs), "events": len(events),
                       "fates": [{"id": k, "name": o["props"].get("Name"), "type": o["props"].get("Type"), "status": fa[k]["status"]} for k, o in shown.items()]},
            "manifest": entries,
            "sufficiency": {"still_moving": [k for k in shown if fa[k]["status"] == "still moving at the end"],
                            "not_recorded": ["pilots", "parachutes", "landings", "ejections", "weapons loaded", "reason for removal"]}}, 0 if fa else 1


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mission")
    ap.add_argument("--replay")
    ap.add_argument("--nth", type=int, default=1, help="1 = the newest matching replay")
    ap.add_argument("--log", action="append")
    ap.add_argument("--manifest")
    ap.add_argument("--type")
    ap.add_argument("--tol", type=float, default=600.0)
    ap.add_argument("--all", action="store_true", help="list every object, not just a summary")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.json:
        report, code = json_report(a)
        print(json.dumps(report, indent=2))
        return code

    print("== log")
    print(f"  verdict: {gamelog.verdict(a.mission, a.log)}")
    for p in (a.log or [paths.PLAYER_LOG_PREV, paths.PLAYER_LOG]):
        for at in gamelog.attempts(p):
            if a.mission.lower() in at["mission"].lower() and (at["failed"] or at["exceptions"]):
                print(f"  {os.path.basename(p)}:{at['line']} {at['kind']} {at['mission']}" + "".join(chr(10) + "      " + e for e in at["exceptions"][:5]))
    hits = [ld for ld in gamelog.all_loads(a.log) if a.mission.lower() in ld["mission"].lower()]
    if not hits:
        print("  no completed load of this mission in the logs (it may be in a log that was already replaced: tools/evidence.py archive)")
    for ld in hits[-3:]:
        refused = [l for l in ld["interesting"] if re.search(r"Could not find|disabled or blocked|SavedLoadout", l)]
        print(f"  {os.path.basename(ld['log'])}:{ld['first_line']} {ld['mission']}: {ld['exceptions']} exception line(s), {len(refused)} refusal/warning line(s)")

    print("== replay")
    try:
        path = ac.find(a.replay or a.mission, a.nth)
    except (FileNotFoundError, ValueError) as e:
        print(" ", e)
        return 1
    n_found = len(ac.replays(a.replay or a.mission))
    objs, events = ac.parse(ac.read_text(path))
    fa = ac.fates(objs, events)
    if not fa:
        print(f"  {os.path.basename(path)}: no objects were recorded (the mission may have been refused before it started)")
        return 1
    end = next(iter(fa.values()))["end"]
    print(f"  {os.path.basename(path)}: {end:.1f} s, {len(objs)} objects" + (f"   ({n_found} replays match this name; --nth picks another)" if n_found > 1 else ""))
    ty = re.compile(a.type, re.I) if a.type else None
    shown = {k: o for k, o in objs.items() if (not ty or ty.search(o["props"].get("Type", ""))) and not o["props"].get("Type", "").startswith(("Ground+Static", "Misc"))}
    summary = {}
    for k, o in shown.items():
        key = (o["props"].get("Type", "?").split("+")[0], fa[k]["status"])
        summary[key] = summary.get(key, 0) + 1
    for (t, s), n in sorted(summary.items()):
        print(f"  {t:8} {s:34} {n}")
    moving = [k for k in shown if fa[k]["status"] == "still moving at the end"]
    print(f"  sufficiency: {len(moving)} object(s) still moving when the recording ended (their outcome is not shown); "
          "pilots, parachutes, landings, ejections, weapons loaded and the reason for a removal are never recorded")

    manifest = load_manifest(a.manifest, ac.mission_of(path) or a.mission)
    if manifest:
        print("== manifest (test_cases/" + (ac.mission_of(path) or a.mission) + "/manifest.json)" if not a.manifest else "== manifest (" + a.manifest + ")")
        matched = pair(manifest, objs, a.tol)
        for i, e in enumerate(manifest):
            name = e.get("name") or e.get("UniqueName") or f"#{i}"
            if i in matched:
                oid, d = matched[i]
                o, f = objs[oid], fa[oid]
                alt = o["last"][2] if o["last"] else None
                line = f"  {name:34} {e.get('type', ''):16} {f['status']:34} {d:6.0f} m from spawn point" + (f"  final alt {alt:.0f}" if alt is not None else "")
                if a.all or f["status"] != "still moving at the end":
                    print(line)
            elif all(k in e for k in ("x", "z")):
                print(f"  {name:34} {e.get('type', ''):16} no object within {a.tol:.0f} m")
        unmatched = sum(1 for i, e in enumerate(manifest) if i not in matched and all(k in e for k in ("x", "z")))
        print(f"  {len(matched)} entries paired, {unmatched} with no object (not spawned, or outside the tolerance)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
