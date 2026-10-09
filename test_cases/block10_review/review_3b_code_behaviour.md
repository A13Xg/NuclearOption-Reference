# Review 3b: game-code cross-check of runtime behaviours

Game: Nuclear Option v0.34.1, Assembly-CSharp decompiled with ilspycmd to a temp folder outside the repo. This report names classes, fields, methods and constants and paraphrases the logic. It quotes no decompiled source. Nothing in the repo was changed.

Claims were taken from rules.json, GUIDE.md and README.md, and from the evidence files (block03 IDENTITY_RESULTS, block04 BULK_RESULTS and PROBE_RESULTS, block05 PLACEMENT_RESULTS, block07 RESULTS, block08 RESULTS, block09 FINDINGS).

Verdicts: MATCH, MISMATCH, PARTIAL (true only in part, or only in the editor), NOT FOUND, CODE SILENT (the code does not decide it; physics or data does).

A recurring point: several "verified" loadout facts were observed in the **Mission Editor's view**. The editor runs a different code path from the one that spawns aircraft in play, and for three claims the two paths disagree.

---

## 1. Loadout loading

**Two code paths.**
- **Play** (and the 3D model in the editor): `Spawner.TrySpawnAircraft` calls `SavedLoadout.CreateLoadout(prefab)` and then `Spawner.SpawnAircraft`. When the aircraft initialises, `WeaponManager.InitializeWeaponManager` calls `SpawnWeapons`, which calls `LoadHardpointSet` for each station.
- **Editor panel**: `AircraftOptions.SetupWeaponOptions` calls `CheckSavedLoadoutLength`, then `WeaponSelector.Initialize` for each station, then `RebuildAircraftLoadout`, then `WeaponSelector.SetInteractable` for each station.

**How a station is resolved** (`SavedLoadout.CreateLoadout` and `SelectedMount.GetWeaponMount`):
- Stations are processed in index order, from 0 to the smaller of the entry count and the station count, minus one. Each station is resolved independently. No station looks at any other station at load.
- An empty or null Key gives null (an empty station).
- Otherwise the code searches the station's `weaponOptions` from index 1 for a mount whose `jsonKey` equals the Key exactly (case-sensitive). Index 0 is never matched, and a null entry ends the search.
- If no mount matches, the code logs "Could not find X in HardpointSet" and **falls back to `Encyclopedia.WeaponLookup[Key]`**. This is a case-sensitive dictionary of every weapon mount by jsonKey. Only if the key is missing there too does it log the "Encyclopedia" error and return null.
- After the lookup, a mount with `NotAllowed(MissionManager.AllowEventContent)` is nulled and logged "is disabled or blocked by AllowEventContent setting". `WeaponMount.IsAllowed` returns false if `disabled`, and returns the allowEventContent flag if `isEventContent`.
- The `HardpointSet.weaponOptions` tooltip states the intent: other mounts can still be loaded by customising the mission JSON.

**Length handling in play.** `CreateLoadout` makes a list of the smaller of the entry count and the station count. `WeaponManager.InitializeWeaponManager` then checks the length: if the loadout is null, or its count differs from `hardpointSets.Length`, the whole loadout is replaced by `aircraftParameters.loadouts[1]`. `Aircraft` initialisation does the same for an empty loadout.

**Length handling in the editor.** `AircraftOptions.CheckSavedLoadoutLength` changes the saved loadout itself. It removes extra entries. It pads missing entries one station at a time from `StandardLoadouts[0]`, or, when that is absent, from `weaponOptions[1]` unless the station is precluded by an earlier index.

**Exclusive stations.**
- `HardpointSet.BlockedByOtherHardpoint` returns true when any other station named in this station's `precludingHardpointSets` is filled.
- It is used only by `WeaponSelector.SetInteractable` (editor and purchase UI) and by `WeaponChecker.VetLoadout` (player purchases at an airbase).
- `SetInteractable` sets the dropdown to index 0 with notification. This fires `WeaponSelected`, which writes `""` into the **saved** loadout and calls `RebuildAircraftLoadout` again.
- The outer loop keeps checking against the loadout captured before any station was cleared. So every station that conflicted in the original file is cleared, including group members that do not exclude each other. This is why test_21 saw the whole group emptied.
- The mission spawn path has no exclusion check at all.

**Faction weapon restrictions.** `LoadHardpointSet` also strips a mount whose asset `name` is in `FactionHQ.restrictedWeapons`. This applies to mission-placed aircraft too.

| Claim (source) | Code location | Verdict | Notes / edge cases |
|---|---|---|---|
| A key not in the station's list leaves the station empty, including a key valid only on another station (rules `loadout-key-in-station-options`, GUIDE §5 bullets 1 and 6) | `SavedLoadout.SelectedMount.GetWeaponMount` | **MISMATCH** for keys that exist elsewhere; MATCH for misspelled or wrong-case keys | A real key on the wrong station falls back to the encyclopedia and loads on that station in play. The editor dropdown shows Empty because `WeaponSelector.SetValue` cannot find it in the filtered option list (it logs "Count not find ... in dropdown options"). The editor's 3D model still gets the mount. Probe C (the editor view plus a log line with no "Encyclopedia" line) is exactly what the fallback produces. |
| `""` is an empty station (GUIDE §5) | `GetWeaponMount` returns null for an empty key | MATCH | |
| A short list is filled with the stations' default loadout (rule `loadout-length-matches-stations`, GUIDE §5) | Play: `WeaponManager.InitializeWeaponManager`. Editor: `AircraftOptions.CheckSavedLoadoutLength` | **PARTIAL / MISMATCH in play** | In play the **whole** loadout becomes `loadouts[1]`, and the entries the file gave are discarded. Per-station padding happens only in the editor, from `StandardLoadouts[0]`, which may not equal `loadouts[1]`. Probe D could not tell the two apart because its two given entries equal the default. Probe I (Multirole1 with 6 entries showing stations 3 and 5 empty) is the editor view; in play the code predicts a full default loadout with those stations filled. |
| Extra entries are ignored (GUIDE §5) | `CreateLoadout` stops at the station count | MATCH | |
| Disabled mounts are always refused (rule `loadout-no-disabled-mounts`) | `WeaponMount.IsAllowed`, applied in `CreateLoadout` after resolution | MATCH | This also covers a disabled mount reached through the encyclopedia fallback. |
| Event-content mounts are refused unless allowEventContent (rule) | Same code; `MissionManager.AllowEventContent` is `missionSettings.allowEventContent == true` | MATCH | |
| Two conflicting exclusive stations empty the whole group (rule `loadout-exclusive-stations`, level error; GUIDE §5 says "checked in the editor, not in play") | Editor: `WeaponSelector.SetInteractable` and `AircraftOptions.RebuildAircraftLoadout`. Play: `CreateLoadout`, `SpawnWeapons`, `LoadHardpointSet` | **PARTIAL** (editor MATCH; play predicts the opposite) | In play both conflicting mounts are spawned and nothing is emptied. In the editor, opening the aircraft panel **rewrites the file's loadout** to `""` for the group, and that change persists if the user saves. |
| Order of station processing | `CreateLoadout` loop | MATCH (index order, each station independent) | |

Proposed falsifiable tests. Use the player aircraft so the HUD weapon list and the external view show what is carried; launch the mission without opening that aircraft in the editor.
- **T1, wrong-station key:** Fighter1 with `AAM1_internalx3` on station 2 (Wing Pylons). Prediction: missiles hang on the wing pylons and the HUD shows the extra AAM station. Player.log shows only the HardpointSet line.
- **T2, short list:** Fighter1 with `Selected = [{"Key":""},{"Key":""}]`. Prediction in play: the full default loadout, so the cannon and AAM-29 x2 are present. The editor shows the cannon and bays Empty.
- **T3, exclusive conflict:** player Darkreach or CAS1 with two mutually exclusive stations filled. Prediction: both mounts are carried in play. Then open the aircraft in the editor and save: the file's keys for that group become `""`.

---

## 2. Spawn placement

**Loader.** Every `Spawner.Spawn*` method sets the transform (and, for a vehicle, `MovePosition` on its rigidbody) to `globalPosition.ToLocalPosition()` exactly. No heightmap or raycast adjustment is made for any category. Everything after that is physics plus the per-type checks below.

| Claim | Code | Verdict | Notes / edge cases |
|---|---|---|---|
| Buildings and scenery appear at exactly the given y (GUIDE §4, test_19) | `Spawner.SpawnBuilding` and `SpawnScenery` set the position; `Building.CheckUnderground` only computes `radarAlt` (negative when buried) | MATCH | |
| A vehicle 3 m or more below the heightmap falls through (rule `vehicles-not-buried`) | No loader logic. The wheel probe in `GroundVehicleJob_Math1.UpdateRayCommands` casts down from the vehicle's position for 3 times its suspension travel, so a vehicle below the terrain surface finds no ground | CODE SILENT (physics) | Consistent with the tests. The threshold is physical, not coded. |
| A vehicle over water is "removed within the first second, with no destroyed message" (rule `vehicles-not-over-water`) | `GroundVehicleJob_Math1.Inputs` sets `underwater` once the global y is below -2 m. `GroundVehicle.ApplyJobFields` then sets the unit **disabled** without calling `ReportKilled`, and `WreckAndRemove` cleans it up later | **PARTIAL** | The trigger is the vehicle's own altitude below -2 m (global), not the heightmap. The vehicle is **disabled (destroyed)**, which explains the missing kill message. It still counts as destroyed for a `DestroyUnits` objective (that check accepts disabled). The check runs whether or not the vehicle is mobile. |
| Drops of 28-163 m were survived (GUIDE §6) | `GroundVehicle.CheckAirdrop`: 0.5 s after start, if no static collider lies within 10 m below the **start** position and the prefab has a `parachuteSystem`, a cargo parachute is attached | PARTIAL (a likely mechanism) | Whether a vehicle survives a drop may depend on whether its prefab has a parachute. Test: drop 5 vehicle types from 150 m and watch for parachutes. |
| Vehicles placed 3 m above come to rest about 2 m above (GUIDE §6) | Physics | CODE SILENT | **Missing:** a vehicle with `holdPosition` false drives toward the nearest active objective position of its faction, or toward a known ground enemy (`GroundVehicle.CheckObstacles`, which uses `MissionPosition.TryGetClosestPosition` and `TryGetNearestGroundEnemy`). Final positions in placement tests can drift for this reason. |
| Ships: destroyer on land destroyed; survival depends on ship and coast; ships settle at the waterline (rules `destroyer-in-water`, `ships-clear-of-land`) | `Ship.CheckShipBuoyancy`, first run after 2 s and then every 2 s. It disables the ship and calls `ReportKilled` if the ship's y is below sea level by more than `definition.spawnOffset.y`, or if its up vector has a vertical component under 0.7 (rolled or pitched more than about 46 degrees), or if its forward vector has a vertical component over 0.25 (bow up more than about 14.5 degrees). Critical-part damage (`Ship_OnCriticalPartDamage`) also kills it | MATCH (mechanism found) | There is **no water-depth or land check**. A ship on land dies only if it tilts, sinks below its offset, or is damaged by impact. That fits "a patrol boat survived on land on one coast". **Missing:** a ship whose file `rotation` pitches it more than about 14.5 degrees, or rolls it more than about 46 degrees, is predicted destroyed about 2 s after start in open water. A ship placed far below its waterline may also be killed at the first check. Tests: a PatrolBoat1 in deep water with 20 degrees of pitch, and another at y = -30. |
| Containers: below the terrain they are buried; 8 m above they sat on the ground (GUIDE §6) | `Container`: at spawn it has gravity and is not kinematic (the `kinematic` sync variable starts false). `FixedUpdate` makes it kinematic, frozen in place, after 5 s stationary when it is not resting on a rigidbody. It is buoyant when below sea level (flotation devices inflate). `InitializeUnit` attaches a parachute if it starts 10 m or more above static geometry and the prefab has a parachute | MATCH | **Missing:** containers float at sea, and high placements may parachute down. |
| A container entry of the wrong kind aborted the mission start (block03; rule `unit-type-in-registry`) | `Spawner.SpawnContainer` takes the `Container` component without a null check, which gives a NullReferenceException. `SpawnUnitOutcome.Complete` has no try/catch | MATCH, and wider than stated | The same failure follows for **any** category mismatch: an aircraft key in vehicles, a vehicle key in ships, a scenery key in buildings, and so on. `SpawnVehicle`, `SpawnShip`, `SpawnBuilding` and `SpawnScenery` all take their component unchecked. Spawn order (`SpawnUnitOutcome.TypeOrder`, scenery sorts first): scenery, buildings, containers, pilots, ships, vehicles, missiles, aircraft. Everything after the faulty entry is lost, including the queueing of player aircraft. That fits "the player aircraft did not spawn" in the first test_11 run. Test: `MBT1` placed in `ships` should abort the start with a NullReferenceException in `Spawner.SpawnShip`, while scenery and buildings still appear. |
| An unknown type key is skipped; a display name (Spearhead) did not spawn | `Spawner.TrySpawnSavedUnitInternal` logs "not found in Encyclopedia" and fails without throwing | MATCH | |
| UFO, RadarContainer1 and SAMTurret1 never spawn without the flag (rule `aircraft-event-content`, GUIDE) | `UnitDefinition.IsAllowed`, checked for **every** category in `TrySpawnSavedUnitInternal` | MATCH | It also applies to buildings, ships, scenery and containers flagged disabled or event content. |
| Aircraft spawn in the air with startingSpeed along their heading (GUIDE §4) | `Spawner.TrySpawnAircraft` sets velocity to `startingSpeed` along the rotated forward vector; `Aircraft.OnStartServer` applies it | MATCH | Also, `Mission.AfterLoadInner` replaces an all-zero rotation (0,0,0,0) with identity. |

---

## 3. Mission settings

| Claim | Code | Verdict | Notes |
|---|---|---|---|
| Reversed nuclear thresholds are kept as written (rule `nuclear-thresholds-ordered`, test_18b) | `MissionManager.StartMission` copies both values unchanged. `AllowTactical` and `AllowStrategic` compare `currentEscalation` against each value independently | MATCH | **Missing effect:** every nuclear check for loadouts (`WeaponChecker.MountAllowedNuclear`, `Loadout.AllowedByHQ`, `WeaponManager` AI rearm) requires `AllowTactical` **and then** `AllowStrategic` for strategic mounts. So with reversed values, strategic weapons unlock at the tactical threshold, the larger of the two. Only the warning text in `AircraftSelectionMenu` uses the strategic check alone. |
| Both factions unjoinable: the mission loads, and the player still gets the assigned aircraft (GUIDE §1, test_18a) | `Player.ValidateFactionChange` refuses a faction with `preventJoin` and logs "Faction has Prevent Join". `Aircraft.OnStartServer` calls `Player.SetFaction(NetworkHQ)` for the player's mission aircraft | MATCH, and incomplete | The log line comes from the **mission aircraft trying to set the player's faction**, and that is refused. The player flies a Boscali aircraft but **has no faction** (HQ stays null). Predicted effects: a `ReachWaypoints` objective for that faction never completes (it reads `FactionHQ.GetPlayers`); no purchases or respawn at airbases. Test: 18a plus a Boscali ReachWaypoints objective with completeOnEnterRange; prediction: it never completes. |
| Time and weather values outside the editor's ranges are accepted (GUIDE §1) | `LevelInfo.LoadEnvironment` | PARTIAL | `timeFactor` is a code, not a multiplier: -2 gives 0x, -1 gives 0.5x, 0 gives 1x, 1 gives 10x, 2 gives 30x, 3 gives 60x, and **any other value, including fractions, gives 1x**. The other fields are passed through unclamped (their in-game effect was not traced). |

---

## 4. Factions

| Claim | Code | Verdict | Notes |
|---|---|---|---|
| The factions array holds Boscali and Primeva, one each (rule `factions-boscali-and-primeva`, warning) | `FactionHQ.OnMissionLoad` calls `Mission.GetFactionFromHq`, which calls `EnsureFactionExists`. `TryGetFaction` takes the first match by exact name | PARTIAL | A missing entry is **created with defaults**: preventJoin false, AIAircraftLimit 6, and so on. A duplicate entry is ignored (the first one wins). An unknown or misspelled name is ignored. Faction names are case-sensitive (`FactionRegistry.FactionFromName`). A unit with an unknown faction is neutral. |
| Supply UnitType must be in the supply list (rule `faction-supply-types-known`, warning) | `FactionHQ.OnMissionLoad` passes `Encyclopedia.Lookup` hits to `ModifyUnitSupply` | **MISMATCH in severity** | An unknown key is ignored silently. A key that **exists but is not an aircraft or vehicle** (ship, building, scenery, container, missile) makes `ModifyUnitSupply` **throw an ArgumentException** inside the mission-load event. The predicted result is a failed load. Test: a supply entry `{"UnitType":"Destroyer1","Count":1}`. |
| Restricted aircraft keys are aircraft keys (rule) | `RestrictionsTab` writes `jsonKey`; `AircraftSelectionMenu` filters by `jsonKey` | MATCH | **Missing:** aircraft restrictions only filter the **purchase menu**; mission-placed aircraft are unaffected. Weapon restrictions use the mount's **asset `name`, not its jsonKey**, and they strip mounts from mission-placed aircraft too (`WeaponManager.LoadHardpointSet`). |

---

## 5. Airbases and the AI ejection chain

**Airbase matching** (`Mission.SetupAirbase`, `Airbase.LinkSavedAirbase` and `AfterLink`):
- Each `airbases` entry is looked up by `UniqueName` in `FactionRegistry.airbaseLookup`. Built-in airbases register under their map name, which is the "Found ... in scene" log line.
- On a match, the entry replaces the airbase's settings. For a non-attached airbase, the faction comes from `FindHQ` and is applied with `CaptureFaction`. `Disabled` and `Capturable` are applied; `CaptureDefense` is read from the entry.
- For built-in airbases, `CaptureRange` is **overwritten** with the map's own value. `Center`, `runways`, `ServicePoints`, `VerticalLandingPoints` and `roads` are **ignored**; only custom airbases use them, in `SetupCustomAirbase`.
- An entry that does not match: with `IsOverride` true it gives a LoadErrors warning shown to the user ("not found in scene but is Override but not Attached"), unless the name is an attached airbase still waiting for its ship. With `IsOverride` false the game **spawns a custom airbase** from the entry's own centre, runways and points.
- For a matched native airbase, `IsOverride` makes no difference.
- **Ships** (`Spawner.SpawnShip` calls `Airbase.SetupAttachedAirbase`): the ship's airbase is named "<UNIT_AIRBASE>++" plus the ship's UniqueName, takes the ship's faction, and is added to that faction (`Airbase.OnStartServer` calls `AddAirbase`). It is lost when the ship is disabled (`Airbase_OnUnitDisabled` calls `CaptureFaction(null)`).

| Claim | Verdict | Notes |
|---|---|---|
| The entry's faction is applied by matching UniqueName (rule `airbase-names-known`, block08) | MATCH | The rule is stricter than the game, which accepts unknown names as custom airbases when IsOverride is false. Suggest: unknown name with IsOverride true is a warning (the user sees a load error); unknown name with IsOverride false needs runways or the airbase is useless. |
| `IsOverride: true` is needed for a native airbase (GUIDE §4) | PARTIAL | The flag is irrelevant when the name matches; test 24b with the minimal entry fits this. |
| Ships count as airbases | MATCH | |
| **Missing** | — | `Disabled: true` on an entry makes `Airbase.IsSuitable` false, so AI aircraft find no runway and eject. |

**AI ejection chain, re-verified end to end.**

1. **Start.** `Pilot.SetStartingAiState` runs only on the server, with no player. If `NetworkHQ` is null, the pilot goes to `parkedState` and never flies. Otherwise the 1, 2, 5 and 10 s slow updates start, each with its first call after one interval. The pilot enters `AIPilotCombatModes` when the radar altitude is above `spawnOffset.y + 1`, otherwise `AIPilotTaxiState`. Helicopters and tiltwings use the `AIHelo*` states.
2. **No-target timer.** In `AIPilotCombatModes.NoTarget`, each 1 s tick adds 1 to `timeWithoutTarget`.
   - With low fuel and a known airbase, the pilot switches to landing.
   - If a target and weapon are known, the counter resets.
   - **If the counter is above 15 and there are no missile alerts, the pilot switches to `AIPilotLandingState`.**
   - Then, if `pilot.flightInfo.EnemyContact` is false, `targetSearchResults.outOfAmmo` is false and `MissionPosition.TryGetClosestPosition` finds a position, the destination becomes that position and the counter resets to 0. Otherwise the destination is the nearest airbase.
   - So an AI aircraft with **no** target and no objective goes to the landing state after about 16 s **even when it has an airbase**. That is why AI aircraft without orders always fly home and land.
3. **Landing state.** `AIPilotLandingState.EnterState` calls `LandingState_SearchAirbase`, and so does each 10 s tick while joining the pattern. It builds a `RunwayQuery` and calls `FactionHQ.GetNearestAirbase`, then `Airbase.RequestLanding`. With no runway it calls `StartEjectionSequence` and clears the state. Because the search repeats every 10 s, **losing the airbase while still in the pattern** (captured, disabled, or the ship sunk) also ejects the pilot.
4. **Ejection result.** In `Aircraft.EjectionSequence`, once the pilots are out: if the speed is under 2, a friendly airbase is near (`AnyNearAirbase`) and the aircraft is above sea level, it is marked Abandoned and sent to `ReturnToInventory`. That disables it, adds the airframe to the faction's supply (`AddSupplyUnit`), returns its weapons, and removes it after 2 s; this is the "stopped and removed" pattern. Otherwise it is disabled (`DisableUnit`), which is the "destroyed" message. Landed aircraft reach this point through `AIPilotTaxiState.Disembark`.
5. **Objective position.** `MissionPosition.TryGetClosestPosition` takes the nearest active objective of the unit's own `FactionHQ` that implements `IObjectiveWithPosition`. MATCH with FINDINGS.
6. **ReachWaypoints completion.** `ReachWaypointsObjective.CheckComplete` counts only `FactionHQ.GetPlayers` aircraft inside the range, and moving away from the point unless `completeOnEnterRange` is set. MATCH: player only, and only players who actually belong to the faction (see §3).
7. **Out of ammo.** `CombatAI.ChooseHQTarget` sets `outOfAmmo` when the aircraft has no stations, or when **any** station has Ammo of 0 or less, or when an energy weapon is below 0.6 charge. It runs from the 5 s interval. MATCH.

Verdict on the chain: **MATCH.** Two qualifications to add to rule `ai-aircraft-need-friendly-airbase` and GUIDE §4:
- **`EnemyContact` is set to true on the first assigned target and never reset** (fixed-wing: `AIPilotCombatModes.AssessHQTargets`; helicopters: the `AIHelo*` states). From then on objective positions no longer reset the counter. An AI aircraft that has once had a target lands or ejects about 16 s after it last has one, even while the objective is active.
- **Emptying any one station** (for example, firing all its missiles) also turns off the objective's protection.
- Test: Boscali AI Fighter1s with an active ReachWaypoints objective, plus one unarmed Primeva truck in range. Prediction: they attack it and, once it is destroyed (or after they fire off one station), eject about 16-20 s later even though the objective is still active.

**Every other path that ejects or removes an AI aircraft** (for mission authors):
- `AIPilotCombatModes.EjectionCheck`, every 5 s: cockpit below sea level; speed under 1 with radar altitude under 1; above 40 m with velocity pointing backwards, or more than 12 % of parts detached.
- `AIPilotLandingState.EjectionCheck`, every 5 s: below sea level; stopped (speed under 1, radar altitude under 5) while joining the pattern, turning to final or aborting; the same backwards or detached test above 40 m. `TouchedDown`: on the ground for more than 10 s and stopped.
- `AIPilotTaxiState`: disembarks when it has taken damage, when the cockpit roll exceeds the 0.05 sine test (about 3 degrees, for example a ground start on a slope), when stuck (more than 30 s at low speed or more than 60 s turning), or when there is no service point or taxi exit. A ground-start AI with no friendly airbase in radius waits on the brakes indefinitely ("continuing to search for airbase").
- `AIPilotTakeoffState`: ejects on any damage, when stuck for more than 12 s, when there is no airbase, or when the airbase changes owner.
- `AIPilotShortLandingState`: no airbase; below sea level; cockpit detached; stationary on the ground.
- Helicopters:
  - `AIHeloCombatState.NoTarget` goes to the landing state only if an airbase lies within 3 km and the counter is above 15.
  - `AIHeloCombatState.EjectionCheck` ejects if below sea level, stopped under 5 m, or above 40 m with more than 12 % detached **or rotor RPM under 30 % of maximum**.
  - `AIHeloLandingState` ejects immediately if there is no airbase, on touchdown after 2 checks, when stuck for more than 20 checks, or when RPM is under 10 %.
  - Aircraft with cargo switch to `AIHeloTransportState`, which ejects when stopped on the ground with no airbase or more than 200 m from the touchdown point, and lands after about 45 s with no mission.
  - **Candidate cause of UtilityHelo1 ejecting at about 25 s:** the rotor-RPM test at a 150-250 m/s start, or the cargo transport path. Test: UtilityHelo1 at 60 and at 200 m/s, with and without a cargo or troop loadout.
- `Pilot.ApplyDamage`: pilot killed. `Pilot_OnAeroInputsApplied`: pilot more than 10 m under water.
- `RemoveUnitOutcome`: aircraft with a player get `StartEjectionSequence`; anything else gets `DisableUnit` and is destroyed after 2 s. Only units with `HasSpawned` are affected.
- `Player.SetAircraft`: a player taking a new aircraft ejects from the old one.
- **Missing, counts as destroyed:** `DestroyUnitObjective.CheckComplete` treats **disabled** as destroyed. An enemy AI that lands and is returned, ejects for lack of an airbase, or is removed by RemoveUnit completes a DestroyUnits objective. A unit that never spawned (unknown type) never completes it.
- **Missing, re-spawns:** each returned AI airframe adds 1 to the faction's supply. `FactionHQ.DeployAIAircraft` runs every 5 s and launches AI from owned airbases with hangars while the active AI count (which includes mission-placed AI) is below `AIAircraftLimit` (default 6, adjusted per player) and the supply exceeds `reserveAirframes` plus the per-player extra. Prediction for the test_24 setup: after landings at Maris, new AI sorties of the landed types take off, if Maris has hangars that can spawn them.

---

## 6. Unit names

| Claim | Code | Verdict | Notes |
|---|---|---|---|
| UniqueName values should not repeat (rule `unique-names`, warning) | `Spawner.AfterSpawn` calls `UnitRegistry.RegisterCustomID` | MATCH as a warning, but there are harder failures | On a duplicate, both units spawn. The second is **not registered**, and an error "2 different units had the same name" is logged. Every objective or outcome that names the unit acts on the **first** unit spawned, in TypeOrder. |
| Duplicate ship names | `Airbase.OnStartServer` calls `FactionRegistry.RegisterAirbase`, which uses `Dictionary.Add` | **Missing (predicted High)** | Two ships with airbases, such as carriers, destroyers or frigates, that share a UniqueName, **or two such ships with empty names**, register the same airbase key. That throws a duplicate-key exception during spawn, and the remaining spawns are predicted to abort as with the container NullReferenceException (not confirmed: Mirage's listener handling is not decompiled). Test: two Destroyer1 named "D". |
| A name equal to a map unit's name | `Mission.OnSceneLoaded` | **Missing** | A mission unit whose UniqueName matches a built-in map unit (map units are "<MAP_UNIT>++..." names) is linked as an **Override** of that map unit and is not spawned. |
| A unit with no name | `Spawner.AfterSpawn` | **Missing** | A unit with empty UniqueName spawns but cannot be referenced. An explicit JSON `null` is predicted to throw in `OnSceneLoaded` when the name is looked up. |

---

## 7. Coordinates and map bounds

| Claim | Code | Verdict | Notes |
|---|---|---|---|
| y is metres above sea level; (0,0) is the map centre (GUIDE §3) | `Datum.SeaLevel` is global (0,0,0). `Datum.LocalSeaY` is the floating origin's y. `MapSettings` and `BlastManager` map world coordinates as x plus half of MapSize | MATCH | The grid letters and offsets come from `MapSettings.GridSizeX/Y` and `OffsetX/Y` (`GridLabels.SetupGrid`) and are prefab data, so the code is silent on the numbers. |
| Units outside the grid (rule `units-inside-map-grid`, warning) | No removal path found. `BattlefieldGrid.TryGetGridXY` clamps positions into the edge cells using `MapSize.x` for **both** axes | MATCH (warning) | On the non-square Ignus map, z positions are clamped against the x size. |
| `MapKey` None loads Heartland | `MapLoader.Load` and `TryGetMapName` switch to `DefaultMap` | MATCH | Which map is the default is data; the game run showed Heartland. An unknown GameWorldPrefab path fails to load. |

---

## 8. Pilots and player aircraft

- **playerControlled.** `Spawner.TrySpawnSavedUnitInternal` puts every playerControlled aircraft in a queue, `pendingPlayerControlled`, sorted by `playerControlledPriority` with the highest first, instead of spawning it. `NetworkManagerNuclearOption.ServerMissionStartPlayer` gives **one** queued aircraft to each player who joins without an aircraft. **Missing:** extra playerControlled aircraft beyond the number of players never spawn, not even as AI.
- A playerControlled aircraft whose faction is missing or unknown: `SpawnAircraft` drops the player when HQ is null, and the aircraft goes to `parkedState`. The editor warns about this (`AircraftOptions.playerControlledWarning`).
- GUIDE §4, "no player aircraft gave the player no aircraft and no airfield": consistent with the code.
- **"Player" in objectives** means a `Player` object whose HQ is the objective's faction (`FactionHQ.GetPlayers`). See the preventJoin interaction in §3.
- **Mission-placed aircraft loadouts skip** the nuclear threshold, rank and warhead checks and the purchase vetting (`WeaponChecker.VetLoadout` is used only for purchases). A mission aircraft can carry a nuclear mount from t = 0. Its warheads are deducted from the nearest friendly airbase if the faction has one (`WeaponManager.SpawnWeapons`).

---

## 9. Contradictions and missing behaviours, ranked

### High
1. **Wrong-station keys load in play.** Rules `loadout-key-in-station-options` and GUIDE §5 bullets 1 and 6 say the station is left empty.
   - Code: `SavedLoadout.SelectedMount.GetWeaponMount` falls back to the encyclopedia.
   - Fix: split the rule. Unknown or wrong-case keys stay an error ("station left empty", MATCH). A known key on the wrong station becomes a warning: "the editor shows Empty and the log warns; the game code loads the mount on that station anyway (untested in play)". Run T1.
2. **A short Selected list does not fill per station in play.** Rule `loadout-length-matches-stations` and GUIDE §5 bullet 2.
   - Code: `WeaponManager.InitializeWeaponManager` replaces the whole loadout with `loadouts[1]` when the count differs from the station count. Per-station padding happens only in the editor (`AircraftOptions.CheckSavedLoadoutLength`, from `StandardLoadouts[0]`), and opening the aircraft in the editor writes the padding into the file.
   - Fix: say that in play a short list discards the given entries and loads the aircraft's default loadout, and raise the rule to error (the specified entries are ignored). Run T2.
3. **Category mismatch in any unit array aborts the mission start**, not only for containers. GUIDE §4 and rule `unit-type-in-registry`.
   - Code: `Spawner.SpawnVehicle`, `SpawnShip`, `SpawnBuilding`, `SpawnScenery` and `SpawnContainer` take their component without a null check, and `SpawnUnitOutcome.Complete` has no catch.
   - Fix: state it for all categories and give the spawn order (scenery, buildings, containers, pilots, ships, vehicles, missiles, aircraft).

### Medium
4. **Exclusive-station emptying is an editor rewrite.** Rule `loadout-exclusive-stations` is error-level, with the "game empties" wording.
   - In play, both conflicting mounts load. The editor clears the group in the file when the aircraft panel is opened, through a stale-snapshot cascade in `WeaponSelector.SetInteractable` and `AircraftOptions.RebuildAircraftLoadout`.
   - Fix: make it a warning ("the Mission Editor clears this group when the aircraft is opened; in play the game code loads both"), and run T3.
5. **The objective keeps AI flying only until first contact or an empty station.** Rule `ai-aircraft-need-friendly-airbase` and GUIDE §4.
   - Code: `flightInfo.EnemyContact` is never reset, and `outOfAmmo` is set when any station is empty.
   - Fix: add both conditions, and run the truck test in §5.
6. **A supply UnitType that is a non-aircraft, non-vehicle unit key throws at mission load.** Rule `faction-supply-types-known` is only a warning.
   - Code: `FactionHQ.ModifyUnitSupply` throws an ArgumentException.
   - Fix: make "a known key outside aircraft and vehicles" an error; an unknown key is silently ignored and stays a warning.
7. **Airbase entry semantics.** Rule `airbase-names-known` and GUIDE §1 and §4.
   - The faction, Disabled, Capturable and CaptureDefense are applied. CaptureRange is overwritten for built-in airbases. Runways and points are ignored for built-in airbases.
   - With IsOverride false, an unknown name spawns a custom airbase. With IsOverride true, an unknown name raises a load warning.
   - `Disabled: true` makes AI eject.
   - Fix: document all of this, and warn on `Disabled: true` for an AI faction's only airbase.
8. **preventJoin on the faction of the mission's player aircraft leaves the player factionless.** GUIDE §1 and test_18a.
   - Code: `Aircraft.OnStartServer` calls `Player.SetFaction`, which `ValidateFactionChange` refuses.
   - Fix: say that the player is not a member of that faction, so player-completed objectives of that faction cannot complete, and run the 18a+ReachWaypoints test.
9. **Duplicate names among airbase-carrying ships, or several such ships with empty names**, are predicted to throw at spawn (`FactionRegistry.RegisterAirbase`), and names matching map units turn the unit into an override.
   - Fix: raise `unique-names` to error for ships and forbid the "<MAP_UNIT>++" and "<UNIT_AIRBASE>++" prefixes.

### Low
10. **Vehicles over water are disabled, not merely removed.** Rule `vehicles-not-over-water` (code: global y below -2 m, `GroundVehicleJob_Math1.Inputs`). They count as destroyed for DestroyUnits. Fix: reword.
11. **Ship rotation.** Pitch over about 14.5 degrees or roll over about 46 degrees is predicted to destroy a ship in open water (`Ship.CheckShipBuoyancy`). Fix: add a rule that ship rotation should be yaw-only.
12. **Capture fields.** The schema requires CaptureStrength and CaptureDefense on ships, containers and aircraft, but `Unit.CaptureStrength` falls back to the definition's value when they are absent. Fix: mark them optional, or label the requirement as the editor's shape.
13. **timeFactor values off the six stops give 1x** (`LevelInfo.LoadEnvironment`). Fix: add an enum note to the schema.
14. **Reversed thresholds.** Strategic weapons effectively unlock at the larger of the two thresholds. Fix: add a note to rule `nuclear-thresholds-ordered`.
15. **Restrictions.** Faction weapon restrictions use asset names and strip mission-aircraft mounts. Aircraft restrictions affect only the purchase menu. Mission aircraft skip the nuclear and escalation gating.
16. **Extra player aircraft.** Additional playerControlled aircraft never spawn. A playerControlled or AI aircraft with no or an unknown faction goes to the parked state. Faction names are case-sensitive.
17. **Vehicle movement and parachutes.** Vehicles without holdPosition drive toward objectives or known enemies. Vehicles and containers placed 10 m or more above static geometry may parachute (`GroundVehicle.CheckAirdrop`, `Container.InitializeUnit`). Both can confound placement tests.
18. **Landed AI become supply.** A landed AI aircraft is returned to inventory, and the faction may re-launch it as an automatic AI sortie (`FactionHQ.DeployAIAircraft`, limit `AIAircraftLimit`).

### Matches (no change needed)
- Empty key `""` gives an empty station; a wrong-case or misspelled key gives an empty station; extra entries are ignored; disabled and event-content mounts are refused; event and disabled unit types are refused in every category.
- Buildings and scenery use the exact y; no unit is snapped to the terrain.
- A destroyer on land dies, through the tilt or sink check or damage; ships settle at their waterline.
- Airbase matching by UniqueName; the faction applied; ships count as airbases.
- The NoTarget-to-landing-to-search-to-eject chain with its 15 s threshold; objective positions from active own-faction `IObjectiveWithPosition` objectives started by StartObjective; ReachWaypoints completed by players only; the 5 s ammo assessment.
- Reversed thresholds and both-unjoinable factions are accepted.
- The coordinate origin and sea level.
- A wrong container type aborts the start.
