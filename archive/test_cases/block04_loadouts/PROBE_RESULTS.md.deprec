> Superseded in part (2026-10-08): the "Verified behavior" below was seen in the Mission Editor and in the log. For a wrong-station key, a wrong-length list and missing entries the game's own handling in play is not known; the game's code says it differs from the editor (`candidates/game-code-behaviours.md`).

# Block 4 Loadout Probe (test_14_loadout_probe): log results

Player.log lines written while loading the mission (tools/check_loadout_probe.py):

| Probe | Log output |
|---|---|
| A control (valid) | no warning |
| B invalid key `bogus_key_xyz` in slot 1 | "Could not find bogus_key_xyz in HardpointSet:Internal Weapon Bays." and "Could not find bogus_key_xyz in Encyclopedia or HardpointSet:Internal Weapon Bays" |
| C real keys on the wrong station | "Could not find AAM1_internalx3 in HardpointSet:Wing Pylons." and "Could not find bomb_500_single in HardpointSet:Wingtip Pylons." (no Encyclopedia line: the key exists, it is just not in that station's list) |
| D too short (2 entries), E too long (6), F empty array | no warning |
| G lower-case `aam1_double` | both lines, as for B: keys are case sensitive |
| H Multirole1 valid 7 entries | no warning |
| I Multirole1 old 6-entry shape | "Could not find AGM_heavyx2 in HardpointSet:Side Weapon Bays." (the shifted key lands on slot 3) |

Conclusions: the game logs, per station, any key that is not in that station's option list; keys that do not exist at all additionally get the "Encyclopedia" line. Wrong-length loadouts produce no log line (silent), so lengths must be checked separately. Hardpoint sets are named in the log, matching the names in candidates/aircraft-hardpoints.json.

Not yet known: what the aircraft actually carries in the wrong-station, wrong-length and invalid-key cases (needs the editor view of each probe aircraft).

## Editor view of each probe aircraft (reported)
Fighter1 stations: cannon, internal bays, wing pylons, wingtip pylons.

| Probe | Editor shows |
|---|---|
| A control | cannon; internal bays AAM-29 x2; wing pylons MMR-S3 x2; wingtips AAM-29 x1 (as specified) |
| B invalid key in slot 1 | cannon; internal bays EMPTY; wing MMR-S3 x2; wingtips AAM-29 x1 |
| C real keys on wrong stations (slots 2, 3) | cannon; internal bays AAM-29 x2; wing and wingtip EMPTY |
| D too short (2 entries) | cannon; AAM-29 x2; wing MMR-S3 x1; wingtips AAM-29 x1 (missing entries filled with a default loadout) |
| E too long (6 entries) | cannon; AAM-29 x2; wing MMR-S3 x2; wingtips AAM-29 (extra entries ignored) |
| F empty array | cannon; AAM-29 x2; wing MMR-S3 x1; wingtips AAM-29 x1 (full default loadout) |
| G lower-case key in slot 2 | cannon; AAM-29 x2; wing EMPTY; wingtips AAM-29 x1 |
| H Multirole1 valid 7 | cannon; AGM-68 x2; AGM-68 x2; IRM-S2; AGM-68 x2; AGM-68 x2; tail hook (as specified) |
| I Multirole1 shifted 6 | cannon; AGM-68 x2; AGM-68 x2; slot 3 EMPTY; AGM-68 x2; slot 5 empty; tail hook (default for the missing 7th entry) |

## Verified behavior
- A key listed in the station's option list is loaded.
- A key that does not exist, differs in case, or is not in that station's list leaves the station empty; other stations are unaffected (the game also logs "Could not find ... in HardpointSet").
- An explicit empty string `""` leaves the station empty.
- Missing entries (short or empty `Selected`) are filled with a default loadout; entries beyond the station count are ignored.
