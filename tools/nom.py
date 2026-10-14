"""nom: one command line for the mission framework (library/DESIGN.md).

Usage: python tools/nom.py <command> ...   (from the repo root; list, show and search also take --json)

Look things up
  list [cards|components|patterns|facts|unknowns|rules]   what exists
  show ID                      an entity card, component, pattern, fact, unknown or rule (cards: unit.aircraft, objective.DestroyUnits, ...);
                               the index form  kind:id  works too (fact:ai.eject, entity:unit.aircraft, component:trigger.reached, unknown:unk.spot)
  search TEXT                  search cards, components, patterns, facts, unknowns and rules
  unit KEY | mount KEY | airbase NAME | where X Z [--map Terrain_naval]
  can AIRBASE TYPE [--map M] [--json]   what is known about an aircraft type at a native airbase: AI landing, player spawn, AI launch, servicing (each yes / no / unknown)
  near X Z [--map M] [--radius METRES] [--type T] [--json]   built-in buildings near a point (from the game's scene data; context only, not mission objects)
Build
  compile SPEC [-o FILE] [--install NAME] [--force] [--json]   spec -> mission (checked); --install also writes the game's Missions folder
  sweep SPEC --vary path=v1;v2 [--vary ...] -o DIR    bulk: one mission per combination of the varied spec values (values separated by ; or by ,)
  new PATTERN                  print a pattern spec to start from
  index [TEXT]                 search the repository index (library/index.json, INDEX.md): docs, tools, data, rules, facts, unknowns, components, cards, evidence
Check
  check MISSION... [--json]    validator + reference check + graph analysis (exit 1 on any error or problem)
  graph MISSION [--json|--dot] timeline, what starts what, what spawns when, what can never happen
Edit (on an existing mission file; writes -o FILE, or --inplace)
  ops MISSION list|get|refs|rename|remove|clone|move|height|heading|faction|loadout|field|translate ...   (see 'ops --help')
"""
import argparse
import copy
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grid  # noqa: E402
import maps  # noqa: E402
import paths  # noqa: E402
import terrain  # noqa: E402
import validate_mission as vm  # noqa: E402
from nomlib import builtins as builtins_mod, capability, cards as cardmod, graph, library  # noqa: E402
from nomlib.compile import SpecError, compile_spec  # noqa: E402
from nomlib.ops import Mission, OpError  # noqa: E402


def out(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False) if not isinstance(obj, str) else obj)


def load_json(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8-sig"))
    except OSError as e:
        sys.exit(f"{path}: cannot be read ({e.strerror or e})")
    except ValueError as e:  # includes JSONDecodeError and UnicodeDecodeError
        sys.exit(f"{path}: is not valid JSON ({e})")


def load_mission_file(path):
    try:
        return Mission.load(path)
    except OSError as e:
        sys.exit(f"{path}: cannot be read ({e.strerror or e})")
    except (ValueError, OpError) as e:
        sys.exit(f"{path}: is not a readable mission ({e})")


# ---- lookup ------------------------------------------------------------------------------------------------------------------------------
KIND_PREFIX = {"card": "card", "entity": "card", "component": "component", "pattern": "pattern", "fact": "fact", "unknown": "unknown", "rule": "rule"}


def find_item(id):
    """(kind, item) for an id. The index form kind:id is accepted (entity: and card: both mean an entity card); with a prefix only that kind is searched."""
    lib = library
    only = None
    head, _, rest = id.partition(":")
    if rest and head in KIND_PREFIX:
        only, id = KIND_PREFIX[head], rest
    if only in (None, "card"):
        if id in lib.cards():
            return "card", lib.cards()[id]
        for c in lib.cards().values():
            if id in c["aliases"]:
                return "card", c
    if only in (None, "component") and id in lib.components():
        return "component", lib.components()[id]
    if only in (None, "pattern") and id in lib.patterns():
        return "pattern", lib.patterns()[id]
    if only in (None, "fact") and id in lib.facts():
        return "fact", lib.facts()[id]
    if only in (None, "unknown") and id in lib.unknowns():
        return "unknown", lib.unknowns()[id]
    if only in (None, "rule"):
        for r in vm._data_init()["rules"]:
            if r["id"] == id:
                return "rule", r
    return None, None


def cmd_list(a):
    what = a.what or "cards"
    if a.json:
        src = {"cards": lambda: library.cards(), "components": lambda: library.components(), "patterns": lambda: library.patterns(), "facts": lambda: library.facts(),
               "unknowns": lambda: library.unknowns(), "rules": lambda: {r["id"]: r for r in vm._data_init()["rules"]}}.get(what)
        if src is None:
            sys.exit("list: cards, components, patterns, facts, unknowns or rules")
        out([{"id": k, **({"summary": v.get("summary") or v.get("description") or v.get("text") or ""} if isinstance(v, dict) else {})} for k, v in src().items()])
        return
    if what == "cards":
        for c in library.cards().values():
            print(f"{c['id']:34} {c['status']:11} {c['summary'][:90]}")
    elif what == "components":
        for c in library.components().values():
            print(f"{c['id']:22} {c['status']:11} {c['summary'][:90]}")
    elif what == "patterns":
        for n, p in library.patterns().items():
            print(f"{n:22} {p.get('description', '')[:100]}")
    elif what == "facts":
        for f in library.facts().values():
            print(f"{f['id']:28} {f['status']:9} {f['text'][:100]}")
    elif what == "unknowns":
        for u in library.unknowns().values():
            print(f"{u['id']:28} {u['text'][:110]}")
    elif what == "rules":
        for r in vm._data_init()["rules"]:
            print(f"{r['id']:44} {r.get('level', 'error'):8} {r['description'][:70]}")
    else:
        sys.exit("list: cards, components, patterns, facts, unknowns or rules")


def cmd_show(a):
    kind, item = find_item(a.id)
    if item is None:
        names = list(library.cards()) + list(library.components()) + list(library.patterns()) + list(library.facts()) + list(library.unknowns())
        import difflib
        sys.exit(f"nothing named {a.id!r}. Did you mean: {', '.join(difflib.get_close_matches(a.id, names, 5))}")
    if a.json:
        out({"kind": kind, "item": item})
        return
    print(f"# {kind} {a.id}")
    if kind == "card":
        out({k: v for k, v in item.items() if k != "fields"})
        print("fields:")
        for f in item["fields"]:
            extra = ", ".join(f"{k}={f[k]}" for k in ("enum", "const", "default", "items") if k in f)
            print(f"  {f['name']:26} {f['type']:8} {'required' if f['required'] else 'optional':8} {extra}")
        for fid in item["facts"]:
            print(f"  fact {fid}: {library.facts()[fid]['text']}")
        for uid in item["unknowns"]:
            print(f"  UNKNOWN {uid}: {library.unknowns()[uid]['text']}")
    elif kind == "component":
        out({k: v for k, v in item.items() if k != "params"})
        print("parameters:")
        for p in item["params"]:
            print(f"  {p['name']:14} {p['type']:10} {'required' if p.get('required') else 'optional':8} {('default ' + str(p['default'])) if 'default' in p else ''} {('one of ' + str(p['enum'])) if p.get('enum') else ''}  {p['doc']}")
        for fid in item["facts"]:
            print(f"  fact {fid}: {library.facts()[fid]['text']}")
        for uid in item["unknowns"]:
            print(f"  UNKNOWN {uid}: {library.unknowns()[uid]['text']}")
    else:
        out(item)


def cmd_search(a):
    t = a.text.lower()
    if a.json:
        hits = ([{"kind": "card", "id": c["id"], "summary": c["summary"]} for c in library.cards().values() if t in json.dumps(c).lower()]
                + [{"kind": "component", "id": c["id"], "summary": c["summary"]} for c in library.components().values() if t in json.dumps(c).lower()]
                + [{"kind": "pattern", "id": n, "summary": p.get("description", "")} for n, p in library.patterns().items() if t in json.dumps(p).lower()]
                + [{"kind": "fact", "id": f["id"], "summary": f["text"]} for f in library.facts().values() if t in f["text"].lower()]
                + [{"kind": "unknown", "id": u["id"], "summary": u["text"]} for u in library.unknowns().values() if t in u["text"].lower()]
                + [{"kind": "rule", "id": r["id"], "summary": r["description"]} for r in vm._data_init()["rules"] if t in (r["id"] + " " + r["description"]).lower()])
        out(hits)
        return
    n = 0
    for c in library.cards().values():
        if t in json.dumps(c).lower():
            print(f"card      {c['id']:30} {c['summary'][:80]}")
            n += 1
    for c in library.components().values():
        if t in json.dumps(c).lower():
            print(f"component {c['id']:30} {c['summary'][:80]}")
            n += 1
    for name, pattern in library.patterns().items():
        if t in json.dumps(pattern).lower():
            print(f"pattern   {name:30} {pattern.get('description', '')[:80]}")
            n += 1
    for f in library.facts().values():
        if t in f["text"].lower():
            print(f"fact      {f['id']:30} {f['text'][:80]}")
            n += 1
    for u in library.unknowns().values():
        if t in u["text"].lower():
            print(f"unknown   {u['id']:30} {u['text'][:80]}")
            n += 1
    for rule in vm._data_init()["rules"]:
        if t in (rule["id"] + " " + rule["description"]).lower():
            print(f"rule      {rule['id']:30} {rule['description'][:80]}")
            n += 1
    if not n:
        print("no match")


def unit_definition(key, group):
    """The definition row of candidates/unit-definitions.json for a unit key, or None (file missing or key unknown)."""
    try:
        with open(os.path.join(paths.REPO, "candidates", "unit-definitions.json"), encoding="utf-8") as f:
            return next((r for r in json.load(f)["definitions"] if r["key"] == key and r["group"] == group), None)
    except (OSError, ValueError):
        return None


def cmd_unit(a):
    d = vm._data_init()
    for cat in vm.UNIT_CATEGORIES:
        u = d["types"][cat].get(a.key)
        if u:
            print(f"{a.key}: {u['display_name']}  (list: {cat})")
            if cat == "aircraft":
                for st in d["stations"].get(a.key, []):
                    print(f"  station {st['index']} {st['name']}: {', '.join(o or '(empty)' for o in st['options'])}" + (f"  [excludes stations {st['excludes']}]" if st["excludes"] else ""))
                hooks = [o for st in d["stations"].get(a.key, []) for o in st["options"] if o.startswith("TailHook")]
                print("  tail hook mount:", hooks[0] if hooks else "none (does not land on carriers in the runs)")
                print("  event content required:", vm.aircraft_requires_event_content(a.key))
                print("  loadout presets: armed / empty / hook / armed_hook (mission_builder.loadout_for)")
                seen = d["ship_landings"].get(a.key)
                print("  seen landing on ships:", json.dumps(seen) if seen else "none recorded")
                print("  seen landing at native airbases:", [b for b, ts in d["airbase_landings"].items() if a.key in ts] or "none recorded")
            defn = unit_definition(a.key, cat)
            if defn:
                st = defn["stats"]
                print(f"  definition (read from the game's files, not seen in play): cost {st['cost']}, mass {st['mass']}, size {st['length']} x {st['width']} x {st['height']} m, armor tier {st['armor_tier']}, damage tolerance {st['damage_tolerance']}, editor height {st['min_editor_height']} to {st['max_editor_height']} m")
                svc = defn["services"]
                text = "; ".join(k.replace("_", " ") + " " + ", ".join(f"{n} {v}" for n, v in vals[0].items()) for k, vals in svc.items())
                print("  services:", text or "none (no rearmer, refueler or storage on its prefab)")
            return
    import difflib
    allk = [k for cat in vm.UNIT_CATEGORIES for k in d["types"][cat]]
    sys.exit(f"{a.key!r} is not a unit key. Did you mean: {', '.join(difflib.get_close_matches(a.key, allk, 5))}")


def cmd_mount(a):
    m = vm._data_init()["mounts"].get(a.key)
    if not m:
        import difflib
        sys.exit(f"{a.key!r} is not a mount. Did you mean: {', '.join(difflib.get_close_matches(a.key, list(vm._data_init()['mounts']), 5))}")
    print(a.key, json.dumps(m))
    on = [(ac, st["index"]) for ac, sts in vm._data_init()["stations"].items() for st in sts if a.key in st["options"]]
    print("  on stations (aircraft, index):", on or "none (a mount no station lists; the game mounts it anyway)")


def cmd_airbase(a):
    d = vm._data_init()
    for mp, names in d["airbases"].items():
        if a.name in names:
            print(f"{a.name} on {mp}, centre {vm.airbase_center(mp, a.name)}")
            print("  AI types seen at rest:", d["airbase_landings"].get(a.name, "none recorded"))
            return
    sys.exit(f"{a.name!r} is not a native airbase. Names: " + "; ".join(f"{m}: {', '.join(sorted(n))}" for m, n in d["airbases"].items()))


def cmd_where(a):
    mp = a.map
    h = terrain.height_at(mp, a.x, a.z)
    print(f"({a.x:g}, {a.z:g}) on {mp}: grid {grid.encode(a.x, a.z, mp) if vm.in_grid(mp, a.x, a.z) else 'outside the grid'}")
    print(f"  heightmap: {h if h is None else round(h, 1)} m;  in terrain data: {terrain.in_bounds(mp, a.x, a.z)}")
    if h is not None:
        print(f"  open water (300 m clear): {terrain.is_open_water(mp, a.x, a.z, 300.0)};  flat land: {terrain.is_flat_land(mp, a.x, a.z)};  distance to land: {terrain.distance_to_land(mp, a.x, a.z)}")


def cmd_can(a):
    try:
        res = capability.airbase_capabilities(a.map, a.airbase, a.type)
    except ValueError as e:
        sys.exit(str(e))
    if a.json:
        print(json.dumps({"map": a.map, "airbase": a.airbase, "type": a.type, "capabilities": res}, indent=1))
        return 0
    print(f"{a.type} at {a.airbase} ({a.map}):")
    for k, v in res.items():
        print(f"  {k:17} {v['answer']:8} {v['basis']}  [{v['evidence']}]")
    return 0


def cmd_near(a):
    rows = builtins_mod.nearby(a.map, a.x, a.z, a.radius, a.type)
    note = builtins_mod.build_note()
    if a.json:
        print(json.dumps({"map": a.map, "x": a.x, "z": a.z, "radius": a.radius, "buildings": rows, "note": note}, indent=1))
        return 0
    if note:
        print("note:", note, file=sys.stderr)
    print(f"{len(rows)} built-in buildings within {a.radius:g} m of ({a.x:g}, {a.z:g}) on {a.map} (read from the game's files, not seen in play; not mission objects)")
    for r in rows:
        print(f"  {r['distance_m']:8.1f} m  {r['type']:18} {r['map_unit_name']}  ({r['position']['x']:g}, {r['position']['z']:g})")
    return 0


# ---- build ---------------------------------------------------------------------------------------------------------------------------
def print_report(rep):
    for w in rep["warnings"]:
        print("WARNING:", w)
    for n in rep["notes"]:
        print("NOTE:", n)
    v = rep["validator"]
    for w in v["warnings"]:
        print(f"validator warning: {w['id']}" + (f" {w['offenders']}" if w["offenders"] else ""))


def write_mission(mission, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(mission, f, indent=2)


def cmd_compile(a):
    spec = load_json(a.spec)
    try:
        r = compile_spec(spec)
    except SpecError as e:
        if a.json:
            out({"ok": False, "problems": e.problems})
        else:
            print("The spec cannot be compiled:")
            for p in e.problems:
                print("  -", p)
        sys.exit(1)
    m = r["mission"]
    written = []
    if not a.json:
        print_report(r["report"])
        for n in r["report"]["graph_notes"]:
            print("GRAPH NOTE:", n)
    name = spec["name"]
    if a.o:
        write_mission(m, a.o)
        written.append(a.o)
        if not a.json:
            print("wrote", a.o)
    if a.install:
        import install
        missions = install.game_missions_dir()
        if missions:
            installed = install.install_mission(a.install, m, missions, "nom.compile", a.force)
            written.append(installed)
            if not a.json:
                print("installed in the game:", installed)
        else:
            # no game folder here: keep a copy in out/ so the mission can be copied by hand (never written to the game without it)
            folder = install.install_mission(a.install, m, os.path.join(vm.ROOT, "out"), "nom.compile", a.force)
            written.append(folder)
            if not a.json:
                print("the game's data folder was not found; wrote", folder, "- copy the folder to Missions yourself")
    if a.json:
        out({"ok": True, "name": name, **r["report"], "written": written})
    elif not a.o and not a.install:
        print(f"compiled {name}: {sum(len(m[k]) for k in ('aircraft', 'vehicles', 'ships', 'buildings', 'scenery', 'containers'))} units, {len(m['objectives'])} objectives, {len(m['outcomes'])} outcomes (use -o or --install to write it)")


def set_path(obj, path, value):
    cur = obj
    parts = path.split(".")
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def cmd_sweep(a):
    spec = load_json(a.spec)
    axes = []
    for v in a.vary:
        path, vals = v.split("=", 1)
        def parse(x):
            try:
                return json.loads(x)
            except ValueError:
                return x
        if ";" in vals:
            parts = vals.split(";")
        elif vals[:1] in "[{\"":   # one JSON value (a list, an object or a string) whose commas belong to it
            parts = [vals]
        else:
            parts = vals.split(",")
        axes.append((path, [parse(x) for x in parts]))
    os.makedirs(a.o, exist_ok=True)
    index = []
    for i, combo in enumerate(itertools.product(*[vals for _, vals in axes]), 1):
        s = copy.deepcopy(spec)
        for (path, _), val in zip(axes, combo):
            try:
                set_path(s, path, val)
            except (KeyError, IndexError, TypeError) as e:
                sys.exit(f"cannot set {path}: {e}")
        s["name"] = f"{spec['name']}_{i:03d}"
        row = {"name": s["name"], "values": dict(zip([p for p, _ in axes], combo))}
        try:
            r = compile_spec(s)
            write_mission(r["mission"], os.path.join(a.o, s["name"] + ".json"))
            row["status"] = "ok"
            row["warnings"] = r["report"]["warnings"]
        except SpecError as e:
            row["status"] = "spec error: " + "; ".join(e.problems[:2])
        index.append(row)
        print(f"{row['name']}: {row['status']}")
    with open(os.path.join(a.o, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2)
    ok = sum(1 for r in index if r["status"] == "ok")
    print(f"{ok} of {len(index)} written to {a.o}; index.json lists them")
    if not ok:
        sys.exit(1)


def cmd_new(a):
    p = library.patterns().get(a.pattern)
    if p is None:
        sys.exit(f"no pattern {a.pattern!r}; patterns: {', '.join(library.patterns())}")
    out(p)


# ---- check, graph, ops ---------------------------------------------------------------------------------------------------------------------
def cmd_check(a):
    bad, rows = False, []
    for path in a.missions:
        m = load_mission_file(path)
        r = vm.validate(copy.deepcopy(m.data))
        g = graph.analyze(m.data)
        dang = m.dangling()
        ok = r["ok"] and not g["problems"] and not dang
        bad = bad or not ok
        if a.json:
            rows.append({"mission": path, "ok": ok, "schema_errors": r["schema_errors"],
                         "errors": [{"id": f["id"], "description": f["description"], "offenders": f["offenders"]} for f in r["rule_failures"]],
                         "warnings": [{"id": w["id"], "offenders": w["offenders"]} for w in r["rule_warnings"]],
                         "dangling": dang, "graph_problems": g["problems"], "graph_notes": g["notes"]})
            continue
        print(f"== {path}: {'OK' if ok else 'PROBLEMS'}")
        for e in r["schema_errors"][:20]:
            print("  schema error:", e)
        for f in r["rule_failures"]:
            print(f"  error {f['id']}: {f['description'][:100]}" + (f" {f['offenders']}" if f["offenders"] else ""))
        for w in r["rule_warnings"]:
            print(f"  warning {w['id']}" + (f" {w['offenders']}" if w["offenders"] else ""))
        for d in dang:
            print(f"  dangling: {d['owner']}.{d['field']} names {d['name']!r}")
        for p in g["problems"]:
            print("  graph problem:", p)
        for n in g["notes"]:
            print("  note:", n)
    if a.json:
        out(rows)
    sys.exit(1 if bad else 0)


def cmd_index(a):
    idx = load_json(os.path.join(HERE, "..", "library", "index.json"))
    if not a.text:
        out("INDEX: " + ", ".join(f"{k} {v}" for k, v in idx["counts"].items()) + "  (python tools/nom.py index TEXT to search; ids are kind:name)")
        return
    words = [w.lower() for w in a.text]
    hits = [e for e in idx["entries"] if all(w in (e["id"] + " " + e["title"] + " " + e["summary"] + " " + e["path"]).lower() for w in words)]
    for e in hits[:60]:
        print(f"{e['id']:46} {e['path']:44} {e['summary'][:90]}")
    print(f"{len(hits)} match(es)" + (" (first 60 shown)" if len(hits) > 60 else ""))


def cmd_graph(a):
    g = graph.analyze(load_json(a.mission))
    print(json.dumps(g, indent=2) if a.json else graph.to_dot(g) if a.dot else graph.to_text(g))


OPS_USAGE = {"get": "get KIND NAME", "refs": "refs KIND NAME", "rename": "rename KIND OLD NEW", "remove": "remove KIND NAME [--cascade]", "clone": "clone KIND NAME COUNT [DX DZ]",
             "move": "move SELECTOR DX DZ [--dy DY]", "height": "height SELECTOR Y [--ground]", "heading": "heading SELECTOR DEGREES", "faction": "faction SELECTOR NAME",
             "loadout": "loadout SELECTOR armed|empty|hook|armed_hook|[keys]", "field": "field SELECTOR PATH JSON", "translate": "translate DX DZ"}
OPS_MIN_ARGS = {"get": 2, "refs": 2, "rename": 3, "remove": 2, "clone": 3, "move": 3, "height": 2, "heading": 2, "faction": 2, "loadout": 2, "field": 3, "translate": 2}


def num(op, text):
    try:
        return float(text)
    except ValueError:
        sys.exit(f"ops {op}: {text!r} is not a number. Usage: ops MISSION {OPS_USAGE[op]}")


def cmd_ops(a):
    m = load_mission_file(a.mission)
    op = a.op
    args = a.args
    sel = lambda s: json.loads(s) if s[:1] == "{" else s
    if op in OPS_MIN_ARGS and len(args) < OPS_MIN_ARGS[op]:
        sys.exit(f"ops {op}: needs at least {OPS_MIN_ARGS[op]} argument(s). Usage: ops MISSION {OPS_USAGE[op]}")
    try:
        if op == "list":
            kinds = [args[0]] if args else [k for k in ("aircraft", "vehicles", "ships", "buildings", "scenery", "containers", "objectives", "outcomes", "airbases") if m.data.get(k)]
            for k in kinds:
                print(f"{k}: " + ", ".join(map(str, m.names(k))))
            return
        if op == "get":
            out(m.get(args[0], args[1]))
            return
        if op == "refs":
            out(m.refs_to(args[0], args[1]))
            return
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
            lo = json.loads(args[1]) if args[1][:1] == "[" else args[1]
            print(m.set_loadout(sel(args[0]), lo), "set")
        elif op == "field":
            print(m.set_field(sel(args[0]), args[1], json.loads(args[2])), "set")
        elif op == "translate":
            m.translate_all(num(op, args[0]), num(op, args[1]))
            print("translated")
        else:
            sys.exit(f"unknown op {op!r}; ops are: list, {', '.join(OPS_USAGE)}")
    except OpError as e:
        sys.exit(f"cannot do that: {e}")
    except ValueError as e:  # bad JSON in an argument
        sys.exit(f"ops {op}: bad argument ({e}). Usage: ops MISSION {OPS_USAGE.get(op, op)}")
    r = m.check()
    for n in r["new"]:
        print("NEW FINDING:", n)
    for d in r["dangling"]:
        print("DANGLING:", d)
    target = a.mission if a.inplace else a.o
    if r["blocking"] and not a.force:
        sys.exit("NOT WRITTEN: this change leaves the mission invalid (" + "; ".join(r["blocking"][:3]) + "). Fix it, or pass --force to write it anyway.")
    if target:
        m.save(target, force=True)
        print("wrote", target)
    else:
        print("(not written: pass -o FILE or --inplace)")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="nom", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("list"); s.add_argument("what", nargs="?"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_list)
    s = sp.add_parser("show"); s.add_argument("id"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_show)
    s = sp.add_parser("search"); s.add_argument("text"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_search)
    s = sp.add_parser("unit"); s.add_argument("key"); s.set_defaults(f=cmd_unit)
    s = sp.add_parser("mount"); s.add_argument("key"); s.set_defaults(f=cmd_mount)
    s = sp.add_parser("airbase"); s.add_argument("name"); s.set_defaults(f=cmd_airbase)
    s = sp.add_parser("can"); s.add_argument("airbase"); s.add_argument("type"); s.add_argument("--map", default="Terrain1", type=maps.resolve, help="map key, display name or alias"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_can)
    s = sp.add_parser("near"); s.add_argument("x", type=float); s.add_argument("z", type=float); s.add_argument("--map", default="Terrain1", type=maps.resolve, help="map key, display name or alias"); s.add_argument("--radius", type=float, default=3000.0); s.add_argument("--type"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_near)
    s = sp.add_parser("where"); s.add_argument("x", type=float); s.add_argument("z", type=float); s.add_argument("--map", default="Terrain1", type=maps.resolve, help="map key, display name or alias (python tools/maps.py)"); s.set_defaults(f=cmd_where)
    s = sp.add_parser("compile"); s.add_argument("spec"); s.add_argument("-o"); s.add_argument("--install"); s.add_argument("--force", action="store_true"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_compile)
    s = sp.add_parser("sweep"); s.add_argument("spec"); s.add_argument("--vary", action="append", required=True, help="path=v1;v2;v3 (values separated by semicolons; JSON or text; dotted path into the spec, list entries by number, e.g. units.2.heading=0;90;180)"); s.add_argument("-o", required=True); s.set_defaults(f=cmd_sweep)
    s = sp.add_parser("new"); s.add_argument("pattern"); s.set_defaults(f=cmd_new)
    s = sp.add_parser("check"); s.add_argument("missions", nargs="+"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_check)
    s = sp.add_parser("index"); s.add_argument("text", nargs="*"); s.set_defaults(f=cmd_index)
    s = sp.add_parser("graph"); s.add_argument("mission"); s.add_argument("--json", action="store_true"); s.add_argument("--dot", action="store_true"); s.set_defaults(f=cmd_graph)
    s = sp.add_parser("ops", help="ops MISSION OP ARGS: list [KIND] | get KIND NAME | refs KIND NAME | rename KIND OLD NEW | remove KIND NAME [--cascade] | clone KIND NAME COUNT [DX DZ] | move SELECTOR DX DZ [--dy DY] | height SELECTOR Y [--ground] | heading SELECTOR DEG | faction SELECTOR NAME | loadout SELECTOR armed|empty|hook|armed_hook|[keys] | field SELECTOR PATH JSON | translate DX DZ")
    s.add_argument("mission"); s.add_argument("op"); s.add_argument("args", nargs="*"); s.add_argument("-o"); s.add_argument("--inplace", action="store_true"); s.add_argument("--cascade", action="store_true"); s.add_argument("--ground", action="store_true"); s.add_argument("--dy", type=float, default=0.0, help="move: also change the height by this many metres"); s.add_argument("--force", action="store_true", help="write even if the change leaves the mission invalid"); s.set_defaults(f=cmd_ops)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
