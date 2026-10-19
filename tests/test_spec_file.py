"""The whole-spec workflow: new --spec and build --spec read a complete spec from a file or stdin."""
import json

from helpers import END, spec_with

TANK = {"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}


def write(tmp_path, spec, name="mission.json"):
    p = tmp_path / name
    p.write_text(json.dumps(spec), encoding="utf-8")
    return str(p)


def test_new_from_file_names_it_after_the_mission(cli, tmp_path):
    r = cli("missionEngine", "new", "whole_a", "--spec", write(tmp_path, spec_with(units=[TANK])), "--force")
    assert r.returncode == 0 and "builds: yes" in r.stdout and "saved as 'whole_a'" in r.stdout
    assert json.loads(cli("missionEngine", "show", "whole_a", "--spec").stdout)["name"] == "whole_a"


def test_new_from_stdin(cli):
    r = cli("missionEngine", "new", "whole_b", "--spec", "-", "--force", stdin=json.dumps(spec_with(units=[TANK])))
    assert r.returncode == 0 and "builds: yes" in r.stdout


def test_every_problem_is_listed(cli, tmp_path):
    bad = [dict(TANK, id=f"T{i}", type="Nope") for i in range(8)]
    r = cli("missionEngine", "new", "whole_c", "--spec", write(tmp_path, spec_with(units=bad)), "--force")
    assert r.stdout.count("is not a vehicle key") == 8 and "more" not in r.stdout


def test_build_from_file_replaces_the_spec(cli, tmp_path):
    cli("missionEngine", "new", "whole_d", "--force")
    r = cli("missionEngine", "build", "whole_d", "--spec", write(tmp_path, spec_with(units=[TANK], events=[END])))
    assert r.returncode == 0 and "replaced work/whole_d/spec.json" in r.stdout and "VERIFICATION: PASS" in r.stdout


def test_build_from_file_creates_the_mission(cli, tmp_path):
    r = cli("missionEngine", "build", "whole_e", "--spec", write(tmp_path, spec_with(units=[TANK])))
    assert r.returncode == 0 and "created work/whole_e/spec.json" in r.stdout


def test_spec_that_is_not_an_object_is_refused(cli, tmp_path):
    r = cli("missionEngine", "new", "whole_f", "--spec", write(tmp_path, [1, 2]), "--force")
    assert r.returncode != 0 and "one JSON object" in r.stdout + r.stderr


def test_spec_with_pattern_is_refused(cli, tmp_path):
    r = cli("missionEngine", "new", "whole_g", "--spec", write(tmp_path, spec_with()), "--pattern", "single_tank", "--force")
    assert r.returncode != 0


def test_show_lists_group_member_ids(cli, tmp_path):
    site = {"kind": "cluster", "id": "Site", "types": ["gabionBunker1"], "count": 3, "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
    cli("missionEngine", "new", "whole_h", "--spec", write(tmp_path, spec_with(units=[site])), "--force")
    assert "Site_1 .. Site_3" in cli("missionEngine", "show", "whole_h").stdout
