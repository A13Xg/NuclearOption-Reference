# test_09_grid_terrain_naval

Grid calibration on Terrain_naval (Ignus Archipelago). Unknown extents: markers span x +/-90 km, z +/-60 km.

## Run
1. Copy folder `test_09_grid_terrain_naval` to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`.
2. Start the mission and open the tactical map. Note which map loads (name or appearance) and the first thing you see.
3. Hover the cursor over each marker and read the grid at the bottom right. Report markers that do not appear or read oddly (blank, clamped, outside the map).
4. Also report the grid reference format if it differs from `Aa123`, and the top-left and bottom-right cells of the map if you can see them.

## Sheet
| ID | Purpose | JSON x | JSON z | In-game grid |
|---|---|---:|---:|---|
| X01 | x axis | -89500 | 500 | |
| X02 | x axis | -74500 | 500 | |
| X03 | x axis | -59500 | 500 | |
| X04 | x axis | -44500 | 500 | |
| X05 | x axis | -29500 | 500 | |
| X06 | x axis | -14500 | 500 | |
| X07 | x axis | 500 | 500 | |
| X08 | x axis | 15500 | 500 | |
| X09 | x axis | 30500 | 500 | |
| X10 | x axis | 45500 | 500 | |
| X11 | x axis | 60500 | 500 | |
| X12 | x axis | 75500 | 500 | |
| X13 | x axis | 89500 | 500 | |
| Z01 | z axis | 500 | -59500 | |
| Z02 | z axis | 500 | -44500 | |
| Z03 | z axis | 500 | -29500 | |
| Z04 | z axis | 500 | -14500 | |
| Z05 | z axis | 500 | 15500 | |
| Z06 | z axis | 500 | 30500 | |
| Z07 | z axis | 500 | 44500 | |
| Z08 | z axis | 500 | 59500 | |
| C01 | corner guess | -74500 | 34500 | |
| C02 | corner guess | 74500 | 34500 | |
| C03 | corner guess | -74500 | -34500 | |
| C04 | corner guess | 74500 | -34500 | |
