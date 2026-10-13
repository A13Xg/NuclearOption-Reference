# Session 20: capture orders, capture defense and ModifyAirbase capture fields (headless, 2026-10-12)

## Questions

Do `CaptureAirbase` `CompleteAny` and `CompleteAll` differ? What does capture defense do to the time to capture? Do `ModifyAirbase` `capturable` and `captureDefense`, and an airbase entry with `Capturable` false, change capture (`unk.capture-any-all`, `unk.modifyairbase-fields`)?

## Setup

K92 Highway Strip, Dustbowl Highway Strip and South Boscali General Aviation were given to Primeva through the `airbases` list (capture range 1,500 m); one Boscali APC on hold stood 200-300 m from each airbase named below. A `CaptureAirbase` objective spawned a marker vehicle when it completed, so the replay shows the completion time. All runs loaded without exceptions and had no player-aircraft altitude-drop warning.

| Mission | Setup | Observation |
|---|---|---|
| `s20_a_any_all` | K92 and Dustbowl, one APC at K92 only; one objective `CompleteAny`, one `CompleteAll` over both | the `CompleteAny` marker appeared at 3.1 s (log: `AIRBASE K92 Highway Strip TOTAL CAPTURE 36`); the `CompleteAll` marker never appeared in 60 s |
| `s20_b_defense` | capture defense 1 (K92), 10 (Dustbowl), 50 (South Boscali), one APC at each | all three markers appeared at 3.1 s; the log shows `TOTAL CAPTURE 36` for each |
| `s20_c_modify` | K92: `ModifyAirbase` `capturable` false at 1 s; Dustbowl: `ModifyAirbase` `captureDefense` 50 at 1 s; South Boscali: entry with `Capturable` false; one APC at each | Dustbowl was captured at 3.1 s (marker; log `TOTAL CAPTURE 36`); K92 and South Boscali were not captured in 240 s (no marker, no capture line) |

## Findings and limits

- `CompleteAny` completes when one of the listed airbases is captured; `CompleteAll` does not complete while one remains uncaptured.
- Capture defense 1, 10 and 50 in the airbase entry made no difference to the capture time with one default APC (3.1 s each); a `ModifyAirbase` `captureDefense` of 50 changed nothing either. Whether a much larger defense, or a weaker capturer, changes the time is not tested; the earlier Maris capture took about a minute with a different setup.
- `capturable` false is honoured, both set by `ModifyAirbase` at 1 s (before the APC's capture at about 3 s) and written in the entry.
- Only one APC type, at 200-300 m, with the default capture strength was used.

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
