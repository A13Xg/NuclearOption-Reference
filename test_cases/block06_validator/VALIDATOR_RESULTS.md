> Historical: the tables describe the first version of the rules; the revision section at the end and `test_cases/block10_review/` describe the current ones.

# Validator regression (tools/validate_mission.py)

`python tools/test_validator.py` runs 299 checks: editor saves, one-defect-at-a-time synthetic missions, malformed input, terrain edges, and the generated test missions below. This file records what the generated missions show.

## Missions that must be clean
All editor-saved missions (block01_editor_saves, block01_confirm except ClampProbe, examples/) and examples/heartland-units.json: no errors, warnings, range warnings or unverified notes. The ExtremeHigh/ExtremeLow/ClampProbe editor saves carry out-of-range values on purpose: ok, with range warnings (and the reversed-threshold warning for ClampProbe).

## Rule levels against the game
| Rule | Level | Game result it rests on |
|---|---|---|
| loadout-key-in-station-options | error | test_14 probes B, C, G, I: station left empty |
| loadout-exclusive-stations | error | test_21 and test_21b (Mission Editor): filling stations that exclude each other shows the whole group empty; single stations and non-conflicting pairs load; the relation predicted the greyed-out stations of 12 aircraft with 0 mismatches |
| loadout-no-disabled-mounts | error | test_16a/16b/17 log: "disabled or blocked" for all 11 disabled mounts; predicted counts 20/22/42 matched |
| loadout-event-mounts-need-event-content | error | test_17 log: AIR-2 Genie blocked when allowEventContent false (9 of 9), loaded in 16a/16b |
| aircraft-event-content | error | test_11 (UFO absent), test_12 (UFO present), test_17 (4 UFO absent) |
| unit-type-in-registry | error | test_03/05/06: `Spearhead` (display name) did not spawn; test_11: RadarContainer1/SAMTurret1 did not spawn; first test_13 run: pilotDismounted as a container aborted mission start |
| vehicles-not-buried | error | test_15: -3, -10, -30 m vehicles fell through; test_04: the only vehicle placed below the heightmap (-22 m) fell and was destroyed at 9.8 s |
| destroyer-in-water | error | test_15: 4 of 4 destroyers on land destroyed |
| vehicles-not-over-water | error | test_20: 5 of 5 vehicles over water vanished at spawn |
| vehicles-clear-of-terrain, vehicles-clear-of-coast, ships-clear-of-land | warning | test_15 and test_20 (see below, and block07_runs/RESULTS.md) |
| loadout-length-matches-stations | warning | test_14 probes D, E, F, I |
| ai-aircraft-need-friendly-airbase | warning | test_11/12, 22, 23, 24 (block07_runs/RESULTS.md): ejection at 18-21 s without an airbase; landing with one; ships help only some types |
| nuclear-thresholds-ordered, joinable-faction-required | warning | editor behaviour only (block01_confirm: slider snap, saved file kept reversed values; new-mission dialog) |
| factions-boscali-and-primeva, faction-supply-types-known, faction-restricted-aircraft-known, unique-names, units-inside-map-grid | warning | precautions; the game's behaviour is not checked |

## Generated missions
| Mission | Errors | Warnings |
|---|---|---|
| test_13 | none | none |
| test_14 | key-in-station: probes B, C, G, I | length: probes D, E, F, I |
| test_16a / 16b | disabled mounts on 17 / 20 aircraft; exclusive stations on 36 / 26 aircraft | none |
| test_17 | disabled mounts (33), event mounts (13), UFO (4) | none |
| test_11 | UFO; RadarContainer1, SAMTurret1; 40 vehicles buried | 41 vehicles below +3 m |
| test_12 | RadarContainer1, SAMTurret1; 40 vehicles buried | 41 vehicles below +3 m |
| test_04 | 1 vehicle buried (the one the replay shows destroyed at 9.8 s) | 1 |

## test_15 against the replay (56 vehicles, 18 ships)
Lost = destroyed, or (vehicles) final altitude more than 5 m below the heightmap.
| | lost | fine |
|---|---|---|
| vehicles flagged by the error rule | 4 | 0 |
| vehicles not flagged | 4 | 48 |
| ships flagged by the error rule | 4 | 0 |
| ships flagged only by the warning rule | 1 | 7 |
| ships not flagged | 0 | 6 |

- Every vehicle and ship the error rules flag was lost. The 4 lost vehicles that are not flagged: three at the sloping site (31500, -29000) that fell 174-206 m although placed 3 m above the heightmap, and one HLT-R destroyed at 148 s (not a placement effect).
- The ship warning flags 5 lost and 7 surviving ships. The surviving ones are the patrol boat (not destroyed on land) and a destroyer exactly 100 m offshore, where the 100 m disc touches the coast. The lost one it adds is the destroyer 30 m offshore.
- A footprint margin (highest heightmap point within 10-80 m of the unit plus 3 m) catches 7-8 of the 8 lost vehicles but flags 21-41 of the 48 good ones, so it was not adopted.
- test_04 shows the heightmap error directly: seven vehicles placed 28-163 m above the heightmap settled between 13 m below and 21 m above it.

## Notes
- Correction (pause point 2026-10-08): test_06 never ran; only test_04 and test_05 spawned vehicles without those fields.
- Faction-control ranges (reserveAirframes maximum 6 and the others) are the editor's. the older tests (test_01 to test_10) carried reserveAirframes 10 and the game loaded and ran them, so these ranges are reported as warnings, not errors.
- test_04 and test_05 vehicles carry no CaptureStrength / CaptureDefense and spawned; the schema makes those optional for vehicles.
- Objectives, outcomes, airbases, missiles and pilots are not covered (see README).

## Revision after the full review (summary in test_cases/block10_review/OPUS_REVIEWS.md)
Everything above describes the first version of the rules. The review changed these results:
- The suite had 608 checks at this point (299 before the revision); it now has 719 (`tools/test_validator.py`) plus 33 for the other tools (`tools/test_tools.py`). Mutation testing a scratch copy: the revision's 41 mutations were all caught after boundary, narrow-strip, name-list and pinned-set cases were added; the pause-point pass used 36 mutations on the current rules (thresholds, radii, rule levels, registry flags, the AI landing and spawn helpers, the objective-start logic): the first run left 8 survivors, which were closed with new tests; the one that remains (`if n in objs` in `started_objectives`) is an equivalent change.
- vehicles-not-over-water now errors where the heightmap reads 7 m or less (the 10 vehicles that vanished in test_20: 5 over water and 5 at 2.9-6.4 m); the vehicles that spawned read 7.6 m or more.
- destroyer-in-water also errors for land within 30 m (the destroyer 30 m offshore was destroyed in test_15 and test_20).
- The AI-airbase rule counts only the five ship types that register as airbases and only airbase names that exist on the map (and only on maps where an entry was run); a second rule flags the (aircraft type, ship type) pairs that were not seen (registries/ai-ship-landings.json).
- Loadout rules: unknown keys are an error (the log says "Could not find"); a wrong length, a real key on another station and exclusive stations are warnings (the editor was seen to pad, empty or show empty; the game's own handling is unobserved).
- "test_04 shows the heightmap error directly" used the vehicles placed 28-163 m above the heightmap; the Linebreaker IFV with a single record at 180 m (heightmap 145.6 m, +34 m) lies outside the quoted -13 to +21 m. Single-record altitudes are unreliable.
- test_04's JSON and TEST_NOTES were edited on 2026-10-06 (a Multirole1 loadout fix) after the replays were recorded; the vehicles were not changed.
