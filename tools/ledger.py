"""ledger: a running, plain-text-searchable list of what has been done since the last push.

Entries live in the LEDGER.json file at the repo root (override its location with NO_LEDGER_FILE; tests
do this). Each entry keeps the id it was given forever, even after older entries are removed, so "entry 7"
always means the same thing until it is removed.

Workflow: as work happens, add a short entry per change (`add`). Before `git commit` + `git push`, clear
the ledger (`clear`) and include the now-empty LEDGER.json in that same commit -- the rule is that once a
commit+push lands, the ledger for it is empty, so a reader of LEDGER.json always sees only work that has
not been pushed yet.

Usage: python tools/ledger.py add TEXT                 add a new entry, prints its id
       python tools/ledger.py list [--json]             every entry, oldest first
       python tools/ledger.py find QUERY [--json]        entries whose id equals QUERY or whose text contains QUERY (case-insensitive)
       python tools/ledger.py remove ID [--json]          remove one entry by id
       python tools/ledger.py clear [--json]              remove every entry (the step before commit+push)
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atomicio  # noqa: E402
import paths  # noqa: E402


def load():
    try:
        with open(paths.LEDGER_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        return {"next_id": 1, "entries": []}
    except ValueError as e:   # never start a damaged ledger over silently: its entries are the record of unpushed work
        sys.exit(f"{paths.LEDGER_FILE} is not valid JSON ({e}); fix it by hand (git shows its last pushed state, an empty ledger)")
    if not isinstance(data, dict) or not isinstance(data.get("entries", []), list):
        sys.exit(f"{paths.LEDGER_FILE} is not a ledger (an object with next_id and entries); fix it by hand")
    data.setdefault("next_id", (max((e["id"] for e in data.get("entries", [])), default=0) + 1))
    data.setdefault("entries", [])
    return data


def save(data):
    atomicio.write_text(paths.LEDGER_FILE, json.dumps(data, indent=1) + "\n")


def add(text):
    data = load()
    entry = {"id": data["next_id"], "text": text, "added": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    data["entries"].append(entry)
    data["next_id"] += 1
    save(data)
    return entry


def find(query):
    """Entries whose id equals QUERY (if QUERY is a number) or whose text contains QUERY, case-insensitively."""
    entries = load()["entries"]
    as_id = None
    try:
        as_id = int(query)
    except ValueError:
        pass
    needle = query.lower()
    return [e for e in entries if e["id"] == as_id or needle in e["text"].lower()]


def remove(entry_id):
    """Removes the entry with this id and saves. Returns the removed entry, or None if there was no such entry."""
    data = load()
    removed_entry = next((e for e in data["entries"] if e["id"] == entry_id), None)
    if removed_entry is not None:
        data["entries"] = [e for e in data["entries"] if e["id"] != entry_id]
        save(data)
    return removed_entry


def clear():
    data = load()
    n = len(data["entries"])
    data["entries"] = []
    save(data)
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add")
    p.add_argument("text")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("list")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("find")
    p.add_argument("query")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("remove")
    p.add_argument("id", type=int)
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("clear")
    p.add_argument("--json", action="store_true")

    a = ap.parse_args()

    if a.command == "add":
        entry = add(a.text)
        print(json.dumps(entry) if a.json else f"#{entry['id']}  {entry['text']}")

    elif a.command == "list":
        entries = load()["entries"]
        if a.json:
            print(json.dumps(entries))
        elif not entries:
            print("ledger is empty")
        else:
            for e in entries:
                print(f"#{e['id']}  {e['text']}")

    elif a.command == "find":
        entries = find(a.query)
        if a.json:
            print(json.dumps(entries))
        elif not entries:
            print("no matching entries")
        else:
            for e in entries:
                print(f"#{e['id']}  {e['text']}")

    elif a.command == "remove":
        removed = remove(a.id)
        if a.json:
            print(json.dumps(removed))
        elif removed:
            print(f"removed #{removed['id']}  {removed['text']}")
        else:
            print(f"no entry #{a.id}", file=sys.stderr)
            sys.exit(1)

    elif a.command == "clear":
        n = clear()
        print(json.dumps({"cleared": n}) if a.json else f"cleared {n} entr{'y' if n == 1 else 'ies'}")


if __name__ == "__main__":
    main()
