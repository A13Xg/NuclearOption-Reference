# test_03 results

Mission: a player Boscali Fighter1; objective "Destroy_Enemy_Truck" (DestroyUnits, target a Primeva Truck2-FT); its outcome SpawnUnit names two Primeva Fighter1 (Reinforcement_Fighter_1 and _2) plus ShowMessage outcomes.

The mission file in this folder (`test_03_unit_destruction_and_spawn.json`) is the LAST version, edited after the runs to use the display name Spearhead for the truck, which is not a unit key. The version that was run on 2026-10-05 between 17:05 and 17:08 is `as_run/test_03_unit_destruction_and_spawn.as_run.json` (git commit 32fc847, vehicle type Truck2-FT). Replays: five `*test_03*` files in the game's Replays folder (archived copies in the evidence archive).

Read with `tools/acmi_check.py test_03 --nth 1` (replay `2026-10-05T17-08-43`, 53.0 s):
- The player Fighter1 is in the replay from 1.2 s.
- The two Primeva Fighter1 named in the SpawnUnit outcome are first recorded at 12.4 s, not at 1.2 s: units named in a SpawnUnit outcome are not present at the start.
- The truck (a Primeva MSV Fuel Tanker, the DestroyUnits target) is recorded from 1.0 s to 11.6 s and then not again; there is no destroyed message for it. The reinforcements appear 0.8 s after its last record. So the outcome fired when the target stopped existing; that the objective counts a removed unit as destroyed is the inference, since objective state is not recorded.
- The reinforcements were destroyed at 30.2 s and 48.8 s in combat with the player.
Not shown: the ShowMessage and Mission Start outcomes' effects (messages are not recorded), and what the objective panel showed.
