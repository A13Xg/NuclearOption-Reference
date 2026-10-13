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

## Verification limits

The automated checks cover repository logic and recorded fixtures. Headless execution has not been tested against the installed game in this work.
