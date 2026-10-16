"""Small helpers shared by the tests."""
import copy

from nomlib.compile import SpecError, compile_spec
from verification import verify

PLAYER = {"faction": "Boscali", "aircraft": {"type": "Fighter1", "at": {"x": -20000, "z": 0}, "alt": 9000}}
END = {"id": "End", "when": {"seconds": 60}, "do": [{"end": {"result": "Victory"}}]}


def spec_with(units=(), events=(END,), map_name="Terrain1", settings=None, airbases=()):
    s = {"spec": 1, "name": "test", "description": "", "map": map_name, "player": copy.deepcopy(PLAYER),
         "airbases": list(airbases), "units": list(units), "events": list(events)}
    if settings:
        s["settings"] = settings
    return s


def build(spec):
    """(passed, detail): compile the spec and verify the mission, the same steps as missionEngine.py build."""
    try:
        mission = compile_spec(copy.deepcopy(spec))["mission"]
    except SpecError as e:
        return False, "; ".join(e.problems[:5])
    rep = verify(mission)
    return rep["ok"], rep.get("failed_checks")
