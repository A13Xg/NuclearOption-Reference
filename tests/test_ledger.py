"""tools/ledger.py: add, list, find by id or keyword, remove, clear -- and that ids are never reused."""
import json
import os

import pytest


@pytest.fixture(autouse=True)
def fresh_ledger_file():
    """Each test gets its own empty ledger so tests never see each other's entries."""
    path = os.environ["NO_LEDGER_FILE"]
    if os.path.exists(path):
        os.remove(path)
    yield path
    if os.path.exists(path):
        os.remove(path)


def test_empty_ledger_list(cli):
    r = cli("ledger", "list")
    assert r.returncode == 0, r.stderr
    assert "empty" in r.stdout.lower()


def test_add_and_list(cli):
    cli("ledger", "add", "fixed the timebar overlap")
    cli("ledger", "add", "added the version tool")
    r = cli("ledger", "list", "--json")
    entries = json.loads(r.stdout)
    assert [e["text"] for e in entries] == ["fixed the timebar overlap", "added the version tool"]
    assert [e["id"] for e in entries] == [1, 2]


def test_find_by_keyword_is_case_insensitive(cli):
    cli("ledger", "add", "Fixed the Timebar overlap")
    cli("ledger", "add", "added the version tool")
    r = cli("ledger", "find", "timebar", "--json")
    hits = json.loads(r.stdout)
    assert len(hits) == 1 and "Timebar" in hits[0]["text"]


def test_find_by_id_number(cli):
    cli("ledger", "add", "first thing")
    cli("ledger", "add", "second thing")
    r = cli("ledger", "find", "2", "--json")
    hits = json.loads(r.stdout)
    assert len(hits) == 1 and hits[0]["text"] == "second thing"


def test_remove_by_id(cli):
    cli("ledger", "add", "keep me")
    cli("ledger", "add", "remove me")
    r = cli("ledger", "remove", "2", "--json")
    removed = json.loads(r.stdout)
    assert removed["text"] == "remove me"
    remaining = json.loads(cli("ledger", "list", "--json").stdout)
    assert [e["text"] for e in remaining] == ["keep me"]


def test_remove_missing_id_fails_clearly(cli):
    r = cli("ledger", "remove", "99")
    assert r.returncode != 0
    assert "99" in r.stderr


def test_ids_are_never_reused_after_removal(cli):
    """The id a reader cited (e.g. "entry #2") keeps meaning the same thing even after other entries come and go."""
    cli("ledger", "add", "one")
    cli("ledger", "add", "two")
    cli("ledger", "remove", "1")
    r = cli("ledger", "add", "three", "--json")
    entry = json.loads(r.stdout)
    assert entry["id"] == 3  # not 1, even though id 1 is free


def test_clear_empties_the_ledger_and_reports_the_count(cli):
    cli("ledger", "add", "one")
    cli("ledger", "add", "two")
    r = cli("ledger", "clear", "--json")
    assert json.loads(r.stdout) == {"cleared": 2}
    assert "empty" in cli("ledger", "list").stdout.lower()


def test_clear_on_empty_ledger_reports_zero(cli):
    r = cli("ledger", "clear", "--json")
    assert json.loads(r.stdout) == {"cleared": 0}
