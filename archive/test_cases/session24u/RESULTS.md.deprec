# Session 24u: a building the mission places, removed and not removed (chunk HL-1 follow-up)

Mission `s24_a_placed`, 120 s. The player aircraft is unarmed and unattended. Run headless, 2026-10-13, 127 s replay. Purpose: check whether a destroy objective on a building the mission places itself behaves like a destroy on a vehicle, unlike the built-in shelters in sessions 24r to 24t.

Objectives:
- `D_placed`: `CTRL_REMOVE`, a munitions bunker the mission places, removed at 30 s.
- `D_stay`: `CTRL_STAY`, a munitions bunker the mission places, never removed.
- `D_friend`: `FRIEND`, an own-faction vehicle, removed at 45 s.

## What was seen

- **Placed building, removed:** `CTRL_REMOVE` gone at 30.6 s, with a destroyed record and a remnant object at its site. Completion marker at 31.6 s. Predicted 30 s. Completes on removal.
- **Placed building, not removed:** `CTRL_STAY` stopped being recorded at 2.0 s with no removal. No completion marker. As predicted. It did not complete at the start.
- **Vehicle control:** `FRIEND` removed at 45.9 s, marker at 46.9 s. As predicted.
- **Start objects:** the only objects present from 1.0 s are the mission's own buildings and units. No marker appeared at the start.

## What it means for the framework

- A destroy objective on a building the mission places completes when that building is removed, and not before.
- The built-in shelters are the exception: their destroy objectives complete at mission start, with no removal (sessions 24r to 24t). Built-in buildings should not be used as destroy targets.
- A mission that needs a building destroyed should place the building itself.

Raw data: `headless.json`, `results.json`, `plan.json`. Replay: `2026-10-13T21-09-33_s24_a_placed_Terrain1.acmi`.
