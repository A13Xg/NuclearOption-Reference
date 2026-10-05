# 02 - Objectives Catalog (Schema v6)

## Overview `[VERIFIED - Engine Source]`

Objectives in Nuclear Option control game progression, player tasks, and event triggers. They are evaluated at runtime by `NuclearOption.SavedMission.MissionObjectives`.

Every objective inherits from `NuclearOption.SavedMission.SavedObjective`. In Schema v6, each objective contains a `"Type"` property matching the `ObjectiveType` enum string.

### Base Schema (Inherited by All Objectives):
```json
{
  "Type": "<ObjectiveTypeString>",
  "UniqueName": "Task_Alpha",
  "Faction": "Boscali",
  "DisplayName": "Eliminate Forward Radar",
  "Hidden": false,
  "Outcomes": [ "Outcome_Alpha_Complete" ]
}
```

- `UniqueName` (*string*): Unique identifier used by `StartObjective`, `StopOrCompleteObjective`, and `CompleteOtherObjective`.
- `Faction` (*string*): Associated faction (`"Boscali"`, `"Primeva"`, or `""`). Affects HUD display and tracking.
- `DisplayName` (*string*): User-facing title shown on HUD / map display.
- `Hidden` (*bool*): If `true`, the objective operates invisibly without creating a HUD waypoint or menu entry.
- `Outcomes` (*list of strings*): Names of outcomes to execute immediately once this objective is successfully satisfied.

---

## Completion Order (`CompleteOrder`) `[VERIFIED - Engine Source]`

Used across multiple multi-target objectives (`DestroyUnits`, `ReachUnits`, `ReachWaypoints`, `SpotUnit`, `CaptureAirbase`, `CompleteOtherObjective`):

| Enum String | Behavioral Logic |
|---|---|
| `"CompleteAll"` | All listed items must be satisfied to trigger completion. |
| `"CompleteAny"` | Satisfying any single item completes the objective immediately. |
| `"InOrder"` | Items must be satisfied sequentially in list order. |
| `"CompleteSome"` | Satisfying at least `completeSomePercent` fraction (0.0 to 1.0) of items completes the objective. |

---

## Detailed Objective Catalog

### 1. `None` (`NoSavedObjective`) `[VERIFIED - Engine Source]`
Root trigger node. Executes its attached `Outcomes` immediately when started.
- **Specific Fields**: None.
- **Mandatory Root**: Every valid mission MUST contain an entry point objective named `"Mission Start"` with `"Type": "None"`.

```json
{
  "Type": "None",
  "UniqueName": "Mission Start",
  "Faction": "",
  "DisplayName": "Mission Start",
  "Hidden": true,
  "Outcomes": [ "Start_Phase_1", "Show_Intro_Message" ]
}
```

---

### 2. `DestroyUnits` (`DestroyUnitSavedObjective`) `[VERIFIED - Engine Source]`
Monitors the destruction/disabling of specific units.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"CompleteAll"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `targetUnits` (*list of strings*): `UniqueName` identifiers of target units.
- **Runtime Mechanics**: An item completes when its unit is in `UnitRegistry` and is either `null` (destroyed) or flagged as `disabled`. Units that have not yet spawned do not count.

```json
{
  "Type": "DestroyUnits",
  "UniqueName": "Destroy_Radar_Site",
  "Faction": "Boscali",
  "DisplayName": "Destroy Enemy Radar",
  "Hidden": false,
  "Outcomes": [ "Outcome_Radar_Destroyed" ],
  "completeOrder": "CompleteAll",
  "completeSomePercent": 0.5,
  "targetUnits": [ "Enemy_Radar_1", "Enemy_Radar_2" ]
}
```

---

### 3. `ReachWaypoints` (`ReachWaypointsSavedObjective`) `[VERIFIED - Engine Source]`
Monitors player aircraft entering spherical 3D boundaries.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"InOrder"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `completeOnEnterRange` (*bool*, default `false`): If `true`, entering the range completes the waypoint regardless of flight vector. If `false`, velocity vector must also align toward the waypoint.
  - `waypoints` (*list of objects*):
    - `Position` (*Vector3* `{"x": f, "y": f, "z": f}`)
    - `Range` (*float*): Radius of sphere in meters.
- **Runtime Mechanics**: Evaluates `FactionHQ.GetPlayers()` of the specified `Faction`.

```json
{
  "Type": "ReachWaypoints",
  "UniqueName": "Transit_Corridor",
  "Faction": "Boscali",
  "DisplayName": "Fly Through Mountain Pass",
  "Hidden": false,
  "Outcomes": [ "Outcome_Corridor_Clear" ],
  "completeOrder": "InOrder",
  "completeSomePercent": 0.5,
  "completeOnEnterRange": true,
  "waypoints": [
    {
      "Position": { "x": 12500.0, "y": 800.0, "z": -6000.0 },
      "Range": 500.0
    }
  ]
}
```

---

### 4. `WaitSeconds` (`WaitTimeSavedObjective`) `[VERIFIED - Engine Source]`
Acts as a timer delay before triggering outcomes.
- **Specific Fields**:
  - `seconds` (*float*, default `5.0`): Elapsed time in seconds before completion.

```json
{
  "Type": "WaitSeconds",
  "UniqueName": "Delay_Convoy_Spawn",
  "Faction": "",
  "DisplayName": "Timer",
  "Hidden": true,
  "Outcomes": [ "Spawn_Convoy_Wave" ],
  "seconds": 60.0
}
```

---

### 5. `DialogueBox` (`DialogueBoxSavedObjective`) `[VERIFIED - Engine Source]`
Presents a modal popup dialog to the player with an acknowledgment button.
- **Specific Fields**:
  - `title` (*string*): Window header.
  - `body` (*string*): Dialog message text.
  - `button` (*string*, default `"ok"`): Button label.
  - `factionOnly` (*bool*): Restrict popup strictly to players belonging to `Faction`.

```json
{
  "Type": "DialogueBox",
  "UniqueName": "Intro_Briefing_Dialog",
  "Faction": "Boscali",
  "DisplayName": "Mission Briefing",
  "Hidden": true,
  "Outcomes": [ "Start_Takeoff_Timer" ],
  "title": "COMMAND DISPATCH",
  "body": "Hostile fighters detected inbound on radial 045. Scramble immediately.",
  "button": "Acknowledge",
  "factionOnly": true
}
```

---

### 6. `CompleteOtherObjective` (`CompleteOtherObjectiveSavedObjective`) `[VERIFIED - Engine Source]`
Logical combinator that evaluates completion of a set of other objectives.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"CompleteAll"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `targetObjectives` (*list of strings*): Names of objectives that must complete.

```json
{
  "Type": "CompleteOtherObjective",
  "UniqueName": "All_Primary_Tasks_Done",
  "Faction": "Boscali",
  "DisplayName": "Primary Objectives Complete",
  "Hidden": false,
  "Outcomes": [ "Trigger_Victory" ],
  "completeOrder": "CompleteAll",
  "completeSomePercent": 0.5,
  "targetObjectives": [ "Destroy_Radar_Site", "Transit_Corridor" ]
}
```

---

### 7. `SpotUnit` (`SpotUnitSavedObjective`) `[VERIFIED - Engine Source]`
Requires target units to be discovered visually or via sensor/radar.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"InOrder"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `targetUnits` (*list of strings*): Target unit `UniqueName`s.
- **Runtime Mechanics**: Fires when `FactionHQ.onDiscoverUnit` detects the unit, or if the unit is already present in `FactionHQ.trackingDatabase`.

```json
{
  "Type": "SpotUnit",
  "UniqueName": "Recon_SAM_Battery",
  "Faction": "Boscali",
  "DisplayName": "Locate Heavy SAM",
  "Hidden": false,
  "Outcomes": [ "Outcome_SAM_Spotted" ],
  "completeOrder": "CompleteAll",
  "completeSomePercent": 0.5,
  "targetUnits": [ "Enemy_RadarSAM_1" ]
}
```

---

### 8. `CaptureAirbase` (`CaptureAirbaseSavedObjective`) `[VERIFIED - Engine Source]`
Monitors faction ownership change of specified airbases.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"CompleteAll"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `targetAirbases` (*list of strings*): `UniqueName` of airbases to capture.

```json
{
  "Type": "CaptureAirbase",
  "UniqueName": "Seize_Sandrift",
  "Faction": "Boscali",
  "DisplayName": "Capture Sandrift Airbase",
  "Hidden": false,
  "Outcomes": [ "Outcome_Base_Captured" ],
  "completeOrder": "CompleteAll",
  "completeSomePercent": 0.5,
  "targetAirbases": [ "Sandrift Airbase" ]
}
```

---

### 9. `ReachUnits` (`ReachUnitsSavedObjective`) `[VERIFIED - Engine Source]`
Requires player aircraft to fly within proximity of moving or dynamic units.
- **Specific Fields**:
  - `completeOrder` (*enum*, default `"InOrder"`)
  - `completeSomePercent` (*float*, default `0.5`)
  - `targets` (*list of objects*):
    - `TargetUnit` (*string*): `UniqueName` of target unit.
    - `Range` (*float*): Distance threshold in meters.

```json
{
  "Type": "ReachUnits",
  "UniqueName": "Rendezvous_Tanker",
  "Faction": "Boscali",
  "DisplayName": "Rendezvous with Allied Transport",
  "Hidden": false,
  "Outcomes": [ "Outcome_Rendezvous_Done" ],
  "completeOrder": "CompleteAll",
  "completeSomePercent": 0.5,
  "targets": [
    { "TargetUnit": "Allied_Transport_1", "Range": 1000.0 }
  ]
}
```

> [!CAUTION] `[NEEDS USER TESTING]`
> Does `ReachUnits` complete if the target unit is destroyed before the player arrives? Engine code references unit transform; test case 03 verifies whether a destroyed unit causes a null check failure or marks the objective impossible.

---

### 10. `CrashAircraft` (`CrashAircraftSavedObjective`) `[VERIFIED - Engine Source]`
Monitors player attrition / life budget.
- **Specific Fields**:
  - `livesPerPlayer` (*int*, default `0`)
  - `extraLives` (*int*, default `1`)
  - `includeDestroy` (*bool*, default `true`)
  - `includeEject` (*bool*, default `true`)
- **Runtime Mechanics**: Total budget equals `extraLives + livesPerPlayer * authenticated players`. Disables and ejections increment the casualty counter (crash landings near friendly runways are excused).

```json
{
  "Type": "CrashAircraft",
  "UniqueName": "Player_Death_Watch",
  "Faction": "Boscali",
  "DisplayName": "Lives Remaining",
  "Hidden": true,
  "Outcomes": [ "Trigger_Defeat" ],
  "livesPerPlayer": 1,
  "extraLives": 0,
  "includeDestroy": true,
  "includeEject": true
}
```

> [!NOTE] `[NEEDS USER TESTING]`
> Does `includeEject` immediately trigger failure on bail-out, or only after the pilot dies or hits terrain? Marked for confirmation via test case.

---

### 11. `SuccessfulSortie` (`SuccessfulSortieSavedObjective`) `[VERIFIED - Engine Source]`
Evaluates score earned during a player sortie.
- **Specific Fields**:
  - `minimumScore` (*float*, default `0.0`)
  - `additive` (*bool*, default `false`)

```json
{
  "Type": "SuccessfulSortie",
  "UniqueName": "Score_Threshold_Check",
  "Faction": "Boscali",
  "DisplayName": "Score Requirement",
  "Hidden": true,
  "Outcomes": [ "Outcome_Rank_Up" ],
  "minimumScore": 500.0,
  "additive": false
}
```

> [!NOTE] `[NEEDS USER TESTING]`
> Does `SuccessfulSortie` trigger while in mid-air upon crossing `minimumScore`, or only upon landing / completing a sortie at an airfield?
