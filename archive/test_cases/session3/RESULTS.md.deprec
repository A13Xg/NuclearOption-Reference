# Session 3: AI landing, disabled airbase, author-made runway, drop, tasks (played 2026-10-08)

One mission, `s3_run` (`tools/gen_session3.py`), recording of 335 s (the user left before the planned EndGame at 420 s). Read with `python tools/check_session.py session3` plus track listings from `tools/acmi_objects.py` (positions and altitudes over time).

## AI aircraft: where they came to rest
"Came to rest" = last recorded position on the ground at the airbase or on the deck, then removed.

| Aircraft (loadout) | Start | Result |
|---|---|---|
| Fighter1 armed | Maris, 8 km out | at Maris 135.8 s |
| trainer armed + tail hook | Maris | at Maris 138.4 s |
| Fighter1 empty | Maris | circled, landed at Maris about 190 s (after the airbase was disabled at 130 s), removed 285.8 s |
| Multirole1 armed + hook | Maris | near Maris 100-140 s, then flew 36 km south-west and was rolling out on the author-made runway at 335 s |
| Multirole1 hook only | 3 km from FleetCarrier1 | on the carrier deck (alt 18 m), removed 139.7 s |
| Multirole1 armed + hook | same | on the carrier, removed 167.0 s |
| trainer armed + hook | same | on the carrier, removed 110.9 s |
| Multirole1 armed, no hook | same | did not land on the carrier; landed on the author-made runway (2315, -18993), removed 196.4 s |
| Fighter1 armed (no hook mount exists) | same | did not land on the carrier; landed at the end of the author-made runway, removed 269.2 s |
| Fighter1 armed, Fighter1 empty | 6 km from the author-made runway | landed on it at 157.4 s and 304.9 s |
| wave 2: Fighter1 armed and empty, spawned at 138.7 s after Maris was disabled at 130 s | 8 km from Maris | both flew straight to the author-made runway (still airborne at 335 s, 3 km short of it) without approaching Maris |

## Other observations
- Three aircraft appeared at the carrier deck at 146, 170 and 207 s (two Ifrit, one Compass), 31-40 s after the three aircraft that had landed on the carrier (session 6 showed that no aircraft is launched when none has landed). They dropped PAB-80LR bombs; an explosion at the enemy tank at 334.3 s removed it. They were not in the mission. (The user saw the tank destroyed and heard a sound they called an EW-25 laser tone; no EW1 aircraft is in the replay, so the sound is not explained.)
- Vehicles placed 60 m above ground: all four fell and rested within 5 s at ground level; the two with `holdPosition` true stayed, the two with false drove 4.4 km and 3.9 km by the end.
- Tasks: the waypoint objective completed at 233.6 s (task started at 190 s), ReachUnits and SpotUnit both completed at 264.2 s (SpotUnit at the moment it was started), CrashAircraft completed at 324.4 s, 1 s after the player's aircraft was destroyed at 323.4 s, 16 m from the enemy tank. The messages and markers worked.
- No exception in the log.

## Consequences made
- `registries/ai-ship-landings.json` lists Multirole1 and trainer on FleetCarrier1 with `needs_loadout_key`; `registries/ai-airbase-landings.json` has `seen_at_author_runway`; the validator uses both (an AI Multirole1 beside a carrier without its hook is flagged; Fighter1 beside an author-made runway is not).
- GUIDE section 4 and 6 and the rule `ai-aircraft-landing-not-observed` updated; the tail-hook item left `candidates/game-code-behaviours.md`.
- Not settled: EndGame; why the game launched its own aircraft when it did; whether `Disabled` also stops aircraft already committed (one landed, one left).
