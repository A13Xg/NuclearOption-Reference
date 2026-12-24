"""The three command-line tools: the documented commands run, a full build-and-install cycle works, and bad input fails cleanly."""
import json
import os
import re

import pytest

PLAYER = '{"faction":"Boscali","aircraft":{"type":"Fighter1","at":{"x":-20000,"z":0},"alt":9000,"heading":90,"speed":150}}'
SAM = '{"kind":"vehicle","id":"SAM Truck","type":"Truck2-RSAM","faction":"Primeva","at":{"auto":"land","near":{"x":-30000,"z":25000}},"heading":90}'
EVENTS = ('[{"id":"Destroy the SAM truck","when":{"destroyed":["SAM Truck"]},"do":[{"message":"SAM destroyed"},{"end":{"result":"Victory"}}]},'
          '{"id":"Out of time","when":{"seconds":600},"do":[{"end":{"result":"Defeat"}}]}]')

DOCUMENTED = [
    ("catalogUse", "guide"), ("catalogUse", "find", "fighter"), ("catalogUse", "find", "sam truck"), ("catalogUse", "use", "MBT1"),
    ("catalogUse", "use", "trigger.destroyed"), ("catalogUse", "use", "load.dup-names"), ("catalogUse", "list", "patterns"),
    ("catalogUse", "list", "unknowns"), ("catalogUse", "list", "types"), ("catalogUse", "where", "-30000", "25000", "--map", "Heartland"),
    ("catalogUse", "can", "Maris Airport", "Fighter1"), ("catalogUse", "find", "tank", "--where", "cost_musd<20"),
    ("verification", "--list-rules"), ("verification", "--explain", "unique-names"),
    ("missionEngine", "--help"), ("verification", "--help"), ("catalogUse", "--help"),
]


@pytest.mark.parametrize("args", DOCUMENTED, ids=lambda a: " ".join(a))
def test_documented_command_runs(cli, args):
    r = cli(*args)
    assert r.returncode == 0, r.stderr[-800:]
    assert "Traceback" not in r.stderr
    assert r.stdout.strip()


def test_worked_example_builds_and_installs(cli):
    """The worked example in SKILL.md, end to end (install goes to the temporary game folder set up in conftest)."""
    name = "sam_strike"
    steps = [("new", name, "--description", "Destroy the SAM truck before the clock runs out", "--force"),
             ("set", name, "player", PLAYER),
             ("add", name, "airbases", '{"name":"Maris Airport","owner":"Boscali"}'),
             ("add", name, "units", SAM),
             ("add", name, "events", EVENTS)]
    for step in steps:
        r = cli("missionEngine", *step)
        assert r.returncode == 0, (step, r.stdout, r.stderr)
    r = cli("missionEngine", "build", name)
    assert r.returncode == 0 and "VERIFICATION: PASS" in r.stdout, r.stdout[-1500:]
    os.makedirs(os.environ["NO_GAME_DATA"], exist_ok=True)
    r = cli("missionEngine", "install", name)
    assert r.returncode == 0, r.stdout + r.stderr
    assert os.path.isfile(os.path.join(os.environ["NO_GAME_DATA"], "Missions", name, name + ".json"))
    assert os.path.isfile(os.path.join(os.environ["NO_OUT"], name, name + ".json"))  # both destinations by default
    r = cli("verification", name, "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["status"] == "PASS"


def test_stdin_and_file_json(cli, tmp_path):
    name = "stdin_json"
    assert cli("missionEngine", "new", name, "--force").returncode == 0
    assert cli("missionEngine", "add", name, "units", "-", stdin=SAM).returncode == 0
    f = tmp_path / "events.json"
    f.write_text(EVENTS)
    assert cli("missionEngine", "add", name, "events", "@" + str(f)).returncode == 0
    r = cli("missionEngine", "show", name)
    assert "SAM Truck" in r.stdout and "Out of time" in r.stdout


@pytest.mark.parametrize("bad", ['{"kind":"vehicle"', '{"kind":"vehicle","id":"A","type":"MBT1","faction":"Primeva","at":{"x":NaN,"z":0}}', "[1, 2]"])
def test_bad_json_is_refused_without_traceback(cli, bad):
    assert cli("missionEngine", "new", "badjson", "--force").returncode == 0
    r = cli("missionEngine", "add", "badjson", "units", bad)
    assert r.returncode != 0
    assert "Traceback" not in r.stderr


@pytest.mark.parametrize("name", ["../escape", "a/b", "spec", ""])
def test_unusable_mission_names_are_refused(cli, name):
    r = cli("missionEngine", "new", name, "--force")
    assert r.returncode != 0
    assert "Traceback" not in r.stderr


def test_unknown_parameter_suggests_the_right_one(cli):
    assert cli("missionEngine", "new", "typo", "--force").returncode == 0
    r = cli("missionEngine", "add", "typo", "units", '{"kind":"vehicle","id":"T","type":"MBT1","faction":"Primeva","at":{"x":-30000,"z":25000},"hdg":90}')
    assert r.returncode != 0 and "REFUSED" in r.stderr and "Did you mean: heading?" in r.stderr   # add refuses an entry with a problem of its own (E6)
    assert '"T"' not in cli("missionEngine", "show", "typo", "--spec").stdout                 # and saves nothing
    r = cli("missionEngine", "build", "typo")
    assert r.returncode != 0


def test_verification_of_a_missing_file_fails_cleanly(cli):
    r = cli("verification", "no_such_mission")
    assert r.returncode != 0 and "Traceback" not in r.stderr


def test_ops_rename_updates_references(cli, tmp_path):
    name = "ops_src"
    for step in [("new", name, "--pattern", "single_tank", "--force"), ("build", name)]:
        assert cli("missionEngine", *step).returncode == 0
    src = os.path.join(os.environ["NO_WORK"], name, name + ".json")
    out = tmp_path / "renamed.json"
    r = cli("missionEngine", "ops", src, "rename", "vehicles", "Tank", "Panzer", "-o", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    text = out.read_text()
    assert "Panzer" in text and '"Tank"' not in text
    assert cli("verification", str(out)).returncode == 0


def test_ops_singular_list_name_gets_a_suggestion(cli):
    name = "ops_kind"
    for step in [("new", name, "--pattern", "single_tank", "--force"), ("build", name)]:
        assert cli("missionEngine", *step).returncode == 0
    src = os.path.join(os.environ["NO_WORK"], name, name + ".json")
    r = cli("missionEngine", "ops", src, "get", "vehicle", "Tank")
    assert r.returncode != 0 and "did you mean 'vehicles'" in r.stderr


@pytest.mark.skipif(os.name == "nt", reason="uses a POSIX shell pipe")
@pytest.mark.parametrize("tool,args", [("catalogUse", "list mounts"), ("verification", "--list-rules")])
def test_piped_output_closed_early_has_no_traceback(tool, args):
    """`tool ... | head -1`: the reader leaves early; the tool must stop quietly, not print a BrokenPipeError traceback."""
    import shlex
    import subprocess
    import sys
    from conftest import ROOT
    cmd = f"{shlex.quote(sys.executable)} tools/{tool}.py {args} | head -1 > /dev/null"
    for _ in range(3):  # the race between the writer and head exiting means one run may not hit the closed pipe
        r = subprocess.run(["sh", "-c", cmd], cwd=ROOT, capture_output=True, text=True, timeout=60)
        assert "Traceback" not in r.stderr, r.stderr


def _built(cli, name):
    for step in [("new", name, "--pattern", "single_tank", "--force"), ("build", name)]:
        assert cli("missionEngine", *step).returncode == 0


@pytest.mark.parametrize("flag,game,local", [("game", True, False), ("GameDir", True, False), ("local", False, True), ("LocalFolder", False, True)])
def test_export_flag_picks_one_destination(cli, flag, game, local):
    name = f"exp_{flag.lower()}"
    _built(cli, name)
    os.makedirs(os.environ["NO_GAME_DATA"], exist_ok=True)
    r = cli("missionEngine", "install", name, "--to", flag)
    assert r.returncode == 0, r.stdout + r.stderr
    assert os.path.isfile(os.path.join(os.environ["NO_GAME_DATA"], "Missions", name, name + ".json")) == game
    assert os.path.isfile(os.path.join(os.environ["NO_OUT"], name, name + ".json")) == local


def test_export_without_the_game_falls_back_to_the_local_folder(cli, tmp_path):
    import subprocess
    import sys
    from conftest import ROOT, TOOLS
    name = "exp_nogame"
    _built(cli, name)
    env = dict(os.environ, NO_GAME_DATA=str(tmp_path / "no-game-here"))
    r = subprocess.run([sys.executable, os.path.join(TOOLS, "missionEngine.py"), "install", name, "--to", "game"], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "Missions folder was not found" in r.stdout
    assert os.path.isfile(os.path.join(os.environ["NO_OUT"], name, name + ".json"))


def test_export_rejects_an_unknown_destination(cli):
    r = cli("missionEngine", "install", "anything", "--to", "cloud")
    assert r.returncode == 2 and "use game" in r.stderr


@pytest.mark.parametrize("old", [["--export", "local"], ["--export=game"]])
def test_the_old_export_flag_names_its_new_name(cli, old):
    r = cli("missionEngine", "install", "anything", *old)
    assert r.returncode != 0 and "--to game|local" in r.stdout + r.stderr


def test_skill_md_spec_example_builds_and_meets_its_intent(cli, tmp_path):
    """The JSON spec in SKILL.md's worked example, built with --spec."""
    import re
    text = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "nuclear-option-missions", "SKILL.md"), encoding="utf-8").read()
    spec = json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))
    p = tmp_path / "sam_strike.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    r = cli("missionEngine", "build", "skill_example", "--spec", str(p))
    assert r.returncode == 0 and "VERIFICATION: PASS" in r.stdout and "INTENT (" in r.stdout and "MISS" not in r.stdout, r.stdout[-1500:]


def test_list_airbases_shows_where_and_where_names_the_reason(cli):
    r = cli("catalogUse", "list", "airbases")
    assert r.returncode == 0 and "Maris Airport" in r.stdout and re.search(r"\[-?\d+, -?\d+, [A-Z][a-z]\d+; \d+ aircraft types seen\]", r.stdout)
    r = cli("catalogUse", "where", "-20000", "0", "--map", "Heartland")
    assert "not flat land:" in r.stdout and "nearest flat land" in r.stdout


def test_a_shared_name_lists_its_keys_and_removed_commands_name_their_replacement(cli):
    r = cli("catalogUse", "use", "GPO-500")
    assert r.returncode != 0 and "is the name of 3 things" in r.stderr + r.stdout and "bomb_500_single (mount)" in r.stderr + r.stdout
    r = cli("catalogUse", "use", "AGM-48")
    assert r.returncode == 0 and "ALSO NAMED 'AGM-48': AGM1_single (mount)" in r.stdout
    for old, new in (("show", "use"), ("overview", "map")):
        r = cli("catalogUse", old, "Heartland")
        assert r.returncode != 0 and f"use catalogUse.py {new}" in r.stderr + r.stdout
    r = cli("missionEngine", "export", "x")
    assert r.returncode != 0 and "missionEngine.py install" in r.stderr + r.stdout


def test_where_needs_its_map_and_reads_inland_water_and_can_finds_the_airbase_map(cli):
    assert cli("catalogUse", "where", "0", "0").returncode != 0
    r = cli("catalogUse", "where", "21921", "-13486", "--map", "Inverno")
    assert r.returncode == 0 and "water above sea level: none here; nearest water" in r.stdout
    r = cli("catalogUse", "can", "Kramenka Airport", "Fighter1")
    assert r.returncode == 0 and r.stdout.startswith("Fighter1 at Kramenka Airport (Airport3) on Terrain_inland1:")
    r = cli("catalogUse", "use", "unit.ship")
    assert "catalogUse.py use file.unit.ship" in r.stdout


def test_cards_and_components_never_share_an_id(cli):
    """R3: every mission-file card id starts with file., so an id names one thing."""
    from nomlib import library
    cards = library.cards()
    assert len(cards) == 48 and all(c.startswith("file.") for c in cards)
    assert not set(cards) & set(library.components())
    assert all(a.startswith("file.") for c in cards.values() for a in c.get("aliases", []))
    r = cli("catalogUse", "use", "unit.ship")
    assert r.stdout.startswith("# component unit.ship") and "fields:" not in r.stdout
    r = cli("catalogUse", "use", "file.unit.ship")
    assert r.stdout.startswith("# entity card file.unit.ship") and "use unit.ship" in r.stdout
    listed = [ln.split()[0] for ln in cli("catalogUse", "list", "cards").stdout.splitlines() if ln.strip()]
    assert len(listed) == 48 and all(x.startswith("file.") for x in listed)
    for old in ("objective.DestroyUnits", "entity:objective.DestroyUnits"):
        r = cli("catalogUse", "use", old)
        assert r.returncode != 0 and "file.objective.DestroyUnits" in r.stdout + r.stderr


def test_threats_takes_a_spec_without_a_name_and_marks_a_launcher_without_radar(cli, tmp_path):
    import json

    from helpers import spec_with
    s = spec_with(units=[{"kind": "vehicle", "id": "Blind", "type": "SAMTrailer1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}])
    del s["name"]
    p = tmp_path / "s.json"
    p.write_text(json.dumps(s), encoding="utf-8")
    r = cli("catalogUse", "threats", "-30000", "20000", "4000", "--spec", str(p))
    assert r.returncode == 0 and "Blind" in r.stdout and "NO RADAR" in r.stdout, r.stdout + r.stderr


def test_use_prints_a_bombs_armour_rating(cli):
    assert "armour rating: 7 " in cli("catalogUse", "use", "bomb_demolition_internal").stdout
    assert "armour rating: 10 " in cli("catalogUse", "use", "bomb_penetrator1_mount").stdout
