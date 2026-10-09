# Review 8 (Opus): the tools, AFTER the tools pass

Scope: all 20 scripts in `tools/`, the Tools section of README.md, GUIDE.md, ROADMAP.md, rules.json, REVIEW.md, VERIFICATION_PLAN.md, TOOLS_RETIRED.md, review_7 (to see which of its items are still open).
Method: code reading; probes in the scratchpad (missions built with mission_builder, validated in memory); `build_example.py`, `extract_game_data.py` and `extract_terrain_samples.py` were re-run on a **scratch copy** of the repo (tools, examples, schema, registries, world, rules.json) and their outputs compared with the repo; read-only runs of `check_run.py`, `acmi_check.py`, `survey_missions.py`, `mission_diff.py`, `promote_loadout_registries.py` (check mode), `paths.py`. No repo file other than this report and no game file was written.

## Test runs (item 5)
- `python tools/test_validator.py`: **682 checks passed, 0 failed** (the count includes the Workshop block and the test_15 replay check, which run only on this machine).
- `python tools/test_tools.py`: **23 checks passed, 0 failed**.
- `python tools/validate_mission.py examples/heartland-units.json`: **OK (clean) (map Terrain1)**.
- Also checked: `promote_loadout_registries.py` (check mode) says "registry files match the candidates", exit 0. `build_example.py` on the scratch copy reproduces both examples byte for byte. `extract_game_data.py` on the scratch copy reproduces all 9 candidates files byte for byte. The decompile stamp matches the installed Assembly-CSharp.dll.

## Findings, ranked
Legend: CONFIRMED = reproduced, or the exact lines were read and the consequence follows directly from them; PLAUSIBLE = reasoned, not reproduced.

### 1. High: `mission_builder.write()` does not protect a test that was played once its results live elsewhere (CONFIRMED by reading)
`tools/mission_builder.py:98-104`. `write()` refuses only when the test folder itself holds `RESULTS*` or `EVIDENCE.json`. VERIFICATION_PLAN.md (line 27) puts Batch A results in `test_cases/block11_review_runs/RESULTS.md`, not in the `v3_*` / `v1_*` folders. Those folders will carry the `.noref-generated` marker, so `install_mission` treats them as safe to replace.
Failure: after the V3 session the generator is re-run, for example to fix one defect. Every `v3_*` mission, `manifest.json` and `TEST_NOTES.md` that was actually played is rewritten without a word. `test_cases/` is untracked in git, so nothing can restore them. The game's Missions copy is replaced too.
Fix: `write()` refuses any existing folder unless `force=True` (a generator can choose new names). At least also refuse when a replay or log load with that mission name exists (`acmi_objects.replays(name)`, `gamelog.all_loads()`, or the `mission` field in EVIDENCE_MANIFEST.json). With `force`, copy the old folder to `ARCHIVE/overwritten/` first, as `install_mission` does.

### 2. High (for V3): a load that fails before `AfterLoad` is invisible to `gamelog` and `check_run` (CONFIRMED: code and log structure read)
`tools/gamelog.py:29-33`; `tools/check_run.py:72-74`. A load block opens only at `[MissionManager] AfterLoad for mission X`. In Player-prev.log the lines before it are `[MissionEditorLoadMenuV2] SelectMission: [User,X]`, `LoadMission: [User,X]`, `[NewtonsoftHelper] FromJson<Mission> took …`, and on failure `Failed to quick load mission header: [User,X]` (line 783). V3 asks exactly whether duplicate names, a missing outcome or an unknown Type make the load fail. Any exception thrown in `FromJson`, before `AfterLoad`, is not attributed to the mission.
Failure: for a refused `v3_unknown_type`, check_run prints "no load of this mission in the logs (it may be in a log that was already replaced …)". That reads as a lost log, not as "the load was refused", and the exception lines are dropped.
Fix: also open a block on `SelectMission: [User,X]`, `LoadMission: [User,X]` and `Failed to quick load mission header: [User,X]`. Record `reached_afterload: bool` and the exception lines between that point and `AfterLoad` (or the next mission's lines). check_run then prints a load verdict: loaded / header failed / exception before AfterLoad / no attempt found. Add a fixture with a failed load to test_tools.

### 3. Medium: `extract_terrain_samples.py` silently replaces the sample set behind the published heightmap accuracy (CONFIRMED: re-run on a scratch copy)
`tools/extract_terrain_samples.py:70-83`. It reads every replay in `Replays/` (Workshop and AI-written missions included) and overwrites `candidates/terrain-samples-<map>.json`. Re-run today it writes **40,923 cells**, where the repo file has **3,985**. `world/terrain/terrain.json` ("Terrain1, 3491 points") and `block05_terrain/HEIGHTMAP_CHECK.txt` were computed from the old set. `read(path)` has no try, so one truncated zip without a raw sibling aborts the whole run. review_7 asked for `--out`, skipping non-test replays and never aborting on one bad file; none of these was done. README lists the tool without saying it overwrites a candidates file.
Fix: default to a scratch or `--out` path (refuse to overwrite the candidates file without `--write`); take the replay list from EVIDENCE_MANIFEST `kind: test` or a `--replays` glob; catch `ValueError` per file; write the source replay hashes into the output.

### 4. Medium: `check_run` pairs a replay with another test's manifest when the name is a fragment (CONFIRMED: ran it)
`tools/check_run.py:22-31` (the manifest is the first sorted `*fragment*` folder) and `:81` (the replay is the newest match). `python tools/check_run.py test_2` read the test_25c replay against **test_20's** manifest and printed 46 "no object within 600 m" lines. It did not say which manifest it used. The log section also mixes the loads of test_25a/b/c.
Fix: prefer an exact match (`test_cases/<mission>/manifest.json`, replay `*_<mission>_Terrain*.acmi`). Print the manifest path. Refuse, or warn loudly, when the manifest's folder name differs from the replay's mission name (parse it with `evidence._replay_info`).

### 5. Medium: the validator's keep-alive exemption ignores whether the objective is ever started (CONFIRMED: probe)
`tools/validate_mission.py:192-195` (`_objectives_keep_alive`). Any `ReachWaypoints` objective of the faction that has waypoints exempts armed Fighter1 from `ai-aircraft-need-friendly-airbase`. The rule text and GUIDE section 4 say an **active** objective, started by a `StartObjective` outcome fired by Mission Start, which is the pattern that was run.
Probe: an armed AI Fighter1 plus a Reach Waypoints objective that nothing starts gives only `ai-aircraft-landing-not-observed`, and the airbase warning is silenced. That this objective is really inactive in play is PLAUSIBLE; that the check does not follow the rule text is CONFIRMED.
Fix: count the objective only if it is reachable from the `None` (Mission Start) objective through `Outcomes` → `StartObjective.objectivesToStart`. Add both cases to test_validator.

### 6. Medium: Batch A missions will be read as editor evidence by the survey and classed "other" by the evidence archive (CONFIRMED by reading)
`tools/survey_missions.py:29` skips `test_\d`, `example_units`, `Heartland-`, `Restriction-Test` and `Sandbox`, but not `v1_…`, `v3_…` or `b1_…`, and by default it reads the game's Missions folder. The generated V-missions would then count as "what the Mission Editor writes", which ROADMAP says they are not. `tools/evidence.py:35` marks replays as `test` only for `test_|example_units|Heartland-`, so every Batch A replay becomes `kind: other`.
Fix: in survey, skip any folder that contains `install.MARKER` (`.noref-generated`), whatever the name. In evidence, mark `test` when the mission folder in Missions/ carries the marker, or add the `v\d+_` and `b\d+_` prefixes.

### 7. Medium: GUIDE and the mission_builder docstring misdescribe `install()` (CONFIRMED)
GUIDE.md section 2 ("`install(name, mission)` writes both files to `out/<name>/` … and copies them there when the folder exists") and `tools/mission_builder.py:4-5` say the same. In fact `install()` copies into the game folder only with `game=True` (the default is False, line 76). Following the GUIDE gives a mission that never appears in the game. `mission_builder.py:6` still says `write()` saves into `test_cases/<name>/` "overwriting a folder of that name", which predates the guard. It also calls write() "for the test generators", which are now retired.
Fix: GUIDE: "`install(name, mission, game=True)` also copies them into the game's Missions folder when it exists". Update the docstring.

### 8. Medium: `survey_missions.py` crashes when piped with text outside cp1252; `acmi_check.py` has the same gap (survey CONFIRMED, acmi_check PLAUSIBLE)
`tools/survey_missions.py:79-116` has no `stream.reconfigure(encoding="utf-8")`. A fixture whose description is in Cyrillic or Chinese, piped, ends in `UnicodeEncodeError: 'charmap' codec …` with exit 1. Workshop missions hold such text. `tools/acmi_check.py:25` prints names and coalitions with no reconfigure either; Workshop replays carry non-ASCII names. Every other CLI already reconfigures.
Fix: add the same three lines used in check_run/gamelog to both.

### 9. Medium: `acmi_check.py` does not use the shared replay finder (CONFIRMED: ran it)
`tools/acmi_check.py:35-38` does its own glob, without `glob.escape` and without skipping unreadable replays (a truncated zip with no raw sibling gives a traceback), and does not say when several replays match. `--nth 99` crashes with `IndexError`, and `--nth 0` silently reads the oldest replay. `check_run --nth 0` also silently gives the oldest (`acmi_objects.find:63-65`, `good[-1]`). The README calls acmi_check the tool for "any claim about what happened in a run".
Fix: `path = ac.find(a.fragment, a.nth)` with `nth >= 1` checked by argparse, and print the number of matches as check_run does.

### 10. Medium: `mission_diff.py` hides duplicate `UniqueName`s, the exact defect V3 tests (CONFIRMED: probe)
`tools/mission_diff.py:34-35` builds `{key_of(x): x}`, so a second item with the same name replaces the first. Diffing `[V, V]` against `[V]` can report **0 differences**. In the probe, only the second `V` was compared.
Fix: key as `name`, `name#2`, … by occurrence, and report a duplicated key as such.

### 11. Low-Medium: `player-can-spawn` counts a player aircraft that a `SpawnUnit` outcome holds back (CONFIRMED probe; game behaviour PLAUSIBLE)
`tools/validate_mission.py:252`. GUIDE section 8 says units named in a `SpawnUnit` outcome are not present at the start (seen for aircraft). A mission whose only `playerControlled` aircraft is named in `SpawnUnit` validates clean, with no warning.
Fix: skip player aircraft whose name appears in any `UnitsToSpawn` when deciding "a player aircraft exists".

### 12. Low: the test suite's Workshop block ignores `paths.py` and is skipped silently (CONFIRMED)
`tools/test_validator.py:371` hard-codes `C:\Program Files (x86)\Steam\...\2168680` instead of `paths.WORKSHOP` (`NO_WORKSHOP`). When the folder is absent the block and the test_15 replay check (`:639-644`) are skipped with no message, so "682 passed" means different things on different machines (review_7 asked for a SKIPPED line).
Fix: use `paths.WORKSHOP`/`paths.REPLAYS` and print `skipped: workshop (not found)`.

### 13. Low: `paths.WORKSHOP` is not derived from the detected Steam library (CONFIRMED by reading)
`tools/paths.py:23-24, 42`. GAME_INSTALL is read from Player.log, so it can be `D:\SteamLibrary\steamapps\common\Nuclear Option`, but WORKSHOP always defaults to `C:\Program Files (x86)\Steam\…`. survey_missions then reads nothing, and test_validator skips its block.
Fix: derive it as `<GAME_INSTALL>\..\..\workshop\content\2168680` when that folder exists, before falling back to STEAM_DEFAULT.

### 14. Low: decompile_game edges (CONFIRMED by reading)
`tools/decompile_game.py`:
- `:44-45` prints "the decompiled source is from an older game build: decompiling again" even when called from `grep`, which then exits without decompiling. It prints the same for a pre-stamp pointer file whose build is not older.
- `:44` when the DLL is missing (game moved, wrong `NUCLEAR_OPTION_DIR`), a stale folder is used without a check.
- `:40` an empty pointer file raises `IndexError`.
- `:55` the repo guard is an `assert` (removed by `python -O`) and a case- and form-sensitive `startswith`: `tempfile` gives `C:\Users\<user>~1\…` while ROOT is the long form.
- Superseded `nuclear_option_src_*` folders are never removed (2 on this machine).
- `grep` stops at 200 hits without saying so.
- A missing `ilspycmd` gives a `FileNotFoundError` traceback rather than the install hint.
Fix: one function that returns (folder, reason); say "re-run without grep"; compare with `os.path.normcase(os.path.realpath(...))` and `commonpath`; `rmtree` the previous folder after a successful decompile; print "(truncated at 200)".

### 15. Low: references to retired tools (CONFIRMED)
- **Broken instruction:** `candidates/README.md:21` "compare with `python tools/compare_candidates.py`" (retired). Replace it with "compare with `git diff`" or with promote's check mode. The same table omits `objective-outcome-types.json` and `terrain-samples-Terrain1.json`, and nothing documents where they come from.
- **Historical, fine:** `block03_game_data/IDENTITY_RESULTS.md` (check_identity, match_aircraft), `block04_loadouts/BULK_RESULTS.md` and `PROBE_RESULTS.md` (check_loadout_bulk/probe), `block05_placement/PLACEMENT_RESULTS.md` (check_placement), `block07_runs/RESULTS.md` (check_ai_death, check_ai_landing), `block06_validator/VALIDATOR_RESULTS.md` ("299 checks"), and the block10 reviews. They describe the method used at the time, and `test_cases/TOOLS_RETIRED.md` maps each name to its replacement.
- README, GUIDE, ROADMAP, rules.json and VERIFICATION_PLAN name only tools that exist. VERIFICATION_PLAN line 12 correctly says the batch generator is not written yet.
- review_7's T9 (a link check of `tools/<x>.py` mentions) was not added. Add it to test_tools (about 10 lines: regex over `*.md`, allow names listed in TOOLS_RETIRED.md).

### 16. Low: documentation drift (CONFIRMED)
- README.md line 12 (examples row) does not mention `examples/objective-chain.json`.
- The test_tools.py docstring (line 1) claims to test "evidence hashes"; nothing tests evidence.py.
- The evidence.py docstring (line 8) says logs get a "timestamped name"; the code adds a hash prefix (`-<sha8>`).
- `build_example.py` overwrites both example files unconditionally and has no check mode (unlike promote). It reproduces them byte for byte today.

### 17. Low: `extract_game_data.py` overwrites `candidates/` with no build stamp or check mode (CONFIRMED by reading; the output reproduces identically today)
`tools/extract_game_data.py:104-137`. After a game update nobody can tell which build a candidates file came from, and a rerun silently changes the inputs that `promote_loadout_registries.py` checks against. Fix: write `{"game_build":…, "assets_sha256":…}` into each file; add a `--check` default like promote.

### 18. Low: dead code and small inconsistencies (CONFIRMED)
- Unused imports: `acmi_check.py:17` `math`, `mission_builder.py:7` `copy`. `paths.DATA_DIR` (`paths.py:47`) is unused (extract_game_data recomputes it).
- `terrain.relief` (`terrain.py:72-81`) samples a square of half-side `radius`, while its docstring, and `max_within`, use a disc. `is_flat_land` is therefore a little stricter than documented.
- `promote_loadout_registries.py:27-33` checks its data with `assert`, so `python -O … --write` would write unchecked registries. It also leaves file handles open (`:13`, `:57`).
- `extract_terrain_samples.py` keeps its own copy of the ACMI parser (the carry-forward one) and of `M_PER_DEG`.

### 19. Low: crashes on degenerate replays (PLAUSIBLE)
`acmi_objects.fates:164` (`max()` of an empty sequence), `check_run.py:88` and `acmi_check.py:41` (`next(iter(fa.values()))`) crash on a replay with no objects, such as a run that ended during loading. That is precisely the kind of replay a refused V3 load may leave. Fix: return early with "replay has no objects".

### 20. Low: `install_mission` does not validate `name` (PLAUSIBLE)
`tools/install.py:34`. A name with `..`, `/` or `:` leaves `dest_root` or fails part-way. The guard still refuses unmarked folders, but with `force=True` it would move whatever folder the path lands on. Fix: reject names that are not a single path component (`os.path.basename(name) == name`, no reserved characters).

## Missing capabilities for the next work, ranked (each small)
1. **A Batch A staging helper** (it unblocks V1-V6): `mb.stage(name, mission, manifest, notes, expect_errors=(), expect_warnings=())`. It validates, asserts that the findings equal the expected rule ids (V3 missions are meant to fail rules, and today nothing checks that each fails exactly the intended one), installs through the guard with the refuse-if-played check from finding 1, writes a manifest with `x`/`z` for every unit (so check_run can pair them), and appends one line per mission to a `PLAY_SHEET.md` (the user's action and wait time).
2. **The load verdict in gamelog and check_run** (finding 2), with `--json`. This is the main V3 observer.
3. **check_run: exact-name matching, the manifest path printed, and named-unit presence**: "player aircraft present: yes/no", found by the manifest entry or by the replay object nearest the player spawn (V3's observer column).
4. **Marker-based exclusion** in survey_missions and evidence classification (finding 6), so Batch A cannot pollute the editor-shape evidence.
5. **Loadout builders for V1**: `mb.loadout(aircraft_type, {station_index: key})` returns a list of the registry's length, with `""` elsewhere. Variants for V1: `wrong_station(...)`, `short(...)`, `exclusive_pair(...)`. They are built from `registries/aircraft-hardpoints.json`, so the V1 missions cannot drift from the registry.
6. **Builders for the remaining objective and outcome types** (Batch B). Today there are builders for 3 of 11 objective types (`objective()` generic, `reach_waypoints`, `wait_seconds`) and 4 of 11 outcome types. Add `mb.objective_of(type_, name, faction, **fields)` and `mb.outcome_of(type_, name, **fields)`, which fill the schema's `required` fields for that Type (read from `schema/mission.schema.json` `allOf[...].then.required`) with editor defaults and raise on unknown fields. Add `mb.marker_spawn(objective_name, x, z)` for the SpawnUnit-marker pattern in VERIFICATION_PLAN Batch B.
7. **A link check** in test_tools (finding 15), plus a SKIPPED report in test_validator (finding 12).
