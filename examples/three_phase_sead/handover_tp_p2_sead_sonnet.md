# Handover: tp_p2_sead_sonnet (Mission 2, SEAD)

Status: built, verification PASS, INTENT 23/23 (two items waived, see below), briefing fits one sheet, installed. Not played; nothing here is claimed to work in the game.

## What it does
- Player: Boscali, spawns on the ground at Maris Airport (no aircraft in the file, so the player requisitions any fighter). Rank 6, join allowance $1.225b (editor maximum), starting balance $5b. No restrictions, ARAD-116 allowed.
- T+20 s: top-right message "REAPER: SEAD. Kill SAMs, radars.", then an `Acknowledge` pop-up.
- Objectives (each its own visible `destroyed` event, so each has a map marker): Boltstrike 1-4, StratoLance, StratoLance radar truck, radar station, IR SAM 1-5. All required. No `reveal`.
- Engage waypoint (hidden event): a `reached` sphere at (11140, 12825), agl 4000, range 6000, exactly 30.0 km from IR SAM 1 (nearest IR SAM) on the Maris side. Spawns two friendly EW-25 (IRM-S2 x3, 2x JammingPod1, Radome1, no laser) at 30 km east-south-east and west-north-west of the cluster, heading at it.
- Scramble (hidden event): player within 20 km of the bunker cluster spawns 2 Compass (2 MMR-S3 bay, 1 MMR-S3 pylon) over the bunkers.
- All 12 destroyed: message "REAPER: SAMs, radars down. RTB" and an `Acknowledge` pop-up; then a hidden low `reached` at Maris (13045, 19568, agl 10, range 1500); +60 s message "REAPER: eject"; `sortie` (minimum score 1) then message and Victory after 30 s, with a pop-up (phase done, eject, bomber for the bunkers).
- Defeat: 1800 s timer.

## Units
Primeva 17: 3 bunkers (cluster, centre (2150,-19000), grid Jj82), 4 RadarSAM1, 1 SAMTrailer1 + 1 HLT-R (40 m apart), 1 radarStation1, 5 Linebreaker_SAM, 2 trainer (spawned later). Boscali 2 EW1 (spawned later). All ground units static. Airbases: Maris Airport (Boscali), Agrapol Airbase (Primeva, for the Compass to land).

## Substitutes and deviations
- CAP circling cannot be scripted: the 2 Compass fight or fly home to Agrapol. The friendly EW-25s cannot be ordered; the AI decides (probably home to Maris).
- "Stopped" is a low `reached` at Maris plus 60 s, not a speed check.
- IR ring is loose: the heightmap rim forced sites 3.2-6.3 km from the cluster (IR SAM 1 is only 3.2 km out), not all 5-6 km. StratoLance sits at (0,-17750), 3.0 km WNW.
- Per-target and acknowledgement messages were dropped so the briefing fits one sheet; the pop-ups are the player's cues. The engage and scramble events and "Return to Maris" are hidden (off the list, still run) for the same reason.
- Restrictions are not used here (Mission 1 tests them).

## Waived findings
- `playable.threats`: the engage point and every approach lie inside Boltstrike/StratoLance cover; the plan fixes the layout.
- `difficulty`: the tool rates it VERY HARD (score 12.5), the intent asked normal-hard. Not thinned because the plan fixes 10 SAMs and 2 fighters. Point defence (4 Boltstrike, StratoLance) shoots down guided missiles including ARAD-116: fire in pairs.
- Depth line says FLAT (80 percent of air defence in one group) and the player's line in is 8-20 km inside Boltstrike cover.

## RELIES ON
- unk.sam-network: the StratoLance must fire with its radar truck 40 m away (the radar truck stands on 11 m relief).
- Untested here: pop-up dialogues chained with `after`; `sortie` with `minimum_score` 1 fired from a landing after kills (score is earned from the 12 kills); a hidden `reached`/`near_units` event firing; requisitioning with rank 6 and allowance 1.225b buying a bomber or fighter; the engage sphere's large range.
- Active `reached` objectives may keep armed AI fighters of Boscali airborne (the build NOTE).
- Rearm: stop within 300 m of a Maris munitions bunker; no refuelling.

## Paths
- Mission: `work/tp_p2_sead_sonnet/tp_p2_sead_sonnet.json`; spec `work/tp_p2_sead_sonnet.spec.json` (generator `work/_gen_sonnet/p2.py`)
- Briefing: `work/tp_p2_sead_sonnet/briefing.html`
- Installed: `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p2_sead_sonnet` and `exportedMissions/tp_p2_sead_sonnet/`
