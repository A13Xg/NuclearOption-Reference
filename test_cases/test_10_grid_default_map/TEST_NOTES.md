# test_10_grid_default_map

Grid calibration with MapKey None (default map). Same 3x3 as Terrain1 pass 2, to see which map loads and whether the grid matches.

## Run
1. Copy folder `test_10_grid_default_map` to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`.
2. Start the mission and open the tactical map. Note which map loads (name or appearance) and the first thing you see.
3. Hover the cursor over each marker and read the grid at the bottom right. Report markers that do not appear or read oddly (blank, clamped, outside the map).
4. Also report the grid reference format if it differs from `Aa123`, and the top-left and bottom-right cells of the map if you can see them.

## Sheet
| ID | Purpose | JSON x | JSON z | In-game grid |
|---|---|---:|---:|---|
| D01 | Terrain1-style 3x3 | -79500 | 79500 | |
| D02 | Terrain1-style 3x3 | 500 | 79500 | |
| D03 | Terrain1-style 3x3 | 79500 | 79500 | |
| D04 | Terrain1-style 3x3 | -79500 | 500 | |
| D05 | Terrain1-style 3x3 | 500 | 500 | |
| D06 | Terrain1-style 3x3 | 79500 | 500 | |
| D07 | Terrain1-style 3x3 | -79500 | -79500 | |
| D08 | Terrain1-style 3x3 | 500 | -79500 | |
| D09 | Terrain1-style 3x3 | 79500 | -79500 | |
