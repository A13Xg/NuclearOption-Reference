# Codex post-tools review (2026-10-12)

Reviewed the tool changes through T23, the corresponding tests, and the recorded evidence. This is the Codex-only replacement for TODO P01 at the owner's request. Findings below are limited to moderate or severe issues; `codex-audit.md` contains the cumulative audit.

## Moderate findings resolved

1. **Stale evidence after a failed rerun.** `check_session.py` skipped a latest run with no replay and selected an older recording, while combining multiple runs' logs. It could report the older success as the latest result. The selection now binds to the latest run and fails when its recorded log or replay is absent. Explicit `--log` takes precedence over the record for evidence selection and fails if its file is missing.
2. **Success exit code for failed checks.** `check_session.py` and `session.py` returned 0 for refused or incomplete rows, `headless.py` returned 0 after a failed load or logged exception, and `check_run.py` returned 0 for a recording without objects. These commands now return 1 for those states; `check_session.py` also rejects recordings without objects.

## Verification

The replay and log selection regressions are pinned in `tools/test_tools.py`. The full automated suite and index check passed after the fixes. No new run against the installed game was made in this review; P02 remains conditional on a game update.
