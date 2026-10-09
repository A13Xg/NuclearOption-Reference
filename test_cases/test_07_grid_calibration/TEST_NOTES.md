# Test 07: Grid Calibration

Purpose: pair known JSON coordinates with the in-game grid reference so the grid can be decoded.

## Run
1. Copy folder `test_07_grid_calibration` to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`.
2. Start the mission (Boscali, Fighter1 spawns at 7000 m, nothing hostile is armed).
3. Open the tactical map. You should see three groups: 25 lattice markers in a 5x5 pattern (L01 northwest corner, L05 northeast, L21 southwest, L25 southeast), 16 airbase markers, and 8 enemy IFV targets. Each marker is its own objective named with its ID (L01..L25, A01..A16), so each should be labeled individually.
4. Fill the last column below: the grid reference the game shows for each item (tell me the format if it differs from `Aa123`).
5. Tell me what did NOT appear (markers missing, only the first waypoint shown, targets hidden, etc.).

## Sheet
| ID | Kind | Name | JSON x | JSON z | In-game grid |
|---|---|---|---:|---:|---|
| L01 | lattice marker | | -30000 | 30000 | |
| L02 | lattice marker | | -15000 | 30000 | |
| L03 | lattice marker | | 0 | 30000 | |
| L04 | lattice marker | | 15000 | 30000 | |
| L05 | lattice marker | | 30000 | 30000 | |
| L06 | lattice marker | | -30000 | 15000 | |
| L07 | lattice marker | | -15000 | 15000 | |
| L08 | lattice marker | | 0 | 15000 | |
| L09 | lattice marker | | 15000 | 15000 | |
| L10 | lattice marker | | 30000 | 15000 | |
| L11 | lattice marker | | -30000 | 0 | |
| L12 | lattice marker | | -15000 | 0 | |
| L13 | lattice marker | | 0 | 0 | |
| L14 | lattice marker | | 15000 | 0 | |
| L15 | lattice marker | | 30000 | 0 | |
| L16 | lattice marker | | -30000 | -15000 | |
| L17 | lattice marker | | -15000 | -15000 | |
| L18 | lattice marker | | 0 | -15000 | |
| L19 | lattice marker | | 15000 | -15000 | |
| L20 | lattice marker | | 30000 | -15000 | |
| L21 | lattice marker | | -30000 | -30000 | |
| L22 | lattice marker | | -15000 | -30000 | |
| L23 | lattice marker | | 0 | -30000 | |
| L24 | lattice marker | | 15000 | -30000 | |
| L25 | lattice marker | | 30000 | -30000 | |
| A01 | airbase marker | Maris Airport | 13045 | 19568 | |
| A02 | airbase marker | K92 Highway Strip | 18756 | 12406 | |
| A03 | airbase marker | Dustbowl Highway Strip | 13326 | -7450 | |
| A04 | airbase marker | Sandrift Airbase | 27808 | -18910 | |
| A05 | airbase marker | Agrapol Airbase | -1131 | -26845 | |
| A06 | airbase marker | South Boscali General Aviation | -9895 | -6310 | |
| A07 | airbase marker | North Boscali Airbase | -18632 | 32049 | |
| A08 | airbase marker | Vigil Cay Naval Airbase | -33994 | -12111 | |
| A09 | airbase marker | Port Kellion Airbase | -14918 | 17441 | |
| A10 | airbase marker | Maris Airbase | 7767 | 6834 | |
| A11 | airbase marker | Agrapol City Airstrip | 672 | -16563 | |
| A12 | airbase marker | Escora Naval Base | 35795 | 17223 | |
| A13 | airbase marker | North Helicopter Airbase | 2956 | 34856 | |
| A14 | airbase marker | South Heli Base | 6844 | -35200 | |
| A15 | airbase marker | SWITCHBACK 1-1A | 13843 | 1914 | |
| A16 | airbase marker | SWITCHBACK 1-1B | 17439 | 2172 | |
| T1 | target (IFV) | near Agrapol hangar | -511 | -27784 | |
| T2 | target (IFV) | near Sandrift shelter | 27633 | -19315 | |
| T3 | target (IFV) | near Vigil Cay helipad | -34029 | -12464 | |
| T4 | target (IFV) | near K92 helipad | 18870 | 12762 | |
| T5 | target (IFV) | near Maris bunker | 12992 | 20310 | |
| T6 | target (IFV) | near North Boscali radar | -19068 | 32456 | |
| T7 | target (IFV) | near Dustbowl helipad | 13596 | -7918 | |
| T8 | target (IFV) | near South Boscali bunker | -10323 | -6496 | |
