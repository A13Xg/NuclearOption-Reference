"""Targeted look at an ACMI replay, with a sufficiency report. Use it for any claim about what happened in a run.

Usage: python tools/acmi_check.py <replay fragment, e.g. test_24a> [--nth N] [--name REGEX] [--type REGEX] [--t0 S] [--t1 S] [--track SECONDS] [--json]
  --nth N       N-th newest replay matching the fragment (default 1)
  --name/--type keep only objects whose Name / Type matches (case-insensitive); static buildings and projectiles are hidden unless asked for
  --t0/--t1     restrict the printed track to a time window
  --track S     print position, altitude and speed every S seconds for each object (default: none)

For each object: header, first and last record, and its status from acmi_objects.fates():
  destroyed | removed (no destroyed message) | stopped moving before the end | still moving at the end.
Records that change only some fields (an altitude without a position) are carried forward by acmi_objects, so a falling or settling object shows its final altitude.
Then a sufficiency report: replay length, objects still moving when it ended (their outcome is not shown), objects that never
got a position, and what an ACMI recording cannot show (pilots, parachutes, landings, weapons loaded, why an object was removed).
"""
import argparse
import json
import os
import re
import sys

import acmi_objects as ac


def report(path, objs, events, selected):
    """Machine-readable replay and sufficiency summary for the selected objects."""
    fa = ac.fates(objs, events)
    end = max((f["end"] for f in fa.values()), default=0.0)
    rows = []
    for oid, o in selected.items():
        pts = [p for p in o["samples"] if p[1] is not None and p[2] is not None]
        rows.append({"id": oid, "name": o["props"].get("Name"), "type": o["props"].get("Type"),
                     "status": fa[oid]["status"], "first": pts[0] if pts else None, "last": pts[-1] if pts else None})
    return {"replay": os.path.basename(path), "seconds": end, "object_count": len(objs), "event_count": len(events),
            "objects": rows, "sufficiency": {"shown": len(rows),
            "still_moving": [r["id"] for r in rows if r["status"] == "still moving at the end"],
            "no_position": [r["id"] for r in rows if r["first"] is None],
            "removed_without_destroyed": [r["id"] for r in rows if r["status"].startswith("removed")],
            "not_recorded": ["pilots", "parachutes", "landings", "ejections", "weapons loaded", "reason for removal"]}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fragment")
    ap.add_argument("--nth", type=int, default=1, help="1 = the newest matching replay")
    ap.add_argument("--name")
    ap.add_argument("--type")
    ap.add_argument("--t0", type=float, default=0.0)
    ap.add_argument("--t1", type=float, default=1e9)
    ap.add_argument("--track", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        path = ac.find(a.fragment, a.nth)
    except (FileNotFoundError, ValueError) as e:
        sys.exit(str(e))
    n_found = len(ac.replays(a.fragment))
    if n_found > 1 and not a.json:
        print(f"({n_found} replays match {a.fragment!r}; showing #{a.nth} newest: {os.path.basename(path)})")
    objs, events = ac.parse(ac.read_text(path))
    fa = ac.fates(objs, events)
    if not fa:
        sys.exit(f"{os.path.basename(path)}: no objects were recorded (the mission may have been refused before it started)")
    end = next(iter(fa.values()))["end"]
    nm = re.compile(a.name, re.I) if a.name else None
    ty = re.compile(a.type, re.I) if a.type else None

    def wanted(o):
        t = o["props"].get("Type", "")
        if nm and not nm.search(o["props"].get("Name", "")):
            return False
        if ty and not ty.search(t):
            return False
        if not (nm or ty) and (t.startswith("Ground+Static") or t.startswith("Misc")):
            return False
        return True

    if a.json:
        print(json.dumps(report(path, objs, events, {k: o for k, o in objs.items() if wanted(o)}), indent=2))
        return

    print(f"{os.path.basename(path)} | length {end:.1f} s | {len(objs)} objects | {len(events)} global events")
    shown, moving, nopos = [], [], []
    for k, o in objs.items():
        if not wanted(o):
            continue
        F = fa[k]
        pts = [p for p in o["samples"] if p[1] is not None and p[2] is not None]
        first = pts[0] if pts else None
        last = pts[-1] if pts else None
        sp = "-" if F["speed"] is None else f"{F['speed']:.1f}"
        pos = "no position record" if first is None else (
            f"first ({first[1]:.0f},{first[2]:.0f},{first[3] if first[3] is not None else float('nan'):.0f}) t={first[0]:.1f}  "
            f"last ({last[1]:.0f},{last[2]:.0f},{last[3] if last[3] is not None else float('nan'):.0f}) t={last[0]:.1f}")
        print(f"{k:>10} {o['props'].get('Name', '?')[:22]:22} {o['props'].get('Coalition', '-'):9} {F['status']:34} speed {sp:>6}  {pos}")
        if a.track and pts:
            t = max(a.t0, pts[0][0])
            while t <= min(a.t1, pts[-1][0]):
                p = min(pts, key=lambda q: abs(q[0] - t))
                print(f"{'':>10}   t={p[0]:6.1f}  ({p[1]:8.0f},{p[2]:8.0f})  alt {p[3] if p[3] is not None else float('nan'):6.0f}")
                t += a.track
        shown.append(k)
        if F["status"] == "still moving at the end":
            moving.append(k)
        if first is None:
            nopos.append(k)
    print()
    print("SUFFICIENCY")
    print(f"  replay length {end:.1f} s; {len(shown)} objects shown")
    print(f"  still moving when the recording ended (outcome NOT shown): {len(moving)}" + (f" {moving[:8]}" if moving else ""))
    print(f"  objects with no position record: {len(nopos)}" + (f" {nopos[:8]}" if nopos else ""))
    removed = [k for k in shown if fa[k]["status"].startswith("removed")]
    print(f"  removed without a destroyed message: {len(removed)} (the recorder drops objects that stop moving or leave; the reason is not recorded)")
    print("  never recorded: pilots, parachutes, landings, ejections, weapons loaded, the reason for a removal.")


if __name__ == "__main__":
    main()
