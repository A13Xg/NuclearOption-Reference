"""Run every check of the repository and record what passed, what failed and what was not run, with the game build, the commit and the date.

Usage: python tools/matrix.py [--output FILE] [--json] [--require-game] [--only ID ...] [--list]
Runs the hermetic checks (the test suites, the index, the examples, the registries and the stamps agreeing with each other) and, when the game is installed, the checks that read the game
(the installed build against compatibility.json, the extractions, the schema coverage). A check that needs the game and finds none exits 2 by the convention of the tools: it is recorded as
"not run", never as passed. Exit 0 when nothing failed, 1 when something failed, 2 when --require-game was given and some check was not run.
The report (--output FILE writes it as JSON) is what to attach to a release or an update of the game; the hermetic CI (.github/workflows/tests.yml) runs only the first group.
A green hermetic run does not mean the missions work in the game: that is what the play and headless sessions in test_cases/ show, one session at a time.
"""
import datetime
import json
import os
import platform
import subprocess
import sys
import time

import paths

PY = sys.executable
TOOL = lambda name, *args: [PY, os.path.join(paths.REPO, "tools", name)] + list(args)

# (id, command, needs the game). Order: hermetic first.
CHECKS = [
    ("suite-validator", TOOL("test_validator.py"), False),
    ("suite-tools", TOOL("test_tools.py"), False),
    ("suite-framework", TOOL("test_framework.py"), False),
    ("pytest", [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider"], False),
    ("index-current", TOOL("index.py", "--check"), False),
    ("examples-current", TOOL("build_example.py", "--check"), False),
    ("registries-match-candidates", TOOL("promote_loadout_registries.py"), False),
    ("stamps-agree", TOOL("compat.py"), False),
    ("schema-coverage-offline", TOOL("schema_coverage.py", "--report"), False),
    ("installed-build", TOOL("compat.py", "--installed"), True),
    ("extraction-current", TOOL("extract_game_data.py", "--check"), True),
    ("builtins-current", TOOL("extract_builtins.py", "--check"), True),
    ("schema-coverage-current", TOOL("schema_coverage.py", "--check"), True),
    ("builtin-missions-current", TOOL("survey_builtin_missions.py", "--check"), True),
]


def run_command(cmd, timeout=1800):
    """(exit code, last lines of output)."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=paths.REPO)
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    out = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode, "\n".join(out[-4:])


def status_of(rc, needs_game):
    """passed / failed / not run by the tools' exit-code convention (0 ok, 1 problem, 2 prerequisite missing)."""
    if rc == 0:
        return "passed"
    if rc == 2 and needs_game:
        return "not run"
    return "failed"


def git_state():
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=paths.REPO).stdout.strip())
        return {"commit": head or None, "uncommitted_changes": dirty}
    except OSError:
        return {"commit": None, "uncommitted_changes": None}


def collect(checks=None, runner=None, build=None, now=None):
    checks, runner = checks or CHECKS, runner or run_command
    manifest = json.load(open(os.path.join(paths.REPO, "compatibility.json"), encoding="utf-8"))
    installed = (build or paths.build_stamp)()
    rows = []
    for cid, cmd, needs_game in checks:
        t0 = time.time()
        rc, tail = runner(cmd)
        rows.append({"id": cid, "needs_game": needs_game, "status": status_of(rc, needs_game), "exit_code": rc, "seconds": round(time.time() - t0, 1), "tail": tail})
    tally = {k: sum(r["status"] == k for r in rows) for k in ("passed", "failed", "not run")}
    return {"when": (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"), **git_state(),
            "python": platform.python_version(), "platform": platform.platform(),
            "game": {"manifest_version": manifest["game"]["version"], "manifest_assembly_csharp_sha256": manifest["game"]["assembly_csharp_sha256"],
                     "installed_assembly_csharp_sha256": installed, "installed_matches_manifest": None if installed is None else installed == manifest["game"]["assembly_csharp_sha256"]},
            "summary": tally, "checks": rows}


def main(argv=None, runner=None, build=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--output", help="write the report as JSON to FILE")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--require-game", action="store_true", help="exit 2 when a check that needs the game was not run")
    ap.add_argument("--only", nargs="+", metavar="ID", help="run only these checks")
    ap.add_argument("--list", action="store_true", help="list the check ids and exit")
    a = ap.parse_args(argv)
    if a.list:
        for cid, cmd, needs_game in CHECKS:
            print(f"{cid:28} {'needs the game' if needs_game else 'hermetic'}")
        return 0
    checks = CHECKS
    if a.only:
        unknown = [i for i in a.only if i not in {c[0] for c in CHECKS}]
        if unknown:
            print("unknown check id:", ", ".join(unknown))
            return 2
        checks = [c for c in CHECKS if c[0] in a.only]
    rep = collect(checks, runner, build)
    if a.output:
        with open(a.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rep, indent=1) + "\n")
    if a.json:
        print(json.dumps(rep, indent=1))
    else:
        for r in rep["checks"]:
            print(f"{r['status']:8} {r['id']:28} {r['seconds']:6.1f}s" + ("" if r["status"] == "passed" else "  " + r["tail"].splitlines()[-1][:100] if r["tail"] else ""))
        g = rep["game"]
        print(f"summary: {rep['summary']}  game {g['manifest_version']} (installed {'unknown' if g['installed_matches_manifest'] is None else 'same build' if g['installed_matches_manifest'] else 'DIFFERENT build'})  commit {str(rep['commit'])[:10]}{' + uncommitted changes' if rep['uncommitted_changes'] else ''}")
    if rep["summary"]["failed"]:
        return 1
    if a.require_game and rep["summary"]["not run"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
