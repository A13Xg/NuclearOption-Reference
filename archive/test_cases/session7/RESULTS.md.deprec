# Session 7: why nothing moved, relaunch, sortie (played 2026-10-09)

Four missions from `tools/gen_session7.py`; read with `python tools/check_session.py session7` (`results.json`). No exception in any log.

## Why the vehicles did not move in session 6: the empty waypoint label
- In s7_a and s7_c the vehicles whose waypoints carry the editor's label `Unit Spawn` drove (V_wp: 1,597 m of path in 100 s in s7_a; 4,424 m in 265 s in s7_c) and the ships sailed (846 m in 100 s). In s7_c the vehicle whose waypoints had an empty label (`V_wp_empty`) did not move at all, exactly as in session 6, where every waypoint had an empty label and the log held 41 `NullReferenceException ... GroundVehicle.CheckObstacles` lines.
- A vehicle with `holdPosition` false and no waypoints stayed where it was in s7_a, s7_b, s7_c and s6_a (0 m). The two vehicles dropped from 60 m in session 3 drove away, so that movement may come from the fall.
- A road or a sea lane along the route had no visible effect: both ships covered 846 m in 100 s with and without a sea lane; the tank with the road made 1,378 m of path (net 1,111 m) and the one without 1,460 m (net 1,433 m), a difference that could come from the terrain.
- Not the cause: the airbase capture (vehicles moved in s7_b after the capture), the neutral units.

## Capture
s7_b: one APC with the default capture strength beside K92 Highway Strip (Primeva, defense 1, range 1500 m) captured it: the `CaptureAirbase` marker appeared at 3.1 s, as with two APCs in session 6.

## Relaunch (s7_c)
Four armed hooked Multirole1 started 3, 9, 15 and 21 km from the carrier. The 3 km one landed (removed at 138.5 s) and a new KR-67 Ifrit appeared at the deck at 188.7 s (50 s later); it launched no weapon before the recording ended at 265 s. The 15 km one landed at 179.9 s and nothing appeared after it. The 9 and 21 km ones were still airborne at 265 s. The enemy vehicle appeared at 113 s, before the first landing, so the run cannot say whether an enemy is needed. No weapon was launched.

## Sortie (s7_d)
The player spawned a Cricket at Maris at 31.6 s, fired one AGM-48 at 92.8 s; the enemy tank was removed at 100.1 s and the `DestroyUnits` marker appeared at 101.0 s. The aircraft landed at Maris and stopped (replay to 367 s). The `SuccessfulSortie` objective with `minimumScore` 0 completed at the start (marker at 1.0 s); the two with `minimumScore` 1.0 (additive false and true) never completed.

## Consequences made
- New rule `waypoints-have-a-label` (error), `mission_builder.waypoint()` (refuses an empty label), GUIDE sections on orders, capture, relaunch and sortie.
- Open: whether an enemy is needed for the relaunch and what the relaunched aircraft carry; what `SuccessfulSortie` needs (a rearm at the service point? a different score?); whether a road changes a tank's route.
