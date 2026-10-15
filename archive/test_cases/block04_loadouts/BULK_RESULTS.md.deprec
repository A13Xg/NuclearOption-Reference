# Bulk loadout tests (test_16a, test_16b, test_17)

Aircraft carry every station option of every aircraft at least once (16a: 7 aircraft types, 16b: 7 types incl. UFO, both allowEventContent true) and one aircraft per flagged station option (17: allowEventContent false). Read with tools/check_loadout_bulk.py (Player.log) and tools/match_aircraft.py / tools/acmi_objects.py (replay).

## Findings
- No "Could not find ... in HardpointSet" warning and no exception in any of the three runs: every option the game data lists for a station was accepted by that station.
- The game logs a second kind of warning that the first version of the checker did not look for: `[SavedLoadout] [Warn] Weapon Mount '<name>' is disabled or blocked by AllowEventContent setting`. The station is left empty.
- Rule, predicted from candidates/weapon-mounts.json and confirmed by the log: a mount flagged `disabled` is always blocked; a mount flagged `is_event_content` is blocked only when allowEventContent is false; all other mounts load.

| Run | allowEventContent | warnings predicted from flags | warnings logged |
|---|---|---|---|
| test_16a | true | 20 | 20 |
| test_16b | true | 22 | 22 |
| test_17 | false | 46 | 46 (an earlier reading gave 42 and attributed the 4 missing to the UFO mounts; re-reading Player.log with tools/gamelog.py counts 46: the UFO mounts were refused too) |

Mounts blocked as `disabled` (all runs): ARM2_single and ARM2_single_internal (ARAD-45), bomb_cluster1_single, bomb_cluster1_single_internal, bomb_cluster1_dual_internal (CBO-400; the log writes "CBO-400 x2" for the dual), bomb_125HD_triple, SAMTurret1x1 (RAM45 Launcher), RadarContainerx1, SpecialFlarePod, SpecialSmokePod, 57mmSideMount.
Blocked only with allowEventContent false: AIR-2_Genie_single (9 of 9 in test_17; loaded in 16a and 16b).

## Side observations
- test_16b: the two UFO aircraft show as `???` in the replay (see block03_game_data/IDENTITY_RESULTS.md).
- test_16a: one SAH-46 Chicane (AttackHelo1_06, loadout with AIR-2_Genie_single on station 2) lost control at the 250 m/s start (roll -110, pitch +78 at the first sample) and its position became NaN at t = 2.09 s. The game then wrote about 4,900 "Index was IsNaN" / "Infinity or NaN" lines. Eight other aircraft (COIN, EW1, Fighter1 in 16a; Multirole1, QuadVTOL1 x2, SmallFighter1, trainer in 16b) carried the same Genie with no NaN (16b has no NaN position at all), so the weapon is not shown to be the cause; the helicopter at that start speed is the more likely trigger, untested.
- Nearly every AI aircraft ends with a "Has been destroyed" event: 106 of 108 air objects in 16a, 99 of 105 in 16b, 35 of 43 in test_17; the median time is 18.8-19.0 s (earliest 7.7 s, 16b latest 57 s). This is the same early loss seen in test_11. The cause is not known (AI block): the aircraft were at 6000 m, climbing, well above the terrain, so it is not simple ground impact.

## Mounts left out of the registry
25 of the 221 weapon mounts in the game data appear in no aircraft's station list, so no aircraft loadout test could carry them and they are in registries/weapon-mounts.json with on_station false (added after the review of 2026-10-08): AAM3_double_internal, AAM4_double_internal, AGM_heavy_internalx4, AGM_heavy_internalx6, AGM_heavy_internalx8, AGM_scanner1_double_line, AShM1_internal, AShM1_internalx4_flat, AShM1_internalx6, AShM3_internalx2, CruiseMissile1_internal, CruiseMissile1_internalx3, CruiseMissile1_internalx6, FuelContainer1x2, IRMS1_single, MunitionsSmallPallet2x2, bomb_125_internalx2, bomb_125_quad, bomb_250_glide_internal, bomb_250_internal, bomb_500_internalx12, bomb_500_internalx4_stack, bomb_glide1_quad, turret_30mm_chaingun, turret_30mm_rotary. They may be valid in other contexts (for example the weapons restriction list of a faction), which was not tested.

## Note added after test_21 / test_21b
These missions filled each station independently, including stations that exclude each other (36 aircraft in 16a and 26 in 16b do so; see block07_runs/RESULTS.md). The Mission Editor empties such a group, so "all other mounts load" above holds only for mounts on stations that conflict with no other filled station. The log findings are unaffected: the blocked-mount warnings are written either way and their counts matched.
