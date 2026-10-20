"""evaluate: score a built mission against an evaluation case (eval/cases/<id>.json): what a correct mission for the case's request must contain.

Usage: python tools/evaluate.py CASE MISSION [--json]
       python tools/evaluate.py --list

  CASE      a case id (eval/cases/<id>.json) or a path to a case file
  MISSION   a mission name in work/ (its spec's build report is used too) or a mission .json file

A case is {"id", "request", "expect": {...}, "source"}; `expect` has the format of a spec's `intent` block (see tools/nomlib/intent.py).
The score is the share of expectations met (0-1), and PASS when every one is met and the mission passes verification. No LLM is needed;
the LLM loop that produces the missions is described in testPromptGuide.md.
"""
import argparse
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import verification  # noqa: E402
from nomlib import intent  # noqa: E402
from nomlib.compile import SpecError, compile_spec  # noqa: E402

CASES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval", "cases")


def load_case(ref):
    path = ref if os.path.isfile(ref) else os.path.join(CASES, ref + ".json")
    if not os.path.isfile(path):
        sys.exit(f"no case {ref!r} (cases: {', '.join(case_ids()) or 'none'})")
    with open(path, encoding="utf-8") as f:
        case = json.load(f)
    problems = intent.check_shape(case.get("expect", {}))
    if problems:
        sys.exit(f"case {ref}: " + "; ".join(problems))
    return case


def case_ids():
    return sorted(f[:-5] for f in os.listdir(CASES) if f.endswith(".json")) if os.path.isdir(CASES) else []


def load_mission(ref):
    """(mission, build_report or None) for a work/ mission name or a mission file."""
    spec_p = os.path.join(paths.WORK, ref, "spec.json")
    built_p = os.path.join(paths.WORK, ref, ref + ".json")
    if os.path.isfile(spec_p) and os.path.isfile(built_p) and os.path.getmtime(built_p) > os.path.getmtime(spec_p):
        # the built file is newer than the spec: `ops` edits were made to it, so score that, not a recompile of the spec
        with open(built_p, encoding="utf-8") as f:
            return json.load(f), None
    if os.path.isfile(spec_p):
        with open(spec_p, encoding="utf-8") as f:
            spec = json.load(f)
        try:
            out = compile_spec(copy.deepcopy(spec))
        except SpecError as e:
            sys.exit(f"{ref} does not build: {e}")
        return out["mission"], out["report"]
    if os.path.isfile(ref):
        with open(ref, encoding="utf-8") as f:
            return json.load(f), None
    sys.exit(f"no mission {ref!r}: a name in work/ or a mission .json file")


def evaluate(case, mission, build_report=None):
    rep = verification.verify(mission)
    rows = intent.compare(case.get("expect", {}), mission, rep, build_report)
    rows.insert(0, {"item": "verification", "expected": "PASS", "got": rep["status"], "ok": rep["ok"]})
    return {"case": case.get("id"), "score": intent.score(rows), "pass": all(r["ok"] for r in rows), "rows": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="?")
    ap.add_argument("mission", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="list the cases")
    a = ap.parse_args(argv)
    if a.list or not a.case:
        for cid in case_ids():
            c = load_case(cid)
            print(f"{cid:<24} {c.get('request', '')[:100]}")
        return
    if not a.mission:
        ap.error("MISSION is required")
    case = load_case(a.case)
    mission, report = load_mission(a.mission)
    res = evaluate(case, mission, report)
    if a.json:
        print(json.dumps(res, indent=1))
    else:
        print(intent.to_text(res["rows"], f"CASE {res['case']}  score {res['score']:.2f}  {'PASS' if res['pass'] else 'FAIL'}"))
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
