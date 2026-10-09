# Grid reference calibration results (tests 07-10)

The grid system in `world/coordinates.json` and `tools/grid.py` comes from these readings. The mission files of the four tests served their purpose and were removed; they are in the git history (commit 07477f4).

## Test 08 Results: Grid Calibration (Terrain1)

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

## Test 09 Results: Grid Calibration (Terrain_naval / Ignus Archipelago)

Date: 2026-10-06. Method: hover the cursor over each marker and read the grid at the bottom right of the map.

## Readings reported
| Item | JSON x | JSON z | Read |
|---|---:|---:|---|
| X07 (player spawn) | 500 | 500 | Hj120 |
| C01 (marker) | -74500 | 34500 | Ef45 |
| Top-right map corner cell | n/a | n/a | Aa239 |
| Bottom-left map corner cell | n/a | n/a | Pj00 |

Fits a grid of 240 columns by 160 rows. With 1000 m cells: x from -120000 to +120000, z from -80000 to +80000, centered on (0, 0). Both interior markers match that prediction exactly (X07 -> Hj120, C01 -> Ef45).

## Airfield near C01 (cursor readings)
North Ed43, south Ei45, west Ef42, east Eh46; the airfield is angled, not symmetrical, not aligned to the axes.
ACMI native buildings at that airfield span U -77506..-74818 and V 32321..35000 (columns 42..45, rows 45..47 under the 1000 m grid), consistent with the readings (runway extends beyond the buildings).

## ACMI cross-checks (replay 2026-10-06T19-11-15, MapId NuclearOption.Terrain_naval)
- lon/lat to meters: 111319.45..111319.53 m per degree, the same constant as Terrain1.
- Player spawn recorded at U=500 (mission x=500).
- Native objects span U -77506..74954, V -33518..35000.

## Confirmation markers (reported, matched predictions exactly)
| Marker | JSON x | JSON z | Read |
|---|---:|---:|---|
| X01 | -89500 | 500 | Hj30 |
| X13 | 89500 | 500 | Hj209 |
| Z01 | 500 | -59500 | Nj120 |
| Z08 | 500 | 59500 | Ca120 |

## Not read
X02-X06, X08-X12, Z02-Z07, C02-C04.

## Test 10 Results: Default Map Key

Date: 2026-10-06. Mission with `MapKey` `{"Type": "None", "Path": ""}`.

Result (reported): the map that loads is Heartland, i.e. `Terrain1`. The only maps in the game are Heartland and Ignus Archipelago (reported).

Marker-by-marker grid readings were not recorded; the map identity makes the `Terrain1` grid apply.
