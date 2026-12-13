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


def test_check_runs_lint_then_tests():
    names = [n for n, _ in check.steps(["python"], ["-k", "x"])]
    assert names == ["lint", "tests"] and check.steps(["python"], ["-k", "x"])[1][1][-2:] == ["-k", "x"]
