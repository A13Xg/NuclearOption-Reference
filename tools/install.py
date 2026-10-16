"""The one guarded writer for generated missions. Nothing else in this repo writes into the game's Missions folder.

install_mission(name, mission, dest_root)  writes <dest_root>/<name>/<name>.json and meta.json plus a marker file '.noref-generated' that
records the SHA-256 of the mission it wrote. A folder is overwritten only if it carries the marker and its mission file still has that hash
(so it was generated here and not edited since). A folder without the marker (a mission the user made or re-saved in the editor) is never touched;
with force=True it is first moved to <BACKUP>/overwritten/ (paths.BACKUP, outside the repo) and then replaced.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import sys

import paths

MARKER = ".noref-generated"


class RefusedOverwrite(Exception):
    pass


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _json_bytes(mission, encoding="utf-8"):
    return json.dumps(mission, indent=2).encode(encoding)


def install_mission(name, mission, dest_root, generator="mission_builder", force=False, encoding="utf-8"):
    """Write a mission folder under dest_root; returns the folder path. Raises RefusedOverwrite instead of replacing a folder that is not ours."""
    if not re.fullmatch(r"[\w][\w .+()-]*", name) or ".." in name or name.lower() == "meta":   # meta.json is written beside the mission
        raise ValueError(f"not a usable mission folder name: {name!r} (letters, digits, space and _ . + ( ) - only)")
    folder = os.path.join(dest_root, name)
    data = _json_bytes(mission, encoding)
    if os.path.isdir(folder):
        marker = os.path.join(folder, MARKER)
        mission_file = os.path.join(folder, name + ".json")
        ours = os.path.exists(marker) and os.path.exists(mission_file)
        if ours:
            try:
                ours = json.load(open(marker, encoding="utf-8")).get("sha256") == sha256_of(mission_file)
            except (OSError, ValueError):
                ours = False
        if not ours:
            if not force:
                raise RefusedOverwrite(f"{folder} exists and was not generated here (or was edited since); use --force (force=True) to move it to the backup folder and replace it")
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            keep = os.path.join(paths.BACKUP, "overwritten", f"{name}-{stamp}")
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.move(folder, keep)
            print(f"moved the existing {folder} to {keep}", file=sys.stderr)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name + ".json"), "wb") as f:
        f.write(data)
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"FileName": name}, separators=(",", ":")))
    with open(os.path.join(folder, MARKER), "w", encoding="utf-8") as f:
        json.dump({"generator": generator, "sha256": hashlib.sha256(data).hexdigest()}, f)
    return folder


def game_missions_dir():
    """The game's Missions folder if the game has been run here, else None."""
    return paths.MISSIONS if os.path.isdir(paths.GAME_DATA) else None
