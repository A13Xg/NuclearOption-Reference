# 05 - Weapons & Aircraft Loadouts Reference

## Loadout System Architecture `[VERIFIED - Engine Source]`

Aircraft weapon loadouts in Nuclear Option are defined by `NuclearOption.SavedMission.SavedLoadout`.

```json
"savedLoadout": {
  "Selected": [
    { "Key": "gun_20mm_internal" },
    { "Key": "AAM2_double_internal" },
    { "Key": "AAM1_double" },
    { "Key": "AAM2_single" }
  ]
}
```

### Loading Rules (`SavedLoadout.CreateLoadout`):
1. **Index Alignment**: `Selected[i]` corresponds to `hardpointSets[i]` on the aircraft prefab's `WeaponManager`.
2. **Empty Hardpoints**: Use `""` (`{ "Key": "" }`) to leave a hardpoint slot empty.
3. **Lookup Hierarchy**: The game first checks `hardpointSet.weaponOptions` for a matching `jsonKey`. If not found, it logs a warning and falls back to `Encyclopedia.WeaponLookup[Key]`.
4. **Event Filter**: If a weapon requires event permissions and `allowEventContent` is `false`, the weapon is suppressed (`null`).

---

## Verified Aircraft Hardpoint Mappings `[VERIFIED - Engine Source: V2LoadoutMap.cs]`

The game engine's internal compatibility matrix defines the exact number of hardpoint slots and allowed weapon keys per aircraft:

### 1. `Fighter1` (FS-12 Revoker - Air Superiority) - 4 Hardpoints
- **Slot 0 (Internal Cannon):** `gun_20mm_internal`, `""`
- **Slot 1 (Internal Bay):** `AAM2_double_internal`, `AAM1_double_internal`, `AGM_heavy_internal`, `bomb_500_internal`, `nuclearBomb1_internal`, `nuclearBomb1_strategic_internal`, `bomb_250_internalx2`, `bomb_125_internalx4`, `""`
- **Slot 2 (Wing Pylons - Heavy):** `AAM1_single`, `AAM1_double`, `AAM2_single`, `AAM2_double`, `AAM1_triple`, `AAM2_triple`, `AGM_heavy_single`, `AGM_heavyx2`, `ARM1_single`, `AShM2_single`, `AShM2_double`, `bomb_glide1_triple`, `bomb_250_triple`, `bomb_500_single`, `bomb_500_double`, `bomb_penetrator1_mount`, `bomb_125_quad`, `AIR-2_Genie_single`, `""`
- **Slot 3 (Wing Pylons - Light / Countermeasures):** `AAM2_single`, `AAM1_single`, `SpecialFlarePod`, `""`

---

### 2. `Multirole1` (FS-20 Vortex - Strike Fighter) - 6 Hardpoints
- **Slot 0 (Internal Cannon):** `autocannon_27mm_internal`, `""`
- **Slot 1 (Left Internal Bay):** `AAM2_triple_internal`, `AAM1_internalx3`, `bomb_250_internalx3`, `bomb_500_internalx2`, `bomb_125_internalx6`, `AGM_heavy_internalx2`, `nuclearBomb1_internal`, `nuclearBomb1_internalx2`, `nuclearBomb1_strategic_internal`, `nuclearBomb1_strategic_internalx2`, `""`
- **Slot 2 (Right Internal Bay):** Identical options to Slot 1.
- **Slot 3 (Inboard Wing Pylons):** `AAM1_single`, `AAM1_double`, `AAM2_single`, `AAM2_double`, `AGM_heavyx2`, `ARM1_single`, `AShM1_single`, `bomb_glide1_triple`, `bomb_250_triple`, `bomb_500_single`, `bomb_500_double`, `bomb_penetrator1_mount`, `bomb_125_quad`, `AIR-2_Genie_single`, `""`
- **Slot 4 (Outboard Wing Pylons):** `AAM1_single`, `AAM1_double`, `AAM2_single`, `AAM2_double`, `AGM_heavyx2`, `AShM1_single`, `bomb_glide1_triple`, `bomb_250_triple`, `bomb_500_single`, `bomb_500_double`, `bomb_125_quad`, `SpecialFlarePod`, `""`
- **Slot 5 (Carrier Recovery):** `TailHook_Multirole1`, `""`

---

### 3. `SmallFighter1` (Light Fighter / Ifrit) - 5 Hardpoints
- **Slot 0 (Internal Cannon):** `gun_20mm_internal_500`, `""`
- **Slot 1 (Center Internal Bay):** `AAM1_double_internal`, `AAM2_single_internal`, `AGM_heavy_internal`, `bomb_500_internal`, `bomb_250_internal`, `bomb_250_internalx2`, `bomb_125_internalx4`, `nuclearBomb1_internal`, `nuclearBomb1_strategic_internal`, `""`
- **Slot 2 (Auxiliary Internal Bay):** `AAM2_single_internal`, `AAM1_single_internal`, `bomb_250_internal`, `bomb_125_internalx2_line`, `""`
- **Slot 3 (Inboard Pylon):** `AAM1_single`, `AAM1_double`, `AAM2_single`, `AAM2_double`, `AGM_heavy_single`, `AGM_heavyx2`, `ARM1_single`, `AShM2_single`, `AShM2_double`, `bomb_glide1_triple`, `bomb_250_triple`, `bomb_500_single`, `bomb_500_double`, `bomb_penetrator1_mount`, `bomb_125_quad`, `AIR-2_Genie_single`, `""`
- **Slot 4 (Outboard Pylon):** `AAM1_single`, `AAM2_single`, `AGM_heavy_single`, `AShM2_single`, `bomb_glide1_single`, `bomb_250_single`, `bomb_500_single`, `bomb_125_quad`, `SpecialFlarePod`, `""`

---

### 4. `EW1` (EW-25 Medusa - Electronic Warfare) - 5 Hardpoints
- **Slot 0 (Laser Emitter):** `laser_EW1`, `""`
- **Slot 1 (Internal Missile Bay):** `ARM1_internalx2`, `CruiseMissile1_internal`, `AAM1_double_internal`, `AShM1_internal`, `""`
- **Slot 2 (Avionics Spine):** `Radome1`, `""`
- **Slot 3 (Inboard Wing Pylon):** `JammingPod1`, `ARM1_single`, `AShM1_single`, `bomb_glide1_triple`, `AIR-2_Genie_single`, `""`
- **Slot 4 (Outboard Wing Pylon):** `JammingPod1`, `ARM1_single`, `ARM1_double`, `AAM1_single`, `AShM1_single`, `SpecialFlarePod`, `""`

---

### 5. `Darkreach` (SFB-81 Darkreach - Stealth Bomber) - 4 Internal Bays
- **Slot 0 (Main Center Bomb Bay):** `AGM_heavy_internalx8`, `bomb_250_internalx18`, `bomb_500_internalx8`, `bomb_500_internalx12`, `bomb_penetrator1_internalx3`, `bomb_demolition_internal`, `CruiseMissile1_internalx6`, `CruiseMissile20kt_internalx2`, `AShM1_internalx4_flat`, `AShM1_internalx6`, `nuclearBomb1_internal` (x1, x2, x4), `nuclearBomb1_strategic_internal` (x1, x2, x4), `""`
- **Slot 1 (Left Internal Bay):** `bomb_250_internalx8`, `bomb_500_internalx4_stack`, `bomb_500_internalx6`, `AGM_heavy_internalx4`, `AGM_heavy_internalx6`, `CruiseMissile1_internalx2`, `CruiseMissile1_internalx4`, `AShM1_internalx2`, `AShM1_internalx4_stack`, `nuclearBomb1_internal` (x1, x2), `nuclearBomb1_strategic_internal` (x1, x2), `""`
- **Slot 2 (Right Internal Bay):** Identical options to Slot 1.
- **Slot 3 (Aft Internal Bay):** `AGM_heavy_internalx4`, `bomb_250_internalx18`, `bomb_500_internalx4_flat`, `bomb_500_internalx8`, `bomb_penetrator1_internalx2`, `CruiseMissile1_internalx2`, `AShM1_internalx2`, `SpecialFlarePod`, `nuclearBomb1_internal` (x1, x2, x4), `nuclearBomb1_strategic_internal` (x1, x2, x4), `""`

---

### 6. `AttackHelo1` (SAH-46 Chicane - Attack Helicopter) - 4 Hardpoints
- **Slot 0 (Chin Turret):** `turret_30mmHE_750`, `""`
- **Slot 1 (Internal Bay):** `AGM1_quad_internal`, `""`
- **Slot 2 (Stub Wing Inboard):** `RocketPod1_triple`, `AGM1_quad`, `AGM_heavyx2`, `Gunpod_25mm_flex`, `IRMS1_triple`, `AIR-2_Genie_single`, `""`
- **Slot 3 (Stub Wing Outboard):** `IRMS1_double`, `AAM1_single`, `AGM1_double_compact`, `SpecialFlarePod`, `""`

---

### 7. `COIN` (CI-22 Cricket - Counter-Insurgency) - 4 Hardpoints
- **Slot 0 (Internal Nose Guns):** `12.7mm_internal`, `""`
- **Slot 1 (Inboard Wing Pylon):** `RocketPod1_single`, `Gunpod12.7mm`, `gunpod_20mm`, `AGM1_single`, `AGM1_double`, `AGM1_triple`, `AGM_heavy_single`, `bomb_250_single`, `bomb_125_double`, `bomb_125_quad`, `AIR-2_Genie_single`, `""`
- **Slot 2 (Center Wing Pylon):** `AGM1_single`, `AGM1_double`, `AGM1_triple`, `AGM_heavy_single`, `Gunpod12.7mm`, `AAM1_single`, `IRMS1_double`, `RocketPod1_single`, `bomb_250_single`, `bomb_125_double`, `""`
- **Slot 3 (Outboard Wing Pylon):** `AGM1_single`, `AGM1_double`, `Gunpod12.7mm`, `RocketPod1_single`, `AAM1_single`, `IRMS1_single`, `bomb_125_single`, `SpecialFlarePod`, `""`

---

### 8. `trainer` (T/A-30 Compass - Light Attack / Trainer) - 5 Hardpoints
- **Slot 0 (Fuselage Station):** `gunpod_25mm_trainer`, `bomb_500_internal`, `bomb_250_internalx2`, `bomb_125_internalx4`, `AGM_heavy_internal`, `AAM1_double_internal`, `nuclearBomb1_internal`, `nuclearBomb1_strategic_internal`, `""`
- **Slot 1 (Inboard Wing Pylon):** `AGM_heavy_single`, `AGM1_single`, `AGM1_double`, `AGM1_triple`, `AAM1_single`, `AAM1_double`, `AAM2_single`, `bomb_500_single`, `bomb_250_single`, `bomb_250_triple`, `bomb_glide1_single`, `bomb_glide1_triple`, `bomb_125_quad`, `gunpod_20mm`, `RocketPod1_single`, `AIR-2_Genie_single`, `""`
- **Slot 2 (Center Wing Pylon):** `AGM_heavy_single`, `AGM1_single`, `AGM1_double`, `AGM1_triple`, `AAM1_single`, `IRMS1_double`, `bomb_500_single`, `bomb_250_single`, `bomb_glide1_single`, `bomb_glide1_double`, `bomb_125_triple`, `RocketPod1_single`, `""`
- **Slot 3 (Outboard Wing Pylon):** `AAM1_single`, `AGM1_single`, `IRMS1_double`, `bomb_250_single`, `bomb_glide1_single`, `bomb_125_double`, `SpecialFlarePod`, `""`
- **Slot 4 (Arrestor Hook):** `TailHook_Trainer`, `""`

---

### 9. `QuadVTOL1` (Sphinx - Heavy Cargo VTOL) - 5 Hardpoints
- **Slot 0 (Cargo Bay Vehicle Transport):** `LightTruck1x2`, `MunitionsContainerx2`, `NavalSupplyContainerx2`, `6x6_1_APCx1`, `6x6_1_AAx1`, `6x6_1_ATx1`, `6x6_1_IFVx1`, `HLT-Rx1`, `""`
- **Slot 1 (Door Mount):** `76mmSideMount`, `""`
- **Slot 2 (Lower Bay Missile Launcher):** `AGM1_floorLauncher_QuadVTOL1`, `""`
- **Slot 3 (Top Turret):** `12.7mmRotaryTurret`, `""`
- **Slot 4 (Defensive Sponsons):** `IRMS1_double`, `Gunpod_25mm_flex`, `SpecialFlarePod`, `AIR-2_Genie_single`, `""`

---

## Master Weapon Key Glossary `[VERIFIED - Game Assets]`

### Air-to-Air Missiles (AAM):
- `AAM1_single`, `AAM1_double`, `AAM1_triple`, `AAM1_single_internal`, `AAM1_double_internal`, `AAM1_internalx3` (Short-range IR / Fox 2)
- `AAM2_single`, `AAM2_double`, `AAM2_triple`, `AAM2_single_internal`, `AAM2_double_internal`, `AAM2_triple_internal` (Medium-range SARH/ARH / Fox 1/3)
- `AAM3_single`, `AAM3_double`, `AAM3_single_internal`, `AAM3_double_internal`, `AAM3_triple_internal_compact`, `AAM3_quad_internal` (Long-range Active Radar)
- `AAM4_single`, `AAM4_double`, `AAM4_single_internal`, `AAM4_double_internal`, `AAM4_triple_internal` (Very Long Range Hypersonic Interceptor)
- `IRMS1_single`, `IRMS1_double`, `IRMS1_triple` (Light IR Missile)

### Air-to-Surface & Anti-Ship:
- `AGM1_single`, `AGM1_double`, `AGM1_triple`, `AGM1_quad`, `AGM1_quad_internal` (Light Anti-Armor Guided Missile)
- `AGM2_6Pod`, `AGM2_internalx4` (Multirole Rocket/Missile Pod)
- `AGM_heavy_single`, `AGM_heavy_double`, `AGM_heavy_internal`, `AGM_heavy_internalx2`, `AGM_heavy_internalx4`, `AGM_heavy_internalx6`, `AGM_heavy_internalx8` (Heavy Bunker/Structure Missile)
- `ARM1_single`, `ARM1_double`, `ARM1_internalx2`, `ARM1_internalx4` (Anti-Radiation Missile)
- `AShM1_single`, `AShM1_internal`, `AShM1_internalx2`, `AShM1_internalx4_flat`, `AShM1_internalx4_stack`, `AShM1_internalx6` (Heavy Anti-Ship Cruise Missile)
- `AShM2_single`, `AShM2_double`, `AShM2_internal_single`, `AShM2_internalx2_stack`, `AShM2_internalx4` (Medium Anti-Ship Missile)
- `AShM3_single`, `AShM3_internalx2`, `AShM3_internalx4_flat` (Supersonic Anti-Ship Missile)
- `CruiseMissile1_internal`, `CruiseMissile1_internalx2`, `CruiseMissile1_internalx4`, `CruiseMissile1_internalx6` (Conventional Cruise Missile)
- `CruiseMissile20kt_internalx2` (Nuclear Warhead Cruise Missile)
- `BallisticMissile1_single`, `BallisticMissile1_internalx2`, `BallisticMissile1_tacNuke_single`, `BallisticMissile1_tacNuke_internalx2` (Tactical Ballistic Missile)

### Bombs & Munitions:
- `bomb_125_single`, `bomb_125_double`, `bomb_125_triple`, `bomb_125_quad`, `bomb_125_internalx2`, `bomb_125_internalx4`, `bomb_125_internalx6`
- `bomb_250_single`, `bomb_250_triple`, `bomb_250_internal`, `bomb_250_internalx2`, `bomb_250_internalx3`, `bomb_250_internalx8`, `bomb_250_internalx18`
- `bomb_500_single`, `bomb_500_double`, `bomb_500_internal`, `bomb_500_internalx2`, `bomb_500_internalx4_flat`, `bomb_500_internalx4_stack`, `bomb_500_internalx6`, `bomb_500_internalx8`, `bomb_500_internalx12`
- `bomb_glide1_single`, `bomb_glide1_double`, `bomb_glide1_triple`, `bomb_glide1_quad` (Precision Stand-off Glide Bomb)
- `bomb_penetrator1`, `bomb_penetrator1_mount`, `bomb_penetrator1_internalx2`, `bomb_penetrator1_internalx3` (Hardened Facility Penetrator)
- `bomb_demolition_internal` (Ultra-heavy Demolition Bomb)
- `nuclearBomb1_internal`, `nuclearBomb1_internalx2`, `nuclearBomb1_internalx4` (Tactical Nuclear Freefall Bomb)
- `nuclearBomb1_strategic_internal`, `nuclearBomb1_strategic_internalx2`, `nuclearBomb1_strategic_internalx4` (Strategic Megaton-class Nuclear Freefall Bomb)

### Guns & Pods:
- `gun_20mm_internal`, `gun_20mm_internal_500`, `autocannon_27mm_internal`, `12.7mm_internal`, `turret_30mmHE_750`
- `gunpod_20mm`, `gunpod_25mm_trainer`, `Gunpod12.7mm`, `Gunpod_25mm_flex`
- `RocketPod1_single`, `RocketPod1_triple`, `Rocket2_4Pod`
- `JammingPod1`, `Radome1`, `ECMPod1`, `SpecialFlarePod`
