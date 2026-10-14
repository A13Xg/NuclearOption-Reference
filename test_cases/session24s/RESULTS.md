# Session 24s: built-in shelters by game name, with controls (chunk HL-1 follow-up)

Mission `s24_a_shelter`, 120 s. The player aircraft is unarmed and unattended. Run headless, 2026-10-13, 127 s replay.

Objectives:
- `D_shelter1`: built-in `<MAP_UNIT>++shelter1`, removed at 30 s.
- `D_shelter1_1`: built-in `<MAP_UNIT>++shelter1_1`, removed at 60 s.
- `D_friend`: friendly vehicle `FRIEND`, removed at 45 s (positive control).
- `D_missing`: a name that does not exist, removed at 90 s (negative control).

## What was seen

- **Positive control:** `FRIEND` removed at 45.9 s, its marker at 46.9 s. Completes as predicted.
- **Negative control:** the missing name never produced a marker. It did not complete.
- **Built-in shelters:** no completion marker at 30 s or 60 s. The only removal line in the replay is `FRIEND`. Neither shelter was shown removed.
- **Markers at the start:** the markers for the two shelter objectives sit at fixed positions with objects present from 1.0 s, until 6.1 s, when they stop moving. The same happened with the built-in shelter marker in session 24r. Markers for the other objectives (including the missing name) do not appear at the start. This may mean the built-in destroy objectives completed at mission start, but it is not confirmed: the objects may be placeholders the game already has.

## What it means for the framework

- Built-in shelters referenced by game name do not complete a destroy objective at the time they are removed. This is the open question, and it is not settled.
- A destroy objective on a name that does not exist never completes.

## Next test (not run)

A shelter objective with no `RemoveUnit` at all. If its marker appears at about 1 s, the built-in destroy completes at mission start.

Raw data: `headless.json`, `results.json`, `plan.json`.
