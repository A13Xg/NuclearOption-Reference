# 06 - Airbases & Road Networks Reference

## Airbase Architecture (`SavedAirbase`) `[VERIFIED - Engine Source]`

Airbases in Nuclear Option define landing strips, refueling/rearming points, capture zones, and AI pathfinding hubs. They reside in the root `airbases` array.

```json
{
  "IsOverride": true,
  "faction": "Boscali",
  "UniqueName": "Maris Airport",
  "DisplayName": "Maris International Airport",
  "Disabled": false,
  "Capturable": true,
  "CaptureDefense": 10.0,
  "CaptureRange": 1000.0,
  "Center": { "x": 13045.0, "y": 136.0, "z": 19568.0 },
  "SelectionPosition": { "x": 13045.0, "y": 136.0, "z": 19568.0 },
  "Tower": "Tower_Maris_01",
  "VerticalLandingPoints": [
    { "x": 13120.0, "y": 136.0, "z": 19600.0 }
  ],
  "ServicePoints": [
    { "x": 13080.0, "y": 136.0, "z": 19550.0 }
  ],
  "roads": { "roads": [] },
  "runways": [ ... ]
}
```

### Field Definitions:
- `IsOverride` (*bool*):
  - `true`: Modifies a built-in map airbase (e.g. Maris Airport). You only need to define overridden attributes; empty runways/roads will inherit the map prefab.
  - `false`: Defines a completely custom, player-built airbase.
- `faction` (*string*): `"Boscali"`, `"Primeva"`, or `"None"` (neutral).
- `UniqueName` (*string*): Identification key. For override bases, must match the exact map airbase name.
- `DisplayName` (*string*): UI title displayed on the tactical map.
- `Disabled` (*bool*): Prevents aircraft takeoff, landing, and service.
- `Capturable` (*bool*): If `true`, ground forces capture the airfield when inside `CaptureRange`.
- `CaptureDefense` (*float*, default `10.0`): Health/resistance of airfield defenses against capture.
- `CaptureRange` (*float*, default `1000.0`): Radius in meters within which ground units contribute capture pressure.
- `Center` & `SelectionPosition` (*GlobalPosition*): Center coordinates for camera framing and map icons.
- `Tower` (*string*): `UniqueName` of a `SavedBuilding` acting as the control tower.
- `VerticalLandingPoints` (*list of GlobalPosition*): Helipad / VTOL landing pads.
- `ServicePoints` (*list of GlobalPosition*): Ground refueling and rearming spots for taxiing aircraft.

---

## Runway Specification (`SavedRunway`) `[VERIFIED - Engine Source]`

Runways are serialized inside `SavedAirbase.runways`:

```json
{
  "Name": "09/27",
  "Reversable": true,
  "Takeoff": true,
  "Landing": true,
  "Arrestor": false,
  "SkiJump": false,
  "Width": 45.0,
  "Start": { "x": 12500.0, "y": 136.0, "z": 19568.0 },
  "End": { "x": 13500.0, "y": 136.0, "z": 19568.0 },
  "exitPoints": [
    { "x": 13000.0, "y": 136.0, "z": 19590.0 }
  ]
}
```

### Runway Attributes:
- `Name` (*string*): Runway designation (e.g. `"09/27"`).
- `Reversable` (*bool*): Allows aircraft to use the strip in both heading directions depending on wind.
- `Takeoff` & `Landing` (*bool*): Enables runway for departure or arrival routines.
- `Arrestor` (*bool*): Equips wire arrestor gear for tailhook-equipped aircraft (`Fighter1`, `Multirole1`, `trainer`).
- `SkiJump` (*bool*): Physical ramp for short takeoff runs.
- `Width` (*float*): Strip width in meters.
- `Start` & `End` (*GlobalPosition*): Threshold coordinates determining orientation and length.
- `exitPoints` (*array of GlobalPosition*): Taxiway turnoff exit coordinates.

---

## Road & Sea Networks (`RoadNetwork`, `Road`) `[VERIFIED - Engine Source]`

Both mission-level roads (`missionSettings.missionRoads`, `missionSettings.missionSeaLanes`) and airbase taxiways use `RoadPathfinding.RoadNetwork`:

```json
"missionRoads": {
  "roads": [
    {
      "points": [
        { "x": 13611.0, "y": 140.0, "z": -7184.0 },
        { "x": 14200.0, "y": 142.0, "z": -6900.0 },
        { "x": 15000.0, "y": 145.0, "z": -6500.0 }
      ],
      "length": 1520.4,
      "bridge": false
    }
  ]
}
```

- `points` (*list of GlobalPosition*): Sequential spline waypoints defining the road centerline.
- `length` (*float*): Total accumulated path length.
- `bridge` (*bool*): Designates an elevated bridge structure spanning water or ravines.

---

## Verified Map Coordinates & Airfields `[VERIFIED - Game Missions & Scans]`

### Heartland Map (`Terrain1`):
Mainland theatre characterized by coastal lowlands (elevation 6–25m), a large central agricultural plateau (elevation 135–210m), and jagged mountainous ridges (peaks exceeding 1,200m).

| Airbase / Facility Name | Center Coordinate $(x, y, z)$ | Typical Elevation |
|---|---|---|
| **Maris Airport** | `(13045, 136.0, 19568)` | Plateau (~136m) |
| **K92 Highway Strip** | `(18756, 136.0, 12406)` | Plateau (~136m) |
| **Dustbowl Highway Strip** | `(13326, 146.0, -7450)` | Central Desert (~146m) |
| **Sandrift Airbase** | `(27808, 135.5, -18910)` | Southeast Desert (~135m) |
| **Agrapol Airbase** | `(-1131, 137.6, -26845)` | South Heartland (~138m) |
| **South Boscali General Aviation**| `(-9895, 136.6, -6310)` | Western Foothills (~137m) |
| **North Boscali Airbase** | `(-18632, 138.8, 32049)` | Northwest Foothills (~139m) |
| **Vigil Cay Naval Airbase** | `(-33994, 18.4, -12111)` | Island Lowland (~18m) |
| **Port Kellion Airbase** | `(-14918, 18.9, 17441)` | Coastal Bay (~19m) |
| **Maris Airbase** | `(7767, 17.5, 6834)` | Coastal Plain (~17m) |
| **Agrapol City Airstrip** | `(672, 23.5, -16563)` | Valley (~24m) |
| **Escora Naval Base** | `(35795, 10.3, 17223)` | Eastern Coast (~10m) |
| **North Helicopter Airbase** | `(2956, 21.4, 34856)` | Northern Coast (~21m) |
| **South Heli Base** | `(6844, 6.6, -35200)` | Southern Coast (~7m) |
| **SWITCHBACK 1-1A** | `(13843, 143.7, 1914)` | Central Switchback (~144m) |
| **SWITCHBACK 1-1B** | `(17439, 209.0, 2172)` | High Ridge (~209m) |

#### Oceanic Operating Areas:
- **Southwest Ocean:** $x \in [-33000, -32000]$, $z \in [-17500, -10000]$. Ships sit at surface height $y \approx 7.0 - 8.0$.
- **Northwest Ocean:** $x \in [-58000, -55000]$, $z \in [51000, 53000]$. Sea surface $y \approx 7.0 - 8.0$.

### Ignus Archipelago Map (`Terrain_naval`):
Expansive oceanic theatre spanning over 150 km.
- Coordinate range extends to $x \pm 75000$, $z \pm 35000$.
- **Island9 Airstrip:** `(-13455, 11.0, 30503)`
- **City Airport:** `(2206, 8.0, 4153)`
