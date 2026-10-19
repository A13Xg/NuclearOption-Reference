# Nuclear Option missions: reference

The hard requirements, pitfalls, unknowns and spec details behind `SKILL.md`. Read the sections a mission touches before writing its spec.

## Spec details
- **Units** are `{"kind", "id", "type", "faction", "at", ...}`. Groups (`cluster`, `convoy`, `formation`, `fleet`) take a `count` and name their members `ID_1` ... `ID_N`; `missionEngine.py show NAME` lists them. Wherever an event lists units (`destroyed`, `spawn`, `remove`, `reveal`, `spot`, `near_units`), a group id stands for all its members.
- **Events** are `{"id", "when": {trigger}, "do": [actions]}` plus optional `after` (start when that event completes), `dormant` (wait for an explicit `start` action), `hidden` (off the player's objective list; not tested once started), `for` (the faction the objective is for; default the player's).
- **Positions** (`at`, and every route point):
  - `{x, z}` in metres, or a grid reference such as `"Hj80"`;
  - `{unit: id, range, bearing}`, for example an escort 2 km off the player's right wing: `{unit: "Player", range: 2000, bearing: 90}`;
  - `{airbase: name, range, bearing}`;
  - `{auto: "land"|"water", near: {...}}`: the compiler picks a flat-land or open-water site. Options: `radius` (search distance, default 15000), `max_move` (refuse a site further than this from `near`), `spacing` (between auto sites, default 600), `airbase_clear` (distance from airbases other than the one named in `near`, default 1000), `relief` (allowed relief within 60 m, default 6; raise it for stationary units on high ground), `prefer: "high"|"low"`, `index` (the n-th site). A `cluster` placed with `auto` gets a site where every member stands on land. A move over 1 km is a warning: check it in the placement table.
- **Maps:** Heartland (`Terrain1`) has terrain within about ±41 km of the centre, one landmass around an inland sea; Ignus Archipelago (`Terrain_naval`) about ±82 km, almost all water with 19 islands. `catalogUse.py where X Z` says what is at a point.
- **Intent** (`"intent": {...}` in the spec): what the request asked for, compared with the built mission on every build. Keys: `map`, `player` (`faction`, `aircraft` (any of a list), `air_start`), `units` (per faction or side: `total`, a list name such as `vehicles`, `types: {KEY: n}`), `triggers` and `actions` (by game type, such as `DestroyUnits`, `SpawnUnit`, or by spec name, such as `destroyed`), `ends` (`["Victory", "Defeat"]`), `time_s` (the latest time the mission is certain to end), `visible` (objectives the player sees), `playable: true` (no feasibility or threat finding), `relies_on` (the only unknowns allowed), `waive: {"ITEM": "reason"}`. A number means exactly; `{"min", "max"}` a range.
- **PowerShell** mangles JSON in arguments: write a file and pass it (`--spec FILE`, `@file`), or pipe it in and pass `-`.

## Hard requirements the compiler and validator enforce (know why)
- **Mission Start** must exist and every list name must be unique inside its list, or the mission does not run. Every name an objective lists as an outcome must exist, or the game refuses the mission.
- **AI aircraft need somewhere to land** owned by their faction (a native airbase given to them with an `airbases` entry, an author-made runway of 1,600 m or more for Fighter1 and Multirole1 (600 m was enough for CAS1), or a carrier-class ship) or they eject within about 20 s (one run saw an airbase of the other faction circled instead). Multirole1 and the trainer land on a carrier only with their tail hook mounted (`loadout: "hook"` or `"armed_hook"`); Fighter1 does not.
- **AI aircraft cannot be given orders.** The format has no waypoint for aircraft: with no target an AI aircraft heads for an airbase of its faction and lands. Escorts, decoys, CAP and tanker tracks cannot be scripted (see Substitutes).
- **Short strips**: K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation take slow and small aircraft only. Fighter1, Multirole1, Darkreach and FastBomber1 were destroyed about 19 s after the start whenever one of them was the faction's only airbase (the validator reports it as an error; give the faction Maris Airport or another airbase, an author-made runway of 1,600 m or more or a carrier).
- **Funds** (`GiveScore` funds, balances) are in millions: 5000 shows as $5.0b.
- **Ground vehicles** go on land (heightmap above 15 m, 3 m above it) on flat ground (use `auto: "land"`; two tanks on 37-43 m of relief fell or never moved); **ships** in open water at least 100 m from land; never a ship key in `vehicles`. **Buildings and containers** over water are refused.
- **Waypoints** need a non-empty label (the compiler writes `Unit Spawn`) and `hold: false` to move. A vehicle with `hold: false` and no route may stay put or may advance on the enemy on its own: in the game's mission Altercation every such vehicle drove 3.5-12 km towards the enemy (unk.hold-false-drive). Keep `hold: true` (the default) for anything that must stay where it is. A route leg steeper than 40 % over 100 m is a warning.
- **Units an event spawns** are absent from the start; a `destroyed` trigger on such a unit waits until the unit has existed and stops existing (it does not complete early).
- **An active `reached` (ReachWaypoints), `destroyed`, `captured` or `near_units` objective** for a faction kept its armed Fighter1 airborne instead of ejecting (one run each, 60 s or more).
- **`reached`, `near_units`, `dialogue`, `crash`, `spot` and `sortie` need a player aircraft of the event's faction** (or an airbase of it to spawn at). `dialogue` needs a click from the player, and `spot` and `sortie` need the player to fly.
- **Event ids are the objectives' display names** (the compiler copies the id into `UniqueName` and `DisplayName`): write them as short player-facing titles such as `Destroy the radar truck`. Keep a `dialogue` box to a few sentences and use `message` for system updates.
- **Branch and recovery**: when a result picks the next mission variant, announce it from the result event (`message` and a `dialogue` event `after` it, naming the exact variant), `stop` the competing branches and the combat deadline, and end the mission from a `sortie` event started by that result, with its own recovery deadline. Landing alone does not complete a `sortie`: the player must stop and leave the aircraft.
- **`end`**: `result` is what the player sees. For an event `for` the other faction the compiler writes the opposite type, because the game reads the end from the event faction's side (run both ways).
- **Time**: a replay's clock reads about 1 s + 2% more than the mission's timers (a 60 s timer reads 62.2 s).
- **Loadouts**: use the presets (`armed`, `empty`, `hook`, `armed_hook`) or a full list with one key per station; a short list is padded with the aircraft's default loadout and a key on a station that does not list it is mounted anyway. Check the rounds against the targets: the feasibility check counts guided rounds per required target.
- **Playable**: verification fails a mission with no units, nobody to fly or no `EndGame`; a sandbox accepts that with `--waive no-units|nobody-to-fly|never-ends`.

## Substitutes for what the game lacks
The game has no scripted aircraft orders, submarines, infantry or tankers. What has been used instead (say so to the user):
- **Rescue or pickup:** a small, low `reached` point (it is completed by a low fly-by; follow it with a `sortie` event if the player must land), with a vehicle as the person to pick up.
- **Pilot, beacon, infantry:** a vehicle stand-in (a light truck). Keep it out of reach of enemy routes; the threat check reports it.
- **Jeep:** the LCV trucks, such as the LCV45 recon truck (`catalogUse.py find lcv`).
- **Cruise-missile or submarine strike:** a ship that carries cruise missiles (Destroyer1; firing them was not tested), or a timed `remove` of the target with a `message`.
- **Aerial tanker or fuel pressure:** aircraft `fuel` below 1 and an airbase or carrier of the player's faction to land and refuel at.
- **Decoys, SEAD, escort, CAP:** not scriptable; AI aircraft fly to targets of their own choosing and then home.
- **A SAM threat:** the Boltstrike (`RadarSAM1`) fires (first launch at its 15 km maximum range); StratoLance launchers placed by a mission did not fire in two runs (`unk.sam-network`).
- **Rain, night:** `settings.environment` (`catalogUse.py use settings`).

## Not known: do not depend on these (`catalogUse.py list unknowns`, `catalogUse.py use unknown:ID`)
Each of these is open in `library/unknowns.json`, with how to settle it. `build` lists those a mission touches under RELIES ON.
- **Objectives and outcomes:** `unk.spot` (how close SpotUnit needs the player), `unk.destroy-target-kinds` (DestroyUnits on a landed and removed AI aircraft), `unk.builtin-references` (naming built-in buildings), `unk.hidden-objectives` (hidden, never-started DestroyUnits objectives), `unk.capture-orders`, `unk.reachunits-range`, `unk.player-triggers-headless`, `unk.effects` (ModifyFaction), `unk.givescore-faction`, `unk.sortie-bonus`, `unk.double-spawn`, `unk.spawn-ships`.
- **AI aircraft and airbases:** `unk.relaunch-enemy`, `unk.carrier-air-defence`, `unk.opposing-airbase`, `unk.committed-landing`, `unk.strip-armed-types`, `unk.airbase-types-other`, `unk.runway-length`, `unk.ground-start`, `unk.vtol-service`, `unk.spawn-points`, `unk.neutral-units`, `unk.ignus-airbase-owner`.
- **Units and fields:** `unk.ai-skill` (skill, bravery, skill multipliers), `unk.player-aircraft-types` (air starts of other player types), `unk.omitted-defaults`, `unk.short-loadout-default`, `unk.container-height`, `unk.hold-false-drive`, `unk.roads`.
- **Combat:** `unk.weapon-vs-armour` (hits needed per armour tier), `unk.sam-network` (what a SAM site needs to fire).
- **Settings and economy:** `unk.economy`, `unk.restrictions-purchase`, `unk.environment`, `unk.timefactor-10x`, `unk.misc-lists`.

## Changing an existing mission
For a finished mission file, including one the Mission Editor saved, use `missionEngine.py ops FILE OP ARGS` instead of editing JSON by hand: `rename` (updates every reference), `remove` (refuses while referenced; `--cascade` drops the names), `clone`, `move`, `height`, `heading`, `faction`, `loadout`, `field`, `translate`, `list`, `get`, `refs`. It reports the findings the change introduces and refuses to write a change that leaves the mission invalid (`--force` overrides); write with `-o FILE` or `--inplace`. An edit of the built file is lost on the next `build`. For variants: `missionEngine.py sweep NAME --vary "units.0.heading=0;90;180"` builds and verifies one mission per value. Step-by-step spec edits: `new NAME [--pattern P]`, `set NAME PATH JSON`, `add NAME units|events|airbases JSON [--replace]`, `remove NAME SECTION ID`.

## Where things are
`catalog/catalog.json` units, weapons, airbases | `library/components/` the spec vocabulary | `library/patterns/` starting specs | `library/facts.json` what was seen | `library/unknowns.json` what was not | `rules.json` the checks | `schema/` the file shape | `world/` maps and terrain | `registries/` native airbases and AI landing observations | `eval/cases/` evaluation requests | `ONBOARDING.md` how it fits together.
From Python, with `tools/` on `sys.path`: `from nomlib.compile import compile_spec` (spec to mission), `from verification import verify` (mission to report), `from nomlib.ops import Mission` (edit), `from nomlib.intent import compare` (mission against an intent).
