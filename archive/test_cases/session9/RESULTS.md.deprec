# Session 9: completion orders, endings, relaunch, other airbases (run headless 2026-10-09)

Eight missions from `tools/gen_session9.py`, run by `tools/headless.py` (the game's own launch options `-batchmode -nographics -autoHost -mission NAME`; the local player joins Boscali and takes the idle player aircraft; no input). Read with `python tools/check_session.py session9 --log <headless log>` (`results.json`). No exception in any log. The replay clock reads about 1.0 s + 2% more than the timers (session 8).

## Completion orders and objective behaviour (s9_a_orders)
- `CompleteSome` (50%) over four timers (10, 20, 30, 40 s) fired with the second one (marker at 21.4 s).
- `InOrder` over timers 10 then 20 s fired with the second (21.4 s). Over 30 then 10 s (wrong order) it fired with the later one (31.6 s): the order was not enforced for timers that finish by themselves.
- `DestroyUnits` started at the start with a target spawned at 30 s and removed at 50 s: it did not complete at the start; it completed at 52.0 s, 1 s after the removal (X appeared at 30.6 s, left at 51.0 s). A not-yet-spawned unit is not counted as destroyed, so the compiler no longer requires `after` for it.
- A `WaitSeconds` of 30 s started at 0 and started again at 10 s fired once at 30 s: starting an active objective does nothing.
- A `SpawnUnit` outcome (Y) listed by timers at 10 and 20 s with a `RemoveUnit` at 15 s: Y appeared at 11.2 s and left at 15.3 s; it did not appear again at 20 s. Inconclusive (a removed unit may not come back).

## Sortie and SpotUnit (s9_b_sortie)
- `GiveScore` (player score 5, faction score 5) at 10 s raised the player's rank from 0 to 1 (log). `SuccessfulSortie` with minimum score 1 (additive false or true, started at 0; additive false started at 60 s) never completed in 100 s. With minimum 0 started at 60 s it completed at once (62.2 s).
- `SpotUnit` on an enemy tank under the flight path (passed overhead at about 40 s, 9,000 m up) and on one 16 km away, each started at 0 and at 60 s, never completed.

## Endings (s9_c, s9_d, s9_e)
- `EndGame` Defeat in a Boscali objective at 15 s: `FinishGame Defeat`. `EndGame` Victory in a Primeva objective at 15 s: `FinishGame Defeat`. With session 8 (Defeat in a Primeva objective: Victory) the end type is read from the side of the objective's faction, in both directions.
- The compiled `airbase_defense` (Lost event for Primeva, `end Defeat` as the player sees it, compiled to Victory) ended as `FinishGame Defeat` at 123.1 s after load; Taker and Escort appeared at 61.2 s. The compiler flip works.

## Effects (s9_f_effects)
- The log shows `Player rank up old=0 new=6` 10 s into the mission: `GiveScore` with player score 500 raised the rank to 6. Nothing else was logged for `ModifyEnvironment`, the message or the funds; the screen was not watched (headless).

## Carrier relaunch (s9_g_relaunch)
- R1 (armed, hooked Multirole1 from 3 km) landed at 150.7 s; nothing appeared on the deck for 104 s. The enemy tank appeared at 255.0 s, R2 (from 6 km) landed at 256.4 s and a new KR-67 Ifrit appeared on the deck at 265.2 s. With session 8 (no launch 65 s and 87 s after landings without an enemy) the carrier launch followed the appearance of an enemy; session 7 (enemy present before the landing) launched 50 s after the landing.

## Other airbases (s9_h_bases)
- Seven armed Fighter1, one 5 km west of each Heartland airbase except Maris, all seven given to Boscali. All landed: Sandrift Airbase took three (its own at 117.9 s and the ones placed at Dustbowl at 164.4 s and K92 at 172.6 s), Vigil Cay Naval Airbase two (its own at 167.7 s and the South Boscali one at 199.2 s), Agrapol Airbase one (207.9 s), North Boscali Airbase one (on the ground at 139 m altitude, rolling at 3 m/s when the recording ended at 252 s). K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation were not used.
- Five new FS-12 fighters the mission did not place appeared at North Boscali Airbase (168.3, 173.4, 178.5, 204.0 and 209.1 s), with no enemy unit in the mission; two were still on the ground at the end.

## Consequences made
- Facts `obj.complete-some`, `obj.complete-inorder`, `obj.destroy-late`, `obj.double-start`, `obj.sortie-score`, `obj.spot-fly-over`, `out.givescore-rank`, `out.endgame-both-ways`, `ai.native-landings-heartland`, `ai.airbase-relaunch`, `ai.carrier-relaunch-enemy`; unknowns removed (`unk.double-start`, `unk.endgame-own-defeat`, `unk.destroy-heldback`, `unk.complete-orders`, `unk.other-bases`) or narrowed (also `unk.multi-target`: DestroyUnits, CaptureAirbase and ReachWaypoints with several targets were not run) (sortie, spot, effects, relaunch, outcome-twice); new `unk.airbase-choice`.
- Compiler and graph: no `after` needed for a `destroyed` trigger on a later-spawned unit; `end` verified. Registry `ai-airbase-landings.json` gained Vigil Cay, Agrapol and Sandrift.
- `tools/headless.py` runs missions without a window or input; `acmi_objects.read_text` falls back to the raw `.acmi` when the zip is empty.
- Still unknown: what `SuccessfulSortie` and `SpotUnit` need, `ModifyFaction`, `ModifyEnvironment` and `RevealUnit` effects, the economy, AI aircraft orders, why some airbases were not chosen.
