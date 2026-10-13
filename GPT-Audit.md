# GPT Audit — 2026-10-13

## Scope, provenance and limits

Repository: `A13Xg/NuclearOption-Reference`, base branch `main`, audited tree/HEAD `76c0d25452b3e5e6ed68db5283dce98c27b90a25`. Last commit located: **2026-10-13 07:37:14 UTC**, “Update session 22 record” ([commit](https://github.com/A13Xg/NuclearOption-Reference/commit/76c0d25452b3e5e6ed68db5283dce98c27b90a25)). The recursive Git tree contains **480 files** and was **not truncated**; this review inventoried the complete tree and read selected central source files, not every byte of all 480 files. No local checkout, installed game, real replay execution, or CI run was available in this review; **do not interpret any item here as a reproduced failure unless explicitly stated**.

Areas inspected include `README.md`, `ROADMAP.md`, `TODO.md`, `ONBOARDING.md`, `library/DESIGN.md`, `library/unknowns.json`, `library/facts.json`, `schema/mission.schema.json`, `tests/test_suites.py`, `.github/workflows/tests.yml`, `tools/test_framework.py`, `tools/nomlib/compile.py`, `tools/index.py`, and `skills/nuclear-option-missions/SKILL.md`. A substantial part of the project correctly treats game-observed facts, editor-authored shapes, code-derived predictions, and unresolved questions differently. Retain that evidence policy.

**Finding taxonomy:** “Observed” = confirmed by repository contents or external release notes; “Risk” = concrete possible failure without reproduction; “Gap” = missing architecture or assurance. Priorities reflect potential impact, not verified game breakage.

## Findings, prioritized

### A01 — P1 / Observed: verification target lags public game release

`README.md` and `skills/nuclear-option-missions/SKILL.md` identify **0.34.1**, build hash `3413400940`, as the tested baseline. SteamDB identifies **Patch 0.34.2, August 12, 2026**, and the game wiki lists 0.34.2 on August 13. The patch notes include mission-editor-relevant changes: multiple-airframe placement, graph-outcome pin connections, improved mission-load error overlay, and player-controlled Neutral restrictions. This is **not evidence that current schemas are broken**, but it invalidates any assumption that the project has been regression-tested against the latest documented patch.

**Action:** follow existing `TODO.md` P02: record installed executable version/build hash, re-extract/survey editor-created JSON from 0.34.2, diff schema/registries/editor defaults, run validation and headless sessions, re-evaluate Neutral constraints, and update baseline only after evidence is archived. Make a versioned compatibility matrix rather than overwriting historical 0.34.1 observations.

Sources: [SteamDB 0.34.2 patch notes](https://steamdb.info/patchnotes/24702317/), [Nuclear Option development/version history](https://nuclearoption.wiki.gg/wiki/Development).

### A02 — P1 / Observed gap: CI validates code and fixtures, not current game behavior

`.github/workflows/tests.yml` executes `pytest -q` on Ubuntu/Python 3.11. `tests/test_suites.py` delegates to three local scripts and `promote_loadout_registries.py`; it explicitly describes game-dependent runs as skipped without game data. The current CI can therefore pass even if the installed game's current parser/runtime rejects a generated scenario.

**Action:** preserve fast hermetic PR CI, but separately publish an opt-in, Windows/game-installed integration matrix with actual version, executable hash, scenario hash, replay/log artifacts, and test status `passed / failed / not run`. Never use a green hermetic check as “works in game.” Treat missing game tests as **not run**, not success.

### A03 — P1 / Observed gap: parts of the mission schema are open-ended

In `schema/mission.schema.json`, `pilots.items` accepts any object; `unitInventories` accepts any array element; `missiles.items` has several typed properties but does not reject additional fields (and `type` is unrestricted text). Contrast with the explicit `additionalProperties: false` in several other schema objects. These areas are weaker than the repository's advertised closed vocabulary and cannot alone detect typos or incorrect relationships. Whether this permissiveness is intentional for unverified game fields needs determining before tightening.

**Action:** create per-section coverage metadata (`verified complete`, `partial`, `opaque`), document intentional open fields, collect editor-written exemplars, and introduce strict **opt-in** validation only once the available evidence supports it. Do not globally close permissive objects and risk false rejections of valid editor saves. Add typo-negative and round-trip tests.

### A04 — P1 / Risk: version-sensitive data may be presented without compatibility constraints

`registries/`, `schema/`, `world/`, candidate extractions and game-runtime facts serve different purposes, but version identity is currently mainly documented in the README/skill. A downstream agent or GUI could combine schema from one build with a registry/editor behavior from another without machine-enforced version checks.

**Action:** write a machine-readable `compatibility.json` manifest containing exact game version/hash, JsonVersion, captured-at date, data provenance, extractor version, and last-tested status per artifact family. Warn (do not silently mutate) when game version differs; preserve versioned snapshots.

### A05 — P2 / Observed architectural gap: no GUI design specification

No GUI-specific spec, wireframes, frontend source, or user-interaction contract was found in the entire 480-path inventory. `library/DESIGN.md` describes a programmatic spec/compiler, not a graphical interface. `tools/mission_builder.py` is a Python utility; `library/components/` and `library/relations.json` are potential GUI metadata sources, not a UX specification.

**Action:** add `GUI-DESIGN.md` separately when building the GUI. Define: mission file lifecycle and lossless import/export; map/terrain coordinate transform and altitude modes; selection, multi-select, clone and bulk edits; schema-driven property inspector with source/evidence badges; objective/outcome DAG and temporal dependencies; asset palette and loadout compatibility; errors/warnings inline; undo/redo transaction model; state serialization; snapshot tests and representative mission end-to-end tests. **Use the existing compiler/schema/registry as the single source of truth**, not independent hardcoded UI enum lists. Ensure edits to imported JSON do not silently discard unknown fields. A useful MVP is map canvas + searchable unit palette + property inspector + live validate/compile, followed by event graph and loadout editor.

### A06 — P2 / Observed coverage boundary: runtime objective behavior is not fully settled

`library/unknowns.json` explicitly lists unresolved carrier launches, `SpotUnit` distances, `ModifyFaction` side effects, Neutral behavior, custom VTOL service, ship/airbase player spawns, route influence, and several other edge cases. These are **already tracked unknowns, not newly discovered defects**. `ROADMAP.md` properly distinguishes observed behavior from extrapolation.

**Action:** prioritize reproducible probes by **generation failure severity × usage frequency × experimental cost**, not just curiosity. For each hypothesis store controls, counterexamples, sample size, environment/build version, expected log/replay signature, and confidence. Preserve contradictory runs as evidence; do not elevate one run into universal behavior.

### A07 — P2 / Risk: cross-layer evidence consistency needs stronger machine enforcement

`tools/test_framework.py` performs important checks: fact evidence paths exist, component/card identities resolve, index entries are present, TODO IDs are unique, known session results are pinned, and documentation counts align. A path-exists test alone, however, does not establish that an evidence item supports the precise claim or that its referenced build matches the target runtime.

**Action:** add a structured claim-to-evidence matrix with evidence type, version, observation, counterexamples, run IDs, and confidence. Fail on broken paths/IDs and stale generated files; warn on unsupported semantic claims, conflicting observations, or unknown provenance. Support offline CI verification of hashes and fixture consistency separately from in-game replication.

### A08 — P2 / Risk: validation needs explicit negative/round-trip compatibility corpus

The current project has many discovery fixtures and test scripts, but passing a JSON-schema or spec compile test is not equivalent to an Editor save/load round trip or compatibility with older JsonVersion inputs. `ROADMAP.md` notes legacy JsonVersion 2/4/5 conversion; `mission.schema.json` only accepts 6, which is appropriate for emission but leaves conversion responsibility with the game.

**Action:** build a golden corpus of editor-authored input -> parsed internal representation -> emitted V6 -> game/editor reload; verify stable semantics, refs, naming, group counts, objectives/outcomes, loadouts, faction ownership and map positions. Include invalid-but-parseable, unknown-field, Unicode, duplicate-name, partial/omitted-field, and older-version fixtures with expected dispositions. Distinguish lossless preservation from normalized output.

### A09 — P3 / UX/integration risk: external editor workflow and file ownership

The game's own Mission Editor and Steam Workshop have a specific save/load workflow; community guidance describes copying Workshop JSON into the editor's user folder and reloading. Such community instructions are not authoritative API documentation and may differ across versions.

**Action:** integration should never blindly overwrite third-party Workshop content. Use explicit import, generated-directory ownership marker, atomic writes/backups and dry-run diffs. Re-test install/import paths on the actual target game version.

Source: [Steam community guide](https://steamcommunity.com/sharedfiles/filedetails/?id=3366534536).

## Recommended implementation sequence

1. **Version gate:** run `TODO.md` P02 on installed 0.34.2 (or whatever current executable reports), record version and evidence, update compatibility manifest; confirm whether the editor changes introduce new JSON fields.
2. **Coverage inventory:** annotate every mission schema section and registry with strictness, evidence type and game build; prioritize opaque `pilots`, `unitInventories`, and `missiles`.
3. **Assurance:** enhance CI reporting to show skipped game-dependent checks explicitly; add golden round-trip/negative examples and evidence provenance checks.
4. **GUI contract:** draft `GUI-DESIGN.md` and prototype through existing schema/components/compiler; do not fork the domain model.
5. **Targeted experiments:** execute `TODO.md` P06 (session 23) and selected high-risk unknowns with logged controls, then promote only confirmed findings.

## What this review did *not* prove

- No syntax, unit-test or headless failures were reproduced; no full-file static-analysis pass was executed locally.
- The 0.34.2 patch notes do not by themselves establish breaking JsonVersion or unit-registry changes.
- The permissive schema sections may intentionally preserve forward-compatible data.
- No recommendation here should erase, reinterpret or supersede stronger in-repo gameplay evidence without a fresh run.

**Audit outcome:** no confirmed critical runtime defect from this source-inspection pass; the highest-priority actionable issue is verification/provenance against the newer game build, followed by explicit schema coverage and automated round-trip/integration assurance.


## Follow-up research — 2026-10-13 (external changelog and cross-layer checks)

This follow-up uses [official Steam game announcements](https://steamcommunity.com/app/2168680/announcements/), the [Nuclear Option wiki version history](https://nuclearoption.wiki.gg/wiki/Development), and a [third-party analysis of original built-in missions](https://github.com/9138noms/no-mission-analysis). Public changelogs are evidence of changes, **not proof of the resulting serialized fields or a reproduced failure in this repository**. Specific code and registry references below were inspected on the original base tree.

### A10 — P1 / Targeted compatibility risk: five aircraft have 0.34.1 loadout migration warnings

The official **July 31, 2026, 0.34.1** notes explicitly warn that older custom mission loadouts must be reassigned for **CI-22 Cricket (`COIN`), A-19 Brawler (`CAS1`), SAH-46 Chicane (`AttackHelo1`), UH-90 Ibis (`UtilityHelo1`), and VL-49 Tarantula (`QuadVTOL1`)** because pylons were added/split. `registries/aircraft-hardpoints.json` and associated tests document current station sets, but schema/validation of current station counts cannot determine whether an *imported old mission* still semantically mounts what its author intended.

**Action:** add a loadout migration audit for these five types: compare actual pre-0.34.1 editor saves with 0.34.1/0.34.2 post-editor reloads, assert station-to-weapon mapping and exclusion indices, and report a **semantic-migration warning** on affected older source files. Do not auto-repair without the prior hardpoint layout and explicit user approval; a list with a valid current length can still represent a different intended arrangement.

Source: [Official 0.34.1 release notes](https://steamcommunity.com/app/2168680/announcements/), “Known Issues” under 0.34.1.

### A11 — P1 / Version-specific acceptance test: VT-7 player spawn at South Boscali

The official **August 12, 2026, 0.34.2** patch specifically fixes a **VT-7 Vagrant** being unspawnable from the **South Boscali General Aviation hangar**. The repository includes `VTOLTrainer1` in `registries/ai-airbase-landings.json` for that airbase; however, this registry is explicitly about **unattended AI aircraft coming to rest after being spawned in the air**, not player selection/hangar spawn. These are different capabilities. Do **not** treat the existing AI landing result as proof of player-spawn availability, or mislabel it an inconsistency.

**Action:** introduce independent, versioned capability predicates `can_ai_land`, `can_player_spawn`, `can_ai_launch`, and `can_service` (unknown is an explicit possible value). Test VT-7 player spawn at this airbase on 0.34.1 and 0.34.2 when executable builds are accessible. Validate whether compiler or user-facing selection logic currently conflates these different capabilities.

Source: [Official 0.34.2 release notes](https://steamcommunity.com/app/2168680/announcements/).

### A12 — P2 / High-value semantic regression targets explicitly named in release notes

The 0.34 release on July 26 added an **aircraft skill/bravery editor setting, faction skill multipliers, missile faction/target/guiding-radar fields, RevealUnits, and ReachWaypoints completeOnEnterRange**, as well as a fundamental move from objective/outcome `Data` lists to directly serialized fields. These are particularly important for cross-layer equality because they change parser semantics, not just cosmetic UI. The current `schema/mission.schema.json` already includes `completeOnEnterRange`, missile `faction`, `targetUnitName`, `guidingUnit`, and `RevealUnit`, so **do not file those as wholly missing**. `tools/nomlib/compile.py` already handles aircraft skill. Outstanding verification is correct field naming, defaults, cross-field references, and whether the compiler/validator round-trips all relevant values; also inspect whether there is full *bravery* and faction-multiplier authoring exposure rather than assuming missing from a filename scan.

**Action:** generate a matrix of each published change → editor-authored V6 fixture → JSON Schema path → registry/card path → compiler parameter → validator rule → test; require an explicit status at each hop. Compare editor saves for each modifier to avoid inferring serialized keys from release-note display names.

Source: [Official Update 0.34 notes](https://steamcommunity.com/app/2168680/announcements/).

### A13 — P2 / Ecosystem interoperability: built-in missions provide a separate evidence channel

The third-party project [9138noms/no-mission-analysis](https://github.com/9138noms/no-mission-analysis) documents extraction of original built-in mission TextAssets without editor reserialization, and warns that the editor can alter field order, numeric precision and structure as versions upgrade. Its examples include old `Data`-based trigger arrays. **The old format is not necessarily a valid V6 schema target**: use this source to test migration and semantic preservation, not to replace current editor-written evidence.

**Action:** add a provenance-labelled corpus for (a) original built-in mission asset, (b) same mission after official editor load/save upgrade, and (c) generator output. Compare normalized semantics (objective reachability, outcomes, unit references, loadouts and win conditions), not literal serialized equality. Treat third-party claims as hypotheses until replicated.

### A14 — P2 / Coverage gap to test: editor file-management semantics and safety

The official 0.34.1 notes introduced a new file-management interface and autosave; the same patch fixed empty objective/outcome names and save-error reporting. The audit already recommends atomic writes/ownership tracking, but **autosave and editor-controlled file relocation now need targeted coexistence tests**. File-level external edits while the editor is open may be clobbered by autosave or create stale in-memory state; that is a plausible concurrency risk, not an observed failure.

**Action:** test external modification with editor open/closed, save vs autosave, filename changes, editor-generated folder moves and re-import, and the exact expected rollback/backup behavior. Distinguish generation destinations from edit-in-place destinations.

Source: [Official 0.34.1 release notes](https://steamcommunity.com/app/2168680/announcements/).

### A15 — P2 / Validation distinction: game rules vs authored-mission lint

Official 0.34.1 notes also mention altered vehicle AI target/path selection and weapon pylon availability, while 0.34.2 fixes a neutral player aircraft restriction. A static validator can prove a mission is structurally valid but cannot guarantee reachable AI movement, mission fairness, correct player-spawn offers or a satisfactory experience. This reinforces A02, not a claim of current incorrect rules.

**Action:** split reports into independent dimensions: **JSON schema**, **reference integrity**, **documented engine rejection**, **editor-normalization risk**, **runtime behavior evidence**, and **design-quality heuristic**. Have AI/GUI display the first three as hard validation and the latter categories as build-specific warnings or unresolved hypotheses.

### Explicit non-findings / avoided false positives

- `RevealUnit` (singular internal outcome Type) in the checked V6 schema is not demonstrably wrong merely because patch notes call the feature “RevealUnits.”
- `VTOLTrainer1` listed as **AI landed** at South Boscali does not contradict the pre-0.34.2 **player hangar spawning** bug.
- Original built-in missions with old `Data` arrays do not establish that V6 must accept those arrays.
- The publicly announced 0.35 devstream is about **upcoming** content, not evidence that a stable 0.35 release is installed.

### Revised top-priority next tests

1. Verify current live executable version and reconcile the 0.34.1 → 0.34.2 target, then rerun existing session corpus.
2. Run migration round-trips for all five specifically affected aircraft and demonstrate preserved stations/weapons.
3. Test independently AI land, player spawn, AI launch and service capabilities per airbase/type.
4. Build a field-by-field 0.34 change matrix with fixtures and compiler/validator coverage, particularly skill/bravery, faction multipliers and missile linking.
5. Add editor autosave coexistence and semantic mission-upgrade tests.

**Follow-up limits:** This pass inspected release notes and targeted registry/schema/validator/compiler/test content. It did not exhaustively parse all 480 files, run the game, or assert undocumented fields as facts.


## Additional source-level discrepancies (identified after the release-note comparison)

### A16 — P1 / Confirmed static coverage gap: missile references are not checked for existence

`schema/mission.schema.json` exposes `missiles[].targetUnitName` and `missiles[].guidingUnit` as unconstrained strings. In `tools/validate_mission.py`, `dangling_references()` (around lines 327–353 on the base commit) checks named refs in objectives and outcomes but **never iterates `missiles` or checks these two fields**. Consequently the specific reference-integrity pass cannot flag a typo in either missile target or guidance-unit name. Whether an external/native unit reference is valid, and whether the game tolerates a missing target, are separate questions; this is a validator-coverage finding, not a demonstrated crash.

**Action:** define semantics for target/guidance references from editor files and game tests; add validation of named mission units plus legitimate engine-provided reference forms, and tests with valid, typo, unavailable, wrong-category and late-spawned targets. Classify unknown native references cautiously rather than rejecting them wholesale.

### A17 — P2 / Confirmed source-level reporting defect: compiler can discard validator rule execution errors

`tools/validate_mission.py` sets `ok = false` if any `rule_errors` are present (approximately line 643). `tools/nomlib/compile.py` then raises `SpecError` when `res["ok"]` is false, but the constructed message list includes **only `schema_errors` and `rule_failures`** (approximately lines 760–767). A `rule_errors`-only validation result would therefore raise an exception with no description of the underlying rule execution error. This is a static control-flow conclusion, **not a reproduced runtime occurrence**.

**Action:** append every `rule_errors` entry to `SpecError`, preserving `id` and error type/message, and include `rules_skipped` in the machine report. Add a test that injects/monkeypatches a validator response with `ok=false`, empty schema/failure lists, and one `rule_errors` entry; assert a nonempty actionable failure message.

### A18 — P2 / Confirmed overapproximation: player-spawn feasibility is a heuristic, not a proof

`tools/validate_mission.py:player_spawn_possible()` (approximately lines 313–324) returns true if **any** `ModifyAirbase` outcome exists, without requiring the outcome to be reachable, assign an airbase to a joinable faction, produce a usable spawn facility, or execute before the player needs an aircraft. It also accepts any owned `airbases` entry for joinable factions, without a verified player-spawn compatibility matrix. The function's own docstring notes that buying at Maris is the only tested case. Thus a positive result should not be presented to agents as guaranteed player-spawn feasibility.

**Action:** separate `player_aircraft_initially_available`, `potential_player_spawn_site`, and `verified_player_spawn_site`. Feed graph reachability and actual owner/facility/type constraints into the analysis, and return three-valued status (`verified`, `potential`, `not found`). Keep unresolved sites as warnings rather than inventing hard engine rules. This also connects to A11's distinction between AI landing and hangar spawn.

### A19 — P2 / Evidence gap: cross-category missile and pilot names are counted as units without verified type-specific rules

`dangling_references()` builds a generic unit-name set from the six placed-unit categories plus `missiles` and `pilots`, but `pilots` is an opaque schema collection and the exact semantics of referring to missile/pilot records from objectives and outcomes are not demonstrated by that generic membership test. A reference can therefore pass the generic membership check without establishing that its target is an admissible type for the particular trigger/action.

**Action:** maintain typed target constraints per objective/action (verified, provisional, or unknown), test cross-category references against actual editor saves and game behavior, and report “name exists but target type unverified” separately from “name missing.” Do not promote this to a hard error before an engine-backed test.

These findings should be addressed in new tests and implementation PRs separately from this documentation-only audit.


## Dual-consumer architecture review — agentic authoring versus GUI authoring (2026-10-13)

**Goal restatement:** a defensible, game-version-aware reference/logic base that lets an AI agent *and* a faster manual graphical builder create, inspect, modify and validate the same Nuclear Option missions. The system must retain a trustworthy mapping from high-level intent to legal JSON, expected event timing, unit counts, spatial placement and game-observed behavior, without duplicating rules between authoring surfaces.

### Architecture verdict

The existing layers are a strong foundation for **agentic generation**: `schema/` + `registries/` + `rules.json` + `library/{components,entities,relations,facts,unknowns,patterns}` + `tools/nomlib/{compile,ops,graph}` + `tools/nom.py` and the agent skill. **But this is not yet a shared application backend usable interchangeably by AI and GUI clients.** The compiler consumes a **high-level spec** and produces a mission, while `Mission` operations edit **raw compiled V6 missions**. They are not presently one reversible representation of a mission. There is no GUI application contract in the tree.

#### Perspective 1 — AI autonomous mission construction

**What works architecturally:** discoverable components with typed parameters and evidence links, patterns, compiler, auto-placement via terrain, semantic validation and graph inspection, scenario sweeps, batch CLI and explicit unknowns; an agent can iterate by asking the catalog what is known rather than inventing JSON.

**Gaps to close:**
- **B01 — P1 / representation divergence (observed architecture):** `compile_spec(spec)` maps a high-level intent/spec into mission JSON, whereas `nomlib.ops.Mission` mutates raw JSON; no demonstrably complete *mission JSON → equivalent high-level spec* inverse exists. An agent creating a mission via a spec and later editing its generated JSON can drift from the source spec; recompiling from an older spec can discard later raw edits. **Recommendation:** define a canonical editable project/IR with stable IDs and a provenance map, explicitly supporting `source spec → normalized IR → mission JSON` and `existing JSON → lossless imported document/IR`. Where inverse lifting is ambiguous, preserve native opaque nodes and label them—not guess an equivalent intent. Round-trip semantic equality is a required acceptance test.
- **B02 — P1 / graph truthfulness (risk):** `nomlib.graph` reports earliest-possible timed paths while non-timer gameplay predicates have unknown completion times. Counting units and asserting event timelines only from a statically derived earliest time can produce false certainty, especially for multi-branch objectives, asynchronous spawns and player-dependent outcomes. **Recommendation:** add scenario execution-state modeling: initial/dormant/active/completed/failed events, conditional cardinality ranges for units (initial, per wave and simultaneous peaks), dependency cycles/unreachable nodes, and known/unknown timing intervals. Expose assumptions rather than predicting exact runtime behavior unsupported by evidence.
- **B03 — P2 / agent query efficiency:** `nom.py` offers list/show/search and JSON in some commands, but CLI output and knowledge-file prose are not an explicit versioned contract for automated tool discovery, typed parameter choices, compatibility checks and minimal retrieval. **Recommendation:** machine-query endpoints with filters, pagination, linked evidence, status, constraints, accepted examples, and a `manifest_version`; schema exports for specs and UI alike. Agents should retrieve the minimum relevant verified card rather than ingest the whole library.
- **B04 — P2 / iterative repair:** generation checks exist, but no stable structured remediation interface is shown for rule id, diagnostic code, JSON path, related object IDs, evidence, severity, and suggested **machine-applicable** change. **Recommendation:** deterministic structured diagnostics and optional preview patches; agents should apply a patch, revalidate, compare semantic diff, and retain a changelog before saving. Avoid autonomous game-rule inventions.

#### Perspective 2 — Manual GUI mission building

**What can be reused:** reference cards for property controls; registries for type/weapon palettes; terrain + map transforms; components and patterns for templates; relations for safe rename/delete; graph for objectives and outcomes; `Mission` operations for mutations.

**Missing contracts:**
- **B05 — P1 / document state and transaction boundary (confirmed by code inspection):** `nomlib.ops.Mission.save` directly opens the destination path in write mode and `json.dump`s into it; the method has no temporary-file + atomic replace, rollback or optimistic concurrency check. `Mission.set_field` edits selected dictionaries directly. No persisted undo/redo transaction log is exposed. A GUI needs draft state, per-action validation, undo/redo, crash-safe save, and detection of editor/external modifications. **Recommendation:** command-based mutation service (precondition/version, apply, inverse, validate, commit), atomic fsync+rename where supported, backups/version snapshots, conflict detection using file digest/mtime, and replayable changes. Do not imply these protections already exist.
- **B06 — P1 / identity and view state:** `mission_diff.py` pairs arrays on `UniqueName` (fallback Type+index); `Mission.rename` changes human-visible unique names. This does not provide stable internal identity across user renames, copies, array reorderings, or simultaneous edits. **Recommendation:** sidecar project metadata with immutable editor-side IDs mapped to game `UniqueName`, stable map/graph selections, history pointers, and evidence links. Never add unsupported editor-only IDs directly to emitted game JSON.
- **B07 — P1 / editor schema isn't a widget contract:** `library/components/*.json` provides `type`, `required`, `enum`, some defaults and prose, but does not establish sufficient UI metadata for all fields—units, contextual visibility, dependencies, field groups, validators, async lookups, coordinates, station-slot constraints, proven/unknown game semantics, error locations or suitable control types. **Recommendation:** a *derived UI metadata adapter* from canonical schemas/cards/registries (with only presentation annotations), not a forked hand-authored ruleset. Test that every supported component parameter has a renderable editor and produces an acceptable IR mutation.
- **B08 — P2 / spatial and graph interactions:** no explicit map-canvas coordinate/picking contract, altitude reference policy, snap rules, terrain-relative placement preview, multi-selection grouping, waypoint spline/route editing, DAG interaction, trigger/outcome editing or selection synchronization appears in the GUI specification (none exists). **Recommendation:** define spatial units/transforms, latched coordinate conventions, and normalized graph node/edge types before implementing frontend components.
- **B09 — P2 / imported mission fidelity:** missions imported from an editor, Workshop or a future version may include opaque/unknown fields. A GUI that redraws only “known component fields” and exports by recompiling from the high-level spec could silently drop them. **Recommendation:** preserve imported raw trees + field order where practicable, preserve unknown values by default, identify unsupported fields in the property inspector, and require an explicit lossy-conversion acknowledgement.

#### Perspective 3 — one common application core (required for both)

The desired architecture should look like:

```text
          Agent / CLI / MCP                GUI / visual editor
                   |                               |
                   +----------- shared API --------+
                               |
           Canonical project IR + immutable object IDs
           transaction log / undo / provenance / version
                               |
             domain operations + component registry
                               |
       compile / import / graph / rules / diagnostics
                               |
      JSON V6 emit + semantic diff + evidence-backed test
                               |
                   Nuclear Option game
```

Keep **compiled game JSON as the wire/export artifact**, not the only editable project state. Use one authoritative catalog for allowed attributes and evidence. Require separate compatibility/provenance metadata; distinguish observed game behavior from authoring defaults, UX heuristics and engine invariants.

### Delivery plan and acceptance criteria

1. **Core, ahead of GUI:** document `PROJECT-IR.md` with game JSON import/export semantics, versioning, immutable internal identity, opaque-node retention, source-to-output mapping, and rollbackable command operations. Explicitly support both newly generated missions and editing arbitrary editor-authored V6 missions.
2. **Agent contract:** export machine-readable component/spec contracts, searchable evidence-backed capabilities, deterministic validation/graph diagnostics, patches + semantic diffs, and integration-test result artifacts. Acceptance: agent generates a mission from natural-language constraints, discovers only supported entities, repairs a deliberately invalid reference, and can safely revise a pre-existing mission without losing unmanaged fields.
3. **GUI design contract:** `GUI-DESIGN.md` for mission canvas/map, unit/property palette, airbase ownership, loadouts, objective/outcome graph, timeline, validation, imported fields, keyboard/selection/undo behavior, and save/conflict handling. Acceptance: both GUI and agent make the same logical edits and produce equivalent serialized missions through the same service.
4. **Cross-surface parity suite:** golden cases including formation, convoy, carrier, staged reinforcements, multi-faction capture, player objective chain, and imported mixed-content editor mission. Test GUI command stream versus agent command stream: equal normalized IR, equal emitted mission semantics, same warnings, and same unit/event counts and timeline bounds.
5. **Version-specific live verification:** run headless/player-dependent scenarios under the actual installed game build and separately record what CI can establish versus what requires the game/editor.

### Correction/precision for prior finding A16

`library/relations.json` **already declares** `missiles.targetUnitName` and `missiles.guidingUnit`, and `nomlib.ops.Mission.dangling()` traverses that table. Thus the missing coverage is **specifically** the standalone `validate_mission.py:dangling_references()` implementation, which checks objective/outcome references but does not traverse missile fields. Do **not** describe missile references as completely absent from the repository or from all editing tools. Add parity tests so all validation and editing entrypoints use the same reference registry.

### Overall decision

**Keep the existing library/validator/compiler and evidence-first methodology.** The biggest gap is not the quantity of mechanics documented; it is a missing canonical *editable project model and shared transactional application boundary*. Solve that first, then give agents and GUI different interaction surfaces over the same invariant-preserving operations. Treat the GUI as a first-class consumer rather than a parallel mission implementation.

**Evidence limits:** This architecture assessment is based on inspected files and static interfaces; no live GUI exists to test and no executable game sessions were run. Claims about unimplemented contracts mean “not found in inspected source/tree,” not proof they cannot exist outside this repository.
