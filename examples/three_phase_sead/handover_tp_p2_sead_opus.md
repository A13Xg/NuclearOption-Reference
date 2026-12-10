# Handover: tp_p2_sead_opus (Mission 2 of 3, SEAD)

**Status:** VERIFICATION PASS, INTENT 30/30 (three waived items, below), briefing fits one sheet. Built and checked by the tools only; **not played**. Nothing here is claimed to work in the game until it has been flown.

- Mission JSON: `work/tp_p2_sead_opus/tp_p2_sead_opus.json` (spec: `work/tp_p2_sead_opus.spec.json`)
- Briefing: `work/tp_p2_sead_opus/briefing.html` (full variant, auto)
- Installed: `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p2_sead_opus` and `exportedMissions/tp_p2_sead_opus/`

## What it does, phase by phase
1. **Start (T+0):** the player joins Boscali at Maris Airport. No aircraft is placed and nothing is restricted. Rank 4 and $600m on joining, so any fighter can be bought (the Ifrit, rank 4, $126m, is the most expensive), ARAD-116 included.
2. **T+20 s:** top-right call "OVERLORD: SEAD: kill SAMs, radars." plus an `Acknowledge` pop-up ("SEAD orders"). The 12 target objectives and the ENGAGE point start from the T+20 call, **not from the click**: if the box cannot be clicked while the player is in the requisition menu, the mission still goes on.
3. **12 visible `destroyed` objectives, one per target, all required:** Boltstrike 1-4, StratoLance, radar truck (the StratoLance's HLT-R), radar station, IR SAM 1-5. Each objective is the target's marker. There is no `reveal`.
4. **ENGAGE point:** a `reached` point at (11725, 13347), agl 1500, range 4 km. It is exactly 30.0 km from the nearest IR SAM (IR SAM 1) on the Maris side, 6 km south of Maris. Passing it spawns two friendly EW-25 Medusas (IRM-S2 x3, Radome1, two JammingPod1, no laser and no strike weapons). They start 30 km east and 30 km west of the cluster, agl 4000, heading in. It also spawns the two Primeva T/A-30 Compass (IRM-S2 x3 plus MMR-S3) over the cluster.
5. **All 12 down:** a top-right "Valley air defence down. RTB Maris." plus an `Acknowledge` RTB box.
6. **Eject prompt:** a hidden low `reached` point at Maris centre (agl 0, range 1500 m). 60 s after it, a top-right "Stopped. Eject now." plus an `Acknowledge` box.
7. **`sortie` event (started when all 12 are down):** land, stop and leave the aircraft. Then "Sortie closed. SEAD complete.", Victory 5 s later, and a pop-up: "SEAD phase done. Ejected. Next: bomber for bunkers."
8. **Defeat:** a 30:00 timer.

## Unit counts
- **Primeva (17):** 3 ammunitionBunker (cluster at about 2000,-19000, not objectives), 4 RadarSAM1, 1 SAMTrailer1 plus 1 HLT-R 40 m east, 1 radarStation1, 5 Linebreaker_SAM, 2 trainer (spawned). Every ground unit has `hold: true`. Agrapol Airbase is Primeva's.
- **Boscali (4):** 2 EW1 (spawned), 1 Truck2-M and 1 Truck2-FT on the Maris apron (12960, 19720). Maris Airport is Boscali's.

## Substitutes and deviations (and why)
- **Compass CAP:** the game cannot order aircraft to circle. The pair spawns over the valley when the player passes ENGAGE. Placed at the start, they would fly to Agrapol 8 km away and land before the player arrives. After that they fight or fly home.
- **Friendly EW-25s:** they cannot be ordered to jam or to hold a waypoint, so what they do is up to the AI. Expect them to fly to targets of their own choosing or back to Maris. They start inside the StratoLance's 50 km reach.
- **"Stopped" stands in as a low `reached` plus 60 s.** A low fly-by within 1.5 km of Maris also fires it. The sortie itself still needs the real exit.
- **Site geometry:** the plan's exact bearings fell on rough ground, so a terrain scan picked flat sites. The StratoLance is 3.1 km **west-north-west** of the cluster (-1000,-18250), not north-west, because NW at 3 km is rugged. Note that NW is towards Maris, not "the back"; Agrapol, the true back, lies south. The IR ring sits at 4.5-6.5 km, not 5-6 km. The Boltstrikes sit at 1.6-2.2 km. The radar station sits between the cluster and the StratoLance.
- **Added (not in the plan):** a munitions truck and a fuel truck on the Maris apron, because no native airbase refuels and 12 targets probably need more than one sortie. The airbase's own bunkers also rearm.
- **Dropped messages:** per-kill and "copy" acknowledgements were removed so the briefing fits one page. The objective list still ticks each kill.
- **No `stop` of the timer on success.** The briefing treats a stopped timer as a task deadline. Victory comes 5 s after the exit, so the 30:00 clock only matters right at the end.

## Waived intent items (deliberate)
- `player.faction`: no aircraft is placed; the player buys one at Maris (the same waiver as Iron Dawn).
- `playable` (threats) and `difficulty`: the tools rate it **VERY HARD** (score 12.5). The 4 Boltstrikes and the StratoLance shoot guided rounds down, and the Compass pair joins in. The plan fixes the whole valley so the three missions agree. Rearming and refuelling at Maris is the safety valve.

## RELIES ON
- `unk.sam-network`: the StratoLance should fire with its HLT-R 40 m away (verified at 40-250 m). Whether all the sites engage together is unknown.
- Notes (not RELIES ON): the active ENGAGE and Maris `reached` objectives may keep armed Boscali AI aircraft airborne. One run saw this with a Fighter1.
- `unk.restrictions-purchase` does not apply: no restrictions are set.

## Watch for in play
- Whether the T+20 pop-up shows and can be clicked while the player is still in the requisition menu.
- Whether the Compass pair engages or heads straight for Agrapol.
- What the Medusas do.
- Whether the sortie completes (it needs a real exit after a full stop; `minimum_score` 0.1).
- Whether the "Phase complete" box shows after the exit before Victory.
- Fuel truck refuelling at the apron (the rearm fact is verified; refuelling there was suggested by the tools but not run in this mission).
