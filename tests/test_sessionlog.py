"""Session logs: grouped by mission, one folder per run, kept across runs, and copied with a local export only."""
import os
import subprocess
import sys

from conftest import ROOT, TOOLS

PLAYER = '{"faction":"Boscali","aircraft":{"type":"Fighter1","at":{"x":-20000,"z":0},"alt":9000}}'
EVENT = '{"id":"End","when":{"seconds":60},"do":[{"end":{"result":"Victory"}}]}'


def env_for(tmp_path, **extra):
    env = dict(os.environ, NO_WORK=str(tmp_path / "work"), NO_OUT=str(tmp_path / "exported"), NO_GAME_DATA=str(tmp_path / "game"),
               NO_BACKUP=str(tmp_path / "backup"), NO_LOGS=str(tmp_path / "logs"))
    env.update(extra)
    return env


def run(env, tool, *args):
    return subprocess.run([sys.executable, os.path.join(TOOLS, tool + ".py"), *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


def runs(tmp_path, mission):
    base = tmp_path / "logs" / mission
    return sorted(d for d in os.listdir(base) if (base / d).is_dir()) if base.exists() else []


def build_session(env, title, request, final):
    assert run(env, "missionEngine", "log", "start", title).returncode == 0
    assert run(env, "missionEngine", "log", "user", request).returncode == 0
    assert run(env, "catalogUse", "find", "tank", "--why", "look for a tank").returncode == 0  # before the mission is named
    for step in [("new", "m", "--force"), ("set", "m", "player", PLAYER), ("add", "m", "events", EVENT, "--replace"), ("build", "m")]:
        assert run(env, "missionEngine", *step, "--why", f"step {step[0]}").returncode == 0
    assert run(env, "missionEngine", "export", "m").returncode == 0
    assert run(env, "missionEngine", "log", "final", final).returncode == 0


def test_a_run_is_filed_under_its_mission_and_exported_locally(tmp_path):
    env = env_for(tmp_path)
    os.makedirs(tmp_path / "game" / "Missions")
    build_session(env, "first try", "please make me a tiny mission", "Here is your mission.")
    (run_dir,) = runs(tmp_path, "m")
    assert run_dir.endswith("-first-try")
    folder = tmp_path / "logs" / "m" / run_dir
    conv, calls = (folder / "conversation.md").read_text(), (folder / "tool_calls.md").read_text()
    assert conv.index("please make me a tiny mission") < conv.index("Here is your mission.")
    assert calls.index("catalogUse find") < calls.index("missionEngine new") < calls.index("missionEngine export")
    assert "why: look for a tank" in calls and "why: step new" in calls and "why: (not given)" in calls
    assert "--why" not in calls  # the reason is recorded, not passed to the tool
    assert not runs(tmp_path, "_unassigned")  # the run moved under the mission
    index = (tmp_path / "logs" / "m" / "index.md").read_text()
    assert run_dir in index and "please make me a tiny mission" in index and "Here is your mission." in index
    exported = tmp_path / "exported" / "m" / "logs"
    assert "Here is your mission." in (exported / run_dir / "conversation.md").read_text()  # kept in step after the export
    assert (exported / "index.md").exists()
    assert not (tmp_path / "game" / "Missions" / "m" / "logs").exists()  # never in the game's folder


def test_runs_stay_separate_and_survive_new_force_and_delete(tmp_path):
    env = env_for(tmp_path)
    build_session(env, "first", "make it", "done once")
    build_session(env, "second", "make it again but harder", "done twice")
    first, second = runs(tmp_path, "m")
    base = tmp_path / "logs" / "m"
    assert "done once" in (base / first / "conversation.md").read_text() and "done twice" not in (base / first / "conversation.md").read_text()
    assert "done twice" in (base / second / "conversation.md").read_text()
    assert run(env, "missionEngine", "delete", "m", "--yes").returncode == 0
    assert runs(tmp_path, "m") == [first, second]  # deleting the mission keeps its logs


def test_a_long_pause_starts_a_new_run(tmp_path):
    env = env_for(tmp_path, NO_LOG_IDLE_MIN="0")
    assert run(env, "missionEngine", "new", "p").returncode == 0
    assert run(env, "missionEngine", "show", "p").returncode == 0
    assert len(runs(tmp_path, "p")) == 2


def test_failed_commands_are_logged_with_their_exit_code(tmp_path):
    env = env_for(tmp_path)
    assert run(env, "missionEngine", "new", "f").returncode == 0
    run(env, "missionEngine", "add", "f", "units", '{"kind":"vehicle","id":"X","type":"NoSuchTank","faction":"Primeva","at":{"x":0,"z":0}}')
    assert run(env, "missionEngine", "build", "f").returncode != 0
    (r,) = runs(tmp_path, "f")
    assert "missionEngine build (exit 1" in (tmp_path / "logs" / "f" / r / "tool_calls.md").read_text()


def test_no_log_turns_logging_off(tmp_path):
    env = env_for(tmp_path, NO_LOG="1")
    assert run(env, "missionEngine", "new", "quiet").returncode == 0
    assert run(env, "catalogUse", "find", "tank").returncode == 0
    assert not (tmp_path / "logs").exists()


def test_log_rejects_an_unknown_kind_and_missing_text(tmp_path):
    env = env_for(tmp_path)
    assert run(env, "missionEngine", "log", "thoughts", "hmm").returncode == 2
    assert run(env, "missionEngine", "log", "user").returncode == 1
