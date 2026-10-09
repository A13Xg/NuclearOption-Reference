# Block 7 game runs

All missions are already in the game's Missions folder. For each: start it as Boscali unless the note says otherwise, wait the time given, exit. I read the replay and Player.log myself; the "tell me" items are what I cannot see.

| # | Mission | Wait | Tell me |
|---|---|---|---|
| 1 | test_18a_both_unjoinable | until you know | Is it listed? Can it start? Which faction can you pick? Do you spawn in the Player Fighter1? Then open it in the editor: are both factions marked Prevent Joining? |
| 2 | test_18b_reversed_thresholds | 20 s | FIRST open it in the editor: what do the two Nuclear Threshold sliders show (2000 and 1000?). Close without saving. Then start it; any error? |
| 3 | test_19_buildings_scenery | 30 s | Any error or failure to load? |
| 4 | test_20_ships_shore | 60 s | Optional: did any ship look beached or sunk, did vehicles in the water float or sink? |
| 5 | test_21_precluding_loadouts | editor, then 20 s | In the EDITOR, for each aircraft, the loadout on every station (which are empty); see its TEST_NOTES.md for the list |
| 6 | test_22a_ai_variants | 60 s | Anything visible (explosions, warnings) |
| 7 | test_22b_ai_limit0 | 60 s | same |
| 8 | test_22c_ai_single | 60 s | same |
| 9 | test_22d_ai_no_player | 60 s (no aircraft for you; just wait) | same |
| 10 | example_units | 60 s | Does it start; do you spawn in the Player; do the vehicles, ships and container look right? |

Order does not matter. If a mission fails to load, tell me which and read me the first error line shown.
| 11 | test_21b_exclusive_singles | editor only | Follow-up to test 21: the loadout on every station of its 12 aircraft (list in its TEST_NOTES.md) |
| 12 | test_23a_ai_ships | 120 s | AI aircraft near each of the 8 ship types. Do you see any aircraft landing or ejecting? |
| 13 | test_23b_ai_no_ships | 120 s | Control: the same aircraft with no ships |
| 14 | test_24a_maris_full | 150 s | 13 AI aircraft near Maris Airport (Boscali-owned, entry exactly as the editor saved it). Any load error? Do they land or eject? |
| 15 | test_24b_maris_minimal | 150 s | Same with only IsOverride, faction and UniqueName in the airbase entry. Any load error? |
| 16 | test_24c_no_airbase | 150 s | Control: no airbase entry |
| 17 | test_24a_maris_full (again) | 300 s | Longer run: lets the aircraft that were still flying at 186 s finish; nothing to report |
| 18 | example_units (again) | 200 s | The example now has Maris Airport owned by Boscali and the AI fighter heading for it; do you spawn, and does the AI fighter land? |
| 19 | test_25a_objective_boscali | 90 s | Prediction test from the game code: Boscali Reach Waypoints objective, no airbase. Any load error? What does the objectives panel show? |
| 20 | test_25b_no_objective | 90 s | Control |
| 21 | test_25c_objective_primeva | 90 s | Objective belongs to the other faction |
