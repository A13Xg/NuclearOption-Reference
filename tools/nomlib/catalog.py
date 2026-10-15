"""The catalog: every unit, weapon mount and native airbase of the game with the facts the game's own files give, searchable by word and by property.

build()          -> the catalog document (catalog/catalog.json), made from the game-file extractions in candidates/ (keys, names, descriptions, class enums and codes, speed, rank, stats,
                    stations, seekers, what a vehicle, ship or building shoots), the evidence rows in candidates/catalog-evidence.json (which classes, types, subtypes and specs the game's files support), the wiki research in
                    candidates/catalog-research.json (unit classes, weapon types and subtypes) and the keyword vocabulary candidates/catalog-rules.json.
                    tools/build_catalog.py writes it. A property that applies but has no value is UNK; a value the game's files do not support ends with -UNV (the wiki says it).
spec_of(doc)     -> the supplement catalog/catalog-spec.json: every property with its meaning and, for the properties whose values are shared by many things (rank, category, type,
                    spec, guidance, subtype, seeker, game_type, game_code, status, armor tier ...), every value that occurs and how many things have it.
Catalog(path)    -> load catalog/catalog.json: find(), get(), resolve(), tags(), kinds(), values().

The file is grouped by section: aircraft, groundVehicles, ships, buildings, containers, scenery, weapons (every weapon mount and munition) and airbases. Inside a section each thing is an object
named by its key (the value a mission uses), and its fields are properties of that object (catalog-spec.json lists them). Faction is left out on purpose. The words of type, spec, game_type,
game_code and seeker are searched like keywords, the words of summary like the description, and find() filters on type, spec and any property (--where).
Catalog loads the sections back into one flat list of entries (kind, key, id and group added) so that the callers do not depend on the layout.

Searching: every word of the query must match (a keyword, a word of the name or key, or a word of the description); an alias such as 'airplane' or 'chopper'
stands for its keyword. Results are ranked: keyword 10, name or key word 8, part of a name or key 4, description word 2; the last two are used only when nothing matches by keyword or name.
"""
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import maps  # noqa: E402  the one place that knows the maps' names

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = os.path.join("catalog", "catalog.json")
SPEC_FILE = os.path.join("catalog", "catalog-spec.json")
RULES = os.path.join("catalog", "catalog-rules.json")
RESEARCH = os.path.join("candidates", "catalog-research.json")
EVIDENCE = os.path.join("candidates", "catalog-evidence.json")
SEARCHED = ("type", "spec", "game_type", "game_code", "seeker")  # properties whose words count like keywords
UNK = "UNK"          # a property that applies to the thing but the data has no value for it
UNV = "-UNV"         # appended to a value the game's files do not support (the wiki says it)
UNVERIFIED = ("category", "type", "spec", "guidance", "subtype", "summary")
# the properties a kind carries (range_km only when the game gives the weapon a range)
HEAD = {"aircraft": ("cost_musd", "rank", "speed_kmh", "sight_range_km"), "vehicle": ("cost_musd", "armor_tier", "speed_kmh", "sight_range_km"),
        "ship": ("cost_musd", "airbase", "armor_tier", "speed_kmh", "sight_range_km"), "building": ("cost_musd", "armor_tier"), "container": ("cost_musd", "armor_tier"),
        "scenery": (), "mount": ("range_km",), "airbase": ()}
SECTIONS = {"aircraft": "aircraft", "vehicle": "groundVehicles", "ship": "ships", "building": "buildings", "container": "containers", "scenery": "scenery", "mount": "weapons", "airbase": "airbases"}
KIND_OF_SECTION = {v: k for k, v in SECTIONS.items()}
# what each property means (catalog-spec.json)
PROPERTY_DOC = {
    "name": "the game's display name",
    "category": "a unit's class or a weapon's type",
    "game_type": "the game's unit class enum: VehicleType, ShipType or BuildingType",
    "game_code": "the game's short class code of a unit, or an aircraft's designation",
    "type": "a small functional type, shared across the sections",
    "spec": "a weapon's seeker code, calibre or function",
    "guidance": "a weapon's guidance: the seeker class on its prefab, or the game's own text",
    "subtype": "what sets a weapon apart within its category (nuclear yield, cluster, penetrator ...)",
    "seeker": "the game's own seeker label of a guided weapon (what its encyclopedia shows)",
    "cost_musd": "cost in millions, from the game's files",
    "rank": "the rank the player needs to fly the aircraft (the game's rankRequired)",
    "armor_tier": "the game's armorTier number of the unit",
    "speed_kmh": "top speed in km/h (the figure the game's encyclopedia shows)",
    "sight_range_km": "how far the unit sees, from the game's files",
    "airbase": "a ship registers as an airbase of its faction when it spawns (the game's Airbase component)",
    "range_km": "a weapon's [min, max] range from the game's target limits (a radar's maximum from its parameters); absent when the game gives none",
    "status": "Disabled and/or Event where the game's files say so",
    "summary": "the game's own description of the thing (its encyclopedia text)",
    "description": "a generated line with the numbers",
    "keywords": "search keywords (candidates/catalog-rules.json)",
    "stats": "the numbers read from the game's files",
    "flags": "disabled and event_content",
    "reference": "values only the community wiki gives (not the game's files)",
    "use": "how a mission names the thing",
}
KINDS = ["aircraft", "vehicle", "ship", "container", "building", "scenery", "mount", "airbase"]
UNIT_KINDS = KINDS[:6]
REGISTRY = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "container": "containers", "building": "buildings", "scenery": "scenery"}
SPEC_KIND = {"aircraft": "aircraft", "vehicle": "vehicle", "ship": "ship", "container": "container", "building": "building", "scenery": "scenery"}
MISSION_LIST = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "container": "containers", "building": "buildings", "scenery": "scenery"}
RESEARCH_KEY = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "building": "buildings", "container": "containers"}
WEAPON_TYPES = ["A2A Missile", "A2G Missile", "Guided Rocket", "Anti-Radiation Missile", "Anti-Ship Missile", "Cruise Missile", "Ballistic Missile", "Bomb", "Glide Bomb", "Gun", "EW/Other", "Cargo/Utility"]
STRONG = 5  # a score from a keyword (10) or a word of the name or key (8); part of a word (4) counts only when nothing matches better
# words of a class name that are not keywords of the thing: 'Aircraft Carrier' is a ship, 'Anti-Aircraft Gun' a vehicle
CLASS_STOP = {"aircraft", "air", "anti", "self", "propelled", "class", "and", "the", "other", "unit"}
WORD = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


def _load(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return json.load(f)


def _num(x, nd=3):
    return None if x is None else round(float(x), nd)


def words(text):
    """Lower-case words of a string, also split on - _ . and between letters and digits ('Fighter1' gives fighter1, fighter)."""
    out = set()
    for w in WORD.findall(str(text).lower()):
        out.add(w)
        for part in re.split(r"[-_.]", w):
            if part:
                out.add(part)
                out.update(p for p in re.findall(r"[a-z]+|[0-9]+", part) if len(p) > 1 or p.isdigit())
    return out


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def family(name):
    """A mount's weapon family: its display name without the count ('x4') and the round count ('(500 rounds)'). 'GPO-N (1.5kt)' stays whole."""
    return re.sub(r"\s*\(\d+ rounds?\)", "", re.sub(r"\s+x\d+$", "", name)).strip()


def _map_words(key):
    """The words a map is known by: its key, display name and aliases (tools/maps.py reads world/maps.json)."""
    spellings = [s for s, k in maps._data()["names"].items() if k == key]
    return sorted({w for s in spellings for w in s.split()} | {key.lower()})


def _km(m):
    return f"{m / 1000:g}"


def _apply_rules(rules, kind, key, name):
    """Tags, and the category of a thing the research has no class for, from the name rules; a rule matches the key, the display name or both together."""
    tags, says = [], None
    for r in rules["name_rules"]:
        if kind in r["kinds"] and any(re.search(r["match"], s, re.I) for s in (key, name, f"{key} {name}")):
            tags += r["tags"]
            says = says or r.get("says")
    return tags, says


def derive_category(info, mf, key, name):
    """The weapon type read from the game's own flags and role scores (no research): one of WEAPON_TYPES."""
    flags = (info or {}).get("flags", {})
    roles = (info or {}).get("roles", {})
    anti_air, anti_surf, anti_rad = (roles.get("antiAir") or 0), (roles.get("antiSurface") or 0), (roles.get("antiRadar") or 0)
    if info is None:
        return "Cargo/Utility" if (mf or {}).get("tail_hook") else "EW/Other"
    if flags.get("jammer") or (mf or {}).get("radar") or (mf or {}).get("countermeasure"):
        return "EW/Other"
    if flags.get("troops") or flags.get("cargo") or flags.get("sling"):
        return "Cargo/Utility"
    if flags.get("glide_bomb"):
        return "Glide Bomb"
    if flags.get("bomb"):
        return "Bomb"
    if flags.get("laser_guided"):
        return "Guided Rocket"
    if flags.get("missile"):
        if key.startswith("AShM"):
            return "Anti-Ship Missile"
        if key.startswith("CruiseMissile"):
            return "Cruise Missile"
        if "Ballistic" in key:
            return "Ballistic Missile"
        if anti_rad >= 0.5:
            return "Anti-Radiation Missile"
        if anti_air >= 0.5 and anti_surf < 0.5:
            return "A2A Missile"
        return "A2G Missile"
    if flags.get("gun"):
        return "Gun"
    return "EW/Other"


def _cond_ok(ctx, cond):
    """True when every condition of an evidence row holds for the thing's context: a plain value must equal, a list is any-of, {'regex': ...} must match; a dotted name reaches into a dict."""
    for k, want in cond.items():
        have = ctx
        for part in k.split("."):
            have = have.get(part) if isinstance(have, dict) else None
        if isinstance(want, dict) and "regex" in want:
            ok = isinstance(have, str) and re.search(want["regex"], have) is not None
        elif isinstance(want, list):
            ok = have in want
        else:
            ok = have == want
        if not ok:
            return False
    return True


def evidence_rows(evid, ctx):
    """The rows of candidates/catalog-evidence.json that apply to a thing."""
    return [r for r in evid["rows"] if _cond_ok(ctx, r["when"])]


def _placeholder(text):
    return not text or not text.strip().strip("?")


def _mount_entry(rules, research, evid, m, cand, usable_on):
    key, name = m["key"], m["display_name"]
    info = (cand or {}).get("info")
    mf = (cand or {}).get("mount_flags") or {}
    flags = (info or {}).get("flags", {})
    tgt = (info or {}).get("target", {})
    roles = (info or {}).get("roles", {})
    num = (info or {}).get("numbers", {})
    fam = family(name)
    rs = research["weapons"].get(fam)
    derived = derive_category(info, mf, key, name)
    category = rs["type"] if rs else derived
    guidance = ""  # only the seeker on the weapon's prefab or the game's own text gives a guidance; an absent seeker is not "unguided"
    subtype = (rs or {}).get("subtype", "")
    seekers = (cand or {}).get("seekers") or []
    sk = evid["seekers"].get(seekers[0]) if seekers else None
    ctx = {"kind": "mount", "key": key, "family": fam, "flags": flags, "mount_flags": mf, "seekers": seekers, "description": (info or {}).get("description")}
    rows = evidence_rows(evid, ctx)
    if sk and not any("guidance" in r.get("verify", {}) for r in rows):
        guidance = sk["guidance"]  # the seeker on the weapon's prefab is the game's own answer
    for r in rows:
        subtype = r.get("set", {}).get("subtype", subtype)
        guidance = r.get("set", {}).get("guidance", guidance)
    tags = list(rules["kind_tags"]["mount"]) + [slug(category)]
    for r in rules["mount_key_rules"]:
        if re.search(r["match"], key):
            tags += r["tags"]
    if guidance and not guidance.startswith("None"):
        tags += [slug(guidance.split(" (")[0])]
    tags += [w for w in words(subtype) if len(w) > 2 and not w.isdigit()]
    stats = {"ammo": (cand or {}).get("ammo"), "mass": _num((cand or {}).get("mass")), "empty_cost": _num((cand or {}).get("empty_cost"))}
    for flag, tag in (("missile", "missile"), ("bomb", "bomb"), ("glide_bomb", "glide-bomb"), ("gun", "gun"), ("laser_guided", "laser-guided"), ("boresight", "boresight"),
                      ("over_horizon", "over-the-horizon"), ("nuclear", "nuclear"), ("strategic", "strategic"), ("energy", "energy"), ("troops", "troops"), ("cargo", "cargo"), ("sling", "sling")):
        if flags.get(flag):
            tags.append(tag)
    if flags.get("glide_bomb"):
        tags.append("bomb")
    if flags.get("jammer"):
        tags += ["jammer", "electronic-warfare"]
    if flags.get("rearm_ground") or flags.get("rearm_ship"):
        tags.append("supply")
    for flag, tag in (("turret", "turret"), ("missile_bay", "internal-bay"), ("radar", "radar"), ("tail_hook", "tail-hook"), ("sling_hook", "sling"), ("countermeasure", "countermeasure")):
        if mf.get(flag):
            tags.append(tag)
    if mf.get("countermeasure"):
        tags.append("electronic-warfare")
    if "laser" in name.lower() and category == "EW/Other":
        tags += ["laser", "energy"]
    if category == "Anti-Radiation Missile":
        tags.append("anti-radiation")
    role_words = []
    top = max([v or 0 for v in roles.values()] or [0])
    for k, tag, word in (("antiAir", "anti-air", "air targets"), ("antiSurface", "anti-surface", "surface targets"), ("antiRadar", "radar-role", "radar emitters"), ("antiMissile", "anti-missile", "incoming missiles")):
        if (roles.get(k) or 0) >= 0.5 and (roles.get(k) or 0) >= 0.8 * top:
            tags.append(tag)
            role_words.append(word)
    parts = [category + (f" ({subtype})" if subtype else "") + "."]
    if guidance:
        parts.append(f"Guidance: {guidance}.")
    mx = tgt.get("maxRange") or 0
    rr = (cand or {}).get("radar_range_m")
    if rr and not (info and mx > 0):
        stats["range_m"] = [0.0, _num(rr)]  # a radar has only a maximum range in its parameters
        parts.append(f"Range 0-{_km(rr)} km.")
        if rr >= 60000:
            tags.append("long-range")
    if info and mx > 0 and category != "Cargo/Utility":
        parts.append(f"Range {_km(tgt.get('minRange') or 0)}-{_km(mx)} km.")
        if mx >= 60000:
            tags.append("long-range")
        stats["range_m"] = [_num(tgt.get("minRange")), _num(mx)]
        stats["target_altitude_m"] = [_num(tgt.get("minAltitude")), _num(tgt.get("maxAltitude"))]
        if 0 < (tgt.get("maxAltitude") or 0) <= 10000:
            parts.append(f"Targets below {tgt['maxAltitude']:g} m.")
    if role_words and category not in ("Cargo/Utility", "EW/Other"):
        parts.append("Best against " + ", ".join(role_words) + ".")
    pierce, blast = num.get("pierce_damage") or 0, num.get("blast_damage") or 0
    if info and (pierce > 1 or blast > 1) and category not in ("Cargo/Utility", "EW/Other"):
        parts.append(f"Pierce {pierce:g}, blast {blast:g}.")
    if (stats["ammo"] or 0) > 1 and category != "Cargo/Utility":
        parts.append(f"Rounds: {stats['ammo']}.")
    if info:
        stats["roles"] = {k: _num(v, 2) for k, v in roles.items()}
        stats["pierce_damage"], stats["blast_damage"] = _num(pierce), _num(blast)
        stats["pk"] = _num(num.get("pk"))
        stats["cost_per_round"] = _num(num.get("cost_per_round"), 4)
        stats["needs_ir_signature"] = (tgt.get("minIR") or 0) > 0
        stats["needs_radar_signature"] = (tgt.get("minRadar") or 0) > 0
    if m.get("disabled"):
        tags.append("disabled")
        parts.append("Disabled in the game: the compiler refuses it.")
    if m.get("requires_event_content"):
        tags.append("event-content")
        parts.append("Needs event content.")
    carried = sorted({(a, st) for a, st, _ in usable_on})
    reference = {"family": fam}
    if rs:
        for k in ("also", "note"):
            if rs.get(k) is not None:
                reference[k] = rs[k]
    if rs is None or derived != category:
        reference["derived_category"] = derived
    return {"id": f"mount:{key}", "kind": "mount", "key": key, "name": name, "group": "weapon-mounts", "category": category, "guidance": guidance, "subtype": subtype,
            "keywords": sorted(set(tags)), "description": f"{name}: " + " ".join(parts), "stats": {k: v for k, v in stats.items() if v is not None},
            "flags": {"disabled": bool(m.get("disabled")), "event_content": bool(m.get("requires_event_content"))}, "reference": reference,
            "seeker": sk["label"] if sk else None, "_ctx": {**ctx, "seeker": sk}, "_cat_ok": rs is None or derived == category, "_game_desc": (info or {}).get("description"),
            "use": {"mission_field": "aircraft[].savedLoadout.Selected[].Key", "spec": "a key on a station of the aircraft's loadout list (one key per station), or a loadout preset",
                    "lookup": f"python tools/catalogUse.py use {key}", "carried_by": sorted({a for a, _ in carried}), "stations": [{"aircraft": a, "station": st} for a, st in carried]}}


def _unit_reference(rs):
    return {k: v for k, v in (rs or {}).items() if k not in ("class", "faction") and v is not None and v != []}


def clean(v):
    """A property without its marker: 'Tank-UNV' is 'Tank', 'UNK' is None."""
    if isinstance(v, str):
        if v == UNK:
            return None
        if v.endswith(UNV):
            return v[: -len(UNV)]
    return v


def _mark(v, unverified=False):
    """UNK for no value, the value with -UNV appended when it is not verified, else the value."""
    if v is None or v == "":
        return UNK
    return f"{v}{UNV}" if unverified else v


def _finish(e, evid):
    """Decide the thing's final type, spec and summary, and which of its properties the game's files do not support (e['_unv']). A value is supported when an evidence row in
    candidates/catalog-evidence.json says so (the game's class and description, its flags, the seeker class on a weapon's prefab), or, for a weapon's category, the game's flags agree."""
    ctx = e["_ctx"]
    rows = evidence_rows(evid, ctx)
    ver, setv = {}, {}
    for r in rows:
        for p, v in r.get("verify", {}).items():
            ver.setdefault(p, []).append(v)
        setv.update(r.get("set", {}))
    sk = ctx.get("seeker")
    unv = set()
    cat = e["category"]
    cat_ok = bool(e.get("_cat_ok")) or cat in ver.get("category", ())
    if not cat_ok:
        unv.add("category")
    paired = [r["verify"]["type"] for r in rows if r.get("verify", {}).get("category") == cat and r["verify"].get("type")]  # the type of the row that supports this category
    typ = setv.get("type") or (paired[0] if paired else ver["type"][0] if ver.get("type") else cat)
    if not (typ in ver.get("type", ()) or typ == setv.get("type") or (typ == cat and cat_ok)):
        unv.add("type")
    spec = None
    if e["kind"] == "mount":
        if e.get("guidance") and not ((sk is not None and e["guidance"] == sk["guidance"]) or e["guidance"] in ver.get("guidance", ())):
            unv.add("guidance")
        if e.get("subtype") and e["subtype"] not in ver.get("subtype", ()):
            unv.add("subtype")
        calibre = re.match(r"^(\d+(?:\.\d+)?)\s?mm", ctx.get("family") or "")
        if sk is not None and not ver.get("spec"):
            spec = sk["spec"]
        elif cat == "Gun" and calibre:
            spec = f"{calibre.group(1)} mm"  # the calibre is in the game's mount name
        elif ver.get("spec"):
            spec = ver["spec"][0]
    summary, game_text = None, e.get("_game_desc")
    if "summary" in setv:
        summary = setv["summary"]
    elif not _placeholder(game_text):
        summary = game_text
    e["_final"] = {"type": typ, "spec": spec, "summary": summary}
    e["_unv"] = unv


def _shape(e):
    """The entry as the object that sits under its key in its section (the in-memory entry keeps kind, key, id and group; they are rebuilt on load). A property that applies to the kind
    but has no value is UNK; a value the game's files do not support is marked -UNV; a weapon's range is left out when the game gives it none."""
    st, kind, unv, fin = e["stats"], e["kind"], set(e["_unv"]), e["_final"]
    o = {"name": e["name"], "category": _mark(e["category"], "category" in unv), "type": _mark(fin["type"], "type" in unv)}
    game = e.get("_game") or {}
    for k in ("game_type", "game_code"):
        if game.get(k):
            o[k] = game[k]
    if kind == "mount":
        o["spec"] = _mark(fin["spec"], "spec" in unv)
        for k in ("guidance", "subtype"):
            if e.get(k):
                o[k] = _mark(e[k], k in unv)
        if e.get("seeker"):
            o["seeker"] = e["seeker"]
    values = {"cost_musd": st.get("cost"), "rank": st.get("rank_required"), "speed_kmh": st.get("top_speed_kmh"), "armor_tier": st.get("armor_tier"),
              "sight_range_km": None if st.get("sight_range_m") is None else round(st["sight_range_m"] / 1000, 3), "airbase": "airbase" in e["keywords"],
              "range_km": [round(x / 1000, 4) for x in st["range_m"]] if st.get("range_m") else None}
    for k in HEAD[kind]:
        if k == "range_km" and values[k] is None:
            continue
        o[k] = values[k] if k == "airbase" else _mark(values[k])
    status = ", ".join(w for f, w in (("disabled", "Disabled"), ("event_content", "Event")) if e["flags"].get(f))
    if status:
        o["status"] = status
    o["summary"] = _mark(fin["summary"])
    o.update(description=e["description"], keywords=e["keywords"], stats=e["stats"], flags=e["flags"], reference=e["reference"], use=e["use"])
    return o


# the properties whose values are shared by many things; catalog-spec.json lists every value that occurs, with counts
SHARED = ("category", "type", "spec", "guidance", "subtype", "seeker", "game_type", "game_code", "status", "rank", "armor_tier", "airbase")
LIST_VOCAB = (("keywords",), ("stats", "services"), ("stats", "weapon_categories"))
OPERATORS = ("<=", ">=", "!=", "=", "<", ">")


def _count(c, v):
    c[v] = c.get(v, 0) + 1


def _value_key(v):
    """A property value as the text it is counted under: True is 'true', 3.0 is '3', 'Tank-UNV' is 'Tank'."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(clean(v))


def spec_of(doc):
    """The supplement to the catalog: every property with what it means and, for the properties whose values are shared by many things (rank, category, type, spec, guidance, subtype,
    seeker, game_type, game_code, status, armor tier, airbase), every value that occurs, in which sections and how many things have it, and how many carry it unverified (-UNV) or have
    none (UNK). Only values that occur are listed. Derived from the document, so it cannot disagree with it; tools/build_catalog.py writes it to catalog/catalog-spec.json."""
    sections, present, shared = {}, {}, {}
    for section in SECTIONS.values():
        things = doc.get(section, {})
        count = {}
        for o in things.values():
            for k, v in o.items():
                count[k] = count.get(k, 0) + 1
                present[k] = present.get(k, 0) + 1
                if k in SHARED:
                    sh = shared.setdefault(k, {"applies_to": {}, "values": {}, "unverified": {}, "UNK": 0})
                    sh["applies_to"][section] = sh["applies_to"].get(section, 0) + 1
                    if v == UNK:
                        sh["UNK"] += 1
                    else:
                        _count(sh["values"], _value_key(v))
                        if isinstance(v, str) and v.endswith(UNV):
                            _count(sh["unverified"], _value_key(v))
        vocab = {}
        for path in LIST_VOCAB:
            c = {}
            for o in things.values():
                v = o
                for step in path:
                    v = v.get(step, []) if isinstance(v, dict) else []
                for x in v or []:
                    _count(c, x)
            if c:
                vocab[".".join(path)] = dict(sorted(c.items(), key=lambda x: (-x[1], x[0])))
        sections[section] = {"kind": KIND_OF_SECTION[section], "count": len(things), "properties": count, "vocabulary": vocab}
    props = {}
    for k in sorted(present, key=lambda k: list(PROPERTY_DOC).index(k)):  # a property without a PROPERTY_DOC entry fails here: every property must be explained
        d = {"meaning": PROPERTY_DOC[k], "in": present[k], "scope": "shared" if k in shared else "per thing"}
        if k in shared:
            sh = shared[k]
            numeric = bool(sh["values"]) and all(v.lstrip("-").replace(".", "", 1).isdigit() for v in sh["values"])
            d["applies_to"] = sh["applies_to"]
            d["values"] = dict(sorted(sh["values"].items(), key=lambda x: float(x[0])) if numeric else sorted(sh["values"].items(), key=lambda x: (-x[1], x[0])))
            if numeric:
                d["range"] = [float(next(iter(d["values"]))), float(list(d["values"])[-1])]
            if sh["unverified"]:
                d["unverified"] = dict(sorted(sh["unverified"].items(), key=lambda x: (-x[1], x[0])))
            if sh["UNK"]:
                d["UNK"] = sh["UNK"]
        props[k] = d
    return {"description": ("Supplement to catalog/catalog.json, generated by python tools/build_catalog.py. properties: every property of a thing, what it means, how many things have it and, for the properties "
                            "whose values are shared by many things (scope 'shared'), every value that occurs with the number of things that have it and the sections it appears in. Only values that occur are "
                            "listed. 'unverified' counts the values the game's files do not support (marked -UNV in the catalog); 'UNK' counts things with no value. Search with python tools/catalogUse.py find "
                            "--type/--spec/--category/--where PROPERTY<op>VALUE; python tools/catalogUse.py list types|specs|categories lists a set."),
            "markers": {UNK: "the property applies to the thing but the data has no value for it", UNV: "appended to a value the game's files do not support (the wiki says it)"},
            "sections": {k: v["kind"] for k, v in sections.items()},
            "properties": props,
            "where": {"operators": list(OPERATORS), "usage": "catalogUse.py find --where PROPERTY<op>VALUE (repeat to combine): = != < <= > >=; a number compares as a number, text ignores case and the markers, a list property matches a member"},
            "by_section": sections}


def parse_where(text):
    """(property, operator, value) from 'armor_tier>=6', 'cost_musd<10', 'status!=Disabled'. Raises ValueError on text that has no operator."""
    for op in OPERATORS:
        if op in text:
            k, _, v = text.partition(op)
            if k.strip():
                return k.strip().lower(), op, v.strip()
    raise ValueError(f"{text!r}: write PROPERTY=VALUE (operators: {' '.join(OPERATORS)})")


def _num_of(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def where_ok(e, conds):
    """True when the entry meets every (property, operator, value). A property of the entry, or of its stats, reference or use; text is compared without case and without the markers; a list
    property (keywords, range_km) matches when the value is a member."""
    for k, op, want in conds:
        have = e.get(k)
        if have is None:
            for sub in ("stats", "reference", "use"):
                if isinstance(e.get(sub), dict) and k in e[sub]:
                    have = e[sub][k]
                    break
        have = clean(have)
        if isinstance(have, list):
            hit = any(str(clean(x)).lower() == want.lower() or _num_of(x) is not None and _num_of(x) == _num_of(want) for x in have)
            ok = hit if op == "=" else (not hit) if op == "!=" else False
        elif have is None:
            ok = op == "!="
        else:
            a, b = _num_of(have) if not isinstance(have, bool) else None, _num_of(want)
            if a is not None and b is not None:
                ok = {"=": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
            else:
                x, y = str(have).lower(), want.lower()
                ok = {"=": x == y, "!=": x != y, "<": x < y, "<=": x <= y, ">": x > y, ">=": x >= y}[op]
        if not ok:
            return False
    return True



def entries_of(doc):
    """The flat list of entries (kind, key, id and group added) of a catalog document, in section order and key order."""
    out = []
    for section, kind in KIND_OF_SECTION.items():
        for key, o in doc.get(section, {}).items():
            group = o["use"].get("map") if kind == "airbase" else "weapon-mounts" if kind == "mount" else REGISTRY[kind]
            out.append({"id": f"{kind}:{key}", "kind": kind, "key": key, "group": group, **o})
    return out


def build(root=ROOT):
    """The catalog document, deterministic for the same inputs."""
    entries = build_entries(root)
    return _document(entries)


def build_entries(root=ROOT):
    """The flat list of entries with clean values (no UNK or -UNV); each carries the private keys (_ctx, _final, _unv ...) that _shape reads."""
    rules = _load(root, RULES)
    research = _load(root, RESEARCH)
    evid = _load(root, EVIDENCE)
    defs = {(d["group"], d["key"]): d for d in _load(root, "candidates/unit-definitions.json")["definitions"]}
    cand_mounts = {m["key"]: m for m in _load(root, "candidates/weapon-mounts.json")["WeaponMount"]}
    hardpoints = _load(root, "candidates/aircraft-hardpoints.json")["WeaponManager"]
    stations = {k: [{"index": st["index"], "name": st["name"], "options": st["options"], "excludes": sorted(st["precluding_hardpoint_sets"])} for st in sets] for k, sets in sorted(hardpoints.items())}
    ship_airbases = {d["key"] for d in defs.values() if d["group"] == "ships" and d.get("is_airbase")}
    names = rules.get("name_overrides", {})
    not_listed = set(rules.get("not_listed", {}))
    reg_mounts = [{"key": k, "display_name": names.get(k, m["display_name"]), "disabled": bool(m["disabled"]), "requires_event_content": bool(m["is_event_content"])} for k, m in sorted(cand_mounts.items())]
    entries = []

    usable = {}
    for ac, sts in stations.items():
        for st in sts:
            for o in st["options"]:
                if o:
                    usable.setdefault(o, []).append((ac, st["index"], st["name"]))
    mounts = {}
    for m in reg_mounts:
        e = _mount_entry(rules, research, evid, m, cand_mounts.get(m["key"]), usable.get(m["key"], []))
        mounts[m["key"]] = e
        entries.append(e)

    for kind in UNIT_KINDS:
        listed = sorted((x for x in defs.values() if x["group"] == REGISTRY[kind] and not x["flags"]["disabled"] and x["key"] not in not_listed), key=lambda x: x["key"])
        for d in listed:
            key, name = d["key"], d["display_name"]
            u = {"requires_event_content": d["flags"]["event_content"]}
            rs = research.get(RESEARCH_KEY.get(kind, ""), {}).get(key)
            ctx = {"kind": kind, "key": key, "name": name, "game_type": d.get("game_type"), "code": d.get("code"), "description": d.get("description")}
            tags = list(rules["kind_tags"][kind])
            rule_tags, says = _apply_rules(rules, kind, key, name)
            tags += rule_tags
            base = (rs or {}).get("class") or says or {"scenery": "Scenery object", "container": "Container", "building": "Building", "ship": "Ship", "vehicle": "Ground vehicle", "aircraft": "Aircraft"}[kind]
            category = next((r["set"]["category"] for r in evidence_rows(evid, ctx) if "category" in r.get("set", {})), base)
            tags += [w for w in words(category) if len(w) > 2 and not w.isdigit() and w not in CLASS_STOP]
            stats, parts = {}, []
            if d:
                s = d["stats"]
                tier = s["armor_tier"]
                stats = {"armor_tier": _num(tier, 2), "damage_tolerance": _num(s["damage_tolerance"], 2), "sight_range_m": _num(s["visible_range"], 1),
                         "radar_signature": _num(s["radar_size"], 5), "cost": _num(s["cost"], 2), "mass": _num(s["mass"], 1), "size_m": [_num(s["length"], 1), _num(s["width"], 1), _num(s["height"], 1)]}
                if d.get("top_speed_kmh") is not None:
                    stats["top_speed_kmh"] = _num(d["top_speed_kmh"], 1)
                if d.get("rank_required") is not None:
                    stats["rank_required"] = d["rank_required"]
                stats["editor_height_m"] = [_num(s["min_editor_height"], 1), _num(s["max_editor_height"], 1)]
                if d.get("weapons"):  # what the prefab shoots, from its Gun, MissileLauncher and Laser components
                    stats["weapons"] = [{"name": w["weapon_name"], "kind": w["kind"], "count": w["components"], "rounds": w["rounds"]} for w in d["weapons"]]
                svc = d.get("services") or {}
                if svc:
                    stats["services"] = {k: svc[k] for k in sorted(svc)}  # what the prefab carries, with the game's numbers (range, capacity, single use)
                    tags += [x for x in sorted(svc) if x in ("rearmer", "refueler")]
                    tags += ["resupply"]
            use = {"mission_list": MISSION_LIST[kind], "type_field": "type", "spec_kind": SPEC_KIND[kind], "section": SECTIONS[kind], "lookup": f"python tools/catalogUse.py use {key}"}
            cost = stats.get("cost")
            reference = _unit_reference(rs)
            if category != base and (rs or {}).get("class"):
                reference["wiki_class"] = rs["class"]
            if kind == "aircraft":
                options = sorted({o for st in stations.get(key, []) for o in st["options"] if o})
                usable_mounts = [mounts[o] for o in options if o in mounts and "disabled" not in mounts[o]["keywords"] and "event-content" not in mounts[o]["keywords"]]
                have_hook = any("tail-hook" in mounts[o]["keywords"] for o in options if o in mounts)
                cats = sorted({me["category"] for me in usable_mounts if me["category"] != "Cargo/Utility"})
                nuke = any("nuclear" in me["keywords"] for me in usable_mounts)
                stats["weapon_categories"] = cats
                tags += [slug(c) for c in cats] + (["nuclear"] if nuke else [])
                tags += sorted({t for me in usable_mounts for t in me["keywords"] if t in ("air-to-air", "air-to-ground", "anti-ship", "anti-radiation", "cruise-missile", "ballistic-missile", "bomb", "glide-bomb",
                                                                                              "rocket", "gun", "electronic-warfare", "countermeasure", "cargo", "troops", "laser-guided")})
                if have_hook:
                    tags.append("tail-hook")
                reach = {}
                for me in usable_mounts:
                    r = me["stats"].get("range_m")
                    for tag, label in (("anti-air", "air"), ("anti-surface", "surface"), ("anti-radiation", "radar")):
                        if r and tag in me["keywords"] and me["category"] not in ("Gun", "EW/Other"):
                            reach[label] = max(reach.get(label, 0), r[1])
                if reach:
                    stats["longest_weapon_range_m"] = reach
                head = [f"${cost:g}m" if cost is not None else ""]
                if rs:
                    head.append(f"rank {stats['rank_required']}")
                    sp = [f"max speed {stats['top_speed_kmh']:g} km/h"]
                    sp.append(f"onboard radar {rs['radar_km']:g} km" if rs.get("radar_km") else "no onboard radar listed")
                    sp.append(f"RCS {stats['radar_signature']:g}" + (f"-{rs['rcs'][1]:g}" if rs["rcs"][1] != rs["rcs"][0] else ""))
                    line = ", ".join(sp)
                    parts.append(", ".join(x for x in head if x) + ". " + line[0].upper() + line[1:] + ".")
                parts.append("Sees " + _km(d["stats"]["visible_range"]) + " km." if d else "")
                if cats:
                    parts.append("Carries: " + ", ".join(cats) + "." + (" Nuclear weapons available." if nuke else ""))
                if reach:
                    parts.append("Longest weapon range: " + ", ".join(f"{k} {_km(v)} km" for k, v in sorted(reach.items())) + ".")
                parts.append("Tail hook: " + ("available (carrier landings)." if have_hook else "none."))
                stats["stations"] = stations.get(key, [])
                use["loadout_presets"] = ["armed", "empty", "hook", "armed_hook"]
                use["stations"] = len(stations.get(key, []))
            else:
                if kind in ("vehicle", "ship", "building", "container") and cost is not None:
                    parts.append(f"${cost:g}m.")
                if kind != "scenery" and stats:
                    parts.append(f"Armor tier {stats['armor_tier']:g}.")
                if kind in ("vehicle", "ship") and d:
                    parts.append(f"Sees {_km(d['stats']['visible_range'])} km.")
                if stats.get("weapons"):
                    parts.append("Weapons: " + ", ".join((f"{w['count']}x " if w["count"] > 1 else "") + w["name"] + (f" ({w['rounds']:g} rounds)" if w["rounds"] else "") for w in stats["weapons"]) + ".")
                if kind in ("vehicle", "ship") and "top_speed_kmh" in stats:
                    parts.append(f"Speed {stats['top_speed_kmh']:g} km/h.")
                if rs and rs.get("note"):
                    parts.append(rs["note"][0].upper() + rs["note"][1:] + ".")
                if stats.get("services"):
                    if "rearmer" in stats["services"]:
                        parts.append("Rearms units nearby.")
                    if "refueler" in stats["services"]:
                        parts.append("Refuels units nearby.")
            if kind == "ship" and key in ship_airbases:
                tags += ["airbase", "flight-deck"]
                parts.append("Registers as an airbase of its faction.")
            if u.get("requires_event_content") or (d and d["flags"]["event_content"]):
                tags.append("event-content")
                parts.append("Needs event content.")
            if d and d["flags"]["disabled"]:
                tags.append("disabled")
                parts.append("Disabled in the game.")
            entries.append({"id": f"{kind}:{key}", "kind": kind, "key": key, "name": name, "group": REGISTRY[kind], "category": category, "keywords": sorted(set(tags)),
                            "description": f"{name}: {category}. " + " ".join(p for p in parts if p), "stats": stats, "flags": {"disabled": bool(d and d["flags"]["disabled"]), "event_content": bool(u.get("requires_event_content"))},
                            "reference": reference, "use": use, "_cat_ok": False, "_game_desc": (d or {}).get("description"),
                            "_game": {"game_type": (d or {}).get("game_type"), "game_code": (d or {}).get("code")},
                            "_ctx": ctx})

    abases = _load(root, "registries/airbases.json")
    rest = _load(root, "registries/ai-airbase-landings.json")
    spawn = abases["player_spawn_seen"]["airbases"]
    strips = set(rest.get("seen_destroyed_when_only_airbase", {}))
    for mp, items in abases["maps"].items():
        for it in items:
            name = it["key"]
            tags = list(rules["kind_tags"]["airbase"]) + _map_words(mp) + ["native"]
            seen = rest["seen_at_rest"].get(name, [])
            parts = [f"Native airbase on {mp} ({maps.display_name(mp)})."]
            if seen:
                parts.append(f"AI aircraft seen at rest here: {len(seen)} types.")
            if name in spawn.get(mp, []):
                tags.append("player-spawn")
                parts.append("Player spawn verified.")
            if name in strips:
                tags.append("short-strip")
                parts.append("Short strip: jets were destroyed when it was their faction's only airbase.")
            entries.append({"id": f"airbase:{name}", "kind": "airbase", "key": name, "name": name, "group": mp, "category": "Native airbase", "keywords": sorted(set(tags)), "description": f"{name}: " + " ".join(parts),
                            "stats": {"center": it["center"], "ai_types_seen_at_rest": seen}, "flags": {"disabled": False, "event_content": False}, "reference": {},
                            "use": {"spec": "airbases[].name with an owner (a native airbase is given to a faction)", "map": mp, "lookup": f"python tools/catalogUse.py use \"{name}\"", "can": f"python tools/catalogUse.py can \"{name}\" TYPE --map {mp}"},
                            "_cat_ok": True, "_game_desc": " ".join(parts), "_ctx": {"kind": "airbase", "key": name}})

    for e in entries:
        _finish(e, evid)
    entries.sort(key=lambda e: e["key"])
    return entries


def _document(entries):
    counts = {k: sum(1 for e in entries if e["kind"] == k) for k in KINDS}
    return {"description": ("Generated by python tools/build_catalog.py from the game-file extractions in candidates/ (keys, names, descriptions, class enums and codes, speed, rank, stats, stations, seekers), "
                            "candidates/catalog-evidence.json, the wiki research in candidates/catalog-research.json, candidates/catalog-rules.json, and registries/airbases.json for the native airbases. "
                            "This is the one source of unit, weapon and airbase keys for the validator, the compiler and nom. The file is grouped by section (aircraft, groundVehicles, ships, buildings, containers, scenery, weapons, airbases); "
                            "each thing is an object named by its key, with its fields as properties; catalog-spec.json says what each property means and lists every value the shared ones take. "
                            "A value ending -UNV is not supported by the game's files (the wiki says it); UNK is missing. The game's files win over the wiki. None of it was seen in play. "
                            "Search it with python tools/catalogUse.py find TEXT."),
            "counts": counts,
            **{SECTIONS[k]: {e["key"]: _shape(e) for e in entries if e["kind"] == k} for k in KINDS}}


def prop_tags(e):
    """The searchable words of an entry's type, spec, game class, game code and seeker: the whole value as a keyword ('anti-tank', '30-mm') and each of its words."""
    out = set()
    for f in SEARCHED:
        v = clean(e.get(f))
        if v:
            out.add(slug(v))
            out |= {w for w in words(v) if (len(w) > 1 or w.isdigit()) and w not in CLASS_STOP}  # as for a category: 'Aircraft Deployment' is not an aircraft
    return out


def prop_matches(e, filters):
    """True when every given property of the entry (type or spec) equals the wanted value (case-insensitive, or the same slug)."""
    for f, want in (filters or {}).items():
        have = clean(e.get(f.lower()))
        if have is None or str(have).lower() != str(want).lower() and slug(have) != slug(want):
            return False
    return True


class Catalog:
    def __init__(self, path=None, doc=None):
        if doc is None:
            with open(path or os.path.join(ROOT, FILE), encoding="utf-8") as f:
                doc = json.load(f)
        self.doc = doc
        self.entries = entries_of(doc)
        rules = None
        try:
            rules = _load(ROOT, RULES)
        except (OSError, ValueError):
            pass
        self.aliases = (rules or {}).get("aliases", {})
        self.kind_labels = (rules or {}).get("kind_labels", {})
        self._index = [(e, set(e["keywords"]) | prop_tags(e), words(e["key"]) | words(e["name"]), words(e["description"]) | words(clean(e.get("summary")) or "")) for e in self.entries]
        self._by_id = {e["id"]: e for e in self.entries}

    def kinds(self):
        return {k: n for k, n in self.doc["counts"].items() if n}

    def get(self, kind, key):
        return self._by_id.get(f"{kind}:{key}")

    def tags(self, kind=None):
        c = {}
        for e in self.entries:
            if kind and e["kind"] != kind:
                continue
            for t in e["keywords"]:
                c[t] = c.get(t, 0) + 1
        return dict(sorted(c.items(), key=lambda x: (-x[1], x[0])))

    def categories(self, kind=None):
        c = {}
        for e in self.entries:
            if kind and e["kind"] != kind:
                continue
            c[clean(e.get("category", ""))] = c.get(clean(e.get("category", "")), 0) + 1
        return dict(sorted(c.items(), key=lambda x: (-x[1], x[0])))

    def values(self, field, kind=None):
        """{value: count} of a property (type, spec ...) over the entries (of one kind)."""
        c = {}
        for e in self.entries:
            v = clean(e.get(field.lower()))
            if v and (not kind or e["kind"] == kind):
                c[v] = c.get(v, 0) + 1
        return dict(sorted(c.items(), key=lambda x: (-x[1], x[0])))

    def _terms(self, query):
        out = []
        for w in WORD.findall(query.lower()):
            out.append(self.aliases.get(w) or self.aliases.get(w.rstrip("s")) or w)
        return out

    def _score(self, tags, namew, descw, key, name, term):
        s = 0
        if term in tags:
            s += 10
        if term in namew:
            s += 8
        elif len(term) >= 3 and (term in key.lower() or term in name.lower()):
            s += 4
        if term in descw:
            s += 2
        if not s and len(term) >= 4:
            if any(term in t for t in tags):
                s += 3
            elif any(term in w for w in descw):
                s += 1
        return s

    def find(self, query, kinds=None, tags=(), match_all=True, category=None, props=None, where=None):
        """[(score, entry)], best first. match_all: every word must match; otherwise any word. category: only entries whose category equals it (case-insensitive).
        props: {'type': ..., 'spec': ...}, only entries whose type and spec have these values. where: [(property, operator, value)] from parse_where, all of which must hold."""
        terms = self._terms(query)
        need = [self.aliases.get(t, t) for t in tags]
        res = []
        for e, tg, namew, descw in self._index:
            if kinds and e["kind"] not in kinds:
                continue
            if category and (clean(e.get("category", "")) or "").lower() != category.lower():
                continue
            if any(t not in tg for t in need) or (props and not prop_matches(e, props)) or (where and not where_ok(e, where)):
                continue
            scores = [self._score(tg, namew, descw, e["key"], e["name"], t) for t in terms]
            if terms and (all(scores) if match_all else any(scores)):
                res.append((sum(scores), e, all(s >= STRONG for s in scores) if match_all else any(s >= STRONG for s in scores)))
            elif not terms and (need or category or props or where):
                res.append((1, e, True))
        # an entry that matches only through a word of its description is noise ('aircraft' also names carriers and airbases): keep those only when nothing matches better
        strong = [r for r in res if r[2]]
        order = {k: i for i, k in enumerate(KINDS)}
        res = sorted(strong or res, key=lambda x: (-x[0], order[x[1]["kind"]], x[1]["key"]))
        return [(s, e) for s, e, _ in res]

    def resolve(self, kinds, text):
        """(entry, None) for an exact key, a key in other case, an exact display name or the one thing a word names; else (None, [candidate entries])."""
        pool = [e for e in self.entries if e["kind"] in kinds]
        for e in pool:
            if e["key"] == text:
                return e, None
        low = text.lower()
        hits = [e for e in pool if e["key"].lower() == low] or [e for e in pool if e["name"].lower() == low]
        if len(hits) == 1:
            return hits[0], None
        found = self.find(text, kinds)
        if len(found) == 1 and found[0][0] >= STRONG:  # one thing has this word as a keyword or in its name
            return found[0][1], None
        cands = hits[:]
        for _, e in self.find(text, kinds, match_all=False)[:8]:
            if e not in cands:
                cands.append(e)
        for k in difflib.get_close_matches(text, [e["key"] for e in pool], 4, 0.5):
            e = self._by_id[f"{next(x['kind'] for x in pool if x['key'] == k)}:{k}"]
            if e not in cands:
                cands.append(e)
        return None, cands[:10]

    def related_tags(self, results, exclude=(), n=6):
        c = {}
        for _, e in results:
            for t in e["keywords"]:
                if t not in exclude and t not in ("weapon", "mount", "loadout", "ordnance"):
                    c[t] = c.get(t, 0) + 1
        total = max(len(results), 1)
        return [t for t, k in sorted(c.items(), key=lambda x: (-x[1], x[0])) if k < total][:n]
