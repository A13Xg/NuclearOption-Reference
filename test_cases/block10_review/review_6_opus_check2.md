# Review 6 - Opus check 2 (cold-start consumer, false positives, roadmap audit, hygiene)

Reviewer: independent Opus, second consultation. Repo state: uncommitted working tree of 2026-10-08. I did not modify any repo or game file (all builds went to `tmp\r6\missions` with `install(..., game=False)`). Note: during my run another process added `test_cases/block10_review/review_7_opus_tools_before.md` (not mine, not read). Scratch: `tmp\r6\` (`coldstart.py`, `sweep.py`, `sweep.json`, `survey_ws.json`, `survey.json`).

Baseline checks: `python tools/test_validator.py` = 668 checks passed. Validator over the 17 human-authored v6 Workshop missions: 0 schema errors, 1 error-level rule failure (see FP table), 2,000+ warnings.

---

## Ranked findings

### High

**H1. The validator certifies unverified generalisations as clean (airbases).**
`airbase_entry_factions` counts any native airbase of a map in `entries_tested_on` (Terrain1) as a place for AI to land and the player to spawn. Only Maris Airport was run for AI landing (test_24, empty loadouts) and for buying/spawning (block08, one run; North Boscali was only seen to change owner in the log). Highway strips, Agrapol, Sandrift and the others were never run.
Repro: blank mission, `airbase_entry("K92 Highway Strip","Boscali")`, AI `Darkreach` with empty loadout → `ok=True clean=True`. My cold-start (e) (Agrapol owned by Primeva, no player aircraft) → clean.
The same applies to armed AI aircraft: every landing run used empty loadouts and the armed example_units rerun ended at 171 s before any landing, yet armed Fighter1 + Maris → clean (cold-start a, `examples/heartland-units.json`).
Fix: make `entries_tested_on` per airbase (`{"Terrain1": ["Maris Airport"]}`). Other airbases and armed AI aircraft should get an `unverified` note, not a clean result. In GUIDE §1, change "A player on a faction that owns an airbase can buy..." to "...owns Maris Airport (one run)...".

**H2. Schema shapes come from AI-written missions, and the documented survey mixes them into the "editor corpus".**
`tools/survey_missions.py` with no path reads the Workshop folder and the game's `Missions` folder. That folder holds this repo's own generated tests (test_11-25, example_units) and `ReferenceMaterial` (about 40 AI-written MH*/Operation_*/"Codex Assault" files). The documented `--exclude "_(claude|codex|google)"` does not drop those, so it reads 91 missions instead of 17.
Diffing the two surveys gives 24 field paths that exist only in the non-human set. Among them are `objectives[CrashAircraft].livesPerPlayer/extraLives/includeDestroy/includeEject`, which are in `schema/mission.schema.json` (lines ~970-985). Those fields appear in no human Workshop mission (v2-v6), no test_case and no `candidates/` file: their only source is AI-written missions, which ROADMAP says "are not evidence of anything".
Fix: make the default path Workshop-only, or always exclude `ReferenceMaterial` and repo-generated folders. Move the CrashAircraft field set to `candidates/objective-outcome-types.json` unless the decompile confirms it (then cite that). Re-run the "required" justification on the 17-file set (done below: every schema `required` field is present in 100% of the human corpus).

**H3. The [x] SpawnUnit fact rests on a run whose mission file and result are not in its evidence folder.**
ROADMAP A6 [x] and GUIDE §8 cite "test_03 replay". The test_03 folder holds the later `7780b0c` version: vehicle type `Spearhead`, which is invalid (validator error, and a schema error for missing `holdPosition`). The replay was of the `32fc847` Truck2-FT version. The 11.2 s / 12.4 s times are recorded only in `block10_review/review_5_opus_check1.md`, and test_03 has no RESULTS file. The SpawnUnit fired after the target was *removed* at 11.2 s (not destroyed by the player), so the evidence also shows, unstated, that removal completes `DestroyUnits`.
Fix: add `test_03.../RESULTS.md` with the replay name, the commit that ran (`git show 32fc847:...`) and the times. Restore or add the run version of the json, and put a banner on the current one.

### Medium

**M1. `player-can-spawn` is wrong on 9 of 17 human Workshop missions (all published and playable), and misses one real case.**
Causes:
- 7 of the 9: the joinable faction owns carriers or destroyers. The player spawning at a ship is never counted, and is untested here.
- Total Escalation and Primevan Shield also give airbases at Mission Start through `ModifyAirbase`.
- Dogfight Practice uses an author-made "Air Spawn" airbase (`IsOverride:false`, no runways or VLPs, Center at 2037 m). The rule requires runways or VLPs.
- Naval Skirmish: Ignus entries are not counted.
- Convoy Run: unexplained.

The rule also misses a real case: a player aircraft on a `preventJoin:true` faction is clean.
Fix: count joinable-faction ships of `airbase-ships.json` types, `IsOverride:false` entries with any shape, and Mission-Start `ModifyAirbase` faction overrides as "possible spawn (unverified)". Require the player aircraft's faction to be joinable. Add a roadmap item: player buy/spawn at a carrier and at an air-spawn airbase.

**M2. The editor *writes* `waypoints: []`; GUIDE §4 and ROADMAP B say it omits the field.**
Corpus counts:
- Vehicles: 5075 with `[]`, 1246 non-empty, 170 omitted.
- Ships: 160 `[]`, 316 non-empty, 7 omitted.
- All omissions are in one mission ([SiB] Naval Skirmish Redux).

`mission_builder.vehicle_unit` writes `[]`, so the tool is right and the guide is wrong. Fix the sentences: "writes an empty list for a unit without orders (one Workshop mission omits it)".

**M3. Heightmap placement rules are mostly noise on real missions, and one recommends an untested placement.**
- `vehicles-clear-of-terrain` fires on 4164 of 6491 human-placed vehicles (64%, 17/17 missions).
- `vehicles-clear-of-coast` fires on 1086.
- `containers-clear-of-terrain` fires on 131 of 141 containers (93%). It also tells users to place containers at heightmap +30 m, which GUIDE §6 and VERIFICATION_PLAN V6 say has not been tested.
- The four vehicle rules overlap (`not-over-water` (>7) is a subset of `clear-of-coast` (>15); `not-buried` is a subset of `clear-of-terrain`), so one vehicle collects up to 4 warnings.

Fix: merge the four vehicle rules into one placement warning with tiers. Change the container rule to "below the heightmap by more than 10 m" (or drop the margin) until V6 runs.

**M4. `ai-aircraft-need-friendly-airbase` ignores the keep-alive it documents, and GUIDE omits that unarmed aircraft still ejected.**
In test_25a, the run that verified the ReachWaypoints keep-alive, the rule flags all 5 aircraft. That is correct for the 2 unarmed ones (they died at 24.7 and 25.9 s) and wrong for the 3 armed ones. It also flags 13 AI in Dogfight Practice, whose AI are driven by ReachWaypoints chains. GUIDE §4 / ROADMAP A6 never say that the empty-loadout aircraft died even with the objective active.
Fix:
- Exempt an AI aircraft with a non-empty loadout whose faction has a ReachWaypoints/DestroyUnits/CaptureAirbase objective started from Mission Start; give it an `unverified` note.
- Add to GUIDE §4: "the two unarmed aircraft in the same run ejected at 25-26 s".

**M5. Dangling references are not checked, though GUIDE §0/§7 says the validator "checks everything below".**
`StartObjective.objectivesToStart`, `StopOrCompleteObjective`, `SpawnUnit.UnitsToSpawn`, `RemoveUnit`, `DestroyUnits.targetUnits`, `ModifyAirbase.airbase` and `CaptureAirbase.targetAirbases` are unchecked: all naming non-existent targets → `clean=True`.
Fix: add warning rules, add these defects to V3, and soften "checks everything below".

**M6. A cold-start agent cannot place things relative to airbases.**
`registries/airbases.json` has names only. The verified centres (Maris 13045/136/19568, North Boscali −18632/139/32049, block08) and the test geometry ("8 km east of Maris") are only in evidence, in `tools/terrain.py`'s self-test and in `tools/gen_grid_calibration.py`. That file also lists unverified names ("Port Kellion Airbase", "Maris Airbase" at 7767/6834).
Fix: add a `center` field for each native airbase (from the game data or log; mark it in the registry description as the airbase centre, not a runway).

**M7. GUIDE has no objective/outcome template, and the semantics seen in test_25a are not stated.**
To build cold-start (d) I had to open `test_25a.json`. In 25a, `completeOnEnterRange:false` completed when the player *left* the range. That is in RESULTS and FINDINGS but not in GUIDE. Fix: put the exact 25a objective/outcome block in GUIDE §8 (or in `examples/`), and say how it completed.

**M8. GUIDE contradicts itself about what was run.**
§4 says "only None, ReachWaypoints and StartObjective have been run", but §8 and ROADMAP A6 rely on a SpawnUnit run, and that run also completed a DestroyUnits. README "What is not covered" lists only Mission Start and Reach Waypoints. Fix: align all three: SpawnUnit timing seen once, and DestroyUnits completed when its target was removed (once).

**M9. The game version and run environment are not recorded in product files.**
"0.34.1" appears only in `candidates/` and evidence. Steam buildid 24724372 and the BuildHash 3413400940 in Player.log are not in the repo. Every run had BepInEx + NOBlackBox 0.3.8.5 loaded (Player.log), and nothing says so. ROADMAP D8 ("re-run after each game update") has no baseline to compare against. Fix: add a line to README: verified on 0.34.1, build id, recorder plugin loaded.

**M10. ROADMAP D8 references `tools/archive_evidence.py`, which does not exist.** (OPUS_REVIEWS H4 promises it in the tools pass.)

### Low
- **L1. ROADMAP wording against evidence:**
  - A4 "Ships survive 100 m or more offshore, are lost at 30 m". Evidence: 23/24 survived at 100 m+; at 30 m, 4 of 10 were destroyed and 1 beached.
  - A3 "221 mounts..." and A6 "mechanism read from the code" sit under [x] = "verified in the game", but they come from game data or code.
  - A1 names the unread stop "10x", which is an inference; GUIDE correctly says the value is unread.
  - A5 "the game evidently loads them": Workshop files can predate 0.34.1. Operation Endgame carries `LightTruck1x2`, which is not a 0.34.1 mount.
- **L2. Status and evidence tags in product files:**
  - GUIDE §8 "In test_03 ...".
  - `registries/airbases.json` has `entries_tested_on`, a status field inside a registry.
  - rules.json descriptions carry tallies "(5 of 5)", "(2 of 2)".
  - GUIDE carries "10 of 13", "5 of 8", "(one run)".

  The previous review (M6) added run counts on purpose, so the standing rule ("no evidence/status tags, no tallies") and that decision conflict; decide which wins. At minimum, move test ids out of GUIDE and rename `entries_tested_on` to a neutral `ownership_entries_supported`.
- **L3. Hygiene:**
  - `test_cases/block10_review/review_4_recheck.md:3` contains `C:\Users\<user>\...` (the username).
  - `Legacy/NuclearOptionNotes.md` (untracked, would be committed) is an AI deep-research report with `citeturn…` artefacts, Wiki-derived tables (third-party, licence unknown) and 0.34.2 claims.
  - `status.txt` (a process file) sits at the root and is planned to be committed as DONE.txt.
  - `test_cases/block04_loadouts/BULK_RESULTS.md:25` is stale ("not in registries/weapon-mounts.json"; the registry now holds all 221).
  - The 10.5 MB third-party heightmap: confirm the pack's licence allows redistribution, not just "community use".

  No secrets, no email, no decompiled source (no code blocks; method names only), and no Workshop mission names, IDs or contents in committed files.
- **L4. Precaution gaps (false negatives) the evidence motivates:**
  - Player aircraft at y −500 → clean.
  - Vehicle 1900 m above ground → clean (tested only to 163 m).
  - Building at y 5000 → clean.
  - GUIDE gives no building offset: the heightmap reads a median 2 m below native buildings (terrain.json), so buildings placed at heightmap height sit about 2 m low.
- **L5. `mission_builder`:**
  - `new_mission` silently sets `AIAircraftLimit` 16. Its effect is untested, and test_22b with limit 0 still spawned the placed AI.
  - `vehicle_unit` skill 0.5 vs the editor default 0.7.
  - `install()` copies into the live game folder by default (documented, but a cold-start agent will do it unknowingly).
- **L6.** GUIDE and the rules distinguish fixed-wing, helicopter and VTOL, but `registries/aircraft.json` has no class field.

---

## Cold-start results (only GUIDE, README, repo; `tmp\r6\coldstart.py`)

| # | Mission | Built? | Validator | Where the guide/tools failed me | Could not do at all |
|---|---|---|---|---|---|
| a | Heartland patrol: player Fighter1 + AI Fighter1 (armed) + Multirole1 (empty), Maris owned by Boscali | yes | clean | Maris coordinates are not in any product file (I took them from the `terrain.py` self-test). Armed-AI landing is unverified but reported clean (H1). GUIDE does not say how long the AI lasts before landing and despawn (144-349 s at 8 km). | A patrol. AI aircraft have no verified orders: with an airbase they fly home, land and are removed; with a ReachWaypoints objective they circle until a player completes it. The recipe "objective for an unjoinable AI faction, never completes" is V5, unverified, and the validator would still warn (M4). |
| b | Ground defence: 4 Boscali vehicles, 2 buildings, 2 Primeva MBTs | yes | clean | I first guessed `SAM1`/`AAGun1`/`Hangar1`; the registry has no role or class field. GUIDE gives no building y offset (L4). | Make the attackers move or attack (vehicle `waypoints`/`holdPosition` effect untested). |
| c | Naval, Terrain_naval: player Fighter1, FleetCarrier1, Destroyer1 (Boscali), Corvette1 (Primeva) | yes | 2 warnings (`destroyer-in-water`, `ships-clear-of-land`), both correct: my 400 m clear-water search put the escort 1.5 km away near land | None beyond that; the warnings were actionable. | Player spawning on the carrier (untested); Ignus airbase ownership (unverified); ship movement/sea lanes. |
| d | Mission Start → WP1 (ReachWaypoints) → WP2 + SpawnUnit Primeva Fighter1 | yes | ok, 2 warnings on the reinforcement (correct: it will eject about 19 s after spawning) | No template in GUIDE (M7). `completeOnEnterRange` semantics missing. Typos in `objectivesToStart`/`UnitsToSpawn` would pass (M5). | Keeping a spawned enemy aircraft alive without giving its faction an airbase or ship (no verified objective route for the AI faction). |
| e | No player aircraft; Primeva owns Agrapol; Boscali unjoinable | yes | clean | Clean although only Maris was run for buying (H1). | A verified buy/spawn anywhere but Maris. On Ignus (City Airport) the validator correctly reports `unverified` plus `player-can-spawn`. |

Also: the builder writes `waypoints: []`, which matches the editor corpus and contradicts GUIDE (M2).

---

## Rule false-positive table (human Workshop v6 = 17 missions; units = offenders)

| Rule | Level | Files / units hit | Classification | Suggested change |
|---|---|---|---|---|
| loadout-key-known | error | 1 / 2 (Endgame: `LightTruck1x2`, not a 0.34.1 mount) | correct (stale key from an older game version) | keep |
| loadout-length-matches-stations | warning | 14 / 47 | unknowable (V1); the editor loads them | keep warning |
| loadout-key-in-station-options | warning | 7 / 19 | unknowable (V1) | keep |
| vehicles-not-buried | warning | 13 / 326 | mostly FP (bridges, piers, decks; the one Workshop replay read showed 10/10 flagged vehicles stayed) | merge (M3) |
| vehicles-not-over-water | warning | 13 / 451 | mostly FP; subset of clear-of-coast | merge (M3) |
| vehicles-clear-of-terrain | warning | 17 / 4164 of 6491 (64%) | FP by construction (the editor places on true ground, about 2-3 m above the heightmap) | merge; advice in GUIDE only |
| vehicles-clear-of-coast | warning | 14 / 1086 | mostly FP | merge |
| containers-clear-of-terrain | warning | 10 / 131 of 141 (93%) | FP, and its advice is untested | reword until V6 (M3) |
| ships-clear-of-land | warning | 5 / 16 | unknowable (docks) | keep |
| destroyer-in-water | warning | 2 / 2 | unknowable | keep |
| ai-aircraft-need-friendly-airbase | warning | 3 / 18 (13 = Dogfight Practice) | likely FP for objective-driven AI; unknowable | add the objective exemption (M4) |
| ai-aircraft-landing-not-observed | warning | 14 / 160 | unknowable by design | keep (consider an info level) |
| player-can-spawn | warning | 9 / 9 files | 8 FP (ships, ModifyAirbase, air-spawn airbase, Ignus entry), 1 unknowable | fix (M1) |

The repo's own test_cases (v6): every error is an intentional probe and correct:
- test_14: misspelt keys, logged.
- test_16a/16b/17: disabled and event mounts, refused in the log.
- test_11/12: UFO and disabled types.
- test_03/05/06: display names used as keys, and these units did not spawn.

The warnings are correct (they are the eject/no-landing controls), except `ai-aircraft-need-friendly-airbase` on test_25a's 3 armed aircraft, which is a false positive (M4). The `player-can-spawn` warning on the 14 editor saves without aircraft is correct (22d).

Schema `required` vs the human corpus: every required field of aircraft, vehicles, ships, containers, buildings, scenery, missiles and airbases is present in 100% of the 17 human v6 missions (for example 553/553 aircraft carry the capture fields and savedLoadout; 6491/6491 vehicles carry holdPosition and skill). Every required field is justified as "the editor always writes it". A missing required field still makes `ok=false` (an error), although omitting most of them was never tried in the game (only vehicle capture fields), which is warning-level evidence under the standing rule. The fix is either V7, or demoting the "editor-always-writes" required fields to a warning tier.

---

## ROADMAP audit

**[x] items (evidence found / wording):**

| Item | Evidence | Verdict |
|---|---|---|
| A1 blank structure, defaults, labels, limits | block01_* RESULTS | supported |
| A1 out-of-range kept; 18b reversed thresholds; 18a | block01_confirm, block07 RESULTS §18a/b | supported |
| A2 axes, grid, default MapKey | test_07-10 RESULTS | supported |
| A2 heightmap accuracy | block05_terrain, terrain.json | supported |
| A3 registry key counts | block03 IDENTITY / COMPARISON (game has 46 vehicles, 9 containers; registry 44/8 after removing disabled/unspawnable) | supported |
| A3 wrong-category abort | IDENTITY_RESULTS l.8-9 (NullReference in SpawnContainer) | supported (container only) |
| A3 buildings at exact y, 180/180 | block07 test_19 | supported |
| A3 221 mounts / 196 on station | game data (source 3) | true, but not "verified in the game": relabel (L1) |
| A4 vehicles fall/vanish/settle | block05_placement, block07 test_20 | supported |
| A4 ships | block07 test_20 | overstated: 23/24 at 100 m+; "lost at 30 m" is 4/10 (L1) |
| A4 containers | IDENTITY_RESULTS l.30 | supported |
| A5 loadouts | block04 BULK/PROBE | supported |
| A5 "game evidently loads" wrong lengths | Workshop corpus | the mission loads; what is mounted is unknown; corpus may predate 0.34.1 (L1) |
| A6 airbase names, entry gives ownership, buy+spawn | block08 RESULTS | supported for Maris only; the wording generalises (H1) |
| A6 five ship types register | block09 FINDINGS, test_23 | supported (code plus runs) |
| A6 ejection and keep-alive | block07, block09 | supported for armed Fighter1; omits that the unarmed ones died at 25 s in 25a (M4) |
| A6 landing types | block07 test_23/24 | supported, with caveats listed |
| A6 SpawnUnit timing | only review_5; test_03 file is not the run version | weak (H3) |
| A7 tooling, regression | suite passes 668 | fine; "verified in the game" does not apply |

**[~]/[ ] priorities:**
- C1 (objectives) is correctly #1; split out the cheap part: read the existing test_01-05 replays first (zero runs).
- C2 (armed or tail-hook landing) is high, because the validator already reports armed-AI configurations as clean (H1).
- C4 should include air-spawn airbases (M1).
- C9 (Ignus ownership) can be lowered: the validator already handles it as unverified.
- C10 (patterns) is premature until C1 and C3.
- D order is sensible; add dangling-reference loads to V3 (M5).

**Verified but omitted from ROADMAP:**
- DestroyUnits completes when its target is *removed* (test_03).
- `completeOnEnterRange:false` completed on leaving the range (25a).
- Unarmed AI still ejected with the objective active (25a).
- The editor writes `waypoints: []` (corpus).
- Every run had NOBlackBox/BepInEx loaded.

**Unknown but not listed:**
- Player buy/spawn at a ship.
- Author-made air-spawn airbases (no runways).
- Whether an outcome fires more than once when several objectives list it.
- Older JsonVersion (2/4/5) missions loading in 0.34.1 (16 human Workshop files).
- Typos and unknown fields: the schema's `additionalProperties:false` is error-level without a game run.
- Ground start at an airbase.
- Whether the reinforcement path (SpawnUnit of vehicles/ships) works; only aircraft were seen.

**Cross-file contradictions and stale numbers:**
- GUIDE §4 vs §8 vs README on which objective and outcome types were run (M8).
- GUIDE §4 / ROADMAP B on `waypoints` (M2).
- ROADMAP A1 "10x" vs GUIDE "not read".
- ROADMAP D8 names a nonexistent tool (M10).
- BULK_RESULTS l.25 is stale.

Counts are consistent across README, ROADMAP and the registries: 14/44/8/8/22/38, 221/196, 13 disabled, 5 event mounts, 8+9 airbases. rules.json has 32 rules (6 errors, 26 warnings); no product file states a rule count, so there is nothing stale there.
