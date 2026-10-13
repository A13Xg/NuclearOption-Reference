# Session 14: armed AI Fighter1 keepalive objectives (headless)

## Question

Without a Boscali airbase, do active `DestroyUnits`, `CaptureAirbase` and `ReachUnits` objectives keep an armed Boscali AI Fighter1 flying, as `ReachWaypoints` did?

## Runs and observations

Each mission ran with an armed AI Fighter1 5 km west of K92 Highway Strip. K92 belonged to Primeva; no airbase belonged to Boscali. The objective was started by Mission Start. The three unit objective targets were far enough away to remain incomplete during the initial 21 s ejection window. Each run was intended to last 60 s.

| Mission | Active objective | FinishGame | Fighter1 replay observation |
|---|---|---:|---|
| `s14_control` | `ReachWaypoints` (control) | Defeat, 57.8 s | Present and moving through replay end, 65.29 s; final altitude 656 m |
| `s14_destroy` | `DestroyUnits` | Defeat, 55.0 s | Present and moving through replay end, 61.21 s; final altitude 733 m; target remained present |
| `s14_capture` | `CaptureAirbase` | Victory, 60.0 s | Present and moving through replay end, 67.33 s; final altitude 942 m |
| `s14_reach` | `ReachUnits` | Victory, 60.0 s | Present and moving through replay end, 67.56 s; final altitude 834 m; target remained about 33.7 km from its start point |

All four logs show the mission loaded and no exception lines. The player controlled aircraft was destroyed around 55–62 s in the unattended runs; this caused the early Defeat endings in two missions. The separate AI Fighter1 object remained active in every replay past the normal 18–21 s ejection window. No ejection marker was present in the logs or replay events.

## Finding

In one headless run per objective, all three tested objective types kept an armed AI Fighter1 present and moving without a friendly airbase for at least 55 s. This matches the `ReachWaypoints` control and confirms the prior unknown for these configurations. The evidence is limited to one aircraft and one run per objective type; it does not establish behavior for empty loadouts, other aircraft, or objectives that complete early.

Structured mission rows are in `results.json`, run records and replay names in `headless.json`. The logs and replay files were archived outside the repository; their hashes and paths are in `../EVIDENCE_MANIFEST.json`.
