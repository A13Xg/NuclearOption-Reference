# Handover: tp_p1_recon_haiku (Block 1, Recon)

## Status
- Build: **PASS** (`work/tp_p1_recon_haiku/tp_p1_recon_haiku.json`). Schema, rules, references, graph and playable all ok.
- INTENT: 22/22 match, one item waived (`difficulty`, reason below).
- Briefing: `work/tp_p1_recon_haiku/briefing.html` is written but **does not fit one sheet (113 px over)**, so install did not copy it. See friction report item 9.
- Install: game folder `%USERPROFILE%\AppData\LocalLow\Shockfront\NuclearOption\Missions\tp_p1_recon_haiku\` and `exportedMissions/tp_p1_recon_haiku/` (mission JSON and meta only, no briefing).
- Not played in the game. Nothing here is claimed to work until it has been flown.

## What the mission does
- **Player:** Boscali EW-25 Medusa (`EW1`) on the ground at Maris Airport. Loadout: `laser_EW1` (internal), `AAM3_triple_internal_flat` (IRM-S2 x3 in the bay), `Radome1` (dorsal), `JammingPod1` on both wing stations. No ARAD-116. Restriction: Boscali is restricted from 13 other aircraft keys and the four `ARM1_*` mounts (so only `EW1` can be bought).
- **Valley (Primeva), anchor near Jj82:** 3 `ammunitionBunker` (cluster `Bunkers`), 4 `RadarSAM1` Boltstrike (N, E, S, W), 1 `SAMTrailer1` StratoLance with an `HLT-R` radar truck 40 m east, 1 `radarStation1` network radar, 5 `Linebreaker_SAM` IR SAMs in a ring 3.3-6.0 km out. 16 Primeva units at start.
- **Scramble (substitute for "enemy detects"):** a `reached` point over the cluster at ground level, 8.05 km range. +30 s: top-right message and an `Acknowledge` pop-up. +300 s: `Scramble COIN` (Cricket, 2x IRM-S2) and `Scramble VT-7` (VT-7 Vagrant, 2x AAM-29 Scythe, active radar) spawn 32 km west of the cluster at 2000 m AGL heading east. Both Primeva; they land at Agrapol.
- **Recon:** `near_units` at 4000 m per site (the tested value): network radar, radar truck, each bunker, each IR SAM. Complete when both radars, all 3 bunkers and any 3 of the 5 IR SAMs are in range (10 hidden combinations; the first to fire sends the RTB).
- **RTB:** top-right message and an `Acknowledge` pop-up "RTB". Eject prompt on a `reached` point at Maris (150 m AGL, 3 km); "Eject" message 60 s later (substitute for "stopped").
- **Sortie:** `SuccessfulSortie` (minimum 1) starts after the RTB pop-up: land, stop, leave the aircraft. It gives `player_score` 500 and `player_funds` 5000 (the game shows that as rank 6, $5.0b), then a "Next tasking" pop-up. Acknowledging it ends the mission in **Victory**.
- **Fail:** any of the 10 SAMs destroyed = Defeat. **Timer:** Defeat at 1500 s (25 min).

## Caveats the owner should know
1. **Difficulty is very hard on the verifier's estimate.** It counts the 10 Defeat-on-loss triggers as kill targets; the player need only keep them alive. The real load: 4 km detection ranges put the EW-25 inside Boltstrike (15 km) and StratoLance (50 km) envelopes; threat lines show 1.5-10 km inside air defence. Waived in intent with that reason. The plan's "a few kilometres" was taken as 4 km (the only tested near_units range); a larger range is untested.
2. **Restrictions are untested.** `settings.factions.Boscali.restrictions` (aircraft and ARM1 weapons) is the fallback; whether purchases respect it is `unk.restrictions-purchase`, and the build does not list it under RELIES ON. The `EW1` air-type start is also untested (`unk.player-aircraft-types`); the Maris ground spawn is verified.
3. **The owner's "does not end the mission" vs the plan's "Victory":** I followed the plan's Ending (sortie = Victory, after the "Next tasking" pop-up is acknowledged). If the owner wanted the chain to continue inside this file, this needs changing.
4. **Substitutes:** detection = `near_units` (4 km); scramble trigger = a ground-level `reached` point; "stopped" = a low `reached` at Maris plus 60 s; "3 of 5 IR" = 10 combination events; CAP and the friendly EW-25s are not in this mission (block 2). AI aircraft cannot be ordered, so the scramble fighters fly where they like.
5. **Placement drift:** the plan's 32 km line from Maris through the cluster runs off the map, so the fighters spawn 32 km due west instead. IR SAM ring radii are 3.3-6.0 km (plan: 5-6 km); IR SAM 4 is on 17 m ground, near the 15 m land floor. The VT-7 spawn is over water (-200 m ground).

## Briefing
- `work/tp_p1_recon_haiku/brief.json` written and rendered to `work/tp_p1_recon_haiku/briefing.html`. Variant `auto` = `full`. Fit: 113 px over one sheet; the cause is row count (11 required phases, 11 target rows), not text. Not copied to exports. Fix needs fewer required objectives or an engine change; not attempted further.
- Operation name "VALLEY EYE" is my label (the owner gave none). Callsign TRIDENT 1-1. The difficulty intent ["normal","hard"] is my default (the request gave none).

## Files
- Spec: `work/tp_p1_recon_haiku.spec.json` (copied to `work/tp_p1_recon_haiku/spec.json` by build)
- Mission: `work/tp_p1_recon_haiku/tp_p1_recon_haiku.json`
- Briefing: `work/tp_p1_recon_haiku/briefing.html` (not installed)
- Installed: game Missions folder above; `exportedMissions/tp_p1_recon_haiku/`
- Friction: `examples/three_phase_sead/friction_tp_p1_recon_haiku.md`
- Logs: `logs/tp_p1_recon_haiku/tp-p1-recon-haiku/` (conversation and tool calls)
