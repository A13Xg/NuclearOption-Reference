# 04 - Units & Entities Catalog (Schema v6)

## Base Unit Model (`class SavedUnit`) `[VERIFIED - Engine Source]`

Every placed entity in the mission world inherits from `NuclearOption.SavedMission.SavedUnit`.

### Common Fields:
```json
{
  "type": "Fighter1",
  "faction": "Boscali",
  "UniqueName": "Player_Lead_Flight",
  "globalPosition": { "x": 13045.0, "y": 140.0, "z": 19568.0 },
  "rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 },
  "CaptureStrength": { "IsOverride": false, "Value": 0.0 },
  "CaptureDefense": { "IsOverride": false, "Value": 0.0 },
  "inventory": {
    "StoredList": [
      { "UnitType": "Linebreaker_IFV", "Count": 4 }
    ]
  }
}
```

- `type` (*string*): Entity definition key (`jsonKey` in `UnitDefinition`).
- `faction` (*string*): `"Boscali"`, `"Primeva"`, or `""` (neutral/unaligned).
- `UniqueName` (*string*): Non-empty string, must be **globally unique** across all entities in all categories.
- `globalPosition` (*GlobalPosition*): Global 3D coordinate `{ "x": float, "y": float, "z": float }`.
- `rotation` (*Quaternion*): Unit quaternion `{ "x": float, "y": float, "z": float, "w": float }`.
  - $x^2 + y^2 + z^2 + w^2 \approx 1.0$.
  - An all-zero quaternion is converted by Unity to identity (`w = 1.0`).
- `CaptureStrength` & `CaptureDefense` (*Override<float>*): Overrides default territory capture properties.
- `inventory` (*SavedInventory*, optional): Holds stored units for transports, factories, or logistics hubs.

---

## 1. Aircraft (`SavedAircraft`) `[VERIFIED - Engine Source]`

Placed in root `aircraft` array. Adds flight parameters, pilot skill, and armament loadout:

```json
{
  "type": "Fighter1",
  "faction": "Boscali",
  "UniqueName": "Viper_1_1",
  "globalPosition": { "x": 13045.0, "y": 500.0, "z": 19568.0 },
  "rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 },
  "playerControlled": true,
  "playerControlledPriority": 0,
  "savedLoadout": {
    "Selected": [
      { "Key": "gun_20mm_internal" },
      { "Key": "AAM2_double_internal" },
      { "Key": "AAM1_double" },
      { "Key": "AAM2_single" }
    ]
  },
  "livery": 0,
  "liveryType": "Builtin",
  "liveryName": "",
  "fuel": 1.0,
  "skill": 1.0,
  "bravery": 0.5,
  "startingSpeed": 180.0
}
```

### Specific Aircraft Attributes:
- `playerControlled` (*bool*): Designates this airframe as a selectable human player slot.
- `playerControlledPriority` (*int*): Slot ordering in multiplayer lobby.
- `savedLoadout` (*SavedLoadout*): Hardpoint slot array (see [05_WEAPONS_AND_LOADOUTS.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/05_WEAPONS_AND_LOADOUTS.md)).
- `liveryType` (*enum*): `"Builtin"`, `"AppData"`, `"Workshop"`. (Use `"Builtin"` to prevent missing livery errors).
- `livery` (*int*): Paint scheme index.
- `fuel` (*float*, default `1.0`): Starting fuel fraction (0.0 to 1.0).
- `skill` (*float*, default `1.0`): AI targeting accuracy and energy management (0.0 to 1.0).
- `bravery` (*float*, default `0.5`): AI tendency to press attacks under SAM fire.
- `startingSpeed` (*float*): Initial velocity in m/s (set > 120 for mid-air spawns to prevent stalling).

### Known Aircraft Types `[VERIFIED - Engine Source & Assets]`:
| Engine Type Key | In-Game Name | Role / Airframe Class |
|---|---|---|
| `COIN` | CI-22 Cricket | Light Counter-Insurgency Turboprop |
| `trainer` | T/A-30 Compass | Twin-seat Trainer / Light Attack |
| `VTOLTrainer1` | T-550 | Light Jet VTOL Trainer |
| `UtilityHelo1` | Knight | Utility / Transport Helicopter |
| `AttackHelo1` | SAH-46 Chicane | Tandem Attack Helicopter |
| `CAS1` | FS-12 Revoker | Dedicated Close Air Support Fighter |
| `Fighter1` | FS-12 Revoker (Superiority) | Air Superiority Fighter |
| `SmallFighter1` | FS-20 Vortex / Ifrit | Lightweight Fighter |
| `Multirole1` | FS-20 Vortex (Multirole) | Twin-Engine Multirole Strike Fighter |
| `EW1` | EW-25 Medusa | Electronic Warfare / Jamming Platform |
| `Darkreach` | SFB-81 Darkreach | Heavy Flying-Wing Stealth Strategic Bomber |
| `FastBomber1` | Tarantula | High-Speed Tactical Strike Bomber |
| `QuadVTOL1` | Sphinx | Heavy Cargo Quad-Rotor VTOL |

---

## 2. Ground Vehicles (`SavedVehicle`) `[VERIFIED - Engine Source]`

Placed in root `vehicles` array. Adds movement waypoints and stance:

```json
{
  "type": "Linebreaker_IFV",
  "faction": "Primeva",
  "UniqueName": "Armor_Lead_01",
  "globalPosition": { "x": 13611.0, "y": 145.0, "z": -7184.0 },
  "rotation": { "x": 0.0, "y": 0.7071, "z": 0.0, "w": 0.7071 },
  "holdPosition": false,
  "skill": 0.7,
  "waypoints": [
    {
      "position": { "x": 14000.0, "y": 145.0, "z": -7000.0 },
      "objective": ""
    }
  ]
}
```

- `holdPosition` (*bool*): If `true`, vehicle remains stationary regardless of hostile contacts.
- `skill` (*float*, default `0.7`): Gunner accuracy and reaction speed.
- `waypoints` (*list of VehicleWaypoint*): Path coordinates with optional linked `objective` triggering.

### Verified Vehicle Types `[VERIFIED - Game Assets & Scans]`:
- **Main Battle Tanks:** `MBT`, `MBT1`
- **Infantry Fighting Vehicles & APCs:** `Linebreaker_IFV`, `Linebreaker_APC`, `Linebreaker_SAM`, `AFV8_IFV`, `AFV8_APC`, `AFV8_SAM`, `6x6_1_IFV`, `6x6_1_APC`, `6x6_1_AA`, `6x6_1_AT`, `LCV45`
- **Air Defense Units:** `RadarSAM1` (Long-Range Radar SAM), `SPAAG1`, `SPAAG2` (Anti-Air Artillery)
- **Logistics & Support:** `HLT-FT` (Fuel), `HLT-M` (Munitions), `HLT-R` (Repair), `Truck2-FT`, `Truck2-M`, `Truck2-MRAP`, `Truck2-R`, `Truck2-LADS`, `LightTruck1_AA`, `LightTruck1_AT`

---

## 3. Naval Ships (`SavedShip`) `[VERIFIED - Engine Source]`

Placed in root `ships` array:

```json
{
  "type": "FleetCarrier1",
  "faction": "Boscali",
  "UniqueName": "Flagship_Carrier",
  "globalPosition": { "x": -33000.0, "y": 8.0, "z": -12000.0 },
  "rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 },
  "holdPosition": false,
  "skill": 0.8,
  "waypoints": []
}
```

### Verified Ship Types `[VERIFIED - Game Assets & Scans]`:
- `FleetCarrier1` (Heavy Aircraft Carrier)
- `AssaultCarrier1` (Amphibious Assault Ship / Helicarrier)
- `SmallCarrier1` (Light Aircraft Carrier)
- `Destroyer1` (Guided Missile Destroyer)
- `Frigate1` (Escort Frigate)
- `Corvette1` (Guided Missile Corvette)
- `PatrolBoat1` (Fast Gunboat)
- `LandingCraft1` (Amphibious Transport)

---

## 4. Buildings & Fixed Installations (`SavedBuilding`) `[VERIFIED - Engine Source]`

Placed in root `buildings` array:

```json
{
  "type": "radarStation1",
  "faction": "Primeva",
  "UniqueName": "Early_Warning_Radar",
  "globalPosition": { "x": 18832.0, "y": 136.0, "z": 12456.0 },
  "rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 },
  "capturable": true,
  "Airbase": "",
  "factoryOptions": {
    "productionType": "",
    "productionTime": 900.0
  }
}
```

- `capturable` (*bool*): If `true`, ground forces capture the building when nearby.
- `Airbase` (*string*): `UniqueName` of the associated `SavedAirbase`. Links the building to base defenses and radar sharing.
- `factoryOptions` (*FactoryOptions*):
  - `productionType` (*string*): Entity key (`jsonKey`) this factory produces.
  - `productionTime` (*float*, default `900.0`): Production cycle in seconds.

### Verified Building Types `[VERIFIED - Game Assets & Scans]`:
- **Command & Airfield:** `controlTower1`, `hangar_med`, `Helipad`, `shelter1`, `revetment1`
- **Sensors & Early Warning:** `radarStation1`
- **Production & Logistics:** `VehicleDepot1`, `factory_large`, `factory_tall`, `refinery_main`, `enrichmentPlant1`, `ammunitionBunker`, `storageTank`, `fuelTank1`, `ammoDump`
- **Fortifications & Static Defense:** `pillbox`, `guardTower1`, `Emplacement1_23mm`, `Emplacement1_MANPADS`, `Emplacement1_ATGM`

---

## 5. Other Entities

### Scenery (`SavedScenery`) `[VERIFIED - Engine Source]`
Decorative, barricade, or non-tactical static meshes:
- Adds: `indestructible` (*bool*).
- Observed types: `hesco5` (Hesco defensive barrier).

### Containers (`SavedContainer`) `[VERIFIED - Engine Source]`
Cargo containers that can be airlifted:
- Inherits `SavedUnit`.
- Observed types: `MunitionsContainer`, `NavalSupplyContainer`.

### Missiles (`SavedMissile`) `[VERIFIED - Engine Source]`
Pre-spawned in-flight missiles:
- Adds: `startingSpeed` (*float*, default `100.0`), `targetUnitName` (*string*), `guidingUnit` (*string*).

### Pilots (`SavedPilot`) `[VERIFIED - Engine Source]`
Ejected or stranded infantry pilots:
- Inherits `SavedUnit`.
