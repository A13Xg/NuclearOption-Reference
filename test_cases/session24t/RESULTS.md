# Session 24t: built-in shelters by game name, no removal (chunk HL-1 follow-up)

Mission `s24_a_shelter`, 120 s. The player aircraft is unarmed and unattended. Run headless, 2026-10-13, 127 s replay. This is the test planned after session 24s: the built-in shelter objectives have **no `RemoveUnit` at all**.

Objectives:
- `D_shelter1`: built-in `<MAP_UNIT>++shelter1`, no removal.
- `D_shelter1_1`: built-in `<MAP_UNIT>++shelter1_1`, no removal.
- `D_friend`: friendly vehicle `FRIEND`, removed at 45 s (positive control).
- `D_missing`: a name that does not exist, no removal (negative control).

## What was seen

- **Positive control:** `FRIEND` removed at 45.9 s (removal line `-7B`), marker at 46.9 s. Completes as predicted.
- **Negative control:** the missing name produced no object at any time. It did not complete, and nothing was spawned at the start.
- **Built-in shelters:** each shelter objective produced a new object at its own site at 1.0 s, the mission start. Each one then stopped moving at 6.1 s. These are the completion markers for `D_shelter1` and `D_shelter1_1`.
- **No object appears at the start for the other objectives.** The marker for `D_air` in session 24r, for example, was absent until its objective completed. So the start-up objects are spawns made by the mission start, not placeholders that were already in the scene.

## What it means for the framework

- A `DestroyUnits` objective on a built-in building name completes at mission start, with no removal. The game appears to treat the built-in shelter as already destroyed.
- A `DestroyUnits` objective on a name that does not exist never completes.
- So the sessions 24r and 24s results follow from this: the shelter's destroy was already complete, and its `RemoveUnit` at 30 s or 60 s had nothing to do. Session 24r's shelter result is explained by this too.
- Built-in buildings cannot be used as destroy targets. A mission that needs a destroyed building must use a building the mission itself places (not yet tested).

## Caveat

The game log does not record objective completion or spawns, and the replay does not record why an object appears. The conclusion rests on three runs (24r, 24s, 24t) that show the same pattern, and on the fact that no other objective shows an object at the start. Confirming it directly needs a built-in destroy objective whose spawn-marker name is unique, or a log entry from the game.

Raw data: `headless.json`, `results.json`, `plan.json`. Replay: `2026-10-13T20-58-51_s24_a_shelter_Terrain1.acmi`.
