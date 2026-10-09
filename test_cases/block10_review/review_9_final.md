# Review 9: final pre-commit audit

Date: 2026-10-08. Repo: NuclearOption-Reference, uncommitted working tree. Nothing was modified except this file; no git state was changed (only `git status`, `git diff --stat`, `git add -A -n`).

## 1. Test runs (all match expectations)
- `python tools/test_validator.py`: 719 checks passed, 0 failed.
- `python tools/test_tools.py`: 33 checks passed, 0 failed.
- `python tools/promote_loadout_registries.py`: "14 aircraft, 78 stations, 221 mounts (13 disabled, 5 event content, 25 on no station) / registry files match the candidates".
- `python tools/validate_mission.py examples/*.json`: all three OK. `empty-mission-both-factions.json` gives the `player-can-spawn` warning (GUIDE.md:8 says it should); `heartland-units.json` clean; `objective-chain.json` gives `ai-aircraft-need-friendly-airbase` and `ai-aircraft-landing-not-observed` warnings (expected: no airbase in that example).
- README tool list (README.md:22-25) names all 20 scripts in `tools/`, and every one exists. Every `tools/<x>.py` named in README, GUIDE, ROADMAP and VERIFICATION_PLAN exists. The retired names appear only in `test_cases/` evidence and review docs, and TOOLS_RETIRED.md lists them.

## Findings, ranked

### BLOCKER for commit
1. **A username fragment in a tracked file (CONFIRMED).** `test_cases/block10_review/review_8_tools_after.md:75` contains `C:\Users\<user>~1\…`, which is the 8.3 short form of the Windows username. Fix: replace it with `C:\Users\<user>~1\…` (or `<short user path>`), the same way review_4_recheck.md:3 already does it.

### Should-fix (the product states something from code reading as fact, or contradicts itself)
2. **The carrier tail-hook rule is stated as game fact, but it comes only from the code (CONFIRMED).** GUIDE.md:37 and rules.json:173 (`ai-aircraft-landing-not-observed`) say "the game gives a carrier runway only to an aircraft with a tail hook". The only source is the code scan in test_cases/block09_game_code/FINDINGS.md:12 (point 4). It is also missing from candidates/game-code-behaviours.md. Fix: add it to candidates/game-code-behaviours.md (as the "armed landing run", ROADMAP D5), and in GUIDE and rules say only "every one of these aircraft had an empty loadout, so this does not show that they cannot use a carrier".
3. **The ReachWaypoints completion is stated as observed, but it was inferred from the code (CONFIRMED).** GUIDE.md:59 says "with `completeOnEnterRange` false it completed when the player left the range" and "a player of the faction must fly through a waypoint". GUIDE.md:38 says "kept armed Fighter1 flying until a player of that faction reached the waypoint". ROADMAP.md:39 marks the completeOnEnterRange claim [x]. FINDINGS.md:41 says: "The completion time is inferred from the player track and the code; the replay does not record objective state." Fix: write the observed fact only ("the armed AI ejected about 17 s after the player passed within 83 m of the waypoint while moving away"). Move "completes on leaving the range / only a player of the faction completes it" to candidates/game-code-behaviours.md, and change ROADMAP:39 for that part to [~].
4. **Three rules.json descriptions state code-only behaviour as fact (CONFIRMED).**
   - rules.json:149 `faction-supply-types-known`: "An unknown key is silently ignored by the game." The source is review_3b_code_behaviour.md:93 (code). VALIDATOR_RESULTS.md:26 says the game's behaviour was not checked.
   - rules.json:161 `airbase-names-known`: "a ship's airbase (<UNIT_AIRBASE>++ plus the ship's name); the entry's faction is applied by matching this name". The only source is review_3b_code_behaviour.md:106. candidates/game-code-behaviours.md lists it as unseen.

   Fix: remove both clauses, or reword them as precautions ("the effect of an unknown key was not observed"), and keep the code reading in candidates/.
5. **The schema contradicts GUIDE and ROADMAP on `waypoints` (CONFIRMED).** schema/mission.schema.json:384 says "The editor omits the field for a unit without orders." GUIDE.md:29 and ROADMAP.md:46 say the editor writes an empty list (one editor-written mission omits it). review_6_opus_check2.md:47 asked for exactly this wording, and the schema was not updated. The "omits" version matches only the code reading (candidates V7). Fix: change the schema description to "an empty list for a unit without orders (one editor-written mission omits the field)".
6. **GUIDE.md and ROADMAP.md each contradict themselves on which objective and outcome types were run (CONFIRMED).**
   - GUIDE.md:26 says "only `None`, `ReachWaypoints` and `StartObjective` have been run". GUIDE.md:59 and README.md:35 add `DestroyUnits` and `SpawnUnit` (once each).
   - ROADMAP.md:49 (section B) says "only None, ReachWaypoints and StartObjective were run", while ROADMAP.md:39 marks DestroyUnits and SpawnUnit [x] from test_03.

   Fix: make GUIDE:26 and ROADMAP:49 match README:35.
7. **ROADMAP cites a test that never ran (CONFIRMED).** The ROADMAP.md:23 heading is "A4. Placement (tests 04-06, 15, 20 …)". test_06_pre_revealed_targets never ran (review_5_opus_check1.md:237 says "no replay"), and this commit deletes its folder. VALIDATOR_RESULTS.md:56 likewise says "test_04 to test_06 vehicles … spawned". Fix: change ROADMAP:23 to "tests 04, 05, 15, 20", and add a correction note under VALIDATOR_RESULTS.md:56 ("test_06 never ran; only test_04 and test_05").
8. **schema/editor-ranges.json:2 carries a test id and an evidence path in its description (CONFIRMED).** It contains "(test_cases/block01_confirm, Heartland-ClampProbe)", which breaks the "no test ids in schema/registries/rules" rule. Fix: delete the parenthesis. ROADMAP A1 already holds the evidence.
9. **The GUIDE misattributes a heightmap accuracy figure (CONFIRMED).** GUIDE.md:22 says "against heights measured in replays it reads a median 3 m low on Terrain1 (0.7 m on Terrain_naval)". Per HEIGHTMAP_CHECK.txt:5 and world/terrain/terrain.json ("accuracy"), the 0.7 m figure on Terrain_naval is against native building altitudes, not replay heights. Fix: "(on Terrain_naval, against the map's own buildings, a median 0.7 m low)".

### Notes
10. **ROADMAP A5 (ROADMAP.md:32) claims that editor-saved missions with wrong-length lists "load" (PLAUSIBLE that it is unsupported).** The only support is review_6 (Workshop missions are published, so presumed playable). No run in test_cases shows them loading. Fix: name the evidence or soften to "are published and in use".
11. **test_04 holds possible in-play evidence for wrong-length lists (PLAUSIBLE).** The working-tree TEST_NOTES.md now says that the earlier 6-entry Multirole1 list "was shifted by one slot and the game silently defaulted to AAM". GUIDE.md:44 says a wrong-length list in play "has not been observed". This is the hypothesis in candidates [V1]. Fix: note it under V1 in VERIFICATION_PLAN as an unverified early report. Do not promote it.
12. **ROADMAP.md:37 is marked [x] and includes "the mechanism is in the game's code and reproduces the recorded times".** The ejection itself is observed. The mechanism sentence is code-based. Consider "(the code reading in block09 fits the times)".
13. **candidates/game-code-behaviours.md (Other, V7) says "the schema still requires them" for `waypoints`, which is now stale.** The schema requires `savedLoadout` but not `waypoints` (groundUnit requires only holdPosition and skill). Fix the sentence.
14. **rules.json:185 `references-exist` says "Names of the map's own units (they start with '<')".** The `<MAP_UNIT>++` prefix comes from the code reading. It only widens a skip in a warning rule, so it does no harm. Optionally say "are not checked" without the reason.
15. **This commit deletes the test_01 and test_02 mission JSONs, while their replays stay in the archive manifest** (EVIDENCE_MANIFEST.json:15,22), and ROADMAP.md:49 still plans to read "the early test_01-05 replays". The files remain in git history (commit c3f510b), so nothing is lost. Optionally add one line to ROADMAP:49: "test_01/02 mission files are in git history".
16. **`status.txt` at the repo root is a process tracker** (it plans to rename itself DONE.txt and commit). It contains no username, only `~/Documents/...`. Decide whether it belongs in the product root. Moving it under test_cases/block10_review/ keeps the root product-only.
17. **`test_cases/block01_editor_saves/Heartland-MixedSettings.notes.md` holds the user's own hand-written notes on the editor controls.** They are test evidence (labels), not Legacy material, so they are fine to commit if the user agrees.
18. **The other items in the `git add -A -n` list are clean.** It contains 249 files (plus the Legacy/ and test_01/02/06 removals). No emails, no other absolute home paths, no credentials, no .cs/.dll or decompiled source (FINDINGS and the candidates paraphrase and name classes only), no game assets. The only file over 5 MB is world/terrain/Terrain1.heightmap.raw.gz (10.8 MB, credited in README.md:43). `.claude/`, `out/` and `tools/__pycache__/` are ignored. Legacy/ is removed from the index (it was staged as a rename and then deleted from the worktree), so after `git add -A` the commit deletes it, and it stays in history.
19. **Dead references in tracked files** (`tools/check_*.py`, `gen_*.py`, `Legacy/NuclearOptionNotes.md`, `test_cases/block11_review_runs/`) occur only in test_cases evidence or review docs, or as a future output path (VERIFICATION_PLAN.md:27). This is acceptable.

## ROADMAP section A spot-check (10 claims)
| Claim | Evidence found | Verdict |
|---|---|---|
| A1 reversed thresholds run (18b); both unjoinable, cannot choose (18a) | block07_runs/RESULTS.md:5-14 | supported (results are in block07, not in the test folders) |
| A2 heightmap median 3 m low, 93% within 25 m | block05_terrain/HEIGHTMAP_CHECK.txt:2 | supported |
| A2 default MapKey loads Heartland | test_10/RESULTS.md:5 | supported |
| A3 buildings and scenery at exact y, 180/180 | block07_runs/RESULTS.md:17,21 | supported (the cited test_19 folder has no results) |
| A3 221 mounts, 196 on a station | promote output (221, 25 on no station) | supported |
| A3 wrong-category key aborted the start | block03_game_data/IDENTITY_RESULTS.md:37 | supported |
| A4 vehicles below the heightmap fall through; 6.4 m coast; 28-163 m settle | PLACEMENT_RESULTS.md:8, block07 RESULTS.md:35, VALIDATOR_RESULTS.md:52 | supported, but the heading cites test 06 (finding 7) |
| A4 ships 23/24 at 100 m; 4/10 at 30 m; fleet carrier beached | block07_runs/RESULTS.md:28-29 | supported |
| A5 20, 22 and 46 refusals | block04_loadouts/BULK_RESULTS.md:12-14 | supported |
| A6 five ship types register as airbases; buy and spawn at Maris | block08_airbases/RESULTS.md:14,17 | supported |
| A6 SpawnUnit units at 12.4 s; DestroyUnits outcome; completeOnEnterRange | test_03/RESULTS.md:9-10; FINDINGS.md:41 | first two supported; completeOnEnterRange is inferred from the code (finding 3) |
