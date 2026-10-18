"""Session logs: the conversation and tool-call records kept with each mission, and copied with a local export only."""
import os
import subprocess
import sys

from conftest import ROOT, TOOLS

PLAYER = '{"faction":"Boscali","aircraft":{"type":"Fighter1","at":{"x":-20000,"z":0},"alt":9000}}'
EVENT = '{"id":"End","when":{"seconds":60},"do":[{"end":{"result":"Victory"}}]}'


def env_for(tmp_path, **extra):
    env = dict(os.environ, NO_WORK=str(tmp_path / "work"), NO_OUT=str(tmp_path / "exported"), NO_GAME_DATA=str(tmp_path / "game"),
               NO_BACKUP=str(tmp_path / "backup"))
    env.update(extra)
    return env


def run(env, tool, *args):
    return subprocess.run([sys.executable, os.path.join(TOOLS, tool + ".py"), *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


def test_conversation_and_tool_calls_follow_the_mission_into_a_local_export(tmp_path):
    env = env_for(tmp_path)
    os.makedirs(tmp_path / "game" / "Missions")
    assert run(env, "missionEngine", "log", "user", "please make me a tiny mission").returncode == 0  # before any mission: pending
    assert run(env, "catalogUse", "find", "tank", "--why", "look for a tank").returncode == 0
    steps = [("new", "m"), ("set", "m", "player", PLAYER), ("add", "m", "events", EVENT), ("build", "m")]
    for step in steps:
        assert run(env, "missionEngine", *step).returncode == 0
    assert run(env, "missionEngine", "export", "m", "--why", "hand over").returncode == 0
    assert run(env, "missionEngine", "log", "final", "Here is your mission.").returncode == 0

    logs = tmp_path / "work" / "m" / "logs"
    conv = (logs / "conversation.md").read_text()
    calls = (logs / "tool_calls.md").read_text()
    assert conv.index("please make me a tiny mission") < conv.index("Here is your mission.")  # the pending entry joined the mission
    assert "· USER" in conv and "· AGENT FINAL" in conv
    assert calls.index("catalogUse find") < calls.index("missionEngine new") < calls.index("missionEngine export")
    assert "why: look for a tank" in calls and "why: hand over" in calls
    assert "--why" not in calls  # the reason is recorded, not passed to the tool
    assert not (tmp_path / "work" / ".pending").exists()

    exported = tmp_path / "exported" / "m" / "logs"
    assert "Here is your mission." in (exported / "conversation.md").read_text()  # kept in step after the export
    assert "missionEngine export" in (exported / "tool_calls.md").read_text()
    assert not (tmp_path / "game" / "Missions" / "m" / "logs").exists()  # never in the game's folder


def test_failed_commands_are_logged_with_their_exit_code(tmp_path):
    env = env_for(tmp_path)
    assert run(env, "missionEngine", "new", "f").returncode == 0
    run(env, "missionEngine", "add", "f", "units", '{"kind":"vehicle","id":"X","type":"NoSuchTank","faction":"Primeva","at":{"x":0,"z":0}}')
    assert run(env, "missionEngine", "build", "f").returncode != 0
    calls = (tmp_path / "work" / "f" / "logs" / "tool_calls.md").read_text()
    assert "missionEngine build (exit 1" in calls


def test_no_log_turns_logging_off(tmp_path):
    env = env_for(tmp_path, NO_LOG="1")
    assert run(env, "missionEngine", "new", "quiet").returncode == 0
    assert run(env, "catalogUse", "find", "tank").returncode == 0
    assert not (tmp_path / "work" / "quiet" / "logs").exists()


def test_log_rejects_an_unknown_kind(tmp_path):
    r = run(env_for(tmp_path), "missionEngine", "log", "thoughts", "hmm")
    assert r.returncode == 2
