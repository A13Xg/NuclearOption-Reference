"""Check the missions that ship inside the game (the campaign, tutorials and multiplayer missions) with this repository's validator and graph, and keep only a summary.

Usage: python tools/survey_builtin_missions.py                 # read the missions from the game and write candidates/builtin-missions.json (a summary, no mission content)
       python tools/survey_builtin_missions.py --check         # read again and compare with the file; exit 1 on a difference, 2 when the game or UnityPy is missing
       python tools/survey_builtin_missions.py --export DIR    # also write the mission files to DIR for reading (DIR must be outside this repository)
The missions are text assets in NuclearOption_Data/resources.assets. They are the game developer's content: they are read here, summarised and never copied into the repository.
The summary says, per mission: the JsonVersion (older ones are converted by the game when it loads them), the map, how many units of each kind, the objective and outcome types used, what
the validator and the graph say, so the game's own missions act as a corpus the framework is checked against. Nothing here was seen in play. Requires UnityPy (pip install UnityPy).
"""
import hashlib
import json
import os
import sys

import maps
import paths
import validate_mission as vm
from nomlib import graph
from nomlib.ops import UNIT_LISTS

GAME = paths.GAME_INSTALL
UNITY_VERSION = "2022.3.62f2"
OUT = os.path.join(paths.REPO, "candidates")
FILE = "builtin-missions.json"


def extract(game=None):
    """[(asset name, text)] of every mission text asset (one that holds a JsonVersion) in the installed game. Raises SystemExit(2) when UnityPy or the game is missing."""
    game = game or GAME
    try:
        import UnityPy
    except ImportError:
        print("UnityPy is not installed (pip install UnityPy)")
        raise SystemExit(2)
    assets = os.path.join(game, "NuclearOption_Data", "resources.assets")
    if not os.path.exists(assets):
        print(f"the game was not found at {game}; set NUCLEAR_OPTION_DIR to its install folder")
        raise SystemExit(2)
    UnityPy.config.FALLBACK_UNITY_VERSION = UNITY_VERSION
    out = []
    for obj in UnityPy.load(assets).objects:
        if obj.type.name == "TextAsset":
            r = obj.read()
            text = r.m_Script if isinstance(r.m_Script, str) else bytes(r.m_Script).decode("utf-8", "ignore")
            if "JsonVersion" in text:
                out.append((r.m_Name, text.lstrip("﻿")))
    return sorted(out)


def summarize(name, text):
    """One row of the summary for a mission text (parse failures are recorded, not raised)."""
    try:
        m = json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except ValueError as e:
        return {"name": name, "parse_error": str(e)[:80]}
    if not isinstance(m, dict):
        return {"name": name, "parse_error": "not an object"}
    row = {"name": name, "json_version": m.get("JsonVersion"), "map": maps.canonical(m.get("MapKey")) if isinstance(m.get("MapKey"), dict) else None,
           "counts": {k: len(m[k]) for k in UNIT_LISTS + ("buildings", "scenery", "missiles", "pilots", "factions", "airbases", "objectives", "outcomes") if isinstance(m.get(k), list)},
           "objective_types": sorted({o.get("Type") for o in m.get("objectives", []) if isinstance(o, dict)} - {None}),
           "outcome_types": sorted({o.get("Type") for o in m.get("outcomes", []) if isinstance(o, dict)} - {None})}
    if m.get("JsonVersion") != vm_json_version():
        row["verdict"] = "older JsonVersion: the game converts it when it loads it; this repository checks only JsonVersion 6"
        return row
    res = vm.validate(m)
    g = graph.analyze(m)
    row["verdict"] = {"ok": res["ok"], "schema_errors": len(res["schema_errors"]), "unknown_fields": len(vm.unknown_fields(m)),
                      "errors": sorted(f["id"] for f in res["rule_failures"]), "warnings": sorted(f["id"] for f in res["rule_warnings"])}
    row["graph"] = {"problems": len(g["problems"]), "notes": len(g["notes"]), "hidden_unstarted_objectives": sum("is hidden, has no outcomes and nothing starts it" in n for n in g["notes"])}
    return row


def vm_json_version():
    return 6


def document(build, resources_hash, rows):
    v6 = [r for r in rows if "verdict" in r and isinstance(r["verdict"], dict)]
    return {"description": "A summary of the missions that ship inside the game, checked with this repository's validator and graph. The missions themselves are the game developer's content and are not stored here; "
                           "python tools/survey_builtin_missions.py --export DIR writes them elsewhere for reading. Not seen in play.",
            "assembly_csharp_sha256": build, "resources_assets_sha256": resources_hash, "unity_version": UNITY_VERSION,
            "totals": {"missions": len(rows), "json_version_6": len(v6), "older_json_version": sum(1 for r in rows if isinstance(r.get("verdict"), str)), "unreadable": sum(1 for r in rows if "parse_error" in r),
                       "valid": sum(r["verdict"]["ok"] for r in v6), "with_schema_errors": sum(r["verdict"]["schema_errors"] > 0 for r in v6), "with_unknown_fields": sum(r["verdict"]["unknown_fields"] > 0 for r in v6),
                       "with_graph_problems": sum(r["graph"]["problems"] > 0 for r in v6)},
            "objective_types_used": sorted({t for r in rows for t in r.get("objective_types", [])}),
            "outcome_types_used": sorted({t for r in rows for t in r.get("outcome_types", [])}),
            "missions": rows}


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def inside_repo(path):
    root, p = os.path.realpath(paths.REPO), os.path.realpath(path)
    return os.path.commonpath([root, p]) == root


def main(argv=None, extractor=None, build=None, out_dir=None, resources_hash=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="read again and compare with the file; exit 1 on a difference, 2 when the game or UnityPy is missing")
    ap.add_argument("--export", metavar="DIR", help="also write the mission files to DIR (outside this repository)")
    a = ap.parse_args(argv)
    out_dir = out_dir or OUT
    if a.export and inside_repo(a.export):
        print("--export DIR must be outside this repository: the missions are the game developer's content")
        return 2
    now = (build or paths.build_stamp)()
    if now is None:
        print(f"the game was not found at {GAME}: no Assembly-CSharp.dll to stamp the summary with; set NUCLEAR_OPTION_DIR")
        return 2
    texts = sorted((extractor or extract)(GAME))
    res_hash = resources_hash if resources_hash is not None else file_hash(os.path.join(GAME, "NuclearOption_Data", "resources.assets"))
    doc = document(now, res_hash, [summarize(n, t) for n, t in texts])
    text = json.dumps(doc, indent=1) + chr(10)
    if a.export:
        os.makedirs(a.export, exist_ok=True)
        for n, t in texts:
            with open(os.path.join(a.export, "".join(c if c.isalnum() or c in " -_." else "_" for c in n) + ".json"), "w", encoding="utf-8", newline=chr(10)) as f:
                f.write(t)
        print("wrote", len(texts), "mission files to", a.export)
    path = os.path.join(out_dir, FILE)
    if a.check:
        try:
            with open(path, encoding="utf-8", newline=None) as f:
                same = f.read() == text
        except OSError:
            same = False
        print("the built-in mission summary is current" if same else f"STALE {FILE}: run python tools/survey_builtin_missions.py")
        return 0 if same else 1
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(text)
    print("wrote", FILE, doc["totals"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
