# Session 15: carrier response to an enemy aircraft (headless, 2026-10-12)

## Question

Does a newly appearing enemy aircraft trigger a carrier-launched replacement aircraft after an AI plane has landed?

## Setup and observations

One armed, hooked Boscali Multirole1 approached a stationary Boscali FleetCarrier1 from 3 km away. A Primeva Fighter1 was spawned at mission time 250 s; no hostile unit existed before then. The mission ended at 320 s.

| Event | Replay time | Observation |
|---|---:|---|
| R1 landed | 137.7 s | Removed at deck altitude (18 m); no replacement aircraft appeared before the enemy spawn |
| Enemy Fighter1 appeared | 255.2 s | Present as an enemy fixed-wing aircraft |
| Enemy Fighter1 destroyed | 273.8 s | About 18.6 s after appearance |
| Mission ended | 322.8 s | Victory; replay continued to 333.1 s |

No replacement aircraft appeared on the carrier through the end of the replay, 78 s after the enemy aircraft appeared. The original KR-67 Ifrit was the only carrier-compatible aircraft in the replay. The run loaded without exceptions and had no player-aircraft altitude-drop warning.

## Finding and limits

In this setup, an enemy Fighter1 appearing after a carrier landing did not produce a visible replacement launch within 78 s. This contrasts with the earlier run where a replacement appeared after an enemy tank spawned, but that run also had a second Multirole1 land 1.4 s after the tank appeared, so the trigger was not isolated. The enemy aircraft in this test was destroyed 18.6 s after spawning; this single run does not establish how a longer-lived aircraft or a different enemy class affects carrier launches. No loadout was observable because no replacement launched. Earlier runs observed carrier-launched aircraft carrying bombs and turnaround times of 31–50 s when hostile units were already present.

Structured observations are in `results.json`; the plan, run record, replay and log are retained with this session and in the evidence archive.
