# Friction report: tp_p3_strike_sonnet

- A mission with no fixed player aircraft (player buys at the airbase) fails INTENT on `player.faction` ("got None") and `difficulty` ("not rated"); both needed waivers. The docs only mention `waive` for deliberate differences, not this common requisition case. A faction fallback from the `player` block would remove one.
- `playerJoinAllowance` above the editor range (1225) warns; the plan said "enough for a bomber" without saying the cap. Not documented in REFERENCE.md.
- The plan's "reveal all units" and the owner's prompt ("ONLY reveal the bunkers") disagree for mission 3.
- Brief `sites[].at` takes the group id (`Bunkers`), not a member (`Bunkers_1`); the error was clear, but the REFERENCE example only shows a unit id.
- `log start` created the run under `_unassigned\tp-p3-strike-sonnet`, not under the mission's name, since no mission existed yet; harmless.
- Chaining message, dialogue, objective, dialogue needs an empty `do: []` event for the first dialogue; it worked but is not shown in any example.
