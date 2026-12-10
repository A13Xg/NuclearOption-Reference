# Friction: tp_p2_sead_sonnet

- Briefing fit is hard to control: the overflow message names a card, not what to cut. Row count, quoted messages and hidden events changed the result unpredictably (one variant flip changed which card overflowed). I had to delete per-target messages and hide helper events to fit 13 phases.
- `brief` rejects phase ids for hidden events; the draft is made before hiding, so hiding an event after the draft needs a manual deletion from brief.json.
- Auto sites: `spacing` default 600 made a radar truck with `auto` and `near` 40 m from its launcher impossible ("no free land site"); the cause was not obvious. A direct `{unit, range, bearing}` offset worked but the truck stood on 11 m relief.
- Valley rim is rough: a ring at 5-6 km needed relief 12 and radius 2500, and sites still moved 2 km; "placed N m from near" notes did not say which constraint failed.
- `playerJoinAllowance` over 1225 triggers a range warning; the "$ in millions" note plus the editor max was easy to miss when planning a bomber purchase.
- `playerStartingRank` max is 6 only in the schema description; no catalog line says which rank buys which aircraft.
- The intent check counts `player.faction` as None when no aircraft is given (a ground spawn), so a natural intent line MISSes.
- Difficulty VERY HARD cannot be reduced without changing the plan; waiving takes an exact key name (`playable.threats`) found only by reading the output.
