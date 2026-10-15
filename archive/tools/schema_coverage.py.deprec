"""Compare the mission schema with the game's own saved-mission classes and record which sections are complete, partial or open (schema/coverage.json).

Usage: python tools/schema_coverage.py            # read the game's classes (decompile, about a minute the first time) and write schema/coverage.json
       python tools/schema_coverage.py --check    # recompute and compare with schema/coverage.json; exit 1 on a difference, 2 when the game or ilspycmd is missing
       python tools/schema_coverage.py --report   # print schema/coverage.json as a table (needs no game)
Each section names the game class whose serialized fields it should list, the fields the class has, the properties the schema has, what the schema lacks and what only the schema has,
and whether the schema rejects an unlisted field (closed) or accepts it (open). The decompiled source is the game developer's code: only field names are recorded here (see tools/decompile_game.py).
Complete means closed with no field missing; partial means a game field is missing from the schema; open means the schema accepts any extra field.
"""
import json
import os
import re
import sys

import paths

FILE = os.path.join(paths.REPO, "schema", "coverage.json")
SCHEMA_DIR = os.path.join(paths.REPO, "schema")
UNIT = [("SavedUnit", "SavedUnit")]

# (section path, schema location, [(source file, class)]) ; a schema location is a list of steps: a property name, "[]" for an array's items, or "#name" for a $defs entry
SECTIONS = [
    ("$", [], [("Mission", "Mission")]),
    ("$.missionSettings", ["missionSettings"], [("MissionSettings", "MissionSettings")]),
    ("$.environment", ["environment"], [("MissionEnvironment", "MissionEnvironment")]),
    ("$.factions[]", ["factions", "[]"], [("MissionFaction", "MissionFaction")]),
    ("$.aircraft[]", ["aircraft", "[]"], [("SavedAircraft", "SavedAircraft")] + UNIT),
    ("$.aircraft[].savedLoadout", ["aircraft", "[]", "savedLoadout"], [("SavedLoadout", "SavedLoadout")]),
    ("$.aircraft[].savedLoadout.Selected[]", ["aircraft", "[]", "savedLoadout", "Selected", "[]"], [("SavedLoadout", "SelectedMount")]),
    ("$.vehicles[]", ["vehicles", "[]"], [("SavedVehicle", "SavedVehicle")] + UNIT),
    ("$.vehicles[].waypoints[]", ["vehicles", "[]", "waypoints", "[]"], [("VehicleWaypoint", "VehicleWaypoint")]),
    ("$.ships[]", ["ships", "[]"], [("SavedShip", "SavedShip")] + UNIT),
    ("$.containers[]", ["containers", "[]"], [("SavedContainer", "SavedContainer")] + UNIT),
    ("$.buildings[]", ["buildings", "[]"], [("SavedBuilding", "SavedBuilding")] + UNIT),
    ("$.buildings[].factoryOptions", ["buildings", "[]", "factoryOptions"], [("SavedBuilding", "FactoryOptions")]),
    ("$.scenery[]", ["scenery", "[]"], [("SavedScenery", "SavedScenery")] + UNIT),
    ("$.missiles[]", ["missiles", "[]"], [("SavedMissile", "SavedMissile")] + UNIT),
    ("$.pilots[]", ["pilots", "[]"], [("SavedPilot", "SavedPilot")] + UNIT),
    ("$.airbases[]", ["airbases", "[]"], [("SavedAirbase", "SavedAirbase")]),
    ("$.airbases[].runways[]", ["airbases", "[]", "runways", "[]"], [("SavedRunway", "SavedRunway")]),
    ("$.objectives[]", ["objectives", "[]"], [("SavedObjective", "SavedObjective")]),
    ("$.outcomes[]", ["outcomes", "[]"], [("SavedOutcome", "SavedOutcome")]),
]
# schema properties with no field in the game's class, and why (reviewed by hand; a new one fails the check)
SCHEMA_ONLY_OK = {
    "$.objectives[]": {"Type": "the discriminator of the polymorphic list; the other fields depend on the Type (validated per Type by the validator)"},
    "$.outcomes[]": {"Type": "the discriminator of the polymorphic list; the other fields depend on the Type (validated per Type by the validator)"},
    "$": {"WorkshopId": "written for Steam Workshop items; not a field of the Mission class", "unitInventories": "a root field the game's Mission class does not serialize; a unit carries its own inventory"},
}
# polymorphic lists: the game has one class per Type, so the base class is compared here and the typed fields are checked per Type (library/components, validator unknown-field check)
PER_TYPE = {"$.objectives[]", "$.outcomes[]"}
# game fields that are not serialized although they look like fields
GAME_ONLY_OK = {}


def class_fields(path, owner):
    """Names of the serialized public fields of class `owner` in one decompiled file (NonSerialized and JsonIgnore ones left out, JsonProperty names used)."""
    out, attrs, owners, depth = [], [], [], 0   # owners: [name, depth where declared, opened]
    with open(path, encoding="utf-8") as f:
        for line in f:
            t = line.strip()
            m = re.match(r"^\[(.*)\]$", t)
            if m:
                attrs.append(m.group(1))
                continue
            c = re.match(r"^(?:public |internal )?(?:abstract |sealed |static )*(?:class|struct) (\w+)", t)
            if c:
                owners.append([c.group(1), depth, False])
            fm = re.match(r"^public (?!static|const|class|event|abstract|override|virtual|delegate|enum|struct|interface)([\w<>\[\]?,. ]+?) (\w+)\s*(=[^;>][^;]*)?;$", t)
            if fm and "=>" not in t and owners and owners[-1][0] == owner and not any("NonSerialized" in a or "JsonIgnore" in a for a in attrs):
                name = fm.group(2)
                for a in attrs:
                    jp = re.search(r'JsonProperty\("(\w+)"\)', a)
                    if jp:
                        name = jp.group(1)
                out.append(name)
            if t and not t.startswith("//"):
                attrs = attrs if m else []
            depth += t.count("{") - t.count("}")
            for o in owners:
                if depth > o[1]:
                    o[2] = True
            while owners and owners[-1][2] and depth <= owners[-1][1]:
                owners.pop()
    return out


def load_schema(name):
    with open(os.path.join(SCHEMA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def effective(node, root, ext):
    """(properties, closed) of a schema node, following $ref and allOf."""
    props, closed, stack = {}, False, [node]
    while stack:
        n = stack.pop()
        if "$ref" in n:
            ref = n["$ref"]
            stack.append(root["$defs"][ref.split("/")[-1]] if ref.startswith("#/$defs/") else ext(ref.split("/")[-1]))
            continue
        props.update(n.get("properties", {}))
        closed = closed or n.get("additionalProperties") is False or n.get("unevaluatedProperties") is False
        stack.extend(n.get("allOf", []))
    return props, closed


def node_at(steps, root, ext):
    node = root
    for st in steps:
        n = node
        while "$ref" in n:  # step through references
            ref = n["$ref"]
            n = root["$defs"][ref.split("/")[-1]] if ref.startswith("#/$defs/") else ext(ref.split("/")[-1])
        if st == "[]":
            node = n["items"]
        else:
            props, _ = effective(n, root, ext)
            node = props[st]
    return node


def compute(source_dir):
    root = load_schema("mission.schema.json")
    ext = lambda name: load_schema(name)
    base = os.path.join(source_dir, "NuclearOption.SavedMission")
    out = []
    for path, steps, classes in SECTIONS:
        node = node_at(steps, root, ext)
        props, closed = effective(node, root, ext)
        game = []
        for fname, owner in classes:
            game += class_fields(os.path.join(base, fname + ".cs"), owner)
        game = sorted(set(game))
        schema = sorted(props)
        missing = sorted(set(game) - set(schema) - set(GAME_ONLY_OK.get(path, ())))
        schema_only = sorted(set(schema) - set(game))
        status = "per-type" if path in PER_TYPE else "open" if not closed else ("partial" if missing else "complete")
        out.append({"path": path, "game_class": " + ".join(o for _, o in classes), "game_fields": game, "schema_properties": schema, "missing_in_schema": missing,
                    "schema_only": {k: SCHEMA_ONLY_OK.get(path, {}).get(k, "not reviewed") for k in schema_only}, "closed": closed, "status": status})
    return out


def schema_side(doc):
    """Recompute the schema half of a coverage document (properties, closed, status, only-in-schema) from the game fields it records, without the game. Returns the sections that no longer match, as a list of paths."""
    root = load_schema("mission.schema.json")
    ext = lambda name: load_schema(name)
    steps_by_path = {path: steps for path, steps, _ in SECTIONS}
    stale = []
    for s in doc["sections"]:
        props, closed = effective(node_at(steps_by_path[s["path"]], root, ext), root, ext)
        game = set(s["game_fields"])
        missing = sorted(game - set(props))
        status = "per-type" if s["path"] in PER_TYPE else "open" if not closed else ("partial" if missing else "complete")
        if (sorted(props), closed, missing, status, sorted(set(props) - game)) != (s["schema_properties"], s["closed"], s["missing_in_schema"], s["status"], sorted(s["schema_only"])):
            stale.append(s["path"])
    return stale


def document(build, sections):
    return {"description": "Which sections of schema/mission.schema.json list every field of the game's saved-mission class (complete), lack some (partial) or accept any extra field (open). Generated by python tools/schema_coverage.py from the game's classes; only field names are recorded.",
            "assembly_csharp_sha256": build, "sections": sections}


def report(doc):
    print(f"{'section':32} {'status':9} {'game':>4} {'schema':>6}  missing in schema / only in schema")
    for s in doc["sections"]:
        extra = ", ".join(s["missing_in_schema"]) + (" | " if s["missing_in_schema"] and s["schema_only"] else "") + ", ".join(s["schema_only"])
        print(f"{s['path']:32} {s['status']:9} {len(s['game_fields']):4} {len(s['schema_properties']):6}  {extra}")


def main(argv=None, computer=None, build=None, path=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="recompute and compare with schema/coverage.json; exit 1 on a difference, 2 when the game or ilspycmd is missing")
    ap.add_argument("--report", action="store_true", help="print schema/coverage.json as a table (needs no game)")
    a = ap.parse_args(argv)
    path = path or FILE
    if a.report:
        try:
            with open(path, encoding="utf-8") as f:
                report(json.load(f))
        except (OSError, ValueError):
            print("schema/coverage.json is missing: run python tools/schema_coverage.py")
            return 1
        return 0
    now = (build or paths.build_stamp)()
    if now is None:
        print(f"the game was not found at {paths.GAME_INSTALL}; set NUCLEAR_OPTION_DIR")
        return 2
    if computer is None:
        import decompile_game
        try:
            src = decompile_game.folder() or decompile_game.decompile()
        except (OSError, SystemExit, RuntimeError) as e:
            print(f"the game's code could not be decompiled ({e}); ilspycmd is needed (dotnet tool install -g ilspycmd)")
            return 2
        computer = lambda: compute(os.path.join(src, "src") if os.path.isdir(os.path.join(src, "src")) else src)
    doc = document(now, computer())
    text = json.dumps(doc, indent=1) + chr(10)
    if a.check:
        try:
            with open(path, encoding="utf-8", newline=None) as f:
                same = f.read() == text
        except OSError:
            same = False
        print("schema/coverage.json is current" if same else "STALE schema/coverage.json: run python tools/schema_coverage.py")
        return 0 if same else 1
    with open(path, "w", encoding="utf-8", newline=chr(10)) as f:
        f.write(text)
    report(doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
