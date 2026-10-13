# Session 5: what the Mission Editor itself writes (editor saves, no replay needed)

The owner saves three missions from the Mission Editor into the game's Missions folder; the files are read as shape evidence (they are editor-written, so they count as evidence under the project's rules) and copied here as `editor_saved/`.

1. `e1_untouched`: a new Heartland mission with one aircraft, one vehicle and one ship placed and nothing opened: shows which fields the editor writes for a unit nobody edited (savedLoadout, waypoints, holdPosition, skill, capture fields).
2. `e2_objectives`: one objective of each type that has no editor-written example (ReachUnits, CrashAircraft, SuccessfulSortie) with default values, and a RevealUnit outcome.
(The editor offered no way to mark a building indestructible or to put cargo in a container; the road and the sea lane the owner drew are in `missionSettings.missionRoads` and `missionSeaLanes`.)
3. `e3_world`: a native airbase set to Neutral, a custom airbase with a runway (and a vertical landing point or service point if the editor offers them), a road and a sea lane, a building marked indestructible, a container with cargo.
