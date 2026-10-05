# Test Case 01: Minimal Playable Mission

## Test Objective
Verify the bare-minimum Schema v6 configuration required for the game to load without errors and immediately place the player into an active, controllable airframe.

## Hypothesis to Confirm / Deny
- **Confirmation Condition**: Mission appears in the user mission selector under "Test 01 Minimal Playable", launches directly into cockpit view at Maris Airport elevation, and flies normally.
- **Denial Condition**: Game crashes, throws a deserialization error in `Player.log`, or spawns a spectator camera with no controllable aircraft.

## Test Scenario Design
- **Airframe**: `Fighter1` (FS-12 Revoker) placed at Maris Airport coordinates `(13045, 145, 19568)`.
- **Faction**: `"Boscali"`.
- **Graph**: `"Mission Start"` (Type: `None`) -> triggers `"Msg_Welcome"` (`ShowMessage`).
- **Loadout**: 20mm internal cannon + 2x AAM-2 missiles.

## Instructions to Run
1. Copy the entire folder `test_01_minimal_playable` to:
   `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option.
3. Open Missions -> User Missions -> Select `test_01_minimal_playable`.
4. Click Play.
