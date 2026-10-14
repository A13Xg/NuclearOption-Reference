"""Regress built-in scene catalog: identity, provenance, querying and non-emission."""
import copy
import importlib.util
import pathlib

P = pathlib.Path(__file__).resolve().parents[1] / "candidates" / "builtins" / "catalog.py"
spec = importlib.util.spec_from_file_location("builtins_catalog", P)
cat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cat)


def test_catalogs_have_expected_observed_counts():
    for key, expected in (("Terrain1", 121), ("Terrain_naval", 106)):
        data = cat.load(key)
        assert data["counts"] == {"aircraft": 0, "vehicles": 0, "ships": 0, "buildings": expected}
        assert data["source"]["game_build"] is None
        assert len({x["id"] for x in data["entities"]}) == expected
        assert all(x["mission_authored"] is False and x["faction_status"] == "not-established" for x in data["entities"])


def test_query_position():
    first = cat.load("Terrain1")["entities"][0]
    p = first["position"]
    found = cat.nearby("Heartland", p["x"], p["z"], 0)
    assert any(x["id"] == first["id"] for x in found)
    assert all(x["distance_m"] == 0 for x in found)


def test_reject_wrong_or_overpromoted_snapshot():
    d = cat.load("Terrain1")
    t = copy.deepcopy(d)
    t["entities"][0]["mission_authored"] = True
    try:
        cat.validate_catalog(t)
        assert False, "invalid catalog was accepted"
    except ValueError:
        pass
    t = copy.deepcopy(d)
    t["counts"]["buildings"] += 1
    try:
        cat.validate_catalog(t)
        assert False, "invalid counts were accepted"
    except ValueError:
        pass


def test_source_import_retains_unknown_ownership_and_does_not_modify_input():
    source = {"_format": "mask-builtin", "_map": "Heartland",
              "_from": "test.survey.json", "_surveyTakenUtc": "2026-09-11T00:00:00Z",
              "buildings": [{"type": "shelter1", "UniqueName": "A",
                             "globalPosition": {"x": 1.0, "y": 2.0, "z": 3.0},
                             "placement": "BuiltIn", "observedSide": "Primeva", "attached": True}]}
    old = copy.deepcopy(source)
    d = cat.normalize_source(source, map_key="Terrain1", source_path="test.survey.json")
    assert source == old
    assert cat.validate_catalog(d)["entities"][0]["observed_side"] == "Primeva"
    assert d["entities"][0]["faction_status"] == "not-established"
