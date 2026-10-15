# Roadmap

Known gaps that are not breaking. Nothing here stops a mission from being built, verified and played; each item is a limitation or a cleanup, in rough priority order.

## Audit status
Release candidate audited twice before publication.
1. **Outside audit (OpenAI Codex, model `gpt-6-astra`, extra-high reasoning, on a disposable copy).** It built missions with the three tools and attacked them with bad input. It stopped early when its account hit a usage limit, after reporting five findings, all fixed before release: a mission named `spec` overwrote its own spec; installing as `meta` overwrote the mission with its metadata; a lone Unicode escape truncated `spec.json`; the verifier passed a ring of events that wait for each other and a timer stopped before it could fire; `new --pattern` ignored `--map` and `--faction`; a misspelt field inside an action object (`end.dealy`) passed silently. Its remaining checklist (docs against code, private data, catalog cross-check) was done by the second audit.
2. **Second audit (adversarial, by the maintainer).** Every documented command was run; every catalog unit's `use` fragment was compiled (133 of 134 pass, the UFO needs event content); every component example and pattern was compiled and verified; bad input (malformed JSON, NaN, path-like names, corrupt spec) was fed to all three tools; the tree was scanned for usernames and home paths (none).
A full Codex report is still wanted when its quota allows.

## Not yet done
- **No automated tests ship with the product.** The regression suites were retired with the research material (`archive/tests/`, `archive/tools/test_*.py.deprec`). Add a small suite for `catalogUse.py`, `missionEngine.py` and `verification.py`: the doc-command run, the pattern builds and the per-unit compile described above are a ready starting set.
- **Dead code in `tools/nomlib/catalog.py`.** The functions that built `catalog.json` from the game files (`build`, `build_entries`, `spec_of`, `evidence_rows` and the constants they use) read inputs that now live in `archive/`. Nothing calls them. Remove them, keep `Catalog`, `parse_where`, `entries_of` and the vocabulary constants.
- **`tools/validate_mission.py` still has its own command line** (`python tools/validate_mission.py FILE`), duplicating `verification.py`. Keep it as a library only.
- **`tools/mission_builder.py`** is a low-level helper layer under the compiler; fold it into `nomlib/` and drop its unused helpers.
- **Unused imports** in `tools/nomlib/compile.py` (`re`) and `tools/nomlib/ops.py` (`math`).
- **`library/facts.json` evidence paths** (for example `test_cases/session7/RESULTS.md`) point at files that now live in `archive/test_cases/.deprec`. Either rewrite the paths or drop the `evidence` fields from the public copy.
- **Wording that still refers to the research setting**: `library/unknowns.json` entries mention sessions and headless runs (for example `unk.headless-primeva`, `unk.player-triggers-headless`); some component pitfalls cite "session N". Rewrite as plain statements of what was observed.
- **`tools/install.py --force`** moves an overwritten folder to `~/Documents/NuclearOption-Reference-archive/overwritten/` (`paths.ARCHIVE`); rename it and say so in the message.
- **`tools/paths.py`** keeps helpers for the retired extraction scripts (`build_stamp`, `MANAGED`, `WORKSHOP`, `REPLAYS`); trim to what `install.py` needs.

## Verification gaps (the verifier can pass a mission that will not behave as intended)
- Timing analysis is static. It follows timers and event chains, not what a player does, so a mission that depends on the player flying somewhere is reported as "conditional", not wrong.
- A timer stopped by a stopper that is itself conditional is not flagged (only a certain, timer-driven stop is).
- Nested object fields are checked only for the actions and triggers that document their keys (`end`, `score`, `environment`, `airbase`, `near_units`, `dialogue`, `sortie`); `faction`, `settings` and `player.aircraft` contents are checked by the schema or not at all.
- Rules at `warning` level never fail a mission (`--strict` makes them fail).
- BLUFOR and OPFOR are fixed as Boscali and Primeva; a mission file with other faction names reports them as "Other".

## Usability
- **UFO / event content.** `catalogUse.py use UFO` prints an add command that fails verification until the mission enables event content. The output says event content is required but does not show how; add the missionSettings field to the printed fragment.
- **Shell quoting.** JSON on the command line needs single quotes in bash; PowerShell and cmd need `@file` or a pipe into `-` (documented). A `--file` flag or a relaxed parser would remove the friction.
- **`catalogUse.py guide`** mined examples refer to ids from their source pattern (`Escort`, `Taker`). Replace them with neutral ids.
- **Group examples are map-specific**: the fleet example is for Ignus (`Terrain_naval`) and fails on Heartland.
- **`missionEngine.py ops` on a built mission** edits the built file only; the next `build` discards the edit (it says so). Editing a built mission back into its spec is not supported.
- **No import of an existing mission into a spec**: an editor-saved mission can be edited with `ops` but not converted to a spec.
- **No `undo`** for `add`/`set`/`remove`; `spec.json` is plain JSON and can be kept in git.

## Data
- `catalog/catalog.json` values ending `-UNV` are not supported by the game's files; 7 `UNK` remain (the UFO placeholders).
- Vehicle, ship and building weapon lists come from the prefabs (`stats.weapons`); the wiki's unit class and weapon type remain the source for those two fields.
- The optically guided bombs and 37 other behaviours are listed in `library/unknowns.json`.
