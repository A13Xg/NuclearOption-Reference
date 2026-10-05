# Nuclear Option Mission Schema & Component Reference (Schema v6)

This repository provides an authoritative, code-verified technical reference for custom missions and scenarios in the combat flight simulator **Nuclear Option** (developed by Shockfront, built on Unity).

All models, fields, enums, and behaviors documented in this reference have been decompiled and cross-verified directly against the game's executable assembly (`NuclearOption_Data\Managed\Assembly-CSharp.dll`) and binary game assets (`resources.assets`, `sharedassets1.assets`).

---

## Technical Verification Standards

In accordance with strict verification rules:
- **`[VERIFIED - Engine Source]`**: Extracted directly from decompiled C# classes (`NuclearOption.SavedMission`, `NuclearOption.NodeGraph`, `NuclearOption.SceneLoading`, `RoadPathfinding`).
- **`[VERIFIED - Game Assets]`**: Extracted directly from Unity asset tables and addressable string definitions.
- **`[NEEDS USER TESTING]`**: Engine code exists but runtime behavior or edge conditions (e.g. death state evaluation, scoring triggers) require player confirmation in-game.

---

## Repository Table of Contents

1. [01_SCHEMA_ROOT.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/01_SCHEMA_ROOT.md)
   - Root JSON structure (`class Mission`)
   - JSON serializer and deserializer mechanics (`NewtonsoftHelper.cs`)
   - `MapKey` scene & terrain definition
   - `MissionSettings` global scenario flags
   - `MissionEnvironment` atmospheric & lighting parameters
   - `MissionFaction` team economy, escalation, and restrictions

2. [02_OBJECTIVES_CATALOG.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/02_OBJECTIVES_CATALOG.md)
   - The 11 native Objective types (`ObjectiveType` enum)
   - Complete field lists, serialization types, defaults, and runtime trigger logic
   - Completion orders: `CompleteAll`, `CompleteAny`, `InOrder`, `CompleteSome`

3. [03_OUTCOMES_CATALOG.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/03_OUTCOMES_CATALOG.md)
   - The 12 native Outcome types (`OutcomeType` enum)
   - Dynamic unit spawning/removal, HUD messaging, game conclusion, airbase & environment manipulation
   - Note on unimplemented engine stubs (`RestrictionSavedOutcome`)

4. [04_UNITS_AND_ENTITIES.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/04_UNITS_AND_ENTITIES.md)
   - The `SavedUnit` base class and coordinate conventions (`GlobalPosition`, `Quaternion`)
   - Unit categories: `aircraft`, `vehicles`, `ships`, `buildings`, `scenery`, `containers`, `missiles`, `pilots`
   - Unit inventories and factory production options

5. [05_WEAPONS_AND_LOADOUTS.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/05_WEAPONS_AND_LOADOUTS.md)
   - `SavedLoadout` structure and hardpoint indexing
   - Verified aircraft hardpoint slot counts and allowed weapon mounts (`V2LoadoutMap.cs`)
   - Catalog of scanned weapon keys (missiles, bombs, pods, lasers, fuel tanks)

6. [06_AIRBASES_AND_ROADS.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/06_AIRBASES_AND_ROADS.md)
   - `SavedAirbase` and `SavedRunway` schemas
   - Road and Sea lane networks (`RoadNetwork`, `Road`)
   - Known Heartland (`Terrain1`) and Ignus Archipelago (`Terrain_naval`) airbases & coordinate clusters

7. [07_FILESYSTEM_AND_WORKSHOP.md](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/07_FILESYSTEM_AND_WORKSHOP.md)
   - File organization (`<MissionName>.json` + `meta.json`)
   - Mission Editor node graph layout (`objective-graph.layout.json`)
   - Local directory vs Steam Workshop layout (`2168680`)

8. [Test Cases Catalog](file:///C:/Users/SnowBlind/Documents/GitHub/NuclearOption-Reference/test_cases/)
   - Standalone test missions ready to drop into `%LOCALAPPDATA%Low\Shockfront\NuclearOption\Missions\` to confirm or deny specific engine behaviors.
