"""How long a mission is: an estimate of the flying its objectives take, a time limit to fit it, and a planned time for each required objective.

    import timeplan
    timeplan.estimate(facts)     {"phases": [{"id", "seconds", "done"}], "required_s", "optional_s", "limit_s"}
    timeplan.deadlines(facts, written)    {event id: planned mission time in seconds} of the required objectives
    timeplan.finding(spec, mission)       the `length` line of a build's PLAYABILITY, or None

facts is a briefing.Facts. The working times and the factor to the limit are design defaults (nomlib/defaults.py), set so that the flown reference
mission gets the limit its owner asked for. An estimate: it never fails a mission. The planned times are advice to the player, nothing ends the
mission when one passes; a deadline the mission itself sets on one task (briefing.Facts.task_deadline) is used as it is.
"""
import math

from nomlib.defaults import (CRUISE_MS, KILLS_PER_SORTIE, LENGTH_WARN, LIMIT_BASE_S, LIMIT_FACTOR, LIMIT_MAX_S, LIMIT_MIN_S, LIMIT_STEP_S, OPTIONAL_SHARE, PLAN_SHARE,
                             TAKEOFF_S, TASK_S, TASK_SETUP_S, TURN_GROUND_S)


def _targets(f, event, rid):
    """The seconds of work each unit behind one row of a destroy phase takes."""
    out = []
    for m in f.members(rid):
        typ = f.type_of.get(m)
        kind = next((k for name, t, fac, k, u in f.placed if name == m), "")
        out.append(TASK_S["ship"] if kind == "ships" else TASK_S["aircraft"] if kind == "aircraft" else TASK_S["air_defence"] if typ and f.aa_weapons(typ) else TASK_S["ground"])
    return out or [TASK_S["ground"]]


def _work(f, event):
    """(seconds of work, units to destroy) of one phase, without the flight to it."""
    import briefing
    k, rows = briefing.trigger_kind(event), f.rows_of(event)
    share = f.need_of(event, len(rows)) / len(rows) if rows else 1.0
    if k == "destroyed":
        times = [t for r in rows for t in _targets(f, event, r)]
        return TASK_SETUP_S + share * sum(times), share * len(times)
    if k == "sortie":
        return TURN_GROUND_S, 0
    return TASK_SETUP_S + share * len(rows) * TASK_S.get(k, TASK_S["other"]), 0


def _place(f, event):
    pts = [p for p in (f.row_position(event, r) for r in f.rows_of(event)) if p]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


def estimate(f, waits=True):
    """The required phases in the order listed, flown one after the other from the start, with a trip back to rearm after every KILLS_PER_SORTIE units
    (to the nearest base, a captured one included).
    done is the estimated mission time at which each is finished; with waits, an objective whose targets arrive later is not finished before they do
    (the brief plans without, or its times would tell when they come)."""
    import briefing
    start = f.start()
    here = home = (start["x"], start["z"]) if start else None
    if start and start["airstart"]:   # it comes back to a base of its side, when there is one
        home = next((p for p in (f.position(a["name"]) for a in f.spec.get("airbases", []) if isinstance(a, dict) and a.get("owner") == f.faction) if p), None)
    homes = [home] if home else []
    t = 0.0 if start and start["airstart"] else TAKEOFF_S
    rounds, out, optional = 0.0, [], 0.0
    for e in f.phases:
        work, kills = _work(f, e)
        at = _place(f, e)
        if not f.required(e):
            optional += work + (0 if f.late(f.rows_of(e)[0]) or not (at and home) else math.dist(at, home) / CRUISE_MS)
            continue
        begun = t
        if at and here:
            t += math.dist(at, here) / CRUISE_MS
        here = at or here
        if briefing.trigger_kind(e) == "sortie" and homes and here:   # a landing: the flight home
            back = min(homes, key=lambda h: math.dist(here, h))
            t += math.dist(here, back) / CRUISE_MS
            here = back
        arrives = [f.at(f.arrivals[r]) for r in f.rows_of(e) if waits and r in f.arrivals]
        t = max([t] + [a for a in arrives if a is not None])
        rounds += kills
        trips = math.ceil(rounds / KILLS_PER_SORTIE) - 1 if rounds else 0
        if trips > 0 and homes and here:
            t += trips * (TURN_GROUND_S + 2 * min(math.dist(here, h) for h in homes) / CRUISE_MS)
            rounds -= trips * KILLS_PER_SORTIE
        t += work
        if at and briefing.trigger_kind(e) == "captured":   # from now on the nearer place to rearm
            homes.append(at)
        out.append({"id": e["id"], "seconds": t - begun, "done": t})
    limit = LIMIT_BASE_S + LIMIT_FACTOR * t + OPTIONAL_SHARE * optional
    limit = min(LIMIT_MAX_S, max(LIMIT_MIN_S, LIMIT_STEP_S * math.ceil(limit / LIMIT_STEP_S)))
    return {"phases": out, "required_s": t, "optional_s": optional, "limit_s": limit}


def deadlines(f, written=None):
    """{event id: seconds} for the required phases: the estimate stretched so that the last is planned at PLAN_SHARE of the
    limit, or of the limit that would fit the work when that is shorter.
    written: {event id: seconds} the brief gives itself; those stay, and the others are spread between them. An objective whose targets arrive later gets
    none (the brief does not say when they come)."""
    est = estimate(f, waits=False)
    if not est["phases"]:
        return {}
    over = f.limit or f.hold or math.inf
    fixed = dict(written or {})
    for e in f.phases:
        d = f.task_deadline(e)
        if d is not None and f.at(d) is not None and f.at(d) < over:
            fixed[e["id"]] = f.at(d)
    total = est["phases"][-1]["done"]
    end = PLAN_SHARE * min(x for x in (f.limit, f.hold, est["limit_s"]) if x)
    if f.hold and not f.limit:
        end = PLAN_SHARE * f.hold
    knots = [(0.0, 0.0)]   # (estimated, planned): straight lines between the times that are given
    for p in est["phases"]:
        if p["id"] in fixed and fixed[p["id"]] > knots[-1][1] and p["done"] > knots[-1][0]:
            knots.append((p["done"], float(fixed[p["id"]])))
    if knots[-1][0] < total:
        room = max(over - 60.0, knots[-1][1] + 1.0)   # the limit itself is no time to plan for
        knots.append((total, end if end > knots[-1][1] else min(room, knots[-1][1] + total - knots[-1][0])))
    out = {}
    for p in est["phases"]:
        event = f.by_id[p["id"]]
        if p["id"] in fixed:
            out[p["id"]] = float(fixed[p["id"]])
        elif not any(f.late(r) for r in f.rows_of(event)):
            (x0, y0), (x1, y1) = next((a, b) for a, b in zip(knots, knots[1:]) if p["done"] <= b[0] + 1e-6)
            t = y0 + (y1 - y0) * (p["done"] - x0) / (x1 - x0)
            out[p["id"]] = 60.0 * max(1, round(t / 60)) if t >= 600 else 30.0 * max(1, round(t / 30))
    return out


def finding(spec, mission):
    """The build's `length` line: the estimate, the limit that fits it, and whether the spec's own limit is far from that."""
    import briefing
    f = briefing.Facts(spec, mission)
    if not f.phases or f.faction is None or not any(f.required(e) for e in f.phases):
        return None
    est = estimate(f)
    n, want = len(est["phases"]), est["limit_s"]
    need = f"about {est['required_s'] / 60:.0f} min of flying for {n} required objective(s)"
    if est["required_s"] > LIMIT_MAX_S and not (f.hold and not f.limit):
        return {"check": "length", "limit_s": want, "required_s": round(est["required_s"]),
                "text": f"{need}: TOO MUCH for one mission (the longest limit suggested is {LIMIT_MAX_S / 60:g} min). Cut or join objectives, make some optional, or split it into a campaign"
                        + (f"; the spec's limit is {f.limit / 60:.3g} min" if f.limit else "")}
    text = (f"about {est['required_s'] / 60:.0f} min of flying for {n} required objective(s)" + (f" and {est['optional_s'] / 60:.0f} min for the optional ones" if est["optional_s"] else "")
            + f"; a time limit that fits is {want / 60:g} min ({want:g} s)")
    if f.hold and not f.limit:
        text = f"about {est['required_s'] / 60:.0f} min of flying for {n} required objective(s); the mission ends when the hold is over, at {f.hold / 60:.3g} min"
    elif f.limit is None:
        text += ". The mission has no time limit: add one unless the request says not to"
    elif f.limit < est["required_s"] or not LENGTH_WARN[0] <= f.limit / want <= LENGTH_WARN[1]:
        text += f". TOO {'SHORT' if f.limit < want else 'LONG'}: the spec's limit is {f.limit / 60:.3g} min; change it unless the request gives that time"
    else:
        text += f", and the spec's is {f.limit / 60:.3g} min"
    return {"check": "length", "text": text, "limit_s": want, "required_s": round(est["required_s"])}
