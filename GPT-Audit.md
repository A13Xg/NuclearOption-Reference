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
