"""Where things are on this machine. Every tool that touches the game takes its paths from here.

  GAME_DATA     the game's data folder (Missions, Replays, Player.log). Override: environment variable NO_GAME_DATA.
  GAME_INSTALL  the game's install folder (Assembly-CSharp.dll, the .assets files). Override: NUCLEAR_OPTION_DIR; otherwise read from the
                'Mono path[0]' line at the top of Player.log, then the Steam default.
  WORKSHOP      Steam Workshop items for Nuclear Option (Steam app 2168680). Override: NO_WORKSHOP.
  ARCHIVE       where evidence copies live, outside the repo. Override: NO_ARCHIVE.
  HEADLESS_LOGS the logs of headless runs (<ARCHIVE>/headless-logs/<session>/<mission>-<stamp>.log), written by headless.py, archived by evidence.py.
  REPO          this repository.

Usage: python tools/paths.py [--json]   print them and whether they exist.
"""
import hashlib
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")
GAME_DATA = os.environ.get("NO_GAME_DATA") or os.path.join(HOME, "AppData", "LocalLow", "Shockfront", "NuclearOption")
MISSIONS = os.path.join(GAME_DATA, "Missions")
REPLAYS = os.path.join(GAME_DATA, "Replays")
PLAYER_LOG = os.path.join(GAME_DATA, "Player.log")
PLAYER_LOG_PREV = os.path.join(GAME_DATA, "Player-prev.log")
ARCHIVE = os.environ.get("NO_ARCHIVE") or os.path.join(HOME, "Documents", "NuclearOption-Reference-archive")
HEADLESS_LOGS = os.path.join(ARCHIVE, "headless-logs")
STEAM_DEFAULT = r"C:\Program Files (x86)\Steam\steamapps"


def _install_from_log():
    """The install folder named on the 'Mono path[0] = .../NuclearOption_Data/Managed' line at the top of Player.log."""
    for log in (PLAYER_LOG, PLAYER_LOG_PREV):
        try:
            with open(log, encoding="utf-8", errors="replace") as f:
                head = f.read(20000)
        except OSError:
            continue
        m = re.search(r"Mono path\[0\] = '([^']+?)[\\/]NuclearOption_Data[\\/]Managed'", head)
        if m:
            return m.group(1).replace("/", os.sep)
    return None


def game_install():
    return os.environ.get("NUCLEAR_OPTION_DIR") or _install_from_log() or os.path.join(STEAM_DEFAULT, "common", "Nuclear Option")


GAME_INSTALL = game_install()
# the Workshop folder sits in the same Steam library as the game: <library>/steamapps/common/<game> -> <library>/steamapps/workshop/content/2168680
_steamapps = os.path.dirname(os.path.dirname(GAME_INSTALL))
WORKSHOP = os.environ.get("NO_WORKSHOP") or os.path.join(_steamapps if os.path.basename(_steamapps).lower() == "steamapps" else STEAM_DEFAULT, "workshop", "content", "2168680")
MANAGED = os.path.join(GAME_INSTALL, "NuclearOption_Data", "Managed")


def build_stamp():
    """sha256 of the game's Assembly-CSharp.dll (identifies the game build), or None when the game is not installed. decompile_game.py and extract_game_data.py stamp their output with it."""
    dll = os.path.join(MANAGED, "Assembly-CSharp.dll")
    if not os.path.exists(dll):
        return None
    h = hashlib.sha256()
    with open(dll, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def describe():
    rows = [("REPO", REPO), ("GAME_DATA", GAME_DATA), ("MISSIONS", MISSIONS), ("REPLAYS", REPLAYS), ("PLAYER_LOG", PLAYER_LOG),
            ("GAME_INSTALL", GAME_INSTALL), ("WORKSHOP", WORKSHOP), ("ARCHIVE", ARCHIVE)]
    return [(name, path, os.path.exists(path)) for name, path in rows]


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.json:
        print(json.dumps([{"name": n, "path": p, "exists": e} for n, p, e in describe()], indent=1))
    else:
        for name, path, exists in describe():
            print(f"{name:13} {'ok     ' if exists else 'MISSING'} {path}")
