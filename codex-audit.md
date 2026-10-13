# Codex audit

Reviewed the committed repository at `06eca54` and the pre-tools review on 2026-10-12. The owner's later commit supersedes the handoff's statement that the tool work was uncommitted. Findings below are limited to moderate or more severe issues found in that baseline.

## Findings

### Moderate — Explicit replay errors were reported as an ordinary missing replay

`tools/check_session.py` caught a nonexistent or unreadable `--replay MISSION=FILE` and reported an ordinary missing replay, sometimes exiting 0. An operator could believe the chosen evidence was checked. **Fixed:** the selected replay error now appears in the mission row and makes the command fail.

### Moderate — Session cleanup could delete an edited mission

`Session.remove_from_game()` checked only for a generated marker, although `install.py` records a mission hash specifically to protect edits. A player who edited a staged mission could lose it at cleanup. **Fixed:** cleanup requires a `session.` marker and matching mission hash; a regression test preserves an edited mission.

### Moderate — Headless timing could not follow `CompleteOtherObjective`

The graph left `CompleteOtherObjective` fire time unknown even when every target was timed, so unattended runs needed a manually chosen `--cap`. **Fixed:** the graph computes known all/any/some target times, while leaving uncertain cases unknown.

### Moderate — Candidate status and references were stale

`candidates/game-code-behaviours.md` said no code-derived claims had been seen in play and pointed to the deleted `VERIFICATION_PLAN.md`, even though some claims were observed or contradicted by the sessions. **Fixed:** every entry now states whether its play-test status is observed, contradicted, partial or open.

### Moderate — A later run without a replay could be paired with an earlier replay

`tools/check_session.py` skipped a latest headless run without a replay, used an older replay, and combined logs from multiple runs. A later run that did not start could therefore appear to have passed. An explicit `--log` also lost to the record's logs and replay. **Fixed:** the latest matching run supplies its own log and replay; missing log or replay evidence is reported as a failure. Explicit `--log` selects its own evidence window.

### Moderate — Check commands returned success for incomplete evidence

`tools/check_session.py` and `tools/session.py` exited 0 for rows classified as refused or incomplete, or for an empty plan; `tools/headless.py` exited 0 after a failed load or logged exception; `tools/check_run.py` exited 0 for a replay with no objects. Scripts using those commands as gates could accept a failed run. **Fixed:** those states now exit 1; `check_session.py` also rejects a replay with no objects.

### Moderate — A replay could be classified clean without a confirmed mission load

`tools/check_session.py` called a replay clean when the available logs showed no load, and ignored `loaded: false` or exception lines in the latest headless record. Re-running the read-only checker on session13 reproduced this: its old replay was reported clean even though the current logs no longer covered the run. **Fixed:** missing load confirmation and failed headless status produce non-clean rows; recorded exceptions are included. The stored session13 results remain untouched.

## Verification limits

The automated checks cover repository logic and recorded fixtures. Headless execution has not been tested against the installed game in this work.
