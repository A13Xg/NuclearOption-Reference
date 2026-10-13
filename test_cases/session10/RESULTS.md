# Session 10: sortie, spot and on-screen effects (played 2026-10-12)

Two missions from `tools/gen_session10.py`, flown and watched by the owner; read with `python tools/check_session.py session10` (`results.json`) and the replays. No exception in either log.

## s10_a_sortie (360 s)
- The player bought a COIN, spawned at Maris at about 128 s into the mission, flew toward the enemy tank and fired one AGM-48 at 224.4 s; the tank left the replay at 229.4 s. The player was back over Maris and landed at the end: still rolling at 10.7 m/s when the 360 s timer ended the mission, so the landing was not finished.
- `SpotUnit` completed at 193.8 s (marker): the aircraft was heading for the tank at about 240 m above the ground, 3.3 km away. In session 9 it never completed for a fly-over at 9,000 m. It completes when the player sees the unit.
- `SuccessfulSortie` with minimum 1 (additive false and true) and with minimum 0.1 never completed. The kill did not raise the rank (no 'rank up' line). The landing was not finished when the mission ended, so this run could not show what a finished sortie does; the earlier run (session 7) landed and stopped and minimum 1 still did not complete.

## s10_b_effects (90 s)
- Owner: the sky and light changed after the first message, the enemy tank showed on the map after the second, and the funds changed after the third: `GiveScore` with 5000 funds showed as $5.0b, so funds are counted in millions.
- Owner: the aircraft's heading jumped slightly when the weather changed. The two replays (and the headless run of session 9) show the same: from the moment of the outcome the heading went from 90.05 to about 97.7 degrees in 4 s and the roll to -1.8, in all three runs; the run with no `ModifyEnvironment` kept 90.05 for 85 s. Not an anomaly: the wind (speed 25, heading 0) pushes the aircraft.

## Consequences made
- Facts `obj.spot-range`, `out.environment-effect`, `out.reveal-effect`, `out.funds-units`, `obj.sortie-long`; components `action.environment`, `action.reveal`, `action.score` verified, `trigger.spot` partial; unknowns narrowed (`unk.spot`, `unk.effects`, `unk.environment`, `unk.sortie`).
- Open: what `SuccessfulSortie` needs (a finished landing, a parked aircraft, a rearm?), `ModifyFaction`.
