"""Static analysis of a mission's objective / outcome / unit graph: what starts what, what spawns when, what can never happen.

    from nomlib.graph import analyze
    g = analyze(mission)       # dict: objectives, outcomes, units, timeline, problems, notes
    python tools/nom.py graph mission.json [--json | --dot]

An objective is *activated* when Mission Start (or an activated objective's completion) fires a StartObjective outcome that names it. Times are
earliest-possible seconds from mission start where every step before is a WaitSeconds; a step that depends on a player or on an event in the world makes the
time unknown (None). The recorder reads about 1 s later than these times.
"""
import math

import validate_mission as vm
from nomlib.ops import UNIT_LISTS

POSITION_TYPES = ("DestroyUnits", "CaptureAirbase", "ReachWaypoints", "ReachUnits")
PLAYER_TYPES = ("ReachWaypoints", "ReachUnits", "DialogueBox", "CrashAircraft", "SpotUnit", "SuccessfulSortie")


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
    timeline = []
    for n in order:
        o = objs[n]
        timeline.append({"objective": n, "type": o.get("Type"), "starts_at": t_start.get(n), "fires_at": t_fire.get(n), "outcomes": o.get("Outcomes", [])})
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
    all_spawn_targets = {u for o in outs.values() if o.get("Type") == "SpawnUnit" for u in o.get("UnitsToSpawn", [])}
    unit_rows = []
    for u, (k, d) in units.items():
        if u in all_spawn_targets:
            if u in spawners:
                unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "spawned", "at": spawn_time.get(u)})
            else:
                unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "never", "at": None})
                problems.append(f"unit {u!r} is held back by a SpawnUnit outcome but nothing that can fire reaches that outcome: it never appears")
        else:
            unit_rows.append({"unit": u, "list": k, "type": d.get("type"), "present": "start", "at": 0.0})
    # problems and notes
    if root is None:
        problems.append("there is no 'Mission Start' objective")
    for n in objs:
        if n != root and n not in activated:
            problems.append(f"objective {n!r} is never started: no StartObjective outcome reachable from Mission Start names it")
    for oc in outs:
        if oc not in fired_by:
            problems.append(f"outcome {oc!r} is not listed by any objective: it never fires")
        elif not (set(fired_by[oc]) & activated):
            problems.append(f"outcome {oc!r} is listed only by objectives that are never started")
    can_spawn = vm.player_spawn_possible(mission)
    if vm.player_spawn_status(mission) == "potential":
        notes.append("the player has no aircraft at the start; the places the player could spawn (an owned airbase other than Maris Airport, an airbase ship, an airbase changed by an outcome) were never tested: only buying at Maris Airport was seen (unk.spawn-points)")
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
    ai = [a for a in mission.get("aircraft", []) if isinstance(a, dict) and not a.get("playerControlled")]
    for n in sorted(activated):
        if objs[n].get("Type") == "ReachWaypoints" and any(a.get("faction") == objs[n].get("Faction") for a in ai):
            notes.append(f"ReachWaypoints {n!r} is active for {objs[n].get('Faction')}: armed Fighter1 of that faction kept flying while it was active (one run); other objective types were not tested for this")
    if not any(o.get("Type") == "EndGame" for o in outs.values()):
        notes.append("no EndGame outcome: the mission never ends by itself")
    return {"objectives": [{"name": n, "type": objs[n].get("Type"), "faction": objs[n].get("Faction"), "activated": n in activated or n == root, "starts": starts[n], "outcomes": objs[n].get("Outcomes", [])} for n in objs],
            "outcomes": [{"name": n, "type": o.get("Type"), "fired_by": fired_by.get(n, [])} for n, o in outs.items()], "units": unit_rows, "timeline": timeline, "problems": problems, "notes": notes}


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
    out = ["TIMELINE (earliest seconds from mission start, the replay reads about 1 s + 2% later; ? = depends on a player or an event)"]
    f = lambda t: "?" if t is None else f"{t:g}"
    for t in g["timeline"]:
        out.append(f"  {t['objective']:30} {t['type']:22} starts {f(t['starts_at']):>6}  fires {f(t['fires_at']):>6}  -> {', '.join(t['outcomes'])}")
    held = [u for u in g["units"] if u["present"] != "start"]
    out.append(f"UNITS: {sum(1 for u in g['units'] if u['present'] == 'start')} present at the start; held back:")
    for u in held:
        out.append(f"  {u['unit']:30} {u['list']:10} {u['present']} at {f(u['at'])}")
    for p in g["problems"]:
        out.append("PROBLEM: " + p)
    for n in g["notes"]:
        out.append("NOTE: " + n)
    return "\n".join(out)
