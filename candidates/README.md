# Candidates

Definitions extracted from the installed game (Nuclear Option 0.34.x, Unity 2022.3.62f2) by `tools/extract_game_data.py`. They have NOT been tested in game. An entry moves into the product (`registries/`) only after it has been verified.

| File | Game class | Contents |
|---|---|---|
| weapon-mounts.json | WeaponMount | 221 mounts; `key` is the value used in `savedLoadout`; `internal_name` is the mount's asset name, which the game's code compares with `restrictions.weapons` (untested) |
| objective-outcome-types.json | (game code, editor-written missions) | objective and outcome types in the game's code, and the fields the editor writes for each (from the editor-written Workshop missions); input for the objectives batch |
| game-code-behaviours.md | (decompiled code) | behaviours read from the game's code in the full review and not yet seen in play, each with the test that would settle it |
| unit-definitions.json | UnitDefinition and subclasses; Rearmer, Refueler, UnitStorage, WarheadStorage on the prefabs | all 137 unit definitions (aircraft, vehicles, ships, buildings, scenery, containers): flags (disabled, event content, hidden from the encyclopedia), stats (cost, mass, size, armor tier, damage tolerance, capture, editor height) and the services the prefab carries (range, capacity, single use, storage); the registries equal it apart from the 2 disabled vehicles and the dismounted pilot; no key is used twice. `nom.py unit KEY` prints it |
| builtin-missions.json | text assets of resources.assets | a summary of the 39 missions that ship in the game (the campaign, tutorials and multiplayer missions): JsonVersion, map, counts, the objective and outcome types used, and what this repository's validator and graph say. All 34 JsonVersion 6 missions are valid here; 5 are older versions the game converts. No mission content is stored (`tools/survey_builtin_missions.py --export DIR` writes them elsewhere) |
| builtins/game-buildings.json | scene objects `<map>/NetworkBuildings` | the 121 (Heartland) and 106 (Ignus) built-in buildings read from the game's scene data with `tools/extract_builtins.py`: the game's own `MapUniqueName`, type, mission-metre position and heading; `builtins/Terrain1.json` and `Terrain_naval.json` are a third-party survey of the same buildings (see `builtins/README.md`) |
| aircraft-hardpoints.json | WeaponManager | per aircraft, the ordered hardpoint sets with allowed mount keys; `Selected[i]` in a saved loadout corresponds to set `i`, and `""` means an empty option |

Notes:
- The mount `key` is the game's `jsonKey`; the `internal_name` can differ. Some keys are spelled as the game spells them (for example `bomb_glide1_double_inernal`).
- Keys flagged `disabled` or `is_event_content` are listed with their flags.
- Regenerate with `python tools/extract_game_data.py` (needs UnityPy); `python tools/promote_loadout_registries.py` says whether the registries still match the hardpoint and mount candidates.

## Fields that are not reliable
- `default_mount` in aircraft-hardpoints.json: in the editor a missing loadout entry is filled with a default loadout that is not empty (test_14 probes D and F), so the extracted value does not describe it; what the game does in play is untested.
- `precluding_hardpoint_sets` in aircraft-hardpoints.json: checked in the Mission Editor (test_21, test_21b) and promoted as `excludes` in registries/aircraft-hardpoints.json; its effect in play was not observed.
- `display_name` of weapon-mounts.json: one mount (`bomb_cluster1_dual_internal`) is called "CBO-400 x2" in the game log, "CBO-400" here.
