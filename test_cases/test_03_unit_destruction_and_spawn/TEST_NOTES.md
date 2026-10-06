# Test Case 03: Unit Destruction & Reinforcement Spawning

## Test Objective
Verify the complete chain: `DestroyUnits` objective completion → `SpawnUnit` outcome execution → dynamic unit activation.

## Hypothesis to Confirm / Deny
- **Confirmation Condition**:
  1. Mission spawns with a Primeva Spearhead MBT at grid 15000, 21000. Enemy icon appears immediately on tactical map (Spearhead is an always-visible type).
  2. Player destroys the tank with weapons.
  3. Upon destruction, two enemy Fighter1 aircraft spawn instantly and become active hostile units on radar/tactical display.
  4. The reinforcements immediately engage or patrol, and can be locked for engagement by the player.
- **Denial Condition**: Tank fails to appear, reinforcements do not spawn on destruction, or reinforcements spawn but remain non-interactive/invisible.

## Test Scenario Design
- **Player Airframe**: `Fighter1` (FS-12 Revoker) at Maris coordinates, Boscali faction.
- **Target**: `Spearhead` (MBT main battle tank, Primeva faction) at grid 15000, 200m elevation, 21000. Should be immediately visible on tacmap.
- **Reinforcements**: Two `Fighter1` aircraft (Primeva) held in reserve, spawned on objective completion.
- **Objective Graph**:
  1. `Mission Start` (Type: `None`) → fires `ShowMessage` (briefing).
  2. `Destroy_Enemy_Truck` (Type: `DestroyUnits`, target: `Enemy_Truck_1`) → fires `SpawnUnit` (activates reinforcements) + `ShowMessage` (alert).
  3. Reinforcements become AI-controlled hostiles.

## Instructions to Run
1. Copy the entire folder `test_03_unit_destruction_and_spawn` to:
   `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option.
3. Open Missions -> User Missions -> Select `test_03_unit_destruction_and_spawn`.
4. Click Play and locate the truck on the tactical map (grid 15000, 21000).
5. Engage and destroy the truck.
6. Report whether reinforcements appear immediately after destruction.
