<p align="center">
  <img src="docs/banner.png" alt="Nuclear Option Mission Builder: plain words in, a playable mission.json out" width="100%">
</p>

<p align="center">
  <a href="https://github.com/A13Xg/NuclearOption-Reference/actions/workflows/ci.yml"><img src="https://github.com/A13Xg/NuclearOption-Reference/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="VERSION"><img src="https://img.shields.io/badge/dynamic/yaml?url=https%3A%2F%2Fraw.githubusercontent.com%2FA13Xg%2FNuclearOption-Reference%2Fmain%2FVERSION&query=%24&label=version&color=ff7a3c" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-CC%20BY--NC%204.0-lightgrey" alt="Licence: CC BY-NC 4.0"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/mission%20format-JsonVersion%206-2ea44f" alt="Mission format: JsonVersion 6">
  <a href="https://store.steampowered.com/app/2168680/Nuclear_Option/"><img src="https://img.shields.io/badge/game-Nuclear%20Option-1b2838?logo=steam&logoColor=white" alt="Game: Nuclear Option on Steam"></a>
  <img src="https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20any%20LLM-8a63d2" alt="Agent-ready">
  <img src="https://img.shields.io/badge/unofficial-community%20project-555" alt="Unofficial community project">
</p>

# Nuclear Option Mission Builder

Build, check and edit [Nuclear Option](https://store.steampowered.com/app/2168680/Nuclear_Option/) custom missions from a short JSON description, by hand or with an LLM agent. The output is a mission file the game loads (`JsonVersion` 6, game 0.34.1 or later).

```
look things up  ->  write a spec and build it  ->  verify  ->  install  ->  play
catalogUse.py        missionEngine.py                         verification.py
```

## Quick start

Needs Python 3.10 or later.

```
pip install -r requirements.txt
python tools/catalogUse.py guide                  # the whole vocabulary with examples
python tools/catalogUse.py find fighter           # find a unit, weapon or airbase by a plain word
python tools/catalogUse.py use MBT1               # its facts, and the exact command that adds it

python tools/missionEngine.py build my_mission --spec my_mission.json   # a whole spec in one file: compile + verify
python tools/missionEngine.py new my_patrol --pattern single_tank       # or start from a pattern (catalogUse.py list patterns)

# or step by step:
python tools/missionEngine.py new my_mission --description "Destroy the convoy"
python tools/missionEngine.py set my_mission player '{"faction":"Boscali","aircraft":{"type":"Fighter1","at":{"x":-20000,"z":0},"alt":9000}}'
python tools/missionEngine.py add my_mission units '{"kind":"vehicle","id":"Tank","type":"MBT1","faction":"Primeva","at":{"auto":"land","near":{"x":-30000,"z":25000}}}'
python tools/missionEngine.py add my_mission events '{"id":"Kill the tank","when":{"destroyed":["Tank"]},"do":[{"end":{"result":"Victory"}}]}'
python tools/missionEngine.py build my_mission    # compile + verify: PASS or FAIL, with metrics
python tools/missionEngine.py install my_mission  # copy into the game's Missions folder and exportedMissions/ (--export game|local for one)
```

`missionEngine.py brief NAME --draft`, then `brief NAME`, writes the player's one-page briefing (`work/NAME/briefing.html`: SITREP, targets in order, suggested loadout and ROE, the mission clock, mission success and failure; see `templates/briefings/DESIGN_SPEC.md`). `missionEngine.py plan NAME --spec FILE` checks the plan (the spec's `intent.plan`: what the request asks for, with where and why) before anything is placed. `missionEngine.py show NAME` lists what a mission holds and whether it builds yet; after every change the engine tells you what is still missing. `missionEngine.py ops FILE ...` edits a finished mission, including one the Mission Editor saved (rename, remove, clone, move, loadout, ...). `python tools/verification.py FILE` checks any mission file and prints the status and metrics: units per side (BLUFOR = Boscali, OPFOR = Primeva), triggers, outcomes, airbases, how it ends and the timeline. `build` adds what the mission relies on that was never seen working (RELIES ON), where every unit ended up (PLACEMENT), playability estimates and, when the spec has an `intent` block, how the mission compares with what was asked.

**PowerShell and cmd mangle quotes inside JSON.** The commands above are for bash. In PowerShell pipe the JSON in and pass `-`, or save it to a file and pass `@file`:

```
@'
{"kind":"vehicle","id":"Tank","type":"MBT1","faction":"Primeva","at":{"auto":"land","near":{"x":-30000,"z":25000}}}
'@ | python tools/missionEngine.py add my_mission units -
python tools/missionEngine.py add my_mission units @tank.json     # tank.json: the same JSON saved to a file
```

For an LLM agent, give it `skills/nuclear-option-missions/SKILL.md`; it is the complete instruction set. A terminal agent opened in the repository root (Claude Code, Codex and the like) is sent there by `CLAUDE.md` / `AGENTS.md`.

## The maps

The tools know the ground of both maps: heights sampled from the game's own terrain, its roads, towns, bridges and runways, and named places. `catalogUse.py map MAP` gives the same in text for an agent.

<p align="center">
  <img src="world/maps/Terrain1.png" alt="Heartland" height="300">
  <img src="world/maps/Terrain_naval.png" alt="Ignus Archipelago" height="300">
</p>
<p align="center"><sub>Heartland (left) and the Ignus Archipelago (right), drawn by <code>tools/extract/render_maps.py</code> from the repository's ground grid.</sub></p>

## What is here

| Path | Contents |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | The entry point for a terminal agent opened in the repository root: where to start and the house rules |
| `skills/nuclear-option-missions/SKILL.md` | How an agent builds a mission with this repository (the procedure); `REFERENCE.md` beside it holds the requirements, pitfalls, substitutes and unknowns |
| `templates/briefings/` | The player's briefing: the design spec, the brief schema, the three templates (Basic, Standard, Full) beside the hand-written sources they follow, and a worked example (`island_strike.spec.json` + `island_strike.brief.json`) |
| `eval/` | Evaluation: `cases/` (25 requests on a trivial / mixed / hard ladder, with what a correct mission must contain), `fixtures/` (hand-written specs that pass some of them) and `run.py` (drives any LLM through the tools and scores each case). `python tools/evaluate.py CASE MISSION` scores a built mission; `--batch` scores a run (see `testPromptGuide.md`) |
| `ONBOARDING.md` | How the pieces fit together and how to extend them |
| `ROADMAP.md` | Known gaps and cleanups that do not block use, and the audit record |
| `testPromptGuide.md` | How to run a field test of the agent workflow with sub-agents (pseudo-user, builder, reviewer) |
| `tools/` | The three entry points `catalogUse.py`, `missionEngine.py`, `verification.py`; the spec helpers `route.py` (drivable ground routes) and `compose.py` (layered air defence, routed columns, faction AI settings, chained phases); `evaluate.py`; the code under them: `nomlib/` (compiler, graph, playability and depth analysis, intent comparison, edit operations, mission-file builders, catalog, faction use, design defaults, library), `briefing.py`, `sessionlog.py`, `validate_mission.py`, `install.py`, `grid.py`, `terrain.py`, `maps.py`, `paths.py`; and the repository's own `version.py` and `ledger.py` |
| `schema/` | JSON Schemas of the mission, settings, environment and faction, and the ranges of the editor's controls |
| `rules.json` | Cross-field rules the validator applies (`error` = seen to fail in the game, `warning` = editor constraint or precaution) |
| `catalog/` | Every unit, weapon mount, missile and pilot type and native airbase with its key, class and numbers (`catalog.json`), and the search vocabulary. `tools/extract/catalog_check.py` (maintainers only) compares it with a local game install |
| `library/` | The vocabulary of the spec: `components/` (triggers, actions, units), `patterns/` (starting specs), `entities/` (what each mission field means), `facts.json`, `unknowns.json` |
| `registries/` | Native airbases with their centres, which aircraft were seen to land where, and which side the game's own missions and faction definitions give each unit type (`faction-use.json`) |
| `world/` | Map keys, the grid reference system, the ground heights sampled from the game's terrain meshes (`world/terrain`, made by `tools/extract/terrain.py`) and the game's roads, bridges, built-up areas and runways (`world/features.json`); the regions and named places of each map (`world/places.json`, made by `tools/extract/places.py`: the game's own names marked `game`, our descriptive labels marked `repository label`) and a picture of each map (`world/maps/*.png`, made by `tools/extract/render_maps.py`; `catalogUse.py map MAP` gives the same in text) |
| `docs/` | The README banner (`banner.png`, drawn by `tools/extract/render_banner.py` from the ground grid: no game artwork) |
| `examples/` | The blank mission the compiler starts from (`empty-mission-both-factions.json`), and worked missions, each a folder with the `generate_spec.py` that writes its spec (`iron_dawn` also keeps the spec and brief) |
| `tests/` | The regression suite: `pip install -r requirements-dev.txt`, then `python tools/check.py` (lint and tests, as CI runs them on every pull request and push) |
| `work/` | Created when you build: one folder per mission with its `spec.json` and the built `NAME.json` (not tracked) |
| `exportedMissions/` | Created by `install`/`export`: a copy of each exported mission, ready to drop into the game's Missions folder, with its `logs/` (not tracked) |
| `logs/` | Session logs, one folder per mission and one sub-folder per run: the conversation and every tool call (not tracked; see ONBOARDING) |

## Verifying a mission

`python tools/verification.py <mission.json | NAME> [--json] [--strict] [--timeline] [--metrics-only]`; `--list-rules` and `--explain RULE` describe the rules. The status is PASS or FAIL (exit 0 or 1). FAIL means a schema error, a rule at error level, a name that points at nothing, a graph problem (an event nothing starts, a spawn that can never happen), or a mission that is not playable (no units, nobody to fly, no ending; `--waive` accepts one for a sandbox). The PLAYABILITY section is a set of estimates from the catalog and the ground grid (too few rounds for the required targets, threats to units the player must protect, air defence on the way in, SAM sites that will not fire, friendly units that could do the player's job, events that can never happen, point defence that shoots down the player's missiles, lulls between waves too short to rearm in, where the player rearms and refuels, and a difficulty rating from easy to very hard); it never fails a mission. From Python, put `tools/` on `sys.path` and `from verification import verify`; `verify(mission_dict)` never raises.

## What to trust

A component marked `verified` was seen working in the game. `catalogUse.py use <component>` prints each component's status, and `build` lists every `not tested` mechanic and unknown a mission relies on under RELIES ON. `library/facts.json` holds what was seen, run by run. What is still unknown is listed by `catalogUse.py list unknowns`. Unit and weapon numbers come from the game's files and were not all seen in play. Rules at `warning` level may still produce a mission that runs.

Altitude (`y`) is checked only for being finite, apart from the terrain rules for vehicles, ships and containers. The grid is larger than the terrain data: units outside the data are reported and the terrain rules are not applied to them.

## Licence
The repository's own work is licensed under [CC BY-NC 4.0](LICENSE): free to use, share and adapt with credit ("NuclearOption-Reference by A13Xg", with a link), for non-commercial purposes; a commercial licence can be requested by opening an issue.

Nuclear Option is a game by Shockfront Studios. This is an unofficial community project, not endorsed by Shockfront Studios or the game's publisher. The game data in this repository (unit, weapon and airbase values, names, terrain and map geometry, the mission format) comes from the game's own files, remains the property of Shockfront Studios and/or the game's publisher and licensors, and is not covered by this repository's licence. It is published only in the spirit of the game's Steam Workshop and mission-making community. See the game content disclaimer in [LICENSE](LICENSE).

