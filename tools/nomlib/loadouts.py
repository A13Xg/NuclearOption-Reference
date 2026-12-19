"""Loadout presets and weapon roles, built per aircraft from the game's own station options (catalog/catalog.json).

    from nomlib import loadouts
    loadouts.mount_roles("AGM_heavyx2")          # {"strike"}: the roles a weapon mount serves
    loadouts.roles_of_keys(["", "ARM1_single"])  # {"sead"}: the roles a list of loadout keys can fill
    loadouts.fillable("Fighter1")                 # ["air", "strike", "sead", "antiship"]: the role presets this aircraft can fill
    loadouts.preset("CAS1", "strike")             # one key per station; LoadoutError when the aircraft cannot fill the role
    loadouts.resolve("Multirole1", "strike_hook") # a preset name or a list of keys -> one key per station
    loadouts.preset("Fighter1", "mixed")          # some air-to-air and some air-to-ground on one aircraft
    loadouts.default_role("CAS1")                 # "mixed": the preset an aircraft with no loadout gets

A weapon's roles come from the catalog only:
    air       an anti-air missile (the catalog's class, from its WeaponInfo flags, seeker and role scores) with an antiAir score
    strike    an anti-surface missile, bomb, glide bomb, cruise or ballistic missile with an antiSurface score, not nuclear and not anti-ship
    sead      a weapon with an antiRadar score (the ARAD-116 anti-radiation missile scores 1.0; the Eyeball scores 0.53)
    antiship  a mount the catalog marks anti-ship (catalog/catalog-rules.json mount_key_rules: the AShM keys)
Nuclear weapons fill no role (give their keys yourself). Guns fill no role either; they ride along (see preset()).

A role preset takes, on each station that can carry a weapon of the role, the option with the best role score (more rounds breaks a tie,
then the game's own order). A station that excludes two or more stations able to carry the role is left for them. Stations that cannot carry
the role then take the best weapon of the next role (SECONDARY: strike weapons for sead, then anti-air missiles for self-defence for strike,
sead and antiship), and a station whose only options are guns gets its gun (the internal cannon's ammunition). `ROLE_hook` adds the tail hook (Multirole1, trainer). `empty` is all stations empty; `hook` only the hook.

`mixed` (the default when a unit and its plan entry give no loadout) carries some air-to-air missiles and some air-to-ground weapons:
the stations only anti-air missiles fit take them; when there are none, the stations that carry both and whose game name says
"outer" (the outer pylons) take anti-air missiles, else the last such station does; every other station takes the strike preset's
choice. An aircraft that cannot carry both gets the one role it can (strike first, then air, sead, antiship). `mixed_hook` adds the hook.
"""
import functools
import json
import os
import re

from nomlib.catalog import weapon_label

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROLES = ("air", "strike", "sead", "antiship")
SCORE = {"air": "antiAir", "strike": "antiSurface", "sead": "antiRadar", "antiship": "antiSurface"}
STRIKE_CLASSES = ("Anti-surface missile", "Bomb", "Glide bomb", "Cruise missile", "Ballistic missile")
PRESETS = ("mixed",) + ROLES + ("mixed_hook",) + tuple(f"{r}_hook" for r in ROLES) + ("empty", "hook")
DEFAULT = "mixed"
RETIRED = {"armed": "pick a role: air, strike, sead, antiship (or give station keys)",
           "armed_hook": "pick a role with the hook: air_hook, strike_hook, sead_hook, antiship_hook (or give station keys)"}
ROLE_WORDS = {"air": "an air-to-air", "strike": "a ground-strike", "sead": "an anti-radar (SEAD)", "antiship": "an anti-ship"}
SECONDARY = {"air": (), "strike": ("air",), "sead": ("strike", "air"), "antiship": ("air",)}   # what fills the stations the role's weapons do not fit


class LoadoutError(ValueError):
    pass


@functools.lru_cache(maxsize=1)
def _catalog():
    with open(os.path.join(ROOT, "catalog", "catalog.json"), encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def _anti_ship_rules():
    """The key patterns the catalog's rules tag anti-ship (catalog/catalog-rules.json mount_key_rules)."""
    with open(os.path.join(ROOT, "catalog", "catalog-rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    return [re.compile(r["match"]) for r in rules.get("mount_key_rules", []) if "anti-ship" in r.get("tags", [])]


def mount(key):
    return _catalog()["weapons"].get(key)


def stations(aircraft_type):
    """The aircraft's stations from the catalog; LoadoutError for a type that is not an aircraft."""
    a = _catalog()["aircraft"].get(aircraft_type)
    if a is None:
        raise LoadoutError(f"{aircraft_type!r} is not an aircraft type in catalog/catalog.json")
    return a["stats"]["stations"]


def is_anti_ship(key):
    return any(r.search(key) for r in _anti_ship_rules())


@functools.lru_cache(maxsize=None)
def mount_roles(key):
    """The roles a weapon mount serves (a frozenset of ROLES); empty for guns, pods, cargo, hooks, nuclear weapons and unknown keys."""
    w = mount(key) if key else None
    if not w:
        return frozenset()
    flags, cls = set(w.get("game_flags") or ()), weapon_label(w)
    roles = (w.get("stats") or {}).get("roles") or {}
    if "nuclear" in flags or cls.startswith("Nuclear"):
        return frozenset()
    out = set()
    if is_anti_ship(key):
        out.add("antiship")
    elif cls in STRIKE_CLASSES and roles.get("antiSurface", 0) > 0:
        out.add("strike")
    if cls == "Anti-air missile" and roles.get("antiAir", 0) > 0:
        out.add("air")
    if roles.get("antiRadar", 0) > 0 and cls != "Gun":
        out.add("sead")
    return frozenset(out)


def roles_of_keys(keys):
    """The roles a loadout (one key per station) can fill: every role any of its keys serves."""
    out = set()
    for k in keys or []:
        out |= mount_roles(k)
    return out


def _value(key, role):
    w = mount(key) or {}
    st = w.get("stats") or {}
    return ((st.get("roles") or {}).get(SCORE[role], 0.0), st.get("ammo", 0))


def _options(st, role):
    return [o for o in st["options"] if o and role in mount_roles(o)]


def can_carry(aircraft_type, role):
    """The station indexes that can carry a weapon of the role."""
    return [st["index"] for st in stations(aircraft_type) if _options(st, role)]


def fillable(aircraft_type):
    """The role presets this aircraft can fill, in ROLES order."""
    return [r for r in ROLES if can_carry(aircraft_type, r)]


def _gun_only(st):
    opts = [o for o in st["options"] if o]
    return bool(opts) and not st["excludes"] and all(weapon_label(mount(o) or {}) == "Gun" for o in opts if mount(o))


def _is_hook(key):
    return bool(key) and weapon_label(mount(key) or {}) == "Tail hook"


def hooked():
    """The aircraft types with a tail hook station."""
    return [a for a in _catalog()["aircraft"] if any(_is_hook(o) for st in stations(a) for o in st["options"])]


def preset(aircraft_type, name):
    """One key per station for a preset name (PRESETS). LoadoutError for `armed`, an unknown name, or a role the aircraft cannot fill."""
    if name in RETIRED:
        raise LoadoutError(f"loadout {name!r} is retired: {RETIRED[name]}")
    if name not in PRESETS:
        raise LoadoutError(f"loadout {name!r} is not a preset: use {', '.join(PRESETS)} or a list of keys, one per station")
    sts = stations(aircraft_type)
    out = [""] * len(sts)
    role, hook = (None, True) if name == "hook" else (None, False) if name == "empty" else (name[:-5], True) if name.endswith("_hook") else (name, False)
    if hook:
        hooks = [(st["index"], o) for st in sts for o in st["options"] if _is_hook(o)]
        if not hooks:
            raise LoadoutError(f"{aircraft_type} has no tail hook station (aircraft with one: {', '.join(hooked())}): use {role or 'empty'} instead of {name}")
        for i, o in hooks[:1]:
            out[i] = o
    if role is None:
        return out
    if role == "mixed":
        return _mixed(aircraft_type, sts, out)
    capable = set(can_carry(aircraft_type, role))
    if not capable:
        can = fillable(aircraft_type)
        raise LoadoutError(f"{aircraft_type} cannot fill the {role} role: no station carries {ROLE_WORDS[role]} weapon. "
                           f"It can fill: {', '.join(can) if can else 'no role (give station keys)'}")
    filled = set()

    def free(st):
        return not out[st["index"]] and not (set(st["excludes"]) & filled) and not any(st["index"] in s2["excludes"] for s2 in sts if s2["index"] in filled)

    def put(st, opts, role_):
        best = max(opts, key=lambda o: (_value(o, role_), -st["options"].index(o)))
        out[st["index"]] = best
        filled.add(st["index"])
    for st in sts:   # the role's weapons; a station that would shut out two or more role stations is left for them
        opts = _options(st, role)
        if opts and len(set(st["excludes"]) & capable) < 2 and free(st):
            put(st, opts, role)
    for second in SECONDARY[role]:
        for st in sts:   # where the role's weapons do not fit: strike weapons on a SEAD aircraft, then anti-air missiles for self-defence
            opts = _options(st, second)
            if opts and free(st):
                put(st, opts, second)
    for st in sts:   # the internal gun's ammunition
        if _gun_only(st) and free(st):
            out[st["index"]] = next(o for o in st["options"] if o)
            filled.add(st["index"])
    return out


def _mixed(aircraft_type, sts, out):
    """The mixed preset: anti-air missiles on the stations only they fit (else the outer shared stations), the strike preset's choice elsewhere."""
    air, strike = set(can_carry(aircraft_type, "air")), set(can_carry(aircraft_type, "strike"))
    if not (air and strike):
        role = next((r for r in ("strike", "air", "sead", "antiship") if can_carry(aircraft_type, r)), None)
        return _merge(out, preset(aircraft_type, role)) if role else out
    pick = air - strike
    if not pick:
        shared = sorted(air & strike)
        named = {st["index"]: (st.get("name") or "").lower() for st in sts}
        pick = {i for i in shared if "outer" in named[i]} or {shared[-1]}
        if pick == set(strike):   # never give every strike station away
            pick = {max(pick)}
    filled = {i for i, k in enumerate(out) if k}
    by_index = {st["index"]: st for st in sts}

    def free(st):
        return not out[st["index"]] and not (set(st["excludes"]) & filled) and not any(st["index"] in s2["excludes"] for s2 in sts if s2["index"] in filled)

    def put(st, role_):
        opts = _options(st, role_)
        out[st["index"]] = max(opts, key=lambda o: (_value(o, role_), -st["options"].index(o)))
        filled.add(st["index"])
    for i in sorted(pick):
        if free(by_index[i]):
            put(by_index[i], "air")
    for st in sts:
        if _options(st, "strike") and len(set(st["excludes"]) & strike) < 2 and free(st):
            put(st, "strike")
    for st in sts:
        if _options(st, "air") and free(st):
            put(st, "air")
    for st in sts:
        if _gun_only(st) and free(st):
            out[st["index"]] = next(o for o in st["options"] if o)
            filled.add(st["index"])
    return out


def _merge(base, keys):
    return [b or k for b, k in zip(base, keys)]


def default_role(aircraft_type):
    """The preset an aircraft with no loadout gets: `mixed` (some air-to-air and some air-to-ground; an aircraft that cannot carry both gets the
    role it can); None when it fills no role."""
    return DEFAULT if fillable(aircraft_type) else None


def resolve(aircraft_type, loadout):
    """One key per station for a preset name or a list of keys (a list is returned as given; the caller checks its length and keys)."""
    if isinstance(loadout, list):
        return list(loadout)
    if not isinstance(loadout, str):
        raise LoadoutError("a loadout is a preset name or a list of keys, one per station")
    return preset(aircraft_type, loadout)


def weapon_base(name):
    """'PAB-250 x3' -> 'PAB-250', '30mm Rotary Cannon (1200 rounds)' -> '30mm Rotary Cannon': the weapon a mount name carries."""
    return re.sub(r"\s*\(\d+ rounds\)$", "", re.sub(r"\s+x\d+$", "", name or "")).strip()


def carried(aircraft_type, keys):
    """[(weapon, rounds)] a loadout carries in all, in station order: each station's mount on every one of its pylons (stations[i].pylons, from the
    game's hardpoint sets; fact loadout.paired-pylons), so two bomb_250_triple stations of two pylons carry 12 PAB-250, not 6."""
    sts = stations(aircraft_type)
    out = {}
    for st, key in zip(sts, keys or []):
        w = mount(key) if key else None
        n = ((w or {}).get("stats") or {}).get("ammo")
        if not w or not n:
            continue
        base = weapon_base(w.get("name") or key)
        out[base] = out.get(base, 0) + n * (st.get("pylons") or 1)
    return list(out.items())


def carried_text(aircraft_type, keys):
    """'12 PAB-250, 720 35mm AP' for a loadout, or 'nothing'."""
    return ", ".join(f"{n:g} {w}" for w, n in carried(aircraft_type, keys)) or "nothing"


def describe(aircraft_type):
    """{preset: keys or the reason it cannot be filled} for every preset of an aircraft (what `catalogUse.py use AIRCRAFT` prints)."""
    out = {}
    for name in PRESETS:
        try:
            out[name] = preset(aircraft_type, name)
        except LoadoutError as e:
            out[name] = str(e)
    return out


# ---------------------------------------------------------------- cargo (game update of December 2026)
# A cargo station is loaded with units by key: in a spec `{"cargo": [UNIT KEYS]}` on that station, in the mission
# `{"Type": "Cargo", "Cargo": [UNIT KEYS]}` (the game's saved form; a bare {"Key": "UnitCargo"} loads an empty bay).
# The game adds the units in order and silently leaves out one that does not fit: its mass must fit what is left of
# the bay's mass limit, its height the bay's height, and its footprint (width across, length along) a free place on
# the bay floor, found by maximal-rectangles packing with the best short side fit and no rotation.
CARGO_MOUNT = "UnitCargo"


def is_cargo(entry):
    return isinstance(entry, dict) and set(entry) == {"cargo"}


def station_key(entry):
    """The mount key a loadout entry stands for: a cargo load is the UnitCargo mount."""
    return CARGO_MOUNT if is_cargo(entry) else entry


def _unit(key):
    c = _catalog()
    for sec in ("groundVehicles", "containers", "ships", "buildings", "scenery", "aircraft", "missiles", "pilots"):
        if key in c.get(sec, {}):
            return c[sec][key]
    return None


def _pack(width, length, items):
    """Maximal-rectangles packing (best short side fit, no rotation): the index of each item that finds no place."""
    free, left = [(0.0, 0.0, width, length)], []
    eps = 1e-3
    for n, (w, l) in enumerate(items):
        best = None
        for (x, y, fw, fl) in free:
            if fw >= w - eps and fl >= l - eps:
                short, long_ = sorted((fw - w, fl - l))
                if best is None or short < best[0] - eps or (abs(short - best[0]) < eps and long_ < best[1] - eps):
                    best = (short, long_, x, y)
        if best is None:
            left.append(n)
            continue
        px, py = best[2], best[3]
        placed, nxt = (px, py, px + w, py + l), []
        for (x, y, fw, fl) in free:
            if not (px < x + fw and px + w > x and py < y + fl and py + l > y):
                nxt.append((x, y, fw, fl))
                continue
            if placed[0] > x + eps:
                nxt.append((x, y, placed[0] - x, fl))
            if placed[2] < x + fw - eps:
                nxt.append((placed[2], y, x + fw - placed[2], fl))
            if placed[1] > y + eps:
                nxt.append((x, y, fw, placed[1] - y))
            if placed[3] < y + fl - eps:
                nxt.append((x, placed[3], fw, y + fl - placed[3]))
        free = [r for i, r in enumerate(nxt) if not any(i != j and r[0] >= o[0] - eps and r[1] >= o[1] - eps and r[0] + r[2] <= o[0] + o[2] + eps
                                                         and r[1] + r[3] <= o[1] + o[3] + eps and (r != o or j < i) for j, o in enumerate(nxt))]
    return left


def cargo_problems(aircraft_type, index, units):
    """Why a cargo load does not fit station `index` of the aircraft: [] when every unit is loaded."""
    sts = stations(aircraft_type)
    st = sts[index] if 0 <= index < len(sts) else None
    if st is None or CARGO_MOUNT not in st["options"]:
        return [f"station {index} of {aircraft_type} takes no cargo (stations with a cargo bay: "
                f"{[s['index'] for s in sts if CARGO_MOUNT in s['options']] or 'none'})"]
    if not isinstance(units, list) or not all(isinstance(u, str) for u in units):
        return ["cargo is a list of unit keys"]
    unknown = [u for u in units if _unit(u) is None]
    if unknown:
        return [f"not unit keys: {unknown}"]
    bay, out, mass = st.get("cargo_bay") or {}, [], 0.0
    fits = []
    for u in units:
        e = _unit(u)["stats"]
        length, width, height = e["size_m"]
        if mass + e["mass"] > bay.get("mass_kg", 0):
            out.append(f"{u} ({e['mass']:g} kg) exceeds the bay's mass limit ({bay.get('mass_kg', 0):g} kg, {mass:g} kg loaded before it)")
        elif height > bay.get("height_m", 0):
            out.append(f"{u} ({height:g} m high) is taller than the bay ({bay.get('height_m', 0):g} m)")
        else:
            mass += e["mass"]
            fits.append((u, width, length))
    for n in _pack(bay.get("width_m", 0), bay.get("length_m", 0), [(w, l) for _, w, l in fits]):
        u, w, l = fits[n]
        out.append(f"{u} ({w:g} x {l:g} m) finds no room on the bay floor ({bay.get('width_m', 0):g} x {bay.get('length_m', 0):g} m)")
    return out
