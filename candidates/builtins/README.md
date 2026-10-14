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
