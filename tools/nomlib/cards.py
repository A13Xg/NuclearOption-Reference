"""Build and query the entity cards (library/entities/<category>/<id>.json): the schema's fields joined with the hand-written overlay, facts, unknowns, relations and rules.

    python tools/nomlib/cards.py            # rebuild library/entities/ (the tests check that the committed cards equal a rebuild)
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import validate_mission as vm  # noqa: E402
from nomlib import library  # noqa: E402

ROOT = vm.ROOT
NL = chr(10)


def _load(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return json.load(f)


def _resolve(node, defs):
    n = 0
    while isinstance(node, dict) and "$ref" in node and n < 10:
        ref = node["$ref"]
        node = defs.get(ref.split("/")[-1], {}) if ref.startswith("#/$defs/") else node
        n += 1
    return node


def _collect(node, defs, props, req):
    node = _resolve(node, defs)
    if not isinstance(node, dict):
        return
    for sub in node.get("allOf", []):
        if "if" not in sub:
            _collect(sub, defs, props, req)
    for k, v in node.get("properties", {}).items():
        props[k] = _resolve(v, defs) if isinstance(v, dict) and "$ref" in v else v
    req.update(node.get("required", []))


def _field(name, v, required):
    t = v.get("type")
    if "enum" in v:
        t = "enum"
    if "const" in v:
        t = "const"
    out = {"name": name, "type": t or ("object" if "properties" in v else "any"), "required": name in required}
    for k in ("enum", "const", "default", "minimum", "maximum"):
        if k in v:
            out[k] = v[k]
    if v.get("type") == "array" and isinstance(v.get("items"), dict):
        it = v["items"]
        out["items"] = it.get("type") or ("object" if "properties" in it else "any")
        if "properties" in it:
            out["item_fields"] = sorted(it["properties"])
    if v.get("description"):
        out["doc"] = v["description"]
    elif v.get("title"):
        out["doc"] = v["title"]
    return out


def fields_for(e):
    sch = e["schema"]
    if "registry" in sch or sch.get("list"):
        return []
    mission = _load("schema", "mission.schema.json")
    defs = mission["$defs"]
    props, req = {}, set()
    if "def" in sch:
        d = defs[sch["def"]]
        if sch.get("field"):
            allp, allr = {}, set()
            _collect(d, defs, allp, allr)
            v = _resolve(allp.get(sch["field"], {}), defs)
            it = v.get("items", {}) if isinstance(v, dict) else {}
            if isinstance(it, dict) and "properties" in it:
                _collect(it, defs, props, req)
            elif isinstance(v, dict) and "properties" in v:
                _collect(v, defs, props, req)
            else:
                props[sch["field"]] = v
        else:
            _collect(d, defs, props, req)
            if sch.get("type"):
                for blk in d.get("allOf", []):
                    if "if" in blk and blk["if"]["properties"]["Type"].get("const") == sch["type"]:
                        _collect(blk["then"], defs, props, req)
                props["Type"] = {"const": sch["type"]}
                req.add("Type")
    elif sch.get("file"):
        sf = _load("schema", sch["file"])
        sdefs = sf.get("$defs", {})
        if sch.get("field"):
            root = _resolve(sf["properties"][sch["field"]], sdefs)
            if isinstance(root, dict) and isinstance(root.get("items"), dict) and "properties" in _resolve(root["items"], sdefs):
                it = root["items"]
            elif isinstance(root, dict) and "properties" in root and "roads" in root["properties"]:
                it = root["properties"]["roads"].get("items", {})
            else:
                it = root
            _collect(_resolve(it, sdefs), sdefs, props, req)
        else:
            _collect(sf, sdefs, props, req)
    return [_field(k, v, req) for k, v in props.items()]


def _rel_text(r):
    return f"{r['owner']}" + (f"[Type={r['where']['Type']}]" if r.get("where") else "") + f".{r['field']}"


def build():
    library.reset()
    over = _load("library", "overlay.json")["entities"]
    rels = _load("library", "relations.json")["relations"]
    facts, unknowns = library.facts(), library.unknowns()
    out = {}
    for e in over:
        names = {e["id"]} | set(e["aliases"])
        typ = e["schema"].get("type")
        cat = e["category"]
        unit_list = e["path"].split("$.")[-1].split("[")[0] if cat == "unit" else None
        refs_out, refs_in = [], []
        for r in rels:
            owner_match = typ is not None and r["owner"] in ("objectives", "outcomes") and r.get("where", {}).get("Type") == typ
            if owner_match:
                refs_out.append({"field": r["field"] + ("[]." + r["item"] if r.get("item") else ""), "to": r["to"], "relation": r["id"]})
            if cat == "objective" and r["owner"] == "objectives" and r["field"] == "Outcomes":
                refs_out.append({"field": "Outcomes", "to": r["to"], "relation": r["id"]})
            if (unit_list and ("units" in r["to"] or unit_list in r["to"])) or (cat == "objective" and "objectives" in r["to"]) or (cat == "airbase" and "airbases" in r["to"]) \
                    or (cat == "outcome" and r["owner"] == "objectives" and r["field"] == "Outcomes"):
                refs_in.append({"from": _rel_text(r), "relation": r["id"]})
        rule_ids = {f["rule"] for f in facts.values() if f.get("rule") and set(f["entities"]) & names}
        out[e["id"]] = {"id": e["id"], "category": cat, "aliases": e["aliases"], "summary": e["summary"], "status": e["status"], "path": e["path"], "fields": fields_for(e),
                        "lifecycle": e["lifecycle"], "requires": e["requires"], "pitfalls": e["pitfalls"], "refers_to": refs_out, "referred_to_by": refs_in, "rules": sorted(rule_ids),
                        "facts": [f["id"] for f in facts.values() if set(f["entities"]) & names], "unknowns": [u["id"] for u in unknowns.values() if set(u["entities"]) & names],
                        "builder": e["builder"], "components": e["components"]}
    return out


def write(root=None):
    base = os.path.join(root or ROOT, "library", "entities")
    if os.path.isdir(base):
        shutil.rmtree(base)
    cards = build()
    for c in cards.values():
        d = os.path.join(base, c["category"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, c["id"].split(".", 1)[-1] + ".json"), "w", encoding="utf-8", newline=NL) as f:
            f.write(json.dumps(c, indent=2, ensure_ascii=False) + NL)
    return len(cards)


if __name__ == "__main__":
    print(write(), "cards written")
