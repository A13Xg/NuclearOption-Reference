# Public Nuclear Option repository comparison

**Research date:** 2026-10-13  
**Internal baseline:** [A13Xg/NuclearOption-Reference](https://github.com/A13Xg/NuclearOption-Reference), JsonVersion 6, evidence-led schema + registry + spec compiler + validator + graph analyzer.  
**Scope:** Public repositories **specifically for Shockfront Studios' game Nuclear Option**. Comparisons reflect inspected source files, not independently run games. Different project goals must not be mistaken for implementation deficiencies.

## Executive verdict

For **offline, evidence-backed JSON mission generation** NuclearOption-Reference has the strongest *demonstrated architecture among those inspected*: typed schema, game-key registries, reusable components, high-level compiler, rule validator, graph analyzer, and linked observations. **MASK** is significantly ahead on **GUI spatial/terrain/threat analysis**; **Horus** is ahead on **runtime game-derived capabilities and interactive editing**; **no-mission-analysis** is a valuable distinct **original built-in mission evidence** source; **NO_MissionGen** is simpler but uses legacy mission JSON. No reviewed project supplies an equivalent complete, unified *agent + offline GUI + evidence-led V6 mission-authoring system*.

This is an architecture comparison, **not a benchmark**. We did not compile, execute or game-test the public projects. Do not assume their data agrees with the game build used by our repository.

## Comparison matrix

| Project | Data model / provenance | Authoring / UI | Main advantage over ours | Main limitation for our goal |
|---|---|---|---|---|
| [NO_MissionGen](https://github.com/VelonacepsCalyxEggs/NO_MissionGen) | `templates/mission_template.json` uses `JsonVersion: 2`, `FACTIONS` and legacy `objectives` graph; Python `Aircraft` class emits direct dictionaries | Simple editable constants, JSON templates | Low-friction quick mission generation | Legacy schema, hardcoded runtime parameters; no comparable current V6 structured validation observed |
| [no-mission-analysis](https://github.com/9138noms/no-mission-analysis) | Original Unity `TextAsset` built-in missions, byte-preserving BepInEx dumper; explanatory objective/trigger graph | Static diagrams and Markdown | Independent game-authored complex mission-chain evidence; confirms upgrade changes matter | Primarily analysis, not a general builder; sample old `Data`/numeric types are not V6 generation targets |
| [MASK: nuclear-option-mission-planner](https://github.com/BlackoutBrannon/nuclear-option-mission-planner) | `builtin/Heartland.json` / `Ignus.json` with survey metadata and inferred side; `ranges.json` extracted sensors/weapons/airframes; sampled binary terrain/tiles; mission is read-only input | WebView2/HTML/JavaScript tactical map, threat and flight-planning tools | Map UX, line-of-sight, sampled hazard envelopes, route exposure, built-in unit overlay and tactical export | Planner does not author/validate the game's objective/outcome JSON; its own plan file is not a mission-spec IR |
| [Horus-Mod](https://github.com/ReapeRAlan/Horus-Mod) | Runtime C# game `UnitDefinition` catalog with `SpawnKind`, `PlacementSurface`, `NetworkRegistration`, tri-state capabilities and flags; `LoadoutDraft` keyed by aircraft and mount keys | In-game GM UI, spawn, select, formation, undo, hardpoint editing | Runtime-native unit capabilities; polished interactive mutation patterns; loadout validation/diagnostics | Live game/BepInEx dependency; does not provide our offline V6 mission compilation and evidence-locked schema |
| **Ours** | `schema/`, `registries/`, `library/{components,entities,relations,facts,unknowns}`, `world/`, `rules.json` | CLI + agent skill, JSON compilation/edit operations | Verifiability, schema semantics, repeatable agentic construction, static graph diagnostics | No GUI, no unified round-trippable project model, incomplete tactical capability overlay |

## Source-level contrasts

### 1. NO_MissionGen: old positional format vs canonical named V6 fields

- Inspected: [missionGen.py](https://github.com/VelonacepsCalyxEggs/NO_MissionGen/blob/main/missionGen.py), [mission template](https://github.com/VelonacepsCalyxEggs/NO_MissionGen/blob/main/templates/mission_template.json), [objective template](https://github.com/VelonacepsCalyxEggs/NO_MissionGen/blob/main/templates/objective_templates.json), [ship template](https://github.com/VelonacepsCalyxEggs/NO_MissionGen/blob/main/templates/ship_template.json).
- Their mission template declares `JsonVersion: 2` and `FACTIONS`; objective template uses an array containing `Objectives` and `Outcomes`, `Type` integers, `TypeName` labels, and generic `Data: [{StringValue, FloatValue, VectorValue}]`. Its aircraft class emits `loadout.weaponSelections`.
- Ours declares `JsonVersion: 6` with `MapKey`, `factions`, `objectives`, `outcomes` at the top level, type-name enums, specific named fields, and `savedLoadout.Selected` keyed mounts. The structures are **different versions and not interchangeable**.
- Their direct-write file path `QuickGenMission.json` is quick but can overwrite content, whereas our compiler validates before generation and our installation path has ownership checks; **our raw `Mission.save` also needs atomic/concurrent save hardening** (see GPT-Audit.md B05).
- **Winner for autonomous V6 generation: ours.** Keep the idea of an easy 'quick mission' recipe, not V2 structures.

### 2. no-mission-analysis: original game data rather than builder metadata

- Inspected [README](https://github.com/9138noms/no-mission-analysis) and [Escalation objectives](https://github.com/9138noms/no-mission-analysis/blob/main/escalation/objectives.md).
- This project dumps original built-in Unity `TextAsset` mission content without editor re-save; original older data uses `objectives.Objectives/Outcomes` and indexed `Data` slots. It explicitly notes `CompleteOrder` index mapping and warns that game editor load/save transforms serializations.
- In its Escalation analysis, both factions' victory paths require destroying facilities **and** sinking the other carrier; reinforcement uses damage-trigger -> message delay -> 600 s wait -> simultaneous carrier and escort spawn. This is a valuable complex DAG and time-chain corpus for our `nomlib.graph` and mission builder.
- **Winner for original built-in mission provenance: no-mission-analysis** (its purpose). **Winner for current V6 synthesis and editable constraints: ours.**
- **Adopt:** a read-only, copyright-conscious fixture ingestion pipeline that labels source game build, built-in unmodified bytes vs editor-upgraded V6. Test graph and semantic translation of multi-branch objectives, delayed fleets, and win conditions. Do not directly translate legacy numeric fields without editor/version evidence.

### 3. MASK: richer tactical model, but not an objective editor

- Inspected [README](https://github.com/BlackoutBrannon/nuclear-option-mission-planner), [ranges.json](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/ranges.json), [builtin/Heartland.json](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/builtin/Heartland.json), [unit parser](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/src/04-units.js), [terrain](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/src/07-terrain.js), [flights](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/src/08-flights.js), and [WebView host bridge](https://github.com/BlackoutBrannon/nuclear-option-mission-planner/blob/main/shell/HostBridge.cs).
- Their `ranges.json` is richly structured: `_build` and extraction provenance; `units[unitKey]` carries role/name, RCS, visual range, sensor arrays, gun/missile envelopes, target-speed constraints and weapon flight models; `arsenal` and `airframes` are separate. These are **tactical simulation facts**, absent as a comparable capability layer from ours.
- `builtin/Heartland.json` includes **map-provided units that are absent from mission JSON**, and carries `observedSide`, `attached`, `placement`, and source survey timestamp, while distinguishing observed faction from logical inference. Their unit parser derives a stable-ish key from `UniqueName` or type + 5 m rounded location. Our `registries/` defines type keys and `world/` defines map/terrain, but does not carry the same full scene instance overlay. **This is a real new coverage opportunity:** otherwise GUI/agent might inaccurately assume that units not authored in JSON do not exist on the battlefield.
- Their terrain uses **50 m int16 sampling** for fast browser loading and visual line-of-sight. Our `world/terrain/terrain.json` declares **4096×4096 int16, ~20 m Heartland pixel** with gzip and documented validation error. The larger/resolution-different surfaces are optimized for different goals. **Do not call either inherently more accurate** without same-source map registration and height comparisons; our own metadata says heightmap is approximate.
- MASK's flights are `[{waypoints: [{x,z,alt},...]}]` UI-planning objects with exposure categories, not native `objectives` / `outcomes`. The WebView2 bridge has request IDs and JSON actions for file open/save, a useful precedent for separating GUI frontend from host filesystem operations.
- **Winner for GUI tactical awareness: MASK**; **winner for mission serialization and validation: ours**. **Adopt with independent verification:** derived `tactical-capabilities.json` (sensors, threat envelopes, weapons, signatures, detection provenance), built-in scene overlays, and browser-efficient terrain levels of detail. A route-risk score must be labeled *predicted* and version-specific; it cannot be substituted for engine-run verification.

### 4. Horus: dynamic runtime catalog and UI mutation primitives

- Inspected [CatalogModels.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Data/CatalogModels.cs), [UnitCatalog.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Data/UnitCatalog.cs), [LoadoutModels.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Loadouts/LoadoutModels.cs), [FormationSolver.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Placement/FormationSolver.cs), and [HorusUndo.cs](https://github.com/ReapeRAlan/Horus-Mod/blob/main/src/Interaction/HorusUndo.cs).
- Their unit catalog directly traverses live game definitions (and related encyclopedia data). `CatalogEntry` adds `JsonKey`, `Source`, category/role, `SpawnKind`, `PlacementSurface`, `NetworkRegistration`, `CatalogFlags`, supply capabilities, and `AllowedInCurrentMode`. `CapabilityState` is `Yes/No/Unknown`. They explicitly flag duplicate JSON keys and lookup-only assets. Our static registries are more portable and evidence-oriented, but can drift after game patches and do not expose identical rich runtime capability/availability classification.
- Their `LoadoutDraft` holds `AircraftJsonKey`, `Source/SourceId`, `WeaponMountJsonKeys`, fuel, livery and symmetry; `LoadoutValidationIssue` includes hardpoint index, code, severity and message. This is a better **GUI interaction and feedback model** than relying solely on a serializable weapon array and generic warnings. Their README further distinguishes native presets vs session-presets and validates mount availability against hardpoints and game restrictions.
- Their `FormationSolver` supports line, column, grid, circle and V. Our component library includes `group.formation` but describes a line of aircraft; fleet, cluster and convoy are separate components. This is a concrete ergonomics/expressiveness advantage for Horus, though its formations are *live-unit placement* rather than persistent mission group semantics.
- Their `HorusUndo` encapsulates reversible moves/spawns/deletes for interactive operations. This validates the usefulness of the command/undo pattern recommended in GPT-Audit.md B05. Live runtime undo is not proof of safe offline JSON save/undo, and its particular mechanics need not be copied.
- **Winner for live capability discovery and interactive manipulation: Horus**; **winner for offline mission generation and cited game behavior: ours**.
- **Adopt conceptually:** tri-state capability attributes, source/build/availability flags, typed placement surfaces, structured loadout diagnostics, formation shape options, and reversible command boundaries. Use static snapshots for agents/offline GUI; optionally ingest *consented and version-tagged* runtime surveys from the installed game.

## New findings and suggested implementation priority

| ID | Priority | Gap / proposal | Why public comparison matters |
|---|---|---|---|
| PC01 | P1 | **Map-provided built-in entities** distinct from mission-authored units, with provenance and inferred/observed ownership | MASK contains surveyed built-in scene entities not present in mission files |
| PC02 | P1 | **Runtime capability & availability catalog**: `yes/no/unknown`, spawn kind, surface, event/disabled/lookup-only, registration, duplicate-key provenance | Horus models the difference between a known definition and a usable/spawnable unit |
| PC03 | P1 | **Tactical knowledge is a separate layer** from file syntax: radar/IR/visual, RCS, weapon ranges, LOS and weapon flight model; versioned and explicitly predictive | MASK provides substantial tactical data not represented in mission registries |
| PC04 | P2 | **Loadout drafting and diagnostics** with source/preset identity and hardpoint-indexed warnings; validate native hardpoint symmetry and mount eligibility | Horus offers a stronger interactive hardpoint-edit data contract |
| PC05 | P2 | **Broader formation templates**: line/column/grid/circle/V with shared explicit geometry, idempotent regeneration and unit counts | Horus supports more formation shapes; useful for both agent directives and GUI gestures |
| PC06 | P2 | **Cross-version built-in mission chain fixtures** and semantic graph/time tests, not directly importing obsolete serializer structs as V6 | no-mission-analysis contributes real large mission DAGs and old-format evidence |
| PC07 | P2 | **Dual-resolution terrain delivery and presentation transforms** with map-provided entity overlays, hover/pick and route visualization | MASK is a practical reference for interactive map workflows; ours has richer heightmap metadata |
| PC08 | P2 | **Shared GUI host/API boundary** with request/reply correlation and reversible edit commands | MASK provides host bridge; Horus provides reversible action pattern |
| PC09 | P3 | **Quick-generation presets** for 1-click missions, constrained by the current V6 compiler instead of legacy direct mutation | NO_MissionGen is low-friction, but its old serializer is not appropriate for our authoritative model |

### Recommended module boundaries

```text
                         Agent           GUI
                            \            /
                         shared project IR
                         (see GPT-Audit B01)
                                 |
       +-------------------------+------------------------+
       |                         |                        |
  Syntax + rules            Scene catalog             Tactical model
  schema/registries         built-ins + runtime       sensors/weapons/LOS
  library/facts             surveys + availability    predictions by version
       |                         |                        |
       +------------- compile/validate/graph ------------+
                                 |
                    game V6 JSON + preview
```

**Important separation:** external tactical estimates and dynamic runtime information should enrich generation choices and UI warnings, **not silently override an empirically verified mission-schema rule**. Every added fact needs `source_repo`, upstream revision, `game_build`, extraction date, evidence method and validation state.

### Concrete cross-repo verification tasks

1. Diff ours vs Horus' catalog by actual **JSON key** (not human display name), classify only-in-each sets, disabled/event-only/lookup-only, and check against an actual installed build. Avoid inferring a game mismatch from a modded or runtime-only definition.
2. Check MASK's built-in scene-overlay coordinates against the same-build game survey and our coordinate system; handle map defaults and native objects not in mission JSON.
3. Check MASK's `ranges.json` extracted unit keys against our registries and flag renamed/unknown keys; compare actual weapon hardpoint data to our weapon-mount registry before adopting constraints.
4. Use original Escalation graph and an editor-upgraded V6 equivalent to test start/reachability, multiple chained objectives, carrier reinforcement delays and end states.
5. Build a `CapabilitySource` model with certainty and provenance rather than one simplistic `verified` boolean. Distinguish `game-definition-present`, `mission-file-valid`, `can-spawn-in-context`, `AI-can-land`, `player-can-spawn`, `can-use-weapon` and `behavior-observed`.
6. Use two independent authoring clients (GUI and agent) to generate the same formation/event mission through the shared core. Compare normalized emitted JSON and constraints.

## Exclusions

- [Shockfront-Studios/Nuclear-Option-Mods](https://github.com/Shockfront-Studios/Nuclear-Option-Mods): official Unity skin/mod-build setup, **not** a comparable mission JSON authoring model.
- [DontKnowWhatImDoingHere/NOCommander](https://github.com/DontKnowWhatImDoingHere/NOCommander): relevant *in-game* RTS control and tactical map, but not a comparable offline mission generator; useful for a separate UI interaction study.
- [WindowsGSM.NuclearOption](https://github.com/RaylaValdez/WindowsGSM.NuclearOption): dedicated-server configuration and mission rotation, not mission scenario authoring.
- Games besides **Nuclear Option**, even if their mission editors are similar, were not considered.

## Source verification / caveats

Inspected GitHub repository trees and the specific linked source files through GitHub. Public statements about game-code-derived models and built-in assets are **third-party claims** unless separately reproduced. No source code was copied. No local tests were run against the public projects or an installed version of Nuclear Option. The comparison ranks suitability for **the user's stated goal**, not overall project quality.

## Focused follow-up: direct MASK map JSON / Horus non-GUI capabilities

See [mapCapabilityCompare.md](mapCapabilityCompare.md) for the direct metadata comparison, precision and coverage tradeoffs, built-in scene-object differences, accuracy verification protocol, and a detailed Horus runtime capabilities assessment. **Decision:** keep our current heightmaps; verify and supplement them with MASK-style built-in entity surveys rather than replace them. Prioritize Horus-style tri-state unit availability and logistics/service capability metadata. GUI comparison deferred to future work.
