"""The repository is public: what is tracked must be fit to publish (CLAUDE.md / AGENTS.md "Publishing rules")."""
import os
import re
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tracked():
    try:
        r = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [p for p in r.stdout.decode("utf-8").split("\0") if p]


# game files, decompiled code, replays and archives; the terrain grids are the one compressed file allowed
FORBIDDEN_EXT = (".assets", ".bundle", ".resource", ".ress", ".resS", ".dll", ".exe", ".pdb", ".cs", ".acmi", ".zip", ".7z", ".rar", ".tar", ".tgz",
                 ".bz2", ".xz", ".deprec", ".lnk")
ALLOWED_COMPRESSED = re.compile(r"^world/terrain/[^/]+\.grid\.i16\.gz$")
# the old material lives in history only; the local folders are git-ignored
FORBIDDEN_DIRS = ("archive/", "test_cases/", "candidates/", "analysis/", "logs/", "work/", "exportedMissions/", "eval/runs/", ".claude/")
FORBIDDEN_FILES = re.compile(r"^(HANDOFF|TODO|INDEX|GUIDE|decFixUpdate)\.md$|^0\d_[A-Z_]+\.md$")

HOME_PATH = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!Public\b)[A-Za-z0-9._-]+|/home/[a-z][a-z0-9_-]*/|(?<![A-Za-z]:)/Users/(?!Public\b)[A-Za-z][A-Za-z0-9._-]*/")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_OK = ("noreply@anthropic.com", "noreply@github.com")
TOKEN = re.compile(r"sk-ant-[A-Za-z0-9-]{10,}|sk-[A-Za-z0-9]{32,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}")


def test_no_game_files_archives_or_old_material_are_tracked():
    bad = []
    for p in tracked():
        low = p.lower()
        if low.endswith(tuple(e.lower() for e in FORBIDDEN_EXT)) or (low.endswith(".gz") and not ALLOWED_COMPRESSED.match(p)):
            bad.append(p)
        elif p.startswith(FORBIDDEN_DIRS) or FORBIDDEN_FILES.match(p):
            bad.append(p)
    assert not bad, f"not fit to publish (see Publishing rules in CLAUDE.md): {bad}"


def test_no_personal_paths_emails_or_tokens_in_tracked_text():
    bad = []
    for p in tracked():
        full = os.path.join(ROOT, p)
        if not os.path.isfile(full) or os.path.getsize(full) > 30_000_000:
            continue
        with open(full, "rb") as f:
            raw = f.read()
        if b"\0" in raw[:8000]:   # binary (terrain grids, map pictures)
            continue
        text = raw.decode("utf-8", errors="replace")
        for rx, what in ((HOME_PATH, "home path"), (TOKEN, "token")):
            for m in rx.finditer(text):
                bad.append(f"{p}: {what} {m.group(0)!r}")
        for m in EMAIL.finditer(text):
            if m.group(0).lower() not in EMAIL_OK:
                bad.append(f"{p}: email {m.group(0)!r}")
    assert not bad, "personal or secret text in tracked files:\n" + "\n".join(bad[:20])


def test_licence_keeps_the_game_content_disclaimer():
    with open(os.path.join(ROOT, "LICENSE"), encoding="utf-8") as f:
        text = f.read()
    assert "Attribution-NonCommercial 4.0 International" in text
    assert "GAME CONTENT DISCLAIMER" in text and "Shockfront Studios" in text and "Steam Workshop" in text
    for path in ("catalog/catalog.json", "world/terrain/", "world/features.json", "world/places.json", "registries/", "schema/"):
        assert path in text, f"LICENSE no longer names {path} as game-derived"
        assert os.path.exists(os.path.join(ROOT, path)), f"LICENSE names {path}, which no longer exists"


def test_agent_instructions_carry_the_publishing_rules():
    for name in ("CLAUDE.md", "AGENTS.md"):
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            text = f.read()
        assert "## Publishing rules" in text and "GAME CONTENT DISCLAIMER" in text and "history only" in text, name
