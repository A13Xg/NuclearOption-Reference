"""The one guarded writer for generated missions. Nothing else in this repo writes into the game's Missions folder.

install_mission(name, mission, dest_root)  writes <dest_root>/<name>/<name>.json and meta.json plus a marker file '.noref-generated' that
records the SHA-256 of the mission it wrote. A folder is overwritten only if it carries the marker and its mission file still has that hash
(so it was generated here and not edited since). A folder without the marker, or one edited since (a mission the user made or re-saved in the
editor), is never touched, moved or deleted: install under another name (--as) or let the user remove it.

Each file is written whole through a temporary file (tools/atomicio.py), the mission first and the marker last. A crash between the two
leaves the new mission beside the old marker; the next install of the same mission recognises its own bytes and goes ahead.
"""
import hashlib
import json
import os
import re

import atomicio
import paths

MARKER = ".noref-generated"
# Windows device names: a folder named like one (also with an extension, con.txt) cannot be opened in Explorer or the game
WINDOWS_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


class RefusedOverwrite(Exception):
    pass


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _json_bytes(mission, encoding="utf-8"):
    return json.dumps(mission, indent=2).encode(encoding)


def name_problem(name):
    """Why NAME cannot be a mission folder in the game's Missions folder, or None when it can."""
    if not re.fullmatch(r"[\w][\w .+()-]*", name) or ".." in name:
        return f"not a usable mission folder name: {name!r} (letters, digits, space and _ . + ( ) - only, starting with a letter or digit)"
    if name.lower() == "meta":   # meta.json is written beside the mission
        return "not a usable mission folder name: 'meta' (meta.json is written beside the mission)"
    if name.split(".")[0].strip().lower() in WINDOWS_RESERVED:
        return f"not a usable mission folder name: {name!r} is a Windows device name"
    if name[-1] in ". ":
        return f"not a usable mission folder name: {name!r} ends in {'a dot' if name[-1] == '.' else 'a space'}, which Windows drops from a folder name"
    return None


def _ours(folder, name, new_hash):
    """True when the folder holds a mission this tool wrote and nobody edited since (or exactly the mission about to be written)."""
    marker, mission_file = os.path.join(folder, MARKER), os.path.join(folder, name + ".json")
    if not (os.path.exists(marker) and os.path.exists(mission_file)):
        return False
    try:
        with open(marker, encoding="utf-8") as f:
            recorded = json.load(f).get("sha256")
        actual = sha256_of(mission_file)
    except (OSError, ValueError, AttributeError):
        return False
    return actual in (recorded, new_hash)


def install_mission(name, mission, dest_root, generator="missionEngine", encoding="utf-8"):
    """Write a mission folder under dest_root; returns the folder path. Raises ValueError for a name Windows or the game cannot use, and
    RefusedOverwrite instead of replacing a folder that is not ours."""
    problem = name_problem(name)
    if problem:
        raise ValueError(problem)
    folder = os.path.join(dest_root, name)
    data = _json_bytes(mission, encoding)
    new_hash = hashlib.sha256(data).hexdigest()
    if os.path.isdir(folder) and os.listdir(folder) and not _ours(folder, name, new_hash):
        raise RefusedOverwrite(f"{folder} exists and was not generated here (or was edited since, for example re-saved in the editor); it is left as it is. "
                               f"Install under another name (--as NAME), or move or delete that folder yourself if you no longer need it")
    atomicio.write_bytes(os.path.join(folder, name + ".json"), data)
    atomicio.write_text(os.path.join(folder, "meta.json"), json.dumps({"FileName": name}, separators=(",", ":")))
    atomicio.write_text(os.path.join(folder, MARKER), json.dumps({"generator": generator, "sha256": new_hash}))
    return folder


def game_missions_dir():
    """The game's Missions folder if the game has been run here, else None."""
    return paths.MISSIONS if os.path.isdir(paths.GAME_DATA) else None
