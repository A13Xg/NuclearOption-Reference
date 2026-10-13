# Design of the mission framework

## Goal
One place from which an agent or a program can **create, iterate on and modify** Nuclear Option custom missions (JsonVersion 6) without guessing: every object a mission can contain is defined, its requirements and dependencies are stated, what is known about its behaviour is recorded with its evidence, and what is not known is listed as not known.

## What an agent needs to work with no further guidance
1. **A model of the domain**: what entities exist, where each lives in the file, when it exists (at the start, or only after an outcome spawns it), what names it needs, what it refers to and what refers to it.
2. **A closed vocabulary with parameters**: a list of building blocks it may use, each with typed parameters, defaults and valid values, so that an illegal mission is hard to express.
3. **An authoring surface above raw JSON**: a *spec* (units, groups, routes, events) that a compiler turns into a valid mission, generating the objectives, outcomes and unique names the game needs. Raw JSON remains available for fine control and for modifying existing files.
4. **Immediate, specific feedback**: schema, rules, reference integrity and a *graph* analysis (is every event reachable, is every held-back unit ever spawned, which objectives keep AI aircraft flying), each message naming the object and the fix.
5. **Safe edit operations**: rename, move, clone, remove, set, bulk-change on an existing mission that keep every reference consistent and report only the new findings.
6. **Honest scope**: for each mechanic, whether it was verified or is not tested, with the evidence; a list of unknowns an agent must avoid or treat as experiments.
7. **A playbook**: the order of steps, the commands, and the mistakes that cost a game run, in one short file an agent reads first (`skills/nuclear-option-missions/SKILL.md`).

## Layers (bottom to top)
| Layer | Where | What |
|---|---|---|
| Reference data | `schema/`, `registries/`, `world/`, `rules.json` | shapes, keys, coordinates, terrain, constraints (verified) |
| Entity cards | `library/entities/<category>/<id>.json` | one JSON object per thing a mission can contain: path in the file, fields (type, required, enum, range, default), requires, referenced by, lifecycle, rules that apply, facts, editor default, example. Generated from the schema plus `library/overlay.json` |
| Relations | `library/relations.json` | every name reference between objects (what points to what); drives rename/remove, the graph analysis and the cards |
| Facts and unknowns | `library/facts.json`, `library/unknowns.json` | observed behaviour with evidence paths; things not established |
| Components | `library/components/<kind>/<id>.json` | the building blocks of a spec: units, groups, airbases, routes, triggers, actions. Typed parameters, status (verified / not tested), compiles-to, pitfalls |
| Patterns | `library/patterns/*.json` | ready specs from one unit to a multi-phase scenario; each is compiled and validated by the tests |
| Tools | `tools/nom.py` and `tools/nomlib/` | query, compile, check, graph, edit, sweep |
| Skill | `skills/nuclear-option-missions/SKILL.md` | how an agent uses all of this |
| Evidence | `test_cases/` | the runs and editor saves behind every fact |

## Spec -> mission
A spec has: `name`, `description`, `map`, `settings` (missionSettings, environment, per-faction overrides), `player`, `airbases`, `units` (single units and groups share this list; the `kind` decides) and `events`. An event is `{id, after?, dormant?, when: <trigger>, do: [<actions>]}`. A dormant event is activated only by an explicit `start` action. The compiler:
- gives every event the objective that implements its trigger (WaitSeconds, DestroyUnits, CaptureAirbase, ReachWaypoints, CompleteOtherObjective, DialogueBox) and turns its actions into outcomes listed on that objective;
- activates events with `StartObjective` outcomes (from Mission Start, or from the event named in `after`);
- keeps units that an event spawns out of the start (they are named in a SpawnUnit outcome);
- generates unique names and fills every field the editor writes;
- refuses what the evidence says fails (empty waypoint labels, a ship in `vehicles`, a vehicle route into water) and warns about what is not tested.
Then the mission goes through the validator and the graph analysis. A mission that does not pass is not written.

## Rules for what is allowed in the framework
- Only two statuses exist. `verified`: the behaviour the card or component describes was seen in the game (its facts name the evidence); parts of it that were not run are named in its pitfalls and in `library/unknowns.json`. `not tested`: never seen; the compiler says so in its report. Nothing untested is hidden.
- The framework never contains decompiled game source.
- Every component, pattern and fact has an id, and the tests check that ids resolve, patterns compile and cards match the schema.

## Testing without a person
Missions that need no input (the player aircraft flies by itself) are run by `tools/headless.py` (the game's own `-batchmode -nographics -autoHost -mission` options), read with `tools/check_session.py`, and the result becomes a fact, a rule and a component status. Anything that needs the controls or the screen still needs a person (`tools/session.py`).

## Finding things
`INDEX.md` (generated by `tools/index.py`, also `library/index.json`, searchable with `python tools/nom.py index TEXT`) lists every document, tool, data file, rule, fact, unknown, component, entity card, pattern and evidence folder under one id scheme (`kind:name`). The tests fail when it is stale.
