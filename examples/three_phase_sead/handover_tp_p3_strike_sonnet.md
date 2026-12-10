# Handover: tp_p3_strike_sonnet (Mission 3, Strike)

Verification: PASS. INTENT 15/15 (2 waived). RELIES ON: nothing untested. Not played in the game; nothing is claimed to work until played.

## What it does
1. T+20 s: top-right message "Strike flight: bunkers x3, valley. One Boltstrike on site." and reveal of the bunkers and the Boltstrike.
2. `Strike brief` pop-up (STRIKE, button Acknowledge), chained after the message.
3. `Destroy the bunkers` (objective, starts after the click): all 3 bunkers destroyed, then a message.
4. `Strike complete` pop-up (Acknowledge); its click ends the mission in Victory.
5. Defeat timer: 1200 s (20 min).

## Units (all Primeva, 4 total)
3 `ammunitionBunker` (cluster `Bunkers`, near (2000,-19000), grid Jj82, ground 132 m) and 1 `RadarSAM1` Boltstrike (`Valley SAM`, hold true, placed about 750 m east of the cluster centre). BLUFOR: none. Player: Boscali with no pre-spawned aircraft; spawns at Maris Airport (Boscali) and requisitions. Agrapol Airbase is Primeva's. Boscali has startingBalance 5000, playerJoinAllowance 1225 (the editor's maximum), playerStartingRank 6.

## Substitutes and deviations
- "Spawns on the ground at Maris in a bomber": no aircraft is pre-placed (a ground start is untested, `unk.ground-start`); the player buys the bomber at Maris. This is why INTENT `player.faction` and `difficulty` are waived (the verifier rates nothing without a fixed aircraft).
- Reveal: plan says "reveal all units", the owner's prompt says "ONLY reveal the bunkers". I followed the plan (bunkers plus Boltstrike). Change by dropping "Valley SAM" from the reveal.
- Funds: the plan wants "enough for a bomber"; the join allowance is capped at 1225 ($1.2b, editor range) which covers an Alkyon AB-4 ($390m).
- Boltstrike is a threat, not an objective. It is close to the bunkers (about 600 m), so the RAM-45s will shoot down guided missiles; use bombs.

## Playability and unknowns
- No PLAYABILITY findings (no aircraft, so rounds and threats are not rated). Difficulty not rated.
- Whether the purchase menu actually offers the AB-4 and that the player can afford it is untested (`unk.economy`).
- Not played: the pop-up chain (message, dialogue, objective, dialogue, Victory) needs a click on each Acknowledge.
- Rearm: Maris Airport munitions bunkers (300 m); no airbase refuels.
- The mission assumes missions 1 and 2 succeeded; it has no link to them.

## Paths
- Spec: work/tp_p3_strike_sonnet.spec.json (copy at work/tp_p3_strike_sonnet/spec.json)
- Mission JSON: work/tp_p3_strike_sonnet/tp_p3_strike_sonnet.json
- Briefing: work/tp_p3_strike_sonnet/briefing.html (standard variant, fits one sheet)
- Installed: %USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p3_strike_sonnet and exportedMissions/tp_p3_strike_sonnet/
