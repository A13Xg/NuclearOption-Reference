# Integration Analysis: NuclearOptionNotes.md vs. Existing Documentation

**Date**: 2026-10-06  
**Purpose**: Identify conflicts, gaps, and normalization targets

---

## Executive Summary

NuclearOptionNotes.md is a **comprehensive research report** (1320 lines) covering architecture, version history, entity catalogs, placement mechanics, and pitfalls. Existing docs (2976 lines across 7 files) focus on **schema reference** with verification markers.

**Integration approach**: NuclearOptionNotes provides *context and guidance*; existing docs are *schema definitions*. They are complementary, not conflicting. However, several factual statements require cross-verification.

---

## SECTION 1: Schema Version & JSON Structure

### Existing Documentation
- **01_SCHEMA_ROOT.md**: Defines JsonVersion 6, root structure, fields
- All test cases use `JsonVersion: 6`

### NuclearOptionNotes.md Claims
- **Section "Version baseline and source hierarchy"** (line 46): "stable 0.34.2" with Update 0.34 introducing mission serialization contract change
- Pre-0.34: `JsonVersion: 5` used `Data[]` array for Objective/Outcome parameters
- 0.34+: Values stored **directly** in Objective/Outcome objects, not in `Data[]`
- **Lines 394-444**: Detailed examples of pre-0.34 (`Data[]`) vs. implied 0.34 direct layout

### Verification Status
✅ **CONSISTENT**: Our test cases use JsonVersion 6 (current). Notes correctly identify v5→v6 migration.

### ISSUE: Legacy Field Names
- Notes show pre-0.34 aircraft has `"loadout": { "weaponSelections": [] }`
- Notes also show `"savedLoadout": { "Selected": [...] }`
- **Question**: Does current 0.34.2 still support `loadout` field, or only `savedLoadout`?
  - Our test cases use only `savedLoadout`
  - Notes don't explicitly state which is current

**DEFERRED**: Requires verification against current editor output.

---

## SECTION 2: Objectives Catalog

### Existing Documentation
- **02_OBJECTIVES_CATALOG.md**: Lists 11 objective types with `[VERIFIED - Engine Source]` marker
  1. None
  2. DestroyUnits
  3. WaitSeconds
  4. ReachWaypoints
  5. ReachUnits
  6. CompleteOtherObjectives
  7. CaptureAirbase
  8. DialogueBox
  9. SpotUnit
  10. CrashAircraft
  11. SuccessfulSortie

### NuclearOptionNotes.md Claims
- **Lines 447-461**: Lists same 11 objective types with identical names
- Mentions `DialogueBox` in test_02 (as "Dialogue Box" in table)
- **Line 471**: Mentions `completeOnEnterRange` option added to `ReachWaypoints` in 0.34

### Verification Status
✅ **CONSISTENT**: Objective list matches. Notes add 0.34 enhancement detail (`completeOnEnterRange`).

### ACTION NEEDED
- **Add to 02_OBJECTIVES_CATALOG.md**: Document `completeOnEnterRange` parameter for ReachWaypoints

---

## SECTION 3: Outcomes Catalog

### Existing Documentation
- **03_OUTCOMES_CATALOG.md**: Lists 12 outcome types
  1. StartObjective
  2. StopOrCompleteObjective
  3. ShowMessage
  4. SpawnUnit
  5. RemoveUnit
  6. RevealUnit ✨ (added in 0.34)
  7. EndGame
  8. GiveScore
  9. ModifyAirbase
  10. ModifyEnvironment
  11. ModifyFaction
  12. None

### NuclearOptionNotes.md Claims
- **Lines 447-469**: Lists Outcome types, mentions `RevealUnits` added in 0.34
- Refers to it as both "Reveal Units" and "RevealUnits"

### Verification Status
✅ **CONSISTENT**: Our catalog includes RevealUnit with [VERIFIED - Engine Source]

### DISCREPANCY: Naming Convention
- We use `RevealUnit` (singular)
- Notes use both "Reveal Units" and "RevealUnits"
- **Established**: Our casing `RevealUnit` matches engine enum pattern

---

## SECTION 4: Aircraft Roster

### Existing Documentation
- **04_UNITS_AND_ENTITIES.md**: Covers unit base structure but **no aircraft roster table**

### NuclearOptionNotes.md Claims
- **Lines 499-516**: Table of 13 playable aircraft with:
  - Display name
  - Internal type key
  - Primary role
  - Takeoff model
  - Cost
  - Max speed
  - RCS range

**Aircraft listed** (verified against Steam store):
```
CI-22 Cricket         (COIN)
T/A-30 Compass        (trainer)
VT-7 Vagrant          (VTOLTrainer1) ← NEW in 0.34
UH-90 Ibis            (UtilityHelo1)
SAH-46 Chicane        (AttackHelo1)
A-19 Brawler          (CAS1)
FS-12 Revoker         (Fighter1)
FS-20 Vortex          (SmallFighter1)
VL-49 Tarantula       (QuadVTOL1)
KR-67 Ifrit           (Multirole1)
EW-25 Medusa          (EW1)
SFB-81 Darkreach      (Darkreach)
Alkyon AB-4           (FastBomber1)
```

### Verification Status
⚠️ **MISSING FROM DOCS**: We have no aircraft roster at all.

### ACTION NEEDED
- **Create 08_AIRCRAFT_ROSTER.md**: Table with internal keys, roles, performance specs, costs
- Cross-reference 05_WEAPONS_AND_LOADOUTS.md for aircraft/hardpoint mapping

---

## SECTION 5: Ground Units & Vehicles

### Existing Documentation
- **04_UNITS_AND_ENTITIES.md**: Covers base vehicle/ship structure
- **Lists some types but incomplete**

### NuclearOptionNotes.md Claims
- **Lines 605-634**: Ground unit internal type mappings (vehicles, ships, buildings)
- Examples from MASK's game-derived registry

**Key mapping examples:**
```
MBT1                    → "Spearhead MBT" (display name)
6x6_1_IFV               → "AFV6 IFV"
6x6_1_AA                → "AFV6 AA"
Linebreaker_IFV, _APC   → Display names
Corvette1, Destroyer1   → Naval units
VehicleDepot1           → Factory building
```

### Verification Status
⚠️ **PARTIALLY VERIFIED**: Our test cases confirm these type keys work, but we haven't documented them systematically.

### CROSS-CHECK WITH TEST DATA
- test_04/test_05: Used `Linebreaker_IFV`, `Spearhead`, `Linebreaker_APC` successfully
- test_03: Used `Spearhead` successfully
- Display name observation: `MBT1` displays as "Spearhead", `Truck2-FT` displays as "MSV Fuel Tanker"

**Status**: Type keys are correct; display names can differ.

### ACTION NEEDED
- **Extend 04_UNITS_AND_ENTITIES.md**: Complete type→display-name mapping table
- Document that display names are cosmetic, type keys are authoritative

---

## SECTION 6: Weapons & Loadouts

### Existing Documentation
- **05_WEAPONS_AND_LOADOUTS.md**: Covers structure (hardpoints, mounts, selections)
- **No comprehensive weapon catalog**

### NuclearOptionNotes.md Claims
- **Lines 539-583**: Complete 37-weapon named catalog with guidance classes
- Examples:
  - AGM-99: ~100 km cruise missile (INS/optical)
  - AGR-18: ~6 km semi-active laser
  - AAM-29: Radar-guided AAM
  - RAM-45: ~15 km SARH SAM
  - Nuclear variants (AIR-2, ALND-4, GPO-N, etc.)

### Critical Distinctions Made in Notes
- **Lines 519-537**: Four-layer aircraft identity mapping
  ```
  Display name → Internal type → Aircraft definition/hardpoints 
                                      ↓
                          Loadout mount keys → Actual weapon
  ```
- Mount keys (e.g., `AAM2_single`) are **presets**, not weapon display names
- 0.34 changed pylon configurations (breaking change for custom loadouts)

### Verification Status
⚠️ **CRITICAL ISSUE**: We have unresolved AGM weapon loading problem in test_04/test_05

**Current Problem**:
- test_04 user reported: "only spawned with 6 radar missiles and 2 ir missiles and a gun" (defaulted to AAM)
- Expected: AGM weapons for ground attack
- Status: Unsolved - either wrong mount keys or hardpoint compatibility issue

### Outstanding Questions
1. **Are current weapon mount keys correct for Multirole1?**
   - Notes show `AGM1_single` mapped to AGM-48 (historical 0.31.3 data)
   - test_04 used `AGM_heavy_internalx2`, `AGM_heavyx2` (wrong keys?)

2. **What are the actual 0.34.2 hardpoint mount keys for Multirole1?**
   - Need verification against current game export or editor

### ACTION NEEDED
- **Create 08B_WEAPON_CATALOG.md**: 37-weapon table with guidance, range, yield
- **Resolve test_04 issue**: Determine correct AGM mount key names for Multirole1
- **Document**: Mount key breakage in 0.34 pylon changes

---

## SECTION 7: Placement & Coordinate System

### Existing Documentation
- **01_SCHEMA_ROOT.md**: Mentions `globalPosition: {x, y, z}`
- **No detailed placement guidance**

### NuclearOptionNotes.md Claims
- **Lines 820-905**: Critical guidance on Y coordinate semantics
- **Core finding**: Y = **absolute world elevation**, NOT height-above-ground (AGL)
  ```
  WRONG: position.y = 0  → places object 100+ meters below terrain
  RIGHT: position.y = terrainHeight + pivotOffset + clearance
  ```
- **Per-type pivot offset calibration** required (ships at ~y=8, not y=0)
- **Terrain following** added in 0.34 editor as native solution
- **Built-in world structures** not enumerated in mission JSON (MASK discovery)

### Verification Status
✅ **CONSISTENT WITH PRACTICE**: Our test cases place ground vehicles at y=200 (terrain height estimation)

### Missing Details
- No documented terrain height function for Terrain1
- No calibrated pivot offsets per unit type
- No documented built-in structures for Terrain1

### ACTION NEEDED
- **Create 08C_PLACEMENT_AND_TERRAIN.md**: Y-coordinate semantics, calibration, terrain following
- **Document Terrain1**: Terrain height samples, built-in structures, safe placement zones

---

## SECTION 8: Objective/Outcome Graph Patterns

### Existing Documentation
- **02_OBJECTIVES_CATALOG.md, 03_OUTCOMES_CATALOG.md**: Individual type definitions
- **No execution flow patterns documented**

### NuclearOptionNotes.md Provides
- **Lines 638-801**: Advanced patterns including:
  - Staged mission timers (absolute vs. relative schedules)
  - Synchronization via `CompleteOtherObjective`
  - Dynamic wave spawning
  - Candidate-branch pruning for "randomized" logic
  - **Critical constraint** (line 750): Outcomes execute only once, even if linked from multiple objectives
  - Factory/depot for infinite spawning (not SpawnUnit)

### Missing from Our Docs
- These patterns are **not** documented in 02 or 03

### ACTION NEEDED
- **Create 08D_OBJECTIVE_PATTERNS.md**: Common execution graph patterns with examples

---

## SECTION 9: Architecture & Framework Recommendations

### Existing Documentation
- None (design guidance, not schema)

### NuclearOptionNotes.md Provides
- **Lines 1008-1320**: Detailed companion-framework architecture recommendations
- Version-aware registries, canonical IR, terrain/geospatial service separation
- Static validation checklist (23 checks)
- Golden fixtures strategy
- Pitfall table (13 top pitfalls)

### Status
**Informational only** - provides context for why our schema is structured as it is.

---

## SECTION 10: Data Conflicts & Ambiguities

### 1. **Aircraft `loadout` vs. `savedLoadout` field**
- **Notes show both** in pre-0.34 example (lines 223-234)
- **Our test cases use only `savedLoadout`**
- **Status**: UNRESOLVED - need current editor export to determine if both are still used or if `loadout` is deprecated

### 2. **`spawnTiming` field**
- **Notes show**: `"spawnTiming": "Mission Start"` (pre-0.34 example, line 218)
- **Our test cases**: Do NOT use this field
- **Status**: UNRESOLVED - unclear if still supported in 0.34.2

### 3. **AGM weapon mount key naming**
- **Notes**: Historical 0.31.3 had `AGM1_single`, `AGM_48`
- **Our test_04**: Attempted `AGM_heavy_internalx2`, `AGM_heavyx2` → defaulted to AAM
- **Status**: UNRESOLVED - current correct keys unknown

### 4. **CompleteOtherObjective behavior**
- **Notes** (line 696): "all referenced objectives had to be complete" in pre-0.34
- **"current authoring should use the corresponding direct fields produced by the 0.34.2 editor"**
- **Status**: Notes don't specify what the new 0.34.2 fields are

### 5. **`completeOnEnterRange` parameter**
- **Notes** (line 801): Added to ReachWaypoints in 0.34
- **Our docs**: Not documented in 02_OBJECTIVES_CATALOG.md
- **Status**: UNRESOLVED - need clarification on semantics

---

## SECTION 11: Missing Information Not in NuclearOptionNotes.md

### Items we know from testing but notes don't cover
1. **Ground unit visibility mechanics** (from test_05):
   - Ground units have detection-range based visibility
   - RevealUnit outcome marks them as pre-detected on tacmap
   - Different from aircraft (immediately visible)

2. **Button text visual limits** (from test_02):
   - DialogueBox button text ~16-18 character visual limit before clipping

3. **Vehicle type display name differences** (from test_03/test_04):
   - Detailed mapping of which types display different names

---

## Normalization Roadmap

### Phase 1: **Consolidate Missing Catalogs**
- **08_AIRCRAFT_ROSTER.md**: 13 aircraft with internal keys, roles, costs, specs
- **08B_WEAPON_CATALOG.md**: 37 weapons with guidance, range, yield
- **08C_GROUND_UNITS_CATALOG.md**: Complete vehicle/ship/building types with display names

### Phase 2: **Add Critical Guidance**
- **08D_OBJECTIVE_PATTERNS.md**: Execution graph patterns from notes
- **08E_PLACEMENT_GUIDE.md**: Y-coordinate semantics, terrain, pivot offsets
- **08F_ARCHITECTURE_GUIDE.md**: Framework design recommendations from notes

### Phase 3: **Resolve Outstanding Issues**
1. **AGM weapon keys**: Verify correct mount names for Multirole1 (blocks test_04/test_05)
2. **Aircraft.loadout field**: Is it still used in 0.34.2, or deprecated?
3. **spawnTiming field**: Still supported in current schema?
4. **CompleteOtherObjective 0.34.2 fields**: What are the new direct-field names?
5. **Terrain height calibration**: Sample terrain at known points, establish pivot offset table

### Phase 4: **Integrate Knowledge**
- Update 01_SCHEMA_ROOT.md with full root structure including all optional fields
- Add cross-references between catalogs
- Create index/glossary

---

## Outstanding Items (Deferred Until Verification)

| Item | Source | Status | Blocker? |
|---|---|---|---|
| Aircraft.loadout field still used? | NuclearOptionNotes line 223 | UNRESOLVED | No (test cases work with savedLoadout) |
| spawnTiming field support in 0.34.2 | NuclearOptionNotes line 218 | UNRESOLVED | No (test cases don't use it) |
| AGM mount key names for Multirole1 | test_04/test_05 failure | UNRESOLVED | **YES - blocks validation** |
| completeOnEnterRange parameter semantics | NuclearOptionNotes line 801 | UNRESOLVED | No (not yet tested) |
| CompleteOtherObjective new field names | NuclearOptionNotes line 696 | UNRESOLVED | No (example uses old names) |
| Terrain1 height map samples | Practical need | UNRESOLVED | No (test placement works empirically) |
| Per-type pivot offset calibration | NuclearOptionNotes lines 940-953 | UNRESOLVED | No (workaround: use y=200 for ground units) |
| Built-in structures for Terrain1 | NuclearOptionNotes line 636 | UNRESOLVED | No (placement works without this) |

---

## Recommendation

**NuclearOptionNotes.md is HIGH QUALITY**. It should be:
1. Preserved as-is (it's a research document, not a schema)
2. Referenced from our catalogs where context helps (e.g., "see NuclearOptionNotes line XXX for architectural context")
3. Mined for missing content (aircraft/weapon/unit catalogs)
4. Used to drive Phase 3/4 normalization

**Do NOT merge it into our 01-07 schema docs** — it mixes schema definition with guidance/pitfalls. Instead, let it be supplementary context and extract the factual tables into new numbered catalogs.
