# Mission briefing: design spec

The player-facing briefing that is built alongside every mission: one printable page that tells a pilot why the
mission is flown, what to hit and in what order, what to carry, what the clock and the scripted events do, and
what counts as mission success and mission failure. This file is the contract for the three templates in
`examples/`, the engine (`tools/briefing.py`, run as `missionEngine.py brief`) and the skill step that uses them.

```
templates/briefings/
  DESIGN_SPEC.md                 this file
  brief.schema.json              the shape of work/NAME/brief.json (what the agent writes)
  island_strike.spec.json        the worked example's mission spec (build it with missionEngine.py build island_strike --spec FILE)
  island_strike.brief.json       the worked example's brief
  examples/
    Basic_source.html            the hand-written original each variant follows (was opus_6.html), with real data
    Standard_source.html         (was sonnet_2.html)
    Full_source.html             (was sonnet_1.html)
    Basic.html                   the skeleton templates: placeholders and comments only; the engine renders these
    Standard.html
    Full.html
    partials/                    shared.css and shared.js: linked by every template, inlined by the engine
tools/briefing.py                the engine; missionEngine.py brief runs it
tests/test_briefing.py           its tests
```

The clock, the time bar and the print button are written out in each template between `<!-- BEGIN name -->` and
`<!-- END name -->` (so a template opened as it is shows them); `tests/test_briefing.py` keeps the three copies
identical.

## 1. The owner's instructions (verbatim)

### 1.1 Original request (the first round of hand-written styles)

> I want to modify the skill and overall generation to (by default) include the building of a mission brief. If the user uses words similar to 'simple' or 'quick' then this can be skipped- but in general always perform this step.
>
> In order to generate the mission brief- do some research about real (Air-Tasking-Orders), mission timelines, Target priority, system heirarchy, a brief 'story/lore' as to why the mission is being performed and what the goal is.
>
> Leave a placeholder for the 'map generation' portion for now just use a grid and plot points.
>
> Provide either a recommended loadout or a starting loadout/list of recommended weapons or weapon types. (These dynamics should be baked into the skill for the agent to decide)
>
> Dont worry about any 'test-criteria' or mission checks, checklists, etc. It should be focused on what to load, what to do, when other scheduled things are going to happen in case you need to match your timeline with those scripted actions, the targets to hit, mission goal and success criteria, mission fail criteria.
>
> Put yourself in the mindset of the player. You only want to play the game. You are not analyzing performance, game behavior, etc. You want to sit down as if you were a pilot, perform the mission, and refine tactics to ultimately succeed. Put only information you would want/need to know as a player. You essentially want- Why, When, How, Mission Success vs Mission Failure, intended outcome.
>
> Aim for a one page vertical or landscape flow. Pick one and lock it in.
>
> Dont put a lot of spaces expecting the pilot to fill out. At MOST you can allow checkboxes to mark off targets, or fill ins for certain observations that NEED to be noted later. Only require player input for CRITICAL things. Dont worry about reading this input it is for the player only. Make the HTML interactive so the player can do this.
>
> Keep the style as specified below with a focus on adherence, simplicity, professionalism instead of fancy.
>
> Again, the overall goal is to have a 1 page situation report with very SLIGHT guidance on what the player should do. This guidance should be in the form of providing the expected targets, suggested loadout, and maybe a general strategy. like- follow the canyon on ingress, etc.
>
> This report/guide should be built alongside the mission and automated with an engine as much as possible. Dont build the engine yet, to start just hand write the HTMLs so I can look at different styles and go from there.
>
> Spawn 4 independant agents. 2x Opus, 1x Sonnet, and 1x Haiku. Give them a different 'seed' to vary the outcome. If that isnt able, then ever-so slightly modify the instructional prompt.
>
> Give them all the same mission to base their briefing on for consistency.
>
> Spawn 4x sub agents. 2x Opus, 1x Sonnet and 1x Haiku. Give all of them a different 'seed'. Each agent should output 3 different variants that they make their own changes on their own accord. Essentially- you are planting the different trees, but after that letting them grow however they want. (within the scope/guidance)
>
> Below is the style to adhere to allow the agents to either use the blue, swap it for white, or pick any other color they choose. The rest are concrete.
>
> Style:
> Apply a Tokyo Night visual style. Background: #1a1b26 dark blue-gray. Cards: background #24283b, border 1px solid #2f3450. Headings: color #7aa2f7, font-family monospace. Strings: color #9ece6a green. Comments: color #565f89. Accent: #bb9af7 purple. Buttons: background #3b4261, color #7aa2f7. Code editor Tokyo Night color scheme.
> .tokyo{background:#1a1b26;color:#7aa2f7;font-family:monospace;border:1px solid #24283b;}.tokyo-string{color:#9ece6a;}.tokyo-comment{color:#565f89;}
>
> Output destination should be: <repo>\templates\briefings\*model*_<briefNumber>
>
> Do you have any questions? If not, tell me you are starting and then proceed right away

### 1.2 This round (templates and engine)

> Okay- I have reviewed them. They were all good and had features in each that I liked. Overall Sonnet_1 and Sonnet_2 are the best. Honorable mention with Opus_6.
>
> -Some things to make sure to keep and put on ALL variants:
> -Interactive Mission Clock at the top right. (seen in Sonnet_1.html) Add dynamic timestamping as objectives are completed (more on this later)
> -Specify the mission name and a fitting pseudo callsign. Under that in very small subtext(style already exists) add things like Air-To-Ground / Air-To-Air and Naval, Conventional, or HVT, or Surveillance only, etc.
> -Opus_5.html style of writing the first 'Why' block- but dont call it Why- call it SITREP The //INTEL <notes> at the bottom, but dont use INTEL/HINTS/etc just go right into the tip, hint, fact, etc.
> -Dont use the phrases win/lose succeed/defeat. Only use Mission Success and Mission Failure (or just success/failure)
> -Dont break it specifically into why, when, how etc. Those are the questions that need to be answered but title those sections something more professional as mentioned like SITREP(why), Execution LimFacts(when/fail criteria), suggested rules of engagement(how/suggestions, hints), etc.
> -As items are checked off, when a group is completed, cross out that entire phase or animate the timeline as finished to that point. As time ticks by, update the timeline bar every minute.
> -When any target is marked off, timestamp the time of kill from mission start.
> -A 'print' button/glyph off to the side (consider it a 'background graphic' so it doesnt get printed (or do anything else that would result in the same behavior) This button should automatically toggle the background to white and the grey boxes to a lighter shade of grey. Change the white text to black, and darken the other colors very slightly. Then fire the print dialog box- force portrait. Basically this button should do 2x things, 1. Toggle the view into a 'print-friendly' mode by making the specified style changes, then firing the print dialog box.
>
> All those properties should persist in all variants. For the variants, there will be 3. Basic, Standard, Full. Allow the user to tell the agent what to use or if omitted let the agent infer/decide which one to use. Adhere to the style carefully.
> For each variant, match the style specified.
> Basic = Opus_6.html
> Standard = Sonnet_2.html
> Full = Sonnet_1.html
>
> Building an engine may be difficult and unreliable. Before building anything, do the following:
> Save only the following and put them into ./templates/briefings/examples/ Sonnet_1.html, Sonnet_2.html, Opus_6.html
> Make a ./briefings/templates/Basic|Standard|Full .html
> Build them just like the original examples, but instead use placeholder text. Build it in a way that an agent can look at it and understand what information should be substituded there. Comment what code/css does where able.
> Finally- build a dynamic engine to reliably generate these.
>
> Before beginning any work, record this instruction and derrive/build out the design spec in full. ./templates/briefings/DESIGN_SPEC.md
>
> Double check your work yourself then enlist 2x sub-agents (1x Haiku and 1x Sonnet) to each do an objective outside perspective audit/verification. Have them return their findings (if any) and then consider them and determine if you should make the corrections and how to do so.
> Dont make any mistakes.

### 1.3 Follow-up (directories and comparison)

> for the directories, use ./templates/briefings/examples/
> Within there, keep the original one built with actual data (rename to fit the matching Basic, Standard, Full), then also in that same directory create the skeleton template with the only placeholder / explanation text make one for each Basic, Standard, Full.
>
> Compare everything to the original source files to check for accuracy. (Note, It is understood that there will be differences with the original source example and the ones built due to the combination of features specified previously. i.e. sources that didnt originally have the time clock, the new one will. That is expected and should not be considered a diversion from the original spec.

### 1.3b Follow-up after the audits

> any in-game text can be exempt from this rule, but also try to make the in-game text be professional and realistic.
> I deleted those files, keep them removed/deleted in the commit.
> Keep working, implement all fixes then re-verify

### 1.4 How the instructions were read

| Instruction | Reading |
|---|---|
| Clock "seen in Sonnet_1.html" | The interactive start/pause/reset clock is in `sonnet_2.html`; `sonnet_1.html` has the key-facts strip at its top right. The clock is the sonnet_2 one, placed at the top right of every variant; Full keeps its key-facts strip as a row under the header. |
| `./briefings/templates/` | Superseded by the owner's follow-up (1.3): everything lives in `templates/briefings/examples/`. |
| "Save only the following" | The three chosen files are kept in `examples/` with their content unchanged, renamed `Basic_source.html`, `Standard_source.html`, `Full_source.html`. The other nine hand-written variants are not kept in the repository (they were moved out, not deleted). |
| "any in-game text can be exempt from this rule" | The words rule (C6) applies to the briefing's own text. A scripted game message quoted on the page is shown as the mission has it, whatever it says. The skill tells the agent to write the mission's messages as professional, realistic traffic (section 10), so the quoted calls read well. |
| "I deleted those files, keep them removed" | The eight files of the earlier briefing commit (`01_smeac_order.html` ... `points.json`, `README.md`, `gen_target_folder.py`) stay deleted; the commit records the deletion. |
| "one page vertical or landscape. Pick one and lock it in" | Locked: **portrait, US Letter**. |
| Heading colour "blue, white or any other" | Per variant, as in its example: Basic and Full blue headings (`#7aa2f7`), Standard white headings with blue section labels. |

## 2. What a briefing is (and is not)

**Reader:** a player about to fly the mission. They want to know: why they are going, what to hit and in what
order, what to carry, what the clock does and when scripted things happen, what mission success and mission
failure are, and how it should turn out. Light guidance only: the expected targets, a suggested loadout and a
general approach ("come in low from the west"). No walkthrough.

**Not in a briefing:** test criteria, checks, checklists, analysis of game behaviour, verification findings,
RELIES ON entries, blank boxes for writing. The only player input: a checkbox per target, and at most two small
fill-ins for an observation that must be noted for later.

## 3. Requirements common to every variant

| # | Requirement | How |
|---|---|---|
| C1 | One page, portrait, US Letter, on screen and in print | `@page { size: letter portrait; margin: 0.3in }`; the sheet is 7.9 x 10.35 in with overflow hidden; the engine checks for clipped content in a headless browser (section 9) |
| C2 | Tokyo Night style (section 5) | colour tokens on `:root`, used everywhere, including the map SVG |
| C3 | Header: operation name, callsign, tag line | `OPERATION <NAME>` (h1), `CALLSIGN <CALLSIGN>` under it, then the tags in small muted uppercase (the masthead `.line` style of opus_6): role (Air-to-Ground, Air-to-Air, Naval Strike, Surveillance only, Escort, CSAR ...), class (Conventional, Nuclear), focus (SEAD/DEAD, HVT, Interdiction, Defence ...) |
| C4 | Interactive mission clock, top right | counts **up** from T+00:00 (start/pause/reset), shows the deadline and the time remaining: a time limit (`LIMIT`, mission failure at it; turns red in the last 5 minutes and at it) or, for a hold-out mission, the success timer (`HOLD`, mission success at it); survives a reload (localStorage). A page left open keeps counting while the clock runs. In print only the deadline shows |
| C5 | SITREP block in the opus_5 slide style | label `SITREP`, one bold headline sentence, 1-3 short paragraphs of story (who, where, why it matters, what the strike enables), and a closing line in the comment colour that starts with `// ` and goes straight into the tip or fact (never "Intel:", "Hint:", "Note:") |
| C6 | Words for the outcome | only "Mission Success" and "Mission Failure" (or "success" / "failure"). Never win, won, winning, lose, losing, victory, defeat, succeed. The engine refuses brief text that uses them, including winner and loser (game messages quoted verbatim are exempt: they are what the player hears) |
| C7 | Professional section titles (section 4), not Why / When / How | fixed vocabulary in every template |
| C8 | Kill timestamps | ticking a target stamps `T+mm:ss` (the clock's elapsed time) beside it; unticking clears it; stamps persist |
| C9 | Phase completion | when every target a phase needs is ticked, the whole phase is crossed out, stamped with the time of its last kill and marked on the time bar; when every required phase is done the success card is stamped `MISSION SUCCESS T+mm:ss` |
| C10 | Time bar | a horizontal bar from 0 to the time limit with scale ticks above it; a mark on the bar for each pacing mark, scripted timed event and the limit or hold, each in its own colour (limit red, hold green); labels under the bar, never overlapping, as near their marks as the room allows and evenly spaced when crowded, each joined to its mark by a leader that drops, runs across and drops to the label (leaders never cross); on screen the whole bar slides left as the clock runs, with now pinned at the edge of a green strip on the left; printed, the whole span with no strip; markers for completed phases |
| C11 | Print button | a round glyph fixed at the right edge of the window, outside the sheet, never printed. A click switches the page to print mode (section 5.2) and opens the print dialog; portrait is forced by `@page`. Print mode stays on screen until the dialog closes. `Ctrl+P` gets the same print mode (`@media print`) |
| C12 | Player input only for critical things | target checkboxes; at most two fill-ins (`fills`), only for observations that must be noted; a `clear marks` button (hidden in print) |
| C13 | Self-contained file | inline CSS and JS, no external requests, system monospace fonts |
| C14 | Placeholder map | a grid with plotted points (start, numbered targets, optional targets, air-defence rings), labelled `PLACEHOLDER`, with a scale bar and north arrow. To be replaced by real map generation later |

## 4. Section vocabulary

| Title | Answers | Content |
|---|---|---|
| `SITREP` | why | headline, story paragraphs, `//` tip (C5) |
| `TASKING` | what | targets in priority order, grouped by phase; checkboxes and kill stamps |
| `EXECUTION & LIMFACS` | when, failure | timeline: start, phases, scripted messages and timed events, time limit; the limiting factors (time limit, rearm, no-go areas) |
| `SUGGESTED LOADOUT` | how (what to carry) | suggested aircraft, its reason, an alternative; each weapon with its catalog range and one line of use |
| `SUGGESTED ROE` | how (how to fly it) | 1-5 short rules: a bold lead and one line |
| `THREATS` | what shoots back | enemy air defence and guns by type: count, weapon, range |
| `OPERATING AREA` | where | the placeholder map |
| `MISSION SUCCESS` / `MISSION FAILURE` | outcome | one sentence each, from the brief, plus the derived limit |

Variants use these titles. Standard puts the targets inside its `EXECUTION & LIMFACS` timeline (as its source
does); Basic puts the loadout and the ROE in the launch step of its timeline (`TAKE`, `LOAD`, `ROE`) and the
targets on a kill board; Full numbers its sections (1 · SITREP ... 5 · SUGGESTED ROE), as its source does.

## 5. Style

### 5.1 Screen palette (fixed tokens)

| Token | Value | Use |
|---|---|---|
| `--bg` | `#1a1b26` | page background |
| `--card` | `#24283b` | cards |
| `--line` | `#2f3450` | card borders (1px solid), rules, grid |
| `--head` | `#7aa2f7` (Basic, Full) / `#ffffff` (Standard) | headings; monospace |
| `--blue` | `#7aa2f7` | section labels, accents, checkbox outlines |
| `--ok` | `#9ece6a` | strings: quoted calls, weapon names, success |
| `--mute` | `#565f89` | comments: notes, captions, `//` tips |
| `--acc` | `#bb9af7` | accent: phase labels, list markers |
| `--btn` | `#3b4261` | button background (text `--blue`) |
| `--txt` | `#c0caf5` | body text (Tokyo Night foreground) |
| `--strong` | `#dfe5ff` | bold text |
| `--bad` | `#f7768e` | failure, time limit, threat rings |
| `--warn` | `#e0af68` | second threat ring, warnings |
| `--tint` | `#1f2335` | a row band between background and card (table group rows) |

`.tokyo`, `.tokyo-string` and `.tokyo-comment` are defined as given. `--bad` and `--warn` are the Tokyo Night red
and amber, used only for failure, the limit and threat rings (as in sonnet_1 and sonnet_2).

### 5.2 Print mode (button, and `@media print`)

Background white, cards a light grey, white text black, every other colour darkened (the blues and purples by 14-19 %, the green, red and amber by 25-36 %, because those screen values are unreadable on white):

| Token | Print value |
|---|---|
| `--bg` | `#ffffff` |
| `--card` | `#eef0f5` |
| `--line` | `#c8cdd9` |
| `--head` | `#000000` when white on screen, else `#5f84d2` |
| `--txt`, `--strong` | `#000000` |
| `--blue` | `#5f84d2` |
| `--ok` | `#5f8f2e` |
| `--mute` | `#4a5275` |
| `--acc` | `#9a78d6` |
| `--btn` | `#dde1ec` |
| `--tint` | `#e4e7ef` |
| `--bad` | `#d2546c` |
| `--warn` | `#b9893f` |


## 6. The variants

All three share the header (C3, C4), the SITREP (C5), the time bar (C10), the print button (C11) and the
behaviour in section 8. They differ in layout and density, each following its source in `examples/`. Differences from a source that come from the shared requirements (a clock where the source had none, SITREP in place of "Why", the time bar, the print button) are intended.

| | Basic | Standard | Full |
|---|---|---|---|
| Source | `examples/Basic_source.html` (opus_6) | `examples/Standard_source.html` (sonnet_2) | `examples/Full_source.html` (sonnet_1) |
| Shape | SITREP under the masthead; a storyline spine (each phase a beat with story, a boxed ROE line and the call it triggers); a right rail with map, threats, success/failure, kill board | run sheet: left column SITREP + vertical timeline with the targets inside each phase; right column map, loadout, ROE, success, failure | card grid: key-facts strip, SITREP + map, a target table, the time bar with every scripted call and the limits, loadout + ROE, success + failure |
| Headings | blue, square markers | white headings, blue section labels, round markers | blue, uppercase section rules |
| Targets | kill board in the rail | checkboxes inside each phase | table: #, target, near (km), why it matters, defended by, kill time |
| Best for | up to 2 phases and 5 required targets, nothing timed | the default | 3+ required phases, 7+ target rows, timed scripted events (waves) or more than one way to fail |

`variant: "auto"` (the default) follows how unique or specialised the instructions of each task are, not the failure conditions alone.
A task is *specialised* when it is a spotting, capture, reach, close-approach or landing task, when only some of its targets are needed,
when it starts only after something else, or when it has its own deadline (a Defeat timer the task stops or starts). The ways to fail are
the clock, the return to base (a required landing or place at the player's start or a friendly airbase), a deadline on one task, and the
loss of a protected asset (a unit or an area); the clock alone does not count. The choice:
- **Full** when any Full condition holds: 3+ required phases, 7+ target rows, a timed scripted event, two or more specialised tasks, one task with two reasons to be specialised, or two or more ways to fail that are not just the clock;
- **Standard** at least when one task is specialised or one protected asset, task deadline or return to base is a way to fail (a single complex task favours the fuller layout);
- **Basic** when none of that holds and the mission has at most 2 phases and 5 required targets.

A user's request for a variant ("a full brief", "basic briefing") always wins. When it is smaller than the auto choice the engine warns,
and every specialised task must be broken into 2-4 sub-tasks (`phases.ID.steps`) that share the task's own time: a one-row task shows the
steps as its rows (done when all are ticked), and a task with several rows lists them in its "how" line. Crowded missions (more than 12 target rows) are set tighter in Full (`dense`: smaller rows, three columns of calls).

## 7. Data

Two sources, merged by the engine:

1. **Derived** (the engine computes it from `work/NAME/spec.json` and the built `work/NAME/NAME.json`, so it
   cannot drift from the mission): mission name, map, player faction, start (air start, or a carrier or airbase
   of the player's faction), time limit (a `seconds` event that ends the mission in failure), the delay before
   success, phases (events with a `destroyed`, `reached`, `near_units`, `captured`, `spot` or `sortie` trigger
   that are not hidden), which phases are required (those the success ending depends on through
   `events_done`, `after` and `start`), each target's catalog name and position, scripted messages and when
   they fire, timed events (`seconds`) with what they spawn, failure conditions (every ending in failure),
   threats (enemy units with weapons, from the catalog), weapon ranges for the loadout, the distance and
   bearing from the start to the first required target, and the map.
2. **Written** by the agent in `work/NAME/brief.json` (schema: `brief.schema.json`; `missionEngine.py brief
   NAME --draft` writes a prefilled draft with every field the mission needs):

| Field | Content | Limit |
|---|---|---|
| `variant` | `auto`, `basic`, `standard`, `full` | |
| `operation` | operation name without "Operation" | 28 chars |
| `callsign` | a fitting pseudo callsign, such as `TRIDENT 1-1` | 16 chars |
| `tags` | 2-5 tags (C3) | 22 chars each |
| `sitrep.headline` | one sentence | 90 chars |
| `sitrep.body` | 1-3 paragraphs | 300 chars each, 650 total |
| `sitrep.note` | the `//` tip, without the `//` | 140 chars |
| `aircraft` | `{name, why, alt}`: catalog aircraft name or key, one line of why, optional alternative | why 90 |
| `loadout` | 1-5 `{weapon, use}`: catalog weapon name (such as `ARAD-116`), checked against the aircraft's stations | use 70 |
| `roe` | 1-5 `{lead, text}`: a bold lead ("Fire in pairs.") and a short line | lead 28, text 140 |
| `phases.ID` | per phase event id: `title`, `story`, `how`, `pace` (an optional pacing mark such as `~15:00`) | title 40, story 230, how 200 |
| `targets.ID` | per target unit or group id: `label`, `note` (why it matters) | label 30, note 30 |
| `sites` | 0-4 `{label, at}`: names for places on the map; the dot holding the unit `at` gets the label (`SITE A`) | label 10 |
| `rearm` | where and how to rearm, if the player can | 120 chars |
| `success`, `failure` | one sentence each | 140 chars |
| `fills` | 0-2 `{key, label}` | label 30 |

Every id in `phases` and `targets` must exist in the mission. Every text field is checked for the banned words
(C6) and a `sitrep.note` that starts with a label (`Intel:`, `Hint:`, `Note:` ...). The limits are a guide, not a guarantee: a mission with many rows, calls or timed events can overflow with short text, and the browser check (section 9) is the final word.

## 8. Behaviour (shared script `examples/partials/shared.js`)

- **State** in `localStorage` under `nobrief:<mission>:<variant>`, inside `try/catch`, so the page works when
  storage is blocked: `{clock: {acc, since}, kills: {key: seconds}, fills: {key: text}}`.
- **Clock**: elapsed = `acc` + (running ? now - `since` : 0). Display `T+mm:ss`, a sub-line `LIMIT mm:ss ·
  REMAIN mm:ss` (or `NO TIME LIMIT`). Start/pause toggles; reset sets it to zero (marks are kept).
- **Kill stamp**: on tick, `kills[key] = elapsed` and the stamp shows `T+mm:ss`; on untick it is removed.
- **Phase done**: a phase needs all its rows (`order: all`), one (`any`) or half rounded up (`some`). When done:
  class `done` on every element with `data-phase-box="ID"` (crossed out, muted), `data-phase-stamp="ID"` shows
  the latest kill time of the phase, and the time bar gets a marker at that time.
- **Success**: when every required phase is done, `[data-success-stamp]` shows `MISSION SUCCESS T+mm:ss`.
- **Time bar**: `[data-timebar]`; the scale is the time limit or the hold time, or (neither) 60 minutes or the latest
  timed event plus 10 %. The engine places the labels (`timebar.labels`, `timebar.legs`, `timebar.band`): each label
  as near its mark as the room allows, pushed apart so none overlap (evenly spaced when crowded), and a three-segment
  leader from each mark; runs to the right are stacked earliest-deepest and runs to the left latest-deepest, so no two
  leaders cross. With more than five timed events only the markers are drawn (the call list names them). Every second
  `.tb-slide` is translated left by elapsed / scale of its width, so the present stays at the edge of the green
  `.tb-now` strip; print mode and `@media print` show the whole span without the strip.
- **Print**: `#print-btn` adds `print-mode` to `<html>`, calls `window.print()`, and removes it on
  `afterprint`.
- **Fit**: on screen the sheet is zoomed, up or down, to the largest size that shows the whole page in the window without scrolling (the smaller of the width and height ratios; recomputed on every resize). The zoom is cleared while printing (`@media print { zoom:1 !important }` and the print events), and the fit check measures at zoom 1.
- **Overflow self-check**: after layout the script sets `data-fit="ok"` or `data-fit="overflow"` on `<html>`.
  Overflow is an in-flow element extending past the sheet, a box that hides its overflow with content clipped
  (one-line cells cut with an ellipsis are allowed), or a child running past the bottom of its parent (a block
  squeezed shorter than its content), or text cut off with an ellipsis (a one-line cell too narrow for it).
  The scripted-call lists are shortened on purpose and marked `data-clip` (the whole call is its hover text).
  Absolutely placed labels (the time bar's) do not count. Fonts differ between machines, so before reporting an
  overflow the page tightens itself a step or two (`fit-1`: letter spacing, `fit-2`: also line height). On overflow a red
  notice (hidden in print) names the element and the pixels over. A skeleton template opened as it is sets
  `data-fit="skeleton"` and skips the check.

## 9. The engine

`tools/briefing.py`, used through `missionEngine.py brief`:

```
missionEngine.py brief NAME --draft [--variant V] [--force]   write work/NAME/brief.json: the written fields prefilled from the mission, `<WRITE ...>` placeholders where the agent writes (each says what goes there; a bare `TODO` is still refused)
missionEngine.py brief NAME [--variant V] [--brief FILE] [-o FILE] [--no-check]
                                                              check the brief, derive the facts, render work/NAME/briefing.html, check the fit
```

The mission must be built after the spec's last change (the engine refuses a stale build, so the briefing always
matches the mission).

- **Templates** (`examples/Basic.html`, `Standard.html`, `Full.html`) are complete pages with placeholders in a
  small Mustache subset: `{{name}}` (HTML-escaped), `{{{name}}}` (raw: engine-made HTML only, such as the map
  SVG and the state JSON), `{{#list}}...{{/list}}` (repeat, or show when true), `{{^name}}...{{/name}}` (show
  when false or empty), `{{.}}` (the current string), `{{! comment}}`. Outside an HTML tag a section is
  written as a comment, `<!--#list-->...<!--/list-->` or `<!--^name-->`, so that a skeleton opened as it is
  shows each loop body once with its readable `{{placeholders}}` (and both branches of each condition) instead
  of control tags; inside a tag (`class="sheet{{#dense}} dense{{/dense}}"`) the brace form is used. A name the data lacks is an error,
  never an empty string, so templates and engine cannot drift apart silently. The engine removes the
  templates' `<!-- -->` comments before filling (they may quote placeholders), then replaces the
  `<link rel="stylesheet" href="partials/shared.css">` and `<script src="partials/shared.js"></script>` lines
  with the files' contents, so the page is self-contained.
- **Checks before rendering** (all listed at once; nothing is written on an error): the JSON schema; no `<WRITE ...>` placeholder (or bare `TODO`)
  left; ids in `phases` and `targets` exist; aircraft and weapon names exist in the catalog and the aircraft
  can carry every weapon; banned words; length limits; fields the chosen variant shows are filled.
- **Fit check** after rendering: when Chrome or Edge is found (or `NO_BROWSER` names one), the page is loaded
  headless and its `data-fit` read, and printed to PDF and its pages counted. An overflow or more than one page
  is an error (exit 1, with the notice's text, and for a variant smaller than `full` a hint to try `full`).
  With no browser the engine says the fit was not checked. The check runs on the machine's own fonts (system
  monospace): a pass here is not proof on a machine without Cascadia Mono or Consolas.
- `install` copies `work/NAME/briefing.html` into the local export (`exportedMissions/NAME/`), never into the
  game's Missions folder, and only into a folder this install just wrote (a folder it refused to overwrite gets
  nothing) and only a briefing rendered after the last build (an older one is reported, not copied).

## 10. Skill integration

- Step after a passing build: write the brief and render it, **by default**. Skip it only when the request
  asks for something simple or quick ("simple", "quick", "fast", "bare", "no briefing" and the like) or says
  no briefing; say in the handover that it was skipped.
- Variant: the one the user names; otherwise `auto`.
- The agent writes as the squadron's briefing officer to a pilot: present tense, second person, short
  sentences, real tasking vocabulary (SITREP, TOT, ingress, egress, SEAD/DEAD, standoff) without jargon walls.
  Facts (names, ranges, counts) come from the catalog and the mission only. Before writing, the agent may take
  a short look at how real air tasking orders, mission timelines, target priority and air-defence hierarchy
  (radar, then launcher, then point defence) are written, for vocabulary and order only.
- The mission's own scripted messages (the lines the page quotes) are written as professional, realistic
  traffic: a callsign and a tasking, not a game banner. "Trident flight, strike tasking: ..." and "Both radar
  trucks destroyed. Launchers have lost targeting." not "VICTORY!" or "Mission accomplished!!". Keep each one
  short (one or two sentences), so it fits the page.
- Loadout: the agent chooses. When the player's aircraft is fixed (air start), a loadout for it; when the
  player picks an aircraft (carrier or airbase start), a suggested aircraft that can fly from there and is
  within the player's starting rank, and weapons by target type: anti-radiation for radars, heavy guided
  weapons for armour, anti-ship for ships, air-to-air for aircraft, with standoff beyond the threats in
  `THREATS` where possible. Point defence that shoots missiles down (RAM-45, StratoLance) means "fire in pairs".

## 11. Acceptance

- The three sources are in `examples/` as `*_source.html` with their content unchanged; the nine others are not in the repository.
- Each template opened as-is shows its layout with readable placeholders, and every placeholder has a comment
  saying what goes there.
- `missionEngine.py build island_strike --spec templates/briefings/island_strike.spec.json`, then
  `missionEngine.py brief island_strike --brief templates/briefings/island_strike.brief.json --variant V` renders
  each variant with no error, one page, `data-fit="ok"`.
- Every difference from a source is either listed as intended in section 12 or fixed.
- A skeleton opened as it is shows one readable sample of each loop and no control tags (`data-fit="skeleton"`).
- The mission `last_stand` (four required phases, 14 target rows, a hold timer, 11 timed events) and
  `nt_strike_tests` fit one sheet in Full. The Basic and Standard variants are for small missions and do not.
- Ticking targets stamps times; finishing a phase crosses it out and marks the time bar; the clock persists
  through a reload; the print button produces a white page with light grey cards and black text, portrait, with
  no button or clock controls on it.
- No banned word in any template or rendered page outside quoted game messages.
- Tests in `tests/test_briefing.py` cover the renderer, the derivation, the checks and the CLI.

## 12. Comparison with the sources

Each rendered variant (island_strike) was compared with its source, element by element. "Intended" means the
difference comes from the shared requirements (section 3) or the section titles (section 4).

| Source element | Basic (opus_6) | Standard (sonnet_2) | Full (sonnet_1) |
|---|---|---|---|
| Title | kept (now `OPERATION ...`), plus callsign and tags: intended | `ISLAND STRIKE // RUN SHEET` becomes `OPERATION ...`, plus callsign and tags: intended | kept, plus callsign and tags: intended |
| Top-right block | the masthead line (ready room, task, base, limit) becomes the clock; the task moves to the tags: intended | the optional 45:00 countdown becomes the count-up clock with limit and remaining: intended | the key-facts strip moves under the header (start, aircraft, first target, required down, limit); the clock takes the top right: intended |
| Why block | `BOTTOM LINE` and the "Why you're going" beat become the `SITREP` block: intended | "Why we are going" becomes `SITREP`: intended | "1 · Why" and "2 · When" become `1 · SITREP`; "When" (hard stop, rearm) moves to the LimFacs line: intended |
| Timeline | spine kept: launch, phases (story, plan box, call), optional phase, success, limit. HOW is now `ROE`; launch shows `TAKE`, `LOAD` and the ROE list | spine kept in the same order: launch, phases with target rows and calls, success, optional, rearm, limit | the pacing bar becomes the live time bar (fill, pace marks, limit, finished-phase markers): intended; the scripted-call grid is kept; the LimFacs line is new |
| Targets | kill board kept; numbers now match the map; the "Radars down at" fill-in gives way to automatic kill stamps: intended | target rows inside each phase kept; one detail per row (guard, else position), the full text on hover | table kept with the same groups and columns, plus a KILL column for the stamps: intended. The corvettes are an optional phase group (they are an objective in the mission) |
| Map | kept (placeholder grid, start, rings, scale, north); the sites are named from the brief's `sites` (SITE A, SITE B, PICKET) with their target numbers | kept, sites named the same way | kept, sites named the same way; 255 px high instead of 340 (the strip and the legend share the page) |
| Threats | "Who's on the island" becomes `THREATS` (armed units only; the radar trucks are targets) | none in the source, none added | the "not required" group lists the guards with weapon and range, as in the source |
| Loadout / ROE | in the launch beat | "Loadout" and "Hints" become `SUGGESTED LOADOUT` and `SUGGESTED ROE` | "5 · How" splits into `4 · SUGGESTED LOADOUT` and `5 · SUGGESTED ROE` |
| Outcome | `SUCCESS` / `FAILURE` cards kept; the beats say Mission success / failure, never victory or defeat: intended | success / failure cards kept, with the success stamp | success / failure cards kept, side by side; the "Log" fill-ins give way to automatic stamps: intended |
| Footer | coordinates (start only) and the rearm line, as in the source | kept, with `clear marks` | kept, with `clear marks` |
| Dropped | the source's "Radars down at" fill-in, the three-line aircraft note in the launch beat (now `TAKE`, `LOAD`, `ROE`) | the "Rearm landings" counter (not needed for a mission with no landing limit), the third hint (the Linebreaker IFV's guns, now in the guard column and the map legend) | the "Log" fill-ins; the group note "(StratoLance R9: 2-50 km, targets above 500 m)" (now in the ROE and the threat rings) |
| Added everywhere | clock, time bar, kill and phase stamps, crossed-out phases, print button and print mode, overflow check: intended | same | same |
