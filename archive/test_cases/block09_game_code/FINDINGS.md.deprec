# Why AI pilots eject: research and code scan

Game version 0.34.1. Assembly-CSharp was decompiled locally with ilspycmd into a temp folder outside this repo; the decompiled source is not kept here. The notes below name classes and paraphrase their logic.

## Web research (what was found, and how far it can be trusted)
- nuclearoption.wiki.gg/wiki/Development (patch notes): ejection fixes only, for example 0.31.1 "Rear seat pilots now eject first", 0.31.2 and 0.34.1 "Fixed cases of AI pilots not disembarking if crash landed while attempting to abort landing", 0.34 "AI pilots aim for runway touchdown point slightly beyond threshold". Nothing about when an AI pilot decides to eject.
- Search-engine summaries of Reddit and Steam threads (the pages could not be fetched: TLS error). One says an AI aircraft ejects when there is "no airbase to land at", with an unverified mention of a "fear level". Another says enemy aircraft bail out right after the mission loads unless the faction has an objective, for example one of type Reach Waypoints. The word "fear" does not occur in the game code; the rest matches the code below.

## Code
1. `AIPilotCombatModes` is the state of an AI fixed-wing pilot in the air. Once a second its "no target" mode adds 1 to `timeWithoutTarget`. When that is above 15 and there is no missile alert, the pilot switches to the landing state (`AIPilotLandingState`). Earlier in the same mode: if there is no enemy contact, the aircraft is not out of ammo and `MissionPosition.TryGetClosestPosition` finds a position, the destination becomes that position and `timeWithoutTarget` is reset to 0. With too little fuel and an airbase known, it also switches to the landing state.
2. `MissionPosition.TryGetClosestPosition` returns the position of the nearest active objective of the aircraft's own faction (`MissionRunner.activeByFaction`) that implements `IObjectiveWithPosition`: CaptureAirbase, DestroyUnits, ReachUnits and ReachWaypoints. An objective becomes active only when a `StartObjective` outcome starts it (`MissionRunner.AddActiveObjective`).
3. `AIPilotLandingState.LandingState_SearchAirbase` builds a `RunwayQuery` (minimum size = the aircraft's take-off distance, or its length for vertical landers; landing speed scaled by mass; tail hook if the weapon loadout includes one), asks the aircraft's own `FactionHQ.GetNearestAirbase`, then `Airbase.RequestLanding`. If no runway comes back it calls `StartEjectionSequence()` and clears the pilot state: the pilot ejects.
4. `FactionHQ.TryGetNearestAirbase` looks only at that faction's airbases and keeps those where `Airbase.IsSuitable(query)` holds. `Runway.IsSuitable`: the runway type must allow landing, the runway must be level, and its length must exceed the size needed. An arrestor-wire runway (a carrier) accepts any aircraft with a tail hook; otherwise it needs (landing speed minus ship speed) squared divided by 12 to be below the runway length. Vertical landing points are tested by size (helicopters and VTOLs).
5. Other ejection triggers in the AI code, separate from the above: below sea level; stationary on the ground with radar altitude under 1 m (under 5 m while joining the pattern); flying backwards above 40 m radar altitude; more than 12 percent of parts detached; stopped on the runway for more than 10 s after touchdown.
6. A `RemoveUnit` outcome also ejects the pilots when it removes an aircraft.

## What this explains in our recordings
- Ejection 18-21 s after spawn with no airbase: about 3 s of start-up plus a little over 15 s of "no target", then the landing state finds no airbase for the faction and ejects. Skill, bravery, fuel, speed, altitude and heading do not enter this chain, as measured.
- An airbase owned by the faction (an `airbases` entry) or a ship the aircraft can land on supplies the runway. A fighter without a tail hook fails the carrier test, which fits the Fighter1 never landing on a ship; destroyers and frigates offer vertical landing points, which suit helicopters and VTOLs.
- Helicopters and VTOLs use separate states (`AIHelo*`) that also contain ejection calls; their later ejections (120-136 s) were not traced.
- Not explained: the utility helicopter ejecting at 25 s beside Maris, the EW1 destroyed on the ground, the SmallFighter1 go-arounds.

## Prediction and test (result below)
From points 1 and 2: an active objective with a position for the aircraft's faction should stop the ejection even with no airbase, for aircraft that still have ammo. test_25a (Boscali Reach Waypoints objective), test_25b (control) and test_25c (the objective belongs to Primeva) test it.

## Result of test_25 (recordings read with tools/acmi_check.py; all three missions loaded without errors in Player.log)
| Test | Armed Boscali AI (3) | Empty-loadout Boscali AI (2) |
|---|---|---|
| 25b no objective (control) | destroyed 18.4-18.8 s | destroyed 18.4-19.0 s |
| 25c objective belongs to Primeva | destroyed 18.4-19.0 s | destroyed 18.8-19.0 s |
| 25a Boscali Reach Waypoints objective | flew on, circling the waypoint at (-30000, -5000), until 173.5-173.6 s | destroyed at 24.7 and 25.9 s |

- Prediction confirmed for armed aircraft: an active objective with a position for the aircraft's own faction stops the ejection with no airbase; one for the other faction does not.
- Unplanned second confirmation in 25a: all three armed aircraft ejected within 0.12 s of each other at 173.5 s. In the code a Reach Waypoints objective is completed only by a player aircraft of that faction that is inside the range (and moving away unless completeOnEnterRange is true). The player aircraft (80) passed 83 m from the waypoint and was moving away at 156.7 s; the AI ejected 16.9 s later, which matches the 15 s no-target counter (it switches state when the counter exceeds 15) after the objective stopped supplying a position. The completion time is inferred from the player track and the code; the replay does not record objective state.
- Empty-loadout aircraft were not saved, as predicted, but ejected about 6 s later than in the controls (24.7 and 25.9 s against 18.4-19.0 s). Likely cause, from the code: `outOfAmmo` is true if the aircraft has no weapon stations or any station has no ammo, and it is computed only in the target assessment, which runs on a 5 s interval. Before the first assessment it is false, so the position from the objective still resets the counter; once an assessment marks the aircraft out of ammo the counter starts from 0 and needs 16 ticks, which puts the ejection at about 21-26 s. The timing fits but the interval phase was not measured.
- Sufficiency: all AI aircraft in 25b and 25c and the five AI aircraft in 25a have a recorded fate (destroyed message). The player aircraft is not part of the claims (25a still moving at 186.9 s; 25c destroyed at 63.8 s, reason not recorded). Pilots and ejections are not in the recording: "destroyed" at these times is read as the ejection from the earlier runs, where it was matched against the game code.
- Consequence for a mission: AI fixed-wing aircraft need either a friendly airbase/suitable ship or an active objective with positions; the objective must be started by a StartObjective outcome, and a Reach Waypoints objective needs a player to reach it, so once it completes the AI will eject unless something else supplies a target or position.

## Objective and outcome vocabulary found (for the objectives block)
- ObjectiveType: None, DestroyUnits, ReachUnits, ReachWaypoints, WaitSeconds, CaptureAirbase, DialogueBox, CompleteOtherObjective, SpotUnit, CrashAircraft, SuccessfulSortie.
- OutcomeType: None, StartObjective, StopOrCompleteObjective, ShowMessage, GiveScore, SpawnUnit, RemoveUnit, RevealUnit, EndGame, ModifyAirbase, ModifyEnvironment, ModifyFaction.
- Every objective has UniqueName, Faction, DisplayName, Hidden and Outcomes (a list of outcome UniqueNames), and the JSON gets a leading `Type`. Outcomes are the objects of the top-level `outcomes` array, each with a leading `Type` and a `UniqueName`.
- ReachWaypoints adds completeOrder (CompleteAny, CompleteAll, InOrder, CompleteSome), completeSomePercent, completeOnEnterRange and waypoints (a list of {Position, Range}). StartObjective adds objectivesToStart (a list of objective UniqueNames).
