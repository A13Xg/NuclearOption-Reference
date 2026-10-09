# Candidates

Definitions extracted from the installed game (Nuclear Option 0.34.x, Unity 2022.3.62f2) by `tools/extract_game_data.py`. They have NOT been tested in game. An entry moves into the product (`registries/`) only after it has been verified.

| File | Game class | Contents |
|---|---|---|
| aircraft.json | AircraftDefinition | 14 aircraft (13 playable plus UFO): type key, display name, size, cost, placement offsets, event-content and disabled flags |
| vehicles.json | VehicleDefinition | 46 ground vehicles |
| ships.json | ShipDefinition | 8 ships |
| buildings.json | BuildingDefinition | 22 buildings |
| scenery.json | SceneryDefinition | 38 scenery objects |
| containers.json | UnitDefinition | 9 containers |
| weapon-types.json | MissileDefinition | 44 weapon types |
| weapon-mounts.json | WeaponMount | 221 mounts; `key` is the value used in `savedLoadout`; `internal_name` is the mount's asset name, which the game's code compares with `restrictions.weapons` (untested) |
| game-code-behaviours.md | (decompiled code) | behaviours read from the game's code in the full review and not yet seen in play, each with the test that would settle it |
| aircraft-hardpoints.json | WeaponManager | per aircraft, the ordered hardpoint sets with allowed mount keys; `Selected[i]` in a saved loadout corresponds to set `i`, and `""` means an empty option |

Notes:
- The mount `key` is the game's `jsonKey`; the `internal_name` can differ. Some keys are spelled as the game spells them (for example `bomb_glide1_double_inernal`).
- Keys flagged `disabled` or `is_event_content` are listed with their flags.
- Regenerate with `python tools/extract_game_data.py` (needs UnityPy); `python tools/promote_loadout_registries.py` says whether the registries still match the hardpoint and mount candidates.

## Fields that are not reliable
- `default_mount` in aircraft-hardpoints.json: in the editor a missing loadout entry is filled with a default loadout that is not empty (test_14 probes D and F), so the extracted value does not describe it; what the game does in play is untested.
- `precluding_hardpoint_sets` in aircraft-hardpoints.json: checked in the Mission Editor (test_21, test_21b) and promoted as `excludes` in registries/aircraft-hardpoints.json; its effect in play was not observed.
- `display_name` of weapon-mounts.json: one mount (`bomb_cluster1_dual_internal`) is called "CBO-400 x2" in the game log, "CBO-400" here.
