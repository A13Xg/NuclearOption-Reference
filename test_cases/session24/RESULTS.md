# Session 24: DestroyUnits kinds, built-in name, friendly target, duplicate name (chunk HL-1)

Missions: `s24_a_targets` (keep mission, 300 s) and `s24_b_dup` (duplicate name, 60 s). Run headless, 2026-10-13.

## What was seen

- **Duplicate name (`s24_b_dup`):** the load fails with `An item with the same key has already been added. Key: SAME`. As predicted. Two units sharing one `UniqueName` stop the mission from loading.
- **Aircraft destroy (`TGT_AIR`):** the enemy Fighter1 is removed and its completion marker appears at 19.4 s. Predicted 20 s.
- **Control (`TGT_STAY`, never removed):** no completion marker. As predicted.
- **Keep mission ended in Defeat at about 27 s.** The mission has no Defeat outcome of its own. The cause was not established in this run (see session 24r).

## What it means for the framework

- A duplicate `UniqueName` must be rejected at generation time.
- A `DestroyUnits` objective completes for an aircraft.
- The rest of the keep mission (ship, built-in shelter, friendly vehicle) was not reached. Session 24r is the rerun.

Raw data: `headless.json`, `results.json`, `plan.json`.
