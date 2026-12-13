"""CI runs tools/check.py on the versions check.py names, and nothing else needs to be kept in step."""
import os
import re

import check

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_ci_matrix_matches_check_py():
    with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as f:
        wf = f.read()
    m = re.search(r"python: \[([^\]]*)\]", wf)
    assert m and tuple(re.findall(r'"([\d.]+)"', m.group(1))) == check.CI_PYTHONS
    assert "python tools/check.py" in wf
    assert sorted(os.listdir(os.path.join(ROOT, ".github", "workflows"))) == ["ci.yml"]   # one workflow


def test_ci_runs_on_windows_too():
    with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as f:
        wf = f.read()
    assert "runs-on: ${{ matrix.os }}" in wf and re.search(r"- os: windows-\d+", wf)


def test_a_ci_runner_has_a_browser_for_the_briefing_tests():
    """On CI the briefing's browser tests must run, not skip: a runner without Chrome fails here instead of passing quietly."""
    import pytest
    if os.environ.get("CI") != "true":
        pytest.skip("only on CI (GitHub sets CI=true)")
    import briefing
    assert briefing.find_browser(), "no Chrome or Edge on this CI runner: the briefing's browser tests would skip"


def test_check_runs_lint_then_tests():
    names = [n for n, _ in check.steps(["python"], ["-k", "x"])]
    assert names == ["lint", "tests"] and check.steps(["python"], ["-k", "x"])[1][1][-2:] == ["-k", "x"]
