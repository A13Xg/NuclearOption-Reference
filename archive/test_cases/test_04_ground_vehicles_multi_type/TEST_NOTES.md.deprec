> The mission file in this folder was edited on 2026-10-06 (a Multirole1 loadout fix) after the replays of 2026-10-05 were recorded; the vehicles are unchanged. The as-run version is in git history.

# Test Case 04: Multi-Type Ground Vehicle Validation

## Test Objective
Validate multiple ground vehicle types spawn correctly, appear on tactical map, and are targetable with AGM weapons.

## Hypothesis to Confirm / Deny
- **Confirmation Conditions**:
  1. All 8 ground vehicles appear on tactical map in a line formation extending 5km northeast from Maris Airport
  2. Player can identify and lock each vehicle type distinctly
  3. AGM_heavy missiles successfully engage and destroy all vehicle types
  4. Tactical map updates as vehicles are destroyed
  5. Mission objective completes when all targets are eliminated
  
- **Denial Conditions**: 
  - Any vehicle type fails to spawn
  - Vehicles spawn but are invisible on tacmap (not revealed)
  - AGM weapons fail to lock or engage specific vehicle types
  - Mission objective fails to register destructions

## Vehicle Types Tested
Listed in order from southwest to northeast:

| Position (Grid) | Type | Faction | Vehicle Class | Notes |
|---|---|---|---|---|
| 14500, 20500 | Linebreaker_IFV | Primeva | Infantry Fighting Vehicle | Main assault vehicle |
| 15200, 20800 | Linebreaker_APC | Primeva | Armored Personnel Carrier | Transport variant |
| 15900, 21100 | MBT1 | Primeva | Main Battle Tank | Heavy armor |
| 16600, 21400 | Truck2-FT | Primeva | Fuel Logistics | Support vehicle |
| 17300, 21700 | Truck2-M | Primeva | Munitions Logistics | Supply transport |
| 18000, 22000 | 6x6_1_IFV | Primeva | Six-Wheel IFV | Alternative platform |
| 18700, 22300 | 6x6_1_AA | Primeva | Air Defense (6x6) | AA-variant truck |
| 19400, 22600 | HLT-R | Primeva | Repair Logistics | Combat support |

## Player Aircraft
- **Type key**: `Multirole1`
- **Display name**: KR-67 Ifrit
- **Loadout**: 
  - Slot 0: 27mm autocannon
  - Slot 1: 2x AGM_heavy internal
  - Slot 2: 2x AGM_heavy internal
  - Slot 3: empty (centre internal bay)
  - Slot 4: 2x AGM_heavy external
  - Slot 5: 2x AGM_heavy external
  - Slot 6: TailHook_Multirole1
  - Total: 8x AGM_heavy missiles available
  - Revised 2026-10-06: Multirole1 has 7 hardpoints, not 6. The earlier 6-entry array was shifted by one slot and the game was reported to default to AAM (an early, unverified report: the wrong-length list was not observed in play; see VERIFICATION_PLAN V1).

## Instructions to Run
1. Copy folder `test_04_ground_vehicles_multi_type` to:
   `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\`
2. Launch Nuclear Option.
3. Open Missions -> User Missions -> Select `test_04_ground_vehicles_multi_type`.
4. Click Play and spawn with Multirole1 in CAS configuration.
5. Observe all 8 vehicles on tactical map (they form a northeast line from starting position).
6. Test each vehicle type:
   - Fly to visual range
   - Attempt to lock with AGM_heavy missiles
   - Fire missiles and observe targeting behavior
   - Note if vehicles are marked as destroyed on objective list
7. Report which vehicle types were successfully targetable and which were not.

## Expected Results
- All 8 vehicles visible on tactical map immediately (no spotting required)
- AGM_heavy missiles should lock and engage all armored vehicles and trucks
- Objective should update with each destroyed vehicle
- Final message appears when all 8 targets are destroyed

## Critical Data Points to Report
1. **Spawning**: Which vehicle types appeared? Which did not?
2. **Visibility**: All visible on tacmap, or did some require spotting?
3. **Locking**: Could you lock each with AGM weapons? Any locking failures?
4. **Destruction**: Which vehicle types were successfully destroyed?
5. **Objective Tracking**: Did destruction register in the objective list?
6. **Vehicle Damage**: Did vehicles take multiple hits to destroy, or single-shot kills?

This test directly validates whether all documented ground vehicle types are functional and targetable.
