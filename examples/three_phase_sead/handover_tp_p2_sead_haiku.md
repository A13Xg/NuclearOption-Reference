# Handover: tp_p2_sead_haiku (Mission 2, SEAD)

**Status:** builds and verifies (PASS). Intent 28 of 28 rows match, with 3 waivers (below). Briefing renders on one sheet. Installed. **Not played.** Nothing below is claimed to work in the game until it has been flown.

## Paths
- Spec: `work/tp_p2_sead_haiku.spec.json` (the source; `work/tp_p2_sead_haiku/spec.json` is the copy the build reads)
- Mission JSON: `work/tp_p2_sead_haiku/tp_p2_sead_haiku.json`
- Briefing: `work/tp_p2_sead_haiku/briefing.html` (variant `full`, fits one sheet); copy in `exportedMissions/tp_p2_sead_haiku/briefing.html`
- Installed (game): `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p2_sead_haiku\`
- Installed (repo): `exportedMissions/tp_p2_sead_haiku/`

## What the mission does, in order
1. **Start.** A root dialogue box, `SEAD tasking` (Acknowledge): kill the SAMs and radars, all required. At T+20 s a top-right message: "SEAD: kill SAMs, radars." (a hidden timer).
2. **Twelve required kills**, each a visible `destroyed` objective (markers on the map): Boltstrike 1 to 4, StratoLance, StratoLance radar (HLT-R, 40 m from the launcher), network radar (radarStation1), IR SAM 1 to 5. The bunkers are not targets.
3. **Engage line.** A hidden `reached` point at (11126, 12868), 30.0 km from IR SAM 3 (the nearest IR SAM). Reaching it spawns two Boscali EW1 escorts (west at (-28000, -19000), east at (32000, -19000); IRM-S2, Radome1, JammingPod1; no fire control).
4. **All twelve down.** Top-right message "Valley air defence down. RTB Maris Airport." and an RTB dialogue (Acknowledge).
5. **Return.** A low `reached` point at Maris Airport (range 3 km, ground level). Sixty seconds later a message, "Eject."
6. **Phase end.** `Land and leave the aircraft`: a `sortie` (minimum score 1) that starts after the RTB order. Landing and stopping alone does not complete it; the pilot must leave the aircraft. The "Phase complete" dialogue (use a bomber on the bunkers) ends the mission in Victory when acknowledged.
7. **Defeat** at 1800 s (30 minutes).

## Units per side
- **Primeva (OPFOR):** 4 RadarSAM1 (Boltstrike), 1 SAMTrailer1 (StratoLance) + 1 HLT-R radar truck, 1 radarStation1, 5 Linebreaker_SAM (IR), 3 ammunitionBunker (cluster, not targets), 2 trainer (T/A-30 Compass, armed, 2.5 km AGL at the site). Primeva owns Agrapol Airbase (`airbases` entry), where the Compasses will fly and land.
- **Boscali (BLUFOR):** player, none placed. Requisitioned at Maris Airport (owned by Boscali). Two EW1 escorts, held back and spawned at the engage line.

## Substitutes and deviations (say these to the user)
- **CAP:** not scriptable. Two Compass trainers placed at the valley fly their own course, then go home to Agrapol.
- **Friendly EW-25s:** spawn at the engage line and fly their own course (no orders, no jamming assignment).
- **Requisition:** no aircraft placed. Funds from `settings.factions.Boscali.playerJoinAllowance` = 400 ($400m); `playerStartingRank` = 4 (Multirole1 is rank 4). Every fighter can be bought (no restrictions).
- **Full armament including ARAD-116:** not forced. No restriction is set, so the purchase menu decides. Not verified in play.
- **Engage line position:** the plan's (11900, 15600) was moved to (11126, 12868) to be exactly 30.0 km from the nearest IR SAM. It is about 7 km from Maris, so the escorts will likely spawn within the first minutes of flight.
- **Engage line hidden:** kept off the objective list so the brief fits one sheet. It still runs (hidden reached is listed under RELIES ON).
- **IR ring:** 2.9 to 5.5 km from the bunkers, not the planned 5 to 6 km. The rugged ground north and north-east of the cluster moved three sites.
- **Intent waivers (3):** `player.aircraft`, `player.faction` (no aircraft is placed) and `difficulty` (the playability rating needs a player aircraft).

## RELIES ON (untested or unknown)
- `unk.sam-network`: the StratoLance fires with its HLT-R truck 40 m away (the verifier lists it on units[5]). Mission 2 only needs it destroyed, so the core objective does not depend on it firing.
- Reached triggers for Boscali: "Push to the engage line" (hidden) and "Return to Maris" ran with an armed fighter kept flying for one run each (the verifier note).
- `sortie` with minimum score 1: the exit fact says it completes when the pilot leaves the aircraft; not tested with this exact setup.
- Escort EW1s and the trainers with no orders: what the AI does after spawning is untested (they should head for their airbase).

## Playability
- Verifier: no feasibility, threat or turnaround findings. No depth line (no player aircraft to measure from).
- Support: rearm only, within 300 m of Maris Airport's munitions bunkers (the mission does not place a fuel truck). No refuelling at the base.
- Difficulty: not rated (requisitioned player). The intent asks `normal` or `hard`; I did not test that.

## What to watch for when played
- Whether the 12 markers show and whether the four Boltstrikes' point defence (RAM-45) shoots down AGM-68 singles. Fire in pairs.
- Whether the engage line fires during takeoff (it is about 7 km from Maris).
- Whether the Eject message fires at Maris within the 3 km range.
- Whether the sortie completes on landing and leaving the aircraft, and whether the Victory dialogue ends the mission.
- Whether the purchase menu offers the ARAD-116 and the full armament (no restriction set).
