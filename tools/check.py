"""check: run what CI runs (lint, then the test suite), here or on other Python versions.

Usage: python tools/check.py                 lint + tests on this Python
       python tools/check.py --py 3.10       the same on Python 3.10 (through uv: https://docs.astral.sh/uv/)
       python tools/check.py --ci            on every version CI tests (CI_PYTHONS), through uv
       python tools/check.py -- -k places    anything after -- goes to pytest

CI (.github/workflows/ci.yml) runs `python tools/check.py` on each version of CI_PYTHONS, so a local --ci run is the same check.
Exit 0 when every step passed.
"""
import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CI_PYTHONS = ("3.10", "3.13")   # the oldest supported and the newest; keep in step with .github/workflows/ci.yml
LINT = ["-m", "pyflakes", "tools", "tests", "eval"]
TESTS = ["-m", "pytest"]


def steps(python, pytest_args):
    return [("lint", python + LINT), ("tests", python + TESTS + pytest_args)]


def run(label, python, pytest_args):
    for name, cmd in steps(python, pytest_args):
        print(f"== {label}: {name}", flush=True)
        if subprocess.run(cmd, cwd=ROOT).returncode != 0:
            print(f"FAILED: {label} {name}", flush=True)
            return False
    return True


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--py", action="append", metavar="VERSION", help="run on this Python version through uv (repeat for several)")
    ap.add_argument("--ci", action="store_true", help=f"run on every version CI tests ({', '.join(CI_PYTHONS)}) through uv")
    a = ap.parse_args(argv)
    versions = list(CI_PYTHONS) if a.ci else (a.py or [])
    if not versions:
        return 0 if run(f"Python {sys.version.split()[0]}", [sys.executable], extra) else 1
    uv = shutil.which("uv")
    if not uv:
        print("uv is not on PATH: install it (https://docs.astral.sh/uv/) or run without --py/--ci", file=sys.stderr)
        return 2
    ok = True
    for v in versions:
        py = [uv, "run", "--isolated", "--no-project", "-p", v, "--with-requirements", os.path.join(ROOT, "requirements-dev.txt"), "python"]
        ok = run(f"Python {v}", py, extra + ["-p", "no:cacheprovider"]) and ok
    print("ALL PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
