"""Shared setup: tools/ on sys.path, and every folder the tools write to redirected into a temporary directory,
so the tests never touch the real work/, exportedMissions/, logs/ or the game's Missions folder."""
import os
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")

_TMP = tempfile.mkdtemp(prefix="noref-tests-")
for var, sub in (("NO_WORK", "work"), ("NO_OUT", "out"), ("NO_GAME_DATA", "game-data"), ("NO_BACKUP", "backup"), ("NO_LOGS", "logs")):
    os.environ[var] = os.path.join(_TMP, sub)  # set before any tool module is imported: paths.py reads them at import
os.environ["NO_VERSION_FILE"] = os.path.join(_TMP, "VERSION")      # tools/version.py: never touch the repo's own VERSION file
os.environ["NO_LEDGER_FILE"] = os.path.join(_TMP, "LEDGER.json")   # tools/ledger.py: never touch the repo's own LEDGER.json

sys.path.insert(0, TOOLS)


def run(tool, *args, stdin=None):
    """Run python tools/<tool>.py ARGS from the repository root; returns the CompletedProcess (text)."""
    return subprocess.run([sys.executable, os.path.join(TOOLS, tool + ".py"), *args], cwd=ROOT, input=stdin,
                          capture_output=True, text=True, encoding="utf-8", env=os.environ.copy(), timeout=120)


@pytest.fixture
def cli():
    return run
