# Mission Generator UI: Build Specification

Target repository: `NuclearOption-Reference` (game build 0.34.1, mission `JsonVersion` 6). Specification version 1.0.
Everything below is grounded in the repository as read (ONBOARDING, README, GUIDE, ROADMAP, `library/`, `tools/`, `registries/`, `rules.json`). Where the spec names a function, it exists with that signature today unless it is marked **NEW**.

## Table of contents
1. Purpose, users, goals, non-goals
2. Architecture
3. The Recipe
4. The Option Catalogue (with the difficulty model)
5. The Generator
6. The UI
7. API contract
8. Data governance
9. Testing and quality plan
10. Phased delivery plan
11. Risks and mitigations
12. Open questions and glossary
- Appendix A: existing framework entry points relied on
- Appendix B: traceability, option group to evidence files
- Appendix C: proposed new unknowns

---

## 1. Purpose, users, goals, non-goals

### 1.1 Purpose
A local application in which a person picks options from drop-downs, presses **Generate**, and gets a complete, playable Nuclear Option mission. The mission is built by the repository's existing spec compiler, has passed the validator and the graph analysis, and can be installed into the game through the existing install guard. Generation is pseudo-random: the same recipe (options plus seed plus generator version) always gives the same mission; another seed gives a different but comparable mission.

### 1.2 Users
| User | Need |
|---|---|
| The owner (player) | Fresh missions without writing JSON; trust that nothing in them depends on a guess unless they asked for it |
| An agent (Claude or similar) | The same engine from the command line (`nom.py generate RECIPE`), JSON in and out |
| A maintainer | When a session closes an unknown, one data edit turns on an option; tests say what to change |

### 1.3 Goals
- G1. Every offered option maps to a framework primitive whose behaviour is backed by a fact in `library/facts.json`. The mapping is data (the catalogue) and is tested.
- G2. Options that rely on an open unknown (`library/unknowns.json`) or on behaviour no fact covers are hidden behind an explicit "experimental" switch, with the unknown's text and its "how to settle" shown in the UI.
- G3. 100% of generated missions compile, pass `validate_mission.validate` with `ok: true`, have no graph problems and no dangling references; every remaining warning is on an explained-warnings list.
- G4. Reproducible from a recipe of a few hundred bytes. Explained: every random choice is logged with its reason and evidence, and a briefing is generated.
- G5. Reuse: `compile_spec`, `mission_builder`, `terrain`, `grid`, `validate_mission`, `graph.analyze`, `ops.Mission.dangling`, `install.install_mission`. No second compiler, no second validator.
- G6. Offline, Windows-first, no build toolchain, no new runtime dependency beyond the Python standard library and the existing `jsonschema`.

### 1.4 Non-goals
- Orders for AI aircraft. The format has none (`format.aircraft-no-orders`); the generator only chooses start position, heading, speed, loadout and where they can land.
- Campaigns, persistent state between missions, multiplayer settings, liveries.
- Editing existing missions in the UI (use `nom.py ops`).
- Claims about AI combat effectiveness. No fact says how well AI aircraft or air-defence vehicles fight the player; difficulty changes counts, composition, time and information, not proven lethality.
- Economy-driven play (`unk.economy`, `unk.restrictions-purchase`, `unk.effects`), weapon restrictions (`loadout.restrictions` shows they do not remove weapons from placed aircraft).
- Running the game. Game runs are an optional smoke path (section 9.6) by the maintainer, never by the UI automatically.

---

## 2. Architecture

### 2.1 Components
| # | Component | Where | Role |
|---|---|---|---|
| C1 | Option catalogue (data) | `library/generator/catalogue.json` **NEW** | Every option, its values, defaults, form rules, primitive mapping, evidence, status |
| C2 | Generator data | `library/generator/forces.json`, `areas.json`, `templates.json`, `explained_warnings.json`, `presets/*.json`, `golden.json` **NEW** | Composition tables, named areas, scenario templates, warnings that are expected and why, shipped presets, golden hashes |
| C3 | Recipe schema | `library/generator/recipe.schema.json` **NEW**, generated from C1 | Validates recipes; regenerated and compared by the tests (like entity cards) |
| C4 | Engine modules | `tools/nomlib/{recipe,streams,catalogue,sites,forces,templates,safeguards,generate,briefing,preview}.py` **NEW** | Recipe to spec to mission; uses the existing compiler and validator |
| C5 | CLI | `tools/nom.py` gains `generate` and `options` **NEW subcommands** | Agent and test entry point |
| C6 | Local server | `tools/ui.py` **NEW** (stdlib `http.server`) | Serves the page and a JSON API on 127.0.0.1 |
| C7 | Front end | `tools/ui_static/index.html`, `app.js`, `app.css` **NEW** | Data-driven single page, vanilla JS, SVG/canvas preview |
| C8 | Existing framework | `tools/nomlib/compile.py`, `graph.py`, `ops.py`, `library.py`, `tools/mission_builder.py`, `terrain.py`, `grid.py`, `validate_mission.py`, `install.py`, `paths.py` | Unchanged; called |

### 2.2 Data flow
```
 Browser (tools/ui_static)                     tools/ui.py (127.0.0.1, token)
 +-------------------------+   GET /api/catalogue    +------------------------------+
 | form built from         |<------------------------| catalogue.load()             |
 | catalogue JSON          |   POST /api/resolve     | catalogue.evaluate(form)     |
 |                         |------------------------>|  -> enabled values, adjust.  |
 | Generate                |   POST /api/generate    +--------------+---------------+
 |                         |------------------------>               |
 +-------------------------+                                        v
                                     generate.generate(recipe)  [tools/nomlib/generate.py]
                                       1 recipe.load_recipe  (schema, defaults, migrate)
                                       2 streams.Streams(seed, rerolls)  (per-subsystem PRNG)
                                       3 catalogue.resolve_random -> resolved options + decisions
                                       4 templates.TEMPLATES[type](ctx) -> spec fragments
                                            uses sites.* (terrain.py, grid.py), forces.*
                                       5 safeguards.apply(spec, ctx)  (landing, ends, capture distance)
                                       6 compile.compile_spec(spec)   (EXISTING: validator + graph inside)
                                       7 checks: ops.Mission(m).dangling(), explained warnings, invariants
                                       8 retry with attempt salt (max 8) on a classified failure
                                       9 briefing.render, preview.build
                                                   |
                       mission JSON, report, briefing, preview, decisions, recipe
                                                   |
            POST /api/install {recipe, name} --> regenerate from recipe --> install.install_mission(
                                                   name, mission, out/, "nomgen")  and game Missions folder
                                                   RefusedOverwrite -> HTTP 409 shown to the user
```

### 2.3 Technology choice
**Recommended: Python standard library HTTP server (`http.server.ThreadingHTTPServer`) + one static page in vanilla JavaScript (ES modules, no framework, no bundler), launched by `python tools/ui.py`.**

| Option | Verdict | Reason |
|---|---|---|
| stdlib `http.server` + static page | **Chosen** | Zero new dependency (requirements stay `jsonschema`); works offline; Windows and CI Linux identical; handlers are plain functions that tests call in-process; the browser gives a capable map canvas and accessible form controls |
| FastAPI + uvicorn | Rejected | Adds pydantic, starlette, uvicorn, an ASGI model and version drift for 8 endpoints; no benefit at this scale |
| Flask | Rejected (close second) | One dependency (plus Werkzeug etc.); acceptable, but the standard library does the same here; revisit if the API grows past ~20 endpoints |
| Tkinter desktop app | Rejected | No good map rendering, harder to make accessible, UI logic not testable without a display |
| Electron / Tauri | Rejected | Node or Rust toolchain, large install, against "no build toolchain" |
| Streamlit / Gradio / NiceGUI | Rejected | Heavy dependencies, rerun-the-script state model fights per-section locks and re-rolls, hard to keep deterministic |
| React/Vue SPA | Rejected | Needs npm and a build; the page is a form, a preview and four panels |

### 2.4 Process model (Windows)
- `python tools/ui.py [--port N] [--no-browser] [--host 127.0.0.1]`. Default port 0 (the OS picks a free port); prints `Nuclear Option mission generator: http://127.0.0.1:<port>/?t=<token>` and opens it with `webbrowser.open` unless `--no-browser`. Ctrl+C stops it (exit 0).
- Binds to 127.0.0.1 only; `--host` accepts only loopback addresses (exit 2 otherwise).
- A random per-launch token (`secrets.token_urlsafe(24)`) is embedded in the served page and required in the `X-NOR-Token` header of every POST; requests whose `Host` header is not `127.0.0.1:<port>` or `localhost:<port>` are refused (DNS rebinding). No CORS headers. Request bodies over 1 MB are refused.
- On start a background thread warms the site caches (section 5.4, about 1 s per map); requests that need them wait on an `threading.Event`.
- CLI conventions of the repo: module docstring with a `Usage:` line, argparse, `--help` exit 0, bad arguments exit 2, a missing prerequisite exit 2.
- Optional (not tracked): the owner can make a desktop shortcut to `pythonw tools\ui.py`.

### 2.5 Directory and file layout (all new files)
```
library/generator/
  catalogue.json            option catalogue (section 4), the single source of the form
  recipe.schema.json        generated from catalogue.json (catalogue.py --write-schema); tests compare
  forces.json               vehicle/aircraft pools per class, threat points, difficulty budgets
  areas.json                named areas per map (derived from registries/airbases.json centres)
  templates.json            per mission type: parameter ranges (distances, timings, counts)
  explained_warnings.json   warning id/pattern -> condition -> explanation -> evidence
  golden.json               golden recipes -> sha256 of canonical mission and briefing
  presets/quick_strike.json, presets/training.json, presets/hard_defense.json ...
tools/nomlib/
  recipe.py streams.py catalogue.py sites.py forces.py templates.py safeguards.py generate.py briefing.py preview.py
tools/ui.py                 server and launcher
tools/ui_static/index.html app.js app.css
tools/test_generator.py     new test script (same harness style as test_framework.py)
out/ui/                     (git-ignored, exists already as out/) presets.json, history.jsonl, generated folders
```
Naming follows the repo: snake_case modules in `tools/nomlib/`, data in `library/`, one test script per area registered in `tests/test_suites.py`. `sessionlib.py` is **not** modified: its outputs are pinned by byte-for-byte regeneration of played sessions and it is Heartland-only; `sites.py` reimplements the map-generic parts on top of `terrain.py`.

Repository bookkeeping:
- `tools/index.py` is extended: glob `library/generator/*.json` and `library/generator/presets/*.json` as `data:`; `tools/ui_static/*` as `tool:ui_static/<file>` (summary from the first comment line); each catalogue option as a new kind `option:<id>` (summary = label + status). Then `python tools/index.py`; `--check` runs in the tests.
- `tests/test_suites.py` parametrize list gains `"test_generator.py"`.
- Docs: one line each in README (tools), ONBOARDING section 4 (tools) and section 5 step 4 (update the catalogue), SKILL.md ("bulk or random missions: `nom.py generate`"), `library/DESIGN.md` gains a "Generator" layer row. No new top-level document.

### 2.6 Dependencies
| Dependency | Status |
|---|---|
| Python 3.11+ | as CI (`.github/workflows/tests.yml`) |
| `jsonschema>=4.18` | existing |
| Standard library only otherwise (`http.server`, `json`, `hashlib`, `secrets`, `threading`, `webbrowser`, `base64`, `struct`) | |
| Browser: any current Edge/Chrome/Firefox | no CDN, no web fonts, works offline |

---

## 3. The Recipe

### 3.1 Principles
- Small, human-editable, canonical JSON. Holds **only inputs**; everything else is derived.
- No paths, usernames, machine names or timestamps (privacy rule, ONBOARDING 2.7). History entries add a timestamp in `out/ui/history.jsonl` only, never in the recipe.
- `recipe_id` = first 12 hex of SHA-256 of the canonical JSON (keys sorted, separators `(",", ":")`, UTF-8) of `{recipe, generator_major_minor, seed, variety, rerolls, experimental, options}`. Shown in the UI, the briefing and the mission description.

### 3.2 Schema (normative; `recipe.schema.json` is generated from this plus the catalogue)
| Field | Type | Required | Default | Meaning |
|---|---|---|---|---|
| `recipe` | integer, const 1 | yes | 1 | Recipe format version |
| `generator` | string semver `^\d+\.\d+\.\d+$` | yes | current | Generator version that made it |
| `catalogue` | string, 12 hex | no | current | Hash of `catalogue.json` (informative; mismatch -> notice) |
| `name` | string matching `^[\w][\w .+()-]{0,59}$` | no | `NOR_<type>_<recipe_id[:8]>` | Mission folder name (install's own regex) |
| `seed` | integer 0..2^32-1, or string 1..64 chars | yes | random at creation | Base seed; a string is hashed (SHA-256, first 8 bytes) |
| `variety` | enum `low`,`medium`,`high` | no | `medium` | How wide the random ranges are (5.3) |
| `rerolls` | object: stream name -> integer >= 0 | no | `{}` | Per-stream salt; incrementing re-rolls only that stream |
| `locks` | array of stream names | no | `[]` | UI state: streams the user locked (reroll buttons disabled); does not affect output |
| `experimental` | boolean | no | `false` | Allows options with status `unconfirmed` |
| `options` | object: option id -> value or `"random"` | yes | catalogue defaults | Values; `"random"` only for options with `randomizable: true` |
| `notes` | string <= 500 | no | `""` | Free text; not used by the generator |

Stream names (enum): `options`, `area`, `airbases`, `forces`, `placement`, `routes`, `timing`, `conditions`, `phases`, `text`.

`options` holds one property per catalogue option id with that option's JSON type and enum (generated). Unknown option ids are an error (`invalid_recipe`), not ignored: the game ignores unknown fields silently (`load.unknown-fields`), the generator must not.

### 3.3 Versioning and migration
- `recipe` (format): `recipe.MIGRATIONS = {1: None}`; a future `2` adds `migrate_1_to_2(obj) -> obj`. `load_recipe` applies migrations in order and records them in `report.migrations`.
- `generator` (semver) policy, enforced by golden tests (9.4):
  - patch: no output change for any recipe (golden hashes unchanged);
  - minor: new options or values only; existing recipes give byte-identical output;
  - major: output may change; `golden.json` is regenerated in the same change with a changelog line in `library/generator/catalogue.json` `"changelog"`.
- Loading a recipe whose major version differs from the running generator: the UI shows "Made with generator X.Y; this generator (Z.W) builds a different mission from it" and still generates. Exact reproduction of an old major needs the matching git commit (the recipe plus `generator` names it).
- Options removed from the catalogue are mapped by `catalogue.json` `"renamed"` / `"removed"` tables: removed option -> dropped with a notice; renamed -> moved.

### 3.4 Worked example A: a normal strike on Heartland
```json
{"recipe": 1, "generator": "1.0.0", "seed": 48213, "variety": "medium",
 "options": {"mission.type": "strike", "difficulty.level": 3, "world.map": "Terrain1", "world.area": "random",
  "player.faction": "Boscali", "player.aircraft": "Fighter1", "player.start": "air", "player.loadout": "auto",
  "conditions.time_of_day": "day", "conditions.weather": "clear", "conditions.wind": "calm",
  "enemy.ground_mix": "mixed", "enemy.air_threat": "auto", "win.rule": "all", "lose.player_crash": false,
  "intel.reveal": "auto", "mission.length": "medium"}}
```
Result (illustrative): AO picked by the `area` stream on flat land near grid `Hk74`; three target groups (MBT1 x2 + 6x6_1_IFV, SPAAG1 + Truck2-M, MBT x3), each a `destroyed` event with order `all`; `Win` = `events_done` over the three; one enemy Fighter1 pair spawned at 140 s from 30 km east; Primeva given Sandrift Airbase because Fighter1 was seen at rest there; time limit 900 s -> Defeat; Boscali player in a Fighter1 at 7,000 m, 28 km west, heading toward the AO.

### 3.5 Worked example B: hard airbase defence at dusk, locked area
```json
{"recipe": 1, "generator": "1.0.0", "seed": "maris-dusk", "variety": "high",
 "rerolls": {"forces": 2}, "locks": ["area", "conditions"],
 "options": {"mission.type": "airbase_defense", "difficulty.level": 4, "world.map": "Terrain1",
  "world.area": "maris", "player.aircraft": "CAS1", "player.start": "air",
  "conditions.time_of_day": "dusk", "conditions.weather": "scattered", "conditions.wind": "moderate",
  "lose.player_crash": true, "enemy.air_threat": "none", "mission.length": "short"}}
```
Re-rolling `forces` twice changed the attacking group's composition only; area, placement of the player, timings and conditions are unchanged because they come from other streams (5.2).

### 3.6 Worked example C: experimental two-phase recon then strike with return to base
```json
{"recipe": 1, "generator": "1.0.0", "seed": 7, "experimental": true,
 "options": {"mission.type": "operation", "operation.phases": ["recon", "strike"], "operation.order": "fixed",
  "difficulty.level": 2, "player.start": "airbase", "player.home_airbase": "Maris Airport",
  "win.return_to_base": true, "player.aircraft_experimental": "SmallFighter1", "intel.reveal": "on_phase"}}
```
`player.start: airbase` makes `player.aircraft` irrelevant (bought in the game at Maris; `player.aircraft_experimental` is then rejected by the form rules with a message, shown here to illustrate a conflict). `win.return_to_base` is `limited` (played-only evidence). The recipe needs `experimental: true` only if an `unconfirmed` value remains after form rules.

---

## 4. The Option Catalogue

### 4.1 Status vocabulary (UI level, reconciled with `library/DESIGN.md`)
DESIGN allows two component statuses, `verified` and `not tested`. The catalogue refines how an **option** relates to them:

| Status | Definition | UI |
|---|---|---|
| `verified` | The behaviour the option is for was seen (facts cited); the values offered stay inside what was run; no cited unknown touches the offered values | Normal |
| `limited` | The core behaviour was seen (facts cited) but part of the offered range was not run, or the evidence is one run or played-only; every gap is an open unknown cited in `limits` | Normal, with an "i" badge: "Seen in the game; not run for: ..." (text from the unknown) |
| `unconfirmed` | The behaviour the option is for has no fact, uses a `not tested` component, or depends on an open unknown | Hidden unless "Show experimental options" is on; selecting one opens a dialog quoting the unknown's `text` and `how`; the recipe gets `experimental: true`; the briefing and the in-game start message say EXPERIMENTAL |
| (absent) | Known not to work or to have no effect | Not in the catalogue |

### 4.2 Catalogue entry format
```json
{"id": "conditions.weather", "group": "conditions", "label": "Weather", "control": "select",
 "type": "string", "values": [{"v": "clear", "label": "Clear", "maps": {"weatherIntensity": 0.0}},
   {"v": "scattered", "label": "Scattered cloud", "maps": {"weatherIntensity": 0.25}}],
 "default": "clear", "randomizable": true, "stream": "conditions",
 "primitive": ["settings.environment.weatherIntensity", "action.environment.weather@start"],
 "status": "limited", "facts": ["out.environment-effect", "out.wind-push"], "unknowns": ["unk.environment"],
 "limits": "Only weather 1.0 with time 22 h and wind 25, and weather 1.0 alone, were seen; other values were not compared on screen.",
 "help": "Sets the sky at the start of the mission."}
```
Per value, an optional `status`, `facts`, `unknowns` override the option's (a single option can offer verified and unconfirmed values). Form rules are a separate list (4.15).

### 4.3 Group: Mission type (`mission.type`, select, stream `phases`)
| Value | Template (5.5) | Built from | Facts | Status | Constraints |
|---|---|---|---|---|---|
| `strike` | Destroy ground target groups | pattern `timed_waves`/`assault_phases` phase 1; `trigger.destroyed`, `trigger.events_done`, `action.end` | obj.destroy, obj.multi-destroy, obj.complete-other, obj.complete-any-all, out.endgame, spawn.held-back | verified | Heartland (Ignus has almost no flat land: 5 of 6,561 sampled 2 km cells) |
| `convoy` | Destroy a moving convoy before it "escapes" | `group.convoy`, `trigger.destroyed`, escape timer | unit.orders-label, unit.orders-work, obj.destroy, obj.waitseconds | limited | Escape is a timer from route length at the observed ~15 m/s; the game reports no arrival. Vehicle type MBT1 (only type seen driving) |
| `airbase_defense` | Destroy attackers before they capture your airbase | pattern `airbase_defense` | obj.capture-primeva, out.endgame-side, out.endgame-both-ways, obj.destroy, spawn.held-back | limited | Maris Airport only (capture took about a minute there; 3 s at the three strips, which leaves no play). One run of timing |
| `ground_assault` | Destroy defenders, then a friendly APC captures the enemy airbase | pattern `assault_phases` | obj.capture, out.capture-any-all, out.capturable-false, obj.destroy, spawn.held-back | verified | Target airbase one of K92 Highway Strip, Dustbowl Highway Strip, South Boscali General Aviation, Maris Airport (capture run there); others `unconfirmed` (`unk.capture-orders` plus Appendix C) |
| `waves` | Survive and clear timed waves | pattern `timed_waves` | obj.wait-chain, spawn.held-back, obj.destroy-spawned, obj.complete-other | verified | |
| `survive` | Stay alive until the timer | `trigger.seconds` -> Victory, `trigger.crash` -> Defeat | obj.waitseconds, obj.crash, out.endgame | limited | `crash` completed in play only (`unk.player-triggers-headless`) |
| `recon` | Fly a route of waypoints in order; optional spot at the end | `trigger.reached` (in_order), `trigger.spot`, `action.reveal` | obj.reachwaypoints, obj.multi-reach, obj.spot-range, out.reveal-effect | verified (reach); spot step `limited` | Spot needs low altitude within ~3.4 km (`unk.spot`) |
| `operation` | 2-3 ordered phases from {strike, convoy, recon, ground_assault} | templates chained with `after` | as the phases + obj.wait-chain | as weakest phase | |
| `free_flight` | Ambient units and a timer | `trigger.seconds`, units | obj.waitseconds, out.endgame | verified | |
| `naval_strike` | Destroy a ship group | `group.fleet`, `trigger.destroyed` on ships | place.ship, out.spawn-ship | **unconfirmed** | No run has a `DestroyUnits` with a ship target (all 39 recorded targets were vehicles); Appendix C `unk.destroy-target-kinds` |
| `intercept` | Destroy enemy aircraft | `group.formation`, keepalive objective, `trigger.destroyed` on aircraft | ai.keepalive-primeva, ai.objective-keepalive | **unconfirmed** | Destroy on aircraft not run; an aircraft that lands is "removed", which may complete the objective (not tested) |

### 4.4 Group: Engagement (`engagement.*`)
| Option | Values | Primitive | Facts | Status | Notes |
|---|---|---|---|---|---|
| `engagement.air_to_ground` | on (fixed by type) | vehicle targets | obj.destroy | verified | |
| `engagement.air_to_air` | none, ambient threat, objective | enemy `formation` spawned on timers; objective only via `intercept` | spawn.held-back, place.aircraft, ai.native-landing | ambient: limited; objective: unconfirmed | AI aircraft fly straight; whether they engage the player is not recorded (GUIDE 4: "behave differently, 30-64 s") |
| `engagement.air_to_sea` | none, ambient, objective | ships; objective only via `naval_strike` | place.ship, unit.orders-work | ambient: verified; objective: unconfirmed | |

### 4.5 Group: Player
| Option | Control | Values | Default | Primitive | Facts | Status |
|---|---|---|---|---|---|---|
| `player.faction` | select | Boscali, Primeva | Boscali | spec `player.faction` | out.endgame-both-ways, ai.keepalive-primeva | Boscali verified; Primeva limited (no player run as Primeva is recorded; headless smoke impossible, `unk.headless-primeva`) |
| `player.start` | radio | air, airbase, carrier | air | `player.aircraft` in the air; or no player aircraft + `airbase.native` owned by player | place.aircraft, airbase.entry, obj.sortie-long | air verified; airbase: Maris Airport verified, other airbases unconfirmed (`unk.spawn-points`); carrier unconfirmed (`unk.spawn-points`) |
| `player.aircraft` | select (display names from `registries/aircraft.json`) | Fighter1 (FS-12 Revoker), CAS1 (A-19 Brawler), AttackHelo1 (SAH-46 Chicane); others under experimental | Fighter1 | `unit.aircraft` with `player: true` | place.aircraft, loadout.exclusive (CAS1 flown), loadout.restrictions (AttackHelo1 flown) | Fighter1/CAS1/AttackHelo1 verified as player air start; Multirole1, trainer, COIN, EW1, SmallFighter1, QuadVTOL1, VTOLTrainer1, UtilityHelo1, Darkreach, FastBomber1 unconfirmed as player (Appendix C `unk.player-aircraft-types`). UFO absent |
| `player.altitude` | select | low, medium, high | per type | `alt` | place.aircraft | verified within run values: Fighter1 6,000-9,000 m at 150-250 m/s; CAS1 3,000 m at 200 m/s; AttackHelo1 3,000 m at 30 m/s. Other altitudes limited |
| `player.start_distance` | select | near (15-20 km), medium (25-35 km), far (40-55 km) | from difficulty | `at` relative to AO, `toward` AO | place.aircraft, map.grid | verified (aircraft may start outside the terrain data; GUIDE 4) |
| `player.loadout` | select + optional per-station editor | auto, armed, air_to_ground, air_to_air, custom | auto | `loadout` preset or full key list | loadout.wrong-station, loadout.short-list, loadout.exclusive, loadout.refused | verified (keys only from the station's option list; full length; no disabled or event-content mounts; at most one station per exclusive group) |
| `player.home_airbase` | select (filtered) | Maris Airport (Heartland), City Airport (Ignus, unconfirmed for player spawn) | Maris Airport | `airbase.native` owner = player | airbase.entry, obj.sortie-long | verified for Maris |
| `player.extra_funds` | select | 0, 1000, 3000, 5000 (millions) | from difficulty | `action.score` `player_funds` at start | out.funds-units, out.givescore-rank | verified; only meaningful with `player.start: airbase` |
| `player.start_rank` | select | 0..6 | 0 | `action.score` `rank` at start | out.givescore-rank | limited (rank rise seen; what rank unlocks not recorded) |

Loadout presets: `armed` = `mission_builder.loadout_for(type, armed=True)`; `air_to_ground` / `air_to_air` choose, per station, the first option whose key prefix is in a role list (`AGM`, `bomb`, `Rocket`, `ARM` / `AAM`; never `nuclearBomb`, never `disabled` or `requires_event_content` mounts from `registries/weapon-mounts.json`), honouring `excludes`. The mapping is a key-name filter over verified station lists; what the weapons do is the game's. `auto` = `air_to_ground` for ground types, `armed` otherwise.

### 4.6 Group: AI aircraft (enemy and friendly)
| Option | Values | Primitive | Facts | Status | Constraints |
|---|---|---|---|---|---|
| `enemy.air_threat` | none, light, medium, heavy, auto | count of enemy waves x size (4.12) | spawn.held-back, place.aircraft, ai.eject | limited | Every wave's faction must get a landing place (safeguard S1) |
| `enemy.air_types` | multiselect, filtered | Fighter1 (armed), Multirole1 (armed, with hook if a carrier is the place), trainer (armed_hook) | ai.native-landings-heartland, ai.carrier-landing, ai.tail-hook, ai.author-runway | verified for these armed types at the places listed in `registries/ai-airbase-landings.json`; other types `unconfirmed` (seen at rest only unarmed) | Filtered by map and the enemy airbase choice; validator rules `ai-aircraft-landing-not-observed`, `ai-aircraft-only-refusing-airbase` |
| `friendly.air_presence` | none, ambient | friendly AI on the same rules flying to the player's airbase | ai.native-landing | limited | Ambience only; no orders exist |
| `friendly.carrier` | none, fleet carrier group | `unit.ship` FleetCarrier1 + hooked Multirole1/trainer (pattern `carrier_landing_group`) | ai.carrier-landing, ai.tail-hook, place.ship | limited | Landed aircraft may be launched again with bombs (ai.relaunch; trigger `unk.relaunch-enemy`); disclosed in briefing |
| `enemy.ai_skill` | default, low, high | `skill` on aircraft and vehicles | none | **unconfirmed** | The field exists (`format.aircraft-no-orders`, `unit.editor-untouched`); its effect was never measured (Appendix C `unk.ai-skill`) |
| `factions.ai_aircraft_limit` | 0..16 | faction `AIAircraftLimit` | settings.ranges | **unconfirmed** | `unk.economy`; the generator writes 16 (mission_builder default) and does not offer it |

### 4.7 Group: World and conditions
| Option | Values | Primitive | Facts | Status |
|---|---|---|---|---|
| `world.map` | Terrain1 (Heartland), Terrain_naval (Ignus Archipelago) | spec `map` | map.grid, map.terrain, ai.ignus | Heartland verified; Ignus limited (naval and air only; `unk.ignus-airbase-owner`; only City Airport and FleetCarrier1 seen as landing places) |
| `world.area` | random, or named areas from `areas.json` (around each native airbase, plus `central`, `west_coast`) | AO centre | map.terrain | verified |
| `conditions.time_of_day` | dawn 6.5, day 12, dusk 18.5, night 22, random (hours) | `environment.timeOfDay` + `action.environment` `time_of_day` at start | out.environment-effect | limited (`unk.environment`) |
| `conditions.weather` | clear 0, scattered 0.25, moderate 0.5, overcast 0.75, storm 1.0 | `environment.weatherIntensity` + `action.environment.weather` at start | out.environment-effect, out.wind-push | limited |
| `conditions.cloud_altitude` | 900, 1800, 3000 m | `cloudAltitude` + action | out.environment-effect | limited |
| `conditions.wind` | calm 0, light 5, moderate 12, strong 20 m/s; heading random or fixed | `windSpeed`, `windHeading` + action | out.wind-push | verified for push at 20-25 m/s; other speeds limited |
| `conditions.turbulence` | 0, 0.4 | `windTurbulence` | out.wind-push (turbulence alone changed little) | limited |
| `conditions.moon_phase` | editor stops | `moonPhase` | none | unconfirmed (`unk.environment`) |
| `conditions.time_factor` | 1x only | `timeFactor` 0 | settings.timefactor | not offered (other stops' effect unseen; `unk.timefactor-10x`) |

Conditions are written twice on purpose: in the `environment` block (editor-shaped start values) and as a `ModifyEnvironment` outcome fired by Mission Start. The second is the path the facts cover (`out.environment-effect`), so the conditions are applied by a seen mechanism even if the start block alone were not honoured.

### 4.8 Group: Forces (ground and naval)
| Option | Values | Primitive | Facts | Status |
|---|---|---|---|---|
| `enemy.ground_strength` | none, light, medium, heavy, auto | budget (4.12) | obj.destroy, place.vehicle-below, spawn.rough-ground | verified |
| `enemy.ground_mix` | armor, mixed, soft, air_defence | pools in `forces.json` (registry keys) | identity (registries/vehicles.json), ai.hold-fires-buildings | verified for static placement; engagement behaviour not claimed |
| `enemy.mobile_units` | none, convoy, patrol | `group.convoy` MBT1; `unit.vehicle` with route | unit.orders-label, unit.orders-work, unit.hold-false-idle | verified for MBT1; other types on routes unconfirmed |
| `enemy.naval` | none, light (1 Destroyer1), group (Destroyer1 x2 + Frigate1) | `group.fleet`, optional route | place.ship, unit.orders-work, out.spawn-ship | verified (ambient) |
| `friendly.ground_support` | none, capture team | held-back 6x6_1_APC | obj.capture, spawn.held-back | verified (APC type fixed; `unk.capture-orders`) |

### 4.9 Group: Airbases
| Option | Values | Primitive | Facts | Status |
|---|---|---|---|---|
| `airbases.enemy_home` | auto, or a filtered list | `airbase.native` owner enemy | ai.native-landing, ai.native-landings-heartland, ai.airbase-types, ai.single-airbase | verified |
| `airbases.protect_others` | on (default), off | `action.airbase {capturable:false}` at Mission Start for every listed airbase that is not a capture target | out.capturable-false | verified |
| `airbases.custom_runway` | off, on | `airbase.custom` 1,600-2,400 m on flat land | ai.author-runway, ai.runway-length | limited (one 1,600 m strip at ~130 m height took landings; `unk.runway-length`, `unk.vtol-service`) |

Disclosed, not controllable: a faction that owns an airbase may get aircraft the mission did not place (ai.airbase-relaunch, ai.relaunch); new arrivals avoid a disabled airbase (not used).

### 4.10 Group: Completion triggers (win, lose, time)
| Option | Values | Primitive | Facts | Status |
|---|---|---|---|---|
| `win.rule` | all, any, some (half) | `events_done` order over phase events | obj.complete-any-all, obj.complete-some | verified (`in_order` not offered: obj.complete-inorder) |
| `win.order` | free, ordered | phases chained with `after` | obj.wait-chain, obj.destroy-spawned | verified |
| `win.destroy_rule` | all, any, some per target group | `trigger.destroyed` order | obj.multi-destroy | verified |
| `win.reach` | off, final waypoint, route in order | `trigger.reached` | obj.reachwaypoints, obj.multi-reach | verified |
| `win.spot` | off, on | `trigger.spot` | obj.spot-range, obj.spot-fly-over | limited (`unk.spot`, played only) |
| `win.near` | off, on (range fixed 4,000 m) | `trigger.near_units` | obj.reachunits | limited (`unk.reachunits-range`) |
| `win.capture` | (by type) | `trigger.captured` | obj.capture, out.capture-any-all | verified |
| `win.survive` | (by type) | `trigger.seconds` -> Victory | obj.waitseconds | verified |
| `win.return_to_base` | off, on | `trigger.sortie {minimum_score: 0.1}` started after the main win | obj.sortie-exit, obj.sortie-score, obj.sortie-default | limited (needs the pilot to land, stop and leave the aircraft; played only; `unk.sortie-bonus`) |
| `lose.time` | on (always) | `trigger.seconds` -> Defeat (or Victory for survive) | obj.waitseconds, out.endgame | verified |
| `lose.player_crash` | off, on | `trigger.crash` -> Defeat | obj.crash | limited (played only; `unk.player-triggers-headless`) |
| `lose.airbase_lost` | (defense type) | `captured` event `for` enemy -> end Defeat (compiler flips) | obj.capture-primeva, out.endgame-side | verified |
| `lose.convoy_escape` | (convoy type) | escape timer -> Defeat | unit.orders-work, obj.waitseconds | limited (timer approximation) |
| `lose.friendly_loss` | off, on | `destroyed` on a friendly unit -> Defeat | obj.destroy | unconfirmed (no run destroyed the objective faction's own unit; Appendix C) |
| `mission.length` | short (~8 min), medium (~15), long (~25) | time limit seconds (5.6) | obj.waitseconds | verified |
| `objectives.intro_dialog` | off, on | `trigger.dialogue` | obj.dialogue | verified (played); forced off for smoke recipes |
| `objectives.messages` | on, off | `action.message` | out.showmessage | verified |
| `objectives.rewards` | off, on | `action.score` per phase | out.givescore-rank, out.shared-outcome | verified |

### 4.11 Group: Intel ("fog")
| Option | Values | Primitive | Facts | Status |
|---|---|---|---|---|
| `intel.reveal` | auto, all_at_start, on_phase, none | `action.reveal` on target groups | out.reveal-effect | verified |
| `intel.grid_refs` | on, off | grid references in messages and briefing (`grid.encode`) | map.grid | verified |
| `intel.search_radius` | 1, 2, 3 km | spread of target sites around the briefed point | map.terrain | verified (placement only) |

### 4.12 Difficulty model
One control `difficulty.level` (1 Very easy .. 5 Very hard, default 3) sets the per-axis sliders below; each axis can be overridden (`difficulty.<axis>`), the UI then shows "Custom". All numbers are framework values that the compiler writes and the validator checks.

| Axis (option id) | Framework value | L1 | L2 | L3 | L4 | L5 | Evidence |
|---|---|---|---|---|---|---|---|
| `difficulty.ground` threat budget | points of placed enemy vehicles (MBT 3, IFV 2, APC 1, soft 1, short-range AD 3, SAM 4) | 8 | 14 | 22 | 32 | 44 | obj.destroy (counts are exact; points are a design heuristic) |
| target groups (= objectives) | number of `destroyed` events | 1 | 2 | 2-3 | 3 | 3-4 | obj.multi-destroy |
| air defence share | max points from AD classes | 0 | 0 | 25% | 35% | 45% | identity only; engagement not claimed |
| `difficulty.air` | enemy waves x aircraft (armed Fighter1 by default) | 0 | 0 | 1x2 | 2x2 | 3x2 | spawn.held-back, ai.native-landings-heartland |
| first wave time | seconds after start | - | - | 150-240 | 90-180 | 60-120 | obj.waitseconds |
| `difficulty.time` time-limit factor | x base (5.6) | 2.0 | 1.6 | 1.3 | 1.1 | 0.95 | obj.waitseconds |
| `difficulty.intel` | `intel.reveal` | all_at_start | all_at_start | on_phase | on_phase | none | out.reveal-effect |
| search radius | km | 1 | 1 | 2 | 2 | 3 | |
| start distance | band | near | near | medium | medium | far | place.aircraft |
| `difficulty.margin` crash = Defeat | `lose.player_crash` | off | off | off | on | on | obj.crash |
| funds bonus (airbase start) | GiveScore player_funds | 5000 | 3000 | 1000 | 0 | 0 | out.funds-units |
| phase order | `win.order` | free | free | free | ordered | ordered | obj.wait-chain |
| convoy escape margin | extra seconds over route time | +120 | +90 | +60 | +30 | +15 | unit.orders-work |

**Not controllable (unverified), and therefore not tied to difficulty:** AI `skill`/`bravery` and faction `airSkillMultiplier`/`surfaceSkillMultiplier` (no fact; experimental only), `AIAircraftLimit` and economy (`unk.economy`), aircraft an airbase or carrier adds by itself (`ai.airbase-relaunch`, `unk.relaunch-enemy`), how aggressively AI aircraft or air defences engage (no fact), weapon restrictions (`loadout.restrictions`), time factor (`unk.timefactor-10x`). The UI shows this list under the difficulty control ("What difficulty does not change").

Comparability rule: for fixed options, every seed yields a ground budget within +/-10% of the level's value, the same number of objectives, and a time limit within +/-15% (tested, 9.3).

### 4.13 Group: Randomization
| Option | Control | Values | Meaning |
|---|---|---|---|
| `seed` | text + dice button | int or string | Base seed |
| `variety` | segmented | low, medium, high | Range widths (5.3) |
| per-stream lock / re-roll | lock icon + circular arrow on each section header | `locks`, `rerolls` | Re-roll increments `rerolls[stream]`; locked streams cannot be re-rolled |
| "Surprise me" | button | | Draws every unlocked `randomizable` option from its allowed values with the `options` stream, then generates |
| per-option "random" | each select has a "Random" item | `"random"` | Resolved by the generator, decision logged |

### 4.14 Group: Output
| Option | Values | Meaning |
|---|---|---|
| `output.name` | text | Folder name; default `NOR_<type>_<id8>` |
| `output.install` | button | Install into the game (section 6.6) |
| `output.smoke_safe` | checkbox | Forces air start, Boscali player, no dialogue, no player-only win conditions except `reached`: a mission the headless runner can play (9.6) |

### 4.15 Form rules engine
Rules are data in `catalogue.json` `"rules"`, evaluated by `catalogue.evaluate(form, show_experimental)` to a fixpoint (max 6 passes; a rule that would oscillate is a catalogue error caught by the tests).

Rule kinds: `disable_values` (option, values, message), `require` (option, value), `set` (auto-adjust with message), `warn` (message, not blocking), `gate` (value needs experimental). Conditions: `{"option": id, "in": [...]}`, `all`/`any`/`not`.

Required rules (non-exhaustive, each with a test):
| Id | When | Then |
|---|---|---|
| R1 | map = Terrain_naval | disable mission types strike, convoy, airbase_defense, ground_assault, waves; disable `enemy.ground_*`, `player.start=airbase` unless experimental (City Airport spawn unconfirmed) |
| R2 | type = airbase_defense | set `world.area=maris`, `player.home_airbase=Maris Airport`; map must be Terrain1 |
| R3 | player.start in {airbase, carrier} | disable `player.aircraft`, `player.altitude`, `player.start_distance`; disable `output.smoke_safe` |
| R4 | player.start = air | disable `player.extra_funds`, `player.start_rank` (warn: only useful when buying) |
| R5 | win.return_to_base = on | require a player-owned airbase (set `player.home_airbase`) |
| R6 | enemy.air_threat != none | restrict `enemy.air_types` to types with a landing place available on the map; restrict `airbases.enemy_home` to airbases where every chosen type is listed in `seen_at_rest`, never a short strip alone for Fighter1/Multirole1/Darkreach/FastBomber1 |
| R7 | friendly.carrier = on | warn "aircraft that land may be launched again" (ai.relaunch, `unk.relaunch-enemy`) |
| R8 | output.smoke_safe | set player.faction=Boscali, player.start=air, objectives.intro_dialog=off; disable win.spot, win.return_to_base, lose.player_crash |
| R9 | player.faction = Primeva | warn "cannot be smoke-tested headless (unk.headless-primeva)" |
| R10 | experimental = false | hide and refuse every value with status unconfirmed |
| R11 | type = ground_assault | restrict target airbase to the four with capture runs unless experimental |
| R12 | mission.length = short and difficulty.air heavy | warn "waves may not all appear before the time limit" |

---

## 5. The Generator

### 5.1 Pipeline
```
generate(recipe) ->
  1. r = recipe.load_recipe(recipe)                      # schema, defaults, migrate, unknown ids refused
  2. st = streams.Streams(r.seed, r.rerolls)
  3. form = catalogue.evaluate(r.options, r.experimental) # same rules as the UI; blocking -> RecipeError
     opts, decisions = catalogue.resolve_random(form, st.get("options"))
  4. for attempt in 0..MAX_ATTEMPTS-1:
       ctx = Context(opts, st.with_attempt(attempt), decisions.copy())
       spec = templates.TEMPLATES[opts["mission.type"]](ctx)   # spec dict for compile_spec
       safeguards.apply(spec, ctx)                              # S1..S10
       try: res = compile_spec(spec)                             # existing compiler (validator + graph inside)
       except SpecError as e: record(attempt, classify(e.problems)); continue
       fails = checks.post(res, spec, ctx)                       # dangling, explained warnings, invariants
       if fails: record(attempt, fails); continue
       return Result(mission=res["mission"], spec, report, decisions, briefing, preview, attempts)
  5. raise GenerationFailed(attempts)                    # every attempt's classified reasons
```

### 5.2 Seeded streams
`streams.py` implements its own PRNG so results do not depend on Python's `random` internals or `PYTHONHASHSEED`:
- seed material: `sha256(f"nor|{seed}|{stream}|{rerolls.get(stream,0)}|{attempt_if_retried_stream}".encode())`, first 8 bytes -> splitmix64 -> xoshiro256** state.
- API: `Rng.uniform(a, b)`, `Rng.integer(lo, hi)` (inclusive), `Rng.choice(seq)`, `Rng.weighted(pairs)`, `Rng.shuffle(list)` (Fisher-Yates), `Rng.sample(seq, k)`. All iteration over dicts and sets is replaced by sorted lists before drawing.
- Streams and what they own: `options` (resolving "random"), `area` (AO centre), `airbases` (which airbases go to which faction), `forces` (composition), `placement` (sites, player start offset), `routes` (convoy and ship routes, recon waypoints), `timing` (wave times, delays), `conditions` (time, weather, wind heading), `phases` (phase order, operation shuffle), `text` (message wording variants).
- Retries only change `placement` and `routes` (salt `attempt`); other streams are fixed so a retry never changes composition or conditions.
- Consequence (tested): changing `conditions.weather` or re-rolling `conditions` changes only environment values; re-rolling `forces` leaves the AO, player start and timings unchanged. Order of draws inside a stream is fixed by code; adding a draw to a stream is a minor-version change only if appended after existing draws, otherwise major.

### 5.3 Variety
| Quantity | low | medium | high |
|---|---|---|---|
| Composition pool | first 2 types per class | full class pool | full pool + class swaps within budget |
| Budget jitter | +/-3% | +/-7% | +/-10% |
| Timing jitter | +/-10% | +/-25% | +/-40% |
| Site choice | nearest qualifying sites | uniform among top 50% | uniform among all qualifying |
| Player bearing to AO | +/-20 deg of a fixed side | +/-60 deg | any |
| Phase shuffle (operation, order free) | no | yes | yes |

### 5.4 Placement (`sites.py`)
All site tests use `terrain.py` (the validator's own heightmap helpers).
- `land_sites(map)`: lattice 250 m inside `terrain.in_bounds`, kept if `terrain.is_flat_land(map, x, z)` (relief <= 6 m within 60 m, height > 15 m); cached per map in memory. Rationale: place.vehicle-below, spawn.rough-ground, rule `vehicles-not-over-water`.
- `water_sites(map, clear=300)`: `terrain.is_open_water(map, x, z, 300)` (rule `ships-clear-of-land` uses 100 m; 300 m gives margin for long ships, place.ship).
- `ao_centre(ctx)`: from `areas.json` area or random land site with at least 12 land sites within 3 km; at least 6 km from any native airbase not in play; inside the map grid (`grid.encode` must not raise).
- `pick_sites(cands, n, near, r_min, r_max, spacing, rng)`: candidates in the ring, at least `spacing` (default 600 m, as the compiler's `auto_site`) from each other and from used sites; selection per variety.
- `land_line(map, start, heading, length, rng)`: every 250 m along the line is flat land; used for convoys (`group.convoy` needs >= 2 points; the compiler refuses route points at or below 15 m).
- `water_route(map, start, heading, length)`: every 250 m open water (300 m clear).
- Air positions: `alt = max(terrain.max_within(map, x, z, 3000), 0) + band` (band 1,500-6,000 m by type and altitude option); aircraft may be outside terrain data.
- Coordinates are rounded to whole metres before they enter the spec (cross-platform determinism; 9.4).
- Positions are passed to the compiler as explicit `{x, z}` already proven by `sites.py`; the compiler re-checks (route points, relief warning >25 m, water).

### 5.5 Scenario templates (compositions of existing patterns and components)
Each template returns a spec as accepted by `compile_spec` (`name`, `description`, `map`, `settings`, `player`, `airbases`, `units`, `events`). Event ids are short readable titles (they become objective `UniqueName`/`DisplayName`), matching `ops.NAME_RE` (letters, digits, space, `_ . -`, <= 60).

**strike** (from `timed_waves`, `assault_phases` phase 1)
```
units: for g in groups: vehicles of g.types at pick_sites(AO, r<=search_radius), faction enemy, hold true
events:
  Brief       when start      do message(brief), environment(conditions), score(rewards?), reveal(groups if all_at_start), airbase(capturable false)*
  Target <i>  when destroyed [g_i units] order win.destroy_rule     do message("Target i destroyed"), reveal(next) if on_phase
  Win         when events_done [Target i..] order win.rule          do message, stop [Timeout, Crash?], end Victory delay 3
  Timeout     when seconds T                                        do message, stop [Win], end Defeat delay 3
  Crash?      when crash                                            do stop [Win, Timeout], end Defeat delay 3
  Wave <k>?   when seconds t_k                                      do spawn [Air k]
```
Ordered variant: `Target i+1` has `after: Target i` and its units are spawned by `Target i`'s actions (held back; obj.destroy-spawned, obj.destroy-late).

**convoy**: `group.convoy` (MBT1, count by budget/3, spacing 40-60 m) on `land_line` of 2.5-5 km; `Stopped` = destroyed [convoy] -> Victory; `Escaped` = seconds (route_length / 15 + margin) -> Defeat. Optional static escorts at the start point.

**airbase_defense** (pattern `airbase_defense`): Maris Airport to player; attackers held back: `6x6_1_APC` at 300 m bearing from `timing`, escorts (budget) 500-900 m; `Attack` at 60-180 s spawns them; `Held` after Attack: destroyed [APC(s)] -> Victory; `Lost` after Attack, `for` enemy: captured [Maris Airport] -> end Defeat (compiler writes the flipped type, its warning is on the explained list); Timeout -> Victory.

**ground_assault** (pattern `assault_phases`): target airbase (R11) given to enemy, `capturable` true; defenders on sites 1-3 km from it (> CaptureRange margin, S4); capture team `6x6_1_APC` held back at 300 m; `Defenders down` destroyed -> spawn APC + message; `Taken` after it: captured [airbase] -> Victory; Timeout -> Defeat.

**waves**: N = 2-4 convoys spawned at `timing` times; `Clear k` after `Spawn k`; `Win` events_done all; Timeout -> Defeat.

**survive**: waves of ground and air threat; `Survived` seconds T -> Victory; `Shot down` crash -> Defeat.

**recon**: 2-4 waypoints over land sites in a 10-25 km route, alt band 1,500-3,000 m, range 1,000 m (trigger default), order in_order; optional final `spot` on a group at the last point (limited) else `near_units` range 4,000 (limited) or nothing; `Win` after the last.

**operation**: phases built by the templates above with ids prefixed `P1 `, `P2 `...; phase k+1 `after` phase k's completion event when ordered; shuffle by `phases` stream when free.

**free_flight**: ambient groups (static vehicles, ships, friendly carrier) and `End` timer -> Victory.

**naval_strike / intercept** (experimental): `group.fleet` on `water_route`; intercept uses armed Fighter1 enemy formations with a keepalive objective (S1b).

### 5.6 Time limit
`base = transit + per_objective + extra`, where `transit = start_distance / 200 m/s`, `per_objective = 150 s` (strike/recon), `convoy = route/15 + 60`, `defense = attack time + 240`, `assault = 180 + 180`; `T = round_to_30(base * difficulty.time factor)`, clamped to the `mission.length` band (short 300-600, medium 600-1,080, long 1,080-1,800 s). The graph timeline (`graph.analyze`) confirms that `Timeout` fires at `T` (tested).

### 5.7 Force composition (`forces.json`)
Classes and pools (registry keys; display names from `registries/vehicles.json`):
| Class | Pool | Points |
|---|---|---|
| armor | MBT1, MBT | 3 |
| ifv | 6x6_1_IFV, AFV8_IFV, Linebreaker_IFV | 2 |
| apc | 6x6_1_APC, AFV8_APC, Linebreaker_APC | 1 |
| soft | LCV45, HLT-T, HLT-FT, HLT-M, Truck2-L, Truck2-M, Truck2-FT | 1 |
| sr_ad | 6x6_1_AA, SPAAG1, SPAAG2, LightTruck1_AA | 3 |
| sam | AFV8_SAM, Linebreaker_SAM, RadarSAM1, UGV1_SAM | 4 |
Excluded: nuclear (`Truck2-TBM-N`), vehicles flagged disabled (not in the registry anyway), and anything not in `registries/vehicles.json`. Mix profiles weight the classes (armor: armor 60/ifv 30/sr_ad 10; mixed: even; soft: soft 60/apc 30/sr_ad 10; air_defence: sr_ad 40/sam 35/armor 25, the AD share capped by 4.12). Algorithm: draw class by weight, type within class by variety, add while the budget allows, stop within the jitter band; split into groups of 2-5 for target sites.

Air pools: `Fighter1` armed; `Multirole1` armed (`armed_hook` when the landing place is a FleetCarrier1); `trainer` `armed_hook`. Formation of 2 (`group.formation`, spacing 400, alt_step 60, speed 180).

### 5.8 Safeguards (`safeguards.py`), each with a test that fails without it
| Id | Safeguard | Evidence / rule |
|---|---|---|
| S1 | Every faction with AI aircraft gets a landing place where each of its types was seen at rest: a native airbase from `seen_at_rest` (chosen by the `airbases` stream, preferring 15-40 km from the AO), or a FleetCarrier1 for hooked Multirole1/trainer, or a custom runway >= 1,600 m (limited). Never only K92/Dustbowl/South Boscali for Fighter1, Multirole1, Darkreach, FastBomber1. Check: `vm.ai_without_place(m) == []`, `vm.ai_at_refusing_airbase(m) == []`, `vm.ai_landing_unobserved(m) == []` | ai.eject, ai.single-airbase, ai.native-landings-heartland, rules ai-aircraft-* |
| S1b | Intercept (experimental): enemy armed Fighter1 with no airbase, plus an active enemy `reached` event at the AO (never completed) as keepalive; the `ai-aircraft-landing-not-observed` warning and the compiler's "player trigger for other faction" warning become explained | ai.keepalive-primeva, ai.objective-keepalive |
| S2 | Every mission has a time end, and every end event stops the opposing end events (first end wins) | out.endgame, obj.stop-complete |
| S3 | Every held-back unit is spawned by an event reachable from Mission Start; every `destroyed` target exists or is spawned | graph problems, obj.destroy-late |
| S4 | No ground unit within 2,500 m of a capturable airbase of the other faction at the start unless the template intends it (capture range about 1,500 m); capture teams are always held back | obj.capture, trigger.captured pitfall |
| S5 | Every listed airbase that is not a capture target gets `capturable: false` at Mission Start | out.capturable-false |
| S6 | Enemy ground units at least 3 km from player-owned airbases except in airbase_defense | ai.hold-fires-buildings |
| S7 | Vehicles only on `land_sites`; ships only on `water_sites`; routes checked every 250 m | place.*, unit.orders-label |
| S8 | No duplicate ids anywhere (global name table across unit lists) | load.dup-names, rule unique-names-across-unit-lists |
| S9 | Player can always spawn: player aircraft (air start) or player-owned Maris | rule player-can-spawn |
| S10 | Non-experimental recipes use only verified/limited primitives: the template records every primitive it emits (`ctx.used`); `generate` refuses if any is unconfirmed | catalogue statuses |

### 5.9 Post-compile checks and the retry loop
`checks.post(res, spec, ctx)` fails when: `report.validator.ok` is false (cannot happen; compile raises), `ops.Mission(m).dangling()` non-empty, a validator `rule_warnings`/`range_warnings`/`unverified` entry or compiler warning or graph note is not matched by `explained_warnings.json` (pattern + condition on the recipe), or an invariant of 9.3 fails.

Failure classes and handling:
| Class | Example | Retry? |
|---|---|---|
| `placement` | "no free land site", route crosses water, compiler "rough ground" warning | yes (placement/routes salt) |
| `landing` | no airbase satisfies all chosen types | no: report "choose fewer types / another map" |
| `budget` | composition cannot fit band | no: report |
| `unexplained_warning` | a new validator warning | yes once, then report with rule id |
| `internal` | compiler shape error | no: report as a bug with the spec attached |
`MAX_ATTEMPTS = 8`. `GenerationFailed.attempts = [{"attempt": i, "class": ..., "messages": [...]}]`; the UI shows them with the advice per class.

### 5.10 Briefing and explanation (`briefing.py`)
Outputs: `text` (plain), `markdown`, `in_game` (<= 400 characters for the start `message`), `description` (mission description: one line + `recipe <id>`).
Sections: title; situation (map name, area grid reference via `grid.encode`, local time, weather, wind in km/h as the editor shows); objectives in order with grid refs and win/lose rules; forces (enemy by display name and count, friendly, airbases and owners); timeline from `graph.analyze(m)["timeline"]` with times (and the note that the replay clock reads about 1 s + 2% later, `time.recorder-offset`); "What the generator chose" (every decision: stream, value, alternatives, reason, evidence ids); "Limits you should know" (for each limited/unconfirmed primitive used: the unknown's text; plus always-disclosed behaviours: airbase/carrier launches, convoy escape is a timer, AI aircraft have no orders); validation summary (ok, warnings with explanations); recipe JSON.

Decision record: `{"stream": "airbases", "key": "enemy_home", "value": "Sandrift Airbase", "considered": ["Sandrift Airbase", "Vigil Cay Naval Airbase"], "reason": "Fighter1 was seen at rest there; 31 km from the AO", "evidence": ["ai.native-landings-heartland"]}`.

### 5.11 Module signatures (NEW)
```python
# tools/nomlib/recipe.py
RECIPE_VERSION: int = 1
class RecipeError(Exception): problems: list[str]
def load_recipe(obj: dict) -> dict            # validated, defaults filled, migrated
def canonical_json(obj) -> bytes
def recipe_id(recipe: dict) -> str            # 12 hex

# tools/nomlib/streams.py
class Rng: uniform, integer, choice, weighted, shuffle, sample
class Streams:
    def __init__(self, seed: int | str, rerolls: dict[str, int] | None = None)
    def get(self, name: str) -> Rng
    def with_attempt(self, attempt: int) -> "Streams"   # salts placement and routes only

# tools/nomlib/catalogue.py
def load() -> dict
def evaluate(options: dict, experimental: bool) -> dict   # {fields:{id:{enabled, allowed, value, status, badges}}, adjustments, warnings, blocking}
def resolve_random(form: dict, rng: Rng) -> tuple[dict, list[dict]]
def recipe_schema() -> dict
def problems() -> list[str]                    # integrity check used by tests
def main(argv=None) -> int                      # --write-schema / --check-schema

# tools/nomlib/sites.py
def land_sites(map_name: str) -> list[tuple[int, int]]
def water_sites(map_name: str, clear: float = 300.0) -> list[tuple[int, int]]
def ao_centre(ctx) -> tuple[int, int]
def pick_sites(cands, n, near, r_min, r_max, spacing, rng, used) -> list[tuple[int, int]]
def land_line(map_name, start, heading, length, rng) -> list[dict] | None
def water_route(map_name, start, heading, length) -> list[dict] | None

# tools/nomlib/forces.py
def ground_budget(opts) -> int
def compose_ground(opts, rng) -> list[dict]     # [{class, type, points}]
def split_groups(units, n_groups, rng) -> list[list[dict]]
def air_waves(opts, rng) -> list[dict]

# tools/nomlib/templates.py
TEMPLATES: dict[str, Callable[[Context], dict]]
class Context: opts, streams, decisions, used, map, player_faction, enemy_faction

# tools/nomlib/safeguards.py
def apply(spec: dict, ctx) -> None
def post_checks(result: dict, spec: dict, ctx) -> list[dict]

# tools/nomlib/generate.py
MAX_ATTEMPTS = 8
GENERATOR_VERSION = "1.0.0"
class GenerationFailed(Exception): attempts: list[dict]
def generate(recipe: dict) -> dict   # {mission, spec, report, decisions, briefing, preview, attempts, recipe, recipe_id}

# tools/nomlib/briefing.py
def render(result: dict) -> dict   # {text, markdown, in_game, description}

# tools/nomlib/preview.py
def build(mission: dict, graph: dict) -> dict   # features for the map (6.4)
```

Core pseudo-code of S1:
```python
def ensure_landing(spec, ctx):
    for fac in factions_with_ai_aircraft(spec):
        types = ai_types(spec, fac)
        owned = [a["name"] for a in spec["airbases"] if a["owner"] == fac]
        if covers(owned, types, ctx.map): continue
        cands = [ab for ab in natives(ctx.map) if all(t in seen_at_rest[ab] for t in types)
                 and not (only_strips([ab]) and types & JETS) and ab not in ctx.capture_targets]
        cands.sort(key=lambda ab: (band_penalty(dist(ab, ctx.ao)), ab))      # deterministic order
        if not cands: raise Unsatisfiable("landing", types)
        ab = ctx.streams.get("airbases").choice(cands[:3])
        spec["airbases"].append({"name": ab, "owner": fac}); ctx.decide("airbases", fac, ab, cands, ...)
```

### 5.12 CLI (NEW subcommands of `tools/nom.py`)
- `nom.py generate RECIPE [-o FILE] [--install NAME] [--briefing FILE] [--json]` exit 0 ok, 1 generation failed (attempts listed), 2 bad usage/recipe unreadable. `--install` uses `install.install_mission` exactly as `compile --install` does (out/ then the game's Missions folder); refusal exits 1 with the guard message.
- `nom.py options [--json]` prints the catalogue with statuses.
- `nom.py generate --sweep RECIPE --seeds N -o DIR` writes N missions and an `index.json` (used by the deep fuzz and by agents).

---

## 6. The UI

### 6.1 Recommendation: single page, not a wizard
One page with collapsible sections in a fixed order, plus quick-start preset cards on top. Reasons: options interact (map limits types, type limits areas); a wizard hides consequences behind "Next"; re-rolling one section and seeing the preview change is the core loop; experienced users change one field and regenerate. First-time users get presets and sensible defaults, which a wizard would otherwise provide.

### 6.2 Main screen
```
+--------------------------------------------------------------------------------------------------+
| Nuclear Option mission generator      game build ok (0.34.1)   catalogue 1.0.0   [?] [Experimental: off] |
+--------------------------------------------------------------------------------------------------+
| Quick start: [Quick strike] [Convoy hunt] [Hold Maris] [Take K92] [Recon] [Surprise me]          |
+-------------------------------+------------------------------------------------------------------+
| Seed [ 48213      ] (dice)    |  [Preview] [Briefing] [Validation] [Recipe]                       |
| Variety ( low |*med*| high )  | +--------------------------------------------------------------+ |
|                               | |  Heartland  grid Hk  (terrain shaded, sea blue)               | |
| v Mission         (lock)(re)  | |      ^ Player (Fighter1, 7,000 m)                             | |
|   Type   [Strike        v]    | |       \                                                        | |
|   Length [Medium        v]    | |        \---->  ( AO, 2 km )  [T1 x3] [T2 x2] [T3 x3]           | |
| v Difficulty                  | |  [Sandrift: Primeva]      >> Wave 1 (2x Fighter1) @150 s        | |
|   Level  [3 Normal      v]    | |  legend: own / enemy / neutral; held back = dashed            | |
|   > per-axis (custom)         | +--------------------------------------------------------------+ |
| v Player          (lock)(re)  |  Timeline: 0 s Brief | 150 s Wave 1 | ? Target 1..3 | 900 s Timeout |
|   Faction [Boscali v]         |                                                                  |
|   Start   (*Air) (Airbase)    |  Status: OK  0 errors  0 warnings (1 explained)  attempts 1      |
|   Aircraft [FS-12 Revoker v]  |                                                                  |
|   Loadout [Auto v] [stations] |                                                                  |
| v Conditions      (lock)(re)  |                                                                  |
| v Enemy forces    (lock)(re)  |                                                                  |
| v Airbases        (lock)(re)  |                                                                  |
| v Win and lose                |                                                                  |
| v Intel                       |                                                                  |
+-------------------------------+------------------------------------------------------------------+
| Name [NOR_strike_3f9a21c0]  [Generate (Ctrl+Enter)] [Export v] [Install in game]  [Save preset]  |
+--------------------------------------------------------------------------------------------------+
```
Each section header has a lock (prevents re-roll of its stream) and a re-roll arrow. A "limited" option shows an "i" badge; hovering or focusing shows the limit text and fact ids, clicking opens the evidence drawer.

### 6.3 Form-state behaviour
- Every change posts `/api/resolve` (debounced 150 ms); the server returns enabled values, auto-adjustments (shown as a dismissable note "Area set to Maris Airport because Airbase defence needs it"), warnings, blocking problems. Disabled values remain visible with the reason as tooltip text.
- Presets: shipped presets (`library/generator/presets/`) and user presets (`out/ui/presets.json`). A preset is a partial recipe (options and variety, never a seed unless the user ticks "keep seed").
- Seed: text field, dice button (new random seed), copy button. "Surprise me" randomizes unlocked randomizable options and the seed.
- Auto-generate after a change is off by default (a toggle); Generate is explicit.

### 6.4 Preview
- Map: `<canvas>` shaded from `/api/terrain/<map>?size=256` (heights; water blue, land by height), grid lines and labels from `world/coordinates.json`, zoomed to the AO plus player start.
- Overlays (`preview.build`): units by kind and faction (start = solid, held back = dashed with "appears at t s" or "on event"), convoy and ship routes (polylines, arrows), recon waypoints with range circles, airbases with owner colour and a "capturable" mark, player start with heading arrow, AI spawn points with wave times, AO circle and search radius.
- Hover/focus on a feature: name, display name, grid reference, faction, height, when it appears; a list view of the same features exists for keyboard and screen-reader users.
- Timeline strip from the graph timeline; `?` for player- or event-dependent times.

### 6.5 Briefing, validation, recipe tabs
- Briefing: markdown rendered as plain HTML (headings, lists; no external renderer).
- Validation: ok flag; errors (should be none) and warnings with rule id, level, description from `rules.json`, offenders, and for explained ones the explanation and fact ids; compiler warnings and notes; graph notes; generation attempts.
- Recipe: read-only JSON with copy and download; "Load recipe" accepts paste or a file.

### 6.6 Export and install
- Export menu: mission JSON (`<name>.json`), recipe (`<name>.recipe.json`), briefing (`<name>.briefing.md`), or all three. Downloads are produced client-side from the last generate response; nothing is written to disk by export.
- Install: POST `/api/install {recipe, name}`. The server regenerates from the recipe (never trusts a mission sent by the client), checks `recipe_id` equals the previewed one, then `install.install_mission(name, mission, out/, "nomgen")` and, if `install.game_missions_dir()` is not None, the same into the game's Missions folder. The recipe and briefing are written next to the mission in `out/<name>/` only (not into the game folder).
- Refusal (`RefusedOverwrite`): HTTP 409; the dialog quotes the guard message ("exists and was not generated here (or was edited since)") and offers "Install as `<name>-2`". **`force` is never offered in v1** (owner's missions are never moved).
- Game folder missing: installed to `out/` only, with the message the CLI prints today.
- After install: "In the game: Missions -> `<name>`". The mission description begins with the recipe id.

### 6.7 Unconfirmed options
- Off by default: hidden. Toggle "Show experimental options" in the header shows them with a striped badge "Unconfirmed".
- Selecting one opens a dialog: unknown id, its `text`, how it could be settled (`how`), what the generator does instead if declined. Confirming sets `experimental: true`.
- An experimental mission: in-game start message begins "EXPERIMENTAL:", briefing lists each unconfirmed primitive, the install dialog repeats it.

### 6.8 Error states
| State | Display |
|---|---|
| Blocking form conflict | Generate disabled; list of blocking messages with "fix" links that focus the field |
| Generation failed | Panel with attempts and per-class advice; recipe still savable |
| Server not reachable | Banner "the generator stopped; run python tools/ui.py again" |
| Token rejected | Banner "reload the page from the link printed by tools/ui.py" |
| Game build changed | Banner from `/api/health` when `paths.build_stamp()` differs from `candidates/extraction-build.json` `assembly_csharp_sha256`: "The game was updated after the facts were verified; missions may behave differently (ONBOARDING TODO P02)" |

### 6.9 Accessibility
Native `<select>`, `<input>`, `<button>` with `<label for>`; section headers are `<button aria-expanded>`; status conveyed by text plus colour; focus order follows the visual order; `aria-live="polite"` for generation results; keyboard: Ctrl+Enter generate, Alt+R re-roll focused section; contrast at least WCAG AA in light and dark (`prefers-color-scheme`); the map has the equivalent feature table.

---

## 7. API contract
All JSON, UTF-8. POST requires header `X-NOR-Token`. Errors: `{"ok": false, "error": {"code": str, "message": str, "details": [...]}}`.

| Method, path | Request | Response 200 |
|---|---|---|
| GET `/` | | `index.html` with token meta tag |
| GET `/static/<file>` | | files from `tools/ui_static/` only (normalized path) |
| GET `/api/health` | | `{"generator": "1.0.0", "catalogue": "<hash>", "game_data_found": bool, "game_build_matches": bool|null, "experimental_count": n}` (no paths) |
| GET `/api/catalogue` | | `{"groups": [...], "options": [...entries 4.2...], "rules": [...], "streams": [...], "presets": [...]}` |
| GET `/api/evidence/<id>` | | fact or unknown or rule: `{"id","kind","text","evidence"|"how"}` (via `library.facts()`, `library.unknowns()`, rules.json) |
| POST `/api/resolve` | `{"options": {...}, "experimental": bool}` | `catalogue.evaluate` result |
| POST `/api/generate` | `{"recipe": {...}, "include_mission": true}` | `{"ok": true, "recipe": {...resolved...}, "recipe_id", "mission"?, "report": {warnings, notes, graph_notes, validator, explained}, "decisions": [...], "briefing": {...}, "preview": {...}, "attempts": [...], "timing_ms": n}` |
| POST `/api/install` | `{"recipe": {...}, "name": "NOR_x", "expect_recipe_id": "..."}` | `{"ok": true, "out": "out/<name>", "game": true|false}` (relative or symbolic paths only) |
| GET `/api/terrain/<map>?size=256` | | `{"size": 256, "half_extent_m": f, "heights_b64": "<int16 LE>", "grid": {...}}` |
| GET/POST `/api/presets` | `{"name", "recipe"}` | list / saved (stored in `out/ui/presets.json`) |
| GET `/api/history` | | last 50 entries from `out/ui/history.jsonl` |

Error codes: `invalid_recipe` 400, `bad_token` 403, `bad_host` 403, `not_found` 404, `install_refused` 409 (details: guard message, suggested name), `option_conflict` 422 (blocking list), `generation_failed` 422 (attempts), `recipe_changed` 409 (expect_recipe_id mismatch), `too_large` 413, `internal` 500 (no traceback to client; logged to the console).

Data-driven: the front end builds every section, control, value list, badge and help text from `/api/catalogue`. Adding an option with an existing control type (`select`, `multiselect`, `radio`, `segmented`, `checkbox`, `number`, `text`) needs only a catalogue entry plus generator code that consumes it; adding a new control type needs JS. Template-specific panels (the per-station loadout editor) read their lists from the catalogue (`/api/catalogue` embeds `stations` for player-eligible aircraft from `registries/aircraft-hardpoints.json`).

---

## 8. Data governance

### 8.1 Catalogue references
- Every entry and value lists `facts` (ids in `library/facts.json`) and, if relevant, `unknowns` (ids in `library/unknowns.json`) and `components` (ids in `library/components/`).
- Tests (`catalogue.problems()`):
  1. every cited fact, unknown, component, rule id exists;
  2. `verified` entries cite at least one fact and no open unknown for the offered values;
  3. `limited` entries cite at least one fact and at least one open unknown in `limits_unknowns` (or a `limits` text referencing a fact's own stated range);
  4. `unconfirmed` entries have `gate: true` and cite an open unknown or Appendix C id;
  5. an entry using a component whose status is `not tested` cannot be `verified`/`limited`;
  6. the generated `recipe.schema.json` equals the committed one;
  7. every rule references existing options/values; evaluation reaches a fixpoint for all single-option changes from the defaults.
- Consequence: when a session closes an unknown, its id leaves `unknowns.json`, test 1 fails for every catalogue entry citing it, which forces the maintainer to re-classify those entries (cite the new fact, raise the status, remove the gate).

### 8.2 Workflow (extends ONBOARDING section 5 step 4)
After "update the product: facts, rule, schema, GUIDE, registries, components and cards, remove the settled item from unknowns.json and ROADMAP section 2":
1. `python tools/test_generator.py` lists the catalogue entries citing the removed unknown.
2. Edit those entries: new fact ids, status, values; widen ranges only to what the run covered.
3. If a template gains a capability (for example `naval_strike` becomes verified), add its golden recipe; bump generator minor (new options) or major (output change).
4. `python tools/nomlib/catalogue.py --write-schema`, `python tools/index.py`, all tests.
New registry data (for example a type seen at rest at a new airbase) flows automatically: S1 and R6 read `registries/ai-airbase-landings.json` at runtime.

### 8.3 Adding an option
Catalogue entry -> consumer code in a template or safeguard -> a unit test for the mapping -> golden recipe if output changes -> schema regenerate -> index.

---

## 9. Testing and quality plan

### 9.1 Placement in the repo's suites
New script `tools/test_generator.py` with the existing harness style (`check(name, cond, detail)`, exit 1 on failure, docstring with what it checks), added to `tests/test_suites.py`; CI runs it through `pytest -q` unchanged. Tiers by environment variable `NOR_GEN_FUZZ` = `ci` (default) or `deep`.

### 9.2 Test list
| Group | Tests |
|---|---|
| Catalogue | 8.1 checks 1-7; every option value reachable from defaults through rules; every `randomizable` option resolves to an allowed value for 200 `options`-stream seeds |
| Recipe | defaults filled; unknown option refused; `"random"` refused for non-randomizable; migration table identity for v1; `recipe_id` stable for key-order permutations; no field accepts a path (`/`, `\`, `:` in name rejected by install regex) |
| Streams | known output vectors for 3 seeds (protects against accidental PRNG change); `Streams("a")` vs `Streams("b")` differ; changing `rerolls.conditions` leaves `forces`, `placement`, `area` draws identical |
| Determinism | same recipe twice -> byte-identical canonical mission; in a subprocess with a different `PYTHONHASHSEED` -> identical; Windows and Linux identical after the canonicalization of 9.4 |
| Stream isolation | for 30 seeds: changing `conditions.weather` changes only `environment` and the environment outcome; re-rolling `forces` keeps AO, player start and all timer seconds |
| Property / fuzz | 9.3 |
| Golden snapshots | 9.4 |
| Safeguards | for each S1-S10 a crafted context where the unguarded spec violates the rule and the guarded one passes |
| Templates | each template compiles for defaults; graph timeline places `Timeout` at T; `airbase_defense` produces the compiler's end-flip warning and it is explained; held-back capture team present |
| Briefing | every decision appears; every limited/unconfirmed primitive used has its unknown text; grid refs decode back to within 500 m; in-game text <= 400 chars |
| API | in-process server on port 0: catalogue shape; resolve applies R2; generate ok; install with `NO_GAME_DATA` pointing to a temp folder (game folder present) writes `<tmp>/Missions/<name>/` with marker; a pre-existing folder without marker -> 409 and untouched; bad token 403; bad Host 403; path traversal on `/static/../` 404; body > 1 MB 413 |
| CLI | `nom.py generate --help` exit 0; bad args exit 2; failure exit 1; `--json` parses; `options --json` |
| Privacy | no tracked new file contains a home path pattern (`[A-Za-z]:\\Users\\`, `/home/`, the archive path); API responses contain no absolute path |
| Index | `python tools/index.py --check` passes (existing test) |
| UI contract | `index.html` contains the element ids `app.js` queries (parsed by regex); `app.js` has no `http://`/`https://` URL (offline) |

### 9.3 Property and fuzz tests
Inputs: mission type x difficulty x map (where allowed) x seed, plus random option draws from the catalogue's allowed values (via the rules engine) for a further sample.
- CI tier: 20 seeds x each non-experimental type x 5 levels (~900 generations) + 300 random-option recipes; budget under 3 minutes on CI.
- Deep tier (milestone acceptance, before a release, after a game update): **500 seeds per mission type x difficulty level** (about 20,000 non-experimental generations) + 5,000 random-option recipes + 1,000 experimental recipes.

Invariants (each must hold for 100% of cases):
1. `generate` returns (no `GenerationFailed`) for non-experimental recipes; experimental failures <= 1% and always classified.
2. `vm.validate(m)["ok"]`; no schema errors, rule failures or rule errors.
3. `graph.analyze(m)["problems"] == []`; `ops.Mission(m).dangling() == []`.
4. Every validator warning, range warning, `unverified` entry, compiler warning and graph note matches `explained_warnings.json` under its condition (non-experimental target: zero warnings except the listed explained ones).
5. An `EndGame` is reachable on every path; `Timeout` exists; first-end-wins stops are present.
6. `vm.ai_without_place(m) == []`, `vm.ai_at_refusing_airbase(m) == []`, `vm.ai_landing_unobserved(m) == []` unless explained (S1b).
7. Every vehicle at a `terrain.is_flat_land` site and > 15 m; every ship `terrain.is_open_water(..., 300)`; every route point valid.
8. S4/S6 distances hold at the start.
9. Non-experimental recipes: `ctx.used` contains no unconfirmed primitive.
10. Comparability (4.12): budget within +/-10%, objective count per level, T within +/-15% across seeds with fixed options.
11. All names match `ops.NAME_RE`; mission name matches install's regex.
12. Performance: p95 generation <= 1.0 s, max <= 3 s on the owner's machine (compile measured at 0.01-0.08 s per pattern today).

"Load-check" without the game = invariants 2-3 plus `nom.py check` semantics (validator + dangling + graph) and the schema's objective/outcome `Type` enums (a Type that does not exist is the one shape the game refuses when the list opens, `load.unknown-type`). The in-game load check is the optional smoke (9.6).

### 9.4 Golden snapshots
`library/generator/golden.json`: about 20 recipes (each type, each map, levels 1/3/5, two experimental) with `sha256` of the canonical mission and of the briefing markdown. Canonical form: `json.dumps(obj, sort_keys=True, separators=(",", ":"))` after rounding every float to 3 decimals (the compiler's trigonometry may differ in the last bits across platforms). `python tools/nomlib/generate.py --golden check|write` mirrors `build_example.py --check/--write`; the test runs `check`. A golden change requires a version bump per 3.3.

### 9.5 Mutation check (ONBOARDING 5.5)
In a temporary copy of the repository, apply one mutation at a time; `python tools/test_generator.py` must fail for each:
| Mutation | Must be caught by |
|---|---|
| S1 skipped | invariants 2/6 (rule `ai-aircraft-only-refusing-airbase` or landing warnings) |
| min runway 1,600 -> 1,200 in custom runway | landing invariant / compiler warning unexplained |
| `is_flat_land` max relief 6 -> 40 | invariant 7 |
| retries salt all streams | stream-isolation test |
| first-end-wins stops removed | template test |
| catalogue gate removed from an unconfirmed value | catalogue test 4 |
| capture team not held back | S4 test / invariant 8 |
| PRNG constant changed | stream vectors, golden |
| time-limit factor table changed | comparability / golden |
| explained-warning condition widened to always | test that each explained warning is required by at least one golden recipe and refused when the condition is false |
An unconnected equivalent change passing is acceptable (as ONBOARDING says). The mutation list lives in `test_generator.py`'s docstring.

### 9.6 Game testing: what needs no run, and the optional smoke path
Covered by verified behaviour (no run needed per generated mission): loading (validator rules at error level are the observed failures), held-back spawns, timers and chains, destroy/reach/capture/complete-other semantics, end result side, unit placement margins, AI landing places, capture protection, conditions application by ModifyEnvironment, reveal, messages, score.

Not covered by any fact (game behaviour, disclosed in the briefing): AI combat effectiveness, exact capture time at airbases other than those run, carrier and airbase launches, the experimental items.

Smoke path (maintainer, optional, never automatic):
1. `python tools/evidence.py archive`.
2. Generate smoke-safe recipes (`output.smoke_safe: true`) and install: `python tools/nom.py generate R.json --install NOR_smoke_1` (also writes `out/NOR_smoke_1/manifest.json` with `{name,type,x,z}` of every unit).
3. `python tools/headless.py NOR_smoke_1 NOR_smoke_2 --cap <graph end + 30>` (game closed, Steam running, hands off the keyboard).
4. `python tools/check_run.py NOR_smoke_1 --manifest out/NOR_smoke_1/manifest.json`: loaded, started, no exceptions, units spawned where planned, FinishGame at the timeout.
5. Spot checks only: 3-5 missions per release. Caveats: headless joins Boscali (`unk.headless-primeva`), the unattended player cannot complete crash/spot/sortie/dialogue (`unk.player-triggers-headless`), runs are real time, the player aircraft must fly undisturbed (the report flags a steep altitude drop). Results are not evidence for facts unless run as a proper session (`session.py`), and generated missions are AI-written (ONBOARDING rule 5): never cite them as shape evidence.

### 9.7 Human playtest checklist (per release, owner, 3 missions)
1. Install from the UI; the mission appears in the list; description shows the recipe id.
2. Start: in-game start message appears; sky/wind match the briefing.
3. Player aircraft type, altitude, heading toward the AO as briefed.
4. Targets at the briefed grid references (or revealed as configured).
5. Destroy/reach objectives complete; phase messages appear in order.
6. Enemy waves appear near the briefed times (+1 s + 2%).
7. Win ends with Victory; a deliberate timeout ends with Defeat; crash rule as configured.
8. Note anything the briefing did not predict (relaunches, early captures) and report it; it may become a fact via a session.

### 9.8 Acceptance thresholds
Deep fuzz: 0 failures of invariants 1-11 over the counts in 9.3; p95 <= 1.0 s; golden check clean; all four existing test entries pass; `index.py --check` clean.

---

## 10. Phased delivery plan
Sizes in engineer-days (one experienced developer).

| Milestone | Scope | Deliverables | Acceptance | Size | Demo |
|---|---|---|---|---|---|
| **M0 Engine and CLI (useful alone)** | recipe, streams, catalogue (strike + core groups), sites, forces, strike template, S1-S3/S7-S9, briefing (text), `nom.py generate/options`, `test_generator.py` CI tier, golden for 5 recipes, index and docs lines, Appendix C unknowns added to `unknowns.json`/ROADMAP 2 | code, data, tests | CI green; 900-case CI fuzz clean; owner installs a generated strike via CLI | 6-8 | `nom.py generate strike.json --install NOR_test` |
| M1 UI skeleton, one type end to end | `tools/ui.py`, static page built from catalogue, resolve/generate/install endpoints, validation and briefing tabs, recipe tab, export, install dialog with refusal | UI | API tests; owner generates and installs a strike from the browser | 5-6 | Browser flow |
| M2 Mission types batch 1 | convoy, waves, survive, airbase_defense, ground_assault, free_flight; S4-S6, S10; first-end-wins | templates, rules R1-R5, R11 | Deep fuzz on these types clean | 6-8 | Five types |
| M3 Preview and randomization UX | terrain endpoint, map canvas, timeline, per-section locks/re-roll, Surprise me, presets and history | preview.py, UI | Stream-isolation tests; manual check that re-roll changes only its section | 5-6 | Re-roll forces, map updates |
| M4 Difficulty and air threat | per-axis sliders, composition budgets, enemy air waves with landing safeguard, conditions via ModifyEnvironment, intel options | forces.json, rules R6-R7, R12 | Comparability invariants | 4-5 | Level 1 vs 5 side by side |
| M5 Recon, operation, return to base, Ignus | recon, operation chaining and shuffle, sortie, Ignus naval/air ambient, friendly carrier | templates | Deep fuzz incl. Ignus | 5-6 | Two-phase op |
| M6 Experimental gate | toggle, dialogs, naval_strike, intercept, unconfirmed player aircraft and skill, smoke_safe recipes, manifest output | gating UI, S1b | Experimental fuzz; catalogue gate tests | 3-4 | Gate dialog |
| M7 Quality pass | deep fuzz tier, golden ~20, mutation check run and recorded, smoke run of 5 missions (maintainer), playtest of 3 (owner) | reports in the PR description, not as files | 9.8 thresholds | 3-4 | Smoke results |
| M8 Polish | accessibility pass, dark mode, keyboard shortcuts, error copy, help text | UI | Checklist 6.9 | 2-3 | |

Total about 39-50 days. Order rationale: M0 is the generator engine with a CLI the owner and agents can use immediately; every later milestone adds a visible capability on a tested core.

---

## 11. Risks and mitigations
| Risk | Effect | Mitigation |
|---|---|---|
| Valid but boring missions | Same shapes every time | Variety levels, several templates, phase shuffle, composition pools, conditions; golden set reviewed by the owner in M7; "Surprise me" |
| Valid but unplayable | Targets unreachable in time, waves after the timeout, defence lost in 3 s | Time limit from transit + objectives; R12; defence limited to Maris (about a minute observed); comparability tests; playtest checklist |
| Players read difficulty as lethality | Disappointment | UI states what difficulty changes and what it does not (4.12) |
| Unverified behaviour slips in | Breaks the project's rule | Catalogue statuses, S10 refusal, gate tests, `ctx.used` trace |
| AI aircraft surprises (relaunch, extra aircraft at owned airbases) | Mission differs from preview | Disclosed in briefing and on R7; not counted in objectives |
| Destroy on aircraft that land | False win | intercept is experimental; DestroyUnits targets restricted to vehicles in verified types |
| Windows paths and privacy | Home paths in tracked files or API | Paths only from `paths.py` at runtime; API returns relative/symbolic paths; privacy test |
| Port or browser problems | UI unreachable | Port 0, printed URL, `--no-browser`; CLI path always available |
| Local web security | Another site posting to the server | Loopback bind, token header, Host check, no CORS, regenerate-on-install |
| Game update changes behaviour | Facts stale | `/api/health` compares `paths.build_stamp()` with `candidates/extraction-build.json`; banner; TODO P02 (re-run tests, `survey_missions.py`, `decompile_game.py`), `extract_game_data.py --check`, `build_example.py --check`; deep fuzz and a smoke run after an update |
| Cross-platform float drift | Golden failures | Rounded coordinates, canonical hashing with 3-decimal floats |
| Catalogue drift from facts | Wrong statuses | 8.1 tests fail when a cited unknown closes or a fact disappears |
| Scope creep into a mission editor | Delay | Non-goals; edits remain `nom.py ops` |

---

## 12. Open questions for the owner, and glossary

### 12.1 Open questions
1. Should the UI install straight into the game's Missions folder by default, or only write `out/` until you press Install? (Spec: explicit Install button; `force` never offered.)
2. Should unconfirmed options exist in v1 behind the experimental switch, or be left out until their unknowns are closed?
3. May I add the Appendix C items to `library/unknowns.json` and ROADMAP section 2 (they are gaps the generator exposes), and is a headless session to settle `unk.destroy-target-kinds` wanted to unlock naval strike and intercept?
4. Mission folder prefix: is `NOR_` acceptable for generated missions in your Missions list?
5. Is Primeva as the player's faction wanted, given it cannot be smoke-tested headless?

### 12.2 Glossary
| Term | Meaning |
|---|---|
| AO | Area of operations: the centre the targets are placed around |
| Catalogue | `library/generator/catalogue.json`: every UI option with mapping and evidence |
| Decision | One logged random or rule choice with reason and evidence |
| Explained warning | A validator/compiler warning expected for a given option, with its reason; anything else fails generation |
| Fact / unknown | Entries of `library/facts.json` / `library/unknowns.json` |
| Golden | Recipe with the expected hash of its output |
| Keepalive | An active position objective for a faction that keeps its armed Fighter1 flying without an airbase |
| Limited / unconfirmed | Catalogue statuses (4.1) |
| Recipe | The reproducible input: options, seed, variety, rerolls, versions |
| Spec | The compiler's input format (`library/DESIGN.md`) |
| Stream | A named, independently seeded PRNG for one subsystem |
| Smoke run | A headless run of a generated mission with `tools/headless.py` |

---

## Appendix A: existing framework entry points relied on (read in the code)
| Entry point | What it does |
|---|---|
| `nomlib.compile.compile_spec(spec)` | Spec -> `{"mission", "report"}`; runs the validator and graph; raises `SpecError(problems)` on spec, rule-error or graph problems |
| `nomlib.compile.SpecError.problems` | List of problem strings |
| `nomlib.compile.TRIGGERS`, `ACTIONS`, `PLAYER_TRIGGERS`, `POSITION_TRIGGERS` | Spec vocabulary constants |
| `nomlib.graph.analyze(mission)` | Objectives, outcomes, units (start/spawned/never), timeline with earliest times, problems, notes |
| `nomlib.graph.to_text(g)`, `to_dot(g)` | Human and DOT renderings |
| `nomlib.ops.Mission(data)`, `.load(path)`, `.dangling()`, `.check()` | Reference-aware mission wrapper; dangling names; findings new since load |
| `nomlib.ops.NAME_RE`, `UNIT_LISTS` | Name pattern the compiler enforces; unit list names |
| `nomlib.library.components()`, `facts()`, `unknowns()`, `patterns()`, `cards()`, `reset()` | Cached library loaders |
| `nomlib.cards.build()`, `write()` | Entity cards rebuild |
| `validate_mission.validate(mission)` | Never raises; `{ok, clean, map, schema_errors, rule_failures, rule_warnings, range_warnings, rule_errors, rules_skipped, unverified}` |
| `validate_mission.station_count(type)`, `station_options(type, i)`, `known_mount(key)`, `mount_flag(key, flag)` | Loadout data |
| `validate_mission.airbase_center(map, name)`, `known_airbase(map, name)` | Native airbase centres |
| `validate_mission.factions_with_airbase(m)`, `ship_factions(m)`, `started_objectives(m)` | Landing places, active objectives |
| `validate_mission.ai_without_place(m)`, `ai_landing_unobserved(m)`, `ai_at_refusing_airbase(m)`, `player_spawn_possible(m)`, `dangling_references(m)` | Rule helpers reused by S1 and the invariants |
| `mission_builder.new_mission(description, ai_limit=16, map_name)` | Blank editor mission |
| `mission_builder.aircraft_unit`, `vehicle_unit`, `place_vehicle`, `place_ship`, `heading(deg)`, `waypoint` | Unit builders (used through the compiler) |
| `mission_builder.loadout_for(type, armed, hook)` | Registry-based full-length loadout |
| `mission_builder.airbase_entry`, `custom_airbase` | Airbase entries |
| `mission_builder.wait_seconds`, `destroy_units`, `reach_waypoints`, `capture_airbase`, `complete_other`, `spot_unit`, `reach_units`, `crash_aircraft`, `successful_sortie`, `dialogue_box`, `start_objective`, `spawn_unit`, `remove_unit`, `reveal_unit`, `show_message`, `give_score`, `modify_airbase`, `modify_environment`, `end_game`, `stop_or_complete` | Objective and outcome builders (used by the compiler) |
| `mission_builder.PLAYER_LOADOUT` | The standard Fighter1 player loadout |
| `install.install_mission(name, mission, dest_root, generator, force=False, encoding="utf-8")` | Guarded writer; marker `.noref-generated` with SHA-256; raises `RefusedOverwrite` |
| `install.game_missions_dir()` | Missions folder or None |
| `paths.REPO`, `GAME_DATA`, `MISSIONS`, `ARCHIVE`, `build_stamp()`, `describe()` | Machine paths (env overrides `NO_GAME_DATA`, `NUCLEAR_OPTION_DIR`, `NO_ARCHIVE`) |
| `terrain.height_at`, `in_bounds`, `relief`, `max_within`, `is_flat_land`, `is_open_water`, `distance_to_land` | Heightmap helpers shared with the validator |
| `grid.encode(x, z, map)`, `decode(ref, map)`, `resolve_map(key)` | Grid references |
| `sessionlib.land_sites`, `land_lines`, `water_lines`, `flat_near`, `center_of` | Heartland-only, pinned helpers: read for reference, not imported by the generator |
| `session.Session(name, force, root, game).add(...)`, `.finish()` | Staging test sessions (smoke as a proper session) |
| `tools/headless.py MISSION... [--cap S] [--json]` | Headless runs |
| `tools/check_run.py MISSION [--manifest PATH] [--json]`, `tools/check_session.py` | Reading runs |
| `tools/nom.py compile/check/graph/sweep/new/list/show/search` | Existing CLI; `generate` and `options` are added |
| `tools/index.py [--check]` | Repository index |

## Appendix B: traceability, option group to evidence files
| Option group | Repository files |
|---|---|
| Mission type | `library/patterns/*.json`, `library/components/trigger/*.json`, `library/components/action/*.json`, `tools/nomlib/compile.py`, `test_cases/session2, 3, 8, 9, 12, 20/RESULTS.md` |
| Engagement | `GUIDE.md` sections 4, 8; `library/facts.json` (obj.destroy, place.ship, spawn.held-back) |
| Player | `library/components/shell/player.json`, `unit/aircraft.json`, `registries/aircraft.json`, `registries/aircraft-hardpoints.json`, `registries/weapon-mounts.json`, `test_cases/session4/missions/`, `test_cases/session7`, `session10/RESULTS.md` |
| AI aircraft | `registries/ai-airbase-landings.json`, `ai-ship-landings.json`, `airbase-ships.json`, `rules.json` (ai-*), `test_cases/block07_runs`, `session3, 9, 12, 13, 14, 16, 17, 19, 21, 22/RESULTS.md` |
| World and conditions | `world/maps.json`, `world/coordinates.json`, `world/terrain/terrain.json`, `schema/environment.schema.json`, `schema/editor-ranges.json`, `library/components/action/environment.json`, `test_cases/session10, 12/RESULTS.md` |
| Forces | `registries/vehicles.json`, `ships.json`, `library/components/group/*.json`, `unit/vehicle.json`, `unit/ship.json`, `test_cases/session5, 6, 7, 18/RESULTS.md` |
| Airbases | `registries/airbases.json`, `library/components/airbase/*.json`, `action/airbase.json`, `test_cases/session19, 20, 21/RESULTS.md` |
| Completion triggers | `library/components/trigger/*.json`, `test_cases/session2, 3, 9, 10, 11, 12, 20/RESULTS.md` |
| Intel | `library/components/action/reveal.json`, `test_cases/session10/RESULTS.md`, `tools/grid.py` |
| Difficulty | as forces, AI aircraft, completion; `library/components/action/score.json` |
| Randomization / recipe | new code only; determinism precedent: test_framework "pattern compiles to the same mission twice" |
| Install | `tools/install.py`, `tools/paths.py`, `GUIDE.md` section 2 |
| Smoke | `tools/headless.py`, `tools/check_run.py`, `tools/session.py`, `ONBOARDING.md` sections 5-6 |

## Appendix C: new unknowns (gaps the generator exposes; added to `library/unknowns.json` and ROADMAP section 2 on 2026-10-13, so M0 no longer needs to)
| Id | Not confirmed | Checkable by | Possible check |
|---|---|---|---|
| `unk.destroy-target-kinds` | Whether `DestroyUnits` completes for aircraft, ships and buildings as for vehicles, and whether an aircraft that lands and is removed counts | headless | `RemoveUnit` on a ship, an aircraft and a building with `DestroyUnits` on each; an AI aircraft landing at Maris with `DestroyUnits` on it; markers spawned on completion |
| `unk.ai-skill` | What aircraft/vehicle `skill`, `bravery` and faction `airSkillMultiplier`/`surfaceSkillMultiplier` change | mixed | Identical engagements at skill 0.1 and 1.0; compare lifetimes and weapons fired in replays |
| `unk.player-aircraft-types` | Air start of the player in types other than Fighter1, CAS1 and AttackHelo1 | headless | One mission per type, air start at the run speeds; read that the player aircraft is recorded flying |
| `unk.friendly-loss` | A `DestroyUnits` objective of the player's faction on its own unit (for a "friendly lost" Defeat) | headless | `RemoveUnit` on a Boscali vehicle with a Boscali `DestroyUnits` on it; marker on completion |
