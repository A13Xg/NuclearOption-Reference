# Audit, 12 December 2026

A read-only review of the repository for improvements and reliability problems, by three reviewers: Claude Opus (lead), a Claude Sonnet sub-agent (the code under `tools/`) and a Claude Haiku sub-agent (docs, tests, CI and data). Items already in `ROADMAP.md` were left out. Nothing was changed during the review. At the time, `python tools/check.py` passed locally (757 passed, 4 skipped).

**Verified** means the finding was reproduced or traced in the code. **Suspected** means it was read in the code but not reproduced.

## Must fix

1. [x] **A fresh clone cannot run the tests (verified).** `tests/test_area88_acmi.py` imports `acmi` from `analysis/area88/scripts`. `analysis/` is git-ignored, so on a clean checkout pytest stops while collecting tests (exit 2) and runs nothing. It passes locally only because the local folder exists. CI has not run since the billing block, so nobody saw it. Fix: delete the test, or move the parser into `tools/` and test it there. Relatedly, `tools/compose.py:24` cites the same git-ignored folder as its source; point it at `library/facts.json` or `library/unknowns.json` instead. *Done 13 December 2026: the test is deleted; `tools/compose.py` and `REFERENCE.md` cite `unk.economy` and no longer name the git-ignored folder. `python tools/check.py --ci` passes on a copy of the tracked files alone.*
2. [x] **`install` can ship a mission that no longer matches the spec (verified).** *Done 13 December 2026: `install` refuses a build older than `spec.json`; `show` and `list` mark it out of date; `new --force` deletes the engine's old outputs (build, brief, briefing, fit, sweep) and leaves other files.*
   - `cmd_install` (`tools/missionEngine.py:595`) installs whatever is in `NAME.json` and never checks it against `spec.json`.
   - So "build, then `set`, then install" ships the old mission without a warning.
   - `new NAME --force` resets the spec but leaves the old `NAME.json`, `brief.json` and `briefing.html`. `install` then ships the previous mission, and `show` still reports "last build ... PASS".
   - `cmd_brief` (`:661`) already refuses a stale build.
   - Fix: apply the same check in `install` and `show`, and have `new --force` delete the old outputs.
3. [x] **Nonsense numbers build with PASS (verified).** *Done 13 December 2026: one bounds check where positions resolve (inside the map, finite), `reached` points too; `alt` at or above the ground or sea (5 m slack), `agl` and `speed` 0 or more; `seconds` and an end's `delay` at most 12 hours (`MAX_EVENT_S`); infinity or NaN anywhere refused by path.*
   - Off-map positions such as x=400000, or a typo like 1e9, pass when `alt` is given.
   - So do `alt: -500` (y=-500), `speed: -50` and `seconds: 1e12`.
   - The only off-map check runs when `agl` has to be looked up.
   - Fix: check bounds in one place, where positions are resolved: inside the map extent, speed 0 or more, altitude at or above the floor, and a sane limit on event times.
4. [x] **One `--force` does two different jobs (traced).** In `cmd_install` (`missionEngine.py:602-619`) it overrides a failed verification, and it also moves a foreign or edited folder in the game's Missions folder to the backup. Forcing past a FAIL can therefore displace a mission the user saved in the editor. Fix: give the verification override its own flag, for example `--allow-fail`. *Done 13 December 2026: the folder move is gone: `install` never replaces, moves or deletes a folder it did not write (use `--as`); `--allow-fail` installs past a failed verification, with a warning. `NO_BACKUP` and `paths.BACKUP` removed.*

## Reliability

5. [x] **The session log records a failed export as "exported" (verified).** `tools/sessionlog.py:408` searches for `"exported to"`, which the failure message "not exported to the game: ..." also contains. The miscount feeds the evaluation's `process` line. Fix: anchor the match with a regex (`^exported to the`, `re.M`), as line 444 already does. *Done 13 December 2026: the match is anchored (`^exported to the `).*
6. [x] **A crash in the playability analysis still gives PASS (traced).** At `tools/verification.py:179` the crash becomes one more finding and the status is not affected, so an agent can miss that the analysis never ran. Fix: count it as a warning, or add a test that the analysis runs cleanly on every example and evaluation fixture. *Done 13 December 2026: a crash is a warning that names the error and says which estimates are unchecked (fails `--strict`); a test runs the analysis on every pattern, example spec and evaluation fixture.*
7. [x] **Files that are not written safely (suspected):** *Done 13 December 2026: `tools/atomicio.py`: a unique temporary file in the target folder, `os.replace` retried on `PermissionError`; used by `ops.save`, `ledger`, `version`, the briefing and the engine. `install` writes mission, meta, marker in that order and recognises its own bytes after a crash; no open handle. A damaged `VERSION` or `LEDGER.json` gives a message and is never reset.*
   - `ops.save` writes the built mission in place (`tools/nomlib/ops.py:91`), and so do `ledger.save` and `version.write`. A crash mid-write leaves a truncated file, and a damaged `VERSION` or `LEDGER.json` then ends in a traceback.
   - `atomic_write` always uses the same `path.tmp` name, so two runs at once (the evaluation runner and a user) collide. On Windows, `os.replace` raises `PermissionError` if the file is open or being scanned by antivirus.
   - `tools/install.py` writes the mission before `meta.json` and the marker file. A crash in between makes the next install refuse the folder as "not ours".
   - `install.py` also leaves a file handle open: `json.load(open(marker))`.
   - Fix: write to a uniquely named temporary file in the target folder, then `os.replace` it, retrying once on `PermissionError`.
8. [x] **A corrupt file crashes commands (traced):** *Done 13 December 2026: `list`, `show` and `remove` survive damaged specs, builds and entries; `load_spec` refuses a non-object; `run.jsonl` is read line by line.*
   - `cmd_list` calls `json.load` without a guard, so one damaged `work/X/spec.json` crashes the whole listing.
   - `cmd_show` crashes on a damaged spec or build, and `cmd_remove` calls `.get` on entries that may not be objects.
   - `load_spec` accepts valid JSON that is not an object.
   - One bad line in `run.jsonl` resets a whole run's session statistics to zero (`tools/sessionlog.py`, around 244-252).
   - Fix: read through `load_spec` with an error message, refuse a spec that is not an object, and parse `run.jsonl` line by line.
9. [x] **Typos get through `set` and `parse_json` (verified):** *Done 13 December 2026: bare words that look like `true`/`false`/`null`, `NaN` or `Infinity` are refused (quote them for text); non-finite numbers refused; `set` refuses a missing branch and names the parent to set whole (and now reaches `intent` and `notes`).*
   - `set t1 description NaN` stores the string "NaN", and `True`, `tru`, `nul` and `Infinity` are treated the same way.
   - `1e999` parses to infinity and surfaces later as a bare `OverflowError`, with no path or fix.
   - `set_path` (`missionEngine.py:322`) uses `setdefault`, so a misspelt key in a path creates a new key instead of being refused. No entry check covers paths under `airbases` or top-level keys outside the checked ones.
   - Fix: refuse bare words that look like JSON constants, check for non-finite numbers after parsing, and refuse a path segment that does not exist.
10. [x] **`install --as` accepts names Windows mishandles (verified).** `--as con` created a folder named `con`. `--as "ab."` was reported as `ab.`, but Windows strips the trailing dot. The engine's own folder check refuses these names; `install.py:36` does not share it. Fix: reuse that check in `install_mission`. *Done 13 December 2026: `install.name_problem` refuses device names (also with an extension), a trailing dot or space, and `meta`; display names with spaces still work.*
11. [x] **Old output is left behind (traced):** *Done 13 December 2026: a briefing not copied is removed from the export; `sweep` clears its folder, refuses empty values and keeps text with commas whole; a damaged catalog rules file raises `CatalogUnreadable`, the only error `catalogUse.py` turns into a message.*
    - When `install` does not copy a briefing (stale, overflowing, or `brief.json` newer), the old `briefing.html` stays in `exportedMissions/NAME/` and describes a different mission. Fix: delete it whenever the new one is not copied.
    - A smaller `sweep` leaves files from an earlier, larger run beside the new `index.json`. Separately, `--vary path=` with an empty value parses as `[""]`, and splitting on commas breaks string values that contain commas.
    - If the catalog rules file fails to load, `tools/nomlib/catalog.py` (around 279) ignores the error, and aliases and kind labels come back empty. `catalogUse.py:105` reports any `ValueError` as "catalog missing or unreadable", which hides real bugs.

## CI and tests

12. [x] **CI never runs on Windows**, the owner's platform. At least one test (`tests/test_cli.py:132`) is skipped on Windows, and the Windows-only path code (`tools/paths.py` defaults, the reserved-name check, Windows quoting in `sessionlog.py`) never runs in CI. Fix: add a `windows-latest` job to the matrix. *Done 13 December 2026: a `windows-2025` job on Python 3.13 beside the two Linux jobs.*
13. [x] **Skipped tests go unnoticed.** If Chrome went missing on the runner, the briefing browser tests (`tests/test_briefing.py:287`, `:452`) would skip without anyone seeing it. Fix: run pytest with `-rs`, and fail when the browser tests skip on a runner that should have Chrome. *Done 13 December 2026: pytest runs with `-rs`; on CI (`CI=true`) a runner without a browser fails `test_a_ci_runner_has_a_browser_for_the_briefing_tests`.*
14. [x] **Dependencies are not pinned.** `jsonschema>=4.18` has no upper bound, yet `tools/validate_mission.py` and `tools/briefing.py` depend on its 4.x Draft 2020-12 API. `pytest` and `pyflakes` have lower bounds only. Fix: add `<5` upper bounds, or a constraints file that CI installs with. *Done 13 December 2026: `jsonschema<5`, `pytest<10`, `pyflakes<5`.*
15. [x] **Missing tests:** *Done 13 December 2026: `tests/test_install.py`, `tests/test_bounds.py`, `tests/test_robustness.py`.*
    - the install refusal when a folder is "ours but edited since", and `RefusedOverwrite` itself;
    - install after a spec change or `new --force`;
    - the `--as` name rules;
    - how `install` decides whether to copy the briefing;
    - the `parse_json` and `set_path` edge cases;
    - the failed-export entry in the session log;
    - corrupt specs and builds under `list`, `show` and `remove`;
    - numeric bounds;
    - the fallback to a local export when there is no game folder.

## Documentation

16. [x] **`ROADMAP.md` line 8 says CI runs on every pull request.** It has not run since the billing block, which is how item 1 went unnoticed. *Resolved 13 December 2026 without a change: CI runs again (from the 06:09 run on 13 December), so the line is accurate. It was failing because of item 1.*
17. [x] `ONBOARDING.md:49` says `rules.json` holds 35 rules; it holds 36. *Done 13 December 2026: the count is gone; the line names both rule sources.*
18. [x] The README says `verification.py --explain RULE` explains rules, but it only knows the ids in `rules.json`. Ids from `tools/nomlib/problems.py`, such as `stale-event`, are refused. *Done 13 December 2026: `--explain` and `--list-rules` cover the ids of `tools/nomlib/problems.py`.*
19. [x] `CLAUDE.md` and `AGENTS.md` are kept identical by hand, and only their title lines differ. `tests/test_publication.py` checks key phrases only, so the two could drift apart unnoticed. Fix: a test that their contents match after the title line. *Done 13 December 2026: `test_claude_md_and_agents_md_match_after_the_title_line`.*
20. [x] The environment variables `NO_OUT`, `NO_VERSION_FILE`, `NO_LEDGER_FILE` and `NO_BROWSER` are not in the user-facing docs. List them in one place in `ONBOARDING.md`. *Done 13 December 2026: one table of every variable in `ONBOARDING.md`.*

## Checked and fine

- Every CLI flag documented in `README.md`, `ONBOARDING.md`, `CLAUDE.md`, `AGENTS.md`, `SKILL.md` and `REFERENCE.md` matches the code.
- Every tracked JSON file parses.
- Every fact and unknown id referenced in tracked files resolves, apart from the placeholder `unk.x` in `tools/nomlib/intent.py`.
- The terrain index points at grid files that exist.
- The evaluation cases add up to 25, as documented.
- No tracked file breaks the publishing rules.

## Suggested order

Item 1 first, since it blocks CI. Then items 2-5, each a small change with a regression test.
