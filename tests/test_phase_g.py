"""Playability checks (December 2026): stale events (about), one spelling for weather and time, RELIES ON flags, the agl-inside-at error,
and the briefing warning for timed calls a forced variant hides."""
import copy

import pytest

import briefing
from helpers import END, spec_with
from nomlib.compile import SpecError, check_entry, compile_spec

TRUCK = {"kind": "vehicle", "id": "SAM Truck", "type": "Truck2-RSAM", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
KILL = {"id": "Kill the truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "Truck down"}, {"end": {"result": "Victory"}}]}


def _warnings(spec):
    return [str(w) for w in compile_spec(copy.deepcopy(spec))["report"]["warnings"]]


def _relies(spec):
    return {r["id"] for r in compile_spec(copy.deepcopy(spec))["report"]["relies_on"]}


def _problems(spec):
    with pytest.raises(SpecError) as e:
        compile_spec(copy.deepcopy(spec))
    return [str(p) for p in e.value.problems]


# ---- G1: about -------------------------------------------------------------------------------------------------------------------------------
def test_a_message_about_a_unit_after_it_dies_is_stale():
    late = {"id": "Now or never", "after": "Kill the truck", "about": "SAM Truck", "when": {"seconds": 30}, "do": [{"message": "Hit the truck now"}]}
    w = _warnings(spec_with([TRUCK], [KILL, late]))
    assert any("Now or never is about SAM Truck but can start only after Kill the truck" in x for x in w)


def test_a_timer_about_a_unit_that_is_not_stopped_can_fire_after_it_dies():
    timer = {"id": "Hurry", "about": "SAM Truck", "when": {"seconds": 300}, "do": [{"message": "The truck is moving soon"}]}
    w = _warnings(spec_with([TRUCK], [KILL, timer]))
    assert any("can still fire after SAM Truck is destroyed" in x for x in w)
    stopped = dict(KILL, do=[{"stop": ["Hurry"]}] + KILL["do"])
    assert not any("Hurry is about" in x for x in _warnings(spec_with([TRUCK], [stopped, timer])))


def test_a_message_about_an_event_after_it_completed_is_stale():
    timer = {"id": "Last call", "about": "Kill the truck", "when": {"seconds": 300}, "do": [{"message": "Now or never"}]}
    assert any("can still fire after Kill the truck has completed" in x for x in _warnings(spec_with([TRUCK], [KILL, timer])))


def test_a_warning_zone_far_from_its_unit_is_flagged():
    far = {"id": "Entering SAM range", "about": "SAM Truck", "when": {"reached": [{"x": 30000, "z": -30000, "agl": 500, "range": 1000}]},
           "do": [{"message": "SAM ahead"}]}
    assert any("beyond SAM Truck's reach" in x for x in _warnings(spec_with([TRUCK], [KILL, far, END])))


def test_about_must_name_something():
    bad = {"id": "Odd", "about": "Nobody", "when": {"seconds": 5}, "do": [{"message": "x"}]}
    assert any("about='Nobody'" in p for p in _problems(spec_with([TRUCK], [KILL, bad])))
    assert not check_entry("events", bad)   # the key is known; what it names is checked by build


# ---- G7: one spelling for weather and time --------------------------------------------------------------------------------------------------
def test_settings_weather_and_time_compile_to_the_game_names():
    m = compile_spec(spec_with(settings={"environment": {"weather": 0.8, "time_of_day": 22.0, "wind_speed": 5}}))["mission"]
    assert m["environment"]["weatherIntensity"] == 0.8 and m["environment"]["timeOfDay"] == 22.0 and m["environment"]["windSpeed"] == 5
    assert "weather" not in m["environment"] and "time_of_day" not in m["environment"]


@pytest.mark.parametrize("old,new", [("timeOfDay", "time_of_day"), ("weatherIntensity", "weather"), ("cloudAltitude", "cloud_altitude"), ("windSpeed", "wind_speed"),
                                     ("windTurbulence", "wind_turbulence"), ("windHeading", "wind_heading")])
def test_the_game_spellings_are_refused_in_settings_and_the_action(old, new):
    p = _problems(spec_with(settings={"environment": {old: 0.5}}))
    assert any("old-spelling" in x and repr(new) in x for x in p) or any(repr(new) in x for x in p)
    act = {"id": "Dusk", "when": {"seconds": 5}, "do": [{"environment": {old: 0.5}}]}
    assert any(repr(new) in x for x in _problems(spec_with(events=[act, END])))
    assert any(repr(new) in str(x) for x in check_entry("settings", {"environment": {old: 0.5}}))


def test_out_of_range_weather_is_a_warning_and_unknown_fields_are_refused():
    assert any("outside the editor's range" in x for x in _warnings(spec_with(settings={"environment": {"weather": 3}})))
    assert any("unknown environment field 'rain'" in x for x in _problems(spec_with(settings={"environment": {"rain": 1}})))


# ---- G4: RELIES ON and the agl trap ---------------------------------------------------------------------------------------------------------
def test_agl_inside_at_is_an_error():
    s = spec_with([{"kind": "aircraft", "id": "Bandit", "type": "Fighter1", "faction": "Primeva", "at": {"x": 0, "z": 0, "agl": 300}}])
    assert any("not inside it" in x for x in _problems(s))
    assert any("not inside it" in str(x) for x in check_entry("units", s["units"][0]))


def test_an_ai_aircraft_on_the_ground_relies_on_ground_start():
    s = spec_with([{"kind": "aircraft", "id": "Parked", "type": "CAS1", "faction": "Boscali", "at": {"airbase": "Maris Airport"}}],
                  airbases=[{"name": "Maris Airport", "owner": "Boscali"}])
    assert "unk.ground-start" in _relies(s)


def test_an_ignus_airbase_relies_on_its_owner():
    s = spec_with(map_name="Terrain_naval", airbases=[{"name": "Feldspar International Airport", "owner": "Boscali"}])
    s["player"]["aircraft"]["at"] = {"x": 0, "z": 0}
    assert "unk.ignus-airbase-owner" in _relies(s)


def test_a_verified_component_keeps_its_unknowns():
    act = {"id": "Dusk", "when": {"seconds": 5}, "do": [{"environment": {"time_of_day": 20}}]}
    assert "unk.environment" in _relies(spec_with(events=[act, END]))


def test_a_town_site_relies_on_the_untested_placement():
    s = spec_with([{"kind": "vehicle", "id": "Jeep", "type": "Truck2-RSAM", "faction": "Primeva", "at": {"auto": "town", "near": {"x": 0, "z": 0}}}])
    try:
        assert "unk.auto-town" in _relies(s)
    except SpecError as e:   # no town near: the placement problem, not the flag, is the test's subject then
        pytest.skip(str(e))


# ---- G8: forced variants and relative timed calls ------------------------------------------------------------------------------------------
def test_a_forced_variant_warns_when_it_hides_a_relative_wave():
    from test_briefing import SMALL, small_brief
    spec = copy.deepcopy(SMALL)
    spec["units"].append({"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -28000, "z": 22000}}})
    spec["events"].append({"id": "Counterattack", "after": spec["events"][0]["id"], "when": {"seconds": 90}, "do": [{"spawn": ["Tank"]}]})
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    assert any("Counterattack" in w for w in briefing.warnings(spec, mission, b, "basic"))
    assert not any("Counterattack" in w for w in briefing.warnings(spec, mission, b, "full"))


# ---- follow-up: unk.spawn-ships only when a container is spawned -------------------------------------------------------------------------------
def test_spawning_a_vehicle_does_not_rely_on_the_container_unknown():
    spawn = {"id": "Bring it", "when": {"seconds": 10}, "do": [{"spawn": ["SAM Truck"]}]}
    assert "unk.spawn-ships" not in _relies(spec_with([TRUCK], [spawn, KILL]))


def test_spawning_a_container_relies_on_the_container_unknown():
    box = {"kind": "container", "id": "Box", "type": "FuelContainer1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
    spawn = {"id": "Drop it", "when": {"seconds": 10}, "do": [{"spawn": ["Box"]}]}
    assert "unk.spawn-ships" in _relies(spec_with([TRUCK, box], [spawn, KILL]))
    assert "unk.spawn-ships" not in _relies(spec_with([TRUCK, box], [KILL]))


# ---- G2: armour-aware hit counts ------------------------------------------------------------------------------------------------------------
def _target(tier, tol):
    return {"info": {"armor": tier, "tolerance": tol}}


def test_hits_follow_the_observed_armour_pairs():   # facts combat.armour-pairs-2, combat.armour-pairs-3
    from nomlib.analysis import hits_needed
    agm48, pab250, gpo500, auger = [{"armour": 7.0}], [{"armour": 7.0}], [{"armour": 8.0}], [{"armour": 10.0}]
    assert hits_needed(_target(6.0, 3.0), pab250) == (2, "pair")        # two PAB-250 released together destroyed an MBT1
    assert hits_needed(_target(8.0, 3.0), auger) == (2, "pair")         # one Auger destroyed a tier-8 bunker; one or two counted as two
    assert hits_needed(_target(8.0, 1.0), gpo500) == (2, "pair")
    assert hits_needed(_target(8.0, 3.0), agm48) == (None, "cannot")    # below tier 8 failed against the bunker three times
    assert hits_needed(_target(6.0, 3.0), [{"armour": 5.1}]) == (4, "near")    # two to six AGR-18 (5.1) destroyed tier-6 targets (combat.armour-one-tier-below)
    assert hits_needed(_target(6.0, 3.0), [{"armour": 5.0}]) == (4, "near")    # one tier below counts as near
    assert hits_needed(_target(6.0, 3.0), [{"armour": 4.0}]) == (6, "below")   # not yet played: two tiers below a lighter target
    assert hits_needed(_target(2.0, 0.5), agm48) == (1, "one")          # a light target: one hit
    assert hits_needed(_target(6.0, 3.0), []) == (1, "one")


def _strike_on(target_type, loadout, n=1):
    from helpers import spec_with
    if target_type == "MBT1":
        units = [{"kind": "vehicle", "id": f"Tank{i}", "type": "MBT1", "faction": "Primeva", "hold": True, "at": {"auto": "land", "near": {"x": -30000 + 300 * i, "z": 25000}}} for i in range(n)]
        ids = [u["id"] for u in units]
    else:
        units = [{"kind": "cluster", "id": "Site", "types": [target_type], "count": n, "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}]
        ids = ["Site"]
    events = [{"id": "Strike", "when": {"destroyed": ids}, "do": [{"end": {"result": "Victory"}}]}, {"id": "Clock", "when": {"seconds": 900}, "do": [{"end": {"result": "Defeat"}}]}]
    s = spec_with(units=units, events=events)
    s["player"]["aircraft"].update(type="CAS1", loadout=loadout, alt=2000, speed=150)
    from nomlib.compile import compile_spec
    from verification import verify
    rep = verify(compile_spec(s)["mission"])
    return [f for f in rep["playability"] if f["check"] == "feasibility"]


def test_a_tier8_target_below_the_best_weapon_cannot_be_destroyed():
    agm68 = ["", "", "", "AGM_heavyx2", "", "", "", ""]   # AGM-68, rated 7.9
    out = _strike_on("ammunitionBunker", agm68)
    assert any("likely cannot be completed" in f["text"] and "GPO-2P Auger" in f["text"] for f in out)
    auger = ["", "", "bomb_penetrator1_mount", "", "", "", "", ""]   # GPO-2P Auger, rated 10
    assert not any("cannot be completed" in f["text"] for f in _strike_on("ammunitionBunker", auger))


def test_armoured_targets_count_two_hits_without_the_unknown():
    one_pab = ["", "", "", "", "", "", "bomb_250_single", ""]   # one PAB-250 (7) against three MBT1 (6): 6 hits, played pairs, no unknown
    out = _strike_on("MBT1", one_pab, n=3)
    assert any("(6 hits)" in f["text"] for f in out)
    assert not any("unk.weapon-vs-armour" in f.get("relies", []) for f in out)


def test_relies_of_lists_the_armour_unknown_once():
    from nomlib.analysis import relies_of
    out = relies_of([{"check": "feasibility", "text": "a", "relies": ["unk.weapon-vs-armour"]}, {"check": "feasibility", "text": "b", "relies": ["unk.weapon-vs-armour"]}, {"check": "x", "text": "c"}])
    assert [r["id"] for r in out] == ["unk.weapon-vs-armour"] and len(out[0]["where"]) == 2 and "armour" in out[0]["what"]


# ---- follow-up 1: every environment field snake_case ----------------------------------------------------------------------------------------
def test_every_settings_environment_field_compiles_to_the_game_name():
    env = {"cloud_altitude": 1500, "wind_speed": 5, "wind_turbulence": 0.2, "wind_heading": 90, "wind_random_heading": 10, "moon_phase": 3, "time_factor": 1}
    out = compile_spec(spec_with(settings={"environment": env}))["mission"]["environment"]
    assert {k: out[k] for k in ("cloudAltitude", "windSpeed", "windTurbulence", "windHeading", "windRandomHeading", "moonPhase", "timeFactor")} == \
        {"cloudAltitude": 1500, "windSpeed": 5, "windTurbulence": 0.2, "windHeading": 90, "windRandomHeading": 10, "moonPhase": 3, "timeFactor": 1}
    assert not set(env) & set(out)


def test_the_camel_case_settings_fields_are_refused_with_old_spelling():
    p = _problems(spec_with(settings={"environment": {"moonPhase": 3}}))
    assert any("game's own name" in x and "'moon_phase'" in x for x in p)


def test_the_environment_action_writes_the_game_names():
    act = {"id": "Wind", "when": {"seconds": 5}, "do": [{"environment": {"wind_speed": 12, "cloud_altitude": 900}}]}
    m = compile_spec(spec_with(events=[act, END]))["mission"]
    oc = [o for o in m["outcomes"] if o.get("Type") == "ModifyEnvironment"]
    assert oc and "windSpeed" in str(oc[0]) and "cloudAltitude" in str(oc[0]) and "wind_speed" not in str(oc[0])


# ---- G5: the limits of static analysis in the report ---------------------------------------------------------------------------------------
def _report(spec):
    import verification
    rep = verification.verify(compile_spec(spec)["mission"])
    return rep, verification.to_text(rep)


def test_a_victory_that_depends_on_the_player_is_conditional():
    win = dict(KILL, do=[{"end": {"result": "Victory"}}])
    rep, text = _report(spec_with([TRUCK], [win]))
    assert rep["metrics"]["success"] == "conditional" and "success     conditional" in text and "(conditional: depends on a player or an event)" in text
    rep, text = _report(spec_with())
    assert rep["metrics"]["success"] == "certain" and "success     conditional" not in text


def test_a_timer_stopped_by_a_conditional_stopper_is_noted():
    timer = {"id": "Hurry", "when": {"seconds": 300}, "do": [{"message": "Time is up"}]}
    stopper = dict(KILL, do=[{"stop": ["Hurry"]}] + KILL["do"])
    rep, _ = _report(spec_with([TRUCK], [stopper, timer]))
    assert any("timer 'Hurry' can be stopped by" in n and "conditional" in n for n in rep["checks"]["graph"]["notes"])


def test_the_report_says_what_is_schema_checked_only():
    _, text = _report(spec_with())
    assert "faction, settings and player.aircraft contents are schema-checked only" in text


def test_a_faction_other_than_the_two_reports_as_other():
    import verification
    assert verification.side_of("Ignus") == "Other"
    rep = verification.verify(dict(compile_spec(spec_with([TRUCK]))["mission"]))
    m = copy.deepcopy(rep["metrics"])
    m["sides"]["Other"] = {"faction": "Ignus", "total": 1, "by_list": {"vehicles": 1}}
    assert "  Other       1 (Ignus)" in verification.to_text(dict(rep, metrics=m))


# ---- G3: difficulty at the declared approach height; G6: depth.max_flat, compose patrol, way-in line of sight

TARGET = {"kind": "vehicle", "id": "Target", "type": "HLT-T", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}}
KILL_TARGET = {"id": "Kill", "when": {"destroyed": ["Target"]}, "do": [{"end": {"result": "Victory"}}]}


def _sam_spec(sam_type, agl):
    s = spec_with([TARGET,
                   {"kind": "vehicle", "id": "SAM", "type": sam_type, "faction": "Primeva", "at": {"unit": "Target", "range": 300, "bearing": 0}},
                   {"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "Target", "range": 340, "bearing": 0}}],
                  events=[KILL_TARGET])
    s["player"]["aircraft"] = {"type": "Fighter1", "at": {"x": -20000, "z": 15000}, "agl": agl, "speed": 200}
    return s


def _difficulty(spec):
    rep, _ = _report(spec)
    return next(f for f in rep["playability"] if f["check"] == "difficulty")


def test_difficulty_uses_the_players_declared_height():
    d = _difficulty(_sam_spec("RadarSAM1", 1200))
    assert abs(d["approach_agl"] - 1200) < 5 and "player's start height" in d["text"]


def test_difficulty_falls_back_to_attack_agl_for_a_ground_start():
    from nomlib import analysis
    from nomlib.defaults import ATTACK_AGL_M
    assert analysis.approach_agl({"aircraft": []}, [], "Terrain1") == (ATTACK_AGL_M, "the default ATTACK_AGL_M")


def test_stratolance_counts_only_above_its_catalog_floor():
    from nomlib import analysis
    floor = analysis.unit_info("vehicles", "SAMTrailer1")["weapons"][0]["alt_m"][0]
    assert floor > 0   # from the catalog's target_altitude_m
    low, high = _difficulty(_sam_spec("SAMTrailer1", floor - 200)), _difficulty(_sam_spec("SAMTrailer1", floor + 500))
    assert "SAM" not in low["text"].split("air defence over the targets ")[1].split(";")[0]
    assert "SAM" in high["text"].split("air defence over the targets ")[1].split(";")[0]


def test_boltstrike_counts_at_the_declared_height_with_a_sight_line():
    d = _difficulty(_sam_spec("RadarSAM1", 400))
    assert "SAM" in d["text"].split("air defence over the targets ")[1].split(";")[0]


def test_sight_line_is_blocked_by_terrain():
    from nomlib import analysis
    import terrain
    # a unit far below a hill: find the highest sampled point and look through it at ground level from both sides
    best = None
    for x in range(-40000, 40001, 4000):
        for z in range(-40000, 40001, 4000):
            h = terrain.height_at("Terrain1", x, z)
            if h is not None and (best is None or h > best[0]):
                best = (h, x, z)
    h, x, z = best
    a = {"x": x - 3000, "y": (terrain.height_at("Terrain1", x - 3000, z) or 0.0), "z": z}
    b = (x + 3000, (terrain.height_at("Terrain1", x + 3000, z) or 0.0) + 1.0, z)
    if h - max(a["y"], b[1]) > 50:
        assert not analysis.sight_line("Terrain1", a, b)
    assert analysis.sight_line("Terrain1", a, (a["x"], a["y"] + 5000.0, a["z"] + 1.0))


def test_intent_depth_max_flat_shape_and_check():
    from nomlib import intent
    assert any("intent.depth" in p for p in intent.check_shape({"depth": {"max_flat": 2}}))
    assert not any("intent.depth" in p for p in intent.check_shape({"depth": {"max_flat": 0.6}}))
    rep = {"playability": [{"check": "depth", "flat": 0.9, "text": ""}]}
    rows = intent.compare({"depth": {"max_flat": 0.6}}, {"aircraft": []}, rep)
    row = next(r for r in rows if "depth.max_flat" in str(r))
    assert "False" in str(row) or "FAIL" in str(row).upper()
    rows = intent.compare({"depth": {"max_flat": 0.95}}, {"aircraft": []}, rep)
    assert next(r for r in rows if "depth.max_flat" in str(r)) != row


def test_depth_reports_its_flat_share():
    rep, _ = _report(_sam_spec("RadarSAM1", 1200))
    d = next(f for f in rep["playability"] if f["check"] == "depth")
    assert 0.0 <= d["flat"] <= 1.0


def test_compose_patrol_is_spawns_with_headings():
    import compose
    out = compose.patrol("CAP", "Primeva", "Fighter1", [(-30000, 20000, 90), (-30000, 26000, 270)], agl=1500, speed=200, every=300)
    assert [u["heading"] for u in out["units"]] == [90.0, 270.0] and all("route" not in u for u in out["units"])
    assert out["events"] == [{"id": "CAP 2 spawns", "when": {"seconds": 300}, "do": [{"spawn": ["CAP 2"]}]}]
    mission = compile_spec(spec_with(out["units"], [END] + out["events"]))["mission"]
    assert sum(1 for a in mission["aircraft"] if str(a.get("UniqueName", "")).startswith("CAP")) == 2
    with pytest.raises(ValueError):
        compose.patrol("CAP", "Primeva", "Fighter1", [])
    assert "no waypoints" in compose.__doc__
