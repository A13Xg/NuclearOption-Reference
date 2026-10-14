"""Write the corpus fixtures: small edits of two Mission Editor saves (examples/heartland-units.json and examples/objective-chain.json).

Usage: python tests/corpus/make_corpus.py          # rewrite the fixture files next to this script
tests/test_corpus.py checks that the committed files equal what this script writes, so a fixture cannot drift from its stated edit.
"""
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def source(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8-sig") as f:
        return json.load(f)


def fixtures():
    """{file name: (bytes, edit description)}."""
    b = source("heartland-units.json")
    out = {}

    def add(name, mission, edit, encoding="utf-8", bom=False):
        text = json.dumps(mission, indent=2, ensure_ascii=False) + "\n"
        data = text.encode(encoding)
        if encoding == "utf-8" and bom:
            data = b"\xef\xbb\xbf" + data
        out[name] = (data, edit)

    m = copy.deepcopy(b); m["vehicles"][0]["spawnTimng"] = 0
    add("unknown_field_in_unit.json", m, "vehicles[0] gets a misspelt field spawnTimng")
    m = copy.deepcopy(b); m["zzNotAField"] = 1
    add("unknown_field_at_root.json", m, "the root gets a field zzNotAField")
    m = copy.deepcopy(b); m["vehicles"][1]["UniqueName"] = m["vehicles"][0]["UniqueName"]
    add("duplicate_unit_name.json", m, "vehicles[1] takes the UniqueName of vehicles[0]")
    m = copy.deepcopy(b); del m["aircraft"][0]["globalPosition"]
    add("omitted_required_field.json", m, "aircraft[0] loses globalPosition")
    m = copy.deepcopy(b)
    for k in ("skill", "holdPosition", "waypoints"):
        del m["vehicles"][0][k]
    add("omitted_optional_vehicle_fields.json", m, "vehicles[0] loses skill, holdPosition and waypoints (the game loaded such units)")
    m = copy.deepcopy(b); m["JsonVersion"] = 5
    add("older_json_version_5.json", m, "JsonVersion 5 on a version 6 body")
    m = copy.deepcopy(b); m["JsonVersion"] = 2
    add("older_json_version_2.json", m, "JsonVersion 2 on a version 6 body")
    m = copy.deepcopy(b); m["vehicles"][0]["UniqueName"] = "Pánzer 坦克 \U0001F680"
    add("unicode_names.json", m, "vehicles[0] is named with accents, CJK and an emoji")
    m = copy.deepcopy(b)
    m["outcomes"].append({"Type": "SpawnUnit", "UniqueName": "Spawn", "UnitsToSpawn": ["NoSuchUnit"]})
    add("dangling_spawn_reference.json", m, "an outcome spawns a unit that does not exist")
    m = copy.deepcopy(b)
    m["missiles"].append({"type": "bomb_250_1", "faction": "Boscali", "UniqueName": "M1", "globalPosition": {"x": 0.0, "y": 500.0, "z": 0.0}, "rotation": {"x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0},
                          "CaptureStrength": {"IsOverride": False, "Value": 0.0}, "CaptureDefense": {"IsOverride": False, "Value": 0.0}, "startingSpeed": 100.0, "targetUnitName": "NoSuchUnit", "guidingUnit": ""})
    add("missile_dangling_target.json", m, "a missile targets a unit that does not exist")
    add("encoded_utf16.json", copy.deepcopy(b), "the unchanged save encoded as UTF-16 with a byte order mark", encoding="utf-16")
    add("encoded_utf8_bom.json", copy.deepcopy(b), "the unchanged save with a UTF-8 byte order mark", bom=True)
    text = json.dumps(b, indent=2, ensure_ascii=False).replace('"x": ', '"x": NaN, "was": ', 1) + "\n"
    out["not_a_number.json"] = (text.encode("utf-8"), "a coordinate written as NaN (the game's parser rejects it; so does load_mission)")
    return out


def main():
    for name, (data, _) in fixtures().items():
        with open(os.path.join(HERE, name), "wb") as f:
            f.write(data)
    print("wrote", len(fixtures()), "fixtures")


if __name__ == "__main__":
    main()
