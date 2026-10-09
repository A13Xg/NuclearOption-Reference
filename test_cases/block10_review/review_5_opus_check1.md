# Review 5 (Opus, check 1): "Did we miss anything?"

Scope: README.md, GUIDE.md, rules.json, schema/*, registries/*, world/*, tools/*, candidates/*, every test_cases/ folder, the game's Missions, MissionEditor and Replays folders, Player.log / Player-prev.log, the decompiled 0.34.1 code (paraphrased only), and one source the project has never used: the 61 installed Steam Workshop items (`C:\Program Files (x86)\Steam\steamapps\workshop\content\2168680`, 27 of them JsonVersion 6 missions written by the Mission Editor). Nothing in the repo or the game folder was modified. Scratch scripts are in `tmp\r5\`.
Checks I ran: `tools/test_validator.py` (608 passed, 0 failed); the validator on both examples (blank: the expected player-can-spawn warning; units example: clean); the validator on the 27 Workshop v6 missions; `acmi_check.py` on test_03 and test_15; my own matching of the 10 vehicles the validator flags in "Domination Clanker Edition" (a Workshop mission the user played on 2026-10-08) against its replay.

## Ranked findings

### High

**H1. Two error-level placement rules fire on placements that worked in the game.** Rules: `vehicles-not-buried` (rules.json:81) and `vehicles-not-over-water` (rules.json:87).
- Evidence: I ran the validator on the 27 Workshop missions saved by the Mission Editor. 13 files fail `vehicles-not-buried` and 13 fail `vehicles-not-over-water`.
- Across 6,263 Terrain1 vehicles placed in the editor, the vehicle's `y` sits a median 2.3 m above the heightmap. 324 vehicles (5.2%) are 3 m or more below it, and 371 stand where the heightmap reads 7 m or less (bridges, piers, coastal roads, ship decks).
- The replay `2026-10-08T00-03-39_Domination Clanker Edition_Terrain1.zip.acmi` covers 258 s. All 10 vehicles that the two rules flag in that mission appeared at the `y` they were placed at and were neither removed nor destroyed. They include three Linebreaker IFVs placed where the heightmap reads 1.3-6.5 m, a Linebreaker SAM where it reads -14.7 m, and an HLT-M 11.2 m below the heightmap.
- The level definition says an error is "seen in the game". What was seen is a vehicle placed relative to the true surface: buried below it, or over water. The heightmap is only a proxy for that surface. So both rules give false errors exactly where the editor puts vehicles on the real ground.
- Caveat: that mission is JsonVersion 5, so it goes through the converter. Positions are carried over unchanged.
- Action:
  - Make both rules warnings.
  - Base `vehicles-not-over-water` on y as well as the heightmap: flag only a vehicle that is below the heightmap and the heightmap reads 7 m or less.
  - Use the Workshop vehicles as a second calibration set for `terrain.json` accuracy (thousands of true-surface points, with no radar-AGL bias).
  - Add a regression case: a vehicle on a bridge or pier passes.

**H2. Every AI landing, airbase and ship conclusion comes from aircraft with completely empty loadouts.**
- Evidence: in test_11/12, 23a/b and 24a/b/c, every AI aircraft has all `""` entries (checked in the JSONs).
- The code's runway check accepts any aircraft on an arrestor (carrier) runway when its loadout includes a tail hook. Multirole1 (station 6 `TailHook_Multirole1`) and trainer (station 4 `TailHook_Trainer`) were tested only without the hook.
- Yet these statements present "Multirole1 and the trainer ejected with every ship type present" as a property of the type: GUIDE.md:37, `ai-aircraft-landing-not-observed` (rules.json:189) and `registries/ai-ship-landings.json`.
- The code also makes the objective keep-alive depend on ammo (25a showed it).
- Armed AI aircraft were never run with an owned airbase long enough to see a landing. example_units was 171 s, and it is not counted.
- Action:
  - State "tested with empty loadouts" in GUIDE §4 and in both rules.
  - Add a block-11 run: Multirole1 with the tail hook, trainer with the tail hook and armed Fighter1, beside a FleetCarrier1 and at Maris, recorded for at least 350 s.

**H3. The validator lets UtilityHelo1 and COIN through whenever the faction owns the right ship type anywhere, but test_23a disproves that.**
- `ai_landing_unobserved` (tools/validate_mission.py:187-204) passes UtilityHelo1 if its faction owns any Destroyer1 or Frigate1.
- In test_23a the faction owned all eight ship types. 5 of 8 UtilityHelo1 still ejected at 17.7-20.8 s, including all three at the carrier sites. 4 of 8 COIN were still flying at 307 s.
- The deciding factor is distance (and probably the runway or landing-point check), not ownership.
- Action: describe the rule as covering only "an aircraft starting within about 150 m of such a ship" (the only attributable cases), or add a distance test to the helper. Fix the GUIDE.md:37 wording to match.

**H4. Log evidence is about to be lost.**
- Player-prev.log (the 2026-10-06 session) is the only copy of:
  - the nine Ignus airbase names (IGNUS_AIRBASES.md);
  - the Spearhead "not found in Encyclopedia" lines;
  - the test_14 probe lines, which back `loadout-key-known`;
  - part of the ship `RegisterAirbase` and "Adding airbase" lines. The two logs together contain 430 and 287 RegisterAirbase lines, 37 and 41 "Adding airbase" lines, and 53 and 26 "Could not find" lines.
- Unity overwrites Player-prev.log at every game launch. The next play session, which VERIFICATION_PLAN Batch A requires, will rotate it away.
- The replays the product cites (about 8 MB for all of our runs) live only in the game folder.
- Action, before the next launch:
  - Copy both logs, plus the cited replays, into a git-ignored `evidence/` folder (or Git LFS), with a SHA-256 manifest.
  - Make `acmi_check.py` and the `check_*.py` scripts accept an archived path.

**H5. The validator rejects editor-written files.** Schema at mission.schema.json:283 (unitCore faction), :460 (airbase faction) and :330 (groundUnit requires `waypoints`).
- The editor writes:
  - airbase `faction` "None" (16 files), "" (9) and "Neutral" (8);
  - vehicle and ship `faction` "" or "Neutral" (10 files);
  - vehicles and ships with no `waypoints` (170 vehicles and 7 ships).
- The code treats "Neutral", "None" and "" as neutral (FactionHelper).
- This also settles part of V7: the editor omits `waypoints`.
- Action:
  - Allow the neutral spellings.
  - Drop `waypoints` from `required`.
  - Add one Workshop file per pattern as a regression fixture. Copy it into test_cases with its Workshop id; do not ship it in the product.

**H6. A gap that breaks generated missions: SpawnUnit semantics are absent everywhere.**
- Code (MissionObjectivesFactory.AddStartingUnits / GetUnspawnedUnits): every unit named in any SpawnUnit outcome is held back from the start. Every other mission unit is spawned by an implicit Mission Start outcome.
- Neither the product nor candidates/ says this. An agent writing "reinforcements" will either spawn them at t=0 or never.
- Existing evidence: the replay `2026-10-05T17-08-43_test_03_unit_destruction_and_spawn` (run with the Truck2-FT version, git 32fc847) shows the target tanker removed at 11.2 s. The two Primeva Fighter1s named in the SpawnUnit outcome first appear at 12.4 s; they were absent before.
- Action: add this to candidates/game-code-behaviours.md now, quoting the test_03 replay as a first observation. Restore the as-run test_03 JSON from git next to its replay. Include it in Batch B.

**H7. An untapped corpus: 27 editor-written JsonVersion 6 Workshop missions that cover nearly every field the product lacks.**
- What they contain:
  - runways and custom airbases: 24 runway sets, 121 entries with `IsOverride` false;
  - `buildings.Airbase` (499);
  - vehicle waypoints (1,413) and ship waypoints (401);
  - `missionRoads` (18 files), `missionSeaLanes` (1) and `missiles` (12);
  - ship `inventory` (26) and `Disabled` airbases (67);
  - every objective and outcome field set except ReachUnits, CrashAircraft and SuccessfulSortie. For example `StopOrCompleteObjective` (184), `EndGame` with endType and endDelay, and `ModifyFaction` with all 15 overrides.
- No unit type key in them is missing from our registries, which is good confirmation of the registries.
- Action:
  - Add a `tools/survey_missions.py` that reads them (read-only, `-I`).
  - Fill candidates/objective-outcome-types.json with the field sets the editor actually writes. Today it holds extra fields for only 2 of the 22 types, though VERIFICATION_PLAN said it would be filled.
  - Use the Workshop field shapes as the input for Batch B.

### Medium

- **M1. `loadout-key-known` (rules.json:9, error) is wrong for real mounts that are on no station.**
  - `known_mount` checks registry membership, and the registry is the union of station options (196 keys). The game has 221 mounts (candidates). So a real mount that no station lists, such as `IRMS1_single` (on COIN in 6 Workshop aircraft), is reported as "the game cannot find it ... left empty".
  - test_14 probe C shows a real key gets only the HardpointSet line, not the Encyclopedia line. The code then fits it.
  - Action: separate "not a game mount" (error) from "a real mount on no station of this aircraft" (warning, like `loadout-key-in-station-options`). Add the 25 off-station mounts to the registry with `on_station: false`.
- **M2. "Ejects at about 18-21 s" is over-general.** GUIDE.md:35, README.md:35 and rules.json:183.
  - QuadVTOL1 ejected at 120-136 s (23b), AttackHelo1 and QuadVTOL1 were still flying at 112 s with no airbase (24c), and UtilityHelo1 went at 15.3 s (23b).
  - Action: say "fixed-wing aircraft, about 18-21 s; helicopters and VTOLs vary from 15 s to more than 2 min".
- **M3. GUIDE.md:17 presents validator behaviour as game behaviour.**
  - "a BOM is accepted; UTF-16 ... is not" comes from review_2 L7, which is about the validator.
  - The game reads with File.ReadAllText, which detects a BOM. So UTF-16 with a BOM (the PowerShell 5 default) is probably accepted by the game, and BOM acceptance was never run either.
  - Action: write "the validator needs UTF-8 (BOM allowed)". Add a 30-second load test (UTF-16LE with BOM) to V3.
- **M4. GUIDE.md:53 rests on one replay record.** "An aircraft placed 1.5 m above flat ground with speed 0 stayed where it was":
  - test_15 `ground_Fighter1` has a single record at t=1.2 s and is then removed with no destroyed message.
  - UtilityHelo1 was removed at 7.8 s.
  - The code lists "stationary on the ground" among AI ejection causes.
  - Action: write "was recorded once at its placed position and removed within 2 s; outcome unknown", and add a player ground start to Batch A.
- **M5. The GUIDE understates which objective and outcome types were run.** GUIDE.md:26 says "only None, ReachWaypoints and StartObjective have been run".
  - Replays exist for test_01, test_02 and five test_03 runs (ShowMessage, DialogueBox, WaitSeconds, DestroyUnits, SpawnUnit), and test_04 and test_05 ran too. None has results written down.
  - Action: read them with acmi_check (as in H6) and record them as observations, or say explicitly that they were run and not analysed.
- **M6. Single-run claims stated as general facts.**
  - The 24a landing set (10 of 13) is one 631 s run. The first run differed (EW1 landed, then was destroyed in the second).
  - "A player on a faction that owns an airbase can buy an airframe" rests on one run, with a COIN (the cheapest airframe, money default 20).
  - player-can-spawn rests on one mission (22d).
  - The objective keep-alive rests on one run with Fighter1 only.
  - The containers-not-buried threshold rests on 3 observed fuel containers (51-100 m); the deeper ones were inferred.
  - The -3 m buried edge rests on n=1 (review_1 #9).
  - Action: add a run count to each sentence or move it to "observed once".
- **M7. Evidence files whose conclusions are now known to be wrong** (they stay, but need a header):
  - block04_loadouts/PROBE_RESULTS.md "Verified behavior" says a wrong-station key, and missing entries, give an empty station or a default fill. That was seen in the editor; the code says play differs (candidates).
  - IDENTITY_RESULTS.md repeats it.
  - test_04 has uncommitted edits after its replays (git diff); the as-run version is in HEAD.
  - The stored test_11/12 JSONs differ from the run in the player loadout.
  - Action: add a one-line "superseded / as-run differs" banner and restore the as-run JSONs from git.
- **M8. Tooling overwrites user files.** `mission_builder._install_game` (tools/mission_builder.py:77-85) and the five older generators (gen_confirm, gen_extreme, gen_faction_labels, gen_identity, gen_placement) silently overwrite any same-named folder in the game's Missions folder, including user-authored missions such as `Sandbox` or `Restriction-Test`.
  - `write()` also overwrites test_cases evidence. Rerunning gen_block07_tests.py would replace the as-run test_18-25 JSONs.
  - Action: refuse to overwrite a folder that the tool's own marker file does not claim, and refuse to `write()` over an existing test folder without `--force`.
- **M9. Coverage gaps that matter for generated missions** (see table 1): custom airbases, runways, `buildings.Airbase` and `factoryOptions`, vehicle and ship waypoints (shape `{position, objective}`), road and sea-lane networks, missiles (`startingSpeed`, `targetUnitName`, `guidingUnit`), pilots (type key `pilotDismounted`, which sits wrongly in candidates/containers.json), the Neutral faction, and the economy (purchase prices, supplies in play). Each is present at most as an untyped array in the schema.

### Low

- **L1.** GUIDE.md:22: "(0.7 m on Terrain_naval)" is measured against native buildings, not replays (terrain.json `accuracy`).
- **L2.** The editor's sixth time-factor stop is described inconsistently. GUIDE.md:13 omits the 10x label, while environment.schema.json lists 10x among the six stops but says the stop at 1.0 was not read.
- **L3.** rules.json:189 "(Annex Class Carrier, AssaultCarrier1)" reads as two ships; it is one.
- **L4.** REVIEW.md says 597 checks; the suite now has 608.
- **L5.** `acmi_objects.read_text` fails on a `.zip.acmi` that is not a zip. The newest Domination file is raw, next to a 27 MB unzipped `.acmi`. Since acmi_check picks the newest match, this can crash it.
- **L6.** `loadout-key-known` says "the station is left empty", which in play is code plus editor, not observed.
- **L7.** The schema's outcome enum leaves out `None` (NoSavedOutcome exists). Low value, but it is a code/schema mismatch.
- **L8.** Legacy/ has uncommitted modifications (git diff on 6 Legacy files), so "frozen" means the working tree, not HEAD. The owner should commit or revert them.

## Claims sampled (46; ✓ = matches evidence/code, ✗ = wrong or unsupported, ~ = over-general or partial)
| # | File | Claim | Verdict |
|---|---|---|---|
| 1 | README | 14/44/8/8/22/38 keys; supply 58; mounts 196 | ✓ (counts; supply = aircraft ∪ vehicles, editor shows 58 rows) |
| 2 | GUIDE §1 | new_mission sets AIAircraftLimit 16; editor default 6 | ✓ code + example |
| 3 | GUIDE §1 | {None,""} loads Heartland | ✓ test_10; also 20/43 Workshop files use it |
| 4 | GUIDE §1 | 8 Heartland / 9 Ignus airbases | ✓ logs (but see H4) |
| 5 | GUIDE §1 | minimal entry UniqueName+faction+IsOverride works | ✓ 24b |
| 6 | GUIDE §1 | player can buy and spawn at an owned airbase | ~ one run, COIN only (M6) |
| 7 | GUIDE §1 | timeFactor stops -2,-1,0,2,3 | ✓ code (1 = 10x); L2 |
| 8 | GUIDE §2 | BOM accepted, UTF-16 not | ✗ validator only (M3) |
| 9 | GUIDE §3 | grid decode/encode | ✓ coordinates.json + tests 07-10 |
| 10 | GUIDE §3 | water fill -200 / -156 | ✓ HEIGHTMAP_CHECK |
| 11 | GUIDE §3 | median 3 m low Terrain1 (0.7 Terrain_naval) | ~ L1 |
| 12 | GUIDE §3 | 93% within 25 m; 30-50 m errors both ways | ✓ |
| 13 | GUIDE §4 | wrong-category container key aborts start | ✓ test_11 run 1 (one run) |
| 14 | GUIDE §4 | unknown key is skipped | ✓ log "not found in Encyclopedia" (Player-prev only) |
| 15 | GUIDE §4 | only None/ReachWaypoints/StartObjective run | ✗ M5 |
| 16 | GUIDE §4 | startingSpeed m/s; identity rotation points north | ✓ grid/AI tests |
| 17 | GUIDE §4 | skill 0.7 / 1.0, bravery 0.5 defaults | ✓ code |
| 18 | GUIDE §4 | vehicles loaded without capture fields | ✓ test_04-06 |
| 19 | GUIDE §4 | buildings/scenery need only 4 fields; y used as given | ✓ test_19 (180/180, 0.0 m) |
| 20 | GUIDE §4 | UFO needs allowEventContent | ✓ test_11/12/16b/17 |
| 21 | GUIDE §4 | RadarContainer1, SAMTurret1 never spawn | ✓ test_11/12 |
| 22 | GUIDE §4 | AI ejects 18-21 s | ~ M2 |
| 23 | GUIDE §4 | 10 of 13 landed at Maris | ~ one long run (M6); "removed" read as landed |
| 24 | GUIDE §4 | UtilityHelo1 ejected at 25 s with airbase | ✓ 4 runs (24.1-26.4 s) |
| 25 | GUIDE §4 | ship types registering as airbase (5) | ✓ logs (H4 durability) |
| 26 | GUIDE §4 | Multirole1/trainer cannot land on ships | ✗ confounded (H2) |
| 27 | GUIDE §4 | objective keeps armed Fighter1 flying | ✓ one run (25a) |
| 28 | GUIDE §5 | Selected one entry per station in registry order | ✓ test_14/16/17 |
| 29 | GUIDE §5 | unknown/miscased key -> station empty | ~ editor + code; play not observed (L6) |
| 30 | GUIDE §5 | disabled mounts always refused; event mounts need flag | ✓ logs test_16/17 |
| 31 | GUIDE §6 | vehicle 3 m below heightmap falls through | ✗ as a heightmap rule (H1); n=1 |
| 32 | GUIDE §6 | vehicles at heightmap <= 6.4 m removed | ✗ as a heightmap rule (H1) |
| 33 | GUIDE §6 | vehicle 3 m above rests ~2 m above heightmap | ✓ test_15; Workshop median +2.3 m agrees |
| 34 | GUIDE §6 | ships 100 m+ offshore nearly always survive (23/24) | ✓ |
| 35 | GUIDE §6 | destroyer on land or 30 m offshore destroyed every time | ✓ n = 2 + 4; Workshop has 2 files with destroyers inside 30 m (fate unchecked) |
| 36 | GUIDE §6 | containers 51-312 m deep buried | ~ 3 observed, rest inferred |
| 37 | GUIDE §6 | aircraft 1.5 m above ground at speed 0 stayed | ✗ single record (M4) |
| 38 | rules | loadout-key-known error | ~ M1 |
| 39 | rules | ai-aircraft-landing-not-observed UtilityHelo1 clause | ✗ H3 |
| 40 | rules | nuclear-thresholds-ordered: reversed file runs | ✓ 18b |
| 41 | rules | joinable-faction-required | ✓ editor; 18a shows a file with both unjoinable still runs |
| 42 | schema | unit faction enum Boscali/Primeva | ✗ editor writes Neutral/None/"" (H5) |
| 43 | schema | vehicles/ships require waypoints | ✗ editor omits (H5) |
| 44 | schema | liveryType Builtin/AppData/Workshop | ✓ code |
| 45 | schema | windSpeed m/s shown as km/h | ✓ (12 m/s = 43 km/h) |
| 46 | world | Terrain1 heightmap half extent 41,033.5 m < grid 80 km | ✓ terrain.json; consistent |

## Table 1: Coverage of what a JsonVersion 6 file can hold
Legend: V = covered and verified in the game; E = editor-verified only (shape, labels, ranges); U = covered but unverified (candidates/code); S = schema only (untyped or loosely typed); A = absent. "Prio" = value to an agent generating working missions (1 highest).
| Field / feature (game class) | State | Prio | Note |
|---|---|---|---|
| JsonVersion, MapKey (3 forms) | V | | BuiltinScene type exists in code, unused |
| missionSettings scalars (description, allowEventContent, playerMode, allowRespawn, ranks, thresholds, wrecks) | E (+V event content, thresholds load) | | effects in play of most are unobserved |
| missionSettings.Tags (MissionTag {Tag, Color, SortOrder}) | S | 9 | untyped array; 0 Workshop uses |
| cameraStartPosition (mission, faction) | E | | |
| missionRoads / missionSeaLanes (Road {points, length, bounds, bridge}) | S | 5 | 18 Workshop files have roads |
| environment (9 fields) | E | | timeFactor stop 1 not read |
| factions scalars, supplies, restrictions.aircraft | E | | supply effect in play (AI spawning, purchase) A |
| restrictions.weapons | U | 6 | asset name vs key (V2) |
| aircraft: type, position, rotation, playerControlled, speed, fuel, skill, bravery | V | | playerControlledPriority, livery fields E only |
| aircraft savedLoadout | E + partial V | 2 | play behaviour for off-list, wrong-length and exclusive cases U (V1) |
| AI aircraft behaviour (landing, objectives) | V (empty loadouts only) | 1 | H2, H3 |
| vehicles/ships holdPosition, skill | E | 4 | movement effect U |
| vehicles/ships waypoints (VehicleWaypoint {position, objective}) | S (wrongly required) | 2 | H5; 1,413 Workshop examples |
| containers | V (keys, ground placement) | | |
| buildings: capturable, factoryOptions {productionType, productionTime}, Airbase | S/U | 4 | effects A |
| scenery: indestructible | S | 9 | |
| unit inventory (SavedInventory {StoredList}) | S | 7 | 26 Workshop ships use it |
| CaptureStrength / CaptureDefense (Override<float>) | E | 8 | effect A |
| pilots (SavedPilot; key pilotDismounted) | S | 8 | no registry; pilotDismounted mislisted as a container in candidates |
| missiles (SavedMissile: startingSpeed, targetUnitName, guidingUnit) | S | 7 | no registry; candidates/weapon-types has 44 keys |
| faction "Neutral"/"None"/"" | A (schema rejects) | 3 | H5 |
| airbases: native override faction | V (Terrain1) | | Ignus U |
| airbases: Disabled, Capturable, CaptureDefense/Range | S/U | 4 | V4 |
| airbases: custom (IsOverride false, Center, runways, SavedRunway fields, VerticalLandingPoints, ServicePoints, roads, Tower) | S | 3 | 24 Workshop runway sets |
| objectives base fields + Type enum | E/V (3 types) | 1 | |
| objective subclasses: DestroyUnits, SpotUnit, CaptureAirbase, CompleteOtherObjective (completeOrder, completeSomePercent, targets), ReachUnits (targets {TargetUnit, Range}), WaitSeconds (seconds), DialogueBox (title, body, button, factionOnly), CrashAircraft (livesPerPlayer, extraLives, includeDestroy, includeEject), SuccessfulSortie (minimumScore, additive) | A (candidates list types only) | 1 | Workshop has all but ReachUnits/CrashAircraft/SuccessfulSortie |
| ReachWaypoints (completeOrder, completeSomePercent, completeOnEnterRange, waypoints {Position, Range}) | V (one run) | | |
| outcome subclasses: StopOrCompleteObjective (options Stop/Complete, objectivesToStart), ShowMessage (Message, PlaySound, ObjectiveFactionOnly), GiveScore (10 fields, ChangeType), SpawnUnit (UnitsToSpawn), RemoveUnit, RevealUnit, EndGame (endType Victory/Defeat, endDelay), ModifyAirbase, ModifyEnvironment, ModifyFaction (15 Override fields) | A | 1 | StartObjective V |
| SpawnUnit hold-back semantics | A | 1 | H6 |
| objective-graph.layout.json | A | 10 | editor-only file, safe to omit |
| meta.json | V (written) | | code: needed only for Workshop |

Highest-value gaps, ranked:
1. Objective and outcome field sets plus the SpawnUnit hold-back (H6, H7).
2. Loadout behaviour in play and armed AI landing (H2, V1).
3. Vehicle waypoints and neutral factions (H5).
4. Custom airbases and runways.
5. Road networks.
6. Weapon restrictions.
7. Missiles, pilots, inventory.

## Table 3: Evidence classification
(a) still needed by a product claim; (b) served its purpose, could be archived; (c) contains assumptions or incorrect data; (d) duplicate.
| Item | Class | Note |
|---|---|---|
| test_01_minimal_playable | c (+evidence unused) | legacy hypothesis notes; replay exists, never read |
| test_02_dialogue_and_timer | c | as above (DialogueBox, WaitSeconds) |
| test_03_unit_destruction_and_spawn | c, but holds H6 evidence | stored JSON (Spearhead) is not the as-run version (Truck2-FT, git 32fc847) |
| test_04_ground_vehicles_multi_type | a + c | backs the 28-163 m claim; uncommitted edits after the run |
| test_05_visibility_range_test | a | Spearhead skip (replay) |
| test_06_pre_revealed_targets | c | never run (no replay) |
| test_07/08/09/10 grid | a | coordinates.json, maps.json |
| test_11/12_identity | a + c | keys, UFO, disabled vehicles, AI-on-ships; stored player loadout differs from run 1 |
| test_13_identity_containers | a | container keys and placement |
| test_14_loadout_probe | a + c | log lines (in Player-prev.log only); PROBE_RESULTS "Verified behavior" superseded |
| test_15_placement | a | vehicle, ship and ground-start claims (M4) |
| test_16a/16b/17 loadouts | a | registries promoted from them |
| test_18a/18b | a | joinable and threshold rules |
| test_19 | a | buildings/scenery y |
| test_20 | a | ships and coast rules |
| test_21/21b | a | exclusive-station editor behaviour |
| test_22a/b/c/d | a (22a/22b confounded by an enemy) | player-can-spawn (22d) |
| test_23a/23b, test_24a/b/c, test_25a/b/c | a | AI rules; all AI loadouts empty (H2) |
| block01_editor_saves, block01_confirm, block01_extremes | a | schema labels, defaults, editor-ranges |
| block03_game_data | a + c | IDENTITY_RESULTS repeats a superseded loadout conclusion |
| block04_loadouts | a + c | M7 |
| block05_placement, block05_terrain | a | |
| block06_validator | b | historical mutation report |
| block07_runs, block08_airbases, block09_game_code | a | |
| block10_review (7 files) | b | review history; VERIFICATION_PLAN still active |
| candidates/containers.json | c | pilotDismounted is not a container |
| candidates/objective-outcome-types.json | c (incomplete) | 2 of 22 types have fields |
| candidates/terrain-samples-Terrain1.json | a | heightmap accuracy |
| examples/heartland-units.json | a | its container was not seen in its own run (not recorded); placement inferred from test_13 |
| Replays: test_01-05 (Oct 5-6) | a (unused) | H6, M5 |
| Replays: test_07-25, Heartland-*, example_units | a | durability: not archived (H4) |
| Replays: Domination Clanker Edition (3 files; newest is not a zip, plus a 27 MB raw .acmi) | user's play; now evidence for H1 | not ours; do not delete |
| Player.log / Player-prev.log | a | H4 |

Game Missions folder, who made what (a user-authored mission must never be deleted):
| Mission | Origin |
|---|---|
| ReferenceMaterial/ (24 folders: *_claude, *_codex, *_google, MH1-MH4C, Operation_*, Codex*, AgenticTest) | USER's collection (pre-project, AI-generated by other tools). Never delete; unverified content |
| Sandbox | USER, editor-authored |
| Heartland-MixedSettings, Restriction-Test, Heartland-NativeAirbase | USER, editor-authored for our tests (copies in test_cases are identical) |
| Heartland-ConfirmValues, Heartland-ClampProbe | tool-generated (gen_confirm_missions.py), then re-saved by the USER in the editor (copies identical) |
| Heartland-ExtremeHigh / ExtremeLow | tool-generated (gen_extreme_missions.py), re-saved by the USER in the editor (block01_extremes/editor_saved) |
| Heartland-FactionLabels | tool (gen_faction_labels_mission.py) |
| example_units | tool (build_example.py --install) |
| test_11 ... test_25c (27 folders) | tool (gen_identity, gen_loadout_*, gen_placement, gen_block07_tests); identical to test_cases |
| MissionEditor/: AgenticTest, Blank-Heartland, Range, Untitled Mission, test, Sandbox, Heartland-Boscali/Primeva/SinglePlayer/Multiplayer | USER (editor autosaves). Range holds a custom airbase with runways, a useful fixture |
| test_01-10 | no longer installed (only in test_cases) |

## Tooling (item 4)
- **Duplicated logic.**
  - The game data path is hard-coded in 13 scripts.
  - Mission install code is copied into 6 scripts instead of using mission_builder.
  - ACMI zip reading exists in acmi_objects, check_identity, compare_heightmap and extract_terrain_samples.
  - The "fates" classification lives in acmi_objects, but check_ai_death and check_ai_landing re-derive parts of it.
- **Purpose finished** (keep for reproducibility, mark as historical): gen_grid_calibration*.py (built on the legacy test_05 JSON), gen_confirm_missions, gen_extreme_missions, gen_faction_labels_mission, gen_identity_test, gen_loadout_probe, gen_loadout_bulk, promote_loadout_registries, compare_candidates, check_loadout_probe, check_identity, match_aircraft, check_ai_death.
- **Missing, and the discovery process showed we need them:**
  - `check_load.py` and `gen_block11_tests.py` (promised in VERIFICATION_PLAN, not written);
  - a log and replay archiver (H4);
  - a mission survey and diff tool over Workshop and editor files (H5, H7);
  - a replay-vs-mission matcher for arbitrary missions (I wrote one ad hoc for H1);
  - an as-run guard that refuses to regenerate a test folder whose replay already exists (M8).

## Process gaps (item 5)
- **Assumed without a test:**
  - the game's encoding handling (M3);
  - that a heightmap-relative threshold stands for the true surface (H1);
  - that loadout does not affect AI landing (H2);
  - that faction ownership of a ship type is enough, whatever the distance (H3);
  - that the editor always writes `waypoints`/`holdPosition`/`skill` (H5);
  - that test_cases JSON equals what was run (test_03, test_04, test_11/12);
  - that the logs persist (H4);
  - that "removed" after a stop means landed (consistent with the code, never confirmed in game, e.g. by watching an aircraft go back to inventory);
  - that "destroyed" means ejection (parachutes seen once, in 22d).
- **Replay sufficiency:**
  - Objects still moving at the end were used for the 18-21 s generalisation: 24c AttackHelo1/QuadVTOL1, 23a COIN x4, QuadVTOL1 x2.
  - Removed-without-destroyed was read as landed: 24a, 23a, test_11 deck stops.
  - Single-record altitudes: the ground starts (M4) and stationary vehicles. Their last position record is at about 2 s and altitude-only records end at about 6 s, so "came to rest" means as of 6 s.
- **Claims from one run:** 24a landing set, block08 purchase, 22d, 25a, the -3 m edge, the container threshold, SmallFighter1 (contradictory across 2 runs), the EW1 fate, the first-run container abort (test_11).
