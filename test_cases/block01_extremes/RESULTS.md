# Block 1 Extremes: Results

Method: Heartland-ExtremeLow and Heartland-ExtremeHigh were generated with every numeric setting far outside its control limits. Each control was dragged off its end and back to its end in the editor (or typed), then the mission was saved in place. Saved files were diffed against the generated ones.

## Saved limits
| JSON field | Low saved | High saved |
|---|---:|---:|
| missionSettings.playerStartingRank | 0 | 6 |
| missionSettings.rankMultiplier | 0.0 | 2.0 |
| missionSettings.successfulSortieBonus | 0.0 | 2.0 |
| missionSettings.nuclearEscalationThreshold | 0.0 | 6000.0 |
| missionSettings.strategicEscalationThreshold | 0.0 | 6000.0 |
| missionSettings.minRankTacticalWarhead | 0 | 6 |
| missionSettings.minRankStrategicWarhead | 0 | 6 |
| missionSettings.wrecksMaxNumber | 0 | 300 |
| missionSettings.wrecksDecayTime | 0.0 | 30.0 |
| environment.timeOfDay | 0.0 | 24.0 |
| environment.timeFactor | -2.0 (shows 0x) | 3.0 (shows 60x) |
| environment.weatherIntensity | 0.0 | 1.0 |
| environment.cloudAltitude | 500.0 | 4000.0 |
| environment.windSpeed | 0.0 | 20.0 |
| environment.windTurbulence | 0.0 | 1.0 |
| environment.windHeading | 79.75092 | 279.996216 (dial; clicked at the position of the original 999 / -999 value, so these are not limits) |
| environment.windRandomHeading | 0.0 | 180.0 |
| environment.moonPhase | -1.0 (No Moon) | 28.0 (New Moon) |
| factions[].startingBalance | 0.0 | 10000.0 |
| factions[].playerJoinAllowance | 0.0 | 1225.0 |
| factions[].playerTaxRate | 0.0 | 1.0 |
| factions[].regularIncome | 0.0 | 100.0 |
| factions[].excessFundsDistributePercent | 0.0 | 1.0 |
| factions[].killReward | 0.0 | 10.0 |
| factions[].airSkillMultiplier | 0.0 | 2.0 |
| factions[].surfaceSkillMultiplier | 0.0 | 2.0 |
| factions[].startingWarheads | 0 | 50 |
| factions[].reserveWarheads | 0 | 50 |
| factions[].reserveAirframes | 0 | 6 |
| factions[].extraReservesPerPlayer | 0 | 6 |
| factions[].AIAircraftLimit | 0 | 16 |
| factions[].reduceAIPerFriendlyPlayer | -2.0 | 3.0 |
| factions[].addAIPerEnemyPlayer | 0.0 | 3.0 |

## Supplies
- Extreme Low: Fighter1 Count was set to -5; subtracting below 1 in the editor removed the Fighter1 row entirely (57 rows left in both factions). A supply row exists only for counts of 1 or more.
- Extreme High: Fighter1 Count 9999 was written and stayed 9999 (58 rows); no upper cap showed up in this test (the control may not have been touched).

## Editor behavior (reported)
- Opening the extreme missions showed raw out-of-range values on most controls (999, negative values).
- Moving the first environment control (time of day) and returning it to its end reset the other environment controls to their limits at once (0x, Clear, 500 m, 0 km/h, 0%, wind direction, 0 deg, No Moon).
- Both wind direction controls were set by clicking the dial at the position of the original value.

## Follow-up (Heartland-ExtremeHigh re-saved)
- Supplies: Fighter1 Count raised with the + button from 9999 to 10002 in both factions and saved as 10002. No upper cap appeared at that count.
- Wind direction: dial set to due north (reported 0 deg) saved as 0.19782351. Dial values seen: 0.198 (north), 79.75 and 279.996 (clicked at the positions of -999 and 999). The upper end of the dial (just west of north) was not tested; 360 is assumed from the circular dial.
