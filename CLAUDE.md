# CLAUDE.md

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

## Working on the repository itself
`ONBOARDING.md` explains the pieces; `ROADMAP.md` is the only planning document. Tests: `python -m pytest`; lint: `python -m pyflakes tools tests eval`.
