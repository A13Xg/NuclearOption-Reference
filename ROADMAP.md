# Roadmap

Everything here is either **verified** (seen in the game or written by the Mission Editor) or **unconfirmed**. There is no third state: what a verified item leaves open is listed as its own unconfirmed item in section 2. Everything verified is backed by a run in the game (replay or `Player.log`, in `test_cases/`) or by a mission the Mission Editor wrote; the facts with their evidence files are in `library/facts.json`. Behaviours read only from the game's code are in `candidates/game-code-behaviours.md` and count as unconfirmed. Find any file with `INDEX.md` (`python tools/nom.py index TEXT`).

Where knowledge comes from, strongest first: (1) runs in the game (`test_cases/`); (2) missions written by the Mission Editor (editor saves, and Steam Workshop items written by people, read with `tools/survey_missions.py`; shapes, not behaviour); (3) the game's own data and code (extraction, decompile; a prediction until a run shows it). Missions written by other AI tools are not evidence.

## 1. Verified (summary)

### 1.1 Discovery phase (`test_cases/block*`, `test_cases/test_NN_*`)
- **Mission file and settings:** blank-mission structure, defaults and editor ranges of every settings, environment and faction field; out-of-range values are kept; both factions unjoinable leaves the player no choice.
- **Maps and terrain:** axes, origin, 1000 m grid, labels and extents on both maps; heightmaps of both maps (median 3 m low, 93% within 25 m of measured heights).
- **Identity:** keys of 14 aircraft, 44 vehicles, 8 ships, 8 containers, 22 buildings, 38 scenery items; unspawnable keys; a wrong-category key aborts the mission start; buildings and scenery spawn at exactly the given `y`.
- **Placement:** vehicles under the heightmap fall through, vanish over water; ships need 100 m or more from land; containers sit on the ground at +8 m; the heightmap is a guide only (the editor's own missions stand vehicles on bridges and decks).
- **Loadouts:** stations and options of all 14 aircraft; 221 game mounts (13 disabled, 5 event-content refused); the editor's behaviour (wrong-station key shown empty, short list padded, exclusive stations emptied); in play a key on a station that does not list it is mounted, a short list gets the default loadout, both stations of an exclusive pair are carried.
- **What loads and what aborts:** duplicate names, a missing Mission Start, an objective naming a missing outcome and a ship key in `vehicles` stop the mission; omitted fields, unknown fields, Neutral owners and UTF-16 files load.

### 1.2 Behaviour in play, by topic (sessions 1-22 and 24, 24r to 24u: `test_cases/sessionN/`, each with `plan.json`, `missions/`, `results.json`, `RESULTS.md`; session 5 differs, see ONBOARDING)
| Topic | Verified | Sessions |
|---|---|---|
| Objectives and orders | `WaitSeconds`, `CompleteOtherObjective`, `DestroyUnits`, `DialogueBox`, `ReachWaypoints`, `ReachUnits`, `CrashAircraft`, `CaptureAirbase`; every order (`CompleteAny`, `CompleteSome`, `CompleteAll`, `InOrder`) for destroy and reach, and `CompleteAny` and `CompleteAll` (differing) for capture; a destroy objective on a late unit; a second start; an outcome listed by several objectives fires each time | 2, 3, 9, 12, 20 |
| Outcomes | `StartObjective`, `StopOrCompleteObjective`, `SpawnUnit` (aircraft, vehicles and a ship; units named in it are absent until it fires), `RemoveUnit`, `ShowMessage`, `EndGame` (read from the objective's faction), `ModifyEnvironment`, `RevealUnit`, `GiveScore`; `ModifyAirbase` with `disabled`, a new `faction` and `capturable` false; `ModifyFaction` ran with no visible effect | 2, 3, 8, 9, 11, 18, 19, 20 |
| Player objectives | `SpotUnit` completed at 3.3-3.4 km and 215-240 m above the ground, not on a 9,000 m fly-over (`unk.spot`); `SuccessfulSortie` completes when the pilot leaves the landed, stopped aircraft; the `successfulSortieBonus` and funds were seen on screen | 10, 11 |
| Vehicles, ships and orders | An empty waypoint label freezes vehicles; labelled waypoints are followed; roads and sea lanes showed no effect on routes; rough ground; an untouched editor unit is neutral with every field written | 5, 6, 7, 8 |
| Airbase capture | One default APC captures an airbase for either faction (3 s at K92, Dustbowl and South Boscali, about a minute at Maris); capture defense 1, 10 and 50 made no difference with one APC; `Capturable` false prevents capture, in the entry or by `ModifyAirbase` | 6, 7, 8, 12, 20 |
| AI aircraft landing | AI aircraft with nowhere to land eject at 18-21 s unless an active objective for their faction supplies a position (`ReachWaypoints`, `DestroyUnits`, `CaptureAirbase`, `ReachUnits`) or an airbase of the opposing faction is the only one (one run: the aircraft stayed within about 2 km of it); Fighter1 and Multirole1 (and Darkreach and FastBomber1 at the three short strips) are destroyed at about 19 s at those strips, and Fighter1 and Multirole1 on author-made runways of 600-1,200 m; a new `ModifyAirbase` owner makes a flying aircraft land there; a disabled airbase is avoided by new arrivals | block 7, 3, 12, 13, 14, 19, 21 |
| Airbases by type | Maris Airport, K92, Dustbowl, South Boscali, Sandrift, Vigil Cay, Agrapol and North Boscali: which types came to rest (`registries/ai-airbase-landings.json`); one author-made runway took AI landings | block 7, 3, 9, 13, 21, 22 |
| Carriers | Only five ship types register as airbases (`registries/airbase-ships.json`) and hooked aircraft landed on carriers (`registries/ai-ship-landings.json`); aircraft that landed were launched again with an enemy tank present: 31-40 s after each of three landings (session 3), and 8.7-8.8 s after a second landing (sessions 7, 9, 17); one landing with a tank or an enemy Fighter1, and two landings with no enemy, gave no launch, so the trigger is not settled (`unk.relaunch-enemy`); an aircraft spawned on the deck did not take off | block 7, 3, 6, 7, 8, 9, 15, 16, 17 |
| Environment | Wind pushes aircraft; weather and time of day changed the sky | 11, 12 |
| Headless workflow | Missions run with no window or input (`tools/headless.py`); the unattended player aircraft flies on, and `ReachWaypoints` was completed that way | 9 onward |

- **Destroy objectives, session 24 (HL-1; `test_cases/session24`, `session24r`, `session24s`, `session24t`, `session24u`):** a duplicate UniqueName on an aircraft and a vehicle stops the load. DestroyUnits completes for an aircraft in the air, a ship, an own-faction vehicle and a building the mission places, each at its removal time. A destroy on a built-in building by game name completes at mission start, with no removal, so built-in buildings are not destroy targets. A destroy on a missing name never completes. An unattended player aircraft with no inputs flies into the ground at about 139 s.

### 1.3 Product and framework
- Schema, registries, 35 rules (`error` = seen in the game, `warning` = editor constraint or precaution), validator, grid and terrain helpers, replay and log readers, extraction and decompile helpers, survey tool, regression suites with boundary and mutation testing, independent audits (`test_cases/block10_review/REVIEWS.md`).
- Framework (`library/`): 48 entity cards, 37 components with a status, 6 patterns (`single_tank`, `assault_phases`, `carrier_landing_group`, `timed_waves`, `naval_transit`, `airbase_defense`), 116 facts with evidence, the reference table `relations.json`; spec compiler, graph analysis, reference-preserving edit operations, bulk generation (`nom.py sweep`), the skill file, the repository index (`INDEX.md`, `library/index.json`), headless test runs (`tools/headless.py`), CI (`.github/workflows/tests.yml`).
- Verified shapes and behaviours that leave a part unconfirmed (the open part is in section 2): omitted fields load; Neutral, None and empty owners appear as coalition Neutral; one author-made runway took AI landings; five of the six `timeFactor` stops read; the heightmap is a guide (heightmap-based placement rules are warnings).
- Workflow tools: `session.py run SESSION --headless` (stage, run, record in `headless.json`, read, write `results.json`, remove the staged missions) and `session.py read`; `headless.py` caps a run from the graph timing and flags a steep player altitude drop; `check_session.py` binds to the latest run and exits 1 on incomplete evidence; `sessionlib.py` is the shared generator code, checked by regenerating every played session byte for byte; `evidence.py` hashes replays and headless logs; `extract_game_data.py --check` and `build_example.py --check` detect drift.
- Reviews: the pre-tools review (review 13) and the Codex audit and post-tools review are summarised in `test_cases/block10_review/REVIEWS.md` sections 7 and 8; every finding is fixed and tested.
- Tests: `python tools/test_validator.py`, `test_tools.py`, `test_framework.py` and `pytest -q`; all pass before anything is called done.

## 2. Unconfirmed edge cases (every entry is in `library/unknowns.json` and `nom.py list unknowns`)
These are behaviours no run has settled. None of them blocks generating a mission, and none is scheduled: they are listed so that nobody mistakes a guess for a fact, and a mission that depends on one should check it first (a small session with `tools/session.py`). The columns: **Checkable by** = `headless` (`tools/headless.py`, nobody at the game), `player` (the owner flies or plays) or `mixed`; **Value** = how useful an answer would be for generating missions; **Possible check** = how it could be settled if it ever matters. What is known so far is part of each entry.


### 2.1 Carriers, AI aircraft and airbases

| Id | Not confirmed | Checkable by | Value | Possible check |
|---|---|---|---|---|
| `unk.relaunch-enemy` | What triggers a carrier launch? Launches followed a second landing by 8.7-8.8 s in sessions 7, 9 and 17 (an enemy tank present; in session 9 it appeared between the landings) and followed each of three landings by 31-40 s in session 3. One landing with a tank or an enemy Fighter1, and two landings with no enemy (one run), gave none. Whether the enemy, a second landing, the landing interval or something else decides it is not settled. | headless | medium | Land two aircraft with and without an enemy, with the tank spawned before, between and after the landings and with different gaps between them; read what appears on deck, its loadout and the delay. |
| `unk.carrier-air-defence` | Whether a carrier shoots down enemy aircraft: three missiles left a carrier's position 48 s before an enemy Fighter1 that an objective kept alive was destroyed (the replay does not record targets or the weapon that destroyed it). | headless | low | An armed enemy Fighter1 kept flying past a carrier with nothing else in range; read the weapons launched, their tracks and the fate. |
| `unk.opposing-airbase` | What an AI aircraft does near an airbase owned by the other faction: one Boscali Fighter1 stayed within about 2 km of a lone Primeva airbase for 210 s without landing or ejecting (what it was doing is not shown); with an opposing carrier as the only airbase a Primeva Fighter1 was destroyed 18.6 s after spawning (cause not shown). | headless | low | A Fighter1 of each faction near a lone enemy native airbase and near a lone enemy carrier, 400 s; read distance, altitude and fate. |
| `unk.ground-start` | An aircraft that starts on the ground at a land airbase (on a carrier deck it stayed put and did not take off in 58 s: ai.deck-spawn-stays) | headless | low | An aircraft placed on the ground at a runway with an airbase for its faction; does it taxi, take off or sit? |
| `unk.committed-landing` | Whether aircraft already committed to an airbase that is then disabled land or divert (one landed, one left) | headless | low | Aircraft on final approach, then ModifyAirbase disabled true; repeat with several arrival times. |
| `unk.strip-armed-types` | Armed variants of the aircraft types at K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation, and what COIN, AttackHelo1 and SmallFighter1 do there (they were still moving when the 240 s runs ended) | headless | medium | Armed and unarmed variants of each type, one strip at a time, a run of 480 s or more; read when each comes to rest or is destroyed. |
| `unk.airbase-types-other` | Which types that were still rolling or flying at 300 s (Darkreach; SmallFighter1, CAS1, COIN and others at several airbases) settle at Sandrift, Vigil Cay, Agrapol and North Boscali; why a Multirole1 (146 s, at the airbase height) and a QuadVTOL1 (13 s, at 667 m) were destroyed at Agrapol; and the Ignus airbases other than City Airport (ai.airbase-types-heartland-more) | headless | low | The same eleven types placed 5 km from one airbase, 600 s, and the Ignus airbases at 300 s; read the fates. |
| `unk.runway-length` | Where between 1,200 and 1,600 m an author-made runway starts to take Fighter1 and Multirole1 (they were destroyed at 600, 900 and 1,200 m and reached 2,400 m: ai.runway-length), and how other types behave | headless | low | Author-made runways of 1,300, 1,400 and 1,500 m with Fighter1 and Multirole1 placed 5 km away; read which come to rest. |
| `unk.ignus-airbase-owner` | The starting faction of a native airbase on the Ignus Archipelago (Heartland's start neutral); it was not checked | headless | low | An Ignus mission with no airbases entry and an AI Fighter1 of each faction beside City Airport; read where they land. |
| `unk.vtol-service` | Vertical landing points, service points and capture of an author-made airbase | mixed | low | AI QuadVTOL1 or helicopter to a custom airbase with a vertical landing point and a service point; capture of that airbase by an APC. |

### 2.2 Spawning, units and their fields

| Id | Not confirmed | Checkable by | Value | Possible check |
|---|---|---|---|---|
| `unk.ai-skill` | What an aircraft's or vehicle's skill and bravery, and a faction's airSkillMultiplier and surfaceSkillMultiplier, change in play. | mixed | medium | Identical engagements at skill 0.1 and 1.0; compare lifetimes and weapons fired in the replays. |
| `unk.spawn-ships` | Whether SpawnUnit works for containers (a ship spawned: out.spawn-ship; replays do not record containers) | headless | medium | Observe the container by something other than the replay: a unit that reacts to it, or the log. |
| `unk.double-spawn` | A unit named in two SpawnUnit outcomes: whether the second spawn does anything or duplicates the unit (the compiler warns; the format allows it) | headless | low | One held-back unit named in SpawnUnit outcomes fired at 10 s and 30 s; count the objects in the replay. |
| `unk.omitted-defaults` | What the game assumes for a field that is omitted from a unit (holdPosition, skill, waypoints, capture fields, savedLoadout): it loads, but the value used is not known | headless | medium | Units with each field omitted next to units with the editor's default written; compare their behaviour in the replay (movement, fire, loadout). |
| `unk.short-loadout-default` | Whether the aircraft's default loadout replaces the whole list or only the stations a short list does not reach | headless | low | A short list with an unusual weapon in station 0 and a flight that fires everything; compare the weapons in the replay with the list and the default. |
| `unk.container-height` | A container placed well above the ground (it sat on the ground when 8 m above the measured terrain; placements below buried it) | headless | low | Containers 20, 60 and 150 m above the measured terrain; read where they end. |
| `unk.hold-false-drive` | Why two vehicles dropped from 60 m with holdPosition false drove away, when vehicles with holdPosition false and no waypoints stayed put in three runs | headless | low | Vehicles with holdPosition false, no waypoints, dropped from 60 m and placed on the ground; read their paths. |
| `unk.neutral-units` | How neutral units and aircraft behave beyond appearing as coalition Neutral (a neutral AI Fighter1 lasted 46.8 s) | headless | low | Neutral armed vehicle and aircraft beside Boscali and Primeva ones: who shoots whom, how long do they last. |

### 2.3 Objectives and outcomes

| Id | Not confirmed | Checkable by | Value | Possible check |
|---|---|---|---|---|
| `unk.capture-orders` | Capture beyond what was run: CompleteSome and InOrder over several airbases, a capture defense above 50, a weaker capturer, other APC types and ranges (only CompleteAny and CompleteAll and one default APC 200-300 m away were run). | headless | low | CaptureAirbase over three airbases with CompleteSome and InOrder; a defense of 500; a lighter vehicle; read the marker times and the log. |
| `unk.destroy-target-kinds` | Whether an AI aircraft that lands at an airbase and is then removed counts for a DestroyUnits objective. Narrowed in sessions 24r and 24u: DestroyUnits completes for an aircraft in the air, a ship, an own-faction vehicle, and a building the mission places (sessions 24r, 24u); a built-in building completes at mission start with no removal, so it is not a destroy target (session 24t). | headless | low | An AI aircraft landing at Maris Airport with a DestroyUnits on it, removed after it lands; read the replay for the landing and the marker. |
| `unk.hidden-objectives` | Whether a hidden DestroyUnits objective that nothing starts changes what the AI does. Settled in session 24r for the objective graph: it has no effect on any other objective (its target stayed on the map and no marker appeared). The AI question is open: 18 of the 19 never-started objectives in the game's own JsonVersion 6 missions are of this kind. | mixed | medium | An enemy ground group with a hidden, never-started DestroyUnits objective listing it beside the same group without one; compare what the AI attacks and where its aircraft go in the replay. |
| `unk.reachunits-range` | ReachUnits at ranges other than 4000 m | headless | low | ReachUnits with ranges 500, 1,000 and 2,000 m for a flight that passes at known distances. |
| `unk.player-triggers-headless` | Whether a headless run's unattended player aircraft can complete SpotUnit, SuccessfulSortie, CrashAircraft or DialogueBox (ReachWaypoints was completed that way) | headless | medium | One mission each: a SpotUnit target under the flight path at low altitude, a player aircraft that lands and stops, a crash into the ground, a DialogueBox; read which complete. |
| `unk.spot` | How close and how well the player must see a unit for SpotUnit to complete (3.3 km at 240 m above the ground did; a 9,000 m fly-over did not) | player | medium | Approach an enemy unit at several altitudes and ranges; note when SpotUnit completes (3.3 km at 240 m above the ground did). |
| `unk.effects` | What ModifyFaction does (kill reward 2000 and income 500 showed nothing on the funds; ModifyEnvironment, RevealUnit and GiveScore were seen) | player | low | ModifyFaction playerJoinAllowance, preventJoin, playerTaxRate: look at the spawn screen and the purchase costs. |
| `unk.givescore-faction` | What the faction score of GiveScore does (no effect was seen; the player score raised the rank) | player | low | GiveScore with faction score only, then read the faction values on the spawn screen and the rank. |
| `unk.sortie-bonus` | What successfulSortieBonus scales (1000 gave $7.87b and rank 6; the default 0.25 payout, whether it applies to every sortie, was not run), and other ways a sortie can end (ejection, a crash) | player | low | A sortie with the default successfulSortieBonus 0.25; a sortie that ends by ejection or a crash. |

### 2.4 Player, economy, environment and the rest

| Id | Not confirmed | Checkable by | Value | Possible check |
|---|---|---|---|---|
| `unk.player-aircraft-types` | An air start of the player in aircraft types other than Fighter1, CAS1 and AttackHelo1. | headless | low | One mission per type with an air start at the speeds that were run; read that the player aircraft is recorded flying. |
| `unk.spawn-points` | Player spawn at a ship, at an airbase with no runway, or at any native airbase except Maris | player | medium | Join Boscali with a carrier, a native airbase other than Maris, and an air-spawn custom airbase as the only places; try to buy and spawn. |
| `unk.economy` | Faction economy (startingBalance, income, AIAircraftLimit, reserves, starting supply) and AI limits in play | player | medium | Change startingBalance, income and AI limits; read the funds on the spawn screen and the number of AI aircraft in the replay. |
| `unk.restrictions-purchase` | What weapon and aircraft restrictions do to purchases and to AI aircraft | player | low | Restrict an aircraft and a weapon in a faction; look at the purchase menu and at what the AI flies. |
| `unk.environment` | Weather, turbulence, time of day, moon and cloud effects beyond the sky change and the wind's push on aircraft (turbulence and weather alone showed little in 20 s) | mixed | low | Time of day, moon, cloud altitude and weather intensity: screenshots; turbulence effect on a flying aircraft over a longer time. |
| `unk.timefactor-10x` | The 10x stop of timeFactor | headless | low | timeFactor value 1 (10x): compare the replay clock with the timers. |
| `unk.roads` | Whether roads change the route of ground vehicles or sea lanes the route of ships | headless | low | A long vehicle route along and across a drawn road, and a ship route along a sea lane with a detour; compare the path with the lane. |
| `unk.misc-lists` | missiles, pilots, unitInventories, factoryOptions, indestructible, tags, camera, liveries, respawn, multiplayer | mixed | low | missiles, pilots, unitInventories, factoryOptions, indestructible, tags, camera, liveries, respawn, multiplayer: one small mission each. |
| `unk.headless-primeva` | Headless runs with a Primeva player: -autoHost joins Boscali, so Primeva-faction player objectives (ReachWaypoints, SpotUnit) could not be completed in a headless run | mixed | low | A mission where Boscali cannot be joined (preventJoin) and a ReachWaypoints objective for Primeva; read who the player becomes. |

How an item is closed if someone does run it (a session, then facts, components, cards, index, tests) is in `ONBOARDING.md` section 5.

## 3. Next work (handoff)

### 3.1 Prompt and skill modification (not started)
The skill and the instructions an agent follows were written before session 24 and the Silent Eclipse work. Bring them into line with what is now verified:
- `skills/nuclear-option-missions/SKILL.md`: a `DestroyUnits` target must be a unit the mission places. A built-in building completes at mission start, so it is not a destroy target (session 24t). An unattended player aircraft flies into the ground at about 139 s, so a mission that relies on it must end before then (session 24r). A `UniqueName` used on both an aircraft and a vehicle stops the load (session 24). The "Not known" list must match `library/unknowns.json` (checked by the framework tests).
- Spawn-only units: a unit named in a `SpawnUnit` is absent until the spawn fires (`spawn.held-back`). Say so in the skill with an example, from `library/patterns/timed_waves.json`.
- Campaign notes: the game keeps no state between missions, so the operator picks each variant; every mission needs a timed end (the graph check warns when the end depends only on the player); a reached point needs `alt`; the `end` action takes an object.
- Agent prompts: install only into the game folder; `nom compile --install` no longer writes into the repo.
- After any edit: `python tools/test_framework.py` (checks the SKILL) and `python tools/index.py`.

### 3.2 Headless chunks left (`plan01.md`)
- HL-2 `session25`: carrier and neutral. The generator is to be written and checked offline first.
- HL-3 `session26`: combat, skill and capture.
- HL-4 `session27`: fields and sweep.
- HL-5 `session28`: player-free triggers.
- U-1, U-2, U-3: need the owner in the game.
Each chunk: write and check the generator offline, then one run with hands off the keyboard. Do not rerun a mission without asking.

### 3.3 Silent Eclipse campaign
- The seven missions are not installed now. Replays of mission 1 exist in the game's Replays folder (22:17); the run is not recorded in the repo. Reinstall needs the specs, which are not in the repo (second bullet).
- The generator and specs were written in a session scratchpad and are not in the repo. Decide whether to keep them (for example under `candidates/silent-eclipse/`) or to rebuild them from this description.
- Limits: no state carries from one mission to the next; the Full variant of mission 2 differs only by a message; no session plan exists for these missions, so `check_session` cannot read them yet.

### 3.4 Open problems
`bugs.md`, open items A to E: unit matching by position in the replay checks, the duplicate ship in the played session 24 plan, `mission_builder.install` writing into `out/` by default, unverified design-document keys, and the limits of the Silent Eclipse missions.
