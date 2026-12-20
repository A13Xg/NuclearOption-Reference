"""The catalog: every unit, weapon mount and native airbase of the game with the facts the game's own files give, searchable by word and by property.

catalog/catalog.json is a finished file holding only what the game's own files give; nothing here regenerates it. A property that applies but has no value is UNK.
Nor is an entry's `description`, the sentence that restates its values (cost, rank, speed, weapons, ranges): `describe` composes it at
load from the entry's own fields, so no value appears twice in the file. The native airbases are not stored in it either: `airbase_section` composes them at load from registries/airbases.json (key, the name the game
shows, centre, map) and registries/ai-airbase-landings.json (the AI types seen at rest), the one place those live.
Two things are derived here at load, never stored: an entry's `category` (a unit's class enum or code; a weapon's form from its WeaponInfo flags, seeker class and
role scores: weapon_label) and its `keywords` (catalog/catalog-rules.json's vocabulary applied to the key and name, plus words of the game's own fields: keywords_of).

Catalog(path)    -> load catalog/catalog.json (load_doc: the file plus the composed airbases): find(), get(), resolve(), tags(), kinds(), values().

The file is grouped by section: aircraft, groundVehicles, ships, buildings, containers, scenery, missiles (the missile, bomb and shell unit types of a mission's
missiles list), pilots (the pilot type of its pilots list), weapons (every weapon mount and munition); load_doc adds airbases. Inside a section each thing is an object
named by its key (the value a mission uses), and its fields are properties of that object. Faction is left out on purpose. The words of type, spec, game_type,
game_code and seeker are searched like keywords, the words of summary like the description, and find() filters on type, spec and any property (--where).
Catalog loads the sections back into one flat list of entries (kind, key, id and group added) so that the callers do not depend on the layout. It adds one derived
kind, never stored: the weapons units carry (kind 'armament', key = the weapon's name, such as RAM-45), from the stats.weapons lists of the aircraft (built-in guns),
vehicles, ships and buildings (armament_entries).

Searching: every word of the query must match (a keyword, a word of the name or key, or a word of the description); an alias such as 'airplane' or 'chopper'
stands for its keyword. Results are ranked: keyword 10, name or key word 8, part of a name or key 4, description word 2; the last two are used only when nothing matches by keyword or name.
"""
import difflib
import json
import os
import re
import struct


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = os.path.join("catalog", "catalog.json")
RULES = os.path.join("catalog", "catalog-rules.json")
SEARCHED = ("category", "game_type", "game_code", "seeker")  # properties whose words count like keywords
UNK = "UNK"          # a property that applies to the thing but the data has no value for it
SECTIONS = {"aircraft": "aircraft", "vehicle": "groundVehicles", "ship": "ships", "building": "buildings", "container": "containers", "scenery": "scenery",
            "missile": "missiles", "pilot": "pilots", "mount": "weapons", "airbase": "airbases"}
KIND_OF_SECTION = {v: k for k, v in SECTIONS.items()}
KINDS = ["aircraft", "vehicle", "ship", "container", "building", "scenery", "mount", "armament", "airbase", "missile", "pilot"]   # the order results are shown in
UNIT_KINDS = KINDS[:6]   # the kinds a spec places
REGISTRY = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "container": "containers", "building": "buildings", "scenery": "scenery", "missile": "missiles", "pilot": "pilots"}
ARMED = {"aircraft": "aircraft", "vehicle": "groundVehicles", "ship": "ships", "building": "buildings"}   # the sections whose entries list the weapons they carry (stats.weapons)
STRONG = 5  # a score from a keyword (10) or a word of the name or key (8); part of a word (4) counts only when nothing matches better
# words of a class name that are not keywords of the thing: 'Aircraft Carrier' is a ship, 'Anti-Aircraft Gun' a vehicle
CLASS_STOP = {"aircraft", "air", "anti", "self", "propelled", "class", "and", "the", "other", "unit"}
WORD = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


class CatalogUnreadable(Exception):
    """catalog/catalog.json or catalog/catalog-rules.json is missing or is not valid JSON; the message names the file and why."""


def _load(root, rel):
    path = os.path.join(root, rel)
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise CatalogUnreadable(f"{rel} cannot be read ({e.strerror or e})")
    except ValueError as e:
        raise CatalogUnreadable(f"{rel} is not valid JSON ({e})")


def airbase_section(root=ROOT):
    """{airbase key: entry} for every native airbase, composed from registries/airbases.json and registries/ai-airbase-landings.json, in key order."""
    import maps
    reg = _load(root, os.path.join("registries", "airbases.json"))
    rest = _load(root, os.path.join("registries", "ai-airbase-landings.json")).get("seen_at_rest", {})
    spawn = reg.get("player_spawn_seen", {}).get("airbases", {})
    out = {}
    for mp, bases in reg["maps"].items():
        for a in bases:
            key, shown = a["key"], a.get("display_name") or a["key"]
            where = f"Native airbase on {mp} ({maps.display_name(mp)})."
            seen = rest.get(key) or []
            if seen:
                where += f" AI aircraft seen at rest here: {len(seen)} types."
            if key in spawn.get(mp, []):
                where += " Player spawn verified."
            out[key] = {"name": shown,
                        "summary": (f"Shown in the game as {shown}. " if shown != key else "") + where,
                        "description": f"{shown}{f' ({key})' if shown != key else ''}: {where}",
                        "stats": {"center": dict(a["center"]), **({"ai_types_seen_at_rest": list(seen)} if seen else {})},
                        "flags": {"event_content": False},
                        "use": {"spec": "airbases[].name with an owner (a native airbase is given to a faction)", "map": mp,
                                "lookup": f'python tools/catalogUse.py use "{key}"', "can": f'python tools/catalogUse.py can "{key}" TYPE --map {mp}'}}
    return {k: out[k] for k in sorted(out)}


# ---- descriptions: one sentence per entry restating its own values, composed at load (never stored) ---------------------------------------
def f32(x):
    """A float the game stores as float32, written with the fewest digits that read back as the same float32."""
    if isinstance(x, bool) or not isinstance(x, float):
        return x
    try:
        want = struct.pack("<f", x)
    except (OverflowError, struct.error):
        return x
    for n in range(1, 10):
        y = float(f"{x:.{n}g}")
        if struct.pack("<f", y) == want:
            return y
    return x


def txt(x):
    """A number for a description: whole numbers bare, others with their own digits."""
    v = float(f32(float(x)))
    return str(int(v)) if v == int(v) else f"{v:g}"


def _km_txt(m):
    return txt(m / 1000)


BEST = (("antiAir", "air targets"), ("antiSurface", "surface targets"), ("antiMissile", "missiles"), ("antiRadar", "radar emitters"))


def best_against(roles):
    top = max(roles.values() or [0])
    return [w for r, w in BEST if roles.get(r, 0) >= 0.5 and roles.get(r, 0) >= top - 0.1]


def mount_description(e, label):
    st, parts = e["stats"], [f"{e['name']}: {label}."]
    if e.get("seeker"):
        parts.append(f"Seeker: {e['seeker']}.")
    if e.get("range_km"):
        parts.append(f"Range {txt(e['range_km'][0])}-{txt(e['range_km'][1])} km.")
    alt = st.get("target_altitude_m")
    if alt and alt[1] < 100000:
        parts.append(f"Targets below {txt(alt[1])} m.")
    best = best_against(st.get("roles") or {})
    if best:
        parts.append("Best against " + ", ".join(best) + ".")
    if st.get("pierce_damage") or st.get("blast_damage"):
        parts.append(f"Pierce {txt(st.get('pierce_damage', 0))}, blast {txt(st.get('blast_damage', 0))}.")
    if (st.get("ammo") or 0) > 1 and not {"cargo", "troops", "sling", "slingloadHook", "mountedUnit"} & set(e.get("game_flags") or ()):
        parts.append(f"Rounds: {st['ammo']}.")
    if e["flags"]["event_content"]:
        parts.append("Needs event content.")
    return " ".join(parts)


def weapons_text(ws):
    return ", ".join((f"{w['count']}x " if w["count"] > 1 else "") + w["name"] + (f" ({w['rounds']} rounds)" if w.get("rounds") is not None else "") for w in ws)


def unit_description(sec, e):
    st = e["stats"]
    head = e.get("game_type") or e.get("game_code")
    if sec == "scenery":
        return f"{e['name']}: {head}. "
    parts = [f"{e['name'].strip()}: {head}.", f"${txt(e['cost_musd'])}m."]
    if sec == "missiles":
        if st.get("mass"):
            parts.append(f"Mass {txt(st['mass'])} kg.")
        fb = e["use"]["fired_by"]
        if fb["mounts"]:
            parts.append("Fired from mounts: " + ", ".join(fb["mounts"]) + ".")
        if fb["units"]:
            parts.append("Fired by units: " + ", ".join(fb["units"]) + ".")
        if e["flags"]["event_content"]:
            parts.append("Needs event content.")
        return " ".join(parts)
    if sec == "pilots":
        return " ".join(parts)
    parts.append(f"Armor tier {txt(e['armor_tier'])}.")
    if sec in ("groundVehicles", "ships"):
        parts.append(f"Sees {txt(e['sight_range_km'])} km.")
    if st.get("weapons"):
        parts.append("Weapons: " + weapons_text(st["weapons"]) + ".")
    if sec in ("groundVehicles", "ships") and e.get("speed_kmh") is not None:
        parts.append(f"Speed {txt(e['speed_kmh'])} km/h.")
        if not e["speed_kmh"]:
            parts.append("Stationary.")
    sv = st.get("services") or {}
    if sv.get("rearmer"):
        parts.append("Rearms units nearby.")
    if sv.get("refueler"):
        parts.append("Refuels units nearby.")
    if e.get("airbase"):
        parts.append("Registers as an airbase of its faction.")
    return " ".join(parts)


def aircraft_description(e, mounts, label):
    st = e["stats"]
    event = e["flags"]["event_content"]   # an event aircraft lists nothing it carries; the others list every mount
    opts = [mounts[k] for s in st["stations"] for k in s["options"] if k in mounts and not event]
    labels = sorted({label(m) for m in opts} - {"Other"})
    radar = f"onboard radar {_km_txt(st['radar_range_m'])} km" if st.get("radar_range_m") else "no onboard radar"
    parts = [f"{e['name']}: {e['game_code']}.", f"${txt(e['cost_musd'])}m, rank {e['rank']}.",
             f"Max speed {txt(e['speed_kmh'])} km/h, {radar}, RCS {txt(st['radar_signature'])}.", f"Sees {txt(e['sight_range_km'])} km."]
    if labels:
        parts.append("Carries: " + ", ".join(labels) + ".")
    if "Nuclear bomb" in labels:
        parts.append("Nuclear weapons available.")
    lr = st.get("longest_weapon_range_m")
    if lr:
        parts.append("Longest weapon range: " + ", ".join(f"{k} {_km_txt(lr[k])} km" for k in sorted(lr)) + ".")
    parts.append("Tail hook: available (carrier landings)." if "Tail hook" in labels else "Tail hook: none.")
    if e["flags"]["event_content"]:
        parts.append("Needs event content.")
    parts.append(f"Fuel {txt(st['fuel_kg'])} kg" + (f", {st['flares']} flares." if st.get("flares") else "."))
    return " ".join(parts)


DESCRIBED = ("aircraft", "groundVehicles", "ships", "containers", "buildings", "scenery", "missiles", "pilots", "weapons")


def describe(doc):
    """Give every unit, missile, pilot and mount entry of a catalog document its composed `description`, placed after its summary."""
    mounts = doc.get("weapons", {})
    for sec in DESCRIBED:
        for key, e in list(doc.get(sec, {}).items()):
            text = (mount_description(e, weapon_label(e)) if sec == "weapons" else aircraft_description(e, mounts, weapon_label) if sec == "aircraft"
                    else unit_description(sec, e))
            out = {}
            for k, v in e.items():
                if k != "description":
                    out[k] = v
                if k == "summary":
                    out["description"] = text
            out.setdefault("description", text)
            doc[sec][key] = out
    return doc


def load_doc(root=ROOT, path=None):
    """catalog/catalog.json with each entry's `description` composed (describe) and its `airbases` section composed from the registries (airbase_section)."""
    doc = describe(_load(root, path or FILE))
    doc["airbases"] = airbase_section(root)
    return doc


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


def clean(v):
    """A property without its marker: 'UNK' is None."""
    return None if v == UNK else v


ROLE_TAGS = {"antiAir": "anti-air", "antiSurface": "anti-surface", "antiMissile": "anti-missile", "antiRadar": "radar-role"}


def weapon_label(e):
    """A weapon mount's form, from the game's own data only: its WeaponInfo and mount flags (game_flags), its seeker class and its role scores."""
    f, s = set(e.get("game_flags") or ()), e.get("seeker")
    for flag, label in (("tailHook", "Tail hook"), ("slingloadHook", "Sling hook"), ("sling", "Sling hook"), ("troops", "Troops"), ("cargo", "Cargo"),
                        ("radar", "Radar"), ("countermeasure", "Countermeasure"), ("jammer", "Jammer"), ("energy", "Laser"), ("gun", "Gun")):
        if flag in f:
            return label
    if "bomb" in f or "glideBomb" in f:
        return "Nuclear bomb" if "nuclear" in f else "Glide bomb" if "glideBomb" in f else "Bomb"
    if "missile" in f or s:
        special = {"BallisticMissileGuidance": "Ballistic missile", "OpticalSeekerCruiseMissile": "Cruise missile", "ARMSeeker": "Anti-radiation missile"}
        if s in special:
            return special[s]
        if "nuclear" in f:
            return "Nuclear missile"
        r = (e.get("stats") or {}).get("roles") or {}
        return "Anti-air missile" if r.get("antiAir", 0) >= r.get("antiSurface", 0) else "Anti-surface missile"
    return "Other"


def label_of(e):
    """The class shown for an entry: a weapon's form, a unit's class enum (game_type) or, without one, its game code; an airbase is a native airbase."""
    if e["kind"] == "mount":
        return weapon_label(e)
    if e["kind"] == "airbase":
        return "Native airbase"
    if e["kind"] == "armament":
        return "Unit " + e["stats"]["form"]
    return clean(e.get("game_type")) or clean(e.get("game_code")) or e["kind"]


def keywords_of(e, rules, mounts=None):
    """The search words of an entry: the rules' kind tags and name and key rules, then words of the game's own fields (class, seeker, flags, roles, services, status)."""
    kind, key, name = e["kind"], e["key"], e["name"]
    out = set(rules.get("kind_tags", {}).get(kind, []))
    for r in rules.get("name_rules", []):
        if kind in r["kinds"] and (re.search(r["match"], key) or re.search(r["match"], name)):
            out |= set(r["tags"])
    if kind == "armament":
        out.add(e["stats"]["form"])
    if kind == "mount":
        for r in rules.get("mount_key_rules", []):
            if re.search(r["match"], key):
                out |= set(r["tags"])
    out.add(slug(e["category"]))
    st = e.get("stats") or {}
    for f in e.get("game_flags") or ():
        out |= set(rules.get("flag_tags", {}).get(f, [slug(re.sub(r"(?<=[a-z])(?=[A-Z])", "-", f))]))
    out |= set(rules.get("seeker_tags", {}).get(e.get("seeker"), []))
    out |= {tag for role, tag in ROLE_TAGS.items() if (st.get("roles") or {}).get(role, 0) >= 0.3}
    for w in st.get("carriers") or ():   # an armament: the roles of each carrier's copy
        out |= {tag for role, tag in ROLE_TAGS.items() if (w.get("roles") or {}).get(role, 0) >= 0.3}
    if st.get("services"):
        out |= set(st["services"]) | {"resupply"}
    if (e.get("flags") or {}).get("event_content"):
        out.add("event-content")
    if e.get("airbase"):
        out.add("airbase")
    if st.get("vertical_landing"):
        out.add("vtol")
    if st.get("rotorcraft"):
        out |= {"helicopter", "rotary"}
    if kind == "aircraft" and mounts:
        for station in st.get("stations", []):
            for k in station.get("options", []):
                m = mounts.get(k)
                if m:
                    out.add(slug(weapon_label(m)))
    if kind == "airbase":
        out |= {"native"} | ({"player-spawn"} if "Player spawn" in e.get("summary", "") else set()) | words(e["use"].get("map", "")) | words(e.get("summary", "").split("(")[-1].split(")")[0])
    return sorted(w for w in out if w)


OPERATORS = ("<=", ">=", "!=", "=", "<", ">")


def parse_where(text):
    """(property, operator, value) from 'armor_tier>=6', 'cost_musd<10', 'event_content=true'. Raises ValueError on text that has no operator."""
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
    """True when the entry meets every (property, operator, value). A property of the entry, or of its stats, flags or use; text is compared without case and without the markers; a list
    property (keywords, range_km) matches when the value is a member."""
    for k, op, want in conds:
        have = e.get(k)
        if have is None:
            for sub in ("stats", "flags", "use"):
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


def _km(m):
    return f"{m / 1000:,.4g}"


def envelope_text(w):
    """'range 0.7-15 km, target altitude 2-20,000 m, target speed up to 100,000 m/s' for a unit's stats.weapons item (the game's WeaponInfo target requirements)."""
    parts = []
    r, a, v = w.get("range_m"), w.get("target_altitude_m"), w.get("target_max_speed_ms")
    if r:
        parts.append(f"range {_km(r[0])}-{_km(r[1])} km")
    if a:
        parts.append(f"target altitude {a[0]:,.0f}-{a[1]:,.0f} m")
    if v is not None:
        parts.append(f"target speed up to {v:,.0f} m/s")
    if w.get("line_of_sight") is False:
        parts.append("no line of sight needed")
    return ", ".join(parts)


def armament_entries(doc):
    """The weapons units carry, one entry per weapon name: key and name are the name the game gives it (RAM-45, 57mm Cannon), stats.form is gun, launcher or laser,
    stats.carriers lists each carrying unit (unit_kind, unit, count, rounds) with that unit's own envelope (range, target altitude, speed limit), roles and damage.
    use.missile is the missile unit type it fires, when a missile of the same name lists every carrier in its use.fired_by."""
    by = {}
    for kind, section in ARMED.items():
        for key, o in doc.get(section, {}).items():
            for w in (o.get("stats") or {}).get("weapons") or ():
                by.setdefault(w["name"], []).append({"unit_kind": kind, "unit": key, "unit_name": o["name"], **{k: v for k, v in w.items() if k != "name"}})
    missiles = {o["name"].strip(): k for k, o in doc.get("missiles", {}).items()}
    out = []
    for name, cs in sorted(by.items(), key=lambda x: x[0].lower()):
        form = cs[0]["kind"]
        envs = sorted({envelope_text(c) for c in cs})
        mk = missiles.get(name)
        fires = mk if mk and all(c["unit"] in doc["missiles"][mk]["use"].get("fired_by", {}).get("units", []) for c in cs) else None
        desc = (f"{name}: {form} carried by {', '.join(c['unit'] for c in cs)}. "
                + (envs[0][0].upper() + envs[0][1:] + "." if len(envs) == 1 else "Envelope by unit: " + "; ".join(f"{c['unit']} {envelope_text(c)}" for c in cs) + ".")
                + (f" Fires the missile unit type {mk}." if fires else ""))
        out.append({"id": f"armament:{name}", "kind": "armament", "key": name, "group": "unit-weapons", "name": name,
                    "summary": f"A {form} the game mounts on {len(cs)} unit type(s); each carrier's envelope is the game's WeaponInfo target requirements for it.",
                    "description": desc, "stats": {"form": form, "carriers": cs}, "flags": {"event_content": False},
                    "use": {"lookup": f'python tools/catalogUse.py use "{name}"', **({"missile": fires} if fires else {})}})
    return out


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
            doc = load_doc(ROOT, path)
        self.doc = doc
        self.entries = entries_of(doc) + armament_entries(doc)
        rules = _load(ROOT, RULES)   # without it aliases and kind labels would silently come back empty
        self.aliases = rules.get("aliases", {})
        self.kind_labels = rules.get("kind_labels", {})
        mounts = doc.get("weapons", {})
        for e in self.entries:
            e["category"] = label_of(e)
        for e in self.entries:
            e["keywords"] = keywords_of(e, rules, mounts)
        self._index = [(e, set(e["keywords"]) | prop_tags(e), words(e["key"]) | words(e["name"]), words(e["description"]) | words(clean(e.get("summary")) or "")) for e in self.entries]
        self._by_id = {e["id"]: e for e in self.entries}

    def kinds(self):
        """{kind: count}: the catalog's own counts, and the derived armament after the mounts."""
        out = {}
        for k, n in self.doc["counts"].items():
            if n:
                out[k] = n
            if k == "mount":
                out["armament"] = sum(1 for e in self.entries if e["kind"] == "armament")
        return out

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
