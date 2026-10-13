# Session 16: carrier response to a stationary vehicle, a persistent aircraft and no enemy (headless, 2026-10-12)

## Question

After an AI aircraft has landed on a carrier, does an enemy that appears later (a stationary armed vehicle, or an aircraft that stays alive for 100+ s) cause a replacement aircraft to launch? Session 15 could not tell for aircraft because its enemy was destroyed after 18.6 s.

## Setup

The same carrier and aircraft in each mission as in session 15: a stationary Boscali FleetCarrier1 and one armed, hooked Boscali Multirole1 started 3 km away. The mission ended at 330 s. Each run loaded without exceptions, reached Victory at 330 s and had no player-aircraft altitude-drop warning.

| Mission | Enemy | Aircraft removed at the deck | Enemy in the replay |
|---|---|---:|---|
| `s16_a_enemy_vehicle` | Primeva MBT1, `holdPosition` true, spawned at 160 s | 156.2 s | appeared 163.2 s, stationary to the end (about 180 s) |
| `s16_b_enemy_air` | Primeva Fighter1 (armed) spawned at 160 s, with a Primeva `ReachWaypoints` objective started at the same time | 170.1 s | appeared 163.2 s, destroyed 262.5 s (about 99 s) |
| `s16_c_control` | none | 169.0 s | none |

In none of the three runs did any aircraft other than the player aircraft and the placed Multirole1 appear: no replacement launched, in about 187 s after the landing (vehicle) and about 173 s (aircraft and control). Earlier observed relaunches came 31-50 s after a landing.

## Other observations

- The Primeva Fighter1 was not ejected at 18-21 s: with an active Primeva position objective it flew for about 99 s, 31 km along its path, so the objective keepalive works for the Primeva faction and for more than the 60 s seen in session 14.
- At 214.2 s three missiles (two MMR-S3 and one RAM-45) were launched from the carrier's position; the enemy was destroyed 48 s later. The replay records neither targets nor which weapon destroyed it, so the carrier shooting it down is the likely reading, not shown.
- The landing came at 156-170 s here against 137.7 s in session 15 with the same placement; in run B it came 7 s after the enemy appeared, so the enemy was already present when that aircraft came to rest. The landing time varies by about 30 s between identical starts.

## Finding and limits

In this setup neither a stationary armed Primeva tank nor an armed Primeva Fighter1 that stayed alive 99 s produced a replacement launch after the landing, and the control with no enemy produced none either. An enemy appearing after the landing is therefore not enough, for these two classes, to launch a replacement. This does not explain the launches in sessions 7 and 9. They differ from these runs in having more than one aircraft landing, and in session 7 the enemy tank appeared at 110 s, at or before each of the three landings (110.9, 139.7 and 167.0 s). Which of those matters (an enemy present at the landing, a later landing, several landed aircraft, or the tank's position) is not separated by any run so far: see `unk.relaunch-enemy`.

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
