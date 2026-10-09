# Test 08: Grid Calibration, Pass 2

Pass 1 placed markers exactly on suspected cell boundaries, so rounding decided the readout. These markers sit away from boundaries.

## Run
1. Copy folder `test_08_grid_calibration_2` to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`.
2. Start the mission and open the tactical map. Markers are named M01-M09, X01-X10, Z01-Z10.
3. Some markers are far out (about 79.5 km from the center). Report any that do not show, or whose grid reads oddly (blank, clamped, outside the map).
4. Fill the last column. Also tell me HOW you read each value (the label on the marker, or the cursor position when hovering).

## Sheet
| ID | Purpose | JSON x | JSON z | In-game grid |
|---|---|---:|---:|---|
| M01 | mid-cell / edge | -79500 | 79500 | |
| M02 | mid-cell / edge | 500 | 79500 | |
| M03 | mid-cell / edge | 79500 | 79500 | |
| M04 | mid-cell / edge | -79500 | 500 | |
| M05 | mid-cell / edge | 500 | 500 | |
| M06 | mid-cell / edge | 79500 | 500 | |
| M07 | mid-cell / edge | -79500 | -79500 | |
| M08 | mid-cell / edge | 500 | -79500 | |
| M09 | mid-cell / edge | 79500 | -79500 | |
| X01 | x boundary -60000 | -60150 | 500 | |
| X02 | x boundary -60000 | -59850 | 500 | |
| X03 | x boundary -30000 | -30150 | 500 | |
| X04 | x boundary -30000 | -29850 | 500 | |
| X05 | x boundary 0 | -150 | 500 | |
| X06 | x boundary 0 | 150 | 500 | |
| X07 | x boundary 30000 | 29850 | 500 | |
| X08 | x boundary 30000 | 30150 | 500 | |
| X09 | x boundary 60000 | 59850 | 500 | |
| X10 | x boundary 60000 | 60150 | 500 | |
| Z01 | z boundary 60000 | 500 | 60150 | |
| Z02 | z boundary 60000 | 500 | 59850 | |
| Z03 | z boundary 30000 | 500 | 30150 | |
| Z04 | z boundary 30000 | 500 | 29850 | |
| Z05 | z boundary 0 | 500 | 150 | |
| Z06 | z boundary 0 | 500 | -150 | |
| Z07 | z boundary -30000 | 500 | -29850 | |
| Z08 | z boundary -30000 | 500 | -30150 | |
| Z09 | z boundary -60000 | 500 | -59850 | |
| Z10 | z boundary -60000 | 500 | -60150 | |
