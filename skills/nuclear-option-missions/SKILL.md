---
name: nuclear-option-missions
description: Build, edit and check Nuclear Option custom missions (game 0.34.1 or later; JsonVersion 6) from a request in plain words. Use when asked to make, change, fix, validate or generate a Nuclear Option mission, scenario, or mission JSON.
---

# Building Nuclear Option missions

Three tools, run from the repository root (`pip install -r requirements.txt` once). The game need not be installed to build and check a mission; it is needed to play one.

| Tool | Job |
|---|---|
| `python tools/catalogUse.py` | Look anything up and learn how to use it: units, weapons, airbases, triggers, actions, rules, facts, patterns |
| `python tools/missionEngine.py` | Build a named mission step by step, build it into a mission file, install it, edit finished missions |
| `python tools/verification.py` | Check a mission: PASS or FAIL, the findings, and metrics (units per side, triggers, timeline, how it ends) |

## The rule that matters most
**Only use mechanics that have a fact behind them.** `catalogUse.py use <component>` prints each component's status: `verified` (the behaviour was seen in the game) or `not tested` (never seen; the compiler warns). Prefer verified and read the pitfalls it prints. If the task needs a `not tested` mechanic or something listed under "Not known" below, say so to the user and keep it small. **Never invent a field, key or behaviour:** the game silently ignores fields it does not know, so a misspelt field does nothing and "it loaded" proves nothing. Look every key up.

## The workflow
1. **Understand the request.** Name the pieces: the map (`Terrain1` = Heartland, `Terrain_naval` = Ignus Archipelago), the player's side and aircraft, the enemy, airbases, and what happens when (timers, kills, captures, the player reaching a point, messages, spawns, an end). If a missing detail changes the mission a lot, ask once; otherwise choose a sensible default and say so in the handover. The player is usually Boscali (BLUFOR) against Primeva (OPFOR).
2. **Learn the vocabulary.** `catalogUse.py guide` prints every unit kind, trigger and action with a working example. `catalogUse.py list patterns` shows complete starting specs (`single_tank`, `timed_waves`, `assault_phases`, `airbase_defense`, `naval_transit`, `carrier_landing_group`, `branch_recover`); `missionEngine.py new NAME --pattern P` starts from one.
3. **Find the units.** Search by plain word: `catalogUse.py find fighter`, `find truck`, `find helicopter`, `find anti-radiation --kind mount`, `find air-to-air long-range`. Filter on any property: `--type Tank`, `--spec ARH`, `--category "A2G Missile"`, `--where "cost_musd<10" --where armor_tier>=6`; `list types|specs|categories|tags` show the values. Then `catalogUse.py use KEY` (a key, a display name or a unique part of it) prints the facts (cost, armor, sight, weapons, ranges, stations, rank) and **the exact `missionEngine.py add` command** for it, with a position that works. `use` also explains components (`trigger.destroyed`), entity cards, rules, facts and unknowns. `catalogUse.py where X Z` gives the grid reference, ground height and whether a spot is land or water; `catalogUse.py can "Maris Airport" Fighter1` what an aircraft can do at an airbase. Values ending `-UNV` are not supported by the game's files; `UNK` means no data.
4. **Build the mission.** Write the whole spec in one file (`work-spec.json`: `{"map", "description", "settings", "player", "airbases", "units", "events"}`; `missionEngine.py show NAME --spec` of a pattern is a model) and build it: `missionEngine.py build NAME --spec work-spec.json` (or `new NAME --spec FILE` to check it without building). Every problem is listed at once; edit the file and build again. This avoids shell quoting entirely. For small fixes the step-by-step commands remain:
   - `missionEngine.py new NAME [--map Terrain_naval] [--faction Boscali] [--description "..."] [--pattern P]`
   - `missionEngine.py set NAME player '{...}'` (also `settings`, `description`, any path in the spec)
   - `missionEngine.py add NAME units|events|airbases '<JSON object or list>'` (`--replace` overwrites an id)
   - `missionEngine.py remove NAME units|events|airbases ID`; `missionEngine.py show NAME` lists what it holds.

   After every change the engine says whether the spec builds yet and lists what is missing, so fix problems as they appear. Units are `{"kind", "id", "type", "faction", "at", ...}`; events are `{"id", "when": {trigger}, "do": [actions]}` plus optional `after`, `dormant`, `hidden` (keeps a bookkeeping event off the player's objective list; not tested once started), `for`. Wherever an event lists units (`destroyed`, `spawn`, `remove`, `reveal`, `spot`, `near_units`), a group id stands for all its members (`Fordow` = `Fordow_1` ... `Fordow_N`). Positions: `{x, z}`, a grid reference `"Hj80"`, `{unit: id, range, bearing}` (for example an escort 2 km off the player's wing: `{unit: "Player", range: 2000, bearing: 90}`), `{airbase: name, range, bearing}`, or `{auto: "land"|"water", near: {x, z}}` so the compiler picks a safe site. `auto` also takes `radius` (search distance, default 15000), `max_move` (refuse a site further than this from `near`), `spacing` (between auto sites, default 600), `airbase_clear` (distance from other airbases, default 1000), `relief` (allowed relief in m, default 6; raise it for stationary units on high ground) and `prefer: "high"|"low"`. A `cluster` placed with `auto` gets a site where every member stands on land. PowerShell mangles JSON quotes: put the JSON in a file and pass `@file`, or pipe it in and pass `-`.
5. **Build and verify.** `missionEngine.py build NAME` compiles the spec to `work/NAME/NAME.json` and runs the verification. Read all of it. **FAIL means do not hand it over**: the game would refuse or break the mission. Fix the spec (never the output) and build again. Read the warnings and the metrics against the request: are the sides, counts, timeline and ending what was asked? After the report, `RELIES ON` lists every untested mechanic and unknown the mission depends on (tell the user, or test them in a short mission first), and `PLACEMENT` lists where each unit ended up (grid, ground height, relief, the objectives naming it): check it against the places the user described; a warning says when `auto` moved something more than 1 km. `verification.py NAME --timeline` prints the event timeline; `verification.py --explain RULE` explains a rule.
6. **Install** only when the user wants to play: `missionEngine.py install NAME [--as GAMENAME]` (alias `export`) copies it to the game's Missions folder and to `exportedMissions/NAME/` in the repository; `--export game` or `--export local` picks one. When the game's folder is not found it says so and writes `exportedMissions/NAME/` only: tell the user to copy that folder into the game's Missions folder. It will not overwrite a mission it did not generate, and it refuses a mission that fails verification.
7. **Hand over.** Say what the mission does phase by phase (from the timeline), the unit counts per side, which mechanics are `not tested`, and what to watch for when playing. Do not claim it works in the game until it has been played.

## Keep the session log
Each working session is a **run**, logged in `logs/<mission>/<run>/` (git-ignored, kept across runs, never overwritten; `logs/<mission>/index.md` lists the runs). A local export copies the mission's logs to `exportedMissions/NAME/logs/`, never to the game's folder. The tools record every command they run (`tool_calls.md`); you record the conversation (`conversation.md`):
- Start each new request with `missionEngine.py log start "short title"`, then log the user's message verbatim: `log user @request.txt` (or `-` and pipe it in). A run begun before `new` moves under the first mission a command names.
- `log agent "..."` for what you tell the user (your plan, decisions, compromises); `log question` and `log answer` for a question and its reply; another `log user` for later instructions; `log final @handover.md` for your final message.
- **Always add `--why "short reason"` to every tool command** (one line, a few words). It is recorded with the call and not passed to the tool; a call without one is logged as "why: (not given)".
- If another session may be working in the same repository, add `--run NAME` to every command (or set `NO_RUN=NAME`) so your entries stay in your own run.
- An export copies the logs, which hold the user's own words; when the user means to share the folder, export with `--logs none` (or `--logs latest` for the last run only). `missionEngine.py logs NAME` lists the runs.

Log only what you say to the user, never your internal reasoning, and reuse the text you send anyway rather than writing it twice.

## Changing an existing mission
For a finished mission file, including one the Mission Editor saved, use `missionEngine.py ops FILE OP ARGS` instead of editing JSON by hand: `rename` (updates every reference), `remove` (refuses while referenced; `--cascade` drops the names), `clone`, `move`, `height`, `heading`, `faction`, `loadout`, `field`, `translate`, `list`, `get`, `refs`. It reports the findings the change introduces and refuses to write a change that leaves the mission invalid (`--force` overrides); write with `-o FILE` or `--inplace`. A mission you are building is better changed in its spec (`set`, `add --replace`, `remove`) and rebuilt. For variants: `missionEngine.py sweep NAME --vary "units.0.heading=0;90;180"` builds and verifies one mission per value.

## Worked example
```
python tools/catalogUse.py find "sam truck"            # Truck2-RSAM; `use Truck2-RSAM` prints its add command
python tools/missionEngine.py new sam_strike --description "Destroy the SAM truck before the clock runs out"
python tools/missionEngine.py set sam_strike player '{"faction":"Boscali","aircraft":{"type":"Fighter1","at":{"x":-20000,"z":0},"alt":9000,"heading":90,"speed":150}}'
python tools/missionEngine.py add sam_strike airbases '{"name":"Maris Airport","owner":"Boscali"}'
python tools/missionEngine.py add sam_strike units '{"kind":"vehicle","id":"SAM Truck","type":"Truck2-RSAM","faction":"Primeva","at":{"auto":"land","near":{"x":-30000,"z":25000}},"heading":90}'
python tools/missionEngine.py add sam_strike events '[{"id":"Destroy the SAM truck","when":{"destroyed":["SAM Truck"]},"do":[{"message":"SAM destroyed"},{"end":{"result":"Victory"}}]},{"id":"Out of time","when":{"seconds":600},"do":[{"end":{"result":"Defeat"}}]}]'
python tools/missionEngine.py build sam_strike         # VERIFICATION: PASS; 1 BLUFOR, 1 OPFOR; ends Victory or Defeat
python tools/missionEngine.py install sam_strike
```

## Reading a verification report
`PASS` or `FAIL` first. Checks: **schema** (the file shape), **rules** (errors are things the game refused or broke; warnings are editor constraints or precautions), **references** (a name that points at nothing), **graph** (an event nothing starts, a unit spawned by nothing, an end that can never happen). Metrics: units by kind and type; BLUFOR (Boscali), OPFOR (Primeva) and Neutral counts; the player; airbases by owner; triggers and outcomes by type; waypoints; how the mission ends and what the player sees; the timeline with the earliest and latest time each event can fire (`?` = it waits for a player or an event). **playable** fails a mission with no units, nobody to fly (no player aircraft and no faction airbase) or no `EndGame`; when that is intended (a sandbox), accept it with `--waive no-units|nobody-to-fly|never-ends` on `build`, `install` and `verification.py`.

## Hard requirements the compiler and validator enforce (know why)
- **Mission Start** must exist and every list name must be unique inside its list, or the mission does not run. Every name an objective lists as an outcome must exist, or the game refuses the mission.
- **AI aircraft need somewhere to land** owned by their faction (a native airbase given to them with an `airbases` entry, an author-made runway of 1,600 m or more for Fighter1 and Multirole1 (600 m was enough for CAS1), or a carrier-class ship) or they eject within about 20 s (one run saw an airbase of the other faction circled instead). Multirole1 and the trainer land on a carrier only with their tail hook mounted (`loadout: "hook"` or `"armed_hook"`); Fighter1 does not.
- **Short strips**: K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation take slow and small aircraft only. Fighter1, Multirole1, Darkreach and FastBomber1 were destroyed about 19 s after the start whenever one of them was the faction's only airbase (the validator reports it as an error; give the faction Maris Airport or another airbase, an author-made runway of 1,600 m or more or a carrier).
- **Funds** (`GiveScore` funds, balances) are in millions: 5000 shows as $5.0b.
- **Ground vehicles** go on land (heightmap above 15 m, 3 m above it) on flat ground (use `at: {auto: "land", near: {...}}`; two tanks on 37-43 m of relief fell or never moved); **ships** in open water at least 100 m from land; never a ship key in `vehicles`.
- **Waypoints** need a non-empty label (the compiler writes `Unit Spawn`) and `hold: false` to move. A vehicle with `hold: false` and no route stays put.
- **Units an event spawns** are absent from the start; a `destroyed` trigger on such a unit waits until the unit has existed and stops existing (it does not complete early).
- **An active `reached` (ReachWaypoints), `destroyed`, `captured` or `near_units` objective** for a faction kept its armed Fighter1 airborne instead of ejecting (one run each, 60 s or more).
- **`reached`, `near_units`, `dialogue`, `crash`, `spot` and `sortie` need a player aircraft of the event's faction** (or an airbase of it to spawn at); a mission with none gives the player nothing to fly. `dialogue` needs a click from the player, and `spot` and `sortie` need the player to fly.
- **Event ids are the objectives' display names** (the compiler copies the id into `UniqueName` and `DisplayName`): write them as short player-facing titles such as `Destroy the radar truck`. Keep a `dialogue` box to a few sentences and use `message` for system updates.
- **Branch and recovery**: when a result picks the next mission variant, announce it from the result event (`message` and a `dialogue` event `after` it, naming the exact variant), `stop` the competing branches and the combat deadline, and end the mission from a `sortie` event started by that result, with its own recovery deadline. Landing alone does not complete a `sortie`: the player must stop and leave the aircraft.
- **`end`**: `result` is what the player sees. For an event `for` the other faction the compiler writes the opposite type, because the game reads the end from the event faction's side (run both ways).
- **Time**: a replay's clock reads about 1 s + 2% more than the mission's timers (a 60 s timer reads 62.2 s).
- **Loadouts**: use the presets (`armed`, `empty`, `hook`, `armed_hook`) or a full list with one key per station; a short list is padded with the aircraft's default loadout and a key on a station that does not list it is mounted anyway.

## Not known: do not depend on these (`catalogUse.py list unknowns`, `catalogUse.py use unknown:ID`)
Each of these is open in `library/unknowns.json`, with how to settle it. Everything else in this file was seen.
- **Objectives and outcomes:** `unk.spot` (how close SpotUnit needs the player), `unk.destroy-target-kinds` (DestroyUnits on a landed and removed AI aircraft), `unk.builtin-references` (naming built-in buildings), `unk.hidden-objectives` (hidden, never-started DestroyUnits objectives), `unk.capture-orders`, `unk.reachunits-range`, `unk.player-triggers-headless`, `unk.effects` (ModifyFaction), `unk.givescore-faction`, `unk.sortie-bonus`, `unk.double-spawn`, `unk.spawn-ships`.
- **AI aircraft and airbases:** `unk.relaunch-enemy`, `unk.carrier-air-defence`, `unk.opposing-airbase`, `unk.committed-landing`, `unk.strip-armed-types`, `unk.airbase-types-other`, `unk.runway-length`, `unk.ground-start`, `unk.vtol-service`, `unk.spawn-points`, `unk.neutral-units`, `unk.ignus-airbase-owner`.
- **Units and fields:** `unk.ai-skill` (skill, bravery, skill multipliers), `unk.player-aircraft-types` (air starts of other player types), `unk.omitted-defaults`, `unk.short-loadout-default`, `unk.container-height`, `unk.hold-false-drive`, `unk.roads`.
- **Settings and economy:** `unk.economy`, `unk.restrictions-purchase`, `unk.environment`, `unk.timefactor-10x`, `unk.misc-lists`.

If a request needs one of these, say so, keep that part small, install a short test mission and ask the user to play it. Do not report it as working until it has been played.

## Where things are
`catalog/catalog.json` units, weapons, airbases | `library/components/` the spec vocabulary | `library/patterns/` starting specs | `library/facts.json` what was seen | `library/unknowns.json` what was not | `rules.json` the checks | `schema/` the file shape | `world/` maps and terrain | `registries/` native airbases and AI landing observations | `ONBOARDING.md` how it fits together.
From Python, with `tools/` on `sys.path`: `from nomlib.compile import compile_spec` (spec to mission), `from verification import verify` (mission to report), `from nomlib.ops import Mission` (edit).
