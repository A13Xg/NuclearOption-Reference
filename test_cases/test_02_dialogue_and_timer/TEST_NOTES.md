# Test Case 02: Dialogue Box & Timer Progression

## Test Objective
Verify the runtime execution of `DialogueBoxSavedObjective` (modal briefing pop-up) and subsequent chaining through `WaitTimeSavedObjective` (`WaitSeconds`).

## Hypothesis to Confirm / Deny
- **Confirmation Condition**:
  1. On mission spawn, an in-game modal popup appears with header "COMMUNICATIONS CHECK", body text describing the test, and a clickable button labeled "Confirm Uplink".
  2. Clicking "Confirm Uplink" closes the dialog and starts the 10-second timer.
  3. After exactly 10 seconds, a HUD broadcast message appears: "TIMER EXPIRED: 10 second delay successfully completed."
- **Denial Condition**: Dialog box freezes input, fails to dismiss on click, or timer fails to chain into HUD message.

## Instructions to Run
1. Copy folder `test_02_dialogue_and_timer` to:
   `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option.
3. Open Missions -> User Missions -> Select `test_02_dialogue_and_timer`.
4. Click Play and interact with the dialogue box.
