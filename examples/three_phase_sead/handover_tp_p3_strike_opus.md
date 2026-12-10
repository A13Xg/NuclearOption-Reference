# Handover: tp_p3_strike_opus (Three-phase SEAD, Mission 3, Strike)

**Status:** builds and verifies PASS, INTENT 21/21 (2 waived, below), RELIES ON: nothing untested listed by the build. Briefing rendered (variant auto, which chose standard), fits one sheet. Installed. Not played: nothing is claimed to work in the game yet.

## Files
- Spec: `work/tp_p3_strike_opus.spec.json` (copy in `work/tp_p3_strike_opus/spec.json`)
- Mission: `work/tp_p3_strike_opus/tp_p3_strike_opus.json`
- Briefing: `work/tp_p3_strike_opus/briefing.html` (words in `work/tp_p3_strike_opus/brief.json`)
- Installed: `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p3_strike_opus` and `exportedMissions/tp_p3_strike_opus/`

## What it does
1. Start: the player joins Boscali at Maris Airport (Boscali) with no placed aircraft and buys one. Starting rank 6, join allowance $1.2b (editor maximum is 1225), Boscali faction balance $3.0b. FastBomber1 (rank 6, $390m) and Darkreach (rank 5, $225m) are both within rank and funds. No restrictions are set.
2. T+20 s, "Strike tasking": reveals the 3 bunkers and the Boltstrike, then a top-right message "HAMMER 1-1, strike tasking: bunkers x3, valley Jj82. One Boltstrike active."
3. "STRIKE - bunkers x3" pop-up (title STRIKE, button Acknowledge). The click starts the phase.
4. "Destroy the bunkers" (the only target objective, visible): all 3 bunkers. On completion: top-right message "bunkers x3 destroyed. Valley clear. RTB."; a hidden event stops the 20 min deadline at once.
5. "Strike complete" pop-up (button Acknowledge). The click gives Victory (+3 s).
6. "Strike deadline": a hidden 1200 s timer, message "strike window closed. Abort.", Defeat (+3 s).

## Units
- Boscali: none placed (player buys an aircraft). Airbase: Maris Airport.
- Primeva: 4. A `cluster` of 3 `ammunitionBunker` (radius 150) at about (2000, -19000), Jj82, ground 132 m, relief 0-4 m. 1 `RadarSAM1` Boltstrike, `hold: true`, at (2750, -16500), Jg82, ground 85 m, 2.5 km north-east of the cluster (towards Maris). Airbase: Agrapol Airbase. Buildings do not move.

## Deviations, substitutes and choices
- **Event id "STRIKE - bunkers x3"**: the plan's text "STRIKE: bunkers x3." cannot be an event id (no colons allowed). The pop-up's title and body carry the text instead.
- **Reveal**: the plan (owner-validated) says "Reveal all units", so both the bunkers and the Boltstrike are revealed. The owner's prompt note said "on the 3rd mission ONLY reveal the bunkers". If the prompt note is what you meant, drop `Boltstrike` from the reveal action.
- **Deadline stop**: destroying the bunkers stops the timer, from a separate hidden event, so a slow click on the final pop-up cannot turn success into Defeat. The briefing shows a 20:00 mission limit.
- **Primeva `AIAircraftLimit: 0`** and `preventJoin: true`: I added these so Agrapol does not launch fighters the plan did not ask for (a faction with no supplies still relaunched a Fighter1 in one run). Faction economy and AI limits are `unk.economy`. The build does not list this under RELIES ON, but it is untested.
- **Funds and rank**: the build does not flag it, but whether the purchase menu respects the join allowance and rank as expected is part of `unk.economy`.
- **Difficulty**: I first wrote the intent as normal-hard. The verifier rates the mission EASY (one Boltstrike, no aircraft), so the intent now says easy-normal. The plan fixes the content, so I did not add threats to make it harder.

## Waived intent items
- `player.faction`: no aircraft is placed, so the comparison reads no faction. The player joins Boscali at Maris.
- `playable.threats`: the straight line in crosses about 8 km of the Boltstrike's 15 km reach. That threat is what the plan asks for.

## Playability findings left in
- **threats**: as above. Standoff weapons (ALM-C450, 2-1000 km) avoid the reach, but the RAM-45s can shoot down guided rounds, so the briefing says fire in pairs.
- **support**: to rearm, land at Maris and stop within 300 m of its munitions bunkers. It costs funds. Nothing refuels, but the round trip is about 80 km, so a bomber should not need fuel.
- **Hardness**: the bunkers are armour tier 8 (resistant to bombs and missiles). How many hits each needs is `unk.weapon-vs-armour`. The feasibility check cannot count rounds because no player aircraft is placed.
- Distance: Maris to the cluster is about 40 km (bearing 196). 20 minutes includes buying, taxi and takeoff.

## Watch for in play
- Whether the bomber purchase is offered at Maris with these funds and rank.
- Whether the Boltstrike intercepts cruise missiles and how many rounds each bunker takes.
- Whether the "STRIKE - bunkers x3" pop-up appears while the player is still in the purchase or spawn screen (the phase starts only on its click).
- Whether Agrapol launches any aircraft despite `AIAircraftLimit: 0`.
