# Session 1: what aborts a load, what loads (played 2026-10-08)

Method: 13 missions installed by `tools/gen_session1.py`, started once each from the mission list; three older Workshop missions started the same way. Read with `python tools/check_session.py session1` (log and replay; the full table is in `results.json`). Predictions are from `candidates/game-code-behaviours.md`.

| Mission | Defect | Observed | Prediction |
|---|---|---|---|
| s1_00_keep | omissions and unusual values (below) | loaded, no exception, every unit that the recorder shows spawned | held |
| s1_a01_dup_unit | two vehicles, one name | `ArgumentException: An item with the same key has already been added` when the mission started; no replay: the mission did not run | partly (predicted a refused load) |
| s1_a02_dup_objective | two objectives, one name | same exception, no replay | partly |
| s1_a03_dup_outcome | two outcomes, one name | same exception, no replay | partly |
| s1_a10_dup_airbase | two entries for Maris Airport | same exception (key Maris Airport), no replay | no (predicted last wins) |
| s1_a04_missing_outcome | Mission Start lists an outcome that does not exist | `MissionLoadException: Failed to load mission because of 1 errors`; `KeyNotFoundException` for the outcome name; refused | held |
| s1_a05, s1_a06 | objective / outcome `Type` that does not exist | `Unexpected error when loading [User,...]`, `JsonSerializationException: Error converting value "Bogus"` when the mission list was opened; the mission cannot be started | held |
| s1_a07_no_mission_start | no Mission Start objective | warning `Mission must have objective with name Mission Start`, NullReferenceException at the start, no replay | held (it loads, then fails) |
| s1_a08_ship_in_vehicles | a ship key in `vehicles`, then a normal vehicle | NullReferenceException at the start; the replay (24 s) holds neither the next vehicle nor the player's aircraft | held |
| s1_a09_ship_in_supplies | a ship key in a faction's supply | ran; the player spawned; `ArgumentException: UnitDefinition for supply should either be AircraftDefinition or VehicleDefinition but was ShipDefinition` 645 times in 10 s | partly (no abort) |
| s1_a11_dangling_spawn | SpawnUnit names a missing unit | load warning `'NoSuchUnit' was not found in lookup for SavedUnit`; ran | held (ignored) |
| s1_a12_utf16 | the mission file saved as UTF-16 | loaded and ran | no (predicted refused or garbled) |

## The keep mission
Omitted: `waypoints` (vehicle, ship), `skill`, `holdPosition`, the capture fields (vehicle, ship, container, aircraft), `savedLoadout` (AI aircraft). Added: an unknown field on a vehicle, at the root, in `missionSettings` and in `environment`; Maris Airport given to the faction `Neutral`. All loaded; the replay shows every vehicle, the ship and both AI aircraft. Containers are not recorded by the recorder, so their spawn is unconfirmed (no exception was logged). Vehicles with faction `Neutral`, `None` and `""` all appear with the coalition Neutral. The vehicle without `holdPosition` is the only one that had moved by the end of the 7 s recording (other fields are not shown).

## Older missions
Area 88 (JsonVersion 2), Operation Rising Toilet Water 3 (4) and 01. So That Others May Live (5) all started and produced replays. The log lists each conversion step (`Converting V2 Mission to V3`, `Buildings to Scenery`, ... `V5 to V6`). Rising Toilet Water 3 logged one load warning: a unit inventory that could not be matched to a unit.

## Consequences made
- Rules `unique-names`, `objective-outcomes-exist` and `mission-start-objective` are now errors; `unique-names-across-unit-lists` (warning) and `unknown-fields-ignored` (warning) added.
- The schema no longer requires `holdPosition`, `skill`, the capture fields or `savedLoadout`; unknown fields are warnings, not schema errors; the validator reads UTF-16.
- GUIDE sections on names, encodings, required fields, neutral values and older versions updated; the settled items left `candidates/game-code-behaviours.md`.

## Time lessons for the next sessions
- `AfterLoad` in the log does not mean the mission ran. A mission that throws at its start has no replay: `check_session.py` classifies each mission (refused when the list was read / refused at load / started, threw, no replay / ran) from log plus replay.
- A mission whose JSON does not convert to the game's classes shows up in the log the moment the mission list is opened. Shape checks of many missions need no individual starts.
- Several exceptions are reported at once for objectives (`[LoadErrors]` lists each failing objective), so one catalog mission can reveal every missing field in one start.
- The user does not need to take notes: log and replay answer everything except what is on a screen.
