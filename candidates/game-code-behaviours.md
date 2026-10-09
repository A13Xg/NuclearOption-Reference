# Behaviours read from the game's code, not yet seen in play

Source: a read of the decompiled game (0.34.1) in the full review, `test_cases/block10_review/review_3a_code_schema.md` and `review_3b_code_behaviour.md` (class and method names there; no source is kept in this repo). Each item below is what the code says should happen. None has been observed in the game; the number in brackets is its test in `test_cases/block10_review/VERIFICATION_PLAN.md`. An item moves into the product (GUIDE, rules, schema) only after the test has been run.

## Loadouts (the product already states these cautiously)
- A real mount key that is not in the station's option list is logged and then looked up among all mounts; the mount is fitted to that station. The editor shows "Empty" because its dropdown cannot show a foreign mount. [V1]
- A `Selected` list whose length differs from the station count is replaced in play by the aircraft's default loadout (the second entry of the aircraft's loadout list); the editor pads or trims the list when the aircraft panel is opened. [V1]
- Exclusive stations: the spawn path has no exclusion check, so both mounts load in play; the editor clears the group in the file when the aircraft panel is opened. [V1]
- `restrictions.weapons` is compared with the mount's asset name, not the loadout key, and strips the mount from mission-placed aircraft too. Aircraft restrictions only affect the purchase menu. [V2]
- Mission-placed aircraft skip the nuclear-threshold, rank and purchase checks, so they can carry a nuclear mount from the start; warheads are taken from the nearest friendly airbase if there is one.

## Loading and starting
- (rules `unique-names`, `objective-outcomes-exist`, `mission-start-objective`, `faction-supply-aircraft-or-vehicle` are warnings until these are seen.) A duplicate `UniqueName` among the unit lists, airbases, objectives or outcomes, an objective naming a missing outcome, an unknown objective or outcome `Type`, or a missing `Type` aborts the load. [V3]
- A missing `Mission Start` objective does not abort the load but fails when the mission starts. [V3]
- A key of another category in a unit list throws while that unit spawns; later categories are lost (spawn order: scenery, buildings, containers, pilots, ships, vehicles, missiles, aircraft). [V3]
- A starting-supply `UnitType` that is a known key but not an aircraft or ground vehicle throws at load. [V3]
- A unit whose `UniqueName` equals a map unit's name becomes an override of that map unit and is not spawned. Names with the prefixes `<MAP_UNIT>++` and `<UNIT_AIRBASE>++` are used by the game.
- Newtonsoft matches property names case-insensitively and accepts integers for enums; the schema is stricter. Unknown keys are ignored silently, so a misspelling loads as the default.
- A missing `JsonVersion` or a value below 6 sends the file through the legacy converter.
- A saved unit whose rotation is the all-zero quaternion gets the identity rotation.

## Airbases
- `IsOverride` makes no difference for a name that exists on the map; only faction, `Disabled` and `Capturable` take effect (`CaptureRange` is reset to the map's value; runways and points are ignored). An unknown name with `IsOverride` false creates a new airbase at `Center` (default 0, 0, 0); with true it only logs a warning. [V4]
- `Disabled: true` on an airbase makes AI pilots eject (it is not a place to land). [V4]
- A ship's airbase is named `<UNIT_AIRBASE>++` plus the ship's `UniqueName`; two airbase-carrying ships with the same or empty name should throw at spawn.
- A landed AI aircraft is returned to the faction's inventory and may be launched again as a new AI sortie (limit `AIAircraftLimit`).

## AI and objectives
- The objective keep-alive works only while the aircraft has seen no enemy (`EnemyContact`, set at the first target and never reset) and no station is empty. [V5]
- A faction with `preventJoin` leaves the player without that faction, so a Reach Waypoints objective of that faction cannot complete. [V5]
- `DestroyUnits` treats a disabled unit as destroyed, so an AI aircraft that ejects, returns to inventory or is removed counts.
- Extra `playerControlled` aircraft beyond the number of joining players never spawn. An aircraft with no or an unknown faction (names are case sensitive) goes to the parked state.
- Pilot ejection causes besides the landing chain: below sea level, stationary on the ground, flying backwards, more than 12% of parts detached, a `RemoveUnit` outcome.

## Placement
- Ships: pitch over about 14.5 degrees or roll over about 46 degrees destroys a ship in open water; there is no water-depth or land check. Keep ship rotation to yaw only.
- Vehicles below about -2 m (global y) are disabled, which counts as destroyed for objectives. [V6]
- Vehicles without `holdPosition` drive toward objectives or known enemies; vehicles and containers placed 10 m or more above static geometry may parachute down. [V6]
- Strategic weapons unlock at the larger of two reversed nuclear thresholds.
- Scenery ignores faction and capture fields; buildings ignore `indestructible`. A building's `Airbase` field attaches it to an airbase and takes that airbase's faction; `factoryOptions` configures a factory.
- `SavedBuilding` and others accept `inventory` (`{"StoredList": [{"UnitType", "Count"}]}`) for cargo.

## Other
- `savedLoadout` (aircraft) and `waypoints` start null in the editor and are omitted when saved, so an editor-saved unit may lack them; the schema requires only `savedLoadout` (and not `waypoints`). [V7]
- `meta.json` is read only for Workshop items; a local mission needs only `<name>/<name>.json`.
- `windSpeed` 0 is replaced by 0.1 internally; the editor shows km/h or knots by the player's unit setting; `playerStartingRank` is raised at run time to the rank an aircraft needs.

## SpawnUnit
- Every unit named in any `SpawnUnit` outcome is held back from the start and spawned when the outcome fires; every other mission unit is spawned by an implicit Mission Start outcome. Observed once: in test_03 the two Primeva Fighter1 named in the SpawnUnit outcome appeared at 12.4 s, every other aircraft at 1.2 s (the replay is in the game's Replays folder; the stored test_03 JSON uses the display name Spearhead and is not the as-run version). A unit named in two SpawnUnit outcomes, or one spawned before its faction exists, is untested. [batch B]
## Carrier runways
- Carrier runway use: the code scan found that a carrier runway is given only to an aircraft with a tail hook, so aircraft that ejected near a ship with empty loadouts may still use a carrier. Settled by the armed tail-hook AI landing run in `ROADMAP.md` section D.
