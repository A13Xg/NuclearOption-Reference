# Nuclear Option Mission Reference

Reference data, schemas, a validator and a framework for generating Nuclear Option (JsonVersion 6) missions programmatically and with agents. Verified on game version 0.34.1 (build hash 3413400940, Unity 2022.3.62); re-run the tests and `tools/survey_missions.py` after a game update.

**Start here:** `INDEX.md` (the map of everything, generated), `ONBOARDING.md` (taking over the project), `skills/nuclear-option-missions/SKILL.md` (using the framework), `GUIDE.md` (every verified fact), `ROADMAP.md` (done, and what is still open).

| Path | Contents |
|---|---|
| `INDEX.md`, `library/index.json` | The index of the repository (`python tools/index.py`; search with `python tools/nom.py index TEXT`) |
| `ONBOARDING.md`, `GUIDE.md`, `ROADMAP.md` | Taking over; how to build, install and check a mission; done and open |
| `skills/nuclear-option-missions/SKILL.md` | How an agent creates, edits, checks and bulk-generates missions |
| `library/` | The framework's database: entity cards, components, patterns, facts with evidence, unknowns, relations; `DESIGN.md` explains it |
| `schema/` | `mission.schema.json` and the settings, environment and faction schemas; `editor-ranges.json` (ranges of the editor's controls) |
| `registries/` | Valid type keys with display names (aircraft, vehicles, ships, buildings, scenery, containers), native airbases, hardpoint stations, weapon mounts, and which aircraft types were seen to land where |
| `world/` | Map keys, the grid reference system, terrain heightmaps and a **separate, unverified** catalog of built-in scene instances (`world/builtins/`) |
| `rules.json` | Cross-field rules with a level (`error` = seen in the game, `warning` = editor constraint or precaution) |
| `examples/` | A blank editor-saved mission, one with units, one with an objective chain |
| `candidates/` | Unverified extractions and behaviours read only from the game's code (not product) |
| `tools/` | Scripts (below) |
| `tests/`, `test_cases/` | `pytest` entry point; the evidence: sessions 1-22 and the discovery phase (`INDEX.md` lists every folder) |

Only verified behavior is promoted into the authoritative game rules and facts. Unverified code extractions live in `candidates/`; experimental evidence lives in `test_cases/`. **Exception, clearly isolated:** `world/builtins/` contains external scene-observation snapshots marked `external-survey-not-game-verified`, and must not be treated as authoritative mission objects or rules.

## Inspecting built-in map structures

`python world/builtins/catalog.py --check` validates the recorded survey snapshots; `python world/builtins/catalog.py --map Terrain1 --near 1000 2000 --radius 3000 --json` reports nearby map-provided structures. These are **not mission-authored objects** and must not be serialized into missions. See `world/builtins/README.md`, `world/builtins/INDEPENDENT-AUDIT.md` and the categorized `ROADMAP.md` section 3 for provenance and verification limits.

## Validating a mission
`pip install -r requirements.txt`, then `python tools/validate_mission.py <mission.json> [...]` (`--json` for machine output, `--strict` to fail on warnings, `--list-rules`, `--explain ID`). From Python: put `tools/` on `sys.path`, `from validate_mission import validate`, `validate(mission_dict)`; it never raises. The result lists schema errors, broken error-level rules and warnings (naming the units involved), values outside the editor's ranges, and units outside the terrain data.

## Tools
Run as `python tools/<name>.py` from the repo root. `python tools/paths.py` prints where the game's folders were found (override with `NO_GAME_DATA`, `NUCLEAR_OPTION_DIR`, `NO_WORKSHOP`, `NO_ARCHIVE`). The full list with one line each is in `INDEX.md`.
The tools document `Usage:` and use argparse. `--help` exits 0, invalid usage exits 2; checks exit 1 on a problem. Tools that support `--json` return machine-readable results. Session names are positional. Index ids use `kind:name`, and document ids are `doc:<path without .md>`.
- **Framework:** `nom.py` is the one command line (look up entities, components, facts, unknowns and the index; `compile` a spec into a checked mission; `check`, `graph`; `ops` to edit; `sweep` for bulk generation); the code is `tools/nomlib/`; `index.py` builds the index.
- **Check and build:** `validate_mission.py`, `mission_builder.py` (unit, objective and outcome builders; placement helpers check the terrain), `install.py` (the only writer into the game's Missions folder; it never overwrites a folder it did not generate), `grid.py`, `terrain.py`, `mission_diff.py`, `build_example.py`.
- **Run and read the game:** `sessionlib.py` holds shared generator helpers; `session.py run SESSION --headless` stages, runs, reads and removes a test session, while `session.py read SESSION` writes `results.json` after play. `gen_session*.py` define the missions; `headless.py SESSION` runs staged missions with no window or input and appends each log and replay name to `headless.json`. `check_session.py`, `check_run.py`, `acmi_check.py`, `acmi_objects.py`, `gamelog.py` read the results; `evidence.py` copies logs and replays to an archive outside the repo before the game rotates them; `survey_missions.py` surveys editor-written missions.
- **Need the installed game:** `extract_game_data.py` (UnityPy; default writes candidates and `candidates/extraction-build.json` with build and file hashes, `--check` compares without writing), `decompile_game.py` (ilspycmd; the decompiled source goes to a temp folder outside the repo), `promote_loadout_registries.py`. `build_example.py --check` compares generated examples; `--write` rewrites them.
- **Tests:** `python tools/test_validator.py`, `python tools/test_tools.py`, `python tools/test_framework.py`, or `pytest -q` for all; each exits 1 on a failure.

## What is covered and what is not
Covered (seen in the game): mission settings, environment and faction fields; keys of 14 aircraft, 44 vehicles, 8 ships, 8 containers, 22 buildings and 38 scenery items; hardpoint stations and mounts of all 14 aircraft; placement of vehicles, ships and containers; the grid on both maps and the heightmaps (accuracy in `world/terrain/terrain.json`); what loads and what aborts; objectives and outcomes (all types run except as listed in `ROADMAP.md` section 2); AI landing and carrier behaviour; airbase capture; the framework's triggers and actions (statuses in `library/components/`).

Not covered: the 33 unconfirmed items in `ROADMAP.md` section 2 (also `python tools/nom.py list unknowns`). Altitude (`y`) is checked only for being finite, apart from the terrain rules for vehicles, ships and containers. The grid is larger than the terrain data: units outside the data are reported and the terrain rules are not applied to them. Display names are the game's own; names of containers and of most mounts were not seen in a replay or log. Rules at `warning` level are constraints the editor enforces or precautions; the mission may still run.
