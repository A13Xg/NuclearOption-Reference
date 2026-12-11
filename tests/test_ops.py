"""Edits of a finished mission (missionEngine.py ops: remove, clone, move, loadout and their refusals), sweep, and a corrupt spec.json (decFixUpdate E9)."""
import json
import os

import pytest

from nomlib import loadouts
from nomlib.ops import Mission, OpError


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A built copy of the sam_site pattern: a launcher, its radar (the target of 'Destroy the SAM radar'), point defence and a CAS1 player."""
    from conftest import run
    name = "ops_edits"
    for step in [("new", name, "--pattern", "sam_site", "--force"), ("build", name)]:
        r = run("missionEngine", *step)
        assert r.returncode == 0, r.stdout + r.stderr
    return os.path.join(os.environ["NO_WORK"], name, name + ".json")


def fresh(path):
    return Mission.load(path)


def test_remove_refuses_a_named_unit_and_cascade_cannot_empty_an_objective(built):
    m = fresh(built)
    with pytest.raises(OpError) as e:
        m.remove("vehicles", "SAM Radar")
    assert "Destroy the SAM radar" in str(e.value)
    with pytest.raises(OpError) as e:
        m.remove("vehicles", "SAM Radar", cascade=True)
    assert "no" in str(e.value)
    assert m.remove("vehicles", "Point Defence") == 0
    assert "Point Defence" not in m.names("vehicles")


def test_clone_copies_and_offsets_and_never_makes_a_second_player(built):
    m = fresh(built)
    src = m.get("vehicles", "SAM Launcher")["globalPosition"]
    names = m.clone("vehicles", "SAM Launcher", count=2, dx=100, dz=-50)
    assert names == ["SAM Launcher_1", "SAM Launcher_2"]
    p = m.get("vehicles", "SAM Launcher_2")["globalPosition"]
    assert (p["x"] - src["x"], p["z"] - src["z"]) == (200, -100)
    with pytest.raises(OpError):
        m.clone("vehicles", "SAM Launcher", count=1)          # SAM Launcher_1 exists
    player = next(o["UniqueName"] for o in m.data["aircraft"] if o.get("playerControlled"))
    m.clone("aircraft", player, count=1)
    assert sum(1 for o in m.data["aircraft"] if o.get("playerControlled")) == 1


def test_move_regrounds_vehicles_and_carries_their_orders(built):
    m = fresh(built)
    before = dict(m.get("vehicles", "SAM Launcher")["globalPosition"])
    assert m.move("SAM*", dx=500, dz=0) == 2
    after = m.get("vehicles", "SAM Launcher")["globalPosition"]
    import terrain
    assert after["x"] == before["x"] + 500 and after["y"] == pytest.approx(terrain.height_at("Terrain1", after["x"], after["z"]) + 3.0)   # back on the ground
    with pytest.raises(OpError):
        m.move("Nothing*", dx=1)


def test_loadout_takes_role_presets_and_refuses_armed_and_unfillable_roles(built):
    m = fresh(built)
    player = next(o for o in m.data["aircraft"] if o.get("playerControlled"))
    assert m.set_loadout(player["UniqueName"], "sead") == 1
    assert [k["Key"] for k in player["savedLoadout"]["Selected"]] == loadouts.preset("CAS1", "sead")
    keep = json.dumps(player["savedLoadout"])
    for bad in ("armed", "antiship", "nonsense"):
        with pytest.raises(OpError):
            m.set_loadout(player["UniqueName"], bad)
    with pytest.raises(OpError):
        m.set_loadout(player["UniqueName"], ["", "NotAMount"])
    assert json.dumps(player["savedLoadout"]) == keep            # a refused loadout changes nothing
    with pytest.raises(OpError):
        m.set_loadout("SAM Launcher", "air")                       # not an aircraft


def test_ops_cli_loadout_refusal_writes_nothing(cli, built, tmp_path):
    out = tmp_path / "o.json"
    r = cli("missionEngine", "ops", built, "loadout", "*", "armed", "-o", str(out))
    assert r.returncode != 0 and "pick a role" in r.stderr and not out.exists()
    r = cli("missionEngine", "ops", built, "loadout", "*", "strike", "-o", str(out))
    assert r.returncode == 0 and out.exists()


def test_sweep_builds_every_combination(cli):
    name = "sweep_me"
    assert cli("missionEngine", "new", name, "--pattern", "single_tank", "--force").returncode == 0
    r = cli("missionEngine", "sweep", name, "--vary", "player.aircraft.alt=3000,6000", "--vary", "units.0.hold=true,false")
    assert r.returncode == 0, r.stdout + r.stderr
    idx = json.load(open(os.path.join(os.environ["NO_WORK"], name, "sweep", "index.json")))
    assert len(idx) == 4 and all(x["status"] == "PASS" for x in idx)
    r = cli("missionEngine", "sweep", name, "--vary", "units.0.type=MBT9")
    assert r.returncode != 0 and "spec error" in r.stdout


@pytest.mark.parametrize("text", ['{"name": "x", "units": [', "", "\x00\x01"])
def test_a_corrupt_spec_json_is_reported_without_a_traceback(cli, text):
    name = "corrupt"
    assert cli("missionEngine", "new", name, "--force").returncode == 0
    with open(os.path.join(os.environ["NO_WORK"], name, "spec.json"), "w", encoding="utf-8") as f:
        f.write(text)
    for args in (("build", name), ("show", name), ("add", name, "units", '{"kind":"vehicle","id":"T","type":"MBT1","faction":"Primeva","at":{"x":0,"z":0}}')):
        r = cli("missionEngine", *args)
        assert r.returncode != 0 and "Traceback" not in r.stderr and "not valid JSON" in r.stderr
