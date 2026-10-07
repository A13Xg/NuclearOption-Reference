# SESSION HANDOFF: Nuclear Option Custom Maps Reference Framework

**Current Date**: 2026-10-06  
**Session Status**: Normalization complete; ready for next phase  
**Context**: Complete reference documentation for mission schema with test cases

---

## 🎯 Project Goal
Build a **referenceable framework** that allows agents, programs, or humans to create Nuclear Option custom missions programmatically. Includes verified JSON schema documentation + working test cases.

---

## ✅ What's Complete

### Documentation (7 numbered schema files + 3 analysis docs)
- **01_SCHEMA_ROOT.md**: Root structure, MapKey, settings, environment, factions
- **02_OBJECTIVES_CATALOG.md**: 11 objective types (fully verified, engine source)
- **03_OUTCOMES_CATALOG.md**: 12 outcome types (fully verified, engine source)
- **04_UNITS_AND_ENTITIES.md**: ✨ **JUST FIXED** - Aircraft roster corrected, vehicles/buildings cataloged
- **05_WEAPONS_AND_LOADOUTS.md**: Loadout architecture (incomplete hardpoint mapping)
- **06_AIRBASES_AND_ROADS.md**: Airbase schema (verified)
- **07_FILESYSTEM_AND_WORKSHOP.md**: File organization (verified)

### Analysis & Planning Documents
- **INTEGRATION_ANALYSIS.md**: Cross-reference of NuclearOptionNotes vs. docs (392 lines)
- **OUTSTANDING_ITEMS.md**: Prioritized 15-item roadmap (2-3 weeks to full baseline)
- **NORMALIZATION_SUMMARY.md**: Session completion summary + next steps
- **NuclearOptionNotes.md**: High-quality research doc (1320 lines) - DO NOT REMOVE

### Test Cases (6 completed)
- **test_01**: Mission Start structure
- **test_02**: DialogueBox objective + WaitSeconds (✅ VERIFIED)
- **test_03**: DestroyUnits + SpawnUnit reinforcements (✅ VERIFIED)
- **test_04**: Multi-type ground vehicles (⚠️ AGM weapon issue unresolved)
- **test_05**: Ground unit visibility range validation (⚠️ AGM weapon issue unresolved)
- **test_06**: RevealUnit outcome pre-revelation (ready for testing)

---

## 🔴 CRITICAL BLOCKING ISSUE

### **AGM Weapon Mount Keys for Multirole1**
**Status**: UNRESOLVED — Blocks test_04/test_05 validation  
**Problem**: 
- test_04 attempted keys: `AGM_heavy_internalx2`, `AGM_heavyx2`
- Result: System silently defaulted to AAM (default payload)
- Root cause: Either wrong mount key names OR hardpoint compatibility issue

**Impact**:
- Cannot validate ground-attack weapon effectiveness
- Cannot confirm Multirole1 hardpoint compatibility
- Tests spawn with wrong loadout (AAM instead of AGM)

**How to Resolve**:
```
1. Open Mission Editor (current version, 0.34.2+)
2. Create Multirole1 aircraft
3. Equip with AGM weapons (visual selection in editor)
4. Save mission
5. Open saved JSON file
6. Extract savedLoadout.Selected[].Key values
7. Document the correct key names in 05_WEAPONS_AND_LOADOUTS.md
8. Update test_04/test_05 loadout configs
9. Re-run tests to validate
```

**Time to fix**: ~30 minutes if editor access available

---

## 🟡 HIGH-PRIORITY ITEMS (After blocking issue)

### Missing Catalogs (Should extract from NuclearOptionNotes)
1. **08_AIRCRAFT_ROSTER.md** (NEW)
   - 13 aircraft with cost, speed, RCS specs
   - Source: NuclearOptionNotes lines 501-516
   - Est. time: 30 min

2. **09_WEAPONS_CATALOG.md** (NEW)
   - 37 named weapons with guidance types, ranges
   - Source: NuclearOptionNotes lines 541-583
   - Est. time: 45 min

3. **10_OBJECTIVE_PATTERNS.md** (NEW)
   - Execution graph patterns (timer schedules, branching, synchronization)
   - Wave spawning patterns
   - Critical constraint: Outcomes fire only once
   - Source: NuclearOptionNotes lines 638-783
   - Est. time: 1 hour

4. **11_PLACEMENT_GUIDE.md** (NEW)
   - Y-coordinate semantics (world elevation ≠ AGL)
   - Per-type pivot offset calibration
   - Terrain-following principles
   - Source: NuclearOptionNotes lines 820-1007
   - Est. time: 1 hour

### Clarifications Needed (Low priority)
- [ ] Clarify `loadout` vs `savedLoadout` field usage in 05
- [ ] Document `completeOnEnterRange` parameter for ReachWaypoints in 02
- [ ] Document CompleteOtherObjective 0.34.2 field names in 03
- [ ] Terrain1 height calibration samples

---

## 📊 Current Data Quality

| Component | Status | Source | Confidence |
|---|---|---|---|
| **Aircraft names & keys** | ✅ FIXED | Steam store + 0.34.2 | Very High |
| **Vehicle types** | ✅ Complete | Game assets + tests | High |
| **Building types** | ✅ Complete | Game assets | High |
| **Objectives (11)** | ✅ Verified | Engine source | Very High |
| **Outcomes (12)** | ✅ Verified | Engine source | Very High |
| **Weapon catalog** | 📋 Documented | NuclearOptionNotes | High (needs extraction) |
| **Placement mechanics** | 📋 Documented | NuclearOptionNotes | High (needs extraction) |
| **AGM hardpoint keys** | 🔴 UNKNOWN | Not investigated | **BLOCKING** |
| **Loadout fields** | 🟡 UNCLEAR | Pre-0.34 example | Needs verification |

---

## 📁 Repository Structure

```
NuclearOption-Reference/
├── 01-07_*.md              # Schema definition documents
├── NuclearOptionNotes.md   # Research/guidance doc (1320 lines)
├── INTEGRATION_ANALYSIS.md # Cross-reference analysis
├── OUTSTANDING_ITEMS.md    # 15-item roadmap
├── NORMALIZATION_SUMMARY.md # Session summary
├── HANDOFF.md              # This file
├── README.md
├── TESTING_GUIDE.md        # How to run test cases
├── test_cases/
│   ├── test_01/
│   ├── test_02/ (✅ verified)
│   ├── test_03/ (✅ verified)
│   ├── test_04/ (⚠️ AGM issue)
│   ├── test_05/ (⚠️ AGM issue)
│   └── test_06/ (ready to test)
└── [git history with detailed commit messages]
```

---

## 🎓 Key Learnings

### Schema & Versioning
- JsonVersion 6 is current (0.34.2+); pre-0.34 used JsonVersion 5 with `Data[]` arrays
- 0.34 changed mission serialization format (objectives/outcomes now direct, not generic Data arrays)
- 0.34 introduced pylon changes for 5 aircraft (CI-22, A-19, SAH-46, UH-90, VL-49)

### Ground Units
- Display names differ from type keys (e.g., `MBT1` displays as "Spearhead MBT")
- Ground units have **detection-range based visibility** (unlike aircraft which spawn immediately visible)
- `RevealUnit` outcome marks units as pre-detected on player radar at mission start

### Weapon System
- Mount keys (e.g., `AAM2_single`) are presets, NOT weapon display names
- Four-layer mapping: Display name → Type key → Hardpoints → Mount keys → Actual weapon
- Hardpoint compatibility is **version-tagged** (0.34 broke many custom loadouts)

### Objective/Outcome Patterns
- Outcomes execute **only once** even if linked from multiple objectives (affects loop design)
- Use independent timers from Mission Start for absolute scheduling (avoids drift)
- Use chained timers for relative/contingent scheduling

### Placement & Coordinates
- Y coordinate is **absolute world elevation**, NOT height-above-ground
- Placing at y=0 buries objects 100+ meters underground on Terrain1
- Per-type pivot offsets required (ships at ~y=8, vehicles at y=200 varies by type)
- Terrain-following added in 0.34 editor (preferred native solution)

---

## 🚀 Recommended Next Steps (In Priority Order)

### **Session 1: Unblock Tests** (30 min)
1. Investigate AGM weapon mount keys for Multirole1
2. Update test_04/test_05 with correct keys
3. Validate tests pass

### **Session 2: Create Missing Catalogs** (3-4 hours)
1. Extract and create 08_AIRCRAFT_ROSTER.md from NuclearOptionNotes
2. Extract and create 09_WEAPONS_CATALOG.md from NuclearOptionNotes
3. Create 10_OBJECTIVE_PATTERNS.md with examples
4. Create 11_PLACEMENT_GUIDE.md with calibration steps

### **Session 3: Polish & Verify** (2-3 hours)
1. Expand 01_SCHEMA_ROOT.md with all optional fields
2. Add cross-references between numbered docs
3. Create golden fixtures validation strategy
4. Final consistency review across all docs

### **Session 4: Advanced** (Future)
1. Implement mission generator using schema as spec
2. Build validator with 23-point checklist from NuclearOptionNotes
3. Create framework documentation for agents/SDKs

---

## 📞 Questions for Next Session

1. **Should we prioritize AGM weapon key investigation first?** (Blocks test validation)
2. **Is there a current Mission Editor accessible to extract AGM hardpoint names?**
3. **Should new catalogs (08-11) be created in next session, or focus on other priorities?**
4. **Any other documentation gaps or clarifications needed?**

---

## 🔗 Key References

- **Steam Store**: [Nuclear Option Product Page](https://store.steampowered.com/app/2168680/Nuclear_Option/)
- **Community Guide**: Scoobe's Mission Editor Guide (Steam Community)
- **MASK Project**: BlackoutBrannon's Mission Analysis & Strike Kit (GitHub)
- **Previous Schema**: A13Xg/Agentic-GameGen (GitHub) - JsonVersion 5 reference

---

## 📝 Git History

Recent commits show clear progression:
- **2825e929**: Initial schema docs (01-07) created with verification markers
- **18f645a**: test_05 visibility validation
- **7780b0c**: test_03 fix (Spearhead type)
- **a5982a1**: test_04 multi-type ground vehicles
- **2afdd87**: **[LATEST] 04_UNITS_AND_ENTITIES.md** - Aircraft roster fixed, catalogs expanded

All commits have detailed messages explaining what changed and why.

---

## ✨ End of Handoff

**This framework is now at a solid baseline with:**
- ✅ Verified core schema documentation
- ✅ Working test cases (some unvalidated due to AGM issue)
- ✅ Comprehensive analysis of gaps and fixes needed
- ✅ Clear roadmap to full normalization
- 🔴 One critical blocker (AGM keys)
- 📋 Known priorities for next 2-3 sessions

**Status**: Ready for continuation. No prerequisite reading needed; start with OUTSTANDING_ITEMS.md or SESSION_DECISION below.

---

## 🎯 SESSION_DECISION: Choose One

**Option A: Resolve AGM Blocker** (30 min)
→ Investigate Multirole1 hardpoint keys, update tests, unblock validation

**Option B: Create Missing Catalogs** (3-4 hours)
→ Extract data from NuclearOptionNotes, create 08-11 docs, complete baseline

**Option C: Polish Existing Docs** (2-3 hours)
→ Expand 01, 05; add cross-references; consistency review

**Recommendation**: Start with **Option A** (unblocks everything), then **Option B** (fills gaps), then **Option C** (polish).
