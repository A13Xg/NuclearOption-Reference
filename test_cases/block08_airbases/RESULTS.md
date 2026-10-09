# Block 8: native airbases (Heartland-NativeAirbase, saved in the Mission Editor and played)

Heartland-NativeAirbase.json is the blank Heartland mission with two native airbases changed in the editor: Maris Airport from neutral to Boscali (renamed "Heartland-AirbaseBoscali") and North Boscali Airbase from neutral to Primeva (renamed "Heartland-AirbasePrimeva"). The user also played it.

## File (tools/mission_diff.py against the blank mission)
- The only difference is the `airbases` array, which is empty in the blank mission. It gained one entry per edited airbase; untouched native airbases are not listed (so they stay as the map has them, neutral).
- Entry fields: `IsOverride` true, `faction`, `UniqueName` (the map's name for the airbase), `DisplayName` (the name typed in the editor), `Disabled` false, `Capturable` true, `CaptureDefense` 10.0, `CaptureRange` (1473 and 1561), `Center` {x, y, z}, `SelectionPosition` {x, y, z}, `Tower` ("<MAP_UNIT>++controlTower1_1" and "<MAP_UNIT>++controlTower1"), `VerticalLandingPoints` [], `ServicePoints` [], `roads` {"roads": []}, `runways` [].
- Maris Airport centre (13045.3, 136.4, 19568.5); North Boscali Airbase centre (-18632.0, 138.76, 32049.0).
- No other field differs (settings, environment, factions identical).

## Player.log
- At load the game registers eight Heartland airbases: North Boscali Airbase, South Boscali General Aviation, Vigil Cay Naval Airbase, Agrapol Airbase, Sandrift Airbase, Maris Airport, K92 Highway Strip, Dustbowl Highway Strip.
- At mission start: `[Mission] Found Maris Airport in scene` then `Adding airbase airbase_city to BoscaliHQ`; `Found North Boscali Airbase in scene` then `Adding airbase airbase_boscali_north to PrimevaHQ`. So the entry's `faction` is applied by matching `UniqueName` to the map's airbase (internal names airbase_city and airbase_boscali_north).
- Compare the ships in earlier runs: `Adding airbase <ship> to BoscaliHQ` (a ship counts as an airbase of its faction; across all logs only AssaultCarrier1, Destroyer1, FleetCarrier1, Frigate1 and SmallCarrier1 ever did, never Corvette1, PatrolBoat1 or LandingCraft1).

## Play (replay)
- The player joined Boscali, purchased a COIN airframe and spawned in the CI-22 Cricket at (13219, 21021), altitude 150 m, at t = 39.8 s: about 1.5 km from the Maris Airport centre (13045, 19568, ground about 136-139 m), i.e. on the ground at the Boscali-owned airbase. The mission has no aircraft of its own.
- The player then flew and used weapons (AGM-48, AGR-24 Kingpin, IRM-S2, Eyeball Mk.II seen in the replay) until 491.8 s.
