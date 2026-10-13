# Roadmap

Everything here is either **verified** (seen in the game or written by the Mission Editor) or **not tested**. There is no third state: what a verified item leaves untested is listed as its own not-tested item in section 2. Everything verified is backed by a run in the game (replay or `Player.log`, in `test_cases/`) or by a mission the Mission Editor wrote; the facts with their evidence files are in `library/facts.json`. Behaviours read only from the game's code are in `candidates/game-code-behaviours.md` and count as not verified. Find any file with `INDEX.md` (`python tools/nom.py index TEXT`).

Where knowledge comes from, strongest first: (1) runs in the game (`test_cases/`); (2) missions written by the Mission Editor (editor saves, and Steam Workshop items written by people, read with `tools/survey_missions.py`; shapes, not behaviour); (3) the game's own data and code (extraction, decompile; a prediction until a run shows it). Missions written by other AI tools are not evidence.

## 1. Done (summary)

### 1.1 Discovery phase (`test_cases/block*`, `test_cases/test_NN_*`)
- **Mission file and settings:** blank-mission structure, defaults and editor ranges of every settings, environment and faction field; out-of-range values are kept; both factions unjoinable leaves the player no choice.
- **Maps and terrain:** axes, origin, 1000 m grid, labels and extents on both maps; heightmaps of both maps (median 3 m low, 93% within 25 m of measured heights).
- **Identity:** keys of 14 aircraft, 44 vehicles, 8 ships, 8 containers, 22 buildings, 38 scenery items; unspawnable keys; a wrong-category key aborts the mission start; buildings and scenery spawn at exactly the given `y`.
- **Placement:** vehicles under the heightmap fall through, vanish over water; ships need 100 m or more from land; containers sit on the ground at +8 m; the heightmap is a guide only (the editor's own missions stand vehicles on bridges and decks).
- **Loadouts:** stations and options of all 14 aircraft; 221 game mounts (13 disabled, 5 event-content refused); the editor's behaviour (wrong-station key shown empty, short list padded, exclusive stations emptied); in play a key on a station that does not list it is mounted, a short list gets the default loadout, both stations of an exclusive pair are carried.
- **Airbases and AI:** native airbase names (8 Heartland, 9 Ignus); an `airbases` entry gives an airbase to a faction; only five ship types register as airbases; AI aircraft with nowhere to land eject at about 18-21 s unless an active objective supplies a position for their faction; units named in a `SpawnUnit` outcome appear when it fires.
- **What loads and what aborts:** duplicate names, a missing Mission Start, an objective naming a missing outcome and a ship key in `vehicles` stop the mission; omitted fields, unknown fields, Neutral owners and UTF-16 files load; JsonVersions 2, 4, 5 convert to 6.

### 1.2 Sessions (`test_cases/session1..15`, each with `plan.json`, `missions/`, `results.json`, `RESULTS.md`)
| Session | What it settled |
|---|---|
| 1 | Loads and aborts (see above) |
| 2 | Clock-driven objectives and outcomes: WaitSeconds, CompleteOther, DestroyUnits, DialogueBox, ReachWaypoints, Start/StopOrComplete, SpawnUnit, RemoveUnit, ShowMessage |
| 3 | Armed and hooked AI at Maris, a carrier and an author-made runway, a disabled airbase, ReachUnits, CrashAircraft, EndGame |
| 4 | Loadouts and restrictions in play |
| 5 | Editor saves: an untouched unit is neutral with every field written; defaults of the player-dependent types; a custom airbase; a road and a sea lane |
| 6, 7 | Ignus airbase and carrier; vehicle capture of an airbase (one default APC is enough); an empty waypoint label freezes vehicles; orders work; roads and sea lanes show no effect; landed carrier aircraft are launched again |
| 8 | Compiler play-test: chained timers, destroy on a spawned unit, `events_done` any/all, Primeva capture, `EndGame` read from the objective's faction, rough ground |
| 9, 15 (headless) | `CompleteSome`, `InOrder`, a destroy objective on a late unit, a second start, both end sides; a carrier-launched aircraft appeared after an enemy tank spawned and a second aircraft landed (trigger not isolated); an enemy Fighter1 spawn did not produce a carrier relaunch within 78 s (`unk.relaunch-enemy`); AI Fighter1 at seven Heartland airbases: it came to rest at Sandrift, Vigil Cay and Agrapol (North Boscali was still rolling) and at none of K92, Dustbowl or South Boscali |
| 10, 11 (flown) | `SpotUnit` completed when the player was 3.3-3.4 km away at 215-240 m above the ground and not on a 9,000 m fly-over (how close it needs is open: `unk.spot`); `SuccessfulSortie` completes when the pilot leaves the landed, stopped aircraft; `successfulSortieBonus`; `ModifyEnvironment`, `RevealUnit`, `GiveScore` funds (millions) seen on screen |
| 12, 13, 14 (headless) | Several targets and every order for destroy, reach and capture; a shared outcome fires each time; wind pushes aircraft; which aircraft types can use K92, Dustbowl and South Boscali; active DestroyUnits, CaptureAirbase and ReachUnits each kept an armed AI Fighter1 airborne without a friendly airbase for at least 55 s (`session14/RESULTS.md`) |

### 1.3 Product and framework
- Schema, registries, 34 rules (`error` = seen in the game, `warning` = editor constraint or precaution), validator, grid and terrain helpers, replay and log readers, extraction and decompile helpers, survey tool, regression suites with boundary and mutation testing, independent audits (`test_cases/block10_review/REVIEWS.md`).
- Framework (`library/`): 48 entity cards, 37 components with a status, 6 patterns (`single_tank`, `assault_phases`, `carrier_landing_group`, `timed_waves`, `naval_transit`, `airbase_defense`), 104 facts with evidence, the reference table `relations.json`; spec compiler, graph analysis, reference-preserving edit operations, bulk generation (`nom.py sweep`), the skill file, the repository index (`INDEX.md`, `library/index.json`), headless test runs (`tools/headless.py`), CI (`.github/workflows/tests.yml`).
- Verified shapes and behaviours that leave a part untested (the untested part is in section 2): omitted fields load; Neutral, None and empty owners appear as coalition Neutral; one author-made runway took AI landings; five of the six `timeFactor` stops read; roads and sea lanes drawn in the editor had no visible effect on routes; the heightmap is a guide (heightmap-based placement rules are warnings).
- Workflow tools: `session.py run SESSION --headless` (stage, run, record in `headless.json`, read, write `results.json`, remove the staged missions) and `session.py read`; `headless.py` caps a run from the graph timing and flags a steep player altitude drop; `check_session.py` binds to the latest run and exits 1 on incomplete evidence; `sessionlib.py` is the shared generator code, checked by regenerating every session byte for byte; `evidence.py` hashes replays and headless logs; `extract_game_data.py --check` and `build_example.py --check` detect drift.
- Reviews: the pre-tools review (review 13) and the Codex audit and post-tools review are summarised in `test_cases/block10_review/REVIEWS.md` sections 7 and 8; every finding is fixed and tested.
- Tests: `python tools/test_validator.py`, `test_tools.py`, `test_framework.py` and `pytest -q`; all pass before anything is called done.

## 2. Not tested (every entry is in `library/unknowns.json` and `nom.py list unknowns`)
`headless` = can be run with `tools/headless.py` and nobody at the game; `player` = the owner must fly or play; `mixed` = both. Value = how useful the answer is for generating missions. Do the headless ones first.

| Id | Question | Test | Value | How to settle it |
|---|---|---|---|---|
| `unk.relaunch-enemy` | What exactly triggers carrier relaunches? A replacement appeared after an enemy tank spawned, but a second aircraft landed at nearly the same time; one enemy Fighter1 did not produce a relaunch within 78 s and was destroyed 18.6 s after spawning. Which enemy classes and persistence conditions matter? | headless | medium | Vary enemy class, persistence and spawn timing after a carrier landing; read deck spawns, loadout and delay |
| `unk.spawn-ships` | Does SpawnUnit work for ships and containers? | headless | medium | A held-back ship and container named in a SpawnUnit outcome |
| `unk.ground-start` | What does an aircraft that starts on the ground at an airbase do? | headless | low | Place it on a runway with an airbase for its faction |
| `unk.committed-landing` | Do aircraft already committed to an airbase land or divert when it is disabled? | headless | low | ModifyAirbase disabled while aircraft are on final, several arrival times |
| `unk.neutral-units` | Do neutral armed units shoot or get shot, and how long do they last? | headless | low | Neutral vehicle and aircraft beside Boscali and Primeva ones |
| `unk.timefactor-10x` | What does the 10x stop of `timeFactor` do? | headless | low | Compare the replay clock with the timers |
| `unk.roads` | Do roads and sea lanes change the route of vehicles and ships? | headless | low | Long routes along and across a road, a ship route with a detour past a lane |
| `unk.spawn-points` | Can the player spawn at a ship, a runway-less airbase, or a native airbase other than Maris? | player | medium | Only those places as the faction's airbases; try to buy and spawn |
| `unk.economy` | What do startingBalance, income, AI limits and reserves do in play? | player | medium | Change them; read the funds on the spawn screen and the AI count in the replay |
| `unk.spot` | How close and how well must the player see a unit for SpotUnit? (3.3-3.4 km at about 215-240 m above ground did, a 9,000 m fly-over did not) | player | medium | Approach at several altitudes and ranges |
| `unk.effects` | What does ModifyFaction do? (killReward 2000 and regularIncome 500 showed nothing on the funds) | player | low | playerJoinAllowance, preventJoin, playerTaxRate: spawn screen and costs |
| `unk.sortie-bonus` | What does `successfulSortieBonus` scale (default 0.25), and how else can a sortie end? | player | low | A sortie at the default; one ending by ejection or a crash |
| `unk.restrictions-purchase` | What do weapon and aircraft restrictions do to purchases and AI aircraft? | player | low | Restrict one aircraft and one weapon; purchase menu and AI aircraft |
| `unk.givescore-faction` | What does GiveScore's faction score change? | player | low | GiveScore with faction score only, then read the faction values on the spawn screen and the rank. |
| `unk.vtol-service` | Vertical landing points, service points and capture of an author-made airbase | mixed | low | AI QuadVTOL1 or helicopter to a custom airbase; capture it with an APC |
| `unk.environment` | Weather, time of day, moon and cloud effects beyond the sky change and the wind's push | mixed | low | Screenshots; turbulence over a longer time |
| `unk.omitted-defaults` | What does the game assume for a field omitted from a unit (holdPosition, skill, waypoints, capture fields, savedLoadout)? They load, the value used is not known. | headless | medium | Units with each field omitted next to units with the editor's default written; compare the replay |
| `unk.modifyairbase-fields` | What does ModifyAirbase do with the owner, capturable and capture defense fields? (only disabled true was run) | headless | medium | Change an owner while AI aircraft approach; change capturable and defense and send an APC |
| `unk.strip-armed-types` | Do armed aircraft of the types that came to rest unarmed also come to rest at the three short strips, and do the slow ones finish landing? | headless | medium | Armed and unarmed variants of each type, one strip at a time, a run of 480 s or more; read when each comes to rest or is destroyed. |
| `unk.airbase-types-other` | Which aircraft types come to rest at the other native airbases (only Fighter1 was run at them)? | headless | medium | Eleven types placed 5 km from each airbase, that airbase the only one of the faction, 300 s; read the fates. |
| `unk.runway-length` | How short can an author-made runway be for each type? | headless | medium | Author-made runways of 600, 900, 1,200 and 2,400 m, one per mission, with Fighter1, Multirole1 and CAS1 placed 5 km away; read which come to rest. |
| `unk.duplicate-names` | Is the same name in two unit lists accepted, and which unit does an objective mean? | headless | low | An aircraft and a vehicle with the same name, an objective that names it; read the log and the replay. |
| `unk.ignus-airbase-owner` | Who owns an Ignus native airbase when the mission says nothing? | headless | low | An Ignus mission with no airbases entry and an AI Fighter1 of each faction beside City Airport; read where they land. |
| `unk.capture-any-all` | Do the two orders differ for airbases, and how does capture defense change the capture time? | headless | medium | Two airbases, one APC for one of them: CompleteAny against CompleteAll; capture defense 1, 10 and 50 with one APC. |
| `unk.reachunits-range` | Does the range field behave as a distance at other values? | headless | low | ReachUnits with ranges 500, 1,000 and 2,000 m for a flight that passes at known distances. |
| `unk.short-loadout-default` | Does a short loadout list keep the entries it has? | headless | low | A short list with an unusual weapon in station 0 and a flight that fires everything; compare the weapons in the replay with the list and the default. |
| `unk.container-height` | Does a container fall and settle when placed high? | headless | low | Containers 20, 60 and 150 m above the measured terrain; read where they end. |
| `unk.hold-false-drive` | Is it the fall or the placement that makes an unheld vehicle drive? | headless | low | Vehicles with holdPosition false, no waypoints, dropped from 60 m and placed on the ground; read their paths. |
| `unk.double-spawn` | What does spawning a unit that is already present do? | headless | low | One held-back unit named in SpawnUnit outcomes fired at 10 s and 30 s; count the objects in the replay. |
| `unk.player-triggers-headless` | Which player objectives can a headless run complete without anybody at the game? | headless | medium | One mission each: a SpotUnit target under the flight path at low altitude, a player aircraft that lands and stops, a crash into the ground, a DialogueBox; read which complete. |
| `unk.misc-lists` | missiles, pilots, unitInventories, factoryOptions, indestructible, tags, camera, liveries, respawn, multiplayer | mixed | low | One small mission each |
| `unk.headless-primeva` | Can a headless run play Primeva? | mixed | low | A mission where Boscali cannot be joined (preventJoin) and a ReachWaypoints objective for Primeva; read who the player becomes. |

How an item is closed (a session, then facts, components, cards, index, tests) is in `ONBOARDING.md` section 5.
