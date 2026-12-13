"""Static analysis of a mission's objective / outcome / unit graph: what starts what, what spawns when, what can never happen.

    from nomlib.graph import analyze
    g = analyze(mission)       # dict: objectives, outcomes, units, timeline, problems, notes
    python tools/verification.py mission.json --timeline   (text); graph.analyze(mission) / to_dot(g) from Python

An objective is *activated* when Mission Start (or an activated objective's completion) fires a StartObjective outcome that names it. Times are
earliest-possible seconds from mission start where every step before is a WaitSeconds; a step that depends on a player or on an event in the world makes the
time unknown (None). The recorder reads about 1 s later than these times.
Each timeline row also has starts_between and fires_between ([earliest, latest], latest None when it waits for a player or an event) and certain (reached from Mission Start through timers only);
unit_counts is a ceiling on units present at once; a note says when the only path to an EndGame is conditional.
"""
import math

import validate_mission as vm
from nomlib.ops import UNIT_LISTS

POSITION_TYPES = ("DestroyUnits", "CaptureAirbase", "ReachWaypoints", "ReachUnits")
PLAYER_TYPES = ("ReachWaypoints", "ReachUnits", "DialogueBox", "CrashAircraft", "SpotUnit", "SuccessfulSortie")


def _bounds(objs, starts, root, order):
    """Per activated objective {starts_lo, starts_hi, fires_lo, fires_hi, certain}: the earliest and latest second (from mission start) at which it can start and fire, hi None when no upper bound
    is known (it waits for a player or an event), and whether it is certain to fire (reached from Mission Start through timers only). Lower bounds are valid even when a step depends on an event:
    nothing fires before it starts, a timer adds its seconds, CompleteOtherObjective cannot fire before the targets it needs."""
    parents = {n: [] for n in objs}
    for p, kids in starts.items():
        for c in kids:
            parents[c].append(p)
    s_lo, s_hi, f_lo, f_hi, sure = {}, {}, {}, {}, {}
    if root:
        s_lo[root], s_hi[root] = 0.0, 0.0
    hi_add = lambda a, b: None if a is None or b is None else a + b
    for _ in range(len(order) + 2):
        for n in order:
            if n != root:
                ps = [p for p in parents[n] if p in f_lo]
                if not ps:
                    continue
                s_lo[n] = min(f_lo[p] for p in ps)
                finite = [f_hi[p] for p in ps if f_hi.get(p) is not None]
                s_hi[n] = min(finite) if finite else None
            if n not in s_lo:
                continue
            o, t = objs[n], objs[n].get("Type")
            lo, hi = s_lo[n], s_hi[n]
            if t == "WaitSeconds":
                sec = float(o.get("seconds", 0.0))
                lo, hi = s_lo[n] + sec, hi_add(s_hi[n], sec)
            elif t == "CompleteOtherObjective":
                targets = [x for x in o.get("targetObjectives", []) if x in objs]
                known = [x for x in targets if x in f_lo]
                order_ = o.get("completeOrder", "CompleteAll")
                need = max(1, math.ceil(float(o.get("completeSomePercent", 0.5)) * len(targets))) if order_ == "CompleteSome" else 1 if order_ == "CompleteAny" else len(targets)
                if targets and len(known) >= need:
                    los = sorted(f_lo[x] for x in known)
                    lo = max(s_lo[n], los[need - 1] if order_ in ("CompleteAny", "CompleteSome") else los[-1])
                    finite = sorted(h for h in (f_hi[x] for x in known) if h is not None)
                    if order_ == "CompleteAny":
                        done = finite[0] if finite else None
                    elif order_ == "CompleteSome":
                        done = finite[need - 1] if len(finite) >= need else None
                    else:
                        done = max(finite) if len(finite) == len(targets) else None
                    # an objective activated after its targets finished may or may not see those completions (untested):
                    # the upper bound only holds when it is activated before the targets can finish
                    hi = max(hi, done) if done is not None and hi is not None and hi <= los[0] else None
                else:
                    lo, hi = s_lo[n], None
            elif t != "None":
                hi = None
            f_lo[n], f_hi[n] = lo, hi
            sure[n] = (n == root or any(sure.get(p) for p in parents[n])) and hi is not None
    return {n: {"starts_lo": s_lo.get(n), "starts_hi": s_hi.get(n), "fires_lo": f_lo.get(n), "fires_hi": f_hi.get(n), "certain": bool(sure.get(n))} for n in order}


def _unit_counts(unit_rows, units):
    """Upper bounds on how many units can be present at once: everything at the start plus everything any SpawnUnit outcome can bring in, whenever it fires.
    RemoveUnit outcomes and losses in play are ignored, so this is a ceiling, not a prediction."""
    by_faction, tally = {}, {"at_start": 0, "spawned_at_known_time": 0, "spawned_at_unknown_time": 0, "never": 0}
    for u in unit_rows:
        key = {"start": "at_start", "never": "never"}.get(u["present"]) or ("spawned_at_known_time" if u["at"] is not None else "spawned_at_unknown_time")
        tally[key] += 1
        if key != "never":
            fac = units[u["unit"]][1].get("faction") or "none"
            by_faction[fac] = by_faction.get(fac, 0) + 1
    return {**tally, "max_simultaneous": tally["at_start"] + tally["spawned_at_known_time"] + tally["spawned_at_unknown_time"],
            "max_simultaneous_by_faction": dict(sorted(by_faction.items())), "ignores": "RemoveUnit outcomes and losses in play"}


def analyze(mission):
    objs = {o["UniqueName"]: o for o in mission.get("objectives", []) if isinstance(o, dict) and "UniqueName" in o}
    outs = {o["UniqueName"]: o for o in mission.get("outcomes", []) if isinstance(o, dict) and "UniqueName" in o}
    units = {u["UniqueName"]: (k, u) for k in UNIT_LISTS for u in mission.get(k, []) if isinstance(u, dict) and "UniqueName" in u}
    problems, notes = [], []
    # which objective fires which outcome
    fired_by = {}
    for on, o in objs.items():
        for oc in o.get("Outcomes", []):
            fired_by.setdefault(oc, []).append(on)
    # activation edges: objective -> objectives it starts (through a StartObjective outcome in its Outcomes)
    starts = {on: [] for on in objs}
    for on, o in objs.items():
        for oc in o.get("Outcomes", []):
            x = outs.get(oc)
            if x and x.get("Type") == "StartObjective":
                starts[on] += [t for t in x.get("objectivesToStart", []) if t in objs]
    root = "Mission Start" if "Mission Start" in objs else None
    activated, order = set(), []
    stack = [root] if root else []
    while stack:
        n = stack.pop()
        if n in activated:
            continue
        activated.add(n)
        order.append(n)
        stack += starts.get(n, [])

    # earliest times
    t_start, t_fire = {}, {}
    if root:
        t_start[root] = 0.0

    def fire(n):
        o, ts = objs[n], t_start.get(n)
        if o.get("Type") == "None":
            return ts
        if o.get("Type") == "WaitSeconds" and ts is not None:
            return ts + float(o.get("seconds", 0.0))
        if o.get("Type") == "CompleteOtherObjective" and ts is not None:
            targets = o.get("targetObjectives", [])
            if not targets or any(t not in objs for t in targets):
                return None
            times = sorted(t_fire[t] for t in targets if t in t_fire and t_fire[t] is not None)
            order = o.get("completeOrder", "CompleteAll")
            if order == "CompleteAny":
                if not times:
                    return None
                done = times[0]
            elif order == "CompleteSome":
                share = float(o.get("completeSomePercent", 0.5))
                if not 0 < share <= 1:
                    return None
                count = math.ceil(share * len(targets))
                if len(times) < count:
                    return None
                done = times[count - 1]
            else:  # CompleteAll and InOrder: both require every target to finish.
                if len(times) != len(targets):
                    return None
                done = times[-1]
            # Whether an objective activated after its targets completed observes those
            # earlier completions is untested; leave such a cap for the caller to set.
            return done if ts <= done else None
        return None
    for _ in range(len(order) + 1):
        for n in order:
            if n not in t_start:
                continue
            t_fire[n] = fire(n)
            for c in starts.get(n, []):
                cand = t_fire[n]
                if c not in t_start or (cand is not None and (t_start[c] is None or cand < t_start[c])):
                    t_start[c] = cand
    # outcomes: which fire
    bounds = _bounds(objs, starts, root, order)
    timeline = []
    for n in order:
        o = objs[n]
        b = bounds[n]
        timeline.append({"objective": n, "type": o.get("Type"), "starts_at": t_start.get(n), "fires_at": t_fire.get(n), "outcomes": o.get("Outcomes", []),
                         "starts_between": [b["starts_lo"], b["starts_hi"]], "fires_between": [b["fires_lo"], b["fires_hi"]], "certain": b["certain"]})
    # in time order; what depends on a player or an event (no time) last, in activation order
    timeline.sort(key=lambda r: (r["starts_at"] is None, r["starts_at"] or 0.0, r["fires_at"] is None, r["fires_at"] or 0.0))
    spawn_time, spawners = {}, {}
    for on in activated:
        for oc in objs[on].get("Outcomes", []):
            x = outs.get(oc)
            if x and x.get("Type") == "SpawnUnit":
                for u in x.get("UnitsToSpawn", []):
                    spawners.setdefault(u, set()).add(on)
                    t = t_fire.get(on)
                    if u not in spawn_time or (t is not None and (spawn_time[u] is None or t < spawn_time[u])):
                        spawn_time[u] = t
    remove_time = {}   # the earliest certain time a RemoveUnit outcome removes the unit (None: never, or not at a known time)
    for on in activated:
        for oc in objs[on].get("Outcomes", []):
            x = outs.get(oc)
            if x and x.get("Type") == "RemoveUnit" and t_fire.get(on) is not None:
                for u in x.get("UnitsToRemove", []):
                    remove_time[u] = min(remove_time.get(u, t_fire[on]), t_fire[on])
    all_spawn_targets = {u for o in outs.values() if o.get("Type") == "SpawnUnit" for u in o.get("UnitsToSpawn", [])}
    unit_rows = []
    for u, (k, d) in units.items():
        if u in all_spawn_targets:
            if u in spawners:
                lo = [bounds[on]["fires_lo"] for on in spawners[u] if bounds[on]["fires_lo"] is not None]
                unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "spawned", "at": spawn_time.get(u), "removed_at": remove_time.get(u),
                                  "earliest": min(lo) if lo else None})
            else:
                unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "never", "at": None, "removed_at": None})
                problems.append(f"unit {u!r} is held back by a SpawnUnit outcome but nothing that can fire reaches that outcome: it never appears")
        else:
            unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "start", "at": 0.0, "removed_at": remove_time.get(u)})
    # problems and notes
    if root is None:
        problems.append("there is no 'Mission Start' objective")
    for n in objs:
        if n != root and n not in activated:
            if objs[n].get("Hidden") is True and not objs[n].get("Outcomes"):
                notes.append(f"objective {n!r} is hidden, has no outcomes and nothing starts it: the game's own missions have such objectives (18 of 19 never-started objectives in them); what they do is not known (unk.hidden-objectives)")
            else:
                problems.append(f"objective {n!r} is never started: no StartObjective outcome reachable from Mission Start names it")
    for oc in outs:
        if oc not in fired_by:
            problems.append(f"outcome {oc!r} is not listed by any objective: it never fires")
        elif not (set(fired_by[oc]) & activated):
            problems.append(f"outcome {oc!r} is listed only by objectives that are never started")
    can_spawn = vm.player_spawn_possible(mission)
    if vm.player_spawn_status(mission) == "potential":
        notes.append("the player has no aircraft at the start; the places the player could spawn (an owned airbase other than Maris Airport, an airbase ship other than the Annex carrier, an airbase changed by an outcome) were never tested: only buying at Maris Airport and on an Annex carrier was seen (unk.spawn-points)")
    held_back = {u for o in outs.values() for u in o.get("UnitsToSpawn") or []}
    player_facs = {a.get("faction") for a in mission.get("aircraft", []) if isinstance(a, dict) and a.get("playerControlled") and a.get("UniqueName") not in held_back}
    joinable = {f.get("factionName") for f in mission.get("factions", []) if isinstance(f, dict) and not f.get("preventJoin")}
    airbase_facs = ({b.get("faction") for b in mission.get("airbases", []) if isinstance(b, dict)} | vm.ship_factions(mission)) & joinable
    for n in sorted(activated):
        t = objs[n].get("Type")
        if t in PLAYER_TYPES and not can_spawn:
            problems.append(f"objective {n!r} ({t}) needs a player aircraft, but the mission has no player aircraft and no airbase of a faction that can be joined to spawn at")
        elif t in PLAYER_TYPES and player_facs and objs[n].get("Faction") not in player_facs | airbase_facs:
            notes.append(f"objective {n!r} ({t}) is for {objs[n].get('Faction')!r}, but the player aircraft fly for {', '.join(sorted(map(str, player_facs)))} and {objs[n].get('Faction')!r} owns no airbase to join: "
                         f"only a player of {objs[n].get('Faction')!r} can complete it (ReachWaypoints: fact obj.reachwaypoints; the other kinds were not tested for the other faction)")
    never = {u["unit"] for u in unit_rows if u["present"] == "never"}
    for n in sorted(activated):
        o = objs[n]
        if o.get("Type") == "DestroyUnits":
            bad = [t for t in o.get("targetUnits", []) if t in never]
            if not bad:
                continue
            order_ = o.get("completeOrder", "CompleteAll")
            if order_ in ("CompleteAll", "InOrder") or len(bad) == len(o.get("targetUnits", [])):
                problems.append(f"objective {n!r} (DestroyUnits, {order_}) targets {bad}, which nothing ever spawns: it never completes (a target that does not exist is not counted as destroyed, fact obj.destroy-late)")
            else:
                notes.append(f"objective {n!r} (DestroyUnits, {order_}) lists {bad}, which nothing ever spawns; the other targets decide when it completes")
    # CompleteOtherObjective that needs all its targets: a ring of them waits for itself and none ever completes
    needs = {n: [t for t in o.get("targetObjectives", []) if t in objs] for n, o in objs.items()
             if o.get("Type") == "CompleteOtherObjective" and o.get("completeOrder", "CompleteAll") in ("CompleteAll", "InOrder")}
    done, ringed = set(), set()

    def walk(n, path):
        if n in path:
            ring = path[path.index(n):] + [n]
            if not (set(ring) & ringed):
                problems.append("objectives " + " -> ".join(repr(r) for r in ring) + " each wait for the next to complete first (CompleteAll/InOrder): none of them ever completes")
            ringed.update(ring)
            return
        if n in done or n not in needs:
            return
        for t in needs[n]:
            walk(t, path + [n])
        done.add(n)
    for n in sorted(needs):
        walk(n, [])
    # a timer that a certain event stops before the timer can fire
    for oc, x in outs.items():
        if x.get("Type") != "StopOrCompleteObjective" or x.get("options") != "Stop":
            continue
        for stopper in fired_by.get(oc, []):
            if stopper in activated and not bounds[stopper]["certain"]:   # a conditional stopper: static analysis cannot say whether the timer fires
                for tgt in x.get("objectivesToStart", []):
                    if (objs.get(tgt) or {}).get("Type") == "WaitSeconds" and tgt in activated:
                        notes.append(f"timer {tgt!r} can be stopped by {stopper!r}, which depends on a player or an event: whether the timer fires is conditional")
                continue
            if stopper not in activated or t_fire.get(stopper) is None:
                continue
            for tgt in x.get("objectivesToStart", []):
                o = objs.get(tgt)
                if o and o.get("Type") == "WaitSeconds" and tgt in activated and t_start.get(tgt) is not None and t_fire.get(tgt) is not None \
                        and t_start[tgt] <= t_fire[stopper] < t_fire[tgt]:
                    ends = any(objs_o.get("Type") == "EndGame" for objs_o in (outs.get(c, {}) for c in o.get("Outcomes", [])))
                    problems.append(f"timer {tgt!r} (fires at {t_fire[tgt]:g} s) is stopped by {stopper!r} at {t_fire[stopper]:g} s, before it can fire" + (": the ending it carries never happens" if ends else ""))
    ai = [a for a in mission.get("aircraft", []) if isinstance(a, dict) and not a.get("playerControlled")]
    for n in sorted(activated):
        if objs[n].get("Type") == "ReachWaypoints" and any(a.get("faction") == objs[n].get("Faction") for a in ai):
            notes.append(f"ReachWaypoints {n!r} is active for {objs[n].get('Faction')}: armed Fighter1 of that faction kept flying while it was active (one run); other objective types were not tested for this")
    if not any(o.get("Type") == "EndGame" for o in outs.values()):
        notes.append("no EndGame outcome: the mission never ends by itself")
    else:
        enders = [on for oc, o in outs.items() if o.get("Type") == "EndGame" for on in fired_by.get(oc, []) if on in activated]
        if enders and not any(bounds[on]["certain"] for on in enders):
            notes.append("the mission ends only if " + " or ".join(repr(on) for on in enders) + " completes, and that depends on a player or an event (no timer path from Mission Start reaches it): it may never end by itself")
    return {"objectives": [{"name": n, "type": objs[n].get("Type"), "faction": objs[n].get("Faction"), "activated": n in activated or n == root, "starts": starts[n], "outcomes": objs[n].get("Outcomes", [])} for n in objs],
            "outcomes": [{"name": n, "type": o.get("Type"), "fired_by": fired_by.get(n, [])} for n, o in outs.items()], "units": unit_rows, "timeline": timeline, "unit_counts": _unit_counts(unit_rows, units), "problems": problems, "notes": notes}


def _q(text):
    """A DOT string body: backslashes and double quotes escaped."""
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def to_dot(g):
    lines = ["digraph mission {", "  rankdir=LR;"]
    for o in g["objectives"]:
        lines.append(f'  "{_q(o["name"])}" [shape=box,label="{_q(o["name"])}\\n{_q(o["type"])}"];')
        for s in o["starts"]:
            lines.append(f'  "{_q(o["name"])}" -> "{_q(s)}" [label="starts"];')
    for x in g["outcomes"]:
        lines.append(f'  "{_q(x["name"])}" [shape=ellipse,label="{_q(x["name"])}\\n{_q(x["type"])}"];')
        for p in x["fired_by"]:
            lines.append(f'  "{_q(p)}" -> "{_q(x["name"])}";')
    lines.append("}")
    return "\n".join(lines)


def to_text(g):
    out = ["TIMELINE (earliest seconds from mission start, the replay reads about 1 s + 2% later; a..? = no latest time is known because it depends on a player or an event)"]
    f = lambda t: "?" if t is None else f"{t:g}"
    rng = lambda exact, between: f(exact) if exact is not None else (f"{f(between[0])}..{f(between[1])}" if between and between[0] is not None else "?")
    for t in g["timeline"]:
        cond = "" if t.get("certain", True) else "  (conditional)"
        out.append(f"  {t['objective']:30} {t['type']:22} starts {rng(t['starts_at'], t.get('starts_between')):>9}  fires {rng(t['fires_at'], t.get('fires_between')):>9}{cond}  -> {', '.join(t['outcomes'])}")
    uc = g.get("unit_counts")
    if uc:
        out.append(f"AT MOST {uc['max_simultaneous']} units at once ({uc['at_start']} at the start, {uc['spawned_at_known_time']} spawned at a known time, {uc['spawned_at_unknown_time']} at an unknown time; {uc['ignores']} ignored)")
    held = [u for u in g["units"] if u["present"] != "start"]
    out.append(f"UNITS: {sum(1 for u in g['units'] if u['present'] == 'start')} present at the start; held back:")
    for u in held:
        out.append(f"  {u['unit']:30} {u['list']:10} {u['present']} at {f(u['at'])}")
    for p in g["problems"]:
        out.append("PROBLEM: " + p)
    for n in g["notes"]:
        out.append("NOTE: " + n)
    return "\n".join(out)
