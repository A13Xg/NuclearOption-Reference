# Friction report: tp_p3_strike_opus

1. **Event ids reject colons.** The plan's pop-up text "STRIKE: bunkers x3." was my first event id, and the build refused it (letters, digits, spaces, `_ . -` only). SKILL.md says event ids are display names but never states the character rule. The first build attempt was lost to it.
2. **No placed player aircraft reads as "nobody to fly".** With `player: {"faction": "Boscali"}` and Maris given to Boscali, METRICS still prints "player 0 aircraft (nobody to fly: add a player aircraft or an airbase to spawn at)", although `playable` is ok. INTENT reports `player.faction` as MISS ("got None"). A buy-at-airbase start has to waive its own faction.
3. **The editor range for `playerJoinAllowance` is not documented.** 1500 was a range warning (max 1225). REFERENCE.md says to give funds but not the cap.
4. **A deadline stopped by the phase turns into a task deadline.** In the briefing, a Defeat timer that the phase itself `stop`s became a TASK deadline, and the clock showed "NO TIME LIMIT" with a warning. Moving the `stop` to a hidden `events_done` event restored the 20:00 mission limit. The rule is clear in `briefing.py` but not in REFERENCE.md "Failure criteria".
5. **Economy and AI-limit settings are not in RELIES ON.** Setting `AIAircraftLimit`, `playerJoinAllowance` and `playerStartingRank` touches `unk.economy`, but the build listed nothing untested. I listed them by hand.
6. **The feasibility check is silent without a player aircraft.** With a bought aircraft, nothing checks rounds against armour tier 8 bunkers. The briefing's loadout is the only guidance.
7. **The plan conflicts with the prompt** on what mission 3 reveals ("Reveal all units" against "ONLY reveal the bunkers"). I followed the validated plan and flagged it.
