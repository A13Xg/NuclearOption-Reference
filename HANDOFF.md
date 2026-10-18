# Handoff

Where the work stands as of 18 October 2026, what was learned, what is waiting on a decision, and what to do next. `ROADMAP.md` is the full task list; this file is the short version for whoever picks the work up.

## The goal
An LLM agent takes a mission described in plain words and, using only this repository's tools, produces a `mission.json` that loads in Nuclear Option and plays the way the user asked.

## Where it stands
- **The tools work.** `catalogUse.py` (look up), `missionEngine.py` (build, verify, export, edit) and `verification.py` (check) build missions that load: every pattern and every catalog unit's `use` fragment passes. The agent's instructions are `skills/nuclear-option-missions/SKILL.md`.
- **PASS does not yet mean playable.** Two field tests produced missions that passed with 0 warnings and would most likely not play as asked (details below). Closing that gap is the next phase of work.
- **Tests and CI.** 400+ pytest tests plus pyflakes run on every pull request (Python 3.10 and 3.13). Run locally with `pip install -r requirements-dev.txt` then `python -m pytest`. The tests redirect `work/`, `exportedMissions/` and the game folder into a temporary directory.
- **Python 3.10 or later** is required.
- **Session logs.** Every working session is logged as a run in `logs/<mission>/<run>/`: `conversation.md` (written by the agent with `missionEngine.py log`) and `tool_calls.md` (written by the tools, with the agent's `--why` on every command). Runs are kept apart and never overwritten (`--run NAME` pins a session to its own run), `logs/<mission>/index.md` lists them with stats and the last build's hash, `missionEngine.py logs` lists or prunes them, and `run.jsonl` is there for scoring. Exports carry the logs unless `--logs none`. They are copied into `exportedMissions/NAME/logs/` on export, never to the game.
- **Field tests are a documented procedure:** `testPromptGuide.md`. Tell an agent "run a test according to testPromptGuide.md".

## What changed in this round (PRs #4, #5, #6, all merged into `main`)
- **#4: slimmed the repository.** Deleted `archive/` (about 470 files, 6.4 MB) and everything that pointed into it; removed dead catalog-building code; rewrote the roadmap.
- **#5: tests and fixes.**
  - The regression suite and CI.
  - Bugs found by the suite: `use` printed failing commands for 11 disabled mounts and for the UFO; `ops get vehicle X` silently found nothing; the code only ran on Python 3.12+.
  - No traceback when output is piped into `head`; neutral ids in `guide` examples; `validate_mission.py` is library-only.
  - **Export:** `missionEngine.py install NAME` (alias `export`) writes the game's Missions folder and `exportedMissions/NAME/` by default; `--export game` or `--export local` picks one; without the game it says so and writes `exportedMissions/` only.
- **#6: roadmap** with the findings of both field tests, reorganised into phases.

## What the field tests taught
Method (now written up in `testPromptGuide.md`; the full records are in the claude.ai project as `claude/midnight-hammer-field-test.md` and `claude/night-rescue-field-test.md`):
1. A Haiku agent plays a human: researches a topic on the web, without reading the repository, and writes a casual request.
2. A Sonnet agent builds the mission from that request in a throwaway copy of the repository, logging every command and its friction.
3. An Opus agent reviews the request, the log and the output against the code and the library, and ranks the faults.

Findings:
- **Midnight Hammer** (a strike package):
  - 5 bombs for 12 hardened targets, all required, so most likely unwinnable;
  - 6 buildings on the seabed;
  - a target site beside a native airbase;
  - escorts that per the library's facts fly home and land;
  - an untested player aircraft reported as "no unknowns".
- **Night Rescue** (a novice's helicopter rescue):
  - the pilot stand-in sat on enemy routes and could die before the player arrived;
  - `auto` silently moved a radar 3.9 km onto the pickup point;
  - the "mountain" site was low ground;
  - the pickup could be completed by flying past;
  - 17 of 18 objectives were visible.
- **Common pattern:** the agents interpret vague requests sensibly and are honest about fakes. What fails is everything the verifier cannot see:
  - can the player win;
  - where did things actually end up;
  - what threatens what;
  - which unknowns the mission rests on.
  The agents also skip SKILL.md's "compare the result with the request" step.
- **Not yet confirmed in the game.** These are predictions from the library's facts; neither mission has been played. Playing them once is on the roadmap (Phase 2) and would calibrate the reviewer.

## Waiting on the owner
- **Map understanding design.** Analysis of the heightmaps:
  - Heartland is one landmass with four lobes around an inland sea;
  - Ignus is 97 % water with 19 islands.

  The proposal:
  - derive regions automatically and name them once by hand;
  - give the agent a text overview per map;
  - let positions name a place.

  Open questions:
  - does the game name regions or towns anywhere?
  - are roads, towns and bridges wanted (they need another source)?
  - should the agent also get a picture of the map, or text only?
- **Reject invalid `add`/`set` edits?** A safe version refuses only problems local to the new entry. It changes documented behaviour, so agree first.
- **Delete the merged branches** `remove-archive-roadmap`, `agent-easy-wins` and `roadmap-midnight-hammer` on GitHub (the "Delete branch" button on PRs #4-#6). Everything in them is in `main`; the automated session cannot delete branches.

## Recommended next steps
1. **Phase 3, "Make PASS mean playable"**, in this order, each with tests:
   1. report the unknowns a mission touches;
   2. report `auto` moves and print a placement table;
   3. building-over-water rule and per-member terrain checks;
   4. player feasibility (ordnance against targets);
   5. hidden events;
   6. protected units and threats.

   The first three are small and catch most of what the field tests found.
2. **Doc corrections** from Phase 4: AI aircraft "fly straight" is wrong; group ids in event lists; relative positions; environment key names; `list airbases` coordinates. They are cheap and remove wrong mental models.
3. **Whole-spec workflow and the SKILL.md restructure**, then the `intent` block.
4. **Evaluation set** seeded with the two field-test requests, so each change above can be scored.
5. **Map understanding**, once the design questions are answered.

## Working notes for the next session
- Run tools from the repository root: `python tools/<tool>.py`. Use `NO_WORK`, `NO_OUT`, `NO_GAME_DATA`, `NO_BACKUP` to point the tools at other folders.
- Run field tests in a throwaway copy (`git archive HEAD | tar -x -C <dir>`), never in the working tree.
- In the automated cloud session:
  - GitHub's GraphQL API and branch deletion are blocked; use `gh api` REST calls for pull requests.
  - A shallow clone only tracks `main`. Add a fetch refspec for a new branch before setting its upstream, or the push check reports it as unpushed.
