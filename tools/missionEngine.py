"""missionEngine: build a mission step by step from a name, then compile, verify and install it.

Usage: python tools/missionEngine.py <command> NAME ...      (from the repo root)

  new NAME [--map M] [--faction F] [--description T] [--pattern P] [--force]    start a mission (blank, or from a pattern)
  new NAME --spec FILE|-                  start a mission from a whole spec in a JSON file (or stdin); lists every problem
  plan NAME [--spec FILE|-] [--json]      check the plan (the spec's intent.plan, the threat list) alone, before any unit is placed: keys, sides,
                                          where, why, loadouts. Writes nothing. The procedure: request -> plan -> plan check -> spec -> build
  add NAME SECTION JSON [--replace]       append to units | events | airbases. JSON is one object or a list of them
                                          (or - to read stdin, or @file). catalogUse.py use KEY prints the exact command for anything.
                                          Refuses an entry with a problem of its own (unknown field, wrong type, unknown key or preset)
  set NAME PATH JSON                      set a field anywhere in the spec: player, map, description, settings, events.0.when ...
                                          Refuses a value that gives the entry it lands in a problem of its own
  remove NAME SECTION ID                  remove a unit, event or airbase by id (airbase: by name)
  show NAME [--spec]                      what the mission holds so far and whether it builds; --spec prints the whole spec
  build NAME [--spec FILE|-] [--timeline] [--waive CODE] [--json]
                                          --spec first replaces work/NAME/spec.json with the file (or stdin). Then compile the spec to work/NAME/NAME.json and verify it (verification.py): PASS or FAIL with metrics.
                                          --json: one object; its "problems" are {path, id, rule, message, fix, bucket} (new, add and set take --json too)
  install NAME [--to game|local] [--as GAMENAME] [--allow-fail]
                                          copy a built, passing mission to the game's Missions folder and to
                                          exportedMissions/ in this repo (both by default; --to picks one). When the game's folder
                                          is not found the mission still goes to exportedMissions/, and the output says so. Refuses a build
                                          older than spec.json, and never replaces a folder it did not write; --allow-fail installs a mission
                                          that fails verification
  brief NAME --draft [--variant V] [--force]
                                          write work/NAME/brief.json for a built mission: the briefing's words, prefilled where the
                                          mission says them, <WRITE ...> placeholders where the agent writes (templates/briefings/DESIGN_SPEC.md)
  brief NAME [--variant auto|basic|standard|full] [--brief FILE] [-o FILE] [--no-check]
                                          check the brief and render the player's one-page briefing to work/NAME/briefing.html;
                                          a headless Chrome or Edge checks that it fits one sheet (install copies it into the export)
  sweep NAME --vary PATH=v1;v2 [...]      one mission per combination of the varied spec values, in work/NAME/sweep/
  ops TARGET OP ARGS... [-o FILE]         edit a finished mission file (an editor-saved one too): rename, remove, clone, move, height, heading,
                                          faction, loadout, field, translate; TARGET is a file or a built mission name. Every change is re-checked
  list                                    the missions in work/
  delete NAME --yes                       remove a mission's folder
  logs [NAME] [--json]                    list the logged runs: tool calls, failures, --why coverage, request and final message
                                          logged, last build; --keep N or --older-than DAYS (with --yes) prunes old runs
  log start [TITLE]                       begin a new run (session) of the log
  log user|agent|question|answer|final TEXT [--mission NAME]
                                          add a conversation entry to the current run (TEXT, - for stdin, or @file)

Logs: logs/<mission>/<run>/conversation.md (what the human and the agent said, written with `log`) and tool_calls.md (every
tool run, written by the tools) and run.jsonl, with logs/<mission>/index.md listing the runs. Add --why "one line" to every
command to record the reason; --run NAME (or NO_RUN) pins a session to its own run. A local export copies the mission's logs
along (--logs all|latest|none). NO_LOG=1 turns logging off.

A mission lives in work/NAME/: spec.json (what you edit) and NAME.json (what build writes). The spec is the source of truth; build always starts from it.
Events: {"id", "when": {trigger}, "do": [actions], "after"?, "dormant"?, "for"?}. Units, groups, triggers and actions are listed by: catalogUse.py guide
After every add/set/remove the engine says whether the spec builds yet; an unfinished mission lists what is missing.
"""
import argparse
import copy
import itertools
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atomicio  # noqa: E402
import install  # noqa: E402
import maps  # noqa: E402
import paths  # noqa: E402
import verification  # noqa: E402
from nomlib import intent, library  # noqa: E402
from nomlib import plan as plan_mod  # noqa: E402
from nomlib import problems as problems_mod  # noqa: E402
from nomlib.compile import SpecError, check_entry, compile_spec  # noqa: E402
from nomlib.ops import Mission, OpError  # noqa: E402

WORK = verification.WORK
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,59}$")
SECTIONS = {"units": "id", "events": "id", "airbases": "name"}
# names the engine cannot use for a mission: files it writes in a mission's folder, and Windows device names
RESERVED = {"spec", "meta", "sweep"} | install.WINDOWS_RESERVED
SPEC_VERSION = 1
OUTPUTS = ("{name}.json", "brief.json", "briefing.html", "briefing.fit.json", "sweep")   # what the engine writes in work/NAME/ besides spec.json
SPEC_KEYS = ("spec", "name", "description", "map", "settings", "player", "airbases", "units", "events", "intent", "notes")   # what the compiler reads at the top of a spec


def shown(path):
    """A path as printed: relative to the current folder when it can be, else absolute (on Windows another drive has no relative path)."""
    try:
        return os.path.relpath(path)
    except ValueError:
        return os.path.abspath(path)


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ---- the workspace --------------------------------------------------------------------------------------------------------------------------
def folder(name):
    if not NAME_RE.match(name):
        die(f"{name!r} is not a usable mission name: letters, digits, _ . - only, starting with a letter or digit, at most 60 characters")
    if name.lower().split(".")[0] in RESERVED or name.endswith("."):
        die(f"{name!r} is reserved (the engine writes spec.json, meta.json and a sweep folder in a mission's folder, and Windows reserves device names): pick another name")
    return os.path.join(WORK, name)


def spec_path(name):
    return os.path.join(folder(name), "spec.json")


def mission_path(name):
    return os.path.join(folder(name), name + ".json")


def load_spec(name):
    p = spec_path(name)
    if not os.path.isfile(p):
        die(f"no mission named {name!r}: start one with  python tools/missionEngine.py new {name}   (missions: {', '.join(names()) or 'none yet'})")
    try:
        with open(p, encoding="utf-8") as f:
            spec = json.load(f)
    except ValueError as e:
        die(f"{p} is not valid JSON ({e}); fix it by hand or recreate the mission")
    if not isinstance(spec, dict):
        die(f"{p} holds {type(spec).__name__}, not a spec (one JSON object with name, map, player, airbases, units, events); fix it by hand or recreate the mission")
    return spec


def stale(name):
    """True when spec.json changed after the last build (the built mission no longer says what the spec says)."""
    mp = mission_path(name)
    return os.path.isfile(mp) and os.path.getmtime(spec_path(name)) > os.path.getmtime(mp)


def load_mission(name):
    """The built mission of NAME, or None when it is missing or not readable JSON."""
    try:
        with open(mission_path(name), encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) else None


def atomic_write(path, text):
    """Write text to path through a temporary file, so a failure part-way never leaves a truncated file behind (tools/atomicio.py)."""
    atomicio.write_text(path, text)


def save_spec(name, spec):
    text = json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:   # a lone surrogate from a bad escape: keep it as an escape instead of failing
        text = json.dumps(spec, indent=2) + "\n"
    atomic_write(spec_path(name), text)


def names():
    return sorted(d for d in os.listdir(WORK) if os.path.isfile(os.path.join(WORK, d, "spec.json"))) if os.path.isdir(WORK) else []


def parse_json(text):
    """The JSON an argument holds: '-' reads stdin, '@file' reads a file, anything else is parsed (a bare word is taken as a string)."""
    if text == "-":
        text = sys.stdin.read()
    elif text.startswith("@"):
        with open(text[1:], encoding="utf-8-sig") as f:
            text = f.read()
    def no_constant(c):
        raise ValueError(f"{c} is not a number a mission can hold")
    try:
        value = json.loads(text, parse_constant=no_constant)
    except ValueError as e:
        word = text.strip()
        if re.match(r"^[A-Za-z][A-Za-z0-9 _.\-]*$", word):
            near = looks_like_constant(word)
            if near:
                die(f"{word!r} looks like the JSON value {near} misspelt. Write {near} (lower case), or quote it if you mean the text: '\"{word}\"'")
            return word
        die(f"that is not valid JSON ({e}). In a shell wrap the JSON in single quotes ('...'); in PowerShell put it in a file and pass @file, or pass - and pipe it in")
    bad = non_finite(value)
    if bad:
        die(f"{bad[0]} is not a finite number (a typo such as 1e999?): give an ordinary number")
    return value


JSON_WORDS = ("true", "false", "null")


def looks_like_constant(word):
    """The JSON constant a bare word is a misspelling of (True, tru, nul, None), or "a number" for NaN and Infinity; None for ordinary words."""
    w = word.lower()
    if w in ("nan", "infinity", "-infinity", "inf"):
        return "a number"
    if w == "none":
        return "null"
    if w in JSON_WORDS or (len(w) >= 3 and any(c.startswith(w) for c in JSON_WORDS)):
        return next(c for c in JSON_WORDS if c.startswith(w))
    import difflib
    near = difflib.get_close_matches(w, JSON_WORDS, 1, 0.8)
    return near[0] if near else None


def non_finite(obj):
    """Every infinite or NaN number in a parsed JSON value."""
    if isinstance(obj, float):
        return [] if obj == obj and obj not in (float("inf"), float("-inf")) else [obj]
    if isinstance(obj, dict):
        return [x for v in obj.values() for x in non_finite(v)]
    if isinstance(obj, list):
        return [x for v in obj for x in non_finite(v)]
    return []


def trial(spec):
    """(True, result) when the spec compiles, else (False, [problems])."""
    try:
        return True, compile_spec(copy.deepcopy(spec))
    except SpecError as e:
        return False, e.problems
    except Exception as e:  # a spec so broken the compiler trips: say so instead of a traceback
        return False, [f"{type(e).__name__}: {e}"]


def status_data(spec):
    """{"builds": bool, "units", "objectives", "outcomes"} or {"builds": false, "problems": [dicts]} for --json."""
    ok, r = trial(spec)
    if ok:
        m = r["mission"]
        return {"builds": True, "units": sum(len(m[k]) for k in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers")),
                "objectives": len(m["objectives"]), "outcomes": len(m["outcomes"])}
    return {"builds": False, "problems": problems_mod.as_dicts(r)}


def want_json(a):
    """--json on new (a.json), add and set (a.json_out: their JSON argument is a.json)."""
    return bool(getattr(a, "json_out", False)) or getattr(a, "json", None) is True


def emit(a, obj, code=0):
    """--json output for new, add and set: one object on stdout, then exit."""
    print(json.dumps(obj, indent=1, ensure_ascii=False))
    sys.exit(code)


def refuse(a, what, probs):
    """Refuse an add or set whose new entry has problems of its own; nothing is saved."""
    if want_json(a):
        emit(a, {"ok": False, "refused": what, "problems": problems_mod.as_dicts(probs)}, 1)
    lines = "".join(f"\n  - {p}\n    fix: {p.fix}" for p in probs)
    die(f"REFUSED {what}: {len(probs)} problem(s) in the entry itself; nothing was saved{lines}")


def status_line(spec, limit=6):
    ok, r = trial(spec)
    if ok:
        m = r["mission"]
        n = sum(len(m[k]) for k in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers"))
        return f"builds: yes ({n} units, {len(m['objectives'])} objectives, {len(m['outcomes'])} outcomes). Next: build {spec['name']}"
    shown = r[:limit]
    return f"builds: not yet ({len(r)} problem(s))" + "".join(f"\n  - {p}" for p in shown) + (f"\n  ... and {len(r) - len(shown)} more" if len(r) > len(shown) else "")


# ---- editing --------------------------------------------------------------------------------------------------------------------------------
def blank(name, a):
    return {"spec": SPEC_VERSION, "name": name, "description": a.description or "", "map": a.map or "Terrain1", "player": {"faction": a.faction or "Boscali"}, "airbases": [], "units": [], "events": []}


def spec_from_file(name, source):
    """A whole spec read from a file (or - for stdin), named after the mission. Dies on anything that is not a JSON object."""
    spec = parse_json(source if source == "-" or source.startswith("@") else "@" + source)
    if not isinstance(spec, dict):
        die(f"a spec file holds one JSON object (name, map, player, airbases, units, events), not {type(spec).__name__}")
    if spec.get("name") not in (None, name):
        print(f"note: the file names the mission {spec['name']!r}; it is saved as {name!r}", file=sys.stderr)
    spec["name"] = name
    spec.setdefault("spec", SPEC_VERSION)
    return spec


def clear_outputs(name):
    """Remove what earlier builds wrote for NAME (the built mission, brief, briefing, sweep), so that a fresh start cannot ship or show them."""
    for out in OUTPUTS:
        path = os.path.join(folder(name), out.format(name=name))
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.isfile(path):
            os.remove(path)


def cmd_new(a):
    p = spec_path(a.name)
    if os.path.exists(p) and not a.force:
        die(f"{a.name} already exists (work/{a.name}). Use --force to start over, or pick another name")
    if a.force:
        clear_outputs(a.name)
    if a.spec:
        if a.pattern or a.faction:
            die("--spec holds the whole mission: --pattern and --faction do not apply (put them in the file)")
        spec = spec_from_file(a.name, a.spec)
        if a.description:
            spec["description"] = a.description
        if a.map:
            spec["map"] = a.map
        save_spec(a.name, spec)
        if want_json(a):
            emit(a, {"ok": True, "created": f"work/{a.name}/spec.json", **status_data(spec)})
        print(f"created work/{a.name}/spec.json from {'stdin' if a.spec == '-' else a.spec.lstrip('@')}")
        print(status_line(spec, limit=1000))
        return
    if a.pattern:
        pat = library.patterns().get(a.pattern)
        if pat is None:
            die(f"no pattern {a.pattern!r}; patterns: {', '.join(library.patterns())}")
        spec = copy.deepcopy(pat)
        spec["name"] = a.name
        if a.faction:
            die("--faction does not apply with --pattern: the pattern fixes the sides. Change the result with set/add/remove")
        if a.description:
            spec["description"] = a.description
        if a.map and maps.canonical(a.map) != maps.canonical(pat.get("map", "Terrain1")):
            spec["map"] = a.map
            ok, r = trial(spec)
            if not ok:   # positions, routes and airbases in a pattern belong to its own map
                die(f"pattern {a.pattern} is made for {maps.display_name(maps.canonical(pat.get('map', 'Terrain1')))} and does not build on {a.map}: {r[0]}. "
                    f"Start from it without --map, or from a blank mission")
    else:
        spec = blank(a.name, a)
    save_spec(a.name, spec)
    if want_json(a):
        emit(a, {"ok": True, "created": f"work/{a.name}/spec.json", "pattern": a.pattern, **status_data(spec)})
    print(f"created work/{a.name}/spec.json" + (f" from pattern {a.pattern}" if a.pattern else ""))
    print(status_line(spec))
    if not a.pattern:
        print("Next: set a player aircraft (set NAME player ...), add units and events (add NAME units|events ...). catalogUse.py guide lists what exists.")


def items_of(value):
    return value if isinstance(value, list) else [value]


def cmd_plan(a):
    """Check the plan (intent.plan) alone: no unit is placed and nothing is written."""
    spec = spec_from_file(a.name, a.spec) if a.spec else load_spec(a.name)
    res = plan_mod.check(spec)
    if a.json:
        print(json.dumps({"mission": a.name, "ok": not res["problems"], "entries": res["entries"], "problems": problems_mod.as_dicts(res["problems"]),
                          "warnings": problems_mod.as_dicts(res["warnings"])}, indent=1, ensure_ascii=False))
        sys.exit(0 if not res["problems"] else 1)
    print(plan_mod.to_text(res, f"PLAN {a.name}"))
    if res["problems"]:
        print("\nFix the plan before placing anything: each problem says how. Then write the units (each with for: ID) and build.")
        sys.exit(1)
    print("\nThe plan checks. Next: write the units, each naming its entry with for: ID, then build" + (" (the warnings above are worth a look first)" if res["warnings"] else ""))


def cmd_add(a):
    if a.section not in SECTIONS:
        die(f"section must be one of {', '.join(SECTIONS)}")
    spec = load_spec(a.name)
    key = SECTIONS[a.section]
    new = items_of(parse_json(a.json))
    for it in new:
        if not isinstance(it, dict):
            die(f"each {a.section} entry must be a JSON object, got {it!r}")
        if key not in it:
            die(f"every {a.section} entry needs a '{key}': {json.dumps(it)[:120]}")
    probs = [p for i, it in enumerate(new) for p in check_entry(a.section, it, spec.get("map", "Terrain1"), f"{a.section}[{i if len(new) > 1 else 'new'}]")]
    if probs:
        refuse(a, f"add {a.section}", probs)
    lst = spec.setdefault(a.section, [])
    existing = {x.get(key): i for i, x in enumerate(lst)}
    done = []
    for it in new:
        if it[key] in existing:
            if not a.replace:
                die(f"{a.section} already has {it[key]!r}. Use --replace to overwrite it, or pick another {key}")
            lst[existing[it[key]]] = it
            done.append(f"replaced {a.section[:-1]} {it[key]}")
        else:
            lst.append(it)
            existing[it[key]] = len(lst) - 1
            done.append(f"added {a.section[:-1]} {it[key]}  ({a.section}: {len(lst)})")
    save_spec(a.name, spec)  # save before reporting, so a closed output pipe cannot leave a reported change unsaved
    if want_json(a):
        emit(a, {"ok": True, "done": done, **status_data(spec)})
    print("\n".join(done))
    print(status_line(spec))


def set_path(obj, path, value):
    cur, parts = obj, path.split(".")
    if isinstance(obj, dict) and parts[0] not in obj and parts[0] not in SPEC_KEYS:
        import difflib
        die(f"{parts[0]!r} is not a spec field (the compiler would ignore it). Fields: {', '.join(SPEC_KEYS)}" + (f". Did you mean {difflib.get_close_matches(parts[0], SPEC_KEYS, 1)[0]!r}?" if difflib.get_close_matches(parts[0], SPEC_KEYS, 1) else ""))
    for i, p in enumerate(parts[:-1]):
        here = ".".join(parts[:i]) or "the spec"
        if isinstance(cur, dict) and p not in cur:   # never create a misspelt branch: set the parent as a whole instead
            import difflib
            near = difflib.get_close_matches(p, [str(k) for k in cur], 1)
            die(f"cannot reach {path!r}: {here} has no {p!r}" + (f". Did you mean {near[0]!r}?" if near else "")
                + f". To add it, set {'.'.join(parts[:i + 1])} as a whole: set NAME {'.'.join(parts[:i + 1])} '{{...}}'")
        try:
            cur = cur[int(p)] if isinstance(cur, list) else cur[p]
        except (KeyError, IndexError, ValueError, TypeError):
            die(f"cannot reach {path!r}: {p!r} is not there")
    last = parts[-1]
    try:
        if isinstance(cur, list):
            cur[int(last)] = value
        else:
            cur[last] = value
    except (IndexError, ValueError, TypeError):
        die(f"cannot set {path!r}")


def entry_at(spec, path):
    """(section, entry, where) of the spec entry a set PATH lands in, for the local check; None for a path no check covers (description, notes)."""
    parts = path.split(".")
    if parts[0] in SECTIONS and len(parts) > 1 and parts[1].isdigit():
        lst = spec.get(parts[0])
        i = int(parts[1])
        if isinstance(lst, list) and i < len(lst):
            return parts[0], lst[i], f"{parts[0]}[{i}]"
        return None
    if parts[0] in ("player", "settings", "intent", "map"):
        return parts[0], spec.get(parts[0]), parts[0]
    return None


def cmd_set(a):
    if a.path == "name":
        die("the name is the mission's folder; start a new mission to rename it")
    spec = load_spec(a.name)
    old = entry_at(copy.deepcopy(spec), a.path)
    set_path(spec, a.path, parse_json(a.json))
    at = entry_at(spec, a.path)
    if at:
        before = set(check_entry(old[0], old[1], spec.get("map", "Terrain1"), old[2])) if old and old[1] is not None and old[0] != "map" else set()
        probs = [p for p in check_entry(at[0], at[1], spec.get("map", "Terrain1"), at[2]) if p not in before]   # only what this set brings in
        if probs:
            refuse(a, f"set {a.path}", probs)
    save_spec(a.name, spec)
    if want_json(a):
        emit(a, {"ok": True, "set": a.path, **status_data(spec)})
    print(f"set {a.path}")
    print(status_line(spec))


def cmd_remove(a):
    if a.section not in SECTIONS:
        die(f"section must be one of {', '.join(SECTIONS)}")
    spec = load_spec(a.name)
    key = SECTIONS[a.section]
    lst = spec.get(a.section, [])
    if not isinstance(lst, list):
        die(f"{a.section} in work/{a.name}/spec.json is {type(lst).__name__}, not a list; fix it with: set {a.name} {a.section} '[...]'")
    before = len(lst)
    spec[a.section] = [x for x in lst if not (isinstance(x, dict) and x.get(key) == a.id)]
    if len(spec[a.section]) == before:
        die(f"{a.section} has no {a.id!r}: " + ", ".join(str(x.get(key)) if isinstance(x, dict) else repr(x)[:30] for x in lst))
    save_spec(a.name, spec)
    print(f"removed {a.section[:-1]} {a.id}")
    print(status_line(spec))


# ---- show / list / delete -------------------------------------------------------------------------------------------------------------------
def brief(d):
    return json.dumps(d, separators=(",", ":"), ensure_ascii=False)


def cmd_show(a):
    spec = load_spec(a.name)
    if a.spec:
        return print(json.dumps(spec, indent=2, ensure_ascii=False))
    pl = spec.get("player") if isinstance(spec.get("player"), dict) else {}
    craft = pl.get("aircraft") if isinstance(pl.get("aircraft"), dict) else None
    print(f"mission {spec.get('name', a.name)}   map {spec.get('map')}   player {pl.get('faction')}" + (f" in {craft.get('type')}" if craft else " (no aircraft yet)"))
    if spec.get("description"):
        print(f"  {str(spec['description'])[:160]}")
    section = lambda k: [x for x in spec.get(k, []) if isinstance(x, dict)] if isinstance(spec.get(k, []), list) else []
    print(f"airbases ({len(section('airbases'))}): " + ", ".join(f"{x.get('name')} -> {x.get('owner')}" for x in section("airbases")))
    print(f"units ({len(section('units'))}):")
    for u in section("units"):
        extra = f" x{u['count']}: {u['id']}_1 .. {u['id']}_{u['count']}" if u.get("count") and u.get("id") else ""
        print(f"  {str(u.get('id')):24} {str(u.get('kind', '?')):10} {str(u.get('type') or u.get('types') or ''):18} {str(u.get('faction', '')):9}{extra}")
    print(f"events ({len(section('events'))}):")
    for e in section("events"):
        flags = "".join([f" after {e['after']}" if e.get("after") else "", " dormant" if e.get("dormant") else "", f" for {e['for']}" if e.get("for") else ""])
        print(f"  {str(e.get('id')):24} when {brief(e.get('when'))}{flags}  do {brief(e.get('do'))[:110]}")
    print(status_line(spec))
    mp = mission_path(a.name)
    if not os.path.isfile(mp):
        return print("last build: none")
    mission = load_mission(a.name)
    if mission is None:
        return print(f"last build: work/{a.name}/{a.name}.json is damaged (not a JSON object): build {a.name} again")
    rep = verification.verify(mission)
    print(f"last build: work/{a.name}/{a.name}.json   {rep['status']}" + (f" ({', '.join(rep['failed_checks'])})" if rep["failed_checks"] else "")
          + (f"   OUT OF DATE: spec.json changed after it; build {a.name} again" if stale(a.name) else ""))


def cmd_list(a):
    ns = names()
    if not ns:
        return print("no missions yet: python tools/missionEngine.py new NAME")
    for n in ns:
        try:
            with open(spec_path(n), encoding="utf-8") as f:
                s = json.load(f)
            if not isinstance(s, dict):
                raise ValueError("not a JSON object")
        except (OSError, ValueError) as e:
            print(f"{n:24} DAMAGED spec.json ({str(e)[:60]}): fix it by hand, or start over with new {n} --force")
            continue
        count = lambda k: len(s[k]) if isinstance(s.get(k), list) else 0
        built = ("built (out of date)" if stale(n) else "built") if os.path.isfile(mission_path(n)) else "not built"
        print(f"{n:24} {str(s.get('map', '')):14} {count('units')} units, {count('events')} events   {built}")


def cmd_log(a):
    import sessionlog
    if not sessionlog.enabled():
        print("logging is off (NO_LOG is set); nothing written")
        return
    try:
        if a.kind == "start":
            folder = sessionlog.start_run(sessionlog.read_text(a.text) if a.text else None, a.mission)
            print(f"new run -> {os.path.relpath(folder, sessionlog.root())}")
            return
        if a.text is None:
            die(f"log {a.kind} needs TEXT (the words, - for stdin, or @file)")
        path = sessionlog.record_conversation(a.kind, a.text, a.mission)
    except (OSError, ValueError) as e:
        die(f"not logged: {e}")
    print(f"logged {a.kind} -> {os.path.relpath(path, sessionlog.root())}")


def cmd_logs(a):
    import sessionlog
    if a.keep is not None or a.older_than is not None:
        doomed = sessionlog.prune(a.name, a.keep, a.older_than, apply=a.yes)
        verb = "removed" if a.yes else "would remove"
        for d in doomed:
            print(f"{verb} {os.path.relpath(d, sessionlog.root())}")
        print(f"{len(doomed)} run(s) {verb}" + ("" if a.yes or not doomed else "; repeat with --yes"))
        return
    rows = []
    for g in [a.name] if a.name else sessionlog.groups():
        for r in sessionlog.runs_of(g):
            st = sessionlog.stats(os.path.join(sessionlog.root(), g, r))
            last = st["builds"][-1] if st["builds"] else {}
            rows.append({"mission": g, **st, "last_build": last})
    if a.json:
        print(json.dumps(rows, indent=1))
        return
    if not rows:
        print("no session logs" + (f" for {a.name}" if a.name else "") + f" (in {sessionlog.root()})")
        return
    for r in rows:
        build = f"{r['last_build'].get('status')} {str(r['last_build'].get('sha256') or '')[:12]}" if r["last_build"] else "no build"
        print(f"{r['mission']}/{r['run']}  calls {r['calls']} (failed {r['failed']})  why {r['why']}/{r['calls']}  "
              f"request {'yes' if r['request'] else 'NO'}  final {'yes' if r['final'] else 'NO'}  {build}  exports {r['exports']}")


def cmd_delete(a):
    load_spec(a.name)
    if not a.yes:
        die(f"this removes work/{a.name}; repeat with --yes")
    import shutil
    shutil.rmtree(folder(a.name))
    print(f"deleted work/{a.name}")


# ---- build / install ------------------------------------------------------------------------------------------------------------------------
def write_json(path, data):
    atomic_write(path, json.dumps(data, indent=2))


def print_relies_and_placement(report):
    """What the mission depends on that was never seen working, and where every unit ended up."""
    rel = report.get("relies_on", [])
    print("RELIES ON (untested or unknown; test these in a short mission before relying on them)" if rel else "RELIES ON  nothing untested")
    for x in rel:
        ws = x["where"]
        print(f"  {x['id']}: {x['what'][:220]}  [{', '.join(ws[:4])}{f' +{len(ws) - 4} more' if len(ws) > 4 else ''}]")
    rows = report.get("placement", [])
    if rows:
        print("PLACEMENT (final position, ground height and relief within 60 m from the ground grid)")
        print(f"  {'id':<24} {'list':<10} {'x':>7} {'z':>7} {'grid':<5} {'ground':>6} {'relief':>6}  objectives; nearest waypoint of a reached event")
        for p in rows:
            np_ = p.get("nearest_point")
            air = (p.get("air") or {})
            print(f"  {p['id'][:24]:<24} {str(p['list']):<10} {p['x']:>7} {p['z']:>7} {p['grid']:<5} {str(p['ground_m']):>6} {str(p['relief_m']):>6}  {', '.join(p['objectives'])}"
                  + (f"{'; ' if p['objectives'] else ''}{np_['distance_m'] / 1000:.1f} km from {np_['objective']}" if np_ else "")
                  + (f"{'; ' if p['objectives'] or np_ else ''}plan {p['plan']}" + (f" ({p['plan_where']})" if p.get("plan_where") else "") if p.get("plan") else "")
                  + (f"  AIR START {air['alt_m']} m ({air['agl_m']} m AGL, the {air['source']})" if str(air.get("source", "")).startswith("default") else ""))
    for uid, legs in report.get("routes", {}).items():
        km = sum(l["length_m"] for l in legs) / 1000
        last = legs[-1]["arrives_s"] if legs else None
        roadm, bridge = sum(l["length_m"] for l in legs if l.get("road")), sum(l.get("bridge_m", 0) for l in legs)
        print(f"  route {uid}: {len(legs)} leg(s), {km:.1f} km" + (" by road" if legs and roadm == sum(l["length_m"] for l in legs) else f" ({roadm / 1000:.1f} km by road)" if roadm else "")
              + (f", {bridge / 1000:.1f} km on bridges" if bridge else "") + f", steepest {max(l['max_grade'] for l in legs) * 100:.0f} % over 100 m"
              + (f", at {'the planned pace (pace: drive)' if legs[-1].get('paced') else 'top speed'} reaches the end at {last} s after it exists" if last is not None else "")
              + "".join(f"; leg {i + 1} starts when {l['after']} completes" for i, l in enumerate(legs) if l.get("after")))
    for mv in report.get("auto_moves", []):
        if mv["moved_m"] > 0:
            print(f"  auto: {mv['where']} placed {mv['moved_m']} m from its 'near' point")
    line = air_start_line(report)
    if line:
        print("  " + line)


def air_start_line(report):
    """The default air start (AIR_START_AGL_M, nomlib/defaults.py) as one line for PLACEMENT and the handover; None when no aircraft took it."""
    air = report.get("default_air_starts") or {}
    if not air:
        return None
    ids = sorted(air)
    agl = next(iter(air.values()))["agl_m"]
    return (f"AIR START DEFAULT: {', '.join(ids[:6])}" + (f" and {len(ids) - 6} more" if len(ids) > 6 else "") + f" start {agl} m above the ground (no alt or agl given). "
            f"Say agl or alt if that is not what you want, and name it in the handover")


def briefing_reminder(name):
    """A reminder for the agent when the mission has no player briefing yet (or one older than the build); None when it is current."""
    page, mp = os.path.join(folder(name), "briefing.html"), mission_path(name)
    if os.path.isfile(page) and os.path.isfile(mp) and os.path.getmtime(page) >= os.path.getmtime(mp):
        return None
    state = "is out of date" if os.path.isfile(page) else "has not been written"
    return (f"REMINDER: the player's briefing {state}. Unless the request was quick or simple, run: missionEngine.py brief {name} --draft, replace every <WRITE ...> placeholder "
            f"in work/{name}/brief.json, then: missionEngine.py brief {name} (SKILL step 6). If you skip it, say so in the handover.")


def analysis_relies(rep):
    from nomlib.analysis import relies_of
    return relies_of(rep.get("playability", []))


def length_findings(spec, mission):
    """The build's `length` line: it needs the spec (what is required, what is optional), which the verifier does not see."""
    import timeplan
    try:
        found = timeplan.finding(spec, mission)
    except Exception as e:  # an estimate must never stop a build, but its silence must not read as "no finding"
        return [{"check": "length", "text": f"the length estimate crashed ({type(e).__name__}: {e}): judge the time limit by hand, and report it"}]
    return [found] if found else []


def cmd_build(a):
    if a.spec:   # the file is the source: it replaces work/NAME/spec.json (keep the file in git to undo)
        spec = spec_from_file(a.name, a.spec)
        replaced = os.path.isfile(spec_path(a.name))
        save_spec(a.name, spec)
        print(f"{'replaced' if replaced else 'created'} work/{a.name}/spec.json from {'stdin' if a.spec == '-' else a.spec.lstrip('@')}", file=sys.stderr if a.json else sys.stdout)
    spec = load_spec(a.name)
    ok, r = trial(spec)
    if not ok:
        if a.json:
            print(json.dumps({"mission": a.name, "verification_status": "CANNOT BUILD", "problems": problems_mod.as_dicts(r)}, indent=1, ensure_ascii=False))
            sys.exit(1)
        print(f"CANNOT BUILD {a.name}: the spec has {len(r)} problem(s)")
        for p in r:
            print("  -", p)
            if getattr(p, "fix", None):
                print(f"    fix [{p.rule}]: {p.fix}")
        sys.exit(1)
    mission = r["mission"]
    write_json(mission_path(a.name), mission)
    rep = verification.verify(mission, waive=a.waive)
    if rep.get("playability") is not None:
        rep["playability"] += length_findings(spec, mission)
    known = {x["id"] for x in r["report"].get("relies_on", [])}   # the playability estimates' own unknowns (an armour hit count, ...) join RELIES ON
    r["report"].setdefault("relies_on", []).extend(x for x in analysis_relies(rep) if x["id"] not in known)
    rows = intent.compare(spec["intent"], mission, rep, r["report"]) if rep["ok"] and spec.get("intent") else None
    intent_ok = rows is None or all(x["ok"] for x in rows)
    if a.json:   # one object for agents and scripts: the build report, the verification report and the intent comparison, and every problem in one shape
        probs = problems_mod.as_dicts(problems_mod.from_verification(rep)) + [
            problems_mod.Problem(f"intent.{x['item']}", f"expected {x['expected']}; got {x['got']}", "intent-miss").as_dict() for x in rows or [] if not x["ok"]]
        print(json.dumps({"mission": a.name, "file": f"work/{a.name}/{a.name}.json", "verification_status": rep["status"], "intent_ok": intent_ok, "problems": probs,
                          "air_start": air_start_line(r["report"]),
                          "build": {k: v for k, v in r["report"].items() if k != "validator"}, "verification": rep, "intent": rows}, indent=1, default=list))
        sys.exit(0 if rep["ok"] and intent_ok else 1)
    for w in r["report"]["warnings"]:
        print("WARNING:", w)
    for n in r["report"]["notes"] + r["report"]["graph_notes"]:
        print("NOTE:", n)
    print(verification.to_text(rep, f"work/{a.name}/{a.name}.json", timeline=a.timeline))
    print_relies_and_placement(r["report"])
    if rows is not None:
        print(intent.to_text(rows, "INTENT (what the spec says was asked; it cannot see what the intent block leaves out of the request)"))
        if not intent_ok:
            print('\nThe mission does not match its intent: change the spec, or if the difference is deliberate add intent.waive {"ITEM": "reason"} and tell the user why')
            sys.exit(1)
    if rep["ok"]:
        line = air_start_line(r["report"])
        if line:
            print(f"\nFOR THE HANDOVER: {line}")
        print(f"\nPlay it: python tools/missionEngine.py install {a.name}")
        note = briefing_reminder(a.name)
        if note:
            print(note)
    sys.exit(0 if rep["ok"] else 1)


def cmd_install(a):
    mp = mission_path(a.name)
    load_spec(a.name)
    if not os.path.isfile(mp):
        die(f"{a.name} is not built: python tools/missionEngine.py build {a.name}")
    if stale(a.name):
        die(f"not installed: work/{a.name}/spec.json changed after the last build, so the built mission is not what the spec says. Run: missionEngine.py build {a.name}")
    mission = load_mission(a.name)
    if mission is None:
        die(f"not installed: work/{a.name}/{a.name}.json is damaged (not a JSON object). Run: missionEngine.py build {a.name}")
    rep = verification.verify(mission, waive=a.waive)
    if not rep["ok"] and not a.allow_fail:
        die(f"not installed: verification {rep['status']} ({', '.join(rep['failed_checks'])}). Fix it and build again, or pass --allow-fail to install it anyway")
    if not rep["ok"]:
        print(f"WARNING: installing a mission that fails verification ({', '.join(rep['failed_checks'])}) because of --allow-fail", file=sys.stderr)
    game_name = a.as_name or a.name
    problem = install.name_problem(game_name)
    if problem:
        die(f"not installed: --as {problem.split(': ', 1)[1]}")
    want = EXPORT_TARGETS[a.to.lower()] if a.to else {"game", "local"}
    missions = install.game_missions_dir()
    if "game" in want and not missions:
        only = "only " if "local" in want else ""
        print(f"the game's Missions folder was not found (looked in {paths.MISSIONS}; set NO_GAME_DATA to the game's data folder). "
              f"Exporting {only}to {paths.OUT}: copy the folder into the game's Missions folder yourself")
        want = (want - {"game"}) | {"local"}
    failed = False
    done = set()
    for target, dest, label in (("game", missions, "exported to the game's Missions folder"), ("local", paths.OUT, "exported to the local folder")):
        if target not in want:
            continue
        try:
            print(f"{label}: {install.install_mission(game_name, mission, dest, 'missionEngine')}")
            done.add(target)
        except (install.RefusedOverwrite, ValueError, OSError) as e:
            print(f"not exported to the {'game' if target == 'game' else 'local folder'}: {e}", file=sys.stderr)
            failed = True
    brief_page = os.path.join(folder(a.name), "briefing.html")
    copied = False
    if "local" in done and os.path.isfile(brief_page):   # only into a folder this install just wrote, and only a briefing rendered after the last build
        fit = {}
        try:
            with open(os.path.join(folder(a.name), "briefing.fit.json"), encoding="utf-8") as fh:
                fit = json.load(fh)
        except (OSError, ValueError):
            pass
        brief_json = os.path.join(folder(a.name), "brief.json")
        if os.path.getmtime(brief_page) < os.path.getmtime(mp):
            print(f"briefing not copied: work/{a.name}/briefing.html is older than the build; run: missionEngine.py brief {a.name}")
        elif os.path.isfile(brief_json) and os.path.getmtime(brief_json) > os.path.getmtime(brief_page):
            print(f"briefing not copied: work/{a.name}/brief.json changed after the briefing was rendered; run: missionEngine.py brief {a.name}")
        elif fit.get("status") == "overflow":
            print(f"briefing not copied: it does not fit one sheet ({fit.get('detail')}); fix the brief and run: missionEngine.py brief {a.name}")
        else:
            shutil.copyfile(brief_page, os.path.join(paths.OUT, game_name, "briefing.html"))   # the player's briefing goes with the local copy only
            print(f"briefing copied to {os.path.join(paths.OUT, game_name, 'briefing.html')}")
            copied = True
    old_page = os.path.join(paths.OUT, game_name, "briefing.html")
    if "local" in done and not copied and os.path.isfile(old_page):   # an earlier install's briefing describes another version of the mission
        os.remove(old_page)
        print(f"removed the earlier briefing from {os.path.join(paths.OUT, game_name)}: it described an older build")
    if "local" in done and not os.path.isfile(brief_page):
        print(briefing_reminder(a.name))
    if "local" in want:
        import sessionlog
        mode = a.logs
        if sessionlog.enabled() and mode != "none":
            print(f"session logs ({'all runs' if mode == 'all' else 'the latest run'}) go along in logs/ and stay current; "
                  "they hold the conversation, so use --logs none before sharing the folder")
        elif sessionlog.enabled():
            print("session logs left out of the exported folder (--logs none)")
    if failed:
        sys.exit(1)


def cmd_brief(a):
    import briefing
    spec = load_spec(a.name)
    mp = mission_path(a.name)
    if not os.path.isfile(mp):
        die(f"{a.name} is not built: python tools/missionEngine.py build {a.name}")
    if stale(a.name):
        die(f"work/{a.name}/spec.json changed after the last build: build {a.name} first, so the briefing matches the mission")
    with open(mp, encoding="utf-8") as f:
        mission = json.load(f)
    bpath = os.path.join(folder(a.name), "brief.json")
    if a.draft:
        if os.path.isfile(bpath) and not a.force:
            die(f"work/{a.name}/brief.json exists: edit it, or pass --force to start it over")
        d = briefing.draft(spec, mission)
        if a.variant:
            d["variant"] = a.variant
        atomic_write(bpath, json.dumps(d, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote work/{a.name}/brief.json: replace every <WRITE ...> placeholder (its _help says what each field holds), then: missionEngine.py brief {a.name}")
        return
    source = a.brief or bpath
    if not os.path.isfile(source):
        die(f"no brief at {source}: start one with  python tools/missionEngine.py brief {a.name} --draft")
    try:
        brief = briefing.load_json(source)
    except ValueError as e:
        die(f"{source} is not valid JSON ({e})")
    probs = briefing.problems(spec, mission, brief, a.variant)
    if probs:
        print(f"CANNOT RENDER the briefing for {a.name}: {len(probs)} problem(s) in {shown(source)}")
        for p in probs:
            print("  -", p)
        sys.exit(1)
    for w in briefing.warnings(spec, mission, brief, a.variant):
        print("WARNING:", w)
    data = briefing.view(spec, mission, brief, a.variant)
    out = a.o or os.path.join(folder(a.name), "briefing.html")
    briefing.write_text(out, briefing.render(data))
    print(f"briefing: {data['variant']} ({data['variant_reason']}) -> {shown(out)}")
    fit_file = os.path.join(folder(a.name), "briefing.fit.json")
    if a.no_check:
        print("fit: not checked (--no-check)")
        if os.path.abspath(out) == os.path.abspath(os.path.join(folder(a.name), "briefing.html")):
            briefing.write_text(fit_file, json.dumps({"status": "not checked", "detail": "--no-check"}))
        return
    status, detail = briefing.check_fit(out)
    if status == "overflow" and data["grew"]:   # the map took more room than the text left: draw it at its smallest
        briefing.write_text(out, briefing.render(briefing.view(spec, mission, brief, a.variant, small_map=True)))
        status, detail = briefing.check_fit(out)
    print(f"fit: {status}: {detail}")
    if os.path.abspath(out) == os.path.abspath(os.path.join(folder(a.name), "briefing.html")):   # install reads it: an overflowing page is not shipped
        briefing.write_text(fit_file, json.dumps({"status": status, "detail": detail}))
    if status == "overflow":
        if data["variant"] != "full":
            print(f"if the mission is busy, the {data['variant']} variant may simply be too small for it: try --variant full, or shorten the brief's longest texts")
        else:
            print("shorten the brief's longest texts and render again (full is the roomiest variant)")
        sys.exit(1)


# --to values: the two destinations, with the longer spellings accepted too
EXPORT_TARGETS = {"game": {"game"}, "gamedir": {"game"}, "local": {"local"}, "localfolder": {"local"}}


def export_target(value):
    if value.lower() not in EXPORT_TARGETS:
        raise argparse.ArgumentTypeError("use game (the game's Missions folder) or local (exportedMissions/ in this repo)")
    return value


def sweep_values(vals):
    """The values of one --vary: separated by ';'. Without a ';', commas separate them only when every part is a JSON value (numbers, true,
    quoted text), so that text with a comma in it ("Hello, world") stays one value."""
    def parse(x):
        try:
            return json.loads(x)
        except ValueError:
            return x.strip()
    if ";" in vals:
        parts = vals.split(";")
    elif vals[:1] in "[{\"":
        parts = [vals]
    else:
        parts = vals.split(",")
        try:
            [json.loads(x) for x in parts]
        except ValueError:
            parts = [vals]
    if any(not x.strip() for x in parts):
        die(f"--vary values {vals!r} include an empty one: separate values with ; and give each a value")
    return [parse(x) for x in parts]


def cmd_sweep(a):
    spec = load_spec(a.name)
    axes = []
    for v in a.vary:
        if "=" not in v:
            die(f"--vary needs PATH=v1;v2, got {v!r}")
        path, vals = v.split("=", 1)
        if not path or not vals.strip():
            die(f"--vary {v!r} gives no values: PATH=v1;v2 (values separated by ;)")
        axes.append((path, sweep_values(vals)))
    out_dir = os.path.join(folder(a.name), "sweep")
    if os.path.isdir(out_dir):   # a smaller sweep must not leave the files of an earlier, larger one beside its index
        shutil.rmtree(out_dir)
    index = []
    for i, combo in enumerate(itertools.product(*[vals for _, vals in axes]), 1):
        s = copy.deepcopy(spec)
        for (path, _), val in zip(axes, combo):
            set_path(s, path, val)
        s["name"] = f"{a.name}_{i:03d}"
        row = {"name": s["name"], "values": dict(zip([p for p, _ in axes], combo))}
        ok, r = trial(s)
        if ok:
            write_json(os.path.join(out_dir, s["name"] + ".json"), r["mission"])
            row["status"] = "PASS" if verification.verify(r["mission"])["ok"] else "FAIL"
        else:
            row["status"] = "spec error: " + "; ".join(r[:2])
        index.append(row)
        print(f"{row['name']}: {row['status']}  {row['values']}")
    write_json(os.path.join(out_dir, "index.json"), index)
    print(f"{sum(1 for r in index if r['status'] == 'PASS')} of {len(index)} pass; written to work/{a.name}/sweep/")
    sys.exit(0 if any(r["status"] == "PASS" for r in index) else 1)


# ---- ops: edit a finished mission file ------------------------------------------------------------------------------------------------------
OPS_USAGE = {"get": "get KIND NAME", "refs": "refs KIND NAME", "rename": "rename KIND OLD NEW", "remove": "remove KIND NAME [--cascade]", "clone": "clone KIND NAME COUNT [DX DZ]",
             "move": "move SELECTOR DX DZ [--dy DY]", "height": "height SELECTOR Y [--ground]", "heading": "heading SELECTOR DEGREES", "faction": "faction SELECTOR NAME",
             "loadout": "loadout SELECTOR air|strike|sead|antiship|ROLE_hook|empty|hook|[keys]", "field": "field SELECTOR PATH JSON", "translate": "translate DX DZ"}
OPS_MIN = {"get": 2, "refs": 2, "rename": 3, "remove": 2, "clone": 3, "move": 3, "height": 2, "heading": 2, "faction": 2, "loadout": 2, "field": 3, "translate": 2}


def num(op, text):
    try:
        return float(text)
    except ValueError:
        die(f"ops {op}: {text!r} is not a number. Usage: ops TARGET {OPS_USAGE[op]}")


def cmd_ops(a):
    path = a.target if os.path.isfile(a.target) else mission_path(a.target) if NAME_RE.match(a.target) and os.path.isfile(mission_path(a.target)) else None
    if path is None:
        die(f"{a.target}: not a mission file, and not a built mission (build it first)")
    if path != a.target:
        print(f"note: editing work/{a.target}/{a.target}.json directly; the spec does not change, so a new build discards this edit")
    try:
        m = Mission.load(path)
    except (OSError, ValueError, OpError) as e:
        die(f"{path}: not a readable mission ({e})")
    op, args = a.op, a.args
    sel = lambda s: json.loads(s) if s[:1] == "{" else s
    if op in OPS_MIN and len(args) < OPS_MIN[op]:
        die(f"ops {op}: needs {OPS_MIN[op]} argument(s). Usage: ops TARGET {OPS_USAGE[op]}")
    try:
        if op == "list":
            kinds = [args[0]] if args else [k for k in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers", "objectives", "outcomes", "airbases") if m.data.get(k)]
            for k in kinds:
                print(f"{k}: " + ", ".join(map(str, m.names(k))))
            return
        if op == "get":
            return print(json.dumps(m.get(args[0], args[1]), indent=2))
        if op == "refs":
            return print(json.dumps(m.refs_to(args[0], args[1]), indent=2))
        if op == "rename":
            print(f"renamed; {m.rename(args[0], args[1], args[2])} references updated")
        elif op == "remove":
            print(f"removed; {m.remove(args[0], args[1], cascade=a.cascade)} references dropped")
        elif op == "clone":
            print("cloned:", ", ".join(m.clone(args[0], args[1], count=int(num(op, args[2])), dx=num(op, args[3]) if len(args) > 3 else 0, dz=num(op, args[4]) if len(args) > 4 else 0)))
        elif op == "move":
            print(m.move(sel(args[0]), dx=num(op, args[1]), dy=a.dy, dz=num(op, args[2])), "moved")
        elif op == "height":
            print(m.set_height(sel(args[0]), above_ground=num(op, args[1])) if a.ground else m.set_height(sel(args[0]), y=num(op, args[1])), "set")
        elif op == "heading":
            print(m.set_heading(sel(args[0]), num(op, args[1])), "set")
        elif op == "faction":
            print(m.set_faction(sel(args[0]), args[1]), "set")
        elif op == "loadout":
            print(m.set_loadout(sel(args[0]), json.loads(args[1]) if args[1][:1] == "[" else args[1]), "set")
        elif op == "field":
            print(m.set_field(sel(args[0]), args[1], json.loads(args[2])), "set")
        elif op == "translate":
            m.translate_all(num(op, args[0]), num(op, args[1]))
            print("translated")
        else:
            die(f"unknown op {op!r}; ops are: list, {', '.join(OPS_USAGE)}")
    except OpError as e:
        die(f"cannot do that: {e}")
    except ValueError as e:
        die(f"ops {op}: bad argument ({e}). Usage: ops TARGET {OPS_USAGE.get(op, op)}")
    r = m.check()
    for n in r["new"]:
        print("NEW FINDING:", n)
    for d in r["dangling"]:
        print("DANGLING:", d)
    if r["blocking"] and not a.force:
        die("NOT WRITTEN: this change leaves the mission invalid (" + "; ".join(r["blocking"][:3]) + "). Fix it, or pass --force.")
    target = path if a.inplace else a.o
    if target:
        m.save(target, force=True)
        print("wrote", target)
    else:
        print("(not written: pass -o FILE or --inplace)")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="missionEngine", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("new"); s.add_argument("name"); s.add_argument("--map"); s.add_argument("--faction", choices=["Boscali", "Primeva"]); s.add_argument("--description"); s.add_argument("--spec", metavar="FILE", help="the whole spec from a JSON file (or - for stdin)")
    s.add_argument("--pattern"); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_new)
    s.add_argument("--json", action="store_true", help="one JSON object: what was created and whether it builds, with structured problems")
    s = sp.add_parser("plan"); s.add_argument("name"); s.add_argument("--spec", metavar="FILE", help="check the plan in this JSON file (or - for stdin) instead of work/NAME/spec.json; nothing is written")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_plan)
    s = sp.add_parser("add"); s.add_argument("name"); s.add_argument("section"); s.add_argument("json"); s.add_argument("--replace", action="store_true")
    s.add_argument("--json", dest="json_out", action="store_true", help="one JSON object: what was done or refused, with structured problems"); s.set_defaults(f=cmd_add)
    s = sp.add_parser("set"); s.add_argument("name"); s.add_argument("path"); s.add_argument("json")
    s.add_argument("--json", dest="json_out", action="store_true", help="one JSON object: what was done or refused, with structured problems"); s.set_defaults(f=cmd_set)
    s = sp.add_parser("remove"); s.add_argument("name"); s.add_argument("section"); s.add_argument("id"); s.set_defaults(f=cmd_remove)
    s = sp.add_parser("show"); s.add_argument("name"); s.add_argument("--spec", action="store_true"); s.set_defaults(f=cmd_show)
    s = sp.add_parser("build"); s.add_argument("name"); s.add_argument("--timeline", action="store_true"); s.add_argument("--spec", metavar="FILE", help="replace the spec with this JSON file (or - for stdin), then build"); s.add_argument("--json", action="store_true", help="one JSON object: build report, verification, intent"); s.add_argument("--waive", action="append", default=[], choices=verification.WAIVABLE, help="accept a mission with no units, nobody to fly or no ending"); s.set_defaults(f=cmd_build)
    s = sp.add_parser("install"); s.add_argument("name"); s.add_argument("--as", dest="as_name"); s.add_argument("--waive", action="append", default=[], choices=verification.WAIVABLE)
    s.add_argument("--allow-fail", action="store_true", help="install even though verification fails (say so in the handover); a folder this tool did not write is never replaced")
    s.add_argument("--to", type=export_target, metavar="game|local", help="only this destination (default: both the game's Missions folder and exportedMissions/)")
    s.add_argument("--logs", choices=["all", "latest", "none"], default="all", help="session logs copied into the local export (default all runs)")
    s.set_defaults(f=cmd_install)
    s = sp.add_parser("brief"); s.add_argument("name"); s.add_argument("--draft", action="store_true"); s.add_argument("--force", action="store_true")
    s.add_argument("--variant", choices=["auto", "basic", "standard", "full"]); s.add_argument("--brief", metavar="FILE", help="read the brief from this file instead of work/NAME/brief.json")
    s.add_argument("-o", metavar="FILE", help="write the page here instead of work/NAME/briefing.html"); s.add_argument("--no-check", action="store_true", help="skip the headless-browser fit check")
    s.set_defaults(f=cmd_brief)
    s = sp.add_parser("sweep"); s.add_argument("name"); s.add_argument("--vary", action="append", required=True, metavar="PATH=v1;v2"); s.set_defaults(f=cmd_sweep)
    s = sp.add_parser("ops"); s.add_argument("target"); s.add_argument("op"); s.add_argument("args", nargs="*"); s.add_argument("-o"); s.add_argument("--inplace", action="store_true")
    s.add_argument("--cascade", action="store_true"); s.add_argument("--ground", action="store_true"); s.add_argument("--dy", type=float, default=0.0); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_ops)
    s = sp.add_parser("list"); s.set_defaults(f=cmd_list)
    s = sp.add_parser("delete"); s.add_argument("name"); s.add_argument("--yes", action="store_true"); s.set_defaults(f=cmd_delete)
    s = sp.add_parser("logs"); s.add_argument("name", nargs="?"); s.add_argument("--keep", type=int, metavar="N", help="prune: keep the newest N runs")
    s.add_argument("--older-than", type=float, metavar="DAYS", help="prune: runs started more than DAYS ago"); s.add_argument("--yes", action="store_true")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_logs)
    s = sp.add_parser("log", epilog="--why \"one line\" records the reason for the call (every command takes it); --run NAME pins the session"); s.add_argument("kind", choices=["start", "user", "agent", "question", "answer", "final"]); s.add_argument("text", nargs="?")
    s.add_argument("--mission", help="file the run under this mission (default: the first mission a command names)")
    s.set_defaults(f=cmd_log)
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "export":
        die("'export' was removed: use missionEngine.py install")
    if any(x == "--export" or x.startswith("--export=") for x in argv):
        die("--export was renamed: use --to game|local")
    if "--no-logs" in argv:
        die("--no-logs was removed: use --logs none")
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    import sessionlog  # noqa: E402
    sys.exit(sessionlog.run(main, "missionEngine"))
