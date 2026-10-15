# Session 19: ModifyAirbase with a new owner (headless, 2026-10-12)

## Question

Does a `ModifyAirbase` outcome that changes the owner (`unk.modifyairbase-fields`) act on an AI aircraft that is already flying?

## Setup

Sandrift Airbase was given to Primeva through the mission's `airbases` list. One armed Boscali AI Fighter1 started 5 km west of it, 900 m above the airbase. Both missions ran 200 s, loaded without exceptions and had no player-aircraft altitude-drop warning.

| Mission | Outcome | Fighter1 |
|---|---|---|
| `s19_a_owner_change` | `ModifyAirbase` at 5 s set the owner to Boscali | came to rest at Sandrift at 116.7 s (removed at 138 m, speed 1.7) |
| `s19_b_control` | none (Sandrift stays Primeva) | still flying at 210 s, 389 m up, within about 1 km of the airbase; it neither landed nor ejected |

## Finding and limits

- The owner field of `ModifyAirbase` takes effect on an aircraft already in flight: the Boscali fighter landed at the airbase once it was Boscali's, and did not when it stayed Primeva's.
- With Sandrift owned by Primeva (the only airbase listed) the Boscali Fighter1 did not eject at 18-21 s as in missions with no airbase at all; it circled near the airbase for the full 210 s. What it was doing there (an approach it could not complete, or a wait) is not shown by the replay.
- Only the owner field was tested; `capturable` and `captureDefense` remain untested.

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
