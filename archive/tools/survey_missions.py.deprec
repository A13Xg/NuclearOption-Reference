"""Survey the shape of many mission files: which fields exist, how often, with what types and values. Read-only.

Usage: python tools/survey_missions.py [DIR_OR_FILE ...] [--json [OUT.json]] [--grep REGEX] [--min-version 6] [--include-ai]
  With no path it reads the Steam Workshop items for Nuclear Option (if installed) and the game's Missions folder.
  Output: one line per field path:  path  present/parent  types  [example values]
  Objectives and outcomes are split by Type (objectives[ReachWaypoints].waypoints[].Range) and list items are written as [].
  By default missions that tools/install.py generated (they carry a .noref-generated marker), files written by other AI tools (_claude, _codex, _google, the game's ReferenceMaterial folder) and this repo's own test missions are
  skipped, because they are not evidence of what the Mission Editor writes; --include-ai reads them too.
  --exclude drops further files whose path matches a regular expression.
  --grep keeps the paths that match a regular expression (for example  "airbases\\[\\]|waypoints").

Use it to see what the Mission Editor itself writes (Workshop items are saved by the editor) before deciding what a schema must require,
and to find field sets this repo has not tested. Files are only read; nothing from them is copied into the repo.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

import install
import paths

STEAM = paths.WORKSHOP
GAME_MISSIONS = paths.MISSIONS
SKIP = {"meta.json", "workshop.json", "manifest.json"}
# missions that are not evidence of what the Mission Editor writes: written by other AI tools, or generated or saved for this repo's own tests
AI_AND_TEST = r"_(claude|codex|google)\b|ReferenceMaterial|[\\/](test_\d|example_units|Heartland-|Restriction-Test|Sandbox)"


def generated_here(path):
    """True for a mission folder that tools/install.py wrote (it carries the marker), whatever its name."""
    return os.path.exists(os.path.join(os.path.dirname(path), install.MARKER))


def mission_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
        else:
            for f in glob.glob(os.path.join(p, "**", "*.json"), recursive=True):
                if os.path.basename(f) not in SKIP and "layout" not in os.path.basename(f):
                    yield f


def load(path):
    try:
        with open(path, "rb") as fh:
            d = json.loads(fh.read().decode("utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("JsonVersion"), int) else None


class Shape:
    def __init__(self):
        self.count = collections.Counter()      # path -> number of occurrences
        self.types = collections.defaultdict(collections.Counter)
        self.values = collections.defaultdict(collections.Counter)

    def walk(self, node, path):
        self.count[path] += 1
        self.types[path][type(node).__name__] += 1
        if isinstance(node, dict):
            for k, v in node.items():
                self.walk(v, f"{path}.{k}" if path else k)
        elif isinstance(node, list):
            for v in node:
                if path in ("objectives", "outcomes") and isinstance(v, dict):
                    self.walk(v, f"{path}[{v.get('Type')}]")
                else:
                    self.walk(v, path + "[]")
        elif isinstance(node, (str, bool)) or node is None:
            if len(self.values[path]) < 40:
                self.values[path][repr(node)[:50]] += 1


def parent_of(path):
    cut = max(path.rfind("."), path.rfind("["))
    return path[:cut] if cut > 0 else ""


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--json", nargs="?", const="-", metavar="OUT.json", help="print the survey as JSON, or write it to this file")
    ap.add_argument("--grep", help="only paths matching this regular expression")
    ap.add_argument("--min-version", type=int, default=6)
    ap.add_argument("--exclude", help="skip files whose path matches this regular expression")
    ap.add_argument("--include-ai", action="store_true", help="also read missions written by other AI tools and this repo's own tests")
    a = ap.parse_args()
    paths = a.paths or [p for p in (STEAM, GAME_MISSIONS) if os.path.isdir(p)]
    if not paths:
        sys.exit("no mission folders found; pass a folder or file")
    shape, versions, n = Shape(), collections.Counter(), 0
    pattern = "|".join(x for x in (a.exclude, None if a.include_ai else AI_AND_TEST) if x)
    skip = re.compile(pattern, re.I) if pattern else None
    for f in mission_files(paths):
        if (skip and skip.search(f)) or (not a.include_ai and generated_here(f)):
            continue
        m = load(f)
        if m is None:
            continue
        versions[m["JsonVersion"]] += 1
        if m["JsonVersion"] >= a.min_version:
            n += 1
            shape.walk(m, "")
    if a.json != "-":
        print(f"missions read: {n} (versions {dict(versions)})")
    rx = re.compile(a.grep) if a.grep else None
    out = {}
    for path in sorted(shape.count):
        if not path or (rx and not rx.search(path)):
            continue
        parent = parent_of(path)
        total = shape.count.get(parent, n) if parent else n
        types = dict(shape.types[path])
        vals = shape.values.get(path)
        ex = [k for k, _ in vals.most_common(6)] if vals and len(vals) <= 12 else []
        out[path] = {"present": shape.count[path], "parent": total, "types": types, "values": ex}
        if not a.json or a.json != "-":
            print(f"{path}  {shape.count[path]}/{total}  {'|'.join(types)}  {' '.join(ex)}")
    if a.json == "-":
        print(json.dumps({"missions": n, "versions": dict(versions), "paths": out}, indent=1))
    elif a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump({"missions": n, "versions": dict(versions), "paths": out}, fh, indent=1)


if __name__ == "__main__":
    main()
