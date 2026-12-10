# Handover: tp_p1_recon_opus (three-phase SEAD, mission 1: Recon)

**Status:** VERIFICATION PASS, INTENT 30/30 (2 waived, see below). Briefing fits one sheet (Full). Installed. Not played: nothing here is claimed to work in the game yet.

- Mission JSON: `work/tp_p1_recon_opus/tp_p1_recon_opus.json` (spec: `work/tp_p1_recon_opus.spec.json`)
- Briefing: `work/tp_p1_recon_opus/briefing.html` (also in `exportedMissions/tp_p1_recon_opus/`)
- Installed: `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p1_recon_opus` and `exportedMissions/tp_p1_recon_opus/`

## What it does
1. **Start:** the player (Boscali, callsign GHOST 1-1) is parked on the Maris apron in an EW-25 Medusa (`EW1`): `laser_EW1`, `AAM3_triple_internal_flat` (IRM-S2 x3, not the MMR-S3), `Radome1`, `JammingPod1` on the inner and outer pylons, no ARAD-116. Starting rank 0, join allowance $20m.
2. **T+20 s:** top-right message "GHOST 1-1, RECON: 2 radars, 3 bunkers, SAMs. Weapons hold.", then an `Acknowledge` pop-up with the tasking.
3. **Detection (`near_units`, range 5,000 m each):** the radar station, the StratoLance's HLT-R radar truck, the bunker cluster (one event on the group), and IR SAM 1-5 (one event each). "IR ring located" is `events_done ... order some` over the five IR events. "Recon complete" is `events_done` over both radars, the bunkers and the IR ring.
4. **Recon complete:** a message "recon complete. RTB Maris." and an `Acknowledge` pop-up (RTB).
5. **Scramble:** a hidden `reached` sphere on the cluster (2000, -19000), agl 0, range 8,046 m. +30 s: a message and an `Acknowledge` THREAT pop-up. +300 s: a Cricket (`COIN`, 2x IRM-S2) and a Vagrant (`VTOLTrainer1`, 2x MMR-S3) spawn 32 km SW of the cluster at 2,500-3,000 m AGL, heading 54. They can land at Agrapol (given to Primeva).
6. **Eject prompt:** after recon is complete, a hidden `reached` point at the Maris centre (agl 0, range 2,000 m), then +60 s a message "full stop, then eject" and an `Acknowledge` pop-up.
7. **Sortie (started `after` Recon complete, minimum_score 1):** a message, a `score` (player_score 500, player_funds 5000), and Victory 20 s later. The "PHASE 1 COMPLETE" pop-up (grab a fighter for SEAD) shows in those 20 s.
8. **Failure:** any of the 10 SAMs destroyed, from one `destroyed ... order any` event `for` Primeva (the player sees Defeat). Or a 25-minute Defeat timer (1500 s).
9. **Restrictions (fallback):** Boscali is restricted from every aircraft except EW1, and from `ARM1_internalx2/x4/single/double`.

## Units
- Boscali: 1 (the player's EW1).
- Primeva: 17. They are 3 `ammunitionBunker` (cluster near 2000, -19000, grid Jj82), 4 `RadarSAM1` at 1.9-2.4 km, 1 `SAMTrailer1` 2.5 km NW with an `HLT-R` 40 m away, and 1 `radarStation1` 1.4 km NW. There are also 5 `Linebreaker_SAM` at 4.2-6.5 km and 2 spawned fighters. All ground units `hold: true`.

## Substitutes and deviations (say these to the owner)
- **Detection** is `near_units` proximity (5 km), not real sensor detection.
- **Enemy detection** is the 8,046 m `reached` sphere. It counts height, so a high pass never fires it.
- **"Landed and stopped"** is a low `reached` at Maris plus 60 s. Only the `sortie` (land, stop, leave the aircraft) completes the phase.
- **The interceptors fly uncontrolled.** AI aircraft cannot be given orders.
- **Restrictions are untested** (`unk.restrictions-purchase`). The game does not flag this under RELIES ON, but it is untested. The weapon fact `loadout.restrictions` says a restriction did NOT remove a weapon from a mission-placed player aircraft. The loadout is therefore set by hand, without ARAD-116.
- **One Defeat event for all ten SAMs, not one per SAM.** I used a single `destroyed` event with `order: any` (verified "fires with the first") so the briefing fits one sheet. The behaviour is the same.
- **Fewer calls and objectives than planned:** the per-site "fixed" radio calls were dropped (the objective list ticks instead), and the Maris landing point is hidden. Both were cut to fit the briefing.
- **Waived intent items:** `playable.threats` (the "waypoint" is the detection sphere in the defended valley) and `difficulty` (a recon mission has no destroy objective to rate).

## RELIES ON and open risks
- **Player ground start in a placed EW1** (`unk.player-aircraft-types`; the build warns that a ground placement is untested). One fact saw an aircraft placed on the ground with speed 0 removed within 2 s. **This is the core risk: test it first.** If it fails, the fallback is no player aircraft (the player buys at Maris; restrictions untested).
- `unk.sam-network`: the StratoLance with its radar truck at 40 m (the verified distance band).
- **The sortie with minimum_score 1 for a player who scores nothing in flight.** The verified completion on exit came from a run where the player had a kill. If it never completes, lower it or test it.
- **IR "3 of 5"** relies on `order some` meaning at least half (3 of 5). This is inferred from the 2-of-3 and 2-of-4 facts.
- **The `near_units` range of 5,000 m** is untested below 4,000 m overhead. Whether a group id needs all of its members reached is unknown.
- **The bunker objective needs the player within 5 km of the bunkers,** which is inside Boltstrike range (15 km). The player must rely on the jammers and the laser.
- **The 9 visible recon objectives show map markers on their units,** which gives the player the site locations.
- **The briefing labels the start "Air start".** This is a briefing-tool bug; the aircraft is parked at Maris.
- **No refuelling at Maris:** no native airbase refuels. The sortie is short (about 40 km each way).
