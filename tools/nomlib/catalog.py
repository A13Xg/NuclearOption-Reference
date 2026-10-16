"""The catalog: every unit, weapon mount and native airbase of the game with the facts the game's own files give, searchable by word and by property.

catalog/catalog.json is a finished file; nothing here regenerates it. A property that applies but has no value is UNK; a value the game's files do not support ends with -UNV (the wiki says it).

Catalog(path)    -> load catalog/catalog.json: find(), get(), resolve(), tags(), kinds(), values().

The file is grouped by section: aircraft, groundVehicles, ships, buildings, containers, scenery, weapons (every weapon mount and munition) and airbases. Inside a section each thing is an object
named by its key (the value a mission uses), and its fields are properties of that object. Faction is left out on purpose. The words of type, spec, game_type,
game_code and seeker are searched like keywords, the words of summary like the description, and find() filters on type, spec and any property (--where).
Catalog loads the sections back into one flat list of entries (kind, key, id and group added) so that the callers do not depend on the layout.

Searching: every word of the query must match (a keyword, a word of the name or key, or a word of the description); an alias such as 'airplane' or 'chopper'
stands for its keyword. Results are ranked: keyword 10, name or key word 8, part of a name or key 4, description word 2; the last two are used only when nothing matches by keyword or name.
"""
import difflib
import json
import os
import re


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = os.path.join("catalog", "catalog.json")
RULES = os.path.join("catalog", "catalog-rules.json")
SEARCHED = ("type", "spec", "game_type", "game_code", "seeker")  # properties whose words count like keywords
UNK = "UNK"          # a property that applies to the thing but the data has no value for it
UNV = "-UNV"         # appended to a value the game's files do not support (the wiki says it)
SECTIONS = {"aircraft": "aircraft", "vehicle": "groundVehicles", "ship": "ships", "building": "buildings", "container": "containers", "scenery": "scenery", "mount": "weapons", "airbase": "airbases"}
KIND_OF_SECTION = {v: k for k, v in SECTIONS.items()}
KINDS = ["aircraft", "vehicle", "ship", "container", "building", "scenery", "mount", "airbase"]
UNIT_KINDS = KINDS[:6]
REGISTRY = {"aircraft": "aircraft", "vehicle": "vehicles", "ship": "ships", "container": "containers", "building": "buildings", "scenery": "scenery"}
STRONG = 5  # a score from a keyword (10) or a word of the name or key (8); part of a word (4) counts only when nothing matches better
# words of a class name that are not keywords of the thing: 'Aircraft Carrier' is a ship, 'Anti-Aircraft Gun' a vehicle
CLASS_STOP = {"aircraft", "air", "anti", "self", "propelled", "class", "and", "the", "other", "unit"}
WORD = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


def _load(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        return json.load(f)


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
    """A property without its marker: 'Tank-UNV' is 'Tank', 'UNK' is None."""
    if isinstance(v, str):
        if v == UNK:
            return None
        if v.endswith(UNV):
            return v[: -len(UNV)]
    return v


OPERATORS = ("<=", ">=", "!=", "=", "<", ">")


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
