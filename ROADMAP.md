# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and plays the way the user asked.

`ROADMAP.md` is the only status and planning document. `[ ]` is open; **needs owner** marks an item waiting on a decision, on material only the owner has, or on play in the game. Finished work is summarised under "Done"; `library/facts.json` holds what play showed.

## Where it stands
- The tools build missions that load: every pattern and every catalog unit's `use` fragment compiles and verifies, and the suite (CI on every pull request) covers them.
- `build` shows more than "it loads":
  - the plan check: every unit traces to an `intent.plan` entry that quotes the request;
  - RELIES ON: untested mechanics and unknowns;
  - PLACEMENT: where everything ended up, by place name, and each route's legs;
  - PLAYABILITY estimates: ordnance against targets (armour-aware, with point defence), threats to protected units, air defence along the player's path with line of sight, SAM sites that will not fire, stale and impossible events, where the player rearms and refuels, lulls too short to rearm in, and a difficulty rating at the declared approach height;
  - INTENT: a comparison with what was asked;
  - every problem with a path, a rule id and a fix (`--json`).
- The ground is the game's own: `world/terrain` is sampled from the game's terrain collision meshes, `world/features.json` holds its roads, towns, bridges and runways, and `world/places.json` names regions (the game's names first, our labels marked as such).
- Two combined play tests (December 2026, `playtest_s0` and `playtest_s1`) settled late objectives, `crash` on ejecting, the StratoLance radar limit (275-300 m) and one radar serving three launchers, low ground down to 2 m beside the water, routes ending at their first point, bombs and rockets against armour, paired pylons, town and apron placement and air starts.
- In-game test sessions (October 2026) settled hidden objectives, the 3D range of `reached`, how StratoLance sites must be built, and what escorts and AI vehicles do. The game's own mission Altercation was compared with its replay.
- Measuring: 25 evaluation cases on a difficulty ladder (16 of them drafts awaiting review), failure buckets and a batch score in `evaluate.py`, and a model-agnostic runner (`eval/run.py`). No baseline score has been run yet.

## Open work, in priority order

### Next session: start here
The game updated to Unity 6 (Done N+8): the catalog is rebuilt. Next: the new map Inverno Highlands (terrain grid, features, places, airbases; check whether Heartland and Ignus changed: their terrain meshes were renamed and moved between asset files, so `tools/extract/terrain.py` needs updating), then a play test of the C-75, the Q-4D and cargo loading (`unk.cargo-load`).

### 0. Owner play tests and reviews (needs owner)
Everything below is built and waits on play or review; until then the default written beside each holds.
- [ ] **needs owner:** weapon against armour (`unk.weapon-vs-armour`): three runs (`combat.armour-pairs-2`, `combat.armour-pairs-3`): one or two hits when the weapon is rated at or above the target's tier (Auger, PAB-250, Kingpin, AGM-68, GPO-500); below tier 8 it failed three times against the bunker. `analysis.hits_needed` now counts from these runs. One tier below a tier-6 target: two to six rounds (`combat.armour-one-tier-below`). Left: two or more tiers below.
- [ ] **needs owner:** the SAM network (`unk.sam-network`): fired at 275 m, not at 300 or 350 m (limit 275-300 m; the `sites` finding now uses 275 m); one radar served three launchers, which fired together (`sam.stratolance-radar-275`, `sam.shared-radar-3`). Left: play `examples/deep_strike`.
- [ ] **needs owner:** vehicle routes (`unk.vehicle-route-following`, `unk.hold-false-drive`): five of five route tanks in two runs ended at their first point, with routes of 1 to 4 points (`ai.route-first-point-stop`, `ai.route-first-point-only`), and three hold-false APCs never moved (`ai.hold-false-still-3`). Settled by the code and by playtest_s2: a labelled waypoint is driven to when its objective starts (`ai.route-labelled-waypoint`), and an APC, a SAM vehicle and a truck reach a single route point (`ai.route-one-point-types`); a spec route with `after` is followed point by point by an MBT1 and an APC (`ai.route-after-built`). Left: when vehicles leave a route to attack.
- [ ] **needs owner:** the changed examples in play: `deep_strike` played once (12 minutes, the picket destroyed; town SAMs mostly fell short, the faction AI replaced lost fighters), `column_hunt` and `area88_probe` (faction-fit swaps, the Primeva COIN player) and the `mixed` default loadout.
- [ ] **needs owner:** review the 16 draft evaluation cases (`"status": "draft"` in `eval/cases/`); a reviewed case drops the field and counts.
- [ ] **needs owner:** the first paid baseline run of `eval/run.py`, one score per model (the owner decides when to spend); then a score before and after each change.

### 1. Measure the agent
- [ ] After the first baseline (section 0): decide whether the process line (session-log stats) should weigh into the score; today it sits beside it.

### 2. Make PASS mean playable
- [ ] **Faction AI as a mission tool (candidates from `analysis/area88`, needs play):** a faction holding airbases replaced each lost fighter within seconds in deep_strike (`ai.faction-fighter-replacement`, noted in REFERENCE); whether `startingWarheads` 0 stops the AI's nuclear weapons in a 60+ minute run (C20), what drives the ~200 s replacement cycle (C4), and whether `AIAircraftLimit` is per faction or per airbase (7 aircraft were alive at once when a carrier was a second base). Then promote the settled ones to `library/facts.json` and warn in RELIES ON when a mission can run past 45 minutes with unrestricted warheads.
- [ ] Air starts keep the 5,000 m AGL default (decided 2026-12-09): one AI Fighter1 at the default flew and landed normally (`ai.air-start-default-played`); make it an error only if play shows aircraft crashing or ignoring objectives.

### 3. Agent understanding
- [ ] **needs owner:** play `iron_dawn` once: its convoys use `pace: "drive"` (`ai.route-paced-drive`), which adds 368 hidden timers to its 409 objectives; whether that many objectives cost anything in the game is not known.

### 4. Open questions for play (needs owner)
The play tests the tools depend on are in section 0. Also open:
- Playing the original Midnight Hammer and Night Rescue missions: their files are not on this machine.
- `unk.player-aircraft-choice`: documented as an unknown, no fact yet. `unk.helo-air-start-speed`: AttackHelo1 settled (`ai.helo-air-start`); other helicopters open.

### 4b. Player briefing
- [ ] The auto variant follows how specialised the tasks are (`pick_variant`): the clock alone no longer counts as a way to fail, so a limit plus one protected unit is Standard, not Full. Revisit the thresholds after the first field-test briefings.

### 5. Slimming
- [ ] Remove what the agent never uses. Checked in December 2026 and kept: every `library/entities/` card is reachable through `catalogUse.py use` and `search`, and every registry field that no code reads is a note, a description, evidence or a game fact. Revisit with the evaluation runner's session statistics.
- [ ] `ops` edits the built file only; editing a built or editor-saved mission back into a spec is not supported. There is no `undo` for `add`/`set`/`remove` (`spec.json` can be kept in git).

## Done
- **December 2026, N+8: the game update (Unity 6), catalog.** `catalog_check.py` reads the Unity 6 build; the new maintainer tool `tools/extract/catalog_extract.py` rebuilds the catalog from the game and reproduced the old one except for the game's own changes. Added: C-75 Mercator (`CargoJet1`), Q-4D Hammerhead (`UCAV1`), HLT CEV and TBM launchers, three hangars, Baftan Dam, Orbital Rocket, 11 scenery items, 11 mounts; the 22 per-load cargo mounts are gone. Changed by the game: pillbox tier 3 (noted on `combat.armour-pairs-2`/`-3`), GBM-500LR armour-tier effectiveness 6, jamming pod anti-radar 0.1, ARH1, several vehicle sizes. Cargo: stations carry `cargo_bay`; a spec station takes `{"cargo": [UNIT KEYS]}`, written as the game's `{"Type": "Cargo"}`, checked for mass, height and floor (`cargo-fit`), with `unk.cargo-load` in RELIES ON. Next: the new map (Inverno Highlands, and whether Heartland and Ignus changed), then a play test of the new aircraft and cargo.
- **December 2026, N+7: the paced-route test (playtest_s4).** One played run (12 minutes): a lone MBT1 on 300 m legs kept to the plan within a second without stopping; a three-IFV column spawned by a timer drove 8.2 km with one 18 s wait, on the map's road, up to 540 m from the straight legs (`ai.route-paced-drive`, `ai.vehicle-roads`). `ROUTE_PACE` stays 0.75. `unk.roads` now covers only roads drawn in a mission and sea lanes, and is listed only for ships.
- **December 2026, N+6: routes driven through.** `pace: "drive"` on a vehicle or convoy: the compiler chains one hidden timer per route point from its planned arrival (ROUTE_PACE 0.75 of top speed, from the played 0.79-0.82), counted from the spawn or the spawning event. Two points of one route waiting for the same event are refused (the game's code sends the vehicle only to the earliest). `column_hunt`, `deep_strike` and `iron_dawn` use it for every convoy, and their timings use the same pace; 0 rule warnings. The game's waypoint code read (`unk.vehicle-route-following`). Focused test `playtest_s4` built.
- **December 2026, N+5: the focused route test (playtest_s3).** One played run (8 minutes): an MBT1 and a Linebreaker APC built from a spec with `after` on their later route points waited at each point and set off within two seconds of each timer's marker, reaching all three points (`ai.route-after-built`).
- **December 2026, N+4: tool follow-ups from playtest_s2 and deep_strike.** A vehicle's route point takes `after: EVENT_ID`: the vehicle drives on once that event completes (the compiler adds a hidden `EVENT route wait` objective that the completion starts and labels the waypoint with it, as playtest_s2 was labelled by hand); rule `vehicle-route-first-point` now warns only about later points with no event. `hits_needed`: four hits for a weapon up to one tier below its target (`combat.armour-one-tier-below`), six with `unk.weapon-vs-armour` further below. Infrared SAMs count as point defence (the game rates the IRM-S2 antiMissile 0.45; they fired at AGM-68s in deep_strike). A new `sam-density` finding: enemy SAMs inside a built-up area, and three or more each within 5 km of another (owner's 5 km), shoot down more of the player's rounds whatever the targets' armour. `allies` sees from half a unit's height: a carrier 3.3 km off a 20 m shore was hidden from 8 m. REFERENCE notes the faction AI's fighter replacement. The focused test `playtest_s3` is built and installed.
- **December 2026, N+3: the third combined play test (playtest_s2).** One played run (12 minutes) in a T/A-30 from an air start (it flew normally): a tank whose waypoints were labelled with objectives starting at 120 and 240 s drove on at each, while its control stopped at its first point; an APC, a SAM vehicle and a truck each reached a single route point; AGR-18 Lynchpins (5.1) destroyed tier-6 tanks with one and two pairs and a hangar within six rockets; the crash objective did not complete when the aircraft was lost landing beside a carrier (landed near an airbase is not a crash; the game's code agrees). Every marker appeared when expected. Recorded in `library/facts.json`; REFERENCE says when `crash` does not complete.
- **December 2026, N+2: tool follow-ups from the play tests.** Paired pylons: each station's pylon count in the catalog from the game's hardpoint sets (`tools/extract/pylons.py`, checked by `catalog_check.py`), rounds per pylon in the feasibility estimate, `catalogUse.py use` (per station and what each preset carries) and a build note on what the player carries. `analysis.hits_needed` from the armour pairs: two hits on a target of tier 4 or more that the best weapon is rated at or above, a tier-8 target below the weapon's rating reported as likely impossible, three (with `unk.weapon-vs-armour`) only for a tier 4-7 target above it. Warnings `reveal-needs-a-faction` and `vehicle-route-first-point` (with `unk.vehicle-route-following` in RELIES ON). The low-ground warning lowered from 15 m to below 2 m (owner's decision). `iron_dawn` revealed its targets from a start event (nothing shown); the reveal is now a Boscali event at 1 s. The route code read: a vehicle drives at spawn only to a first waypoint labelled `Unit Spawn`; a later waypoint waits for an objective of its label's name to start, and the compiler labels them all `Unit Spawn`.
- **December 2026, N+1: the second combined play test (playtest_s1).** One played run (8 minutes): a StratoLance fired with its radar 275 m away and one radar served three launchers (the `sites` limit is now 275 m); five of five route tanks over two runs ended at their first route point; trucks at 2 and 5 m beside the water held; the Auger (10) destroyed a tier-8 bunker with one hit, nine PAB-250 (7) did not, and one or two PAB-250 or Kingpins destroyed a pillbox and two MBT1; a station named in the plural carries its mount on both sides. Every test objective's marker appeared when expected. Recorded in `library/facts.json`.
- **December 2026, N: the combined play test (playtest_s0).** One played run settled: an objective started after its target is gone completes at once; `crash` fires on ejecting; StratoLance radar limit 250-300 m, a shared radar and two sites on one target; low ground at 6-7 m; `auto: town` and `auto: apron` stand clear (the apron pair now kept together); default AI air start and AttackHelo1 air starts fly; a reveal needs a faction objective. Recorded in `library/facts.json`; replays record only destroyed and repaired events, so test objectives spawn marker units.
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
- **Aircraft altitude (October 2026):** `agl` (metres above the ground, looked up from the ground grid) on aircraft, formations and `reached` points; an aircraft spawned in the air with neither `alt` nor `agl` starts 5,000 m AGL (reported in the build and PLACEMENT); one placed at an airbase stands on the ground, speed 0, unless given an altitude. The 5,000 m figure and AI aircraft on the ground are untested in play.
- **Session logs and export:** per-mission runs, `--why` on every call, run stats, `--logs`; `install`/`export` to the game and `exportedMissions/`.
- **This repository's own version and pre-push ledger (October 2026):** `VERSION` (`tools/version.py`), `major.minor.incremental`; `incremental` auto-bumps by 1 on every push to `main` (now the `version` job of `.github/workflows/ci.yml`) and rolls into `minor` at 10 rather than ever reaching `.10`; `major`/`minor` are bumped by judgment. `LEDGER.json` (`tools/ledger.py`) tracks what has been done since the last push (add, list, find by id or keyword, remove, clear), cleared as the last step before each commit+push so it never shows already-pushed work. See ONBOARDING.md.

- **Game-file audit (December 2026):** the catalog was compared with the game's own assets, value by value. Corrected: the target speed limit of the 20 mm and 30 mm turrets (100,000 m/s to 250 and 200), their armour-tier effectiveness (5 to 4), the UFO gun's and shield's speed limits and the UFO missile's armour-tier effectiveness, and the name of `bomb_cluster1_dual_internal` (the game calls it CBO-400). The five `UNK` summaries now carry the game's text. The 39 built-in missions were read for faction fit, airbase centres and vehicle heights.
- **December 2026, A: the game's own terrain.** `world/terrain` rebuilt from the game's terrain collision meshes (256 Heartland tiles, 18 Ignus islands, plus the pads, fields, city bases and roads that fill their holes) by `tools/extract/terrain.py` (read-only, never in CI); validated against replays, mission vehicles and buildings; `tools/terrain.py` kept its API. The 15 m vehicle floor became a refusal over water and a warning at or below 15 m, because the game's missions place 19 % of their vehicles that low. `world/features.json`: roads, built-up areas, bridges, sea lanes and native runways.
- **December 2026, B: game-data integrity.** `tools/extract/catalog_check.py` compares about 7,500 catalog values with the game (maintainers only); `missiles` (40) and `pilots` in the catalog with rules `missile-type-known` and `pilot-type-known`; the game's disabled content left out entirely (208 mounts); faction fit in `use`, `build` (`faction fit:`) and `compose`; design numbers in `tools/nomlib/defaults.py` (300 s turnaround, the owner's default beside the 105 s measurement); weapon envelopes, the `armament` kind and `catalogUse.py threats`.
- **December 2026, C: clean-up.** Dead code, "session N" wording, `unk.headless-primeva`, revision labels and build numbers removed; `examples/three_phase_sead/` deleted; `DESIGN_SPEC.md` keeps the current specification; `tools/mission_builder.py` folded into `tools/nomlib/builder.py`; the examples use each side's own types.
- **December 2026, D: measuring.** Failure buckets (schema, spatial, referential, intent) and `evaluate.py --batch`; a 25-case difficulty ladder (16 drafts, 8 with passing fixtures); the model-agnostic runner `eval/run.py`; `CLAUDE.md` and `AGENTS.md` at the root; "Future considerations" below.
- **December 2026, E: plan before placing.** `intent.plan` and `missionEngine.py plan`, units naming their entry (`for`); placement by relation (`from` with bearing and km, `ahead`/`right`), `compose sites` budgets and `avoid`; role loadout presets from each aircraft's stations (`armed` retired) and the `strike-no-surface` warning; problems with path, rule id and fix, `--json` on build, new, add, set and plan; `add`/`set` refuse invalid entries; the brief draft carries the plan's reasons; air starts marked for the handover; `ops` and `sweep` regression tests.
- **December 2026, F: map understanding.** `world/places.json` (the game's names from its airbases and 39 built-in missions, our labels marked), `catalogUse.py map`, `places` and `where`; positions by place and `auto: road|town`; map pictures in `world/maps/` by `tools/extract/render_maps.py`; the `mixed` default loadout.
- **December 2026, I: agent items without play.** `auto: "apron"` (beside a native airbase's service points, off its runways and taxi lines; `unk.auto-apron`), and no auto site on a native runway any more (auto `land` put defenders on the runway at five Heartland airbases); `compose site` around a group of objectives (repeated `--at`, or `--targets` from a spec); evaluation runs keep the session log and report a `process` line beside the score (`--why` coverage, failed calls, request and final message logged, a passing build); the `carrier_strike` pattern from the played Island Strike rebuild *(IS)*. The Python 3.10 syntax error in `tools/overview.py` was fixed before the December branch was merged.
- **December 2026, K: CI and README.** One workflow (`.github/workflows/ci.yml`: `tools/check.py` on Python 3.10 and 3.13, then the version bump only after a passing push to `main`; the `[skip ci]` guards are gone); `python tools/check.py [--ci]` runs the same checks locally; the README has a banner drawn from the ground grid (`tools/extract/render_banner.py`), badges and the two map pictures.
- **December 2026, J: public release.** `LICENSE` (CC BY-NC 4.0, commercial use on request) with a game content disclaimer naming the game-derived files as Shockfront Studios' property, used in the spirit of the Workshop community; publishing rules in `CLAUDE.md`/`AGENTS.md`, enforced by `tests/test_publication.py` (no game files, decompiled code, replays, archives, old history material, home paths, emails or tokens in tracked files).
- **December 2026, L: the 12 December audit.** Every finding fixed with a regression test (#20, #21): `install` refuses a stale build, never moves or replaces a folder it did not write (`--force` and `NO_BACKUP` gone; `--allow-fail` for a failing mission) and refuses names Windows mishandles; one bounds check for positions, altitudes, speeds and event times (12 hours at most, `MAX_EVENT_S`); safe writes (`tools/atomicio.py`); damaged files and typos give messages; a crash in the playability analysis is a warning; CI runs on Windows too (it found a cross-drive crash in `brief`), shows skips and caps dependency versions.
- **December 2026, M: agent items without play.** Opal Airport's stray service point checked against the game's prefab: the game itself lists Ashwood's, 42.7 km away (`airbase.opal-service-point`), so the extraction was right. The `wave_lull` pattern: waves with lulls long enough to land, rearm and refuel at Maris Airport, sized by the turnaround estimate. Loadout checks in `expect` were already there (`loadouts`: a side's AI aircraft by role, used by `iraqi_freedom`); the future item is closed.
- **December 2026, G: playability.** Stale events (`about`, rule `stale-event`); armour-aware hit counts with `unk.weapon-vs-armour` in RELIES ON; difficulty at the declared approach height with the StratoLance floor and line of sight; RELIES ON flags ground starts, Ignus airbase owners and `auto: town`, and `agl` inside `at` is an error; static-analysis limits in the report ("conditional", unchecked contents, "Other" sides); `depth.max_flat`, `compose patrol`; one snake_case spelling for weather, time and every environment field (`old-spelling`); the briefing warns when a forced variant hides a relative timed call.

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
   - Hidden objectives run; `reached` range counts height; there is no simple armour-tier threshold; MBT1 left its route to attack what it could see; the old third-party heightmap (since replaced by the game's terrain) was about 20 m wrong at one spot.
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
   - The "wave, then a lull" pattern followed in December 2026 (`wave_lull`). (Native runways are now known: no auto site stands on one, and `auto: "apron"` places support trucks.)
8. **Owner play of the two builds (October 2026; seven Island Strike and three Last Stand runs, replays read).**
   - Island Strike was "very hard, nearly impossible". The carrier spawn worked (an EW-25 Medusa bought on the deck; `spawn.player-carrier`). Two Shard corvettes sat on the approach and fired RAM-45s from up to 14.5 km (`sam.corvette-range`), and RAM-45s and StratoLances locked 11 of the player's 26 ARAD-116s (`combat.point-defence`). No check rated it: the new `difficulty` finding calls it very hard (8). The rebuild moves the corvettes off the approach, drops one SAM per site and lets the player respawn and rearm on the carrier: hard (4.5).
   - Last Stand was "okay", but the 2-minute lulls were too short to land, rearm and take off, and landing did not rearm. The game code and the replay agree: the player stopped 850 m from Maris Airport's munitions bunkers, outside their 300 m range (`rearm.player-stop-near`), and no native building refuels (`refuel.no-native-building`). The rebuild has 330 s lulls with a one-minute warning, the fighters 2 minutes after each wave, a munitions truck and a fuel tanker on the apron where the player stopped, and join funds for rearming.
   - New checks from it: `support`, `turnaround`, `difficulty`, point defence in feasibility; the registry now holds each native airbase's munitions bunkers and the Annex carrier as a verified spawn.

9. **Field test: "Iraqi Freedom" (October 2026)** *(IF)*. Same three-agent process: a Haiku pseudo-user who researched the opening night of Operation Iraqi Freedom (March 2003), a Sonnet builder, and an Opus reviewer. The request was a dark night approach, a bunker in a city struck after Tomahawks from ships, and a second wave with real air defence. It built on Ignus with **PASS (intent 17/17, `playable` waived)**, but fidelity is partial: the second wave is four Ifrits with air-to-air missiles only, so it cannot strike the air defences or command sites the story gives it; the city is six industrial buildings on the coast; Tomahawks and the drone are timed removals and messages. The reviewer found the handover misstated the wave's loadout and spawn point, the difficulty rating and the StratoLance coverage. The builder also reported the game as not installed; it is installed, and `install` wrote a test mission into the game's Missions folder, which was removed.

## Data
- `catalog/catalog.json` holds only values from the game's files, and no `UNK` remains (the UFO entries carry the game's own "?????"). In December 2026 about 7,400 of its values were compared one by one with the game's Encyclopedia, WeaponInfo assets and unit prefabs (names, codes, descriptions, costs, ranks, speeds, armour, sizes, stations and options, services, every weapon envelope); 10 were wrong and were corrected. It now also holds the game's missile, bomb and shell unit types (`missiles`, 40) and the pilot type (`pilots`), and `tools/extract/catalog_check.py` repeats the comparison (about 7,500 values) against a local install. Classes are the game's enums (`game_type`); a weapon's form comes from its WeaponInfo and mount flags (`game_flags`), seeker class and role scores; aircraft fuel, radar range and flares from their prefabs. No wiki value remains.
- `library/facts.json` holds 144 entries (143 observations, the editor's and the game data's own); `library/unknowns.json` lists 43 open questions.
- `registries/airbases.json` `rearm_points`: each native airbase's Munitions Bunkers, read from replays of both maps. All 17 airbase centres match the game's built-in missions.
- `registries/faction-use.json`: the game's faction platoons and which side each type is given in the game's own missions.
- `world/terrain`: 20 m ground grids sampled from the game's own terrain collision meshes (`sharedassets1.assets`: 256 Heartland tiles, 18 Ignus islands and the pads, fields, city bases and roads that fill their holes) by `tools/extract/terrain.py`. Against vehicles in the game's and the workshop missions they read a median 1.4-1.5 m below the saved y (5th-95th percentile 0.9-2.9 m); against the maps' 227 buildings within 1.4 m (95 %) once each model's pivot height is removed. `world/features.json` holds the game's road network, sea lanes, built-up areas, bridges and native airbase runways, service points and taxi lines. `world/places.json` names regions, inlets, high ground and towns (`tools/extract/places.py`; the game's own names from its airbases and built-in missions, the rest marked `repository label`), and `world/maps/` holds a picture per map (`tools/extract/render_maps.py`).

## Future considerations
Ideas that are not planned work yet.
- *(future)* **`wait_for` on a route point:** `after` waits for an event to complete, as it does on events. A second field could send a vehicle on when an event *starts* (the label naming the event's own objective, with no helper), for a move that must begin with a phase rather than after it. Add it only if a request needs that.
- *(future)* **A guided mode:** a Python script or a skill that walks the owner and the agent through a mission in an OODA-style loop (observe the request, orient with questions, decide the plan, act and build, then review), so every detail is captured before the build.
- *(future)* **Packaging for other agent hosts:** the toolset as a plugin or skill (an MCP server or a host's skill format) beside `CLAUDE.md` and `AGENTS.md`.
- *(future)* **Campaigns:** several linked missions (shared state, unlocks, a campaign briefing); today each mission is built on its own.
- *(future)* **A runner that plays the whole field test:** the pseudo-user, the builder's questions and the reviewer in `eval/run.py`, not only the builder.
- *(future)* **More tools in the runner:** `route.py`, `compose.py` and `verification.py` beside `catalogUse` and `missionEngine`, if the baselines show the agent needs them.
