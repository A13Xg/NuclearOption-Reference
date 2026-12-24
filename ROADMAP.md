# Roadmap

The goal: an LLM agent takes a mission described in plain words and, using only the tools in this repository, produces a `mission.json` that loads in the game and plays the way the user asked.

`ROADMAP.md` is the only status and planning document. `[ ]` is open; **needs owner** marks an item waiting on a decision, on material only the owner has, or on play in the game. `library/facts.json` holds what play showed, `library/unknowns.json` every open question; this file only orders the work.

## Where it stands (24 December 2026)
- The tools build, verify, brief and install missions for all three maps (Heartland, Ignus Archipelago, Inverno) on the Unity 6 game. Every pattern and every catalog unit compiles and verifies in CI.
- `build` also reports the plan check, RELIES ON (untested mechanics), PLACEMENT, PLAYABILITY estimates and INTENT, each problem with a path, a rule id and a fix.
- Eleven test missions have been played (`playtest_s0` to `playtest_s5b`, `playtest_01` to `playtest_03b`) and their results recorded.
- Never measured: no model has a baseline score yet, and 6 of the 25 evaluation cases are drafts.
- The missions agents built as examples (`deep_strike`, `column_hunt`, `area88_probe`, `joint_probe`, `iron_dawn`) were removed on 24 December 2026, on the owner's request; the questions they were kept for are in step 3. Kept, because the tools and tests run on them: the blank mission, the patterns, the evaluation fixtures and the briefing example `island_strike`.

## The plan forward
In order. Steps 1 and 2 do not depend on each other.

### Step 1. Q-4D against aircraft (the agent builds, the owner plays)
- [x] `playtest_s5b`, and `playtest_01` (the same mission with airbases and objectives for the enemy Revokers), played 24 December 2026: the Q-4D from the drop bays, the AI Q-4D against trucks and the recorder's clock at 30 s are facts (`air.q4d-drop-bay-strike`, `air.q4d-drop-collision`, `ai.revoker-base-and-objective`, `obj.destroy-landed-aircraft`, `obj.reach-closest-approach`).
- [x] `playtest_02`, `playtest_03a` and `playtest_03b`, played 24 December 2026: a Q-4D with a friendly radar truck near it fires at aircraft, one without does not (`air.q4d-radar-lock`, `air.q4d-radar-lanes`), and matchups in one mission disturb each other (`ai.air-targets-mapwide`). Test missions are numbered from `playtest_01` on; every AI aircraft in one gets an airbase and an objective for its side, and each mission holds one matchup.
- Built on it: the `drones` finding (an air-only Q-4D with no radar truck), what play showed of a type in `catalogUse.py use TYPE`, and REFERENCE "Substitutes". No further Q-4D test is planned (`unk.q4d-air-combat` holds what is left).

### Step 2. Get a baseline score (needs owner)
- [ ] **needs owner:** review the six draft cases in `eval/cases/` (`"status": "draft"`): `carrier_defense`, `iraqi_freedom`, `island_hop`, `recon_spot`, `sead_package`, `sink_carrier`. A reviewed case drops the field and counts.
- [ ] **needs owner:** decide when to spend on the first run of `eval/run.py`, and on which models (providers and limits: `testPromptGuide.md`; a run reports its own cost). Include one short run of `branch_recover` with `--provider claude-cli`: the agent checks its transcript for a read of the hidden pattern, because no test covers that adapter's deny rule, nor whether Claude Code's Grep and Glob obey it.
- [ ] From that run's session logs, decide:
  - **R6:** whether `find`, `search` and `list` overlap. If `search` is rarely useful, fold it into `find --all`; keep `list`. Record the numbers here;
  - whether the process line (session-log statistics) should weigh into the score; today it sits beside it;
  - what the agent never uses and can be removed (every `library/entities/` card and registry field was checked in December 2026 and kept).
- [ ] After that, score before and after each change to the tools or the skill.

### Step 3. New test missions, combined (the agent builds, the owner plays)
Four short missions replace the separate play tests listed before. Each is built under `work/` (not tracked), with a marker unit per objective and a task sheet, as ONBOARDING describes. Build one, have it played and record it before the next.

- [ ] **A. Ground combat** (first: it holds all the unknowns the feasibility and `sites` checks lean on).
  - Armour: a weapon two or more tiers below a target of tier 4-7 (`unk.weapon-vs-armour`). Until then `analysis.hits_needed` counts six hits.
  - SAM network: one radar with five StratoLance launchers, and a radar at 290 m (`unk.sam-network`). Until then the `sites` limit is 275 m. **needs owner:** this can be dropped instead, since the radar limit (275-300 m) and a radar shared by three launchers are already facts.
  - Routes: the same vehicle route with no enemy, one in sight and one out of sight (`unk.vehicle-route-following`), and vehicles with hold false (`unk.hold-false-drive`).
- [ ] **B. Aircraft and cargo.**
  - Cargo (`unk.cargo-load`): two HLT Munitions Trucks and another type from a C-75 (one fell without a parachute), the VL-49 and UH-90 bays, unloading on the ground by the player and by an AI, and a stop within 300 m of a munitions bunker to see whether the bay reloads.
  - Which aircraft the player is offered at ranks and funds below and above its cost (`unk.player-aircraft-choice`).
  - Air starts of helicopters other than the AttackHelo1 (`unk.helo-air-start-speed`) and of a player COIN (`unk.player-aircraft-types`); an aircraft left on the `mixed` default loadout.
- [ ] **C. Faction AI, a run of 60 minutes or more** (hands-off; candidates in the local `analysis/area88`).
  - Whether `startingWarheads` 0 stops the AI's nuclear weapons, what drives the ~200 s fighter replacement, and whether `AIAircraftLimit` is per faction or per airbase, also when `ModifyFaction` changes it mid-run (`unk.economy`).
  - Whether aircraft still use an airbase disabled mid-run (`unk.committed-landing`).
  - What AI aircraft do in a player's role: strikers against a defended depot, with and without a jamming Medusa.
  - Then: promote what is settled to `library/facts.json`, and warn in RELIES ON when a mission can run past 45 minutes with unrestricted warheads.
- [ ] **D. Many objectives.** Whether about 400 objectives with about 370 hidden timers (`pace: "drive"` adds one per route point) cost anything in the game.

### Step 4. Prove it end to end
- [ ] A new field test by `testPromptGuide.md` on Inverno, with the C-75, the Q-4D or cargo: no evaluation case or field test covers them yet. Turn the request into an evaluation case.
- [ ] **needs owner:** play the result with its briefing, then revisit the briefing's variant thresholds (`pick_variant`).

### Small, any time
- [ ] **needs owner, optional:** one `install NAME --to game` against the real game folder; the tests use a temporary folder only.

### Waiting for a reason
- Air starts keep the 5,000 m AGL default (one AI Fighter1 flew it normally, `ai.air-start-default-played`). It becomes an error only if play shows aircraft crashing or ignoring objectives.
- `ops` edits the built file only; turning a built or editor-saved mission back into a spec is not supported, and `add`/`set`/`remove` have no `undo`.
- The original Midnight Hammer and Night Rescue missions can be played only if the owner has the files.

## Decisions that stand
The owner's, unless marked; do not reopen them without new evidence.
- A spec names a map by its key and a native airbase exactly as the game shows it; the command line accepts every form (R1). Mission-file cards start with `file.` (R3). `install` takes `--to` (R7).
- `eval/run.py` hides the pattern named like the case it runs (R2).
- Airbases and description sentences are composed at load, not stored in the catalog (R4, R5).
- Inverno's ground grid is 30 m (20 m would be 92 MB). Water above sea level counts as sea for vehicles, buildings and route points.
- The low-ground warning starts below 2 m. The `sam-density` finding counts SAMs within 5 km of another. The rearm turnaround default is 300 s, beside the 105 s measured.
- Breaking the Atoll's dead objective stays a FAIL for generated missions.
- The game's own recorder replaces the NOBlackBox mod (`replay.builtin-recorder`).
- `ROUTE_PACE` is 0.75 of top speed (measured, `ai.route-paced-drive`).

## Done
In short; the facts are in `library/facts.json` and the full record of each change is in this file's git history and the pull requests.
- **October 2026:** the whole-spec workflow, placement, verification and playability analysis; intent and evaluation cases; the player briefing with three variants; session logs, install and export; `VERSION` and the pre-push ledger.
- **Early December 2026 (A-M):** ground, roads and places from the game's own files; about 7,500 catalog values checked against the game; failure buckets, the 25-case ladder and `eval/run.py`; plan before placing; the `wave_lull` and `carrier_strike` patterns; CI on Linux and Windows; the public release and its publishing rules; the 12 December audit fixed.
- **Play tests (N to N+7):** `playtest_s0` to `playtest_s4` settled late objectives, `crash`, the StratoLance radar limit, armour pairs, paired pylons, placement and vehicle routes, and led to `after` and `pace: "drive"` on routes.
- **Game update (N+8, N+9):** the Unity 6 catalog, cargo bays, the C-75 and Q-4D, the Inverno map, Heartland and Ignus re-read.
- **Catalog and tool review:** R1-R5, R7 and R8 done; R6 is in step 2. Ten evaluation cases reviewed by the owner.
- **`playtest_s5a` (23 December):** the C-75 cargo drop and air start, and Kramenka Airport's ownership on Inverno.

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
   - The request is the evaluation case `island_sam_strike`. Its findings are tagged *(IS)*.
7. **Builds for the owner to play (October 2026):** Island Strike rebuilt on the fixed tools (`island_strike`: the player spawns at an Annex carrier, a test of `unk.spawn-points`) and a new request, "Last Stand" (`last_stand`: armour waves against Maris Airport, with Revokers from wave 2), by a Sonnet builder from a Haiku pseudo-user. Both PASS and match their intents.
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
- `library/facts.json` holds what was observed, run by run; `library/unknowns.json` lists the open questions, each with a test that would settle it.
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
