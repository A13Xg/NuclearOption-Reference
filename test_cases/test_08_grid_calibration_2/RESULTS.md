# Test 08 Results: Grid Calibration (Terrain1)

Date: 2026-10-06. Method: hover the cursor over each map marker and read the grid at the bottom right of the map.

| Marker | JSON x | JSON z | Read |
|---|---:|---:|---|
| M01 | -79500 | 79500 | Aa00 (marker in the center of the cell) |
| M02 | 500 | 79500 | Aa80 |
| M03 | 79500 | 79500 | Aa159 |
| M04 | -79500 | 500 | Hj00 |
| M05 | 500 | 500 | Hj80 (marker in the center of the cell; cursor anywhere in the cell still reads Hj80) |
| M06 | 79500 | 500 | Hj159 |
| M07 | -79500 | -79500 | Pj00 |
| M08 | 500 | -79500 | Pj80 |
| M09 | 79500 | -79500 | Pj159 |

Pass 1 (test_07, markers on multiples of 1000, cursor readout): L01 Ej50, L05 Fa109, L21 La50, L25 La109, spawn (0, 0) Ia80 then Hj80 when moving north. Readings at exact cell boundaries differ by one cell between markers at the same coordinate, so pass 1 was used only to confirm orientation and scale.

Not tested: X and Z boundary-pair markers (cursor precision is coarser than the 300 m pair spacing), Terrain_naval, positions outside the grid.
