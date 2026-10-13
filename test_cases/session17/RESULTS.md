# Session 17: what launches an aircraft from a carrier (headless, 2026-10-12)

## Question

Sessions 7 and 9 saw a new aircraft on a carrier deck 8.7-8.8 s after a second hooked aircraft landed with an enemy tank present; sessions 8, 15 and 16 saw none after one landing, or after two landings with no enemy. Is a second landing with an enemy present the trigger, or is it a turnaround after the first landing? Can an aircraft be put on the deck by a trigger?

## Setup

The same carrier, hooked Multirole1 and stationary Primeva MBT1 site as session 16. The tank was spawned by a timer at 60 s (it appeared at 61.2 s), before any landing. Each run loaded without exceptions and had no player-aircraft altitude-drop warning.

| Mission | What was set up | Observation |
|---|---|---|
| `s17_a_two_landings` | tank, two hooked Multirole1 (3 km and 9 km out) | landings at 156.6 and 302.3 s; a new KR-67 appeared on the deck at 311.1 s, **8.8 s after the second landing**, and was flying at the end (330 s) |
| `s17_b_one_landing` | tank, one hooked Multirole1 | landing at 149.8 s; nothing appeared in the following 192 s |
| `s17_c_deck_spawn` | no enemy, no landing; a hooked Multirole1 named in a `SpawnUnit` outcome at 60 s, placed at the deck position where relaunched aircraft first appeared, 19 m high, speed 0 | appeared at 61.2 s on the deck (19 m); it stayed there (speed 0.2) and was destroyed at 119.7 s, 58 s later; it did not take off. The cause is not recorded |

## Finding and limits

- With a tank present, a launch followed a **second** landing by 8.8 s (A), as in sessions 7 (8.8 s) and 9 (8.7 s). One landing with the tank present produced none in 192 s (B), so the launch is not a turnaround after the first landing. Session 8 (two landings 22 s apart, no enemy) produced none. Together: a launch needs an enemy and a second landing. Seen with a stationary MBT1 only; the enemy was present before both landings here; other enemy classes, ranges and whether the second aircraft must land after the enemy appears are untested.
- Sessions 15 and 16 (one landing, enemy appearing afterwards: aircraft, tank or none) are consistent with this.
- The replay does not show the loadout or the cause of the launch; the launched aircraft was a KR-67 (the type that landed).
- An aircraft named in `SpawnUnit` can be placed on a carrier deck and stays there, but nothing made it take off in 58 s; it was then destroyed (likely its pilot leaving, as `ai.eject`, not shown). Spawning on the deck is not a way to launch an aircraft; spawning one in the air is (sessions 15, 16).

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
