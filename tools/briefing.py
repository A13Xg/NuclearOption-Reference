"""briefing: the player's one-page mission briefing, rendered from a built mission and a brief the agent writes.

The facts (targets and where they are, phases, the time limit, the opening calls, the threats there from the start, weapon
ranges, the map) are derived from work/NAME/spec.json and the built work/NAME/NAME.json, so they cannot drift
from the mission. The words (SITREP, callsign, tags, loadout, rules of engagement, phase notes, success and
failure) come from work/NAME/brief.json, which the agent writes. The page is one of three templates in
templates/briefings/examples/ (Basic, Standard, Full). templates/briefings/DESIGN_SPEC.md is the contract.

  draft(spec, mission)                  a brief.json prefilled from the mission, <WRITE ...> placeholders where the agent writes
  problems(spec, mission, brief, v)     every reason the brief cannot be rendered (empty list: it can)
  view(spec, mission, brief, v)         the data a template is filled with
  render(view, variant)                 the finished, self-contained HTML page
  check_fit(path)                       ("ok" | "overflow" | "not checked", detail) from a headless browser

Run through missionEngine.py brief NAME [--draft] [--variant V].
"""
import copy
import html
import json
import math
import os
import pathlib
import re
import shutil
import string
import subprocess
import tempfile

import atomicio
import briefmap
import grid
import paths
import timeplan
from nomlib.catalog import load_doc, weapon_label
from nomlib.loadouts import weapon_base

BRIEF_DIR = os.path.join(paths.REPO, "templates", "briefings")
TEMPLATES = os.path.join(BRIEF_DIR, "examples")
SCHEMA = os.path.join(BRIEF_DIR, "brief.schema.json")
VARIANTS = ("basic", "standard", "full")
FILES = {"basic": "Basic.html", "standard": "Standard.html", "full": "Full.html"}
TODO = "TODO"   # the old bare marker, still refused when found


def W(hint):
    """A placeholder the agent must replace; it says what goes there and stays within the field's schema length."""
    return f"<WRITE{hint}>"

# outcome words the briefing never uses: only "Mission Success" and "Mission Failure" (DESIGN_SPEC C6)
BANNED = re.compile(r"\b(win|wins|winning|won(?!['\u2019]t)|lose|loses|losing|victory|victories|victorious|defeat|defeats|defeated|"
                    r"winner|winners|loser|losers|succeed|succeeds|succeeded|succeeding)\b", re.I)
LABELLED = re.compile(r"^\s*(intel|hint|hints|note|tip|fact|info)\s*[:\u2014-]", re.I)   # a sitrep note goes straight into the tip, with no label
TODO_RE = re.compile(r"^(TODO(\W|$)|<WRITE\b)")
GROUP_KINDS = ("cluster", "convoy", "formation", "fleet")
UNIT_LISTS = ("aircraft", "vehicles", "ships", "buildings", "containers", "scenery")
# triggers that make an event a phase the player acts on, and how many of its rows finish it
OPENING_S = 10   # what the mission says or brings in within this many seconds belongs to its opening; anything later is a surprise the brief keeps
PHASE_TRIGGERS = ("destroyed", "spot", "captured", "reached", "near_units", "sortie")
ROW_TRIGGERS = ("destroyed", "spot", "captured")   # one row per listed unit or airbase; the others are one row for the whole event
TRIGGERS = ("start", "seconds", "events_done", "dialogue", "crash") + PHASE_TRIGGERS
# the map's drawing size and font per variant (each fits the box its template gives the map); Full's map grows into the room a
# mission with few rows and calls leaves (_full_map_height)
MAP_SIZE = {"basic": (580, 480, 17), "standard": (580, 330, 17), "full": (580, 255, 16)}


class TemplateError(Exception):
    pass


# ---- the template language: a strict Mustache subset ------------------------------------------------------------------------------------
# {{name}} escaped, {{{name}}} raw, {{#name}}..{{/name}} repeat for a list / show when true, {{^name}}..{{/name}} show when false or
# empty, {{! comment}}. Dotted names (a.b) and {{.}} (the current item). A name the data does not have is an error, never "".
TAG = re.compile(r"\{\{\{\s*([\w.]+)\s*\}\}\}|\{\{\s*([#^/!]?)\s*(.*?)\s*\}\}", re.S)
NAME = re.compile(r"^(\.|[A-Za-z_]\w*(\.[A-Za-z_]\w*)*)$")


def parse(text):
    """The template as a tree of ("text", s) / ("var"|"raw", name, line) / ("sec"|"inv", name, children, line) nodes."""
    root = []
    stack = [(None, root, 0)]
    pos = 0
    for m in TAG.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        top = stack[-1][1]
        if m.start() > pos:
            top.append(("text", text[pos:m.start()]))
        pos = m.end()
        if m.group(1):
            top.append(("raw", m.group(1), line))
            continue
        sigil, name = m.group(2), m.group(3)
        if sigil == "!":
            continue
        if not NAME.match(name):
            raise TemplateError(f"line {line}: {m.group(0)!r} is not a placeholder (names are letters, digits, _ and dots)")
        if sigil in ("#", "^"):
            node = ("sec" if sigil == "#" else "inv", name, [], line)
            top.append(node)
            stack.append((name, node[2], line))
        elif sigil == "/":
            if stack[-1][0] != name:
                raise TemplateError(f"line {line}: {{{{/{name}}}}} closes {stack[-1][0] or 'nothing'}")
            stack.pop()
        else:
            top.append(("var", name, line))
    if len(stack) > 1:
        raise TemplateError(f"line {stack[-1][2]}: {{{{#{stack[-1][0]}}}}} is never closed")
    if pos < len(text):
        root.append(("text", text[pos:]))
    return root


def _lookup(stack, name, line):
    if name == ".":
        return stack[-1]
    parts = name.split(".")
    for ctx in reversed(stack):
        if isinstance(ctx, dict) and parts[0] in ctx:
            v = ctx[parts[0]]
            for p in parts[1:]:
                if not isinstance(v, dict) or p not in v:
                    raise TemplateError(f"line {line}: {{{{{name}}}}}: the data has no {p!r} there")
                v = v[p]
            return v
    raise TemplateError(f"line {line}: the data has no {name!r}")


def _render(nodes, stack, out):
    for n in nodes:
        if n[0] == "text":
            out.append(n[1])
        elif n[0] in ("var", "raw"):
            v = _lookup(stack, n[1], n[2])
            if v is None or isinstance(v, (dict, list, bool)):
                raise TemplateError(f"line {n[2]}: {{{{{n[1]}}}}} is {type(v).__name__}, not text")
            out.append(html.escape(str(v), quote=True) if n[0] == "var" else str(v))
        else:
            v = _lookup(stack, n[1], n[3])
            if n[0] == "inv":
                if not v:
                    _render(n[2], stack, out)
            elif isinstance(v, list):
                for item in v:
                    _render(n[2], stack + [item], out)
            elif isinstance(v, dict):
                _render(n[2], stack + [v], out)
            elif v:
                _render(n[2], stack, out)


def fill(template, data):
    """The template filled with data (no partials, no comment stripping)."""
    out = []
    _render(parse(template), [data], out)
    return "".join(out)


# ---- the catalog ----------------------------------------------------------------------------------------------------------------------------
_CAT = None


def catalog():
    global _CAT
    if _CAT is None:
        _CAT = load_doc()
    return _CAT


def native_airbase(name):
    """The catalog entry of a native airbase named by its key or by the name the game shows (City Airport or "Feldspar International Airport"), or None."""
    if not isinstance(name, str):
        return None
    airbases = catalog().get("airbases", {})
    if name in airbases:
        return airbases[name]
    return next((e for e in airbases.values() if e["name"].lower() == name.strip().lower()), None)


def unit_entry(type_key):
    c = catalog()
    for section in ("aircraft", "groundVehicles", "ships", "buildings", "containers", "scenery"):
        if type_key in c.get(section, {}):
            return c[section][type_key]
    return None


def unit_name(type_key):
    e = unit_entry(type_key)
    return e["name"] if e else type_key


def short_name(type_key):
    """A unit's name without its designation or the word Launcher: T9K41 Boltstrike -> Boltstrike, StratoLance R9 Launcher -> StratoLance R9."""
    words = unit_name(type_key).split()
    if len(words) > 1 and re.search(r"\d", words[0]) and not re.search(r"[a-z]", words[0]) and len(" ".join(words[1:])) > 3:   # AFV6 AA keeps its designation: "AA" alone names nothing
        words = words[1:]
    if len(words) > 2 and words[-1] == "Launcher":
        words = words[:-1]
    return " ".join(words)


def find_aircraft(name):
    """(key, entry) of an aircraft named by its catalog name or key, any case; (None, None) if there is none."""
    want = (name or "").strip().lower()
    for k, e in catalog()["aircraft"].items():
        if want in (k.lower(), e["name"].lower()):
            return k, e
    return None, None


def mount_base(name):
    """'ARAD-116 x2' -> 'ARAD-116': the weapon a mount carries."""
    return re.sub(r"\s+x\d+$", "", name).strip()


def aircraft_weapons(key):
    """{weapon name (lower case): (name, longest range in m)} for every weapon the aircraft's stations can carry."""
    out = {}
    weapons = catalog()["weapons"]
    for st in catalog()["aircraft"][key]["stats"].get("stations", []):
        for opt in st.get("options", []):
            w = weapons.get(opt)
            if not w:
                continue
            base = mount_base(w["name"])
            rng = (w.get("stats") or {}).get("range_m") or [0, 0]
            prev = out.get(base.lower())
            if prev is None or rng[1] > prev[2][1]:
                out[base.lower()] = (base, weapon_label(w), rng)
    return out


def km(m):
    v = m / 1000.0
    return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) < 10 else f"{v:.0f}"


def range_text(rng):
    return f"{km(rng[0])}\u2013{km(rng[1])} km" if rng[0] > 0 else f"{km(rng[1])} km"


def mmss(s):
    s = int(round(s))
    return f"{s // 60:02d}:{s % 60:02d}"


# ---- the mission: facts derived from the spec and the built file ---------------------------------------------------------------------------
def trigger_kind(event):
    w = event.get("when") or {}
    return next((k for k in TRIGGERS if k in w), None)


def _list(v):
    return v if isinstance(v, list) else [v] if v else []


def _ends(event, result):
    return [a["end"] for a in event.get("do", []) if isinstance(a, dict) and "end" in a and a["end"].get("result", "Victory") == result]


def _messages(event):
    return [a["message"] for a in event.get("do", []) if isinstance(a, dict) and isinstance(a.get("message"), str)]


class Facts:
    """Everything the briefing states that comes from the mission itself."""

    def __init__(self, spec, mission):
        self.spec, self.mission = spec, mission
        self.faction = (spec.get("player") or {}).get("faction", "Boscali")
        self.units = {u["id"]: u for u in spec.get("units", []) if isinstance(u, dict) and "id" in u}
        self.events = [e for e in spec.get("events", []) if isinstance(e, dict) and "id" in e]
        self.by_id = {e["id"]: e for e in self.events}
        intent_ = spec.get("intent") if isinstance(spec.get("intent"), dict) else {}
        self.plan = {e["id"]: e for e in intent_.get("plan") or [] if isinstance(e, dict) and isinstance(e.get("id"), str)}   # the threat list (nomlib/plan.py)
        self.unit_for = {uid: u["for"] for uid, u in self.units.items() if isinstance(u.get("for"), (str, dict))}   # a plan id, or {type: plan id} for a mixed group
        self.pos = {}
        self.placed = []   # (unique name, type, faction, list, unit) of every unit in the built file
        for k in UNIT_LISTS:
            for u in mission.get(k, []):
                p = u.get("globalPosition") or {}
                if "UniqueName" in u and "x" in p and "z" in p:
                    self.pos[u["UniqueName"]] = (float(p["x"]), float(p["z"]))
                    self.placed.append((u["UniqueName"], u.get("type"), u.get("faction"), k, u))
        self.type_of = {name: typ for name, typ, *_ in self.placed}
        self._required = self._required_events()
        self.failure_events = [e for e in self.events if _ends(e, "Defeat")]
        # an event that only ends the mission in failure is something to prevent, never a phase the player ticks off
        self.phases = [e for e in self.events if trigger_kind(e) in PHASE_TRIGGERS and not e.get("hidden") and e.get("for", self.faction) == self.faction
                       and (_ends(e, "Victory") or not _ends(e, "Defeat"))]
        # bring units in later and the player finds out when it happens (DESIGN_SPEC C17)
        self.arrivals = {x: e for e in self.events for a in e.get("do", []) if isinstance(a, dict) and "spawn" in a for x in _list(a["spawn"])}   # unit id -> the event that brings it in
        # the mission's clock: the earliest Defeat timer that is not a deadline on one task (a phase starts or stops that one)
        lim = [e for e in self.events if self.at(e) is not None and trigger_kind(e) == "seconds" and _ends(e, "Defeat")
               and not any(self.task_deadline(p) is e for p in self.phases) and not (e.get("after") and self._acting("stop", e))]
        self.limit_event = min(lim, key=self.at) if lim else None
        self.limit = self.at(self.limit_event) if self.limit_event else None
        wins = [e for e in self.events if _ends(e, "Victory")]   # an end's result is what the player sees, whichever faction the event is for
        self.success_event = wins[0] if wins else None
        self.success_delay = float(_ends(self.success_event, "Victory")[0].get("delay", 0)) if wins else 0.0
        # a success timer: the mission is complete when the clock reaches it (hold out until relief arrives)
        hold = [e for e in self.events if self.at(e) is not None and trigger_kind(e) == "seconds" and _ends(e, "Victory")]
        self.hold_event = min(hold, key=self.at) if hold else None
        self.hold = self.at(self.hold_event) if self.hold_event else None

    def at(self, event):
        """The mission time in seconds at which the event fires, when the clock alone decides it (a timer, or a timer after such a timer); else None."""
        total, seen = 0.0, set()
        while event is not None and event["id"] not in seen:
            seen.add(event["id"])
            k = trigger_kind(event)
            if event.get("dormant") or k not in ("start", "seconds"):
                return None
            total += float(event["when"]["seconds"]) if k == "seconds" else 0.0
            if not event.get("after"):
                return total
            event = self.by_id.get(event["after"])
        return None

    # which events the mission's success depends on: the success event, what its events_done lists, what it waits for (after),
    # and for a dormant event whatever starts it; recursively
    def _required_events(self):
        starters = {}
        for e in self.events:
            for a in e.get("do", []):
                if isinstance(a, dict) and "start" in a:
                    for t in _list(a["start"]):
                        starters.setdefault(t, []).append(e["id"])
        need, todo = set(), [e["id"] for e in self.events if _ends(e, "Victory")]
        while todo:
            eid = todo.pop()
            if eid in need or eid not in self.by_id:
                continue
            need.add(eid)
            e = self.by_id[eid]
            todo += _list((e.get("when") or {}).get("events_done"))
            todo += _list(e.get("after"))
            if e.get("dormant"):
                todo += starters.get(eid, [])
        return need

    def required(self, event):
        return event["id"] in self._required

    # how specialised a task is ----------------------------------------------------------------------------------------------------------------
    def _acting(self, key, event):
        """Events whose actions list `event` under `key` (start or stop)."""
        return [e for e in self.events if any(isinstance(a, dict) and event["id"] in _list(a.get(key)) for a in e.get("do", []))]

    def task_deadline(self, event):
        """The Defeat timer tied to this phase (started by it, or stopped when it is done), or None: a deadline for this task alone."""
        for t in self.failure_events:
            if trigger_kind(t) != "seconds":
                continue
            if t["id"] in {x for a in event.get("do", []) if isinstance(a, dict) for x in _list(a.get("stop")) + _list(a.get("start"))}:
                return t
        return None

    def specialised(self, event):
        """Why this phase's instructions are unusual (a list of reasons; empty when it is the plain 'destroy these')."""
        why = []
        k = trigger_kind(event)
        if k in ("spot", "captured", "reached", "near_units", "sortie"):
            why.append({"spot": "a spotting task", "captured": "a capture", "reached": "a place to reach", "near_units": "a close approach",
                        "sortie": "a landing"}[k])
        n = len(self.rows_of(event))
        if n > 1 and (event.get("when") or {}).get("order", "all") in ("any", "some"):
            why.append("only some of its targets are needed")
        if event.get("after") or event.get("dormant"):
            why.append("it starts only after something else")
        if self.task_deadline(event):
            why.append("it has its own deadline")
        return why

    def returns_to_base(self):
        """True when a required phase is a landing or a place at the player's start or a friendly airbase: getting home is part of success."""
        st = self.start()
        homes = [(st["x"], st["z"])] if st else []
        for ab in self.spec.get("airbases", []):
            e = native_airbase(ab.get("name")) if isinstance(ab, dict) and ab.get("owner") == self.faction else None
            if e:
                c = e["stats"]["center"]
                homes.append((c["x"], c["z"]))
        for e in self.phases:
            if not self.required(e):
                continue
            k = trigger_kind(e)
            if k == "sortie":
                return True
            if k == "reached":
                pts = [(float(q["x"]), float(q["z"])) for q in _list((e.get("when") or {}).get("reached")) if isinstance(q, dict) and "x" in q and "z" in q]
                if any(math.dist(q, h) < 3000 for q in pts for h in homes):
                    return True
        return False

    def failure_kinds(self):
        """The ways this mission can fail, each {kind, text}: clock, return (get home before it), task (a deadline on one task),
        asset (a protected unit or area is lost)."""
        out = []
        titles = {e["id"]: e["id"] for e in self.events}
        for e in self.failure_events:
            k = trigger_kind(e)
            w = e.get("when") or {}
            owner = next((p for p in self.phases if self.task_deadline(p) is e), None)
            if k == "seconds" and owner is not None:
                out.append({"kind": "task", "text": f"{owner['id']} not done by {mmss(w['seconds'])} after it starts" if e.get("after") or e.get("dormant") else f"{owner['id']} not done by T+{mmss(w['seconds'])}"})
            elif k == "seconds" and e is self.limit_event:
                out.append({"kind": "return" if self.returns_to_base() else "clock",
                            "text": f"not back at base by T+{mmss(self.limit)}" if self.returns_to_base() else f"time limit T+{mmss(self.limit)}"})
            elif k == "seconds" and self.at(e) is not None:
                out.append({"kind": "clock", "text": f"time limit T+{mmss(self.at(e))}"})
            elif k == "seconds":
                out.append({"kind": "task", "text": f"{titles.get(e['id'])} at {_when_text(self, e, {})}"})
            elif k in ("destroyed", "captured"):
                ids = [str(x) for x in _list(w[k])]
                area = k == "captured" or any(self.units.get(x, {}).get("kind") in GROUP_KINDS + ("building",) for x in ids)
                out.append({"kind": "asset", "area": area, "text": " + ".join(ids) + (" lost" if area else " destroyed")})
            else:
                out.append({"kind": "other", "text": e["id"]})
        return out

    def protected(self):
        """Ids of the player's side whose loss ends the mission in failure: units, groups and airbases."""
        out = []
        for e in self.failure_events:
            for x in _list((e.get("when") or {}).get(trigger_kind(e))) if trigger_kind(e) in ("destroyed", "captured") else []:
                if isinstance(x, str) and x not in out and (self.units.get(x, {}).get("faction", self.faction) == self.faction):
                    out.append(x)
        return out

    # units -----------------------------------------------------------------------------------------------------------------------------------
    def members(self, uid):
        u = self.units.get(uid)
        if u and u.get("kind") in GROUP_KINDS:
            return [f"{uid}_{i}" for i in range(1, int(u.get("count", len(u.get("types") or [1]))) + 1)]
        return [uid]

    def position(self, uid):
        pts = [self.pos[m] for m in self.members(uid) if m in self.pos]
        if not pts:
            e = native_airbase(uid) if uid not in self.units else None
            return (e["stats"]["center"]["x"], e["stats"]["center"]["z"]) if e else None
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def unit_type(self, uid):
        u = self.units.get(uid)
        return (u.get("type") or (u["types"][0] if u.get("kind") == "convoy" and u.get("types") else None)) if u else None

    def count(self, uid):
        return len(self.members(uid))

    def types_in(self, uid):
        """{type key: how many} of a unit or group as built: a convoy or cluster can mix types (tanks with their air defence)."""
        out = {}
        for m in self.members(uid):
            t = self.type_of.get(m)
            if t:
                out[t] = out.get(t, 0) + 1
        return out

    def armed_types(self, uid):
        """The types of a unit or group that carry a weapon, as types_in."""
        return {t: n for t, n in self.types_in(uid).items() if self.weapons_of(t)}

    def type_label(self, uid):
        t = self.unit_type(uid)
        mixed = self.types_in(uid) if t else {}
        if len(mixed) > 1:
            return " + ".join(f"{n}x {short_name(k)}" if n > 1 else short_name(k) for k, n in mixed.items())
        name = unit_name(t) if t else uid
        n = self.count(uid)
        return f"{n}x {name}" if n > 1 else name

    def enemy_ids(self):
        return [uid for uid, u in self.units.items() if u.get("faction") and u.get("faction") != self.faction]

    # phases ----------------------------------------------------------------------------------------------------------------------------------
    def rows_of(self, event):
        """The checkable items of a phase: unit or airbase ids, or the event itself for a place-to-reach phase."""
        k = trigger_kind(event)
        if k in ROW_TRIGGERS:
            return [str(x) for x in _list(event["when"][k])]
        return [event["id"]]

    def row_position(self, event, rid):
        """Where a row's target is: the unit, the airbase to capture or the first point to reach; None when it has no fixed place."""
        k = trigger_kind(event)
        if k in ROW_TRIGGERS:
            return self.position(rid)
        if k == "reached":
            q = next((q for q in _list(event["when"][k]) if isinstance(q, dict) and "x" in q and "z" in q), None)
            return (float(q["x"]), float(q["z"])) if q else None
        return None

    def blind_launchers(self):
        """Placed StratoLance launchers with no radar truck near: none like it ever fired, so the map draws no range for them."""
        from nomlib import analysis
        return analysis.blind_launchers(analysis.units(self.mission))

    def late(self, uid):
        """True for a unit an event brings in after the opening: the brief does not give it away."""
        e = self.arrivals.get(uid)
        return e is not None and (self.at(e) is None or self.at(e) > OPENING_S)

    def shown_phases(self):
        """The phases the brief shows: all but an optional one whose every target arrives later."""
        return [e for e in self.phases if self.required(e) or not all(self.late(r) for r in self.rows_of(e))]

    def need_of(self, event, n_rows):
        order = (event.get("when") or {}).get("order", "all")
        return 1 if order == "any" else math.ceil(n_rows / 2) if order == "some" else n_rows

    # the start -------------------------------------------------------------------------------------------------------------------------------
    def start(self):
        """{label, x, z, rearm} of where the player starts: the air start, else a carrier of the player's side, else one of its airbases."""
        pa = (self.spec.get("player") or {}).get("aircraft")
        if isinstance(pa, dict):
            for name, typ, fac, kind, u in self.placed:
                if kind == "aircraft" and u.get("playerControlled"):
                    x, z = self.pos[name]
                    return {"label": "Air start", "airstart": True, "short": "START", "x": x, "z": z, "rearm": ""}
        for name, typ, fac, kind, u in self.placed:
            e = unit_entry(typ)
            if kind == "ships" and fac == self.faction and e and e.get("airbase"):
                x, z = self.pos[name]
                rearm = f"Land on the {e['name']} and come to a full stop." if "Rearms units nearby" in e.get("description", "") else ""
                return {"label": e["name"], "airstart": False, "short": "CARRIER" if e.get("game_type") in ("CV", "LHA", "LFD") else "BASE", "x": x, "z": z, "rearm": rearm}
        for ab in self.spec.get("airbases", []):
            e = native_airbase(ab.get("name")) if isinstance(ab, dict) and ab.get("owner") == self.faction else None
            if e:
                c = e["stats"]["center"]
                return {"label": e["name"], "airstart": False, "short": "BASE", "x": c["x"], "z": c["z"], "rearm": ""}
        return None

    def plan_of(self, name):
        """The plan entry a placed unit answers (its spec unit, or the group it is a member of, names it with for), or None."""
        uid = name if name in self.unit_for else re.sub(r"_\d+$", "", name)
        pid = self.unit_for.get(uid)
        return self.plan.get(pid.get(self.type_of.get(name)) if isinstance(pid, dict) else pid)

    def plan_rows(self):
        """Each plan entry's id, type, where and why, for the writer of the brief: why each threat is there."""
        from nomlib.plan import where_text
        return [{"id": e["id"], "side": e.get("side", ""), "type": e.get("type", ""), "where": where_text(e.get("where")), "why": e.get("why", "")} for e in self.plan.values()]

    def player_aircraft(self):
        pa = (self.spec.get("player") or {}).get("aircraft")
        return pa.get("type") if isinstance(pa, dict) else None

    def carried(self):
        """{catalog weapon name: rounds in all} on the aircraft the player starts the mission in (an air start), from the built file; {} otherwise."""
        from nomlib.loadouts import carried
        for name, typ, fac, kind, u in self.placed:
            if kind == "aircraft" and u.get("playerControlled"):
                keys = [(s or {}).get("Key", "") for s in (u.get("savedLoadout") or {}).get("Selected", [])]
                rounds = dict(carried(typ, keys))
                return {n: rounds.get(weapon_base(n)) for n in dict.fromkeys(mount_base(catalog()["weapons"][k]["name"]) for k in keys if k in catalog()["weapons"])
                        if weapon_base(n) in rounds}
        return {}

    # threats ---------------------------------------------------------------------------------------------------------------------------------
    def weapons_of(self, type_key):
        e = unit_entry(type_key)
        return ((e or {}).get("stats") or {}).get("weapons") or []

    def aa_weapons(self, type_key):
        return [w for w in self.weapons_of(type_key) if (w.get("roles") or {}).get("antiAir", 0) >= 0.3]

    def is_ir(self, type_key):
        return (unit_entry(type_key) or {}).get("game_type") == "IR_SAM"


def bearing(a, b):
    """Compass bearing in degrees from a to b (x east, z north)."""
    return (math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) + 360) % 360


def compass(deg):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((deg + 22.5) // 45) % 8]


def where(p, map_name="Terrain1"):
    """The game's own grid reference (Hi93: row Hi, column 93), or the coordinates in km outside the grid."""
    if not p:
        return "unknown"
    try:
        return grid.encode(p[0], p[1], map_name)
    except ValueError:
        return f"x {p[0] / 1000:.1f}, z {p[1] / 1000:.1f}"


# ---- the draft --------------------------------------------------------------------------------------------------------------------------------
HELP = {
    "variant": "auto (the engine picks), basic, standard or full; a user's request for one wins",
    "operation": "the operation's name without 'Operation', in capitals",
    "callsign": "a fitting pseudo callsign for the player, such as TRIDENT 1-1",
    "tags": "2-5 short tags for the line under the callsign: role (Air-to-Ground, Air-to-Air, Naval Strike, Surveillance only, Escort, CSAR), "
            "class (Conventional, Nuclear), focus (SEAD/DEAD, HVT, Interdiction, Defence)",
    "sitrep": "headline: one sentence. body: 1-3 short paragraphs of story (who, where, why it matters, what the strike opens up). "
              "note: the closing tip or fact, written straight in (no 'Intel:' or 'Hint:'); the page puts // before it",
    "aircraft": "name: a catalog aircraft name or key (fixed when the player starts in the air). why: one line. alt: an alternative or ''",
    "loadout": "1-5 weapons the aircraft can carry, by catalog name (ARAD-116, AGM-68 ...), each with what it is for; the engine adds the range",
    "roe": "1-5 suggested rules of engagement: lead (a few bold words) and text (one line)",
    "phases": "per phase (the objective's event id): title (short), story (the situation at that point), how (the suggested approach), "
              "pace (when it should be done, such as ~15:00; leave '' and the engine plans the times from the work and the distances), steps (2-4 sub-tasks of a specialised task, needed only when a smaller "
              "variant than the mission calls for is forced: they share the task's time)",
    "targets": "per target unit or group id: label (what the player calls it) and note (why it matters, 30 characters at most; '' to leave it out)",
    "sites": "optional names for places on the map: [{label: SITE A, at: a target or enemy unit id}]; the dot holding that unit gets the name, and a unit with no dot of its own (a site others strike) gets one",
    "rearm": "where and how to rearm, or '' when the player cannot",
    "surprises": "the page keeps later waves, arrivals and radio calls to itself: do not give them away in your words either",
    "success": "one sentence: what Mission Success takes",
    "failure": "one sentence: what Mission Failure is",
    "fills": "0-2 fill-ins for observations the player must note: [{key, label}]",
    "_plan": "the plan's entries (intent.plan): what each threat is, where it stands and why it is there, in the request's words. Tell the story from "
             "these: the sitrep says why the threats are there and the threat table shows each one's why; this list is ignored when the page is made",
    "words": "never win, lose, victory, defeat or succeed: only Mission Success and Mission Failure",
}


def draft(spec, mission):
    f = Facts(spec, mission)
    st = f.start()
    pa = f.player_aircraft()
    targets = {}
    for e in f.phases:
        if trigger_kind(e) in ("destroyed", "spot"):
            for uid in f.rows_of(e):
                targets[uid] = {"label": f.type_label(uid)[:30], "note": ""}
    return {
        "brief": 1,
        "mission": spec.get("name", ""),
        "_help": HELP,
        **({"_plan": f.plan_rows()} if f.plan else {}),
        "variant": "auto",
        "operation": re.sub(r"[_\-]+", " ", spec.get("name", "")).strip().upper()[:28] or W(" operation name"),
        "callsign": W(" callsign"),
        "tags": [W(" tag"), W(" tag")],
        "sitrep": {"headline": W(": one-line situation headline"), "body": [W(": the situation in 2-3 sentences")], "note": W(": one tip or fact for the pilot")},
        "aircraft": {"name": unit_name(pa) if pa else W(" aircraft name"), "why": W(": why this aircraft"), "alt": ""},
        "loadout": [{"weapon": w, "use": W(": when to use it")} for w in list(f.carried())[:5]] or [{"weapon": W(" weapon"), "use": W(": when to use it")}],
        "roe": [{"lead": W(" ROE lead-in"), "text": W(": the rule of engagement")}],
        "phases": {e["id"]: {"title": e["id"][:40], "story": W(": what this phase is for"), "how": W(": how the pilot does it"), "pace": ""} for e in f.phases},
        "targets": targets,
        "sites": [],
        "rearm": (st or {}).get("rearm", ""),
        "success": W(": what Mission Success is"),
        "failure": W(": what Mission Failure is"),
        "fills": [],
    }


# ---- checks -----------------------------------------------------------------------------------------------------------------------------------
NOT_TEXT = ("_help", "_plan", "mission", "variant", "key", "brief")   # fields that are identifiers, not words the player reads


def _strings(obj, path=""):
    """(path, text) of every string the player reads in a brief."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in NOT_TEXT or path.startswith(("phases", "targets")):
                yield from _strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


def schema_problems(brief):
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema is not installed (pip install -r requirements.txt)"]
    with open(SCHEMA, encoding="utf-8") as f:
        schema = json.load(f)
    out = []
    for err in sorted(jsonschema.Draft202012Validator(schema).iter_errors(brief), key=lambda e: list(e.absolute_path)):
        where_ = ".".join(str(p) for p in err.absolute_path) or "(top level)"
        out.append(f"{where_}: {err.message}")
    return out


def pick_variant(f):
    """auto: how specialised the tasks are decides, not the failure conditions alone (DESIGN_SPEC section 6). Returns (variant, reason).

    Full for a busy mission or for tasks with unusual instructions (two or more specialised tasks, or one with two reasons);
    Standard at least when any task is specialised or a protected asset, a deadline on one task or the return to base is a way to fail;
    Basic for a small plain mission."""
    req = [e for e in f.phases if f.required(e)]
    rows = sum(len(f.rows_of(e)) for e in f.shown_phases())
    req_rows = sum(len(f.rows_of(e)) for e in req)
    targets = {r for e in f.phases for r in f.rows_of(e)}
    armed = {t for u in f.enemy_ids() if u not in targets and not f.late(u) for t in f.armed_types(u)}
    kinds = f.failure_kinds()
    # the clock alone is what the clock shows; a protected asset, a deadline on one task or a return to base is an instruction
    fails = [k for k in kinds if k["kind"] in ("asset", "task", "return")]
    odd = [(e, f.specialised(e)) for e in f.phases]
    odd = [(e, w) for e, w in odd if w]
    deep = [e for e, w in odd if len(w) >= 2]
    if len(req) >= 3 or rows >= 7 or len(armed) >= 5 or len(fails) > 1 or len(odd) >= 2 or deep:
        why = [s for s, c in ((f"{len(req)} required phases", len(req) >= 3), (f"{rows} target rows", rows >= 7),
                              (f"{len(armed)} other types of armed enemy", len(armed) >= 5),
                              (f"{len(fails)} ways to fail", len(fails) > 1),
                              (f"{len(odd)} specialised tasks ({'; '.join(w[0] for e, w in odd)})", len(odd) >= 2),
                              (f"a task with unusual instructions ({'; '.join(odd[0][1])})" if deep else "", deep)) if c and s]
        return "full", ", ".join(why)
    if odd or fails:
        why = [f"a specialised task ({'; '.join(odd[0][1])})"] if odd else []
        why += [f"a way to fail: {fails[0]['text']}"] if fails else []
        return "standard", ", ".join(why)
    if len(f.phases) <= 2 and req_rows <= 5:
        return "basic", f"{len(f.phases)} phase(s), {req_rows} required target(s)"
    return "standard", f"{len(f.phases)} phases, {req_rows} required targets"


def _smaller(chosen, wanted):
    """True when the chosen variant is smaller than the one the mission calls for."""
    return VARIANTS.index(chosen) < VARIANTS.index(wanted)


def needs_steps(f, v, brief_v):
    """The specialised phases that must be broken into sub-tasks: the variant was forced (by the user or the brief) and is smaller than the
    one the mission calls for. Returns phase events."""
    if brief_v == "auto" or v == "full":
        return []
    return [e for e in f.phases if f.specialised(e) and _smaller(v, pick_variant(f)[0])]


def problems(spec, mission, brief, variant=None):
    """Every reason this brief cannot be rendered for this mission, all at once. variant: basic|standard|full|auto|None (the brief's)."""
    out = schema_problems(brief)
    if out:
        return out
    f = Facts(spec, mission)
    v = variant or brief.get("variant", "auto")
    brief_v = v
    if v == "auto":
        v = pick_variant(f)[0]
    for e in needs_steps(f, v, brief_v):
        steps = (brief.get("phases", {}).get(e["id"]) or {}).get("steps", [])
        if len(steps) < 2:
            out.append(f"phases.{e['id']}.steps: the {v} variant was asked for, but this task is specialised ({'; '.join(f.specialised(e))}): "
                       f"break it into 2-4 sub-tasks (steps) that fit the same time")
    for path, s in _strings(brief):
        if TODO_RE.match(s.strip()):
            out.append(f"{path}: still {s!r}: write it")
        elif BANNED.search(s):
            out.append(f"{path}: uses {BANNED.search(s).group(0)!r}: say Mission Success / Mission Failure (or success / failure) instead")
    if LABELLED.match(brief["sitrep"]["note"]):
        out.append("sitrep.note: starts with a label (Intel:, Hint:, Note: ...): go straight into the tip or fact")
    body = sum(len(x) for x in brief["sitrep"]["body"])
    if body > 650:
        out.append(f"sitrep.body: {body} characters in all; keep the paragraphs to 650 together")
    phase_ids = [e["id"] for e in f.phases]
    failing = {e["id"] for e in f.failure_events}   # briefs written when these were still shown as phases: said in warnings(), not refused
    for pid in brief.get("phases", {}):
        if pid not in phase_ids and pid not in failing:
            out.append(f"phases.{pid}: the mission has no phase with that id (phases: {', '.join(phase_ids) or 'none'})")
    for pid in phase_ids:
        p = brief.get("phases", {}).get(pid)
        if p is None:
            out.append(f"phases: {pid!r} is missing (every phase needs at least a title)")
            continue
        wanted = {"basic": ("story", "how"), "standard": ("how",), "full": ()}[v]
        for k in wanted:
            if not p.get(k, "").strip():
                out.append(f"phases.{pid}.{k}: the {v} variant shows it: write it")
        pace = p.get("pace", "")
        if pace and not re.fullmatch(r"~?\d{1,3}:[0-5]\d", pace):
            out.append(f"phases.{pid}.pace: {pace!r} is not a time such as ~15:00")
        elif pace and (f.limit or f.hold):
            if _seconds(pace) > (f.limit or f.hold):
                out.append(f"phases.{pid}.pace: {pace} is later than the {'limit' if f.limit else 'hold'} (T+{mmss(f.limit or f.hold)}): the mark would fall off the time bar")
        end = f.task_deadline(f.by_id[pid])
        if pace and re.fullmatch(r"~?\d{1,3}:[0-5]\d", pace) and end is not None and f.at(end) is not None and _seconds(pace) > f.at(end):
            out.append(f"phases.{pid}.pace: {pace} is later than this task's own deadline (T+{mmss(f.at(end))})")
    allowed = set(f.enemy_ids()) | {r for e in f.phases for r in f.rows_of(e)} | set(f.protected())
    for tid in brief.get("targets", {}):
        if tid not in allowed:
            out.append(f"targets.{tid}: not a target or enemy unit of this mission")
    for i, site in enumerate(brief.get("sites", [])):
        if site["at"] not in allowed:
            out.append(f"sites[{i}].at: {site['at']!r} is not a target or enemy unit of this mission")
    if v in ("standard", "full") and not brief.get("roe"):
        out.append(f"roe: the {v} variant shows the suggested rules of engagement: write 1-5")
    # the aircraft and what it can carry
    key, entry = find_aircraft(brief["aircraft"]["name"])
    fixed = f.player_aircraft()
    if not key:
        out.append(f"aircraft.name: {brief['aircraft']['name']!r} is not an aircraft in the catalog "
                   f"({', '.join(e['name'] for e in catalog()['aircraft'].values() if e['name'] != '???')})")
    else:
        if fixed and key != fixed:
            out.append(f"aircraft.name: the player flies the {unit_name(fixed)} in this mission (an air start), not the {entry['name']}")
        carried = aircraft_weapons(key)
        for i, item in enumerate(brief["loadout"]):
            if item["weapon"].strip().lower() not in carried and not TODO_RE.match(item["weapon"].strip()):
                out.append(f"loadout[{i}].weapon: the {entry['name']} cannot carry {item['weapon']!r} "
                           f"(it carries: {', '.join(sorted(n for n, _, _ in carried.values()))})")
    alt = brief["aircraft"].get("alt", "")
    if alt and not find_aircraft(alt)[0]:
        out.append(f"aircraft.alt: {alt!r} is not an aircraft in the catalog")
    return out


def warnings(spec, mission, brief, variant=None):
    """Things worth saying that do not stop the render."""
    out = []
    f = Facts(spec, mission)
    v = variant or brief.get("variant", "auto")
    if v in ("basic", "standard") and pick_variant(f)[0] == "full":
        out.append(f"the {v} variant was asked for, but this mission is busy ({pick_variant(f)[1]}): it may not fit one sheet; full is the roomiest")
    elif v != "auto" and _smaller(v, pick_variant(f)[0]):
        out.append(f"the {v} variant was asked for, but this mission calls for {pick_variant(f)[0]} ({pick_variant(f)[1]}): its specialised tasks are shown as sub-tasks")
    for e in f.failure_events:
        if e["id"] in brief.get("phases", {}) and e not in f.phases:
            out.append(f"phases.{e['id']}: this event ends the mission in failure, so it is shown under the ways to fail and not as a phase: its text is not used")
    shown = {r for e in f.phases for r in f.rows_of(e)} | set(f.protected()) | {x["at"] for x in brief.get("sites", [])}
    struck = {str(x) for e in f.events for a in _list(e.get("do")) if isinstance(a, dict) for x in _list(a.get("remove"))}
    unseen = [uid for uid in f.enemy_ids() if uid in struck and uid not in shown and not f.armed_types(uid) and not f.late(uid)]
    if unseen:
        out.append(f"sites: the mission strikes {', '.join(unseen)} by event, but the map does not show it: if the briefing speaks of the place, name it in sites")
    on_board = f.carried()
    if on_board:
        for item in brief.get("loadout", []):
            if item["weapon"].strip().lower() not in {n.lower() for n in on_board}:
                out.append(f"loadout: the player's aircraft does not carry {item['weapon']} at the start (it carries {', '.join(on_board)}): name what is on board, "
                           f"or say in its use that it needs a rearm")
    key, entry = find_aircraft(brief.get("aircraft", {}).get("name", ""))
    rank = ((mission.get("missionSettings") or {}).get("playerStartingRank"))
    if entry and rank is not None and not f.player_aircraft() and entry.get("rank", 0) > rank:
        out.append(f"the {entry['name']} needs rank {entry['rank']}; the player starts at rank {rank}")
    # a carrier that only operates rotary-wing and V/STOL aircraft (the Annex class) cannot launch a conventional jet
    st = f.start()
    if entry and st and not st.get("airstart") and not f.player_aircraft():
        ship = next((unit_entry(t) for n, t, fc, k, u in f.placed if k == "ships" and fc == f.faction and (unit_entry(t) or {}).get("name") == st["label"]), None)
        if ship and "rotary wing and V/STOL" in (ship.get("summary") or "") and not (entry.get("stats") or {}).get("vertical_landing"):
            out.append(f"the {st['label']} operates rotary-wing and V/STOL aircraft only; the {entry['name']} (no vertical landing) may not be able to launch from it")
    if not f.phases:
        out.append("the mission has no visible phase (destroy, reach, spot, capture ...): the briefing lists no targets")
    if f.limit is None and f.hold is None:
        out.append("the mission has no time limit that ends it in failure, and no success timer: the clock shows no limit")
    return out


# ---- the view: what a template is filled with --------------------------------------------------------------------------------------------
def _short(s, n):
    """s cut to at most n characters at a word boundary, with an ellipsis."""
    if len(s) <= n:
        return s
    cut = s[:n - 1]
    if " " in cut[n // 2:]:
        cut = cut[:cut.rindex(" ")]
    return cut.rstrip(" ,;:.\u2014-") + "\u2026"


def _names(f, ids, labels):
    """Units as the player knows them: the brief's label, else the type; the same type twice is counted (2x Boltstrike)."""
    out = {}
    for x in ids:
        base = labels.get(x) or (short_name(f.unit_type(x)) if f.unit_type(x) else unit_name(f.unit_type(re.sub(r"_\d+$", "", x)) or x))
        out[base] = out.get(base, 0) + (1 if labels.get(x) else f.count(x))
    return " + ".join(f"{n}x {b}" if n > 1 else b for b, n in out.items())


def _when_text(f, e, titles, labels=None, depth=0):
    """When an event fires, in the player's words: never the id of an event the player does not see."""
    labels = labels or {}
    k = trigger_kind(e)
    w = e.get("when") or {}
    if k == "start":
        return "On start"
    if f.at(e) is not None:
        return f"T+{mmss(f.at(e))}"
    if k == "seconds":
        prev = f.by_id.get(e.get("after"))
        return f"+{mmss(w['seconds'])} after {_when_text(f, prev, titles, labels, depth + 1)}" if prev and depth < 3 else f"+{mmss(w['seconds'])} after its cue"
    if e["id"] in titles:
        return f"{titles[e['id']]} done"
    if f.success_event is e:
        return "Mission success"
    if k == "events_done":
        parts = [f.by_id[x] for x in _list(w["events_done"]) if x in f.by_id]
        if parts and all(trigger_kind(p) == "destroyed" and p["id"] not in titles for p in parts):
            return _names(f, [str(x) for p in parts for x in _list(p["when"]["destroyed"])], labels) + " destroyed"
        return " + ".join(_when_text(f, p, titles, labels, depth + 1) for p in parts) if depth < 3 else "later"
    if k in ROW_TRIGGERS:
        return _names(f, [str(x) for x in _list(w[k])], labels) + {"destroyed": " destroyed", "spot": " spotted", "captured": " captured"}[k]
    return e["id"]


def _seconds(pace):
    """A brief's pacing mark (~15:00) as seconds."""
    m_, s_ = pace.lstrip("~").split(":")
    return int(m_) * 60 + int(s_)


def _call(text, n=150):
    """A scripted message: the whole text, and short forms for the page (the whole text shows on hover)."""
    first = re.match(r"^(.{25,}?[.!?])\s", text)   # a long message shows its first sentence
    shown = (first.group(1) + "…") if len(text) > 100 and first and len(first.group(1)) <= n else _short(text, n)
    return {"text": text, "short": shown, "tiny": _short(text, 70)}


def _map(f, rows, others, start, size, names, here, extra_keys):
    """The map on the page (briefmap.draw) and the pop-out one (briefmap.large) with the start, the targets (numbered as in the target list), the assets to protect, every other armed enemy
    and the air-defence rings. here(p) writes a position; extra_keys: {(unit id, type): row key} of the enemies listed as not required. Returns (svg, grid text, ring legend, the large map's SVG, its data)."""
    marks = [{"x": r["x"], "z": r["z"], "cls": "tgt" if r["req"] else "opt", "text": str(r["n"]), "name": names.get(r["unit"], ""),
              "title": r["label"], "ref": r["near"], "key": r["key"], "color": r["color"]} for r in rows if r["x"] is not None]
    for uid in f.protected():
        p = f.position(uid)
        if p:
            marks.append({"x": p[0], "z": p[1], "cls": "prot", "text": "", "name": names.get(uid) or "PROTECT", "title": f"Protect: {_names(f, [uid], {})}", "ref": here(p)})
    for uid in others:
        p = f.position(uid)
        if p:
            marks.append({"x": p[0], "z": p[1], "cls": "other", "text": "", "name": names.get(uid, ""), "title": _names(f, [uid], {}), "ref": here(p),
                          "key": " ".join(dict.fromkeys(extra_keys[(uid, t)] for t in f.armed_types(uid) if (uid, t) in extra_keys)), "color": ""})
    drawn = {r["unit"] for r in rows} | set(f.protected()) | set(others)
    for uid, label in names.items():   # a site the brief names that is no target of the player's: on the map all the same
        p = f.position(uid)
        if p and uid not in drawn and not f.late(uid):
            marks.append({"x": p[0], "z": p[1], "cls": "other", "text": "", "name": label, "title": _names(f, [uid], {}), "ref": here(p), "frame": True})
    # air-defence rings, one per type and site
    rings, seen = [], []
    blind = f.blind_launchers()
    row_key = {m: r["key"] for r in rows if r["kill"] for m in f.members(r["unit"])}   # a ring goes when the launchers it belongs to are down
    row_key.update({m: extra_keys[(uid, f.type_of.get(m))] for uid in others for m in f.members(uid) if (uid, f.type_of.get(m)) in extra_keys})
    for name, typ, fac, kind, u in f.placed:
        if fac == f.faction or name in blind or f.late(name) or f.late(re.sub(r"_\d+$", "", name)):
            continue
        launchers = [w for w in f.aa_weapons(typ) if w.get("kind") == "launcher"] if kind != "aircraft" else []
        if not launchers:
            continue
        w = max(launchers, key=lambda w: w["range_m"][1])
        p = f.pos[name]
        same = next((r for t, q, r in seen if t == typ and math.dist(p, q) < 1500), None)
        if same is None:
            same = {"x": p[0], "z": p[1], "r": w["range_m"][1], "ir": f.is_ir(typ), "weapon": w["name"], "keys": []}
            seen.append((typ, p, same))
            rings.append(same)
        same["keys"].append(row_key.get(name, ""))   # "": a launcher that is no target, so ticking never clears the ring
    bases = {}
    for ab in f.spec.get("airbases", []):
        e = native_airbase(ab.get("name")) if isinstance(ab, dict) else None
        if e and ab.get("owner"):
            bases[e["name"]] = "own" if ab["owner"] == f.faction else "enemy"
    where_ = f.spec.get("map", "")
    svg, grid_text, shown = briefmap.draw(where_, size, marks, start, rings, bases)
    world, data = briefmap.large(where_, marks, start, rings, bases)
    legend = [{"weapon": n, "range": f"{km(r)} km", "cls": "warn" if ir else "bad"} for r, n, ir in sorted({(r["r"], r["weapon"], r["ir"]) for r in shown})]
    data["legend"] = legend
    data["small"] = briefmap.frame_of(marks, start, size)
    return svg, grid_text, legend, world, data


def _full_map_height(b, n_rows, n_groups, calls, n_limfacs):
    """The height of Full's map drawing: it takes the room a mission with few rows and calls leaves on the sheet (an estimate, on the safe side;
    missionEngine.py brief renders again at the smallest size if the page does not fit)."""
    lines = lambda text, width: math.ceil(len(text) / width)
    side = max(sum(lines(r["lead"] + r["text"], 56) for r in b.get("roe", [])),
               lines(b["aircraft"]["name"] + b["aircraft"].get("why", "") + b["aircraft"].get("alt", ""), 48) + sum(lines(i["weapon"] + i["use"], 42) for i in b["loadout"]))
    ends = max(lines(b["success"], 54), lines(b["failure"], 54))
    used = 336 + 18.5 * n_rows + 15 * n_groups + 13.5 * sum(lines(c, 120) for c in calls) + 13 * (side + ends + n_limfacs)
    return round(max(MAP_SIZE["full"][1], min(480, (940 - used) * 580 / 328)))


# the time bar's label layout: labels sit under the bar, as near their marks as the room allows and roughly evenly spaced when
# crowded; a leader drops from each mark, runs across and down to its label (DESIGN_SPEC C10)
TB_WIDTH_PX = 700          # the narrowest bar a template draws (the labels' room is worked out against it)
TB_CHAR_PX = 4.9           # one character of the 8 px label font
TB_STEP_PX = 3             # vertical gap between two leaders' horizontal runs
OBJ_COLOURS = 12           # classes o1 to o12 (shared.css): one colour per objective, on the page, the map and the time bar


def _place(want, need):
    """Label centres (percent) as near `want` as possible without overlapping: each label is `need` percent wide, inside 0-100."""
    n = len(want)
    if not n:
        return [], []
    total = sum(need)
    if total > 100:   # more than fits: shrink every label in proportion and space them evenly
        need = [w * 100 / total for w in need]
    pos = list(want)
    for _ in range(50):
        pos[0] = max(pos[0], need[0] / 2)
        for i in range(1, n):
            pos[i] = max(pos[i], pos[i - 1] + (need[i - 1] + need[i]) / 2)
        pos[-1] = min(pos[-1], 100 - need[-1] / 2)
        for i in range(n - 2, -1, -1):
            pos[i] = min(pos[i], pos[i + 1] - (need[i] + need[i + 1]) / 2)
        if pos[0] >= need[0] / 2 - 1e-6:
            break
    return [round(p, 2) for p in pos], need


def _leaders(marks, slots):
    """Elbow leaders that never cross: (mark x, slot x) pairs in time order -> per label its run depth and the band height (px).
    Labels to the right of their mark: the earliest runs deepest; labels to the left: the latest runs deepest."""
    right = [i for i, (m, s) in enumerate(zip(marks, slots)) if s >= m]
    left = [i for i, (m, s) in enumerate(zip(marks, slots)) if s < m]
    depth = {}
    for rank, i in enumerate(right):
        depth[i] = len(right) - 1 - rank
    for rank, i in enumerate(left):
        depth[i] = rank
    levels = max(len(right), len(left), 1)
    ys = {i: 3 + TB_STEP_PX * d for i, d in depth.items()}
    return ys, 3 + TB_STEP_PX * levels + 3


def _timebar(f, phases):
    """The bar's data and the seconds it spans. Each required objective with a planned time owns the stretch from the one before it to that time;
    optional objectives are not on it."""
    timed = sorted((p for p in phases if p["due_s"] and p["required"]), key=lambda p: p["due_s"])
    # the limit or the hold; with neither, a little past the last planned time (DESIGN_SPEC section 8)
    scale = f.limit or f.hold or max([p["due_s"] * 1.1 for p in timed] or [3600.0])
    step = 300 if scale <= 1800 else 600 if scale <= 5400 else 900 if scale <= 10800 else 1800
    ticks = []
    t = 0
    while t < scale - 1:
        ticks.append({"pct": f"{100 * t / scale:.2f}", "label": mmss(t), "cls": "first" if t == 0 else ""})
        t += step
    if not f.limit and not f.hold:
        ticks.append({"pct": "100", "label": mmss(scale), "cls": "last"})
    segments, events, last = [], [], 0.0
    for p in timed:
        same = [q for q in timed if q["due_s"] == p["due_s"]]   # objectives planned for the same time share the stretch up to it
        at = min(float(p["due_s"]), scale)
        said = f"{p['mark']}: {p['title']}, planned by T+{mmss(at)}"
        segments.append({"id": p["id"], "left": f"{100 * (last + (at - last) * same.index(p) / len(same)) / scale:.2f}", "width": f"{100 * (at - last) / len(same) / scale:.2f}", "cls": p["color"], "title": said})
        events.append({"pct": f"{100 * at / scale:.2f}", "label": f"{mmss(at)} {p['mark']}", "title": said, "cls": f"pace {p['color']}", "id": p["id"]})
        if p is same[-1]:
            last = at
    if f.limit:
        events.append({"pct": "100.00", "label": f"{mmss(f.limit)} LIMIT", "title": "time limit: mission failure", "cls": "limit", "id": ""})
    elif f.hold:
        events.append({"pct": "100.00", "label": f"{mmss(f.hold)} HOLD", "title": "hold until here: mission success", "cls": "hold", "id": ""})
    named = [e for e in events if e["label"]]
    want = [float(e["pct"]) for e in named]
    need = [100 * (len(e["label"]) * TB_CHAR_PX + 10) / TB_WIDTH_PX for e in named]
    slots, room = _place(want, need) if named else ([], [])
    ys, band = _leaders(want, slots)
    labels, legs = [], []
    for i, (e, x, w) in enumerate(zip(named, slots, room)):
        m, y = float(e["pct"]), ys[i]
        labels.append({"slot": f"{x:.2f}", "w": f"{w:.2f}", "label": e["label"], "title": e["title"], "cls": e["cls"], "id": e["id"]})
        for x1, y1, x2, y2 in ((m, 0, m, y), (m, y, x, y), (x, y, x, band)):
            if (x1, y1) != (x2, y2):
                legs.append({"x1": f"{x1:.2f}", "y1": y1, "x2": f"{x2:.2f}", "y2": y2, "cls": e["cls"], "id": e["id"]})
    return {"ticks": ticks, "segments": segments, "events": events, "labels": labels, "legs": legs, "band": band}, scale


def view(spec, mission, brief, variant=None, small_map=False):
    """The data the templates are filled with. Call problems() first: this assumes a brief that passed. small_map: Full's map at its smallest."""
    f = Facts(spec, mission)
    b = copy.deepcopy(brief)
    v = variant or b.get("variant", "auto")
    reason = "chosen in the brief" if not variant and v != "auto" else "chosen on the command line" if variant and variant != "auto" else ""
    if v == "auto":
        v, reason = pick_variant(f)
        reason = "auto: " + reason
    start = f.start()
    titles = {e["id"]: b["phases"].get(e["id"], {}).get("title", e["id"]) for e in f.phases}
    labels = {uid: t["label"] for uid, t in b["targets"].items() if t.get("label") and t["label"] != f.type_label(uid)[:30]}   # what the player calls them
    here = lambda p: where(p, spec.get("map", ""))
    written = {e["id"]: _seconds(b["phases"][e["id"]]["pace"]) for e in f.phases if b["phases"].get(e["id"], {}).get("pace")}
    planned = timeplan.deadlines(f, written)
    split = {e["id"] for e in needs_steps(f, v, variant or brief.get("variant", "auto"))}   # tasks shown as sub-tasks in a smaller layout

    # targets in phase order; required phases are numbered 1, 2 ...
    phase_ids = {r for e in f.phases for r in f.rows_of(e)}
    guards = [uid for uid in f.enemy_ids() if uid not in phase_ids and f.armed_types(uid) and not f.late(uid)]
    phases, rows, n, pn = [], [], 0, 0
    for i, e in enumerate(f.shown_phases(), 1):
        req = f.required(e)
        pn += 1 if req else 0
        bp = b["phases"][e["id"]]
        color = f"o{(i - 1) % OBJ_COLOURS + 1}"
        prow = []
        for j, rid in enumerate(f.rows_of(e), 1):
            k = trigger_kind(e)
            unit_row = k in ("destroyed", "spot") and rid in f.units
            late = "arrives later" if unit_row and f.late(rid) else ""   # a target to destroy all the same: when and where stays unsaid
            p = None if late else f.row_position(e, rid)
            bt = b["targets"].get(rid, {})
            if req:
                n += 1
            defended = []
            if p:
                for g in guards:
                    q = f.position(g)
                    if q and math.dist(p, q) < 3000:
                        defended += [name for name in dict.fromkeys(short_name(t) for t in f.armed_types(g)) if name not in defended]
            defenders = " + ".join(defended)
            if len(defenders) > 28:   # the Defended cell is narrow: the first names and how many more kinds
                fit = next(i for i in range(len(defended) - 1, 0, -1) if i == 1 or len(" + ".join(defended[:i])) <= 25)
                defenders = " + ".join(defended[:fit]) + f" +{len(defended) - fit}"
            prow.append({
                "key": f"t{i}_{j}", "n": n if req else "", "req": req, "color": color,
                "label": bt.get("label") or (f.type_label(rid) if unit_row else titles[e["id"]] if k not in ROW_TRIGGERS else rid),
                "unit": rid if unit_row else "", "kill": unit_row and k == "destroyed", "near": here(p) if p else "", "x": p[0] if p else None, "z": p[1] if p else None,
                "note": bt.get("note", ""), "has_note": bool(bt.get("note")),
                "defended": late or defenders or "\u2014", "has_defended": bool(late or defended),
                "detail": " \u00b7 ".join(t for t in (here(p) if p else "", late, "guard: " + defenders if defended else "") if t)})
        steps = bp.get("steps", []) if e["id"] in split else []
        if steps and len(prow) == 1:
            # one task, several sub-tasks in the same time envelope: each step is a row, and the task is done when all are
            first = prow[0]
            n -= 1 if req else 0
            prow = []
            for j, step in enumerate(steps, 1):
                n += 1 if req else 0
                prow.append(dict(first, step=True, key=f"t{i}_{j}", n=n if req else "", label=step, note="", has_note=False, detail="",
                                 x=first["x"] if j == 1 else None, z=first["z"] if j == 1 else None, near=first["near"] if j == 1 else ""))
        elif steps:
            bp = dict(bp, how=_short((bp.get("how", "") + " Sub-tasks: " + "; ".join(steps) + ".").strip(), 200))
        rows += prow
        due = planned.get(e["id"]) if req else written.get(e["id"])
        pace = bp.get("pace", "") or (f"by {mmss(due)}" if due else "")
        phases.append({"id": f"p{i}", "event": e["id"], "num": pn if req else "", "required": req, "optional": not req,
                       "label": f"PHASE {pn}" if req else "OPTIONAL", "title": bp["title"], "mark": f"PHASE {pn}" if req else "OPT",
                       "story": bp.get("story", ""), "how": bp.get("how", ""), "has_story": bool(bp.get("story")), "has_how": bool(bp.get("how")),
                       "pace": pace, "due_s": due, "has_pace": bool(pace), "color": color,
                       "rows": prow, "need": f.need_of(e, len(prow)),
                       "need_text": "" if f.need_of(e, len(prow)) == len(prow) else f"any {f.need_of(e, len(prow))} of {len(prow)}"})
    # every other armed enemy, one row per type (and per name the brief gives), the longest reach first
    kept, blind = {}, f.blind_launchers()
    for uid in guards:
        armed = f.armed_types(uid)
        for typ in armed:   # a mixed group gets a row per type, so that its air defence is not taken for another tank
            label = labels.get(uid)
            kept.setdefault((f"{label}: {short_name(typ)}" if label and len(armed) > 1 else label or short_name(typ), typ), []).append(uid)
    extras = []
    for (label, typ), uids in kept.items():
        aa = f.aa_weapons(typ) or f.weapons_of(typ)
        w = max(aa, key=lambda w: w["range_m"][1]) if aa else None
        n_units = sum(f.armed_types(u)[typ] for u in uids)
        spots = list(dict.fromkeys(here(f.position(u)) for u in uids if f.position(u)))
        silent = all(m in blind for u in uids for m in f.members(u))
        note = next((b["targets"][u]["note"] for u in uids if b["targets"].get(u, {}).get("note")), "") or ("no radar: should not fire" if silent else f"{w['name']} {range_text(w['range_m'])}" if w else "")
        extras.append({"color": "", "ids": [(u, typ) for u in uids], "reach": w["range_m"][1] if w else 0, "n": "", "req": False, "label": f"{n_units}x {label}" if n_units > 1 else label, "unit": ", ".join(uids),
                       "near": ", ".join(spots[:2]) + (f" +{len(spots) - 2}" if len(spots) > 2 else ""), "spots": ", ".join(spots),
                       "note": note, "has_note": True})
    extras.sort(key=lambda x: -x["reach"])
    extras = [dict(x, key=f"x{i}") for i, x in enumerate(extras, 1)]
    if len(extras) > 9:   # the shortest reaches share the last row, so that nothing is left out unsaid
        rest = extras[8:]
        extras = extras[:8] + [dict(rest[0], ids=[i for x in rest for i in x["ids"]], label="Others", near="", spots="", unit=", ".join(x["unit"] for x in rest), note=_short(", ".join(dict.fromkeys(x["label"] for x in rest)), 32))]

    # threats: enemy units with weapons, by type
    threats = {}
    for name, typ, fac, kind, u in f.placed:
        if fac == f.faction or fac is None or f.late(name) or f.late(re.sub(r"_\d+$", "", name)):
            continue
        ws = f.aa_weapons(typ) or f.weapons_of(typ)
        if not ws:
            continue
        t = threats.setdefault(typ, {"name": short_name(typ), "count": 0, "ws": ws, "why": []})
        t["count"] += 1
        pe = f.plan_of(name)
        if pe and pe.get("why") and pe["why"] not in t["why"]:
            t["why"].append(pe["why"])
    threat_rows = []
    for typ, t in sorted(threats.items(), key=lambda kv: -max(w["range_m"][1] for w in kv[1]["ws"])):
        w = max(t["ws"], key=lambda w: w["range_m"][1])
        threat_rows.append({"name": t["name"], "count": t["count"], "multi": t["count"] > 1, "weapon": w["name"], "show_weapon": w["name"].lower() not in t["name"].lower(),
                            "range": range_text(w["range_m"]), "air": (w.get("roles") or {}).get("antiAir", 0) >= 0.3,
                            "why": "; ".join(t["why"]), "has_why": bool(t["why"])})
    threat_rows = threat_rows[:8]

    # the calls of the mission's opening; every later call and arrival is left for the player to find out
    start_calls = [_call(m) for e in sorted((e for e in f.events if f.at(e) is not None and f.at(e) <= OPENING_S), key=f.at) for m in _messages(e)]

    # loadout with catalog ranges
    key, entry = find_aircraft(b["aircraft"]["name"])
    carried = aircraft_weapons(key)
    on_board = f.carried()
    loadout = []
    for item in b["loadout"]:
        name, cat, rng = carried[item["weapon"].strip().lower()]
        n_rounds = on_board.get(name)
        loadout.append({"weapon": f"{n_rounds:g}x {name}" if n_rounds and not re.search(r"\d+ rounds|\d+mm", name) else name, "range": range_text(rng), "use": item["use"], "sep": "; "})
    if loadout:
        loadout[-1]["sep"] = ""   # for a template that runs the weapons together on one line
    alt_key, alt_entry = find_aircraft(b["aircraft"].get("alt", ""))

    # distance from the start to the first required target
    first = next((r for r in rows if r["req"] and r["x"] is not None), None)
    to = None
    if start and first:
        d = math.dist((start["x"], start["z"]), (first["x"], first["z"]))
        brg = bearing((start["x"], start["z"]), (first["x"], first["z"]))
        to = {"km": km(d), "brg": f"{brg:03.0f}", "dir": compass(brg)}

    # limiting factors
    limfacs = []
    kinds = f.failure_kinds()
    if f.limit:
        if f.returns_to_base():
            limfacs.append({"lead": f"T+{mmss(f.limit)}", "text": "time limit: Mission Failure if the aircraft is not back at base by then"})
        else:
            limfacs.append({"lead": f"T+{mmss(f.limit)}", "text": "time limit: Mission Failure if Mission Success has not been reached"})
    elif f.hold:
        limfacs.append({"lead": f"T+{mmss(f.hold)}", "text": "hold: Mission Success if no failure condition has occurred by then"})
    for e, kind in zip(f.failure_events, kinds):
        if e is f.limit_event or (f.limit and (f.at(e) or 0) >= f.limit):   # a later clock never runs out
            continue
        if kind["kind"] == "task":
            limfacs.append({"lead": "TASK", "text": kind["text"] + ": Mission Failure"})
            continue
        k = trigger_kind(e)
        w = e.get("when") or {}
        if k == "destroyed":
            text = " + ".join(labels.get(x) or f.type_label(x) for x in _list(w["destroyed"])) + " destroyed: Mission Failure"
        elif k == "captured":
            text = " + ".join(str(x) for x in _list(w["captured"])) + " captured: Mission Failure"
        else:
            text = f"{titles.get(e['id'], e['id'])}: Mission Failure"
        limfacs.append({"lead": "PROTECT" if kind["kind"] == "asset" else "FAIL", "text": text})
    if b.get("rearm"):
        limfacs.append({"lead": "REARM", "text": b["rearm"]})
    kills_only = all(trigger_kind(e) == "destroyed" for e in f.phases)   # else some tasks are captures, places to reach, landings ...
    success_when = (f"at T+{mmss(f.hold)}" if f.success_event is f.hold_event and f.hold else f"+{f.success_delay:g} s" if f.success_delay
                    else "on the kill" if kills_only else "at once")
    success_ends = f"The mission ends {f.success_delay:g} s later." if f.success_delay else "The mission ends at once."
    names = {x["at"]: x["label"] for x in b.get("sites", [])}
    dense = len(rows) + len(extras) > 12
    size = MAP_SIZE[v]
    if v == "full" and not small_map:
        size = (size[0], _full_map_height(b, len(rows) + len(extras), len(phases) + bool(extras), [c["text"] for c in start_calls], len(limfacs)), size[2])
    map_svg, grid_text, legend, map_world, map_data = _map(f, rows, guards, start, size, names, here, {i: x["key"] for x in extras for i in x["ids"]})
    timebar, scale = _timebar(f, phases)
    mission_name = spec.get("name", "mission")
    ids = {p["event"]: p["id"] for p in phases}
    data = {"track": track(f, mission_name, ids, phases, extras), "key": f"nobrief:{mission_name}:{v}", "limit": f.limit or f.hold, "kind": "limit" if f.limit else "hold" if f.hold else "", "scale": scale,
            "phases": [{"id": p["id"], "need": p["need"], "rows": [r["key"] for r in p["rows"]], "required": p["required"], "mark": p["mark"], "title": p["title"],
                        "color": p["color"], "due": p["due_s"]} for p in phases],
            "names": {r["key"]: f"{r['n']} {r['label']}".strip() for r in rows}}
    script_json = lambda d: json.dumps(d).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    tags = b["tags"]
    return {
        "variant": v, "variant_reason": reason, "head_white": v == "standard",
        "title": f"{string.capwords(b['operation'])} Briefing",
        "operation": b["operation"], "callsign": b["callsign"], "tags": tags,
        "sitrep": {"headline": b["sitrep"]["headline"], "body": b["sitrep"]["body"], "note": b["sitrep"]["note"]},
        "kills_only": kills_only, "fixed_loadout": bool(on_board), "grew": size[1] > MAP_SIZE[v][1],
        "start": {"label": start["label"] if start else "\u2014", "where": here((start["x"], start["z"])) if start else "", "has": bool(start),
                  "airstart": bool(start and start.get("airstart"))},
        "to_target": to or {"km": "\u2014", "brg": "\u2014", "dir": ""}, "has_to_target": bool(to),
        "limit": _limit_view(f),
        "success_when": success_when, "success_ends": success_ends,
        "dense": dense,
        "aircraft": {"name": entry["name"], "why": b["aircraft"].get("why", ""), "alt": alt_entry["name"] if alt_entry else "", "has_alt": bool(alt_entry),
                     "rank": entry.get("rank", "")},
        "loadout": loadout, "roe": b.get("roe", []),
        "phases": phases, "required_phases": [p for p in phases if p["required"]], "optional_phases": [p for p in phases if p["optional"]],
        "rows": rows, "required_rows": [r for r in rows if r["req"]], "n_required": sum(1 for r in rows if r["req"]),
        "extras": extras, "has_extras": bool(extras),
        "threats": threat_rows, "has_threats": bool(threat_rows),
        "start_calls": start_calls, "has_start_calls": bool(start_calls),
        "limfacs": limfacs,
        "rearm": b.get("rearm", ""), "has_rearm": bool(b.get("rearm")),
        "success": b["success"], "failure": b["failure"],
        "fills": b.get("fills", []), "has_fills": bool(b.get("fills")),
        "map_svg": map_svg, "map_grid": grid_text, "map_legend": legend,
        "timebar": timebar, "data_json": script_json(data), "map_world": map_world, "map_json": script_json(map_data),
        "map_name": _map_name(spec.get("map", "")), "faction": f.faction,
    }


# ---- marking from the game's recording ----------------------------------------------------------------------------------------------------------
RECORDING_COLOUR = {"Boscali": "Violet", "Primeva": "Orange"}   # how the game's recorder shows a faction (fact replay.builtin-recorder)
PLACED_M, FLYING_M, AIRBASE_M = 60, 400, 1500   # how far from its place a unit may first be seen (an aircraft is already moving), and how far an airbase's buildings stand


def gate(f, event, ids, seen=()):
    """When the event starts, for the page: {"p": objectives done first, "t": seconds after them}; None when the recording cannot tell."""
    if event["id"] in seen:
        return None
    seen = seen + (event["id"],)
    if event.get("dormant"):
        by = f._acting("start", event)
        return _ending(f, by[0], ids, seen) if len(by) == 1 else None
    return _ending(f, f.by_id[event["after"]], ids, seen) if event.get("after") in f.by_id else None if event.get("after") else {"p": [], "t": 0}


def _ending(f, event, ids, seen):
    if event["id"] in ids:
        return {"p": [ids[event["id"]]], "t": 0}
    k, w = trigger_kind(event), event.get("when") or {}
    if k == "events_done" and w.get("order", "all") == "all":
        all_ = [_ending(f, f.by_id[x], ids, seen) if x in f.by_id else None for x in _list(w[k])]
        return None if None in all_ else {"p": sorted({p for g in all_ for p in g["p"]}), "t": max((g["t"] for g in all_), default=0)}
    if k in ("start", "seconds"):
        g = gate(f, event, ids, seen)
        return g and {"p": g["p"], "t": g["t"] + (float(w["seconds"]) if k == "seconds" else 0)}
    return None


def track(f, name, ids, phases, extras):
    """What recording.js looks for in the game's recording, per row of the page (its header describes the format). A row it cannot see there
    (spotting, a sortie, sub-tasks, a place whose start is not known) is left out and named in "manual"."""
    kinds = {n: k for n, _, _, k, _ in f.placed}
    member = lambda m: [f.type_of[m], round(f.pos[m][0], 1), round(f.pos[m][1], 1), FLYING_M if kinds[m] == "aircraft" else PLACED_M]
    units = lambda uid, typ=None: [member(m) for m in f.members(uid) if m in f.pos and typ in (None, f.type_of[m])]
    points = {o.get("UniqueName"): o.get("waypoints") or [] for o in f.mission.get("objectives", []) if o.get("Type") == "ReachWaypoints"}
    rows, manual = {}, []
    for p in phases:
        e = f.by_id[p["event"]]
        k, w = trigger_kind(e), e.get("when") or {}
        got = {}
        if not any(r.get("step") for r in p["rows"]):
            for r, rid in zip(p["rows"], f.rows_of(e)):
                if k == "destroyed" and units(rid) and len(units(rid)) == f.count(rid):
                    got[r["key"]] = {"k": "gone", "m": units(rid)}
                elif k == "captured" and f.position(rid):
                    x, z = f.position(rid)
                    got[r["key"]] = {"k": "own", "x": round(x), "z": round(z), "r": AIRBASE_M}
                elif k in ("reached", "near_units"):
                    g = gate(f, e, ids)
                    if g is None:
                        continue
                    if k == "reached" and points.get(e["id"]):
                        m = [[round(q["Position"][c], 1) for c in "xyz"] + [q["Range"]] for q in points[e["id"]]]
                        got[r["key"]] = {"k": "reach", "m": m, "order": w.get("order", "in_order"), "need": f.need_of(e, len(m)), "gate": g}
                    elif k == "near_units":
                        m = [u for uid in _list(w[k].get("units")) for u in units(uid)]
                        if m:
                            got[r["key"]] = {"k": "near", "m": m, "r": float(w[k].get("range", 4000)), "need": 1, "gate": g}
        if len(got) < len(p["rows"]):
            manual.append(p["title"])
        rows.update(got)
    for x in extras:
        m = [u for uid, typ in x["ids"] for u in units(uid, typ)]
        if m:
            rows[x["key"]] = {"k": "gone", "m": m}
    return {"title": name, "ours": RECORDING_COLOUR.get(f.faction, "Grey"), "rows": rows, "manual": ", ".join(manual)}


def _limit_view(f):
    """The clock's deadline: a time limit (mission failure at it) or a hold (mission success at it), and the words the templates use for it."""
    if f.limit:
        return {"has": True, "kind": "limit", "text": mmss(f.limit), "label": "LIMIT", "title": "Time limit", "btitle": "Mission failure at the limit", "tone": "bad", "btone": "acc", "beat": "end", "cls": "end", "strip": "TIME LIMIT",
                "line": "Mission failure if mission success has not been reached.", "note": "hard stop"}
    if f.hold:
        return {"has": True, "kind": "hold", "text": mmss(f.hold), "label": "HOLD", "title": "Hold until relief", "btitle": "Hold until relief", "tone": "ok", "btone": "ok", "beat": "go", "cls": "go", "strip": "HOLD UNTIL",
                "line": "Mission success if no failure condition has occurred by then.", "note": "relief"}
    return {"has": False, "kind": "", "text": "", "label": "", "title": "", "btitle": "", "tone": "", "btone": "", "beat": "", "cls": "", "line": "", "note": "", "strip": "TIME LIMIT"}


def _map_name(key):
    try:
        import maps
        return maps.display_name(key) or key
    except Exception:
        return key


# ---- render -----------------------------------------------------------------------------------------------------------------------------------
LINK_CSS = '<link rel="stylesheet" href="partials/shared.css">'
LINK_JS = '<script src="partials/shared.js"></script>'   # recording.js goes in before it: a skeleton opened as it is does without


SECTION_COMMENT = re.compile(r"<!--([#^/])([\w.]+)-->")


def prepare(text):
    """A template ready to parse: section tags written as comments (<!--#name--> ... <!--/name-->, so that a skeleton opened in a browser shows
    each loop body once, readable) become {{#name}} ... {{/name}}, then the explanation comments are removed."""
    return strip_comments(SECTION_COMMENT.sub(lambda m: "{{" + m.group(1) + m.group(2) + "}}", text))


def strip_comments(text):
    """The template without its <!-- --> comments (and the spaces before them; a comment alone on its line takes the line)."""
    comment = r"<!--(?:(?!-->).)*-->"   # one comment, never running past its own end
    text = re.sub(r"^[ \t]*" + comment + r"[ \t]*\n", "", text, flags=re.S | re.M)
    return re.sub(r"[ \t]*" + comment, "", text, flags=re.S)


def template_text(variant, folder=None):
    with open(os.path.join(folder or TEMPLATES, FILES[variant]), encoding="utf-8") as fh:
        return fh.read()


def render(data, variant=None, folder=None):
    """The finished page: the template filled, the shared CSS and JS inlined, the template's explanation comments removed."""
    folder = folder or TEMPLATES
    variant = variant or data["variant"]
    text = template_text(variant, folder)
    for link in (LINK_CSS, LINK_JS):
        if text.count(link) != 1:
            raise TemplateError(f"{FILES[variant]} must hold {link} exactly once")
    text = prepare(text)   # the explanation comments are for whoever edits the template (they may quote placeholders)
    page = fill(text, data)
    with open(os.path.join(folder, "partials", "shared.css"), encoding="utf-8") as fh:
        css = fh.read()
    with open(os.path.join(folder, "partials", "shared.js"), encoding="utf-8") as fh:
        js = fh.read()
    with open(os.path.join(folder, "partials", "recording.js"), encoding="utf-8") as fh:
        js = fh.read() + js
    page = page.replace(LINK_CSS, "<style>\n" + css + "</style>").replace(LINK_JS, "<script>\n" + js + "</script>")
    return page


# ---- the fit check: one sheet, nothing clipped ------------------------------------------------------------------------------------------------
def find_browser():
    env = os.environ.get("NO_BROWSER")
    if env:
        return env if os.path.isfile(env) or shutil.which(env) else None
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if os.path.isfile(p):
            return p
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(name):
            return shutil.which(name)
    return None


def check_fit(path, browser=None):
    """("ok" | "overflow" | "not checked", detail): load the page in a headless browser, read the page's own fit check, print it to PDF
    and count the pages."""
    browser = browser or find_browser()
    if not browser:
        return "not checked", "no Chrome or Edge found (set NO_BROWSER to one to check that the page fits one sheet)"
    url = pathlib.Path(path).resolve().as_uri()   # the long, encoded path (a short 8.3 name such as SNOWBL~1 does not load)
    with tempfile.TemporaryDirectory(prefix="nobrief-") as tmp:
        base = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", f"--user-data-dir={os.path.join(tmp, 'p')}",
                "--window-size=1200,1700", "--virtual-time-budget=5000"]
        try:
            dom = subprocess.run(base + ["--dump-dom", url], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
            pdf = os.path.join(tmp, "page.pdf")
            subprocess.run(base + ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", url], capture_output=True, timeout=90)
            with open(pdf, "rb") as fh:
                pages = len(re.findall(rb"/Type\s*/Page[^s]", fh.read()))
        except (OSError, subprocess.SubprocessError) as e:
            return "not checked", f"the browser could not be run ({e})"
    m = re.search(r'<html[^>]*\bdata-fit="(\w+)"', dom)
    if not m:
        return "not checked", "the page's script did not run in the browser"
    if m.group(1) != "ok":
        w = re.search(r'<div id="fit-warn"[^>]*>(.*?)</div>', dom, re.S)
        return "overflow", html.unescape(w.group(1)) if w else "something does not fit"
    if pages != 1:
        return "overflow", f"it prints on {pages} pages, not 1"
    return "ok", "one sheet, nothing clipped"


def load_json(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def write_text(path, text):
    atomicio.write_text(path, text)
