# What needs the owner (20 December 2026)

Everything in `ROADMAP.md` that needs the owner, in one list, plus what the R-item change (PR #27) asks of you. Work that needs only the agent is done or waits on one of these. Tick a box when it is done and tell the agent; the agent reads the replays and records the results.

## 1. Play tests in the game

Before any play test: in the game's settings, Tacview section, keep **auto-start recording** on (done 23 December, with advanced telemetry). Since game 0.35 the game records replays itself into `Documents\Tacview`; the NOBlackBox mod is retired and not needed (fact `replay.builtin-recorder`).

- [x] **`playtest_s5a`** (Inverno), played 23 December. Recorded: the cargo bay held and dropped its four vehicles in order (three under parachutes, the HLT Munitions Truck without one, destroyed; the cargo screen showed 4x AFV6), the C-75 air start, Kramenka Airport friendly and landed at (closes **R8**), the shore and grid trucks on dry ground. Not reached: the stop by Kramenka's munitions bunker (the C-75 stopped 2.3 km away), so a cargo reload there stays open.
- [ ] **`playtest_s5b`** (Inverno), built and installed. Task sheet: `exportedMissions/playtest_s5b/TESTS.html`, mission B. About 30 minutes. A player C-75 releases two Q-4D (A2A) and two Q-4D (A2G) from its drop bays over four soft trucks while an enemy Revoker arrives; apart from that, two AI Q-4Ds with the air and strike presets. Settles the Q-4D released from the drop bays and the AI Q-4D in the air; its 30 s "TEST U" timer measures the new recorder's clock (`unk.recorder-clock`).

Played once already, still to play:
- [ ] **`iron_dawn`** once (`examples/iron_dawn`): its paced convoys add 368 hidden timers to 409 objectives; does that many objectives cost anything in the game? (ROADMAP 3)
- [ ] **`column_hunt` and `area88_probe`** (faction-fit swaps, the Primeva COIN player) and an aircraft left on the `mixed` default loadout. (ROADMAP 0)

Need a test mission first (say the word and the agent builds it, with a task sheet):
- [ ] **Weapon against armour, two or more tiers below the target** (`unk.weapon-vs-armour`): the last open case after three runs. (ROADMAP 0)
- [ ] **Vehicles leaving a route to attack** (`unk.vehicle-route-following`): when an AI vehicle on a route turns off to engage. (ROADMAP 0)
- [ ] **Faction AI in a long run** (60 minutes or more): whether `startingWarheads` 0 stops the AI's nuclear weapons, what drives the ~200 s fighter replacement, and whether `AIAircraftLimit` is per faction or per airbase. (ROADMAP 2)
- [ ] **Player aircraft choice** (`unk.player-aircraft-choice`: how the game compares rank and funds when the player buys an aircraft) and **air starts of helicopters other than the AttackHelo1** (`unk.helo-air-start-speed`). (ROADMAP 4)

## 2. Decisions

- [ ] **The SAM network test** (`unk.sam-network`): ROADMAP section 0 says "left: play `examples/deep_strike`", but `deep_strike` has had no StratoLance site since December (its generator places none), so playing it cannot settle the question. Choose: (a) the agent builds a small StratoLance test (several launchers on one radar, a radar lost mid-run), or (b) drop the item, since the radar limit (275-300 m) and the shared radar are already facts.
- [ ] **The first paid baseline run** of `eval/run.py`, one score per model: you decide when to spend and on which models (providers and limits in `testPromptGuide.md`; a run reports its own cost). Two items wait on it: **R6** (whether `find`, `search` and `list` merge, from the session logs) and whether the process line (session-log stats) should weigh into the score (ROADMAP 1).
- [ ] **Briefing variant thresholds** (`pick_variant`): revisit after the first field-test briefings (ROADMAP 4b). Nothing to do until a briefing has been used in play.

## 3. Reviews

- [ ] **Six draft evaluation cases** (`"status": "draft"` in `eval/cases/`): `carrier_defense`, `iraqi_freedom`, `island_hop`, `recon_spot`, `sead_package`, `sink_carrier`, changed as suggested in December. A reviewed case drops the field and starts to count; a case to change, say how. Note: the `iraqi_freedom` fixture now names its airbases as the game shows them (Hogshead Airbase, Feldspar International Airport); the case text is unchanged.

## 4. From PR #27: what changed for you, and the checks only you can run

What you type now (the old forms are refused with a message naming the new one):
- `missionEngine.py install NAME --to game|local` (was `--export`).
- In a spec: a map by its key (`"map": "Terrain_inland1"`, not `Inverno`) and a native airbase exactly as the game shows it (`"Kramenka Airport"`, `"Feldspar International Airport"`, not `Airport3` or `City Airport`). On the command line every form still works (`--map Inverno`, `can "Airport3"`).
- A mission-file card is `file.` + its old id (`catalogUse.py use file.objective.DestroyUnits`); `entity:` is gone. A spec component keeps its id (`use unit.ship`).

Checks the tests cannot make (optional):
- [ ] **`install --to game`** against your real game folder: the tests run it against a temporary folder only. One run of `python tools/missionEngine.py install playtest_s5a --to local` and a look at `exportedMissions/` is enough for `--to local`.
- [ ] **R2 with the `claude -p` adapter.** The runner hides the pattern named like the case (`branch_recover`, `timed_waves`); with `--provider claude-cli` that relies on a Claude Code deny rule for reading `library/patterns/<case>.json`, which no test exercises (it spends tokens). Whether Claude Code's Grep and Glob also obey that rule is not verified. Worth one short paid run of `branch_recover` with the CLI adapter alongside the baseline; the agent then checks the transcript for a read of the pattern.

## 5. Nothing to do unless play shows it

- Air starts keep the 5,000 m AGL default; it becomes an error only if play shows aircraft crashing or ignoring objectives (ROADMAP 2).
- The original Midnight Hammer and Night Rescue missions are not on this machine; they can be played only if you have the files (ROADMAP 4).
