"""The plan (a "threat list"): what the request asks for, entry by entry, checked before anything is placed.

    from nomlib import plan
    res = plan.check(spec)        # {"entries": [...], "problems": [Problem], "warnings": [Problem]}
    python tools/missionEngine.py plan NAME --spec FILE [--json]

The plan is the spec's `intent.plan` list. Each entry:
    id        a short name units point back to with `for: ID`
    side      Boscali | Primeva | Neutral
    type      a unit key of the catalog (aircraft, vehicle, ship, building, container or scenery)
    count     how many: a number, or {"min", "max"} (default {"min": 1})
    where     a place or a relation, never raw coordinates: words ("on the ridge north of the city"), or {"from": AIRBASE | PLAN ID | "Player",
              "bearing": DEG, "km": N} (bearing is absolute: degrees clockwise from north), or {"from": ..., "ahead"|"behind"|"left"|"right": KM}
              (relative to the heading of the unit or the player named in from)
    why       the words of the request this entry answers, quoted (with `intent.request` holding the request, the check looks for them in it)
    loadout   aircraft only: a role preset (air, strike, sead, antiship, ROLE_hook, empty, hook) or a list of keys, one per station
    role      optional, with a list of keys: the role the keys must be able to fill (air, strike, sead, antiship)
    note      free text

The check (missionEngine.py plan) needs no units: every key exists; the side fits the game's own missions (a warning when it does not); every
entry has why (and quotes the request when `intent.request` is given); where is a place or a relation; each aircraft's loadout can carry what
its role needs. A missing where is a warning. `build` repeats the check: a missing where or why, or a where in the wrong form, is a warning
there, and every unit should name its entry with `for`.
"""
import grid
import maps
import validate_mission as vm
from nomlib import factions, loadouts
from nomlib.problems import Problem

ENTRY_KEYS = ("id", "side", "type", "count", "where", "why", "loadout", "role", "note")
SIDES = ("Boscali", "Primeva", "Neutral")
OFFSETS = ("ahead", "behind", "left", "right")
WHERE_KEYS = ("from", "bearing", "km") + OFFSETS
LISTS = {"aircraft": "aircraft", "vehicles": "groundVehicles", "ships": "ships", "buildings": "buildings", "containers": "containers", "scenery": "scenery"}


def list_of(key):
    """The unit list ("aircraft", "vehicles", ...) a catalog key belongs to, or None."""
    types = vm._data_init()["types"]
    return next((lst for lst in LISTS if key in types.get(lst, {})), None)


def _norm(text):
    return " ".join(str(text).lower().replace("’", "'").replace('"', " ").split())


def where_text(w):
    """A plan entry's where in words, for the build report and the briefing."""
    if isinstance(w, str):
        return w
    if not isinstance(w, dict):
        return ""
    if "place" in w:
        return f"{w.get('auto') + ' site in ' if w.get('auto') else ''}{w['place']}"
    if "bearing" in w:
        return f"{w.get('km', '?')} km from {w.get('from')} on bearing {w.get('bearing')}"
    parts = [f"{w[k]} km {k}" for k in OFFSETS if k in w]
    return f"{', '.join(parts)} of {w.get('from')}" if parts else str(w.get("from", ""))


def _is_place(map_key, name):
    import places
    try:
        places.find(map_key, name)
        return True
    except places.PlaceNotFound:
        return False


def where_problems(w, path, map_key, ids, strict=True):
    """Problems with a where: raw coordinates, an unknown form, a `from` that names nothing. `ids` are the plan's own entry ids."""
    out = []
    rule = "plan-shape"
    if isinstance(w, str):
        try:
            grid.decode(w.strip(), map_key)
            out.append(Problem(path, f"where {w!r} is a grid reference: say a place or a relation (from, bearing, km), not coordinates", rule))
        except (ValueError, KeyError):
            pass
        if not w.strip():
            out.append(Problem(path, "where is empty: say a place or a relation", rule))
        return out
    if not isinstance(w, dict):
        return [Problem(path, "where must be words or a relation {from, bearing, km} / {from, ahead|behind|left|right}", rule)]
    if "place" in w:
        import places
        bad = sorted(set(w) - {"place", "auto"})
        if bad:
            out.append(Problem(path, f"where has unknown field(s) {bad}: a place where is {{place: NAME}} or {{place: NAME, auto: land|water|road|town}}", "unknown-field"))
        try:
            places.find(map_key, w["place"])
        except places.PlaceNotFound as e:
            out.append(Problem(path, f"where: {e}", "unknown-place"))
        return out
    if "x" in w or "z" in w:
        return [Problem(path, "where gives raw coordinates: say a place in words or a relation {from, bearing, km}; the spec's units hold the coordinates", rule)]
    bad = sorted(set(w) - set(WHERE_KEYS))
    if bad:
        out.append(Problem(path, f"where has unknown field(s) {bad}: use from, bearing and km (bearing is absolute), or from and ahead/behind/left/right in km", "unknown-field"))
    src = w.get("from")
    if not isinstance(src, str) or not src:
        out.append(Problem(path, "where needs 'from': an airbase, another plan entry's id or Player", "missing-field"))
    elif src not in ids and src != "Player" and vm.airbase_center(map_key, src) is None and not _is_place(map_key, src):
        out.append(Problem(path, f"where.from {src!r} is not an airbase or place of {maps.display_name(map_key)}, a plan entry or Player", "unknown-airbase"))
    rel = [k for k in OFFSETS if k in w]
    if ("bearing" in w or "km" in w) and rel:
        out.append(Problem(path, "where: give bearing and km (absolute: degrees clockwise from north) or ahead/behind/left/right (relative to a heading), not both", "position-form"))
    elif "bearing" in w or "km" in w:
        if not all(isinstance(w.get(k), (int, float)) and not isinstance(w.get(k), bool) for k in ("bearing", "km")):
            out.append(Problem(path, "where: bearing (degrees, absolute) and km (a number) go together", "position-form"))
    elif rel:
        for k in rel:
            if not isinstance(w[k], (int, float)) or isinstance(w[k], bool) or w[k] < 0:
                out.append(Problem(path, f"where.{k} must be a distance in km, 0 or more", "wrong-type"))
        if isinstance(src, str) and src not in ids and src != "Player" and vm.airbase_center(map_key, src) is not None:
            out.append(Problem(path, f"where: {src} is an airbase and has no heading; use bearing (absolute, degrees clockwise from north) and km", "position-form"))
    elif strict:
        out.append(Problem(path, "where needs bearing and km, or ahead/behind/left/right", "position-form"))
    return out


def loadout_problems(e, path):
    """(problems, warnings, keys) for an aircraft entry's loadout."""
    probs, warns, keys = [], [], None
    lo, role = e.get("loadout"), e.get("role")
    if role is not None and role not in loadouts.ROLES:
        probs.append(Problem(path, f"role {role!r} must be one of {', '.join(loadouts.ROLES)}", "bad-value"))
        role = None
    try:
        keys = loadouts.resolve(e["type"], lo)
    except loadouts.LoadoutError as ex:
        probs.append(Problem(path, f"loadout: {ex}", "loadout"))
        return probs, warns, None
    sts = loadouts.stations(e["type"])
    if isinstance(lo, list):
        if len(keys) != len(sts):
            probs.append(Problem(path, f"loadout: {e['type']} has {len(sts)} stations; the list has {len(keys)} entries", "loadout-length"))
            return probs, warns, None
        bad = [k for k in keys if k and not vm.known_mount(k)]
        if bad:
            probs.append(Problem(path, f"loadout: not weapon mounts: {bad}", "unknown-mount"))
            return probs, warns, None
        off = [f"{k} (station {i})" for i, k in enumerate(keys) if k and k not in sts[i]["options"]]
        if off:
            warns.append(Problem(path, f"loadout: {', '.join(off)} not in that station's options (catalogUse.py use {e['type']})", "loadout-key-in-station-options"))
    need = role or (lo[:-5] if isinstance(lo, str) and lo.endswith("_hook") else lo if lo in loadouts.ROLES else None)
    if need and need not in loadouts.roles_of_keys(keys):
        probs.append(Problem(path, f"loadout cannot fill the {need} role: none of its keys is a {need} weapon (it can fill: {', '.join(sorted(loadouts.roles_of_keys(keys))) or 'no role'})", "loadout"))
    return probs, warns, keys


def check(spec, strict_where=True):
    """Check a spec's intent.plan alone. Returns {"entries", "problems", "warnings"}: entries are the plan with each where in words and each loadout's keys."""
    probs, warns, rows = [], [], []
    it = spec.get("intent") if isinstance(spec, dict) else None
    map_key = maps.canonical((it or {}).get("map") or spec.get("map", "Terrain1")) or "Terrain1"
    pl = (it or {}).get("plan")
    if pl is None:
        return {"entries": [], "problems": [Problem("intent.plan", "no plan: add intent.plan, one entry per thing the request asks for", "plan-shape")] if it is not None or spec else [], "warnings": []}
    if not isinstance(pl, list):
        return {"entries": [], "problems": [Problem("intent.plan", "must be a list of entries", "plan-shape")], "warnings": []}
    request = _norm(it.get("request", "")) if isinstance(it.get("request"), str) else ""
    ids = [e.get("id") for e in pl if isinstance(e, dict)]
    seen = set()
    for i, e in enumerate(pl):
        path = f"intent.plan[{i}]"
        if not isinstance(e, dict):
            probs.append(Problem(path, "must be an object", "plan-shape"))
            continue
        eid = e.get("id")
        for k in sorted(set(e) - set(ENTRY_KEYS)):
            probs.append(Problem(path, f"unknown field {k!r}; fields: {', '.join(ENTRY_KEYS)}", "unknown-field", id=eid))
        if not isinstance(eid, str) or not eid:
            probs.append(Problem(path, "needs an 'id' (units name it with for: ID)", "missing-field"))
        elif eid in seen:
            probs.append(Problem(path, f"id {eid!r} is used twice", "duplicate-id", id=eid))
        seen.add(eid)
        if e.get("side") not in SIDES:
            probs.append(Problem(path, f"side {e.get('side')!r} must be one of {', '.join(SIDES)}", "bad-value", id=eid))
        typ, lst = e.get("type"), None
        if not isinstance(typ, str) or not typ:
            probs.append(Problem(path, "needs a 'type': a unit key of the catalog (catalogUse.py find WORDS)", "missing-field", id=eid))
        else:
            lst = list_of(typ)
            if lst is None:
                import difflib
                near = difflib.get_close_matches(typ, [k for v in vm._data_init()["types"].values() for k in v], n=3)
                probs.append(Problem(path, f"type {typ!r} is not a unit key of the catalog." + (f" Did you mean: {', '.join(near)}?" if near else ""), "unknown-key", id=eid))
            elif e.get("side") in ("Boscali", "Primeva") and factions.misfit(lst, typ, e["side"]):
                warns.append(Problem(path, f"faction fit: {factions.misfit(lst, typ, e['side'])}; fine if the request asks for it", "faction-fit", id=eid))
        cnt = e.get("count", {"min": 1})
        if not (isinstance(cnt, int) and not isinstance(cnt, bool) and cnt >= 0) and not (isinstance(cnt, dict) and set(cnt) <= {"min", "max"} and all(isinstance(v, int) for v in cnt.values())):
            probs.append(Problem(path, "count must be a whole number or {min, max}", "wrong-type", id=eid))
        why = e.get("why")
        if not isinstance(why, str) or not why.strip():
            probs.append(Problem(path, "needs 'why': the words of the request this entry answers, quoted", "missing-field", id=eid))
        elif request and _norm(why) not in request:
            warns.append(Problem(path, f"why {why!r} is not quoted from intent.request: quote the request's own words", "plan-why", id=eid))
        if "where" not in e:
            warns.append(Problem(path, "no 'where': say a place in words or a relation {from, bearing, km}", "plan-where", id=eid))
        else:
            for p in where_problems(e["where"], path, map_key, ids):
                (probs if strict_where else warns).append(p)
        keys = None
        if lst == "aircraft":
            if "loadout" not in e:
                warns.append(Problem(path, f"declare a loadout (a role preset: {', '.join(loadouts.fillable(typ))}; or station keys) so the default is a visible choice", "loadout", id=eid))
            else:
                p2, w2, keys = loadout_problems(e, path)
                probs += [Problem(p.path, p.message, p.rule, p.fix, eid) for p in p2]
                warns += w2
        elif "loadout" in e and lst is not None:
            probs.append(Problem(path, f"loadout applies to aircraft only ({typ} is in {lst})", "loadout", id=eid))
        rows.append({"id": eid, "side": e.get("side"), "type": typ, "list": lst, "count": cnt, "where": where_text(e.get("where")), "why": why,
                     "loadout": e.get("loadout"), "keys": keys, "roles": sorted(loadouts.roles_of_keys(keys)) if keys else []})
    return {"entries": rows, "problems": probs, "warnings": warns}


def to_text(res, title="PLAN"):
    def cnt(c):
        return str(c) if not isinstance(c, dict) else f"{c.get('min', '')}..{c.get('max', '')}"
    lines = [f"{title}: {len(res['entries'])} entr{'y' if len(res['entries']) == 1 else 'ies'}, {len(res['problems'])} problem(s), {len(res['warnings'])} warning(s)"]
    for r in res["entries"]:
        lines.append(f"  {str(r['id']):<20} {str(r['side']):<8} {cnt(r['count']):>5} x {str(r['type']):<16} where: {r['where'] or '-'}")
        lines.append(f"  {'':<20} why: {r['why'] or '-'}")
        if r["loadout"] is not None:
            lines.append(f"  {'':<20} loadout {r['loadout'] if isinstance(r['loadout'], str) else 'keys'}: {', '.join(k for k in (r['keys'] or []) if k) or '(empty)'}"
                         + (f"  [fills: {', '.join(r['roles'])}]" if r["roles"] else ""))
    for p in res["problems"]:
        lines.append(f"PROBLEM: {p}  [{p.rule}] fix: {p.fix}")
    for w in res["warnings"]:
        lines.append(f"WARNING: {w}")
    return "\n".join(lines)
