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
- Not yet measured: no end-to-end score exists for the agent. The evaluation runner is open (Phase 2).

## Open work, in priority order

### 1. Measure the agent (Phase 2)
- [ ] **needs owner:** replace the two reconstructed field-test requests in `eval/cases/` (`midnight_hammer`, `night_rescue`) with the original texts from the field-test records in the claude.ai project, and add their as-built specs as regression fixtures.
- [ ] **needs owner:** a runner for the field-test loop in `testPromptGuide.md` (pseudo-user, builder, reviewer, then `evaluate.py`) and a baseline score per model. Decide how it runs (sub-agents in a session or `claude -p`) and the cost per run.
- [ ] An Ignus carrier-strike pattern *(IS)*; the evaluation set now has `island_sam_strike` (nine cases). The Iraqi Freedom request (Ignus night strike with a second wave of real air defence, *(IF)*) is a candidate case: its `expect` block must require a second wave that can strike ground targets, which the first build did not have.
- [ ] Grow the evaluation set to 15-30 cases (escort, CAP, capture, island hopping, night and weather), and fold the session-log stats into the score (`--why` coverage, failed calls, request and final message logged, a passing build).
- [ ] Extend the regression suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, a corrupt `spec.json`.

### 2. Make PASS mean playable (Phase 3)
- [ ] **Stale events:** messages that fire after the phase they describe is over ("Now or never" after the pickup) *(NR)*. An optional `about: id` on events would also catch warning zones placed far from the unit they warn about. **needs owner** to agree the field.
- [ ] `auto` `avoid: [ids]`: keep a site clear of named units or objective positions (needs placement after the events are read).
- [ ] The armour-aware feasibility estimate. One run showed no simple threshold (`combat.armour-tier-observed`); more pairs are needed (`unk.weapon-vs-armour`, **needs owner** to play). Sharpened *(IF)*: the check cites the tier-8 bunker that survived seven AGM-1 hits, but with a GPO-500 aboard it still assumes one hit (`analysis.py:269`), so every objective after that bunker looks reachable.
- [ ] Mark the static-analysis limits in the report: a mission that depends on the player is "conditional"; a timer stopped by a conditional stopper is not flagged; `faction`, `settings` and `player.aircraft` contents are checked by the schema only; faction names other than Boscali and Primeva report as "Other".
- [ ] The compiler refuses vehicles at or below 15 m on the heightmap, but the game's Tutorial 5 places its SAM site at 13-14 m. Revisit the limit, which came from vehicles that vanished near a coast (**needs owner** to play a test).

- [ ] **Difficulty at a fixed 300 m attack height** *(IF)*: `ATTACK_AGL_M` leaves out StratoLance sites (their 500 m floor) and the Boltstrike (no line of sight at 300 m), so the score can be wrong either way. The Iraqi Freedom build's 2500 m start scored about 5.5 (HARD), and the builder removed units until it said NORMAL (`analysis.py:482`).
- [ ] **Waiving `playable` hides every playability finding** *(IF)*: `intent.waive` drops feasibility, threat and turnaround findings, including ones added later (`intent.py:138-141`). Waive one check at a time instead. The `allies` warning cannot be silenced, though it never fails a build.
- [ ] **Buildings get no relief or coast check** *(IF)*: a required Command Radar stood on 57 m of relief, and emplacements sat 125 m from the sea at 9 m; neither was reported.
- [ ] **Truck2-RSAM is documented as a proven StratoLance** *(IF)*: REFERENCE.md, `unk.sam-network`, `analysis.py:137` and `compile.py:589` say it fires with a radar within 250 m. The only recorded near-radar launch is `SAMTrailer1`; of the four Truck2-RSAM runs in `sam.stratolance-no-launch`, one had no radar and the other three had radars 500 m or more away. Move Truck2-RSAM to unknown until a near-radar run shows a launch.

### 3. Agent understanding (Phase 4)
- [ ] **Map understanding (needs owner: design questions).** The agent cannot see the map; the only names it can look up are airbases, and `where` answers one point at a time *(MH, NR)*.
  - What the heightmaps show:
    - Heartland is one landmass of about 4,300 km² (four lobes around an inland sea, two small islands to the west); about 12 % of it is flat.
    - Ignus is about 97 % water, with 19 islands over 0.5 km².
  - Proposal:
    - derive regions (lobes, massifs, the inland sea and its channels, islands, flat zones) and name them once by hand;
    - give the agent a text overview per map (size, regions, airbases with coordinates, a small ASCII map);
    - let positions name a place (`{"place": "...", "auto": "land"}`), and add area queries.
  - Questions for the owner:
    - Does the game name regions or towns anywhere?
    - Are roads, towns and bridges wanted? They need another source.
    - Should the agent also get a picture of the map, or text only?
- [ ] **Docs the agent still lacks:**
  - one vocabulary for settings and the `environment` action (`weatherIntensity`/`timeOfDay` against `weather`/`time_of_day`), with key ranges and what "rain" and "night" mean *(NR)*;
  - how to let the player choose their aircraft (no air start; spawn at a faction airbase), with the rank and funds it needs *(NR)*;
  - helicopter air-start speeds *(NR)*;
  - offsets relative to a heading (`ahead`, `right`), and that `bearing` is absolute (`compile.py:141`): `bearing 90` is east, not the right wing, unless the player heads north *(IF)*.
- [ ] **Faction fit** *(IS)*:
  - which ship and aircraft types belong to which side in the game's own missions (the agent gave a Boscali group Primeva types). Read it from the 39 built-in missions, since the catalog has no faction field.
- [ ] **`use UNIT` shows the weapon envelopes** the catalog already holds (range, minimum and maximum target altitude, speed limit), and unit weapon names (`RAM-45`, `StratoLance R9`) resolve in `use`. Add a threat query ("what can hit a point at altitude A") so "fly low" or "stand off" can be designed rather than guessed *(IS)*.
- [ ] RELIES ON should list `unk.ignus-airbase-owner` when a mission uses an Ignus airbase *(IS)*. Rearming on a carrier deck follows the game code (stop within 120 m) but was not played. Sharpened *(IF)*: it also drops unknowns on verified components: night lighting, the join allowance a rearm needs, the carrier sortie, rearming on the deck, the owner of an airbase 5.7 km from the target, and an objective started after its targets have died.
- [ ] Native runway positions: the tools have only airbase centres, so placed units cannot be kept off a native runway or put on its apron automatically (the Maris apron in `last_stand` was read from a replay). Taking runways and aprons from the game's scene files would allow an `auto` "apron" site.
- [ ] `list airbases`: show coordinates, grid and which aircraft can use each (*(IS)*: Island7 Airstrip lay 21 km from the target with no owner shown).
- [ ] `find`: fall back to the description search when nothing matches, and index the weapons that units carry, not only mounts. Substitutes for drones and AI strike packages *(IF)*: `find predator` returned nothing, so a 'coordinated push' could only be messages.
- [ ] **Reject invalid edits (needs owner).** `add` and `set` save an entry that does not compile. A safe version refuses only problems local to the new entry (unknown fields, wrong types, unknown type keys).
- [ ] `--json` output for `new`, `add` and `set` (`build --json` exists).

- [ ] **Loadout presets are hidden and wrong for strike roles** *(IF)*: `armed` takes the first option on every station (`mission_builder.py:237-252`), and `use` lists the preset names without their contents. For the Ifrit that gave air-to-air missiles only, so a second strike wave could not hit ground targets. Print each preset's mounts, add strike and air presets, and warn when a friendly strike group carries no anti-surface weapon (`allies` skips aircraft, `analysis.py:309`).
- [ ] **Placement errors name an internal function and give no reason** *(IF)*: the error says "use terrain.is_flat_land" (`mission_builder.py:103`), and `where` says "flat land: False" without the slope or relief. On Ignus this cost four placement failures. Report the relief and the nearest valid site.
- [ ] **`install` writes the game's Missions folder whenever the game's data folder exists** *(IF)*: `install.py:76-78`. A field test installed its mission there although the test prompt said the game was absent, and the game was in fact installed. SKILL step 6 does not mention `--export local`. Document it, and have field tests pass `--export local`.
- [ ] `log --help` omits `--why` *(IF)*.

### 4. Open questions for play (needs owner)
- `unk.sam-network`: the exact radar distance limit (250-400 m), how many sites engage one target, and whether one radar serves several launchers.
- `unk.vehicle-route-following` and `unk.hold-false-drive`: when ground vehicles keep to their route or advance on their own.
- `unk.weapon-vs-armour`: hits needed per weapon and armour tier.
- Playing the original Midnight Hammer and Night Rescue missions: their files are not on this machine.
- *(IF)* Does an objective started after its targets have already died complete? If not, a mission that lets the player kill the SAMs first has no route to Victory.
- *(IF)* Does "Lost over the city" fire when the player leaves the aircraft on purpose, for example to win by ejecting or landing on a carrier?

### 4b. Player briefing
- [ ] **needs owner:** does a time limit count as one of the "ways to fail" in the auto variant rule (DESIGN_SPEC section 6)? Today a limit plus one protected unit makes a mission Full; count distinct failure conditions rather than events either way.
- [ ] A wave started after a phase (`after`/`dormant`) now makes the auto choice Full, but a user-forced Basic or Standard still does not show it: list relative timed calls in every template, or warn when the forced variant hides one.
- [ ] Time-bar crowding: the "more than five timed events" rule ignores pacing marks, so many paced phases shrink every label (text cut after two lines without a warning). Count every mark, and have `problems()` reject a pacing mark later than the limit or hold.
- [ ] `evaluate.py` recompiles `spec.json`, so `ops` edits to a built mission are not scored: load the built file when it is newer than the spec.
- [ ] `turnaround` (`nomlib/analysis.py`) repeats a finding when several objectives start the same wait.

### 5. Slimming (Phase 1)
- [ ] Rewrite wording left over from the research setting in `library/unknowns.json`, `library/facts.json` and component pitfalls ("session N", "headless runs"); this text reaches the agent through `catalogUse.py use`.
- [ ] Fold `tools/mission_builder.py` into `nomlib/` and drop its unused helpers.
- [ ] Remove what the agent never uses (unused `library/entities/` cards, unused registry fields).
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
- **Intent and evaluation:** one format for a spec's `intent` and a case's `expect`; `evaluate.py`; nine cases.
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
- **Session logs and export:** per-mission runs, `--why` on every call, run stats, `--logs`; `install`/`export` to the game and `exportedMissions/`.
- **This repository's own version and pre-push ledger (October 2026):** `VERSION` (`tools/version.py`), `major.minor.incremental`; `incremental` auto-bumps by 1 on every push to `main` (`.github/workflows/version.yml`) and rolls into `minor` at 10 rather than ever reaching `.10`; `major`/`minor` are bumped by judgment. `LEDGER.json` (`tools/ledger.py`) tracks what has been done since the last push (add, list, find by id or keyword, remove, clear), cleared as the last step before each commit+push so it never shows already-pushed work. See ONBOARDING.md.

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
   - The verifier passes 30 of the game's 39 missions; the rest are older formats, sandboxes and one mission with dead content.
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
   - Island Strike was "very hard, nearly impossible". The carrier spawn worked (an EW-25 Medusa bought on the deck; `spawn.player-carrier`). Two Shard corvettes sat on the approach and fired RAM-45s from up to 14.5 km (`sam.corvette-range`), and RAM-45s and StratoLances locked 11 of the player's 26 ARAD-116s (`combat.point-defence`). No check rated it: the new `difficulty` finding calls it very hard (8). The rebuild (v3) moves the corvettes off the approach, drops one SAM per site and lets the player respawn and rearm on the carrier: hard (4.5).
   - Last Stand was "okay", but the 2-minute lulls were too short to land, rearm and take off, and landing did not rearm. The game code and the replay agree: the player stopped 850 m from Maris Airport's munitions bunkers, outside their 300 m range (`rearm.player-stop-near`), and no native building refuels (`refuel.no-native-building`). The rebuild (v3) has 330 s lulls with a one-minute warning, the fighters 2 minutes after each wave, a munitions truck and a fuel tanker on the apron where the player stopped, and join funds for rearming.
   - New checks from it: `support`, `turnaround`, `difficulty`, point defence in feasibility; the registry now holds each native airbase's munitions bunkers and the Annex carrier as a verified spawn.

9. **Field test: "Iraqi Freedom" (October 2026)** *(IF)*. Same three-agent process: a Haiku pseudo-user who researched the opening night of Operation Iraqi Freedom (March 2003), a Sonnet builder, and an Opus reviewer. The request was a dark night approach, a bunker in a city struck after Tomahawks from ships, and a second wave with real air defence. It built on Ignus with **PASS (intent 17/17, `playable` waived)**, but fidelity is partial: the second wave is four Ifrits with air-to-air missiles only, so it cannot strike the air defences or command sites the story gives it; the city is six industrial buildings on the coast; Tomahawks and the drone are timed removals and messages. The reviewer found the handover misstated the wave's loadout and spawn point, the difficulty rating and the StratoLance coverage. The builder also reported the game as not installed; it is installed, and `install` wrote a test mission into the game's Missions folder, which was removed.

## Data
- `catalog/catalog.json` values ending `-UNV` are not supported by the game's files; 7 `UNK` remain (the UFO placeholders).
- Unit, ship and building weapons come from the prefabs and their WeaponInfo; the wiki's unit class and weapon type remain the source for those two fields.
- `library/facts.json` holds 143 observations; `library/unknowns.json` lists 40 open questions.
- `registries/airbases.json` `rearm_points`: each native airbase's Munitions Bunkers, read from replays of both maps.
