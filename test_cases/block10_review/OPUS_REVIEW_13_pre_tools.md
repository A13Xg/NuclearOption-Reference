# Review 13: before the tools edit

Read-only review. Nothing else in the repo was changed. Scratch output went to the system temp folder.

## (a) Verdict
1. All suites pass: `test_validator.py` 773, `test_tools.py` 44, `test_framework.py` 107, `pytest -q` 4 passed. `index.py --check` says current. Every path in the index exists and all 374 ids are unique.
2. The library is consistent where the tests look. It is stale where they do not: two rule descriptions, one GUIDE line, one card pitfall and one compiler warning contradict facts from sessions 9 to 13.
3. Highest-risk tool bug: `headless.py` sets its time cap from the single longest `WaitSeconds`. A 20+20+20 s chain gets a 50 s cap and the game closes before the 60 s end. I checked this in a scratch run.
4. `check_session.py` still takes the newest replay of a name, so a restart or a rerun can make it read the wrong recording. `gamelog.verdict` matches on substrings.
5. The compiler is solid on the common path. It crashes (traceback) on three malformed inputs and gives no warning for four verified traps: sortie with minimum 0 fires at the start, objective faction ≠ player faction, a fast jet at a short strip, and a unit spawned twice.
6. A shipped pattern (`assault_phases`) gives Primeva Fighter1 only K92 Highway Strip. Fact `ai.single-airbase` says that Fighter1 is destroyed at about 19 s. The pattern also places its convoy on 37-44 m of relief. The pattern still passes its test.
7. About 12 things that product files call "not tested" or "not run" are missing from `library/unknowns.json` and ROADMAP section 2.
8. ROADMAP section 1.2 presents three partial results as settled: SpotUnit "needs" 3.4 km, "landing at seven airbases", and carrier relaunch after an enemy.
9. Tools: the 12 `gen_session*.py` scripts import each other as libraries and repeat helpers. The tools use three different CLI styles. Nothing runs a session end to end (stage → headless → read → results.json).
10. Privacy is clean: no usernames, e-mails, home paths, keys or decompiled source. Only two heightmaps are large (10.8 MB and 0.7 MB). One registry description contains session ids, which breaks standing rule 1.

## (b) Findings

### 1. Indexes and references
| Sev | Where | What | Fix |
|---|---|---|---|
| medium | `library/index.json` ids (`doc:skills:nuclear-option-missions:SKILL`, `doc:library:DESIGN`, `doc:test_cases:block10_review:OPUS_REVIEWS`) | Doc ids contain extra colons, so `kind:name` is ambiguous. Root docs use bare upper-case names (`doc:README`). | Use one rule, e.g. `doc:SKILL`, `doc:DESIGN`, `doc:OPUS_REVIEWS`, or a path with `/`. |
| medium | `nom.py show` (`nom.py show fact:ai.eject` → "nothing named") | The index advertises `kind:name` ids, but `show` accepts only the bare id. | Strip a known `kind:` prefix in `find_item`. |
| low | id styles across library | Facts and unknowns use dotted kebab case (`unk.keepalive-other`, which appears as `unknown:unk.…`). Components use `trigger.near_units` and `trigger.events_done` (snake case) beside `action.airbase`. Shell components have no prefix (`player`, `settings`; files are `components/shell/player.json`). Cards mix CamelCase (`objective.DestroyUnits`, `mission.unitInventories`) with snake case (`order.sea_lane`). Patterns use snake case. Rules use kebab case. Data ids contain `/`. | Write the convention in DESIGN.md. At minimum rename the shell ids to `shell.player` and `shell.settings`, and drop the duplicate `unk.` prefix in index ids or document it. |
| medium | `library/facts.json` `entities` | `objective`, `outcome` and `replay` match no card id or alias. Four facts are attached to no card: `load.missing-outcome`, `load.unknown-type`, `time.recorder-offset`, `obj.outcome-list`. | Use card ids. Add a test that every fact or unknown entity resolves to a card or alias. |
| low | `library/overlay.json` | Every objective and outcome card lists its own id in `aliases` (22 self-aliases). | Drop them. |
| medium | `candidates/game-code-behaviours.md:3` and the `[V4]`…`[V7]` tags | These refer to `test_cases/block10_review/VERIFICATION_PLAN.md`, which has been deleted (git status). | Remove the references or restore a short plan. |
| low | `tools/test_framework.py:279` | The check is labelled "ROADMAP section 3", but the unknowns are in section 2. It only tests that each id appears anywhere in ROADMAP. | Parse the section 2 table. Compare id, test and value with unknowns.json. |
| low | `tools/index.py` DOCS (ROADMAP purpose) | Says ROADMAP holds "tool items and maintenance". It does not, and the standing rule forbids that. Tool items are only in ONBOARDING section 7. | Fix the purpose text. |
| low | index coverage | Not indexed: `library/relations.json`, `library/overlay.json` (core framework data), `tests/test_suites.py`, `.github/workflows/tests.yml`, `pytest.ini`, `requirements.txt`, `world/terrain/*.heightmap.raw.gz`. | Add them as `data:` / `tool:` entries. |
| low | `ONBOARDING.md:33` | Says "`pytest -q` runs the four test scripts". It runs three scripts plus `promote_loadout_registries.py` (`tests/test_suites.py`). | Reword. |
| ok | counts | Counts in prose match the data: 48 cards, 37 components, 6 patterns, 102 facts, 33 rules, 19 unknowns, registries 14/44/8/8/22/38, 221/13/5 mounts, airbases 8/9. ROADMAP section 2 matches unknowns.json exactly in ids, test and value. All fact evidence files exist. All section references point to real sections. | n/a |

### 2. Document consistency
| Sev | Where | What | Fix |
|---|---|---|---|
| high | `rules.json` `ai-aircraft-landing-not-observed` | Says "Maris Airport (the only native airbase run)… the other native airbases were not run". This is contradicted by `ai.native-landings-heartland`, `ai.single-airbase` and `ai.airbase-types`. Agents read it through `--explain`. | Rewrite it from `registries/ai-airbase-landings.json`. |
| high | `rules.json` `ai-aircraft-need-friendly-airbase` | Says an author-made airbase was "seen in missions the editor saved, not run here" (it was run: `ai.author-runway`). Also says "all aircraft in the landing runs had empty loadouts" (armed ones landed). | Rewrite. |
| high | rule level | A Fighter1, Multirole1, Darkreach or FastBomber1 whose only place to land is K92, Dustbowl or South Boscali was seen destroyed at about 19 s (sessions 12 and 13). That is "seen in the game", so it meets the bar for `error`, but it is only a warning. | Add an error rule, or raise the level for those type and airbase pairs. |
| medium | `GUIDE.md:37` | "Only Maris Airport was run (`registries/ai-airbase-landings.json`)". Stale since sessions 9 and 13. | Update. |
| medium | `library/overlay.json` → `objective.DestroyUnits` pitfall | "Its behaviour on a not-yet-spawned target is unknown". Contradicted by `obj.destroy-late` and `obj.destroy-spawned`. | Replace with the fact. |
| medium | `tools/nomlib/compile.py:504` | Warns "whether a second start does anything is not known". Fact `obj.double-start`: it does nothing. | Change it to a note stating the fact. |
| medium | `SKILL.md` ("reached, dialogue, crash need a human player"), `trigger.reached` requires/pitfall, `ONBOARDING.md:61` ("a headless run cannot complete" SpotUnit) | Session 12 was headless, and the unattended player aircraft completed ReachWaypoints (`obj.multi-reach`). The requirement is a player aircraft of that faction, not a human. Whether a headless aircraft can complete SpotUnit was not tested. | Reword to "needs the player's aircraft (headless counts when it flies through)". Mark SpotUnit headless as not tested. |
| medium | `SKILL.md` "Not known" list | Lists verified items as unknown (K92/Dustbowl/South Boscali types, funds in millions, SpotUnit 3.3 km). Mixing them confuses agents. | Keep the list to unknowns.json items. Move verified items to the hard requirements. |
| medium | `ROADMAP.md` section 1.2, row 9 | "AI landing at seven airbases": the fact shows rest at four (Sandrift, Vigil Cay, Agrapol, North Boscali still rolling) and none at three. | Say "AI Fighter1 at seven airbases: four used, three not". |
| medium | `ROADMAP.md` section 1.2, rows 9 and 10/11 | "carrier relaunch after an enemy appears" is still open (`unk.relaunch-enemy`). "SpotUnit needs the player within about 3.4 km" rests on two completions, with `unk.spot` open. Both are partial results shown as settled. | Word them as what was seen and point to the unknown. |
| medium | `registries/ai-airbase-landings.json` description | Contains "(session 9)" and "Session 13", which breaks standing rule 1 (no test ids in registries). It also says "those three were not seen in use" and then lists their users. | Remove the ids and restate the description. |
| medium | `candidates/game-code-behaviours.md` | Several readings are now observed or contradicted but not marked. Relaunch after landing (observed). "Disabled airbase makes pilots eject" (contradicted: arrivals divert). "Vehicles without holdPosition drive toward objectives" (contradicted by `unit.hold-false-idle`). "Schema requires only savedLoadout" (stale). Held-back SpawnUnit units: says "observed once", but this is now verified. | Mark each item as seen, contradicted or open. |
| low | `library/DESIGN.md` (point 6) | "seen to work, partly seen, or is not known" is a third state. | Use the two statuses. |
| low | `GUIDE.md:30` | "probably not held in place" is speculation in a product file. | Delete it (`unk.omitted-defaults` covers it). |
| low | `facts.json` `format.aircraft-no-orders` | Has status `observed`, but its evidence is `schema/mission.schema.json` (a product file). | Set the status to `editor`, with an editor-save path as evidence. |
| low | facts `status` values | `observed` / `editor`, while the standing rule says statuses are only `verified` / `not tested`. | Document that the fact status is the evidence kind, or rename the field. |
| low | card unknown lists | `mission.restrictions`, `mission.supplies` and `unit.container` name `unk.*` in their pitfalls but have `unknowns: []`. `trigger.captured` and `trigger.destroyed` pitfalls name the keep-alive question with `unknowns: []`. | Derive unknowns from pitfall text too, or fix the entity tags. Test it. |

Not tested but missing from `library/unknowns.json` and ROADMAP section 2 (each is stated in a product file):
| Sev | Source | Item |
|---|---|---|
| medium | `ai.airbase-types`, session13 RESULTS | Armed variants at the short strips. COIN, AttackHelo1 and SmallFighter1 were "still moving" at some strips. Types other than Fighter1 at Sandrift, Vigil Cay, Agrapol, North Boscali and Ignus airbases. Why the strips refuse them. |
| medium | `rules.json` `unique-names-across-unit-lists` | The same name in two unit lists ("not run"). |
| medium | `GUIDE.md:11` | An Ignus native airbase's starting faction ("not checked"). |
| medium | `obj.multi-capture`, `trigger.captured` | CaptureAirbase any vs all not told apart. Stronger capture defense not run. |
| low | `action.score` / `GiveScore` card | Effect of faction score ("not seen"). |
| low | `trigger.near_units` | ReachUnits at ranges other than 4000 m ("not run"). |
| low | `loadout.short-list` | Whether the default replaces the whole short list. |
| low | `GUIDE.md:59` | A container placed well above the ground. |
| low | `unit.hold-false-idle` | Why dropped vehicles drove away. |
| low | compiler warning (runway < 1,000 m) | Author runways other than one 1,600 m strip. |
| low | candidates (SpawnUnit) | A unit named in two SpawnUnit outcomes. The compiler allows it silently. |
| low | headless docstring | Headless with a Primeva player (autoHost joins Boscali). |

### 3. Framework gaps (CLI tried: list, show, search, new, compile, check, graph, ops, sweep on all six patterns)
| Sev | Where | What | Fix |
|---|---|---|---|
| high | `library/patterns/assault_phases.json` | `Reinforcement` (Primeva Fighter1) has only K92, which Fighter1 cannot use (`ai.single-airbase`). The convoy compiles with "rough ground" warnings of 37 and 44 m. `airbase_defense` Escort has 35 m. The tests pass, because they check only validity and graph. | Fix the patterns (flat `auto` sites, an airbase the type uses). Add a test: patterns compile with no rough-ground warning and no known-eject case. |
| high | `compile.py` sortie | `trigger.sortie` defaults to `minimum_score` 0, which completes at the start (`obj.sortie-default`). The compiler is silent about it (tried: event `So` with `{"sortie":{}}`). | Warn, or default to 0.1. |
| high | `compile.py` / `graph.py` faction | A `reached`, `spot`, `sortie`, `crash` or `dialogue` event `for` a faction other than the player's compiles with no warning (tried: `S` for Primeva). Only that faction's player can complete it. | Warn in the compiler and the graph. |
| medium | `compile.py:648` | Only `reached` warns when there is no player aircraft. `spot`, `sortie`, `dialogue` and `crash` do not. | Warn for all `PLAYER_TYPES`. |
| medium | `compile.py` events | Every event without `after` is started by Mission Start, so a `start` action can only double-start (tried: `E` starts `F`, and the warning appears). An event that waits for a `start` action cannot be written. | Add `"after": "never"` / `"dormant": true`, or document it. |
| medium | `compile.py:523-528` | `spawners` is computed and never used. A unit spawned by two events is not reported. | Warn (candidates say this is untested). |
| medium | `compile_spec()` (API) | Does not run the graph. Only `nom.py compile` stops on graph problems. DESIGN says "a mission that does not pass is not written". | Run `graph.analyze` inside `compile_spec` and include the problems in `SpecError`. |
| medium | crashes | Traceback instead of a message for: spec not an object (`[1,2]` → AttributeError); `auto.near` that does not resolve (`{"unit":"nope"}` → TypeError unpack None, `compile.py:155`); invalid JSON (JSONDecodeError in `nom.py load_json`); `ops … height Tank` with no value (IndexError). | Validate and exit 1 with the problem. |
| medium | `nom.py ops move` | The order is `move SELECTOR DX [DY DZ]`, while `clone` and `translate` take `DX DZ`. `move Tank 100 200` raised the tank 200 m and was written with no finding. | Use `DX DZ [--dy]`, or flags `--dx --dz --dy`. |
| medium | `ops.set_faction` | With `{"kind":"objectives"}` it writes lowercase `faction` beside `Faction`. The validator reports the file clean, because it has no unknown-field check on objectives and outcomes. | Write `Faction` for objectives and check the value. Add unknown-field checks for objectives and outcomes. |
| medium | `nom.py` docstring line 10 | Says `--vary path=v1,v2`, but the code splits on `;`. Using a comma gives "heading='0,90' must be a number". | Fix the docstring. Accept both separators. |
| medium | coverage | Every schema root list, objective/outcome Type and unit list has a card. Components exist for all 11 objective and 11 outcome types. Missing as spec components: restrictions, supplies and economy (`settings` passes them through unchecked), roads and sea lanes, `unitInventories`, missiles and pilots. No pattern for air intercept or escort with AI aircraft, a recon/SpotUnit mission, a landing or sortie mission, or a naval strike. | Add a `faction` settings component with typed fields. Add 3-4 patterns that use only verified mechanics. |
| low | `graph.py` | `ancestors()` is dead code. `time_basis` is always "measured", so the "[time assumed]" branch is dead. The timeline is in DFS order, not time order. A `DestroyUnits` whose target is never spawned is not flagged (it never completes, `obj.destroy-late`). DOT labels are not escaped. `joinable_airbase` = any airbases entry, regardless of faction or `preventJoin`. | Clean up and add the checks. |
| low | `ops.py` | `rename` does not check the name pattern or cross-list duplicates (a warning only). `clone` of a held-back unit makes copies present at the start, with no warning. `check()` compares dangling references by count, not identity. `save(force=True)` from the CLI overwrites any existing `-o` file. | Small guards. |
| low | `nom.py search` | Does not search patterns or rules. `list` has no `--json`. | Add them. |
| low | end flip | The verified `EndGame` flip is printed as `WARNING`. | Print it as `NOTE`. |

What an agent still has to guess: which AI aircraft type can use which place (only partly in `nom.py unit` / `airbase`); how to keep AI aircraft alive without a ReachWaypoints objective; how to make an event wait for a `start` action; whether a headless run can test its mission (no `nom.py` hint says which triggers headless can complete).

### 4. Tools (before the edit)
| Sev | Tool | What | Fix |
|---|---|---|---|
| high | `headless.py:33-42` | The cap is the max single `WaitSeconds` + `endDelay` + 30. Chains, `CompleteOther` and destroy timings are ignored. Shown: a 3×20 s chain → cap 50 s for a 60 s end (scratch `NO_GAME_DATA`). `-closeafter` then closes the game early. | Use `graph.analyze` (latest `fires_at` of an EndGame-listing objective, plus `endDelay`). Ask for `--cap` when the time is `None`. |
| high | `headless.py:69-74` | `p.wait(timeout=30)` can raise TimeoutExpired, which is not caught. After `p.kill()` there is no `wait()`, so `exit` is None. No check that `Missions/<name>` exists, so a missing mission runs to the cap. No Steam check. Windows-only `tasklist`. | Handle all of these. Keep `tasklist` behind `os.name == "nt"` with a clear error elsewhere. |
| high | `headless.py:50-52` | Deletes the previous `<mission>.log` in the archive, so a rerun destroys evidence. The same names are reused across sessions. | Name logs `<session>/<mission>-<stamp>.log`. Never delete. |
| medium | `headless.py` | Keyboard hazard (session 12 RESULTS: stray keys crashed three runs). There is no warning banner and no automatic detection. Results are only printed, not saved. The replay of each run is not recorded. | Print a warning first. Diff the Replays folder before and after, and store `{log, replay, finish, exceptions}` in `test_cases/<session>/headless.json`. Flag a player altitude drop. |
| high | `check_session.py:143-146` / `acmi_objects.find` | Takes the newest readable replay with that exact name. After a restart or rerun this can be a tiny or wrong replay (ONBOARDING section 6 admits this). | Prefer the replay recorded by headless.json. Otherwise pick by log time window or by longest duration. Add `--replay NAME=path`. |
| medium | `gamelog.verdict:81-87` | Substring match (`f in ld["mission"].lower()`): mission `x_a` is "loaded" when `x_ab` loaded. | Exact match (check_session uses exact match elsewhere). |
| medium | `check_session.py:175` | Catches only FileNotFoundError and ValueError. A KeyError or zip error in one mission aborts the whole report. `a` is reused as a loop variable (line 213). It re-parses the logs about 4× per mission. | Catch per mission and record the error. Parse once. |
| medium | `check_session.py` | Prediction vs result is printed but never compared, and the exit code is always 0. Analyses the facts rely on (heading and roll over time for wind, marker timelines, rank-up lines) are not in any tool, so those numbers cannot be reproduced. | Add `markers`, `heading/roll at t` and `log events` (rank up, FinishGame, capture) to the JSON output. |
| medium | `session.py` | `add()` saves the as-played copy as UTF-8 even when the installed copy is UTF-16. It records no game build, git hash or time. `remove_from_game` is silent. There is no `run`/`read` step. | Same encoding in both copies. Add metadata. Add `session.py run sessionN [--headless]`: stage → run → check → results.json. |
| medium | `gen_session*.py` (12 files) | `gen_session13` imports `gen_session1` and `gen_session6`. Ten files import other gen scripts. Repeated helpers: `wp` (6, 7, plus `mission_builder.waypoint`), `ai` (3, 6), `center_of` (6, also `compile.center_of_airbase` and `nom.cmd_airbase`, three readers of airbases.json), `land_sites` / `flat_near` / `flat_strip` / `marker_sites` (overlap with `terrain.is_flat_land` and `compile.auto_site`). | Move the helpers to `tools/sessionlib.py` (or into `mission_builder`). Move generators to `test_cases/sessionN/gen.py`, or freeze them. |
| medium | `index.py` | Doc id scheme (above). Indexes only `tools/*.py`. Section-name drift in DOCS. | See section 1. |
| medium | `evidence.py` | Headless logs are not hashed into `EVIDENCE_MANIFEST.json` (0 entries mention headless), but facts from sessions 9, 12 and 13 rely on them. The replay filename regex is copied from `acmi_objects.mission_of`. The marker name is hard-coded ("same marker as install.MARKER"). | Archive and hash `headless-logs`. Import the shared regex and MARKER. |
| low | `mission_builder.py:93-118` | `write()` is unused (old test_cases writer). `install()` duplicates `install.install_mission` paths. | Remove `write()`. Keep one install path. |
| low | `build_example.py` | Validates with `assert`, which disappears under `-O`. It rewrites `examples/` every run. The example AI aircraft have no airbase. | Raise explicitly. Add `--check` (also an open item in ONBOARDING section 7). |
| low | `paths.py` | Windows defaults (`AppData/LocalLow`, `C:\Program Files (x86)\Steam`). `GAME_INSTALL` reads Player.log at import. | Fine with the overrides. Make the lookup lazy. |
| low | CLI consistency | `headless --session S` vs `check_session S` (positional). `-o` vs `--json` vs JSON lines (headless prints JSON per line, check_session prints text or JSON, nom prints text only). Docstring `Usage:` formats differ. | One convention: positional session, `--json` everywhere, exit 1 on problems. |
| low | `validate_mission.py:401-409` | `eval` of rules.json expressions with a limited set of builtins. Acceptable while rules are repo-authored. | Keep the comment. Add a test that rules use only the allowed names. |

Refactors, ordered by value/risk: (1) headless cap via graph, plus a run record (replay path, log) → fixes check_session's replay choice; (2) exact-match `gamelog.verdict`; (3) compiler crash guards and the four missing warnings, with graph inside `compile_spec`; (4) `ops` move/height/faction fixes; (5) `sessionlib.py` extraction (behaviour-neutral; protect it with byte-identical regeneration of one session's missions into temp); (6) `session.py run` unified runner; (7) evidence manifest for headless logs; (8) id normalization (touches index, tests and docs, so do it last).

Tests that would protect them: headless cap on a fixture mission with chained timers, CompleteOther and endDelay (temp `NO_GAME_DATA`); replay choice among three fixture replays with different mtimes and lengths; `gamelog.verdict` prefix names; compile crash inputs and the four warnings; `ops` faction on objectives, move argument order and height with no value (no traceback); patterns produce no rough-ground warning and no type/airbase eject case; every fact/unknown entity resolves to a card; ROADMAP section 2 table equals unknowns.json; a gen_session regeneration snapshot.

Missing capabilities: a unified session runner (stage → headless → read → results.json → draft RESULTS); a spec JSON Schema with `nom.py lint SPEC`; a schema-driven completeness check (every `$def`, Type and field has a card, and every component parameter maps to a schema field); `nom.py explain <warning>` linking a warning to its fact or unknown; import of an editor mission into a spec; replay helpers for markers and attitude; `--json` for every nom command.

### 5. Tests
Results: `test_validator.py` 773 passed. `test_tools.py` 44 passed. `test_framework.py` 107 passed. `pytest -q` 4 passed (21 s). All exit 0.

Five checks that can pass for the wrong reason:
| Sev | Check | Why |
|---|---|---|
| high | `test_framework.py:65` "pattern X compiles and has no graph problem" | `assault_phases` passes while it holds a Fighter1 that is known to eject and tanks on rough ground. "Compiles" is not "works". |
| high | `test_tools.py:242-243` headless | `callable(headless.game_running)` is always true. The cap test covers only a missing mission (120 s), so the chain bug is not covered. |
| medium | `test_framework.py:207` "check() blocks a change that removes Mission Start" | `… or blocking != []` passes on any blocking finding (for example a dangling-count increase), not only `mission-start-objective`. |
| medium | `test_framework.py:279` ROADMAP/unknowns | `id in _road` matches anywhere in ROADMAP. A row deleted from the section 2 table but mentioned in prose still passes. The test and value columns are not compared. |
| medium | session pins (`test_framework.py:243-270`) | They read `results.json` written by `check_session.py`, so they pin the tool's own past output. A wrong replay choice at the time is now frozen as "evidence". Also `test_framework.py:153` (`check()` "only new") tests only `isinstance(list) and ok`. |

### 6. Privacy and hygiene
| Sev | Where | What | Fix |
|---|---|---|---|
| ok | whole tree except `.git` and `.claude` | No username, e-mail, `C:\Users`, `/home/`, Steam ids or API keys. No decompiled C# patterns (`using UnityEngine`, `public class`, `[SerializeField]`). | n/a |
| low | `world/terrain/Terrain1.heightmap.raw.gz` (10.8 MB, tracked) | The largest file; needed by the tools. | Consider Git LFS, or leave as is. |
| low | `test_cases/EVIDENCE_MANIFEST.json` | Lists replays of Workshop missions played for fun (`kind: other`): titles only, no names. | Fine. Consider dropping `other` entries. |
| low | `.pytest_cache/` | Not in `.gitignore` (it ignores itself through its own inner `.gitignore`). | Add it for clarity. |
| low | stale | `candidates` references to the deleted `VERIFICATION_PLAN.md`; `mission_builder.write`; `test_04_ground_vehicles_multi_type` and `test_05_visibility_range_test` (cited by no fact; the index shows 0); `test_cases/session5` has `PLAN.md` instead of `plan.json`. | Remove, or note why each is kept. |

## (c) To-do for the next session

Tools to edit:
1. `headless.py`: compute the cap from `graph.analyze` (chains and endDelay). Test it with a 3×20 s chain fixture.
2. `headless.py`: catch TimeoutExpired, call `wait()` after `kill()`, check that the mission folder exists, never delete old logs (add a timestamp).
3. `headless.py`: record the replay path (diff the Replays folder) and write `test_cases/<session>/headless.json`. Print a keyboard warning.
4. `check_session.py`: use the headless record or the log time window to pick the replay. Add `--replay`. Catch errors per mission.
5. `gamelog.verdict`: exact name match, plus a test.
6. `compile.py`: guard the three crash inputs. Fix the stale double-start warning. Warn on sortie minimum 0, faction ≠ player for player triggers, no player for spot/sortie/dialogue/crash, a unit spawned twice, and a type at an airbase it cannot use. Run the graph in `compile_spec`.
7. `nom.py`: fix the sweep docstring; `show` accepts `kind:id`; friendly JSON errors; `ops move DX DZ`; argument check for `ops height`; `--json` for compile and check.
8. `ops.py`: `set_faction` writes `Faction` on objectives and checks values; `rename` checks name and cross-list duplicates.
9. `graph.py`: remove dead code, sort the timeline by time, flag DestroyUnits targets that are never spawned, add a faction check.
10. `validate_mission.py` / `rules.json`: unknown-field check on objectives and outcomes; refresh the two AI rule descriptions; error rule for fast jets at the three strips.
11. `evidence.py`: hash the headless logs; share the regex and MARKER.
12. Extract `tools/sessionlib.py` from the gen scripts. Add a snapshot test.
13. `index.py`: one doc-id rule; index relations, overlay, tests and CI; fix the ROADMAP purpose text.
14. Remove `mission_builder.write`. Replace the asserts in `build_example.py`.

Other to-dos:
1. Fix `assault_phases` (airbase its Fighter1 can use, flat sites) and the `airbase_defense` escort site.
2. Update GUIDE line 37 and the `DestroyUnits` pitfall in overlay.json, then run `cards.py` and `index.py`.
3. Reword "human player" to "player aircraft" in SKILL, `trigger.reached` and ONBOARDING section 6. Mark SpotUnit headless as not tested.
4. Trim the SKILL "Not known" list to unknowns.json items.
5. Reword ROADMAP section 1.2 rows 9 and 10/11 (four airbases used, relaunch open, SpotUnit two data points).
6. Add the about 12 missing unknowns (section 2 table) to unknowns.json and ROADMAP section 2.
7. Fix the entity tags `objective`, `outcome` and `replay` in facts.json. Add the test.
8. Remove the session ids from `registries/ai-airbase-landings.json`.
9. Update the status of each item in `candidates/game-code-behaviours.md`. Drop the VERIFICATION_PLAN references.
10. Fix the labels in DESIGN.md ("partly seen") and test_framework ("section 3").

## (d) What I could not check
- I did not run the game or `headless.py`, so I cannot confirm process behaviour (Steam relaunch, whether `terminate` truncates replays, keyboard capture).
- I did not compare raw logs or replays in the local archive with the RESULTS files. I spot-checked about 20 of 102 facts against RESULTS and the registries, not all of them.
- I did not audit each of the 33 rule expressions, or `terrain.py` and `grid.py` accuracy.
- I did not run `extract_game_data.py`, `decompile_game.py`, `survey_missions.py` or `promote_loadout_registries.py` (beyond pytest) against the game.
- I did not run CI on Linux.
- I did not check the git history for past leaks; I searched only the working tree.
