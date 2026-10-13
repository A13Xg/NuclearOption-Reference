# Session 21: runway length of an author-made airbase (headless, 2026-10-12)

## Question

What runway length does an AI aircraft need on an airbase the author makes (`unk.runway-length`)?

## Setup

Four missions, one Boscali author-made airbase each (`IsOverride` false, one runway on flat Heartland land, the only airbase): 600, 900, 1,200 and 2,400 m. The 2,400 m strip has 11 m of relief along it (no flatter site that long was found); the others 2-4 m. An unarmed Fighter1, Multirole1 and CAS1 started 5 km beyond the runway end, 900 m up, heading toward it. 240 s. All runs loaded without exceptions and had no player-aircraft altitude-drop warning.

| Runway | Fighter1 | Multirole1 | CAS1 |
|---|---|---|---|
| 600 m | destroyed 18.8 s | destroyed 18.9 s | came to rest, removed 105.9 s |
| 900 m | destroyed 18.9 s | destroyed 18.7 s | still flying at the end (439 m, 39 km of path) |
| 1,200 m | destroyed 18.6 s | destroyed 18.8 s | came to rest, removed 110.1 s |
| 2,400 m | came to rest, removed 210.7 s | on the runway and still rolling at the end (133 m, 58 m/s at the end of the replay) | came to rest, removed 106.3 s |

## Findings and limits

- Fighter1 and Multirole1 were destroyed at about 19 s on 600, 900 and 1,200 m runways, the same as at the short native strips; on the 2,400 m runway both reached it. In session 3 an armed Fighter1 and an armed Multirole1 came to rest on a 1,600 m runway, so their limit lies between 1,200 and 1,600 m (armed and unarmed aircraft differ between the runs).
- CAS1 came to rest on 600, 1,200 and 2,400 m; at 900 m it was still flying at 240 s (one run), so the length alone does not explain that one.
- Unarmed aircraft, one run per length. The Fighter1 and Multirole1 limit is a bracket, not a measured threshold, and other types were not tried.

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
