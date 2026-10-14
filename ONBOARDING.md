# Onboarding: read this first

For an agent (or person) taking over this project. With this file, `INDEX.md`, `ROADMAP.md` and the repo you have everything needed; nothing lives only in a chat.

## 1. What this project is
A **verified-only reference and framework** for generating **Nuclear Option** missions (minimum game version 0.34.1; the only mission format is `JsonVersion` 6) from programs and agents: JSON schemas, registries of unit and weapon keys, world and terrain data, a rule set, a validator, a library of entity cards, components, patterns, facts and unknowns, a spec compiler, edit operations, and tools. "Verified" means the behaviour was **seen in the game** (a replay or the game log) or in a mission written by the game's own Mission Editor. Everything else is kept apart so an agent never treats a guess as a fact.

Tests of the game are run by you: build a test mission, run it (headless when the aircraft only has to fly straight; otherwise the owner plays and quits), read the log and the replay. Ask the owner for things only when nothing in the log or replay can answer it.

To **use** the framework (make, change, check missions) read `skills/nuclear-option-missions/SKILL.md`. To **maintain** it, read on.

## 2. Standing rules (do not break these)
1. **Product files hold only verified facts**: `schema/`, `registries/`, `rules.json`, `world/`, `examples/`, `GUIDE.md`, `README.md`, `tools/`, `library/`. No evidence tags, test ids or "we think" in schema/registry/rule files. Behaviour read only from the game's code goes in `candidates/game-code-behaviours.md`, never into the product as fact. Unknowns are listed in `library/unknowns.json`, not guessed.
2. **Rule levels** (`rules.json`): `error` = seen in the game (it failed to load or run the mission, or dropped what was specified); `warning` = a constraint the editor enforces, a value the editor does not offer, or a precaution about behaviour not seen.
3. **Method for any question the repo cannot answer**: (1) a targeted look at the replay with `tools/acmi_check.py` / `tools/check_session.py` and say what the recording cannot show; (2) scoped web research; (3) a targeted scan of the game's code (`tools/decompile_game.py`; paraphrase, never copy or commit decompiled source); (4) conclusion plus a falsifiable test in the game.
4. **A loadout key that works on one aircraft is assumed to work on another only on stations that list it.**
5. **Missions written by AI tools are not evidence** (the survey skips `_claude/_codex/_google`, `ReferenceMaterial`, anything with a `.noref-generated` marker). Only editor-saved missions are shape evidence.
6. **Commit to `main` only when the owner asks; push only when asked.** Never overwrite the owner's missions: `tools/install.py` refuses a folder it did not generate.
7. Keep the evidence: run `python tools/evidence.py archive` before and after each session (the game keeps only two log files and deletes the older at each launch). Archives live outside the repo, in `~/Documents/NuclearOption-Reference-archive/` (also the headless logs and the raw review reports). No usernames or home paths in tracked files.
8. **Keep the index current**: after adding or renaming a file, a fact, a component or a test folder run `python tools/index.py`; the tests fail on a stale `INDEX.md` / `library/index.json`.

## 3. Where things are
**`INDEX.md` is the map** (generated: every document, tool, data file, rule, component, entity card, pattern, unknown and evidence folder with a one-line summary; `library/index.json` is the same for programs; `python tools/nom.py index TEXT` searches it). Ids are `kind:name` (`doc:`, `tool:`, `data:`, `config:`, `rule:`, `fact:`, `unknown:`, `component:`, `entity:`, `pattern:`, `evidence:`). The top level:

| Path | What |
|---|---|
| `README.md`, `ONBOARDING.md`, `GUIDE.md`, `ROADMAP.md`, `TODO.md`, `INDEX.md` | The documents: folder map and tools; this file; every verified fact an agent needs (the narrative); verified / unconfirmed; the working task list (keep it current: tick items as they are done, add new findings); the generated index |
| `skills/nuclear-option-missions/SKILL.md` | The agent's instructions for using the framework |
| `schema/`, `registries/`, `rules.json`, `world/`, `examples/` | The product data |
| `library/` | The framework: `entities/` (cards, generated: `python tools/nomlib/cards.py`), `components/`, `patterns/`, `facts.json`, `unknowns.json`, `relations.json`, `overlay.json`, `DESIGN.md`, `index.json` |
| `candidates/` | Unverified extractions and code-only readings (not product) |
| `tools/` | Scripts (section 4); `tools/nomlib/` is the framework code |
| `tests/`, `pytest.ini`, `.github/workflows/tests.yml` | `pytest -q` runs four test entries (three test scripts and the registry promotion check); CI runs the same |
| `test_cases/sessionN/` | Combined sessions: `plan.json`, `missions/` as played, `results.json`, `RESULTS.md` (session 5 also `editor_saved/`) |
| `test_cases/block*`, `test_NN_*` | The discovery phase: results of each block and the test missions the regression suite uses as fixtures |
| `test_cases/block10_review/REVIEWS.md` | Summary of the independent reviews and the Codex audit, with what was done about each finding (raw reports are in the local archive) |
| `test_cases/EVIDENCE_MANIFEST.json`, `TOOLS_RETIRED.md` | Hashes of the archived logs and replays; tools that were removed |

## 4. Tools (run from the repo root as `python tools/<name>.py`; `pip install -r requirements.txt`)
- **Framework**: `nom.py` (look up, compile a spec, check, graph, ops, sweep, index), `nomlib/` (ops, compile, graph, cards, library), `index.py` (builds the index).
- **Check a mission**: `validate_mission.py FILE [--json] [--strict] [--explain RULE] [--list-rules]`; from Python `validate_mission.validate(dict)`.
- **Tests**: `python tools/test_validator.py` (validator, schema, registries, played-session fixtures), `python tools/test_tools.py` (readers, install guard, builders, sessions, headless), `python tools/test_framework.py` (library, compiler, graph, ops, session pins, index); `pytest -q` runs all. All must pass before you say anything is done.
- **Build missions**: `mission_builder.py` (units, ships, containers, airbases, loadouts, every objective and outcome type, placement helpers that check the heightmap), `install.py` (the only writer into the game's Missions folder), `grid.py`, `terrain.py`.
- **Run a session**: `session.py` stages missions (validates, saves under `test_cases/sessionN/`, installs in the game); `gen_session1.py` .. `gen_session22.py` (and `gen_session23.py`, not yet run) are the examples to copy (they share `sessionlib.py`; none imports another); `check_session.py` reads the result. **Headless**: `python tools/headless.py --session sessionN` (or `MISSION ...`) runs missions with no window or input via the game's own `-batchmode -nographics -autoHost -mission` options (game closed, Steam running; real time), logs go to `<archive>/headless-logs/`, read each with `check_session.py sessionN --log <that log>` (repeat `--log`). Screen questions and anything that needs the player's hands need the owner.
- **Read a run**: `check_run.py MISSION`, `acmi_check.py`, `acmi_objects.py`, `gamelog.py`, `paths.py` (prints where the game's folders were found; override with `NO_GAME_DATA`, `NUCLEAR_OPTION_DIR`, `NO_WORKSHOP`, `NO_ARCHIVE`), `evidence.py` (archive logs and replays).
- **Other**: `survey_missions.py` (shape statistics of editor-written missions), `mission_diff.py`, `extract_game_data.py` (needs UnityPy), `decompile_game.py` (needs ilspycmd), `promote_loadout_registries.py`, `build_example.py`.

**CLI convention:** each script documents a `Usage:` line and uses argparse (`--help` exits 0, unknown arguments exit 2). Where supported, `--json` prints machine-readable results. Exit 0 means success, 1 means a checked problem, and 2 means invalid usage or a missing prerequisite. Session names are positional (`python tools/session.py run sessionN`, `python tools/headless.py sessionN`); `headless.py --session sessionN` remains accepted. `nom.py` index entries use `kind:name`; document ids use `doc:<path without .md>`.

**New workflow files:** `sessionlib.py` holds the generator helpers. `session.py run sessionN --headless` stages, runs, reads, writes `results.json`, and removes the staged missions; `session.py read sessionN` reads an already played session. `headless.py` appends every run to `test_cases/sessionN/headless.json` with its log and replay names. `extract_game_data.py --check` checks candidates against the installed game and `candidates/extraction-build.json` (build hash and file hashes); its default mode writes the extraction. `build_example.py --check` compares generated examples without rewriting them; `--write` rewrites them.

## 5. How a session is run (the pattern that works)
1. Design: put every question that should simply load into **one mission**; keep **one abort-candidate per mission**. Make the observer the replay or the log, not the player's memory. A held-back `SpawnUnit` marker vehicle turns the replay into a timeline of what fired; `GiveScore` shows as `Player rank up` in the log; the end shows as `FinishGame` in the log.
2. Write `tools/gen_sessionN.py` with `session.Session`; add each mission with a question, a prediction, and the `units` whose fate you read.
3. `python tools/evidence.py archive`. **Headless** (no input needed): `python tools/session.py run sessionN --headless` to stage, run, read and archive; or `python tools/headless.py sessionN` for an already staged session. Keep hands off the keyboard and run nothing else during the run; keep only runs in which the player aircraft flew undisturbed (the report flags a steep altitude drop). **Flown**: stage with `python tools/session.py run sessionN`, then give the owner **one section of instructions at a time**: short, numbered, "start it, do X, quit to the list, say done"; they take no notes unless a question needs the screen.
4. Read: `python tools/session.py read sessionN` writes `results.json`; use `check_session.py sessionN` and `acmi_objects.py` for details. Write `RESULTS.md`. **Then update the product**: facts, rule, schema, GUIDE, registries, components and cards, remove the settled item from `library/unknowns.json` and `ROADMAP.md` section 2, add a pinned test, `python tools/nomlib/cards.py`, `python tools/index.py`. Re-run all tests. Remove any manually staged missions with `session.Session.remove_from_game`.
5. Mutation-check new logic (copy the repo, change one threshold or condition, the suite must fail); an unconnected equivalent change is fine.

## 6. Things learned the hard way
- `AfterLoad` in `Player.log` does **not** mean a mission ran. A mission that throws at its start has no replay. `check_session.py` classifies: refused when the list was read / refused at load / started, threw, no replay / ran.
- A mission whose JSON does not convert to the game's classes is logged ("Unexpected error when loading") the moment the mission list is opened, so shape checks need no start.
- Replays do not record guns and cannon, containers, pilots or parachutes; weapons are recorded by name. "Removed without destroyed" does not mean alive (it is also what landing, a `RemoveUnit` and a pilot leaving the aircraft look like). The replay clock reads about 1 s + 2% more than the mission timers. A replay whose zip is empty (the game was closed early) is read from the raw `.acmi` next to it. `check_session.py` reads the latest matching run in `headless.json`, including a run that left no replay. An explicit `--log` uses its time window; without a record, it chooses a substantial matching replay. `--replay MISSION=FILE` overrides replay selection. A refused, incomplete, exception-bearing or unconfirmed run exits 1. An old replay is not proof of a clean run after its log has rotated away.
- Evidence rules for tools that gate work (from the audit): a check exits 1 on refused, incomplete or unconfirmed evidence and on an empty plan; the latest run in `headless.json` supplies its own log and replay with no fallback to an older one; session cleanup removes only a mission whose marker, hash, `meta.json` and file set are exactly what `install.py` wrote; `plan.json` records the creation time, git commit and game build hash.
- The game ignores fields it does not know (typos silently do nothing) and loads missions with many fields missing; "it loaded" does not prove a field name.
- AI aircraft need somewhere to land or they eject at about 18-21 s; an active position objective for their faction keeps armed Fighter1 flying. The tail hook is a loadout item. The format has no orders for aircraft. See GUIDE section 4.
- `EndGame` is read from the side of the objective's faction (the compiler flips it so `end.result` is what the player sees). `ReachWaypoints` was completed in a headless run (the unattended player aircraft flew through the waypoint); `SpotUnit` and `SuccessfulSortie` were completed only in played sessions, and whether a headless run's aircraft can complete them is not tested.
- Windows and the Bash tool: backslashes and `\n` inside heredoc Python get mangled. Write scripts with the file-writing tool, use `chr(10)` for newlines, and avoid `sleep` in shell loops (use an `until` loop).
- Read files you did not write before publishing them; never put usernames or home paths in tracked files.

## 7. Where the project stands (details in `ROADMAP.md`)
Sessions 1-22 and the session 24 series (24, 24r, 24s, 24t, 24u) are played. What is verified is in the product and summarized in `ROADMAP.md` section 1; what is open is in section 2 (36 edge items: exactly `library/unknowns.json`). Session 24 settled three unknowns (duplicate names, built-in names, friendly loss) and narrowed two.

Handoff state:
- Repo: `main` only, one worktree, no other branches. Generated outputs (`out/`, caches) are removed. `.claude/settings.local.json` is the owner's local permission setting, not a repo artifact; leave it.
- Game folder: the seven Silent Eclipse missions are not installed now (the folder was checked after the last install). Replays of mission 1 are in the game's Replays folder (`SilentEclipse_1_SilentVector`, 22:17); no record of who ran them is in the repo. Rebuild the specs (ROADMAP 3.3) before reinstalling.
- Open problems: `bugs.md`, with resolved items (and how each was checked) and open items.
- Next: `plan01.md` (headless chunks HL-2 to HL-5, then the owner chunks U-1 to U-3) and ROADMAP section 3 (skill and prompt changes, Silent Eclipse).

## 8. Working with the owner
They want fewer words, honesty about what is unverified, no unrequested files or commits, deletion of things that served their purpose, and every question deferred to the end unless you are blocked. They were happy with: combined sessions, short numbered instructions, results explained in plain terms with the consequence for the product, tests run without them whenever the game allows it. Tell them plainly when a prediction failed.
