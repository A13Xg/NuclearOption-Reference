"""Write each aircraft station's pylon count into catalog/catalog.json (stations[i].pylons) from a local Nuclear Option install.

Maintainer tool. It reads the game's asset files read-only with UnityPy (through catalog_check.Game) and writes only
catalog/catalog.json. It never runs in CI or in the tests.

    python tools/extract/pylons.py [--game "C:/.../Nuclear Option"] [--dry-run]

A station is one of an aircraft's hardpoint sets (WeaponManager.hardpointSets); its pylon count is the number of
hardpoints in the set. The game puts the station's mount on every hardpoint of the set, so a mount's round count is per
pylon: two pylons carry twice the rounds the mount names (fact loadout.paired-pylons). catalog_check.py compares the
field after a game update.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import catalog_check as cc  # noqa: E402  (exits with a message when UnityPy is missing)
from atomicio import write_text  # noqa: E402


def game_pylons(g):
    """{aircraft key: [pylon count per station]} for every aircraft of the game's Encyclopedia that is not disabled."""
    enc_o, E = g.encyclopedia()
    out = {}
    for pp in E["aircraft"]:
        o = g.obj(enc_o.assets_file, pp)
        if o is None:
            continue
        t = g.tt(o)
        if t.get("disabled") or not t.get("unitPrefab", {}).get("m_PathID"):
            continue
        for name, x, _ in g.monos(g.obj(o.assets_file, t["unitPrefab"])):
            if name == "WeaponManager":
                out[t["jsonKey"]] = [len(hs.get("hardpoints") or []) for hs in x.get("hardpointSets", [])]
                break
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--game", default=cc.DEFAULT_GAME, help="the game's install folder (read only)")
    ap.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    args = ap.parse_args()
    path = os.path.join(cc.ROOT, "catalog", "catalog.json")
    with open(path, encoding="utf-8") as f:
        cat = json.load(f)
    found = game_pylons(cc.Game(args.game))
    changed, problems = 0, []
    for key, e in cat["aircraft"].items():
        sts = e.get("stats", {}).get("stations", [])
        counts = found.get(key)
        if counts is None:
            problems.append(f"{key}: no WeaponManager in the game's prefab")
            continue
        if len(counts) != len(sts):
            problems.append(f"{key}: the game has {len(counts)} stations, the catalog {len(sts)}")
            continue
        for st, n in zip(sts, counts):
            if st.get("pylons") != n:
                print(f"  {key} station {st['index']} {st['name']!r}: pylons {st.get('pylons')} -> {n}")
                st["pylons"] = n
                changed += 1
    for p in problems:
        print("  PROBLEM", p)
    print(f"pylons: {changed} station(s) changed{' (dry run, nothing written)' if args.dry_run else ''}")
    if changed and not args.dry_run:
        write_text(path, json.dumps(cat, indent=1, ensure_ascii=True))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
