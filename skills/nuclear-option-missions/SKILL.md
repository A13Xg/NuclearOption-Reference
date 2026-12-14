---
name: nuclear-option-missions
description: Build, edit and check Nuclear Option custom missions (game 0.34.1 or later; JsonVersion 6) from a request in plain words. Use when asked to make, change, fix, validate or generate a Nuclear Option mission, scenario, or mission JSON.
---

# Building Nuclear Option missions

Five tools, run from the repository root (`pip install -r requirements.txt` once). The game need not be installed to build and check a mission; it is needed to play one. `REFERENCE.md` beside this file holds the hard requirements, pitfalls, substitutes, unknowns and every spec detail: read the sections your mission touches.

| Tool | Job |
|---|---|
| `python tools/catalogUse.py` | Look anything up: units, weapons (mounts and the weapons units carry, with their envelopes), missile and pilot types, airbases, triggers, actions, rules, facts, unknowns, patterns; `threats X Z ALT --spec FILE` lists what in a spec reaches a point |
| `python tools/missionEngine.py` | Build a mission from a spec file, verify it, write its briefing, install it, edit finished missions, keep the session log |
| `python tools/verification.py` | Check any mission file: PASS or FAIL, findings, playability estimates and metrics |
| `python tools/route.py` | Plan a ground route over drivable land (a spec `route`), so a convoy arrives instead of stopping at a coast or a cliff. In play vehicles stopped at their first route point unless a later point waits for an event (`after: EVENT_ID`; `build` warns otherwise, rule `vehicle-route-first-point`): use the route to check the way is drivable, and give each later point the event it waits for, or give the vehicle (or convoy) `pace: "drive"` to drive the whole route without waiting (the compiler times each point), or give it its destination as one point |
| `python tools/compose.py` | Build the tedious parts of a spec: `site` (air defence in depth: picket, StratoLance belt, point defence, an open flank; around one objective or a group: repeat `--at`, or `--targets ID ... --spec FILE`), `column` (a routed convoy), `patrol` (AI aircraft spawns, each with a heading, optionally timed: the game gives AI aircraft no waypoints, only a spawn position and heading, so a patrol is never a flown route), `front` (faction settings for the game's own AI) on the command line; `site` and `front` take their unit types from the faction's own platoons in the game's files, and `phases` (chained objectives) from Python; `examples/deep_strike/generate_spec.py` uses `site` and `column`, `examples/area88_probe/generate_spec.py` uses `front` |

## The rule that matters most
**Only use mechanics that have a fact behind them.** `catalogUse.py use <component>` prints each component's status: `verified` (seen in the game) or `not tested`. `build` lists everything untested the mission touches under RELIES ON. **Never invent a field, key or behaviour:** the game silently ignores fields it does not know, so "it loaded" proves nothing. Look every key up.

## The procedure (every step, every time)
1. **Log and read the request.** `missionEngine.py log start "title"`, then `log user @request.txt`. Add `--why "reason"` to every tool command.
2. **Read the map, then write the plan, and check it before placing anything.** First read the map in text: `catalogUse.py map MAP` (size, regions, airbases with coordinates and grid, the game's named sites, towns, roads, bridges and an ASCII map); it stands alone. If you can see images, `world/maps/<MAP>.png` (`Terrain1.png`, `Terrain_naval.png`) adds the picture, never instead of the text. Names marked `[our label]` are this repository's descriptive labels, not names the game shows a player: say so if you use one in a message or the briefing. The procedure is request -> map -> plan -> `plan` check -> spec -> build. The plan is the spec's `intent.plan`, the threat list: one entry per thing the request asks for, each with `id`, `side`, `type` (a catalog key), `count`, `where` (a place in words, a named place `{"place": "Agrapol City"}` or `{"place": "Vigil Cay", "auto": "land"}`, or a relation `{"from": "Maris Airport", "bearing": 315, "km": 12}`; never raw coordinates), `why` (the request's own words, quoted; put the request in `intent.request`) and, for aircraft, `loadout` (a role: `mixed`, `air`, `strike`, `sead`, `antiship`, or station keys; with none the aircraft gets `mixed`: some air-to-air and some air-to-ground where it can carry both). Check it alone: `missionEngine.py plan NAME --spec FILE` (keys exist, sides fit the game, every entry has why, each loadout can carry its role; nothing is written). Then the rest of the `intent` block, from the request and not from what you later build (format in REFERENCE.md): units per side and kind, the player's aircraft, the triggers and actions the story needs, the endings, the time window, `"playable": true`, and a `difficulty` that fits the request ("tough but fair" is `["normal", "hard"]`; casual or first-time players `["easy", "normal"]`). Fill gaps with the defaults below; ask the user **one** question only when a missing detail would change the mission a lot (see "Worth asking").
3. **Look up the facts.** `catalogUse.py guide` (every unit kind, trigger and action), `catalogUse.py list patterns` (complete starting specs, such as `sam_site`, `carrier_strike` for a strike launched from the player's own carrier on Ignus, or `wave_lull` for waves with lulls long enough to land, rearm and refuel), `catalogUse.py find WORDS` (it also says what stands in for things the game lacks) then `use KEY` (facts, each weapon's range, target altitude band and speed limit, the sides and platoons the game gives the type, and a working fragment; a weapon name such as `"RAM-45"` lists every unit that carries it), `catalogUse.py threats X Z ALT --spec FILE` (what in the spec reaches a point at that height), `catalogUse.py where X Z` (land or water, height, grid, and the places it is in or near; X Z may be a grid reference or a place name), `catalogUse.py places MAP [--kind town] [--near PLACE --km N]` (the named places and regions), `catalogUse.py can AIRBASE TYPE`; a position can name a place: `{"place": NAME}` (its centre), `{"place": NAME, "auto": "land"|"water"|"road"|"town"}` (a free site inside it: `road` is on one of the game's roads and off bridges unless `"bridges": true`, `town` a street inside a built-up area), `{"auto": "apron", "near": {"airbase": NAME}}` (beside a native airbase's service points, off its runways: for rearm and fuel trucks) or `{"from": NAME, "bearing", "km"}`; `compose.py sites` places N sites in an area at least D m apart and says how many fit (it never spreads them wider by itself). Check REFERENCE.md "Substitutes" for anything the game lacks (tankers, infantry, aircraft orders) and "Not known" for anything you would rely on.
4. **Write the whole spec in one file** (`{"map", "description", "settings", "player", "airbases", "units", "events", "intent"}`; `missionEngine.py show P --spec` after `new P --pattern P` shows a complete model) and build it: `missionEngine.py build NAME --spec FILE`. Every unit names its plan entry with `for: ID`, so INTENT, PLACEMENT and the briefing trace it back to the request (build warns about a unit without one). Give every aircraft its `loadout` role (`catalogUse.py use TYPE` shows each station and every preset's contents; `armed` is retired); an aircraft given none gets `mixed`, and the build notes it. Every problem is listed at once, each with its path (`units[3]`, `events[2].do[0]`), its rule and a one-line fix (`--json` gives them as objects); edit the file and build again. Never edit the built mission by hand. Give an event whose message refers to a unit or another event `about: ID` (the unit, group or event it is about): the build then warns when the message can fire after that unit is gone or that event is over ("Now or never" after the pickup), or when its warning zone is far from the unit. Every environment field is snake_case in `settings.environment` and the `environment` action alike (`weather`, `time_of_day`, `cloud_altitude`, `wind_speed`, `wind_turbulence`, `wind_heading`, ...); the game's camelCase names (`weatherIntensity`, `timeOfDay`, `windSpeed`, ...) are refused. `alt`/`agl` go beside `at`, never inside it. Write every `message` action as professional, realistic traffic (a callsign, a tasking, short reports; never a game banner such as "VICTORY!"): the briefing quotes it (REFERENCE.md "Briefing").
5. **Compare the result with the request.** Read the whole report, not only PASS:
   - **FAIL** (or `CANNOT BUILD`): fix the spec. Never hand over a failing mission.
   - **INTENT**: every `MISS` fails the build. Fix the spec, or, when the difference is deliberate (a substitute, a finding you accept), add `intent.waive {"ITEM": "reason"}` (for example `{"playable": "the defended approach is the point"}`) and tell the user. Never delete something the user asked for to make a check pass.
   - **PLAYABILITY**: estimates of what the verifier cannot prove: too few rounds for the required targets, a unit whose loss means Defeat within enemy reach (or near enemy vehicles that roam), player waypoints inside enemy air defence, a StratoLance launcher without a radar truck beside it (it will not fire), events that can never fire, a pickup a fly-by completes, point defence that shoots the player's missiles down (plan more rounds), SAMs inside a town or three or more within 5 km of one another (`sam-density`: more rounds shot down whatever the targets' armour; plan more munitions or spread them), a lull between waves too short to land, rearm and return (`turnaround`). Fix each one or tell the user why it stays. Two lines are for the handover: `support` (where exactly the player rearms and refuels; rearming needs a full stop within 300 m of a munitions bunker or truck, and no native airbase refuels) and `difficulty` (very hard was called nearly impossible in play: thin the air defence on the way in rather than waive it).
   - **RELIES ON**: every untested mechanic and unknown. Each one goes in the handover; for anything the mission's core depends on, offer a short test mission first.
   - **PLACEMENT**: where every unit ended up (grid, ground height, relief, the objectives naming it, its distance to the nearest waypoint, its plan entry and that entry's where) and each route's legs. Check it against the places the user described ("in the mountains" means high ground; "near the lake" means a short distance from water). `AIR START DEFAULT` names aircraft given no `alt` or `agl`: they start 5,000 m above the ground. Say `agl` or `alt` when that is not what you want, and put the line in the handover.
   - **WARNING** lines, the **timeline** and the **ends**: is each phase when it should be, and can the player both win and lose as asked? A `faction fit:` warning means the game's own missions never give that side that type (`registries/faction-use.json`): keep it only if the request asks for it, otherwise give it to the other side or use the side's own type.
6. **Write the briefing (by default).** The player's one-page briefing, built from the passing mission: `missionEngine.py brief NAME --draft` (prefills `work/NAME/brief.json` from the mission, with the plan's entries under `_plan`: tell the story from their `why`, and the threat table shows each threat's why), replace every <WRITE ...> placeholder, then `missionEngine.py brief NAME` (checks the brief, renders `work/NAME/briefing.html`, checks that it fits one sheet). `build` and `install` print a REMINDER until a current `briefing.html` exists. Skip it only when the request asks for something simple or quick ("simple", "quick", "fast", "bare", "no briefing" and the like), and say so in the handover. Variant: the one the user names (basic, standard, full), else `auto`. How to write it: REFERENCE.md "Briefing".
7. **Install** only when the user wants to play: `missionEngine.py install NAME` (alias `export`) writes the game's Missions folder and `exportedMissions/NAME/` (with `briefing.html`); without the game it says so and writes `exportedMissions/NAME/` only. `--export local` writes `exportedMissions/NAME/` and never touches the game's folder, even when the game is installed (use it for tests and whenever the user did not ask to play); `--export game` writes the game's folder only. It refuses a build older than the spec (build again) and never replaces a folder it did not write or that was edited since (re-saved in the editor): then install under another name with `--as NAME`, never delete the user's folder. `--allow-fail` installs a mission that fails verification; say so in the handover.
8. **Hand over** (`log final @handover.md`): what the mission does phase by phase, unit counts per side, every substitute and why, every RELIES ON entry and playability finding left in, the `FOR THE HANDOVER` lines of the build (such as the default air start), the briefing's path (or that it was skipped), and what to watch for. Do not claim it works in the game until it has been played.

## Defaults for what the request leaves out
| Missing | Default |
|---|---|
| Map | Heartland (`Terrain1`); Ignus Archipelago (`Terrain_naval`) for a naval or island mission |
| Player side | Boscali (BLUFOR) against Primeva (OPFOR) |
| Player aircraft | One that fits the job and has an air-start fact: Fighter1 (air), CAS1 (ground attack), AttackHelo1 (helicopter); another type is allowed but lands in RELIES ON |
| Start | In the air, 15-30 km from the first objective, heading towards it (fixed wing 150-250 m/s) |
| Airbase | One of the player's faction when the mission is longer than one sortie or the loadout cannot cover every target |
| Enemy strength | Enough to matter, few enough for one player: 3-8 ground units per objective, air defence that does not cover every approach |
| Time limit | A Defeat timer about twice the expected flight time, 10-20 minutes |
| Ending | Victory on the main objective; Defeat on the time limit and on losing any unit or area the story protects. When the aircraft must come home, make the return a required `reached` phase at the base and the limit "back by"; give one task its own deadline (`stop` the timer from the task) only when the story does (REFERENCE.md "Briefing", failure criteria) |
| Objectives shown | The steps the player acts on. Timers and `events_done` without a message are hidden automatically (they still run); `hidden: false` shows one |
| Air defence | A Boltstrike (`RadarSAM1`), or a StratoLance launcher with its radar truck 40 m away (pattern `sam_site`) |

## Worth asking (once, together)
Only these change a mission enough to ask: the player's side when the request names both; whether the player flies one sortie or may land and rearm; a place the map does not obviously have; a mechanic that is not tested and carries the whole mission (offer a test mission instead of guessing). Everything else: choose, and say so in the handover.

## Request-to-spec checklist
- [ ] Every thing the request names is a plan entry (with where and why), and every unit names its entry with `for`; a substitute is named in the handover; anything left out is said.
- [ ] Every "if", "when", "after" in the request is an event; every outcome the player can reach ends the mission.
- [ ] The player can win: rounds against required targets, a route past the air defence, time enough.
- [ ] The player can lose the way the request implies, and protected units are out of reach until the story says otherwise.
- [ ] Positions match the words: run `catalogUse.py where` on the places you chose and read PLACEMENT.
- [ ] The intent block says all of the above, and INTENT shows no MISS.

## Worked example
Request: *"Destroy a SAM truck north-west of Maris Airport in a Revoker before ten minutes run out."* `catalogUse.py find "sam truck"` gives `Truck2-RSAM`; `use Truck2-RSAM` its facts; `use Fighter1` shows the Revoker's `strike` preset (AGM-68s). The plan comes first (`missionEngine.py plan sam_strike --spec sam_strike.json`), then the units that name it. The spec, `sam_strike.json`:
```json
{
  "map": "Terrain1",
  "description": "Destroy the SAM truck before the clock runs out",
  "player": {"faction": "Boscali", "aircraft": {"type": "Fighter1", "at": {"x": -20000, "z": 0}, "alt": 9000, "heading": 340, "speed": 150, "loadout": "strike"}},
  "airbases": [{"name": "Maris Airport", "owner": "Boscali"}],
  "units": [{"kind": "vehicle", "id": "SAM Truck", "for": "SAM truck", "type": "Truck2-RSAM", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "heading": 90}],
  "events": [
    {"id": "Destroy the SAM truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "SAM destroyed"}, {"end": {"result": "Victory"}}]},
    {"id": "Out of time", "when": {"seconds": 600}, "do": [{"end": {"result": "Defeat"}}]}
  ],
  "intent": {"request": "Destroy a SAM truck north-west of Maris Airport in a Revoker before ten minutes run out.",
             "plan": [{"id": "SAM truck", "side": "Primeva", "type": "Truck2-RSAM", "where": "north-west of Maris Airport", "why": "Destroy a SAM truck"}],
             "map": "Terrain1", "player": {"faction": "Boscali", "aircraft": ["Fighter1"], "air_start": true},
             "units": {"Primeva": {"total": 1, "types": {"Truck2-RSAM": 1}}}, "triggers": {"DestroyUnits": 1},
             "ends": ["Victory", "Defeat"], "time_s": {"max": 600}}
}
```
```
python tools/missionEngine.py plan sam_strike --spec sam_strike.json --why "check the plan"       # 1 entry, 0 problems
python tools/missionEngine.py build sam_strike --spec sam_strike.json --why "build the strike"   # PASS; INTENT 11/11 match, plan.SAM truck among them
python tools/missionEngine.py install sam_strike --why "user wants to play it"
```
The `strike` loadout is a choice to name in the handover: without it a Revoker gets `mixed` (an AAM-4 on the station only anti-air missiles fit, anti-surface weapons on the others; noted in the build), which also kills the truck, but `strike` says what the plan asked for.

## Keep the session log
Each working session is a **run** in `logs/<mission>/<run>/` (git-ignored, never overwritten; `logs/<mission>/index.md` lists the runs). The tools record every command (`tool_calls.md`); you record the conversation (`conversation.md`):
- `log start "title"` per new request, then `log user` with the request verbatim (`@file` or `-`). `log agent` for what you tell the user, `log question` / `log answer`, `log final @handover.md`.
- **`--why "short reason"` on every tool command.** `--run NAME` (or `NO_RUN=NAME`) on every command when another session may share the repository.
- Exports copy the logs, which hold the user's words: share with `--logs none` (or `--logs latest`).

Log only what you say to the user, never your internal reasoning.
