# Handoff for the next Claude session

Written at the end of the session that merged PR #1, removed the excluded runs and folded the review documents. Read this, then `ONBOARDING.md` (rules and workflow), `TODO.md` and `ROADMAP.md` section 2. When you have read it and acted on it, tell the owner and delete this file (the owner asked for that last time).

## Where things stand
- Branch `main`, working tree clean after the last commit. Local commits may be **unpushed**: check `git status -sb` and `git log origin/main..main`. Push or commit only when the owner asks.
- PR #1 (the Codex continuation) is merged. Its handoff file was read and deleted.
- Tests at the last run: `test_validator.py` 835, `test_tools.py` 197, `test_framework.py` 234, `pytest -q` 4 passed, `index.py --check` current, `evidence.py verify` 170 files with 0 missing or changed. Re-run all of them before saying anything is done.
- `TODO.md`: every T, O and P item is done except **P02** (after a game update) and **P04** (the next headless test, below).

## What changed in the last sessions
- Tools: `headless.py` (cap from the graph, run record in `headless.json`, altitude-drop check, exit codes), `check_session.py` (latest run only, exits 1 on incomplete evidence), `session.py run/read`, `sessionlib.py` (shared generator code; a test regenerates all sessions byte for byte), `evidence.py` (hashes headless logs), `extract_game_data.py --check`, `build_example.py --check`, one CLI convention, `index.py --check` compares with universal newlines.
- Compiler and rules: malformed specs give messages, new warnings, `dormant` events, `compile_spec` runs the graph; new error rule `ai-aircraft-only-refusing-airbase`; per-Type unknown-field check on objectives and outcomes.
- Library: 32 unknowns (14 added from review 13; `unk.keepalive-other` closed by session 14), 104 facts, 34 rules. Session 14 settled that active `DestroyUnits`, `CaptureAirbase` and `ReachUnits` objectives keep an armed AI Fighter1 flying like `ReachWaypoints` (one aircraft, one configuration, 60 s; see `ai.objective-keepalive`). Session 15 found that one enemy Fighter1 destroyed 18.6 s after it appeared produced no carrier relaunch in 78 s (`ai.carrier-enemy-air-no-launch`).
- Housekeeping: only clean runs are kept. The replays and headless logs of the excluded runs were deleted from the game folder, the archive and `EVIDENCE_MANIFEST.json`, and every text mention was removed. Do not re-create or mention them. The review documents (review 13, the Codex audit, the Codex post-tools review) are summarised in `test_cases/block10_review/REVIEWS.md`; the raw reports are in `~/Documents/NuclearOption-Reference-archive/block10_review_raw/`.

## What is open
- **P04, the next useful game test:** `unk.relaunch-enemy` (what triggers a carrier relaunch). Use the pattern of `tools/gen_session15.py`, but keep the enemy alive for at least 120 s (an enemy aircraft that is not shot down, or a stationary armed vehicle), and keep a control without an enemy. **Ask the owner before launching the game**, and tell them to keep their hands off the keyboard and run nothing else. Run with `python tools/session.py run session16 --headless`, keep only runs in which the player aircraft flew undisturbed (the report flags a steep altitude drop), then write `RESULTS.md`, update the fact and unknown, `python tools/nomlib/cards.py`, `python tools/index.py`, all tests.
- **P02:** after a game update, re-run the three test scripts, `survey_missions.py`, `decompile_game.py`, `extract_game_data.py --check`, `build_example.py --check`, and `evidence.py archive`.
- The other 31 unknowns are listed with how to settle them in `ROADMAP.md` section 2. Headless ones first.
- Known behaviours to remember, not bugs: reading an old session whose logs have rotated away (session 13) reports "replay exists, but the available logs do not confirm a load" and exits 1 unless you pass `--log`; the stored `results.json` of old sessions is not rewritten; the four pattern-compiled missions in sessions 8 and 9 differ from their as-played files on purpose (the patterns were fixed afterwards, and the snapshot test excludes them by name).

## Working rules and traps
- The rules are in `ONBOARDING.md` section 2. The ones most often needed: product files hold only verified facts; no commits or pushes unless asked; never overwrite the owner's missions; keep the index current (`python tools/nomlib/cards.py`, then `python tools/index.py`); keep `TODO.md` current (tick items, add new findings with the next id, never delete an item).
- Windows and the shell: backslashes and `\n` inside heredoc Python get mangled; write patch scripts with the file tool and run them, use `chr(10)` for newlines. Git warns about LF and CRLF; that is normal here. After `cards.py` the entity card files can show as modified with line endings only: `git checkout -- library/entities` if `git diff` shows no real change.
- Deleting files outside the repo (game Replays, the archive) is blocked by the permission classifier unless the owner approves it explicitly; ask with the exact file list.
- The owner wants few words, honesty about what is unverified, no unrequested files, and tests run without them whenever the game allows. They do not want failed or disturbed runs kept or mentioned; if a run is disturbed, say so, and rerun with their permission rather than recording it.
- Reviews: the earlier Opus consultations and the Codex audit are done and summarised; do not start another review unless asked.
