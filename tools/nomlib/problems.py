"""Problems a harness can feed back: every compile, edit and verify problem carries a path, a rule id and a one-line fix.

    from nomlib.problems import Problem, as_dict, BUCKET
    p = Problem("units[3]", "type='MBT9' is not a vehicle key", "unknown-key", "use a catalog key (catalogUse.py find WORDS)")
    str(p)        # "units[3]: type='MBT9' is not a vehicle key"   (the prose for people; a Problem is a str)
    as_dict(p)    # {"path": "units[3]", "id": None, "rule": "unknown-key", "message": ..., "fix": ..., "bucket": "referential", "text": ...}

`path` is where the problem is: `units[3]` (with the unit id in `id` when known), `events[2].do[0]`, `player.aircraft`, `intent.plan[1]`, or for a
problem of the built mission the names of the units or objectives it is about. `rule` is one of RULES below or a rule id of rules.json (the
validator's own). BUCKET gives each rule its evaluation bucket (tools/evaluate.py): schema, spatial or referential.
"""
import re

# rule id -> (bucket, default one-line fix). The compiler passes a more specific fix where it has one.
RULES = {
    # shape: the spec or an entry is not in the form the format gives
    "spec-shape": ("schema", "give each section the type the spec format gives (library/components/)"),
    "unknown-field": ("schema", "remove the field or correct its spelling (the message lists the fields)"),
    "missing-field": ("schema", "add the required field"),
    "wrong-type": ("schema", "give the value the type the field takes"),
    "bad-value": ("schema", "use one of the values the message lists"),
    "bad-id": ("schema", "use letters, digits, space and _ . - (at most 60 characters, starting with a letter or digit)"),
    "duplicate-id": ("schema", "give each unit, group and event its own id"),
    "event-trigger": ("schema", "give 'when' exactly one trigger (catalogUse.py guide lists them)"),
    "event-action": ("schema", "give each action exactly one action key (catalogUse.py guide lists them)"),
    "intent-shape": ("schema", "fix the intent block's shape (REFERENCE.md, Intent)"),
    "plan-shape": ("schema", "give each plan entry id, side, type, count, where and why (REFERENCE.md, The plan)"),
    "plan-where": ("intent", "say where: a place in words or a relation {from, bearing, km}"),
    "plan-why": ("intent", "quote the request's own words in why"),
    "plan-link": ("intent", "name the plan entry each unit fulfils with for: ID"),
    "faction-fit": ("intent", "give the type to the side the game's own missions give it, or keep it if the request asks for it"),
    "strike-no-surface": ("intent", "give the strike aircraft an anti-surface weapon (loadout strike, or keys from catalogUse.py use AIRCRAFT)"),
    "position-form": ("schema", "use x/z, a grid reference, {unit|airbase, range, bearing}, {from, bearing, km}, {from, ahead|behind|left|right} or {auto}"),
    "loadout": ("schema", "pick a role: air, strike, sead, antiship (or give station keys; catalogUse.py use AIRCRAFT)"),
    "loadout-length": ("schema", "give exactly one key per station ('' for an empty one), or a preset"),
    "cargo-fit": ("referential", "load units that fit the bay: its mass limit, height and floor (catalogUse.py use AIRCRAFT gives each bay)"),
    "compiler": ("schema", "check each section against library/components/"),
    "agl-in-at": ("schema", "move alt or agl out of 'at' onto the unit itself"),
    "name-form": ("schema", "write a map by its key (Terrain1, Terrain_naval, Terrain_inland1) and a native airbase by the name the game shows (catalogUse.py list airbases)"),
    "old-spelling": ("schema", "use the spec's spelling the message names (snake_case: weather, time_of_day, wind_speed, cloud_altitude, ...)"),
    "near-units-arrival": ("intent", "end on a timer past the planned arrival: near_units completes when the player is near the units, wherever they are"),
    "stale-event": ("intent", "stop the event when what it is about is over, or start it earlier"),
    # references: a name that points at nothing
    "unknown-key": ("referential", "use a catalog key (catalogUse.py find WORDS, catalogUse.py use KEY)"),
    "unknown-id": ("referential", "name a unit, group or event the spec defines"),
    "unknown-airbase": ("referential", "use an airbase of the map (catalogUse.py list airbases) or a custom one defined in airbases"),
    "unknown-plan-entry": ("referential", "name an id of intent.plan in 'for'"),
    "defined-later": ("referential", "define the unit earlier in 'units' than the entry placed relative to it"),
    "event-graph": ("referential", "fix the event chain: every event must be startable and every after/start/stop must name an event with an objective"),
    "unknown-mount": ("referential", "use mount keys from the aircraft's station options (catalogUse.py use AIRCRAFT)"),
    # places: terrain, water, the map
    "off-map": ("spatial", "move it inside the map's terrain data (catalogUse.py where X Z --map MAP)"),
    "not-on-land": ("spatial", "place it on land: at: {auto: 'land', near: {...}}"),
    "not-open-water": ("spatial", "place it in open water: at: {auto: 'water', near: {...}}"),
    "no-site": ("spatial", "raise radius, move 'near', or relax relief/spacing/avoid"),
    "max-move": ("spatial", "move 'near' or raise max_move"),
    "runway": ("spatial", "place the runway wholly on the terrain data"),
    # the built mission (tools/verification.py)
    "schema": ("schema", "fix the field the schema names (schema/mission.schema.json)"),
    "references": ("referential", "name only objectives, outcomes, units and airbases that exist in the mission"),
    "graph": ("referential", "fix the event chain so that every objective can start and complete"),
    "no-units": ("schema", "add units (or --waive no-units for a sandbox)"),
    "nobody-to-fly": ("schema", "place a player aircraft, or give a faction an airbase or carrier to spawn at"),
    "never-ends": ("schema", "add an end action (or --waive never-ends for a sandbox)"),
    "verifier": ("schema", "the mission is too damaged to check: rebuild it from the spec"),
}

# rules.json rules by bucket (the rest are schema); kept here so that tools/evaluate.py reads one table
SPATIAL_RULES = {"vehicles-not-buried", "vehicles-not-over-water", "destroyer-in-water", "containers-not-buried", "ships-clear-of-land", "units-inside-map-grid"}
REFERENTIAL_RULES = {"loadout-key-known", "unit-type-in-registry", "missile-type-known", "pilot-type-known", "objective-outcomes-exist",
                     "airbase-names-known", "references-exist", "faction-supply-types-known", "faction-restricted-aircraft-known"}


def bucket_of_rule(rule):
    """The evaluation bucket of a rule id: RULES first, then the rules.json sets; anything else is schema."""
    if rule in RULES:
        return RULES[rule][0]
    return "spatial" if rule in SPATIAL_RULES else "referential" if rule in REFERENTIAL_RULES else "schema"


BUCKET = {**{k: v[0] for k, v in RULES.items()}, **{k: "spatial" for k in SPATIAL_RULES}, **{k: "referential" for k in REFERENTIAL_RULES}}


class Problem(str):
    """A problem as text (`path: message`) that also carries `path`, `id`, `rule`, `message` and `fix`."""

    def __new__(cls, path, message, rule=None, fix=None, id=None):
        rule = rule or classify(message)
        where = f"{path} ({id})" if path and id and id != path else path
        self = super().__new__(cls, f"{where}: {message}" if where else message)
        self.path, self.message, self.rule, self.id = path or "", message, rule, id
        self.fix = fix or RULES.get(rule, ("schema", ""))[1]
        return self

    def as_dict(self):
        return {"path": self.path, "id": self.id, "rule": self.rule, "message": self.message, "fix": self.fix, "bucket": bucket_of_rule(self.rule), "text": str(self)}


# a message without a rule id gets one from its words (the compiler names the rule wherever it knows it; this covers the rest)
_CLASSIFY = [
    (r"is not a unit or group id|is not an event id|not events with an objective|events: not compiled", "unknown-id"),
    (r"not defined before this entry", "defined-later"),
    (r"is not a native airbase|airbase .* is not|not a native airbase", "unknown-airbase"),
    (r"is not a [\w ]+ key|is not an aircraft type", "unknown-key"),
    (r"not weapon mounts|not mounts in", "unknown-mount"),
    (r"terrain data", "off-map"),
    (r"over water|not on land|sea bed|not above \S+ m \(water\)", "not-on-land"),
    (r"open water", "not-open-water"),
    (r"site found", "no-site"),
    (r"max_move", "max-move"),
    (r"runway", "runway"),
    (r"cycle|cannot have 'after'|dormant cannot|complete' itself|lists the event itself|^graph: ", "event-graph"),
    (r"unknown parameter|unknown field|unknown key|unknown top-level key|unknown auto field", "unknown-field"),
    (r"missing required parameter|needs an 'id'|needs a 'kind'|required", "missing-field"),
    (r"used twice", "duplicate-id"),
    (r"must start with a letter|may use only letters", "bad-id"),
    (r"'when' needs exactly one trigger", "event-trigger"),
    (r"each action needs exactly one", "event-action"),
    (r"^intent", "intent-shape"),
    (r"loadout|stations", "loadout"),
    (r"must be one of|must be Boscali|must be Victory|must be >= 0|must be 1-60", "bad-value"),
    (r"must be an? |must be a list|must be an object", "wrong-type"),
    (r"shape the compiler did not expect", "compiler"),
]


def classify(message):
    for pat, rule in _CLASSIFY:
        if re.search(pat, message or ""):
            return rule
    return "spec-shape"


def as_dict(p):
    """A problem as a dict; a plain string (from older code or another tool) is split at its first ': ' and classified from its words."""
    if isinstance(p, Problem):
        return p.as_dict()
    if isinstance(p, dict):
        return p
    text = str(p)
    path, _, msg = text.partition(": ") if re.match(r"^[\w.\[\]() -]{1,80}: ", text) else ("", "", text)
    return Problem(path, msg or text).as_dict()


def as_dicts(problems):
    return [as_dict(p) for p in problems or []]


def from_verification(rep):
    """The problems of a failed verification report (tools/verification.py), one per failing finding."""
    out = []
    c = rep.get("checks") or {}
    for e in (c.get("schema") or {}).get("problems", []) if not (c.get("schema") or {}).get("ok", True) else []:
        out.append(Problem("mission", str(e), "schema"))
    for f in (c.get("rules") or {}).get("errors", []):
        who = [str(x) for x in (f.get("offenders") or [])][:6]
        out.append(Problem(", ".join(who) or "mission", f.get("description", f["id"]), f["id"], f.get("fix") or None))
    for d in (c.get("references") or {}).get("dangling", []) if not (c.get("references") or {}).get("ok", True) else []:
        out.append(Problem(str(d.get("owner")), f"{d.get('field')} names {d.get('name')!r}, which does not exist", "references"))
    for g in (c.get("graph") or {}).get("problems", []):
        m = re.search(r"'([^']+)'", g)
        out.append(Problem(m.group(1) if m else "events", g, "graph"))
    for p in (c.get("playable") or {}).get("problems", []):
        code = p.split(":", 1)[0]
        out.append(Problem("mission", p, code if code in RULES else "schema"))
    for p in (c.get("verifier") or {}).get("problems", []):
        out.append(Problem("mission", p, "verifier"))
    return out
