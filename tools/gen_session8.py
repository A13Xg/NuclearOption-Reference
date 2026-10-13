"""Session 8: play-test the compiler. Patterns and a timer/trigger check are compiled by tools/nomlib/compile.py, installed, and played with no input; the replay is compared
with the unit timeline that tools/nomlib/graph.py predicts.

    python tools/gen_session8.py
    python tools/check_session.py session8

  s8_a_chain      timers started by other events, a destroy trigger on a spawned unit, events_done with 'all' and 'any'. Settles the three assumed behaviours.
  s8_b_waves      the timed_waves pattern (waves at 30, 60, 90 s), ending at 130 s.
  s8_c_carrier    the carrier_landing_group pattern, ending at 200 s.
  s8_d_naval      the naval_transit pattern on Ignus (ships on a route), 150 s.
  s8_e_defense    the airbase_defense pattern (Primeva takes Maris at about 60 s if capture works for Primeva too), ending at 150 s.
"""
import sys

import session
from nomlib import graph, library
from nomlib.compile import compile_spec
from sessionlib import set_seconds, units_for, variant

PLAYER = {"faction": "Boscali", "aircraft": {"type": "Fighter1", "at": {"x": -20000, "z": 0}, "alt": 9000, "heading": 90, "speed": 150}}


def chain_spec():
    veh = lambda i, x: {"kind": "vehicle", "id": i, "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": x, "z": 25000}, "radius": 20000}}
    ids = ["T", "M_destroyed", "M_a", "M_b", "M_c", "M_any", "M_all"]
    units = [veh(i, -30000 + 1500 * k) for k, i in enumerate(ids)]
    # auto sites are distinct (600 m apart at least)
    ev = [
        {"id": "S1", "when": {"seconds": 10}, "do": [{"spawn": ["T"]}]},
        {"id": "R", "after": "S1", "when": {"seconds": 20}, "do": [{"remove": ["T"]}]},
        {"id": "D", "after": "S1", "when": {"destroyed": ["T"]}, "do": [{"spawn": ["M_destroyed"]}]},
        {"id": "A", "when": {"seconds": 20}, "do": [{"spawn": ["M_a"]}]},
        {"id": "B", "after": "A", "when": {"seconds": 20}, "do": [{"spawn": ["M_b"]}]},
        {"id": "C", "after": "B", "when": {"seconds": 20}, "do": [{"spawn": ["M_c"]}]},
        {"id": "E1", "when": {"seconds": 15}, "do": []},
        {"id": "E2", "when": {"seconds": 45}, "do": []},
        {"id": "Any", "when": {"events_done": ["E1", "E2"], "order": "any"}, "do": [{"spawn": ["M_any"]}]},
        {"id": "All", "when": {"events_done": ["E1", "E2"], "order": "all"}, "do": [{"spawn": ["M_all"]}]},
        {"id": "End", "when": {"seconds": 100}, "do": [{"end": {"result": "Victory"}}]},
    ]
    return {"spec": 1, "name": "s8_a_chain", "description": "timer chain and trigger checks", "map": "Terrain1", "player": PLAYER, "units": units, "events": ev}


STEPS = [
    "Start each s8_* mission in list order and just wait: you do not need to do anything. They end by themselves after about 100, 130, 200, 150 and 150 seconds. Your aircraft flies on its own.",
    "Quit the game and say 'done'. Mention only if a mission would not start or ended much earlier than the times above.",
]


def main():
    s = session.Session("session8", force="--force" in sys.argv)
    specs = [
        (chain_spec(), "do timers started by other events, a destroy trigger on a spawned unit and events_done any/all behave as the compiler assumes?"),
        (variant("timed_waves", "s8_b_waves", lambda sp: (set_seconds(sp, "Lose", 130))), "do the three waves appear at 30, 60 and 90 s with two tanks each?"),
        (variant("carrier_landing_group", "s8_c_carrier", lambda sp: set_seconds(sp, "Over", 200)), "do the hooked aircraft land on the carrier?"),
        (variant("naval_transit", "s8_d_naval", lambda sp: None), "do the two destroyers sail their route on Ignus?"),
        (variant("airbase_defense", "s8_e_defense", lambda sp: set_seconds(sp, "Timeout", 150)), "does a Primeva APC capture a Boscali airbase (symmetry of capture), and does the Defeat end fire?"),
    ]
    for spec, question in specs:
        r = compile_spec(spec)
        m = r["mission"]
        g = graph.analyze(m)
        pred = "; ".join(f"{t['objective']} starts {t['starts_at']} fires {t['fires_at']}" for t in g["timeline"][:12])
        s.add(spec["name"], m, question, "graph timeline: " + pred, units=units_for(m, g["units"]))
        print(f"{spec['name']:16} problems {g['problems']} warnings {len(r['report']['warnings'])}")
    s.finish(STEPS)


if __name__ == "__main__":
    main()
