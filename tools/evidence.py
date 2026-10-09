"""Keep the game's logs and replays, which the game overwrites or the user may clean up, and prove they are unchanged.

Usage: python tools/evidence.py archive    copy Player.log, Player-prev.log and every replay into <ARCHIVE>/game-logs-and-replays/ (never overwrites or deletes)
                                           and write a SHA-256 manifest to test_cases/EVIDENCE_MANIFEST.json
       python tools/evidence.py verify     recompute the hashes of the archived files and compare them with the manifest
       python tools/evidence.py list       print the manifest (replay, mission, recording time, size)
Run 'archive' before and after every play session: Player.log becomes Player-prev.log at the next game launch and the older log is deleted.
Logs whose content is new get a short hash suffix in their name, so earlier sessions are kept. Workshop-mission replays are archived too but marked 'other'.
"""
import hashlib
import json
import os
import re
import shutil
import sys

import paths

DEST = os.path.join(paths.ARCHIVE, "game-logs-and-replays")
MANIFEST = os.path.join(paths.REPO, "test_cases", "EVIDENCE_MANIFEST.json")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _replay_info(path):
    name = os.path.basename(path)
    m = re.match(r"^(\d{4}-\d\d-\d\dT[\d-]+)_(.+?)_(Terrain\w+)\.(?:zip\.)?acmi$", name)
    mission = m.group(2) if m else name
    generated = os.path.exists(os.path.join(paths.MISSIONS, mission, ".noref-generated"))  # same marker as install.MARKER
    kind = "test" if generated or re.match(r"^(test_|example_units|Heartland-|[vb]\d+_)", mission) else "other"
    return {"mission": mission, "recorded": m.group(1) if m else None, "kind": kind}


def archive():
    os.makedirs(os.path.join(DEST, "Replays"), exist_ok=True)
    manifest = json.load(open(MANIFEST, encoding="utf-8")) if os.path.exists(MANIFEST) else {"files": {}}
    added = 0
    sources = []
    for log in (paths.PLAYER_LOG, paths.PLAYER_LOG_PREV):
        if os.path.exists(log):
            h = sha256(log)
            sources.append((log, os.path.join(DEST, os.path.basename(log)) if not os.path.exists(os.path.join(DEST, os.path.basename(log))) or sha256(os.path.join(DEST, os.path.basename(log))) == h
                            else os.path.join(DEST, f"{os.path.splitext(os.path.basename(log))[0]}-{h[:8]}.log"), {"kind": "log"}))
    if os.path.isdir(paths.REPLAYS):
        for fn in sorted(os.listdir(paths.REPLAYS)):
            if fn.endswith(".acmi"):
                src = os.path.join(paths.REPLAYS, fn)
                sources.append((src, os.path.join(DEST, "Replays", fn), _replay_info(src)))
    for src, dst, info in sources:
        h = sha256(src)
        key = os.path.relpath(dst, DEST).replace(os.sep, "/")
        if os.path.exists(dst) and sha256(dst) == h:
            manifest["files"].setdefault(key, {"sha256": h, "size": os.path.getsize(dst), **info})
            continue
        if os.path.exists(dst):  # same name, different content: keep both
            dst = os.path.join(os.path.dirname(dst), f"{os.path.splitext(os.path.basename(dst))[0]}-{h[:8]}{os.path.splitext(dst)[1]}")
            key = os.path.relpath(dst, DEST).replace(os.sep, "/")
        shutil.copy2(src, dst)
        manifest["files"][key] = {"sha256": h, "size": os.path.getsize(dst), **info}
        added += 1
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    print(f"archive: {added} new file(s) copied to {DEST}; manifest has {len(manifest['files'])} files ({MANIFEST})")


def verify():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    bad = missing = 0
    for key, info in manifest["files"].items():
        p = os.path.join(DEST, key.replace("/", os.sep))
        if not os.path.exists(p):
            missing += 1
            print("MISSING", key)
        elif sha256(p) != info["sha256"]:
            bad += 1
            print("CHANGED", key)
    print(f"verify: {len(manifest['files'])} files, {missing} missing, {bad} changed")
    return 1 if (bad or missing) else 0


def listing():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    for key, info in sorted(manifest["files"].items()):
        print(f"{info.get('kind', ''):6} {info.get('recorded') or '':20} {info.get('mission') or key:45} {info['size']:>10}  {info['sha256'][:12]}")


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "archive":
        archive()
    elif cmd == "verify":
        sys.exit(verify())
    elif cmd == "list":
        listing()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
