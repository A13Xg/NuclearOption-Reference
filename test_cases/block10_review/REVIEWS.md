# Independent reviews

Sections 1 to 6 are consultations of an independent Opus reviewer (pause point of 2026-10-08); sections 7 and 8 are the pre-tools review of 2026-10-12 and the Codex audit that followed the tool work. Each says what was found and what was done about it. The full reports (review_1 .. review_11, REVIEW.md, the pre-tools review 13 and the two Codex reports) are kept in the local archive `~/Documents/NuclearOption-Reference-archive/block10_review_raw/`, not in the repo; this file is their summary.

## 1. Opus check 1: "did we miss anything?" (before the roadmap and cleanup)
Report: review_5 (the full report is kept in the local archive `~/Documents/NuclearOption-Reference-archive/block10_review_raw/`, not in the repo) (46 claims sampled, coverage table, evidence classification, tooling and process gaps).

| Finding | Action taken |
|---|---|
| H1 `vehicles-not-buried` and `vehicles-not-over-water` fire on placements that worked in the Mission Editor's own missions (bridges, piers, decks; one replay of a Workshop mission with 10 flagged vehicles that stayed where placed) | Both are warnings now, with descriptions that give both sets of observations; `destroyer-in-water` is also a warning (two editor-saved missions place destroyers where the heightmap reads land) |
| H2 every landing run used empty loadouts | Stated in GUIDE section 4 and in both AI rules; a run with tail-hook aircraft and armed aircraft is in the roadmap |
| H3 UtilityHelo1 passes if any Destroyer1 or Frigate1 is owned, but 5 of 8 ejected with all ships present | The rule needs the ship within 150 m of the helicopter (`registries/ai-ship-landings.json`, `within_m`) |
| H4 log evidence would be overwritten by the next game launch | Both logs and all 63 replays copied to `~/Documents/NuclearOption-Reference-archive/game-logs-and-replays/` before any other change; an archiving tool with a hash manifest is in the tools pass |
| H5 the schema rejects what the editor writes (neutral factions, vehicles without waypoints) | `Neutral`, `None` and `""` accepted for units other than aircraft, airbases and objectives; `waypoints` not required and typed `{position, objective}`; checked against the 17 human-authored Workshop missions |
| H6 SpawnUnit semantics missing | Verified in the test_03 replay (units named in the outcome first appear at 12.4 s, all others at 1.2 s); in GUIDE section 8 and `candidates/game-code-behaviours.md` |
| H7 an unused corpus of editor-written missions | `tools/survey_missions.py` reads them; the schema now types every objective and outcome type the editor files contain, plus runways, missiles, orders; a regression test requires zero schema errors on them when they are installed. The survey excluded the 10 missions other AI tools wrote (`_claude`, `_codex`, `_google`): the reviewer counted them as editor-written, and they are not |
| M1 `loadout-key-known` rejected real mounts that no station lists | `registries/weapon-mounts.json` now holds all 221 game mounts with `on_station`; a real mount off its station is a warning, a non-mount is an error |
| M2 "ejects at 18-21 s" too general | Fixed-wing only; helicopters and VTOLs 15 s to over 2 minutes |
| M3 validator behaviour presented as game behaviour (UTF-16) | Reworded |
| M4 ground start rests on one record | Reworded to "recorded once, outcome unknown" |
| M5 which objective types were run | GUIDE section 8 says which; the old test_01-05 replays are on the roadmap to analyse |
| M6 single-run claims | Run counts added to the sentences that rest on one run |
| M7 evidence files with superseded conclusions | Banners added in the cleanup pass |
| M8 tools overwrite user files | Guard added in the tools pass |
| M9 coverage gaps | In `ROADMAP.md` (now section 2, unconfirmed edge cases) |
| L1-L8 | Wording fixes; Legacy retired in the cleanup pass |

Also found while acting on this review: the Mission Editor's own missions contain many airbases the author made (`IsOverride` false, with runways or vertical landing points). The airbase and AI rules now count such an airbase as a place to land or spawn, and `airbase-names-known` no longer flags them.

## 2. Opus check 2: a different angle (cold-start agent, false positives on real missions, roadmap audit, hygiene)
Report: review_6. The reviewer built five missions from the guide alone, ran every rule over the 17 human-authored Workshop missions, audited ROADMAP.md and scanned the files to be committed.

| Finding | Action taken |
|---|---|
| H1 the validator counted every Heartland airbase as a place to land though only Maris Airport was run, and armed AI as fine though every run used empty loadouts | New `registries/ai-airbase-landings.json` (the types seen at rest at Maris); `ai-aircraft-landing-not-observed` flags any other airbase and says that every run used empty loadouts |
| H2 four CrashAircraft fields came only from AI-written missions; `survey_missions.py` read AI-written and test missions by default | Types the editor files do not contain (ReachUnits, CrashAircraft, SuccessfulSortie, RevealUnit) have no typed fields; the survey excludes AI-written and test missions by default (`--include-ai` to read them) |
| H3 the SpawnUnit item rested on a mission file that is not the one run | The as-run mission was restored from git next to its results (`test_03_.../as_run/`, `RESULTS.md`, with the spawn time read from the replay) |
| M1 `player-can-spawn` wrong on 9 of 17 editor-written missions | Rewritten: a player aircraft, any airbases entry or airbase ship of a joinable faction, or a ModifyAirbase outcome; now 1 of 17 |
| M2 the editor writes `waypoints: []` | GUIDE and ROADMAP corrected |
| M3 heightmap placement rules were noise (64% of editor-placed vehicles) | `vehicles-clear-of-terrain`, `vehicles-clear-of-coast` and `containers-clear-of-terrain` removed; the two rules left are `vehicles-not-buried` and `vehicles-not-over-water` (warnings); the advice lives in GUIDE and `mission_builder.place_vehicle` |
| M4 the AI-airbase rule ignored the Reach Waypoints keep-alive and flagged the run that proved it | An armed Fighter1 with a Reach Waypoints objective of its faction is exempt; GUIDE says the unarmed aircraft still ejected |
| M5 dangling references unchecked | New warning `references-exist` for objectives, units and airbases named by objectives and outcomes (1 hit on 17 editor-written missions: an empty name) |
| M6 no airbase positions | `center` added to every native airbase from editor-written files |
| M7 no objective template | In GUIDE section 8 |
| M8 contradictory statements about what was run | Aligned in GUIDE, README and ROADMAP |
| M9 game version and recorder not recorded | In README |
| M10 tool name | `tools/evidence.py` in ROADMAP |
| L1-L6 | ROADMAP wording; status field renamed `ownership_entries_supported`; test ids and tallies trimmed from product text; usernames scrubbed from review files; stale BULK_RESULTS line corrected; `Legacy/NuclearOptionNotes.md` leaves the repo in the cleanup |
Open for the owner: the licence of the 10.5 MB heightmap pack (the README credits the author; "released for community use" is not a licence).

## 3. Opus check 3: the tools, after the tools pass
Full report: review_8 (20 findings, 7 missing capabilities). Result of acting on it:

| # | Finding | Action |
|---|---|---|
| 1 | `write()` could replace a played test folder | refuses any existing test folder; `force=True` archives it first |
| 2 | A load that fails before `AfterLoad` was invisible | `gamelog.attempts()`/`verdict()`; `check_run` prints the verdict and the exceptions of failed loads |
| 3 | `extract_terrain_samples.py` replaced the published sample set | writes to `out/` by default; `--replays GLOB`, `--out candidates`; skips unreadable replays |
| 4 | `check_run` mixed a manifest and a replay of different tests | exact name preferred; the manifest follows the replay's mission; its path is printed |
| 5 | Keep-alive exemption ignored whether the objective is ever started | `started_objectives()`: only objectives reached from Mission Start through StartObjective outcomes count; both cases tested |
| 6 | Generated missions would count as editor evidence | `survey_missions` skips folders with the `.noref-generated` marker; `evidence.py` classes them as tests |
| 7 | GUIDE/docstring misdescribed `install()` and `write()` | corrected |
| 8 | UnicodeEncodeError when piped | `survey_missions`, `acmi_check` reconfigure stdout |
| 9 | `acmi_check` had its own replay search; `--nth 0/99` | uses `acmi_objects.find` (nth from 1, error otherwise, count of matches printed) |
| 10 | `mission_diff` hid duplicated names | repeated names are keyed `name`, `name@2`, ...; tested |
| 11 | `player-can-spawn` counted a player aircraft that only a SpawnUnit outcome brings | does not count; tested |
| 12 | Workshop path hard-coded in tests | `paths.WORKSHOP`; the suite prints a SKIPPED line for blocks it could not run |
| 13 | Workshop folder not derived from the game's Steam library | derived from the install folder |
| 14 | `decompile_game.py` rough edges | missing DLL/ilspycmd messages, repo guard by real path, old decompile removed, stop notice at 200 matches |
| 15 | Broken instruction in `candidates/README.md` | corrected |
| 16 | Small doc errors | corrected (examples row, docstrings) |
| 17 | `extract_game_data.py` has no build stamp or check mode | open, listed in ROADMAP |
| 18 | Unused imports, `relief` docstring, `assert` as validation | fixed |
| 19 | Empty replay crashed `fates` and the checkers | handled |
| 20 | Mission names could leave the target folder | `install_mission` accepts only word characters, space and `. + ( ) -`; tested |

Missing capabilities 1 (a Batch A staging helper), 5 (V1 loadout builders) and 6 (builders for the remaining objective/outcome types) are listed in the ROADMAP as part of Batch A/B; 2, 3, 4 and 7 were done.
Mutation testing after the pass: see section 4.

## 4. Opus check 4: final commit-readiness audit
Full report: review_9. Test runs matched (719 + 33 checks, registries match candidates, examples validate). Mutation testing of the current rules: 36 mutations, 35 caught, 1 equivalent change.
Acted on: the username fragment in review_8 (blocker); the carrier tail-hook sentence, the ReachWaypoints completion rule, the unknown-supply and ship-airbase-name clauses were moved out of product wording (GUIDE, rules.json) into `candidates/game-code-behaviours.md` or reworded to what was observed; the schema's `waypoints` wording; a test id in `schema/editor-ranges.json`; ROADMAP's reference to test 06 (which never ran) and its list of objective/outcome types that were run; the misattributed Terrain_naval accuracy figure in GUIDE; the stale V7 note; the early 'defaulted to AAM' report in test_04 notes is now marked unverified.
Left as they are, with reasons: `status.txt` becomes `DONE.txt` in the repo root as the user asked; `Heartland-MixedSettings.notes.md` holds the user's own notes and is listed in the final report for the user to confirm.

## 5. After the audit (user decisions)
The user asked to keep the heightmaps without any credit or licence wording, to delete everything unused, and to delete the hand-written notes file. Removed: the credits section and third-party recorder/pack names in README, GUIDE, ROADMAP and tool docstrings; `Heartland-MixedSettings.notes.md`; the missions of tests 07-10 (their readings are in `block02_grid/RESULTS.md`), 18a/b, 22a/b/d, 23b, 25a/b; the candidate extractions that only served to build the registries (aircraft, vehicles, ships, buildings, scenery, containers, weapon types, terrain samples) and `COMPARISON.txt`; `tools/extract_terrain_samples.py`. `extract_game_data.py` now writes only the two candidate files the registries are checked against. Everything removed is in git history (commit 07477f4).

## 6. Opus check 6: the framework (review_11)
Found 4 blockers and 10 should-fix items; acted on: `nom ops` now refuses to write a change that leaves the mission invalid (`--force` overrides); `remove --cascade` refuses to leave an objective without targets and does not treat native airbase names as removable references; a cloned player aircraft is no longer a player; `move` shifts waypoints; the claim that every position objective keeps AI aircraft airborne was cut back to ReachWaypoints (the one that was run) with a new unknown; timers started by another event, multi-target objectives, the `Defeat` result and containers/ships held back by SpawnUnit are labelled assumed / not run in the components, cards and compiler warnings; the `assault_phases` pattern spawns the capturing APC with phase 2 so the airbase cannot be taken early; bad `for`, `end.result`, negative timers, a missing player position and routes into water are refused; the CLI creates output folders, explains missing arguments and accepts any JSON or text sweep value; SKILL.md and DESIGN.md corrected. Still open (listed in ROADMAP E): relations for Tower, missile targets, unitInventories, supplies and restrictions; activation checks across branches (a destroy objective started by another branch before its unit spawns); evidence lists as arrays; runway flatness check.

## 7. Review 13: before the tools edit (Opus, 2026-10-12)
Read-only review of the whole repository after session 13. It found the suites green (773 + 44 + 107 checks) and the library consistent where the tests looked, and listed what they did not look at. Everything it found became an item in `TODO.md` (T01 to T16, O01 to O11) and is done and tested:

| Area | Findings | Done |
|---|---|---|
| Headless runs | the cap came from the longest single timer (a 3 x 20 s chain was cut at 50 s); `TimeoutExpired` escaped; no check that the mission exists; a rerun deleted the old log; the replay of a run was not recorded | the cap comes from the graph analysis; timeouts, missing missions and Steam are handled; logs are time-stamped and never deleted; `headless.json` records every run |
| Reading a session | the newest replay of a name could be a restart or another run; `gamelog.verdict` matched substrings; one broken mission aborted the report | replay chosen by the record, a log window or `--replay`; exact verdict; errors per mission |
| Compiler and graph | three malformed inputs gave tracebacks; no warning for sortie minimum 0, a player trigger for the other faction, no player aircraft, a unit spawned twice, a fast jet at a short strip; the graph was not part of `compile_spec` | all guarded or warned; `compile_spec` runs the graph and raises on its problems |
| Rules and data | two AI rule descriptions were stale; no error rule for the short strips; no unknown-field check on objectives and outcomes; `assault_phases` held a Fighter1 that ejects and tanks on rough ground | refreshed; error rule `ai-aircraft-only-refusing-airbase`; per-Type field check; patterns fixed and tested |
| Documents | GUIDE, SKILL, ROADMAP rows and card pitfalls contradicted sessions 9 to 13; about 12 not-tested items were stated in product files but missing from the unknowns | corrected; 14 unknowns added |
| Tools | the 12 session generators imported each other; three CLI styles; nothing ran a session end to end; headless logs were not hashed | `sessionlib.py` plus a byte-for-byte regeneration test; one CLI convention; `session.py run/read`; logs hashed in the manifest |

## 8. Codex audit and post-tools review (2026-10-12)
Codex audited the committed state after the tool work (moderate or worse findings only) and then reviewed its own fixes. Seven moderate findings, all fixed and pinned in `tools/test_tools.py`:

| Finding | Fix |
|---|---|
| an explicit `--replay MISSION=FILE` that could not be read looked like an ordinary missing replay, sometimes exit 0 | the error is shown in the mission row and the command fails |
| `Session.remove_from_game` checked only the generated marker, so a mission the owner edited could be deleted | cleanup needs a `session.` marker, the recorded hash, `meta.json` and the exact file set; it reports what it removed |
| the graph left `CompleteOtherObjective` untimed, so a headless cap had to be chosen by hand | the graph times all/any/some of timed targets and stays unknown otherwise |
| `candidates/game-code-behaviours.md` had stale statuses and a dead reference | every entry says observed, contradicted, partial or open |
| a later run without a replay was read with an older replay and the logs of several runs | the latest matching run in `headless.json` supplies its own log and replay; a missing one is an error; an explicit `--log` overrides the record |
| check commands exited 0 for refused or incomplete evidence, an empty plan, or a replay with no objects | they exit 1 (`check_session.has_problem`) |
| a replay was called clean without a confirmed load, ignoring `loaded: false` and exception lines | the row is not clean unless the log confirms the load; an old session whose logs have rotated needs `--log` (session 13 reports this) |

The post-tools review repeated these three families (stale evidence selection, success exit codes, clean without a confirmed load) against the final code and found them resolved. Limit: the audit covered repository logic and recorded fixtures; the live runs of sessions 14 and 15 are the only game executions since, and they test two game questions, not every tool path.

## 9. GPT audit and the public-repository comparison (PR 2 and PR 3, 2026-10-13)
PR 2 added `GPT-Audit.md`, `pubCompare.md` and `mapCapabilityCompare.md` (documentation only; the author ran no game, tests or checkout). PR 3 added a third-party survey of the built-in buildings (121 on Heartland, 106 on Ignus), a query tool and a long roadmap. Both were merged on 2026-10-13 and then fitted to the repository's rules: the survey moved to `candidates/builtins/` (it is not verified), its audit became `BUILTINS-AUDIT.md`, and the roadmap items became TODO O14-O32 (the ROADMAP holds only verified and unconfirmed knowledge).

Checked against the code:

| Finding | Result |
|---|---|
| A16 missile `targetUnitName` / `guidingUnit` not checked by `validate_mission.dangling_references` | confirmed (`library/relations.json` and `nomlib.ops` do check them); fixed, TODO O14 |
| A17 `compile_spec` drops `rule_errors` from the `SpecError` | confirmed; fixed, TODO O15 |
| A18 `player_spawn_possible` is true for any `ModifyAirbase` | confirmed (its docstring says only Maris was run); TODO O17 |
| A03 `pilots`, `unitInventories` and `missiles` are open in the schema | confirmed, and wider: buildings, scenery, waypoints and runways were open too. Fixed (TODO O16): `tools/schema_coverage.py` compares every section with the game's saved-mission class (`schema/coverage.json`); all sections are now closed to the game's fields (an extra field is a warning, as before for units); `unitInventories` and `WorkshopId` are the two schema-only root fields, explained there |
| A01 the repository lags the game (0.34.2 exists) | the installed game's `Assembly-CSharp.dll` hash equals `candidates/extraction-build.json`, so this machine is on the verified 0.34.1 build; nothing was run on 0.34.2 (TODO P02) |
| A05 no GUI specification | answered by `GUI-BuildSpec.md` for the generator; the editor-style needs (B01-B09) are TODO O28 |
| A09 external-editor file ownership | already handled: `tools/install.py` writes only folders it marked and whose file is unchanged |
| survey names such as `ammunitionBunker@-2085,-1299` called "original UniqueName" | the number pair is x/z divided by 5, so the names look made by the survey tool; the game stores its own `MapUniqueName` on each (`<MAP_UNIT>++type_N`, read from the scene data by `tools/extract_builtins.py`); the survey's counts, types and positions are exact (within 7 cm), its names are not the game's; whether objectives can name them is `unk.builtin-references` |

The game's own shipped missions were then used as a corpus (`tools/survey_builtin_missions.py`, `candidates/builtin-missions.json`, TODO O31): of 39, 34 are JsonVersion 6 and 5 are older versions the game converts. They exposed three gaps in this repository, fixed: an aircraft with faction Neutral and an aircraft with an empty UniqueName were schema errors (now accepted, the empty name is the warning `unit-names-not-empty`), and hidden DestroyUnits objectives that nothing starts and that have no outcomes (18 of the 19 never-started objectives) were graph problems (now a note and `unk.hidden-objectives`). All 34 are valid here and a test keeps it so.

A11 (VT-7 spawn at South Boscali) is answered as far as the files go: `nom.py can` reports AI landing and player spawn as separate answers (an AI landing was seen, a player spawn was not; TODO O21, O35). Not acted on: A10 (loadout migration for five aircraft) needs old editor saves of known date (TODO O18). Terrain: the repository's own heightmaps stay; the comparison with MASK found no accuracy data to compare.
