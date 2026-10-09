"""Compare two mission JSON files field by field.
Usage: python tools/mission_diff.py A.json B.json [--only PREFIX] [--json]
List items are paired by UniqueName (or Type + index when a name is missing), so one inserted unit does not mark every later unit as changed.
--only keeps the paths that start with a prefix, for example  --only aircraft  or  --only missionSettings.  A BOM is accepted.
"""
import argparse
import json
import sys


def load(path):
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8-sig"))


def key_of(item, i):
    if isinstance(item, dict):
        for k in ("UniqueName", "Key", "Type", "type"):
            if isinstance(item.get(k), str):
                return f"{item[k]}" if k == "UniqueName" else f"{item[k]}#{i}"
    return f"#{i}"


def keyed(items):
    """{key: item}; a repeated name gets '@2', '@3' ... so duplicates are compared one by one and none is hidden."""
    out, seen = {}, {}
    for i, x in enumerate(items):
        k = key_of(x, i)
        seen[k] = seen.get(k, 0) + 1
        out[k if seen[k] == 1 else f"{k}@{seen[k]}"] = x
    return out


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append((f"{path}.{k}" if path else k, "<missing>", b[k]))
            elif k not in b:
                out.append((f"{path}.{k}" if path else k, a[k], "<missing>"))
            else:
                walk(a[k], b[k], f"{path}.{k}" if path else k, out)
    elif isinstance(a, list) and isinstance(b, list):
        ka, kb = keyed(a), keyed(b)
        for k in list(ka) + [k for k in kb if k not in ka]:
            if k not in kb:
                out.append((f"{path}[{k}]", ka[k], "<missing>"))
            elif k not in ka:
                out.append((f"{path}[{k}]", "<missing>", kb[k]))
            else:
                walk(ka[k], kb[k], f"{path}[{k}]", out)
    elif a != b:
        out.append((path, a, b))


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--only", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    out = []
    walk(load(args.a), load(args.b), "", out)
    out = [o for o in out if o[0].startswith(args.only)]
    if args.json:
        print(json.dumps([{"path": p, "a": x, "b": y} for p, x, y in out], indent=1, default=str))
    else:
        for p, x, y in out:
            print(f"{p}: {json.dumps(x)[:80]} -> {json.dumps(y)[:80]}")
        print(f"{len(out)} difference(s)")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
