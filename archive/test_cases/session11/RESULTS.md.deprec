# Session 11: SuccessfulSortie and ModifyFaction (played 2026-10-12)

One mission from `tools/gen_session11.py` (the sortie of session 10 with a 720 s timer, `successfulSortieBonus` 1000 and a ModifyFaction at 30 s), flown by the owner. No exception in the log. `results.json` is made by hand from the replay (`check_session.py` reads the newest replay of the name, which here is a 0-object replay of the mission restart).

## What happened (replay times)
- Spawned at Maris at 17.4 s, `SpotUnit` marker at 81.6 s (the aircraft 3.4 km from the tank, approaching at about 215 m above the ground), AGM-48 fired at 95.9 s, tank removed at 104.5 s, aircraft stopped on the ground at 199.5 s, and left the replay at 222.6 s: the owner left the stopped aircraft (the "graceful pilot exit" key).
- One second later (223.5 s) the markers of all three `SuccessfulSortie` objectives appeared (minimum 1 additive false, minimum 1 additive true, minimum 0.1 additive true). The log shows `Player rank up old=0 new=6` and `[CrashAircraftObjective] sortie = 7900000` at the same moment. On the spawn screen: rank 6, $7.87b player funds, faction funds 0.
- So `SuccessfulSortie` completes when the pilot leaves the aircraft after landing and stopping. Sessions 7 and 10 landed and stopped (or were still rolling) without leaving the aircraft and nothing completed.
- The payout was huge because the mission setting `successfulSortieBonus` was 1000 (the editor's default is 0.25): rank 6 and $7.87b. The default payout was not run.
- `ModifyFaction` (killReward 2000, regularIncome 500, at 30 s): the owner saw the message but no funds notification, none after the kill, and little change during the flight. Its effect stays unknown.

## Consequences made
- Facts `obj.sortie-exit`, `out.sortie-payout`, `out.faction-no-visible`; `trigger.sortie` verified; unknown `unk.sortie` removed, `unk.sortie-bonus` added; `unk.effects` narrowed to `ModifyFaction`.
- Open: the default sortie payout, other ways a sortie ends (ejection, a crash), `ModifyFaction`.
