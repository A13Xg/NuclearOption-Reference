# MASK map accuracy and Horus capability comparison — 2026-10-13

## Scope and verification

Only Nuclear Option repositories. Directly inspected MASK `terrain/index.json`, `builtin/Heartland.json`, `builtin/Ignus.json`, Horus `CatalogModels.cs`, `UnitCatalog.cs`, `SupplyCapabilities.cs`, `LoadoutModels.cs`, `LoadoutService.cs`, `HorusOrdnanceTargeting.cs`, and our `world/terrain/terrain.json`, `world/maps.json`, `world/coordinates.json`, `registries/aircraft.json`, and `registries/supply-unit-types.json`. The published underlying binary height arrays were **not obtained or numerically compared**: the comparison is metadata and JSON-content based, not an actual per-cell elevation accuracy benchmark. Do not claim a measured accuracy improvement. GUI benefits are deliberately **out of scope**; list MASK and Horus as future GUI references only.

## MASK: exact elevation JSON metadata

| Property | Ours | MASK |
|---|---|---|
| Heartland grid | 4096×4096 (16,777,216 cells) | 1639×1639 (2,686,321 cells) |
| Heartland bounds X/Z | −41033.5 … +41033.5 m | −40960 … +40960 m |
| Heartland sample spacing | ~20.04 m | 50 m |
| Ignus grid | 4096×4096 (16,777,216 cells) | 3154×1535 (4,841,390 cells) |
| Ignus X bounds | −82067.1 … +82067.1 m | −78072.9 … +79573.5 m |
| Ignus Z bounds | −82067.1 … +82067.1 m | −39419.9 … +37316.3 m |
| Ignus spacing | ~40.08 m | 50 m |
| Bytes per elevation cell | int16 LE | int16 LE |
| Storage | gzip-compressed per-map height array | raw binary per-map height array |
| Coordinate orientation | x east, z north, rows N→S | world x/z, rows N→S |
| Game version | documented as 0.34.1/build 3413400940 | `0.34.1_111fcd8b50e6` |
| Timestamp | no per-heightmap capture timestamp in inspected terrain metadata | Heartland 2026-09-02T10:22:42Z, Ignus 2026-09-02T09:46:15Z |

**Exact comparisons calculated from the JSON values:** Heartland cell ratio ours/MASK = ~6.25; Ignus ratio ~3.47. Mask Ignus bounding-rectangle width = 157,646.4 m, height = 76,736.2 m; ours = 164,134.2 m both axes; MASK bounds cover about **44.8%** of our Ignus terrain bounding-rectangle area. These are coverage extents, **not the complete game/editor playable area** and not proof that the rest contains useful land. The grids are differently registered; do not resample by array index or assume a common origin. MASK Heartland bounds differ by 73.5 m at each edge. Ignus is markedly asymmetric in MASK's bounds whereas ours is centered.

Our metadata gives an actual external comparison to game replay heights: Terrain1 median error −3.1 m; 93% of replay points within 25 m (3491 comparisons), and explicit warnings on heightmap coastline accuracy. MASK's `terrain/index.json` supplies **no comparable replay-vs-heightmap error metrics**. Sampling density alone does not prove more faithful elevation: truth is dependent on capture method and build. An objective comparison requires original numeric arrays and common in-game reference observations.

### MASK's second map dataset is not terrain

`builtin/Heartland.json` and `builtin/Ignus.json` have `_format: mask-builtin`, source survey filenames/timestamps (2026-09-11), arrays for aircraft, vehicles, ships and buildings, and record **121** Heartland and **106** Ignus built-in building objects. Aircraft/vehicles/ships arrays were **empty in both examined snapshots**; do not infer they can never be map-provided in another build/mode. Each building carries `type`, `faction` (intentionally empty), `observedSide`, `attached`, `UniqueName`, `globalPosition`, and `placement: BuiltIn`. MASK explicitly notes `observedSide` is what **one survey** saw and faction inference from mission context/airbase association is not an engine-owned, permanent faction truth.

Our `world/maps.json` and `world/coordinates.json` represent valid keys, aliases, reference grid and transforms, not equivalent built-in scene object lists. The formats solve different problems and are **complementary, not interchangeable**. Do not put built-in objects into `registries/buildings.json` (that file describes types), nor emit them into mission `buildings` by default (would create duplicates/incorrect ownership).

**Recommendation: preserve our terrain as default.** Add `candidates/builtins/<map>.json` with source/game version/observed vs inferred fields, coordinate uncertainty, identity namespace, and optional relationship to native airbases; use `unknown` for capabilities or uncertain ownership. Add a map-registration checker and entity sampling comparison to the next game-session tests. Consider MASK's smaller 50 m tiles only as optional derived rendering/analysis caches, *not* the canonical terrain.

### Pros and cons of terrain replacement or merge

| Strategy | Benefit | Cost/risk | Verdict |
|---|---|---|---|
| Replace ours with MASK elevation | Smaller raw arrays, simpler fixed 50 m sampling | Loss of Heartland detail, narrower Ignus coverage, uncertain height error, two unverified capture versions | **Reject** |
| Use both as interchangeable “ground truth” | Two independent sources to cross-check | Conflicts may be sampling/registration/build differences; nondeterminism in placement | **Reject without provenance and adjudication** |
| Keep ours + add verified built-ins | More complete scene context without changing current placement rules | Dynamic scene/ownership/identity may vary; requires game test | **Recommended** |
| Add optional MASK-style coarse cache computed from ours | Faster area queries and map rendering, reproducible from one source | Extra derived artifact to regenerate/version | Optional; not core mission correctness |
| Per-cell benchmark and selective replacement | Could identify true error pockets if same-build truth exists | Need actual binary files, coordinate interpolation, game replay reference, coastline masks and error quantiles | **Research experiment, not change yet** |

### Accuracy verification protocol

1. Confirm both grid transforms from metadata and validate horizontal extents/cell count/binary byte lengths.
2. Sample the **same known x,z** locations via each implementation's interpolation (proper origin/spacing); avoid comparing same array indices.
3. Against same-build in-game terrain heights and known placed editor objects, report median, mean absolute, 90th/95th/99th absolute error, bias, coast/water false classifications, max errors, and out-of-coverage counts separately by map.
4. Measure terrain-dependent **decision disagreements**: land/water, clearance, placement viability, runway levelness, line-of-sight; prioritize *false-safe* predictions over aggregate height RMSE.
5. Version-pin each source. Use per-region superiority only after repeated same-version checks; never claim 20 m resolution means 20 m accuracy.

## Horus: data and engine capabilities that our base model does not equivalently implement

Horus uses live game definitions; ours has a static, evidence-backed file-schema model. Statements below mean “a more explicit/detailed model was identified in inspected Horus code than in our examined corresponding registries and tools,” **not that every field is entirely absent from our entire repo**. Transfer *concepts*, not unverified runtime values, into build-pinned evidence.

### H01 — P1: tri-state, context-dependent unit definition availability

Horus `CatalogEntry` stores `UnitDefinition`, `JsonKey`, `Source`, `SpawnKind`, `PlacementSurface`, `NetworkRegistration`, `AllowedInCurrentMode`, plus `CatalogFlags` for disabled, event, unlabeled, lookup-only, duplicate JSON key, logistics, ammunition, naval resupply, fuel, storage, live ordnance, strategic, experimental, modded and nuclear. `CapabilityState` = `Yes/No/Unknown`; `UnitCatalog` inspects active encyclopedia definitions and exposes key conflicts.

Our registries identify types/display names and some flags (e.g. `requires_event_content`), and our rules distinguish verified from untested gameplay, but do not provide an **equivalent unified capability catalog** or contextual spawn-registration provenance. Crucial distinctions: **definition exists ≠ registered ≠ allowed in current mode ≠ spawnable in given location/medium**. Add cross-cutting capabilities and source/version/conflict metadata, not simply additional hardcoded boolean fields.

### H02 — P1: explicit logistics and resupply capability data

Horus `SupplyCapabilities` separates `HasRearmer`, `HasRefueler`, `HasUnitStorage`, `HasWarheadStorage`, tri-state `CanRearmAircraft`, `CanRearmVehicles`, `CanResupplyShips`, nullable `RearmRange`, `RearmCapacity`, `RefuelRange`, `RearmerSingleUse`, `RefuelerSingleUse`, diagnostic source, and flags. It inspects prefab components defensively and leaves unsupported/unreadable reflection at `Unknown`. Our `registries/supply-unit-types.json` enumerates supply-unit *keys*, not this functional service/capacity matrix. This is a real omission for agents selecting logistics support, reinforcements and sustainability. Add a separate evidence-tagged `logistics-capabilities.json`; distinguish eligibility from actually verified behavior and service conditions.

### H03 — P2: hardpoint operational constraints and source-aware loadout resolution

Our `registries/aircraft-hardpoints.json`, `registries/weapon-mounts.json` and validator already cover station options, exclusive station conflicts, event content and mount validity. Horus adds `LoadoutDraft` with origin `Default / StandardPreset / CurrentSession / HorusSavedPreset / CopyCurrentAircraft / CustomHardpoints / RandomStandardPreset`, `SourceId`, aircraft/mount JSON keys, fuel ratio, livery and symmetry policy; `LoadoutApplyStatus` distinguishes `DefinitionMismatch`, `NoHardpoints`, `InvalidHardpointCount`, `ValidationFailed`, etc. `LoadoutService` can query legal mounts from the **currently loaded** game definitions/restrictions.

For our agent backend, the benefit is **capability-constrained loadout synthesis**, selection between native presets and ad hoc weapons, richer per-station diagnostic reason codes, and provenance of what was selected. Do not import a runtime preset as a guaranteed valid saved-mission loadout until serialization and in-game spawning are tested.

### H04 — P2: spawn surfaces and definition categories

Horus distinguishes `SpawnKind` (Aircraft, Vehicle, Ship, Building, Scenery, Missile, Container, Other) from `PlacementSurface` (Ground, Air, Sea, Free) and from network registration. Our schema and unit categories plus terrain rules partly encode similar concepts, but not one explicit capability predicate. Add evidence-backed placement-surface metadata with movement/service requirements and exceptions. Do not deduce that every entity of one category accepts any placement on that surface.

### H05 — P2: live ordnance target modes and restrictions

Horus defines `WorldPoint`, `TrackSelected`, `ImpactSelected` in `HorusOrdnanceTargetMode`, with a policy for selected target requirement, native seeker requirement, and target-relative spawn. Our V6 missile schema exposes `targetUnitName`, `guidingUnit`, `startingSpeed` but does not equivalently model these live runtime targeting policies. They are **Horus-specific gameplay/spawn controls** and should be treated as a research lead: first determine which are representable in saved mission JSON; otherwise do not expand the offline mission compiler with impossible fields.

### H06 — P2: capability evidence and conflict detection as first-class outputs

Horus caches a runtime catalog revision, maintains `FindAll(jsonKey)`, source classification, duplicate-key conflicts, and explicit unknowns where reflection cannot read game-private fields. We should capture executable version, extraction timestamp, source JSON definition ID, multiple definitions per identical key, and capability confidence in immutable snapshots. Unlike our static registries, Horus can identify changes in installed definitions at runtime; unlike our facts, it does not automatically prove a specific in-game behavior. Combine these strengths while preserving that distinction.

### Horus reference only — deferred

[Horus-Mod](https://github.com/ReapeRAlan/Horus-Mod) remains a **future GUI implementation/reference source**. GUI, undo, panel, input routing, formation interaction and other presentation comparisons are **intentionally excluded from this report**.

## Recommended design, without GUI

1. Keep `schema/`, `registries/`, `library/facts.json`, and V6 mission compiler as the authoritative file-format source.
2. Add versioned **`candidates/builtins/`** map-scene instances, with strict distinction between observed and inferred attributes.
3. Add **`registries/capabilities/`** overlays: unit lifecycle/availability, spawn surface, mode access, logistics service, hardpoint resolution, and (where proven) targeting capabilities; use tri-state and contextual predicates.
4. Tie every overlay entry to source repository revision, game build, extraction mechanism, verification event and incompatible version boundaries.
5. Use an automated **reference reconciliation test** to detect key and property conflicts across registries, capability data and verified observations. Never silently promote external extracted/decompiled claims to “verified in game.”
6. Add actual experimental scenarios to verify hard cases: logistics radius/capacity, spawn-mode eligibility, built-in scene ownership and identity, and missile seeker/targeting serialization.

## Decision

**Do not replace our map files with MASK.** Its terrain JSON primarily offers a smaller, differently bounded grid and useful captured-at metadata; it has no published comparable accuracy benchmarks in the inspected file. Importing and verifying **built-in map entity instances** is the strongest immediate addition. Horus' most valuable nongraphical contribution is its **rich, tri-state runtime unit capabilities, particularly logistics/service functionality**. Keep any GUI exploration separately deferred.

## Links
- [MASK terrain/index.json](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/terrain/index.json)
- [MASK built-in Heartland](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/builtin/Heartland.json)
- [MASK built-in Ignus](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/builtin/Ignus.json)
- [Horus CatalogModels.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Data/CatalogModels.cs)
- [Horus SupplyCapabilities.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Data/SupplyCapabilities.cs)
- [Horus LoadoutService.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Loadouts/LoadoutService.cs)
- [Our terrain metadata](https://github.com/A13Xg/NuclearOption-Reference/blob/main/world/terrain/terrain.json)
