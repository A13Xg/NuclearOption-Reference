"""install: what it ships, what it refuses, and what it never touches (12DecAudit.md items 2, 4, 7, 10, 11 and 15)."""
import json
import os
import subprocess
import sys

import pytest

from conftest import ROOT, TOOLS

import install


def game_missions():
    return os.path.join(os.environ["NO_GAME_DATA"], "Missions")


def built(cli, name, pattern="single_tank"):
    for step in [("new", name, "--pattern", pattern, "--force"), ("build", name)]:
        r = cli("missionEngine", *step)
        assert r.returncode == 0, r.stdout + r.stderr
    return os.path.join(os.environ["NO_WORK"], name)


def age(path, seconds):
    """Make a file look SECONDS older than now (mtime decides what is stale)."""
    st = os.stat(path)
    os.utime(path, (st.st_atime - seconds, st.st_mtime - seconds))


# ---- the build must be what the spec says (item 2) ------------------------------------------------------------------------------------------
def test_install_refuses_a_build_older_than_the_spec(cli):
    work = built(cli, "stale_after_set")
    age(os.path.join(work, "stale_after_set.json"), 60)
    assert cli("missionEngine", "set", "stale_after_set", "description", '"changed after the build"').returncode == 0
    r = cli("missionEngine", "install", "stale_after_set", "--export", "local")
    assert r.returncode != 0 and "changed after the last build" in r.stderr
    assert "OUT OF DATE" in cli("missionEngine", "show", "stale_after_set").stdout
    assert "out of date" in cli("missionEngine", "list").stdout


def test_new_force_removes_the_old_build_brief_and_briefing(cli):
    work = built(cli, "fresh_start")
    for f in ("brief.json", "briefing.html", "briefing.fit.json", "my_notes.txt"):
        with open(os.path.join(work, f), "w") as fh:
            fh.write("{}")
    assert cli("missionEngine", "new", "fresh_start", "--force").returncode == 0
    left = set(os.listdir(work))
    assert left == {"spec.json", "my_notes.txt"}, left   # the engine's own outputs go; a file of the user's stays
    assert "last build: none" in cli("missionEngine", "show", "fresh_start").stdout
    r = cli("missionEngine", "install", "fresh_start", "--export", "local")
    assert r.returncode != 0 and "is not built" in r.stderr


# ---- a failed verification and a foreign folder are separate things (item 4) ----------------------------------------------------------------
def test_allow_fail_installs_a_failing_mission_and_says_so(cli):
    name = "no_ending"
    assert cli("missionEngine", "new", name, "--pattern", "single_tank", "--force").returncode == 0
    spec_file = os.path.join(os.environ["NO_WORK"], name, "spec.json")
    spec = json.load(open(spec_file, encoding="utf-8"))
    spec["events"] = [e for e in spec["events"] if "end" not in json.dumps(e.get("do", []))]
    with open(spec_file, "w", encoding="utf-8") as f:
        json.dump(spec, f)
    assert cli("missionEngine", "build", name).returncode != 0          # builds the file, fails verification
    r = cli("missionEngine", "install", name, "--export", "local")
    assert r.returncode != 0 and "--allow-fail" in r.stderr
    r = cli("missionEngine", "install", name, "--export", "local", "--allow-fail")
    assert r.returncode == 0, r.stderr
    assert "WARNING: installing a mission that fails verification" in r.stderr


def test_install_never_replaces_or_moves_a_folder_it_did_not_write(cli):
    name = "foreign"
    built(cli, name)
    folder = os.path.join(game_missions(), name)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "mine.json"), "w") as f:
        f.write("{}")
    for extra in ([], ["--allow-fail"]):
        r = cli("missionEngine", "install", name, "--export", "game", *extra)
        assert r.returncode != 0 and "not generated here" in r.stderr and "--as" in r.stderr
    assert os.listdir(folder) == ["mine.json"]
    assert cli("missionEngine", "install", name, "--force").returncode == 2   # the flag is gone: argparse refuses it


def test_install_refuses_a_folder_it_wrote_that_was_edited_since(cli, tmp_path):
    name = "edited_since"
    built(cli, name)
    assert cli("missionEngine", "install", name, "--export", "local").returncode == 0
    mission_file = os.path.join(os.environ["NO_OUT"], name, name + ".json")
    with open(mission_file, "a") as f:
        f.write(" ")                                                     # what a re-save in the editor does to the hash
    r = cli("missionEngine", "install", name, "--export", "local")
    assert r.returncode != 0 and "edited since" in r.stderr
    with pytest.raises(install.RefusedOverwrite):
        install.install_mission(name, {"objectives": []}, os.environ["NO_OUT"])


def test_reinstalling_an_unchanged_mission_replaces_its_own_folder(cli):
    name = "reinstall"
    built(cli, name)
    for _ in range(2):
        r = cli("missionEngine", "install", name, "--export", "local")
        assert r.returncode == 0, r.stderr


# ---- writes (item 7) ------------------------------------------------------------------------------------------------------------------------
def test_a_crash_between_mission_and_marker_does_not_lock_the_folder(tmp_path):
    mission = {"objectives": [], "units": "x"}
    folder = install.install_mission("crashy", {"objectives": [1]}, str(tmp_path))
    with open(os.path.join(folder, "crashy.json"), "wb") as f:           # the new mission was written, the marker still names the old one
        f.write(install._json_bytes(mission))
    install.install_mission("crashy", mission, str(tmp_path))
    marker = json.load(open(os.path.join(folder, install.MARKER), encoding="utf-8"))
    assert marker["sha256"] == install.sha256_of(os.path.join(folder, "crashy.json"))
    assert not [f for f in os.listdir(folder) if f.endswith(".tmp")]


def test_atomic_write_leaves_no_temporary_file_and_replaces_whole(tmp_path):
    import atomicio
    target = tmp_path / "f.json"
    atomicio.write_text(str(target), "first")
    atomicio.write_text(str(target), "second")
    assert target.read_text() == "second" and os.listdir(tmp_path) == ["f.json"]


# ---- names Windows mishandles (item 10) -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", ["con", "CON", "con.txt", "lpt1", "ab.", "ab ", "meta", "../up", "-dash"])
def test_install_as_refuses_names_windows_or_the_game_mishandle(cli, bad):
    built(cli, "as_names")
    r = cli("missionEngine", "install", "as_names", "--export", "local", f"--as={bad}")
    assert r.returncode != 0 and "not installed" in r.stderr
    assert not os.path.exists(os.path.join(os.environ["NO_OUT"], bad.strip(". ")))


def test_install_as_takes_a_display_name_with_spaces(cli):
    built(cli, "as_spaces")
    r = cli("missionEngine", "install", "as_spaces", "--export", "local", "--as", "Island Strike (v2)")
    assert r.returncode == 0, r.stderr
    assert os.path.isfile(os.path.join(os.environ["NO_OUT"], "Island Strike (v2)", "Island Strike (v2).json"))


# ---- the briefing that goes along (item 11) -------------------------------------------------------------------------------------------------
def test_briefing_is_copied_when_current_and_removed_when_not(cli):
    name = "brief_copy"
    work = built(cli, name)
    page = os.path.join(work, "briefing.html")
    with open(page, "w") as f:
        f.write("<html>current</html>")
    age(os.path.join(work, name + ".json"), 30)                         # the page is newer than the build: it is current
    age(os.path.join(work, "spec.json"), 60)
    r = cli("missionEngine", "install", name, "--export", "local")
    exported = os.path.join(os.environ["NO_OUT"], name, "briefing.html")
    assert r.returncode == 0 and "briefing copied" in r.stdout and os.path.isfile(exported)
    age(page, 120)                                                       # now older than the build: it describes another mission
    r = cli("missionEngine", "install", name, "--export", "local")
    assert r.returncode == 0 and "briefing not copied" in r.stdout
    assert not os.path.exists(exported) and "removed the earlier briefing" in r.stdout


def test_briefing_with_brief_json_newer_or_overflowing_is_not_copied(cli):
    name = "brief_rules"
    work = built(cli, name)
    for f in ("briefing.html", "brief.json"):
        with open(os.path.join(work, f), "w") as fh:
            fh.write("{}")
    age(os.path.join(work, name + ".json"), 60)
    age(os.path.join(work, "spec.json"), 90)
    age(os.path.join(work, "briefing.html"), 30)                        # brief.json changed after the page was rendered
    assert "brief.json changed" in cli("missionEngine", "install", name, "--export", "local").stdout
    age(os.path.join(work, "brief.json"), 60)
    with open(os.path.join(work, "briefing.fit.json"), "w") as f:
        json.dump({"status": "overflow", "detail": "2 pages"}, f)
    assert "does not fit one sheet" in cli("missionEngine", "install", name, "--export", "local").stdout


# ---- no game folder (item 15) ---------------------------------------------------------------------------------------------------------------
def test_without_the_game_the_mission_goes_to_the_local_folder(cli, tmp_path):
    name = "no_game"
    built(cli, name)
    env = dict(os.environ, NO_GAME_DATA=str(tmp_path / "no-such-game"), NO_OUT=str(tmp_path / "out"))
    r = subprocess.run([sys.executable, os.path.join(TOOLS, "missionEngine.py"), "install", name], cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr
    assert "Missions folder was not found" in r.stdout
    assert os.path.isfile(tmp_path / "out" / name / (name + ".json"))
    assert not (tmp_path / "no-such-game").exists()
