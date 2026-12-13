"""evaluate: score a built mission against an evaluation case (eval/cases/<id>.json): what a correct mission for the case's request must contain.

Usage: python tools/evaluate.py CASE MISSION [--json] [--work DIR]
       python tools/evaluate.py --list [--rung R] [--no-drafts]
       python tools/evaluate.py --batch RESULTS_DIR [--json] [--no-drafts]

  CASE      a case id (eval/cases/<id>.json) or a path to a case file
  MISSION   a mission name in work/ (or in --work DIR; its spec's build report is used too) or a mission .json file
  --batch   score many runs at once: every result.json under RESULTS_DIR (eval/run.py writes one per case), with the pass rate
            per rung and the failures per bucket, and how the agents worked (the session log: --why coverage, failed calls, request and
            final message logged, a passing build), reported beside the score and never part of it. Draft cases are reported apart;
            --no-drafts leaves them out

A case is {"id", "rung", "request", "expect": {...}, "source"} and, until the owner has reviewed it, "status": "draft". `rung` is
trivial, mixed or hard. `expect` has the format of a spec's `intent` block (see tools/nomlib/intent.py).
The score is the share of expectations met (0-1), and PASS when every one is met and the mission passes verification. No LLM is needed;
eval/run.py drives an LLM through the tools and calls this (testPromptGuide.md).

Every failure falls in exactly one bucket:
  schema       there is no mission, or the spec does not compile for a reason of shape (an unknown field, a wrong type, a missing part),
               or the built mission fails the schema, a structural rule or the playable check
  spatial      a placement, terrain or water error (compile errors of that kind, the terrain rules)
  referential  an id, event, airbase or catalog key that points at nothing (compile errors of that kind, dangling references,
               reference rules, event-graph problems)
  intent       the mission builds and verifies, but the case's `expect` is not met
When a failure has problems of several kinds, schema wins over spatial, and spatial over referential (a unit that cannot be placed
also makes every later reference to it fail).

The bucket of a problem comes from its rule id (every compile and verify problem carries one: tools/nomlib/problems.py). The mapping is
explicit: nomlib.problems.RULES gives the compiler's rules their bucket, SPATIAL_RULES and REFERENTIAL_RULES the validator's (rules.json),
and any other rule is schema. A problem given as plain text (an older result file) is classified from its words, as before.
"""
import argparse
import copy
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import verification  # noqa: E402
from nomlib import intent  # noqa: E402
from nomlib import problems as problems_mod  # noqa: E402
from nomlib.compile import SpecError, compile_spec  # noqa: E402

CASES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "eval", "cases")
RUNGS = ("trivial", "mixed", "hard")
BUCKETS = ("schema", "spatial", "referential", "intent")   # the order is the precedence

# compile problems, read from their text (tools/nomlib/compile.py, nomlib/builder.py)
REFERENTIAL_RE = re.compile(r"is not a unit or group id|is not an event id|not events with an objective|is not a native airbase|"
                            r"not defined before this entry|is not a [\w ]+ key|not weapon mounts|does not exist|auto\.near could not be resolved|"
                            r"^graph: |^events: not compiled")
SPATIAL_RE = re.compile(r"terrain data|over water|open water|not on land|not above \S+ m \(water\)|sea bed|site found|max_move|runway|ground \S+ m")
# rules of rules.json by bucket; any other rule at error level is schema (one table, in nomlib/problems.py)
SPATIAL_RULES = problems_mod.SPATIAL_RULES
REFERENTIAL_RULES = problems_mod.REFERENTIAL_RULES
BUCKET_OF_RULE = problems_mod.BUCKET   # rule id -> bucket, for every rule the compiler and the validator name


def load_case(ref):
    path = ref if os.path.isfile(ref) else os.path.join(CASES, ref + ".json")
    if not os.path.isfile(path):
        sys.exit(f"no case {ref!r} (cases: {', '.join(case_ids()) or 'none'})")
    with open(path, encoding="utf-8") as f:
        case = json.load(f)
    problems = case_problems(case)
    if problems:
        sys.exit(f"case {ref}: " + "; ".join(problems))
    return case


def case_problems(case):
    """What is wrong with a case file's shape; [] when it is usable."""
    out = intent.check_shape(case.get("expect", {}))
    if case.get("rung") not in RUNGS:
        out.append(f"rung must be one of {', '.join(RUNGS)}, not {case.get('rung')!r}")
    if "status" in case and case["status"] != "draft":
        out.append(f"status is 'draft' or absent (a reviewed case), not {case['status']!r}")
    return out


def case_ids():
    return sorted(f[:-5] for f in os.listdir(CASES) if f.endswith(".json")) if os.path.isdir(CASES) else []


def select_cases(ids=None, rung=None, drafts=True):
    """The case ids matching a filter: explicit ids, a rung, and whether drafts count."""
    out = []
    for cid in (ids or case_ids()):
        c = load_case(cid)
        if (rung is None or c["rung"] == rung) and (drafts or c.get("status") != "draft"):
            out.append(c["id"])
    return out


def load_mission(ref, work=None):
    """{"mission", "report", "problems"} for a mission name in the work folder or a mission file. `mission` is None when the spec
    does not compile (`problems` lists why) or there is no mission at all (`problems` says so)."""
    work = work or paths.WORK
    spec_p = os.path.join(work, ref, "spec.json")
    built_p = os.path.join(work, ref, ref + ".json")
    if os.path.isfile(spec_p) and os.path.isfile(built_p) and os.path.getmtime(built_p) > os.path.getmtime(spec_p):
        # the built file is newer than the spec: `ops` edits were made to it, so score that, not a recompile of the spec
        with open(built_p, encoding="utf-8") as f:
            return {"mission": json.load(f), "report": None, "problems": []}
    if os.path.isfile(ref) and ref.endswith(".spec.json"):
        spec_p = ref   # a spec file (such as eval/fixtures/*.spec.json): compile it, as for a mission in the work folder
    if os.path.isfile(spec_p):
        try:
            with open(spec_p, encoding="utf-8") as f:
                spec = json.load(f)
            out = compile_spec(copy.deepcopy(spec))
        except SpecError as e:
            return {"mission": None, "report": None, "problems": list(e.problems), "problem_details": problems_mod.as_dicts(e.problems)}
        except ValueError as e:   # spec.json is not JSON
            return {"mission": None, "report": None, "problems": [f"spec.json is not valid JSON: {e}"]}
        except Exception as e:   # a spec so broken the compiler trips
            return {"mission": None, "report": None, "problems": [f"the spec has a shape the compiler did not expect ({type(e).__name__}: {e})"]}
        return {"mission": out["mission"], "report": out["report"], "problems": []}
    if os.path.isfile(ref):
        with open(ref, encoding="utf-8") as f:
            return {"mission": json.load(f), "report": None, "problems": []}
    return {"mission": None, "report": None, "problems": [f"no mission {ref!r}: no spec in {work} and no such mission file"]}


def bucket_of_problem(p):
    """One problem's bucket: from its rule id (a Problem or a problem dict), else from its words (plain text)."""
    rule = p.get("rule") if isinstance(p, dict) else getattr(p, "rule", None)
    if rule:
        b = problems_mod.bucket_of_rule(rule)
        return b if b in ("schema", "spatial", "referential") else "schema"
    p = str(p.get("text", p.get("message", ""))) if isinstance(p, dict) else str(p)
    return "referential" if REFERENTIAL_RE.search(p) else "spatial" if SPATIAL_RE.search(p) else "schema"


def bucket_of_problems(problems):
    """The bucket of a spec that does not compile: schema unless every problem is spatial or referential."""
    kinds = {bucket_of_problem(p) for p in problems}
    return next((b for b in BUCKETS if b in kinds), "schema")


def bucket_of_verification(rep):
    """The bucket of a built mission that fails verification."""
    failed, c = rep.get("failed_checks", []), rep.get("checks", {})
    kinds = set()
    for chk in failed:
        if chk == "rules":
            for e in c.get("rules", {}).get("errors", []):
                kinds.add("spatial" if e["id"] in SPATIAL_RULES else "referential" if e["id"] in REFERENTIAL_RULES else "schema")
        elif chk in ("references", "graph"):
            kinds.add("referential")
        else:   # schema, playable, the verifier itself, strict warnings
            kinds.add("schema")
    return next((b for b in BUCKETS if b in kinds), "schema")


def bucket_of(res):
    """The one bucket a failed result falls in; None for a pass."""
    if res.get("pass"):
        return None
    if res.get("problems") or res.get("mission_found") is False:
        return bucket_of_problems(res.get("problem_details") or res.get("problems") or [])
    rows = res.get("rows") or []
    if rows and not rows[0]["ok"] and rows[0]["item"] == "verification":
        return bucket_of_verification(res.get("verification") or {})
    missed = [r for r in rows if not r["ok"]]
    if missed and all(r["item"].startswith("placement") for r in missed):
        return "spatial"
    return "intent"


def evaluate(case, mission, build_report=None):
    rep = verification.verify(mission)
    rows = intent.compare(case.get("expect", {}), mission, rep, build_report)
    rows.insert(0, {"item": "verification", "expected": "PASS", "got": rep["status"], "ok": rep["ok"]})
    res = {"case": case.get("id"), "rung": case.get("rung"), "status": case.get("status", "counted"), "score": intent.score(rows),
           "pass": all(r["ok"] for r in rows), "rows": rows, "problems": [],
           "verification": {"status": rep["status"], "failed_checks": rep.get("failed_checks", []),
                            "checks": {k: v for k, v in rep.get("checks", {}).items() if k in rep.get("failed_checks", [])}}}
    res["bucket"] = bucket_of(res)
    return res


def evaluate_ref(case, ref, work=None):
    """Score a mission name (in the work folder) or a mission file; a spec that does not compile or a missing mission is a failure too."""
    m = load_mission(ref, work)
    if m["mission"] is None:
        res = {"case": case.get("id"), "rung": case.get("rung"), "status": case.get("status", "counted"), "score": 0.0, "pass": False,
               "rows": [], "problems": [str(p) for p in m["problems"]], "problem_details": m.get("problem_details") or problems_mod.as_dicts(m["problems"]), "mission_found": False}
        res["bucket"] = bucket_of(res)
        return res
    return evaluate(case, m["mission"], m["report"])


# ---- batch ----------------------------------------------------------------------------------------------------------------------------------
def load_results(folder):
    """Every result.json (or *.result.json) under a folder, oldest path first."""
    out = []
    for root, _dirs, files in os.walk(folder):
        for f in sorted(files):
            if f == "result.json" or f.endswith(".result.json"):
                with open(os.path.join(root, f), encoding="utf-8") as fh:
                    r = json.load(fh)
                if isinstance(r, dict) and "case" in r:
                    r["_file"] = os.path.relpath(os.path.join(root, f), folder)
                    out.append(r)
    return out


def _current(r):
    """A result's rung and status from the case file as it is now (the owner may have reviewed a draft since), else from the result."""
    path = os.path.join(CASES, f"{r.get('case')}.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        return c.get("rung", r.get("rung")), c.get("status", "counted")
    return r.get("rung"), r.get("status", "counted")


def summarise(results):
    """Pass rate per rung and failures per bucket for a list of results."""
    rungs = {g: {"runs": 0, "pass": 0} for g in RUNGS}
    buckets = {b: 0 for b in BUCKETS}
    for r in results:
        g = r.get("rung") if r.get("rung") in RUNGS else "unknown"
        rungs.setdefault(g, {"runs": 0, "pass": 0})
        rungs[g]["runs"] += 1
        rungs[g]["pass"] += bool(r.get("pass"))
        if not r.get("pass"):
            b = r.get("bucket") or bucket_of(r) or "schema"
            buckets[b] = buckets.get(b, 0) + 1
    n = len(results)
    for v in rungs.values():
        v["rate"] = round(v["pass"] / v["runs"], 3) if v["runs"] else None
    return {"runs": n, "pass": sum(bool(r.get("pass")) for r in results), "rate": round(sum(bool(r.get("pass")) for r in results) / n, 3) if n else None,
            "rungs": rungs, "buckets": {b: {"failures": k, "share": round(k / n, 3) if n else None} for b, k in buckets.items()},
            "process": summarise_process(results)}


def summarise_process(results):
    """How the agents worked, over the results that carry eval/run.py's `process` (the session log): --why coverage and failed calls over all
    tool calls, and how many runs logged the request, logged the final message and reached a passing build. None when no result has it."""
    ps = [r["process"] for r in results if isinstance(r.get("process"), dict)]
    if not ps:
        return None
    calls = sum(p.get("calls") or 0 for p in ps)
    return {"runs": len(ps), "calls": calls,
            "why_rate": round(sum(p.get("why") or 0 for p in ps) / calls, 3) if calls else None,
            "failed_rate": round(sum(p.get("failed") or 0 for p in ps) / calls, 3) if calls else None,
            "request_logged": sum(bool(p.get("request_logged")) for p in ps), "final_logged": sum(bool(p.get("final_logged")) for p in ps),
            "passing_build": sum(bool(p.get("passing_build")) for p in ps)}


def batch(folder, drafts=True):
    results = load_results(folder)
    for r in results:
        r["rung"], r["status"] = _current(r)
    groups = {}
    for r in results:
        groups.setdefault(f"{r.get('provider', '?')} {r.get('model', '?')}", []).append(r)
    out = {"folder": folder, "groups": {}}
    for key, rs in sorted(groups.items()):
        counted = [r for r in rs if r["status"] != "draft"]
        draft = [r for r in rs if r["status"] == "draft"]
        g = {"counted": summarise(counted), "cases": [{k: r.get(k) for k in ("case", "rung", "status", "pass", "score", "bucket", "_file")} for r in rs]}
        if drafts:
            g["drafts"] = summarise(draft)
        else:
            g["cases"] = [c for c in g["cases"] if c["status"] != "draft"]
        cost = [r.get("cost_usd") for r in rs if r.get("cost_usd") is not None]
        g["cost_usd"] = round(sum(cost), 4) if cost else None
        out["groups"][key] = g
    return out


def _pct(x):
    return "  -  " if x is None else f"{x * 100:4.0f}%"


def batch_text(b):
    lines = [f"BATCH {b['folder']}"]
    if not b["groups"]:
        return lines[0] + "\n  no result.json found"
    for key, g in b["groups"].items():
        lines.append(f"\n{key}" + (f"   cost ${g['cost_usd']}" if g.get("cost_usd") is not None else ""))
        for label in ("counted", "drafts"):
            s = g.get(label)
            if s is None or (label == "drafts" and not s["runs"]):
                continue
            lines.append(f"  {label.upper()}: {s['pass']}/{s['runs']} pass ({_pct(s['rate']).strip()})")
            lines.append("    rung      runs  pass  rate")
            for rung, v in s["rungs"].items():
                if v["runs"] or rung in RUNGS:
                    lines.append(f"    {rung:<9} {v['runs']:>4}  {v['pass']:>4}  {_pct(v['rate'])}")
            lines.append("    bucket       failures  share of runs")
            for bk, v in s["buckets"].items():
                lines.append(f"    {bk:<12} {v['failures']:>8}  {_pct(v['share'])}")
            p = s.get("process")
            if p:
                lines.append(f"    process (session log, beside the score): --why on {_pct(p['why_rate']).strip()} of {p['calls']} tool calls, "
                             f"{_pct(p['failed_rate']).strip()} failed; request logged {p['request_logged']}/{p['runs']}, final message logged "
                             f"{p['final_logged']}/{p['runs']}, a passing build {p['passing_build']}/{p['runs']}")
        lines.append("  cases:")
        for c in g["cases"]:
            lines.append(f"    {'PASS' if c['pass'] else 'FAIL'} {str(c['case']):<24} {str(c['rung']):<8} {c['status']:<8} score {c.get('score') or 0:.2f}"
                         + (f"  [{c['bucket']}]" if c.get("bucket") else ""))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="?")
    ap.add_argument("mission", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--list", action="store_true", help="list the cases")
    ap.add_argument("--rung", choices=RUNGS, help="with --list: only this rung")
    ap.add_argument("--no-drafts", action="store_true", help="leave draft cases out (--list, --batch)")
    ap.add_argument("--work", help="the work folder MISSION is in (default: work/, or NO_WORK)")
    ap.add_argument("--batch", metavar="RESULTS_DIR", help="score every result.json under RESULTS_DIR: pass rate per rung, failures per bucket")
    a = ap.parse_args(argv)
    if a.batch:
        if not os.path.isdir(a.batch):
            ap.error(f"--batch: no folder {a.batch}")
        b = batch(a.batch, drafts=not a.no_drafts)
        print(json.dumps(b, indent=1) if a.json else batch_text(b))
        return
    if a.list or not a.case:
        for cid in select_cases(rung=a.rung, drafts=not a.no_drafts):
            c = load_case(cid)
            print(f"{cid:<24} {c['rung']:<8} {c.get('status', ''):<6} {c.get('request', '')[:90]}")
        return
    if not a.mission:
        ap.error("MISSION is required")
    case = load_case(a.case)
    res = evaluate_ref(case, a.mission, a.work)
    if a.json:
        print(json.dumps(res, indent=1, default=list))
    else:
        head = f"CASE {res['case']} ({res['rung']}{', draft' if res['status'] == 'draft' else ''})  score {res['score']:.2f}  {'PASS' if res['pass'] else 'FAIL'}" \
               + (f"  [{res['bucket']}]" if res["bucket"] else "")
        if res["problems"]:
            print(head + "\n" + "\n".join(f"  - {p}" for p in res["problems"]))
        else:
            print(intent.to_text(res["rows"], head))
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
