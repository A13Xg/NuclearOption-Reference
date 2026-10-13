# Session 12: several targets, shared outcomes, wind, single airbases (run headless 2026-10-12)

Eight missions from `tools/gen_session12.py` run by `tools/headless.py`. A first run was disturbed (stray keystrokes reached the headless game and a second Claude session was running: the unattended aircraft dived into the ground in `s12_a_multi`, `s12_c_once` and `s12_e_k92`, which ended them early); those three were run again with nobody at the keyboard and are the ones read here. `results.json` is from `check_session.py`.

## Several targets (s12_a_multi)
- `DestroyUnits` over three units removed at 10, 20 and 30 s: CompleteAll 30.7 s, CompleteAny 10.2 s, CompleteSome (50%) 20.5 s (two of three), InOrder [X1, X2, X3] 30.7 s, InOrder [X3, X1, X2] 30.7 s: the order is not enforced.
- `ReachWaypoints` over three points the player passes in turn: Any 26.6 s, Some 45.0 s, All 61.5 s, InOrder 61.5 s; InOrder in the reverse order never completed: the order is enforced.
- `CaptureAirbase` over K92 and Dustbowl with one APC beside each: both were captured at 3.1 s; All and Any both completed at 3.1 s.

## Shared outcome (s12_b_twice, s12_c_once)
- One GiveScore of 30 listed by timers at 10, 20 and 30 s: rank 3 at 10 s, rank 4 at 20 s, rank 4 at the end; one GiveScore of 90: rank 4 at 10 s. The outcome fires each time an objective lists it.

## Wind (s12_d_wind)
- The unattended aircraft's heading and roll moved with the wind: 90.1 to 97.2 (roll -1.6) with wind 20 from heading 0, to 81.3 (roll up to 4.6) from heading 180, 83.8 to 94.2 from heading 90. Turbulence 1.0 with no wind, and weather 1.0 alone, changed it by less than 3 degrees in 20 s.

## Single airbase (s12_e_k92, s12_f_dustbowl, s12_g_south)
- With only that airbase given to Boscali, an armed Fighter1 placed 5 km away was destroyed at 18.4 s (K92), 18.5 s (Dustbowl) and 18.9 s (South Boscali): the same as with no airbase for its faction. Fighter1 does not use these three airbases (it landed at Sandrift, Vigil Cay, Agrapol and North Boscali in session 9).

## Consequences made
- Facts `obj.multi-destroy`, `obj.multi-reach`, `obj.multi-capture`, `out.shared-outcome`, `out.wind-push`, `ai.single-airbase`, `format.aircraft-no-orders` (no order field for aircraft in the format); unknowns `unk.multi-target`, `unk.outcome-twice`, `unk.ai-orders` removed, `unk.airbase-choice` and `unk.environment` narrowed.
- Compiler: orders `some` accepted for destroyed, captured, reached and events_done; the warning about several targets is gone.
- Open: which aircraft types can use K92, Dustbowl and South Boscali; the economy.
