"""What is known, per airbase and aircraft type, about four separate questions (they are different capabilities, GPT-Audit A11):

    can_ai_land      an AI aircraft of this type flew to the airbase and came to rest
    can_player_spawn a player of the owning faction can buy an airframe and spawn there
    can_ai_launch    an AI aircraft is launched from the airbase
    can_service      the airbase rearms or refuels (a unit placed there is serviced)

Each answer is "yes", "no" or "unknown" with the evidence file; nothing is inferred from another question (an AI that lands at an airbase says nothing about a player spawning there).
    from nomlib.capability import airbase_capabilities
    airbase_capabilities("Terrain1", "South Boscali General Aviation", "VTOLTrainer1")
    python tools/catalogUse.py can "South Boscali General Aviation" VTOLTrainer1 [--map Heartland]
"""
import json
import os

import maps
import paths

LANDINGS = "registries/ai-airbase-landings.json"
AIRBASES = "registries/airbases.json"


def _load(rel):
    with open(os.path.join(paths.REPO, rel), encoding="utf-8") as f:
        return json.load(f)


def airbase_capabilities(map_name, airbase, aircraft_type):
    """{"can_ai_land": {...}, "can_player_spawn": {...}, "can_ai_launch": {...}, "can_service": {...}}; each {"answer": yes/no/unknown, "basis": text, "evidence": file}.
    Raises ValueError for a map or an airbase the repository does not know."""
    key = maps.resolve(map_name)
    registry = _load(AIRBASES)
    by_name = {(a.get("display_name") or a["key"]).lower(): a["key"] for a in registry["maps"][key]}
    airbase = by_name.get(airbase.strip().lower(), airbase) if isinstance(airbase, str) else airbase  # the name the game shows also works
    if airbase not in {a["key"] for a in registry["maps"][key]}:
        raise ValueError(f"{airbase!r} is not a native airbase of {key}; use one of: " + ", ".join(a["key"] for a in registry["maps"][key]))
    land = _load(LANDINGS)
    out = {}
    if aircraft_type in land["seen_at_rest"].get(airbase, []):
        out["can_ai_land"] = {"answer": "yes", "basis": f"{aircraft_type} was seen to come to rest at {airbase} after being placed 8 km away with no orders", "evidence": LANDINGS + " seen_at_rest"}
    elif aircraft_type in land["seen_destroyed_when_only_airbase"]["types_by_airbase"].get(airbase, []):
        out["can_ai_land"] = {"answer": "no", "basis": f"{aircraft_type} was destroyed about 19 s after the start when {airbase} was the only airbase its faction owned: it does not use it", "evidence": LANDINGS + " seen_destroyed_when_only_airbase"}
    else:
        out["can_ai_land"] = {"answer": "unknown", "basis": f"no run placed {aircraft_type} near {airbase}", "evidence": LANDINGS}
    seen = registry["player_spawn_seen"]["airbases"].get(key, [])
    if airbase in seen:
        out["can_player_spawn"] = {"answer": "yes", "basis": f"a player of the owning faction bought an airframe and spawned at {airbase}; which aircraft types it offers was not recorded", "evidence": AIRBASES + " player_spawn_seen"}
    else:
        out["can_player_spawn"] = {"answer": "unknown", "basis": f"no player spawn at {airbase} was run (only {', '.join(seen) or 'none'}), whatever AI aircraft do there", "evidence": AIRBASES + " player_spawn_seen"}
    if airbase == "Maris Airport":
        out["can_ai_launch"] = {"answer": "yes", "basis": "a new Fighter1 appeared on the ground at Maris Airport and took off about 190 s after two AI Fighter1 of its faction landed there (one run, fact ai.airbase-relaunch-maris)", "evidence": "library/facts.json"}
    else:
        out["can_ai_launch"] = {"answer": "unknown", "basis": f"seen only at Maris Airport (fact ai.airbase-relaunch-maris) and at carriers; not run at {airbase}", "evidence": "library/facts.json"}
    out["can_service"] = {"answer": "unknown", "basis": "servicing at an airbase was not tested (unk.vtol-service for VTOL)", "evidence": "library/unknowns.json"}
    return out
