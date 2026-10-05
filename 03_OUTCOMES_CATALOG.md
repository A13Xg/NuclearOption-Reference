# 03 - Outcomes Catalog (Schema v6)

## Overview `[VERIFIED - Engine Source]`

Outcomes are action nodes executed when an objective finishes or when triggered in an execution graph. They are serialized in the root `outcomes` array.

Every outcome inherits from `NuclearOption.SavedMission.SavedOutcome`. Schema v6 identifies outcomes via the `"Type"` property corresponding to the `OutcomeType` enum.

### Base Schema:
```json
{
  "Type": "<OutcomeTypeString>",
  "UniqueName": "Trigger_Victory"
}
```

- `UniqueName` (*string*): Globally unique identifier referenced by an objective's `Outcomes` list.
- `Type` (*string*): Must match one of the 12 recognized enum strings.

---

## Detailed Outcome Catalog

### 1. `StartObjective` (`StartObjectiveSavedOutcome`) `[VERIFIED - Engine Source]`
Activates target objectives so they begin monitoring game state.
- **Specific Fields**:
  - `objectivesToStart` (*list of strings*): Names of objectives to activate.

```json
{
  "Type": "StartObjective",
  "UniqueName": "Start_Phase_2",
  "objectivesToStart": [ "Destroy_Radar_Site", "Transit_Corridor" ]
}
```

---

### 2. `StopOrCompleteObjective` (`CompleteObjectiveSavedOutcome`) `[VERIFIED - Engine Source]`
Forces a currently running objective to either succeed or cancel immediately.
- **Specific Fields**:
  - `options` (*enum*): `"Stop"` (cancel/fail objective without firing its outcomes) or `"Complete"` (force success and fire its outcomes).
  - `objectivesToStart` (*list of strings*): Target objective `UniqueName`s to stop or complete.

```json
{
  "Type": "StopOrCompleteObjective",
  "UniqueName": "Cancel_Old_Tasks",
  "options": "Stop",
  "objectivesToStart": [ "Secondary_Patrol" ]
}
```

---

### 3. `ShowMessage` (`ShowMessageSavedOutcome`) `[VERIFIED - Engine Source]`
Displays a broadcast banner / radio message on the player's HUD.
- **Specific Fields**:
  - `Message` (*string*): Text content displayed to players.
  - `PlaySound` (*bool*): Plays radio alert chime.
  - `ObjectiveFactionOnly` (*bool*): If `true`, only players on the triggering objective's faction see the message.

```json
{
  "Type": "ShowMessage",
  "UniqueName": "Broadcast_HQ_Warning",
  "Message": "Command: All units RTB. Hostile air activity intensifying.",
  "PlaySound": true,
  "ObjectiveFactionOnly": true
}
```

---

### 4. `SpawnUnit` (`SpawnUnitSavedOutcome`) `[VERIFIED - Engine Source]`
Dynamically activates pre-placed units that were held in reserve.
- **Specific Fields**:
  - `UnitsToSpawn` (*list of strings*): `UniqueName`s of units to spawn into the game world.

```json
{
  "Type": "SpawnUnit",
  "UniqueName": "Spawn_Reinforcements",
  "UnitsToSpawn": [ "Enemy_Flanker_1", "Enemy_Flanker_2" ]
}
```

> [!CRITICAL] **Spawn Rules `[VERIFIED - Engine Source]`**
> Units defined in `aircraft`, `vehicles`, `ships`, `buildings`, etc., that are **NOT** listed in any `SpawnUnit` outcome will spawn automatically at mission start (`MissionObjectivesFactory.AddStartingUnits`).
> Units **ARE** listed in a `SpawnUnit` outcome remain inactive and unrendered until that specific outcome fires.
> Units that have already spawned are skipped (`HasSpawned`).

---

### 5. `RemoveUnit` (`RemoveUnitSavedOutcome`) `[VERIFIED - Engine Source]`
Despawns or destroys active units safely from the simulation.
- **Specific Fields**:
  - `UnitsToRemove` (*list of strings*): `UniqueName`s of units to remove.
- **Runtime Mechanics**: For AI units, calls `DisableUnit()` followed by `Object.Destroy()`. For player aircraft, triggers the ejection sequence.

```json
{
  "Type": "RemoveUnit",
  "UniqueName": "Despawn_Retreating_Convoy",
  "UnitsToRemove": [ "Truck_Convoy_1", "Truck_Convoy_2" ]
}
```

---

### 6. `RevealUnit` (`RevealUnitSavedOutcome`) `[VERIFIED - Engine Source]`
Instantly reveals target units on the radar/tracking database of the objective's faction.
- **Specific Fields**:
  - `UnitsToReveal` (*list of strings*): Target unit `UniqueName`s.
- **Runtime Mechanics**: Calls `FactionHQ.RpcUpdateTrackingInfo()` for each unit.

```json
{
  "Type": "RevealUnit",
  "UniqueName": "Reveal_Hidden_SAM",
  "UnitsToReveal": [ "Enemy_RadarSAM_1" ]
}
```

---

### 7. `EndGame` (`EndGameSavedOutcome`) `[VERIFIED - Engine Source]`
Concludes the mission scenario and transitions to the debrief screen.
- **Specific Fields**:
  - `endType` (*enum*): `"Victory"` or `"Defeat"`.
  - `endDelay` (*float*): Delay in seconds before the mission end sequence activates.

```json
{
  "Type": "EndGame",
  "UniqueName": "Victory_Sequence",
  "endType": "Victory",
  "endDelay": 3.0
}
```

---

### 8. `GiveScore` (`GiveScoreSavedOutcome`) `[VERIFIED - Engine Source]`
Modifies monetary balances, player scores, or pilot rank tier mid-mission.
- **Specific Fields**:
  - `bothFactions` (*bool*)
  - `playerFundsType` (*enum `ChangeType`*: `"Add"`, `"Subtract"`, `"Set"`)
  - `playerFunds` (*float*)
  - `factionFundsType` (*enum `ChangeType`*)
  - `factionFunds` (*float*)
  - `playerScoreType` (*enum `ChangeType`*)
  - `playerScore` (*float*)
  - `rankType` (*enum `ChangeType`*)
  - `rank` (*int*)
  - `factionScoreType` (*enum `ChangeType`*)
  - `factionScore` (*float*)

```json
{
  "Type": "GiveScore",
  "UniqueName": "Reward_Bonus_Funds",
  "bothFactions": false,
  "playerFundsType": "Add",
  "playerFunds": 500.0,
  "factionFundsType": "Add",
  "factionFunds": 1000.0,
  "playerScoreType": "Add",
  "playerScore": 250.0,
  "rankType": "Add",
  "rank": 1,
  "factionScoreType": "Add",
  "factionScore": 100.0
}
```

---

### 9. `ModifyAirbase` (`ModifyAirbaseSavedOutcome`) `[VERIFIED - Engine Source]`
Alters ownership, capture vulnerability, or functionality of an airbase.
- **Specific Fields**:
  - `airbase` (*string*): Target airbase `UniqueName`.
  - `faction` (*Override<string>*): Reassigns base to `"Boscali"`, `"Primeva"`, or `"None"`.
  - `disabled` (*Override<bool>*): Disables runway / service capabilities.
  - `capturable` (*Override<bool>*): Allows ground units to seize base.
  - `captureDefense` (*Override<float>*): Base capture defense rating.

```json
{
  "Type": "ModifyAirbase",
  "UniqueName": "Disable_Enemy_Runway",
  "airbase": "Sandrift Airbase",
  "faction": { "IsOverride": false, "Value": "" },
  "disabled": { "IsOverride": true, "Value": true },
  "capturable": { "IsOverride": false, "Value": false },
  "captureDefense": { "IsOverride": false, "Value": 0.0 }
}
```

---

### 10. `ModifyEnvironment` (`ModifyEnvironmentSavedOutcome`) `[VERIFIED - Engine Source]`
Dynamically shifts atmospheric conditions, time of day, or wind.
- **Specific Fields**:
  - `timeOfDay` (*Override<float>*)
  - `weather` (*Override<float>*)
  - `cloudAltitude` (*Override<float>*)
  - `windSpeed` (*Override<float>*)
  - `windTurbulence` (*Override<float>*)
  - `windHeading` (*Override<float>*)

```json
{
  "Type": "ModifyEnvironment",
  "UniqueName": "Trigger_Night_Storm",
  "timeOfDay": { "IsOverride": true, "Value": 22.0 },
  "weather": { "IsOverride": true, "Value": 0.8 },
  "cloudAltitude": { "IsOverride": true, "Value": 1200.0 },
  "windSpeed": { "IsOverride": true, "Value": 15.0 },
  "windTurbulence": { "IsOverride": true, "Value": 0.5 },
  "windHeading": { "IsOverride": true, "Value": 180.0 }
}
```

---

### 11. `ModifyFaction` (`ModifyFactionSavedOutcome`) `[VERIFIED - Engine Source]`
Dynamically shifts faction parameters, escalation allowances, or AI aircraft limits.
- **Specific Fields**:
  - `bothFactions` (*bool*)
  - `excessFundsThreshold` (*Override<float>*)
  - `playerJoinAllowance` (*Override<float>*)
  - `playerTaxRate` (*Override<float>*)
  - `regularIncome` (*Override<float>*)
  - `killReward` (*Override<float>*)
  - `preventDonation` (*Override<bool>*)
  - `aiAircraftLimit` (*Override<float>*)
  - `reduceAIPerFriendlyPlayer` (*Override<float>*)
  - `addAIPerEnemyPlayer` (*Override<float>*)
  - `warheadsReserve` (*Override<float>*)
  - `reserveAirframes` (*Override<float>*)
  - `extraReservesPerPlayer` (*Override<float>*)
  - `excessFundsDistributePercent` (*Override<float>*)
  - `preventJoin` (*Override<bool>*)

```json
{
  "Type": "ModifyFaction",
  "UniqueName": "Unlock_Warheads",
  "bothFactions": false,
  "warheadsReserve": { "IsOverride": true, "Value": 4.0 },
  "aiAircraftLimit": { "IsOverride": true, "Value": 10.0 }
}
```

> [!NOTE] `[NEEDS USER TESTING]`
> Does adjusting `aiAircraftLimit` mid-mission cause immediate AI wave spawning, or does it take effect only after existing sorties land/die?

---

### 12. `None` (`NoSavedOutcome`) `[VERIFIED - Engine Source]`
Empty outcome node. Performs no operation.
- **Specific Fields**: None.

```json
{
  "Type": "None",
  "UniqueName": "Null_Outcome"
}
```

---

## Unimplemented Class Warning: `RestrictionSavedOutcome` `[VERIFIED - Engine Source]`

> [!WARNING] **DO NOT USE `RestrictionSavedOutcome`**
> In `NuclearOption.SavedMission.Outcomes.RestrictionSavedOutcome`, line 19 of `Assembly-CSharp.dll`:
> ```csharp
> public override OutcomeType OutcomeTypeEnum { get { throw new NotImplementedException(); } }
> ```
> This class is an engine stub that is neither registered in `OutcomeType` enum nor handled by `SavedOutcomeJsonConverter`. Attempting to load this outcome type will crash the mission loader.
