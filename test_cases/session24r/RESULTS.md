# Session 24r: rerun of the keep mission with the player unarmed (chunk HL-1)

Mission `s24_a_targets`, identical to session 24 except the player aircraft has no weapons. Run headless, 2026-10-13, 145 s replay.

## What was seen

- **Aircraft destroy:** `TGT_AIR` removed (last record 18.7 s), marker at 19.4 s. Predicted 20 s.
- **Ship destroy:** the frigate `TGT_SHIP` removed (last record 40.6 s, removal line in replay), marker at 40.8 s. Predicted 40 s.
- **Friendly vehicle:** `FRIEND` removed (last record 81.4 s, removal line), marker at 81.6 s. Predicted 80 s. Losing your own vehicle completes a destroy objective.
- **Built-in shelter by game name (`<MAP_UNIT>++shelter1`):** no completion marker near 60 s, no removal record for any building. The objective did not complete. **Not settled:** whether the game removed the shelter without recording it, or the name did not resolve.
- **Controls:** `TGT_STAY` and `TGT_HID` stay on the map, no markers. As predicted.
- **Hidden objective:** no effect on any other objective, as predicted.
- **End of run:** Defeat at about 139 s on the replay clock (`FinishGame Defeat` at 145 s). The player aircraft was unattended with no control input, descended steadily from about 8.7 km above ground at 6 s, and reached ground level at about 139 s. The aircraft crashed; it was not hit (no damage records).
- **Frigate weapons:** the frigate launched two NL-98 missiles, at 5.1 s and 28.6 s.

## What it means for the framework

- An unattended player aircraft flies into the ground. Missions that rely on it must end before that, or keep it airborne.
- A friendly-vehicle removal completes a destroy objective.
- Built-in building names are unresolved (see session 24s).

Raw data: `headless.json`, `results.json`, `plan.json`. Replay: `2026-10-13T20-40-03_s24_a_targets_Terrain1.acmi`.
