# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and matches what was asked as closely as possible.

Work is grouped into phases in rough priority order. `[x]` is done, `[ ]` is open. Nothing open here stops a mission from being built, verified and played today, but Phase 3 lists ways a mission can PASS and still not play as intended.

## Current plan: the bigger items
Ordered so each step builds on the one before: measure first, then the shared analysis, the checks that use it, the request comparison, and the docs last. `[x]` done, `[ ]` open, **needs owner** = waiting on a decision or on play in the game.

1. [x] **Whole-spec workflow.** `new NAME --spec FILE|-`, `build NAME --spec FILE|-` (every problem listed at once), `show` lists group member ids.
2. **Evaluation set, version 0.**
   - [x] One format for an evaluation case's `expect` and a spec's `intent` (`tools/nomlib/intent.py`); `tools/evaluate.py CASE MISSION` scores a mission (no LLM needed).
   - [x] Eight cases in `eval/cases/`: `midnight_hammer` and `night_rescue`, plus `sam_strike`, `defend_airbase`, `convoy_intercept`, `naval_strike`, `timed_waves` and `branch_recover`.
   - [ ] **needs owner**: the two field-test requests were reconstructed from the audit record below. Replace them with the original texts from the field-test records (in the claude.ai project), and add the as-built specs as regression fixtures.
   - [ ] **needs owner**: a runner for the LLM loop in `testPromptGuide.md` (pseudo-user, builder, reviewer, then `evaluate.py`) and a baseline score per model. Decide how it runs (sub-agents in a session or `claude -p`) and what it may cost per run.
   - [ ] Grow to 15-30 cases (escort, CAP, capture, island hopping, night and weather).
3. [x] **Shared analysis**, `tools/nomlib/analysis.py`:
   - weapon profiles from the catalog;
   - unit tracks along routes at top speed from their spawn time;
   - line of sight over the heightmap;
   - air-defence envelopes;
   - a PLAYABILITY section in the verification report, marked as estimates, that never fails a mission.

   [x] **Weapon data from the game's files:** every weapon a vehicle, ship or building carries now has its WeaponInfo range, target altitude and speed limits, line-of-sight need, roles, damage and armour-tier effectiveness (87 entries; 218 mounts gained armour-tier effectiveness and target speed). Extracted with a scratch copy of the archived extractor (UnityPy); no extraction tool is kept in the repository.
4. **Player feasibility.**
   - [x] The count check: guided air-to-ground rounds against the targets the player's `destroyed` objectives need (`all`, `some` and `any` respected). A gun is accepted against light targets. When the player can rearm, it reports the number of sorties instead.
   - [x] A warning for aircraft targets when the player carries no air-to-air missiles.
   - [ ] The armour-aware estimate. Pierce and blast damage are missing for most weapons, so it waits for `unk.weapon-vs-armour` to be measured in the game (**needs owner**, test group below).
5. **Protected units and threats.**
   - [x] Units whose loss means Defeat, within reach of an armed enemy unit or route, with the time.
   - [x] Player waypoints inside enemy air defence with line of sight.
   - [x] The direct line from the player's start to the first waypoint: kilometres inside enemy air defence.
   - [ ] SAM site completeness: waits for `unk.sam-network` (**needs owner**, test group below).
   - [ ] Warning zones far from the unit they describe: needs a link from an event to the unit it warns about (an optional `about: id` on events?). **needs owner** to agree the field.
6. **Shadowed and stale events.**
   - [x] An event that cannot fire before the mission is certain to end (endings a `stop` can cancel are not counted as certain).
   - [x] A small, low `reached` point that a fly-by completes.
   - [ ] Messages that fire after their phase is over. The phase each message describes is not in the data; this could use the same `about` link as step 5.
7. **Routes.**
   - [x] Route points take every `at` form.
   - [x] Per-leg length, steepest grade over 100 m (a warning over 40 %) and arrival time.
   - [x] The placement table shows the distance to the nearest `reached` waypoint.
   - [ ] `auto` `avoid: [ids]` (needs placement after the events are read).
8. [x] **Intent block.** `build` fails on a mismatch unless `intent.waive {"ITEM": "reason"}`. `build --json` returns the build report, verification and intent as one object.
9. [x] **SKILL.md restructure.**
   - A mandatory procedure.
   - Defaults for what a request leaves out, and what is worth asking.
   - A request-to-spec checklist.
   - A worked example with `--spec` and `intent`, kept working by a test.
   - `REFERENCE.md` beside it holds the requirements, pitfalls, substitutes and unknowns.
10. [ ] **Measure.** Run the evaluation loop and record scores in the audit record (after the step 2 runner).

**In-game test results** (one run each, recorded as facts in `library/facts.json`):
- [x] **T1, hidden objectives:** hidden objectives that are started run and fire their outcomes, and stay off the objective list (`obj.hidden-started`). Bookkeeping events are now hidden by default.
- [x] **T5, `reached` range:** counts height (`obj.reachwaypoints-3d`).
- [x] **T2, weapon against armour:** no simple threshold. A gun rated 5 destroyed a tier-6 hangar; seven AGM-1 rated 7 did nothing to a tier-8 bunker (`combat.armour-tier-observed`). `unk.weapon-vs-armour` stays open.
- [x] **T4b, stand-in near an armour route:** the MBT1 pair left its route, ignored a truck with no line of sight, and destroyed one 10 km away that they could see (`ai.vehicle-route-and-sight`). The threat check now needs a line of sight; `unk.vehicle-route-following` is new.
- [x] **Side finding:** the heightmap was about 20 m wrong at one flat-looking spot, and a truck placed there was destroyed at 3 s (`place.heightmap-local-error`).
- [x] **T3, SAM network:**
  - Three runs. StratoLance launchers fire only with an HLT radar truck close by: they fired from 27-36 km with the radar 40 m and 150 m away (skill 0.7 and 1.0), and never with radars 500 m to 3 km away or none (`sam.stratolance-radar-near`, `sam.stratolance-no-launch`).
  - The Boltstrike fires on its own at its 15 km maximum range (`sam.boltstrike-range`).
  - The verifier's new `sites` finding flags a launcher without a radar within 150 m, and the threat check counts only launchers that have one. REFERENCE.md says how to place the radar.
  - Open (`unk.sam-network`): the largest working distance (150-500 m), the MSV radar close by, and why the copy of the game's Tutorial 5 site stayed silent in both runs while the other two fired. `nt_sam_tests_4` shows one site at a time (spawned and removed in 2-minute windows, each with its own AI target): radar at 40, 250 and 400 m, MSV radar at 40 m, the silent site alone, and no radar.
- [ ] The playability checks treat every unit as present at once; they should use spawn and remove times (the graph knows them), for example a StratoLance launcher paired with a radar that exists at another time.
- [ ] The compiler refuses vehicles at or below 15 m on the heightmap, but the game's Tutorial 5 places its SAM site at 13-14 m. Revisit the 15 m limit, which came from vehicles that vanished near a coast.
- [x] **T4a, escorts:** they flew with the player for about 90 s, then flew home to Maris Airport, landed and were removed (`ai.escort-return-land`); a new Fighter1 then appeared there and took off (`ai.airbase-relaunch-maris`; `catalogUse.py can` updated).
- [ ] Playing the original Midnight Hammer and Night Rescue missions: their files are not on this machine.
- [x] **The game's own mission Altercation, one played run, compared with its file:**
  - The InOrder DestroyUnits over five depots and its 4.08 s EndGame behaved as written (`obj.destroy-inorder-end`).
  - All 38 vehicles with hold false and no waypoints advanced on the enemy, and all 26 with hold true stayed (`ai.vehicle-hold-false-advance`). REFERENCE.md no longer says such vehicles stay put, and the threat check now reports them.
  - AI COIN and QuadVTOL1 took off from highway strips (`ai.ground-start-strip`).
  - Vehicles placed 4-7 m below the heightmap were fine (`place.below-heightmap-ok`).
- [x] **The verifier against all 39 of the game's own missions** (extracted from `resources.assets` into the scratchpad, not the repository):
  - 30 pass.
  - 5 use an older JsonVersion and fail as expected.
  - The 2 Free Flight sandboxes fail `never-ends`, as intended (waivable).
  - Carrier Duel failed `nobody-to-fly` because its players spawn on carriers. Fixed: faction carrier-class ships count.
  - Breaking the Atoll fails `graph` on an objective nothing starts and an outcome nothing fires, which the game tolerates. Decided by the owner: it stays a FAIL for generated missions, where dead content is almost always an authoring mistake.


## Audit record
1. **Outside audit (OpenAI Codex, model `gpt-6-astra`, extra-high reasoning, on a disposable copy).** It built missions with the three tools and attacked them with bad input, then stopped early at a usage limit. All of its findings were fixed: a mission named `spec` overwrote its own spec; installing as `meta` overwrote the mission with its metadata; a lone Unicode escape truncated `spec.json`; the verifier passed a ring of events that wait for each other and a timer stopped before it could fire; `new --pattern` ignored `--map` and `--faction`; a misspelt field inside an action object (`end.dealy`) passed silently. A full Codex report is still wanted when its quota allows.
2. **Second audit (adversarial, by the maintainer).** Every documented command was run; every catalog unit's `use` fragment was compiled; every component example and pattern was compiled and verified; bad input was fed to all three tools; the tree was scanned for usernames and home paths (none). This is now the regression suite (Phase 2).
3. **Field test: "Midnight Hammer" (October 2026).** A simulated player (Haiku) researched Operation Midnight Hammer and wrote a casual request: a Darkreach strike package with decoy fighters, a jammer, a cruise-missile opener, two hardened sites and a city complex, a tanker meet, interceptor waves and a debrief. A Sonnet agent built it with the tools alone, and an Opus reviewer checked the request, the agent's log and the output. The mission built with **PASS and 0 warnings but was most likely not winnable**: 5 penetrator bombs against 12 armour-tier 6-8 buildings, all required; 6 buildings of one site on the seabed; that site 600 m from a native airbase; escorts and interceptors that per the library's own facts fly home and land; and an untested player airframe reported as "nothing relies on unknowns". The tanker and the submarine volley were faked (a waypoint, a timed removal), honestly. Its findings are in Phases 3 and 4, marked *(MH)*. This request should become the first case of the evaluation set.
4. **Field test: "Night Rescue" (October 2026).** Same three-agent process. The simulated player was a novice who researched the game and its community missions, then asked, in casual words with misremembered unit names, for a night helicopter rescue: a downed Boscali pilot "in the mountains north of the big lake", SAM sites along the valleys, Primeva armour closing in on the crash site, a jeep or two, an Ibis or Tarantula that has to land off-pad or hover, fuel pressure, rain. The agent interpreted the vague parts sensibly (Ibis; Stratolance sites for "ifrit or stratolance"; a truck as the pilot) and its handover was honest about untested mechanics. The mission built with **PASS and 0 warnings but would not play as described**: the pilot stand-in sat on two armed enemy routes and could die before the player arrived; `auto` silently moved a SAM radar 3.9 km onto the pickup point; the "mountain" crash site was low ground at 81 m; the pickup was a 250 m proximity check that a fly-by satisfies; the armour's approach was timed messages; one radar warning fired 7.9 km from its radar; 17 of 18 objectives were visible. Findings are marked *(NR)*; this request is the second evaluation case.

## Phase 1: Slim the repository
Remove what the agent and the user do not need, so the agent reads less and nothing points at missing files.

- [x] Delete `archive/`; drop the `evidence` paths that pointed into it; remove the dead catalog-building code; trim `tools/paths.py`; `install --force` backs up to `~/Documents/NuclearOption-Reference-backup/` and says so.
- [x] Make `tools/validate_mission.py` a library only; remove unused imports and variables; pyflakes in CI.
- [x] Python 3.10 or later is required (CI runs 3.10 and 3.13). A 3.12-only f-string in `compile.py` was found by CI and fixed; the docs said 3.9.
- [ ] Rewrite wording left over from the research setting: `library/unknowns.json`, `library/facts.json` and component pitfalls cite "session N", "headless runs" and replay details (`unk.headless-primeva`, `unk.player-triggers-headless`). State what was observed in plain terms; this text reaches the agent through `catalogUse.py use`.
- [ ] Fold `tools/mission_builder.py` into `nomlib/` and drop its unused helpers.
- [ ] Review the remaining files for anything the agent never uses (for example unused `library/entities/` cards, unused registry fields) and remove or merge it.

## Phase 2: Testing foundation
Every later change should be measured, not guessed.

- [x] **Regression suite (pytest, `tests/`)** run with pyflakes in CI on every pull request (Python 3.10 and 3.13): every pattern; every catalog unit's and weapon mount's `use` fragment; the documented commands; the SKILL.md worked example through export; export destinations and fallbacks; install refusals and `--force` backup; bad input; `after` cycles; `ops rename`; closed output pipes. `work/`, `exportedMissions/` and the game folder are redirected to a temporary directory (`NO_WORK`, `NO_OUT`, `NO_GAME_DATA`, `NO_BACKUP`).
- [ ] Extend the suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, corrupt `spec.json`, the verifier's graph findings, and a test per Phase 3 check as it lands.
- [ ] **Evaluation set for the agent.** 15-30 plain-English requests from simple to complex (strike, escort, defend, naval, timed waves, branching), each with what a correct mission must contain: units and counts per side, required triggers and actions, how it ends, a time window, and that the player can complete it. Start with the Midnight Hammer and Night Rescue requests. Automate the field-test loop described in `testPromptGuide.md` (pseudo-user → builder → reviewer; the session logs now record the builder from the user's first message) and record a baseline score per model. Run it on demand, since it needs an LLM.
- [ ] **Play the field-test missions in the game.** Every field-test finding about play (unwinnable objectives, escorts flying home, underwater buildings, the pilot stand-in being killed) is a prediction from the library's facts; none was played. Play both missions once, record what actually happens as facts or unknowns, and use the result to check the reviewer's judgement before relying on the evaluation scores.

## Phase 3: Make PASS mean playable
The verifier proves a mission loads and its event graph is sound. Both field tests showed it can still pass a mission the player cannot win or that is broken on the map. These checks close the gaps the tools can see.

- [x] **Player feasibility check** *(MH)*. Count check done (plan step 4); the armour estimate waits for T2. Was: For each `destroyed` objective the player must complete, compare the player's ordnance (rounds and weapon type from the loadout) with the number and armour tier of the targets, and warn when it cannot add up (5 bombs, 12 hardened buildings, `order: all`); suggest `order: "some"` or fewer targets. Add an unknown for weapon damage against armour tier: there is no fact on what kills what.
- [ ] **Placement correctness** *(MH, NR)*.
  - [x] Every member is placed through the same terrain checks; a building or container over water is an error (scenery a warning), one at the water's edge a warning; a `cluster` placed with `auto` gets a site where every member is on land.
  - [x] `auto` keeps 1,000 m from airbases other than the one named as `near` (`airbase_clear`), records every move, warns on a move over 1 km and refuses one over `max_move`; `spacing` (default 600), `relief` (default 6 m) and `prefer: high | low` are parameters; a misspelt `auto` field is an error.
  - [x] `build` prints a placement table: each unit's final x/z, grid, ground height, relief and the objectives naming it.
  - [ ] Keep `auto` sites clear of objective units (an `avoid` option); needs the events before the units are placed.
  - [x] Check routes, not only their points *(NR)*: done (plan step 7). Was: today each point is checked for height above 15 m only (`compile.py`), and 53-65 % grades with 400 m climbs pass. Check each leg's slope, print its length and travel time at the unit's speed, and accept the same position forms in routes as in `at` (`{unit}`, grid, `auto`).
  - [x] Distances in the placement table from each unit to the nearest `reached` waypoint.
- [x] **Report the unknowns a mission touches** *(MH)*. `build` prints RELIES ON: every component that is not verified (once, with where it is used), a player air start outside Fighter1/CAS1/AttackHelo1 (`unk.player-aircraft-types`) and hidden started objectives; the keep-alive note prints once per faction. Was: Add a verification section listing every `not tested` mechanic and every `unk.*` the mission depends on (for example a player air start in a type other than Fighter1, CAS1 or AttackHelo1, which `shell/player.json` currently marks as verified). Show each note once and only where it applies (the Fighter1 keep-alive note printed four times, for a faction that had an airbase).
- [x] **Protected units and threats** *(NR)*. Done for Defeat targets and player waypoints (plan step 5). Was: When losing a unit means Defeat (or failing an objective), warn if an armed enemy route passes within its weapons' or sight range, and say when (the pilot stand-in sat on two armed Primeva routes, reached 300-550 s in). Likewise warn when a waypoint the player must reach lies inside an enemy SAM's range with line of sight.
- [ ] **Shadowed and stale events** *(NR)*. Partly done (plan step 6). Was: Flag an event that can only fire in a window another event closes (a recovery deadline that needs pickup before 800 s) and messages that still fire after the phase they describe is over ("Now or never" after the pickup).
- [x] **An empty mission passes.** Now the `playable` check fails no units, nobody to fly and never ends; `--waive CODE` on `build`, `install` and `verification.py` accepts one. Was: A mission with no units, no player aircraft and no ending verifies as PASS (with advisories). "Nobody to fly" and "never ends" should fail unless waived.
- [ ] **Hidden events** (`"hidden": true` on an event is done and reported under RELIES ON; defaulting it on for bookkeeping timers waits for one run showing a hidden, started objective still completes and fires its outcomes) *(MH, NR: 17 of 18 objectives were visible, including "Out of fuel" and three radar-warning zones that would draw the player into the SAMs)*. Add `"hidden": true` to events, defaulting to on for pure timers and bookkeeping (`seconds`, `events_done` with no message), so "Mission too long" and "Volley impact two" do not show up as objectives.
- [ ] Mark the existing static-analysis limits clearly in the report: a mission that depends on the player flying somewhere is "conditional"; a timer stopped by a conditional stopper is not flagged; `faction`, `settings` and `player.aircraft` contents are checked by the schema only; `warning` rules never fail (`--strict` does); faction names other than Boscali and Primeva report as "Other".

## Phase 4: Agent understanding and accuracy
Make the agent understand the world and the request, follow the procedure every time, and still build what the user actually described.

- [ ] **Map understanding (discuss the design first).** The agent cannot see the map: the only names it can look up are airbases, `where` answers one point at a time, and the field-test agent wrote its own (wrong) heightmap script and put a site near open water *(MH)*.
  - What the heightmaps show: Heartland is one connected landmass of about 4,300 km² (four lobes around an inland sea, plus two small islands off the west coast); only about 12 % of its land is flat (< 3°). Ignus is about 97 % water: 19 islands over 0.5 km² and about 150 islets. Splitting Heartland by landmass says nothing useful; it needs regions (lobes, mountain massifs, the inland sea and its channels).
  - Open questions for the owner: does the game itself name regions, towns or features (map labels, the editor), or must names be invented once? Are roads, towns and bridges wanted (they are not in the heightmaps and need another source)? Should the agent also get a map picture, or text only so it works with any model?
  - Name the features a player uses to describe a place: the central lake or inland sea, mountain ranges, valleys, high ground. The rescue agent wrote five heightmap scripts and still called 81 m lake-shore ground "the mountains" *(NR)*.
  - Derive regions from the heightmaps (islands, lobes and peninsulas, water bodies and straits, mountain areas, flat zones) with boundary, centre, area, height range and grid cells; name them once by hand (a per-map gazetteer).
  - A text overview per map for the agent: map size (Heartland ±41 km of terrain, Ignus ±82 km; neither is in SKILL.md today), regions, airbases with coordinates, and a small ASCII map.
  - Positions by place (`{"place": "...", "auto": "land"}`) and area queries: "N flat sites spaced D apart near X", "open water between X and Y", "a route from X to Y".
- [x] **Check the result against the request.** The `intent` block (plan step 8). Was: Add an `intent` block to the spec, written from the request before any units: units per side and kind, required events, triggers and actions, expected ending(s), time window, "the player can complete every objective", which objectives the player sees. `build` compares the metrics with it and fails on a mismatch unless waived.
- [ ] **Substitutes for what the game lacks** *(MH)*. The table is in `REFERENCE.md`; `find` answering with substitutes is still open. Was: A concept table the agent can search: submarine or cruise-missile strike → ships that fire them (Destroyer1 "vertically launched cruise missiles"; firing untested) or a timed removal; aerial tanker → aircraft `fuel` below 1 plus a refuel stop at an airbase or a refuelling ship; decoys, SEAD, escort, CAP → not scriptable (AI aircraft take no orders). rescue or pickup → a small, low `reached` point plus `sortie` *(NR)*; pilot, beacon, infantry → a vehicle stand-in (the mission format's `pilots[]` list exists but is untested and only `search` finds it); jeep → the LCV recon trucks; rain and night → `settings.environment`; fuel pressure → aircraft `fuel` below 1. `find submarine`, `find jeep`, `find pilot` and `find lake` should answer with these instead of "no match", and fall back to the description search (`search`) when nothing matches; `find` should also index the weapons units carry, not only mounts.
- [ ] **Correct and complete the docs the agent relies on** *(MH)*.
  - Settings and the `environment` action name the same things differently (`weatherIntensity`/`timeOfDay` against `weather`/`time_of_day`), and `use settings` lists no environment keys *(NR)*. Use one vocabulary, and list the keys with their ranges and what "rain" or "night" mean.
  - Air defence has no facts behind it *(NR)*: the catalog says launchers need nearby radar and a fire-control truck, but nothing in `library/` says what a working SAM site needs. Add `unk.sam-network` and a `sam_site` group example (launchers, radar, fire control, spacing).
  - Letting the player choose their aircraft (no air start; spawn at a faction airbase) is undocumented *(NR)*, as are the rank and funds it needs. The agent picked one helicopter because "only one player aircraft is possible".
  - Helicopter air starts: the default start speed is 200 m/s and only 150-250 m/s fixed-wing starts were seen; say what to use for a helicopter *(NR)*.
  - [x] The `unit.aircraft` pitfall no longer says AI aircraft "fly straight"; it agrees with `ai.eject` and `ai.native-landing`.
  - [x] SKILL.md and `guide` say event unit lists accept a group id. Still open: `show` listing member ids.
  - [x] SKILL.md documents `{unit: "Player", range, bearing}` with an escort example. Still open: offsets relative to a heading (`ahead`, `right`).
  - Document whether a `reached` point's range is 3D and how `alt` is used. It now decides whether a small, low `reached` point can stand in for "land or hover here" *(NR)*.
  - `list airbases` should show coordinates, grid and which aircraft can use each (the agent ran `use` seven times); `can ... can_ai_launch` should cite fact `ai.airbase-relaunch`.
- [x] **Whole-spec workflow.** `new NAME --spec FILE|-` and `build NAME --spec FILE|-` (lists every problem; `show` lists group member ids). Was: Let the agent write one `spec.json` and build it (`missionEngine.py new NAME --spec FILE` or `build FILE`), instead of many `add` calls with JSON in shell quotes. Keep `add`/`set`/`remove` for small fixes. This also removes most shell-quoting trouble on PowerShell and cmd.
- [x] **Restructure `SKILL.md`.** Plan step 9. Was: A short mandatory procedure (request → intent → plan → spec → build → compare with the request, including feasibility and unknowns → hand over) and a reference file of hard requirements and pitfalls. Add a request-to-spec checklist, defaults for what the request leaves out (map, player aircraft, start, enemy strength, time limit, ending), which missing details are worth one question, and a complete worked example from description to spec. The field-test agents skipped the "compare the metrics with the request" step and missed a listed unknown *(MH)*, and skipped SKILL.md's advice to install a short test mission for the unknown mechanics the whole mission depended on (helicopter air start, `sortie` in a helicopter) *(NR)*.
- [ ] **Reject invalid edits (discuss first).** `add` and `set` save an entry that does not compile. Refusing it outright breaks step-by-step building (an event added before its unit is "not yet", not wrong), and the compiler stops at the first failing stage, so other problems come and go. A safe version refuses only problems local to the new entry (unknown fields, wrong types, unknown type keys).
- [ ] **Output fit for agents.** `build --json` done; `new`/`add`/`set` still print text only. Was: Short, stable output with a `--json` mode wherever it is missing.
- [x] No traceback when output is piped into `head`; `add` saves before it reports; `ops` suggests `vehicles` for `vehicle`.

## Usability
- [x] **Session logs.** `logs/<mission>/<run>/` holds `conversation.md` (the user's messages and the agent's visible replies, questions, answers and final message, written with `missionEngine.py log`) and `tool_calls.md` (every tool run with its `--why` reason, exit code and output excerpt, written by the tools). Runs are kept apart, never overwritten, and listed in `logs/<mission>/index.md`; SKILL.md asks for `--why` on every command. A local export carries the logs; the game's folder never does. About 2 % extra tokens for the agent. `NO_LOG=1` turns it off.
- [x] **Field-test guide.** `testPromptGuide.md`: how to run a test with a pseudo-user, a builder and a reviewer, with the prompts, an optional question round and how to file the findings.
- [x] **Session-log follow-ups.**
  - Parallel sessions: `--run NAME` on any command (or `NO_RUN`) pins a session to its own run; the shared pointer is only the fallback.
  - A `log user` that follows a `log final` starts a new run; `log start` still does.
  - Each `build` and `export` records the verification status and the built mission's SHA-256 in `tool_calls.md`, `run.jsonl` and `index.md`.
  - Exports: `--logs all|latest|none` (`--no-logs`), and the export message warns that the logs hold the conversation.
  - Housekeeping: `missionEngine.py logs [NAME]` lists runs with stats; `--keep N` or `--older-than DAYS` with `--yes` prunes them, never the current run.
  - `run.jsonl` beside the Markdown for scoring; `logs --json` reports tool calls, failures, `--why` coverage, whether the request and the final message were logged, and the last build.
  - `--why` and `--run` are in every tool's `--help`; recorded commands use Windows quoting on Windows.
- [ ] Use the session-log stats in the evaluation set's score (Phase 2): `--why` coverage, failed calls, request and final logged, a passing build.
- [x] **Export.** `missionEngine.py install NAME` (alias `export`) writes the game's Missions folder and `exportedMissions/NAME/` by default; `--export game` or `--export local` picks one; without the game it says so and writes `exportedMissions/` only.
- [x] **`use` output works as printed**: event-content things print the `allowEventContent` step; disabled mounts say "do not use"; `guide` examples use neutral ids, and the fleet example works on both maps.
- [x] Patterns are map-specific: `new --pattern P --map M` now refuses when the pattern does not build on M and names the pattern's map. Was: `naval_transit` fails on Heartland (`--map Terrain1`): not open water, and an airbase Heartland does not have. Say which map each pattern needs, or refuse `--map` for a pattern that cannot move.
- [ ] **`ops` on a built mission** edits the built file only; the next `build` discards the edit (it says so). Editing a built mission back into its spec, or importing an editor-saved mission into a spec, is not supported.
- [ ] **No `undo`** for `add`/`set`/`remove`; `spec.json` is plain JSON and can be kept in git.

## Data
- `catalog/catalog.json` values ending `-UNV` are not supported by the game's files; 7 `UNK` remain (the UFO placeholders).
- Vehicle, ship and building weapon lists come from the prefabs (`stats.weapons`); the wiki's unit class and weapon type remain the source for those two fields.
- 37 behaviours are listed as unknown in `library/unknowns.json`. Nothing there or in `library/facts.json` covers weapon damage against armour tier yet (see Phase 3).
