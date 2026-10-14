# Bugs and issues

Found while generating the Operation Silent Eclipse missions and while closing out session 24. Each item says what was verified and how. Resolved items were checked after the fix; open items say why they are open.

## Resolved

### 1. `nom compile --install` also wrote a copy into the repo's `out/` folder
- **Where:** `tools/nom.py`, the `--install` branch of `compile`.
- **What happened:** the mission was written to `out/` first and then installed in the game's Missions folder. Every install left a file in the repo.
- **Fix:** the mission now goes straight to the game's Missions folder. `out/` is used only when the game folder cannot be found, and then a message says so.
- **Verified:** run once with the game's Missions folder replaced by a scratch folder. `out/` was unchanged (same listing before and after), and the mission appeared in the scratch folder. This was a manual check; no test in the repo covers it.

### 2. Generated missions could never end if the player stalled
- **Where:** the Silent Eclipse specs. They were written in a session scratchpad and are not in the repo, so this item cannot be reproduced from the repo. `nom compile` reported `GRAPH NOTE: the mission ends only if 'Home' completes ... may never end by itself`.
- **What happened:** the only way to win was an objective that needs the player to reach a waypoint. A stalled player left the mission running forever.
- **Fix:** every mission now has a timed Defeat at 1200 s.
- **Verified:** at the time, all seven missions compiled with no graph note and no validator warnings, and they were installed in the game's Missions folder. The folder no longer holds them (see open item E).

### 3. `gen_session24.py` built its missions without installing them in the game
- **Where:** `tools/gen_session24.py`, `Session(..., game=False)`.
- **What happened:** `session.py run session24 --headless` refused to start, because the missions were not in the game's Missions folder.
- **Fix:** removed `game=False`; the docstring now says the missions are installed.
- **Verified:** session 24 and the reruns 24r to 24u ran headless; each folder has `headless.json`.

### 4. Missiles were paired with units in the session checks
- **Where:** `tools/check_run.py`, `pair()`.
- **What happened:** a missile fired from the frigate was matched to the frigate's unit entry, so the ship appeared twice.
- **Fix:** weapon objects are skipped when pairing.
- **Verified:** session 24r and 24s show one ship, and no weapon is paired with a unit.

### 5. A marker present at mission start was reported as "appears at 1.0 s"
- **Where:** `tools/check_session.py`.
- **What happened:** an object that sat at a marker's position from the start was reported as "appears at 1.0 s", with no note that it was there from the start.
- **Fix:** such markers get a note. The note first said "a placeholder, not a completion". Session 24t showed that was wrong: a built-in destroy completes at mission start, so these markers can be real completions. The note now reads `[present from the start: may be a completion at mission start, see session 24t]`.
- **Verified:** session 24r shows the corrected note on the `M_D_bld` row.

### 6. The session 24 plan listed `TGT_SHIP` twice
- **Where:** `tools/gen_session24r.py` (the rerun generator).
- **Fix:** the duplicate entry is removed in the rerun generator.
- **Verified:** the session 24r check shows one ship. The played session 24 record still has the duplicate (open item B).

## Open

### A. Units are paired with replay objects by position only
- **Where:** `tools/check_run.py`, `pair()`, nearest object within 400 m.
- **Why it matters:** an unrelated object close to a unit's start point can be paired with it. Weapons are now excluded, and the start-time note covers the built-in markers, but other cases can still mislead.
- **Why open:** the replay does not record unit names, so this needs a different way to match units.

### B. The played session 24 plan lists `TGT_SHIP` twice
- **Where:** `test_cases/session24/plan.json`.
- **Why open:** that file is the record of a played session. Regenerating it would change the record. The rerun generator (session 24r) has the fix.

### C. `mission_builder.install` also writes into the repo's `out/` by default
- **Where:** `tools/mission_builder.py`, `install()`, default `out_dir`.
- **Why open:** only `nom compile` was changed. One caller still writes into `out/`: `tools/build_example.py --install` writes `out/example_units` before installing to the game. Change that caller to pass the game's Missions folder, or change the default, and check with `build_example.py --check`.

### D. Design notes from an external document are not in the repo
- The external design document for Silent Eclipse used `StratoLance`, `RevealUnits`, `StopObjective`, `CompleteOne` and an `Intel Detector`. None of these is a key or type in this repo's schema or registries, so the Silent Eclipse missions do not use them. They should be checked against the game before they are used.
- `EW-25 Medusa` is the `EW1` aircraft key.

### E. Silent Eclipse: not installed, not recorded as run
- **Game folder:** the seven missions are not in the game's Missions folder now. Replays of mission 1 are in the game's Replays folder (`SilentEclipse_1_SilentVector`, 22:17). Nothing in the repo records who ran them or what happened.
- **Specs:** the generator and specs are in a session scratchpad, not the repo. Reinstalling needs them rebuilt.
- **No persistent state.** The game cannot carry the result of one mission into the next, so the operator chooses the mission 2 and mission 4 variant.
- **Dark Survey, Full variant:** the only difference from the others is a message. It needs a real difference if the variant matters.
- **EW1 defences:** the EW1 has no flare or smoke pod, so its only defences are the jammer, the laser and the AAM interceptors.

## Found while generating (not bugs)

These were compiler errors in the specs. Each message says what to change, so none needed a fix in the tools.
- A reached point needs an altitude (`alt`).
- The `end` action takes an object: `{"result": "Victory"}`.
- A group (`formation`) does not take `hold`. A vehicle takes `hold`, and a convoy takes `count` and `spacing`.
- A jet's only airbase must not be K92 Highway Strip or Dustbowl Highway Strip. Primeva needed Sandrift Airbase.
- A land site needs a wider search radius when the first point is in water.
