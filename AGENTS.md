# AGENTS.md

This repository builds missions for the game Nuclear Option (a `mission.json` the game loads, JsonVersion 6) from a request in plain words, with its own command-line tools.

## Asked for a mission or a campaign?
1. Read `skills/nuclear-option-missions/SKILL.md` and follow its procedure, every step. It is the complete instruction set; `REFERENCE.md` beside it holds the details.
2. Read `ONBOARDING.md` only when you need the repository's layout or are changing the tools themselves.
3. Build with the tools, run from the repository root (`pip install -r requirements.txt` once): `python tools/catalogUse.py` to look things up, `python tools/missionEngine.py` to build, verify, brief and install.

The tools build one mission at a time: for a campaign, build each mission on its own and tell the user how they link.

## House rules
- **JsonVersion 6 only.** Never write, convert to or describe another format version.
- **Game data only.** Every unit, weapon and airbase key, every number, comes from the tools (`catalogUse.py find`, `use`), which hold only values from the game's files. Never use a wiki or memory, and never invent a field: the game ignores fields it does not know.
- **Never edit the built mission by hand** (`work/NAME/NAME.json`). Change the spec and build again; edit a finished file only with `missionEngine.py ops`.
- **Only mechanics with a fact behind them.** Anything the build lists under RELIES ON goes in the handover.
- While building a mission, do not change the tools, the catalog or the library.

## Publishing rules (this repository is public)
Everything tracked is published. `tests/test_publication.py` enforces most of these; the rest are on you.
- **Game material stays inside the licence notice.** Game-derived data (values, names, terrain, map geometry, mission format) comes only from `tools/extract/` and is published under the "GAME CONTENT DISCLAIMER" in `LICENSE`, which names it as Shockfront Studios' property, used in the spirit of the Workshop and modding community. A new file of game-derived data gets a line in that list. Never remove or weaken the disclaimer.
- **Never commit game files or game code:** no asset, bundle, resource, DLL or executable files from the game, no decompiled or copied game source (read code with ilspycmd to settle a question, then write down only the conclusion, as a fact), no replay recordings (`.acmi`), no copies of other people's Workshop missions, no game screenshots.
- **No archives:** no `.zip`, `.7z`, `.rar`, `.tar` or similar. The only compressed files are the terrain grids `world/terrain/*.grid.i16.gz`.
- **The old material in git history is history only:** `archive/`, `test_cases/`, `candidates/`, `*.deprec`, `HANDOFF.md`, `TODO.md`, `INDEX.md`, `GUIDE.md` and the numbered `0N_*.md` notes. Never restore, copy, quote or link them in a new file. Settled findings already live in `library/facts.json`.
- **The local folders stay local:** `analysis/`, `logs/`, `work/`, `exportedMissions/`, `eval/runs/` and `.claude/` are git-ignored. Never force-add them, and never paste their contents (replays, session logs, test missions) into a tracked file.
- **Nothing personal:** no home paths with a user name (write `%USERPROFILE%`, `~` or an environment variable), no OS user names, real names, email addresses, machine names or tokens in a tracked file. Commit attribution lines are the exception.
- **Credit and licence:** the repository is CC BY-NC 4.0 (`LICENSE`). Copied or adapted work from others needs its own compatible licence and credit; ask the owner before adding any.

## Working on the repository itself
`ONBOARDING.md` explains the pieces; `ROADMAP.md` is the only planning document. Check everything CI checks with `python tools/check.py` (lint, then tests); `--ci` runs it on every Python version CI uses (through uv).
