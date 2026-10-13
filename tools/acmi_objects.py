"""Parse an ACMI replay (Tacview-format text) into per-object records.
Usage: python tools/acmi_objects.py <replay name fragment or path> [--air] [--json]

Prints one row per object: id, header properties, first position, lifetime.
Importable:
  replays(fragment)          -> list of replay paths whose file name contains the fragment, oldest first (unreadable ones are marked by read errors later)
  find(fragment, nth=1)      -> the n-th newest readable replay; raises FileNotFoundError
  read_text(path)            -> the replay text; reads a zip, a raw text file, or a raw sibling of a broken zip; raises ValueError otherwise
  parse(text)                -> (objects, events); each object has props, first, last (last record with a position), alt_last, t_first, t_last,
                                removed, samples [(time, u, v, alt)], updates [(time, key, value)]
  fates(objects, events)     -> what each object's recording shows at the end
  load(fragment)             -> (path, objects, events, text)

The recorder writes only the T= fields that changed ("T=|lat|alt|..." with no longitude), so the parser carries every field forward: each
sample holds the object's full known state at that time. Longitude/latitude (degrees, small-map flat projection) are meters / 111319.49.
"""
import glob
import os
import re
import sys
import zipfile

import paths

REPLAYS = paths.REPLAYS
M_PER_DEG = 111319.49


def replays(fragment):
    pattern = glob.escape(fragment)
    files = glob.glob(os.path.join(REPLAYS, f"*{pattern}*.acmi"))
    return sorted(files, key=os.path.getmtime)


REPLAY_NAME = re.compile(r"^(\d{4}-\d\d-\d\dT[\d-]+)_(.+?)_(Terrain\w+)\.(?:zip\.)?acmi$")   # <date>_<mission>_<map>[.zip].acmi


def mission_of(path):
    """The mission name in a replay file name: <date>_<mission>_<map>[.zip].acmi."""
    m = REPLAY_NAME.match(os.path.basename(path))
    return m.group(2) if m else None


def read_text(path):
    """Replay text. A '.zip.acmi' normally holds one text file; a broken zip falls back to the raw '.acmi' of the same run if it exists."""
    with open(path, "rb") as f:
        head = f.read(4)
    if not head and path.endswith(".zip.acmi"):  # an empty zip: the game was closed before it finished the archive; the raw recording next to it is complete
        sibling = path.replace(".zip.acmi", ".acmi")
        if os.path.exists(sibling) and os.path.getsize(sibling):
            return read_text(sibling)
    if head[:2] == b"PK":
        try:
            with zipfile.ZipFile(path) as z:
                return z.read(z.namelist()[0]).decode("utf-8-sig")
        except (zipfile.BadZipFile, OSError, KeyError):
            sibling = path.replace(".zip.acmi", ".acmi")
            if sibling != path and os.path.exists(sibling):
                return read_text(sibling)
            raise ValueError(f"{os.path.basename(path)} is a truncated zip and has no raw sibling")
    with open(path, "rb") as f:
        return f.read().decode("utf-8-sig", errors="replace")


def find(fragment, nth=1):
    """The n-th newest replay that can be read (a path is returned as is)."""
    if os.path.isfile(fragment):
        return fragment
    if nth < 1:
        raise ValueError("nth counts from 1 (the newest replay)")
    cands = replays(fragment)
    exact = [p for p in cands if (mission_of(p) or "").lower() == fragment.lower()]
    good = []
    for p in reversed(exact or cands):  # a name that is exactly a mission's name beats the fragment matches (test_2 would otherwise mix tests)
        try:
            read_text(p)
            good.append(p)
        except ValueError:
            continue
    if len(good) < nth:
        raise FileNotFoundError(f"no readable replay #{nth} matching {fragment!r} in {REPLAYS}")
    return good[nth - 1]


_SKIP = ("TAS", "Mach", "AOA", "AGL", "Throttle", "RollControlInput", "PitchControlInput", "YawControlInput", "EngineRPM", "Health", "Fuel")


def parse(text):
    objs, events, now = {}, [], 0.0
    pending = ""
    for line in text.splitlines():
        # ACMI continues a line with a trailing backslash
        if pending:
            line = pending + line
            pending = ""
        if line.endswith("\\"):
            pending = line[:-1] + "\n"
            continue
        if line.startswith("#"):
            try:
                now = float(line[1:])
            except ValueError:
                pass
            continue
        if line.startswith("0,"):
            events.append((now, line))
            continue
        gone = re.match(r"^-([0-9A-Fa-f]+)\s*$", line)
        if gone:  # '-id' removes an object
            if gone.group(1) in objs:
                objs[gone.group(1)]["removed"] = now
            continue
        m = re.match(r"^([0-9A-Fa-f]+),(.*)$", line, re.S)
        if not m:
            continue
        oid, body = m.groups()
        o = objs.setdefault(oid, {"props": {}, "first": None, "last": None, "t_first": now, "t_last": now, "removed": None,
                                  "samples": [], "lines": 0, "updates": [], "alt_last": None, "_st": {}})
        o["lines"] += 1
        o["t_last"] = now
        st = o["_st"]
        tm = re.search(r"(?:^|,)T=([^,]*)", body)
        rest = body
        if tm:
            q = tm.group(1).split("|") + [""] * 9
            try:
                for key, i in (("lon", 0), ("lat", 1), ("alt", 2), ("U", 6), ("V", 7)):
                    if q[i] != "":
                        st[key] = float(q[i])
            except ValueError:
                pass
            u = st.get("U", st["lon"] * M_PER_DEG if "lon" in st else None)
            v = st.get("V", st["lat"] * M_PER_DEG if "lat" in st else None)
            alt = st.get("alt")
            o["samples"].append((now, u, v, alt))
            if alt is not None:
                o["alt_last"] = alt
            if u is not None and v is not None:
                if o["first"] is None:
                    o["first"] = (u, v, alt, now)
                o["last"] = (u, v, alt, now)
            rest = body.replace(tm.group(0), "", 1)
        is_header = "Name" not in o["props"]
        for kv in re.split(r",(?=[A-Za-z]+=)", rest):
            if "=" in kv:
                k, val = kv.split("=", 1)
                if k in _SKIP:
                    continue
                if not is_header:
                    o["updates"].append((now, k, val))
                else:
                    o["props"][k] = val
    for o in objs.values():
        o.pop("_st", None)
    return objs, events


def load(fragment, nth=1):
    path = find(fragment, nth)
    text = read_text(path)
    objs, events = parse(text)
    return path, objs, events, text


def fates(objs, events, speed_window=3.0):
    """What each object's recording shows at the end, for the replay returned by parse().

    Returns {oid: dict} with:
      destroyed  time of a 'Has been destroyed' message, or None
      removed    time of the first 'Visible=0.0' record or '-id' line (the recorder dropped the object), or None
      last_t     time of the last record that changed the position (carried fields included)
      end        replay length (the last record of any object)
      speed      m/s over the last `speed_window` seconds of position records (None if fewer than 2 records)
      status     'destroyed' | 'removed (no destroyed message)' | 'stopped moving before the end' | 'still moving at the end'
    """
    dead = {}
    for t, l in events:
        m = re.search(r"Message\|([0-9A-Fa-f]+)\|Has been destroyed", l)
        if m:
            dead[m.group(1)] = t
    end = max((o["t_last"] for o in objs.values()), default=0.0)
    out = {}
    for k, o in objs.items():
        removed = next((t for t, key, v in o["updates"] if key == "Visible" and v.startswith("0")), o["removed"])
        pts = [p for p in o["samples"] if p[1] is not None and p[2] is not None]
        # a position counts as a change only when u or v moved (a record that repeats the state is not movement)
        moves = [pts[i] for i in range(len(pts)) if i == 0 or (pts[i][1], pts[i][2]) != (pts[i - 1][1], pts[i - 1][2])]
        last_t = pts[-1][0] if pts else None
        speed = None
        if len(pts) >= 2:
            recent = [p for p in pts if p[0] >= pts[-1][0] - speed_window]
            if len(recent) >= 2 and recent[-1][0] > recent[0][0]:
                speed = ((recent[-1][1] - recent[0][1]) ** 2 + (recent[-1][2] - recent[0][2]) ** 2) ** 0.5 / (recent[-1][0] - recent[0][0])
        if k in dead:
            status = "destroyed"
        elif removed is not None:
            status = "removed (no destroyed message)"
        elif last_t is not None and last_t < end - 2.0:
            status = "stopped moving before the end"
        else:
            status = "still moving at the end"
        out[k] = {"destroyed": dead.get(k), "removed": removed, "last_t": last_t, "end": end, "speed": speed, "status": status,
                  "last_move_t": moves[-1][0] if moves else None}
    return out


def main(argv=None):
    import argparse
    import json
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("replay", help="a replay file name fragment or a path")
    ap.add_argument("--air", action="store_true", help="only aircraft")
    ap.add_argument("--json", action="store_true", help="print the rows as JSON")
    a = ap.parse_args(argv)
    try:
        path, objs, events, _ = load(a.replay)
    except (FileNotFoundError, ValueError) as e:
        sys.exit(str(e))
    rows = []
    for oid, o in objs.items():
        p = o["props"]
        if a.air and "Air" not in p.get("Type", ""):
            continue
        rows.append({"id": oid, "name": p.get("Name"), "type": p.get("Type"), "coalition": p.get("Coalition"), "callsign": p.get("CallSign"),
                     "first": o["first"][:3] if o["first"] else None, "t_first": o["t_first"], "t_last": o["t_last"]})
    if a.json:
        print(json.dumps(rows, indent=1))
        return 0
    print(os.path.basename(path), len(objs), "objects,", len(events), "global events")
    for r in rows:
        print(r["id"], r["name"], "|", r["type"], "|", r["coalition"], "|", r["callsign"], "|", r["first"], "| t", r["t_first"], "-", r["t_last"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
