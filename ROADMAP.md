# Roadmap

What this project has verified, what it has not, and what to do next. `[x]` = verified in the game (evidence folder named), `[~]` = partly verified, `[ ]` = not done. Evidence lives in `test_cases/`; behaviours read only from the game's code are in `candidates/game-code-behaviours.md` and count as not verified. The regression suite (`python tools/test_validator.py`) covers the validator; the review record is `test_cases/block10_review/` (start with `OPUS_REVIEWS.md`).

Where facts come from, strongest first: (1) runs in the game read from replays and `Player.log` (`test_cases/`); (2) missions written by the Mission Editor (the editor saves in `test_cases/`, and Steam Workshop items written by people, read with `tools/survey_missions.py`; used for shapes, not behaviour); (3) the game's own data and code (extraction, decompile; behaviour is a prediction until a run shows it). Missions written by other AI tools (`*_claude`, `*_codex`, `*_google`, the `MH*` and `Operation_*` sets in the game's `ReferenceMaterial` folder) are not evidence of anything: they are unverified.

## A. Done and verified

### A1. Mission file and settings (`block01_*`)
- [x] Blank-mission structure, the five new-mission options, defaults of every settings, environment and faction field, editor labels, scales and units; control limits from editor-saved extremes.
- [x] Values outside the control limits are kept when re-saved untouched; reversed nuclear thresholds are kept and run; both factions unjoinable: the player cannot choose (`block07_runs/RESULTS.md`, tests 18a and 18b).
- [~] `timeFactor`: five of the six stops read; the 10x stop (value 1) was not.

### A2. Maps, coordinates, terrain (`block02_grid`, `block05_terrain`)
- [x] Axes, origin, 1000 m grid, labels and extents on both maps; the default `MapKey` loads Heartland.
- [x] Heightmaps of both maps; accuracy against heights measured in replays (median 3 m low, 93% within 25 m, errors to 50 m both ways); negative pixels are a constant water fill.

### A3. Unit identity and registries (tests 11-13, 19)
- [x] Keys: 14 aircraft, 44 vehicles, 8 ships, 8 containers, 22 buildings, 38 scenery; unspawnable keys (UFO, two disabled vehicles, display names); a wrong-category key aborted the mission start (seen for a container).
- [x] Buildings and scenery spawn at exactly the given `y` (180 of 180).
- [x] (from the game's data, not a game run) All 221 game mounts are strings in the game's asset files; 196 sit on some station.

### A4. Placement (tests 04, 05, 15, 20; `block05_placement`)
- [x] Vehicles fall through below the heightmap (3, 10, 30 m), vanish over water or at heightmap 6.4 m or less at the tested coast, settle when placed above (28-163 m).
- [x] Ships: 23 of 24 survived 100 m or more offshore; at 30 m offshore 4 of 10 were destroyed and a fleet carrier ended up beached; a destroyer on land or 30 m offshore was destroyed every time.
- [x] Containers buried 51-312 m below ground; on the ground at 8 m above the measured ground.
- [~] The heightmap is a guide only: the editor's own missions stand vehicles on bridges, piers and decks, so heightmap-based placement rules are warnings.

### A5. Loadouts (tests 14, 16a, 16b, 17, 21, 21b)
- [x] Stations and option lists of all 14 aircraft; the 13 disabled and 5 event-content mounts refused (20, 22 and 46 refusals predicted and logged).
- [x] Mission Editor behaviour: wrong-station key shown empty, short list padded, exclusive stations greyed and emptied.
- [x] Editor-saved missions carry lists of the wrong length and mounts that no station lists; the missions are published and load in the editor; what is mounted in play is unknown (some predate this game version: one carries a mount this build does not have).

### A6. Airbases and AI (tests 22-25; `block07_runs`, `block08_airbases`, `block09_game_code`)
- [x] Native airbase names (8 Heartland, 9 Ignus); an `airbases` entry with `IsOverride`, `faction`, `UniqueName` gives an airbase to a faction; a faction with an airbase lets the player buy and spawn (one run).
- [x] Only five ship types register as airbases.
- [x] AI aircraft with no target and nowhere to land eject (fixed-wing about 18-21 s); the code-based explanation (counter, landing state, no airbase) is in `candidates/game-code-behaviours.md`. An active Reach Waypoints objective stops it for armed Fighter1 (test 25) and its completion restarts it (17 s).
- [x] Which aircraft types came to rest at a native airbase and beside which ships (`registries/ai-ship-landings.json`), with the caveats: empty loadouts only, helicopter within 150 m.
- [x] Units named in a `SpawnUnit` outcome appear when it fires, not at the start; a `DestroyUnits` objective fired its outcome when the target unit stopped existing (`test_03/RESULTS.md`, `block07_runs/RESULTS.md` test 25). The rule for when ReachWaypoints completes (player inside the range, moving away unless `completeOnEnterRange`) is read from the code and listed in `candidates/game-code-behaviours.md`. Unarmed AI aircraft ejected even with the objective active (25a).

### A7. Product and tooling
- [x] Schema (root, settings, environment, faction, units, objectives and outcomes as the editor writes them), registries, rules, validator, grid and terrain helpers, replay and log tools, game-data extraction, decompile helper, mission survey tool.
- [x] Regression suite with boundary and mutation testing; Workshop-mission regression (zero schema errors on the editor-written missions when installed); independent audits (`block10_review/`).

## B. Partly verified, or shapes known but behaviour unknown
- [~] Required fields: `holdPosition` and `skill` are written for every vehicle and ship, `waypoints` is an empty list for units without orders (one editor-written mission omits it); capture fields on aircraft, ships and containers are always written but omission was not tried; `savedLoadout` presence for untouched aircraft unknown.
- [~] Neutral units and airbases: the editor writes `Neutral`, `None` or `""`; how each behaves in play is untested.
- [~] Author-made airbases (`IsOverride` false with runways or vertical landing points): common in editor-written missions and counted by the rules as a place to land; never run here.
- [~] Objectives and outcomes: field sets for 8 objective and 9 outcome types are in the schema from editor-written missions; only `None` (Mission Start), `ReachWaypoints`, `DestroyUnits`, `StartObjective` and `SpawnUnit` were run; the early test_01-05 replays (ShowMessage, DialogueBox, WaitSeconds, DestroyUnits, SpawnUnit) are unread except test_03's spawn time.
- [~] Replay evidence that ended before the outcome (aircraft still flying) is listed in `block07_runs/RESULTS.md`; no conclusion rests on it.

- [ ] Unknown, not yet listed elsewhere: a player buying and spawning at a ship, or at an air-spawn airbase (author-made, no runways) or any native airbase but Maris; whether an outcome fires more than once when several objectives list it; whether missions of JsonVersion 2, 4 and 5 (16 editor-written files exist) load in this build; what the game does with unknown fields; a ground start at an airbase; whether `SpawnUnit` works for vehicles and ships (only aircraft were seen).

## C. Not started (ranked by value for generating working missions)
1. [ ] Objective and outcome behaviour: effects, chaining, `SpawnUnit` details, `CompleteOtherObjective`, `SpotUnit`, `CaptureAirbase`, `CrashAircraft`, `SuccessfulSortie`, `ReachUnits`, `Modify*` outcomes.
2. [ ] AI landing with armed aircraft and tail hooks (carriers), long recordings (350 s or more) at Maris and beside a carrier.
3. [ ] Unit orders: `waypoints` and `holdPosition` for vehicles and ships (shape known, effect not), AI aircraft orders.
4. [ ] Custom airbases: runways, vertical landing points, service points, capture, `Capturable`, `Disabled`.
5. [ ] Road networks and sea lanes (`missionRoads`, `missionSeaLanes`; shape known).
6. [ ] Weapon restrictions in play (key or asset name).
7. [ ] Missiles, pilots, unit inventories and cargo, `factoryOptions`, building `Airbase` link, `indestructible`.
8. [ ] Faction economy and AI limits in play; environment effects; tags; camera; wrecks; liveries; respawn and multiplayer.
9. [ ] Ignus: ownership of airbases at start, ship placement, sea-lane use.
10. [ ] A catalog of verified mission patterns (escort, SEAD, convoy, defence).

## D. Next steps, in order (details in `test_cases/block10_review/VERIFICATION_PLAN.md`)
1. [ ] **Batch A, loadouts in play (V1, V2):** editor look at models, three spawn-screen checks, restriction by key versus asset name.
2. [ ] **V3, load aborts:** duplicate names, dangling outcome, unknown Type, missing Mission Start, wrong-category key, supply of a ship, a UTF-16 file. Each takes about 25 s.
3. [ ] **V4, disabled airbase; V6, high placement and parachutes; V5, keep-alive limits (optional).**
4. [ ] **V7/V8, editor saves:** one save with an aircraft, a vehicle and a ship never opened in a panel; one with a neutral overridden airbase.
5. [ ] **Armed AI landing run (new):** Multirole1 and the trainer with tail hooks, armed Fighter1, beside a FleetCarrier1 and at Maris, 350 s or more.
6. [ ] **Batch B, objectives and outcomes:** catalog mission with marker spawns; load test first, then behaviour.
7. [ ] Later blocks from section C.
   Tool work that Batch A and B need first (from the tools review, `test_cases/block10_review/review_8_tools_after.md`): a batch generator on `mission_builder` that validates each mission against its expected finding, writes manifests with positions and a play sheet; loadout builders made from `registries/aircraft-hardpoints.json` (full list, wrong station, short list, exclusive pair); builders for the objective and outcome types that have none; a build stamp and check mode for `extract_game_data.py` and `build_example.py`.
8. [ ] Maintenance: after each game update re-run `python tools/test_validator.py` (it validates the Workshop missions written by people), `tools/survey_missions.py` and `tools/decompile_game.py`; keep logs and replays (`tools/evidence.py`).
