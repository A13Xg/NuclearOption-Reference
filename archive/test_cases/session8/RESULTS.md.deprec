# Session 8: play-test of the compiler (played 2026-10-09)

Five missions compiled by `tools/nomlib/compile.py` from `tools/gen_session8.py` (the chain check and four patterns), played with no input; read with `python tools/check_session.py session8` (`results.json`) and the replays. No exception in any log; all five loaded and ran to their end.

## Timers and triggers (s8_a_chain)
- Replay clock vs timer: an event N seconds after its start appears at about 1.0 + 1.02 N s in the replay in every run (10 s -> 11.2, 20 -> 21.4, 40 -> 41.8, 60 -> 62.2, 30 -> 31.6, 90 -> 92.8). The offset is not constant: it grows about 0.02 s per second.
- A `WaitSeconds` started by another event counts from its own start: A (20 s from Mission Start) spawned M_a at 21.4 s, B (20 s after A) spawned M_b at 41.8 s, C (20 s after B) spawned M_c at 62.2 s. Settles `unk.wait-after-activation`.
- A `DestroyUnits` that is started by the same event that spawns its target (T spawned at 10 s, objective started then) did not complete at once; the unit placed by it appeared at 31.6 s, 1 s after T was removed by `RemoveUnit` (T left the replay at 30.6 s). Settles the part of `unk.destroy-heldback` where the objective is started with or after the spawn.
- `CompleteOtherObjective` with `CompleteAny` over two timers (15 s and 45 s) fired at 16.3 s (the first), with `CompleteAll` at 46.9 s (the last). Both at the same moment as the targeted timer, no extra delay. Narrows `unk.complete-orders` (timers only; `CompleteSome` and `InOrder` not run).
- The `End` timer at 100 s ended the mission, replay 102 s.

## Waves (s8_b_waves)
- Waves appeared at 31.6, 62.2 and 92.8 s (30, 60, 90 s on the drift above), two tanks each.
- WaveA_2 fell from 80 m to 21 m within 2 s of appearing and was removed at 35.5 s (no destroyed message); WaveA_1 stayed where it was and never drove. Waves B and C drove (about 1,000 m and 440 m in the time left). The WaveA site had 37 m (A_1) and 43 m (A_2) of height relief within 60 m; B 30-34, C 50-53 (they drove), so relief alone does not predict it. The pattern now uses flat sites (relief 6 m or less) and the compiler warns on relief above 25 m.
- The mission ended at 136 s with the 130 s timer.

## Carrier (s8_c_carrier)
- The armed hooked Multirole1 (Hook1) and the hooked trainer (Trainer1) came down to the deck (speed to 0 at 18-19 m) and left the replay at 139.3 s and 117.2 s. The unarmed hooked Multirole1 (Hook2) was still airborne at 204 s.
- No aircraft appeared on the deck after the landings (65 s and 87 s of recording left), in a mission with no hostile unit. In session 7 the relaunch came 50 s after a landing with an enemy tank present, and no relaunch followed the second landing 85 s before the end. Consistent with `unk.relaunch-enemy`, not proof.

## Naval (s8_d_naval, Ignus)
- Both destroyers sailed their route from x -20,000 to about x -18,400 (route end -18,500) in 150 s (about 1,600 m of path), still moving at the end.

## Airbase defense (s8_e_defense)
- A Primeva APC with a tank escort, placed at 62.2 s about 300 m from Maris Airport (hold true), captured the Boscali-owned airbase: the log shows `Removing airbase airbase_city from BoscaliHQ`, `Adding airbase airbase_city to PrimevaHQ`, `AIRBASE TOTAL CAPTURE 210`, then `FinishGame Victory` 126.9 s after load (about 3 s after the capture if the 3 s delay is counted; the capture came about 55-60 s after the placement). Capture by Primeva works as capture by Boscali did, but took about a minute where the earlier runs took 3 s (other airbase, other defense).
- The `Held` event (`DestroyUnits` Taker) did not fire: the APC stayed in the replay to the end.
- The `Lost` event was for Primeva with `EndGame` `Defeat`; the game logged `FinishGame Victory` for the Boscali player. So the end type is read from the side of the objective's faction. The compiler now writes the opposite type for an event `for` the other faction, so that `end.result` is always what the player sees (inferred for Victory in an enemy objective; the Defeat case was run).
- The tank escort destroyed the airbase's Helipad building (message `Has been destroyed.` at 91.8 s, a burst of shells removed from 76 s on): units on `hold` shoot buildings of the other faction in range.

## Consequences made
- Facts `time.drift`, `obj.wait-chain`, `obj.destroy-spawned`, `obj.complete-any-all`, `obj.capture-primeva`, `out.endgame-side`, `ai.carrier-landing`, `spawn.rough-ground`, `ai.hold-fires-buildings`; unknowns narrowed or removed (`unk.wait-after-activation`, `unk.endgame-defeat`, `unk.destroy-heldback` narrowed, `unk.complete-orders` narrowed).
- Compiler: end result is the player's view; warning for rough ground; graph note about a spawn and a destroy objective started together removed.
- Patterns: `timed_waves` on flat sites; `airbase_defense` keeps its spec: `Lost` says Defeat as the player sees it, and the compiler now writes Victory in the Primeva objective (the type that was run, Defeat, gave the player a Victory). Not yet run in this form.
- Open: `CompleteSome`, `InOrder` with several targets; `DestroyUnits` whose target is spawned later than the objective starts; what makes a relaunch happen.
