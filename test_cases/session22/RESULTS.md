# Session 22: aircraft types at Sandrift, Vigil Cay, Agrapol and North Boscali (headless, 2026-10-12)

## Question

Which aircraft types come to rest at each of four more native airbases (`unk.airbase-types-other`)?

## Setup

Same method as session 13: one native airbase given to Boscali per mission (the only one), eleven unarmed aircraft of different types placed 5 km west of it, 600 m apart, heading east (helicopters and VTOLs at 60 m/s); 300 s. All runs loaded without exceptions and reached Victory at 300 s. The replay of `s22_a_sandrift` was trimmed to 306.8 s, a few seconds after the Victory; its archive copy and manifest hash are of the trimmed file.

Fates at the end of 300 s. **Rest** = came to rest and was removed (time in s). **Rolling** = on the ground at the airbase height, still moving when the run ended. **Flying** = in the air at the end. **Destroyed** = destroyed (time).

| Type | Sandrift | Vigil Cay Naval | Agrapol | North Boscali |
|---|---|---|---|---|
| AttackHelo1 | rest 103 | rest 116 | rest 116 | rest 195 |
| CAS1 | rest 250 | rest 123 | flying | flying |
| COIN | flying | rest 160 | rest 271 | flying |
| Darkreach | flying | rolling | rolling | rolling |
| EW1 | rest 150 | rest 152 | rest 153 | rest 222 |
| FastBomber1 | rest 220 | rest 240 | flying | rest 282 |
| Multirole1 | rest 299 | rest 209 | destroyed 146 (at the airbase height) | flying (171 m) |
| QuadVTOL1 | rest 169 | rolling | destroyed 13 (at 667 m) | rest 161 |
| SmallFighter1 | rest 283 | flying | flying | flying |
| VTOLTrainer1 | rest 118 | rest 154 | rest 274 | rolling |
| trainer | rest 130 | rest 270 | rest 168 | rolling |

## Findings and limits

- Every type except COIN and Darkreach came to rest at Sandrift; Darkreach did not come to rest at any of the four (rolling at three, flying at one).
- Vigil Cay took eight of the eleven to rest; Agrapol five and North Boscali four, with several more rolling or still on approach when 300 s ended.
- At Agrapol a Multirole1 was destroyed at 146 s at the height of the airbase and a QuadVTOL1 at 13 s while at 667 m; the cause is not shown by the replay.
- "Flying" and "rolling" are unfinished at 300 s, not refusals: a longer run (or this setup repeated) may settle them. The unarmed loadouts, one run per airbase, and no Ignus airbases other than City Airport were tested.

Structured observations are in `results.json`; the plan, run record, replays and logs are retained with this session and in the evidence archive.
