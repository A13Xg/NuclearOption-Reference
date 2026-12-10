# Handover: tp_p3_strike_haiku (block 3, Strike)

Status: **verification PASS, intent 17/17, briefing fits one sheet. Not played in the game; nothing here is claimed to work until it has been flown.**

## Paths
- Mission JSON: `work/tp_p3_strike_haiku/tp_p3_strike_haiku.json` (built from `work/tp_p3_strike_haiku.spec.json`)
- Briefing: `work/tp_p3_strike_haiku/briefing.html` (copied to `exportedMissions/tp_p3_strike_haiku/briefing.html`)
- Installed folder (game): `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p3_strike_haiku`
- Local export: `exportedMissions/tp_p3_strike_haiku/`
- Friction report: `examples/three_phase_sead/friction_tp_p3_strike_haiku.md`

## What the mission does
Phase 1 (one phase, the bunkers):
1. T+0: Valley contacts revealed (the bunker cluster and the Boltstrike).
2. T+20 s: top-right message "STRIKE: bunkers x3.", then the `Acknowledge` pop-up "STRIKE" with the tasking.
3. Objective "Destroy the munitions bunkers": all three bunkers destroyed. A top-right message follows.
4. The "Strike complete" pop-up (`Acknowledge`) ends the mission in Victory.
5. Defeat at T+1200 s (20 minutes): "Strike window closed. Bunkers still standing."

Player: Boscali, `FastBomber1` (Alkyon AB-4) on the ground at Maris Airport, heading about 196 degrees towards the valley (about 40 km). Loadout: two GPO-2P Auger x4 bays, one ARAD-116 x2 wing pylon, one IRM-S2 internal. Player rank 6, Boscali join allowance 800 (both my picks, see below).

Units per side:
- BLUFOR: 1 (the player's FastBomber1).
- OPFOR (Primeva): 4 = 3 `ammunitionBunker` (cluster, radius 150, grid Jj82, ground 132 m) and 1 `RadarSAM1` Boltstrike (`Valley SAM`, about 2 km east of the cluster, `hold: true`).
- Primeva has `preventJoin`. Agrapol Airbase is Primeva's (landing place, per the plan; no AI aircraft are scripted).

## Substitutes and choices
- **Player aircraft:** the owner allowed any aircraft to be requisitioned, so I started the player in a bomber, `FastBomber1`. Its rank 6 and $390m are covered by the rank setting and join allowance. `SFB-81 Darkreach` is the listed alternative in the briefing.
- **Ground start at Maris:** the player spawn at Maris for Boscali is verified by a purchase (registries). The ground start of a `FastBomber1` from a spec is not separately tested (`unk.ground-start`, and the build flags `unk.player-aircraft-types`).
- **Reveal:** the plan says "Reveal all units" (the bunkers and the Boltstrike). The owner's prompt says "ONLY reveal the bunkers" for mission 3. **Open conflict**: I followed the validated plan. Remove `"Valley SAM"` from the `reveal` in "Valley contacts" for bunkers only.
- **Difficulty:** `easy` and `normal` in the intent. The tool rates the hardest objective "about EASY" (one Boltstrike, one layer). If the owner wants more threat, add a second Boltstrike or move it closer.
- **Clock:** the 20-minute Defeat timer is a plain mission clock. A phase event does not stop it (that would make it a task deadline).

## RELIES ON and playability findings left in
- `unk.player-aircraft-types`: FastBomber1 as the player's aircraft (the build's entry, see above).
- **Not in the build's RELIES ON, but untested:** the GPO-2P Auger penetrator against a tier-8 munitions bunker. `unk.weapon-vs-armour` says a 500 kg bomb destroyed a tier-8 shelter, while AGM-1 at tier 7 did not destroy a tier-8 bunker. This is the mission's core kill, so test it first.
- Threat: the straight line from start to the bunkers spends about 5 km inside the Boltstrike's coverage (RAM-45, 16 rounds). Point defence can shoot the player's guided rounds down; the ARAD-116 is aimed at the radar, which should help.
- Support: rearm is available at Maris Airport's munitions bunker (about (12892, 20310), grid Fj92), paid from the player's funds. No refuelling point exists: a long sortie cannot be refuelled. Place an MSV Fuel Tanker (`Truck2-FT`) beside the rearm point if sorties are long (the build suggested this).
- Funds: the join allowance (800) and the loadout cost were not checked by any tool.

## Briefing
Written and rendered: `work/tp_p3_strike_haiku/briefing.html` (variant auto: basic). It says Mission Success on the bunkers and Mission Failure on the 20-minute window. The banned words do not appear. Callsign TRIDENT 3-1, operation VALLEY STRIKE.

## What to watch for in play
1. Does the Auger kill the bunkers (see above)? If not, try a second penetrator pass or the GBM-500LR glide bomb (`bomb_500_glide_internalx6`).
2. Does the Boltstrike shoot the bomber down on the run in?
3. Does the rearm at Maris work with the bomber?
4. Does the reveal match what the owner wants (see the conflict)?
5. Is the 20-minute window long enough from Maris to the valley and back?
