> Superseded in part (2026-10-08): statements about loadouts below describe the Mission Editor; the stored test_11 and test_12 missions differ from the first run in the player loadout.

# Block 3 Identity Test: Results

Missions: test_11_identity_standard and test_12_identity_eventcontent (first run, 137 units each: aircraft, vehicles, ships, buildings, scenery and containers). Replays read with tools/check_identity.py; game log read for errors.

## First run
- Buildings: 22 of 22 candidate keys spawned; the ACMI name equals the candidate display name for all 22.
- Scenery: 38 of 38 candidate keys spawned; names match.
- Aircraft, vehicles, ships, containers: none appeared, and the player aircraft did not spawn; the replay ends after about 2 seconds.
- Cause (Player.log): `NullReferenceException` in `Spawner.SpawnContainer` (called from `Spawner.TrySpawnContainer` / `TrySpawnSavedUnitInternal`, from the mission start outcome in `MissionManager.StartMission`). The exception aborted the mission start; units spawned after the container step never appeared. Buildings and scenery spawned before it.
- The container group included 9 `UnitDefinition` entries; `pilotDismounted` looks like a pilot, not a container. Which container key threw is not known from the log.
- Both missions behaved identically (allowEventContent false and true).

## Conclusions
- A saved container that cannot be spawned crashes the mission start and takes all later units with it.
- Building and scenery keys are verified for spawning and display names.

## Next
test_11 and test_12 were regenerated with aircraft, vehicles and ships only (68 units). test_13_identity_containers holds the 8 container keys (without pilotDismounted) so a failing container no longer blocks the rest.

## Second run (test_11, test_12, test_13; aircraft/vehicles/ships and containers separated)
- test_11 (allowEventContent false): aircraft 13/14 spawned (UFO missing), vehicles 44/46 (RadarContainer1 and SAMTurret1 missing), ships 8/8. ACMI names equal the candidate display names for every spawned unit.
- test_12 (allowEventContent true): aircraft 14/14 (UFO spawned), vehicles 44/46 (the same two missing), ships 8/8.
- So: UFO is event content (spawns only with allowEventContent true); the two vehicles flagged `disabled` never spawn.
- test_13 (8 container keys, without pilotDismounted): the mission started without an exception (no crash), so pilotDismounted was the entry that threw in the first run. No container entity appears in the ACMI; whether the containers spawn is not known (they may not be recorded in ACMI). Position of the container row: x 16000-18100, z -11000, grid Jb96-Jb98.
- Reported: several crashes within seconds of launch. In test_11, 11 ground vehicles were destroyed at 6.6-11.0 s. They were all placed at y=200; the heightmap at their positions (x 16000 and east, z -13000) is 84-790 m, above 200 m for 40 of the 44 vehicles matched in the replay, so they were buried and fell through the ground (final altitudes -0.4 to 175 m; corrected from an earlier note that blamed fall damage). 7 aircraft were destroyed at 18-19 s and one at 34.9 s (AI aircraft at 150 m/s with no orders; cause not known).
- The player Fighter1 spawned with no weapons: the generated loadout was four empty entries (an explicit empty string is an empty station; only a missing entry is filled with the default loadout, see block04_loadouts/PROBE_RESULTS.md; the `default_mount` values in candidates/aircraft-hardpoints.json are not reliable). An all-empty loadout was accepted for all 14 aircraft. The generator now gives the player gun_20mm_internal, AAM2_double_internal, AAM1_double, AAM2_single.

## Containers: placement problem found from the replay (test_13, second flight)
- The user found the objects at the container row and reported they were all fuel containers and all underground.
- The replay records the player's radar altitude (AGL) as well as altitude ASL, so terrain height under the track = ASL - AGL. Along the container row (x 16000-18100, z about -10950) terrain was 233, 221, 270, 333, 443, 483, 477 and 423 m; the containers had been placed at y=170, i.e. 51 to 312 m underground. The three fuel containers (the shallowest, 51-100 m) were the ones noticed.
- tools/extract_terrain_samples.py now collects terrain samples (ASL minus AGL, with the AGL reading within 0.3 s and plausible values) from all replays into candidates/terrain-samples-<map>.json. Current Terrain1 coverage: 3985 cells of 100 m, terrain -16 to 1248 m.
- test_13 was regenerated with each container placed 8 m above the nearest terrain sample.

## Containers (test_13 regenerated with terrain-aware placement; reported)
All 8 container keys (FuelContainer1-3, MunitionsContainer1, MunitionsPallet1-2, NavalPallet1, NavalSupplyContainer1) were present and sat on the terrain. pilotDismounted is not a container (it threw the exception in the first run) and is not listed.

## "???" in the ACMI is the UFO (test_16b, checked against test_12, test_16a, test_17)
- The replay header of each aircraft carries `Name=<display name>,Type=Air+FixedWing|Air+Rotorcraft,CallSign=<name> <id>`. Two objects in test_16b have `Name=???,Type=Air,CallSign=??? B4|B5` (no FixedWing/Rotorcraft subtype).
- They are the two `UFO` units: B4 first appears at x -15749.7 and B5 at x -15499.7, matching UFO_00 (-15750, -30500) and UFO_01 (-15500, -30500) at the 250 m/s start speed (z -30203 = -30500 + about 300 m after 1.2 s). Both climbed from 6000 to about 7100 m and were destroyed at 20.1 s, like the other AI aircraft in these runs.
- Per-name counts (tools/match_aircraft.py logic, mission units by registry display name vs replay objects): test_16a 7 names, test_16b 8 names including `???` x2, test_17 12 names. Every count matches exactly. In test_17 (allowEventContent false) the 4 UFO units are absent from the replay and no `???` object exists, the same event-content gating seen in test_11/test_12.
- The game's own name for the UFO is `???` (the extracted `unitName`, registries/aircraft.json). Its weapon mounts are also named `??? x3`, `??? x19`, `??? (42 rounds)`, `??? (210 rounds)`.
- Nothing in the replay is unidentified: every other air object resolved to a known display name.
