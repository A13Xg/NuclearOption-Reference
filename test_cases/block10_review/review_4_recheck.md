# Review 4: adversarial re-check of the fixes after the full review

Repo: NuclearOption-Reference, uncommitted working tree, 2026-10-08. Nothing in the repo was modified: the `git status --porcelain -uall` hash was 62de455a... before and after. Scratch files are in `C:\Users\<user>\.claude\jobs\6fce4a5b\tmp\r4\`:
- sweep.py / sweep.txt: every mission JSON in test_cases/ and examples/ (53 files)
- battery.py / battery_out.json / m/: 62 adversarial missions run through the library
- cli.py: 14 CLI cases
- mutate.py / mutations.json: 24 mutations on repo_copy/

Baseline: `python tools/test_validator.py` reports 547 checks passed, 0 failed. rules.json has 33 rules.

## Findings

### HIGH

**H1. `destroyer-in-water` still misses the destroyer 30 m offshore that was destroyed in both runs, and the suite now locks that miss in (review_2 M3 not fixed).**
- Cause: `max_terrain_height_within(..., 30)` uses `step=20`, so it samples only 0 and ±20 m on each axis, plus the diagonals at 28.3 m. Land between 20 and 30 m away is never sampled.
- Repro 1: `ship_Destroyer1_-30` taken from test_15 and test_20 (r4/m/destroyer_m30_from_test_15_placement.json and ..._test_20_ships_shore.json). The validator gives ok=True, with only the `ships-clear-of-land` warning.
- Repro 2: the maximum height within 30 m comes out at -41.6 m (test_15) and -7.1 m (test_20) with step 20. With step 2 it is +0.4 m and +3.3 m, which is land.
- The suite asserts the miss: tools/test_validator.py:262-263 and :298-299 pin the offenders of `destroyer-in-water` to destroyers whose centre is on land (`terrain_at > 0` / `heightmap > 0`). That excludes the -30 m destroyers.
- The mocked boundary test (:454-457) has land at 10, 20, 40 and 80 m, but none at 25-30 m.
- Wrong claims built on it:
  - The rule's description ("Seen on land and 30 m offshore").
  - GUIDE §6 ("A destroyer on land or 30 m offshore was destroyed every time"; true, but the validator does not catch the second case).
  - VALIDATOR_RESULTS.md, revision section ("destroyer-in-water also errors for land within 30 m (the destroyer 30 m offshore was destroyed in test_15 and test_20)").
  - REVIEW.md, Disposition B ("destroyer within 30 m").
- Fix:
  - Sample at a step no larger than the heightmap pixel (about 20 m), always including the radius ring. For example, use `n = ceil(radius/step)` and clamp each sample to the radius, or use step=min(step, radius/3).
  - Change :262/:298 so that the -30 m destroyers are expected offenders.
  - Add mocked land at 25 and 30 m.

**H2. The AI rules call a mission clean when the evidence shows its AI ejects (residual of review_2 H1).**
- `ai-aircraft-landing-not-observed` flags only Fighter1, SmallFighter1 and UtilityHelo1. block07 RESULTS:68 shows otherwise for test_11/12: Boscali owned all 8 ship types there, including both carriers, the destroyer and the frigate, and still "the ones that died at 18-19 s ... CAS1, Darkreach, FastBomber1, Multirole1, trainer, and the AI Fighter1".
- On test_11 the validator flags only air_Fighter1 and air_SmallFighter1.
- Repro: r4/m/ai_cas1_with_destroyer_only.json gets no AI warning (its only warning is an unrelated exclusive-stations one). r4/m/ai_coin_with_frigate_only.json is clean, although COIN was only seen stopping on carriers.
- Wrong the other way round, for SmallFighter1:
  - The rule says SmallFighter1 "circled a native airbase for 10 minutes without landing".
  - The first test_24a run lists SmallFighter1 among the six that "stopped at ground level ... and were then removed" (RESULTS:79).
  - In test_11 it stopped at deck height beside the carrier (RESULTS:68).
  - The evidence is mixed, not "not seen landing". GUIDE §4 repeats only the circling run.
- Fix: treat a ship as a place to land only for the type and ship pairs that were observed:
  - COIN: carriers.
  - QuadVTOL1: carriers and Destroyer1.
  - UtilityHelo1: Destroyer1 and Frigate1.
  - EW1, SmallFighter1, VTOLTrainer1: AssaultCarrier1 (test_11/12).
  - Warn for every other type whose faction has only ships.
  - Reword the SmallFighter1 clause as "landed in 1 of 2 Maris runs".

**H3. Code-derived behaviour has been promoted into the product as fact. This breaks the standing verified-only rule and contradicts candidates/game-code-behaviours.md, which says "None has been observed ... An item moves into the product only after the test has been run."**
Items that are in the product while also listed as untested candidates:

| Product location | Claim | Candidate |
|---|---|---|
| rules `unique-names`, GUIDE §4 | "A repeat aborts the mission load" | V3 |
| rules `objective-outcomes-exist`, schema objective/outcome descriptions | "aborts the mission load" / "makes the game fail to load" | V3 |
| rules `mission-start-objective`, GUIDE §1 | "loads the file and fails when the mission starts" | V3 |
| rules `unit-type-in-registry`, GUIDE §4 | a wrong-category key aborts everything spawned after it, with the spawn order | V3 (only the container case was seen) |
| rules `faction-supply-aircraft-or-vehicle`, GUIDE §4, faction schema | "throws while the mission loads" | V3 |
| rules `faction-weapon-restrictions-use-asset-names`, GUIDE §1, faction schema, registries/weapon-mounts.json `asset_name` | restrictions compare asset names | V2 (error level; asset_name comes from candidates extraction; the Restriction-Test editor save uses only mounts whose key equals the asset name, so it cannot tell the two apart) |
| rules `loadout-length-matches-stations`, GUIDE §5 | "is replaced in play by the aircraft's default loadout" | V1 |
| rules `airbase-names-known`, schema airbase.IsOverride | IsOverride false "creates a new airbase ... at Center" | V4 |
| rules `joinable-faction-required`, GUIDE §1 | a preventJoin faction leaves the player factionless; Reach Waypoints "cannot complete" | V5 |
| rules `time-factor-is-a-stop`, environment schema, GUIDE §1 | "any other value runs at 1x"; "1 is 10x" | the 10x stop was never read in the editor (block01_confirm RESULTS:72); ClampProbe shows 99 as "60x" in the editor |
| environment schema windSpeed | knots when units are not metric | listed under "Other" in candidates |
| environment schema moonPhase | (-1, 0) renders a moon | not seen |
| aircraft schema fuel | "the game clamps it" | not seen |
| mission-settings wrecksMaxNumber | "stores multiples of 10" | not seen |

- README.md:28 tries to cover this with "Checked in the game (and, where marked in test_cases/block10_review/, against the game's code)". But no product file marks which claims are code-only, and tags are forbidden there, so a consumer cannot tell them apart.
- Also: candidates/game-code-behaviours.md:3 and REVIEW.md:28 point to `test_cases/block10_review/VERIFICATION_PLAN.md`, **which does not exist**. Every [V1]-[V6] reference is a dead link.
- Fix: either
  - keep code-derived statements in the product only as cautious guidance ("the game code indicates ...; not yet observed") and record that this policy has changed, or
  - move them to candidates and demote the dependent rules to warnings until V1-V6 are run.

  In both cases, write VERIFICATION_PLAN.md.

### MEDIUM

**M1. Rule levels contradict the `levels` definition.** `error` includes "ignores what the mission specifies", yet these warnings describe exactly that:
- `time-factor-is-a-stop` ("The game runs any other value at 1x").
- `faction-supply-types-known` ("silently ignored by the game").
- `airbase-names-known` (IsOverride true: the entry is ignored apart from a log line).
- `faction-restricted-aircraft-known` (an unknown key is ignored).

Fix: narrow the error definition, or raise these rules to errors. The second option conflicts with H3 for time-factor.

**M2. Ignus airbase entries are treated as verified places to land and spawn.**
- The `unverified` note for maps with no airbase list (validate_mission.py:415-420) is now dead code, because Terrain_naval has a list.
- Repro: r4/m/ignus_city_airport_ai_fighter.json (an AI Fighter1 plus a City Airport entry on Terrain_naval) is clean.
- README.md:34 says "giving an Ignus Archipelago airbase to a faction ... [is] not known". GUIDE §1 says an Ignus airbase's starting faction was not checked. The Player.log also shows `Adding airbase airbase_city to BoscaliHQ`/`PrimevaHQ` in runs without entries, so Ignus airbases may start owned.
- The 9 Ignus names were checked against Player.log here (all 9 present in `RegisterAirbase` lines), but no test_cases file records that evidence.
- Fix: emit an `unverified` note for Terrain_naval airbase entries, as review_2 asked, and record the log lines in test_cases.

**M3. The suite still misses mutations: 15 of 24 survived** (mutations.json):
- Container thresholds: -50→-51 and +30→+25.
- `ships-clear-of-land` radius 100→110 (the mocked land is at 80 and 120 only).
- UtilityHelo1 counted as saved by Corvette1, or by any airbase ship.
- `duplicate_names` merging airbases into the unit dictionary, or dropping missiles and pilots.
- `missing_outcomes` accepting objective names.
- `supply_in_other_category` dropping buildings and scenery.
- An `asset_name` misspelled, as long as the 23-count stays the same.
- An Ignus airbase renamed, as long as the 9-count stays the same.
- An objective or outcome Type enum member removed.
- acmi_check's last-altitude output removed (no test of acmi_check at all).

Fix: pin the full sets, not just the counts (the 23 asset names, the 9 Ignus names, the enum lists). Add cases for:
- a unit named like an airbase (must stay clean);
- duplicate names in missiles and pilots;
- an outcome named like an objective;
- supply of a building key;
- UtilityHelo1 with only a Corvette1 or a carrier;
- land at exactly 100/101 m and 25/30 m;
- a small acmi_check fixture.

**M4. Mutations that VALIDATOR_RESULTS.md calls caught.** It says "24 of 25 mutations were caught ... the one survivor (container margin) now has boundary cases". The container margin still survives (-50→-51 and +30→+25 pass 547/547). Fix: correct the statement, or add the cases: lh-50.5 must be an error, and lh+27 must warn.

**M5. The schema `required` lists are not checked against editor output (review_3a M7, not fixed, deferral not documented).**
- `savedLoadout` (aircraft) and `waypoints`/`holdPosition`/`skill` (vehicles, ships) are still required.
- No editor save in test_cases contains a unit, so nothing shows the editor writes them. The code says both start null and nulls are omitted on save.
- Repro: r4/m/savedLoadout_missing.json and r4/m/waypoints_missing_vehicle.json are schema errors.
- test_03 (run in the game) has a vehicle without holdPosition/waypoints and is a schema error. That vehicle was a Spearhead, which never spawned, so it is not a counter-example, but it is not explained either.
- Fix: get one editor save with a vehicle, a ship and an aircraft that were never opened in the panel, then relax the lists or record the result.

**M6. The `containers-clear-of-terrain` warning steers generators to an untested placement.**
- Placing a container at least 30 m above the heightmap is "clean". The rule's own text and GUIDE §6 say "how a container placed high behaves has not been observed". 3b adds that containers 10 m or more above static geometry may parachute.
- The description's clause "or the heightmap is not used for it" cannot be checked.
- test_13's correctly placed containers (8 m above the measured ground) get the warning (6 offenders), and the example container passes only because it sits 32 m above the heightmap.
- Also: r4/m/container_150m_under_sea.json (y=-150 over -200 water fill) is clean.
- Fix: describe the warning as "unverified placement" rather than a safe margin. Do not treat clean as safe for containers.

**M7. The objective keep-alive in the rule goes beyond the one test (review_1 #12, partly fixed).**
- `ai-aircraft-need-friendly-airbase` states that "An active objective with a position for the aircraft's faction (such as Reach Waypoints ...) also keeps an armed aircraft flying while no enemy has been in contact". That covers all positioned objective types and all aircraft types, but one run of 3 Fighter1s and Reach Waypoints is the only evidence.
- The "no enemy in contact" condition is code-derived (EnemyContact). The empty-station condition (outOfAmmo) is left out, although test_25a's empty-loadout aircraft ejected at about 25 s.
- GUIDE §4 is correctly narrow ("kept armed Fighter1 flying").
- Fix: use the GUIDE wording in the rule.

**M8. "Unique across ..." does not say what the validator does.**
- GUIDE §4 says names must be "unique across all unit lists, airbases, objectives and outcomes".
- The implementation (and the game's separate dictionaries) allows a unit, an airbase, an objective and an outcome to share a name. r4/m/unit_named_like_airbase.json, unit_named_Mission_Start.json and outcome_named_same_as_objective.json are all clean.
- Fix the wording: "unique among the unit lists together, and separately within airbases, within objectives and within outcomes".

### LOW
- L-a. `validate()` still collapses to `rule_errors:[{"id":"*"}]` and drops the schema errors when MapKey contains an unhashable value. `{"Type":["GameWorldPrefab"],"Path":"Terrain1"}` gives `TypeError ... unhashable` (review_2 L1, partly fixed). Fix: in `map_name_of`, check `isinstance(..., str)` for Type and Path.
- L-b. An unhashable UniqueName in the untyped `missiles`/`pilots` lists makes `unique-names` raise; the result is ok=False with a rule error instead of a schema error (r4/m/missile_name_list.json, pilot_name_dict.json). Fix: in `_names`, skip non-strings, or type `UniqueName` for missiles and pilots.
- L-c. CLI:
  - `--json` with several files prints concatenated JSON documents, which do not parse as one (cli.py).
  - argparse abbreviations are accepted (`--s`, `--str`, `--j`), so the "unknown options are refused" claim is only partly true. Fix: `allow_abbrev=False`; with `--json`, emit a list or JSON Lines.
- L-d. `faction-supply-aircraft-or-vehicle` ignores known non-registry keys such as `pilotDismounted` and missile keys, which per 3b also throw. r4/m/supply_pilotDismounted.json gets only a warning.
- L-e. acmi_check (review_1 #17, partly fixed) prints the last altitude, but `fates()` still bases "stopped moving before the end" on samples that carry x and z only.
- L-f. Stale text:
  - README.md:38 "Altitude (y) is checked only ... apart from the vehicle and ship terrain rules": containers are now checked too.
  - README.md:9 omits airbase-ships.json and `asset_name`.
  - candidates/README.md:14 says the mount `key` is "the value used ... in faction restrictions"; contradicted by H1 of 3a.
  - candidates/README.md:24 ("filled with a default loadout").
  - tools/build_example.py docstring and examples/heartland-units.json `description` ("one of each unit type").
  - block08 RESULTS.md:15 ("a ship counts as an airbase of its faction"; only 5 types do, review_1 #1).
  - block07 RESULTS.md:35 ("the heightmap's shoreline lies inland of the real one", the backwards statement review_1 #2 flagged).
  - VALIDATOR_RESULTS.md: the top tables are the first version, kept with a revision note.
- L-g. Tallies are still in product text (review_1 #30, not addressed and not deferred):
  - rules: "the one mission run that way", "15 m is a margin chosen from these two coast points", "seen at 3, 10 and 30 m below".
  - GUIDE §4: "10 of 13 aircraft types".
- L-h. Still unchecked, with no documented deferral (review_2 L4): objective `Faction:"Martians"`, building `faction:"Martians"`, a NUL UniqueName, duplicate JSON keys (r4/dupkey.json is clean), aircraft at y=-1000, fuel 5.0 (the schema says 0-1, nothing checks it), a zero quaternion. A ship pitched 90 degrees and two player aircraft are in candidates (acceptable).
- L-i. The outcome Type enum has no `None`, though OutcomeType defines it (3a). This is harmless unless the editor writes one; say why it is left out.
- L-j. The heartland-units example builder uses vehicle skill 0.5 from `mission_builder.vehicle_unit`; the editor default is 0.7 (schema). This is a minor departure from "keep the editor's defaults".

## Sweep of shipped missions (53)
Every error still matches a recorded loss or refusal:
- test_04: the 1 buried vehicle.
- test_11/12: 40 buried vehicles, RadarContainer1/SAMTurret1, the UFO.
- test_14: probes B and G unknown; C and I wrong station (warnings); probes D, E, F and I wrong length.
- test_15: 4 vehicles and 4 destroyers on land.
- test_16a/16b/17: disabled and event mounts.
- test_20: the 10 vehicles that vanished, and 1 destroyer.
- test_02/03: wrong length, Spearhead; test_05/06: Spearhead.

Every editor save is ok; the only warning on them is `player-can-spawn`, because those saves have no aircraft. Heartland-NativeAirbase, test_19 and heartland-units are clean. No mission that ran gets an error the evidence contradicts, apart from the test_03 schema errors (M5).

False negatives:
- The test_15 and test_20 -30 m destroyers (H1).
- test_11/12: CAS1, Darkreach, FastBomber1, Multirole1 and trainer (H2).

Warning-level false positives:
- test_13's correctly placed containers.
- test_25a (review_2 L6, unchanged).
- SmallFighter1 in 24a.

## Mutations (24 on repo_copy)
- Killed (9):
  - destroyer radius 30→20;
  - sampling step 20→25;
  - player-can-spawn ignoring airbases;
  - airbase_entry_factions counting any name;
  - unique-names demoted;
  - objective-outcomes-exist demoted;
  - CLI without stdout reconfigure;
  - grid.encode with a closed edge;
  - coast 15→15.5;
  - SmallFighter1 clause removed.
- Survived (15): listed in M3.

## What held up
- 547/547 checks pass.
- `validate()` never raised on 62 new missions, including 10**400, 3.5e38, NUL and Cyrillic names, and unhashable names. They are reported, though sometimes as rule errors (L-b).
- CLI:
  - every file is validated, with a combined exit code;
  - the misspelled `--strcit` and the single-dash `-strict` are refused (exit 2);
  - piped non-ASCII output works even with PYTHONIOENCODING=ascii or cp1252;
  - UTF-16, empty files, directories, trailing commas and 200k-deep nesting give exit 1 with no traceback;
  - `--` works for file names that start with a dash.
- Boundaries hold:
  - y = h-3 is an error;
  - h-50 is an error for containers, h-49.99 is not;
  - timeFactor 1.0 is accepted, 3.0000001 warns;
  - heightmap 7.0/7.01 and 15.0/15.01 behave as described.
- Other checks:
  - a dangling outcome, a "Mission Start " name with a trailing space, duplicates across lists, and duplicate airbase entries are errors;
  - a Heartland airbase name on Ignus, and a lowercase airbase name, warn;
  - MapKey None resolves to Heartland;
  - a building key in supply and a garbage restriction are errors;
  - a ship key in vehicles and a vehicle key in buildings are errors.
- registries/weapon-mounts.json `asset_name`: all 196 equal the candidates `internal_name`; exactly 23 differ from the key; there are no collisions.
- All 9 Ignus names are present in Player.log `RegisterAirbase` lines.
- Only AssaultCarrier1, Destroyer1, FleetCarrier1, Frigate1 and SmallCarrier1 ever register as airbases.
- GUIDE and terrain.json heightmap numbers, the coast description and the test_20 vehicle numbers (7.5/0.4/5.2/-0.6 m) match block07 RESULTS.
- The documented counts are correct: 14/44/8/8/22/38/58/196; 8 + 9 airbases; 11 disabled and 5 event mounts; 23 asset names; 547 checks.
- mission_builder:
  - `install()` writes to out/ (git-ignored);
  - `new_mission(ai_limit)` is documented;
  - rotation, ship, container and airbase helpers exist.
- grid:
  - bounds are half-open;
  - the pattern ends in `\Z`;
  - Heartland, None and Terrain_naval mismatches are refused.
- .gitignore has `.claude/` and `out/`.
- The editor-saved extremes are in block01_extremes/editor_saved/.
- The test_04 post-run edit is recorded.

## Status of every original finding

### review_1_provenance (30)
| # | Status | Where / note |
|---|---|---|
| 1 ships as airbases | PARTIALLY FIXED | registries/airbase-ships.json, rules:191; block08 RESULTS:15 sentence unchanged; type-specific gap H2 |
| 2 coast direction | FIXED | GUIDE:50, rules:119, terrain.json accuracy (block07 RESULTS:35 still backwards, L-f) |
| 3 heightmap error | FIXED | GUIDE:22, terrain.json accuracy |
| 4 negative = water fill | FIXED | GUIDE:22, terrain.json sampling |
| 5 "every test / whatever type" | FIXED | rules:191, GUIDE:35-39, README:35 |
| 6 COIN/QuadVTOL wording | FIXED | GUIDE:37 |
| 7 330 m | FIXED | removed from GUIDE and rules |
| 8 15 m margin | FIXED | rules:119 ("chosen margin") |
| 9 3 m from n=1 | PARTIALLY FIXED | rules:89 caveat added; still an error resting on one 3 m case |
| 10 exclusive error level | FIXED | rules:46 warning |
| 11 "left empty" for blocked mounts | FIXED | rules:23-29, GUIDE:46 |
| 12 objective sentence | PARTIALLY FIXED | README:34 and GUIDE:38 fixed; rules:191 still generalises (M7) |
| 13 warning definition | FIXED | rules:4, README:39 |
| 14 ship y | FIXED | GUIDE:51 |
| 15 mean vs median | FIXED | GUIDE:22, terrain.json |
| 16 write() into test_cases | FIXED | mission_builder.install(), GUIDE:17, README:21 |
| 17 acmi_check altitude | PARTIALLY FIXED | last altitude printed; status still from x/z samples (L-e); untested |
| 18 IsOverride / capture "need" | FIXED | schema airbase required; GUIDE:29 |
| 19 example description | PARTIALLY FIXED | GUIDE/README fixed; build_example.py docstring and example description stale |
| 20 28-163 m wording | FIXED | GUIDE:50, rules:113 |
| 21 within 2 s | FIXED | rules:95 |
| 22 10x stop | NOT FIXED (reversed) | 10x now asserted from code (H3) |
| 23 Heartland airbases | PARTIALLY FIXED | GUIDE:11 says Heartland; "2 of 8 names exercised" not stated |
| 24 supply row at 0 | FIXED | faction.schema:48 |
| 25 UFO mount flags | DEFERRED, not documented | acceptable |
| 26 in_grid half-open | FIXED | validate_mission.py:106, rules:137, grid.py |
| 27 provenance copies | FIXED | editor_saved/ added; test_04 edit noted in VALIDATOR_RESULTS |
| 28 test_04 +34 m | FIXED | VALIDATOR_RESULTS revision note |
| 29 hygiene | FIXED / DEFERRED (documented) | .gitignore; NuclearOptionNotes left to the owner (REVIEW F) |
| 30 tallies in product | NOT FIXED | L-g |

### review_2_tooling
| Item | Status | Note |
|---|---|---|
| H1 AI-airbase rule | PARTIALLY FIXED | ship types and names fixed; CAS1/Darkreach/FastBomber1/Multirole1/trainer/COIN-on-frigate false negatives (H2); Ignus unverified note lost (M2) |
| H2 player cannot spawn | FIXED | rules `player-can-spawn`, GUIDE:8 |
| H3 containers | PARTIALLY FIXED | two rules added; the error threshold is 50 m, not y<h; the +10/+30/+60 test is not scheduled; untested margin (M6) |
| M1 non-ASCII pipe | FIXED | validate_mission.py:497-499 |
| M2 coast vehicles error | FIXED | rules:96 (> 7) |
| M3 destroyer 30 m | NOT FIXED | H1 (sampling), and the suite locks it in |
| M4 CLI arguments | FIXED | argparse; abbreviations still accepted (L-c) |
| M5 write() | FIXED | install() |
| M6 suite pins | PARTIALLY FIXED | counts and boundaries added; 15/24 new mutations survive (M3); test_11 spawn set and test_15 ship sets not pinned |
| M7 unevaluated message | FIXED | validate_mission.py:396-400 |
| L1 robustness | PARTIALLY FIXED | deep and bigint fixed; unhashable MapKey still collapses (L-a) |
| L2 requirements without evidence | PARTIALLY FIXED | GUIDE:29 reworded; schema unchanged (M5) |
| L3 grid edges | FIXED | grid.py |
| L4 not checked | PARTIALLY FIXED | `objectives:[]`, unknown restriction weapon and duplicate airbases now caught; the rest unchanged and not documented (L-h) |
| L5 mission_builder | FIXED | ai_limit documented; rotation, ship, container and airbase helpers |
| L6 test_25a FP | NOT FIXED | not documented as deferred |
| L7 UTF-16 | FIXED | GUIDE:17 |

### review_3a_code_schema (High/Medium)
| Item | Status | Note |
|---|---|---|
| H1 restrictions use asset names | FIXED (code-only) | asset_name, rule, schema; unverified in play (H3) |
| H2 short lists in play | FIXED (code-only) | rules:17 error, GUIDE:44 (H3) |
| H3 valid key on wrong station | FIXED | rules:41 warning, GUIDE:43 cautious |
| H4 duplicates / dangling outcomes | FIXED (code-only) | unique-names, objective-outcomes-exist; empty ship names prevented by schema minLength |
| M1 inventory | FIXED | schema unitCore.inventory (untyped object) |
| M2 Type enums | FIXED | schema objective/outcome; outcome None omitted (L-i) |
| M3 timeFactor | FIXED (code-only) | rule warning; level contradicts definition (M1) |
| M4 capture "need" | PARTIALLY FIXED | GUIDE reworded; schema still requires them for aircraft/ships/containers |
| M5 airbase IsOverride | PARTIALLY FIXED / DEFERRED | schema required, description; "only faction/Disabled/Capturable" in candidates V4 |
| M6 Mission Start | FIXED (code-only) | rules:69 |
| M7 required vs editor output | NOT FIXED, not documented | M5 |

### review_3b_code_behaviour
| Item | Status | Note |
|---|---|---|
| H1 wrong-station keys load | FIXED | warning and wording |
| H2 short list | FIXED (code-only) | error and wording |
| H3 category mismatch for all categories | FIXED (code-only) | rules:53, GUIDE:26 |
| M4 exclusive is an editor rewrite | FIXED | warning; the "editor rewrites the file" detail is in candidates |
| M5 keep-alive conditions | PARTIALLY FIXED | no-contact added; empty station missing (M7); candidates V5 |
| M6 supply in another category | FIXED (code-only) | pilot and missile keys not covered (L-d) |
| M7 airbase semantics | PARTIALLY FIXED / DEFERRED | IsOverride in rule and schema; Disabled→eject in candidates V4; validator credits a Disabled airbase (r4/m/ai_fighter_maris_disabled.json clean) |
| M8 preventJoin factionless | FIXED in product, but also listed as untested V5 | contradiction (H3) |
| M9 duplicate ship names / map-unit prefix | PARTIALLY FIXED / DEFERRED | unique-names error; prefixes in candidates |
| L10 over water = disabled | DEFERRED (documented) | candidates V6 |
| L11 ship rotation | DEFERRED (documented) | candidates |
| L12 capture fields | PARTIALLY FIXED | GUIDE wording |
| L13 timeFactor | FIXED | |
| L14 reversed thresholds effect | DEFERRED (documented) | candidates |
| L15 restrictions | FIXED (weapons) / DEFERRED (aircraft menu, nuclear gating) | candidates |
| L16 extra player aircraft | DEFERRED (documented) | candidates |
| L17 movement and parachutes | DEFERRED (documented) | candidates V6 |
| L18 landed AI become supply | DEFERRED (documented) | candidates |

"Documented" deferrals rely on candidates/game-code-behaviours.md, whose VERIFICATION_PLAN.md test references are dead links (H3).
