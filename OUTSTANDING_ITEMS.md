# Outstanding Items: Path to Complete Baseline

**Status as of 2026-10-06**

---

## BLOCKING ISSUES (Must Resolve Before Test Validation)

### 1. **AGM Weapon Mount Keys for Multirole1** 🔴 CRITICAL
**Impact**: test_04 and test_05 cannot validate ground-attack weapons  
**Evidence**: test_04 user reported aircraft spawned with default AAM instead of specified AGM  
**Problem Statement**:
- Attempted keys: `AGM_heavy_internalx2`, `AGM_heavyx2`
- Result: System silently defaulted to AAM payload
- Question: What are the **correct 0.34.2 hardpoint names** for Multirole1 AGM slots?

**Resolution Path**:
```
1. Load current Mission Editor
2. Create Multirole1 aircraft
3. Save loadout with AGM weapons
4. Extract savedLoadout.Selected[].Key values
5. Document as canonical Multirole1 hardpoint mapping
```

**Affected**: 
- test_04: `test_04_ground_vehicles_multi_type` (unvalidated AGM weapons)
- test_05: `test_05_visibility_range_test` (same loadout issue)
- 05_WEAPONS_AND_LOADOUTS.md (incomplete hardpoint table)

---

### 2. **Aircraft Loadout Field Ambiguity** 🟡 MEDIUM
**Impact**: Schema clarity, potential forward-compatibility issue  
**Evidence**: NuclearOptionNotes shows both `loadout` and `savedLoadout` in pre-0.34 example  
**Question**: 
- Is `loadout: { weaponSelections: [] }` still used in 0.34.2?
- Or is it deprecated in favor of `savedLoadout: { Selected: [...] }`?

**Current Status**: Our test cases use only `savedLoadout` and work correctly  

**Resolution Path**:
```
1. Generate mission in current editor (0.34.2)
2. Check if savedLoadout field is present
3. Check if loadout field is present
4. Document actual current schema
```

**Impact**: Low (test cases work), but schema clarity needed

---

## MISSING CATALOGS (Information Gaps)

### 3. **Aircraft Roster Table** 🔴 HIGH PRIORITY
**Status**: Completely missing from docs  
**Data Available**: NuclearOptionNotes lines 501-516 lists all 13 aircraft with:
- Display name
- Internal type key (e.g., `Fighter1`, `Multirole1`)
- Primary role
- Takeoff model
- Cost
- Max speed
- RCS range

**Action**: Extract into **08_AIRCRAFT_ROSTER.md**  
**Benefits**: Reference for mission generation, hardpoint context

**Implementation**:
```markdown
| Aircraft | Type Key | Role | Cost | Speed | RCS |
| CI-22 Cricket | COIN | Counter-insurgency | $11.5m | 510 km/h | 0.50–0.75 |
...
```

---

### 4. **Weapons Catalog** 🟡 HIGH PRIORITY
**Status**: Completely missing from docs  
**Data Available**: NuclearOptionNotes lines 541-583 lists 37 named weapons:
- Weapon name & class (AAM, AGM, SAM, bomb, pod, etc.)
- Guidance type (radar, laser, INS, etc.)
- Approximate range for key weapons (AGM-99: 100 km, AGR-18: 6 km, etc.)

**Action**: Extract into **08B_WEAPON_CATALOG.md**  
**Benefits**: Weapon selection reference, balance/loadout planning

**Implementation**:
```markdown
| Weapon | Class | Guidance | Range |
| AGM-99 | Cruise missile | INS/optical | ~100 km |
| AGR-18 Lynchpin | Light A2G rocket | Semi-active laser | ~6 km |
...
```

---

### 5. **Ground Unit & Vehicle Type Mapping** 🟡 HIGH PRIORITY
**Status**: Partially documented; display-name discrepancies not captured  
**Data Available**: 
- NuclearOptionNotes lines 605-634: Type-key examples (MBT1, 6x6_1_AA, etc.)
- Test case evidence: MBT1 displays as "Spearhead", Truck2-FT displays as "MSV Fuel Tanker"

**Action**: Extend **04_UNITS_AND_ENTITIES.md** with complete type→display-name table  
**Benefits**: Clarity for mission authoring, naming conventions

**Implementation**:
```markdown
| Internal Type | Display Name | Category | Notes |
| MBT1 | Spearhead MBT | Vehicle | Display differs from key |
| 6x6_1_IFV | AFV6 IFV | Vehicle | Family variant |
...
```

---

## MISSING PATTERN & GUIDANCE DOCUMENTS

### 6. **Objective/Outcome Execution Patterns** 🟡 MEDIUM
**Status**: Not documented  
**Available From**: NuclearOptionNotes lines 638-783
- Staged mission timers (absolute vs. relative schedules)
- Synchronization patterns (CompleteOtherObjective dependencies)
- Dynamic wave spawning with candidate-branch pruning
- **Critical**: Outcomes execute only once (affects loop design)

**Action**: Create **08D_OBJECTIVE_PATTERNS.md**  
**Benefits**: Mission authoring guidance, prevent pitfalls

---

### 7. **Placement, Terrain, & Coordinate Guide** 🟡 MEDIUM
**Status**: Not documented  
**Available From**: NuclearOptionNotes lines 820-1007
- Y-coordinate semantics (world elevation, not AGL)
- Per-type pivot offset calibration
- Terrain-following principles
- Built-in world structures (not in mission JSON)

**Action**: Create **08E_PLACEMENT_GUIDE.md**  
**Benefits**: Prevents "objects underground" bugs, guidance for generators

---

### 8. **Framework Architecture Recommendations** 🟢 LOW (Informational)
**Status**: Not documented  
**Available From**: NuclearOptionNotes lines 1008-1283
- Version-aware registries & canonical IR pattern
- Static validation checklist (23 validations)
- Golden fixtures strategy
- Pitfall table & defense mechanisms

**Action**: Create **08F_ARCHITECTURE_GUIDE.md** (reference doc)  
**Benefits**: Context for why our schema is structured; guidance for tool authors

---

## VERIFICATION QUESTIONS (Low Priority, Documentation Only)

### 9. **completeOnEnterRange Parameter** 🟢 LOW
**Question**: Added to ReachWaypoints in 0.34 (NuclearOptionNotes line 801)  
**Missing**: Explanation of what this parameter does  
**Action**: Document in 02_OBJECTIVES_CATALOG.md ReachWaypoints entry  
**Priority**: Low (not yet tested)

---

### 10. **CompleteOtherObjective 0.34.2 Field Names** 🟢 LOW
**Question**: Notes say pre-0.34 used generic references, but "current authoring should use the corresponding direct fields" (line 696)  
**Missing**: What are the actual 0.34.2 field names?  
**Action**: Document in 02_OBJECTIVES_CATALOG.md or 03_OUTCOMES_CATALOG.md  
**Priority**: Low (functional, just unclear naming)

---

### 11. **Terrain1 Height Map & Built-ins** 🟢 LOW
**Question**: What is the terrain height function for Terrain1? What structures are built-in?  
**Missing**: Empirical calibration data  
**Action**: Sample terrain at test locations, document safe placement zones  
**Priority**: Low (our test placements work empirically)

---

### 12. **Per-Type Pivot Offset Calibration** 🟢 LOW
**Question**: Different unit types have different model pivots (ships at ~y=8, tanks at ~y=200)  
**Missing**: Systematic calibration table  
**Action**: Create calibration procedure, document for each unit type  
**Priority**: Low (workarounds work; nice-to-have for precision)

---

## INTEGRATION WORK (Content Consolidation)

### 13. **Normalize Root Schema Definition** 🟡 MEDIUM
**Current**: 01_SCHEMA_ROOT.md covers basics  
**Needed**: Complete definition with all optional fields  
**Source**: Combine 01 + NuclearOptionNotes structure examples + test case verification

**Action**:
- List all top-level fields (currently missing some)
- Show full examples for aircraft, vehicle, ship, building, missile
- Document optional vs. required fields
- Cross-reference to specific catalog docs

---

### 14. **Cross-Reference Architecture** 🟢 LOW
**Current**: Docs exist but don't reference each other  
**Action**: Add "See also" sections linking:
- 02_OBJECTIVES_CATALOG → 03_OUTCOMES_CATALOG (which outcomes each objective can fire)
- 04_UNITS_AND_ENTITIES → 05_WEAPONS_AND_LOADOUTS (which loadouts for which aircraft)
- 04 → 08B (which weapons match which unit categories)

---

## PRIORITY IMPLEMENTATION PLAN

### **Phase 1: Unblock Test Validation** (IMMEDIATE)
1. ✅ Resolve AGM weapon mount key names (Issue #1)
   - Blocks: test_04, test_05 validation
   - Timeline: **Before next test run**

2. ⚠️ Clarify aircraft.loadout field (Issue #2)
   - Blocks: Schema clarity only
   - Timeline: **Before normalization**

### **Phase 2: Fill Information Gaps** (WEEK 1)
3. 📋 Aircraft roster (Issue #3)
4. 📋 Weapons catalog (Issue #4)
5. 📋 Ground unit types (Issue #5)

*Estimated effort*: 2–3 hours (data extraction from NuclearOptionNotes)

### **Phase 3: Add Guidance Documents** (WEEK 2)
6. 📋 Objective patterns (Issue #6)
7. 📋 Placement guide (Issue #7)
8. 📋 Architecture guide (Issue #8)

*Estimated effort*: 4–6 hours (synthesis + examples)

### **Phase 4: Polish & Verification** (WEEK 3)
9. 📋 Answer verification questions (Issues #9–#12)
10. 📋 Normalize root schema (Issue #13)
11. 📋 Add cross-references (Issue #14)

*Estimated effort*: 3–4 hours (testing + documentation)

---

## FINAL NORMALIZATION CHECKLIST

### Content Completeness
- [ ] Issue #1 (AGM keys) resolved
- [ ] Issue #2 (loadout field) clarified
- [ ] 08_AIRCRAFT_ROSTER.md created
- [ ] 08B_WEAPON_CATALOG.md created
- [ ] 08C_GROUND_UNITS_CATALOG.md created (extend 04)
- [ ] 08D_OBJECTIVE_PATTERNS.md created
- [ ] 08E_PLACEMENT_GUIDE.md created
- [ ] 08F_ARCHITECTURE_GUIDE.md created

### Schema Clarity
- [ ] 01_SCHEMA_ROOT.md: complete root definition
- [ ] 02_OBJECTIVES_CATALOG.md: `completeOnEnterRange` documented
- [ ] 03_OUTCOMES_CATALOG.md: all field names current

### Cross-References
- [ ] All catalogs have "See also" links
- [ ] Aircraft→Weapons reference complete
- [ ] Objective→Outcome dependency matrix created

### Test Coverage
- [ ] test_04 validates with correct AGM weapons
- [ ] test_05 validates with correct AGM weapons
- [ ] test_06 validates RevealUnit mechanism

---

## Questions for User Clarification

1. **Is NuclearOptionNotes.md intended to remain a standalone research document, or should its content be merged into numbered catalogs?**
   - Recommendation: Keep separate; it's valuable context/pitfalls; reference it from schema docs

2. **Should we create a formal "v0.34.2 Mission Schema" document combining the 01-07 catalogs into one reference, or keep them modular?**
   - Recommendation: Keep modular; easier to maintain and reference specific sections

3. **For the AGM weapon issue: Do you have access to a current-version Mission Editor we can use to export and extract correct hardpoint keys?**
   - This is the critical blocker for full validation

---

## Summary Statistics

| Category | Count | Status |
|---|---|---|
| **Existing docs** | 7 | ✅ Complete, verified |
| **Missing catalogs** | 3 | 🔴 Blocking or high-priority |
| **Missing patterns/guidance** | 3 | 🟡 Medium-priority |
| **Verification questions** | 4 | 🟢 Low-priority, clarification only |
| **Integration tasks** | 2 | 🟢 Polish/reference work |
| **BLOCKING ISSUES** | **2** | 🔴 **Must resolve** |
| **TOTAL ITEMS** | **15** | **Plan 2-3 weeks** |

---

**Last Updated**: 2026-10-06  
**Next Review**: After Issue #1 (AGM keys) is resolved
