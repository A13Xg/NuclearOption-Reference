# Review 7 (Opus): the tools, BEFORE the tools pass

Scope: all 35 scripts in `tools/` (4,243 lines), read in full except the bodies of `gen_block07_tests.py` t20-t25 and `test_validator.py` sections 2-4 (skimmed). README, ROADMAP, GUIDE, VERIFICATION_PLAN, review_2_tooling, OPUS_REVIEWS were read first.
Method: code reading; probes against the real replays and logs (read-only); a scratch re-parse of all 63 replays (`tmp/r7/carry.py`, `tmp/r7/rm.py`). The regression suite was run once: 668 passed in 9 s. `git status --porcelain -uall` had the same hash before and after the run. Nothing in the repo or the game folders was written.

---

## 0. The eight findings that matter most

| # | Sev | Finding | Evidence |
|---|---|---|---|
| 1 | **High** | **Re-running a generator destroys evidence, and the evidence is not in git.** `mission_builder.write()` and all 11 `gen_*` scripts overwrite `test_cases/<name>/` (mission, manifest.json, TEST_NOTES.md) with no check. Almost all of `test_cases/` is untracked (`??` in git status), so git cannot restore it. `python tools/gen_block07_tests.py` with no arguments rewrites tests 18a/18b, then crashes in t19 (see #3), so the overwrite is partial. The outputs are not reproducible either. t19 and `gen_placement_test.py` choose sites from "the newest Terrain1 replay". `gen_identity_test.py` and `gen_loadout_*.py` read `candidates/*.json`, which `extract_game_data.py` and `extract_terrain_samples.py` overwrite. A regenerated manifest can therefore differ from the mission that was actually run, and every `check_*` tool matches replays against that manifest. | code; `ac.find("Terrain1")` now returns the broken Domination zip |
| 2 | **High** | **Installs overwrite the game's Missions folder without asking.** There are six copies of the install code: `mission_builder._install_game`, `gen_confirm_missions.write`, `gen_extreme_missions.build`, `gen_faction_labels_mission`, `gen_identity_test.build` and `build_example --install`. Each one does `makedirs` + `shutil.copy` over `Missions/<name>/`. That folder also holds the user's own `Sandbox`, `Restriction-Test` and `ReferenceMaterial`, and editor re-saves under the same names as generated missions (block01: the editor's re-save of `Heartland-ConfirmValues` is the evidence). The guard that OPUS_REVIEWS M8 promised ("Guard added in the tools pass") does not exist yet. | code; `ls Missions` |
| 3 | **High** | **The replay reader crashes on what NOBlackBox actually writes.** `Replays/` holds a truncated `...00-15-52_Domination Clanker Edition_Terrain1.zip.acmi`, which starts with `PK` but is not a valid zip, next to a raw 27 MB `.acmi` of the same run. `acmi_objects.read_text` assumes a zip, so `acmi_check.py Domination` and `--nth 2` both crash. So does `ac.find("Terrain1")`, the newest match, which `gen_block07_tests.t19` uses. Any tool that picks "the newest replay of a map" (`compare_heightmap`, `gen_placement_test`) now fails or picks the wrong file. | ran `acmi_check.py Domination`: `BadZipFile` both times |
| 4 | **High** | **`acmi_objects.fates()` misses movement because records are delta-encoded.** NOBlackBox writes only the `T=` fields that changed, for example `|lat|alt|...||V|` with no U. `parse()` keeps a sample only when U and V are both in the same record; `extract_terrain_samples.py` already carries fields forward. A re-parse of all replays with carry-forward found **12 objects in 5 replays** classed "stopped moving before the end" that were still moving at the end. They are mostly ships whose U never changes on a north heading: the Hyperion carrier is "stopped at 2.0 s" against an actual 207 s in test_11/12, 3 ships in test_23a, 5 in test_20, and the player's FS-12 in the short test_09 replay. No AI aircraft in tests 22-25 was affected, so the landing conclusions in block07 hold. But the classification any future `check_run` builds on is wrong for anything moving along an axis. `speed` is computed from the same reduced sample set. review_4 L-e flagged this and it is still open. | `tmp/r7/carry.py` |
| 5 | **Medium** | **Replay selection is a glob plus "newest by mtime".** It has no exact-name match, does not warn about ambiguity, and does not pair the replay with a log load. `acmi_check.py test_2` silently reads test_25c, one of about 30 matches. Several tests have more than one replay (test_03 has 5, test_24a 2), and the newest is not always the run the RESULTS file describes. `check_ai_death`/`check_ai_landing` crash with `IndexError` when nothing matches. | probes |
| 6 | **Medium** | **Log tools read only `Player.log` and choose the last load of the name.** The game rotates `Player.log` to `Player-prev.log` and deletes the older file on each launch. Player.log now starts at test_16a, so everything earlier is in `Player-prev.log` only, and `check_loadout_probe.py test_14_loadout_probe` now says "no load of test_14_loadout_probe found" (checked). Player-prev.log holds 4 loads of test_14 against 1 replay, so the "last load" may not be the recorded run. The archive copy exists, but no tool takes a `--log` path. | `grep -c AfterLoad`: Player.log 48, prev 84; probe run |
| 7 | **Medium** | **Logic is duplicated in incompatible ways.** There are 6 ACMI parsers with different field handling. 5 manifest-to-replay matchers use different tolerances (900, 900, 600/150, 450/35, 400 m) and two algorithms (greedy in manifest order versus a global sorted pairing). 4 derive "destroyed" themselves. 14 scripts hard-code `%USERPROFILE%\AppData\LocalLow\...` and 4 hard-code the Steam folder (only 2 honour `NUCLEAR_OPTION_DIR`). 6 different site finders define "open water" and "flat land", and none of them equals the validator's `max_terrain_height_within` predicate, so a generator can place a ship that the validator then warns about. | grep counts in §2 |
| 8 | **Medium** | **Only the validator is tested.** None of the following has a single test: the ACMI parser, fates, the log section finder, `mission_builder.install`/`write`, `survey_missions`, `mission_diff`, the generators. The suite's count depends on the machine: the Workshop block and the test_15 replay check are silently skipped when absent, and nothing reports "skipped". | `test_validator.py` |

---

## 1. Per-tool findings (ranked within each tool)

Legend: purpose done? = whether the tool's job is finished (D = done, a one-off; O = ongoing use).

### Product tools (needed only the repo)
**validate_mission.py** (O). It is solid: argparse, multi-file, UTF-8 stdout, never raises, 668 checks.
- M: `--json` returns one object for a single file and a dict keyed by path for several, so consumers must branch. Passing the same path twice collapses to one entry. Fix: `--json` always emits `{"files": {path: result}}`, behind a `--json-v2` flag or a version bump, since the format is documented.
- M: there is no `--list-rules`, `--explain RULE_ID` (level, description, the evidence folder the rule rests on, the helper functions it calls) or `--rule ID` filter. An agent that hits a warning has to open rules.json and grep for the evidence.
- L: `ast.parse(rule["expr"])` runs per rule per mission; parse once in `_data_init` (20,000-vehicle runs took 12-16 s, review_2).
- L: text output truncates offenders to 6, with no `--all` option.

**test_validator.py** (O).
- M: skipped sections are invisible. The Workshop path is hard-coded to the default Steam library (`C:\Program Files (x86)\...`), so on another machine or library it is silently skipped. Print `SKIPPED: <section> (<reason>)`, and support `--require-local` to fail when the local data is missing.
- M: it is a 666-line script with module-level state, so it cannot be run in parts and its parts cannot be imported. Keep the `check()` style (it works) but split it into `tests/` modules run by one runner (§4).
- L: the only tool check is acmi_check's "last altitude" string.

**mission_builder.py** (O).
- H: `install(game=True)` and `write()` overwrite the game folder and `test_cases/` with no guard (#1, #2).
- M: `new_mission` has only Heartland. There is no `map=` parameter (callers set `MapKey` by hand), no objective or outcome builders (each generator hand-writes `ReachWaypoints`/`StartObjective` dicts; there are 3 copies in the gen_grid scripts alone), no building/scenery builder, and no placement helpers.
- L: `aircraft_unit` does not check the loadout length against the registry. `heading()` imports math inside the function. `install` prints to stdout (noise for a library).

**terrain.py** (O). Correct, and boundary-tested in the suite.
- M: it has only `height_at`/`in_bounds`. Slope, relief, distance to water and distance to the coast are re-derived in 6 places (test_validator `find_site`, gen_placement `flat`, gen_block07 `flat_region`/`crossings`/`coast_stretches`/`water_sites`) plus the validator's `max_terrain_height_within`. The definitions disagree: `water_sites` checks 9 points on a 2.5 km ring, while the validator checks a 20 m lattice.

**grid.py** (O). It is correct and tested (round trip over all cells, review_2). L: `_load()` re-reads coordinates.json on every call; cache it.

**build_example.py** (D, rerun when the rules change). L: `--install` has its own copy of the install code and no guard. It is module-level code that runs on import.

**mission_diff.py** (O). M: list items are compared by index, so one inserted unit marks every later unit as changed; key them by `UniqueName`/`Type`. M: `--only` is parsed by position: `--only aircraft A B` takes `aircraft` as file A (seen: `FileNotFoundError: 'aircraft'`). M: it uses `encoding="utf-8"` without `-sig`, so a BOM file fails, and there is no stdout reconfigure, so it crashes on cp1252 with non-ASCII names.

**promote_loadout_registries.py** (D). M: it overwrites `registries/` (the verified product, untracked in git) from `candidates/` with no diff or `--check` mode. Manual corrections are coded inline (`NAME_FROM_LOG`), and any later hand edit to registries is lost on rerun. It leaves file handles open (`json.dump(..., open(...,"w"))`). Fix: default to `--check` (print a diff, exit 1 if it differs), require `--write` to write, and reuse the evidence guard.

### Replay and log tools
**acmi_objects.py** (O, the core).
- H: zip-only reader (#3); `fates` drops delta records (#4).
- M: `find()` uses glob and newest-by-mtime, with glob metacharacters unescaped (a mission named `[x]` breaks it) and `sys.exit` inside a library function.
- M: the `"-<id>"` removal lines never match the object regex (it requires a comma), so `objs[...]["removed"]` is always None: dead code, and the documented field is wrong (`tmp/r7/rm.py`: 0 hits in 63 replays). The status still works because `fates` uses `Visible=0`.
- L: a header property that arrives on a later line, after `Name`, goes to `updates`, not `props`. `fates` is defined after the `__main__` block. `fates` defines `end` as the maximum `t_last` over all objects, including static buildings: fine, but say so.

**acmi_check.py** (O, the "standing method" tool). H/M: it inherits #3, #4 and #5. M: it has no `--file PATH` to read an archived replay, no `--json`, and does not list all matching replays when the fragment is ambiguous. Printed names can be non-ASCII (Workshop missions) and there is no stdout reconfigure.

**check_ai_death.py** (D: tests 22a-d). M: own `dead` regex, own greedy matcher (900 m), own raw-line state extraction with a hard-coded 14-15.2 s window; `IndexError` when no replay matches. Superseded by acmi_check plus a generic check_run.

**check_ai_landing.py** (D: tests 23/24). M: dead line 17; `IndexError` on no replay or no samples; crashes formatting `dist` when the manifest has no `ship_x`/`airbase_x`. Its only lasting logic is "distance at the end to a target point from the manifest". Fold that into check_run as `manifest[].target`.

**check_identity.py** (D: tests 11-13). M: it has its own zip/raw reader and parser, which is actually the more robust one (`PK` sniff). Its glob `*{name}*` has no `.acmi` suffix, so it can match anything in `Replays/`. `props` takes the last value of each key, not the header value.

**check_placement.py** (D: tests 15/20). M: a third parser, imports `check_identity` for its loader, and has its own `destroyed` regex and its own matcher (450/35 m).

**check_loadout_bulk.py** (D: 16a/16b/17). M: all its code is at module level. It predicts refusals from `candidates/weapon-mounts.json` (the unverified copy, with fields named `is_event_content`) instead of `registries/weapon-mounts.json`. It reads Player.log only (#6).

**check_loadout_probe.py** (D: test_14). M: already broken for its own evidence because the load is now only in Player-prev.log (#6). Its section finder (`AfterLoad for mission X` .. `old:X new:NULL`) is the one piece of log logic worth keeping.

**match_aircraft.py** (D: 11/16b). L: a fifth matcher (global sort, 400 m); `o["first"]` is unpacked without a None check, so it crashes on an air object with no position.

**extract_terrain_samples.py** (D; feeds world/terrain accuracy). M: it overwrites `candidates/terrain-samples-*.json`, which `gen_identity_test` reads (#1 chain). It reads every replay, including other people's Workshop runs and raw/broken files (`read` sniffs `PK`, but a truncated zip raises and aborts the whole run). It is the only parser with correct carry-forward: lift its state machine into the shared parser.

### Generators (all D except the pending block11 one)
Common to all: they overwrite `test_cases/<name>/` and the game folder (#1, #2); they are module-level scripts (importing one runs it); their inputs are unpinned (newest replay, `candidates/`); and the run instructions are hand-written in f-strings that duplicate one another.
- **gen_block07_tests.py**: H. Running it with no arguments regenerates 18-25. It crashes in t19 today, after t18 has already overwritten. L: dead `... if False else ...` in `coast_stretches`.
- **gen_placement_test.py**: H. Site choice depends on the newest replay; it is unreproducible and currently crashes for the same reason as #3. Its zip read is inline and opens the file twice.
- **gen_identity_test.py**, **gen_loadout_bulk.py**, **gen_loadout_probe.py**: M. They read `candidates/` (unverified, overwritable); test_validator recomputes expectations from the same files, which is the tautology review_2 M6 described.
- **gen_confirm_missions.py**, **gen_extreme_missions.py**, **gen_faction_labels_mission.py**: M. Each has its own copy of the install code with no guard. They regenerate block01 inputs whose editor re-saves are the evidence.
- **gen_grid_calibration.py**, **_pass2**, **_maps**: L. They write TEST_NOTES.md with empty reading columns. The readings live in RESULTS.md, so a rerun loses no readings, but it does rewrite the mission that was run. `gen_grid_calibration` reads Legacy airbase candidates.

### Extraction and research
**extract_game_data.py** (O after each game update). M: it overwrites `candidates/` without recording the game version, the build id or a hash of `resources.assets`, so nobody can tell which game build the candidates came from. Unity version and offsets are magic values (`raw[20:28]` is the m_Script PathID). Two WeaponManagers that resolve to the same key silently overwrite each other. Fix: write to `candidates/<build>/` or embed `{"game_build":..., "assets_sha256":...}`.
**compare_candidates.py** (D). L: it reads `Legacy/05_*.md` (frozen) and the game Missions folder, which mixes in AI-written missions that ROADMAP says are not evidence. Retire it.
**compare_heightmap.py** (D: the result is in `world/terrain/terrain.json`). L: it has its own zip reader and its own bilinear interpolation, and the newest-replay choice now crashes (#3). Retire it.
**decompile_game.py** (O). M: the pointer file and source live in `%TEMP%`, which Windows cleanup can delete. There is no stamp of which DLL (hash or game build) was decompiled, so after a game update `grep` silently searches stale code. The `startswith(ROOT)` guard is case-sensitive on a case-insensitive filesystem. L: grep stops at 200 hits without saying so.
**survey_missions.py** (O). M: its default inputs include the game Missions folder (this repo's own tests and the AI-written `ReferenceMaterial`) unless `--exclude` is given, and ROADMAP says to exclude those. Make the exclusion the default, with `--include-ai` as the opt-in. M: the Steam path is hard-coded; there is no reconfigure, so a non-ASCII `repr` value crashes cp1252 stdout when piped. It has no tests.

---

## 2. Duplication inventory (what the shared modules must absorb)
| Concern | Copies | Where |
|---|---|---|
| Game data path (`LocalLow\Shockfront\NuclearOption`) | 14 scripts | mission_builder, acmi_objects, check_identity, check_loadout_bulk, check_loadout_probe, compare_candidates, compare_heightmap, extract_terrain_samples, gen_confirm, gen_extreme, gen_faction_labels, gen_identity, gen_placement, survey_missions (+3 gen_grid scripts in notes text) |
| Steam/game install path | 4 | extract_game_data, decompile_game (env var), survey_missions, test_validator (hard-coded) |
| ACMI file read (zip/raw) | 5 | acmi_objects, check_identity (handles raw), extract_terrain_samples (handles raw), compare_heightmap, gen_placement_test |
| ACMI line parser | 6 | acmi_objects.parse, check_identity.first_positions, check_placement.parse, check_ai_death (state at 15 s), extract_terrain_samples.samples (only correct one), compare_heightmap/gen_placement (building lines) |
| "destroyed" derivation | 4 | acmi_objects.fates, check_ai_death, check_ai_landing, check_placement |
| Manifest-to-replay matching | 5 | check_ai_death, check_ai_landing, check_identity, check_placement, match_aircraft |
| Mission install into the game | 6 | §0 #2 |
| Writers into test_cases/ | 8 | mission_builder.write (used by gen_block07, gen_loadout_bulk, gen_loadout_probe, gen_placement) + 7 private writers (gen_confirm, gen_extreme, gen_faction_labels, 3 gen_grid, gen_identity) |
| Player.log section finder | 2 | check_loadout_bulk, check_loadout_probe |
| Site finders | 6+1 | §1 terrain.py |

---

## 3. Target tool set

Principles: (a) one library package (`tools/nolib/`) and thin CLIs; (b) nothing writes into `test_cases/` or the game folder except through one guarded writer; (c) every analysis takes an explicit replay or log path, or a run id, and records what it read (path and sha256) in its output; (d) the CLIs print UTF-8, accept `--json`, and exit 0/1/2 consistently.

| Current | Action | Target | Why |
|---|---|---|---|
| (hard-coded paths in 18 files) | **new** | `nolib/paths.py` | One place: `GAME_DATA` (env `NO_GAME_DATA`, default LocalLow), `GAME_INSTALL` (env `NUCLEAR_OPTION_DIR`, else the `Mono path[0] = '.../NuclearOption_Data/Managed'` line at the top of Player.log, which names the real install folder, else Steam `libraryfolders.vdf`, else the default), `WORKSHOP`, `REPLAYS`, `MISSIONS`, `LOGS`, `ARCHIVE` (env `NO_ARCHIVE`, default `~/Documents/NuclearOption-Reference-archive`), `REPO`. `python -m nolib.paths` prints them with exists/missing. |
| (no shared console setup) | **new** | `nolib/cli.py` | `utf8_stdio()`, a common argparse parent (`--json`, `--quiet`), exit-code convention |
| acmi_objects + acmi_check + 5 private parsers | **rewrite/merge** | `nolib/acmi.py` (library) + `tools/acmi_check.py` (CLI, keeps its name: 7 evidence docs cite it) | Reader: sniff `PK`, fall back to raw text, and on a broken zip prefer a raw sibling, with a clear error otherwise. Parser: carry-forward state per field, handle 3/5/9-field `T=`, `-id` removals, props/updates. `fates()` with an explicit, documented status set. `find_replays(mission, exact=True)` lists all candidates with RecordingTime from the header; selection is explicit (`--file`, `--nth`, or `--run` from the run index). |
| (log logic in 2 checkers) | **new** | `nolib/gamelog.py` | Parse `Player.log` / `Player-prev.log` / archived logs into sessions → mission loads (`AfterLoad` .. `old:X new:NULL`), each with lines, exceptions, `Could not find`, `[SavedLoadout] [Warn]`, `RegisterAirbase`, MissionLoadException. Stable load ids `(log sha1, ordinal)`. |
| check_ai_death, check_ai_landing, check_identity, check_placement, match_aircraft, check_loadout_bulk, check_loadout_probe | **merge** → retire the 7 | `tools/check_run.py` | One command per run: `check_run.py <mission name> [--replay PATH] [--log PATH] [--manifest PATH] [--json]`. It pairs the load with the replay (the n-th load of X with the n-th replay of X by RecordingTime, ambiguity reported), matches manifest entries to objects with one matcher (global optimal pairing with a per-category tolerance read from the manifest), and prints fates plus a sufficiency report, terrain deltas (`last alt - height_at`), the distance to `manifest[].target`, log events per load (exceptions, refused mounts against registry predictions) and expectations (`manifest[].expect`: `spawned`, `destroyed_before`, `alive_at`, `log_contains`) as PASS/FAIL/UNKNOWN. That last part turns a game run into an automatic verdict. |
| (none) | **new** | `tools/evidence.py` | `archive`: copy logs and new replays into `ARCHIVE/<date>/` with `SHA256SUMS` and `index.json` (replay → mission, RecordingTime, size, hash; log → loads), idempotent (by hash), never deletes. `verify`: recompute the hashes. `snapshot <test_cases dir>`: freeze a test folder's files into the archive and write `test_cases/<dir>/EVIDENCE.json` (hashes and archive paths). Run it before and after each play session. ROADMAP D8 already names `tools/archive_evidence.py`; pick one name and fix ROADMAP. |
| mission_builder.install / write + 5 copies | **rewrite** | `nolib/install.py` (used by mission_builder) | One guarded writer. Each installed mission folder gets `.noref-generated` (generator, repo commit, sha256 of the mission). It refuses to overwrite a folder without the marker, or whose json hash differs from the marker (an editor re-save or user edit), unless `--force`, and even then it moves the old copy to `ARCHIVE/overwritten/`. `test_cases/` writes are refused if the folder contains RESULTS*.md, a non-generated file, or an `EVIDENCE.json` (frozen); new tests go to a new folder name. |
| mission_builder.py | **extend** | `mission_builder.py` (keep the name: GUIDE and README cite it) | `new_mission(desc, map="Terrain1")`; `building_unit`, `scenery_unit`; `place_vehicle(map,x,z,clearance=3)` (refuses heightmap ≤ 15 m or relief > N); `place_ship(map,x,z,clear_m=100)` (uses the validator's own predicate); `place_container` (raises "not verified" unless `allow_unverified=True`); `find_sites(kind, n, min_gap, map)`. Typed objective/outcome builders generated from `schema/mission.schema.json` (`obj.reach_waypoints(name, faction, points, outcomes=[...])`, `out.start_objective(...)`, `out.spawn_unit(...)`) plus a `Graph` helper that wires Mission Start → outcomes → objectives and checks names. Every builder validates its own fragment. |
| terrain.py | **extend** | `terrain.py` | `relief(map,x,z,r)`, `slope_deg`, `max_within(map,x,z,r,step)` (moved from the validator, which then imports it), `distance_to_water(map,x,z,max_r)` and `distance_to_land`, `is_open_water(map,x,z,clear)`, `is_flat_land(map,x,z,r,max_relief,min_h)`. One definition, used by the validator, builder and generators. |
| validate_mission.py | **keep + extend** | same | `--list-rules`, `--explain ID` (rules.json gains an `evidence` field per rule), `--rule ID`, uniform `--json` shape, parse-once rules |
| test_validator.py | **split** | `tests/run_all.py` + `tests/test_validator_*.py`, `tests/test_acmi.py`, `tests/test_gamelog.py`, `tests/test_install_guard.py`, `tests/test_builder.py`, `tests/fixtures/` | Fixtures: small synthetic ACMI texts (delta records, 5-field T, `-id`, broken zip, raw), a trimmed Player.log excerpt, temp game folders. Report SKIPPED sections. |
| mission_diff.py | **rewrite** | `tools/mission_diff.py` (same name, cited in block08) | key list items by UniqueName or Type; `--only` via argparse; BOM; UTF-8 output; `--json` |
| survey_missions.py | **keep + fix** | same | exclude AI-written missions and `test_*` by default; Steam from paths.py; UTF-8 output; tests on fixtures |
| (none) | **new** | `tools/gen_verification.py` (VERIFICATION_PLAN calls it `gen_block11_tests.py`; use one name) | Builds the V1-V7 and B1 missions from a declarative spec (`tests/specs/block11.json`: mission, prediction, control, observer, `expect` per unit). It validates each mission against the expected validator findings, installs through the guard into new folders `v3_*` etc., and writes each manifest with `expect` so that `check_run.py` gives the verdict. It also writes one `PLAY_SHEET.md` in play order with the user's single action per mission. VERIFICATION_PLAN's `check_load.py` becomes `check_run.py --log-only`. |
| decompile_game.py | **keep + fix** | same | stamp `{dll_sha256, game_build}` next to the source; refuse grep when the stamp differs from the installed DLL; case-insensitive repo guard; report truncation |
| extract_game_data.py | **keep + fix** | same | write the build stamp into each candidates file; `--out DIR` (default a new dated folder); a diff summary against the previous run |
| extract_terrain_samples.py | **keep (rare)** | same, on nolib.acmi | `--out`, skip non-test replays by default, never abort on one bad file |
| promote_loadout_registries.py | **keep, `--check` by default** | same | §1 |
| build_example.py | **keep** | same | use nolib.install; `main()` guard |
| gen_* (11 scripts) | **retire** to `tools/historical/` | — | done; each has its outputs in test_cases. Keep them runnable only into a scratch dir: `historical/README.md` says they are frozen, lists their inputs (which candidates file, which replay), and points to the archived snapshot of their outputs. They must not import from the live `nolib` (freeze `mission_builder` as `historical/mission_builder_v1.py`), or a later builder change silently changes "what was run". |
| check_ai_death, check_ai_landing, check_identity, check_placement, check_loadout_bulk, check_loadout_probe, match_aircraft | **retire** to `tools/historical/` after check_run reproduces their published numbers (§4 T3) | — | cited in 6 RESULTS files (§5) |
| compare_candidates.py, compare_heightmap.py | **retire** to `tools/historical/` | — | one-off; results recorded |

The end state has 16 live entry points, against 35 today: validate_mission, mission_builder, terrain, grid, acmi_check, check_run, gamelog (library and CLI), evidence, gen_verification, survey_missions, mission_diff, build_example, extract_game_data, decompile_game, promote_loadout_registries, extract_terrain_samples. Retire this way: `git mv` into `tools/historical/`, never delete; the archive gets a copy as well.

### What makes a future agent effective
- (a) **Generate missions:** `mission_builder` with placement helpers that refuse unverified placements, plus typed objective/outcome builders checked against the schema, plus `validate_mission --explain`. Write → validate → install(guarded) becomes one call: `mb.build_and_install(name, m, expect_clean=True)`.
- (b) **Verify a behaviour with little user effort:** `gen_verification.py` and the play sheet. Each mission carries machine-checkable `expect`, so the user only starts, waits and exits; markers (`SpawnUnit` per objective, VERIFICATION_PLAN principle 2) make objective completion visible in the replay.
- (c) **Analyse runs automatically:** `evidence.py archive && check_run.py --all-since <timestamp> --json` gives one verdict table per run. It reports explicitly which loads have no replay or replays have no load.
- (d) **Preserve evidence:** the archive with SHA256SUMS before analysis, `EVIDENCE.json` freezes per test folder, and the install and test_cases guards. Also put `test_cases/` under git (it is untracked today; this is the cheapest single protection).

---

## 4. Riskiest changes and acceptance tests

Run every item on a scratch copy of the repo (`r7`-style) with `NO_GAME_DATA` pointing at a scratch game folder, never the real one.

| Risk | Why risky | Acceptance tests |
|---|---|---|
| **R1. New ACMI parser (carry-forward)** changes statuses that published conclusions rest on | block07 RESULTS, `registries/ai-ship-landings.json` and GUIDE §4 numbers were derived with the old parser | T1 golden: for every replay in the archive, old and new `fates` agree on `destroyed` time for all objects, and on status for every AI aircraft in tests 11-25; the status differences are exactly the 12 objects in `tmp/r7/carry.py` (all ships or the test_09 Revoker, now "still moving at the end"). T2 synthetic fixtures: a 9-field full record; a V-only delta; a lon/lat-only 5-field record (U = lon·111319.49); a `-id` line; `Visible=0`; a multi-line `\` continuation; a raw .acmi; a truncated zip (falls back to the raw sibling, and with no sibling gives a clear error, exit 2, no traceback). Mutation: drop carry-forward → T2 must fail. |
| **R2. check_run replacing 7 checkers** | the published numbers must be reproduced | T3 parity table: one row per existing RESULTS claim. Examples: test_11 vehicles spawned 44/46 and aircraft 13/14; test_15 settle medians per type; test_20 "10 of 14 vehicles removed within 0.1-0.7 s"; test_22c destroyed at 19.1 s; 24a six stopped-and-removed; test_16a/16b/17 refusals 20/22/42; test_14 probe lines. Each row is asserted from `check_run --json` against archived inputs (`--replay`/`--log` pinned to archive paths, so these tests do not depend on the live folders). The old checkers are retired only when T3 is green. |
| **R3. Install/test_cases guard** | a false negative destroys user data; a false positive blocks every generator | T4 in a temp game folder: (i) a new name installs and writes the marker; (ii) reinstall of an unchanged generated mission → allowed; (iii) the editor re-saved it (hash differs) → refused, exit 1, file byte-identical; (iv) a user folder without the marker (`Sandbox`) → refused; (v) `--force` → old copy in `ARCHIVE/overwritten/<ts>/` with matching sha256, then overwritten; (vi) a path with spaces and non-ASCII; (vii) the test_cases folder with RESULTS.md or EVIDENCE.json → refused. Mutation: invert the hash compare → (iii) must fail. |
| **R4. Moving `max_terrain_height_within` into terrain.py and changing site finders** | the validator's verdicts must not move | T5: the full suite stays at 668+ passing, with an unchanged pass list (diff the names of the checks); the review_2 mutation set (radius 40/300, step 100) is still killed; the validator's result for every mission in test_cases/ and examples/ is byte-identical before and after (`--json` snapshot). |
| **R5. Validator `--json` shape change** | the documented output breaks consumers | T6: the old shape stays the default for one release (`--json`); the new shape behind `--json=v2`; a test pins both. |
| **R6. gamelog load/replay pairing** | a wrong pairing attributes the wrong run's log to a replay | T7: on the archived Player-prev.log plus the Oct 6 replays, every pair's mission name matches and the counts agree; when there are N loads and M≠N replays it reports "ambiguous", never guesses; when the log rotates mid-analysis (Player.log replaced) it reads by the archive hash. |
| **R7. Typed objective/outcome builders generated from the schema** | they could encode unverified fields as "required" | T8: every builder's output validates against the schema; the builders reproduce byte-equal JSON for the objectives in test_25a and the editor saves in block01; a builder for a type never run carries `verified: false` in its docstring, and the validator's `unverified` channel says so. |
| **R8. Retiring tools** | orphaned evidence, broken README and GUIDE links | T9: a link check: every `tools/<x>.py` mentioned in README, GUIDE, ROADMAP and `test_cases/**/*.md` exists either in `tools/` or in `tools/historical/`, and `historical/README.md` lists it. |
| **R9. paths.py defaults** | the wrong folder on another machine means silent "no replay" | T10: `python -m nolib.paths` on a machine without the game prints "missing" for each folder and exits 0; with env overrides it uses them; nothing else hard-codes `LocalLow` (a grep in the test suite: zero hits outside paths.py). |
| **R10. UTF-8 output everywhere** | | T11: every CLI piped through `| cat` with a fixture holding `Panzer_Müller_Т` → exit 0, no traceback (generalises the existing validator check). |

The suite must also report its environment, for example `668 passed, 0 failed, skipped: workshop (not found)`. The mutation script must cover the new modules: at least carry-forward, the guard hash compare, the matcher tolerance and the pairing order.

---

## 5. Evidence references (do not orphan)
Tools cited in the primary evidence documents, outside the block10 reviews:
- `block03_game_data/IDENTITY_RESULTS.md`: check_identity, extract_terrain_samples, match_aircraft
- `block04_loadouts/BULK_RESULTS.md`: check_loadout_bulk, match_aircraft, acmi_objects
- `block04_loadouts/PROBE_RESULTS.md`: check_loadout_probe
- `block05_placement/PLACEMENT_RESULTS.md`: check_placement
- `block06_validator/VALIDATOR_RESULTS.md`: validate_mission, test_validator
- `block07_runs/RESULTS.md`: acmi_objects, acmi_check, check_ai_death, check_ai_landing
- `block08_airbases/RESULTS.md`: mission_diff
- `block09_game_code/FINDINGS.md`: acmi_check
- The block10 reviews (review_1, _4, _5, REVIEW, VERIFICATION_PLAN, OPUS_REVIEWS) also cite every gen_*, compare_*, decompile_game, promote_loadout_registries, build_example, survey_missions and mission_builder. VERIFICATION_PLAN cites two tools that do not exist yet (`gen_block11_tests.py`, `check_load.py`), and ROADMAP D8 cites another (`archive_evidence.py`). Fix those names when the tools are built.
- Not cited anywhere in test_cases: gen_grid_calibration_maps, gen_grid_calibration_pass2, gen_placement_test. They are still the provenance of test_08/09/10/15; add a line to each test's notes.

Reproducibility plan:
1. `tools/historical/` in the repo: the retired scripts, unchanged, plus a frozen `mission_builder_v1.py` and `acmi_objects_v1.py` they import (rewrite their imports to the v1 names, and only that). Add a `README.md` table: script → test folders it produced → inputs it read (candidates file, replay name and sha256) → the evidence doc that cites it. Do not delete; `git mv` keeps history.
2. Archive outside the repo (`~/Documents/NuclearOption-Reference-archive/`): `game-logs-and-replays/` (exists) plus `tool-inputs/` (copies of the `candidates/*.json` and the "newest replay" each generator used, recovered by hash from the archive) plus `SHA256SUMS`. evidence.py owns it.
3. A one-line banner at the top of each historical script: `FROZEN: reproduces test_X only from the archived inputs listed in tools/historical/README.md; writes only to --out`. Add `--out` (required) so that a rerun can never touch `test_cases/` or the game.
4. Edit the evidence docs only by adding a footnote "(tool now in tools/historical/)". Do not rewrite their method lines.

---

## 6. Risks of the pass as a whole
- **Scope creep in the middle of a verification campaign.** Do the protective parts first: the guard, the archive, git-tracking test_cases, and the replay reader fallback. They are small and stop the data loss. check_run and the typed builders are larger; land them behind T3/T8 parity tests before retiring anything.
- **Changing the parser changes facts.** R1's 12 objects must be written into block07 RESULTS as a correction note (ships "stopped" were in fact moving), even though no conclusion depended on them.
- **A guard that is too strict gets bypassed** with `--force` by habit. `--force` must archive, never just overwrite, and must print what it moved.
- **The candidates → generators → test expectations tautology** (review_2 M6) survives the pass unless new tests pin hard-coded evidence counts from RESULTS (T3 does this).
- **A machine-dependent suite**: be explicit about what was skipped, or "668 passed" stops meaning the same thing from one machine to the next.
