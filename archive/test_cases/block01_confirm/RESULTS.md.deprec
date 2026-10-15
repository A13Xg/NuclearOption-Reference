# Block 1 Confirm Values: Results

## Heartland-ConfirmValues (opened in the editor, reported)
| JSON field | Value written | Editor shows |
|---|---:|---|
| environment.timeOfDay | 6.5 | 6:30 |
| environment.timeFactor | 3.0 | 60x |
| environment.weatherIntensity | 0.25 | Scattered Cloud (scale: Clear > Scattered Cloud > Moderate Cloud > Overcast > Thunderstorm) |
| environment.cloudAltitude | 1000.0 | matches (1000) |
| environment.windSpeed | 12.0 | 43 km/h (12 m/s x 3.6) |
| environment.windTurbulence | 0.4 | 40% |
| environment.windHeading | 90.0 | 90 deg (EAST) |
| environment.windRandomHeading | 30.0 | 30 deg |
| environment.moonPhase | 7.0 | First Quarter (scale runs from No Moon to New Moon) |
| factions[Boscali].supplies Fighter1 / MBT1 | Count 5 / 12 | FS-12 Revoker x5, Spearhead MBT x12; every other type x1 |
| factions[Primeva].supplies Fighter1 / MBT1 | Count 7 / 3 | FS-12 Revoker x7, Spearhead MBT x3; every other type x1 |

Editor behavior: with both factions selected the Starting Supply panel is greyed with the error "Cant edit both factions because supplies are not equal"; selecting a single faction makes it editable.

## Not yet reported
Faction control labels and displayed values (15 fields per faction), slider minimums and maximums for environment and faction controls, time factor stops, moon phase stops.

## Heartland-ClampProbe (opened in the editor, reported; then re-saved without touching any control)
Result of the re-save: the saved file is identical to the generated file (field-by-field diff: 0 changes). The editor does not clamp or correct out-of-range values on load or save.

| JSON field | Value written | Editor shows |
|---|---:|---|
| missionSettings.playerStartingRank | 9 | 6 (max) |
| missionSettings.rankMultiplier | 3.0 | 200% (max) |
| missionSettings.successfulSortieBonus | 3.0 | 200% (max) |
| missionSettings.nuclearEscalationThreshold | 2000 | 2000 (slider 1/3 along, consistent with a 0-6000 range) |
| missionSettings.strategicEscalationThreshold | 1000 | 1000 (slider 1/6 along, consistent with a 0-6000 range), below the tactical value |
| missionSettings.minRankTacticalWarhead / minRankStrategicWarhead | 9 / 8 | 6 (max) / 6 (max) |
| missionSettings.wrecksMaxNumber | 999 | 300 (max) |
| missionSettings.wrecksDecayTime | 99.0 | 30 min (max) |
| environment.timeOfDay | 30.0 | 24:00 (max) |
| environment.timeFactor | 99.0 | 60x (max) |
| environment.weatherIntensity | 2.0 | Thunderstorm (max) |
| environment.cloudAltitude | 99999.0 | 99999 m |
| environment.windSpeed | 999.0 | 3596 km/h |
| environment.windTurbulence | 5.0 | 500% |
| environment.windHeading | 400.0 | 400 deg, pointing north-east |
| environment.windRandomHeading | 400.0 | 400 deg |
| environment.moonPhase | 99.0 | New Moon (max) |

Control behavior (reported): moving the Strategic Nuclear Threshold slider snapped it up to the tactical value (2000) immediately; the rule is enforced when a control is moved, but the loaded and re-saved file kept strategic 1000 below tactical 2000. Some displays saturate at the control maximum (rank, multiplier, sortie bonus, minimum rank, wrecks, decay, time of day, time factor, conditions, moon phase); others show the raw value (cloud height, wind speed, turbulence, wind direction, random heading).

## Heartland-FactionLabels (opened in the editor, reported)
Both factions were set to identical values. Prevent Players Joining Faction and Prevent Players Donating Vehicles were unchecked.

| JSON field | Value written | Editor label | Shows | Slider position |
|---|---:|---|---|---:|
| startingBalance | 3333.0 | Faction Starting Balance | $3.33b | ~57% |
| regularIncome | 41.0 | Player Regular Income | $41.0m | ~63% |
| excessFundsDistributePercent | 0.61 | Distribute Excess Funds | 61% | ~60% |
| playerJoinAllowance | 777.0 | Player Allocation on Join | $777.0m | ~78% |
| killReward | 6.3 | Kill Reward Multiplier | 630% | ~63% |
| playerTaxRate | 0.37 | Contribution Amount | 37% | ~38% |
| airSkillMultiplier | 1.31 | Aircraft Skill Multiplier | 1.3 | ~65% |
| surfaceSkillMultiplier | 1.47 | Surface Units Skill Multiplier | 1.5 | ~72% |
| startingWarheads | 23 | Starting Nuclear Warheads | 23 | ~46% |
| reserveWarheads | 17 | Warheads to keep in reserve | 17 | ~35% |
| reserveAirframes | 5 | Airframes to keep in reserve | 5 | ~82% |
| extraReservesPerPlayer | 3 | Additional airframes reserved per player | 3 | ~50% |
| AIAircraftLimit | 11 | Active AI aircraft | 11 | ~68% |
| reduceAIPerFriendlyPlayer | -1.2 | Reduce AI Aircraft per friendly player | -1.2 | ~17% |
| addAIPerEnemyPlayer | 2.2 | Add AI Aircraft per enemy Player | 2.2 | ~72% |

Money values are stored in millions of dollars. Slider positions are not proportional to the value, so several sliders are not linear.

## Follow-up readouts (reported)
- Heartland-FactionLabels: time factor written as 2.0 shows 30x. A new blank mission (stored 0.0) shows 1x. With the earlier readings (-2.0 shows 0x, -1.0 shows 0.5x, 3.0 shows 60x), five of the six stops are confirmed; the sixth (10x) is the only stop left, between 1x and 30x.
- Faction camera (both factions): the control shows 0,0,0 / 0,0,0 with the checkbox unchecked, matching the mission-level camera control.
- Restrictions: none set in this mission.
