# Onboarding

How the pieces fit together. To build a mission, read `skills/nuclear-option-missions/SKILL.md`; this file is for understanding and extending the repository. `CLAUDE.md` and `AGENTS.md` (the same text) are what a terminal agent opened in the repository root reads first: they send it to SKILL.md and list the house rules.

## The tools

| Tool | Role | Built on |
|---|---|---|
| `tools/catalogUse.py` | The one place to look a value up and learn how to use it. `find` searches the catalog (and says what stands in for things the game does not have, such as a submarine or a tanker); `use` resolves a unit, weapon mount, weapon a unit carries, missile or pilot type, airbase, component, card, pattern, fact, unknown or rule and prints the facts (for a unit: each weapon's envelope and the sides and platoons the game gives its type) plus the exact `missionEngine.py` command that adds it (the examples are mined from the verified patterns); `guide` prints the whole vocabulary; `where`, `can` and `threats` answer position, airbase and "what reaches this point" questions; `map MAP` (also `overview`) prints the map in text with an ASCII map (`tools/overview.py`) and `places MAP` lists its named places and regions | `places.py`, `overview.py`, `nomlib/catalog.py`, `nomlib/factions.py`, `nomlib/library.py`, `nomlib/capability.py`, `nomlib/analysis.py`, `terrain.py`, `grid.py` |
| `tools/missionEngine.py` | Builds a named mission. A mission is a folder `work/NAME/` holding `spec.json` (written whole with `build NAME --spec FILE`, or edited with `new`, `add`, `set`, `remove`) and `NAME.json` (what `build` writes). After each edit the engine trial-compiles the spec and says what is still missing. `plan` checks the spec's plan (`intent.plan`, the threat list) alone, before anything is placed; `build` compiles and verifies; `install` copies a passing mission to the game; `ops` edits finished mission files; `sweep` builds variants. `add` and `set` refuse an entry with a problem of its own; every problem carries a path, a rule id and a one-line fix (`--json` on `build`, `new`, `add`, `set`, `plan`) | `nomlib/compile.py`, `nomlib/plan.py`, `nomlib/loadouts.py`, `nomlib/problems.py`, `nomlib/ops.py`, `nomlib/builder.py`, `install.py` |
| `tools/verification.py` | Checks a mission and reports PASS or FAIL with metrics. Runs the schema, the rules, the reference check, the graph analysis and the playable check (units, someone to fly, an ending), then counts units per kind, type and side (BLUFOR = Boscali, OPFOR = Primeva), triggers, outcomes, airbases, how the mission ends and its timeline. Adds heuristic PLAYABILITY findings that never fail a mission | `validate_mission.py`, `nomlib/graph.py`, `nomlib/analysis.py`, `nomlib/ops.py` |
| `tools/roads.py` | The game's road network as a graph (`world/features.json`): the shortest way by road between two points (length, grade, metres on bridges) and where a column stands on the road; used by `route.py`, `compose.py column` and the compiler's route legs | `tools/places.py` |
| `tools/route.py` | Plans a ground route: by road when one joins the ends, else (or with `--off-road`) over the ground grid: land above 15 m (a design margin), no step steeper than `--max-slope` on a 200 m grid, thinned to spec waypoints | `terrain.py` |
| `tools/compose.py` | Writes the tedious parts of a spec: `site` (air defence in depth around one objective or a group of them, `--targets` and `--avoid` ids), `sites` (a budget: N sites of one type in an area at least D m apart, placed as far as they fit and reported placed against asked), `column` (a routed convoy), `front` (faction settings for the game's own AI); `site` and `front` take their types from the faction's own platoons (`registries/faction-use.json`); `phases` (chained objectives) is called from Python only (`tests/test_compose.py`; no example uses it yet) | `route.py`, `nomlib/factions.py`, `nomlib/defaults.py` |
| `tools/evaluate.py` | Scores a built mission against an evaluation case (`eval/cases/`): the share of expectations met, and for a failure its bucket (schema, spatial, referential or intent, from each problem's rule id: `nomlib/problems.py`). `--batch DIR` scores a whole run: the pass rate per rung and the failures per bucket | `nomlib/intent.py`, `verification.py` |
| `eval/run.py` | The evaluation runner: drives an LLM (Anthropic, any OpenAI-compatible endpoint, or `claude -p`) through the repository's own tools on the cases, logs every turn and scores each case with `evaluate.py` | `evaluate.py` |

## The pipeline

1. **Plan, then spec.** The plan (`intent.plan`) lists what the request asks for, entry by entry, each with where and why in the request's words; `missionEngine.py plan` checks it alone (`nomlib/plan.py`). The spec is a short JSON description: `map`, `player`, `airbases`, `units` (each naming its plan entry with `for`), `events`, `intent`. A pattern (`library/patterns/`) is a complete example; `sam_site` is in plan form.
2. **Compile** (`tools/nomlib/compile.py`). Each spec block is a *component* (`library/components/`) that knows which mission fields it writes. The compiler starts from the editor's blank mission (`examples/empty-mission-both-factions.json`, loaded by `tools/nomlib/builder.py`), adds units, objectives and outcomes, resolves positions (coordinates, grid references, "near this airbase", "12 km from Maris Airport on bearing 315", "2 km ahead of this unit", "any safe land or water near here, clear of these units"), builds loadouts from role presets (`nomlib/loadouts.py`: air, strike, sead, antiship, from each aircraft's own stations), and checks the result.
3. **Verify.** `build` also prints what the compiler recorded (RELIES ON: untested components and unknowns; PLACEMENT: each unit's final position, auto moves and route legs) and compares the mission with the spec's `intent` block (`nomlib/intent.py`, the same format as an evaluation case's `expect`). `tools/nomlib/analysis.py` estimates playability from the catalog and the ground grid: rounds against required targets, threats to units whose loss means Defeat, player waypoints inside enemy air defence, events that can never fire. `tools/validate_mission.py` applies the schemas (`schema/`), the cross-field rules (`rules.json`), the editor's value ranges and the terrain (`world/`). `tools/nomlib/graph.py` follows the objectives and reports what starts when and what can never happen. `verification.py` combines them and adds the metrics.
4. **Edit** a finished mission with `missionEngine.py ops` (`tools/nomlib/ops.py`). Each operation re-validates and refuses to write a change that makes the mission invalid.
5. **Brief** (`missionEngine.py brief NAME`, `tools/briefing.py`): the player's one-page briefing. The engine derives the facts (targets, phases, time limit, opening calls, threats, weapon ranges, the map drawn by `tools/briefmap.py`, the planned times from `tools/timeplan.py`, which also suggests the time limit in a build) from the spec and the built mission; the agent writes the words in `work/NAME/brief.json` (`--draft` prefills it); the page is one of three templates in `templates/briefings/examples/` (Basic, Standard, Full) and a headless Chrome or Edge checks that it fits one sheet. `templates/briefings/DESIGN_SPEC.md` is the contract.
6. **Install / export** (`missionEngine.py install NAME`, through `tools/install.py`) writes the game's Missions folder (when the game's data folder exists) and `exportedMissions/<name>/` in the repository, both by default; `--to game` or `--to local` writes one. When the game is not found it says so and writes `exportedMissions/` only. It refuses a build older than its `spec.json` (build again), a mission that fails verification unless `--allow-fail` is given, and a `--as` name Windows cannot use; it never overwrites, moves or deletes a folder it did not write or that was edited since (install under another name with `--as`). A briefing that is not current is not copied, and an older one in the export is removed. `python tools/paths.py` prints where the game's folders were found; the environment variables below move them.

## Where the game's files live

`python tools/paths.py` prints the folders it found on this machine and whether each exists; the defaults below come from `tools/paths.py`. Documents and examples write them relative to your profile (`%USERPROFILE%` in cmd, `$env:USERPROFILE` in PowerShell, `~` in bash), never a specific user.

| What | Default (Windows) | Override |
|---|---|---|
| Game data folder | `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption` | `NO_GAME_DATA` |
| Installed missions (`install` writes here) | `<game data>\Missions\<name>\` | follows `NO_GAME_DATA` |
| Mission Editor saves | `<game data>\MissionEditor\<name>\` | follows `NO_GAME_DATA` |
| Temporary missions | `<game data>\TempMissions\` | follows `NO_GAME_DATA` |
| Tacview replays (ACMI), the game's own recorder (since 0.35; turn on auto-start recording in the game's Tacview settings) | `%USERPROFILE%\Documents\Tacview\` | the game's custom export path setting |
| Replays of the retired NOBlackBox mod (before 0.35) | `<game data>\Replays\` | follows `NO_GAME_DATA` |
| Game log | `<game data>\Player.log` (previous run: `Player-prev.log`) | follows `NO_GAME_DATA` |
| Game install (`Assembly-CSharp.dll`, `.assets`) | read from the `Mono path[0]` line of `Player.log`, else `C:\Program Files (x86)\Steam\steamapps\common\Nuclear Option` | `NUCLEAR_OPTION_DIR` |
| Steam Workshop missions | `<Steam library>\steamapps\workshop\content\2168680\<item id>\` (`2168680` is the game's Steam app id; each item holds the mission `.json`, `meta.json`, `workshop.json`) | none; copy the folder before analysing it |

A Steam library on another drive changes the install and workshop rows; set `NUCLEAR_OPTION_DIR` for the install. Never modify files under `steamapps`; copy what you analyse into a git-ignored folder such as `analysis/`.

### Environment variables

Every variable the tools read, in one place. None is needed for ordinary use; the tests and `eval/run.py` set several to keep their files apart from yours.

| Variable | What it changes | Default |
|---|---|---|
| `NO_GAME_DATA` | the game's data folder (Missions, Replays, `Player.log`) | `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption` |
| `NUCLEAR_OPTION_DIR` | the game's install folder (maintainer tools in `tools/extract/`) | from `Player.log`, else the Steam default |
| `NO_WORK` | where missions are built (`work/`) | `work/` in the repository |
| `NO_OUT` | the local export (`exportedMissions/`) | `exportedMissions/` in the repository |
| `NO_LOGS` | the session logs (`logs/`) | `logs/` in the repository |
| `NO_LOG` | `1` turns the session log off | on |
| `NO_RUN` | pins a session to a named run of the log (same as `--run NAME`) | the shared current run |
| `NO_HIDE_PATTERNS` | pattern names (comma-separated) that `list`, `use`, `search`, `guide` and `new --pattern` leave out; `eval/run.py` sets it to the case being run | none |
| `NO_LOG_IDLE_MIN` | minutes without an entry before the log starts a new run | 120 |
| `NO_BROWSER` | the Chrome or Edge executable that checks a briefing fits one sheet | the usual install locations, then `PATH` |
| `NO_VERSION_FILE` | this repository's `VERSION` file (`tools/version.py`) | `VERSION` in the repository |
| `NO_LEDGER_FILE` | this repository's `LEDGER.json` (`tools/ledger.py`) | `LEDGER.json` in the repository |

## Where the knowledge lives

| What | Where |
|---|---|
| Mission file shape | `schema/*.schema.json`, `schema/editor-ranges.json` |
| What breaks a mission | `rules.json` (the built mission's rules) and `tools/nomlib/problems.py` (the spec's); `python tools/verification.py --list-rules` lists both, `--explain ID` explains one |
| Unit, weapon and airbase keys, names, classes, numbers | `catalog/catalog.json` (search with `catalogUse.py find`, `use`); `catalog/catalog-rules.json` holds the search aliases |
| Loadout stations | `catalog/catalog.json`, aircraft entries (`stats.stations`) |
| Native airbases, AI landing observations, which side uses each unit type in the game's own files | `registries/` |
| Map keys, grid, ground heights, roads and runways | `world/` (`tools/grid.py`, `tools/terrain.py`, `tools/maps.py`) |
| Named places and regions, map pictures | `world/places.json` (`tools/places.py`; rebuilt by `tools/extract/places.py --missions DIR` from the terrain, the features and the 45 built-in missions), `world/maps/*.png` (`tools/extract/render_maps.py`) |
| The spec vocabulary (triggers, actions, units) | `library/components/` |
| What each mission field means | `library/entities/` |
| Behaviour seen in the game, or read in its code (status `code`, with the game version) | `library/facts.json` |
| What is not known | `library/unknowns.json` |
| The player's briefing: templates, schema, design | `templates/briefings/` (`DESIGN_SPEC.md`, `brief.schema.json`, `examples/`) |

`catalog.json` holds only what the game's own files give. The agent never regenerates it; after a game update a maintainer runs `python tools/extract/catalog_extract.py --snapshot FILE` (prints how the game differs from the catalog, field by field) and then `--write` (rebuilds every section, keeping the composed summaries of mounts the game gives none), then `catalog_check.py`. Keep the snapshot file outside the repository: it is game data. Its sections: the unit lists a spec places, the `missiles` and `pilots` types of a mission file's lists of those names and the weapon mounts. The native airbases are not stored there: `nomlib/catalog.py` composes them at load from `registries/airbases.json` (key, the name the game shows, centre, map) and `registries/ai-airbase-landings.json`, so an airbase's name, centre and map live in one file. Each entry's `description` (the sentence that restates its cost, rank, speed, weapons and ranges, which `find` ranks on and `search` prints) is composed at load too (`describe`), so no value appears twice in the file. A thing's class (`category`) and its search keywords are derived at load by `nomlib/catalog.py` from those fields and `catalog/catalog-rules.json`, and so are the weapons units carry (kind `armament`, one per weapon name, with each carrier's envelope).

For maintainers only (the agent never runs it): `python tools/extract/catalog_check.py` compares the catalog field by field with a local game install (the Encyclopedia, the WeaponInfo and WeaponMount assets, the unit prefabs, and the faction platoons in `registries/faction-use.json`; about 7,500 values). It reads the game read-only with UnityPy (`requirements-extract.txt`), writes nothing, never runs in CI or the tests, and exits 1 when something differs beyond the expected differences it names: descriptions composed for mounts the game gives none (the ECM pod, the tail hooks), scenery's value kept only as `stats.cost`, and the game's disabled content, which the catalog leaves out. Run it after a game update.

Also for maintainers: `python tools/extract/places.py --missions DIR` rebuilds `world/places.json` (regions derived from the ground grid; names from the map prefab's airbases and the 39 built-in missions, each place marked `game` or `repository label`, with its evidence; a place named only in mission text is anchored by a named place and its quote is checked) and `python tools/extract/pylons.py` writes each aircraft station's pylon count (`stations[i].pylons`, the hardpoints of its hardpoint set; `catalog_check.py` compares it) and `python tools/extract/render_maps.py` redraws `world/maps/*.png` (numpy and Pillow, `requirements-extract.txt`); `python tools/extract/render_banner.py` redraws the README banner `docs/banner.png` from the same grid.

The numbers the tools assume where the game gives none (the 300 m attack height, the 150 m/s cruise speed, the 300 s rearm turnaround, the 5,000 m AGL air-start default, the aircraft mix of `compose front`) are in `tools/nomlib/defaults.py`, each marked as a design default or a measurement with its source.

## Conventions

- **Do not invent fields.** The game ignores fields it does not know, so a typo does nothing silently and "it loaded" does not prove a field name. Look every key up.
- **Levels.** A rule at `error` was seen to make the game refuse or drop the mission; `warning` is an editor constraint or a precaution. A component with status `not tested` was never seen to work.
- **Names are unique inside a list**, and every name an objective lists as an outcome must exist, or the game refuses the mission.
- **The tools are run from the repository root** as `python tools/<name>.py`. Each documents its usage with `--help`; a failed check or build exits 1 and invalid usage exits 2.

## Checking a behaviour in the game

Facts come from play. A question the game's code answers can be recorded as a fact with status `code` and the version read (write the conclusion, never the code); it stays open in `library/unknowns.json` until a flight shows it. To settle an unknown:
1. Build a small test mission with the tools (keep its spec, or a Python script that writes it, under `work/`, which is not tracked), one variable per site or per time window. Spawning and removing units on timers (`spawn` and `remove` actions) tests one setup at a time in a single run. Combine many tests in one mission, with at most one test that can end it. Give every test objective its own held-back marker unit (`MK <event id>`, spawned by the event): the replay records no objectives or messages (facts `replay.recorder-events`, `replay.builtin-recorder`), so the marker's first appearance is when the objective completed. Count weapons per pylon on the sheet: a station of two pylons carries its mount twice (`catalogUse.py use AIRCRAFT` and the build's note on what the player carries give the totals). Put the owner's task sheet next to the installed mission as `exportedMissions/NAME/TESTS.html`: steps with checkboxes, fields for what they see, answers saved in the browser and a Download/Copy results button.
2. Install it and have it played. With auto-start recording on (the game's Tacview settings), the game records a Tacview replay of every run in `%USERPROFILE%\Documents\Tacview` (fact `replay.builtin-recorder`): every unit's track by its unit key, every weapon fired with its target lock, ejected pilots, and "destroyed" messages for buildings. A faction is a colour (Violet Boscali, Orange Primeva, Grey other). The replay clock does not start at 0: mission time is replay time minus the first frame (`unk.recorder-clock`). While the mission runs the file is a readable `.tmp.acmi`; it is zipped when the mission ends.
3. Read the replay for the units and the time window in question, and check that the run could answer the question (the target was in range, in sight and alive long enough) before concluding. Match replay objects to the mission's units by type and starting position. A vehicle, aircraft or ship that is destroyed or removed only leaves the recording; what the player saw tells which (older NOBlackBox replays gave units removed by `remove` a "destroyed" message). `Player.log` (next to `Missions`) adds a few objective lines, such as `[CrashAircraftObjective] Eject ...` and `FinishGame`.
4. Record the result in `library/facts.json` (what was seen, and in how many runs), update or close the entry in `library/unknowns.json`, and change the docs, rules or checks that depend on it.

## Session logs

`tools/sessionlog.py` keeps a readable record of how each mission was made, in `logs/` (git-ignored; `NO_LOGS` moves it). It is grouped by mission and split into runs, one per working session:
- `logs/<mission>/index.md`: one line per run, with the request, the final message, tool calls and failures, `--why` coverage, the last build (PASS/FAIL and the mission's SHA-256) and the export count;
- `logs/<mission>/<run>/conversation.md`: the human's messages and the agent's visible replies, questions, answers and final message, written with `missionEngine.py log KIND TEXT`;
- `logs/<mission>/<run>/tool_calls.md`: every run of the three tools with the agent's `--why` reason, exit code, duration, an output excerpt, and for build and export the status and the mission's SHA-256. Written by the tools;
- `logs/<mission>/<run>/run.jsonl`: the same events, one JSON object per line, for scoring.

When a run starts:
- with `missionEngine.py log start [TITLE]`;
- on a `log user` that follows a `log final`;
- on the first entry;
- after `NO_LOG_IDLE_MIN` minutes without an entry (default 120).

Two sessions in one repository stay apart when each passes `--run NAME` (or sets `NO_RUN`); otherwise they share the run named in `logs/.current.json`. A run begun before any mission exists waits in `logs/_unassigned/` and moves under the first mission a command names.

Keeping, exporting and listing:
- Runs are never overwritten, and `new --force` and `delete` leave them alone.
- `missionEngine.py logs [NAME]` lists runs with their stats. `--keep N` or `--older-than DAYS`, with `--yes`, prunes old runs (the current run is never removed).
- A local export copies the logs (`--logs all` by default, `latest`, or `none`) and keeps them current; the game's folder never gets them.
- Recorded command lines use Windows quoting on Windows.
- `NO_LOG=1` turns logging off.

## Tests

`pip install -r requirements-dev.txt`, then `python -m pytest` from the repository root. The suite builds every pattern, compiles the `use` fragment of every catalog unit and weapon mount, runs the documented commands, a full build-and-install cycle and bad input. It redirects `work/`, `exportedMissions/`, `logs/`, the backup folder and the game folder into a temporary directory. `python -m pyflakes tools tests eval` is the lint step. `python tools/check.py` runs both, exactly as CI does; `--py 3.10` or `--ci` (every version CI uses) runs them through uv on other Pythons. CI is one workflow, `.github/workflows/ci.yml`: `check.py` on Python 3.10 and 3.13 for every pull request and push to `main`, then the version bump. Add a test with every new component, rule or fix.

## This repository's own version, and the pre-push ledger

This is about the state of the repository itself (this tooling), not a mission's version.

**Version** (`VERSION` at the repo root, `tools/version.py`): `major.minor.incremental`.
- `incremental` is bumped automatically by 1 on every push to `main` that passes its checks, by the `version` job of `.github/workflows/ci.yml` (`python tools/version.py bump incremental`, pushed back with the workflow's token; GitHub starts no workflow from such a push, so it cannot loop).
- `incremental` is capped at 9: the push that would make it 10 instead bumps `minor` by 1 and resets `incremental` to 0 (`1.4.9` -> `1.5.0`, never `1.4.10`).
- `major` (a large, breaking-shaped change) and `minor` (a new feature or sizeable change not worth calling major) are uncapped and are bumped by judgment, with `python tools/version.py bump major` or `bump minor`, as part of the commit that earns the bump. `python tools/version.py show` prints the current version.

**Ledger** (`LEDGER.json` at the repo root, `tools/ledger.py`): a short-lived list of what has been done since the last push to this repository (not a mission's own content). Each entry keeps the id it was given even after older entries are removed, so "entry #7" stays #7.

```
python tools/ledger.py add "fixed the timebar label overlap"      # add an entry, prints its id
python tools/ledger.py list [--json]                              # everything in the ledger, oldest first
python tools/ledger.py find QUERY [--json]                        # entries whose id equals QUERY, or whose text contains it (case-insensitive)
python tools/ledger.py remove ID [--json]                         # remove one entry by id
python tools/ledger.py clear [--json]                              # remove every entry
```

**The rule**: once a commit+push lands, the ledger for it is empty. In practice that means `python tools/ledger.py clear` is the last step before `git commit`, with the now-empty `LEDGER.json` staged and included in that same commit — not a separate step after pushing, and not a git hook (a pre-push hook fires too late to get the clear itself into the pushed commit). So anyone reading `LEDGER.json` on `main` is always looking only at work that has not been pushed yet.

**Always do this when working on this repository itself** (not a mission): before starting anything beyond a one-line fix, write out a task list for it (the IDE's task-list widget, or a plain numbered plan if none is available) so the plan is visible before code changes start. As each piece of real work finishes, add one short entry to `LEDGER.json` with `ledger.py add` describing it. Right before `git commit`, run `ledger.py clear` and stage the emptied `LEDGER.json` into that same commit, then push. This is standing practice, not something to ask about each time.

## Evaluation

`eval/cases/` holds the requests a correct agent must turn into missions, each with an `expect` block (the `intent` format) and a `rung` (5 trivial, 10 mixed, 10 hard). A case with `"status": "draft"` has not been reviewed by the owner yet: it is reported apart and `--no-drafts` leaves it out. `eval/fixtures/<case>.spec.json` are hand-written specs that prove a case can be met with today's tools; `tests/test_eval.py` builds each one and checks that it passes.

`tools/evaluate.py CASE MISSION` scores one mission; a failure falls in one bucket (schema, spatial, referential or intent; the docstring gives the rules). `eval/run.py` runs a model on cases through four tools that wrap the command line (`catalogUse`, `missionEngine`, `read_file`, `write_file`), writes `eval/runs/<run>/<case>/` (git-ignored: `transcript.jsonl`, `files/`, `work/`, `result.json`) and ends with `evaluate.py --batch` on the run. A pattern named like the case being run (`branch_recover`, `timed_waves`) is hidden from the agent for that case (`NO_HIDE_PATTERNS`, and `read_file` refuses its file), so a case is not met by copying it. Providers, limits and what the `claude -p` adapter lacks are in `testPromptGuide.md`. The tests run it offline with a scripted fake provider.

## Extending it

- A new unit or weapon: add it to `catalog/catalog.json` with the same fields as its neighbours, from the game's files, and run `tools/extract/catalog_check.py` against a game install.
- A new spec block: add a component under `library/components/` and handle it in `tools/nomlib/compile.py`.
- A new check: add a rule to `rules.json`; see the existing entries for the expression form.
- A newly observed behaviour: add a fact to `library/facts.json`, and update or remove the matching entry in `library/unknowns.json`.
