"""pytest entry: runs each of the project's test scripts as a subprocess and requires exit code 0 (each script prints its own failures).

    pip install -r requirements.txt pytest
    pytest -q
Blocks that need the game's data folder (Workshop missions, replays) skip themselves and print a SKIPPED line.
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.parametrize("script", ["test_validator.py", "test_tools.py", "test_framework.py"])
def test_script(script):
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", script)], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-2000:]


def test_registries_match_candidates():
    p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "promote_loadout_registries.py")], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stdout + p.stderr
