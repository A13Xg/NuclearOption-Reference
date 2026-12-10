# Three-phase SEAD campaign: plan

Source: `prompt.md` (the request and the owner's follow-ups). Status: validated by the owner. Three chained missions, each built by its own agent (3 each from Opus, Sonnet and Haiku; the mission name ends in the model).

## Shared (read before your block)

**Names:** `tp_p1_recon_MODEL`, `tp_p2_sead_MODEL`, `tp_p3_strike_MODEL` (MODEL is `opus`, `sonnet` or `haiku`).

**Rules for every mission**
- Heartland (`Terrain1`). Player is Boscali against Primeva. Player home airbase: Maris Airport (Boscali). Agrapol Airbase belongs to Primeva (aircraft landing place, 8 km from the valley).
- Each mission assumes the one before succeeded. No outcome variants.
- Messages: a top-right `message` action for information; a `dialogue` pop-up for any task or significant event, with the button text `Acknowledge`. Short cut text, no full sentences, no game banners.
- All SAMs, radars and bunkers static (`hold: true`).
- One HTML briefing per mission (`missionEngine.py brief NAME --draft`, fill every TODO, `brief NAME`; the result is `work/NAME/briefing.html`). Variant `auto`.
- Install with `missionEngine.py install NAME` (writes the game's Missions folder and `exportedMissions/NAME/`).
- Only mechanics with a fact behind them; every substitute and untested mechanic is listed in the handover. Nothing is claimed to work until played.
- Use `--why` on every tool command and `--run NAME` (another session shares the repository). Do not change tools, catalog or library.

**The valley (fixed so the three missions agree)**
- Anchor (the bunker cluster): near x=2000, z=-19000 (grid Jj82; ground 132 m; flat, a rim of about 390 m within 6 km). Use `auto: land` near that point with `radius` about 2500.
- Cluster: 3 `ammunitionBunker` (kind `cluster`, count 3, radius about 150).
- Medium SAM, 4 `RadarSAM1` Boltstrike around the cluster at 1.5-3 km.
- Long-range SAM, 1 `SAMTrailer1` StratoLance at the back (north-west of the cluster, 3 km), with an `HLT-R` radar truck 40 m from it.
- Network radar, 1 `radarStation1` between the cluster and the StratoLance.
- IR ring, 5 `Linebreaker_SAM` in a ring about 5-6 km from the cluster.
- Engage-SAMs waypoint ("ENGAGE" point, mission 2): 30 km from the closest IR SAM, on the Maris side. Planned near (11900, 15600) (adjust with `catalogUse.py where` so it is exactly 30 km from the nearest IR SAM and inside the map).
- Map limit is about ±41 km.

## Block 1: Mission 1, Recon (`tp_p1_recon_MODEL`)
- **Player:** Boscali, spawns on the ground at Maris Airport in a pre-loaded `EW1` (EW-25 Medusa):
  - `laser_EW1` on the internal mount;
  - `Radome1` on the dorsal mount;
  - `JammingPod1` on the inner and outer wing pylons;
  - IRM-S2 x3 in the bay (`AAM3_triple_internal_flat`; it is not the MMR-S3 `AAM1_*`);
  - no ARAD-116 (`ARM1_*`).
- **Restrictions (fallback):** aircraft limited to `EW1` and ARAD-116 restricted in the faction settings. Whether they change the purchase menu is untested (`unk.restrictions-purchase`).
- **Site:** the whole valley as above (3 bunkers, 4 Boltstrike, 1 StratoLance + radar truck, 1 radar station, 5 IR SAMs).
- **T+20 s:** a short top-right message with the task, for example "RECON: find 2 radars, 3 bunkers, SAMs. No engage."
- **Detection (`near_units`, one event per site, joined with `events_done`):** both radar sites (the radar station and the StratoLance's radar truck), all 3 bunkers, and at least 3 of the 5 IR SAMs. Use a range that suits the EW-25's standoff (a few kilometres per site; state the range chosen).
- **Fail:** one Defeat event per SAM (4 Boltstrike, the StratoLance, 5 IR SAMs); any SAM destroyed ends the mission.
- **Scramble:** a `Cricket` (`COIN`) and a `VTOLTrainer1` (VT-7 Vagrant), 2 A2A missiles each, spawn 32 km (20 mi) from the bunker cluster, on the side away from Maris. Trigger: one `reached` point on the cluster at ground level (`agl` about 0) with an 8,046 m (5 mi) range. The range counts height, so the trigger is a sphere and a high flight never fires it. The first crossing: +30 s an alert (top-right message and an `Acknowledge` pop-up), +300 s the fighters spawn.
- **When detection completes:** a top-right message and an `Acknowledge` pop-up: "RTB".
- **Eject prompt:** a low `reached` point at Maris Airport plus about 60 s fires a message: "Eject".
- **Phase completes only from the `sortie` event** (started with `after`; land, stop and leave the aircraft); it does not end the mission.
- **Then:** a pop-up telling the player to grab a fighter for the next phase. Funds and rank are low until then, and a `score` action on the sortie raises them (so the test of the single-mission fallback is possible).
- **Ending:** the sortie completing is the mission's success end (Victory); a Defeat timer of 25 minutes.

## Block 2: Mission 2, SEAD (`tp_p2_sead_MODEL`)
- **Player:** Boscali, spawns on the ground at Maris Airport; no aircraft restriction (every fighter can be requisitioned), full armament including ARAD-116, funds and rank enough to buy any fighter.
- **Site:** the whole valley. No `reveal`: each required target is its own visible `destroyed` objective (the marker); the briefing gives the general area. All SAMs static.
- **Start:** a short top-right message at T+20 s and an `Acknowledge` pop-up before the phase: "SEAD: kill SAMs, radars."
- **Objective:** destroy all 4 Boltstrike, the StratoLance, both radar sites (the radar station and the radar truck) and all 5 IR SAMs. Every one is required.
- **Resistance:** 2 `trainer` (T/A-30 Compass) fighters at the site. CAP circling cannot be scripted, so they fight or fly home.
- **Engage waypoint:** a `reached` point 30 km from the nearest IR SAM, on the Maris side. Reaching it spawns two friendly `EW1` (no weapons; IRM-S2, `JammingPod1`, `Radome1`), one on each side of the bunker cluster, 30 km away. Their orders cannot be set, so what they do is up to the AI.
- **When all required targets are destroyed:** a top-right message and an `Acknowledge` pop-up: "RTB".
- **Eject prompt:** a low `reached` point at Maris Airport plus about 60 s fires "Eject".
- **Phase completes only from the `sortie` event** (land, stop, leave the aircraft); the mission then ends in Victory.
- **Then:** a pop-up: phase done, eject, use a bomber for the bunkers.
- **Defeat:** a 30 minute timer.

## Block 3: Mission 3, Strike (`tp_p3_strike_MODEL`)
- **Player:** Boscali, spawns on the ground at Maris Airport; no aircraft restriction (a bomber, `FastBomber1` or `Darkreach`, can be requisitioned), full armament, funds and rank enough for it.
- **Site:** the 3 bunkers (the cluster) and one `RadarSAM1` Boltstrike. The rest of the site was destroyed in mission 2. Reveal all units. Only the bunkers are objectives; the Boltstrike is a threat, not a target.
- **Start:** a short top-right message at T+20 s and an `Acknowledge` pop-up before the phase: "STRIKE: bunkers x3."
- **Objective:** destroy all 3 bunkers, then a message and an `Acknowledge` pop-up, and Victory.
- **Defeat:** a 20 minute timer.

## Handover rules for each agent
- Say what the mission does, the unit counts per side, every substitute and why, every RELIES ON entry and playability finding left in, the briefing's path, and the installed path.
- Substitutes to name: detection by `near_units`; the scramble trigger standing in for enemy detection; CAP and the friendly EW-25s uncontrolled; "stopped" as a low `reached` plus a delay; the restrictions untested.
- Write a short friction report of anything in the tools or docs that stopped or confused you.
