# Session 6: orders, roads, neutral units, capture, relaunch, sortie, Ignus (played 2026-10-09)

Four missions from `tools/gen_session6.py`; read with `python tools/check_session.py session6` (`results.json`) and track listings. The player gave no yes/no answers for the two screen messages, so the markers in the replay are the evidence.

## s6_a_orders (173 s)
- **No vehicle and no ship moved**: path 0 m for all six vehicles (including `V_free`, which drove 4 km in session 3 with the same fields) and 3-4 m for the three ships. The log holds 41 `NullReferenceException in SlowUpdate ... GroundVehicle.CheckObstacles` lines. Mission-level differences from session 3: a road and a sea lane in `missionSettings`, waypoints on some units, an airbase that was captured at about 3 s, neutral units. The cause is not known; session 7 separates them.
- **Neutral units**: vehicles and ship appear with the coalition Neutral. The neutral AI Fighter1 (empty loadout, no airbase for anyone) was destroyed at 46.8 s; the Boscali one at 20.0 s.
- **Capture**: the log reads `Removing airbase highwaystrip2 from PrimevaHQ`, `Adding airbase highwaystrip2 to BoscaliHQ`, `AIRBASE K92 Highway Strip TOTAL CAPTURE 336`; the marker `M_capture` of the `CaptureAirbase` objective appeared at 3.1 s. Both APCs were within range; which one captured is not known.

## s6_b_launch (265 s)
No aircraft was launched by the game at any time: the only aircraft in the replay is the player's. A Boscali FleetCarrier1 and Maris Airport existed and an enemy vehicle was spawned at 102 s. Together with session 3 (where three aircraft that had landed on the carrier reappeared 31-40 s later), this points to relaunch of landed aircraft, not to spontaneous launches. Not yet tested: the same with and without an enemy.

## s6_c_sortie (367 s)
The player picked Boscali, spawned a CI-22 Cricket at Maris (43.9 s), took off at about 100 s, flew a loop up to 860 m and landed at Maris at about 325 s, then stood still. The marker of a `SuccessfulSortie` objective with the editor-like values `minimumScore` 0 and `additive` false was present at 1.0 s: the objective completed at the start with no flight, so those values test nothing.

## s6_d_ignus (153 s)
- An airbases entry for City Airport (Ignus) given to Boscali works: both Fighter1 (armed, empty), placed 8 km out, were on the ground at the airbase by 102-127 s (altitude 10 m).
- A Multirole1 with its tail hook landed on the FleetCarrier1 placed in open water (last altitude 18 m at the carrier's position, 152 s). A Fighter1 beside the carrier headed for City Airport instead.
- Both ships (FleetCarrier1, Destroyer1) survived and stayed in place. No exception.

## Consequences made
- `registries/airbases.json` lists Ignus as a map on which an airbases entry was run; `registries/ai-airbase-landings.json` has City Airport / Fighter1; tests updated.
- GUIDE: relaunch of landed aircraft (replacing the "launches by itself" reading), capture, neutral AI aircraft, Ignus.
- Open, carried into session 7: why nothing moved in s6_a; whether the relaunch needs an enemy; what `SuccessfulSortie` needs.
