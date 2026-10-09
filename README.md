# Nuclear Option Mission Reference

Reference data, schemas and a validator for generating Nuclear Option (JsonVersion 6) missions programmatically. Start with `GUIDE.md`.

| Path | Contents |
|---|---|
| `GUIDE.md` | How to build, install and check a mission |
| `schema/` | `mission.schema.json` (root structure and unit shapes) and the settings, environment and faction schemas it references; `editor-ranges.json` (ranges of the editor's controls) |
| `registries/` | Valid type keys with display names: aircraft, vehicles, ships, buildings, scenery, containers; the supply list (keys); the native airbases of both maps (names); the ship types that register as airbases and the ones AI aircraft were seen to rest on; per-aircraft hardpoint stations with their option lists; weapon mounts with `disabled` / `requires_event_content` flags |
| `world/` | Map keys, the grid reference system (`coordinates.json`), terrain heightmaps (`terrain/`) |
| `rules.json` | Cross-field rules with a level (`error` or `warning`) |
| `examples/` | A blank editor-saved mission, a mission with a player and an AI aircraft, two vehicles, two ships and a container (`heartland-units.json`), and one with an objective chain (`objective-chain.json`) |
| `tools/` | See below |

Verified on game version 0.34.1 (build hash 3413400940, Unity 2022.3.62) with the NOBlackBox recorder 0.3.8.5 loaded through BepInEx 5.4.23.5 (the replays come from it). Re-run `tools/survey_missions.py` and the test suite after a game update. Only verified material is kept in these folders. Unverified extractions from the game files live in `candidates/` and test evidence in `test_cases/`; the pre-verification documentation of the project's first phase was retired in the review of 2026-10-08 (it contained errors; it is in the project's git history and the local archive).

## Validating a mission
`pip install -r requirements.txt`, then `python tools/validate_mission.py <mission.json> [...]` (`--json` for machine output, `--strict` to fail on warnings). From Python: put `tools/` on `sys.path`, `from validate_mission import validate`, `validate(mission_dict)`; it never raises. The result lists schema errors, broken error-level rules and warnings (naming the units involved), values outside the editor's ranges, and units outside the terrain data. `python tools/test_validator.py` runs the validator's regression tests.

## Tools
Run scripts as `python tools/<name>.py` from the repo root (they import each other). `python tools/paths.py` prints where the game's folders were found (override with `NO_GAME_DATA`, `NUCLEAR_OPTION_DIR`, `NO_WORKSHOP`, `NO_ARCHIVE`).
Needs only this repo: `validate_mission.py` (`--list-rules`, `--explain ID`, several files, `--json`, `--strict`), `grid.py` (grid reference to x, z and back), `terrain.py` (`height_at`, `in_bounds`, `max_within`, `is_open_water`, `is_flat_land`, `distance_to_land`), `mission_builder.py` (builds unit, objective and outcome objects; `place_vehicle` / `place_ship` check the terrain; `install()` goes through `install.py`, which never overwrites a folder it did not generate or one that was re-saved in the editor), `build_example.py`, `mission_diff.py` (pairs list items by name), `promote_loadout_registries.py` (checks the two loadout registries against the candidates; `--write` rewrites them).
Tests: `python tools/test_validator.py` (validator, schema, registries) and `python tools/test_tools.py` (replay reader, game-log reader, install guard, builder, survey, diff). Both exit 1 on a failure.
Read a game run: `check_run.py <mission>` (game log, replay fates with the sufficiency report, and the test's manifest when it has one), `acmi_check.py` (a targeted look at one object in a replay), `acmi_objects.py` and `gamelog.py` (the readers behind them), `evidence.py` (copies logs and replays to the archive outside the repo with hashes before the game rotates them: `archive`, `verify`, `list`), `survey_missions.py` (shape statistics over editor-written missions; skips AI-written ones), `extract_terrain_samples.py`.
Need data that is not in the repo: `extract_game_data.py` (the installed game; UnityPy), `decompile_game.py` (the installed game and ilspycmd; writes the decompiled source to a temp folder outside the repo, stamped with the hash of the game's code, for reading game logic when a behaviour cannot be settled by tests).
The one-off generators and checkers of the discovery phase were retired; see `test_cases/TOOLS_RETIRED.md`.

## What is covered
Checked in the game: mission settings, environment and faction fields (labels, enums, defaults); keys of 14 aircraft, 44 vehicles, 8 ships, 8 containers, 22 buildings and 38 scenery items (buildings and scenery with only the four required fields); hardpoint stations and weapon-mount keys for all 14 aircraft, including which mounts the game refuses and which stations exclude each other (as shown in the Mission Editor); placement of vehicles, ships and containers; the grid reference system on both maps; the terrain heightmaps (accuracy in `world/terrain/terrain.json`).

Display names are the game's own names. Those that appeared in replays or the game log matched: aircraft, vehicles, ships, buildings and scenery names, and the 12 mounts the log named. Names of containers and of most weapon mounts were not seen in a replay or log.

## What is not covered
- Buildings and scenery: the effect of `capturable`, `factoryOptions`, `indestructible` and the capture fields is not known (the game accepts them); whether a given `y` puts them on the real ground depends on the heightmap's accuracy.
- Objectives and outcomes beyond `Mission Start`, `StartObjective`, `ReachWaypoints` and, once each, `DestroyUnits` and `SpawnUnit` (the schema lists the fields the editor writes for the other types; their effects were not run), AI orders and waypoints, runways and aircraft ground starts, missiles, pilots, capture and economy behaviour. Airbases: the editor's entry shape and the effect of setting an owner are recorded; giving an Ignus Archipelago airbase to a faction (its 9 names are listed, from the game log), runway and service-point data, and which fields the game requires are not known.
- AI aircraft placed in the air with no orders eject within about 20 s unless their faction owns a suitable airbase or an objective gives them a position; see `GUIDE.md` section 4 and `test_cases/block07_runs/RESULTS.md`. Which helicopters and VTOLs land where, and why one utility helicopter and one aircraft on the ground were lost, are not settled.
- Loadouts: the Mission Editor's behaviour is recorded (stations shown empty, exclusive groups emptied, lists padded). What the game does in play with a wrong-station key, a wrong-length list and exclusive stations has not been observed. Behaviours read from the game's code but not yet seen are in `candidates/game-code-behaviours.md`; `test_cases/block10_review/VERIFICATION_PLAN.md` says how each will be settled.
- The grid is larger than the terrain data (see `world/terrain/terrain.json`); units there are reported as outside the terrain data and the terrain rules are not applied to them.
- Altitude (`y`) is checked only for being a finite number, apart from the terrain rules for vehicles, ships and containers.
- Rules at `error` level describe something seen in the game; rules at `warning` level are constraints the Mission Editor enforces, values the editor does not offer, or precautions about behaviour that has not been seen. The mission may still run.

## Credits
- Terrain heightmaps (`world/terrain/`) come from the Tacview asset pack for Nuclear Option by KopterBuzz (`KopterBuzz/NOBlackBoxTacviewAssets`), released for community use.
- Replays are recorded with NOBlackBox (Tacview recorder for Nuclear Option).
