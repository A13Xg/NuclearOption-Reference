"""Compare a built mission with what was asked: a spec's `intent` block and an evaluation case's `expect` block share this format.

    from nomlib.intent import compare, check_shape
    rows = compare(expect, mission, verification_report)   # [{"item", "expected", "got", "ok"}]

The format (every key optional):
    map            "Terrain1" | "Terrain_naval" | "Terrain_inland1" (the key; a display name is refused)
    player         {"faction": "Boscali", "aircraft": ["CAS1", ...] (any of), "air_start": true|false}
    units          {"<faction or side>": {"total": RANGE, "vehicles": RANGE, ..., "types": {"MBT1": RANGE}}}   the player aircraft is not counted
    triggers       {"DestroyUnits": RANGE, ...}       objectives by game type (destroyed -> DestroyUnits, reached -> ReachWaypoints, ...)
    actions        {"SpawnUnit": RANGE, ...}          outcomes by game type (spawn -> SpawnUnit, end -> EndGame, ...)
    ends           ["Victory", "Defeat"]              endings the player can see (each must be possible)
    time_s         RANGE                              the latest time the mission is certain to have ended by (timeline)
    visible        RANGE                              objectives the player sees (not hidden, Mission Start excluded)
    playable       true                               no playability finding of the feasibility or threats checks
    difficulty     "normal" | ["easy", "normal"]      the playability difficulty rating (easy, normal, hard, very hard) of the hardest objective
    relies_on      ["unk.x", ...]                     the only untested mechanics or unknowns the mission may rely on (needs the build report)
    loadouts       {"Boscali": {"strike": RANGE}}     AI aircraft of a side whose loadout can fill a role (air, strike, sead, antiship; nomlib/loadouts.py)
    plan           [{id, side, type, count, where, why, loadout}]   the threat list (nomlib/plan.py): one row per entry, counting the units that
                                                      name it with `for: ID` (needs the build report)
    request        "the request's words"              what the plan's `why` lines quote (checked by missionEngine.py plan)
A RANGE is a number (exactly), or {"min": a, "max": b}.
"""
import maps
import terrain
from nomlib import loadouts as _loadouts

TRIGGER_OF = {"destroyed": "DestroyUnits", "reached": "ReachWaypoints", "seconds": "WaitSeconds", "captured": "CaptureAirbase", "events_done": "CompleteOtherObjective",
              "dialogue": "DialogueBox", "near_units": "ReachUnits", "crash": "CrashAircraft", "spot": "SpotUnit", "sortie": "SuccessfulSortie"}
ACTION_OF = {"spawn": "SpawnUnit", "remove": "RemoveUnit", "message": "ShowMessage", "score": "GiveScore", "airbase": "ModifyAirbase", "environment": "ModifyEnvironment",
             "faction": "ModifyFaction", "reveal": "RevealUnit", "stop": "StopOrCompleteObjective", "complete": "StopOrCompleteObjective", "start": "StartObjective", "end": "EndGame"}
KEYS = ("map", "player", "units", "triggers", "actions", "ends", "time_s", "visible", "playable", "difficulty", "depth", "relies_on", "waive", "note", "loadouts", "plan", "request")
RATINGS = ("easy", "normal", "hard", "very hard")
SIDE_FACTION = {"BLUFOR": "Boscali", "OPFOR": "Primeva", "Neutral": ""}
LISTS = ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers")


def _range(v):
    if isinstance(v, dict):
        return v.get("min"), v.get("max")
    return v, v


def _fits(v, got):
    lo, hi = _range(v)
    return got is not None and (lo is None or got >= lo) and (hi is None or got <= hi)


def _show(v):
    lo, hi = _range(v)
    return f"{lo}" if lo == hi else f"{lo if lo is not None else ''}..{hi if hi is not None else ''}"


def check_shape(expect):
    """Problems with an intent/expect block's shape (unknown keys, wrong types); [] when it is usable."""
    if not isinstance(expect, dict):
        return ["intent must be an object"]
    out = [f"intent: unknown key {k!r} (keys: {', '.join(KEYS)})" for k in expect if k not in KEYS]
    shapes = {"player": dict, "units": dict, "triggers": dict, "actions": dict, "ends": list, "relies_on": list, "waive": dict, "loadouts": dict, "plan": list, "request": str}
    for k, kind in shapes.items():
        if k in expect and not isinstance(expect[k], kind):
            out.append(f"intent.{k} must be {'an object' if kind is dict else 'a list'}, for example " + {
                "player": '{"faction": "Boscali"}', "units": '{"Primeva": {"vehicles": {"min": 6}}}', "triggers": '{"DestroyUnits": {"min": 1}}',
                "actions": '{"SpawnUnit": {"min": 2}}', "ends": '["Victory", "Defeat"]', "relies_on": '["unk.sam-network"]', "waive": '{"playable": "reason"}',
                "loadouts": '{"Boscali": {"strike": {"min": 2}}}', "plan": '[{"id": "sam", "side": "Primeva", "type": "RadarSAM1", "count": 1, "where": "...", "why": "..."}]',
                "request": '"the request, word for word"'}[k])
    if out:
        return out
    for k in ("triggers", "actions"):
        names = TRIGGER_OF.values() if k == "triggers" else set(ACTION_OF.values())
        for t in (expect.get(k) or {}):
            if t not in names and t not in (TRIGGER_OF if k == "triggers" else ACTION_OF):
                out.append(f"intent.{k}: {t!r} is not a {k[:-1]} type ({', '.join(sorted(set(names)))})")
    if "map" in expect and expect["map"] not in maps.keys():
        key = maps.canonical(expect["map"])
        out.append(f"intent.map: {expect['map']!r} names {maps.display_name(key)}; write its key, {key!r}" if key
                   else f"intent.map must be a map key ({', '.join(maps.keys())})")
    if "ends" in expect and not (isinstance(expect["ends"], list) and set(expect["ends"]) <= {"Victory", "Defeat"}):
        out.append("intent.ends must be a list of Victory / Defeat")
    for side, want in (expect.get("loadouts") or {}).items():
        if not isinstance(want, dict) or any(r not in _loadouts.ROLES for r in want):
            out.append(f"intent.loadouts.{side} must map roles ({', '.join(_loadouts.ROLES)}) to counts, for example {{\"strike\": {{\"min\": 2}}}}")
    if "difficulty" in expect:
        d = expect["difficulty"]
        if not (d in RATINGS or (isinstance(d, list) and d and all(x in RATINGS for x in d))):
            out.append(f"intent.difficulty must be one of {', '.join(RATINGS)} or a list of them, for example [\"normal\", \"hard\"]")
    if "depth" in expect:
        d = expect["depth"]
        if not (isinstance(d, dict) and set(d) == {"max_flat"} and isinstance(d["max_flat"], (int, float)) and not isinstance(d["max_flat"], bool)
                and 0 <= d["max_flat"] <= 1):
            out.append("intent.depth must be {\"max_flat\": SHARE}: the most of the air defence (0 to 1) one group may hold, for example {\"max_flat\": 0.6}")
    return out


def _airborne(aircraft, map_name):
    """True when the aircraft starts more than 50 m above the ground (a spawn at an airbase stands on it)."""
    pos = aircraft.get("globalPosition") or {}
    ground = terrain.height_at(map_name, pos.get("x", 0), pos.get("z", 0)) if map_name else None
    if ground is None:
        return (aircraft.get("startingSpeed") or 0) > 0
    return pos.get("y", 0) - ground > 50


def compare(expect, mission, rep, build_report=None):
    """One row per expectation: {"item", "expected", "got", "ok"}."""
    rows = []

    def row(item, expected, got, ok):
        rows.append({"item": item, "expected": expected, "got": got, "ok": bool(ok)})
    met = rep.get("metrics", {})
    if "map" in expect:
        want = maps.canonical(expect["map"]) or expect["map"]
        row("map", want, met.get("map"), met.get("map") == want)
    pl = expect.get("player") or {}
    players = [a for a in mission.get("aircraft", []) if isinstance(a, dict) and a.get("playerControlled")]
    if "faction" in pl:
        got = players[0].get("faction") if players else (met.get("player") or {}).get("faction")
        row("player.faction", pl["faction"], got, got == pl["faction"])
    if "aircraft" in pl:
        got = [a.get("type") for a in players]
        row("player.aircraft", "any of " + ", ".join(pl["aircraft"]), ", ".join(got) or "none (spawns at an airbase)", any(t in pl["aircraft"] for t in got))
    if "air_start" in pl:
        airborne = _airborne(players[0], met.get("map")) if players else False
        row("player.air_start", pl["air_start"], airborne, airborne == pl["air_start"])
    units = [(ln, u) for ln in LISTS for u in mission.get(ln, []) or [] if isinstance(u, dict) and not u.get("playerControlled")]
    for who, want in (expect.get("units") or {}).items():
        fac = SIDE_FACTION.get(who, "" if who == "Neutral" else who)
        mine = [(ln, u) for ln, u in units if (u.get("faction") or "") == fac]
        if "total" in want:
            row(f"units.{who}.total", _show(want["total"]), len(mine), _fits(want["total"], len(mine)))
        for ln in LISTS:
            if ln in want:
                n = sum(1 for l, _ in mine if l == ln)
                row(f"units.{who}.{ln}", _show(want[ln]), n, _fits(want[ln], n))
        for t, rng in (want.get("types") or {}).items():
            n = sum(1 for _, u in mine if u.get("type") == t)
            mine_too = sum(1 for a in players if a.get("type") == t and (a.get("faction") or "") == fac)
            ok = _fits(rng, n)
            row(f"units.{who}.types.{t}", _show(rng), f"{n} (the player's own aircraft is not counted: it belongs in player.aircraft)" if mine_too and not ok else n, ok)
    objectives = [o for o in mission.get("objectives", []) if isinstance(o, dict)]
    outcomes = [o for o in mission.get("outcomes", []) if isinstance(o, dict)]
    for t, rng in (expect.get("triggers") or {}).items():
        t = TRIGGER_OF.get(t, t)
        n = sum(1 for o in objectives if o.get("Type") == t)
        row(f"triggers.{t}", _show(rng), n, _fits(rng, n))
    for t, rng in (expect.get("actions") or {}).items():
        t = ACTION_OF.get(t, t)
        n = sum(1 for o in outcomes if o.get("Type") == t and not str(o.get("UniqueName", "")).endswith(".activate"))
        row(f"actions.{t}", _show(rng), n, _fits(rng, n))
    seen = sorted({e.get("player_sees") or e.get("end_type") for e in met.get("ends", [])} - {None})
    for e in expect.get("ends", []):
        row(f"ends.{e}", "possible", ", ".join(seen) or "none", e in seen)
    if "time_s" in expect:
        got = (met.get("timeline_summary") or {}).get("last_certain_s")
        row("time_s", _show(expect["time_s"]), got, _fits(expect["time_s"], got))
    if "visible" in expect:
        n = sum(1 for o in objectives if o.get("Type") != "None" and not o.get("Hidden"))
        row("visible", _show(expect["visible"]), n, _fits(expect["visible"], n))
    if expect.get("playable"):
        # one row per check, so a waiver names the one finding it accepts (`playable.threats`); waiving `playable` still accepts all three
        for chk in ("feasibility", "threats", "turnaround"):
            bad = [f["text"] for f in rep.get("playability", []) if f["check"] == chk]
            row(f"playable.{chk}", f"no {chk} finding", f"{len(bad)} finding(s)" + (f": {bad[0][:120]}" if bad else ""), not bad)
    if "difficulty" in expect:
        want = [expect["difficulty"]] if isinstance(expect["difficulty"], str) else list(expect["difficulty"])
        got = next((f.get("rating") for f in rep.get("playability", []) if f["check"] == "difficulty"), None)
        row("difficulty", " or ".join(want), got or "not rated (no player objective)", got in want)
    if isinstance(expect.get("depth"), dict) and "max_flat" in expect["depth"]:
        lim = float(expect["depth"]["max_flat"])
        got = next((f.get("flat") for f in rep.get("playability", []) if f["check"] == "depth"), None)
        row("depth.max_flat", f"at most {lim:.0%} of the air defence in one group", "no depth finding" if got is None else f"{got:.0%}",
            got is not None and got <= lim)
    if "relies_on" in expect and build_report is not None:
        got = [r["id"] for r in build_report.get("relies_on", [])]
        extra = [g for g in got if g not in expect["relies_on"]]
        row("relies_on", "only " + (", ".join(expect["relies_on"]) or "nothing untested"), ", ".join(got) or "nothing", not extra)
    for who, want in (expect.get("loadouts") or {}).items():
        fac = SIDE_FACTION.get(who, "" if who == "Neutral" else who)
        mine = [_loadouts.roles_of_keys([k.get("Key", "") for k in ((a.get("savedLoadout") or {}).get("Selected") or []) if isinstance(k, dict)])
                for a in mission.get("aircraft", []) or [] if isinstance(a, dict) and not a.get("playerControlled") and (a.get("faction") or "") == fac]
        for role, rng in want.items():
            n = sum(1 for roles in mine if role in roles)
            row(f"loadouts.{who}.{role}", _show(rng), n, _fits(rng, n))
    links = (build_report or {}).get("plan_links")
    for e in expect.get("plan") or []:
        if not isinstance(e, dict) or links is None:
            continue
        got = links.get(e.get("id"), [])
        want = e.get("count", {"min": 1})
        fac = SIDE_FACTION.get(e.get("side"), e.get("side"))
        wrong = [u["id"] for u in got if u.get("type") != e.get("type") or (u.get("faction") or "") != (fac or "")]
        row(f"plan.{e.get('id')}", f"{_show(want)} {e.get('type')} ({e.get('side')})", f"{len(got)} unit(s) with for: {e.get('id')}" + (f"; not {e.get('type')} of {e.get('side')}: {', '.join(wrong[:4])}" if wrong else ""),
            _fits(want, len(got)) and not wrong)
    waive = expect.get("waive") or {}
    for r in rows:
        key = r["item"] if r["item"] in waive else "playable" if r["item"].startswith("playable.") and "playable" in waive else None
        if not r["ok"] and key:
            r["ok"], r["waived"] = True, waive[key]
    return rows


def score(rows):
    return round(sum(r["ok"] for r in rows) / len(rows), 3) if rows else 1.0


def to_text(rows, title="INTENT"):
    out = [f"{title}: {sum(r['ok'] for r in rows)}/{len(rows)} match"]
    for r in rows:
        mark = "ok  " if r["ok"] and "waived" not in r else "WAIV" if r["ok"] else "MISS"
        out.append(f"  {mark} {r['item']:<32} expected {r['expected']}; got {r['got']}" + (f"  (waived: {r['waived']})" if "waived" in r else ""))
    return "\n".join(out)
