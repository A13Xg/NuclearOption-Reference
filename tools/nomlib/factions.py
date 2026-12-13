"""Which side the game itself gives each unit type: registries/faction-use.json, read from the game's files (its two FactionDefinition assets and its own missions).

    from nomlib import factions
    factions.sides("vehicles", "MBT1")        # {"Boscali": 0, "Primeva": 7}: how many of the game's missions place it for each side; None for a type they never cover
    factions.given_to("vehicles", "MBT1")     # ["Primeva"]: the sides the game's missions give it ([] when they place it for neither)
    factions.platoons("Primeva")              # [{"name", "units": {key: count}}]: the convoy groups the faction buys, in the game's order
    factions.platoons_with("RadarSAM1")       # [(faction, platoon name, count)]
    factions.misfit("vehicles", "MBT1", "Boscali")   # a one-line reason when the game's missions never give this side this type, else None

Only aircraft, ships and ground vehicles are covered (the registry's lists); buildings, containers and scenery are not.
"""
import functools
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = os.path.join("registries", "faction-use.json")
SIDES = {"Boscali": "B", "Primeva": "P"}
LISTS = ("aircraft", "ships", "vehicles")


@functools.lru_cache(maxsize=1)
def registry():
    with open(os.path.join(ROOT, FILE), encoding="utf-8") as f:
        return json.load(f)


def sides(list_name, key):
    """{faction: number of the game's missions that place the type for it}, or None for a type the registry does not list (or a list it does not cover)."""
    row = registry()["built_in_missions"].get(list_name, {}).get(key)
    return None if row is None else {f: int(row.get(s, 0)) for f, s in SIDES.items()}


def given_to(list_name, key):
    s = sides(list_name, key)
    return [] if s is None else [f for f, n in s.items() if n > 0]


def platoons(faction):
    return list(registry()["platoons"].get(faction, []))


def platoons_with(key):
    return [(f, p["name"], p["units"][key]) for f, ps in registry()["platoons"].items() for p in ps if key in p["units"]]


def misfit(list_name, key, faction):
    """Why a unit of this type and side does not fit the game's own missions (one line), or None when it does or nothing is known.
    A type in a covered list that the game's missions never place gets a line too; neutral units and uncovered lists never do."""
    if faction not in SIDES or list_name not in LISTS:
        return None
    s = sides(list_name, key)
    if s is None:
        return f"the game's own missions never place {key} for either side"
    if s[faction] == 0:
        other = [f for f, n in s.items() if n > 0]
        return f"the game's own missions never give {key} to {faction}" + ("; they give it to " + " and ".join(f"{f} ({s[f]} mission{'s' if s[f] != 1 else ''})" for f in other) if other else "")
    return None
