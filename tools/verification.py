"""verification: check a mission and report its status and metrics.

Usage: python tools/verification.py MISSION [MISSION ...] [--json] [--strict] [--timeline] [--metrics-only]
       python tools/verification.py --list-rules | --explain RULE
MISSION is a mission file, or the name of a mission built with missionEngine.py (work/NAME/NAME.json).

Status is PASS or FAIL. FAIL means the game would refuse or break the mission: a schema error, a rule at error level, a name that points at nothing,
or a graph problem (an event nothing starts, a spawn that can never happen). Warnings are precautions and do not fail unless --strict.
Metrics: unit counts by kind, type and side, the player, airbases, objectives (triggers) and outcomes by type, how the mission ends, and the timeline.
Sides: BLUFOR is Boscali, OPFOR is Primeva (the game's two factions); an empty faction is Neutral, any other faction name is Other.
Exit 0 = PASS, 1 = FAIL, 2 = invalid usage or an unreadable file.

From Python: from verification import verify; report = verify(mission_dict) (never raises).

Every command takes --why "one line" (the reason, recorded in the session log) and --run NAME (log to that run).
The session log is described in tools/sessionlog.py; NO_LOG=1 turns it off.
"""
import argparse
import collections
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import validate_mission as vm  # noqa: E402
from nomlib import analysis, graph  # noqa: E402
from nomlib.ops import Mission  # noqa: E402

SIDE = {"Boscali": "BLUFOR", "Primeva": "OPFOR", "": "Neutral"}
SIDES = ("BLUFOR", "OPFOR", "Neutral")
LISTS = ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers")
WORK = paths.WORK


def side_of(faction):
    return SIDE.get(faction or "", "Other")


def _counter(items):
    return dict(sorted(collections.Counter(items).items(), key=lambda x: (-x[1], x[0])))


def _joinable_side(m):
    """The faction a player joins when no player aircraft is placed: the only joinable one, else None."""
    fs = [f.get("factionName") for f in m.get("factions", []) if isinstance(f, dict) and not f.get("preventJoin")]
    return fs[0] if len(fs) == 1 else None


def metrics_of(m, g):
    """The numbers describing a mission. g is the graph analysis (or None when it could not be made)."""
    units = {k: [u for u in m.get(k, []) if isinstance(u, dict)] for k in LISTS}
    everything = [(k, u) for k, us in units.items() for u in us]
    sides = {s: {"factions": set(), "total": 0, "by_list": collections.Counter()} for s in SIDES}
    for k, u in everything:
        s = side_of(u.get("faction"))
        sides.setdefault(s, {"factions": set(), "total": 0, "by_list": collections.Counter()})
        sides[s]["factions"].add(u.get("faction") or "")
        sides[s]["total"] += 1
        sides[s]["by_list"][k] += 1
    sides_out = {s: {"faction": ", ".join(sorted(f for f in v["factions"] if f)) or None, "total": v["total"], "by_list": dict(v["by_list"])} for s, v in sides.items()
                 if v["total"] or s in SIDES}
    players = [u for u in units["aircraft"] if u.get("playerControlled")]
    objectives = [o for o in m.get("objectives", []) if isinstance(o, dict)]
    outcomes = [o for o in m.get("outcomes", []) if isinstance(o, dict)]
    triggers = [o for o in objectives if o.get("Type") != "None"]
    by_name = {o.get("UniqueName"): o for o in objectives}
    listed_by = collections.defaultdict(list)
    for o in objectives:
        for n in o.get("Outcomes", []) or []:
            listed_by[n].append(o)
    player_faction = players[0].get("faction") if players else _joinable_side(m)
    ends = []
    for o in outcomes:
        if o.get("Type") != "EndGame":
            continue
        for obj in listed_by.get(o.get("UniqueName"), [None]):
            f = obj.get("Faction") if obj else None
            raw = o.get("endType")
            seen = raw
            if raw in ("Victory", "Defeat") and player_faction and f in ("Boscali", "Primeva") and f != player_faction:
                seen = "Defeat" if raw == "Victory" else "Victory"   # the game reads EndGame from the side of the objective's faction
            ends.append({"outcome": o.get("UniqueName"), "objective": obj.get("UniqueName") if obj else None, "objective_faction": f, "end_type": raw, "player_sees": seen if player_faction else None, "delay_s": o.get("endDelay")})
    airbases = [a for a in m.get("airbases", []) if isinstance(a, dict)]
    res = {
        "map": vm.map_name_of(m),
        "units": {"total": len(everything), "by_list": {k: len(us) for k, us in units.items() if us}, "by_type": _counter(u.get("type") for _, u in everything)},
        "sides": sides_out,
        "BLUFOR_count": sides_out["BLUFOR"]["total"], "OPFOR_count": sides_out["OPFOR"]["total"], "Neutral_count": sides_out["Neutral"]["total"],
        "player": {"count": len(players), "aircraft": [u.get("type") for u in players], "faction": player_faction, "side": side_of(player_faction) if player_faction else None,
                   "spawn": not players and vm.player_spawn_status(m) in ("verified", "potential")},
        "airbases": {"total": len(airbases), "by_owner": _counter(a.get("faction") or "(none)" for a in airbases)},
        "objectives": {"total": len(objectives), "hidden": sum(1 for o in objectives if o.get("Hidden"))},
        "triggers": {"total": len(triggers), "by_type": _counter(o.get("Type") for o in triggers), "by_side": _counter(side_of(o.get("Faction")) for o in triggers)},
        "outcomes": {"total": len(outcomes), "by_type": _counter(o.get("Type") for o in outcomes)},
        "waypoints": sum(len(u.get("waypoints", []) or []) for _, u in everything),
        "ends": ends,
        "mission_start_present": "Mission Start" in by_name,
    }
    if g:
        uc = g.get("unit_counts", {})
        res["units"]["at_start"], res["units"]["spawned_later"] = uc.get("at_start"), (uc.get("spawned_at_known_time", 0) + uc.get("spawned_at_unknown_time", 0))
        res["units"]["never_present"] = uc.get("never")
        res["units"]["max_simultaneous"] = uc.get("max_simultaneous")
        res["units"]["max_simultaneous_by_faction"] = uc.get("max_simultaneous_by_faction")
        tl = g.get("timeline", [])
        certain_ends = [r["fires_at"] for r in tl if r.get("certain") and r.get("fires_at") is not None]
        res["timeline"] = [{"event": r["objective"], "type": r["type"], "starts_at": r.get("starts_at"), "fires_between": r.get("fires_between"), "certain": r.get("certain"), "outcomes": r.get("outcomes")} for r in tl]
        certain = {r["objective"]: r.get("certain") for r in tl}
        for e in ends:   # an ending whose objective completes only through a player or an event is conditional
            e["conditional"] = e["objective"] is not None and certain.get(e["objective"]) is False
        wins = [e for e in ends if (e["player_sees"] or e["end_type"]) == "Victory"]
        res["success"] = ("conditional" if all(e["conditional"] for e in wins) else "certain") if wins else None
        fired = {r["objective"]: r.get("fires_at") for r in tl if r.get("certain")}
        over = [fired[e["objective"]] + (e["delay_s"] or 0) for e in ends if fired.get(e["objective"]) is not None]   # the mission is over by then: a later timer never matters
        res["timeline_summary"] = {"events": len(tl), "last_certain_s": min(max(certain_ends), *over) if certain_ends and over else max(certain_ends) if certain_ends else None,
                                   "event_dependent": sum(1 for r in tl if not r.get("certain"))}
    return res


WAIVABLE = ("no-units", "nobody-to-fly", "never-ends")
AIRBASE_SHIPS = ("AssaultCarrier1", "Destroyer1", "FleetCarrier1", "Frigate1", "SmallCarrier1")   # ships that registered as an airbase (rules.json); the game's Carrier Duel spawns its players on them


def playable_problems(m, met, waive=()):
    """What makes a mission unplayable although the game loads it. Each fails verification unless waived (--waive CODE)."""
    out = []
    bases = [a for a in m.get("airbases", []) if isinstance(a, dict)]
    if not met["units"]["total"] and "no-units" not in waive:
        out.append("no-units: the mission has no units")
    carriers = any(x.get("faction") in ("Boscali", "Primeva") and x.get("type") in AIRBASE_SHIPS for x in m.get("ships", []) if isinstance(x, dict))
    if not met["player"]["count"] and not any(a.get("faction") in ("Boscali", "Primeva") for a in bases) and not carriers and "nobody-to-fly" not in waive:
        out.append("nobody-to-fly: no player aircraft, and no airbase or carrier-class ship owned by a faction for a player to spawn at")
    if not met["ends"] and "never-ends" not in waive:
        out.append("never-ends: no EndGame outcome, so the mission never ends by itself")
    return out


def advisories_of(m, met):
    """Things the game accepts but that are usually a mistake. They never fail a mission."""
    out = []
    bases = [a for a in m.get("airbases", []) if isinstance(a, dict)]
    pf = met["player"]["faction"]
    if met["player"]["count"] and not any(a.get("faction") == pf for a in bases) and not any(s.get("faction") == pf for s in m.get("ships", []) if isinstance(s, dict)):
        out.append(f"the player ({pf}) owns no airbase or ship: nowhere to land or rearm")
    if bool(met["BLUFOR_count"]) != bool(met["OPFOR_count"]):
        out.append("only one side has units: nothing to fight")
    return out


def verify(mission, strict=False, waive=()):
    """The verification report of a mission dict. Never raises. `waive` accepts codes from WAIVABLE (a sandbox with no ending, for example)."""
    if not isinstance(mission, dict):
        return {"status": "FAIL", "ok": False, "failed_checks": ["schema"], "warnings": 0, "metrics": {},
                "checks": {"verifier": {"ok": False, "problems": [f"a mission is a JSON object; this file holds {type(mission).__name__}"]}}}
    try:
        data = copy.deepcopy(mission)
        r = vm.validate(copy.deepcopy(data))
        try:
            dangling = Mission(copy.deepcopy(data)).dangling()
        except Exception as e:  # a mission too damaged to read as a mission
            dangling = [{"owner": "mission", "field": "-", "name": f"unreadable: {type(e).__name__}"}]
        try:
            g = graph.analyze(data)
        except Exception as e:
            g = None
            graph_problems = [f"the graph could not be built: {type(e).__name__}: {e}"]
        else:
            graph_problems = list(g["problems"])
        errors = [{"id": f["id"], "description": f["description"], "offenders": f["offenders"]} for f in r["rule_failures"]]
        warnings = [{"id": w["id"], "offenders": w["offenders"]} for w in r["rule_warnings"]]
        checks = {
            "schema": {"ok": not r["schema_errors"], "problems": r["schema_errors"][:20], "count": len(r["schema_errors"])},
            "rules": {"ok": not errors, "errors": errors, "warnings": warnings, "range_warnings": r["range_warnings"], "unverified": r["unverified"]},
            "references": {"ok": not dangling, "dangling": dangling},
            "graph": {"ok": not graph_problems, "problems": graph_problems, "notes": list(g["notes"]) if g else []},
        }
        met = metrics_of(data, g)
        unplayable = playable_problems(data, met, waive)
        checks["playable"] = {"ok": not unplayable, "problems": unplayable, "waived": sorted(set(waive))}
        failed = [k for k, v in checks.items() if not v["ok"]]
        analysis_error = None
        try:
            findings = analysis.playability(data, g, met.get("ends", []))
        except Exception as e:  # a heuristic must never take the verifier down, but its silence must not read as "no finding"
            analysis_error = (f"the playability analysis crashed ({type(e).__name__}: {e}), so none of its estimates ran: feasibility, threats, air defence, "
                              f"support, turnaround and difficulty are UNCHECKED, not clear. Report it; until it is fixed, check those by hand and say so in the handover")
            findings = [{"check": "analysis", "text": analysis_error}]
        n_warn = len(warnings) + len(r["range_warnings"]) + (1 if analysis_error else 0)
        status = "FAIL" if failed or (strict and n_warn) else "PASS"
        return {"status": status, "ok": status == "PASS", "playability": findings, "failed_checks": failed + (["strict: warnings"] if strict and n_warn and not failed else []),
                "warnings": n_warn, "analysis_error": analysis_error, "advisories": advisories_of(data, met), "checks": checks, "metrics": met}
    except Exception as e:  # the verifier itself must not take the caller down
        return {"status": "FAIL", "ok": False, "failed_checks": ["verifier"], "warnings": 0,
                "checks": {"verifier": {"ok": False, "problems": [f"{type(e).__name__}: {e}"]}}, "metrics": {}}


# ---- text report ----------------------------------------------------------------------------------------------------------------------------
def _fmt_dict(d):
    return ", ".join(f"{k} {v}" for k, v in d.items()) or "none"


def _t(x):
    return "?" if x is None else f"{x:g}"


def to_text(rep, source=None, timeline=False, metrics_only=False):
    m = rep["metrics"]
    lines = [f"VERIFICATION: {rep['status']}" + (f"   {source}" if source else "") + (f"   (failed: {', '.join(rep['failed_checks'])})" if rep["failed_checks"] else "") + (f"   {rep['warnings']} warning(s)" if rep["warnings"] else "")]
    if not metrics_only:
        lines.append("CHECKS")
        c = rep["checks"]
        if "schema" in c:
            lines.append(f"  schema      {'ok' if c['schema']['ok'] else str(c['schema']['count']) + ' error(s)'}")
            lines += [f"    - {p}" for p in c["schema"]["problems"][:8]]
            lines.append(f"  rules       {'ok' if c['rules']['ok'] else str(len(c['rules']['errors'])) + ' error(s)'}, {len(c['rules']['warnings'])} warning(s)")
            for f in c["rules"]["errors"]:
                lines.append(f"    ERROR {f['id']}: {f['description'][:110]}" + (f" {f['offenders']}" if f["offenders"] else ""))
            for w in c["rules"]["warnings"]:
                lines.append(f"    warning {w['id']}" + (f" {w['offenders']}" if w["offenders"] else ""))
            for w in c["rules"]["range_warnings"][:6]:
                lines.append(f"    range warning: {w}")
            lines.append(f"  references  {'ok' if c['references']['ok'] else str(len(c['references']['dangling'])) + ' dangling'}")
            lines += [f"    - {d['owner']}.{d['field']} names {d['name']!r} which does not exist" for d in c["references"]["dangling"][:8]]
            lines.append(f"  graph       {'ok' if c['graph']['ok'] else str(len(c['graph']['problems'])) + ' problem(s)'}")
            lines += [f"    - {p}" for p in c["graph"]["problems"][:8]]
            lines += [f"    note: {n}" for n in c["graph"]["notes"][:6]]
            if "playable" in c:
                pc = c["playable"]
                lines.append(f"  playable    {'ok' if pc['ok'] else str(len(pc['problems'])) + ' problem(s)'}" + (f" (waived: {', '.join(pc['waived'])})" if pc["waived"] else ""))
                lines += [f"    - {p} (accept it with --waive {p.split(':')[0]})" for p in pc["problems"]]
        else:
            lines += [f"  verifier: {p}" for p in c["verifier"]["problems"]]
    if rep.get("analysis_error"):
        lines.append(f"WARNING: {rep['analysis_error']}")
    if rep.get("playability"):
        lines.append("PLAYABILITY (estimates from the catalog and the ground grid; they never fail a mission, but each is a way it may not play as intended)")
        lines += [f"  {f['check']}: {f['text']}" for f in rep["playability"]]
    for adv in rep.get("advisories", []):
        lines.append(f"ADVISORY: {adv}")
    if not m:
        return "\n".join(lines)
    u, p, s = m["units"], m["player"], m["sides"]
    lines.append("METRICS")
    lines.append(f"  map         {m['map']}")
    lines.append(f"  units       {u['total']}: {_fmt_dict(u['by_list'])}" + (f"   (at start {u.get('at_start')}, spawned later {u.get('spawned_later')}, most at once {u.get('max_simultaneous')})" if "at_start" in u else ""))
    for side in SIDES + tuple(k for k in s if k not in SIDES):   # "Other": faction names other than Boscali and Primeva
        v = s[side]
        lines.append(f"  {side:<11} {v['total']}" + (f" ({v['faction']})" if v["faction"] else "") + (f": {_fmt_dict(v['by_list'])}" if v["total"] else ""))
    if u.get("max_simultaneous_by_faction"):
        lines.append(f"  most at once by faction  {_fmt_dict(u['max_simultaneous_by_faction'])}")
    lines.append(f"  player      {p['count']} aircraft" + (f": {', '.join(p['aircraft'])} ({p['faction']}, {p['side']})" if p["count"] else " placed: the player picks one at a spawn of their faction" if p.get("spawn") else " (nobody to fly: add a player aircraft or an airbase to spawn at)"))
    lines.append(f"  airbases    {m['airbases']['total']}" + (f" ({_fmt_dict(m['airbases']['by_owner'])})" if m["airbases"]["total"] else ""))
    lines.append(f"  triggers    {m['triggers']['total']}: {_fmt_dict(m['triggers']['by_type'])}   (by side: {_fmt_dict(m['triggers']['by_side'])}; hidden {m['objectives']['hidden']})")
    lines.append(f"  outcomes    {m['outcomes']['total']}: {_fmt_dict(m['outcomes']['by_type'])}")
    lines.append(f"  waypoints   {m['waypoints']}")
    for e in m["ends"]:
        lines.append(f"  ends        {e['end_type']} from {e['objective']} ({e['objective_faction'] or 'no faction'}) after {_t(e['delay_s'])} s" + (f"; the player sees {e['player_sees']}" if e["player_sees"] and e["player_sees"] != e["end_type"] else "")
                     + ("   (conditional: depends on a player or an event)" if e.get("conditional") else ""))
    if m.get("success") == "conditional":
        lines.append("  success     conditional: every victory depends on the player or an event, which static analysis cannot decide")
    if not m["ends"]:
        lines.append("  ends        no EndGame outcome: the mission never ends by itself")
    lines.append("  unchecked   faction, settings and player.aircraft contents are schema-checked only; their effect in game is not analysed")
    if "timeline_summary" in m:
        ts = m["timeline_summary"]
        lines.append(f"  timeline    {ts['events']} events; the last one certain to fire does so at {_t(ts['last_certain_s'])} s; {ts['event_dependent']} depend on a player or an event")
        if timeline:
            lines.append("TIMELINE (seconds from mission start; ? = no latest time is known)")
            for r in m["timeline"]:
                lo, hi = (r["fires_between"] or [None, None])[:2]
                lines.append(f"  {r['event'][:30]:30} {r['type']:22} starts {_t(r['starts_at']):>6}  fires {_t(lo):>6}..{_t(hi):<6} {'' if r['certain'] else '(conditional)'}")
    return "\n".join(lines)


# ---- command line ---------------------------------------------------------------------------------------------------------------------------
def resolve(arg):
    """The path of a mission: the file itself, or work/NAME/NAME.json for a mission built with missionEngine.py."""
    if os.path.isfile(arg):
        return arg
    built = os.path.join(WORK, arg, arg + ".json")
    return built if os.path.isfile(built) else None


def load(path):
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8-sig"))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("missions", nargs="*")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--strict", action="store_true", help="warnings also fail")
    ap.add_argument("--waive", action="append", default=[], choices=WAIVABLE, help="accept a mission with no units, nobody to fly or no ending")
    ap.add_argument("--timeline", action="store_true", help="print the event timeline")
    ap.add_argument("--metrics-only", action="store_true", help="only the metrics")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--explain", metavar="RULE")
    a = ap.parse_args(argv)
    rules = vm._data_init()["rules"]
    from nomlib.problems import RULES as SPEC_RULES
    if a.list_rules:
        print("rules of the built mission (rules.json):")
        for r in rules:
            print(f"{r['id']:44} {r.get('level', 'error'):8} {r['description'][:80]}")
        print("\nrules of spec problems (the compiler, plan and edits; tools/nomlib/problems.py):")
        for rid, (bucket, fix) in SPEC_RULES.items():
            print(f"{rid:44} {bucket:12} {fix[:80]}")
        return 0
    if a.explain:
        hit = [r for r in rules if r["id"] == a.explain]
        if hit:
            print(json.dumps(hit[0], indent=2, ensure_ascii=False))
            return 0
        if a.explain in SPEC_RULES:
            bucket, fix = SPEC_RULES[a.explain]
            print(json.dumps({"id": a.explain, "source": "tools/nomlib/problems.py (a spec problem: the compiler, plan or an edit)", "bucket": bucket, "fix": fix},
                             indent=2, ensure_ascii=False))
            return 0
        print(f"no rule {a.explain!r}; --list-rules shows them")
        return 2
    if not a.missions:
        ap.error("give a mission file or the name of a built mission")
    rows, worst = [], 0
    for arg in a.missions:
        path = resolve(arg)
        if path is None:
            print(f"{arg}: no such file, and no built mission of that name (work/{arg}/{arg}.json)", file=sys.stderr)
            return 2
        try:
            mission = load(path)
        except (OSError, ValueError) as e:
            print(f"{path}: cannot be read as JSON ({e})", file=sys.stderr)
            return 2
        if isinstance(mission, dict) and "objectives" not in mission and os.path.basename(str(path)).lower() == "meta.json":
            print(f"{path} is an export's metadata, not a mission: verify the mission file beside it", file=sys.stderr)
            return 2
        rep = verify(mission, strict=a.strict, waive=a.waive)
        worst = max(worst, 0 if rep["ok"] else 1)
        if a.json:
            rows.append({"mission": path, **rep})
        else:
            print(to_text(rep, path, a.timeline, a.metrics_only))
            if len(a.missions) > 1:
                print()
    if a.json:
        print(json.dumps(rows if len(rows) > 1 else rows[0], indent=2, ensure_ascii=False))
    return worst


if __name__ == "__main__":
    import sessionlog  # noqa: E402
    sys.exit(sessionlog.run(main, "verification"))
