"""Loads the framework library (library/): components, facts, unknowns, relations, entity cards, patterns."""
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


def patterns():
    """{pattern name: spec dict} for every file in library/patterns."""
    if "patterns" not in _cache:
        out = {}
        for p in sorted(glob.glob(os.path.join(LIB, "patterns", "*.json"))):
            with open(p, encoding="utf-8") as f:
                out[os.path.splitext(os.path.basename(p))[0]] = json.load(f)
        _cache["patterns"] = out
    return _cache["patterns"]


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


def reset():
    _cache.clear()
