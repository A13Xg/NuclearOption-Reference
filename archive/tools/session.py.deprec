"""Stage a play session: several test missions, one plan, one command to read the results.

    s = Session("session1")
    s.add("s1_00_keep", mission, question="...", predict="loads; all units spawn", units=[{"name": ..., "type": ..., "x": ..., "z": ..., "note": ...}])
    s.finish()          # writes test_cases/<session>/plan.json

Each mission is checked by the validator (its findings go into the plan, so a test never fails for a mistake the validator already knows), saved as
test_cases/<session>/missions/<name>.json and installed in the game's Missions folder through install.py (which never overwrites a folder it did not
generate or one that was edited since). A session folder that already has results (results.json or RESULTS.md) is not rewritten unless force=True.
Read a played session with:  python tools/check_session.py <session>

Usage: python tools/session.py run SESSION [--headless] [--cap SECONDS] [--keep] [--force]
       python tools/session.py read SESSION [--log PATH ...]
End to end (stage, run headless, record, read, write results.json, take the missions out of the game again):
    python tools/session.py run session13 --headless [--cap SECONDS] [--keep] [--force]
Without --headless it only stages the session (the generator gen_<session>.py writes plan.json and the missions) and prints what the owner has to play; read it afterwards with
    python tools/session.py read session13
"""
import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone

import install as guard
import paths
import validate_mission as vm


class Session:
    def __init__(self, name, force=False, root=None, game=True):
        """root: folder that holds the session folder (default test_cases/ of this repo); game=False skips installing in the game's Missions folder."""
        self.name = name
        self.game = game
        self.folder = os.path.join(root or os.path.join(paths.REPO, "test_cases"), name)
        done = [f for f in ("results.json", "RESULTS.md") if os.path.exists(os.path.join(self.folder, f))]
        if done and not force:
            raise guard.RefusedOverwrite(f"{self.folder} already has results ({', '.join(done)}); choose a new session name or pass force=True")
        os.makedirs(os.path.join(self.folder, "missions"), exist_ok=True)
        self.entries = []

    def add(self, name, mission, question, predict, units=None, encoding="utf-8", order=None):
        """mission: the mission dict. units: [{name, type, x, z, note}] for the units whose fate the session reads (matched to the replay by position)."""
        res = vm.validate(mission)
        entry = {"mission": name, "question": question, "predict": predict, "encoding": encoding, "units": units or [],
                 "validator": {"schema_errors": len(res["schema_errors"]), "rule_failures": sorted({r["id"] for r in res["rule_failures"]}),
                               "warnings": sorted({r["id"] for r in res["rule_warnings"]})}}
        with open(os.path.join(self.folder, "missions", name + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(mission, f, indent=2)
        missions = guard.game_missions_dir() if self.game else None
        entry["installed"] = bool(missions)
        if missions:
            guard.install_mission(name, mission, missions, f"session.{self.name}", encoding=encoding)
        self.entries.append(entry)
        return entry

    def finish(self, steps=None):
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=paths.REPO, capture_output=True, text=True)
        plan = {"session": self.name, "created_utc": datetime.now(timezone.utc).isoformat(),
                "git_commit": revision.stdout.strip() if revision.returncode == 0 else None,
                "game_assembly_sha256": paths.build_stamp(), "play": steps or [], "missions": self.entries}
        with open(os.path.join(self.folder, "plan.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(plan, f, indent=1)
        return plan

    @staticmethod
    def remove_from_game(names):
        """Take staged missions out of the game's Missions folder again (only folders this tool generated)."""
        missions = guard.game_missions_dir()
        removed = []
        for n in names:
            d = os.path.join(missions or "", n)
            marker = os.path.join(d, guard.MARKER)
            mission_file = os.path.join(d, n + ".json")
            meta_file = os.path.join(d, "meta.json")
            if missions and os.path.isfile(marker) and os.path.isfile(mission_file) and os.path.isfile(meta_file):
                try:
                    recorded = json.load(open(marker, encoding="utf-8"))
                    metadata = json.load(open(meta_file, encoding="utf-8"))
                    owned = (recorded.get("generator", "").startswith("session.") and recorded.get("sha256") == guard.sha256_of(mission_file)
                             and metadata == {"FileName": n} and set(os.listdir(d)) == {n + ".json", "meta.json", guard.MARKER})
                except (OSError, ValueError):
                    owned = False
                if owned:
                    shutil.rmtree(d)
                    removed.append(n)
        return removed


def _stage_by_generator(name, force):
    """Run tools/gen_<name>.py's main() (it builds a Session, adds the missions and writes plan.json)."""
    mod = importlib.import_module("gen_" + name)
    old = sys.argv
    sys.argv = [mod.__file__] + (["--force"] if force else [])
    try:
        mod.main()
    finally:
        sys.argv = old


def read_session(name, root=None, logs=None, tol=400.0):
    """Read the session (check_session rows) and write results.json next to its plan.json. Returns the rows."""
    import check_session
    root = root or os.path.join(paths.REPO, "test_cases")
    folder = os.path.join(root, name)
    with open(os.path.join(folder, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    rows = check_session.read_rows(plan["missions"], logs, tol, check_session.load_record(name, root))
    with open(os.path.join(folder, "results.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rows, f, indent=1)
        f.write(chr(10))
    return rows


def run_session(name, root=None, headless=True, force=False, cap=None, keep=False, stage=None, runner=None, archive=None, remover=None):
    """Stage a session, run every mission headless, record the runs (headless.json), read the result (results.json) and take the missions out of the game.
    Without headless only the staging is done (returns None): the owner plays the session. stage, runner, archive and remover are replaceable for tests.
    Refuses a session folder that already has results unless force."""
    import evidence
    import headless as hl
    root = root or os.path.join(paths.REPO, "test_cases")
    folder = os.path.join(root, name)
    done = [f for f in ("results.json", "RESULTS.md") if os.path.exists(os.path.join(folder, f))]
    if done and not force:
        raise guard.RefusedOverwrite(f"{folder} already has results ({', '.join(done)}); choose a new session name or pass force=True")
    archive = archive or evidence.archive
    stage = stage or _stage_by_generator
    runner = runner or hl.run
    remover = remover or Session.remove_from_game
    archive()
    stage(name, force)
    with open(os.path.join(folder, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    if not headless:
        print("Staged; play it, then read it with:  python tools/session.py read " + name)
        for step in plan.get("play", []):
            print("  -", step)
        return None
    print(hl.KEYBOARD_WARNING)
    if runner is hl.run:  # fail before the first run, not in the middle of the session
        for e in plan["missions"]:
            hl.cap_for(e["mission"], cap)
    for e in plan["missions"]:
        hl.write_record(folder, [runner(e["mission"], cap, session=name)])
    archive()
    rows = read_session(name, root)
    if not keep:
        removed = remover([e["mission"] for e in plan["missions"]]) or []
        print("Removed staged missions from the game: " + (", ".join(removed) if removed else "none"))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="stage a session and (with --headless) run and read it")
    r.add_argument("session")
    r.add_argument("--headless", action="store_true")
    r.add_argument("--cap", type=float)
    r.add_argument("--keep", action="store_true", help="leave the missions in the game's Missions folder")
    r.add_argument("--force", action="store_true")
    d = sub.add_parser("read", help="read a played session and write results.json")
    d.add_argument("session")
    d.add_argument("--log", action="append")
    for sp in (r, d):
        sp.add_argument("--json", action="store_true", help="print the rows as JSON")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        rows = run_session(a.session, headless=a.headless, force=a.force, cap=a.cap, keep=a.keep)
    else:
        rows = read_session(a.session, logs=a.log)
    if rows and a.json:
        print(json.dumps(rows, indent=1))
    elif rows:
        for row in rows:
            print(f"{row['mission']:32} {row['result']}")
    if rows is not None:
        import check_session
        return 1 if check_session.has_problem(rows) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
