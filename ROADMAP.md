# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and matches what was asked as closely as possible.

Work is grouped into phases in rough priority order. `[x]` is done, `[ ]` is open. Nothing open here stops a mission from being built, verified and played today, but Phase 3 lists ways a mission can PASS and still not play as intended.

## Audit record
1. **Outside audit (OpenAI Codex, model `gpt-6-astra`, extra-high reasoning, on a disposable copy).** It built missions with the three tools and attacked them with bad input, then stopped early at a usage limit. All of its findings were fixed: a mission named `spec` overwrote its own spec; installing as `meta` overwrote the mission with its metadata; a lone Unicode escape truncated `spec.json`; the verifier passed a ring of events that wait for each other and a timer stopped before it could fire; `new --pattern` ignored `--map` and `--faction`; a misspelt field inside an action object (`end.dealy`) passed silently. A full Codex report is still wanted when its quota allows.
2. **Second audit (adversarial, by the maintainer).** Every documented command was run; every catalog unit's `use` fragment was compiled; every component example and pattern was compiled and verified; bad input was fed to all three tools; the tree was scanned for usernames and home paths (none). This is now the regression suite (Phase 2).
3. **Field test: "Midnight Hammer" (October 2026).** A simulated player (Haiku) researched Operation Midnight Hammer and wrote a casual request: a Darkreach strike package with decoy fighters, a jammer, a cruise-missile opener, two hardened sites and a city complex, a tanker meet, interceptor waves and a debrief. A Sonnet agent built it with the tools alone, and an Opus reviewer checked the request, the agent's log and the output. The mission built with **PASS and 0 warnings but was most likely not winnable**: 5 penetrator bombs against 12 armour-tier 6-8 buildings, all required; 6 buildings of one site on the seabed; that site 600 m from a native airbase; escorts and interceptors that per the library's own facts fly home and land; and an untested player airframe reported as "nothing relies on unknowns". The tanker and the submarine volley were faked (a waypoint, a timed removal), honestly. Its findings are in Phases 3 and 4, marked *(MH)*. This request should become the first case of the evaluation set.

## Phase 1: Slim the repository
Remove what the agent and the user do not need, so the agent reads less and nothing points at missing files.

- [x] Delete `archive/`; drop the `evidence` paths that pointed into it; remove the dead catalog-building code; trim `tools/paths.py`; `install --force` backs up to `~/Documents/NuclearOption-Reference-backup/` and says so.
- [x] Make `tools/validate_mission.py` a library only; remove unused imports and variables; pyflakes in CI.
- [ ] Rewrite wording left over from the research setting: `library/unknowns.json`, `library/facts.json` and component pitfalls cite "session N", "headless runs" and replay details (`unk.headless-primeva`, `unk.player-triggers-headless`). State what was observed in plain terms; this text reaches the agent through `catalogUse.py use`.
- [ ] Fold `tools/mission_builder.py` into `nomlib/` and drop its unused helpers.
- [ ] Review the remaining files for anything the agent never uses (for example unused `library/entities/` cards, unused registry fields) and remove or merge it.

## Phase 2: Testing foundation
Every later change should be measured, not guessed.

- [x] **Regression suite (pytest, `tests/`)** run with pyflakes in CI on every pull request (Python 3.10 and 3.13): every pattern; every catalog unit's and weapon mount's `use` fragment; the documented commands; the SKILL.md worked example through export; export destinations and fallbacks; install refusals and `--force` backup; bad input; `after` cycles; `ops rename`; closed output pipes. `work/`, `exportedMissions/` and the game folder are redirected to a temporary directory (`NO_WORK`, `NO_OUT`, `NO_GAME_DATA`, `NO_BACKUP`).
- [ ] Extend the suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, corrupt `spec.json`, the verifier's graph findings, and a test per Phase 3 check as it lands.
- [ ] **Evaluation set for the agent.** 15-30 plain-English requests from simple to complex (strike, escort, defend, naval, timed waves, branching), each with what a correct mission must contain: units and counts per side, required triggers and actions, how it ends, a time window, and that the player can complete it. Start with the Midnight Hammer request. Automate the field-test loop (simulated user → builder agent → reviewer agent, with logs) and record a baseline score per model. Run it on demand, since it needs an LLM.

## Phase 3: Make PASS mean playable
The verifier proves a mission loads and its event graph is sound. The field test showed it can still pass a mission the player cannot win or that is broken on the map. These checks close the gaps the tools can see.

- [ ] **Player feasibility check** *(MH)*. For each `destroyed` objective the player must complete, compare the player's ordnance (rounds and weapon type from the loadout) with the number and armour tier of the targets, and warn when it cannot add up (5 bombs, 12 hardened buildings, `order: all`); suggest `order: "some"` or fewer targets. Add an unknown for weapon damage against armour tier: there is no fact on what kills what.
- [ ] **Placement correctness** *(MH)*.
  - Check terrain for every member of a `cluster` (and `convoy`, `formation`), not only the centre; let `auto` find a site that fits the group's radius.
  - Add a rule: buildings, scenery and containers over water (they were written at the water fill height, y = -198, with no finding).
  - Keep `auto` sites clear of native airbases, and report every `auto` move ("Isfahan moved 3.5 km to (x, z)"). Document the 600 m spacing between `auto` sites and make it a parameter.
- [ ] **Report the unknowns a mission touches** *(MH)*. Add a verification section listing every `not tested` mechanic and every `unk.*` the mission depends on (for example a player air start in a type other than Fighter1, CAS1 or AttackHelo1, which `shell/player.json` currently marks as verified). Show each note once and only where it applies (the Fighter1 keep-alive note printed four times, for a faction that had an airbase).
- [ ] **Hidden events** *(MH)*. Add `"hidden": true` to events, defaulting to on for pure timers and bookkeeping (`seconds`, `events_done` with no message), so "Mission too long" and "Volley impact two" do not show up as objectives.
- [ ] Mark the existing static-analysis limits clearly in the report: a mission that depends on the player flying somewhere is "conditional"; a timer stopped by a conditional stopper is not flagged; `faction`, `settings` and `player.aircraft` contents are checked by the schema only; `warning` rules never fail (`--strict` does); faction names other than Boscali and Primeva report as "Other".

## Phase 4: Agent understanding and accuracy
Make the agent understand the world and the request, follow the procedure every time, and still build what the user actually described.

- [ ] **Map understanding (discuss the design first).** The agent cannot see the map: the only names it can look up are airbases, `where` answers one point at a time, and the field-test agent wrote its own (wrong) heightmap script and put a site near open water *(MH)*.
  - Derive regions from the heightmaps (islands, lobes and peninsulas, water bodies and straits, mountain areas, flat zones) with boundary, centre, area, height range and grid cells; name them once by hand (a per-map gazetteer).
  - A text overview per map for the agent: map size (Heartland ±41 km of terrain, Ignus ±82 km; neither is in SKILL.md today), regions, airbases with coordinates, and a small ASCII map.
  - Positions by place (`{"place": "...", "auto": "land"}`) and area queries: "N flat sites spaced D apart near X", "open water between X and Y", "a route from X to Y".
- [ ] **Check the result against the request.** Add an `intent` block to the spec, written from the request before any units: units per side and kind, required events, triggers and actions, expected ending(s), time window, "the player can complete every objective", which objectives the player sees. `build` compares the metrics with it and fails on a mismatch unless waived.
- [ ] **Substitutes for what the game lacks** *(MH)*. A concept table the agent can search: submarine or cruise-missile strike → ships that fire them (Destroyer1 "vertically launched cruise missiles"; firing untested) or a timed removal; aerial tanker → aircraft `fuel` below 1 plus a refuel stop at an airbase or a refuelling ship; decoys, SEAD, escort, CAP → not scriptable (AI aircraft take no orders). `find submarine` should answer with these instead of "no match"; `find` should also index the weapons units carry, not only mounts.
- [ ] **Correct and complete the docs the agent relies on** *(MH)*.
  - The `unit.aircraft` pitfall says AI aircraft "fly straight"; facts `ai.eject`, `ai.native-landing` and `can` say an aircraft with no target heads for its faction's airbase and lands. Make them agree.
  - Document that event lists accept a group id (`"destroyed": ["Fordow"]` expands to every member; `compile.py` `expand()`), and have `show` list member ids.
  - Document relative positions such as `{unit: "Player", range, bearing}` with an escort example; consider offsets relative to a heading (`ahead`, `right`).
  - Document whether a `reached` point's range is 3D and how `alt` is used.
  - `list airbases` should show coordinates, grid and which aircraft can use each (the agent ran `use` seven times); `can ... can_ai_launch` should cite fact `ai.airbase-relaunch`.
- [ ] **Whole-spec workflow.** Let the agent write one `spec.json` and build it (`missionEngine.py new NAME --spec FILE` or `build FILE`), instead of many `add` calls with JSON in shell quotes. Keep `add`/`set`/`remove` for small fixes. This also removes most shell-quoting trouble on PowerShell and cmd.
- [ ] **Restructure `SKILL.md`.** A short mandatory procedure (request → intent → plan → spec → build → compare with the request, including feasibility and unknowns → hand over) and a reference file of hard requirements and pitfalls. Add a request-to-spec checklist, defaults for what the request leaves out (map, player aircraft, start, enemy strength, time limit, ending), which missing details are worth one question, and a complete worked example from description to spec. The field-test agent skipped the "compare the metrics with the request" step and missed a listed unknown *(MH)*.
- [ ] **Reject invalid edits (discuss first).** `add` and `set` save an entry that does not compile. Refusing it outright breaks step-by-step building (an event added before its unit is "not yet", not wrong), and the compiler stops at the first failing stage, so other problems come and go. A safe version refuses only problems local to the new entry (unknown fields, wrong types, unknown type keys).
- [ ] **Output fit for agents.** Short, stable output with a `--json` mode wherever it is missing.
- [x] No traceback when output is piped into `head`; `add` saves before it reports; `ops` suggests `vehicles` for `vehicle`.

## Usability
- [x] **Export.** `missionEngine.py install NAME` (alias `export`) writes the game's Missions folder and `exportedMissions/NAME/` by default; `--export game` or `--export local` picks one; without the game it says so and writes `exportedMissions/` only.
- [x] **`use` output works as printed**: event-content things print the `allowEventContent` step; disabled mounts say "do not use"; `guide` examples use neutral ids, and the fleet example works on both maps.
- [ ] Patterns are map-specific: `naval_transit` fails on Heartland (`--map Terrain1`): not open water, and an airbase Heartland does not have. Say which map each pattern needs, or refuse `--map` for a pattern that cannot move.
- [ ] **`ops` on a built mission** edits the built file only; the next `build` discards the edit (it says so). Editing a built mission back into its spec, or importing an editor-saved mission into a spec, is not supported.
- [ ] **No `undo`** for `add`/`set`/`remove`; `spec.json` is plain JSON and can be kept in git.

## Data
- `catalog/catalog.json` values ending `-UNV` are not supported by the game's files; 7 `UNK` remain (the UFO placeholders).
- Vehicle, ship and building weapon lists come from the prefabs (`stats.weapons`); the wiki's unit class and weapon type remain the source for those two fields.
- 37 behaviours are listed as unknown in `library/unknowns.json`. Nothing there or in `library/facts.json` covers weapon damage against armour tier yet (see Phase 3).
