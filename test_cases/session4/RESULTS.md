# Session 4: loadouts the editor would change, weapon restrictions, EndGame (played 2026-10-08/09)

Five one-aircraft missions from `tools/gen_session4.py`; the player fired everything once, and the replay lists every weapon launched (`python tools/check_session.py session4`, full table in `results.json`). Guns and cannon do not appear in a replay, only missiles, bombs and rockets. The player also used countermeasures in some missions (not recorded).

| Mission | Loadout written | Weapons in the replay | Reading |
|---|---|---|---|
| s4_v1a_wrong_station | Fighter1: station 0 `AAM1_double` (a missile key on the gun station), station 1 `AAM2_double_internal`, stations 2 and 3 `""` | MMR-S3 x2 (from 7.1 s), AAM-29 Scythe x4 | the wrong-station key was mounted and fired; the empty stations stayed empty (nothing else fired). The editor shows that station empty. Stations with two hardpoints fire twice the mount's count (`AAM2_double_internal` gave 4). |
| s4_v1b_short_list | Fighter1: two entries, gun and `AAM2_double_internal` | AAM-29 Scythe x6, MMR-S3 x4 | more than the two entries carry (4 AAM-29): the stations the list did not reach got the aircraft's default loadout. The replay cannot say whether the default replaced the whole list or only filled the missing stations; the two written entries equal the default's first two. |
| s4_v1c_exclusive_pair | CAS1: rotary gun pod on station 1 and `bomb_500_single` on station 2 (they exclude each other) | GPO-500 bomb x2 | the bomb was mounted and dropped although its station is excluded by the filled station 1; the gun pod cannot be seen in a replay. |
| s4_v2a_restrict_by_key | AttackHelo1 with chin turret `turret_30mmHE_750` and rocket pod; Boscali restricts `turret_30mmHE_750` | AGR-18 Lynchpin x42 | rockets fire; the turret is a gun and cannot be seen. |
| s4_v2b_restrict_by_asset_name | the same, restricted by `gun_30mmHE_750_turret` | AGR-18 Lynchpin x42 | same. |

EndGame ran: s4_v1a ended by itself at about 100 s (replay 102 s).

Player's answers afterwards: the chin gun could be fired in both helicopter missions (so neither restriction form removed it), and in s4_v1c the gun pod (1200 rounds) was fitted with the two bombs below it (both stations of the exclusive pair carried a weapon).
