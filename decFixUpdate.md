# December fix update: working plan

The working plan for the December 2026 fix effort. It turns the game-file audit (ledger #29), the pinned items in `ROADMAP.md` section 0 and the architecture review (`ROADMAP.md` section 1b) into ordered tasks. Phase A comes first; every later phase that touches terrain waits for it.

**Rules for this effort**
- Every value comes from the game: its asset files, its 39 built-in missions, the downloaded workshop missions, replays, or play. Nothing comes from a wiki or a third-party export.
- JsonVersion 6 is the only format.
- No decompiled source goes into the repository. Read-only extraction from the asset files with UnityPy is allowed.
- Commit or push only when the owner asks. Record unpushed work in `LEDGER.json`.
- When a task is done, tick it here. At close-out (phase H) the results go into `ROADMAP.md` "Done" and this file is retired.

**Legend:** `[ ]` open, `[x]` done, `[~]` in progress. **owner** marks a task that needs a decision, game material or play from the owner. The recommended default is written beside each such task, so work can go ahead until the owner overrides it.

**Decisions already made**
- 2026-12-09: an aircraft started in the air with no `alt` or `agl` keeps the 5,000 m AGL default and a line in the build. Revisit only if play shows aircraft crashing or ignoring objectives (see E8).

---

## Phase A: replace the map data with terrain extracted from the game

The current `world/terrain` heightmaps have no recorded source. Their degree-based extents point to a third-party export, and they are off by up to about 50 m. The game builds its ground from meshes in `sharedassets1.assets`:
- Heartland: 256 tiles (`terrain2_tile#`), 5,120 m squares in local coordinates (16 × 16 = 81.92 km).
- Ignus: 18 island meshes (`terrain_naval_island#`).

This phase replaces the old data entirely and re-derives everything built on it.

### A1. Find where each terrain piece sits in the world
- [x] Walk the two `GameWorldPrefab` prefabs (`Terrain1`, `Terrain_naval`), or the scenes that load them. For each terrain tile and island, record its mesh reference and its world transform (position, rotation, scale, following the parent chain).
- [x] Find which mesh the game collides with (a `MeshCollider` on the tile, or a separate collision mesh), and whether there are LOD meshes. Sample the collision mesh, because that is what vehicles stand on.
- [x] Record the sea level (the water plane's y) for each map.
- [x] Check the Heartland footprint against the old one: 81.92 km against the old 82.07 km square. Check whether the tiles are centred on (0, 0).
  - Tiles span exactly -40,960 to 40,960 m on both axes, centred on (0, 0); the old file was the same ground stretched 0.18 % (82,067 m). Sea level is y 0 on both maps (`oceanPlane`).
- **Done when:** a scratch JSON lists every piece with its mesh id and world transform, and the footprint and sea level of both maps are known.

### A2. Extract the meshes
- [x] Export the vertices and triangles of every terrain tile and island collision mesh, already transformed to world coordinates.
- [x] Look for other ground the game uses as terrain: shoreline or seabed meshes, and runway or apron pads that are part of the ground rather than buildings. List them and decide which ones count as ground.
  - Counted as ground (they fill holes cut in the tiles): airbase pads, fields, city bases, the 98 road meshes and Ignus city blocks and roads. Not ground: bridges, tunnels, buildings. The sea floor is modelled to -200 m on Heartland; Ignus has no mesh in open sea.
- **Done when:** every piece of ground exists as world-space triangles, and the triangle count and bounds of each map are logged.

### A3. Build the new height grids
- [x] Rasterise the triangles into a height grid by exact barycentric interpolation, so there is no smoothing. Write sea (no mesh, or below sea level) as an explicit value with its meaning stated, not an unexplained fill.
- [x] Choose the resolution by measuring the error against the meshes: 10 m, 20 m, or the mesh's own vertex spacing. Weigh it against file size (gzip int16; keep each map well under 50 MB).
  - 20 m on both maps: p99 error 1.3 m (Heartland) and 1.9 m (Ignus), max 4.4 / 7.1 m; 22.5 MB and 4.2 MB gzip. 10 m halves the error but is 90 MB for Heartland.
- [x] Store the heights in decimetres if metre steps lose accuracy, and write the unit in `terrain.json`.
  - int16 decimetres; Ignus open sea (no mesh) is -1600 (-160.0 m), stated in `terrain.json`.
- **Done when:** both maps have grids whose error against the source triangles is measured and recorded.

### A4. Validate the new grids against independent data
- [x] Replay AGL points: the 3,491 Terrain1 samples (altitude ASL minus radar altitude).
  - Used every airborne sample 2-300 m AGL in 72 Heartland replays (155,862): median 2.1 m, within 5 m 86.5 % (old 45.5 %).
- [x] Native building altitudes: 227, from both maps.
- [x] Ground vehicles in the game's 39 built-in missions and the workshop missions, on the ground only (not decks, bridges or piers). Their saved y against the new ground; the old heightmap put them 2–9 m above it near coasts.
- [x] The coast and test points named in `library/facts.json` (`place.heightmap-local-error`, `place.below-heightmap-ok` and the facts at lines ~358, 383, 391 and 416).
- [x] Old against new: a difference map per map, with the largest areas of change listed.
  - The new grid beats the old one on every Heartland source and on Ignus vehicles and buildings. It does not on two: Ignus replay radar p95 (20.2 m against 17.1 m; the radar sees buildings, which the old file included) and raw Heartland building y at p95/p99 (model pivot heights, constant per type). Replaced anyway, as the owner decided; recorded in `terrain.json` `accuracy`.
- **Done when:** a validation report exists (median, 95th and 99th percentiles, and the worst points per source), and the new grid beats the old one on every source. If it does not, stop and investigate before A5.

### A5. Replace the data in the repository
- [x] Delete `world/terrain/Terrain1.heightmap.raw.gz` and `Terrain_naval.heightmap.raw.gz`. Write the new grids in their place.
- [x] Rewrite `world/terrain/terrain.json`:
  - drop `half_extent_deg`;
  - give real extents (a rectangle if the map is not square);
  - add a `source` block: the asset file, the mesh names, the game build, the method and the date;
  - replace the `accuracy` text with the A4 results.
- [x] Update `tools/terrain.py` to the new format and extents. Keep its public API unchanged: `height_at`, `in_bounds`, `max_within`, `relief`, `is_open_water`, `is_flat_land`, `why_not_flat`, `nearest_flat_land`, `distance_to_water`, `distance_to_land`. Update its self-test.
- [x] `world/coordinates.json`: check the 1 km grid (cell naming `Aa00`) against the game, or record where it comes from. Update its "covers" notes to the new extents.
- **Done when:**
  - no file in `world/` comes from outside the game;
  - `python tools/terrain.py` runs;
  - the Maris Airport sample matches a replay value.

### A6. Re-derive everything built on the old heightmap
- [x] Placement thresholds in `terrain.py`:
  - `is_flat_land`: `min_height` 15 m and `max_relief` 6 m;
  - water clearance (100 m);
  - the search steps.
  Some of these were tuned to the old data's error, so re-check each against the new grid.
- [x] The 15 m warnings and floors in `nomlib/compile.py`: the runway warning at ~593, the vehicle floor, and the `auto` land and water rules.
- [x] `validate_mission.py`, `route.py`, `nomlib/intent.py`, `nomlib/ops.py` and `nomlib/depth.py`: re-run them and check every height-based threshold.
- [x] Tests with hard-coded heights or positions: `test_placement.py`, `test_route.py`, `test_compile.py`, `test_compose.py`. Update the expected values only after checking that each new value is right.
- [x] Rebuild every example (`examples/*`) and evaluation fixture (`eval/cases/`). Diff PLACEMENT and PLAYABILITY before and after, and explain every unit that moved.
  - All five buildable examples PASS before and after. 51 units moved in plan: 26 `auto` sites whose old spot now has relief over 6 m within 60 m, and 25 units placed relative to one of those, convoy members shifted 1-4 m, or sites re-chosen after a neighbour moved. Every other unit changed only in y. `eval/cases/` are requests to score, not buildable fixtures.
- [x] `library/facts.json`: re-express the heightmap facts against the new ground. Facts about the old file's error become history or are removed; facts about what the game does (vehicles falling through, buildings placed at exactly the y given) stay, with the heights re-read.
- [x] `library/unknowns.json`: close or reword any unknown that was only the old heightmap's error.
  - No unknown was only the old heightmap's error; nothing to change.
- [x] Docs: the `ROADMAP.md` map statistics (Heartland about 4,300 km², 12 % flat; Ignus 97 % water, 19 islands, against the game's 18 island meshes), `SKILL.md`, `REFERENCE.md`, the `library/components` and `library/entities` cards that mention the heightmap, `README.md` and `ONBOARDING.md`.
- [x] Memory: rewrite `reference_terrain_heightmaps.md` for the new source.
- **Done when:** a repository-wide grep for "heightmap" finds only text that is true of the new data, and pytest and pyflakes are clean.

### A7. The 15 m vehicle floor, with the new ground
- [x] Recompute, from the built-in and workshop missions, how many on-ground vehicles stand below 15 m on the new ground, and how far their saved y sits above it.
  - Built-in: 311 of 1,626 on-ground vehicles (19 %) stand on ground at or below 15 m, down to 1.1 m, 20 m from water (Expedition, To Sink a Carrier, Breakout, Terminal Control); saved y 0.9-1.8 m above the ground (p5-p95). Workshop: 1,924 of 8,636 (22 %).
- [x] If the developers place vehicles low on the real ground, replace the floor with the rule the data supports (for example height above sea level plus a clearance, or distance to water). Otherwise keep 15 m with the evidence written down.
  - The data do not support 15 m. Now: refused only over water (ground at or below 0 m); a warning on ground at or below 15 m (`compile.LOW_GROUND_M`), for vehicles and route points; the runway warning is over water only. `auto: "land"` keeps 15 m as a design margin.
- [ ] **owner:** a short play test of a few vehicles at the developers' low positions (Expedition, To Sink a Carrier) with inland controls. Default until then: the data-based rule, with a warning instead of a refusal.

### A8. Map features from the game (feeds phase F)
- [x] Extract the 98 road meshes (`terrain#_roads#`) and turn them into centrelines (polylines in world coordinates).
- [x] Extract town and city blocks and suburbs as footprints, and the Ignus bridges as segments.
- [x] Take native runway and apron positions from the scene files, so `auto` can offer an "apron" site and keep units off runways.
- [x] Write the results to `world/features.json`, recording the source of each layer.
  - 674 Heartland and 812 Ignus road polylines (lying on the grid: median 0 m, p5-p95 -0.9 to 0.5 m), sea lanes, 2 + 8 bridges, 5 + 47 built-up areas, 8 + 9 native airbases with runways, service points and taxi lines.

### A9. Extraction tooling
- [x] **owner** (pin 2): a read-only extraction script, `tools/extract/terrain.py`, that rebuilds A1–A5 from a local game install. It never runs in CI and contains no decompiled code. Default: keep it in the repository so a game update can be re-checked. Phase B1 builds the same kind of tool for the catalog.

---

## Phase B: game-data integrity (catalog and registries)

### B1. A catalog check tool (pin 2)
- [x] `tools/extract/catalog_check.py`: reads the Encyclopedia, the WeaponInfo assets and the unit prefabs, and compares them with `catalog/catalog.json` field by field, the same checks as the December audit (about 7,400 values). It reports differences and never writes.
  - 7,494 values (units, stations, unit weapons, mounts, the missile links, the faction platoons): 0 unexpected differences. Exit 1 when anything else differs.
- [x] It knows the expected differences: composed descriptions (ECM pod, tail hooks), scenery `cost_musd`, and the mounts outside the Encyclopedia.
  - Owner decision: the third is the game's disabled content, left out on purpose (read from the game's flag, not named in the tool).
- [x] Document it for maintainers only; the agent never uses it.
  - `ONBOARDING.md`, `README.md`, the catalog's own description; `ROADMAP.md` pin closed.

### B2. Missile and pilot keys (pin 13)
- [x] Add a `missiles` section to the catalog (the game's 43 missile unit types) and `pilots` (`pilotDismounted`), from the game's files.
  - 40 missiles: the 3 the game disables are left out. Each lists the mounts and units whose WeaponInfo fires it (`use.fired_by`). The loader has kinds `missile` and `pilot`.
- [x] Make the validator and compiler check the keys in the mission's `missiles` and `pilots` lists, with a "did you mean" suggestion.
  - Rules `missile-type-known`, `pilot-type-known` (error); the compiler and `ops` report them through the validator.
- [x] Add tests: a misspelt missile key fails.
  - `tests/test_game_data.py`.

### B3. Disabled content handled one way (pin 1)
- [x] Owner decision (2026-12-09): everything the game disables is left out entirely. The 13 disabled mounts and their 33 station options are removed from the catalog, along with the rule, the `disabled` flag, the code paths and the facts that named them. The catalog now has 208 mounts.

### B4. Faction fit in the tools
- [x] `catalogUse.py use UNIT` shows which side the game gives the type (from `registries/faction-use.json`).
  - Also the platoons it is in; its `add` fragment takes a side the game gives the type.
- [x] `build` warns when a unit's side never uses its type in the game's missions.
  - `faction fit:` warning, one per type and side. The examples get it for Boscali MBT1 (area88_probe, iron_dawn), the area88 Primeva CAS1 player, Boscali Truck2-M and Primeva 6x6_1_IFV (iron_dawn).
- [x] `compose front` and `compose site` draw their unit mixes from the game's platoons.
  - `site`: infrared SAM, radar SAM, gun and IFV from the faction's platoons; the belt radar is the side's most-placed radar truck and the launcher stays SAMTrailer1 (the one seen firing). Primeva belts without interceptors now carry the Linebreaker IFV instead of the Boscali-only AFV6 AT; Primeva's core gun is the SPAAG1. `front`: the ground supplies are the platoons.

### B5. Design defaults that are not game facts (pin 14)
- [x] Move each design number into one constants module, with a comment saying whether it is a design default or a measurement and where it comes from. The numbers:
  - the 300 m attack height;
  - the 150 m/s cruise speed;
  - the 180 s turnaround;
  - the 5,000 m AGL air-start default (kept: see the decisions);
  - the `compose front` mixes (replaced by B4).
- [x] **owner:** turnaround. Default: change 180 s to the measured figure (about 105 s on the ground at Maris, plus the taxi time) and cite the fact.
  - Owner decision: 300 s (5 minutes) as a design default, in `tools/nomlib/defaults.py` with the 105 s measurement beside it.

### B6. Unit weapon envelopes and lookups
- [x] `use UNIT` shows each weapon's envelope: range, minimum and maximum target altitude, and speed limit.
- [x] Unit weapon names (`RAM-45`, `StratoLance R9`) resolve in `use`, and `find` indexes the weapons units carry.
  - Derived kind `armament` (34 weapon names), one entry per name with each carrier's envelope (the 57mm Cannon reaches 5.5 km on the SPAAG2 and 9 km on the corvette).
- [x] A threat query: "what can hit a point at altitude A", over a position or an area.
  - `catalogUse.py threats X Z ALT --spec FILE [--asl] [--radius R] [--faction F]`.

---

## Phase C: clean-up pins

- [x] C1. Remove the dead code: `route.py` `_ok` and `nomlib/library.py` `reset`.
  - Neither had a caller in tools, tests or examples.
- [x] C2. Rewrite the "session N" wording in `library/facts.json` and `library/unknowns.json` as plain statements of what was observed. The ids stay.
  - 14 facts and 13 unknowns, plus `trigger.sortie` and the `airbase_defense` pattern ("one run", "another run", "in four runs: the first ..."). No such wording left in `library/`, `registries/`, `rules.json`, SKILL.md or REFERENCE.md.
- [x] C3. Retire `unk.headless-primeva` (it describes the old test harness).
  - Removed from `unknowns.json` and from the `mission.faction` card; no other reference.
- [x] C4. `LEDGER.json`: correct #23 (it names a `HANDOFF.md` that does not exist) and #6–10 (the examples they describe exist only as specs in `work/`).
  - #6, #7, #8 and #10 say the missions are specs in the git-ignored `work/`; #23 says the HANDOFF.md was never committed. #22's "v2" went with C5.
- [x] C5. **owner (decided):** revision labels removed, names are plain.
  - `island_strike.spec.json` description, the five test comments in `test_playability.py`, ROADMAP's "rebuild (v3)", the area88_probe docstring and LEDGER #22/#23. `deep_strike/BUILDS.md` was later deleted, and the examples' build numbers (`BUILD`, `_b<BUILD>`) went with it (phase D follow-up).
- [x] C6. **owner (decided):** `examples/three_phase_sead/` held only field-test records (handovers, friction reports, the request and the plan; no spec or brief), so the folder is deleted.
  - README no longer lists it; `testPromptGuide.md` already says the records stay outside the repository.
- [x] C7. **owner (decided):** `templates/briefings/DESIGN_SPEC.md` keeps the current specification only.
  - The verbatim prompts and the rename and deletion log are gone; section 1 is now the fixed choices (portrait Letter, clock, heading colours, sources, in-game text). Source names (opus_6, sonnet_1/2) replaced by Basic/Standard/Full.
- [x] C8. Add `Local Missions Folder.lnk` and `analysis/` to `.gitignore`.
- [x] C9. Slimming (`ROADMAP.md` phase 5):
  - [x] fold `tools/mission_builder.py` into `nomlib/`: now `tools/nomlib/builder.py`; `add_player`, `install` and `PLAYER_LOADOUT` (no callers) dropped; the entity cards' `builder` fields, `rules.json`, README and ONBOARDING updated;
  - [x] remove the unused `library/entities/` cards and unused registry fields: checked, none removed. Every card is reachable through `use` and `search` (the logs show the agent reading `mission.faction`); the registry fields no code reads are notes, descriptions, evidence or game facts (`faction-use.json` `factions`).
- [x] Phase B follow-up: the examples use each side's own types, so no build gives a `faction fit:` warning.
  - iron_dawn: Boscali MBT1 -> MBT (13), Truck2-M -> HLT-M (3), Primeva 6x6_1_IFV -> Linebreaker_IFV (2); `iron_dawn.spec.json` regenerated (its routes also follow the new terrain). area88_probe: the Primeva player flies a COIN (CI-22 Cricket, light attack; 10 Primeva missions) at 120 m/s (its top speed is 141 m/s) with guns, a rocket pod and 7 AGM-48; Boscali MBT1 -> MBT.

---

## Phase D: measure first (evaluation ladder)

This phase is done before phase E, so each architecture change can be scored before and after.
- [x] D1. Failure buckets in `evaluate.py`. Every failure is sorted into one bucket:
  - schema: the spec does not compile;
  - spatial: placement, terrain or water;
  - referential: a name or event points at nothing;
  - intent: the build differs from the request.
  Report the pass rate per bucket.
  - Done: a spec that does not compile, or no mission, is scored too (score 0) and bucketed from its problems; a failed verification from its failed checks and rule ids; a passing build that misses `expect` is intent. Precedence schema > spatial > referential, because a unit that cannot be placed also breaks every later reference to it.
  - `evaluate.py --batch RESULTS_DIR` reads every `result.json` and prints the pass rate per rung and the failures per bucket, per provider and model, with drafts apart (`--no-drafts` leaves them out). Tests in `tests/test_eval.py`.
- [x] D2. The difficulty ladder: 5 trivial cases, 10 mixed, and 10 hard (naval, SEAD, chained phases), with a pass rate per rung. Include the Ignus carrier strike and Iraqi Freedom cases (the latter must expect a second wave that can strike ground targets).
  - Every case has a `rung`; the 16 new ones are `"status": "draft"` until the owner reviews them. The 9 existing cases: `sam_strike` trivial; `defend_airbase`, `convoy_intercept`, `timed_waves`, `branch_recover`, `naval_strike` mixed; `island_sam_strike` (the Ignus carrier strike), `midnight_hammer`, `night_rescue` hard.
  - `iraqi_freedom` expected two or more Boscali Brawlers (`CAS1`) spawned as a second wave; since E4 it expects two or more Boscali AI aircraft with a strike loadout.
  - Eight drafts across the three rungs have a hand-written spec in `eval/fixtures/` that scores PASS against its case (`tank_hunt`, `bomb_factory`, `patrol_boat`, `strike_rtb`, `cap_waves`, `iraqi_freedom`, `three_phase`, `capture_airbase`); the tests build each one.
- [x] D3. **owner:** a runner for the field-test loop and a baseline score per model. Default: `claude -p` scripts, one model at a time, with the cost logged.
  - **owner (decided):** model-agnostic. `eval/run.py` drives any model through four tools defined once (`catalogUse`, `missionEngine`, `read_file`, `write_file`), each a subprocess of the repository's own command line with a timeout, clipped output, writes confined to the case folder and `eval/` unreadable. Adapters: the Anthropic Messages API, any OpenAI-compatible endpoint, and `claude -p` (no tool loop of its own; see `testPromptGuide.md` for what it lacks). Plain `urllib`, no new dependency.
  - Limits on turns, tool calls and wall-clock time; a JSONL transcript per case and a `result.json` in the git-ignored `eval/runs/`; the run ends with the batch score. Tested offline with a scripted fake provider that builds `tank_hunt` to PASS.
  - Open: the baseline itself (no provider has been run; the owner decides when to spend).
- [x] D4. **owner (dropped, December 2026):** the original texts are not restored; `midnight_hammer` and `night_rescue` stay as ordinary hard cases with their reconstructed requests.
- [x] Follow-ups to phase D (owner, December 2026):
  - `CLAUDE.md` and `AGENTS.md` at the root send an agent asked for a mission straight to SKILL.md, with the house rules; README and ONBOARDING point to them.
  - ROADMAP ends with "Future considerations" (a guided OODA-style mode, packaging for other agent hosts, campaigns and a few more), each tagged *(future)*.
  - `deep_strike`, `column_hunt` and `joint_probe` lost their build numbers (`BUILD`, the `_b<BUILD>` names, "build N" and the b1-b6 wording, also in `compose.py`); all five examples rebuild with PASS.

---

## Phase E: plan before placing (the architecture review)

- [x] E1. **The intent block becomes the plan (a "threat list").**
  - Each entry gives where (a place or a relation, not coordinates), why (the words of the request it answers) and, for aircraft, the declared loadout.
  - A new `missionEngine.py plan NAME --spec FILE` checks the plan alone, before any placement: unit, weapon and preset keys exist; the side fits `faction-use.json`; every entry quotes the request.
  - Units name the plan entry they fulfil (`for: ID`), and INTENT, PLACEMENT and the brief trace back to it.
  - Update `SKILL.md` so the order is request → plan → `plan` check → spec → build.
  - Done: `intent.plan` entries (`id`, `side`, `type`, `count`, `where`, `why`, `loadout`, `role`, `note`) and `intent.request`; `nomlib/plan.py` and `missionEngine.py plan NAME [--spec FILE] [--json]` (writes nothing). A misfit side is a warning; a why not quoted from the request is a warning. `build` repeats the check (missing where or why warn and still build), warns about units without `for` and about type or side mismatches, adds a `plan.ID` INTENT row per entry and shows each unit's entry and where in PLACEMENT. Old specs build unchanged. In plan form: the `sam_site` pattern, the `iraqi_freedom` fixture and SKILL.md's worked example. Tests in `tests/test_plan.py`.
- [x] E2. **Placement by relation.**
  - Anchors relative to an airbase or unit: `{"from": "Maris Airport", "bearing": 300, "km": 8}`.
  - Heading-relative offsets (`ahead`, `right`). Make it clear that `bearing` is absolute.
  - Named places once phase F exists.
  - Done: `{"from": AIRBASE | UNIT ID, "bearing", "km"}` (airbase display names resolve through `airbase_key`; `bearing` absolute, said in the docs and the errors; km over 200 refused as "not metres") and `{"from": UNIT | "Player", "ahead"|"behind"|"left"|"right": KM}` along the unit's heading (an airbase has none: refused). The old `at` forms stay. Named places wait for phase F.
- [x] E3. **Placement budgets in `compose site`:** for example "6 SAM sites in this area, at least 1 km apart". Report what was placed rather than spreading units silently. Add `avoid: [ids]`.
  - Done: `compose.py sites` (and `compose.sites()`) places up to N sites of one type in a circle, at least D m apart, nearest the centre first, never wider; it reports "placed P of N" and why the rest did not fit (exit 1 when short), and gives a StratoLance launcher its radar truck 40 m away. `--avoid IDS --spec FILE` keeps sites `--avoid-m` (default `AVOID_M`, 1000 m, a design default) from those units, groups or events. `auto` takes `avoid: [ids]` and `avoid_m`; `compose site` takes `avoid` for every auto position.
- [x] E4. **Loadouts: custom first, presets as a floor.**
  - Docs and `use` lead with each station's options.
  - `use` prints every preset's contents.
  - Role presets (air, strike, SEAD, anti-ship) are built from game keys.
  - The build warns when a friendly strike group carries no anti-surface weapon.
  - Fix `armed`, which takes the first option on every station (`nomlib/builder.py:215-230`).
  - Done: `nomlib/loadouts.py` builds `air`, `strike`, `sead`, `antiship` (and `ROLE_hook`) from each aircraft's station options, by the catalog's role scores and weapon classes (anti-ship from the `AShM` mount rule); a role the aircraft cannot fill is refused with the roles it can. `armed`/`armed_hook` are refused ("pick a role ..."); every use was migrated. With no loadout an aircraft takes its plan entry's loadout, else the role most of its stations carry (a build NOTE). `use AIRCRAFT` leads with the stations (each weapon's role) and prints every preset. The build warns (`strike-no-surface`) when a friendly AI aircraft or group with a strike, SEAD or anti-ship role carries no weapon for it. `intent.loadouts` / `expect.loadouts` count AI aircraft by role; `iraqi_freedom` now expects `{"Boscali": {"strike": {"min": 2}}}` instead of the CAS1 stand-in. Tests in `tests/test_loadouts.py`.
- [x] E5. **Errors a harness can feed back.** Every problem carries a path (`units[3]` or the unit id), a rule id and a one-line fix. Add `--json` to `new`, `add` and `set`. Keep the prose for people.
  - Done: `nomlib/problems.py` (`Problem`: path, id, rule, message, fix, bucket; a string, so the prose is unchanged). Compile problems carry paths down to `events[2].do[0]`; verification findings carry rules.json rule ids and their new `fix` lines. `build --json`, `new --json`, `add --json`, `set --json` and `plan --json` give `problems` as objects. `eval/run.py` asks `plan` and `build` for JSON and puts the problems first, one line each; `evaluate.py` buckets by rule id through one explicit table, with the old text match as the fallback.
- [x] E6. **Reject invalid edits (owner agreed the scope).** `add` and `set` refuse only problems local to the new entry: unknown fields, wrong types, unknown keys.
  - Done: `compile.check_entry` checks one entry alone (component fields and types, unit, building, weapon and preset keys, a position's own form, event triggers and actions); `add` and `set` refuse with a targeted error and save nothing. A reference to an id not defined yet is left to `build`. `set` refuses only problems it brings in.
- [x] E7. The brief is drafted from the plan's reasons, so it says why each threat is there.
  - Done: `brief --draft` copies the plan's entries (id, side, type, where, why) under `_plan` for the writer, and the threat table (Basic template) shows each threat's why under its name.
- [x] E8. Air starts keep the 5,000 m AGL default (decided). Make the build line more visible. If play shows crashes or ignored objectives, change it to an error.
  - Done: PLACEMENT marks each such aircraft `AIR START`, an `AIR START DEFAULT` line names them, and a passing build prints it under `FOR THE HANDOVER` (`air_start` in `--json`). Still not an error.
- [x] E9. The rest of the regression suite: the remaining `ops` edits (remove, clone, move, loadout, refusals), `sweep`, and a corrupt `spec.json`.
  - Done: `tests/test_ops.py` (remove with and without cascade, clone, move, loadout presets and refusals with nothing changed, the CLI refusal, sweep, three corrupt spec files).

---

## Phase F: map understanding (needs A8)

- [x] F1. Derive regions from the new ground (lobes, massifs, the inland sea and its channels, islands, flat zones), then name them once by hand. **owner:** check whether the game names regions or towns anywhere; if it does, use its names.
  - Done: `world/places.json` by `tools/extract/places.py --missions DIR` (or UnityPy on resources.assets). Heartland 60 places (16 game names), Ignus 73 (16). The game's map assets name only the airbases (byte search of sharedassets1.assets); the other game names come from the 39 built-in missions: their custom airbases (Agrapol City Supply Point, North/South Coast Enrichment Plant, Maris Heliport, The Farm, Camp Westpoint, Southgate Plaza, Riven Beach, Bridgehead Operations Base, West Coast Landing) and five places named in mission text and anchored by a named place, each quote checked by the script (Boscali Island, Vigil Cay, Agrapol City, Broken Atoll, Central Inlet). Everything else is a `repository label` with its evidence. The main Heartland landmass has no necks under 4 km, so it has no lobes; its parts are labelled by thirds of its extent. Inlets under 3 km² are not listed. Lookup layers at 400 m.
- [x] F2. A text overview per map: size, regions, airbases with coordinates, towns, roads, and a small ASCII map.
  - Done: `catalogUse.py map MAP` (alias `overview`; `tools/overview.py`): regions, airbases and named sites with coordinates, grid and region, towns, road networks (the places each passes), bridges and a 72/80-column ASCII map with grid letters and km columns. It stands alone; `eval/run.py` offers `map`, `overview` and `places`, and its `read_file` answers a PNG with a pointer to `map`. SKILL step 2 reads the map before the plan.
- [x] F3. Positions that name a place (`{"place": "...", "auto": "land"}`), area queries, and "along a road" or "in a town" sites from A8.
  - Done: `{place}`, `{place, auto: land|water|road|town}` (inside the place when it is an area), `near: {place}`, `{from: PLACE, bearing, km}`, plan `where: {place}` and `from: PLACE`; case-insensitive with "did you mean". `auto: "road"` (a point on the game's road centrelines every 100 m, 150 m off bridges unless `bridges: true`) and `auto: "town"` (such a point inside a built-up area). `catalogUse.py where` takes X Z, a grid reference or a place and names the places a point is in or near; `places MAP [--kind] [--near X Z|PLACE] [--km] [--source]`. Tests in `tests/test_places.py`.
- [x] F4. **owner:** whether the agent also gets a picture of the map. Default: text only.
  - Decided: text first, plus `world/maps/Terrain1.png` and `Terrain_naval.png` (0.55 and 0.09 MB; relief shading, sea, roads, towns, bridges, airbases, labels, the 10 km grid with 1 km ticks) by `tools/extract/render_maps.py` (Pillow in `requirements-extract.txt`). Everything the picture shows is reachable as text.
- [x] Loadout default (owner, December 2026): `mixed` (and `mixed_hook`) in `nomlib/loadouts.py`: anti-air missiles on the stations only they fit, else on the shared stations the game names "outer", else the last shared one; the strike preset's choice elsewhere; an aircraft that cannot carry both gets the role it can (strike, air, sead, antiship). It is the default with no loadout and no plan loadout; catalog `loadout_presets`, `use`, SKILL, REFERENCE and the components say so. Tests in `tests/test_loadouts.py`.

---

## Phase G: remaining playability items (carried from ROADMAP phases 2 and 3)

- [x] G1. Stale events: an optional `about: id` (**owner** agrees the field).
  - Done: event `about: ID` (unit, group or event). `Compiler.stale_checks` warns (rule `stale-event`) when the message can start only after that unit is destroyed or removed or that event completed, when it can still fire after them because nothing stops it, and when a `reached`/`near_units` zone lies beyond the unit's catalog sight and weapon reach. SKILL, REFERENCE, `action.message`; tests in `tests/test_phase_g.py`.
- [x] G2. The armour-aware feasibility estimate: count multiple hits on armoured targets (`analysis.py:284`). The thresholds still need play (`unk.weapon-vs-armour`).
  - Done: `analysis.hits_needed`. The catalog holds no hit points and no pierce or blast damage for most missiles (AGM-48 is 0/0), so damage cannot become hits; the estimate uses the one run as it stands (`combat.armour-tier-observed`): a target of damage tolerance 3 or more that the best guided weapon outrates by at most one tier, or does not reach, counts three hits (three AGM-1 on the MBT1), everything else one. The sortie count and the message say `N hits for M targets`; such a finding (and the armour-tier one) carries `relies: [unk.weapon-vs-armour]`, which `build` adds to RELIES ON (`analysis.relies_of`). No example changes. Tests in `tests/test_phase_g.py`.
- [x] G3. The difficulty score at a fixed attack height leaves out the StratoLance floor and the Boltstrike line of sight. Use the role or the declared approach instead.
  - Done: `analysis.approach_agl` (the player's declared start height in the air, else `ATTACK_AGL_M`), the catalog band per weapon (StratoLance floor 500 m), `analysis.sight_line` on the game terrain from `SAM_MAST_M` (design default, 3 m).
- [x] G4. RELIES ON:
  - flag `unk.ground-start`, `unk.ignus-airbase-owner`, and the `agl`-inside-`at` trap;
  - stop dropping unknowns on verified components.
  - Done: `unk.ground-start` for an AI aircraft standing at an airbase; `unk.ignus-airbase-owner` when an Ignus native airbase is named; `unk.auto-town` for `auto: town`; `agl`/`alt` inside `at` is an error (rule `agl-in-at`), in build and `add`/`set`; a verified component's unknowns are listed, except those the build checks case by case (`CONDITIONAL_UNKNOWNS`: ground start, neutral units, routes and roads, ...).
- [x] G5. Mark the limits of static analysis in the report (conditional on the player, unchecked contents).
  - Done: `metrics.success` and a `success conditional` line, ends marked conditional; a graph note for a timer a conditional stopper can stop; an `unchecked` line (faction, settings, player.aircraft schema-checked only); an `Other` side line.
- [x] G6. Depth: use `depth.max_flat` in the intent check; a `patrol` generator; line of sight in the way-in estimate (the line of sight can use the new terrain).
  - Done: `intent.depth.max_flat` against the depth line's `flat` share; `compose.patrol` / `compose.py patrol` (spawns with headings, `--every` timed; no waypoints, documented); the way-in counts a unit only with a `sight_line`.
- [x] Follow-up: `unk.spawn-ships` (about containers) is conditional and listed only when an event spawns a container; column_hunt and iron_dawn no longer list it.
- **Left open after the second Phase G pass (December 2026; the owner's decisions are made):** G3 (difficulty at the declared approach height, StratoLance floor and Boltstrike line of sight on the game terrain), G5 (static-analysis limits in the report) and G6 (`depth.max_flat` in INTENT, `compose patrol`, line of sight in the way-in estimate) were not started; all three are now done. G5 detail: a mission whose success depends on the player reads "conditional"; a timer stopped by a conditional stopper is noted; `faction`, `settings` and `player.aircraft` contents are schema-checked only; faction names other than Boscali and Primeva report as "Other". G6 detail: `compose.py patrol` (and a library function) is a set of spawns and headings, optionally timed, because AI aircraft take no waypoints, only a spawn position and heading (say so plainly). G3 detail: the declared approach altitude (plan, or the player's `agl`/`alt`) with `ATTACK_AGL_M` as the fallback; the StratoLance floor from the catalog's target altitude band; line of sight on `tools/terrain.py`. **Owner decided (December 2026): one spelling for every environment field.** The spec uses snake_case in settings and the action (`cloud_altitude`, `wind_speed`, `wind_turbulence`, `wind_heading`, ...); the camelCase spellings are refused with `old-spelling`, naming the right field; the compiler writes the game's names; migrate examples, patterns, fixtures, eval cases, tests and docs. Done: every environment field snake_case in settings and the action, camelCase refused as `old-spelling`; no example, pattern, fixture or eval case used the camelCase names; tests, components, SKILL.md and REFERENCE.md migrated.
- [x] G7. Docs the agent lacks:
  - one vocabulary for weather and time;
  - how to let the player choose an aircraft;
  - helicopter air-start speeds.
  - Done: `weather` and `time_of_day` in `settings.environment` and the action; the game's `weatherIntensity`/`timeOfDay` refused (rule `old-spelling`) in build and `add`/`set`; unknown environment fields refused; editor ranges warned. Choosing the aircraft documented from the catalog's `rank`/`cost_musd` with `unk.player-aircraft-choice`; helicopter air-start speed has no fact: `unk.helo-air-start-speed`. Examples, the iraqi_freedom fixture and `catalogUse.py` examples migrated.
- [x] G8. Briefing: list relative timed calls in every template, or warn when a forced variant hides one.
  - Done (the warning): `briefing.relative_timed` and a `warnings` line when basic or standard is forced and a timer started after a phase spawns or speaks.

---

## Phase H: close-out

- [ ] H1. pytest, pyflakes and `python tools/terrain.py` are clean. Every example and evaluation case builds. The before-and-after evaluation scores are recorded.
- [ ] H2. Docs agree with the code: `SKILL.md`, `REFERENCE.md`, `README.md`, `ONBOARDING.md`, `testPromptGuide.md`.
- [ ] H3. `ROADMAP.md`:
  - each finished item moves to "Done";
  - the pins in section 0 are closed or restated;
  - the Data section names the game source of the terrain.
- [ ] H4. Memory: the terrain reference, the game data sources, and the catalog single source.
- [ ] H5. `LEDGER.json` entries for the work. Commit only when the owner asks.
- [ ] H6. A list of the play tests left for the owner:
  - the 15 m floor;
  - weapon against armour;
  - the SAM network;
  - vehicle routes;
  - objectives started after their targets died;
  - ejecting over the city.
- [ ] H7. Retire this file once everything in it is either in `ROADMAP.md` or done.
