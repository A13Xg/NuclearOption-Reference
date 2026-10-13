# Session 5: what the Mission Editor itself writes (saved 2026-10-09)

The three files are copied to `editor_saved/`. They validate with no schema error once the aircraft `faction` accepts an empty string.

## e1_untouched (a COIN raised to 50 m by hand, a Darkreach clicked down and left alone, an SPAAG1, an AssaultCarrier1)
- Every unit has `faction` "" (neutral), including aircraft; the schema had allowed only Boscali and Primeva for aircraft.
- Vehicle and ship: `holdPosition` false, `skill` 0.7, `waypoints` [], the capture fields (`IsOverride` false, `Value` 0.0). The editor's default is therefore not to hold position.
- Aircraft: the capture fields, `playerControlled` false, `playerControlledPriority` 0, a `savedLoadout` full of the editor's default loadout (COIN: 12.7mm_internal, turret_20mm_rotary, RocketPod1_single, AGM1_single x3; Darkreach: BallisticMissile1_internalx2 on stations 0 and 3, empty on 1 and 2), `livery` 0, `liveryType` Builtin, `fuel` 1.0, `skill` 1.0, `bravery` 0.5, `startingSpeed` 0.0 (placed on the ground).
- Heartland `MapKey` `GameWorldPrefab` / `Terrain1`; the objective list holds only Mission Start (`Faction` "", `Hidden` true).

## e2_objectives (defaults, nothing selected)
- ReachUnits: `Faction` Boscali, `completeOrder` CompleteAny, `completeSomePercent` 0.0, `targets` [].
- CrashAircraft: `Faction` "", `livesPerPlayer` 0, `extraLives` 0, `includeDestroy` false, `includeEject` false.
- SuccessfulSortie: `Faction` "", `minimumScore` 0.0, `additive` false.
- Outcome RevealUnit: `UnitsToReveal` [].
- The field names are those the game's code lists and that sessions 2 and 3 used, so those objectives were built with the right fields. Default UniqueNames are `obj-reachUnits`, `obj-crashAircraft`, `obj-successfulSortie`, `outcome-RevealUnit`.

## e3_world
- Maris Airport set to Neutral: an `airbases` entry with `IsOverride` true and `faction` "Neutral", plus the full set the editor writes (DisplayName, Disabled, Capturable, CaptureDefense 10.0, CaptureRange 1473.0, Center, SelectionPosition, Tower `<MAP_UNIT>++controlTower1_1`, empty lists, `roads` {"roads": []}).
- A custom airbase, faction "": `CaptureRange` 1000.0, one vertical landing point and one service point (each `{x, y, z}`), one runway named "runway1" (`Arrestor` true, `Width` 15.0, 100 m long, `Reversable` true, `Takeoff` true, `Landing` true, `SkiJump` false; no `exitPoints` key).
- Four buildings, `faction` "", `capturable` false (the editor's "allow capture" is off by default).
- Not available in the editor: marking a building indestructible, putting cargo in a container. - One road and one sea lane were drawn (they are stored in `missionSettings`, not at the root): `missionRoads` and `missionSeaLanes` are each `{"roads": [{"points": [{x, y, z}, ...], "length": 567.8 (the sum of the segment lengths, computed by the editor), "bounds": {}, "bridge": false}]}`; the sea lane was drawn over land coordinates and the editor accepted it. The airbases' own `roads` key stays `{"roads": []}`.

## Consequences made
- Aircraft `faction` accepts ""; the schema now types the fields of ReachUnits, CrashAircraft, SuccessfulSortie and the RevealUnit outcome; `candidates/objective-outcome-types.json` no longer lists types without an editor example; GUIDE sections 4 and 8 state the editor's defaults.
- Not run: how neutral aircraft behave in play; whether a vehicle with `holdPosition` false (the editor default) and no waypoints drives (it did in session 3).