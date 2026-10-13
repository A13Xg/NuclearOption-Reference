"""Decompile the game's Assembly-CSharp.dll into a temp folder OUTSIDE this repo, for reading game logic.

Usage:  python tools/decompile_game.py            # decompile (about a minute), print the folder
        python tools/decompile_game.py grep REGEX [--ignore-case]   # search the decompiled source
        python tools/decompile_game.py --json            # print the folder as JSON

The decompiled folder is stamped with the sha256 of Assembly-CSharp.dll; after a game update it is not reused and grep asks for a new decompile.
Needs ilspycmd (dotnet tool install -g ilspycmd) and the game installed (set NUCLEAR_OPTION_DIR if it is not in the default Steam folder).
The decompiled source is the game developer's code: read it for understanding, write findings as class names and paraphrased logic
(see test_cases/block09_game_code/FINDINGS.md), and never copy it into this repo or commit it.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import paths

MANAGED = paths.MANAGED
POINTER = os.path.join(tempfile.gettempdir(), "nuclear_option_decompiled.txt")
ROOT = paths.REPO


DLL = os.path.join(MANAGED, "Assembly-CSharp.dll")


def dll_hash():
    h = paths.build_stamp()
    if h is None:
        sys.exit(f"not found: {DLL} (set NUCLEAR_OPTION_DIR to the game's install folder)")
    return h


def folder():
    """The decompiled folder, or None when there is none or it was made from a different Assembly-CSharp.dll (the game was updated)."""
    if not os.path.exists(POINTER):
        return None
    lines = open(POINTER, encoding="utf-8").read().splitlines()
    if not lines:
        return None
    path, stamp = lines[0].strip(), (lines[1].strip() if len(lines) > 1 else "")
    if not os.path.isdir(os.path.join(path, "src")):
        return None
    if stamp != dll_hash():
        print("the decompiled source is from another game build", file=sys.stderr)
        return None
    return path


def decompile():
    dll = DLL
    stamp = dll_hash()  # exits with a message when the game is not found
    if shutil.which("ilspycmd") is None:
        sys.exit("ilspycmd not found: install it with  dotnet tool install -g ilspycmd")
    old = None
    if os.path.exists(POINTER):
        lines = open(POINTER, encoding="utf-8").read().splitlines()
        old = lines[0].strip() if lines else None
    out = tempfile.mkdtemp(prefix="nuclear_option_src_")
    if os.path.realpath(out).lower().startswith(os.path.realpath(ROOT).lower()):
        sys.exit("refusing to decompile inside the repo")
    subprocess.run(["ilspycmd", "-p", "-o", os.path.join(out, "src"), dll, "-r", MANAGED], check=True, stdout=subprocess.DEVNULL)
    open(POINTER, "w", encoding="utf-8").write(out + chr(10) + stamp)
    if old and old != out and os.path.basename(old).startswith("nuclear_option_src_") and os.path.isdir(old):
        shutil.rmtree(old, ignore_errors=True)  # the previous decompile of an older build
    return out


def grep(pattern, flags):
    root = folder()
    if root is None:
        sys.exit("nothing current decompiled: run python tools/decompile_game.py first (also needed after a game update)")
    shown, limit = 0, 200
    rx = re.compile(pattern, flags)
    for dirpath, _, files in os.walk(os.path.join(root, "src")):
        for name in files:
            if not name.endswith(".cs"):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8", errors="replace") as f:
                for n, line in enumerate(f, 1):
                    if rx.search(line):
                        print(f"{os.path.relpath(path, os.path.join(root, 'src'))}:{n}: {line.strip()[:160]}")
                        shown += 1
                        if shown >= limit:
                            print(f"(stopped at {limit} matches; narrow the pattern)")
                            return


def main(argv=None):
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    g = sub.add_parser("grep", help="search the decompiled source")
    g.add_argument("pattern")
    g.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--json", action="store_true", help="print the decompiled folder as JSON")
    a = ap.parse_args(argv)
    if a.cmd == "grep":
        grep(a.pattern, re.I if a.ignore_case else 0)
        return 0
    path = folder() or decompile()
    print(json.dumps({"decompiled_source": path, "assembly_csharp_sha256": dll_hash()}) if a.json else "decompiled source: " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
