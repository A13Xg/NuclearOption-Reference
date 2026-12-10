# Friction report: tp_p1_recon_sonnet

- `missionEngine.py new bp --pattern branch_recover` (my probe of a pattern) created a mission `bp` and later `log user` wrote into `logs/bp/...` instead of this run; `log start` had written to `_unassigned`. The run name does not follow `--run` for `log`. I deleted work/bp.
- `near_units` has no "any N of M" and `events_done` is all-of: "3 of 5 IR SAMs" needed 10 combination events plus a `complete` action. A `some` order for `near_units` would remove it.
- The briefing fit failed (full variant) because each hidden detection event and each failure event shows a row/call; the fit message points at a card, not the cause. I fixed it by hiding the five IR events and deleting messages from the 10 failure events. A "calls" list that skips repeated identical messages would help.
- Difficulty is "not rated" with no player destroy objective, so `intent.difficulty` always MISSes for recon missions; waiver needed.
- Declaring a fail via `destroyed` for the player's faction makes feasibility and threats findings (as if the player had to kill them); `for: Primeva` avoids it but the doc does not say so.
- Auto sites with `relief` 25 gave the StratoLance 24 m relief and its truck 39 m (warning); relief 8 with radius 2200 fixed it.
- The briefing warns "no time limit that ends it in failure" although the 25 minute Defeat timer exists (the sortie event stops it).
- Brief draft keeps phase rows for the detection events with placeholder map ("PLACEHOLDER") and lists the "near" column as blank.
