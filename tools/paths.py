"""Where things are on this machine. Every tool that touches the game takes its paths from here.

  GAME_DATA     the game's data folder (Missions, Replays, Player.log). Override: environment variable NO_GAME_DATA.
  GAME_INSTALL  the game's install folder (Assembly-CSharp.dll, the .assets files). Override: NUCLEAR_OPTION_DIR; otherwise read from the
                'Mono path[0]' line at the top of Player.log, then the Steam default.
  BACKUP        where install.py --force moves a mission folder it replaces, outside the repo. Override: NO_BACKUP.
  REPO          this repository.
  WORK          where missionEngine.py keeps missions being built (<WORK>/<name>/spec.json). Override: NO_WORK.
  OUT           exportedMissions/: the local copy install writes (always, unless --export game finds the game). Override: NO_OUT.
  VERSION_FILE  this repo's own major.minor.incremental version file (tools/version.py). Override: NO_VERSION_FILE.
  LEDGER_FILE   this repo's own running ledger of unpushed work (tools/ledger.py). Override: NO_LEDGER_FILE.

Usage: python tools/paths.py [--json]   print them and whether they exist.
"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")
WORK = os.environ.get("NO_WORK") or os.path.join(REPO, "work")
OUT = os.environ.get("NO_OUT") or os.path.join(REPO, "exportedMissions")
GAME_DATA = os.environ.get("NO_GAME_DATA") or os.path.join(HOME, "AppData", "LocalLow", "Shockfront", "NuclearOption")
MISSIONS = os.path.join(GAME_DATA, "Missions")
PLAYER_LOG = os.path.join(GAME_DATA, "Player.log")
PLAYER_LOG_PREV = os.path.join(GAME_DATA, "Player-prev.log")
BACKUP = os.environ.get("NO_BACKUP") or os.path.join(HOME, "Documents", "NuclearOption-Reference-backup")
STEAM_DEFAULT = r"C:\Program Files (x86)\Steam\steamapps"
VERSION_FILE = os.environ.get("NO_VERSION_FILE") or os.path.join(REPO, "VERSION")
LEDGER_FILE = os.environ.get("NO_LEDGER_FILE") or os.path.join(REPO, "LEDGER.json")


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


def describe():
    rows = [("REPO", REPO), ("WORK", WORK), ("OUT", OUT), ("GAME_DATA", GAME_DATA), ("MISSIONS", MISSIONS), ("PLAYER_LOG", PLAYER_LOG),
            ("GAME_INSTALL", GAME_INSTALL), ("BACKUP", BACKUP), ("VERSION_FILE", VERSION_FILE), ("LEDGER_FILE", LEDGER_FILE)]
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
