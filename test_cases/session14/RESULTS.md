# Session 14: armed AI Fighter1 keepalive objectives (headless)

## Question

Without a Boscali airbase, do active `DestroyUnits`, `CaptureAirbase` and `ReachUnits` objectives keep an armed Boscali AI Fighter1 flying, as `ReachWaypoints` did?

## Runs and observations

Each mission used an armed AI Fighter1 5 km west of K92 Highway Strip. K92 belonged to Primeva; Boscali had no airbase. Mission Start activated the objective. Unit targets were placed far enough away to keep the objectives incomplete through the initial 21 s ejection window. Each run was intended to last 60 s.

Only clean runs are included below and in `headless.json`: the mission loaded, reached Victory at 60 s, had no exceptions, and showed no player-aircraft altitude-drop warning. The owner confirmed leaving controls untouched during the two DestroyUnits retries.

| Mission | Active objective | Accepted runs | Fighter1 replay observation |
|---|---|---|---|
| `s14_control` | `ReachWaypoints` control | `20261012T202938` | Moving through replay end (67.95 s); final altitude 679 m |
| `s14_destroy` | `DestroyUnits` | `20261012T203920`, `20261012T204039` | Moving through both replay ends; final altitudes 700 m and 809 m; target remained present |
| `s14_capture` | `CaptureAirbase` | `20261012T203202` | Moving through replay end (67.96 s); final altitude 638 m |
| `s14_reach` | `ReachUnits` | `20261012T203315` | Moving through replay end (67.93 s); final altitude 754 m; target remained present |

All accepted logs show one Victory at 60 s and no exceptions. In every accepted replay the separate AI Fighter1 remained present and moving well past the normal 18–21 s ejection window. The two DestroyUnits retries also show the player aircraft level above 8 km through replay end. The archived logs and replays are hashed in `../EVIDENCE_MANIFEST.json`.

## Finding

Across the accepted clean runs, all three tested objective types kept an armed Boscali AI Fighter1 present and moving without a friendly airbase beyond the normal 18–21 s ejection window. This matches the `ReachWaypoints` control and supports resolving the prior unknown for these configurations. The evidence is limited to one aircraft and one configuration; it does not establish behavior for empty loadouts, other aircraft, or objectives that complete early.

Structured mission rows are in `results.json`, run records and replay names in `headless.json`. The logs and replay files were archived outside the repository; their hashes and paths are in `../EVIDENCE_MANIFEST.json`.
