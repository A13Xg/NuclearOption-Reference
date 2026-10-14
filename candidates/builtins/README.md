# Nuclear Option built-in world objects

These are **map-provided scene objects**, not mission-authored objects. They must **never** be appended to a compiled mission's `buildings` array automatically.

- `Terrain1.json`: 121 observed built-in buildings on Heartland
- `Terrain_naval.json`: 106 observed built-in buildings on Ignus
- The source survey reported no aircraft, ships, or vehicles in these two snapshots; this does not prove they never occur.
- Each record preserves the observed game type, original name and world position, a one-survey `observed_side`, and `attached` flag.
- `faction_status: not-established`: an observed/inferred survey side does **not** establish ownership, destructibility, mission referencing, or changes after airbase capture.
- `status: external-survey-not-game-verified` is intentionally separate from verified facts in `library/facts.json`.
- `game_build: null` is intentional: the building survey files did not embed a build. Do not assume the build of MASK's separately captured terrain dataset applies.
- Catalog IDs use `category:original_name`, stable within each snapshot. Do not assume identity across game patches or different save scenarios.

Use: `python candidates/builtins/catalog.py --check` or `python candidates/builtins/catalog.py --map Heartland --near 1000 2000 --radius 3000 --json`.

Regenerate from a new compatible snapshot without overwriting tracked evidence:
`python candidates/builtins/catalog.py --import-source SURVEY.json --map Terrain1 --output /tmp/Terrain1-new.json`

Verify on the installed game build before promoting any of these observations to validated mechanics. The importer has no dependency on the game and does not modify mission JSON.

External source: https://github.com/BlackoutBrannon/nuclear-option-mission-planner/tree/main/builtin

## Checked against the game's own data (2026-10-13)
`game-buildings.json` is read from the game's scene data (`tools/extract_builtins.py`; `--check` compares with the installed game, `--compare` with the survey files here). Result for game build 0.34.1:
- The survey is complete and correct as a list: 121 and 106 buildings, the same count of every type, each survey building within 7 cm of a game building of the same type (median 1-3 mm), none left over on either side.
- The names are not the game's. The survey calls a building `ammunitionBunker@-2085,-1299` (the numbers are x/z divided by 5). The game stores a `MapUniqueName` on every one of them, such as `<MAP_UNIT>++ammunitionBunker_1`; all 227 are unique and start with `<`, the prefix the validator already skips. Use the game's name, not the survey's.
- All 11 and 7 types are keys of `registries/buildings.json`.
- Still unconfirmed: whether an objective or outcome can name one of these buildings (`unk.builtin-references`), and whether the survey's `observed_side` is a fixed owner (it is not stored in the scene data read here; ownership comes from the airbase or the mission).
So the survey files stay as a cross-check; `game-buildings.json` is the better source.
