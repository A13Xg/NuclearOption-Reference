---
name: nuclear-option-missions
description: Create, modify, check and bulk-generate Nuclear Option (minimum game 0.34.1; JsonVersion 6 only) custom missions with the framework in this repository. Use when asked to make, change, fix, validate or generate a Nuclear Option mission, scenario, campaign phase, or mission JSON.
---

# Nuclear Option missions: how to work with this framework

Everything is run from the repository root. No other setup than `pip install -r requirements.txt`. The game need not be installed to build and check a mission; it is needed to play one.

## The rule that matters most
**Only use mechanics that have a fact behind them.** `python tools/nom.py show <component>` prints each component's `status`: `verified` (the behaviour it describes was seen in the game; anything it names under pitfalls or unknowns was not run) or `not tested` (never seen; the compiler warns). Prefer verified and read the pitfalls. If the task needs a `not tested` mechanic or an unknown, say so to the user and keep it small, because nothing has shown it works the way its name suggests. Never invent a field, key or behaviour: look it up (`nom.py show`, `search`, `unit`, `mount`, `airbase`, `where`).

## Optional read-only built-in map context

For placement research, `python tools/nom.py near X Z --map Terrain1 --radius 5000` (or `--json`) lists the **built-in buildings** near a point (control towers, shelters, bunkers, helipads; 121 on Heartland, 106 on Ignus), read from the game's scene data with the game's own names (`<MAP_UNIT>++type_N`). They are not mission objects: **never write them into a mission's `buildings`**, and do not assume an objective can name one (`unk.builtin-references`) or who owns one. A candidate (read from the game's files, not seen in play); `candidates/builtins/README.md` has the details.

## The workflow
1. **Understand the request** and name the pieces: map (Terrain1 = Heartland, Terrain_naval = Ignus), factions (the player's side), units, airbases, and what happens when (timers, kills, captures, the player reaching a point, messages, spawns, an end).
2. **Look up the vocabulary** you will use: `nom.py list components`, `nom.py show unit.aircraft`, `nom.py show trigger.destroyed`, `nom.py list patterns`, `nom.py new assault_phases` (a complete multi-phase spec to adapt). Look up keys with `nom.py unit <KEY>`, `nom.py mount <KEY>`, `nom.py airbase "<NAME>"`, and positions with `nom.py where <x> <z>`.
3. **Write a spec** (JSON; a pattern is the easiest start): `map`, `player`, `airbases`, `units` (units and groups), `events`. Positions can be `{x, z}`, a grid reference such as `"Hj80"`, relative to a unit or airbase (`{airbase, range, bearing}`) or `{auto: "land"|"water", near: {x, z}}` so that the compiler picks a safe site. Every parameter of every block is listed by `nom.py show <component id>`.
4. **Compile and read everything it says:** `python tools/nom.py compile spec.json -o out/mission.json`. A spec error lists every problem with the fix. Warnings name the not-tested mechanics in use. Graph problems (an event nothing starts, a unit that is held back but never spawned) stop the write.
5. **Check:** `python tools/nom.py check out/mission.json` (schema, rules, references, graph). `python tools/nom.py graph out/mission.json` shows the timeline: what starts when, what spawns when. Fix the spec, not the output.
6. **Install** only when the user wants to play: `python tools/nom.py compile spec.json --install <name>` writes `out/<name>/` and, if the game's data folder exists, the Missions folder. It will not overwrite a mission it did not generate.
7. **Hand over** with the report: what the mission does phase by phase (from `graph`), which parts are not tested, and what the user should watch for. Do not claim it works in the game until it has been played.

To change an existing mission (any file, including one the Mission Editor saved) use `nom.py ops` instead of editing JSON by hand: `rename` (updates every reference), `remove` (refuses while referenced, `--cascade` drops the names), `clone`, `move`, `height`, `heading`, `faction`, `loadout`, `field`, `translate`. Each prints the findings that are new compared with the file as loaded and refuses to write a change that leaves the mission invalid (`--force` overrides); write with `-o` or `--inplace`. For bulk variants of a spec: `nom.py sweep spec.json --vary "units.2.heading=0;90;180" -o out/sweep` (values separated by `;`; `units.2` is the third entry of the spec's units list).

From Python: `from nomlib.compile import compile_spec`, `from nomlib.ops import Mission`, `from nomlib.graph import analyze`, `import validate_mission` with `tools/` on `sys.path`; low-level builders are in `tools/mission_builder.py`.

## Hard requirements the compiler and validator enforce (know why)
- **Mission Start** must exist and every list name must be unique inside its list, or the mission does not run. Every name an objective lists as an outcome must exist, or the game refuses the mission.
- **AI aircraft need somewhere to land** owned by their faction (a native airbase given to them with an `airbases` entry, an author-made runway of 1,600 m or more for Fighter1 and Multirole1 (600 m was enough for CAS1), or a carrier-class ship) or they eject within about 20 s (one run saw an airbase of the other faction circled instead). Multirole1 and the trainer land on a carrier only with their tail hook mounted (`loadout: "hook"` or `"armed_hook"`); Fighter1 does not.
- **Short strips**: K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation take slow and small aircraft only. Fighter1, Multirole1, Darkreach and FastBomber1 were destroyed about 19 s after the start whenever one of them was the faction's only airbase (the validator reports it as an error; give the faction Maris Airport or another airbase, an author-made runway of 1,600 m or more or a carrier).
- **Funds** (`GiveScore` funds, balances) are in millions: 5000 shows as $5.0b.
- **Ground vehicles** go on land (heightmap above 15 m, 3 m above it) on flat ground (use `at: {auto: "land", near: {...}}`; two tanks on 37-43 m of relief fell or never moved); **ships** in open water at least 100 m from land; never a ship key in `vehicles`.
- **Waypoints** need a non-empty label (the compiler writes `Unit Spawn`) and `hold: false` to move. A vehicle with `hold: false` and no route stays put.
- **Units an event spawns** are absent from the start; a `destroyed` trigger on such a unit waits until the unit has existed and stops existing (it does not complete early).
- **An active `reached` (ReachWaypoints), `destroyed`, `captured` or `near_units` objective** for a faction kept its armed Fighter1 airborne instead of ejecting (one run each, 60 s or more).
- **`reached`, `near_units`, `dialogue`, `crash`, `spot` and `sortie` need a player aircraft of the event's faction** (or an airbase of it to spawn at); a mission with none gives the player nothing to fly. A headless run's unattended player aircraft completed `reached` by flying through the waypoint; `spot` and `sortie` were completed only in played sessions, and `dialogue` needs a click: headless is not tested for them.
- **`end`**: `result` is what the player sees. For an event `for` the other faction the compiler writes the opposite type, because the game reads the end from the event faction's side (run both ways).
- **Time**: the replay clock reads about 1 s + 2% more than the timers (a 60 s timer reads 62.2 s).
- **Loadouts**: use the presets (`armed`, `empty`, `hook`, `armed_hook`) or a full list with one key per station; a short list is padded with the aircraft's default loadout and a key on a station that does not list it is mounted anyway.

## Not known: do not depend on these (`nom.py list unknowns`, `nom.py show unknown:ID`)
Each of these is open in `library/unknowns.json` and in `ROADMAP.md` section 2, with how to settle it. Everything else in this file was seen.
- **Objectives and outcomes:** `unk.spot` (how close SpotUnit needs the player), `unk.builtin-references` (naming a built-in building), `unk.destroy-target-kinds` (DestroyUnits on aircraft, ships, buildings), `unk.hidden-objectives` (hidden, never-started DestroyUnits objectives), `unk.friendly-loss` (DestroyUnits on the player's own unit), `unk.capture-orders`, `unk.reachunits-range`, `unk.player-triggers-headless`, `unk.effects` (ModifyFaction), `unk.givescore-faction`, `unk.sortie-bonus`, `unk.double-spawn`, `unk.spawn-ships`.
- **AI aircraft and airbases:** `unk.relaunch-enemy`, `unk.carrier-air-defence`, `unk.opposing-airbase`, `unk.committed-landing`, `unk.strip-armed-types`, `unk.airbase-types-other`, `unk.runway-length`, `unk.ground-start`, `unk.vtol-service`, `unk.spawn-points`, `unk.neutral-units`, `unk.ignus-airbase-owner`.
- **Units and fields:** `unk.ai-skill` (skill, bravery, skill multipliers), `unk.player-aircraft-types` (air starts of other player types), `unk.omitted-defaults`, `unk.duplicate-names`, `unk.short-loadout-default`, `unk.container-height`, `unk.hold-false-drive`, `unk.roads`.
- **Settings and economy:** `unk.economy`, `unk.restrictions-purchase`, `unk.environment`, `unk.timefactor-10x`, `unk.misc-lists`.
- **Running:** `unk.headless-primeva`.

If a request needs one of these, build a small test mission and run it: with nobody at the game when the player aircraft can just fly straight (`python tools/session.py run sessionN --headless`, game closed, Steam running; hands off the keyboard), or by the user in play when it needs the screen or the controls (`python tools/session.py run sessionN`, then `python tools/session.py read sessionN`), then record what happened as a fact.

## Adding knowledge
A new observed behaviour becomes: a fact in `library/facts.json` (with the evidence file), a rule in `rules.json` if the mission can be checked for it, an update to the component or card (`library/components/`, `library/overlay.json`, then `python tools/nomlib/cards.py`), and a test. Run `python tools/test_framework.py`, `python tools/test_validator.py` and `python tools/test_tools.py`; all must pass. `ONBOARDING.md` explains the project, `library/DESIGN.md` the architecture, `ROADMAP.md` what is verified and what is next.

## Finding anything else
`python tools/nom.py index TEXT` searches the index of the whole repository (documents, tools, data files, rules, facts, unknowns, components, cards, evidence); `INDEX.md` is the same, readable.

## Commands at a glance
`nom.py list|show|search|unit|mount|airbase|where` look things up. `compile|sweep|new` build. `check|graph` verify. `ops` edit. `python tools/validate_mission.py FILE --explain RULE` explains a rule. `python tools/session.py run sessionN --headless` runs a small test session end to end; `python tools/session.py read sessionN` reads a played one.
