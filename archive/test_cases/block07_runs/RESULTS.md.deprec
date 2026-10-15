> Correction (2026-10-08): the first reader dropped replay records that carry only some position fields. With the fields carried forward (tools/acmi_objects.py) ships that are named below as "stopped" show as still moving at the end; the statuses of the AI aircraft in tests 22-25 are unchanged. Every landing run used aircraft with empty loadouts.

# Block 7 results (in the order they are run)

## test_18a_both_unjoinable (reported, replay and Player.log checked)
- The mission loads and starts with both factions `preventJoin: true`. The player spawned in the Player Fighter1 (replay: one FS-12 Revoker, Boscali, from t = 1.0 s to 76 s).
- Trying to switch factions is refused: the game reports both factions unjoinable. In the Mission Editor Prevent Players Joining Faction is ticked for both.
- Player.log has the line `Faction has Prevent Join` once per run, written at mission start immediately after `SetAircraft ... Identity[..., Fighter1]` (so it is logged when the player is placed, not when a switch is attempted). No exception or error.
- So a file with both factions unjoinable is not rejected: the player still starts in the aircraft the mission assigns, but cannot change faction.

## test_18b_reversed_thresholds (reported, replay and Player.log checked)
- Opened in the Mission Editor, the file shows Tactical 2000 and Strategic 1000, the reverse order the editor does not allow when a slider is moved. It was closed without saving.
- The mission then loaded and ran: replay shows the Player Fighter1 (Boscali) from t = 1.0 s to 35.7 s (the run was ended then); the Player.log section for the run has no exception, error or warning line.
- So reversed nuclear thresholds are accepted by the editor on load (shown as written, not corrected) and by the game on start. Whether the values change nuclear behaviour in play was not tested.

## test_19_buildings_scenery (reported no errors; replay read)
- 180 of 180 objects spawned and matched the manifest by position: 22 buildings and 38 scenery items in each of three shapes. Names equal the registry display names for all 180.
  - `minimal`: type, UniqueName, globalPosition, rotation only.
  - `base`: plus faction and CaptureStrength / CaptureDefense.
  - `full`: plus capturable and factoryOptions (buildings), indestructible (scenery).
- Every object's altitude in the replay equals the y it was placed at (difference 0.0 m for all 180), so buildings and scenery are not moved onto the terrain: y is used as given. Placed at the heightmap height on ground with 50 m of relief (centre -22000, -20000). Whether each sits on, in or above the real ground was not checked.
- The effect of capturable, factoryOptions, indestructible and of the capture fields on these objects was not tested; only that the game accepts them.

## test_20_ships_shore (reported; replay read)
Reported: most ships were right on the shore; one ship clearly beached (the user locked on and shot it); the tanks were on land; the hovercraft were on the water, above it.
- The ship shot at is `ship_FleetCarrier1_-30`: all 27 bullets recorded with a position landed within 600 m of it, none near any other ship. It rests 7 m higher than the other fleet carriers (13.6 against 6.3-9.7 m) and moved 46 m. The ships were placed facing east (towards the land) and are 30-330 m long.
- Ships by distance from the coast crossing (this test plus test_15; "destroyed" = destroyed message in the replay):
  - 100 m or more offshore: 24 ships, 23 survived. The one destroyed was `SmallCarrier1_-100` at 2.4 s, with a first altitude of 19.8 m (about 13 m higher than the other small carriers) and a position 26 m from where it was placed; not explained. `FleetCarrier1_-100` also has an odd start (first altitude 60.3 m, then 9.7 m; moved 55 m) but survived. Both 100 m carriers may have met something near that position; the heightmap there reads -200 m.
  - 30 m offshore: 10 ships, 4 destroyed (AssaultCarrier1, Destroyer1 in both tests, Frigate1); FleetCarrier1 beached; Corvette1, LandingCraft1 (hovercraft), PatrolBoat1, SmallCarrier1 fine.
  - 30 m inland: 10 ships, 7 destroyed (AssaultCarrier1, Destroyer1 in both tests, FleetCarrier1, Frigate1, LandingCraft1, PatrolBoat1 in this test); Corvette1 and SmallCarrier1 survived on land, as did PatrolBoat1 in test_15.
  - Further inland (test_15): destroyers at +100, +400 and +1000 m destroyed; patrol boats at +100, +400 and +1000 m alive.
  - A patrol boat on land survived on the test_15 coast and was destroyed 3.4 s after the start on this one; survival on land depends on the coast and the ship.
  - The hovercraft (LandingCraft1) at 300, 100 and 30 m offshore are recorded only until about 6 s (they stop moving); reported on the water, above it.
- Vehicles (MBT1 and Truck2-FT, 7 offsets each, placed at heightmap + 3.1 m inland or y = 3 over water):
  - 10 of 14 were created and removed from the replay within 0.1 to 0.7 s of the start (between t = 1.07 and 1.73 s), with no position record and no destroyed message. They are the five offsets at +10, 0, -10, -30 and -100 m for each type; the heightmap there is 6.4 m or less.
  - The 4 that spawned (+60 and +30 m, both types, heightmap 24.1, 14.0, 15.8 and 7.6 m) came to rest at 7.5, 0.4, 5.2 and -0.6 m, i.e. 8 to 17 m below the heightmap; the tanks were reported on land.
  - So at this coast the real ground lies below the heightmap near the shore (the real shoreline is inland of the heightmap's), and a vehicle over water (or on the beach) is removed at spawn.
- Replay parsing note: vehicle position records carry longitude and latitude but no U/V fields; tools/acmi_objects.py now falls back to lon/lat x 111319.49.

## test_21_precluding_loadouts (reported from the Mission Editor; Player.log checked)
Reported loadouts (13 aircraft, in the editor's order: the Player Fighter1, then each aircraft's `_all` and `_compatible` variant). The reporter abbreviated some mount names (cannon, machinegun) and wrote PAD-250 x18 for the mount the registry calls PAB-250 x18; no other difference from the saved keys.
- Player Fighter1: shown exactly as saved.
- In all six `_all` aircraft (every station filled, including stations that the game data says exclude each other) the stations that take part in an exclusion were shown Empty, and every other station was shown as saved:
  - CAS1 (1 excludes 2): stations 1 and 2 empty.
  - Darkreach (0 excludes 1, 2): stations 0, 1, 2 empty.
  - FastBomber1 (0 excludes 2, 1 excludes 2): stations 0, 1, 2 empty.
  - QuadVTOL1 (0 excludes 1, 2): stations 0, 1, 2 empty.
  - UtilityHelo1 (3 excludes 4, 5): stations 3, 4, 5 empty.
  - VTOLTrainer1 (0 excludes 1, 2): stations 0, 1, 2 empty.
- This includes stations that do not exclude each other: QuadVTOL1, Darkreach and VTOLTrainer1 stations 1 and 2, UtilityHelo1 stations 4 and 5, FastBomber1 stations 0 and 1 were all emptied together with the station they conflict with.
- The `_compatible` variants (exclusive stations saved empty) were shown identical to the `_all` variants, so it is not known whether a single exclusive station that conflicts with nothing keeps its mount; test_21b asks that.
- Player.log for the editor loads has no line about this (no warning, no exception).
- Not checked: what the aircraft carries in play (the replay does not record weapons).

## test_21b_exclusive_singles (reported from the Mission Editor)
Reported loadouts (12 aircraft plus the Player) were compared station by station with the saved keys and with the exclusion relation of the game data (`precludingHardpointSets`):
- Every station that was saved filled was shown filled with that mount, in all 12 aircraft: a hub station filled alone (CAS1 1, CAS1 2, Darkreach 0, FastBomber1 2, QuadVTOL1 0, UtilityHelo1 3, VTOLTrainer1 0) and a pair of stations that do not exclude each other (Darkreach, QuadVTOL1, VTOLTrainer1 1+2; FastBomber1 0+1; UtilityHelo1 4+5).
- The editor greys out (disables) exactly the stations the filled stations exclude. The greyed-out stations predicted from the game data matched the reported ones for all 12 aircraft (0 mismatches), in both directions of each exclusion.
- Together with test_21: when two stations that exclude each other are both filled in the file, every station of that exclusion group (including members that do not exclude each other) is shown empty. A single exclusive station, or members that do not exclude each other, load normally.
- Not checked: what the aircraft carries in play (the replay does not record weapons), and the result when only part of a group conflicts (for example Darkreach stations 0 and 1 filled, 2 empty).

## test_22a-d and example_units (all run; replays and Player.log read)
Reported: in 22d (no player aircraft) the user selected a faction twice (BDF and PALA), could not spawn either time, and the 3 jets crashed both times. The user also noted that the AI aircraft eject (pilot models with parachutes) rather than simply crashing. The replay shows each such aircraft only as "Has been destroyed"; NOBlackBox does not record the pilots or parachutes, and Player.log has no ejection line (its 30 "Setting parachute attached part to cockpit" lines are written at aircraft setup).

Findings (tools/check_ai_death.py):
- Lone AI aircraft die with nothing else in the mission: 22c (one AI Fighter1 plus the player) destroyed at 19.1 s; 22d (three AI Fighter1, no player) destroyed at 18.2-19.2 s in both runs. No missile, pilot or debris object appears; the log is silent. The player's presence, the number of aircraft and the AIAircraftLimit setting do not explain it (22a/22b below differ for another reason).
- The time is fixed, not the distance: death time is 18.8 / 18.5 / 18.8 / 19.0 s for start speeds of 150 / 200 / 250 / 250 m/s (tests 11, 15, 14, 16) while the path length flown differs (2.8, 3.4, 3.8 km).
- It is not loss of control: aircraft that died at 18-19 s in test_11/12 flew gently (maximum AOA 6-19 degrees, never above 20), while survivors reached AOA above 100 degrees. The lone aircraft in 22c banked to about 100 degrees at AOA 30 from 8 s, but that is not what separates the dead from the survivors.
- Skill 0, bravery 0 and 1, fuel 0.3, speed 100 and 400 m/s, headings east and south, altitudes 2500 and 12000 m and three distant locations did not remove the effect (22a, 22b), but 22a/22b are confounded: they contain a hostile Primeva fighter, and missiles (AAM-29, MMR-S3), flares and gunfire appear, so the armed Fighter1s were fighting. They lasted 56-64 s in 22a (AIAircraftLimit 16) and 30-35 s in 22b (limit 0); the unarmed CAS1 and Multirole1 in the same missions died at 18-19 s as in the lone tests.
- The survivors in test_11/12 explain the difference. test_11/12 contained the eight ships at x = -32500 (z -17000 to -11400) that Boscali owns. The aircraft that survived to the end of the replay (207 s) all fly to that spot: COIN, EW1, SmallFighter1, AttackHelo1, QuadVTOL1, VTOLTrainer1, and the player's Fighter1. Two of them (EW1 82 m, SmallFighter1 86 m from the Annex Class Carrier) stopped at deck height (21-22 m) and were then removed by the recorder with no destroyed message, which is what a landing looks like in these recordings; the VTOLTrainer1 was rolling at 10 m/s at deck height 41 m from it when the recording ended (and in test_12 it also stopped and was removed 86 m from it); the COIN, AttackHelo1, QuadVTOL1 and the player's Fighter1 were still flying 300-700 m from the ships (altitude 43-187 m) when the recording ended, so whether they landed is not shown. The ones that died at 18-19 s are the types that cannot land on a carrier: CAS1, Darkreach, FastBomber1, Multirole1, trainer, and the AI Fighter1; the UtilityHelo1 died at 34.9 s on its way, 30 km away, and the UFO at 20 s.
- In every test without a Boscali ship or airbase (14, 15, 16a, 16b, 17, 22), all AI fixed-wing aircraft died at about 19 s, including the types that survive in test_11.
- Reading: an AI aircraft with no orders flies to a friendly airbase it can land on; when there is none for it, its pilot ejects after about 19 s. The player's Fighter1 in test_11 flew to the carriers too and was not ejected. This reading fits all the data but has not been tested directly; test_23 does.

example_units (reported run, replay read): the player spawned in the FS-12 Revoker; the tank and truck came to rest at 95.1 m (heightmap 92.3 and 92.7; placed at 95.4 and 95.8), i.e. 2.8 to 3.1 m above the heightmap as the placement tests predicted; the patrol boat and destroyer floated at 2.6 and 7.5 m for the whole run; the AI Fighter1 was destroyed at 18.8 s like the others. The container does not appear in the replay (containers are not recorded).

## test_23a/23b (ships) and test_24a/24b/24c (native airbase), run and read
Method note: the recorder gives no landing or ejection event. Each aircraft's recording was classified (acmi_objects.fates, tools/check_ai_landing.py) as: destroyed (a "Has been destroyed" message; the user saw these as ejections), removed (a Visible=0.0 record and no destroyed message; seen when an aircraft stops at ground or deck level), stopped, or still moving when the recording ends. Pilots and parachutes are not recorded. Earlier summaries that said "alive" for the last two categories were wrong; the corrected numbers are below.

test_24 (13 AI aircraft starting 8 km east of Maris Airport; 24a entry exactly as the editor saved it, 24b only IsOverride/faction/UniqueName, 24c no airbases entry):
- 24c (control, 112.7 s): 11 destroyed at 18.2-20.6 s (UtilityHelo1 at 24.1 s); AttackHelo1 and QuadVTOL1 still moving at the end (8.7 and 11.3 km from the field), so their outcome is unknown.
- 24a (186.4 s): UtilityHelo1 destroyed at 24.9 s (as in the control). Six stopped at ground level 350-820 m from the field (speed 0.3-3.1 m/s, altitude 138-145 m, field ground about 136-139 m) and were then removed with no destroyed message: AttackHelo1, EW1, QuadVTOL1, SmallFighter1, VTOLTrainer1, trainer (six). FastBomber1 and Multirole1 were rolling at 9-37 m/s at altitude 141-145 m, 400 m from the field, when the recording ended. CAS1, COIN, Darkreach and Fighter1 were still flying (67-136 m/s, 222-392 m altitude, 2.2-4.1 km away): not enough recording to say whether they land.
- 24b (194.0 s): the same pattern with the minimal entry. UtilityHelo1 destroyed at 24.7 s. AttackHelo1, EW1, QuadVTOL1, VTOLTrainer1 and trainer stopped at ground level and were removed (the trainer 88 m from the field). COIN, FastBomber1, SmallFighter1, CAS1, Darkreach, Fighter1 and Multirole1 were still flying or rolling when the recording ended.
- So with the airbase owned by Boscali none of the 12 types other than UtilityHelo1 was destroyed (a recording of 186-194 s), against 10 of those 12 destroyed at 18-21 s in the control; the minimal entry is accepted and works like the full one. Insufficient: the four to seven aircraft still flying at the end (a recording of 300 s or more is needed to see whether they land).

test_23 (4 types at each of the 8 ship types; 23a with the 8 ships, 23b without; 307.2 s and 175.2 s):
- Fighter1: destroyed at 18.1-19.0 s in all 8 sites in both tests; the ships did not help.
- COIN: 23b 8 of 8 destroyed at 19-20 s; 23a 0 of 8 destroyed: 4 stopped at deck height (21 m) or sea level and were removed, 4 still moving at the end (307 s). They flew to carriers, in several cases 9-36 km from the ship they started beside (AssaultCarrier1 site: 96 m from its own ship).
- QuadVTOL1: 23a 4 stopped/removed at 12-22 m altitude 12-123 m from their own carrier or destroyer, 2 still flying at the end, 2 destroyed late (183.5 s at the Frigate, 221.4 s at the Corvette); 23b 3 of 8 destroyed at 120-136 s, 5 still flying at 175 s. So VTOLs also eject, but at about 2 minutes, with or without ships.
- UtilityHelo1: destroyed at 17.7-20.8 s at 5 of 8 sites in 23a (including all three carrier sites) and 15.3-19.6 s at 5 of 8 in 23b; the other 3 in 23a (Destroyer, Frigate, LandingCraft sites) stopped at 9 m altitude and were removed, 47-76 m from the Frigate and the Destroyer.
- Not shown: which ship types accept which aircraft types. Aircraft flew to other ships, and the matrix has one ship of each type, so only the cases landed within about 150 m of their own ship are attributable to that ship type.

## test_24a long run (631.5 s recording) and example_units rerun (171.4 s)
test_24a again, with a long recording (the user stayed in the mission and, as reported, crashed the player's aircraft on purpose; the player's Fighter1 is the only destroyed message that is not an AI aircraft, at 314.6 s):
- 10 of the 13 AI aircraft stopped on the ground 37-818 m from Maris Airport (speed 0.1-4.4 m/s, altitude 138-145 m) and were then removed with no destroyed message: AttackHelo1 (t 178 s), COIN (173), QuadVTOL1 (144), VTOLTrainer1 (154), CAS1 (266), FastBomber1 (277), Fighter1 (287), trainer (306), Multirole1 (323), Darkreach (349). So the types that were still flying at 186 s in the first run (CAS1, COIN, Darkreach, Fighter1) did land.
- UtilityHelo1 was destroyed at 26.4 s (again, as in 24b, 24c and the first 24a run), 5.4 km from the field, still flying at 147 m/s: it does not land at Maris and ejects.
- EW1 was destroyed at 87.5 s at (12935, 19136, 140 m), about 450 m from the field centre, moving at 51 m/s at ground level; the cause is not shown (the Vortex was 590 m away, a QuadVTOL1 366 m away at 247 m altitude). In the first run EW1 stopped and was removed at 179 s, so the outcome varies between runs.
- SmallFighter1 never landed in 631 s: every 120 s or so it descends to about 150-165 m altitude 0.7-1.3 km from the field and climbs out again to 270-600 m at 4.6-5.1 km (repeated go-arounds); still flying at the end (183 m/s). It was not ejected.
- Landing takes time: the first landings are at 144-178 s and the last at 349 s, because the aircraft start 8 km away and queue for the runway.

example_units (rerun, Maris Airport owned by Boscali, AI Fighter1 starting 8 km east at 2500 m): the AI Fighter1 was still flying at 171.4 s (last seen 6.1 km from Maris at 335 m altitude, 176 m/s), 8 times longer than the 18-19 s of the earlier example, with no destroyed message. The vehicles and ships recorded once at t = 1-2 s and stayed (they do not move). The player's Fighter1 was still flying at 171 s. The recording is too short to say whether the AI fighter lands.

## Test 25 (objective keeps AI flying; read with tools/acmi_check.py)
Details and the code mechanism: test_cases/block09_game_code/FINDINGS.md.
- 25b (no objective) and 25c (Reach Waypoints objective for Primeva): all five Boscali AI Fighter1 destroyed 18.4-19.0 s after the start.
- 25a (Boscali objective): the three armed aircraft kept flying toward the waypoint and circled it until 173.5 s, when all three were destroyed within 0.12 s, 16.9 s after the player aircraft passed the waypoint moving away (the moment the objective completes, per the code). The two empty-loadout aircraft were destroyed at 24.7 and 25.9 s (about 6 s later than in the controls; reason not traced).
