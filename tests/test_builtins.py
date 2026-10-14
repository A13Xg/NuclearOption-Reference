"""The built-in buildings (candidates/builtins/game-buildings.json): counts, names, queries by map name, and a damaged file is refused."""
import copy
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from nomlib import builtins as bi  # noqa: E402


def test_counts_and_names():
    doc = bi.load()
    assert {k: v["total"] for k, v in doc["maps"].items()} == {"Terrain1": 121, "Terrain_naval": 106}
    for v in doc["maps"].values():
        assert all(r["map_unit_name"].startswith("<MAP_UNIT>++") for r in v["buildings"])


def test_nearby_accepts_every_spelling_of_the_map():
    first = bi.load()["maps"]["Terrain_naval"]["buildings"][0]
    p = first["position"]
    for name in ("Terrain_naval", "Ignus", "ignus archipelago"):
        found = bi.nearby(name, p["x"], p["z"], 0)
        assert any(r["map_unit_name"] == first["map_unit_name"] for r in found) and all(r["distance_m"] == 0 for r in found)
    assert bi.nearby("Heartland", p["x"], p["z"], 0.5, type="no_such_type") == []
    with pytest.raises(ValueError):
        bi.nearby("Atlantis", 0, 0, 10)
    with pytest.raises(ValueError):
        bi.nearby("Terrain1", 0, 0, -1)


@pytest.mark.parametrize("damage", ["total", "duplicate", "prefix", "nan", "missing_map"])
def test_a_damaged_file_is_refused(tmp_path, damage):
    d = copy.deepcopy(bi.load())
    rows = d["maps"]["Terrain1"]["buildings"]
    if damage == "total":
        d["maps"]["Terrain1"]["total"] += 1
    elif damage == "duplicate":
        rows[1]["map_unit_name"] = rows[0]["map_unit_name"]
    elif damage == "prefix":
        rows[0]["map_unit_name"] = "shelter1@1,2"
    elif damage == "nan":
        rows[0]["position"]["x"] = float("nan")
    else:
        del d["maps"]["Terrain_naval"]
    p = tmp_path / "g.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(ValueError):
        bi.load(str(p))


def test_the_survey_files_are_a_cross_check_only():
    for m in ("Terrain1", "Terrain_naval"):
        survey = json.loads((ROOT / "candidates" / "builtins" / (m + ".json")).read_text(encoding="utf-8"))
        assert survey["status"] == "external-survey-not-game-verified" and survey["source"]["game_build"] is None
