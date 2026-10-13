# Behaviours read from the game's code

Source: a read of the decompiled game (0.34.1) in the project review (reports 3a and 3b, kept in the local archive; no source is kept in this repo). Each item below is a code reading with its current play-test status. **Open** means behavior has not been established in play. Observed and contradicted items point to the product fact or the session result. Code readings alone do not establish product behavior.

## Loadouts (the product already states these cautiously)
- **Contradicted in the tested case; otherwise open:** `restrictions.weapons` is compared with the mount's asset name, not the loadout key; the code says it strips the mount from mission-placed aircraft, but neither form removed the chin turret from a player's aircraft in play. Aircraft purchase restrictions remain untested (`unk.restrictions-purchase`).
- **Open:** Mission-placed aircraft skip the nuclear-threshold, rank and purchase checks, so they can carry a nuclear mount from the start; warheads are taken from the nearest friendly airbase if there is one.

## Loading and starting
- **Partly observed (`load.ship-in-vehicles`):** A key of another category in a unit list throws while that unit spawns; later categories are lost (spawn order: scenery, buildings, containers, pilots, ships, vehicles, missiles, aircraft). A ship key in `vehicles` was run (the vehicle listed after it and the player's aircraft did not spawn); the other categories were not run in this form.
- **Open:** A unit whose `UniqueName` equals a map unit's name becomes an override of that map unit and is not spawned. Names with the prefixes `<MAP_UNIT>++` and `<UNIT_AIRBASE>++` are used by the game.
- **Open:** Newtonsoft matches property names case-insensitively and accepts integers for enums; the schema is stricter. A misspelt key that differs only in case would therefore still work.
- **Open:** A saved unit whose rotation is the all-zero quaternion gets the identity rotation.

## Airbases
- **Partly observed (`airbase.entry`, `ai.author-runway`); remaining fields open:** `IsOverride` makes no difference for a name that exists on the map; only faction, `Disabled` and `Capturable` take effect (`CaptureRange` is reset to the map's value; runways and points are ignored). An unknown name with `IsOverride` false creates a new airbase at `Center` (default 0, 0, 0); with true it only logs a warning.
- **Contradicted as a blanket claim (`out.modifyairbase-disabled`):** `Disabled: true` on an airbase makes AI pilots eject. Aircraft spawned after disabling avoided it; one already circling it landed. Whether an aircraft committed later diverts is open (`unk.committed-landing`).
- **Open:** A ship's airbase is named `<UNIT_AIRBASE>++` plus the ship's `UniqueName`; two airbase-carrying ships with the same or empty name should throw at spawn.
- **Partly observed (`ai.relaunch`):** A landed AI aircraft may launch again as a new sortie. Inventory accounting and `AIAircraftLimit` remain open.

## AI and objectives
- **Open (`the other objective kinds (settled by session 14)`):** The objective keep-alive works only while the aircraft has seen no enemy (`EnemyContact`, set at the first target and never reset) and no station is empty.
- **Open:** A faction with `preventJoin` leaves the player without that faction, so a Reach Waypoints objective of that faction cannot complete.
- **Open:** `DestroyUnits` treats a disabled unit as destroyed, so an AI aircraft that ejects, returns to inventory or is removed counts.
- **Open:** Extra `playerControlled` aircraft beyond the number of joining players never spawn. An aircraft with no or an unknown faction (names are case sensitive) goes to the parked state.
- **Open:** Pilot ejection causes besides the landing chain: below sea level, stationary on the ground, flying backwards, more than 12% of parts detached, a `RemoveUnit` outcome.

## Placement
- **Open:** Ships: pitch over about 14.5 degrees or roll over about 46 degrees destroys a ship in open water; there is no water-depth or land check. Keep ship rotation to yaw only.
- **Open:** Vehicles below about -2 m (global y) are disabled, which counts as destroyed for objectives.
- **Contradicted as a blanket claim (`unit.hold-false-idle`); remaining cause open (`unk.hold-false-drive`):** Vehicles without `holdPosition` drive toward objectives or known enemies. Vehicles and containers placed 10 m or more above static geometry may parachute down; high containers remain untested (`unk.container-height`).
- **Open:** Strategic weapons unlock at the larger of two reversed nuclear thresholds.
- **Open:** Scenery ignores faction and capture fields; buildings ignore `indestructible`. A building's `Airbase` field attaches it to an airbase and takes that airbase's faction; `factoryOptions` configures a factory.
- **Open:** `SavedBuilding` and others accept `inventory` (`{"StoredList": [{"UnitType", "Count"}]}`) for cargo.

## Other
- **Observed for loading (`load.omitted-fields`); schema statement stale:** `savedLoadout` and `waypoints` may be omitted and the unit still loads. The values assumed for omitted fields remain open (`unk.omitted-defaults`).
- **Open:** `meta.json` is read only for Workshop items; a local mission needs only `<name>/<name>.json`.
- **Open:** `windSpeed` 0 is replaced by 0.1 internally; the editor shows km/h or knots by the player's unit setting; `playerStartingRank` is raised at run time to the rank an aircraft needs.

## SpawnUnit
- **Observed (`spawn.held-back`, `obj.destroy-late`):** Every unit named in any `SpawnUnit` outcome is held back from the start and spawned when the outcome fires; other mission units spawn at the start. A unit named in two `SpawnUnit` outcomes remains untested (`unk.double-spawn`); spawning before its faction exists is also open.
