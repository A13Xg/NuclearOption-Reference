# Review 3a: data model vs game code (Nuclear Option v0.34.1, decompiled)

Scope: schema/*.json, schema/editor-ranges.json, registries/*.json, world/maps.json, world/coordinates.json, GUIDE.md (and rules.json where the loader makes a rule's level or wording wrong).
Method: read the decompiled Assembly-CSharp (namespaces NuclearOption.SavedMission, .Objectives, .Outcomes, .ConvertVersions, .SceneLoading, MissionEditorScripts, plus Spawner, Encyclopedia, FactionHQ, FactionRegistry, WeaponManager, HardpointSet, LevelInfo, UnitStorage). Registry keys were checked independently by searching the raw game asset files for each key as a length-prefixed serialized string (not via tools/extract_game_data.py). Code is paraphrased only; no source is reproduced.

Verdict legend: MATCH, MISMATCH (High/Medium/Low), NOT FOUND IN CODE, CODE SILENT (value lives in prefab/asset data, not code).

---

## (a) Serializer, casing, unknown/missing keys, nulls, enums

| Item | Code finding | Verdict |
|---|---|---|
| Serializer | `MissionSaveLoad.TryReadJson` first reads only `JsonVersion` with Unity `JsonUtility` (struct `MissionVersion`). If it is below 6 the file goes through the legacy converter (`MissionVersionUpgrade.FromV5` -> `MissionVersionUpgradeInner` + `MissionConverter_V5_to_V6`); otherwise the whole file is read with Newtonsoft (`NewtonsoftHelper.FromJson<Mission>`). The editor writes with Newtonsoft too (`NewtonsoftHelper.ToJson`). | - |
| Settings | `NewtonsoftHelper.Default`: NullValueHandling.Ignore; TypeNameHandling.Auto with a binder that only admits `NuclearOption.SavedMission.*` subclasses of SavedObjective/SavedOutcome; StringEnumConverter; custom converters for SavedObjective/SavedOutcome; `FieldsOnlyContractResolver` (public fields plus private fields marked SerializeField; all properties dropped; base-class fields ordered first). MissingMemberHandling is not set (Newtonsoft default: Ignore). | - |
| JSON names | Field names are written exactly as declared (no naming policy), so casing is mixed: `JsonVersion`, `MapKey`, `missionSettings`, `Tags`, `AIAircraftLimit`, `UniqueName` (SavedUnit's private field `private_uniqueName` carries a JsonProperty("UniqueName")), `CaptureStrength`/`CaptureDefense`, `IsOverride`/`Value`, `Position`/`Rotation`, objective base fields PascalCase (`UniqueName`, `Faction`, `DisplayName`, `Hidden`, `Outcomes`) with camelCase subclass fields. The schema reproduces every name with the right casing. | MATCH |
| Unknown keys | Silently ignored (Newtonsoft default). A misspelled key therefore loads as the field default with no log line. The schema's `additionalProperties:false` is stricter than the game, which is the right choice for catching typos. Note: Newtonsoft falls back to a case-insensitive property match, so a wrong-case key (e.g. `uniqueName`) is NOT dropped; it binds. | MATCH (schema stricter) |
| Missing keys | Every field has an initializer or a C# default; nothing is required by the deserializer except `Type` on objectives and outcomes (the converters throw "Missing required 'Type' field"). The schema's long `required` lists are stricter than the game. | MATCH (stricter); see M-items where "required" can reject genuine editor files |
| null values | Ignored on read (the field keeps its initializer) and omitted on write. So the editor omits `savedLoadout`, `waypoints`, `restrictions`, `inventory`, `factoryOptions` when they are null. | CODE: informs M6 |
| Enums | Written as names (StringEnumConverter). On read, Newtonsoft's StringEnumConverter also accepts integers and matches names case-insensitively as a fallback (library behaviour, not visible in game code). An unknown enum name throws JsonSerializationException and the whole mission fails to load. | MATCH (schema uses names) |
| Rotation default | After load (`Mission.AfterLoadInner`) every saved unit whose rotation equals the all-zero quaternion gets identity. So `rotation` is effectively optional (schema requires it). | Low (schema stricter) |
| JSON strictness | Because `JsonUtility` parses the file first, the file must also be valid for Unity's parser (no comments, no trailing commas, no NaN). A JsonUtility parse error is returned as the load error. | Low: worth one line in GUIDE |

## (b) Types, defaults, clamps, editor ranges

### missionSettings (class `MissionSettings`)
| Field | Code type / default | Schema | Load/use clamp; editor | Verdict |
|---|---|---|---|---|
| description | string "" | string "" | - | MATCH |
| allowEventContent | bool false | bool false | gates `UnitDefinition.IsAllowed` / `WeaponMount.IsAllowed` | MATCH |
| Tags | List<MissionTag> (empty) | array, items untyped | items are {Tag, Color{r,g,b,a}, SortOrder}; quick-load adds auto tags (SP/MP, Dawn/Day/Dusk/Night from timeOfDay, PvE when any faction has preventJoin) | MATCH (items untyped, see coverage) |
| playerMode | enum PlayerMode, default SingleAndMultiplayer | enum same 3 | - | MATCH |
| allowRespawn | bool false | bool false | - | MATCH |
| playerStartingRank | int 0 | integer 0 | no clamp; raised at run time to the rankRequired of a player-controlled aircraft (`MissionSettings.SetMinimumStartingRank` from `Spawner.TrySpawnPlayerAircraft`); slider bounds CODE SILENT | MATCH; Low: mention the auto-raise |
| rankMultiplier | float 1 | number 1.0 | label shows value*100 % | MATCH |
| successfulSortieBonus | float 0.25 | number 0.25 | label *100 %; used as sortieScore multiplier | MATCH |
| nuclearEscalationThreshold / strategicEscalationThreshold | float 0 | number 0 | editor forces strategic >= tactical when a slider moves (`MissionSettingsTab.ApplySettings`) | MATCH (rule nuclear-thresholds-ordered matches) |
| minRankTacticalWarhead / minRankStrategicWarhead | int 0 | integer 0 | editor forces strategic >= tactical when moved; schema/rules have no rule for the rank pair | Low: add a warning rule like the threshold one |
| cameraStartPosition | Override<PositionRotation>, default {false, {0,0,0},(0,0,0,0)} | object | used only when IsOverride (LevelInfo) | MATCH |
| missionRoads / missionSeaLanes | RoadNetwork {roads: List<Road>} | {roads: []} | Road = {bounds, bridge, points[GlobalPosition], length} | MATCH (items untyped) |
| wrecksMaxNumber | int 0 | integer 0..300 | editor slider stores slider*10 (`(int)slider*10`) and loads value*0.1: the editor only produces multiples of 10; 0 = "No despawn" | Low MISMATCH: say "multiples of 10" in description/editor-ranges |
| wrecksDecayTime | float 0 (minutes) | number 0..30 | `Wreckage`: no decay unless > 0; delay = 1 + value*60 s | MATCH |

### environment (class `MissionEnvironment`)
| Field | Default (code) | Schema default | Use | Verdict |
|---|---|---|---|---|
| timeOfDay | 10 | 10.0 | editor slider is 0..1 times 24, so 0..24 is code-derived | MATCH |
| timeFactor | 0 | 0.0 | `LevelInfo.LoadEnvironment` recognises only exact -2, -1, 0, 1, 2, 3 (0x, 0.5x, 1x, 10x, 30x, 60x); ANY other value (0.5, 1.5, 4, -3) becomes 1x | MISMATCH Medium (see M3) |
| weatherIntensity | 0 | 0.0 | editor label index = floor(w * number of weather sets), clamped; number of sets is asset data | MATCH (stops CODE SILENT) |
| cloudAltitude | 1800 | 1800.0 | editor slider shows max(value, 500) | MATCH (500 floor consistent) |
| windSpeed | 0 | 0.0 | 0 is replaced by 0.1 internally; label is km/h ONLY when the player's unit setting is Metric, otherwise knots (`UnitConverter.SpeedReading`) | Low MISMATCH: description says "the editor shows km/h" unconditionally |
| windTurbulence | 0 | 0.0 | label *100 % | MATCH |
| windHeading | 0 | 0.0 | degrees | MATCH |
| windRandomHeading | 0 | 0.0 | arc fill 2*v/360, so 180 max is consistent | MATCH |
| moonPhase | 14 | 14.0 | game: value <= -1 means no moon (`moonPhaseNullable`); editor label says "No Moon" for any value < 0. Values in (-1, 0) show "No Moon" in the editor but render a moon in game | Low MISMATCH |

Editor range note (editor-ranges.json description "Values outside a range are accepted by the editor and kept when saved"): `EnvironmentTab.ValuesChanged` and `MissionSettingsTab.ApplySettings` copy EVERY control's slider value back into the mission whenever ANY control on that tab changes. Unity sliders clamp to their range, so an out-of-range value survives a save only if nobody touches that tab. Low MISMATCH: qualify the sentence. Actual slider min/max values are prefab data: CODE SILENT (only the 500 m cloud floor, the 0..24 time mapping and the x10 wreck factor are in code).

### factions (class `MissionFaction`)
All 21 serialized fields and all defaults match the schema exactly (factionName "", preventJoin false, preventDonation false, supplies [], startingBalance 0, playerJoinAllowance 20, playerTaxRate 0.2, regularIncome 5, excessFundsDistributePercent 0.25, killReward 1, air/surfaceSkillMultiplier 1, startingWarheads 0, reserveWarheads 0, reserveAirframes 0, extraReservesPerPlayer 1, AIAircraftLimit 6, reduceAIPerFriendlyPlayer 1, addAIPerEnemyPlayer 1, restrictions null, cameraStartPosition). MATCH.
- Applied in `FactionHQ.OnMissionLoad` by HQ name; a faction missing from `factions` is created with these defaults (`Mission.EnsureFactionExists`). An entry with an unknown factionName is simply never matched. MATCH with GUIDE ("both always present" is good practice, not a load requirement).
- supplies: unknown `UnitType` is silently skipped (Encyclopedia lookup fails, no log). MATCH with rule faction-supply-types-known (warning level is appropriate).
- excessFundsDistributePercent is clamped to 0..1 where used. MATCH with editor range.
- startingBalance, regularIncome, playerJoinAllowance use square-root sliders (slider = sqrt(stored)); stored in millions (`UnitConverter.ValueReading`). MATCH with descriptions.
- air/surfaceSkillMultiplier multiply the unit skill at spawn. MATCH.
- restrictions.aircraft compared with `AircraftDefinition.jsonKey`. MATCH.
- restrictions.weapons compared with the WeaponMount ASSET NAME (`weaponMount.name`), not `jsonKey`: see H1. MISMATCH High.

### units
| Field | Code default / handling | Schema | Verdict |
|---|---|---|---|
| SavedAircraft.fuel | 1.0; clamped 0..1 at spawn (`Spawner.SpawnAircraft`) | number, no bounds | Low: add 0..1 |
| SavedAircraft.skill | 1.0; times faction airSkillMultiplier | number | MATCH; add default |
| SavedAircraft.bravery | 0.5 | number | MATCH; add default |
| SavedAircraft.startingSpeed | 0; velocity = startingSpeed * rotation-forward | number m/s | MATCH |
| SavedAircraft.playerControlledPriority | int 0; pending player aircraft are handed out highest priority first (`Spawner.SortControlledAircraft`) | integer | MATCH; Low: describe ordering |
| SavedAircraft.livery / liveryType / liveryName | int / enum LiveryKey.KeyType {Builtin, AppData, Workshop} / string. For Workshop, liveryName is parsed as an unsigned 64-bit id (`LiveryKey` constructor uses ulong.Parse, which throws on bad text) | integer / string / string | Low MISMATCH: liveryType should be an enum |
| SavedVehicle/SavedShip.skill | 0.7; times surfaceSkillMultiplier | number | MATCH; add default |
| SavedVehicle/SavedShip.waypoints | default null; spawn only uses it when non-empty | required array | Low (stricter; see M6) |
| SavedUnit.faction | resolved with `FactionRegistry.HqFromName`; "" or unknown gives a unit with no HQ (neutral) | enum Boscali/Primeva, required | Low (stricter; neutral units are not expressible) |
| CaptureStrength / CaptureDefense | Override<float> structs, default {false, 0}; never required | required on aircraft, ships, containers | Medium (see M4) |

## (c) Enum lists

| Enum (code) | Members | Product | Verdict |
|---|---|---|---|
| PlayerMode | SingleAndMultiplayer, Singleplayer, Multiplayer | same | MATCH |
| MapKey.KeyType | None, GameWorldPrefab, BuiltinScene | None, GameWorldPrefab | MATCH (BuiltinScene is for non-game-world scenes; omission fine) |
| LiveryKey.KeyType | Builtin, AppData, Workshop | plain string | MISMATCH Low |
| ObjectiveType | None=0, DestroyUnits=1, ReachUnits=2, ReachWaypoints=3, WaitSeconds=4, CaptureAirbase=6, DialogueBox=7, CompleteOtherObjective=8, SpotUnit=9, CrashAircraft=10, SuccessfulSortie=11 (no 5) | objective.Type: plain string | MISMATCH Medium (M2) |
| OutcomeType | None, StartObjective, StopOrCompleteObjective, ShowMessage, GiveScore, SpawnUnit, RemoveUnit, RevealUnit, EndGame, ModifyAirbase, ModifyEnvironment, ModifyFaction | outcomes: untyped object | MISMATCH Medium (M2) |
| CompleteOrder | CompleteAny, CompleteAll, InOrder, CompleteSome | not in schema | NOT IN SCHEMA (defaults: CompleteAll for DestroyUnits/CaptureAirbase/CompleteOtherObjective; InOrder for ReachUnits/ReachWaypoints/SpotUnit; completeSomePercent 0.5) |
| ChangeType (GiveScore) | Add, Subtract, Set | not in schema | NOT IN SCHEMA |
| EndType (EndGame) | Victory, Defeat | not in schema | NOT IN SCHEMA |
| CompleteObjectiveOutcome.Options | Stop, Complete | not in schema | NOT IN SCHEMA |
| RestrictionOutcome.Change | Add, Remove | - | `RestrictionSavedOutcome` exists but has no OutcomeType member and its type getter throws, so it cannot be loaded from or saved to JSON. Info only. |
| Factions | data-driven (`FactionRegistry.factionLookup` from Faction assets); "Boscali" and "Primeva" both found as serialized strings in level0 and resources.assets | enum Boscali, Primeva | MATCH |
| skill / weather | floats, not enums | numbers | MATCH |

## (d) Unit type keys

- Resolution: `Spawner.TrySpawnSavedUnitInternal` looks the `type` string up in `Encyclopedia.Lookup`, a single case-sensitive dictionary keyed by `UnitDefinition.jsonKey` built from ALL definition lists (aircraft, vehicles, missiles, buildings, ships, scenery, otherUnits). Not by display name, not by asset name, not by UniqueName. MATCH with the registries (they hold jsonKey values).
- Unknown key: logged ("Unit Type ... not found in Encyclopedia") and that unit is skipped; the mission continues. GUIDE/rules treat it as an error; fine.
- Disabled or event-content definition: `UnitDefinition.IsAllowed(allowEventContent)` false -> skipped with a warning. MATCH with GUIDE (UFO, RadarContainer1, SAMTrailer... disabled vehicles).
- Wrong category: because the lookup is global, a valid key of another category passes the lookup; the category-specific spawn then fetches the wrong component (GetComponent<Container>/<Ship>/<Building>/... returns null) and throws a NullReferenceException. This is the mechanism behind GUIDE's "a game key that was not a container, placed as a container, aborted the whole mission start", and it applies to EVERY category (aircraft, vehicles, ships, buildings, scenery, containers, missiles, pilots). MATCH (GUIDE's general advice already covers it).
- Pilots use key `pilotDismounted` (definition code "PILOT" in otherUnits); no registry lists pilot or missile keys. Low coverage gap.
- Registry key existence (independent raw-asset string search, all keys, not just 15):

| Registry | Keys | Found as length-prefixed strings in game assets |
|---|---|---|
| aircraft | 14 | 14 (resources.assets) |
| vehicles | 44 | 44 |
| ships | 8 | 8 |
| buildings | 22 | 22 |
| scenery | 38 | 38 |
| containers | 8 | 8 |
| supply-unit-types | 58 | 58 |
| weapon-mounts | 196 | 196 |
| aircraft-hardpoints (aircraft keys / option keys) | 14 / 196 | 14 / 196 |
| airbases (Terrain1) | 8 | 8 (sharedassets1.assets) |
| maps: Terrain1, Terrain_naval, Heartland, Ignus Archipelago | 4 | 4 |

  Existence only; category membership and station order are asset data (CODE SILENT). `HardpointSet.precludingHardpointSets` is the code field behind registry `excludes`; `WeaponMount.disabled`/`isEventContent` and `UnitDefinition.disabled`/`isEventContent` are the code fields behind the registry flags. MATCH.
- airbases registry has no Terrain_naval list (validator treats it as "cannot tell"). Low gap.

## (e) Loader behaviour the schema/guide miss

1. JsonVersion: values >= 6 (7, 99) load as v6 with no check; `MissionVersionUpgrade.Upgrade` is empty. Values < 6, and a MISSING JsonVersion (JsonUtility default 0), are sent through the legacy v0->v5->v6 converter, which would silently mis-read a v6-shaped file. Schema `const 6` is correct; add one sentence explaining why it must be present. Low.
2. MapKey: Type None (or a missing MapKey, which defaults to None) loads `MapLoader.DefaultMap` and ignores Path entirely; GameWorldPrefab with a Path not in `MapLoader.Maps` returns InvalidKey (map load fails). Schema/maps.json MATCH (asset default = Heartland was verified by test; the default itself is CODE SILENT).
3. Unique names (H4): `MissionObjectivesFactory.Load` builds dictionaries with Add (throws on duplicates) of: all saved unit UniqueNames across all 8 unit lists PLUS built-in map units; airbase UniqueNames; objective UniqueNames; outcome UniqueNames. These Adds are outside any try/catch, so any duplicate aborts mission load. Empty UniqueNames are skipped. A unit whose UniqueName equals a built-in map unit's becomes an override of that map unit (`Mission.OnSceneLoaded`), not a new unit (map units carry a `<MAP_UNIT>++` prefix, so collisions need intent).
4. Objective -> outcome references: `Objective.LoadOutcomes` indexes the outcome dictionary directly; an unknown outcome name throws, is recorded as a load exception, and `MissionLoadException` aborts the load. Missing UNIT references inside objectives/outcomes (DestroyUnits targets, SpawnUnit lists) only add warnings.
5. "Mission Start": required by name, but `LoadErrors.AddError` writes into the Warnings list (code quirk), so a missing start objective does not abort Load; the start objective is then null and mission start dereferences it later. GUIDE says keep it: MATCH; schema/validator do not enforce it (Medium, add an error rule).
6. Airbase entries (`Mission.SetupAirbase`): name found among the scene's airbases -> linked as override regardless of IsOverride; for a built-in airbase only faction, Disabled and Capturable are applied, and CaptureRange is forced back to the map's value (`Airbase.LinkSavedAirbase`/`AfterLink`). Name NOT found: IsOverride true -> warning only ("not found in scene but is Override"); IsOverride false/absent -> the game SPAWNS A NEW CUSTOM AIRBASE with that name at `Center` (default 0,0,0). Capturable defaults to true when omitted. See M5.
7. Buildings: `Airbase` (string) attaches a placed building to an airbase and `SavedBuilding.SetAirbase` overwrites the building's faction with the airbase's faction. `factoryOptions` {productionType (unit jsonKey), productionTime default 900} configures a Factory component. Neither the schema nor GUIDE mention `Airbase`.
8. Scenery: faction and capture fields are ignored at spawn (`Spawner.SpawnScenery` takes no HQ); `indestructible` is honoured in `UnitPart` damage. Buildings ignore `indestructible`; scenery ignores `capturable`/`factoryOptions`. GUIDE's "also accepted" is literally true (no error) but implies an effect. Low.
9. Loadouts (H2, H3): see below.
10. Local mission discovery (`MissionGroup` user group) enumerates folders under Missions and reads `<folder>/<folder>.json`; `meta.json` is read only for Workshop items. GUIDE's meta.json is harmless but not required for local play. Low.
11. Mission list headers use `MissionQuickLoad` via JsonUtility first (Newtonsoft only on a parse error). Info only.

## (f) Statements the code makes false (or unsupported)

- schema/faction.schema.json restrictions.weapons description "Weapon mount keys (the same keys used in savedLoadout)": FALSE for 23 mounts (H1).
- GUIDE section 5 / rule loadout-key-in-station-options "a key that is not in that station's list (wrong station) leaves that station empty": contradicted by code for VALID keys on the wrong station (H3).
- GUIDE section 5 / rule loadout-length-matches-stations "A list shorter than the station count is filled with the stations' default loadout": true only in the editor after the aircraft panel pads it; in play the whole loadout is replaced (H2).
- rules.json unique-names at warning level: the game aborts the load (H4).
- GUIDE section 4 "ships, containers and aircraft need CaptureStrength and CaptureDefense": no code requires them (M4).
- environment timeFactor described as a number with range -2..3: only six exact values work (M3).

---

## Ranked mismatches and fixes

### High
- **H1 Weapon restrictions use asset names, not loadout keys.** `FactionHQ.OnMissionLoad` copies `restrictions.weapons` into `restrictedWeapons`; every consumer (`WeaponManager.LoadHardpointSet`, `Loadout.AllowedByHQ`, `WeaponChecker`) and the editor's `RestrictionsTab` (dropdown text and comparisons) use `WeaponMount.name` (the ScriptableObject asset name). For 23 of the 196 registry mounts the asset name differs from the jsonKey (from the extracted m_Name in candidates/weapon-mounts.json): 12.7mmRotaryTurret->turret_12.7mm_rotary, 12.7mm_internal->gun_12.7mm_internal, 57mmSideMount->turret_57mm_SideMount, 76mmSideMount->turret_76mm_SideMount, AGM_heavyx2->AGM_heavy_double, AShM2_internalx8->AShM2_internalx6, Gunpod12.7mm->gun_12.7mm_pod, Gunpod_25mm_flex->turret_25mm_flexpod, MunitionsPallet1x1->MunitionsPallet1, NavalPallet1x1->NavalPallet1, Turret_12.7mm_door->turret_12.7mm_door, Turret_40mm_grenade->turret_40mm_grenade, autocannon_27mm_internal->gun_27mm_internal, bomb_demolition_internalx2->bomb_demolition_internax2, bomb_glide1_double/quad/six_inernal->..._internal, bomb_penetrator1_mount->bomb_penetrator1, gunpod_20mm->gun_20mm_pod, gunpod_25mm_trainer->gun_25mm_trainer_pod, turret_30mmHE_750->gun_30mmHE_750_turret, turret_ufo->gun_ufo_turret, ufo_shield->ufo_shield_turret. Writing the loadout key for these restricts nothing; the restriction also applies to mission-placed aircraft (stations are emptied). Fix: add a `restriction_name` (asset name) field to registries/weapon-mounts.json, change the schema description, add a validator rule. Falsifiable test: Boscali restricts `turret_30mmHE_750` in one mission and `gun_30mmHE_750_turret` in another; the editor Restrictions tab lists the restriction only in the second, and a Boscali AttackHelo1 chin turret spawns empty only in the second.
- **H2 Short loadout lists in play.** `SavedLoadout.CreateLoadout` builds min(entries, stations) mounts; `WeaponManager.InitializeWeaponManager` replaces the WHOLE loadout with `aircraftParameters.loadouts[1]` whenever the count differs from the station count, discarding the entries given. The per-station padding seen in the probe comes from the editor (`AircraftOptions.CheckSavedLoadoutLength`, from StandardLoadouts[0], only when the aircraft panel is built) and is written to the file only if the editor saves it. Probe D's editor result equals probe F's full default, consistent with whole replacement. Fix: make loadout-length-matches-stations an error and reword GUIDE ("a list of the wrong length is replaced in play by the aircraft's default loadout"). Test: run probe I (Multirole1, 6 entries) in play without opening it in the editor; replay/HUD shows the full default loadout, not the shifted keys.
- **H3 Valid key on the wrong station.** `SavedLoadout.SelectedMount.GetWeaponMount` searches the station's options and, if absent, falls back to the global `Encyclopedia.WeaponLookup`; nothing downstream (`HardpointSet.SpawnMounts`, `Hardpoint.SpawnMount`) checks compatibility. Probe C's log (the "in HardpointSet" line without the "Encyclopedia" line) is exactly the fallback-succeeded path, i.e. the mount object WAS returned. The "EMPTY" reading came from the editor's per-station dropdown, which cannot display a foreign mount. Fix: keep the rule as an error (it is still correct advice) but change its wording and GUIDE to "is not supported; the game logs it and may mount the weapon on that station"; Falsifiable test: in play, Fighter1 with AAM1_internalx3 on the wing-pylon station; the weapon list/ACMI launches show MMR-S3 from the wing pylons if the code reading is right.
- **H4 Duplicate names and dangling outcome references abort the load.** See (e)3 and (e)4. rules.json unique-names is only a warning, ignores missiles and pilots, and does not check airbase, objective or outcome names; no rule checks that every objective `Outcomes` entry names an existing outcome. Fix: unique-names -> error over all 8 unit lists; add errors for duplicate objective/outcome/airbase names and for unknown outcome references.

### Medium
- **M1 `inventory` missing.** `SavedUnit.inventory` ({StoredList:[{UnitType, Count}]}) is written by the editor for units with a `UnitStorage` (cargo set in the editor) and read by `UnitStorage`. aircraftUnit/groundUnit/shipUnit/staticUnit use unevaluatedProperties:false, so a genuine editor file with cargo fails the schema. Fix: add `inventory` to unitCore.
- **M2 Objective/outcome Type not enumerated.** Unknown or missing Type aborts the load (JsonSerializationException / InvalidEnumArgumentException; integer 5 is undefined). Fix: enum for objective Type (11 names); give outcomes `required: [Type, UniqueName]` and an enum (12 names); optionally per-type properties (coverage table below).
- **M3 timeFactor is discrete.** Fix: `enum: [-2, -1, 0, 1, 2, 3]` and say other values run at 1x; mention 1.0 = 10x explicitly.
- **M4 Capture fields "need".** Code never requires CaptureStrength/CaptureDefense (default {IsOverride:false, Value:0}). Either cite the test that showed ships/containers/aircraft failing without them or relax `required` and GUIDE wording to "the editor writes them".
- **M5 Airbase IsOverride.** Fix: for native airbases require `IsOverride: true` (schema) and say in GUIDE that an entry with IsOverride false and a name not on the map creates a new empty airbase at Center; note only faction, Disabled and Capturable take effect on a native airbase and Capturable defaults to true.
- **M6 Mission Start not enforced.** Add an error rule: an objective named "Mission Start" exists (the game does not reject the file at load but fails at start).
- **M7 `required` lists vs editor output.** Because nulls are omitted on save and `waypoints` (created lazily by the editor's WaypointList) and `savedLoadout` (created when the aircraft panel is built) start null, an editor-saved unit can lack them. Verify against a few editor saves; if seen, drop them from `required`.

### Low
- L1 liveryType enum {Builtin, AppData, Workshop}; Workshop needs a numeric liveryName.
- L2 fuel 0..1 (clamped), defaults for skill (aircraft 1.0, vehicles/ships 0.7), bravery 0.5, fuel 1.0 missing from schema.
- L3 windSpeed/cloud labels depend on the unit setting (km/h or kt; m or ft).
- L4 moonPhase (-1, 0) shows "No Moon" in the editor but a moon in game.
- L5 editor-ranges "kept when saved" only while the tab is untouched; wrecksMaxNumber is stored in steps of 10.
- L6 minRankStrategic >= minRankTactical editor constraint has no rule.
- L7 SavedBuilding `Airbase` field undocumented; scenery ignores faction/capture, buildings ignore indestructible.
- L8 faction enum on units/airbases excludes "" (neutral), which the code supports.
- L9 JsonVersion missing -> legacy converter; file must be JsonUtility-parsable (no comments/trailing commas).
- L10 meta.json not needed for local missions.
- L11 no registry for pilot (`pilotDismounted`) or missile keys; no Terrain_naval airbase list.
- L12 Newtonsoft binds wrong-case property names (schema rejects them, the game accepts them); enum values accepted as integers.

---

## Coverage table (class -> serialized fields -> in schema?)

| Class | Field | In schema? |
|---|---|---|
| Mission | JsonVersion, MapKey, missionSettings, environment, aircraft, vehicles, ships, buildings, scenery, containers, missiles, pilots, factions, airbases, objectives, outcomes | yes (missiles, pilots, outcomes items untyped) |
| Mission (NonSerialized) | Name, RuntimeObjectives, LoadKey, NewMissionConfig, LoadErrors, SaveErrors, ObjectiveGraphLayout | n/a (not in JSON) |
| MapKey | Type, Path | yes (SkipChecks is NonSerialized) |
| MissionSettings | description, allowEventContent, Tags, playerMode, allowRespawn, playerStartingRank, rankMultiplier, successfulSortieBonus, nuclearEscalationThreshold, strategicEscalationThreshold, minRankTacticalWarhead, minRankStrategicWarhead, cameraStartPosition, missionRoads, missionSeaLanes, wrecksMaxNumber, wrecksDecayTime | yes (all 17) |
| MissionTag | Tag, Color{r,g,b,a}, SortOrder | no (Tags items untyped) |
| Override<T> | IsOverride, Value | yes |
| PositionRotation | Position{x,y,z}, Rotation{x,y,z,w} | yes |
| RoadNetwork | roads | yes |
| Road | bounds, bridge, points, length | no |
| MissionEnvironment | timeOfDay, timeFactor, weatherIntensity, cloudAltitude, windSpeed, windTurbulence, windHeading, windRandomHeading, moonPhase | yes (all 9) |
| MissionFaction | factionName, preventJoin, preventDonation, supplies, startingBalance, playerJoinAllowance, playerTaxRate, regularIncome, excessFundsDistributePercent, killReward, airSkillMultiplier, surfaceSkillMultiplier, startingWarheads, reserveWarheads, reserveAirframes, extraReservesPerPlayer, AIAircraftLimit, reduceAIPerFriendlyPlayer, addAIPerEnemyPlayer, restrictions, cameraStartPosition | yes (all 21) |
| UnitCount | UnitType, Count | yes |
| Restrictions | aircraft, weapons | yes (weapons description wrong, H1) |
| SavedUnit (base) | type, faction, UniqueName, globalPosition, rotation, CaptureStrength, CaptureDefense | yes |
| SavedUnit (base) | inventory | NO (M1) |
| SavedInventory | StoredList[UnitCount] | NO |
| SavedAircraft | playerControlled, playerControlledPriority, savedLoadout, livery, liveryType, liveryName, fuel, skill, bravery, startingSpeed | yes |
| SavedLoadout / SelectedMount | Selected / Key | yes |
| SavedVehicle, SavedShip | holdPosition, skill, waypoints | yes (items untyped) |
| VehicleWaypoint | position, objective | no |
| SavedBuilding | capturable, factoryOptions | no (GUIDE only) |
| SavedBuilding | Airbase | NO (not in GUIDE either) |
| FactoryOptions | productionType, productionTime | no |
| SavedScenery | indestructible | no (GUIDE only) |
| SavedContainer | (none of its own) | - |
| SavedMissile | startingSpeed, targetUnitName, guidingUnit | no (missiles untyped) |
| SavedPilot | (none of its own) | - (pilots untyped) |
| SavedAirbase | IsOverride, faction, UniqueName, DisplayName, Disabled, Capturable, CaptureDefense, CaptureRange, Center, SelectionPosition, Tower, VerticalLandingPoints, ServicePoints, roads, runways | yes (all 15; arrays untyped) |
| SavedRunway | Name, Reversable, Takeoff, Landing, Arrestor, SkiJump, Width, Start, End, exitPoints | no |
| SavedObjective (base) | Type (written by converter), UniqueName, Faction, DisplayName, Hidden, Outcomes | yes (Type not enumerated) |
| DestroyUnitSavedObjective | completeOrder, completeSomePercent, targetUnits | no |
| ReachUnitsSavedObjective | completeOrder, completeSomePercent, targets[{TargetUnit, Range}] | no |
| ReachWaypointsSavedObjective | completeOrder, completeSomePercent, completeOnEnterRange, waypoints[{Position, Range}] | no |
| WaitTimeSavedObjective | seconds (default 5) | no |
| CaptureAirbaseSavedObjective | completeOrder, completeSomePercent, targetAirbases | no |
| DialogueBoxSavedObjective | title, body, button ("ok"), factionOnly | no |
| CompleteOtherObjectiveSavedObjective | completeOrder, completeSomePercent, targetObjectives | no |
| SpotUnitSavedObjective | completeOrder, completeSomePercent, targetUnits | no |
| CrashAircraftSavedObjective | livesPerPlayer, extraLives (1), includeDestroy (true), includeEject (true) | no |
| SuccessfulSortieSavedObjective | minimumScore, additive | no |
| NoSavedObjective | (none) | - |
| SavedOutcome (base) | Type (written by converter), UniqueName | no (outcomes untyped) |
| StartObjectiveSavedOutcome | objectivesToStart | no |
| CompleteObjectiveSavedOutcome | options (Stop/Complete), objectivesToStart | no |
| ShowMessageSavedOutcome | Message, PlaySound, ObjectiveFactionOnly | no |
| GiveScoreSavedOutcome | bothFactions, playerFundsType, playerFunds, factionFundsType, factionFunds, playerScoreType, playerScore, rankType, rank, factionScoreType, factionScore | no |
| SpawnUnitSavedOutcome | UnitsToSpawn | no |
| RemoveUnitSavedOutcome | UnitsToRemove | no |
| RevealUnitSavedOutcome | UnitsToReveal | no |
| EndGameSavedOutcome | endType (Victory/Defeat), endDelay | no |
| ModifyAirbaseSavedOutcome | airbase, faction, disabled, capturable, captureDefense (Override<>) | no |
| ModifyEnvironmentSavedOutcome | timeOfDay, weather, cloudAltitude, windSpeed, windTurbulence, windHeading (Override<float>) | no |
| ModifyFactionSavedOutcome | bothFactions, excessFundsThreshold, playerJoinAllowance, playerTaxRate, regularIncome, killReward, preventDonation, aiAircraftLimit, reduceAIPerFriendlyPlayer, addAIPerEnemyPlayer, warheadsReserve, reserveAirframes, extraReservesPerPlayer, excessFundsDistributePercent, preventJoin (Override<>) | no |
| NoSavedOutcome | (none) | - |
| RestrictionSavedOutcome | endType, restrictionNames | no (not loadable: no OutcomeType member) |

## Items checked and found consistent (MATCH)
- All field names/casing for Mission, MapKey, MissionSettings, MissionEnvironment, MissionFaction, SavedUnit core, SavedAircraft, SavedVehicle/Ship, SavedAirbase, objective base.
- All defaults in mission-settings, environment and faction schemas.
- PlayerMode, MapKey types used, faction names, map paths and names.
- Unit type resolution by jsonKey; disabled/event-content gating for units and mounts; wrong-category abort mechanism; every registry key present in game assets.
- startingSpeed in m/s along the rotation's forward axis; identity rotation = +z.
- Restricted aircraft by jsonKey; supplies by jsonKey (unknown skipped silently).
- Long loadout lists: extra entries ignored. Case-sensitive mount keys; nonexistent keys leave the station empty.
- Tactical/strategic threshold ordering enforced by the editor only.
