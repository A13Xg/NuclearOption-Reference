"""version: this repository's own major.minor.incremental version (not a mission's).

The version lives in one line of the VERSION file at the repo root, e.g. "1.4.2". Override its location
with NO_VERSION_FILE (tests do this; see tests/conftest.py).

  major        a large, breaking-shaped change. Bumped by judgment, never automatically. Uncapped.
  minor        a new feature or a sizeable change too small to call major. Bumped by judgment, and also
               automatically whenever incremental rolls over (see below). Uncapped.
  incremental  bumped by exactly 1 on every push to main that passes CI (the version job of
               .github/workflows/ci.yml calls `bump incremental`). Capped at 9: the push that would make it 10 instead bumps minor by 1
               and resets incremental to 0, i.e. 1.4.9 -> 1.5.0, never 1.4.10.

Usage: python tools/version.py [show] [--json]        print the current version
       python tools/version.py bump major|minor|incremental [--json]
                                                        bump and write the new version, then print it
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atomicio  # noqa: E402
import paths  # noqa: E402

INCREMENTAL_CAP = 9  # highest incremental value that does NOT roll over; the push that would exceed it rolls into minor instead


def read():
    """(major, minor, incremental) from the version file, as ints. (0, 0, 0) if the file does not exist yet."""
    try:
        with open(paths.VERSION_FILE, encoding="utf-8") as f:
            text = f.read().strip()
    except OSError:
        return (0, 0, 0)
    try:
        major, minor, incremental = (int(p) for p in text.split("."))
    except ValueError:
        sys.exit(f"{paths.VERSION_FILE} holds {text[:40]!r}, not MAJOR.MINOR.INCREMENTAL (three whole numbers); fix it by hand")
    return (major, minor, incremental)


def write(major, minor, incremental):
    atomicio.write_text(paths.VERSION_FILE, f"{major}.{minor}.{incremental}\n")


def as_str(version):
    major, minor, incremental = version
    return f"{major}.{minor}.{incremental}"


def bump(kind):
    """Bump 'major', 'minor', or 'incremental' and write the result. Returns (new_version, rolled_over)."""
    major, minor, incremental = read()
    rolled_over = False
    if kind == "major":
        major, minor, incremental = major + 1, 0, 0
    elif kind == "minor":
        major, minor, incremental = major, minor + 1, 0
    elif kind == "incremental":
        if incremental >= INCREMENTAL_CAP:
            minor, incremental = minor + 1, 0
            rolled_over = True
        else:
            incremental = incremental + 1
    else:
        raise ValueError(f"unknown kind: {kind!r} (expected major, minor or incremental)")
    version = (major, minor, incremental)
    write(*version)
    return version, rolled_over


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("command", nargs="?", default="show", choices=["show", "bump"])
    ap.add_argument("kind", nargs="?", choices=["major", "minor", "incremental"],
                     help="required for 'bump'")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.command == "show":
        version = read()
        rolled_over = False
    else:
        if not a.kind:
            ap.error("bump needs a kind: major, minor or incremental")
        version, rolled_over = bump(a.kind)

    if a.json:
        print(json.dumps({"version": as_str(version), "major": version[0], "minor": version[1],
                           "incremental": version[2], "rolled_over": rolled_over}))
    else:
        print(as_str(version) + (" (incremental rolled over into minor)" if rolled_over else ""))


if __name__ == "__main__":
    main()
