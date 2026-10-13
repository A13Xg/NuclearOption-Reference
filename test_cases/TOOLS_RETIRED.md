# Retired tools

These scripts did their job during the discovery process (2026-10-05 to 2026-10-08) and were removed from `tools/` in the review of 2026-10-08. The missions they generated are in the test folders here (with their manifests), so the evidence does not depend on running them again. A copy of each script is in the local archive (`~/Documents/NuclearOption-Reference-archive/removed-from-repo/tools/`). Evidence documents that name them describe what they did at the time.

| Retired | What it did | Replaced by |
|---|---|---|
| gen_confirm_missions, gen_extreme_missions, gen_faction_labels_mission | generated the block 1 editor tests | the editor saves in `block01_*` |
| gen_grid_calibration, _pass2, _maps | generated tests 07-10 | `world/coordinates.json`, `tools/grid.py` |
| gen_identity_test | generated tests 11-13 | `registries/`, `tools/check_run.py` |
| gen_loadout_probe, gen_loadout_bulk | generated tests 14, 16a, 16b, 17 | `registries/aircraft-hardpoints.json`, `tools/promote_loadout_registries.py`, `tools/gamelog.py` |
| gen_placement_test | generated test 15 | `tools/terrain.py`, `mission_builder.place_vehicle` and `place_ship` |
| gen_block07_tests | generated tests 18-25 | `examples/objective-chain.json`, `tools/build_example.py` |
| check_identity, check_placement, check_ai_death, check_ai_landing, match_aircraft | read a replay against a test manifest | `tools/check_run.py` (checked against tests 11, 15, 23a: same counts and fates) |
| check_loadout_bulk, check_loadout_probe | read refusals out of Player.log | `tools/gamelog.py` (counts 20, 22 and 46 refusals for tests 16a, 16b, 17; the earlier reading of 42 for test 17 was wrong) |
| compare_candidates, compare_heightmap | one-off comparisons (game data against the retired documents; the heightmap pack against replay terrain) | the results are in `the block 3 comparison file (removed)` and `world/terrain/terrain.json` |

Removed later (git history keeps them): `extract_terrain_samples.py` (made the replay-based terrain samples that checked the heightmaps; the accuracy figures are in `world/terrain/terrain.json`).
