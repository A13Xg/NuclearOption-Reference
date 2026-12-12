# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and plays the way the user asked.

`ROADMAP.md` is the only status and planning document. `[ ]` is open; **needs owner** marks an item waiting on a decision, on material only the owner has, or on play in the game. Finished work is summarised under "Done"; `library/facts.json` holds what play showed.

## Where it stands
- The tools build missions that load: every pattern and every catalog unit's `use` fragment compiles and verifies, and the suite (CI on every pull request) covers them.
- `build` now shows more than "it loads":
  - RELIES ON: untested mechanics and unknowns;
  - PLACEMENT: where everything ended up, and each route's legs;
  - PLAYABILITY estimates: ordnance against targets (with point defence), threats to protected units, air defence along the player's path, SAM sites that will not fire, events that can never happen, where the player rearms and refuels, lulls too short to rearm in, and a difficulty rating;
  - INTENT: a comparison with what was asked.
- In-game test sessions (October 2026) settled hidden objectives, the 3D range of `reached`, how StratoLance sites must be built, what escorts and AI vehicles do, and how far the heightmap can be trusted. The game's own mission Altercation was compared with its replay.
- Measuring: 25 evaluation cases on a difficulty ladder (16 of them drafts awaiting review), failure buckets and a batch score in `evaluate.py`, and a model-agnostic runner (`eval/run.py`). No baseline score has been run yet (Phase 2).

## Open work, in priority order

### 0. Pinned: decisions for the owner
Found in the December 2026 audits and not changed, because each needs the owner's decision or play. Carried over from the earlier audit unless marked *(new)*.
- [x] **decided (December 2026):** a game update could change catalog values silently. `tools/extract/catalog_check.py` (maintainers only: reads a local install read-only, writes nothing, never in CI or the tests) compares about 7,500 values with the game and reports only the expected differences it names (decFixUpdate B1).
- [ ] **needs owner:** *(new)* **The heightmaps are not from the game's files.** `world/terrain` has no recorded source; its degree-based extents point to a third-party (Tacview-style) export, and it is off by up to about 50 m. The game builds its ground from meshes in `sharedassets1.assets`: 256 Heartland tiles (`terrain2_tile#`, 5,120 m squares in local coordinates) and 18 Ignus island meshes (`terrain_naval_island#`). Placing them from the scene files and sampling them would give the game's exact heights, to be checked against the replay heights and native building altitudes already recorded. Every terrain check and the 15 m floor depend on this. The same file holds 98 road meshes, city blocks and bridges (see map understanding).
- [x] **decided (December 2026):** the `missiles` and `pilots` unit lists are checked against game keys. The catalog has `missiles` (the 40 missile, bomb and shell unit types the game does not disable, with the mounts and units that fire each) and `pilots` (`pilotDismounted`); rules `missile-type-known` and `pilot-type-known` fail a misspelt type with the closest keys (decFixUpdate B2).
- [x] **decided (December 2026):** the dead code is gone: `route.py` `_ok` and `nomlib/library.py` `reset` (decFixUpdate C1).
- [x] **decided (December 2026):** the research-era wording ("session N") in `library/facts.json`, `library/unknowns.json`, a component and a pattern is rewritten as plain statements of what was observed; the ids are unchanged (decFixUpdate C2).
- [x] **decided (December 2026):** `unk.headless-primeva` (a limit of the old test harness) is retired (decFixUpdate C3).
- [x] **decided (December 2026):** `LEDGER.json` #23 and #6-10 now state the facts: no `HANDOFF.md` was committed, and `ew_medusa`, `ew_cover` and `sandbox_*` are specs in the git-ignored `work/`, not examples (decFixUpdate C4).
- [x] **decided (December 2026):** mission revision labels are removed; names are plain ("Island Strike") (decFixUpdate C5).
- [x] **decided (December 2026):** `examples/three_phase_sead/` held only field-test records (no spec or brief) and is deleted, as `testPromptGuide.md` says (decFixUpdate C6).
- [x] **decided (December 2026):** `templates/briefings/DESIGN_SPEC.md` keeps only the current specification (decFixUpdate C7).
- [x] **decided (December 2026):** `Local Missions Folder.lnk` and `analysis/` are in `.gitignore` (decFixUpdate C8).
- [ ] **needs owner:** The 15 m vehicle floor (phase 2) now has game data behind the question; it still needs a play test.
- [x] **decided (December 2026):** the design numbers that are not game facts are in `tools/nomlib/defaults.py`, each marked as a design default or measurement with its source: the 300 m attack height, the 150 m/s cruise speed, the rearm turnaround (now 300 s, the owner's design default; about 105 s on the ground was measured at Maris), the 5,000 m AGL air-start default and the `compose front` aircraft mix; the ground mixes now come from the game's platoons (decFixUpdate B5).

### 1. Measure the agent (Phase 2)
- [x] **dropped (December 2026):** restoring the original Midnight Hammer and Night Rescue request texts. The two reconstructed cases stay as ordinary hard cases (decFixUpdate D4).
- [x] **The runner** (decFixUpdate D3): `eval/run.py` drives any model through the repository's own tools (the Anthropic Messages API, any OpenAI-compatible endpoint, or `claude -p`), with turn, tool-call and wall-clock limits, a JSONL transcript per case in the git-ignored `eval/runs/`, and a `result.json` scored by `evaluate.py`. See `testPromptGuide.md`.
- [ ] **needs owner:** a baseline score per model with `eval/run.py` (the owner decides when to spend), then a score before and after each change in phase 1b.
- [ ] **needs owner:** review the 16 draft cases (`"status": "draft"` in `eval/cases/`); a reviewed case drops the field and counts. `iraqi_freedom` checks its second wave by loadout role: two or more Boscali AI aircraft with a strike loadout (`expect.loadouts`, December 2026).
- [ ] An Ignus carrier-strike pattern *(IS)*.
- [ ] Fold the session-log stats into the score (`--why` coverage, failed calls, request and final message logged, a passing build).
- [x] **A difficulty ladder and failure buckets** (decFixUpdate D1, D2): 5 trivial, 10 mixed and 10 hard cases (naval, SEAD, chained phases, Ignus, capture, the Iraqi Freedom night strike with a second wave that can strike ground targets); `evaluate.py --batch` reports the pass rate per rung and sorts every failure into schema, spatial, referential or intent. Eight draft cases have a hand-written spec in `eval/fixtures/` that scores PASS (tested).

### 1b. Plan before placing (architecture review, December 2026)
The review asked whether the repository keeps the model out of the raw mission file, discloses the catalog progressively, resolves positions in code, and repairs one failing piece at a time. It mostly does: the agent writes a spec and never the mission JSON; `catalogUse.py` discloses on demand (`guide`, `find`, `use`); `auto`, `near`, `agl`, routes and `compose` resolve geometry; the compiler lists every problem at once, and the verifier and INTENT check the result. The gaps are below, in order. MCP is not needed: the agent already calls narrow command-line tools and gets strict errors back.
- [x] **The intent block becomes the plan (a "threat list").** Done December 2026 (decFixUpdate E1): `intent.plan`, `missionEngine.py plan`, `for: ID`, `plan.ID` INTENT rows, PLACEMENT and the brief draft trace back; SKILL.md is plan-first. Today `intent` gives counts per side and type, written first but checked only after the build. Let each entry also say where (a place or a relation, not coordinates), why (the words of the request it answers) and, for aircraft, the declared loadout (keys or a named preset). Add a `missionEngine.py plan NAME --spec FILE` step that checks the plan alone, before any placement: unit, weapon and preset keys exist; the side fits the game's own missions (`registries/faction-use.json`); every entry quotes the request. Let units name the plan entry they fulfil (`for: ID`) so INTENT, PLACEMENT and the briefing trace back to it. This separates "misunderstood the request" from "botched the translation".
- [x] **Placement by relation, not coordinates.** Done December 2026 (E2, E3) except named places (phase F): `from` anchors with absolute bearings, heading-relative offsets, `compose sites` budgets that report placed against asked, `avoid`. Named places (see map understanding), anchors relative to an airbase or unit (`{"from": "Maris Airport", "bearing": 300, "km": 8}`), offsets relative to a heading (`ahead`, `right`), and placement budgets in `compose site` ("6 SAM sites in this area, at least 1 km apart"). Keep flagging rather than silently spreading: `auto` already reports every move and warns past 1 km.
- [x] **Air starts need an altitude.** Done December 2026 (E8): the default is marked in PLACEMENT and printed for the handover. A ground unit's height already comes from the heightmap; an aircraft in the air without `alt` or `agl` gets 5,000 m AGL and a line in the build. Decided (2026-12-09): keep the 5,000 m default; make it an error only if play shows aircraft crashing or ignoring objectives.
- [x] **Loadouts: custom first, presets as a floor.** Done December 2026 (E4): role presets from each aircraft's stations, `armed` retired, `use` prints stations then presets, the strike-without-surface warning, `expect.loadouts`. Lead the docs and `use` with each station's options; print every preset's contents; add role presets (air, strike, SEAD, anti-ship) built from game keys; the plan entry declares a loadout so a default is a visible choice. Folds in the phase 3 item on hidden presets.
- [x] **Errors a harness can feed back one at a time.** Done December 2026 (E5): path, rule id and fix on every problem, `--json` on build, new, add, set and plan, rule-id buckets. `build --json` exists; give every problem a path (`units[3]` / the unit id), the rule id and a one-line fix, so an automated loop can return only the failing entry. Keep the explanatory prose for people.
- [x] Extend the regression suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, a corrupt `spec.json` (December 2026, E9: `tests/test_ops.py`).

### 2. Make PASS mean playable (Phase 3)
- [x] **Stale events** (done December 2026, decFixUpdate G1: event `about: ID`, rule `stale-event`): messages that fire after the phase they describe is over ("Now or never" after the pickup) *(NR)*. An optional `about: id` on events would also catch warning zones placed far from the unit they warn about. **needs owner** to agree the field.
- [x] `auto` `avoid: [ids]`: keep a site clear of named units or objective positions. Done December 2026 (E3): `avoid` and `avoid_m` (events' points are read before placement).
- [ ] The armour-aware feasibility estimate. One run showed no simple threshold (`combat.armour-tier-observed`); more pairs are needed (`unk.weapon-vs-armour`, **needs owner** to play). Sharpened *(IF)*: the check cites the tier-8 bunker that survived seven AGM-1 hits, but with a GPO-500 aboard it still assumes one hit (`analysis.py:284`), so every objective after that bunker looks reachable. *Partly done (December 2026, decFixUpdate G2):* the estimate counts three hits on a tolerance-3-or-more target the best weapon outrates by at most one tier (the MBT1 observation) and lists `unk.weapon-vs-armour` in RELIES ON; the rule still needs more pairs in play.
- [ ] Mark the static-analysis limits in the report: a mission that depends on the player is "conditional"; a timer stopped by a conditional stopper is not flagged; `faction`, `settings` and `player.aircraft` contents are checked by the schema only; faction names other than Boscali and Primeva report as "Other".
- [ ] The compiler refuses vehicles at or below 15 m on the heightmap, but the game's Tutorial 5 places its SAM site at 13-14 m. Revisit the limit, which came from vehicles that vanished near a coast (**needs owner** to play a test). Game data (December 2026): of the ground vehicles the game's 39 built-in missions place on the ground (not on decks, bridges or piers), 552 stand where the heightmap reads 7.6-15 m and 130 where it reads 6.4 m or less, with their saved heights 2-9 m above the heightmap; the workshop missions show the same (1,415 and 328). The heightmap reads low near coasts, so the floor may be measuring the heightmap's error rather than the game's rule. A test: a few vehicles at the developers' low positions in Expedition and To Sink a Carrier, plus controls inland.

- [ ] **Difficulty at a fixed 300 m attack height** *(IF)*: `ATTACK_AGL_M` leaves out StratoLance sites (their 500 m floor) and the Boltstrike (no line of sight at 300 m), so the score can be wrong either way. The Iraqi Freedom build's 2500 m start scored about 5.5 (HARD), and the builder removed units until it said NORMAL (`analysis.py:482`).

- [ ] **Depth (new):** `nomlib/depth.py` rates layers, groups, time from first contact, movers, later arrivals and chained steps, and `tools/compose.py` builds `site`, `column`, `front` and `phases`. Done (Dec 2026): `depth.max_flat` in the intent block, `compose patrol` (spawns with headings; AI aircraft take no waypoints), a terrain sight line in the way-in estimate and the difficulty rating (at the declared approach height). Open: let `site` take an objective position list and avoid existing units, and play `examples/deep_strike` to see whether the picket, belt and open flank behave as modelled (`unk.sam-network`, and whether a terrain-following start under 500 m is untouched by the StratoLance).
- [ ] **Faction AI as a mission tool (candidates from `analysis/area88`, needs play):** whether `startingWarheads` 0 stops the AI's nuclear weapons in a 60+ minute run (C20), what drives the ~200 s replacement cycle (C4), and whether `AIAircraftLimit` is per faction or per airbase (7 aircraft were alive at once when a carrier was a second base). Then promote the settled ones to `library/facts.json` and warn in RELIES ON when a mission can run past 45 minutes with unrestricted warheads.
- [x] (December 2026, decFixUpdate G4: both flagged; `agl` inside `at` is an error) RELIES ON should flag `unk.ground-start` for AI aircraft spawned on a ground airbase (the Area 88 AI shows the take-off timing), and the `agl`-inside-`at` trap (ignored with a misleading warning).

### 3. Agent understanding (Phase 4)
- [x] **Map understanding.** Done December 2026 (decFixUpdate F1-F4): `world/places.json` (regions from the ground grid, the game's own names from its map prefab and 39 built-in missions, our labels marked as such), `catalogUse.py map MAP` (the map in text with an ASCII map), `places`, `where` by place, positions that name a place (`{place, auto: land|water|road|town}`, `from: PLACE`), and PNGs in `world/maps/` for models that can see images. The agent cannot see the map; the only names it can look up are airbases, and `where` answers one point at a time *(MH, NR)*.
  - What the ground grids show (`world/terrain`, from the game's meshes, December 2026):
    - Heartland: 4,299 km² of land in its 81.92 km square (64 %), in two landmasses of 3,309 and 965 km² around an inland sea, plus five islands over 0.5 km²; 8 % of the land passes `is_flat_land` (relief 6 m within 60 m, above 15 m).
    - Ignus: 880 km² of land in its 163.84 x 81.92 km rectangle, so 93 % water; 18 island meshes, which make 20 pieces of land over 0.5 km² (the largest 240 km²).
  - Proposal:
    - derive regions (lobes, massifs, the inland sea and its channels, islands, flat zones) and name them once by hand;
    - give the agent a text overview per map (size, regions, airbases with coordinates, a small ASCII map);
    - let positions name a place (`{"place": "...", "auto": "land"}`), and add area queries.
  - Answered (December 2026): the game's map assets name only the airbases; its missions name a few more places (custom airbases and mission text), all used, marked `game`. Roads, towns and bridges are in (`auto: road|town`). The agent gets text, plus a picture for models that can see images.
- [ ] **Docs the agent still lacks:**
  - done (decFixUpdate G7): one vocabulary for settings and the `environment` action (`weatherIntensity`/`timeOfDay` against `weather`/`time_of_day`), with key ranges and what "rain" and "night" mean *(NR)*;
  - done (G7, `unk.player-aircraft-choice`): how to let the player choose their aircraft (no air start; spawn at a faction airbase), with the rank and funds it needs *(NR)*;
  - done (G7: no fact, `unk.helo-air-start-speed`): helicopter air-start speeds *(NR)*;
  - offsets relative to a heading (`ahead`, `right`), and that `bearing` is absolute (`compile.py:142`): `bearing 90` is east, not the right wing, unless the player heads north *(IF)*.
- [x] **Faction fit** *(IS)*, from `registries/faction-use.json` (the game's platoons and its 29 built-in missions): `use UNIT` shows the sides and platoons, `build` warns (`faction fit:`, never an error) when a unit's side is never given its type in the game's missions, and `compose front` and `site` take their unit types from the faction's own platoons (December 2026, decFixUpdate B4).
- [x] **`use UNIT` shows the weapon envelopes** (range, target altitude band, speed limit), unit weapon names (`RAM-45`, `StratoLance R9`) resolve in `use` with every carrier's envelope, and `catalogUse.py threats X Z ALT --spec FILE [--radius R]` lists what in a spec reaches a point or area at a height *(IS)* (December 2026, decFixUpdate B6).
- [x] (December 2026, decFixUpdate G4: listed, and a verified component's unknowns are kept) RELIES ON should list `unk.ignus-airbase-owner` when a mission uses an Ignus airbase *(IS)*. Rearming on a carrier deck follows the game code (stop within 120 m) but was not played. Sharpened *(IF)*: it also drops unknowns on verified components: night lighting, the join allowance a rearm needs, the carrier sortie, rearming on the deck, the owner of an airbase 5.7 km from the target, and an objective started after its targets have died.
- [ ] Native runway positions: the tools have only airbase centres, so placed units cannot be kept off a native runway or put on its apron automatically (the Maris apron in `last_stand` was read from a replay). Taking runways and aprons from the game's scene files would allow an `auto` "apron" site.
- [x] `find` indexes the weapons that units carry (kind `armament`, derived at load from the units' weapon lists), not only mounts (December 2026, decFixUpdate B6).
- [x] **Reject invalid edits.** Done December 2026 (E6, scope agreed by the owner). `add` and `set` save an entry that does not compile. A safe version refuses only problems local to the new entry (unknown fields, wrong types, unknown type keys).
- [x] `--json` output for `new`, `add` and `set` (December 2026, E5).

- [x] **Loadout presets are hidden and wrong for strike roles** *(IF)*: done December 2026 (E4). Was: `armed` takes the first option on every station (`nomlib/builder.py:215-230`), and `use` lists the preset names without their contents. For the Ifrit that gave air-to-air missiles only, so a second strike wave could not hit ground targets. Print each preset's mounts, add strike and air presets, and warn when a friendly strike group carries no anti-surface weapon (`allies` skips aircraft, `analysis.py:309`).

### 4. Open questions for play (needs owner)
- `unk.sam-network`: the exact radar distance limit (250-400 m), how many sites engage one target, and whether one radar serves several launchers.
- `unk.vehicle-route-following` and `unk.hold-false-drive`: when ground vehicles keep to their route or advance on their own.
- `unk.weapon-vs-armour`: hits needed per weapon and armour tier.
- Playing the original Midnight Hammer and Night Rescue missions: their files are not on this machine.
- *(IF)* Does an objective started after its targets have already died complete? If not, a mission that lets the player kill the SAMs first has no route to Victory.
- *(IF)* Does "Lost over the city" fire when the player leaves the aircraft on purpose, for example to win by ejecting or landing on a carrier?

### 4b. Player briefing
- [ ] The auto variant now follows how specialised the tasks are (`pick_variant`): the clock alone no longer counts as a way to fail, so a limit plus one protected unit is Standard, not Full. Revisit the thresholds after the first field-test briefings.
- [x] (December 2026, decFixUpdate G8: a forced basic or standard warns) A wave started after a phase (`after`/`dormant`) now makes the auto choice Full, but a user-forced Basic or Standard still does not show it: list relative timed calls in every template, or warn when the forced variant hides one.

### 5. Slimming (Phase 1)
- [x] The research-era wording in `library/facts.json` and `library/unknowns.json` is rewritten (decFixUpdate C2).
- [x] `tools/mission_builder.py` is folded into `tools/nomlib/builder.py`; its helpers with no callers (`add_player`, `install`, `PLAYER_LOADOUT`) are gone.
- [ ] Remove what the agent never uses. Checked in December 2026 and kept: every `library/entities/` card is reachable through `catalogUse.py use` and `search` (the session logs show the agent reading `mission.faction`), and every registry field that no code reads is a note, a description, evidence or a game fact (`faction-use.json` `factions`). Revisit with the evaluation runner's session statistics.
- [ ] `ops` edits the built file only; editing a built or editor-saved mission back into a spec is not supported. There is no `undo` for `add`/`set`/`remove` (`spec.json` can be kept in git).

## Done
- **Slimming:** `archive/` and dead code removed; `validate_mission.py` is a library; Python 3.10+; pyflakes and pytest in CI.
- **Whole-spec workflow:** `new`/`build --spec FILE|-` (every problem at once); `show` lists group members; patterns refuse a map they do not build on. The player's start can be placed relative to a unit (a carrier).
- **Placement:**
  - `auto` reports every move, warns on a move over 1 km and takes `max_move`, `spacing`, `airbase_clear`, `relief` and `prefer`.
  - Buildings and containers over water are errors; a `cluster` placed with `auto` keeps every member on land.
  - Routes take every position form, and each leg reports its length, steepest grade and arrival time.
  - A placement table.
- **Verification:** a `playable` check (no units, nobody to fly, no ending; `--waive`), counting faction carriers as places to spawn. Breaking the Atoll's dead objective stays a FAIL for generated missions (owner's decision).
- **Analysis (`nomlib/analysis.py`):**
  - feasibility: rounds against targets, sorties when the player can rearm, an armour hint;
  - threats, with line of sight and vehicles that roam;
  - air defence along the player's path;
  - StratoLance sites without a radar truck within 250 m, aware of spawn and remove times;
  - friendly units that can destroy the player's required targets first (`allies`);
  - air defence at the player's start and along the line to each target group.
  - events after a certain end, and fly-by pickups.
  - point defence (radar-guided interceptors) counted into the rounds needed; where the player rearms and refuels (`support`, from the native munitions bunkers in `registries/airbases.json` and placed trucks and ships); lulls too short to land, rearm and return (`turnaround`); a `difficulty` rating, also an intent key.
- **Catalog:** every unit-carried weapon's range, altitude and speed limits, roles, damage and armour-tier effectiveness, from the game's files.
- **Intent and evaluation:** one format for a spec's `intent` and a case's `expect`; `evaluate.py` with failure buckets and `--batch`; 25 cases on a difficulty ladder with fixtures; the runner `eval/run.py`.
- **Agent docs:**
  - SKILL.md is a mandatory procedure, with defaults, a checklist and a tested worked example;
  - REFERENCE.md holds the requirements, substitutes and unknowns;
  - `find` names substitutes for things the game lacks;
  - a `sam_site` pattern;
  - hidden bookkeeping events by default.
- **Player briefing (October 2026):**
  - the time bar's labels sit under the bar, never overlapping, joined to their marks by leaders that never cross, one colour per mark (limit red, hold green); on screen the bar slides left as the clock runs, with now pinned at a green strip; printed, the whole span;
  - the page tightens itself (letter spacing, then line height) before reporting an overflow, so fallback fonts no longer fail the fit check;
  - the auto variant: a hold timer or a single timed warning no longer makes a mission Full; a wave started after a phase does;
  - `install` copies a briefing only if it passed its fit check and is newer than both the build and `brief.json`;
  - CI: the browser tests now pass on GitHub's runners (which have Chrome); one job per Python version, pinned runner, pip cache, cancels superseded runs.
- **Briefing: form follows the task (October 2026):**
  - `auto` picks Basic, Standard or Full by how specialised each task is (a spot, capture, reach, close-approach or landing task; only some targets needed; starts after something else; has its own deadline), not by the failure conditions alone; one complex task favours the fuller layout;
  - a variant the user forces that is smaller than the mission calls for gets `phases.ID.steps` (2-4 sub-tasks sharing the task's time);
  - failure criteria are named in the briefing and in the docs: back at base in time, a protected unit or area (PROTECT), a deadline on one task (TASK);
  - a pacing mark later than the limit is refused and every mark counts towards time-bar crowding.
- **Smaller fixes (October 2026):** `playable` is waived one check at a time (`playable.feasibility|threats|turnaround`); placement errors and `where` give the reason in numbers and the nearest flat land; `install` docs say `--export local` (field tests pass it); `evaluate.py` scores the built file when it is newer than the spec; `turnaround` reports a wait once; `log --help` shows `--why`; Truck2-RSAM no longer documented as a proven StratoLance; `list airbases` shows position, grid and aircraft types seen; buildings and containers get relief and coast warnings; `find` names a substitute for drones and strike packages and points at library text.
- **Aircraft altitude (October 2026):** `agl` (metres above the ground, looked up from the heightmap) on aircraft, formations and `reached` points; an aircraft spawned in the air with neither `alt` nor `agl` starts 5,000 m AGL (reported in the build and PLACEMENT); one placed at an airbase stands on the ground, speed 0, unless given an altitude. The 5,000 m figure and AI aircraft on the ground are untested in play.
- **Session logs and export:** per-mission runs, `--why` on every call, run stats, `--logs`; `install`/`export` to the game and `exportedMissions/`.
- **This repository's own version and pre-push ledger (October 2026):** `VERSION` (`tools/version.py`), `major.minor.incremental`; `incremental` auto-bumps by 1 on every push to `main` (`.github/workflows/version.yml`) and rolls into `minor` at 10 rather than ever reaching `.10`; `major`/`minor` are bumped by judgment. `LEDGER.json` (`tools/ledger.py`) tracks what has been done since the last push (add, list, find by id or keyword, remove, clear), cleared as the last step before each commit+push so it never shows already-pushed work. See ONBOARDING.md.

- **Game-file audit (December 2026):** the catalog was compared with the game's own assets, value by value. Corrected: the target speed limit of the 20 mm and 30 mm turrets (100,000 m/s to 250 and 200), their armour-tier effectiveness (5 to 4), the UFO gun's and shield's speed limits and the UFO missile's armour-tier effectiveness, and the name of `bomb_cluster1_dual_internal` (the game calls it CBO-400). The five `UNK` summaries now carry the game's text. The 39 built-in missions were read for faction fit, airbase centres and vehicle heights.

## Audit record
1. **Outside audit (OpenAI Codex, model `gpt-6-astra`, extra-high reasoning, on a disposable copy).** It built missions with the three tools and attacked them with bad input, then stopped early at a usage limit. All of its findings were fixed: a mission named `spec` overwrote its own spec; installing as `meta` overwrote the mission with its metadata; a lone Unicode escape truncated `spec.json`; the verifier passed a ring of events that wait for each other and a timer stopped before it could fire; `new --pattern` ignored `--map` and `--faction`; a misspelt field inside an action object (`end.dealy`) passed silently.
2. **Second audit (adversarial, by the maintainer).** Every documented command was run; every catalog unit's `use` fragment was compiled; every component example and pattern was compiled and verified; bad input was fed to all three tools; the tree was scanned for usernames and home paths (none). This became the regression suite.
3. **Field test: "Midnight Hammer" (October 2026)** *(MH)*. A simulated player (Haiku) researched Operation Midnight Hammer and asked for a Darkreach strike package. A Sonnet agent built it with the tools alone, and an Opus reviewer checked the result. It built with **PASS and 0 warnings but was most likely not winnable**:
   - 5 penetrator bombs against 12 hardened buildings, all required;
   - 6 buildings on the seabed;
   - a site 600 m from a native airbase;
   - escorts that fly home;
   - an untested player airframe reported as "no unknowns".

   Each of these is now caught by a check.
4. **Field test: "Night Rescue" (October 2026)** *(NR)*. A novice asked for a night helicopter rescue in the mountains with SAM sites and armour closing in. It built with **PASS and 0 warnings but would not play as described**:
   - the pilot stand-in sat on enemy routes;
   - `auto` silently moved a radar 3.9 km;
   - the "mountain" site was low ground;
   - a fly-by completed the pickup;
   - 17 of 18 objectives were visible.

   The StratoLance sites it built would also never have fired (radars more than 250 m from the launchers). All of these except the low ground are now caught by checks; the missing terrain names wait for map understanding.
5. **In-game test sessions (October 2026), played by the owner, replays read afterwards.**
   - Hidden objectives run; `reached` range counts height; there is no simple armour-tier threshold; MBT1 left its route to attack what it could see; the heightmap was about 20 m wrong at one spot.
   - StratoLance launchers fire only with a radar truck within 250 m (four runs; the last showed one site at a time).
   - The Boltstrike fires at its 15 km maximum range.
   - Escorts fly home and land, and a replacement launches.
   - The game's own Altercation played as its file says; its vehicles with hold false advanced on the enemy.
6. **Field test: "Island Strike" (October 2026)** *(IS)*. Same three-agent process (Haiku pseudo-user, Sonnet builder, Opus reviewer) on the tools after the in-game sessions. An experienced player asked for a carrier-launched strike on a SAM-defended Ignus island with enemy ships nearby, "tough but fair", "get in low, kill the radar first".
   - It built with **PASS, INTENT 18/18 and no playability finding, and delivered the request in part.**
     - Good: the StratoLance sites were built to fire (radars 40 m away), and the handover was honest.
     - Weak: "launch off my carrier" became an air start beside it, since a deck spawn is unknown, and the agent did not ask about it.
     - The carrier and the player's aircraft were Primeva types for a Boscali group.
     - "Fly low" is safe from the StratoLance anyway (500 m minimum altitude).
   - Tool faults found and fixed after the test:
     - The feasibility check counted the player's own "carrier lost" Defeat as a target, which pushed the agent to delete a protected-unit Defeat.
     - The player's start could not be placed relative to a unit.
     - No check saw that the friendly frigates could sink the required targets themselves (new `allies` finding).
     - No air-defence check ran without waypoints (the start and the line to each target group are now checked).
     - Anti-radiation missiles counted against every target.
     - RELIES ON missed `unk.sam-network`.
     - The session log recorded an intent failure as PASS.
     - `verification.py` accepted `meta.json`.
   - The request is the evaluation case `island_sam_strike`. Its findings are tagged *(IS)* below.
7. **Builds for the owner to play (October 2026):** Island Strike rebuilt on the fixed tools (`island_strike`: the player spawns at an Annex carrier, a test of `unk.spawn-points`) and a new request, "Last Stand" (`last_stand`: armour waves against Maris Airport, with Revokers from wave 2), by a Sonnet builder from a Haiku pseudo-user. Both PASS and match their intents; both are installed for play.
   - Fixed from these builds:
     - `build` crashed on an intent section of the wrong shape;
     - the start/approach check counted air defence that spawns later;
     - with no placed player aircraft the checks went silent (the spawn carrier or airbase now stands in) and RELIES ON missed `unk.spawn-points`;
     - the compiler did not count a carrier as somewhere the player can spawn;
     - event-id errors now say which characters are allowed.
   - Open: native airbase runways have no position in the tools, so defenders cannot be kept off a runway; there is no "wave, then a lull" pattern.
8. **Owner play of the two builds (October 2026; seven Island Strike and three Last Stand runs, replays read).**
   - Island Strike was "very hard, nearly impossible". The carrier spawn worked (an EW-25 Medusa bought on the deck; `spawn.player-carrier`). Two Shard corvettes sat on the approach and fired RAM-45s from up to 14.5 km (`sam.corvette-range`), and RAM-45s and StratoLances locked 11 of the player's 26 ARAD-116s (`combat.point-defence`). No check rated it: the new `difficulty` finding calls it very hard (8). The rebuild moves the corvettes off the approach, drops one SAM per site and lets the player respawn and rearm on the carrier: hard (4.5).
   - Last Stand was "okay", but the 2-minute lulls were too short to land, rearm and take off, and landing did not rearm. The game code and the replay agree: the player stopped 850 m from Maris Airport's munitions bunkers, outside their 300 m range (`rearm.player-stop-near`), and no native building refuels (`refuel.no-native-building`). The rebuild has 330 s lulls with a one-minute warning, the fighters 2 minutes after each wave, a munitions truck and a fuel tanker on the apron where the player stopped, and join funds for rearming.
   - New checks from it: `support`, `turnaround`, `difficulty`, point defence in feasibility; the registry now holds each native airbase's munitions bunkers and the Annex carrier as a verified spawn.

9. **Field test: "Iraqi Freedom" (October 2026)** *(IF)*. Same three-agent process: a Haiku pseudo-user who researched the opening night of Operation Iraqi Freedom (March 2003), a Sonnet builder, and an Opus reviewer. The request was a dark night approach, a bunker in a city struck after Tomahawks from ships, and a second wave with real air defence. It built on Ignus with **PASS (intent 17/17, `playable` waived)**, but fidelity is partial: the second wave is four Ifrits with air-to-air missiles only, so it cannot strike the air defences or command sites the story gives it; the city is six industrial buildings on the coast; Tomahawks and the drone are timed removals and messages. The reviewer found the handover misstated the wave's loadout and spawn point, the difficulty rating and the StratoLance coverage. The builder also reported the game as not installed; it is installed, and `install` wrote a test mission into the game's Missions folder, which was removed.

## Data
- `catalog/catalog.json` holds only values from the game's files, and no `UNK` remains (the UFO entries carry the game's own "?????"). In December 2026 about 7,400 of its values were compared one by one with the game's Encyclopedia, WeaponInfo assets and unit prefabs (names, codes, descriptions, costs, ranks, speeds, armour, sizes, stations and options, services, every weapon envelope); 10 were wrong and were corrected. It now also holds the game's missile, bomb and shell unit types (`missiles`, 40) and the pilot type (`pilots`), and `tools/extract/catalog_check.py` repeats the comparison (about 7,500 values) against a local install. Classes are the game's enums (`game_type`); a weapon's form comes from its WeaponInfo and mount flags (`game_flags`), seeker class and role scores; aircraft fuel, radar range and flares from their prefabs. No wiki value remains.
- `library/facts.json` holds 143 observations; `library/unknowns.json` lists 40 open questions.
- `registries/airbases.json` `rearm_points`: each native airbase's Munitions Bunkers, read from replays of both maps. All 17 airbase centres match the game's built-in missions.
- `registries/faction-use.json`: the game's faction platoons and which side each type is given in the game's own missions.
- `world/terrain`: 20 m ground grids sampled from the game's own terrain collision meshes (`sharedassets1.assets`: 256 Heartland tiles, 18 Ignus islands and the pads, fields, city bases and roads that fill their holes) by `tools/extract/terrain.py`. Against vehicles in the game's and the workshop missions they read a median 1.4-1.5 m below the saved y (5th-95th percentile 0.9-2.9 m); against the maps' 227 buildings within 1.4 m (95 %) once each model's pivot height is removed. `world/features.json` holds the game's road network, sea lanes, built-up areas, bridges and native airbase runways, service points and taxi lines.

## Future considerations
Ideas that are not planned work yet.
- *(future)* **A guided mode:** a Python script or a skill that walks the owner and the agent through a mission in an OODA-style loop (observe the request, orient with questions, decide the plan, act and build, then review), so every detail is captured before the build.
- *(future)* **Packaging for other agent hosts:** the toolset as a plugin or skill (an MCP server or a host's skill format) beside `CLAUDE.md` and `AGENTS.md`.
- *(future)* **Campaigns:** several linked missions (shared state, unlocks, a campaign briefing); today each mission is built on its own.
- *(future)* **A runner that plays the whole field test:** the pseudo-user, the builder's questions and the reviewer in `eval/run.py`, not only the builder.
- *(future)* **More tools in the runner:** `route.py`, `compose.py` and `verification.py` beside `catalogUse` and `missionEngine`, if the baselines show the agent needs them.
- *(future)* **Loadout checks in `expect`:** an expectation that a group carries anti-surface or anti-ship weapons, so cases like `iraqi_freedom` need not name an aircraft type.
