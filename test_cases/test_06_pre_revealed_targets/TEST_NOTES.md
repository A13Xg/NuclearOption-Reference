# Test 06: Pre-Revealed Targets via RevealUnit Outcome

## Test Objective
Validate the `RevealUnit` outcome mechanism: verify that ground units can be pre-marked as detected on the player's radar/tacmap at mission start, allowing the player to fly toward them with prior knowledge of their location.

## Hypothesis to Confirm / Deny
- **Confirmation Condition**:
  1. Mission starts with 6 ground vehicles (3 pairs at CLOSE, MEDIUM, FAR ranges).
  2. Via `RevealUnit` outcome fired at Mission Start, all 6 vehicles appear on tactical map **immediately** with radar markers.
  3. Player can see them on tacmap without flying closer first (contrast with test_05 where they required range/LOS).
  4. Player can engage them directly as pre-marked targets.

- **Denial Condition**: Vehicles appear only after player gets within detection range (same as test_05 behavior), suggesting RevealUnit had no effect or failed silently.

## Key Difference from Test_05
- **Test_05** (No pre-reveal): Vehicles invisible on spawn, appear only when player flies within detection range.
- **Test_06** (RevealUnit pre-reveal): Vehicles **visible on radar** from mission start, marked as intelligence targets.

## Test Scenario Design
- **Player Airframe**: `Fighter1` at spawn, Boscali faction.
- **Target Vehicles**: Same as test_05 — 6 vehicles in 3 range clusters:
  - CLOSE (13500, 19000): Linebreaker_IFV + Spearhead
  - MEDIUM (15000, 20500): Linebreaker_APC + Spearhead
  - FAR (17000, 22000): Linebreaker_IFV + Spearhead
- **Execution Graph**:
  1. `Mission Start` (Type: `None`) → fires `RevealUnit` outcome (targets all 6 units) + `ShowMessage` briefing.
  2. All targets pre-marked on radar immediately.

## Instructions to Run
1. Copy folder `test_06_pre_revealed_targets` to:
   `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option.
3. Open Missions → User Missions → Select `test_06_pre_revealed_targets`.
4. **On mission start (before flying), report**:
   - Do you see radar markers / tacmap icons for any/all 6 vehicles?
   - Are they labeled with distance/bearing?
5. Fly to each range cluster and report what's visible at each distance.

## Report Format
```
MISSION START (before flying):
- Vehicles visible on tacmap: [count] / 6
- Marked with radar symbols: [yes/no]
- Distance/bearing labeled: [yes/no]

After flying to CLOSE (13500, 19000):
[what appears / visibility changes]

After flying to MEDIUM (15000, 20500):
[what appears / visibility changes]

After flying to FAR (17000, 22000):
[what appears / visibility changes]
```

This test isolates the `RevealUnit` mechanism from detection-range mechanics.
