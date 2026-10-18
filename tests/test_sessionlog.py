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


def test_build_and_export_results_are_linked_to_the_run(tmp_path):
    import json
    env = env_for(tmp_path)
    build_session(env, "linked", "make it", "done")
    (r,) = runs(tmp_path, "m")
    folder = tmp_path / "logs" / "m" / r
    events = [json.loads(line) for line in (folder / "run.jsonl").read_text().splitlines()]
    builds = [e for e in events if e["type"] == "tool" and e["command"] == "build"]
    assert builds and builds[-1]["result"]["status"] == "PASS" and len(builds[-1]["result"]["sha256"]) == 64
    import hashlib
    sha = hashlib.sha256((tmp_path / "work" / "m" / "m.json").read_bytes()).hexdigest()
    assert builds[-1]["result"]["sha256"] == sha
    assert f"PASS {sha[:12]}" in (tmp_path / "logs" / "m" / "index.md").read_text()
    assert f"mission sha256 {sha}" in (folder / "tool_calls.md").read_text()
    assert {e["type"] for e in events} == {"tool", "conversation"}


def test_a_new_request_after_a_final_message_starts_a_new_run(tmp_path):
    env = env_for(tmp_path)
    assert run(env, "missionEngine", "new", "n").returncode == 0
    assert run(env, "missionEngine", "log", "user", "first request").returncode == 0
    assert run(env, "missionEngine", "log", "final", "first answer").returncode == 0
    assert run(env, "missionEngine", "log", "user", "second request").returncode == 0
    assert run(env, "missionEngine", "show", "n").returncode == 0
    first, second = runs(tmp_path, "n")
    assert "second request" not in (tmp_path / "logs" / "n" / first / "conversation.md").read_text()
    assert "second request" in (tmp_path / "logs" / "n" / second / "conversation.md").read_text()


def test_pinned_runs_keep_parallel_sessions_apart(tmp_path):
    env = env_for(tmp_path)
    for name in ("a", "b"):
        assert run(env, "missionEngine", "new", name, "--run", f"session-{name}").returncode == 0
    for name in ("a", "b"):  # interleaved, as two agents would be
        assert run(env, "missionEngine", "log", "user", f"request {name}", "--run", f"session-{name}").returncode == 0
        assert run(dict(env, NO_RUN=f"session-{name}"), "catalogUse", "find", "tank").returncode == 0
    for name in ("a", "b"):
        assert runs(tmp_path, name) == [f"session-{name}"]
        conv = (tmp_path / "logs" / name / f"session-{name}" / "conversation.md").read_text()
        other = "b" if name == "a" else "a"
        assert f"request {name}" in conv and f"request {other}" not in conv
        assert "catalogUse find" in (tmp_path / "logs" / name / f"session-{name}" / "tool_calls.md").read_text()


def test_export_log_modes(tmp_path):
    env = env_for(tmp_path)
    build_session(env, "one", "first", "done one")
    build_session(env, "two", "second", "done two")
    exported = tmp_path / "exported" / "m" / "logs"
    assert len([d for d in os.listdir(exported) if (exported / d).is_dir()]) == 2  # all runs by default
    r = run(env, "missionEngine", "export", "m", "--logs", "latest")
    assert r.returncode == 0 and "the latest run" in r.stdout
    assert [d for d in os.listdir(exported) if (exported / d).is_dir()] == [runs(tmp_path, "m")[-1]]
    r = run(env, "missionEngine", "export", "m", "--no-logs")
    assert r.returncode == 0 and "left out" in r.stdout
    assert not exported.exists()
    assert run(env, "missionEngine", "log", "agent", "later note").returncode == 0
    assert not exported.exists()  # no longer kept in step


def test_logs_listing_and_prune(tmp_path):
    import json
    env = env_for(tmp_path)
    for i in range(3):
        build_session(env, f"r{i}", f"request {i}", f"final {i}")
    r = run(env, "missionEngine", "logs", "m", "--json")
    rows = json.loads(r.stdout)
    assert len(rows) == 3 and all(x["request"] and x["final"] and x["last_build"]["status"] == "PASS" for x in rows)
    assert all(x["why"] < x["calls"] for x in rows)  # export and log steps had no --why
    r = run(env, "missionEngine", "logs", "m", "--keep", "1")
    assert "would remove" in r.stdout and len(runs(tmp_path, "m")) == 3  # a dry run without --yes
    assert run(env, "missionEngine", "logs", "m", "--keep", "1", "--yes").returncode == 0
    assert len(runs(tmp_path, "m")) == 1


def test_recorded_command_uses_windows_quoting_on_windows(monkeypatch):
    import sessionlog
    monkeypatch.setattr(sessionlog.os, "name", "nt")
    assert sessionlog.command_line("missionEngine", ["add", "m", "units", '{"id": "A B"}']) == 'python tools/missionEngine.py add m units "{\\"id\\": \\"A B\\"}"'
    monkeypatch.setattr(sessionlog.os, "name", "posix")
    assert sessionlog.command_line("catalogUse", ["find", "sam truck"]) == "python tools/catalogUse.py find 'sam truck'"
