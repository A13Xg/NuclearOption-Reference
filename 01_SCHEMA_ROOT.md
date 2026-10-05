# 01 - Root Schema & Serialization Reference

## Overview & JSON Format Standards `[VERIFIED - Engine Source]`

Nuclear Option missions utilize JSON encoded in UTF-8 (with or without BOM). Deserialization is handled natively by Newtonsoft.Json using custom converters and resolvers defined in `NuclearOption.SavedMission.NewtonsoftHelper`.

### Serializer Configuration Rules:
1. **Enum Representation**: `StringEnumConverter` is active. Every enum value MUST be written as its exact string name (e.g. `"SingleAndMultiplayer"`, not an integer).
2. **Null Value Handling**: `NullValueHandling.Ignore`. Properties with `null` values may be omitted from JSON without error.
3. **Property vs Field Resolution**: `FieldsOnlyContractResolver` ignores C# properties (`get`/`set`) and only serializes public instance fields or private fields marked with `[SerializeField]`.
4. **Polymorphic Discriminator**: Objectives and Outcomes use custom converters (`SavedObjectiveJsonConverter`, `SavedOutcomeJsonConverter`) that read and write a `"Type"` property as the first field.
5. **Version Gate**: Any file loaded with `JsonVersion < 6` is routed through the legacy `MissionConverter_V5_to_V6` upgrader. `JsonVersion: 6` is the modern native target.

---

## Root Object (`class Mission`) `[VERIFIED - Engine Source]`

```json
{
  "JsonVersion": 6,
  "MapKey": {
    "Type": "GameWorldPrefab",
    "Path": "Terrain1"
  },
  "missionSettings": { ... },
  "environment": { ... },
  "aircraft": [ ... ],
  "vehicles": [ ... ],
  "ships": [ ... ],
  "buildings": [ ... ],
  "scenery": [ ... ],
  "containers": [ ... ],
  "missiles": [ ... ],
  "pilots": [ ... ],
  "factions": [ ... ],
  "airbases": [ ... ],
  "objectives": [ ... ],
  "outcomes": [ ... ]
}
```

### Root Array Requirements:
- All array keys (`aircraft`, `vehicles`, `ships`, `buildings`, `scenery`, `containers`, `missiles`, `pilots`, `factions`, `airbases`, `objectives`, `outcomes`) must exist as lists (`[]`), even if empty.
- When creating a fresh mission, the game engine automatically creates a root objective named `"Mission Start"` of type `"None"` with `"Hidden": true`.

---

## 1. Map Specification (`MapKey`) `[VERIFIED - Engine Source]`

`MapKey` is a struct (`NuclearOption.SceneLoading.MapKey`) with two fields:
- `Type`: enum `KeyType` (`"None"`, `"GameWorldPrefab"`, `"BuiltinScene"`).
- `Path`: string representing the world prefab or scene path.

### Observed Map Options:
| Map Name | JSON Configuration | Notes |
|---|---|---|
| **Heartland** | `{"Type": "GameWorldPrefab", "Path": "Terrain1"}` | Primary mainland theatre. |
| **Ignus Archipelago** | `{"Type": "GameWorldPrefab", "Path": "Terrain_naval"}` | Large oceanic / island warfare theatre. |
| **Default / Neutral** | `{"Type": "None", "Path": ""}` | Falls back to `DefaultMap` in `MapLoader`. |

> [!NOTE]
> `MapKey.AddressableBuiltin`, `AddressableAppData`, and `AddressableWorkshop` throw `NotImplementedException` in the game's code. Custom terrain heightmap loading is not supported through mission files.

---

## 2. Global Mission Settings (`missionSettings`) `[VERIFIED - Engine Source]`

Defined in `NuclearOption.SavedMission.MissionSettings`:

```json
"missionSettings": {
  "description": "Operation briefing text here.",
  "allowEventContent": false,
  "Tags": [],
  "playerMode": "SingleAndMultiplayer",
  "allowRespawn": false,
  "playerStartingRank": 0,
  "rankMultiplier": 1.0,
  "successfulSortieBonus": 0.25,
  "nuclearEscalationThreshold": 0.0,
  "strategicEscalationThreshold": 0.0,
  "minRankTacticalWarhead": 0,
  "minRankStrategicWarhead": 0,
  "cameraStartPosition": {
    "IsOverride": false,
    "Value": {
      "Position": { "x": 0.0, "y": 0.0, "z": 0.0 },
      "Rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 }
    }
  },
  "missionRoads": { "roads": [] },
  "missionSeaLanes": { "roads": [] },
  "wrecksMaxNumber": 0,
  "wrecksDecayTime": 0.0
}
```

### Field Definitions:
- `description` (*string*): Briefing displayed in the mission selection menu.
- `allowEventContent` (*bool*): Enables seasonal / event units (e.g. UFO).
- `Tags` (*list*): Categorization tags (`MissionTag`).
- `playerMode` (*enum*): `"SingleAndMultiplayer"`, `"Singleplayer"`, or `"Multiplayer"`.
- `allowRespawn` (*bool*): Whether player airframe loss permits respawn.
- `playerStartingRank` (*int*): Initial rank tier (0 = Novice, 1 = Junior, etc.).
- `rankMultiplier` (*float*, default `1.0`): Speed of rank progression.
- `successfulSortieBonus` (*float*, default `0.25`): Multiplier for completing sorties without dying.
- `nuclearEscalationThreshold` (*float*): Faction score/casualty threshold unlocking tactical nuclear armaments.
- `strategicEscalationThreshold` (*float*): Threshold unlocking strategic nuclear payloads.
- `cameraStartPosition` (*Override<PositionRotation>*): Custom spawn camera view.

---

## 3. Atmospheric Environment (`environment`) `[VERIFIED - Engine Source]`

Defined in `NuclearOption.SavedMission.MissionEnvironment`:

```json
"environment": {
  "timeOfDay": 10.0,
  "timeFactor": 0.0,
  "weatherIntensity": 0.0,
  "cloudAltitude": 1800.0,
  "windSpeed": 0.0,
  "windTurbulence": 0.0,
  "windHeading": 0.0,
  "windRandomHeading": 0.0,
  "moonPhase": 14.0
}
```

### Parameter Ranges:
- `timeOfDay` (*float*, default `10.0`): 0.0 to 24.0 (hours).
- `timeFactor` (*float*): Clock progression multiplier (0.0 = frozen).
- `weatherIntensity` (*float*): 0.0 (clear) to 1.0 (heavy rain/overcast).
- `cloudAltitude` (*float*, default `1800.0`): Base altitude of cloud layer in meters.
- `windSpeed` (*float*): Wind velocity in m/s.
- `windTurbulence` (*float*): Gust intensity multiplier.
- `windHeading` (*float*): Primary wind direction (0 to 360 degrees).
- `windRandomHeading` (*float*): Random heading variance.
- `moonPhase` (*float*, default `14.0`): 0.0 to 28.0 (14.0 is Full Moon).

---

## 4. Factions (`factions`) `[VERIFIED - Engine Source]`

Defined in `NuclearOption.SavedMission.MissionFaction`:

```json
{
  "factionName": "Boscali",
  "preventJoin": false,
  "preventDonation": false,
  "supplies": [
    { "UnitType": "Fighter1", "Count": 12 },
    { "UnitType": "Multirole1", "Count": 8 }
  ],
  "startingBalance": 1000.0,
  "playerJoinAllowance": 20.0,
  "playerTaxRate": 0.2,
  "regularIncome": 5.0,
  "excessFundsDistributePercent": 0.25,
  "killReward": 1.0,
  "airSkillMultiplier": 1.0,
  "surfaceSkillMultiplier": 1.0,
  "startingWarheads": 0,
  "reserveWarheads": 0,
  "reserveAirframes": 50,
  "extraReservesPerPlayer": 1,
  "AIAircraftLimit": 6,
  "reduceAIPerFriendlyPlayer": 1.0,
  "addAIPerEnemyPlayer": 1.0,
  "restrictions": {
    "aircraft": [],
    "weapons": []
  },
  "cameraStartPosition": {
    "IsOverride": false,
    "Value": {
      "Position": { "x": 0.0, "y": 0.0, "z": 0.0 },
      "Rotation": { "x": 0.0, "y": 0.0, "z": 0.0, "w": 1.0 }
    }
  }
}
```

### Canon Factions:
1. `"Boscali"` (Boscali Defense Force - BDF) - Standard Bluefor faction.
2. `"Primeva"` (Primeva Armed Liberation Army - PALA) - Standard Opfor faction.

### Key Rules:
- `preventJoin: true` blocks players from selecting this faction in the lobby.
- `supplies` defines unit counts that factory buildings or airbases can replenish.
- `restrictions` can explicitly disallow unit keys or weapon keys from being purchased or equipped by players.
