# Nuclear Option Reference - Testing & Verification Guide

## Overview

This document describes the test case suite and how to use it to verify the schema documentation.

All three test cases are ready to load into the game. Each tests a specific aspect of the Mission Schema v6 specification. Your feedback from running these tests will confirm or deny the documented behavior.

---

## Test Cases Ready for Verification

### Test Case 01: Minimal Playable Mission ✅ COMPLETE
**File**: `test_cases/test_01_minimal_playable/`

**Purpose**: Verify the absolute minimum configuration needed for a loadable, playable mission.

**What to Test**:
1. Copy folder to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option
3. Open Missions → User Missions → Select `test_01_minimal_playable`
4. Click Play
5. Verify you spawn in cockpit view of a Fighter1 at Maris Airport with controllable flight

**Expected Result**: Mission loads, player spawns in controllable aircraft, receives system ready message.

**What This Validates**:
- Root JSON structure (JsonVersion, MapKey, all required arrays)
- Basic unit spawning and player control assignment
- Mission Settings with default values
- Outcome execution (ShowMessage)

---

### Test Case 02: Dialogue Box & Timer Progression ✅ COMPLETE
**File**: `test_cases/test_02_dialogue_and_timer/`

**Purpose**: Verify objective chaining through outcomes: DialogueBox → WaitSeconds → ShowMessage.

**What to Test**:
1. Copy folder to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option
3. Open Missions → User Missions → Select `test_02_dialogue_and_timer`
4. Click Play
5. Observe the modal dialogue box titled "COMMUNICATIONS CHECK"
6. Click "Confirm Uplink" button
7. Wait 10 seconds
8. Observe the HUD message about timer completion

**Expected Result**:
- Modal dialogue appears on mission start
- Clicking button dismisses dialogue and starts timer
- After 10 seconds, HUD message appears: "TIMER EXPIRED: 10 second delay successfully completed"

**What This Validates**:
- DialogueBox objective type and field structure
- WaitSeconds objective type with timer accuracy
- StartObjective outcome chaining
- Outcome execution order and timing

---

### Test Case 03: Unit Destruction & Reinforcement Spawning ✅ COMPLETE
**File**: `test_cases/test_03_unit_destruction_and_spawn/`

**Purpose**: Verify that destroying a unit via objective completion triggers dynamic unit spawning via outcome.

**What to Test**:
1. Copy folder to `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option
3. Open Missions → User Missions → Select `test_03_unit_destruction_and_spawn`
4. Click Play
5. Locate the enemy Truck on the tactical map (grid approximately 15000, 21000)
6. Engage and destroy the truck with your weapons
7. Observe whether two enemy Fighter1 aircraft appear immediately after destruction
8. Note whether they become visible on radar and engage as AI-controlled hostiles

**Expected Result**:
- Enemy truck spawns at start (visible on map)
- Destroying truck triggers objective completion
- Two reinforcement Fighter1 aircraft spawn instantly and become active/hostile

**What This Validates**:
- DestroyUnits objective type and completion detection
- SpawnUnit outcome and spawn mechanics
- Hidden spawn mechanics (units held in reserve via SpawnUnit)
- Multiple outcomes firing from single objective

---

## Documentation Completeness Checklist

### Schema Documentation Files (All Complete)

- ✅ `01_SCHEMA_ROOT.md` - Root structure, MapKey, MissionSettings, Environment, Factions
- ✅ `02_OBJECTIVES_CATALOG.md` - All 11 objective types with field definitions
- ✅ `03_OUTCOMES_CATALOG.md` - All 12 outcome types with field definitions
- ✅ `04_UNITS_AND_ENTITIES.md` - Unit base class, categories, inventories
- ✅ `05_WEAPONS_AND_LOADOUTS.md` - Loadout structure, hardpoint mapping, weapon catalogs
- ✅ `06_AIRBASES_AND_ROADS.md` - Airbase & runway schemas, road networks
- ✅ `07_FILESYSTEM_AND_WORKSHOP.md` - File organization, meta.json, workshop structure

### Verification Standards

All documentation is marked with one of three verification levels:

- **`[VERIFIED - Engine Source]`**: Extracted from decompiled C# and cross-checked against game assembly
- **`[VERIFIED - Game Assets]`**: Confirmed against Unity asset tables and addressable definitions
- **`[NEEDS USER TESTING]`**: Engine code exists but runtime behavior needs confirmation in-game

---

## How to Provide Test Results

For each test case, report:

1. **Test Case Name**: (e.g., "Test 02: Dialogue & Timer")
2. **Result**: PASS / PARTIAL / FAIL
3. **Observations**:
   - What worked as documented?
   - What deviated from expected behavior?
   - Any error messages or console logs?
4. **Suggestion**: Any schema corrections or clarifications needed?

**Example Format**:
```
Test 02: Dialogue & Timer - PASS
Observations:
- Modal popup appeared as expected with exact title and button label
- Dialog dismissal triggered 10-second timer correctly
- HUD message appeared at exactly 10 seconds
- No deviations from schema specification
```

---

## Next Steps After Testing

1. **Run all three test cases** and report results
2. **Based on test results**:
   - If all PASS: Schema documentation is verified and ready for agentic reference
   - If PARTIAL or FAIL: Update documentation with corrections and create additional test cases to isolate issues
3. **Additional test cases** (optional, based on needs):
   - Complex objective chains (3+ objectives, multiple branches)
   - Unit faction interactions and economy systems
   - Environmental and escalation mechanics
   - Edge cases (empty arrays, null values, boundary conditions)

---

## Key Points for Agentic Use

This framework is designed for both human verification and programmatic reference:

- **Human-Readable**: Each test case has clear success/failure criteria and step-by-step instructions
- **Machine-Parseable**: Mission JSON files are complete, valid Schema v6 structures that agents can analyze and learn from
- **Isolated Features**: Each test focuses on specific schema elements, making it easy to map features to code
- **Reference Catalog**: Documentation with examples allows agents to pattern-match when generating new missions

Agents consuming this reference should be able to:
1. Read the schema documentation
2. Study the working test case JSON files
3. Generate new missions programmatically using the same patterns
4. Validate their output against the schema definitions

---

## File Organization

```
NuclearOption-Reference/
├── README.md                    (Project overview)
├── TESTING_GUIDE.md            (This file)
├── 01_SCHEMA_ROOT.md
├── 02_OBJECTIVES_CATALOG.md
├── 03_OUTCOMES_CATALOG.md
├── 04_UNITS_AND_ENTITIES.md
├── 05_WEAPONS_AND_LOADOUTS.md
├── 06_AIRBASES_AND_ROADS.md
├── 07_FILESYSTEM_AND_WORKSHOP.md
└── test_cases/
    ├── test_01_minimal_playable/
    │   ├── test_01_minimal_playable.json
    │   ├── meta.json
    │   └── TEST_NOTES.md
    ├── test_02_dialogue_and_timer/
    │   ├── test_02_dialogue_and_timer.json
    │   ├── meta.json
    │   └── TEST_NOTES.md
    └── test_03_unit_destruction_and_spawn/
        ├── test_03_unit_destruction_and_spawn.json
        ├── meta.json
        └── TEST_NOTES.md
```

---

## Questions & Clarifications

If during testing you encounter:
- **Ambiguous schema fields**: Check the documentation for `[NEEDS USER TESTING]` markers
- **Unexpected behavior**: Note the exact deviation and we can update the schema docs
- **Missing features**: If you need additional schema elements not documented, that indicates a documentation gap

Every test result improves this reference for future agentic use.
