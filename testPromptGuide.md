# Field test guide

How to run a field test of the agent workflow: a pseudo-user asks for a mission in plain words, a builder agent makes it with this repository's tools, and a reviewer agent judges the request, the work and the result. Hand an agent this file and say "run a test according to testPromptGuide.md"; everything it needs is here.

The point is to find what stops an agent from building **what the user asked for**, not only a mission that verifies. Two tests have been run this way (Midnight Hammer and Night Rescue; see the audit record in `ROADMAP.md`).

## Roles

| Role | Model | Does | Must not |
|---|---|---|---|
| Orchestrator | you | Sets up, sends the prompts below, relays questions, checks the reviewer's top claims, files the findings | Build the mission or answer for the user |
| Pseudo-user | Haiku | Plays a human: researches on the web, writes a casual request, answers the builder's questions in character | Read the repository |
| Builder | Sonnet | Builds the mission with the repository's tools only, following `skills/nuclear-option-missions/SKILL.md`, and keeps the session log | Change the tools, catalog or library |
| Reviewer | Opus | Reviews the request, the logs and the mission against the code and the library | Change the repository |

If you cannot choose models, use what you have and record which models ran each role.

## Step 0: set up
1. Choose a test folder outside the repository (your scratchpad), called `$TEST` below; always pass the full absolute path to sub-agents.
2. Make a throwaway copy of the repository at the commit under test, and a logs folder:
   ```
   mkdir -p $TEST/repo $TEST/logs
   git archive HEAD | tar -x -C $TEST/repo          # run inside the repository
   ```
3. Pick the scenario. Use the one you were given; otherwise pick one not yet in the ROADMAP audit record. Vary at least one of:
   - **the persona:**
     - someone recreating a real event they researched;
     - a novice who misremembers names;
     - an experienced player who is very specific;
     - a player inspired by community or Workshop missions;
   - **the mission type:** strike, escort, defence, naval, rescue, convoy, timed waves, branching;
   - **the map:** Heartland or Ignus.

## Step 1: the pseudo-user writes the request (Haiku)
Send this, filling in `{PERSONA}`, `{SCENARIO HINT}` and `$TEST`:

> Role-play: you are {PERSONA}, a player of the flight-combat game "Nuclear Option" (Steam). You have an AI assistant that builds custom Nuclear Option missions from a description, and you want to ask it for one: {SCENARIO HINT}.
> 1. Do light web research (WebSearch / WebFetch) the way that person would: about the game (its maps Heartland and Ignus Archipelago, the factions Boscali and Primeva, the aircraft, vehicles and ships players know) and about your mission idea. Do NOT read any files on disk; a normal player has no access to the toolkit.
> 2. Write your notes (bullets with source URLs) to `$TEST/logs/01_research_notes.md`.
> 3. Write the message you would send the AI to `$TEST/logs/02_user_prompt.md`: casual, as a real person types in a chat, a few short paragraphs at most, some details precise and some vague, unit names the way a player says them. Say what it should feel like, roughly what happens, and that you want to load it in the game and play it. No technical spec, JSON or file formats.
> 4. Stay in character: I may come back with questions from the AI; answer them as this player would, briefly.
>
> Reply with only the exact text of the message from step 3.

Keep this agent's id: you will reuse it (with SendMessage) to answer the builder's questions.

## Step 2: the builder makes the mission (Sonnet)
Choose a mission name (`snake_case`), then send this with the request pasted verbatim:

> You are an AI assistant that builds custom missions for the game Nuclear Option. Your toolkit is the repository at `$TEST/repo`. Run every tool from that folder; if jsonschema is missing, run `pip install -r requirements.txt --break-system-packages`. Your instructions are `skills/nuclear-option-missions/SKILL.md`: read them first and follow them, including "Keep the session log" (start a run titled `{NAME}`, log my message below verbatim as the user's, and add `--why` to every command; if you run tests in parallel in one copy, also add `--run {NAME}` to every command). Use only this repository's tools; do not modify its tools, catalog or library. The game is not installed on this machine, so an export writes `exportedMissions/` only; that is expected. Always export with `--export local` so a test never writes a real game's Missions folder.
>
> The user may answer questions. You may ask **at most {N} questions, in one round**, and only when the answer changes the mission a lot. To ask, log them (`log question`), write them to `$TEST/logs/questions.md`, and stop with a reply that starts with `QUESTIONS:`. You will get the answers in a follow-up message; log them with `log answer`. For everything else, pick a sensible default and say so in your handover.
>
> Also write a short friction report to `$TEST/logs/03_friction.md`: where the tools or docs confused you, slowed you down, were missing something, or forced a compromise against what the user asked. Be candid. Write your final message to the user to `$TEST/logs/04_handover.md` and log it with `log final @...`. Name the mission `{NAME}`.
>
> Reply with the mission name, the final verification status, the path of the built mission JSON, and a five-line summary of the friction.
>
> The user's message:
> """
> {REQUEST}
> """

Use `{N}` = 0 for an unattended test, as in the first two field tests, or 1-3 to also test how the agent asks. If the builder replies `QUESTIONS:`:
1. Send the questions to the pseudo-user (SendMessage to its id) and ask for an in-character answer.
2. Send that answer back to the builder (SendMessage to its id), word for word, prefixed with "The user answered:".

Do at most one round.

The builder's session log is in `$TEST/repo/logs/{NAME}/<run>/` (the run folder is named by its start time and title; `$TEST/repo/logs/{NAME}/index.md` lists runs): `conversation.md` holds the request, the builder's visible replies, questions, answers and final message; `tool_calls.md` holds every command with its `--why` reason, exit code and output excerpt. After an export the same files are in `$TEST/repo/exportedMissions/{NAME}/logs/`.

## Step 3: the reviewer judges it (Opus)
Send this:

> You are an expert reviewer of an LLM-agent toolkit. Do not change the repository. You may run its tools and write scratch files under `$TEST/review/`.
>
> The repository at `$TEST/repo` is a toolkit an LLM agent uses to turn a plain-English request into a Nuclear Option mission file. Its entry points are `tools/catalogUse.py`, `tools/missionEngine.py` and `tools/verification.py`; the agent's instructions are `skills/nuclear-option-missions/SKILL.md`. `ROADMAP.md` lists the known gaps, including earlier field-test findings. Read it first: your job is to find what is new, and to say when a finding confirms or sharpens an existing item (cite it) rather than repeating it.
>
> A field test just ran. In `$TEST/logs/`:
> - `01_research_notes.md` and `02_user_prompt.md`: the pseudo-user's research and request;
> - `03_friction.md`: the builder's friction report;
> - `04_handover.md`: its handover;
> - `questions.md`, if questions were asked.
>
> The builder's session log is `$TEST/repo/logs/{NAME}/` (`index.md`; each run folder holds `conversation.md` and `tool_calls.md`). The mission is `$TEST/repo/work/{NAME}/spec.json` and `{NAME}.json`.
>
> Analyse the request, the work and the mission:
> 1. **Fidelity.** Each thing the user asked for: yes, partial, no or faked, with evidence. Did the agent read the vague or misremembered parts sensibly? Is the handover honest about gaps and unknowns? If questions were asked, were they the right ones?
> 2. **Correctness.** Will it play as described? Run `python tools/missionEngine.py build {NAME} --timeline` from the repository folder (it prints PLAYABILITY, RELIES ON, PLACEMENT and, when the spec has one, INTENT) and `python tools/evaluate.py CASE {NAME}` when the request is an evaluation case (`python tools/evaluate.py --list`). Judge whether those sections caught what you find, and report what they missed. Check:
>    - the event graph;
>    - positions (land or water, slope, inside the terrain);
>    - whether the player can complete each objective with the aircraft and loadout given;
>    - whether units move and behave as the agent assumed (check `library/facts.json`);
>    - the settings and the ending.
>
>    List what the verifier passed that is likely wrong in play.
> 3. **Tool faults.** Check each friction claim against the code and docs: true; false (the capability exists but was not found); or partly true. Find further faults: bugs, misleading output, missing capabilities, doc gaps, scripts the agent had to write itself, wasted steps. Use the session log for the exact sequence. For each give:
>    - evidence (file:line, or the command and its output);
>    - its impact;
>    - a concrete improvement;
>    - whether it is new, or which roadmap item it confirms.
> 4. **Agent behaviour.** Where did it depart from SKILL.md, including the session log (every command with a `--why`, the user's message logged verbatim, the final message logged), and which poor choices would better tools or docs have prevented?
>
> `python tools/missionEngine.py logs {NAME}` (add `--json` for details) summarises the run: tool calls, failures, `--why` coverage, whether the request and the final message were logged, and the last build.
>
> Write the full report to `$TEST/logs/05_analysis.md`. Reply in at most 700 words with:
> - a three-line fidelity verdict;
> - a prioritised list of new faults and improvements, one or two lines each with an evidence pointer;
> - the existing roadmap items this test confirmed or sharpened.

## Step 4: file the results (orchestrator)
1. **Check the reviewer's top three claims yourself** (read the cited lines or rerun the command). Drop or correct anything that does not hold.
2. **Update `ROADMAP.md` in the real repository:**
   - add an entry to the audit record: the scenario, the persona, the models, the verdict in two or three sentences;
   - tag the new items with a short code for the test (for example *(NR)*) and put them in the phase where they belong;
   - sharpen existing items instead of duplicating them;
   - add the request to the evaluation set item.
3. **Keep the record outside the repository.** Combine `02_user_prompt.md`, `01_research_notes.md`, `questions.md`, `04_handover.md`, `05_analysis.md`, `03_friction.md`, the run's `conversation.md` and `tool_calls.md` into one file. Save it in the claude.ai project when one is attached (`claude/<test-name>-field-test.md`); otherwise give it to the user. The built mission stays in the throwaway copy.
4. **Commit and push the roadmap change** the way the owner asked; if they did not say, use a branch and a pull request. Then report to the user:
   - the scenario;
   - the fidelity verdict;
   - the top findings;
   - what changed in the roadmap.

## Rules
- Never run a test in the real working tree; the builder writes `work/` and `exportedMissions/`.
- Pass the pseudo-user's request to the builder **verbatim**, and the answers word for word.
- Nothing here is played in the game. Findings about play are predictions from the library's facts; say so, and do not claim a mission works.
- Do not fix the tools during a test. File the findings; fixing comes after.

## Cost and time
The two field tests used roughly 60k tokens for the pseudo-user, 120k for the builder and 170k for the reviewer, about 10-15 minutes in total. The session log adds about 2 % to the builder: the tools write the tool-call log themselves, and the agent only re-logs what it says to the user. A question round adds one short exchange with each of the two agents.
