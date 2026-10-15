# Session 13: aircraft types at K92, Dustbowl and South Boscali (run headless 2026-10-12)

Three missions from `tools/gen_session13.py` run by `tools/headless.py`, hands off the keyboard; each gave ONE of the airbases to Boscali and placed eleven unarmed aircraft of different types 5 km west of it, 240 s. `results.json` is from `check_session.py`. No exception in any log.

| type | K92 Highway Strip | Dustbowl Highway Strip | South Boscali General Aviation |
|---|---|---|---|
| Darkreach, FastBomber1, Multirole1 (and Fighter1, session 12) | destroyed at about 19 s | destroyed at about 19 s | destroyed at about 19 s |
| CAS1, EW1, trainer | removed (came to rest) | removed | removed |
| AttackHelo1 | removed | removed | still moving at 240 s |
| SmallFighter1 | removed | removed | still moving at 240 s |
| COIN | still moving at 240 s | still moving at 240 s | removed |
| QuadVTOL1 | destroyed at 19 s | removed | removed |
| VTOLTrainer1 | destroyed at 60 s | removed | removed |

The fast and heavy jets cannot use these three strips; slower and smaller aircraft mostly can. The reason (runway length?) is not shown by the runs.

## Consequences made
- Fact `ai.airbase-types`; the registry `ai-airbase-landings.json` lists the types seen at rest at each of the three; unknown `unk.airbase-choice` removed.
