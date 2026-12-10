# Handover: tp_p1_recon_sonnet (Mission 1, Recon)

Status: verification PASS, INTENT 25/25 (one waiver), briefing fits one sheet, installed. Not played; nothing is claimed to work in the game.

## What it does
- Player: Boscali, EW1 on the ground at Maris Airport, loadout laser_EW1, Radome1, JammingPod1 x2, IRM-S2 x3 (`AAM3_triple_internal_flat`, not MMR-S3), no ARAD-116. Faction restrictions: every aircraft except EW1, and `ARM1_internalx2/single/double`. Funds low (startingBalance 50, playerJoinAllowance 10), rank 4.
- T+20 s message with the task, then an `Acknowledge` pop-up.
- Detection by `near_units`: radar station, radar truck of the StratoLance, 3 bunkers (each its own event) at 5 km; any 3 of 5 IR SAMs at 6 km (10 hidden combination events complete the visible "IR SAMs logged"). All of these complete "Detection complete": message "RTB", pop-up, score.
- Fail: 10 hidden Defeat events, one per SAM (4 Boltstrike, StratoLance, 5 IR SAM). Defeat timer 1500 s (stopped by the sortie).
- Scramble: `reached` at the cluster, agl 0, range 8046 m. +30 s alert (message and pop-up), +300 s Cricket (COIN, 2 IRM, AAM3_double) and Vagrant (VTOLTrainer1, AAM1_double) spawn at about 32 km east of the cluster (34000,-19000 and 33800,-16800), 2500 m AGL.
- Home: after detection, low `reached` at Maris (agl 0, range 800) then +60 s "eject" message; the `sortie` event follows (minimum_score 1) with message, score (player 500, faction 500) and stop of the Defeat timer. A "next phase" pop-up ends in Victory; a 120 s fallback Victory covers a pop-up that cannot be clicked.

## Units
Primeva 17: 3 ammunitionBunker (cluster, near 2000,-19000), 4 RadarSAM1, 1 SAMTrailer1 + 1 HLT-R (40 m), 1 radarStation1, 5 Linebreaker_SAM, 2 fighters (spawned later). Boscali 1 (player). All static `hold: true`. Airbases: Maris (Boscali), Agrapol (Primeva, where the fighters land).

## Substitutes and caveats
1. Detection is `near_units` (5 km / 6 km), not real sensor detection; the range is a standoff chosen, the group semantics were avoided (one event per bunker).
2. The scramble trigger (8 km sphere on the cluster) stands in for "enemy detects aircraft"; it fires before the detection ranges, so fighters come in every run that does the recon.
3. Fighters cannot be ordered: they head for Agrapol and land or choose targets themselves.
4. "Stopped" is a low `reached` at Maris plus 60 s; the sortie itself needs landing, stopping and ejecting.
5. Restrictions are the fallback and untested for the purchase menu (`unk.restrictions-purchase`); because the player is pre-spawned, they may not matter.
6. Fail events are `for: Primeva` so that the verifier does not rate them as player kill objectives (the compiler writes Victory for Primeva, which the player sees as Defeat). Untested in play.
7. "3 of 5 IR SAMs" is 10 events_done combinations completing one event through the `complete` action; the quorum event waits on "Out of time" so it can only be completed by the combinations.
8. The post-sortie "next phase" pop-up needs a click after the pilot has left the aircraft: unknown; the fallback timer ends the mission anyway.

## RELIES ON
`unk.player-aircraft-types` (EW1 start; here a ground start, `unk.ground-start`), `unk.sam-network` (StratoLance with HLT-R 40 m away). Build warning: ground start at an airbase untested for the EW1. Placement: the StratoLance and radar truck are on 11 m relief (auto site 800 m from the point asked). IR SAM 5 stands at 279 m on the valley rim.

## Playability
No PLAYABILITY findings except the `depth` line (10 air-defence units in 6 groups). Difficulty is not rated by the tool (no player destroy objective; waived). The player flies inside Boltstrike and StratoLance reach throughout the valley pass; the EW-25 jammers and laser are the defence. Support: rearm needs a stop within 300 m of the Maris munitions bunkers; none needed in this sortie.

## Paths
- Mission: work/tp_p1_recon_sonnet/tp_p1_recon_sonnet.json (spec work/tp_p1_recon_sonnet.spec.json, generator work/tp_p1_recon_sonnet_gen.py)
- Briefing: work/tp_p1_recon_sonnet/briefing.html (variant full, one sheet)
- Installed: %USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p1_recon_sonnet and exportedMissions/tp_p1_recon_sonnet/
