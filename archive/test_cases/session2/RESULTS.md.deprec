# Session 2: objectives and outcomes driven by the clock (played 2026-10-08)

`tools/gen_session2.py` built two missions; read with `python tools/check_session.py session2` (`results.json` has the full table).

## s2_a_shapes
Loaded and ran with no exception and no `[LoadErrors]` line. It holds `ReachUnits`, `CrashAircraft`, `SuccessfulSortie`, `CaptureAirbase`, `SpotUnit`, `ReachWaypoints` objectives and a `RevealUnit` outcome. The fields of the first three and of RevealUnit are the names the game's code lists (no editor-written example exists). The game ignores fields it does not know, so this shows that the objects can be built, not that the field names are right; what they do was not run.

## s2_b_catalog (the replay ends at 29 s: the user left after the dialogue)
Marker vehicles are held back by a `SpawnUnit` outcome; the replay shows when each appeared (the recording starts about 1 s into the mission, so every time reads about 1 s late).

| Marker | What fires it | Appeared | Verdict |
|---|---|---|---|
| M_wait | WaitSeconds 5 | 6.1 s | WaitSeconds and SpawnUnit work as expected |
| M_complete_other | CompleteOtherObjective on the 5 s wait | 6.1 s | completes in the same moment as its target |
| M_destroy | DestroyUnits on a vehicle that a RemoveUnit outcome removed at 10 s | 11.2 s (the target was gone at 10.2 s) | RemoveUnit removes a unit without a destroyed message, and DestroyUnits counts that as destroyed |
| M_stop_failed | a 25 s wait stopped at 15 s by StopOrCompleteObjective (Stop) | never (replay ended at 29 s) | Stop prevents the objective's outcomes |
| M_forced | a 600 s wait completed at 15 s by StopOrCompleteObjective (Complete) | 16.3 s | Complete fires the objective's outcomes at once |
| M_multi | last of a list of six outcomes: GiveScore, ModifyFaction, ModifyEnvironment, ModifyAirbase, RevealUnit, SpawnUnit | 21.4 s | none of the five Modify/Give/Reveal outcomes broke the list; no exception |
| M_dialog | DialogueBox objective, clicked by the user | 26.5 s | the dialogue box appeared at about 25 s and clicking its button completed it |
| M_hidden | a SpawnUnit outcome that nothing fires | never | control: a held-back unit does not spawn by itself |

The user saw the ShowMessage text and the dialogue box. The effects of GiveScore, ModifyFaction, ModifyEnvironment, ModifyAirbase and RevealUnit are not visible in a replay and were not observed; EndGame did not run (the user left before 100 s).
