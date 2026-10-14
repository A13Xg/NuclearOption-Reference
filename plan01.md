# plan01: play the remaining game questions in chunks

Status: HL-1 is done and closed out (`test_cases/session24/` and the follow-ups 24r to 24u; see the status table in section 6). HL-2 to HL-5 and U-1 to U-3 are not started. Commits and pushes happen when the owner asks.

## 0. Rules for the run

- **Hands off during headless runs.** The owner leaves keyboard and mouse alone. Nothing in this plan blocks input. A run that the owner touches is discarded and not mentioned in tracked files (owner-interaction rule).
- **Check in during runs.** Before each run, post the estimate and the number of missions. While it runs, check the status about every 3–5 minutes (process list, the newest log, the session folder), and report the mission in progress and the time left. Report at the end of each mission and of each chunk.
- **New session names only.** `session.py` refuses a folder that already has results. Use the session numbers in this plan.
- **No commits or pushes** until the owner asks. Each session's results live in `test_cases/sessionN/` and are written as the run goes.
- **Stop rules.** A mission that does not load is recorded and the run continues. A game crash or a stall past the mission cap: record it, kill the game process, and ask before any rerun. Never rerun a mission more than once without asking.
- **Evidence first.** Run `python tools/evidence.py archive` before every chunk and again after it.

## 1. Pre-flight (once, before HL-1)

1. `python tools/compat.py --installed` must report the same build (0.34.1).
2. `python tools/matrix.py --only suite-validator suite-tools suite-framework index-current` must pass.
3. The game is closed and Steam is running. Check with `tasklist`.
4. `python tools/evidence.py archive`.
5. `python tools/gen_session24.py` (already done; re-run only if a file changed).

## 2. Headless chunks, in order

Times are estimates including game start and load. Each game launch is assumed to take about 1.5–2 minutes. Real times will be recorded in the plan table.

### HL-1 Targets and names: session24 (ready)
- Missions: `s24_a_targets` (300 s keep mission), `s24_b_dup` (60 s).
- Command: `python tools/session.py run session24 --headless`, then `python tools/check_session.py session24`.
- Estimate: about 12 min.
- Closes: `unk.destroy-target-kinds`, `unk.builtin-references`, `unk.friendly-loss`, `unk.hidden-objectives` (if the controls behave as predicted), `unk.duplicate-names`.
- Predictions: D_air 20 s, D_ship 40 s, D_bld 60 s, D_friend 80 s complete. D_stay and the hidden objective never affect anything. The duplicate load fails.
- Gate: if `builtin-references` fails, mark O24 (built-in ownership and lifetime) as not applicable and skip any built-in capture or ownership test. If one destroy kind fails, add a dedicated run for that kind only.

### HL-2 Carrier and neutral: session25 (write the generator first)
- Generator: `tools/gen_session25.py`, to be written and checked offline before the run. Run each mission alone.
- Missions:
  - `s25_a_relaunch`: carrier scene, two hooked landings, enemy tank present, relaunch timing read from the log. Extend the existing session 16/17 scenario, with a 180 s run.
  - `s25_b_airdef`: an armed enemy Fighter1 passes a carrier with nothing else in range (`unk.carrier-air-defence`). 120 s.
  - `s25_c_neutral`: a neutral armed vehicle and aircraft beside Boscali and Primeva units (`unk.neutral-units`). 120 s.
- Estimate: about 25 min.
- Gate: run `s25_a` first. If the relaunch is already settled from sessions 16 and 17, skip it.

### HL-3 Combat and capture: session26 (write the generator first)
- Missions:
  - `s26_a_skill01` and `s26_b_skill10`: identical engagement with aircraft skill 0.1 and 1.0 (`unk.ai-skill`). 240 s each.
  - `s26_c_capture`: CompleteSome and InOrder over three airbases, with capture defense 500 and a lighter capturer (`unk.capture-orders`). 300 s.
  - `s26_d_ignus`: Ignus mission with no airbases entry and an AI Fighter1 of each faction beside City Airport (`unk.ignus-airbase-owner`). 200 s.
- Gated (run only if the generator will use author-made runways or custom airbases): `strip-armed-types` (480 s), `vtol-service`, `runway-length`.
- Estimate: about 35 min for the four required runs, plus about 25 min if the gated ones run.
- Gate: if `s26_a` and `s26_b` show no difference in lifetime or weapons fired, do not run a third skill value.

### HL-4 Fields and sweep: session27 (uses `gen_session23`)
- Missions:
  - `s23`-style fields mission from `gen_session23.py` (P06, `unk.omitted-defaults`). Run it first.
  - `s27_a_fields`: short loadout with an unusual weapon in station 0 (`unk.short-loadout-default`), container heights 20/60/150 m (`unk.container-height`), `holdPosition` false dropped from 60 m (`unk.hold-false-drive`), and a double spawn at 10 s and 30 s (`unk.double-spawn`).
  - `s27_b_misc`: missiles, pilots, unitInventories, factoryOptions, indestructible, tags, camera, liveries, respawn and multiplayer, one small mission each as the unknown describes. Put them in one mission only where they do not interact.
  - `s27_c_timefactor`: timeFactor 10x (`unk.timefactor-10x`). Alone, because it changes every timer.
  - `s27_d_sweep`: spawn each non-disabled definition once (O34, the spawnable part). Choose flat land or open water for each. The result is what the log reports as spawned or refused.
- Estimate: about 35 min.
- Gate: run the sweep before any other mission in this chunk that depends on units.

### HL-5 Player-free triggers: session28
- Missions:
  - `s28_a_spot`, `s28_b_sortie`, `s28_c_crash`, `s28_d_dialogue`: one unattended player aircraft per mission, each completing a single trigger type (`unk.player-triggers-headless`). 120 s each.
  - `s28_e_reach`: ReachUnits at 500, 1000 and 2000 m with three units at known offsets from a flight path (`unk.reachunits-range`). 200 s.
  - `s28_f_types`: five air-start aircraft types chosen to cover the classes (helicopter, VTOL, bomber, trainer and a fighter). Try them all in one mission first; if the load refuses that, run them one at a time (`unk.player-aircraft-types`).
  - `s28_g_primeva`: Boscali cannot be joined, a ReachWaypoints objective for Primeva (`unk.headless-primeva`). 120 s.
- Estimate: about 40 min.

## 3. User chunks (after every headless chunk)

These need the owner in the game. Each chunk is one sitting. The plan gives the exact steps for each run.

- **U-1 Spawn tour (session29):** `unk.spawn-points`, `unk.spot`, `unk.restrictions-purchase` and O35 (VT-7 spawn at South Boscali). One flight covers the spot distances. About 20 min.
- **U-2 Money and score (session30):** `unk.economy`, `unk.effects`, `unk.givescore-faction`, `unk.sortie-bonus`. Two missions (default and changed settings), and the second only if the first shows a difference. About 15 min.
- **U-3 Editor (session31):** O27 (targeting modes saved by the editor, checked on the JSON with no game run). `unk.environment` only if screenshots are still wanted. About 15 min.

## 4. Deferred, not run

`unk.roads`, `unk.spawn-ships`, `unk.opposing-airbase`, `unk.committed-landing`, `unk.ground-start`, `unk.airbase-types-other`. Run them only if the owner says the generator needs them. `strip-armed-types`, `vtol-service` and `runway-length` stay gated in HL-3.

## 5. After each chunk

1. Run `python tools/check_session.py sessionN` and read the table against the predictions in `plan.json`.
2. Write `test_cases/sessionN/RESULTS.md` (what was asked, what was seen, what it means for the framework).
3. For each unknown the chunk settles: update `library/facts.json` with the evidence file, remove the unknown from `library/unknowns.json`, update ROADMAP sections 1.2 and 2, update the SKILL "Not known" list, then run `python tools/index.py` and `python tools/matrix.py`.
4. Mark the chunk done in the table at the end of this file, with the real time taken.
5. Decide the next chunk's gates from the results (section 2 gates) and say which runs were dropped.

## 6. Status table (update as you go)

| Chunk | Session | Status | Estimate | Actual | Notes |
|---|---|---|---|---|---|
| HL-1 | session24 (+ 24r, 24s, 24t, 24u follow-ups) | done: settled `unk.duplicate-names`, `unk.builtin-references`, `unk.friendly-loss`; narrowed `unk.destroy-target-kinds` (landing aircraft open) and `unk.hidden-objectives` (AI effect open); built-in buildings are not destroy targets | ~12 min | about 2.5 min for the first full run; follow-ups about 4 min each | 24 failed to load missions (installed flag), fixed; keep mission ended in Defeat (unattended aircraft flew into the ground); gate: built-in ownership and capture (O24) not applicable |
| HL-2 | session25 | generator to write | ~25 min | | |
| HL-3 | session26 | generator to write | ~35 min (+25 gated) | | |
| HL-4 | session27 | generator to write (session23 ready) | ~35 min | | |
| HL-5 | session28 | generator to write | ~40 min | | |
| U-1 | session29 | after headless | ~20 min | | |
| U-2 | session30 | after headless | ~15 min | | |
| U-3 | session31 | after headless | ~15 min | | |

## 7. Done when

Every item in section 2 and section 3 is either settled (with evidence and the unknown removed) or recorded as not settled with the reason. Then run the full matrix, and report to the owner before any commit.
