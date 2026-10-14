# Nuclear Option built-in world objects

These are **map-provided scene objects**, not mission-authored objects. They must **never** be appended to a compiled mission's `buildings` array.

## Which file to use
- `game-buildings.json`: the buildings read from the game's own scene data by `python tools/extract_builtins.py` (121 on Heartland = `Terrain1`, 106 on Ignus = `Terrain_naval`). Each row has the game's `MapUniqueName` (for example `<MAP_UNIT>++ammunitionBunker_1`), the type, the position in mission metres and the heading. Stamped with the game build; `python tools/extract_builtins.py --check` fails when the game was updated. Read from the game's files, not seen in play (a candidate).
- `Terrain1.json`, `Terrain_naval.json`: a third-party survey of the same buildings (BlackoutBrannon/nuclear-option-mission-planner). Kept only as a cross-check (`python tools/extract_builtins.py --compare`). `status: external-survey-not-game-verified`, `game_build: null`. Its names (`ammunitionBunker@-2085,-1299`, the numbers are x/z divided by 5) are not the game's; do not use them.

Query: `python tools/nom.py near X Z [--map Heartland|Ignus|Terrain1|Terrain_naval] [--radius METRES] [--type T] [--json]`. Python: `from nomlib import builtins`.

## Checked against the game's own data (2026-10-13)
Result for game build 0.34.1:
- The survey is complete and correct as a list: the same count of every type, each survey building within 7 cm of a game building of the same type (median 1-3 mm), none left over on either side.
- The game stores a `MapUniqueName` on every building; all 227 are unique and start with `<`, the prefix the validator already skips. All 11 and 7 types are keys of `registries/buildings.json`.
- Still unconfirmed: whether an objective or outcome can name one of these buildings (`unk.builtin-references`), and who owns one (the scene data holds no owner; the survey's `observed_side` is one run's observation).

Source of the survey: https://github.com/BlackoutBrannon/nuclear-option-mission-planner/tree/main/builtin
