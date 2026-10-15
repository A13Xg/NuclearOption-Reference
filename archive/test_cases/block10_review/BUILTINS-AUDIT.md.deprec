# Independent-source audit: built-in scene object adoption

Date: 2026-10-13. Scope: Nuclear Option only.

## Independent sources and conflicting representations

1. [MASK — public map survey](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/tree/main/builtin) has 121 Heartland and 106 Ignus built-in **building** records absent from the authoring mission file; `faction` is deliberately empty and `observedSide` is a one-survey observation. Its `_surveyTakenUtc` date is known but **no game build is embedded in those two JSON files**. Its independently captured terrain data have a different timestamp/build and must not be assumed to version the building surveys.
2. [Nuclear Option Wiki — General](https://nuclearoption.wiki.gg/wiki/General) states that maps have native infrastructure including cities, towns, airbases, roads, bridges and tunnels. This supports **native scene context as a real concept**, but not the completeness, counts, ownership or names in MASK's survey.
3. [no-mission-analysis](https://github.com/9138noms/no-mission-analysis) independently demonstrates a representation distinction: original built-in missions live as Unity TextAssets, while Mission Editor saves are normalized/re-serialized; thus a file or editor-derived view is **not always the authoritative map runtime scene**. That project does **not** independently confirm MASK's 227 building coordinates.
4. [Official Nuclear Option version notes](https://steamcommunity.com/app/2168680/announcements/) and [wiki development](https://nuclearoption.wiki.gg/wiki/Development) confirm that built-in world assets and the editor evolve across builds; independent snapshots need build-specific rechecks.

**Audit conclusion:** Multiple Nuclear Option-specific sources support the need for separate native-world and authored-mission representations. **Only MASK provided an inspectable per-map building-instance inventory in this research**. The precise 121/106 counts and coordinates remain **external survey observations, not independently reproduced engine facts**. Therefore importing with `status=external-survey-not-game-verified` is justified; promoting them into `library/facts.json` is not.

## Design decisions

| Decision | Independent audit rationale |
|---|---|
| Separate `candidates/builtins/` from `registries/buildings.json` | The latter is a vocabulary of entity types; the former is a set of observed specific scene instances |
| Never automatically serialize built-ins as authored `buildings` | Prevent duplication, altered spawn logic and incorrect faction ownership |
| Preserve exact original type, UniqueName, x/y/z, attached and observedSide | Enables future game-survey reconciliation without interpreting unverified details |
| Catalog `faction_status: not-established` | Neither wiki nor third-party survey demonstrates fixed ownership across missions/capture |
| Explicit unknown game_build | Building survey lacks a build stamp; do not inherit terrain metadata from another capture |
| Deterministic query-by-map and x/z in world meters | Supports agent context queries without changing existing generator semantics |
| Test counts, IDs, coordinates, provenance and rejected promotions | Guards against accidental changes to source observation status |

## Review of the implementation's threat model and correctness boundaries

- It accepts only the exact recognized map aliases and built-in placement tag for source import; malformed coordinates, duplicate IDs and unknown sides are rejected.
- The catalog is deliberately **read-only** to mission generation. Query output is contextual information rather than valid game JSON.
- Stable IDs are **snapshot-local** category + original name; duplicates are rejected. A new game build can rename or relocate objects, and a source might use coordinate-derived names rather than engine identity.
- `attached` is retained as an observation without a new engine rule; no inference is made about destruction, capture or service behavior.
- The code rejects a catalog row claiming `mission_authored: true` or `faction_status` as established. Future verified data should live in separate evidence-backed facts rather than mutating a one-survey record.
- The initial snapshots are static copies. Refresh must use a new file and comparison review rather than silent overwrite.
- The published terrain arrays were not independently loaded or compared cell-by-cell. This PR is **not** a terrain-replacement experiment.

## Deferred verification

Run a controlled survey on an installed, build-hashed game, separately on both maps, and correlate object IDs/positions/types to MASK with a documented tolerance. Verify that each instance exists across mission start types, and whether it can be named in an objective or affected by capture. Report false positives/negatives, not just exact count equality. For the detailed prospective test matrix see `TODO.md` O22–O26.

## Prior audit continuity

See [GPT-Audit.md](GPT-Audit.md) findings A01, B01 and PC01 (in [pubCompare.md](pubCompare.md)) for versioning, project-state and native-scene motivations. The earlier recommendation to keep the repository's own higher-resolution heightmaps is unchanged.

## Result of the deferred check (2026-10-13)
The "controlled survey" was done without a play session by reading the game's scene data (`tools/extract_builtins.py`, game build 0.34.1): the MASK counts, types and positions are exact (see `candidates/builtins/README.md`), but the names are not the game's, which are `<MAP_UNIT>++type_N`. Ownership, destructibility and referencing by objectives still need the game (TODO O23-O24, `unk.builtin-references`).

The query tool of this audit's design (`catalog.py`, with an importer for the survey format) was replaced by `tools/nomlib/builtins.py` and `nom.py near`, which read `game-buildings.json`; the survey files are now a cross-check only.
