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

### Known Aircraft Types `[VERIFIED - Steam Store & Current Game Build 0.34.2]`:
| Internal Type Key | Display Name | Role / Class | Notes |
|---|---|---|---|
| `COIN` | CI-22 Cricket | Counter-insurgency / light attack | STOL capability |
| `trainer` | T/A-30 Compass | Trainer / light strike | Conventional takeoff |
| `VTOLTrainer1` | VT-7 Vagrant | Multirole VTOL trainer | ✨ NEW in 0.34, VTOL/short takeoff |
| `UtilityHelo1` | UH-90 Ibis | Utility / gunship helicopter | Rotorcraft |
| `AttackHelo1` | SAH-46 Chicane | Stealth attack helicopter | Rotorcraft, low RCS |
| `CAS1` | A-19 Brawler | Close air support | Ground-attack specialist |
| `Fighter1` | FS-12 Revoker | Air superiority / strike fighter | Multirole workhorse |
| `SmallFighter1` | FS-20 Vortex | Stealth VTOL multirole | High-speed VTOL, very low RCS |
| `Multirole1` | KR-67 Ifrit | Heavy multirole fighter | Carrier-capable, wide loadout variety |
| `EW1` | EW-25 Medusa | Electronic warfare / SEAD | Jamming and anti-radar specialist |
| `Darkreach` | SFB-81 Darkreach | Strategic stealth bomber | Long-range, minimal RCS |
| `FastBomber1` | Alkyon AB-4 | High-speed strike bomber | Fastest aircraft in roster |
| `QuadVTOL1` | VL-49 Tarantula | Heavy vertical lift gunship | Large VTOL platform, high firepower |

**Important Notice - Update 0.34 Pylon Changes**:
Update 0.34 modified hardpoint configurations for several aircraft: CI-22, A-19, SAH-46, UH-90, and VL-49. If custom missions use these aircraft with pre-0.34 loadouts, the hardpoint mount keys in `savedLoadout` may no longer be valid. See **05_WEAPONS_AND_LOADOUTS.md** for current hardpoint mapping and **OUTSTANDING_ITEMS.md** for unresolved AGM weapon key issues.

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

### Ground Vehicle Types `[VERIFIED - Engine Source & Game Assets]`:

| Type Key | Display Name | Category | Role |
|---|---|---|---|
| `MBT1` | Spearhead MBT | Main Battle Tank | Heavy armor |
| `MBT` | Type-12 MBT | Main Battle Tank | Heavy armor |
| `Linebreaker_IFV` | Linebreaker IFV | Infantry Fighting Vehicle | Medium transport/fire |
| `Linebreaker_APC` | Linebreaker APC | Armored Personnel Carrier | Light transport |
| `Linebreaker_SAM` | Linebreaker SAM | Mobile Air Defense | Short-range SAM |
| `AFV8_IFV` | AFV8 IFV | Infantry Fighting Vehicle | Medium armor/fire |
| `AFV8_APC` | AFV8 APC | Armored Personnel Carrier | Light armor |
| `AFV8_SAM` | AFV8 Mobile Air Defense | Mobile Air Defense | Medium-range SAM |
| `6x6_1_IFV` | AFV6 IFV | Infantry Fighting Vehicle | Light/medium armor |
| `6x6_1_APC` | AFV6 APC | Armored Personnel Carrier | Light transport |
| `6x6_1_AA` | AFV6 AA | Self-Propelled AAA | Anti-aircraft autocannon |
| `6x6_1_AT` | AFV6 AT | Anti-Tank Vehicle | Guided ATGM launcher |
| `LCV45` | LCV45 | Light Combat Vehicle | Fast scout/light fire |
| `LightTruck1_AA` | LCV25 AA | Light Air Defense | Light AAA |
| `LightTruck1_AT` | LCV25 AT | Anti-Tank Vehicle | Light ATGM |
| `RadarSAM1` | T9K41 Boltstrike | Mobile Air Defense | Long-range radar SAM |
| `SPAAG1` | AeroSentry SPAAG | Self-Propelled AAA | Gun-based air defense |
| `SPAAG2` | FGA-57 Anvil | Self-Propelled AAA | Gun-based air defense |
| `HLT-FT` | (Fuel Truck) | Logistics | Fuel transport |
| `HLT-M` | (Ammo Truck) | Logistics | Ammunition transport |
| `HLT-R` | (Repair Truck) | Logistics | Vehicle repair |
| `HLT-L` | (Flatbed Truck) | Logistics | General transport |
| `Truck2-FT` | MSV Fuel Tanker | Logistics | Fuel supply |
| `Truck2-M` | MSV Munitions | Logistics | Ammunition supply |
| `Truck2-MRAP` | MRAP Vehicle | Light Armor | Ballistic protection |
| `Truck2-R` | Repair Vehicle | Logistics | Recovery/repair |
| `Truck2-LADS` | Artillery Radar | Command | Air defense guidance |
| `HLT-MART` | Mobile Artillery | Artillery | Rocket/gun systems |

**Note on Display Names**: Type keys (left column) are what appear in mission JSON. Display names (2nd column) are what players see in-game UI. These may differ from the type key.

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

### Building Types `[VERIFIED - Game Assets & Engine Source]`:

| Type Key | Display Name | Category | Function |
|---|---|---|---|
| `controlTower1` | Control Tower | Airfield | Command/ATC |
| `hangar_med` | Medium Aircraft Hangar | Airfield | Aircraft shelter |
| `shelter1` | Hardened Aircraft Shelter | Airfield | Reinforced aircraft shelter |
| `revetment1` | Aircraft Revetment | Airfield | Aircraft parking shelter |
| `Helipad` | Helipad | Airfield | Rotorcraft landing |
| `radarStation1` | Radar Station | Sensors | Air defense radar |
| `VehicleDepot1` | Vehicle Depot | Production | Ground vehicle factory |
| `factory_large` | Large Factory | Production | Industrial production |
| `factory_tall` | Vertical Factory | Production | Industrial production |
| `refinery_main` | Refinery Structure | Production | Fuel/material processing |
| `enrichmentPlant1` | Enrichment Plant | Production | Strategic material processing |
| `storageTank` | Storage Tank | Logistics | Fuel/material storage |
| `fuelTank1` | Fuel Depot | Logistics | Fuel storage facility |
| `ammoDump` | Munitions Bunker | Logistics | Ammunition storage |
| `pillbox` | Pillbox | Fortification | Ground defense emplacement |
| `gabionBunker1` | Infantry Bunker | Fortification | Personnel/infantry shelter |
| `guardTower1` | Guard Tower | Fortification | Observation/defense |
| `Emplacement1_23mm` | 23mm AAA Emplacement | Static Defense | Anti-aircraft gun |
| `Emplacement1_MANPADS` | MANPADS Emplacement | Static Defense | Shoulder-fired air defense |
| `Emplacement1_ATGM` | AT-145 Emplacement | Static Defense | Anti-tank missile |

**Note**: Buildings can be set as `capturable: true` to allow faction control changes. The `factoryOptions` field enables unit production from depots.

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
