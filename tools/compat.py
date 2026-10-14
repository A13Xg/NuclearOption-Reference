"""Check compatibility.json: do the stamps in the data files agree with it and, with --installed, with the installed game.

Usage: python tools/compat.py [--installed] [--json]
Exit 0 when everything agrees, 1 when a stamp differs (or the manifest is damaged), 2 when --installed was given and the game is not installed.
Without --installed only the stored stamps are compared, so it works on a machine without the game. A game update shows up as the installed build differing from the manifest:
the data is then not wrong, it has not been re-checked (TODO P02).
"""
import json
import os
import sys

import paths

MANIFEST = os.path.join(paths.REPO, "compatibility.json")


def read_json(rel):
    with open(os.path.join(paths.REPO, rel), encoding="utf-8") as f:
        return json.load(f)


def check(installed=None, manifest=None):
    """List of {"what", "ok", "detail"}; `installed` is the installed game's sha256, or None when it was not asked for."""
    m = manifest or read_json("compatibility.json")
    want = m["game"]["assembly_csharp_sha256"]
    rows = []
    for s in m["stamped_files"]:
        try:
            have = read_json(s["file"]).get(s["key"])
        except (OSError, ValueError):
            have = None
        rows.append({"what": s["file"], "ok": have == want, "detail": f"stamp {str(have)[:12]} against manifest {want[:12]}"})
    if installed is not None:
        rows.append({"what": "installed game", "ok": installed == want, "detail": f"installed {installed[:12]} against manifest {want[:12]}" + ("" if installed == want else " (the game was updated: re-check, TODO P02)")})
    return rows


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--installed", action="store_true", help="also compare with the installed game's Assembly-CSharp.dll")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON")
    a = ap.parse_args(argv)
    now = None
    if a.installed:
        now = paths.build_stamp()
        if now is None:
            print(f"the game was not found at {paths.GAME_INSTALL}; set NUCLEAR_OPTION_DIR")
            return 2
    try:
        rows = check(now)
    except (OSError, ValueError, KeyError) as e:
        print(f"compatibility.json is missing or damaged: {type(e).__name__}: {e}")
        return 1
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        for r in rows:
            print(("ok     " if r["ok"] else "DIFFERS"), r["what"], "-", r["detail"])
    return 0 if all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
