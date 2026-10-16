# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and matches what was asked as closely as possible.

Work is grouped into phases in rough priority order. `[x]` is done, `[ ]` is open. Nothing open here stops a mission from being built, verified and played today.

## Audit record
The release candidate was audited twice before publication.
1. **Outside audit (OpenAI Codex, model `gpt-6-astra`, extra-high reasoning, on a disposable copy).** It built missions with the three tools and attacked them with bad input, then stopped early at a usage limit. All of its findings were fixed: a mission named `spec` overwrote its own spec; installing as `meta` overwrote the mission with its metadata; a lone Unicode escape truncated `spec.json`; the verifier passed a ring of events that wait for each other and a timer stopped before it could fire; `new --pattern` ignored `--map` and `--faction`; a misspelt field inside an action object (`end.dealy`) passed silently.
2. **Second audit (adversarial, by the maintainer).** Every documented command was run; every catalog unit's `use` fragment was compiled (133 of 134 pass; the UFO needs event content); every component example and pattern was compiled and verified; bad input (malformed JSON, NaN, path-like names, corrupt spec) was fed to all three tools; the tree was scanned for usernames and home paths (none).

A full Codex report is still wanted when its quota allows.

## Phase 1: Slim the repository
Remove what the agent and the user do not need, so the agent reads less and nothing points at missing files.

- [x] Delete `archive/` (the research history, retired scripts and test sessions; about 470 files, 6.4 MB).
- [x] Drop the `evidence` paths from `library/facts.json` (they pointed into the deleted archive), and the code that printed them.
- [x] Remove the dead catalog-building code from `tools/nomlib/catalog.py` (`build`, `build_entries`, `spec_of`, `evidence_rows` and the helpers and constants only they used).
- [x] Trim `tools/paths.py` to what `install.py` needs (dropped `build_stamp`, `MANAGED`, `WORKSHOP`, `REPLAYS`, `HEADLESS_LOGS`).
- [x] `install.py --force` now moves a replaced folder to `~/Documents/NuclearOption-Reference-backup/overwritten/` (`paths.BACKUP`, override `NO_BACKUP`) and prints where it went.
- [ ] Rewrite wording left over from the research setting: `library/unknowns.json`, `library/facts.json` and component pitfalls cite "session N", "headless runs" and replay details (`unk.headless-primeva`, `unk.player-triggers-headless`). State what was observed in plain terms; this text reaches the agent through `catalogUse.py use`.
- [x] Make `tools/validate_mission.py` a library only (its command line duplicated `verification.py`).
- [ ] Fold `tools/mission_builder.py` into `nomlib/` and drop its unused helpers.
- [x] Remove unused imports and variables (`re`, `comp` in `nomlib/compile.py`; `math` in `nomlib/ops.py`; the unused `anc` result, keeping the call that reports `after` cycles) and add a pyflakes lint step in CI.
- [ ] Review the remaining files for anything the agent never uses (for example unused `library/entities/` cards, unused registry fields) and remove or merge it.

## Phase 2: Testing foundation
Every later change should be measured, not guessed.

- [x] **Regression suite (pytest, `tests/`).** Every pattern builds and passes; every catalog unit's and weapon mount's `use` fragment compiles and passes (the UFO with event content enabled; disabled mounts print "do not use"); the documented commands run; the SKILL.md worked example builds and installs; install refusals and `--force` backup; bad JSON, NaN, path-like names, unknown fields, `after` cycles; `ops rename`; closed output pipes. `work/`, `out/` and the game folder are redirected to a temporary directory (`NO_WORK`, `NO_OUT`, `NO_GAME_DATA`, `NO_BACKUP`).
- [ ] Extend the suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, corrupt `spec.json`, and the verifier's graph findings.
- [ ] **Evaluation set for the agent.** 15-30 plain-English mission descriptions from simple to complex (strike, escort, defend, naval, timed waves, branching), each with what a correct mission must contain: units and counts per side, required triggers and actions, how it ends, a time window. Include a scoring script and record a baseline score.
- [x] Run the suite and lint in CI (GitHub Actions, `.github/workflows/tests.yml`) on every pull request.
- [ ] Run the evaluation set in CI once it exists (it needs an LLM, so likely on demand rather than on every pull request).

## Phase 3: Agent reliability and accuracy
Make the agent follow the procedure every time while still building what the user actually described.

- [ ] **Named places (gazetteer).** The only names the agent can look up are airbases, so requests like "defend the coastal town" or "strike the bridge" make it invent coordinates.
  - Build a per-map list of towns, ports, bridges, ridges, valleys, coasts and islands with position, size and terrain type (source: the game's files, the map, or hand-placed).
  - Let positions refer to them (`{"place": "...", "range", "bearing"}`) and add `catalogUse.py find`/`use` support.
  - Add terrain queries the agent needs: "flat land near X", "open water between X and Y", "a route from X to Y".
- [ ] **Check the result against the request.** Verification proves a mission is valid, not that it is what was asked.
  - Add an `intent` block to the spec: units per side and kind, required events, required triggers and actions, expected ending(s), time window.
  - `build` compares the verification metrics with it and reports each mismatch; a mismatch fails the build unless waived.
  - The skill tells the agent to write `intent` from the request before adding any units.
- [ ] **Whole-spec workflow.** Let the agent write one `spec.json` and build it (`missionEngine.py new NAME --spec FILE` or `build FILE`), instead of many `add` calls with JSON in shell quotes. Keep `add`/`set`/`remove` for small fixes.
- [ ] **Reject invalid edits (discuss first).** `add` and `set` save an entry that does not compile. Refusing it outright breaks normal step-by-step building (an event added before its unit is "not yet", not wrong), and the compiler stops at the first failing stage, so other problems come and go. A safe version refuses only problems local to the new entry (unknown fields, wrong types, unknown type keys) and keeps cross-references as "not yet". It changes the documented behaviour, so agree it first.
- [ ] **Restructure `SKILL.md`.** Split it into a short mandatory procedure (request → intent → plan → spec → build → compare with the request → hand over) and a reference file of hard requirements and pitfalls that the agent looks up when needed. Add a request-to-spec checklist and one or two complete worked examples from description to finished spec.
- [ ] **Defaults and ambiguity.** Write down the defaults the agent uses when the request is silent (map, player aircraft, start position and altitude, enemy strength, time limit, ending) and which missing details are worth one question.
- [ ] **Output fit for agents.** Make every tool output short and stable enough to parse, with a `--json` mode where missing.
- [x] No traceback when the output is piped into `head` (BrokenPipeError); `add` saves before it reports.
- [x] `ops` with a singular list name (`vehicle`) now says "did you mean 'vehicles'" instead of listing no names.

## Verification gaps (the verifier can pass a mission that will not behave as intended)
- [ ] Timing analysis is static. It follows timers and event chains, not what a player does, so a mission that depends on the player flying somewhere is reported as "conditional", not wrong.
- [ ] A timer stopped by a stopper that is itself conditional is not flagged (only a certain, timer-driven stop is).
- [ ] Nested object fields are checked only for the actions and triggers that document their keys (`end`, `score`, `environment`, `airbase`, `near_units`, `dialogue`, `sortie`); `faction`, `settings` and `player.aircraft` contents are checked by the schema or not at all.
- [ ] Rules at `warning` level never fail a mission (`--strict` makes them fail).
- [ ] BLUFOR and OPFOR are fixed as Boscali and Primeva; a mission file with other faction names reports them as "Other".

## Usability
- [x] **Event content.** `catalogUse.py use` on the UFO and the five event-content mounts prints the `set NAME settings.missionSettings.allowEventContent true` step first; on a disabled mount it says not to use it instead of printing a command that fails.
- [ ] **Shell quoting.** JSON on the command line needs single quotes in bash; PowerShell and cmd need `@file` or a pipe into `-` (documented). The whole-spec workflow (Phase 3) removes most of this.
- [x] **`catalogUse.py guide` examples** used ids from their source pattern (`Escort`, `Taker`, `ConvoyDown`); they now use neutral ids, consistent across examples.
- [x] **Group examples are map-specific**: the fleet example now sits in water on both maps (tested). Land examples are still placed for Heartland.
- [ ] Patterns are map-specific: `naval_transit` fails on Heartland (`--map Terrain1`): not open water, and an airbase Heartland does not have. Say which map each pattern needs, or refuse `--map` for a pattern that cannot move.
- [ ] **`missionEngine.py ops` on a built mission** edits the built file only; the next `build` discards the edit (it says so). Editing a built mission back into its spec is not supported.
- [ ] **No import of an existing mission into a spec**: an editor-saved mission can be edited with `ops` but not converted to a spec.
- [ ] **No `undo`** for `add`/`set`/`remove`; `spec.json` is plain JSON and can be kept in git.

## Data
- `catalog/catalog.json` values ending `-UNV` are not supported by the game's files; 7 `UNK` remain (the UFO placeholders).
- Vehicle, ship and building weapon lists come from the prefabs (`stats.weapons`); the wiki's unit class and weapon type remain the source for those two fields.
- The optically guided bombs and 37 other behaviours are listed in `library/unknowns.json`.
