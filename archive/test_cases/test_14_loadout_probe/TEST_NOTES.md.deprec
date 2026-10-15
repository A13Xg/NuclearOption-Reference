# test_14_loadout_probe

Aircraft with deliberately valid and invalid loadouts. Goal: find out what the game does with bad keys, wrong stations and wrong lengths, and whether the game log or the editor reveals it.

## Run
1. Start the mission as Boscali, wait about 30 seconds, exit (the AI aircraft fly on their own). I read Player.log and the replay.
2. Open the mission in the Mission Editor and, for each `probe_*` aircraft, tell me the loadout it shows per station (names as the editor shows them; say which are empty). Tell me if the editor shows any warning, colour or message for an aircraft.

| Aircraft (UniqueName) | Type | Entries | What is wrong |
|---|---|---|---|
| probe_A_control_valid | Fighter1 | 4 | valid loadout, every key in its slot's option list |
| probe_B_invalid_key | Fighter1 | 4 | slot 1 holds a key that does not exist |
| probe_C_key_on_wrong_station | Fighter1 | 4 | real mount keys on stations whose lists do not include them (slot 2 and 3) |
| probe_D_too_short | Fighter1 | 2 | 2 entries for a 4-slot aircraft |
| probe_E_too_long | Fighter1 | 6 | 6 entries for a 4-slot aircraft |
| probe_F_empty_array | Fighter1 | 0 | Selected is an empty list |
| probe_G_case_variant | Fighter1 | 4 | slot 2 key in lower case |
| probe_H_multirole_valid_7 | Multirole1 | 7 | Multirole1 with 7 entries (side bay AAM3, pylons AGM_heavyx2) |
| probe_I_multirole_shifted_6 | Multirole1 | 6 | Multirole1 with the old 6-entry shape: pylon keys land one slot early |
