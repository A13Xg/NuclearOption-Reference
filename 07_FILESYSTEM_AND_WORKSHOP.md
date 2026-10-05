# 07 - Filesystem & Steam Workshop Reference

## Directory Architecture `[VERIFIED - Engine Source]`

Nuclear Option organizes custom missions into dedicated subfolders based on whether they are user-authored or downloaded from the Steam Workshop.

---

## 1. Local User Custom Missions (`MissionGroup.UserGroup`) `[VERIFIED - Engine Source]`

Custom missions created by players or generated programmatically are located at:
```text
%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\
```

### Folder Layout:
```text
Missions/
└── Operation_Thunderbolt/
    ├── Operation_Thunderbolt.json        # Main mission JSON (JsonVersion: 6)
    ├── meta.json                         # Critical metadata file
    └── objective-graph.layout.json       # (Optional) Mission Editor UI layout
```

### The `meta.json` File `[VERIFIED - Engine Source]`:
Every mission folder MUST include `meta.json`. The game loader (`ModLoader.WriteMetaData<MissionMetaData>`) relies on this file to locate the primary mission JSON:

```json
{
  "FileName": "Operation_Thunderbolt"
}
```

> [!CRITICAL]
> The value of `"FileName"` must match the filename of the mission JSON (excluding the `.json` extension) exactly.

---

## 2. Mission Editor Node Graph Layout (`objective-graph.layout.json`) `[VERIFIED - Engine Source]`

When a mission is edited and saved in the in-game Mission Editor, the visual node positions on the canvas are saved to `objective-graph.layout.json` via `NuclearOption.NodeGraph.GraphLayoutJson`:

```json
{
  "panPosition": { "x": 0.0, "y": 0.0 },
  "zoom": 1.0,
  "nodes": [
    {
      "nodeId": { "value": "Mission Start" },
      "position": { "x": -250.0, "y": 100.0 }
    },
    {
      "nodeId": { "value": "Task_Alpha" },
      "position": { "x": 100.0, "y": 100.0 }
    }
  ]
}
```

*Note: This file is purely visual. If omitted, the Mission Editor will auto-position nodes when opened.*

---

## 3. Steam Workshop Structure (`MissionGroup.WorkshopGroup`) `[VERIFIED - Engine Source]`

Missions subscribed from the Steam Workshop are managed under Steam App ID `2168680`:
```text
<SteamLibrary>/steamapps/workshop/content/2168680/<PublishedFileId>/
```

### Workshop Folder Layout:
```text
<PublishedFileId>/
├── Scenario_Air_Shield.json              # Main mission JSON
├── meta.json                             # {"FileName": "Scenario_Air_Shield"}
├── preview.png                           # Workshop thumbnail (square PNG)
└── workshop.json                         # Steam metadata (optional/auto-generated)
```

### How the Workshop Loader Operates (`WorkshopGroup.GetMissionJsonFile`):
1. Steam downloads the item folder `<PublishedFileId>`.
2. The game calls `ModLoader.ReadMetaData<MissionMetaData>(item.Id, folder)`.
3. The loader reads `meta.json`, gets `FileName`, and loads `FileName + ".json"`.

---

## 4. Name Validation & Reserved Names `[VERIFIED - Engine Source]`

From `MissionSaveLoad.ValidateName`:
1. If the name is blank or empty, it defaults to `"Untitled Mission"`.
2. Sanitizes characters using `FileUtils.CheckOsSafeName`.
3. **Reserved Names**:
   - `"meta"` is forbidden (automatically changed to `"meta2"` to avoid colliding with `meta.json`).
   - `"workshop"` is forbidden (automatically changed to `"workshop2"`).

---

## 5. Editor Autosaves & Backups `[VERIFIED - Engine Source]`

The mission editor automatically persists recovery snapshots at:
```text
%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\MissionEditor\<MissionName>\
├── 00_AutoSave_OnPlay/
│   ├── mission.json
│   └── meta.json
└── 01_AutoSave_Timed/
    ├── mission.json
    └── meta.json
```
If a mission is upgraded from V5 to V6, a backup folder `V5_Backup` is created automatically.
