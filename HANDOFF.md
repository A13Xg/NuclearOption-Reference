# Claude handoff — NuclearOption-Reference

Updated 2026-10-12 by Codex. This file is the pickup point for the next Claude session. The owner explicitly asked Codex to continue the prior work and requested a detailed handoff so Claude can audit the latest work and continue from the exact current state. **Codex was instructed to work exclusively; do not attribute any part of this work to Opus.**

## Immediate instructions for Claude

1. Read `AGENTS.md`/repository instructions if present, this handoff, `TODO.md`, `codex-audit.md`, and the two session result reports linked below. Check `git status`, current branch, recent commits, and the actual PR before assuming the state described here is still current.
2. Do a short, independent audit of Codex's changes in the working tree (listed below). Check integration and the session15 claim against its mission, run record, replay/log evidence, facts, unknown record, ROADMAP, GUIDE, indexes, and tests. Look specifically for contradictions, incorrect evidence selection, stale generated output, and scope overclaims. Fix concrete moderate/severe problems if found; update the relevant tests/docs and this handoff. Do not spend time on stylistic preferences.
3. Read `codex-audit.md` and reconsider its seven moderate findings against the current implementation. They were marked fixed against the 2026-10-12 baseline, but confirm the fixes still hold; report any regression or residual issue there. Also inspect `test_cases/block10_review/CODEX_REVIEW_14_post_tools.md` and verify its three addressed findings remain resolved.
4. Preserve provenance: the accepted session14 results exclude the anomalous/control-interference runs; the original raw logs/replays remain archived. Do not re-add excluded runs to active `headless.json` or `results.json` unless the owner asks and there is clear evidence that the run was clean.
5. The owner requested one headless unknown test at a time, with permission requested before each next test. Session15 was authorized and completed. **Do not launch another game/headless test without the owner's next authorization.** A read-only review and repository tests do not require that authorization.
6. Do not commit, push, merge, or close the PR without owner direction. The owner's earlier request for a branch and PR was already fulfilled; current edits are uncommitted and need review before they are included in that PR.

## Repository and Git state at handoff

- Repository: `C:\Users\SnowBlind\Documents\GitHub\NuclearOption-Reference`.
- Branch: `codex/complete-tools-audit`, tracking `origin/codex/complete-tools-audit`.
- Latest commit at handoff: `ba344a8 Resolve headless AI objective keepalive test`.
- Existing PR: [#1](https://github.com/A13Xg/NuclearOption-Reference/pull/1). The branch/PR existed before the current uncommitted session14/session15 updates; confirm its current status/checks online before acting on it.
- Nothing from this latest continuation has been committed. Preserve all existing owner/Codex edits; do not reset or clean the working tree.
- Modified tracked files at handoff: `GUIDE.md`, `HANDOFF.md`, `INDEX.md`, `ONBOARDING.md`, `ROADMAP.md`, `library/entities/unit/aircraft.json`, `library/entities/unit/ship.json`, `library/facts.json`, `library/index.json`, `library/unknowns.json`, `test_cases/EVIDENCE_MANIFEST.json`, `test_cases/session14/RESULTS.md`, `test_cases/session14/headless.json`, `test_cases/session14/results.json`, `tools/test_framework.py`.
- New untracked files: `test_cases/session15/` (plan, mission, headless run record, structured results and report) and `tools/gen_session15.py`.
- `git diff --stat` omits those untracked files; inspect them directly.

## Work completed in this continuation

### Session14 — `unk.keepalive-other`

The owner asked for clean reruns of failed tests and then confirmed that controls were untouched for the final retry. I checked the recorded runs and replay outcomes and cleaned active session records so only runs supported as unaltered/clean remain. The removed/anomalous raw artifacts were not destroyed; the evidence archive retains them for provenance. `results.json` was regenerated from the accepted run set.

Accepted run stamps:

| Mission | Objective | Accepted headless run(s) | Recorded behavior |
|---|---|---|---|
| `s14_control` | ReachWaypoints control | `20261012T202938` | Armed Boscali Fighter1 kept moving through replay end. |
| `s14_capture` | CaptureAirbase | `20261012T203202` | Fighter1 kept moving through replay end. |
| `s14_reach` | ReachUnits | `20261012T203315` | Fighter1 kept moving; target remained. |
| `s14_destroy` | DestroyUnits | `20261012T203920`, `20261012T204039` | Both accepted retries kept Fighter1 moving; target remained. Owner confirmed hands-off controls for the two retries. |

Every accepted run loaded, reached Victory at 60 seconds, had no logged exception, and had no player-aircraft altitude-drop warning. The Fighter1 remained present and moving beyond the normal 18–21 second ejection window. The player aircraft in the two DestroyUnits runs stayed above 8 km through replay end. Full details and limitations are in [`test_cases/session14/RESULTS.md`](test_cases/session14/RESULTS.md); run selection and evidence references are in that folder's `headless.json` and `results.json` and the archive manifest.

The result supports resolving the tested configurations for this unknown, not a universal claim for all aircraft, loadouts, or objectives that complete early. Do not infer more than the report states.

### Session15 — `unk.relaunch-enemy` (one live test)

The owner authorized the next single test. I created `tools/gen_session15.py` and a reproducible session under `test_cases/session15/` to test whether an enemy aircraft appearing after a carrier landing triggers a replacement launch.

- Setup: one armed/hooked Boscali Multirole1 approached a stationary Boscali FleetCarrier1; a Primeva Fighter1 spawned at mission time 250 seconds; mission end was set to 320 seconds.
- Run: headless log stamp `20261012T204757`; replay `2026-10-12T20-48-01_s15_a_enemy_air_relaunch_Terrain1.acmi` (also archived). Mission loaded, reached Victory, had no logged exception, and no player-altitude-drop warning.
- Replay: the original carrier aircraft landed/was removed at about 137.7 replay seconds. Enemy Fighter1 appeared about 255.2 and was destroyed about 273.8, approximately 18.6 seconds later. No replacement appeared by replay end at about 333.1, 78 seconds after enemy appearance.
- Finding: **this single enemy Fighter1 setup did not produce a visible replacement launch within 78 seconds.** The test does not establish behavior for a longer-lived enemy, another class, or other conditions. No loadout could be observed because no replacement launched.
- Important confound in earlier evidence: an earlier enemy-tank run had a second Multirole1 land about 1.4 seconds after the tank spawned. It does not isolate whether the tank caused the relaunch. Earlier runs did observe carrier-launched aircraft carrying bombs and 31–50 second turnarounds when hostiles were already present.
- `unk.relaunch-enemy` remains open; the new evidence narrows it. See [`test_cases/session15/RESULTS.md`](test_cases/session15/RESULTS.md), `plan.json`, `missions/s15_a_enemy_air_relaunch.json`, `headless.json`, and `results.json`.

I updated the unknown wording and linked facts to describe the confound and this negative observation without closing the question. I integrated the session into GUIDE, ROADMAP, ONBOARDING, library cards/index, and added a framework check that pins the new session result. The generator is covered by `test_tools.py`'s dynamic session-generation check. Claude should check that those claims stay in sync with the raw structured record and replay before extending them.

### Other integration and verification

- Refreshed relevant aircraft/ship cards and generated indexes after the fact/unknown edits (`tools/nomlib/cards.py`, `tools/index.py`).
- Added/adjusted a `test_framework.py` check for session15. Its first version assumed a ROADMAP row prefix that changed when session15 was added; I corrected it to accept the combined row, then reran the suite.
- Archived session15 game evidence; `test_cases/EVIDENCE_MANIFEST.json` has 187 entries at handoff.
- The active unknown registry has 32 entries (the earlier baseline had 33; session14's finding resolved one); facts registry has 104.
- A read-only `check_session.py session13 --json` now reports failure because current logs no longer confirm a load, although the historical replay/result exists. Stored session13 `results.json` was not modified. Do not mistake this current-log revalidation limitation for evidence that the archived historical result changed.

## Verification already performed

The latest complete repository checks after integration passed:

```text
python tools/test_validator.py       835 passed
python tools/test_tools.py           197 passed
python tools/test_framework.py       234 passed
python -m pytest -q                  4 passed
python tools/index.py --check        passed
python tools/evidence.py verify      187 files, 0 missing/changed
git diff --check                     passed (Git emitted normal LF/CRLF working-copy notices)
```

These repository checks are not a substitute for live game tests. The two session14/15 runs above are live headless tests; no other tests were run in this continuation. After any audit fix, run the narrow relevant tests and the full checks if the change can affect shared behavior or generated integration. Confirm PR CI independently; it may not include this uncommitted work.

## Audit records and known issues

- [`codex-audit.md`](codex-audit.md) records seven **moderate** tool issues found in the committed baseline at `06eca54`. Each is marked fixed: (1) explicit replay errors looked like missing replay, (2) cleanup could delete an edited staged mission, (3) graph timing omitted `CompleteOtherObjective`, (4) candidate statuses/references were stale, (5) failed rerun evidence could be paired with an earlier replay, (6) check commands could succeed on incomplete evidence, and (7) a replay could appear clean without confirmed mission load. Recheck code/tests for these; do not simply trust the labels.
- `codex-audit.md`'s verification-limit paragraph describes the baseline audit, before this continuation's headless sessions. Update it only if the scope is clearly distinguished: sessions14/15 are live game evidence for those tests, not an execution of every tool path against the game.
- [`test_cases/block10_review/CODEX_REVIEW_14_post_tools.md`](test_cases/block10_review/CODEX_REVIEW_14_post_tools.md) is the requested Codex-only post-tools review. Its findings were reported addressed. Recheck them if touching the related tools.
- `TODO.md` tracks tool/doc/process completion. All T01–T23 and O01–O11 are checked. P01 and P03 are checked. P02 remains open pending an actual game update; it calls for rerunning the three scripts, mission survey/decompile, and archiving fresh evidence.
- `TODO.md` still references an earlier `OPUS_REVIEW_13_pre_tools.md` as historical source context. That is not a request to use Opus now; the owner explicitly said not to use Opus. Keep review work Codex-only.

## Suggested next steps

1. Audit this continuation's work as requested above; fix only evidence-backed moderate/severe issues and update docs/tests/handoff.
2. Run `git diff --check`, confirm JSON/index/evidence consistency, and run applicable suites after any fix. Verify no session14 anomaly was reintroduced and session15 remains appropriately marked as a limited negative result.
3. Update this handoff with exact audit results, changed files, commands and outcomes. Tell the owner what Claude can safely do next.
4. Stop before another live headless test until the owner authorizes the next one. `unk.relaunch-enemy` is still open, so the next useful test would need to isolate the enemy aircraft trigger while allowing the enemy to remain alive long enough; get authorization for that specific next run before launching it.
5. Do not merge PR #1 without owner direction.
