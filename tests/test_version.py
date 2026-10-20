"""tools/version.py: show, bump, and the incremental-rolls-into-minor cap."""
import json
import os

import pytest


@pytest.fixture(autouse=True)
def fresh_version_file():
    """Each test gets its own VERSION file so tests never see each other's bumps."""
    path = os.environ["NO_VERSION_FILE"]
    if os.path.exists(path):
        os.remove(path)
    yield path
    if os.path.exists(path):
        os.remove(path)


def test_show_with_no_file_yet_is_zero(cli):
    r = cli("version", "show", "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"version": "0.0.0", "major": 0, "minor": 0, "incremental": 0, "rolled_over": False}


def test_bump_incremental(cli, fresh_version_file):
    with open(fresh_version_file, "w", encoding="utf-8") as f:
        f.write("1.4.2\n")
    r = cli("version", "bump", "incremental", "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"version": "1.4.3", "major": 1, "minor": 4, "incremental": 3, "rolled_over": False}


def test_incremental_caps_at_nine_and_rolls_into_minor(cli, fresh_version_file):
    with open(fresh_version_file, "w", encoding="utf-8") as f:
        f.write("1.4.9\n")
    r = cli("version", "bump", "incremental", "--json")
    assert r.returncode == 0, r.stderr
    body = json.loads(r.stdout)
    assert body == {"version": "1.5.0", "major": 1, "minor": 5, "incremental": 0, "rolled_over": True}


def test_bump_minor_resets_incremental_and_is_uncapped(cli, fresh_version_file):
    with open(fresh_version_file, "w", encoding="utf-8") as f:
        f.write("1.4.7\n")
    r = cli("version", "bump", "minor", "--json")
    assert json.loads(r.stdout) == {"version": "1.5.0", "major": 1, "minor": 5, "incremental": 0, "rolled_over": False}


def test_bump_major_resets_minor_and_incremental(cli, fresh_version_file):
    with open(fresh_version_file, "w", encoding="utf-8") as f:
        f.write("1.4.7\n")
    r = cli("version", "bump", "major", "--json")
    assert json.loads(r.stdout) == {"version": "2.0.0", "major": 2, "minor": 0, "incremental": 0, "rolled_over": False}


def test_bump_requires_a_kind(cli):
    r = cli("version", "bump")
    assert r.returncode != 0
    assert "kind" in r.stderr.lower()


def test_nine_pushes_in_a_row_land_on_the_tenth_rolled_over(cli, fresh_version_file):
    """The literal spec: pushes 1-9 just increment; the 10th rolls into minor instead of becoming .10."""
    with open(fresh_version_file, "w", encoding="utf-8") as f:
        f.write("0.0.0\n")
    last = None
    for i in range(1, 11):
        r = cli("version", "bump", "incremental", "--json")
        assert r.returncode == 0, r.stderr
        last = json.loads(r.stdout)
        if i < 10:
            assert last["incremental"] == i and last["minor"] == 0 and not last["rolled_over"]
    assert last == {"version": "0.1.0", "major": 0, "minor": 1, "incremental": 0, "rolled_over": True}
