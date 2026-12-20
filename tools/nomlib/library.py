"""Loads the framework library (library/): components, facts, unknowns, entity cards, patterns (relations.json is read by ops.py)."""
import glob
import json
import os

import validate_mission as vm

LIB = os.path.join(vm.ROOT, "library")
_cache = {}


def _json(*parts):
    with open(os.path.join(LIB, *parts), encoding="utf-8") as f:
        return json.load(f)


def components():
    """{component id: definition} for every file in library/components."""
    if "components" not in _cache:
        out = {}
        for p in sorted(glob.glob(os.path.join(LIB, "components", "*", "*.json"))):
            with open(p, encoding="utf-8") as f:
                c = json.load(f)
            out[c["id"]] = c
        _cache["components"] = out
    return _cache["components"]


def facts():
    if "facts" not in _cache:
        _cache["facts"] = {f["id"]: f for f in _json("facts.json")["facts"]}
    return _cache["facts"]


def unknowns():
    if "unknowns" not in _cache:
        _cache["unknowns"] = {u["id"]: u for u in _json("unknowns.json")["unknowns"]}
    return _cache["unknowns"]


def hidden_patterns():
    """Pattern names an evaluation run hides from the agent (`NO_HIDE_PATTERNS`, comma-separated): a case must not be met by copying the
    pattern of the same name (eval/run.py sets it to the case being run)."""
    return {n.strip() for n in os.environ.get("NO_HIDE_PATTERNS", "").split(",") if n.strip()}


def patterns(include_hidden=False):
    """{pattern name: spec dict} for every file in library/patterns, less those an evaluation run hides (`hidden_patterns`) unless
    `include_hidden` (the component examples mined from the patterns use them all: a fragment is not the answer to a case)."""
    if "patterns" not in _cache:
        out = {}
        for p in sorted(glob.glob(os.path.join(LIB, "patterns", "*.json"))):
            with open(p, encoding="utf-8") as f:
                out[os.path.splitext(os.path.basename(p))[0]] = json.load(f)
        _cache["patterns"] = out
    if include_hidden:
        return _cache["patterns"]
    hide = hidden_patterns()
    return {k: v for k, v in _cache["patterns"].items() if k not in hide} if hide else _cache["patterns"]


def cards():
    """{entity id: card} for every file in library/entities."""
    if "cards" not in _cache:
        out = {}
        for p in sorted(glob.glob(os.path.join(LIB, "entities", "*", "*.json"))):
            with open(p, encoding="utf-8") as f:
                c = json.load(f)
            out[c["id"]] = c
        _cache["cards"] = out
    return _cache["cards"]

