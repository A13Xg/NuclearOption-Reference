# Review 2: breaking the tooling as a consumer

Scope: GUIDE.md and README.md followed literally, tools/mission_builder.py, tools/validate_mission.py (library and CLI), rules.json, schema/, registries/, tools/grid.py, tools/terrain.py, tools/test_validator.py.
Method: a consumer build script (r2/consumer.py), 102 adversarial missions (r2/battery.py, written to r2/m/*.json), 20 malformed files and flag combinations through the CLI (r2/cli.py), a validator sweep over every mission JSON in test_cases/ and examples/ (r2/sweep.py) checked against the RESULTS files, boundary tests with mocked terrain, a grid round trip over all cells, and 30 code mutations plus 6 registry mutations on a scratch copy of the repo (r2/mutate.py, r2/repo_copy).
The real repo was not modified: the `git status --porcelain -uall` hash was the same before and after (fbb3464e...). Scratch files are in <local path>

---

## HIGH

### H1. The AI-airbase rule counts any ship and any airbase entry, so it calls missions clean when the evidence shows every AI aircraft ejects
- What happens: `factions_with_airbase` puts the faction of every ship, and of every `airbases` entry, into the "has somewhere to land" set. The aircraft type, the ship type, the airbase name and the map are ignored.
- Evidence that contradicts it:
  - test_23a: the Fighter1 was destroyed at 18-19 s at all 8 ship sites. The UtilityHelo1 was destroyed at 5 of 8 sites.
  - test_24a/b/c: the UtilityHelo1 ejected at about 25 s even with Maris owned. SmallFighter1 never landed.
  - block09 code: a carrier needs a tail hook. An airbase is matched by `UniqueName`, so a wrong name gives the faction no airbase.
- Repro, all clean or OK with no AI warning:
  - `python tools/validate_mission.py test_cases/test_23a_ai_ships/test_23a_ai_ships.json` gives `OK (clean)`. Same for test_24a and test_24b.
  - r2/m/ai_fighter1_with_carrier.json (AI Fighter1 plus an AssaultCarrier1) is clean.
  - r2/m/ai_utilityhelo_with_maris.json is clean.
  - Ignus: MapKey Terrain_naval plus `{"UniqueName": "Maris Airport", "faction": "Boscali", "IsOverride": true}` plus an AI Fighter1 is `ok=True clean=True`. `known_airbase` returns True for any name on a map with no airbase list.
  - On Terrain1 a bogus airbase name only triggers `airbase-names-known`. The AI rule is still satisfied.
- The regression suite locks this behaviour in:
  - test_validator.py: `case("AI aircraft with a Boscali ship", ... PatrolBoat1 + Fighter1 ..., clean=True)`.
  - test_validator.py: `"test_23a_ai_ships: ... no AI-airbase warning"`.
  - Both assert outcomes that test_23a shows to be wrong for Fighter1.
- Expected: a warning, at least, for:
  - Fighter1 (and other types never seen to land on a ship) when the faction has only ships.
  - UtilityHelo1 whatever it has.
  - SmallFighter1 when the faction has only a fixed runway.
  - Airbase entries whose name is not known for the map.
- Fix:
  - Count a ship as an airbase only for the types seen to land on ships (COIN, QuadVTOL1; UtilityHelo1 on Destroyer1/Frigate1).
  - Add a type-specific warning for UtilityHelo1 and SmallFighter1.
  - Credit an airbase entry only when `known_airbase` holds on a map that has a list. On Terrain_naval, add an `unverified` note, so that `--strict` catches it.
  - Change the two regression cases above.

### H2. A mission where the player cannot spawn passes clean
- What happens: no rule checks that a player can enter the mission.
- Evidence:
  - test_22d (no player aircraft, no airbase): the user "could not spawn either time".
  - block08: with no aircraft, the player spawned only because the faction owned Maris Airport.
- Why a consumer hits it: GUIDE §1 says to copy `examples/empty-mission-both-factions.json` and "change only what you need". The validator reports that file, and anything built from it that has no player aircraft, as clean.
- Repro:
  - `python tools/validate_mission.py examples/empty-mission-both-factions.json` gives `OK (clean)`.
  - r2/m/no_player_no_airbase.json is clean.
  - test_22d gets only the AI warning.
- Fix: add a warning rule:
  ```
  any(a['playerControlled'] for a in mission['aircraft']) or any(not f['preventJoin'] and f['factionName'] in factions_with_airbase(mission) for f in mission['factions'])
  ```
  In GUIDE §1, say that the blank file needs a player aircraft or an owned airbase.

### H3. Containers: the guide's own numbers bury them, and the validator has no container placement rule
- Evidence (block03 IDENTITY_RESULTS): containers placed 51-312 m below ground were buried. They sat on the ground only when placed 8 m above the terrain measured in a replay.
- GUIDE §6 gives that 8 m figure and says "do not rely on [the heightmap] alone", but offers the agent nothing else to use.
- Following the guide with `terrain.height_at` at the test_13 row (16000, -10950):
  - The heightmap reads 208.9 m.
  - The guide's numbers give y = 216.9 m.
  - The measured ground is about 233 m, so the container ends up about 16 m underground.
  - The validator reports clean (r2/consumer.py, "heartland literal").
- Even an obviously buried container passes: r2/m/container_buried_200m.json (heightmap - 200 m) is clean, and so is r2/m/container_on_sea.json.
- Expected:
  - An error when `y < heightmap` (buried was observed).
  - A warning when `y < heightmap + ~30` (the heightmap reads up to 27 m low on that row).
  - Guide text that tells the agent what y to use. Both depend on whether a container placed high falls onto the ground, which was not tested; say so.
- Fix: add `containers-not-buried` (error) and `containers-clear-of-terrain` (warning) rules. Add a falsifiable test: containers at heightmap +10, +30 and +60 at the test_13 row.

---

## MEDIUM

### M1. The CLI crashes on non-ASCII unit names when its output is piped on Windows, giving exit code 1 for a valid mission
- Repro: `python tools/validate_mission.py r2/cli/cyrillic_warning_only.json | cat`. The mission is OK, with one vehicles-clear-of-terrain warning on a unit named `Panzer_Müller_Т`.
- Output: the `OK (map Terrain1)` header line is printed, then `UnicodeEncodeError: 'charmap' codec can't encode character '\u0422'` from `_show`, and the exit code is 1.
- Expected: exit 0.
- Why it happens: stdout falls back to cp1252 when redirected. `--json` is not affected, because `ensure_ascii` is on.
- Fix: call `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` at the start of `main()`, or escape the names.

### M2. Vehicles the game removed at spawn get only a warning
- Evidence (test_20 manifest):
  - All 5 vehicles placed where the heightmap read between 0 and 6.4 m (2.9, 3.4, 3.8, 6.2, 6.4) were removed within the first second.
  - All 4 at 7.6 m or higher spawned.
- Problem: `vehicles-not-over-water` only errors at heightmap ≤ 0. The 0-6.4 m band falls under the `vehicles-clear-of-coast` warning. rules.json defines `error` as "the game drops ... what the mission specifies".
- Repro: a vehicle at heightmap 4.83 m (x=-4000, z=-21530) at y = heightmap + 3 gives `ok=True`, with only a warning (r2/consumer.py, "coast").
- Fix: move the error threshold to `> 7` (between the 6.4 m removed and the 7.6 m kept) and keep the warning at 15 m. Record that only one coast was tested.

### M3. A Destroyer1 30 m offshore was destroyed 2 of 2 times, but gets only a warning
- Evidence: test_15 and test_20 both destroyed the destroyer placed 30 m offshore (heightmap -172.7 m at its centre).
- Problem: `destroyer-in-water` tests only the heightmap at the ship's centre.
- Repro: re-place the test_20 destroyers (r2/consumer.py, case 7). `ship_Destroyer1_-30` gets only `ships-clear-of-land`.
- Fix: for Destroyer1, error when `max_terrain_height_within(..., 30) > 0`. Keep the 100 m warning for all ships.

### M4. CLI argument handling silently drops input
- What happens:
  - `validate_mission.py a.json b.json` validates only `a.json`. The exit code follows `a` alone.
  - Repro: clean file first, then an error file, gives rc=0.
  - Unknown flags are ignored: `--strcit` and `--Strict` give rc=0 on a warnings-only mission.
  - `-strict` (one dash) is taken as a second filename and dropped, also rc=0.
- Fix: use argparse with an `nargs="+"` file list, a loop over the files with a combined exit code, and an error on unknown options.

### M5. GUIDE §2 points to `mission_builder.write()`, which writes into the repo's evidence folder and needs undocumented arguments
- What happens:
  - `write(name, mission, manifest, notes)` always creates `test_cases/<name>/` with the mission, meta.json, manifest.json and TEST_NOTES.md. test_cases is the folder for verified evidence only.
  - It then copies the mission into the real game Missions folder whenever `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption` exists. It does on this machine.
  - The README and GUIDE do not mention the test_cases side effect or the `manifest` and `notes` parameters.
- Repro: r2/consumer.py, with `ROOT` and `GAME_MISSIONS` redirected to scratch, produced `<ROOT>/test_cases/consumer_mission/...`.
- Fix: add `install(name, mission, missions_dir=None)` that writes only `<name>/<name>.json` and `meta.json`, and point GUIDE §2 to it. Keep `write()` for the test generators.

### M6. The test suite does not pin what it claims to (mutation results on a scratch copy)
- Survived, with 299/299 still passing:
  - `ships-clear-of-land` radius changed from 100 to 40 or to 300.
  - `max_terrain_height_within` step changed from 20 to 100.
  - `in_grid` ignoring z entirely, or with an open x maximum.
  - `vehicles-not-buried` threshold changed from -3 to -2.
  - `vehicles-clear-of-terrain` changed from +3 to +2.
  - The exclusion check ignoring the disabled and event filter.
  - Registry edits:
    - Clearing `disabled` on 3 mounts (SpecialFlarePod, ARM2_single, 57mmSideMount).
    - Clearing `requires_event_content` on 2 UFO mounts.
    - Removing the FastBomber1 1↔2 exclusion.
    - Deleting AFV8_APC from registries/vehicles.json.
- Why:
  - The test_16a/16b/17 expectations are recomputed from the same registry the validator reads, so they are tautological.
  - The recorded evidence counts are not asserted: 20/22/42 predicted refusals in the log, 44/46 vehicles and 13/14 aircraft spawned in test_11, and the test_15 ship-warning table (5 lost and 7 surviving flagged).
  - `units-inside-map-grid` is tested only at x=100000.
  - There are no tests between the thresholds, for example y = h - 2.5 or h + 2.5.
- Killed (these hold):
  - `vehicles-not-buried` changed to -4 or to `>=`.
  - `vehicles-not-over-water` thresholds.
  - `destroyer-in-water` threshold.
  - The coast threshold of 15 m.
  - Ships no longer counting as airbases.
  - Container type check.
  - `known_airbase`.
  - Terrain flipped north/south.
  - `in_bounds` shrunk by 1 m.
  - Loadout length, case and event-station checks.
  - Disabled mounts beyond the station count.
  - AI rule ignoring `playerControlled`.
  - Range and unverified output.
  - Supply rule.
  - Threshold `>=`.
  - Removing station options.
- The suite also asserts unverified or contradicted outcomes as correct: see H1, and "airbase entry with only UniqueName and faction" asserted clean, although the tested minimal entry also had `IsOverride: true`.
- Fix:
  - Assert the evidence counts with hard-coded numbers from the RESULTS files.
  - Add between-threshold cases.
  - Add an `in_grid` edge case in z.
  - Pin the test_15 and test_20 `ships-clear-of-land` offender sets.
  - Pin the set of vehicle keys that spawned in test_11 against registries/vehicles.json.

### M7. One bad field produces a misleading schema message that names valid keys
- Repro: r2/m/null_y.json, a vehicle with `globalPosition.y = null`.
- Output: besides the real error, `vehicles/0: Unevaluated properties are not allowed ('CaptureDefense', 'CaptureStrength', 'UniqueName', ...)`. This happens for any failing sub-property of a vehicle, ship or aircraft.
- Why it matters: an agent that acts on the message deletes valid required fields.
- Cause: `unevaluatedProperties: false` next to `allOf: [unitCore]`. When `unitCore` fails, its properties count as unevaluated.
- Fix: drop `unevaluatedProperties` errors for an instance path that has other errors, or flatten `unitCore` into each unit def with `additionalProperties: false`.

---

## LOW

### L1. Robustness of the CLI and library
- Deep nesting crashes the CLI:
  - Files: r2/cli/deep_100k.json, r2/cli/deep_in_missiles.json (50,000-deep array inside `missiles`).
  - Result: a RecursionError traceback from `load_mission`, because only OSError and ValueError are caught.
  - With `--json`, nothing is written to stdout.
- These inputs collapse the whole result to `rule_errors: [{"id": "*"}]` and throw away the schema errors:
  - 5000-deep nesting inside `missiles`.
  - An integer x = 10**400 (OverflowError in `math.isfinite`).
  - An unhashable MapKey part such as `{"Type": ["GameWorldPrefab"], ...}`.
- Fix: catch RecursionError in `main()`, and guard `_is_num` and `map_name_of`.

### L2. Requirements stated without evidence
- GUIDE §4 says "ships, containers and aircraft need CaptureStrength and CaptureDefense". The schema also makes `holdPosition`, `skill` and `waypoints` required for vehicles and ships.
- No test removed these fields from those categories. Only vehicles without capture fields were seen to spawn.
- So "need" and the resulting schema errors are untested. Either label them as editor shape or test them.

### L3. Grid edges
- `in_grid` is closed at x = x_min + columns·1000 and z = z_max - rows·1000. `grid.encode` treats those edges as outside and raises:
  - Terrain1 (80000, 0) and (0, -80000).
  - Terrain_naval (120000, 0).
- `grid.decode("Hj80\n")` is accepted, because the regex uses `$`, not `\Z`.
- `decode(ref, "Heartland")` gives a KeyError, and `decode(ref, {MapKey dict})` gives a TypeError. `resolve_map` exists but is not applied.
- `resolve_map({"Type": "None", "Path": "Terrain_naval"})` returns `Terrain_naval`, which the validator rejects. A bogus Path is returned unchanged.
- Fix: make the bounds half-open, use `\Z`, and call `resolve_map` inside `_grid`.

### L4. Not checked: all of these pass clean
- `objectives: []` (GUIDE: keep Mission Start).
- `restrictions.weapons` with an unknown mount key.
- An objective `Faction: "Martians"`.
- A building with `faction: "Martians"` or an unknown key. Unit factions are an enum, `placedObject` factions are a free string.
- A building 500 m underground or 5000 m up.
- A zero quaternion.
- A player or AI aircraft at y = -1000. Game code: AI ejects below sea level.
- Two `playerControlled` aircraft.
- Duplicate airbase entries with conflicting factions.
- Duplicate JSON keys (last one wins: `"type": "NotATank", "type": "MBT1"` is clean).
- A NUL or whitespace-only UniqueName.
- A short loadout list. The game fills it with defaults that are not in the registry, so an exclusive-station conflict with a default cannot be predicted (r2/m/darkreach_exclusive_short_list.json).

### L5. mission_builder
- `new_mission` silently sets `AIAircraftLimit` to 16 (the editor default is 6), against GUIDE §1 "sections you do not touch keep the editor's defaults".
- `vehicle_unit` has no rotation parameter.
- There are no ship, container, building or airbase helpers. Ships work through `vehicle_unit`, but the GUIDE does not say so.

### L6. test_25a gets the AI warning although an active Boscali objective kept the armed AI flying
- This is a warning-level false positive. The rule's description mentions the objective case, but the rule does not check objectives.

### L7. UTF-16 files are rejected
- PowerShell 5 `Out-File` writes UTF-16. The validator rejects it with "cannot read ... 'utf-8' codec". That is correct, but GUIDE §2 could say to write UTF-8.

---

## Sweep of the shipped missions against the recorded outcomes
53 missions were validated. Every error matches a recorded loss or refusal:
- test_04: 1 buried vehicle, the one destroyed at 9.8 s.
- test_11/12: 40 buried vehicles, plus RadarContainer1/SAMTurret1 and the UFO.
- test_14: probes B, C, G, I.
- test_15: 4 vehicles and 4 destroyers.
- test_16a/16b/17: disabled and event mounts, exclusive stations.
- test_20: 5 vehicles over water and 1 destroyer on land.
- test_21: the 6 `_all` aircraft.
- test_03/05/06: Spearhead.

All editor saves, test_13, test_19, Heartland-NativeAirbase and both examples are clean.

No missions that the evidence says worked get an error. Warning-level false positives:
- reserveAirframes = 10 range warnings in test_01-10, which ran. Documented.
- The test_25a AI warning (L6).
- `ships-clear-of-land` on ships that survived at 100 m offshore. Documented.

False negatives:
- test_23a, test_24a and test_24b are clean (H1).
- test_22d and the blank example (H2).
- test_13-row containers placed by the guide's own method (H3).

## What held up
- `validate()` never raised on 102 adversarial missions.
- Schema checks rejected:
  - null, wrong types and missing keys.
  - Unknown keys on units.
  - All 7 wrong MapKey forms. Rules are skipped and the error is reported.
  - JsonVersion "6".
  - A bogus playerMode.
  - Bool coordinates.
- NaN, Infinity and 1e400 are rejected. A file with a BOM loads.
- Exit codes are correct for single-file use: clean 0; warning 0; warning with `--strict` 1; unverified with `--strict` 1; error 1. `--json` gives the same codes, and its output parses.
- Rule boundaries, tested with mocked terrain, match their descriptions exactly:
  - y = h - 3 is an error; h - 2.9999 is not.
  - Heightmap 0 is an error; 0.0001 is not.
  - 15 m gives the warning; 15.0001 m does not.
  - h + 3 is clean; h + 2.9999 warns.
  - A destroyer at heightmap 0 passes; at 0.0001 it is an error.
- Terrain corners and edges match the raw pixels on both maps.
- The grid decode/encode round trip has 0 mismatches over all 25,600 + 38,400 cells, including the north-west corner point of each cell.
- Registries are consistent:
  - The 14 aircraft match between aircraft.json and aircraft-hardpoints.json.
  - Every station option is a known mount, and every mount is used on some station.
  - Exclusions are symmetric, and station indices are in order.
  - No key appears in two categories, and there are no case-only collisions.
  - Supply keys are a subset of aircraft and vehicles.
  - Every numeric field in the settings, environment and faction schemas has an editor range, and every range key exists in the schema.
- Loadout rules caught wrong case, wrong station, disabled mounts, event mounts with and without allowEventContent, and exclusive pairs. Entries beyond the station count are correctly ignored.
- Performance: 200 ships take 0.16 s; 20,000 vehicles take 12-16 s, with no hang.
