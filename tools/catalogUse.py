"""catalogUse: the one place to look a value up and learn how to use it.

Usage: python tools/catalogUse.py <command> ...      (from the repo root; most commands take --json)

  guide                         the whole vocabulary on one page: unit kinds, triggers, actions, with a working example of each
  find WORDS... [filters]       search units, weapon mounts, the weapons units carry, missile and pilot types and airbases by name, keyword or
                                description ('fighter', 'truck', 'anti-radiation', 'RAM-45')
                                filters: --kind K  --tag T  --category C  --type T  --spec S  --where P=V (armor_tier>=6, 'cost_musd<10')  --limit N
  use WHAT                      everything about one thing and how to put it in a mission. WHAT is a unit, weapon or airbase key or name
                                (Fighter1, MBT1, AAM1_single, "Maris Airport"), a weapon a unit carries ("RAM-45", "StratoLance R9"), a missile or
                                pilot type (AAM1, pilotDismounted), a component (trigger.destroyed, unit.vehicle, action.spawn),
                                a mission-file card (file.objective.DestroyUnits; every card id starts with file.), a pattern, a fact, an unknown or a rule id. Prints the facts, then
                                the exact missionEngine.py command that adds it. A name several things share lists their keys
                                A unit shows each weapon's envelope and the sides and platoons the game gives its type (registries/faction-use.json).
  list WHAT                     units | mounts | armament | missiles | pilots | airbases | components | patterns | cards | facts | unknowns | rules | tags
                                | kinds | categories | types | specs
  search TEXT                   look in everything (catalog, components, cards, patterns, facts, unknowns, rules)
  where X Z --map M             grid reference, ground height, land or water at a position, and the places it is in or near
                                (X Z may also be a grid reference or a place name: where "Agrapol City" --map Heartland)
  map MAP [--width N]           the map in text: size, regions, airbases with coordinates and grid, named sites, towns, roads,
                                bridges and a small ASCII map. Read it while planning.
  places MAP [--kind K] [--near X Z | --near PLACE] [--km N] [--source game|label]
                                the map's named places and regions (world/places.json); 'game' names are the game's own,
                                the rest are our labels. With --near, those within N km (default 10), nearest first
  threats X Z ALT --spec FILE [--asl] [--radius R] [--faction F]
                                the units of a spec whose weapons can reach a point (or any point within R metres) ALT metres above the ground
                                (above sea level with --asl): range, target altitude band and line of sight over the ground grid
  can AIRBASE TYPE              what is known about an aircraft type at a native airbase (landing, spawn, launch, servicing)

Every command takes --why "one line" (the reason, recorded in the session log) and --run NAME (log to that run).
The session log is described in tools/sessionlog.py; NO_LOG=1 turns it off.
"""
import argparse
import copy
import difflib
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import grid  # noqa: E402
import maps  # noqa: E402
import places  # noqa: E402
import terrain  # noqa: E402
import validate_mission as vm  # noqa: E402
from nomlib import analysis, capability, catalog as catalog_mod, factions, library, loadouts  # noqa: E402

ENGINE = "python tools/missionEngine.py"
CARD_SECTION = {"aircraft": "units", "vehicle": "units", "ship": "units", "container": "units", "building": "units", "scenery": "units"}
LIST_OF = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "container": "containers", "building": "buildings", "scenery": "scenery"}
KIND_WORDS = {"unit": catalog_mod.UNIT_KINDS, "units": catalog_mod.UNIT_KINDS, "weapon": ["mount", "armament"], "weapons": ["mount", "armament"], "mounts": ["mount"], "loadout": ["mount"],
              "missiles": ["missile"], "pilots": ["pilot"], "unit-weapon": ["armament"], "unit-weapons": ["armament"],
              "ground": ["vehicle"], "vehicles": ["vehicle"], "ships": ["ship"], "containers": ["container"], "buildings": ["building"], "airbases": ["airbase"],
              "airplane": ["aircraft"], "airplanes": ["aircraft"], "plane": ["aircraft"], "planes": ["aircraft"]}
CARD = "file."   # every mission-file card id starts with it, so that no card shares an id with a spec component
KIND_PREFIX = {"card": "card", "component": "component", "pattern": "pattern", "fact": "fact", "unknown": "unknown", "rule": "rule"}
PLACEHOLDER = {"string": "Name", "array": ["Name"], "object": {}, "number": 0, "integer": 1, "boolean": True, "position": {"x": 0, "z": 0},
               "route": [{"x": 0, "z": 0}, {"x": 500, "z": 0}], "loadout": "strike"}


def out(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False) if not isinstance(obj, str) else obj)


def short(text, n):
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def die(msg):
    sys.exit(msg)


# ---- the catalog ----------------------------------------------------------------------------------------------------------------------------
_CAT = []


def catalog():
    if not _CAT:
        try:
            _CAT.append(catalog_mod.Catalog())
        except catalog_mod.CatalogUnreadable as e:   # a real bug elsewhere still shows its traceback
            die(f"the catalog cannot be loaded: {e}")
    return _CAT[0]


def kinds_of(values):
    found, bad = [], []
    for v in values or []:
        for w in v.replace(",", " ").split():
            k = KIND_WORDS.get(w.lower()) or ([w.lower()] if w.lower() in catalog_mod.KINDS else None)
            if k:
                found.extend(k)
            else:
                bad.append(w)
    if bad:
        die(f"unknown kind {', '.join(bad)}: use {', '.join(catalog_mod.KINDS)}, units or weapons")
    return found or None


def where_of(a):
    try:
        return [catalog_mod.parse_where(t) for t in (getattr(a, "where", None) or [])]
    except ValueError as ex:
        die(str(ex))


def prop_filters(a):
    return {f: v for f, v in (("game_type", getattr(a, "prop_type", None)), ("seeker", getattr(a, "prop_spec", None))) if v}


# ---- examples: every component's fragment is taken from the verified patterns ----------------------------------------------------------------
_EX = {}


LAND = {"auto": "land", "near": {"x": -30000, "z": 25000}}
# components no pattern uses: a hand-written fragment that compiles (checked by compiling each one)
CURATED = {
    "action.complete": {"complete": ["Event to finish now"]},
    "action.environment": {"environment": {"time_of_day": 18.5, "wind_speed": 8, "cloud_altitude": 1500}},
    "action.faction": {"faction": {"both_factions": False, "regularIncome": 10}},
    "action.remove": {"remove": ["Unit id"]},
    "action.reveal": {"reveal": ["Unit id"]},
    "action.score": {"score": {"faction_score": 100, "player_score": 50}},
    "airbase.custom": {"name": "Forward Strip", "owner": "Boscali", "start": {"x": -30000, "z": -8000}, "end": {"x": -28200, "z": -8000}},
    "group.cluster": {"id": "Depot", "kind": "cluster", "types": ["ammunitionBunker", "shelter1"], "at": LAND, "count": 4, "radius": 200},
    "settings": {"environment": {"time_of_day": 6.5, "weather": 0.8}, "missionSettings": {}},
    "trigger.crash": {"crash": True},
    "trigger.near_units": {"near_units": {"units": ["Unit id"], "range": 3000}},
    "trigger.reached": {"reached": [{"x": -20000, "z": 5000, "agl": 500, "range": 1000}]},
    "trigger.spot": {"spot": ["Unit id"]},
    "unit.building": {"kind": "building", "id": "Bunker", "type": "ammunitionBunker", "faction": "Primeva", "at": LAND},
    "unit.container": {"kind": "container", "id": "Fuel", "type": "FuelContainer1", "faction": "Primeva", "at": LAND},
    "unit.scenery": {"kind": "scenery", "id": "Barrier", "type": "ConcreteBarrier1", "at": LAND, "heading": 90},
}

# examples that replace what the patterns would give: the fleet sits in water on both maps, the dialogue is not tied to one pattern's story
OVERRIDE = {
    "group.fleet": {"kind": "fleet", "id": "Escort Ships", "type": "Destroyer1", "faction": "Boscali", "at": {"x": -38000, "z": -5000}, "heading": 90, "count": 2, "spacing": 800,
                    "route": [{"x": -36500, "z": -5000}]},
    "trigger.dialogue": {"dialogue": {"title": "Briefing", "body": "Destroy the target APC, then return to base.", "button": "Understood"}},
}
# ids in mined examples that came from a pattern's story, and the neutral names the guide shows instead (kept consistent across examples)
RENAME = {"Taker": "Target APC", "Escort": "Escort Ships", "ConvoyDown": "Destroy the convoy", "Taken": "Capture the airbase", "Hook1": "Wingman"}


def examples():
    """{component id: a working JSON fragment}: mined from library/patterns (a unit of each kind, each trigger and action used, the airbase and player forms), then CURATED."""
    if _EX:
        return _EX
    comps = library.components()
    for p in library.patterns(include_hidden=True).values():
        for u in p.get("units", []):
            for cid in (f"unit.{u.get('kind')}", f"group.{u.get('kind')}"):
                if cid in comps:
                    _EX.setdefault(cid, u)
        for ev in p.get("events", []):
            for k, v in (ev.get("when") or {}).items():
                if f"trigger.{k}" in comps:
                    _EX.setdefault(f"trigger.{k}", {k: v, **{kk: vv for kk, vv in ev["when"].items() if kk != k and kk == "order"}})
            for act in ev.get("do", []):
                for k in act:
                    if f"action.{k}" in comps:
                        _EX.setdefault(f"action.{k}", {k: act[k]})
        for ab in p.get("airbases", []):
            _EX.setdefault("airbase.custom" if "start" in ab else "airbase.native", ab)
        if p.get("player"):
            _EX.setdefault("player", p["player"])
    for cid, frag in CURATED.items():
        _EX.setdefault(cid, frag)
    for cid, frag in OVERRIDE.items():
        _EX[cid] = frag
    for cid, frag in _EX.items():  # ids mined from a pattern read as that pattern's story; give them neutral names
        _EX[cid] = json.loads(json.dumps(frag), object_hook=lambda o: {k: RENAME.get(v, v) if isinstance(v, str) else [RENAME.get(x, x) if isinstance(x, str) else x for x in v] if isinstance(v, list) else v for k, v in o.items()})
    return _EX


def skeleton(comp):
    """A fragment built from a component's required parameters when no pattern uses it."""
    frag = {}
    for p in comp["params"]:
        if not p.get("required"):
            continue
        t = p["type"]
        if t == "const":
            frag[p["name"]] = p["enum"][0]
        elif t == "enum":
            frag[p["name"]] = p["enum"][0]
        elif t.startswith("ref:"):
            frag[p["name"]] = "KEY"
        else:
            frag[p["name"]] = copy.deepcopy(PLACEHOLDER.get(t, "?"))
    return frag


def fragment_of(cid):
    comp = library.components().get(cid)
    return copy.deepcopy(examples().get(cid)) if cid in examples() else (skeleton(comp) if comp else None)


def engine_line(section, frag, comment=None):
    return (f"{ENGINE} add NAME {section} '{json.dumps(frag, separators=(',', ':'))}'" + (f"    # {comment}" if comment else ""))


def event_line(when, do):
    frag = {"id": "EventName", "when": when, "do": do}
    return f"{ENGINE} add NAME events '{json.dumps(frag, separators=(',', ':'))}'"


DEFAULT_AT = {"aircraft": {"x": -35000, "z": -5750}, "ship": {"auto": "water", "near": {"x": -20000, "z": -30000}}}
LAND_AT = {"auto": "land", "near": {"x": -30000, "z": 25000}}


def side_for(kind, key, default="Boscali"):
    """The faction the game's own missions give the type (Boscali when both or neither do; registries/faction-use.json)."""
    sides = factions.given_to(LIST_OF.get(kind, ""), key)
    return default if not sides or default in sides else sides[0]


def unit_fragment(kind, key, faction=None):
    """A ready-to-add unit of this kind and type: the component's required fields, a position that works on Heartland, an id built from the key,
    and a faction the game's own missions give the type."""
    faction = faction or side_for(kind, key)
    comp = library.components().get(f"unit.{kind}", {"params": []})
    ex = examples().get(f"unit.{kind}", {})
    frag = {"kind": kind, "id": "".join(c for c in key if c.isalnum() or c in " _") + "_1", "type": key}
    for p in comp["params"]:
        n = p["name"]
        if p.get("required") and n not in frag and n in ex:
            frag[n] = copy.deepcopy(ex[n])
    if "faction" in {p["name"] for p in comp["params"]}:
        frag["faction"] = faction
    frag["at"] = copy.deepcopy(DEFAULT_AT.get(kind, LAND_AT))
    if kind == "aircraft":
        frag["loadout"] = loadouts.default_role(key) or "empty"
    return frag


def print_pitfalls(cid, limit=4):
    comp = library.components().get(cid)
    if not comp:
        return
    for p in comp.get("pitfalls", [])[:limit]:
        print("  - " + p)
    for uid in comp.get("unknowns", []):
        u = library.unknowns().get(uid)
        if u:
            print(f"  UNKNOWN {uid}: {short(u['text'], 160)}")


# ---- find / list / search -------------------------------------------------------------------------------------------------------------------
def use_line(e):
    k = e["kind"]
    if k == "mount":
        return "a key on a station of an aircraft's loadout (use KEY lists the aircraft and stations)"
    if k == "airbase":
        return 'airbases[] {"name": NAME, "owner": faction}'
    if k in ("missile", "pilot"):
        return f"the type of a mission file's {catalog_mod.REGISTRY[k]} list (a spec does not place them)"
    if k == "armament":
        return "a weapon a unit carries: use NAME lists the units and each one's envelope"
    return f'units[] {{"kind": "{k}", "type": KEY, ...}}'


# things players ask for that the game does not have: what has been used instead (skills/nuclear-option-missions/REFERENCE.md, "Substitutes")
SUBSTITUTES = {
    ("submarine", "sub", "cruise-missile", "tomahawk"): "a ship that carries cruise missiles (Destroyer1; firing them was not tested), or a timed 'remove' of the target with a 'message'",
    ("tanker", "refuel", "refueling", "refuelling", "awacs"): "no scriptable support aircraft: set aircraft 'fuel' below 1 and give the player an airbase or carrier of their faction to land at",
    ("infantry", "soldier", "soldiers", "troops", "beacon", "survivor"): "a vehicle stand-in, such as a light truck (find lcv); keep it out of sight of enemy routes",
    ("pilot", "pilots"): "! the game's pilot type is pilotDismounted (catalog pilots), but a spec does not place it and a saved pilot was not observable in a test; "
                         "for someone to rescue, use a vehicle stand-in, such as a light truck (find lcv), out of sight of enemy routes",
    ("jeep", "humvee", "car"): "the LCV trucks, such as the LCV45 recon truck (find lcv)",
    ("rescue", "pickup", "extraction", "evac", "evacuation"): "a small, low 'reached' point (its range counts height) followed by a 'sortie' event if the player must land",
    ("escort", "decoy", "decoys", "cap", "sead", "wingman", "wingmen"): "not scriptable: AI aircraft cannot be given orders; placed beside the player they flew along for about 90 s and then home",
    ("rain", "night", "storm", "weather", "fog"): "settings.environment (catalogUse.py use settings)",
    ("drone", "drones", "uav", "ucav", "predator", "reaper", "coordinated", "strike-package"): "no drone or scripted strike package: AI aircraft cannot be given orders. Stand in with a small aircraft group placed on its own (find trainer, find fighter; it flies its own way), or tell the story with timed 'message' events and a timed 'remove' of the target",
    ("lake", "river", "mountain", "mountains", "valley", "city", "town"): "not in the catalog: catalogUse.py where X Z --map MAP says what is at a point (land or water, height)",
}


def substitutes_for(query):
    words = set(re.findall(r"[a-z\-]+", query.lower()))
    return [(w, text) for keys, text in SUBSTITUTES.items() for w in keys if w in words]


def one_side(e):
    """"[Primeva only] " for a unit type the game's own missions give to one side alone (the build's faction fit warning), else ''."""
    given = factions.given_to(catalog_mod.REGISTRY.get(e["kind"], ""), e["key"])
    return f"[{given[0]} only] " if len(given) == 1 else ""


def cmd_find(a):
    cat = catalog()
    kinds, query, props, where = kinds_of(a.kind), " ".join(a.terms), prop_filters(a), where_of(a)
    if not (query or a.tag or a.category or props or where):
        die("find: give words (fighter, truck, anti-radiation), --tag, --category, --type, --spec or --where")
    mode = "every word matched"
    res = cat.find(query, kinds, a.tag, category=a.category, props=props, where=where)
    if not res and len(query.split()) > 1:
        res, mode = cat.find(query, kinds, a.tag, match_all=False, category=a.category, props=props, where=where), "nothing matched every word; showing matches for any word"
    order = {k: i for i, k in enumerate(catalog_mod.KINDS)}
    res = sorted(res, key=lambda x: (order[x[1]["kind"]], -x[0], x[1]["key"]))
    total = len(res)
    limit = a.limit if a.limit is not None else (0 if a.json else 30)
    shown = res if limit == 0 else res[:limit]
    counts = {}
    for _, e in res:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    related = cat.related_tags(res, exclude=set(cat._terms(query)) | set(a.tag))
    if a.json:
        out({"query": query, "mode": mode, "substitutes": [{"word": w, "instead": t.removeprefix("! ")} for w, t in substitutes_for(query)] if query else [], "count": total, "by_kind": counts, "related_keywords": related, "results": [{"score": s, **e} for s, e in shown]})
        return
    subs = substitutes_for(query) if query else []
    for w, text in subs:
        print(f"{w!r}: {text[2:]}" if text.startswith("! ") else f"{w!r} is not a unit in the game; instead: {text}")
    if not res:
        near = [e for _, e in cat.find(query, kinds, match_all=False)[:5]] if query else []
        for f, lst in (("game_type", "types"), ("seeker", "specs")):
            if props.get(f) and props[f].lower() not in {x.lower() for x in cat.values(f)}:
                die(f"no {f} {props[f]!r}. catalogUse.py list {lst} shows them: " + "; ".join(f"{c} ({n})" for c, n in cat.values(f).items()))
        if a.category and a.category.lower() not in {c.lower() for c in cat.categories()}:
            die(f"no category {a.category!r}. Categories: " + "; ".join(f"{c} ({n})" for c, n in cat.categories().items()))
        print(f"no match for {query!r}." + (" Closest: " + "; ".join(f"{e['key']} ({e['kind']})" for e in near) + "." if near else "") + "  Browse: catalogUse.py list tags | list units --kind aircraft")
        # fall back to what the description text of the library says about the words (facts, unknowns, cards, components, patterns)
        words = [w for w in re.findall(r"[a-z0-9\-]{4,}", query.lower())]
        said = []
        for w in words:
            for kind, items in (("fact", library.facts()), ("unknown", library.unknowns()), ("card", library.cards()), ("component", library.components()), ("pattern", library.patterns())):
                for k, v in items.items():
                    if w in json.dumps(v).lower() and (kind, k) not in said:
                        said.append((kind, k))
        if said:
            print("  the library mentions it in: " + "; ".join(f"{k} {i}" for k, i in said[:6]) + "  (catalogUse.py use ID)")
        return
    print(f"{total} result(s) for {query or 'the filters'!r}" + (f" [{mode}]" if mode != "every word matched" else "") + ":")
    last = None
    for s, e in shown:
        if e["kind"] != last:
            last = e["kind"]
            print(f"\n{cat.kind_labels.get(last, last)} ({counts[last]})   {use_line(e)}")
        print(f"  {e['key']:30} {one_side(e)}{short(e['description'], 230)}")
    if len(shown) < total:
        print(f"\n... {total - len(shown)} more: --limit 0 shows all, --kind / --tag narrow")
    if related:
        print("related keywords: " + ", ".join(related))
    print("how to use one: python tools/catalogUse.py use KEY")


def airbase_where(e):
    """'  [x, z, grid; N aircraft types seen]' for a native airbase entry: where it is, and how many AI aircraft types were seen at rest there."""
    c = (e.get("stats") or {}).get("center")
    m = re.search(r"on (Terrain\w*)", e.get("description", ""))
    if not c or not m:
        return ""
    try:
        g = grid.encode(c["x"], c["z"], m.group(1))
    except ValueError:
        g = "?"
    return f"  [{c['x']:.0f}, {c['z']:.0f}, {g}; {len((e['stats'].get('ai_types_seen_at_rest') or []))} aircraft types seen]"


def cmd_list(a):
    what = a.what
    cat_things = ("units", "mounts", "armament", "missiles", "pilots", "airbases", "tags", "kinds", "categories", "types", "specs")
    if what in cat_things:
        cat = catalog()
        kinds = kinds_of(a.kind) or {"units": catalog_mod.UNIT_KINDS, "mounts": ["mount"], "armament": ["armament"], "missiles": ["missile"], "pilots": ["pilot"],
                                     "airbases": ["airbase"]}.get(what)
        if what == "kinds":
            return out(cat.kinds()) if a.json else [print(f"{k:11} {n:4}  {cat.kind_labels.get(k, k)}") for k, n in cat.kinds().items()]
        if what in ("categories", "types", "specs"):
            fn = (lambda k: cat.categories(k)) if what == "categories" else (lambda k, f={"types": "game_type", "specs": "seeker"}.get(what): cat.values(f, k))
            data = {k: fn(k) for k in (kinds or catalog_mod.KINDS) if fn(k)}
            if a.json:
                return out(data)
            for k, vals in data.items():
                print(f"{cat.kind_labels.get(k, k)}: " + "; ".join(f"{c} ({n})" for c, n in vals.items()))
            return
        if what == "tags":
            tg = cat.tags(kinds[0] if kinds and len(kinds) == 1 else None)
            return out(tg) if a.json else print("  ".join(f"{t}({n})" for t, n in tg.items()))
        props, where = prop_filters(a), where_of(a)
        rows = [e for _, e in cat.find("", kinds, a.tag, category=a.category, props=props, where=where)] if (a.tag or a.category or props or where) else [e for e in cat.entries if e["kind"] in kinds]
        if a.json:
            return out(rows)
        for e in rows:
            tail = ""
            if e["kind"] == "airbase":
                tail = airbase_where(e) + (f"  shown in the game as {e['name']!r}" if e.get("name") and e["name"] != e["key"] else "")
            print(f"{e['kind']:10} {e['key']:30} {e['category']:24} {short(e['description'].split(': ', 1)[1], 110)}{tail}")
        return
    src = {"components": library.components, "patterns": library.patterns, "cards": library.cards, "facts": library.facts, "unknowns": library.unknowns,
           "rules": lambda: {r["id"]: r for r in vm._data_init()["rules"]}}.get(what)
    if src is None:
        die("list: " + " | ".join(cat_things + ("components", "patterns", "cards", "facts", "unknowns", "rules")))
    items = src()
    if a.json:
        return out([{"id": k, "summary": (v.get("summary") or v.get("description") or v.get("text") or "") if isinstance(v, dict) else ""} for k, v in items.items()])
    for k, v in items.items():
        status = v.get("status") or v.get("level") or ""
        text = v.get("summary") or v.get("description") or v.get("text") or ""
        print(f"{k:34} {status:11} {short(text, 100)}")


def cmd_search(a):
    t = a.text.lower()
    hits = []
    for c in library.cards().values():
        if t in json.dumps(c).lower():
            hits.append(("card", c["id"], c["summary"]))
    for c in library.components().values():
        if t in json.dumps(c).lower():
            hits.append(("component", c["id"], c["summary"]))
    for n, p in library.patterns().items():
        if t in json.dumps(p).lower():
            hits.append(("pattern", n, p.get("description", "")))
    for f in library.facts().values():
        if t in f["text"].lower():
            hits.append(("fact", f["id"], f["text"]))
    for u in library.unknowns().values():
        if t in u["text"].lower():
            hits.append(("unknown", u["id"], u["text"]))
    for r in vm._data_init()["rules"]:
        if t in (r["id"] + " " + r["description"]).lower():
            hits.append(("rule", r["id"], r["description"]))
    cat_hits = catalog().find(a.text)
    hits += [(e["kind"], e["key"], e["description"]) for _, e in cat_hits[:15]]
    if a.json:
        return out([{"kind": k, "id": i, "summary": s} for k, i, s in hits])
    for k, i, s in hits:
        print(f"{k:10} {i:32} {short(s, 90)}")
    if len(cat_hits) > 15:
        print(f"... {len(cat_hits) - 15} more units, mounts or airbases: catalogUse.py find {a.text}")
    if not hits:
        print("no match")


# ---- use ------------------------------------------------------------------------------------------------------------------------------------
def print_catalog_entry(e):
    print(f"  {e['description']}")
    extra = [f"category: {e['category']}"] + ([f"flags: {', '.join(e['game_flags'])}"] if e.get("game_flags") else [])
    print("  " + "; ".join(extra))
    print(f"  keywords: {', '.join(e['keywords'])}")
    fields = [f"{k}={json.dumps(e[k], ensure_ascii=False) if not isinstance(e[k], str) else e[k]}" for k in ("seeker", "game_type", "game_code", "rank", "cost_musd", "range_km", "airbase", "armor_tier", "speed_kmh", "sight_range_km") if e.get(k) is not None]
    print("  " + "; ".join(fields))
    print("  summary: " + e["summary"])
    st = e.get("stats", {})
    if st.get("armor_tier_effectiveness") is not None and st.get("pierce_damage"):
        t = st["armor_tier_effectiveness"]
        print(f"  armour rating: {t:g} (a target's armour tier is in its own entry); " + ("rated for every armour tier played, tier 8 bunkers included" if t >= 8 else
              "below tier 8: weapons rated under 8 never destroyed a tier-8 bunker in play"))
    if st.get("weapons"):
        print("  weapons (the game's WeaponInfo target requirements; use \"NAME\" shows every unit that carries one):")
        for w in st["weapons"]:
            print(f"    {(str(w['count']) + 'x ') if w['count'] > 1 else ''}{w['name']} ({w['kind']}" + (f", {w['rounds']:g} rounds" if w["rounds"] else "") + f"): {catalog_mod.envelope_text(w)}")
    if st.get("services"):
        print("  services: " + "; ".join(k.replace("_", " ") for k in st["services"]))


def print_event_content(e):
    """Event-content things (the UFO and its weapons) do not appear unless the mission allows event content: print the command that allows it."""
    if (e.get("flags") or {}).get("event_content"):
        print("  needs event content; allow it first (this sets one field and keeps the other settings):")
        print(f"  {ENGINE} set NAME settings.missionSettings.allowEventContent true")


def mount_label(key):
    """A mount key with its weapon name and the roles it fills, for the station list."""
    w = loadouts.mount(key) or {}
    roles = sorted(loadouts.mount_roles(key))
    return f"{key} ({w.get('name', '?')}" + (f"; {'/'.join(roles)}" if roles else "") + ")"


def print_loadouts(key):
    """An aircraft's loadout: each station's options first (a loadout is one key per station), then every preset's contents."""
    sts = vm._data_init()["stations"].get(key, [])
    print(f"LOADOUT: one key per station, {len(sts)} stations ('' leaves one empty); the roles each weapon fills in brackets; a station of 2 pylons carries its mount on each, so twice the rounds the mount names")
    for st in sts:
        n = st.get("pylons") or 1
        print(f"  station {st['index']} {st['name']}{f' ({n} pylons)' if n > 1 else ''}: {', '.join(mount_label(o) if o else '(empty)' for o in st['options'])}" + (f"  [excludes stations {st['excludes']}]" if st["excludes"] else ""))
        if st.get("cargo_bay"):
            cb = st["cargo_bay"]
            print(f"      cargo bay {cb['width_m']:g} x {cb['length_m']:g} m floor, {cb['height_m']:g} m high, {cb['mass_kg']:g} kg: load it with {{\"cargo\": [UNIT KEYS]}} in place of a key (REFERENCE.md \"Cargo\"; unk.cargo-load)")
    print(f"PRESETS (built from these stations; roles it can fill: {', '.join(loadouts.fillable(key)) or 'none'}; with no loadout it gets {loadouts.default_role(key) or 'empty'}; mixed = some air-to-air and some air-to-ground where it can carry both):")
    for name, keys in loadouts.describe(key).items():
        if isinstance(keys, list):
            print(f"  {name:<13} {json.dumps(keys)}" + (f"\n  {'':<13} carries {loadouts.carried_text(key, keys)}" if any(keys) else ""))
        elif not name.endswith("_hook") or "hook" not in keys:   # a role it cannot fill is shown once, not again for its hook variant
            print(f"  {name:<13} refused: {keys}")


def use_unit(e):
    d, kind, key = vm._data_init(), e["kind"], e["key"]
    print(f"# {kind} {key}: {e['name']}")
    if kind == "aircraft":
        print_loadouts(key)
        print()
    print_catalog_entry(e)
    print_sides(kind, key)
    if kind == "aircraft":
        hooks = [o for st in d["stations"].get(key, []) for o in st["options"] if o.startswith("TailHook")]
        print("  tail hook mount:", hooks[0] if hooks else "none (does not land on carriers)")
        print("  event content required:", vm.aircraft_requires_event_content(key))
        seen = d["ship_landings"].get(key)
        print("  seen landing on ships:", json.dumps(seen) if seen else "none recorded")
        print("  seen landing at native airbases:", [b for b, ts in d["airbase_landings"].items() if key in ts] or "none recorded")
    print("\nUSE")
    print_event_content(e)
    print("  " + engine_line("units", unit_fragment(kind, key), "at: also a grid reference 'Hj80' or {auto:'land'|'water', near:{x,z}}"))
    if kind == "aircraft":
        print(f"  loadout: one mount key per station (LOADOUT above), or a preset: {', '.join(loadouts.fillable(key))} (roles it can fill), 'empty', 'hook', ROLE_hook (with the tail hook); 'armed' is retired")
        print(f"  as the player: {ENGINE} set NAME player '{{\"faction\":\"Boscali\",\"aircraft\":{{\"type\":\"{key}\",\"at\":{{\"x\":0,\"z\":0}},\"alt\":5000}}}}'")
        print("  AI aircraft need an airbase of their faction to land at, or they eject within about 20 s")
    for f in library.facts().values():   # what play showed of this type itself
        if key in f["entities"]:
            print(f"  SEEN IN PLAY {f['id']}: {f['text']}")
    cid = f"unit.{kind}"
    if cid in library.components():
        print_pitfalls(cid)


def sides_of(kind, key):
    """{"missions": {faction: count} or None, "given_to": [factions], "platoons": [(faction, platoon, count)]} from registries/faction-use.json, or None
    for a kind it does not cover (buildings, containers, scenery)."""
    lst = LIST_OF.get(kind)
    if lst not in factions.LISTS:
        return None
    return {"missions": factions.sides(lst, key), "given_to": factions.given_to(lst, key), "platoons": factions.platoons_with(key)}


def print_sides(kind, key):
    s = sides_of(kind, key)
    if s is None:
        return
    m = s["missions"]
    if m is None:
        print("  sides: the game's own missions never place it (registries/faction-use.json)")
    else:
        who = " and ".join(s["given_to"]) if s["given_to"] else "neither side"
        print(f"  sides: the game's own missions give it to {who} (missions placing it: " + ", ".join(f"{f} {n}" for f, n in m.items()) + ")"
              + ("; a unit of the other side builds with a warning" if len(s["given_to"]) == 1 else ""))
    if s["platoons"]:
        print("  in the game's platoons: " + "; ".join(f"{p} ({f}, {n})" for f, p, n in s["platoons"]))


def use_missile(e):
    """A missile, bomb or shell unit type, or the pilot type: what fires it, and where a mission names it."""
    kind, key = e["kind"], e["key"]
    print(f"# {kind} {key}: {e['name']}")
    print_catalog_entry(e)
    fired = (e.get("use") or {}).get("fired_by") or {}
    if fired.get("mounts"):
        print("  fired from mounts: " + ", ".join(fired["mounts"]))
    if fired.get("units"):
        print("  fired by units: " + ", ".join(fired["units"]))
        cat = catalog()
        for a in (x for x in cat.entries if x["kind"] == "armament" and x.get("use", {}).get("missile") == key):
            for c in a["stats"]["carriers"]:
                print(f"    {c['unit']}: {a['name']} {catalog_mod.envelope_text(c)}")
    print("\nUSE")
    print_event_content(e)
    lst = catalog_mod.REGISTRY[kind]
    print(f"  a spec does not place it. In a mission file it is the type of an entry of the {lst} list: {lst}[].type = \"{key}\" (checked by rule {kind}-type-known)")
    print_pitfalls(f"unit.{kind}")


def use_armament(e):
    """A weapon units carry: every carrier with its envelope, and the missile unit type it fires."""
    print(f"# weapon carried by units: {e['name']} ({e['stats']['form']})")
    print(f"  {e['description']}")
    print(f"  keywords: {', '.join(e['keywords'])}")
    for c in e["stats"]["carriers"]:
        roles = ", ".join(f"{r} {v:g}" for r, v in (c.get("roles") or {}).items() if v)
        print(f"  {c['unit']} ({c['unit_kind']}, {c['unit_name']}): {(str(c['count']) + 'x, ') if c.get('count', 1) > 1 else ''}" + (f"{c['rounds']:g} rounds, " if c.get("rounds") else "")
              + catalog_mod.envelope_text(c) + (f"; roles {roles}" if roles else "") + f"; pierce {c.get('pierce_damage', 0):g}, blast {c.get('blast_damage', 0):g}")
    mk = e["use"].get("missile")
    if mk:
        print(f"  fires the missile unit type {mk} (catalogUse.py use {mk})")
    print("\nUSE")
    print(f"  place a unit that carries it: python tools/catalogUse.py use {e['stats']['carriers'][0]['unit']}")
    print("  what can reach a point: python tools/catalogUse.py threats X Z ALT --spec FILE")


def use_mount(e):
    d, key = vm._data_init(), e["key"]
    print(f"# mount {key}: {e['name']}")
    print_catalog_entry(e)
    print("  mount data:", json.dumps(d["mounts"].get(key, {})))
    on = [(ac, st["index"]) for ac, sts in d["stations"].items() for st in sts if key in st["options"]]
    print("  on stations (aircraft, index):", on or "none (no station lists it; the game mounts it anyway)")
    print("\nUSE")
    print_event_content(e)
    print("  put the key at a station index of an aircraft's loadout list:")
    if on:
        ac, idx = on[0]
        n = len(d["stations"][ac])
        lo = [""] * n
        lo[idx] = key
        print(f"  {ENGINE} add NAME units '{json.dumps({**unit_fragment('aircraft', ac), 'loadout': lo}, separators=(',', ':'))}'")
        print("  (one key per station, '' = empty; a short list is padded with the aircraft's default loadout)")


def use_airbase(e, map_hint=None):
    d, name = vm._data_init(), e["key"]
    shown = e.get("name") or name
    print(f"# airbase {name}" + (f" (the game shows it as {shown!r}; a spec names it {shown!r}, the mission file {name!r})" if shown != name else ""))
    print_catalog_entry(e)
    for mp, names in d["airbases"].items():
        if name in names:
            print(f"  on {mp}, centre {vm.airbase_center(mp, name)}")
    print("  AI types seen at rest:", d["airbase_landings"].get(name, "none recorded"))
    print("\nUSE")
    print("  " + engine_line("airbases", {"name": shown, "owner": "Boscali"}, "gives the faction a place for its aircraft to land and spawn"))
    print(f"  placed relative to it: \"at\": {{\"airbase\": \"{shown}\", \"range\": 500, \"bearing\": 90}}")
    print(f"  what an aircraft type can do there: python tools/catalogUse.py can \"{shown}\" Fighter1")


def use_component(c):
    cid = c["id"]
    print(f"# component {cid} [{c['status']}]: {c['summary']}")
    if CARD + cid in library.cards():
        print(f"  (this is the spec form; the mission file's form: catalogUse.py use {CARD}{cid})")
    print("  compiles to:", c.get("compiles_to", ""))
    print("  parameters:")
    for p in c["params"]:
        extra = []
        if "default" in p:
            extra.append(f"default {p['default']}")
        if p.get("enum"):
            extra.append(f"one of {p['enum']}")
        print(f"    {p['name']:14} {p['type']:10} {'required' if p.get('required') else 'optional':8} {'; '.join(extra)}  {p['doc']}")
    frag = fragment_of(cid)
    print("\nUSE")
    kind = c["kind"]
    if kind in ("unit", "group"):
        print("  " + engine_line("units", frag))
    elif kind == "trigger":
        print("  " + event_line(frag, [{"message": "text"}]))
    elif kind == "action":
        print("  " + event_line({"seconds": 60}, [frag]))
    elif cid == "player":
        print(f"  {ENGINE} set NAME player '{json.dumps(frag, separators=(',', ':'))}'")
    elif cid == "settings":
        print(f"  {ENGINE} set NAME settings '{json.dumps(frag or {'missionSettings': {}}, separators=(',', ':'))}'")
    elif kind == "airbase":
        print("  " + engine_line("airbases", frag))
    else:
        print("  fragment:", json.dumps(frag))
    for fid in c.get("facts", []):
        print(f"  fact {fid}: {short(library.facts()[fid]['text'], 200)}")
    print_pitfalls(cid, limit=6)


def use_card(c):
    print(f"# entity card {c['id']} [{c['status']}]: {c['summary']}")
    if c["id"][len(CARD):] in library.components():
        print(f"  (this is the mission file's form; a spec writes it as the component: catalogUse.py use {c['id'][len(CARD):]})")
    print("  fields:")
    for f in c["fields"]:
        extra = ", ".join(f"{k}={f[k]}" for k in ("enum", "const", "default", "items") if k in f)
        print(f"    {f['name']:26} {f['type']:8} {'required' if f['required'] else 'optional':8} {extra}")
    for fid in c["facts"]:
        print(f"  fact {fid}: {short(library.facts()[fid]['text'], 200)}")
    for uid in c["unknowns"]:
        print(f"  UNKNOWN {uid}: {short(library.unknowns()[uid]['text'], 200)}")


def use_pattern(name, p):
    print(f"# pattern {name}: {p.get('description', '')}")
    print(f"  start from it: {ENGINE} new NAME --pattern {name}")
    print("\n" + json.dumps(p, indent=2))


def find_library(text):
    """(kind, item) for a library id; kind:id restricts the search."""
    only, id_ = None, text
    head, _, rest = text.partition(":")
    if rest and head in KIND_PREFIX:
        only, id_ = KIND_PREFIX[head], rest
    if only in (None, "component") and id_ in library.components():
        return "component", library.components()[id_]
    if only in (None, "card"):
        if id_ in library.cards():
            return "card", library.cards()[id_]
        for c in library.cards().values():
            if id_ in c.get("aliases", []):
                return "card", c
    if only in (None, "pattern") and id_ in library.patterns():
        return "pattern", (id_, library.patterns()[id_])
    if only in (None, "fact") and id_ in library.facts():
        return "fact", library.facts()[id_]
    if only in (None, "unknown") and id_ in library.unknowns():
        return "unknown", library.unknowns()[id_]
    if only in (None, "rule"):
        for r in vm._data_init()["rules"]:
            if r["id"] == id_:
                return "rule", r
    return None, None


def cmd_use(a):
    text = a.what
    cat = catalog()
    only = None
    head, _, rest = text.partition(":")
    if rest and head in catalog_mod.KINDS:
        only, text = [head], rest
    entry = None
    if only is None and not (":" in text and text.split(":")[0] in KIND_PREFIX):
        for k in catalog_mod.KINDS:  # an exact key first
            entry = cat.get(k, text)
            if entry:
                break
    elif only:
        entry = cat.get(only[0], text)
    if a.what.startswith("entity:"):
        die(f"'entity:' was removed: a card's id starts with '{CARD}' (catalogUse.py use {CARD}{a.what[len('entity:'):]})")
    kind, item = (None, None) if entry else find_library(a.what)
    if item is None and entry is None and "." in text and not text.startswith(CARD) and find_library(CARD + text)[0] == "card":
        die(f"{text!r} is a card id without its prefix: card ids start with '{CARD}'. Use catalogUse.py use {CARD}{text}")
    if entry is None and item is None:
        entry, cands = cat.resolve(only or catalog_mod.KINDS, text)
        if entry:
            print(f"({text!r} matched by name: {entry['kind']} {entry['key']})")
        else:
            same = [e for e in cat.entries if e["kind"] in (only or catalog_mod.KINDS) and e["name"].lower() == text.lower()]
            if len(same) > 1:
                die(f"{a.what!r} is the name of {len(same)} things: " + "; ".join(f"{e['key']} ({e['kind']})" for e in same)
                    + ". Give the key: catalogUse.py use KEY")
            names = list(library.components()) + list(library.cards()) + list(library.patterns()) + list(library.facts()) + list(library.unknowns())
            close = [f"{c['key']} ({c['kind']})" for c in (cands or [])[:6]] + difflib.get_close_matches(text, names, 4)
            die(f"nothing named {a.what!r}." + (" Closest: " + "; ".join(close) + "." if close else "") + " Search by word: catalogUse.py find WORD | search WORD")
    if a.json:
        return out({"kind": entry["kind"], "item": entry, **({"sides": sides_of(entry["kind"], entry["key"])} if entry["kind"] in catalog_mod.UNIT_KINDS else {})} if entry
                   else {"kind": kind, "item": item})
    if entry:
        {"mount": use_mount, "airbase": use_airbase, "missile": use_missile, "pilot": use_missile, "armament": use_armament}.get(entry["kind"], use_unit)(entry)
        twins = [e for e in cat.entries if e is not entry and e["name"].lower() == text.lower()]
        if twins:
            print(f"\nALSO NAMED {text!r}: " + ", ".join(f"{e['key']} ({e['kind']})" for e in twins) + " (catalogUse.py use KEY for one of those)")
    elif kind == "component":
        use_component(item)
    elif kind == "card":
        use_card(item)
    elif kind == "pattern":
        use_pattern(*item)
    elif kind == "fact":
        print(f"# fact {item['id']} [{item['status']}]\n  {item['text']}")
    elif kind == "unknown":
        print(f"# UNKNOWN {item['id']}\n  {item['text']}")
    else:
        print(f"# rule {item['id']} [{item.get('level', 'error')}]\n  {item['description']}\n  explain: python tools/verification.py --explain {item['id']}")


# ---- guide, where, can ----------------------------------------------------------------------------------------------------------------------
def cmd_guide(a):
    comps = library.components()
    if a.json:
        return out({cid: {"summary": c["summary"], "status": c["status"], "example": fragment_of(cid)} for cid, c in comps.items()})
    print("MISSION VOCABULARY. A mission is a spec built up with missionEngine.py: new NAME, then add/set, then build NAME.")
    print("Look any key up with: catalogUse.py use KEY  (it prints the exact add command).\n")
    for title, prefix in (("Unit kinds (add NAME units ...)", "unit."), ("Groups (add NAME units ...)", "group."), ("Triggers (the 'when' of an event)", "trigger."), ("Actions (the 'do' list of an event)", "action.")):
        print(title)
        for cid, c in comps.items():
            if cid.startswith(prefix):
                print(f"  {cid:20} [{c['status']:10}] {short(c['summary'], 80)}")
                print(f"      e.g. {json.dumps(fragment_of(cid), separators=(',', ':'))}")
        print()
    print("Shell: player (set NAME player ...), settings (set NAME settings ...), airbase.native / airbase.custom (add NAME airbases ...)")
    print("Events: {\"id\", \"when\": {trigger}, \"do\": [actions], \"after\": id, \"dormant\": true, \"hidden\": true, \"for\": faction}; a group id in an event's unit list means every member. Patterns to start from: " + ", ".join(library.patterns()))
    print("Positions: {x,z} | 'Hj80' | {unit: id, range, bearing} | {airbase: name, range, bearing} | {auto: 'land'|'water', near: {x,z}}")


def point_of(mp, words):
    """(x, z) from ["X", "Z"], ["GRID"] or a place name (several words allowed); exits with suggestions when nothing matches."""
    if len(words) == 2:
        try:
            return float(words[0]), float(words[1])
        except ValueError:
            pass
    text = " ".join(words)
    try:
        return grid.decode(text, mp)
    except (ValueError, KeyError):
        pass
    try:
        p = places.find(mp, text)
        return float(p["centre"][0]), float(p["centre"][1])
    except places.PlaceNotFound as e:
        die(str(e))


def cmd_where(a):
    mp = a.map
    a.x, a.z = point_of(mp, a.point)
    h = terrain.height_at(mp, a.x, a.z)
    print(f"({a.x:g}, {a.z:g}) on {mp}: grid {grid.encode(a.x, a.z, mp) if vm.in_grid(mp, a.x, a.z) else 'outside the grid'}")
    print(f"  ground height: {h if h is None else round(h, 1)} m;  in terrain data: {terrain.in_bounds(mp, a.x, a.z)}")
    if h is not None:
        print(f"  open water (300 m clear): {terrain.is_open_water(mp, a.x, a.z, 300.0)};  flat land: {terrain.is_flat_land(mp, a.x, a.z)};  distance to land: {terrain.distance_to_land(mp, a.x, a.z)}")
        if terrain.has_water_layer(mp):
            surf, near = terrain.inland_water_at(mp, a.x, a.z), terrain.distance_to_water(mp, a.x, a.z, max_r=1000.0)
            print("  water above sea level: " + (f"here, surface {surf:g} m (vehicles, buildings and route points are refused)" if surf is not None
                  else f"none here; nearest water {near:g} m away" if near is not None else "none within 1 km"))
        if not terrain.is_flat_land(mp, a.x, a.z):
            near = terrain.nearest_flat_land(mp, a.x, a.z)
            print(f"  not flat land: {terrain.why_not_flat(mp, a.x, a.z) or 'no reason found'}"
                  + (f"; nearest flat land ({near[0]}, {near[1]}), {near[2]} m away" if near else "; no flat land within 6 km"))
    rows = places.where(mp, a.x, a.z)
    if rows:
        print("  places: " + "; ".join(f"{rel} {p['name']} ({p['kind']}{'' if p['source'] == 'game' else ', our label'}{f', {d} m' if rel == 'near' else ''})"
                                     for p, rel, d in rows))
    road = min(((math.hypot(x - a.x, z - a.z), x, z) for x, z, _ in places.road_points(mp, bridges=True)), default=None)
    if road and road[0] <= 2000:
        print(f"  nearest road: {road[0]:.0f} m away at ({road[1]}, {road[2]})")


def place_row(mp, p, d=None):
    tag = "game" if p["source"] == "game" else "label"
    where_ = f"({p['centre'][0]}, {p['centre'][1]}) {grid.encode(*p['centre'], mp) if vm.in_grid(mp, *p['centre']) else ''}"
    size = f", {p['area_km2']:g} km2" if "area_km2" in p else f", {p['length_km']:g} km" if "length_km" in p else f", radius {p['radius_m']} m" if "radius_m" in p else ""
    al = f" (also {', '.join(p['aliases'])})" if p.get("aliases") else ""
    return f"  [{tag:<5}] {p['kind']:<12} {p['name']}{al}: {where_}{size}" + (f"; {d} m away" if d is not None else "")


def cmd_places(a):
    mp = a.map
    if a.near:
        x, z = point_of(mp, a.near)
        rows = places.nearby(mp, x, z, km=a.km, kind=a.kind)
    else:
        rows = [(p, None) for p in places.all_places(mp) if not a.kind or p["kind"] == a.kind]
    if a.source:
        rows = [(p, d) for p, d in rows if (p["source"] == "game") == (a.source == "game")]
    if a.json:
        return out([{k: v for k, v in p.items() if k != "polygons"} | ({"distance_m": d} if d is not None else {}) for p, d in rows])
    kinds = sorted({p["kind"] for p in places.all_places(mp)})
    if a.kind and a.kind not in kinds:
        die(f"unknown kind {a.kind!r}; kinds: {', '.join(kinds)}")
    print(f"{maps.display_name(mp)}: {len(rows)} places ([game] = the game's own name; [label] = our descriptive label, not a name the game uses)")
    for p, d in rows:
        print(place_row(mp, p, d))
    print("Use a place in a spec: at: {place: NAME} (its centre), {place: NAME, auto: land|water|road|town} (a site inside it), {from: NAME, bearing, km}")


def cmd_map(a):
    import overview
    print(overview.text(a.map, a.width))


def cmd_threats(a):
    """The units of a spec whose weapons reach a point at an altitude: 3-D distance within the weapon's range, the altitude above the ground within its target altitude
    band, and a line of sight over the ground grid for weapons that need one. With --radius, any point of that circle at that altitude counts."""
    from nomlib.compile import SpecError, compile_spec
    try:
        spec = json.load(sys.stdin if a.spec == "-" else open(a.spec, encoding="utf-8"))
    except (OSError, ValueError) as ex:
        die(f"threats: cannot read the spec {a.spec}: {ex}")
    if isinstance(spec, dict):
        spec.setdefault("name", "threats")   # build takes the name from the command line, so a spec file may have none
    try:
        mission = compile_spec(spec)["mission"]
    except SpecError as ex:
        die("threats: the spec does not build:\n  " + "\n  ".join(ex.problems[:8]))
    mp = vm.map_name_of(mission)
    ground = terrain.height_at(mp, a.x, a.z)
    if ground is None:
        die(f"threats: ({a.x:g}, {a.z:g}) is outside the {mp} terrain data")
    ground = max(ground, 0.0)
    y = a.alt if a.asl else ground + a.alt
    agl = y - ground
    rows, skipped = [], 0
    us = analysis.units(mission)
    blind = analysis.blind_launchers(us)
    for u in us:
        if u["list"] == "aircraft":
            skipped += 1
            continue
        if a.faction and u["faction"] != a.faction:
            continue
        flat = math.hypot(u["x"] - a.x, u["z"] - a.z)
        near = max(0.0, flat - a.radius)
        pt = (u["x"] + (a.x - u["x"]) * (1 - near / flat) if flat else a.x, y, u["z"] + (a.z - u["z"]) * (1 - near / flat) if flat else a.z)   # the circle's point nearest the unit
        d = math.hypot(near, y - u["y"])
        for w in u["info"]["weapons"]:
            if w["range_m"] <= 0 or not (w["min_range_m"] <= d <= w["range_m"]) or not (w["alt_m"][0] <= agl <= w["alt_m"][1]):
                continue
            los = analysis.line_of_sight(mp, (u["x"], u["y"] + 3.0, u["z"]), pt) if w["los"] else None
            rows.append({"unit": u["id"], "type": u["type"], "faction": u["faction"] or "Neutral", "weapon": w["name"], "category": w["category"], "distance_m": round(d),
                         "range_m": [w["min_range_m"], w["range_m"]], "target_altitude_m": list(w["alt_m"]), "target_max_speed_ms": w["max_target_speed"],
                         "anti_air": w["anti_air"], "line_of_sight": los, "no_radar": u["id"] in blind})
    rows.sort(key=lambda r: (r["line_of_sight"] is False, -r["anti_air"], r["distance_m"]))
    if a.json:
        return out({"map": mp, "x": a.x, "z": a.z, "ground_m": round(ground, 1), "alt_m": round(y, 1), "agl_m": round(agl, 1), "radius_m": a.radius, "reach": rows, "aircraft_not_counted": skipped})
    where = f"({a.x:g}, {a.z:g})" + (f" and {a.radius:g} m around" if a.radius else "")
    print(f"{mp} {where}: ground {ground:.0f} m, the point {y:.0f} m above sea level ({agl:.0f} m above the ground)")
    if not rows:
        print("  no unit of the spec has a weapon that reaches it")
    for r in rows:
        sight = "" if r["line_of_sight"] is None else (" line of sight" if r["line_of_sight"] else " NO line of sight over the ground grid")
        speed = f", targets up to {r['target_max_speed_ms']:,.0f} m/s" if r["target_max_speed_ms"] < 100000 else ""
        print(f"  {r['unit']:28} {r['faction']:8} {r['weapon']:22} {r['distance_m'] / 1000:5.1f} km of {r['range_m'][0] / 1000:g}-{r['range_m'][1] / 1000:g} km, "
              f"altitude band {r['target_altitude_m'][0]:,.0f}-{r['target_altitude_m'][1]:,.0f} m{speed};{sight}" + ("; NO RADAR truck within 275 m: such a launcher never fired in play" if r["no_radar"] else ""))
    print(f"  every unit of the spec counts from the start, also one an event spawns later; aircraft ({skipped}) are not counted: they move")


REMOVED_COMMANDS = {"show": "use", "unit": "use", "mount": "use", "airbase": "use", "overview": "map"}


def cmd_can(a):
    if a.map is None:
        e = catalog().get("airbase", a.airbase)
        if e is None:
            hit, _ = catalog().resolve(["airbase"], a.airbase)
            e = hit
        if e is None:
            die(f"no airbase named {a.airbase!r}: catalogUse.py list airbases")
        a.airbase, a.map = e["key"], e["use"]["map"]
    try:
        res = capability.airbase_capabilities(a.map, a.airbase, a.type)
    except ValueError as e:
        die(str(e))
    if a.json:
        return out({"map": a.map, "airbase": a.airbase, "type": a.type, "capabilities": res})
    e = catalog().get("airbase", a.airbase)
    shown = f"{e['name']} ({a.airbase})" if e and e["name"] != a.airbase else a.airbase
    print(f"{a.type} at {shown} on {a.map}:")
    for k, v in res.items():
        print(f"  {k:17} {v['answer']:8} {v['basis']}  [{v['evidence']}]")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="catalogUse", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def filters(s):
        s.add_argument("--kind", action="append", help="aircraft, vehicle, ship, container, building, scenery, missile, pilot, mount, armament, airbase (also units, weapons)")
        s.add_argument("--tag", action="append", default=[], help="require this keyword (repeat for several)")
        s.add_argument("--category", help="the class shown for a thing: a unit's game class ('MBT', 'R_SAM') or a weapon's form ('Glide bomb') (list categories)")
        s.add_argument("--type", dest="prop_type", help="a unit's game class enum: 'MBT', 'IR_SAM', 'DDG' (list types)")
        s.add_argument("--spec", dest="prop_spec", help="a weapon's game seeker class: 'IRSeeker', 'ARHSeeker' (list specs)")
        s.add_argument("--where", action="append", default=[], metavar="P=V", help="a property test: armor_tier>=6, 'cost_musd<10', 'rank>=4', 'event_content=true' (repeat to combine)")
        s.add_argument("--json", action="store_true")

    s = sp.add_parser("find", help="search units, mounts and airbases"); s.add_argument("terms", nargs="*"); filters(s); s.add_argument("--limit", type=int, help="results to print (default 30; 0 = all)"); s.set_defaults(f=cmd_find)
    s = sp.add_parser("list", help="list a kind of thing"); s.add_argument("what"); filters(s); s.set_defaults(f=cmd_list)
    s = sp.add_parser("use", help="everything about one thing and how to add it"); s.add_argument("what"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_use)
    s = sp.add_parser("search", help="search everything"); s.add_argument("text"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_search)
    s = sp.add_parser("guide", help="the whole vocabulary with examples"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_guide)
    s = sp.add_parser("where", help="a position"); s.add_argument("point", nargs="+", help="X Z, a grid reference or a place name"); s.add_argument("--map", required=True, type=maps.resolve, help="the map (Heartland, Ignus, Inverno or a key)"); s.set_defaults(f=cmd_where)
    s = sp.add_parser("map", help="the map in text with an ASCII map"); s.add_argument("map", type=maps.resolve); s.add_argument("--width", type=int, help="ASCII map columns (default 72 or 80)"); s.set_defaults(f=cmd_map)
    s = sp.add_parser("places", help="the map's named places and regions"); s.add_argument("map", type=maps.resolve); s.add_argument("--kind")
    s.add_argument("--near", nargs="+", metavar="X Z | GRID | PLACE"); s.add_argument("--km", type=float, default=10.0); s.add_argument("--source", choices=("game", "label"))
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_places)
    s = sp.add_parser("threats", help="what in a spec can reach a point at an altitude"); s.add_argument("x", type=float); s.add_argument("z", type=float); s.add_argument("alt", type=float, help="metres above the ground (above sea level with --asl)")
    s.add_argument("--spec", required=True, help="a spec file (or - for stdin); its map is used"); s.add_argument("--asl", action="store_true"); s.add_argument("--radius", type=float, default=0.0, help="an area: any point within this many metres")
    s.add_argument("--faction", help="only units of this faction (Boscali, Primeva)"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_threats)
    s = sp.add_parser("can", help="what an aircraft type can do at an airbase"); s.add_argument("airbase"); s.add_argument("type"); s.add_argument("--map", type=maps.resolve, help="the airbase's map (default: the map the airbase is on)"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_can)
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in REMOVED_COMMANDS:
        die(f"'{argv[0]}' was removed: use catalogUse.py {REMOVED_COMMANDS[argv[0]]}")
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    import sessionlog  # noqa: E402
    sys.exit(sessionlog.run(main, "catalogUse"))
