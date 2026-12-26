"""The player's briefing (tools/briefing.py, missionEngine.py brief): the template language, the three templates, the facts derived
from a mission, the checks on a brief, the auto variant, and the command line. templates/briefings/DESIGN_SPEC.md is the contract."""
import copy
import html
import json
import os
import re
import subprocess

import pytest

import briefing
from nomlib.compile import compile_spec

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, "templates", "briefings")


# ---- the template language ----------------------------------------------------------------------------------------------------------------
def test_fill_escapes_and_leaves_raw_alone():
    assert briefing.fill("{{a}}|{{{a}}}", {"a": "<b>&"}) == "&lt;b&gt;&amp;|<b>&"


def test_fill_sections_lists_dicts_and_inverted():
    data = {"xs": [{"n": 1}, {"n": 2}], "d": {"k": "v"}, "yes": True, "no": False, "empty": [], "s": ["a", "b"]}
    t = "{{#xs}}[{{n}}]{{/xs}}{{#d}}{{k}}{{/d}}{{#yes}}Y{{/yes}}{{#no}}N{{/no}}{{^no}}!N{{/no}}{{^empty}}E{{/empty}}{{#s}}{{.}}{{/s}}{{d.k}}"
    assert briefing.fill(t, data) == "[1][2]vY!NEabv"


def test_fill_finds_names_in_outer_contexts():
    assert briefing.fill("{{#xs}}{{n}}{{top}}{{/xs}}", {"xs": [{"n": 1}], "top": "T"}) == "1T"


@pytest.mark.parametrize("template, message", [
    ("{{missing}}", "no 'missing'"),
    ("{{#a}}x", "never closed"),
    ("{{#a}}x{{/b}}", "closes a"),
    ("{{a.b}}", "no 'b'"),
    ("{{bad name}}", "not a placeholder"),
    ("{{lst}}", "not text"),
])
def test_fill_refuses_what_it_cannot_fill(template, message):
    with pytest.raises(briefing.TemplateError, match=message):
        briefing.fill(template, {"a": {"c": 1}, "lst": [1]})


def test_comments_are_stripped_without_eating_content():
    t = "<a>\n  <!-- one {{x}} -->\n<b>{{y}}</b>  <!-- two -->\n<!--\nthree\n--><c>"
    assert briefing.strip_comments(t) == "<a>\n<b>{{y}}</b>\n<c>"


def test_short_cuts_at_a_word():
    assert briefing._short("one two three four", 12) == "one two…"
    assert briefing._short("short", 12) == "short"


# ---- the three templates ------------------------------------------------------------------------------------------------------------------
def template(variant):
    return briefing.template_text(variant)


def block(text, name):
    m = re.search(rf"<!-- BEGIN {name}\b.*?-->(.*?)<!-- END {name} -->", text, re.S)
    assert m, f"no BEGIN/END {name} block"
    return re.sub(r"\s+", " ", m.group(1)).strip()


@pytest.mark.parametrize("name", ["clock", "timebar", "mapbox", "print"])
def test_shared_blocks_are_identical_in_every_template(name):
    blocks = {v: block(template(v), name) for v in briefing.VARIANTS}
    assert len(set(blocks.values())) == 1, blocks


@pytest.mark.parametrize("variant", briefing.VARIANTS)
def test_template_parses_and_links_the_partials_once(variant):
    t = template(variant)
    briefing.parse(briefing.prepare(t))
    assert t.count(briefing.LINK_CSS) == 1 and t.count(briefing.LINK_JS) == 1
    assert '<script id="brief-data" type="application/json">{{{data_json}}}</script>' in t
    for title in ("SITREP", "Mission success", "Mission failure"):
        assert title.lower() in t.lower(), title


@pytest.mark.parametrize("variant", briefing.VARIANTS)
def test_templates_never_use_the_banned_outcome_words(variant):
    text = briefing.prepare(template(variant))
    assert not briefing.BANNED.search(re.sub(r"\{\{.*?\}\}", " ", text))


# ---- the worked example: island_strike ----------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def island():
    with open(os.path.join(EXAMPLE, "island_strike.spec.json"), encoding="utf-8") as f:
        spec = json.load(f)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    brief = briefing.load_json(os.path.join(EXAMPLE, "island_strike.brief.json"))
    return spec, mission, brief


def test_example_brief_passes(island):
    assert briefing.problems(*island) == []


def test_facts_of_the_example(island):
    spec, mission, _ = island
    f = briefing.Facts(spec, mission)
    assert f.limit == 2700 and f.success_delay == 5
    assert [e["id"] for e in f.phases] == ["Destroy the radar trucks", "Destroy the StratoLance launchers", "Bonus target corvette picket"]
    assert [f.required(e) for e in f.phases] == [True, True, False]
    assert f.start()["label"] == "Annex Class Carrier"
    assert briefing.pick_variant(f)[0] == "standard"


@pytest.mark.parametrize("variant", briefing.VARIANTS)
def test_example_renders_every_variant(island, variant):
    data = briefing.view(*island, variant)
    page = briefing.render(data)
    assert "{{" not in page and "<!--" not in page
    assert "OPERATION ISLAND STRIKE" in page and "TRIDENT 1-1" in page
    assert briefing.LINK_CSS not in page and briefing.LINK_JS not in page   # the CSS and JS are inlined
    rows = sum(len(p["rows"]) for p in data["phases"])
    assert page.count("data-target=") >= rows
    assert len(re.findall(r"<input[^>]*\bdata-req\b", page)) == 5   # two radar trucks and three launchers
    cfg = json.loads(re.search(r'<script id="brief-data" type="application/json">(.*?)</script>', page, re.S).group(1))
    assert cfg["limit"] == 2700 and [p["required"] for p in cfg["phases"]] == [True, True, False]
    shown = re.sub(r"<script.*?</script>|<style.*?</style>|&ldquo;.*?&rdquo;|title=\"[^\"]*\"", " ", page, flags=re.S)
    assert not briefing.BANNED.search(shown)


def test_loadout_ranges_come_from_the_catalog(island):
    data = briefing.view(*island)
    assert {x["weapon"]: x["range"] for x in data["loadout"]}["ARAD-116"] == "1–60 km"


# ---- the checks ---------------------------------------------------------------------------------------------------------------------------
def changed(brief, path, value):
    b = copy.deepcopy(brief)
    *keys, last = path
    d = b
    for k in keys:
        d = d[k]
    d[last] = value
    return b


@pytest.mark.parametrize("path, value, expected", [
    (("callsign",), "TODO", "still 'TODO'"),
    (("success",), "You win when both trucks die.", "uses 'win'"),
    (("sitrep", "note"), "Defeat is not an option.", "uses 'Defeat'"),
    (("phases", "No such phase"), {"title": "x"}, "no phase with that id"),
    (("targets", "Nobody"), {"label": "x"}, "not a target"),
    (("loadout",), [{"weapon": "AGM-48", "use": "x"}], "cannot carry 'AGM-48'"),
    (("aircraft", "name"), "F-16", "not an aircraft"),
    (("phases", "Destroy the radar trucks", "pace"), "soon", "not a time"),
    (("operation",), "X" * 29, "is too long"),
    (("tags",), ["one"], "too short"),
])
def test_problems_are_caught(island, path, value, expected):
    spec, mission, brief = island
    probs = briefing.problems(spec, mission, changed(brief, path, value))
    assert any(expected in p for p in probs), probs


def test_won_t_is_not_a_banned_word():
    assert not briefing.BANNED.search("they won't see you")
    assert briefing.BANNED.search("we won")


def test_variant_needs_its_fields(island):
    spec, mission, brief = island
    b = changed(brief, ("phases", "Destroy the radar trucks", "story"), "")
    assert briefing.problems(spec, mission, b, "standard") == []
    assert any("story" in p and "basic" in p for p in briefing.problems(spec, mission, b, "basic"))


def test_draft_is_valid_apart_from_its_todos(island):
    spec, mission, _ = island
    d = briefing.draft(spec, mission)
    probs = briefing.problems(spec, mission, d)
    assert probs and all("<WRITE" in p for p in probs), probs
    assert set(d["phases"]) == {e["id"] for e in briefing.Facts(spec, mission).phases}


# ---- the auto variant on small and busy missions -----------------------------------------------------------------------------------------
SMALL = {"spec": 1, "name": "small", "map": "Terrain1", "description": "",
         "player": {"faction": "Boscali", "aircraft": {"type": "CAS1", "at": {"x": -20000, "z": 0}, "alt": 2000, "heading": 90, "speed": 150}},
         "airbases": [], "units": [{"kind": "vehicle", "id": "SAM Truck", "type": "Truck2-RSAM", "faction": "Primeva",
                                     "at": {"auto": "land", "near": {"x": -30000, "z": 25000}}, "heading": 90}],
         "events": [{"id": "Destroy the SAM truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "SAM destroyed"}, {"end": {"result": "Victory"}}]},
                    {"id": "Out of time", "when": {"seconds": 600}, "do": [{"end": {"result": "Defeat"}}]}]}


def small_brief(spec, mission):
    b = briefing.draft(spec, mission)
    b.update(callsign="HOG 1-1", tags=["Air-to-Ground", "Conventional"], success="The SAM truck destroyed in ten minutes.",
             failure="Ten minutes pass with the truck alive.",
             sitrep={"headline": "A SAM truck covers the valley.", "body": ["It must go before the convoy moves."], "note": "It is alone."},
             aircraft={"name": "A-19 Brawler", "why": "the strike aircraft you start in", "alt": ""},
             loadout=[{"weapon": "AGM-68", "use": "the truck"}], roe=[{"lead": "Stand off.", "text": "Fire from 10 km."}])
    for p in b["phases"].values():
        p.update(story="The truck waits.", how="One missile.")
    return b


def test_small_mission_is_basic_and_renders():
    mission = compile_spec(copy.deepcopy(SMALL))["mission"]
    b = small_brief(SMALL, mission)
    assert briefing.problems(SMALL, mission, b) == []
    data = briefing.view(SMALL, mission, b)
    assert data["variant"] == "basic" and data["start"]["label"] == "Air start" and data["start"]["airstart"]
    briefing.render(data)


def test_identifiers_are_not_checked_as_words():
    mission = compile_spec(copy.deepcopy(SMALL))["mission"]
    b = small_brief(SMALL, mission)
    b["mission"] = "victory_run"
    b["fills"] = [{"key": "win", "label": "Tank seen at"}]
    assert briefing.problems(SMALL, mission, b) == []


def test_no_time_limit_still_renders():
    spec = copy.deepcopy(SMALL)
    spec["events"] = spec["events"][:1]
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    assert briefing.problems(spec, mission, b) == []
    assert any("no time limit" in w for w in briefing.warnings(spec, mission, b))
    data = briefing.view(spec, mission, b)
    assert data["limit"]["has"] is False and data["limit"]["kind"] == "" and data["timebar"]["ticks"][-1]["cls"] == "last"
    assert "NO TIME LIMIT" in briefing.render(data)


def test_air_start_fixes_the_aircraft():
    mission = compile_spec(copy.deepcopy(SMALL))["mission"]
    b = small_brief(SMALL, mission)
    b["aircraft"]["name"] = "FS-20 Vortex"
    b["loadout"] = [{"weapon": "ARAD-116", "use": "x"}]
    assert any("flies the A-19 Brawler" in p for p in briefing.problems(SMALL, mission, b))


def test_a_later_wave_is_never_given_away():
    spec = copy.deepcopy(SMALL)
    for name in ("Tank", "Wave SAM"):   # absent until the event spawns them
        spec["units"].append({"kind": "vehicle", "id": name, "type": "MBT1" if name == "Tank" else "RadarSAM1", "faction": "Primeva",
                              "at": {"auto": "land", "near": {"x": -28000, "z": 22000}}})
    spec["events"] += [{"id": "Opening", "when": {"seconds": 3}, "do": [{"message": "Hog 1, cleared in."}]},
                       {"id": "Armour arrives", "when": {"seconds": 240}, "do": [{"spawn": ["Tank", "Wave SAM"]}, {"message": "Armour on the road"}]},
                       {"id": "Stop the armour", "when": {"destroyed": ["Tank"]}, "do": [{"message": "Armour stopped"}]}]
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    b["phases"]["Stop the armour"].update(title="Stop the armour")
    for variant in briefing.VARIANTS:
        data = briefing.view(spec, mission, b, variant)
        page = briefing.render(data)
        assert "Hog 1, cleared in." in page
        for secret in ("rmour", "Spearhead", "Boltstrike", "04:00", "RAM-45", "SAM destroyed"):
            assert secret not in page, (variant, secret)


def test_a_required_target_that_arrives_later_is_listed_without_time_or_place():
    with open(os.path.join(ROOT, "eval", "fixtures", "cap_waves.spec.json"), encoding="utf-8") as fh:
        spec = json.load(fh)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = briefing.draft(spec, mission)
    b["loadout"] = [dict(x, use="x") for x in b["loadout"]]
    rows = briefing.view(spec, mission, b)["rows"]
    assert [(r["defended"], bool(r["near"])) for r in rows] == [("\u2014", True), ("arrives later", False), ("arrives later", False)]


# ---- the command line --------------------------------------------------------------------------------------------------------------------
def test_cli_draft_render_and_install(cli, tmp_path):
    name = "brief_cli"
    spec = dict(copy.deepcopy(SMALL), name=name)
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    assert cli("missionEngine", "build", name, "--spec", str(sp)).returncode == 0
    r = cli("missionEngine", "brief", name, "--draft")
    assert r.returncode == 0, r.stdout + r.stderr
    assert cli("missionEngine", "brief", name, "--draft").returncode != 0          # never overwritten without --force
    r = cli("missionEngine", "brief", name, "--no-check")
    assert r.returncode == 1 and "CANNOT RENDER" in r.stdout and "<WRITE" in r.stdout
    work = os.path.join(os.environ["NO_WORK"], name)
    with open(os.path.join(work, name + ".json"), encoding="utf-8") as f:
        mission = json.load(f)
    with open(os.path.join(work, "brief.json"), "w", encoding="utf-8") as f:
        json.dump(small_brief(spec, mission), f)
    r = cli("missionEngine", "brief", name, "--no-check")
    assert r.returncode == 0 and "briefing: basic" in r.stdout, r.stdout + r.stderr
    assert os.path.isfile(os.path.join(work, "briefing.html"))
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0, r.stdout + r.stderr
    assert os.path.isfile(os.path.join(os.environ["NO_OUT"], name, "briefing.html"))


def test_fit_check_without_a_browser(monkeypatch, tmp_path):
    monkeypatch.setenv("NO_BROWSER", str(tmp_path / "no-such-browser.exe"))
    page = tmp_path / "p.html"
    page.write_text("<html></html>", encoding="utf-8")
    assert briefing.check_fit(str(page))[0] == "not checked"


@pytest.mark.skipif(not briefing.find_browser(), reason="no Chrome or Edge to load the page in")
def test_example_fits_one_sheet_in_a_browser(island, tmp_path):
    for variant in briefing.VARIANTS:
        page = tmp_path / f"{variant}.html"
        page.write_text(briefing.render(briefing.view(*island, variant)), encoding="utf-8")
        assert briefing.check_fit(str(page)) == ("ok", "one sheet, nothing clipped"), variant


# ---- review fixes: success timers, labels, sites, banned forms, section comments ----------------------------------------------------------
HOLD = copy.deepcopy(SMALL)
HOLD["events"] = [{"id": "Destroy the SAM truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "SAM destroyed"}]},
                  {"id": "Relief arrives", "when": {"seconds": 300}, "do": [{"message": "Relief has arrived."}, {"end": {"result": "Victory"}}]}]


def _variant(spec):
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    return briefing.pick_variant(briefing.Facts(spec, mission))[0]


def test_later_waves_do_not_change_the_variant():
    spec = copy.deepcopy(SMALL)
    spec["units"].append({"kind": "vehicle", "id": "Tank", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -28000, "z": 22000}}})
    spec["events"].append({"id": "Counterattack", "after": spec["events"][0]["id"], "when": {"seconds": 90}, "do": [{"spawn": ["Tank"]}, {"message": "Armour inbound"}]})
    assert _variant(spec) == "basic"                           # the page does not show them, so it needs no more room


def test_a_hold_timer_alone_does_not_make_the_briefing_full():
    mission = compile_spec(copy.deepcopy(HOLD))["mission"]
    f = briefing.Facts(HOLD, mission)
    assert f.hold == 300
    assert briefing.pick_variant(f)[0] == "basic"   # one target and a hold: the hold is the clock, not a timed scripted event


def test_success_timer_is_a_hold_not_a_limit():
    mission = compile_spec(copy.deepcopy(HOLD))["mission"]
    data = briefing.view(HOLD, mission, small_brief(HOLD, mission))
    assert data["limit"]["kind"] == "hold" and data["limit"]["label"] == "HOLD" and data["limit"]["text"] == "05:00"
    cfg = json.loads(data["data_json"])
    assert cfg["kind"] == "hold" and cfg["limit"] == 300
    assert any("hold" in e["cls"] for e in data["timebar"]["events"])
    page = briefing.render(data)
    assert "HOLD 05:00" in page and "NO TIME LIMIT" not in page


@pytest.mark.parametrize("note, expected", [
    ("Intel: it is alone.", "starts with a label"),
    ("Hint - it is alone.", "starts with a label"),
    ("The winner is whoever shoots first.", "uses 'winner'"),
])
def test_note_labels_and_winner_are_refused(island, note, expected):
    spec, mission, brief = island
    probs = briefing.problems(spec, mission, changed(brief, ("sitrep", "note"), note))
    assert any(expected in p for p in probs), probs


def test_todo_is_matched_exactly(island):
    spec, mission, brief = island
    assert briefing.problems(spec, mission, changed(brief, ("sitrep", "note"), "Todo: fire first.")) == []
    assert any("still" in p for p in briefing.problems(spec, mission, changed(brief, ("sitrep", "note"), "TODO: write")))


def test_sites_name_the_map_and_must_exist(island):
    spec, mission, brief = island
    assert "SITE A" in briefing.view(spec, mission, brief)["map_svg"]
    probs = briefing.problems(spec, mission, changed(brief, ("sites",), [{"label": "X", "at": "Nobody"}]))
    assert any("sites[0].at" in p for p in probs), probs


def test_unit_names_are_shortened_for_guards():
    assert briefing.short_name("RadarSAM1") == "Boltstrike"
    assert briefing.short_name("SAMTrailer1") == "StratoLance R9"
    assert briefing.short_name("Linebreaker_IFV") == "Linebreaker IFV"


def test_a_long_call_shows_its_first_sentence_and_keeps_the_whole_text():
    text = "Trident flight, strike tasking: the air defence lies 40 km east. Priority one is the radar trucks, then the launchers, then the rest."
    c = briefing._call(text)
    assert c["text"] == text and c["short"] == "Trident flight, strike tasking: the air defence lies 40 km east.…"
    assert briefing._call("Both radar trucks destroyed.")["short"] == "Both radar trucks destroyed."


def test_instant_success_reads_naturally():
    spec = copy.deepcopy(SMALL)
    spec["events"][0]["do"][1] = {"end": {"result": "Victory"}}
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert data["success_when"] == "on the kill" and data["success_ends"] == "The mission ends at once."


def test_title_keeps_apostrophes():
    mission = compile_spec(copy.deepcopy(SMALL))["mission"]
    b = small_brief(SMALL, mission)
    b["operation"] = "KING'S GAMBIT"
    assert briefing.view(SMALL, mission, b)["title"] == "King's Gambit Briefing"


def test_section_tags_can_be_comments():
    assert briefing.fill(briefing.prepare("<!--#xs-->[{{n}}]<!--/xs--><!--^no-->!<!--/no-->"), {"xs": [{"n": 1}, {"n": 2}], "no": []}) == "[1][2]!"


@pytest.mark.parametrize("variant", briefing.VARIANTS)
def test_skeleton_shows_one_sample_of_each_loop(variant):
    raw = re.sub(r"<!--.*?-->", "", briefing.template_text(variant), flags=re.S)
    shown = re.sub(r"<(style|script).*?</\1>", "", raw, flags=re.S)
    shown = re.sub(r"<[^>]*>", "", shown)   # visible text only: a condition inside a tag, such as class="sheet{{#dense}} dense{{/dense}}", is not shown
    assert "{{#" not in shown and "{{/" not in shown and "{{^" not in shown   # control tags are invisible comments; placeholders stay readable


def test_a_busy_mission_is_dense_and_the_small_variant_is_warned():
    spec = copy.deepcopy(SMALL)
    spec["units"] = [{"kind": "vehicle", "id": f"T{i}", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -30000 + 300 * i, "z": 25000}}}
                     for i in range(13)]
    spec["events"][0]["when"] = {"destroyed": [f"T{i}" for i in range(13)]}
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    data = briefing.view(spec, mission, b, "full")
    assert data["dense"] is True and data["n_required"] == 13
    assert any("busy" in w for w in briefing.warnings(spec, mission, b, "basic"))


# ---- the page's own script, in a real browser --------------------------------------------------------------------------------------------------
PROBE = r"""<script>
(function () {
  var out = {};
  function q(s) { return document.querySelector(s); }
  function qa(s) { return Array.prototype.slice.call(document.querySelectorAll(s)); }
  var cfg = JSON.parse(q('#brief-data').textContent);
  out.clock = q('[data-clock-t]').textContent;
  var req = cfg.phases.filter(function (p) { return p.required; });
  req[0].rows.forEach(function (k) { var cb = q('input[data-target="' + k + '"]'); cb.checked = true; cb.dispatchEvent(new Event('change')); });
  out.stamp = q('[data-stamp="' + req[0].rows[0] + '"]').textContent;
  out.phase_done = qa('[data-phase-box="' + req[0].id + '"]').every(function (e) { return e.classList.contains('done'); });
  out.phase_stamp = qa('[data-phase-stamp="' + req[0].id + '"]').map(function (e) { return e.textContent; })[0];
  out.marks = qa('[data-timebar] .tb-mark').length;
  out.success_early = qa('[data-success-stamp]').map(function (e) { return e.textContent; }).join('');
  req.forEach(function (p) { p.rows.forEach(function (k) { var cb = q('input[data-target="' + k + '"]'); if (!cb.checked) { cb.checked = true; cb.dispatchEvent(new Event('change')); } }); });
  out.success = qa('[data-success-stamp]').map(function (e) { return e.textContent; }).join('');
  var k0 = req[0].rows[0], cb0 = q('input[data-target="' + k0 + '"]'); cb0.checked = false; cb0.dispatchEvent(new Event('change'));
  out.untick_stamp = q('[data-stamp="' + k0 + '"]').textContent;
  out.saved = Object.keys(JSON.parse(localStorage.getItem(cfg.key)).kills).length;
  var card = q('.card') || q('.clock');
  out.screen_bg = getComputedStyle(document.body).backgroundColor;
  document.documentElement.classList.add('print-mode');
  out.print_bg = getComputedStyle(document.body).backgroundColor;
  out.print_card = getComputedStyle(card).backgroundColor;
  out.print_text = getComputedStyle(document.body).color;
  out.print_clock_hidden = getComputedStyle(q('.clock .t')).display;
  document.documentElement.classList.remove('print-mode');
  out.btn_outside_sheet = !q('#print-btn').closest('#sheet');
  out.fit = document.documentElement.getAttribute('data-fit');
  var pre = document.createElement('pre'); pre.id = 'probe-out'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
})();
</script>"""


@pytest.mark.skipif(not briefing.find_browser(), reason="no Chrome or Edge to load the page in")
@pytest.mark.parametrize("variant", briefing.VARIANTS)
def test_page_behaviour_in_a_browser(island, tmp_path, variant):
    import subprocess
    page = briefing.render(briefing.view(*island, variant))
    key = json.loads(re.search(r'<script id="brief-data" type="application/json">(.*?)</script>', page, re.S).group(1))["key"]
    seed = ("<script>try{localStorage.clear();localStorage.setItem(" + json.dumps(key) +
            ",JSON.stringify({clock:{acc:754,since:null},kills:{},fills:{}}));}catch(e){}</script>")
    f = tmp_path / "p.html"
    f.write_text(page.replace("<head>", "<head>" + seed, 1).replace("</body>", PROBE + "</body>"), encoding="utf-8")
    dom = subprocess.run([briefing.find_browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'u'}", "--window-size=1200,1700",
                          "--virtual-time-budget=3000", "--dump-dom", f.resolve().as_uri()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
    m = re.search(r'<pre id="probe-out">(.*?)</pre>', dom, re.S)
    assert m, dom[-500:]
    out = json.loads(re.sub(r"&(quot|amp|lt|gt);", lambda x: {"quot": '"', "amp": "&", "lt": "<", "gt": ">"}[x.group(1)], m.group(1)))
    assert out["clock"] == "T+12:34"                                    # the saved clock is restored
    assert out["stamp"] == "T+12:34" and out["phase_done"] and out["phase_stamp"] == "done T+12:34"
    assert out["marks"] == 1 and out["success_early"] == ""
    assert out["success"] == "MISSION SUCCESS T+12:34"
    assert out["untick_stamp"] == "" and out["saved"] == 4             # an untick clears its stamp and the saved mark
    assert out["screen_bg"] == "rgb(26, 27, 38)" and out["print_bg"] == "rgb(255, 255, 255)"
    assert out["print_card"] == "rgb(238, 240, 245)" and out["print_text"] == "rgb(0, 0, 0)" and out["print_clock_hidden"] == "none"
    assert out["btn_outside_sheet"] and out["fit"] == "ok"


# ---- install: the briefing goes only where the mission just went --------------------------------------------------------------------------
MAP_PROBE = r"""<script>
(function () {
  var out = {}, box = document.getElementById('mapbox'), pane = box.querySelector('.mb-view');
  function state() { return { scale: +/scale\(([\d.]+)/.exec(box.querySelector('.mb-world').getAttribute('transform'))[1],
                              font: box.querySelector('.m-tgt-t').getAttribute('font-size'), numbers: box.querySelectorAll('.m-tgt-t').length }; }
  function key(k) { document.dispatchEvent(new KeyboardEvent('keydown', { key: k })); }
  out.before = box.hidden;
  document.querySelector('.map-btns button').click();
  out.open = !box.hidden && document.getElementById('sheet').inert; out.whole = state();
  var r = pane.getBoundingClientRect();
  pane.dispatchEvent(new WheelEvent('wheel', { deltaY: -240, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, cancelable: true }));
  setTimeout(function () {
    out.near = state(); key('0'); out.reset = state();
    var printed = 0; window.print = function () { printed++; };
    key('Escape'); out.closed = box.hidden && !document.getElementById('sheet').inert;
    document.querySelectorAll('.map-btns button')[1].click();
    out.paper = printed === 1 && document.documentElement.classList.contains('print-map') && box.querySelectorAll('.mb-key div').length;
    window.dispatchEvent(new Event('afterprint')); out.restored = box.hidden && !document.documentElement.classList.contains('print-map');
    var pre = document.createElement('pre'); pre.id = 'probe-out'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
  }, 200);
})();
</script>"""


@pytest.mark.skipif(not briefing.find_browser(), reason="no Chrome or Edge to load the page in")
def test_the_map_opens_zooms_and_prints_alone(island, tmp_path):
    import subprocess
    page = briefing.render(briefing.view(*island, "standard"))
    f, pdf = tmp_path / "p.html", tmp_path / "map.pdf"
    run = [briefing.find_browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'u'}", "--window-size=1200,900", "--virtual-time-budget=3000"]
    f.write_text(page.replace("</body>", MAP_PROBE + "</body>"), encoding="utf-8")
    dom = subprocess.run(run + ["--dump-dom", f.resolve().as_uri()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
    m = re.search(r'<pre id="probe-out">(.*?)</pre>', dom, re.S)
    assert m, dom[-500:]
    out = json.loads(m.group(1).replace("&quot;", '"'))
    assert out["before"] and out["open"] and out["closed"] and out["paper"] and out["restored"], out
    assert out["near"]["scale"] > 1.5 * out["whole"]["scale"] and out["near"]["font"] == out["whole"]["font"], out   # the ground grows, the names do not
    assert out["reset"] == out["whole"] and out["whole"]["numbers"], out
    f.write_text(page.replace("</body>", "<script>document.querySelector('.map-btns button').click();</script></body>"), encoding="utf-8")
    subprocess.run(run + ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", f.resolve().as_uri()], capture_output=True, timeout=90)
    data = pdf.read_bytes()
    w, h = map(float, re.search(rb"/MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)", data).groups())
    assert len(re.findall(rb"/Type\s*/Page[^s]", data)) == 1 and w > h   # the map alone, on one landscape page


def test_the_large_map_carries_every_listed_target(island):
    v = briefing.view(*island)
    data = json.loads(v["map_json"])
    keys = {p["key"] for p in data["pins"] if p["key"]}
    assert keys and keys <= {r["key"] for r in v["rows"] + v["extras"]} and all(0 <= p["x"] <= data["w"] and 0 <= p["y"] <= data["h"] for p in data["pins"] if p["key"])
    assert "data:image/png;base64," in v["map_world"] and "http" not in v["map_world"]   # one file, works offline


def test_install_copies_the_briefing_only_into_its_own_folder(cli, tmp_path):
    import shutil
    name = "brief_guard"
    spec = dict(copy.deepcopy(SMALL), name=name)
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(spec), encoding="utf-8")
    assert cli("missionEngine", "build", name, "--spec", str(sp)).returncode == 0
    assert cli("missionEngine", "brief", name, "--draft").returncode == 0
    work = os.path.join(os.environ["NO_WORK"], name)
    with open(os.path.join(work, name + ".json"), encoding="utf-8") as f:
        mission = json.load(f)
    with open(os.path.join(work, "brief.json"), "w", encoding="utf-8") as f:
        json.dump(small_brief(spec, mission), f)
    assert cli("missionEngine", "brief", name, "--no-check").returncode == 0
    foreign = os.path.join(os.environ["NO_OUT"], name)       # a folder this tool did not make: install refuses it, so the briefing must not go in
    os.makedirs(foreign, exist_ok=True)
    with open(os.path.join(foreign, "mine.json"), "w") as f:
        f.write("{}")
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 1 and not os.path.exists(os.path.join(foreign, "briefing.html")), r.stdout + r.stderr
    shutil.rmtree(foreign)
    page = os.path.join(work, "briefing.html")                 # a briefing older than the build is not copied either
    old = os.path.getmtime(os.path.join(work, name + ".json")) - 100
    os.utime(page, (old, old))
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0 and "older than the build" in r.stdout
    assert not os.path.exists(os.path.join(os.environ["NO_OUT"], name, "briefing.html"))
    assert cli("missionEngine", "brief", name, "--no-check").returncode == 0   # rendered again: copied
    with open(os.path.join(work, "briefing.fit.json"), "w", encoding="utf-8") as f:   # a page that failed its fit check is not shipped
        json.dump({"status": "overflow", "detail": "2 px over"}, f)
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0 and "does not fit one sheet" in r.stdout and not os.path.exists(os.path.join(os.environ["NO_OUT"], name, "briefing.html"))
    os.remove(os.path.join(work, "briefing.fit.json"))
    new = os.path.getmtime(page) + 100                         # the brief edited after the page was rendered: not shipped
    os.utime(os.path.join(work, "brief.json"), (new, new))
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0 and "brief.json changed" in r.stdout
    os.utime(os.path.join(work, "brief.json"), (new - 200, new - 200))
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0 and "briefing copied" in r.stdout


def test_a_jet_is_warned_off_an_annex_carrier(island):
    spec, mission, brief = island
    assert not any("rotary-wing" in w for w in briefing.warnings(spec, mission, brief))
    jet = changed(brief, ("aircraft", "name"), "A-19 Brawler")
    assert any("rotary-wing and V/STOL" in w for w in briefing.warnings(spec, mission, jet))


# ---- the variant follows how specialised the tasks are, not the failure conditions alone ----------------------------------------------------------
def _with(spec, **over):
    out = copy.deepcopy(spec)
    for k, v in over.items():
        out[k] = v
    return out


def _protect(spec):
    out = copy.deepcopy(spec)
    out["units"].append({"kind": "vehicle", "id": "Convoy Truck", "type": "Truck2-T", "faction": "Boscali", "at": {"auto": "land", "near": {"x": -20000, "z": 5000}}})
    out["events"].append({"id": "Convoy lost", "when": {"destroyed": ["Convoy Truck"]}, "do": [{"message": "Convoy lost"}, {"end": {"result": "Defeat"}}]})
    return out


def test_a_clock_and_one_protected_asset_is_standard_not_full():
    spec = _protect(SMALL)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    f = briefing.Facts(spec, mission)
    assert [k["kind"] for k in f.failure_kinds()] == ["asset", "clock"] or {k["kind"] for k in f.failure_kinds()} == {"asset", "clock"}
    v, why = briefing.pick_variant(f)
    assert v == "standard" and "way to fail" in why


def _deadline(spec):
    """The SAM truck must fall within 300 s of the start, on top of the 600 s clock: a deadline on one task."""
    out = copy.deepcopy(spec)
    out["events"][0]["do"].insert(0, {"stop": ["Truck deadline"]})
    out["events"].insert(1, {"id": "Truck deadline", "when": {"seconds": 300}, "do": [{"end": {"result": "Defeat"}}]})
    return out


def test_a_deadline_on_one_task_is_its_own_way_to_fail():
    spec = _deadline(SMALL)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    f = briefing.Facts(spec, mission)
    assert f.task_deadline(f.phases[0]) is not None
    assert "task" in {k["kind"] for k in f.failure_kinds()}
    assert "it has its own deadline" in f.specialised(f.phases[0])
    assert briefing.pick_variant(f)[0] == "standard"


def test_one_task_with_two_unusual_instructions_makes_it_full():
    spec = _deadline(SMALL)
    spec["events"][0]["dormant"] = True
    spec["events"].append({"id": "Begin", "when": {"seconds": 5}, "do": [{"start": ["Destroy the SAM truck"]}]})
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    f = briefing.Facts(spec, mission)
    assert len(f.specialised(f.phases[0])) >= 2
    assert briefing.pick_variant(f)[0] == "full"


def test_getting_home_in_time_is_a_way_to_fail():
    ab = briefing.catalog()["airbases"]["Maris Airport"]["stats"]["center"]
    spec = copy.deepcopy(SMALL)
    spec["airbases"] = [{"name": "Maris Airport", "owner": "Boscali"}]
    spec["events"][0] = {"id": "Destroy the SAM truck", "when": {"destroyed": ["SAM Truck"]}, "do": [{"message": "SAM destroyed"}]}
    spec["events"].insert(1, {"id": "Back at base", "when": {"reached": [{"x": ab["x"], "z": ab["z"], "alt": 500, "range": 1500}]},
                              "do": [{"message": "Welcome home"}, {"end": {"result": "Victory"}}]})
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    f = briefing.Facts(spec, mission)
    assert f.returns_to_base()
    assert any(k["kind"] == "return" for k in f.failure_kinds())
    assert briefing.pick_variant(f)[0] in ("standard", "full")
    b = small_brief(spec, mission)
    b["phases"]["Back at base"] = {"title": "Return", "story": "Fly home.", "how": "Low and fast."}
    data = briefing.view(spec, mission, b)
    assert any("back at base" in x["text"] for x in data["limfacs"])


def test_a_forced_smaller_variant_breaks_a_specialised_task_into_steps():
    spec = _deadline(SMALL)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    b["variant"] = "basic"
    need = briefing.problems(spec, mission, b)
    assert any("steps" in p and "sub-tasks" in p for p in need)
    assert any("calls for standard" in w for w in briefing.warnings(spec, mission, b))
    b["phases"]["Destroy the SAM truck"]["steps"] = ["Find the truck", "Strike it"]
    assert briefing.problems(spec, mission, b) == []
    data = briefing.view(spec, mission, b)
    assert data["variant"] == "basic"
    assert [r["label"] for r in data["rows"]] == ["Find the truck", "Strike it"]
    assert data["phases"][0]["need"] == 2                        # the task is done when every sub-task is, inside the same time
    briefing.render(data)


def test_auto_never_asks_for_steps():
    spec = _deadline(SMALL)
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    b = small_brief(spec, mission)
    assert briefing.problems(spec, mission, b) == []


def test_a_pacing_mark_later_than_the_limit_is_refused():
    mission = compile_spec(copy.deepcopy(SMALL))["mission"]
    b = small_brief(SMALL, mission)
    b["phases"]["Destroy the SAM truck"]["pace"] = "~15:00"      # the limit is 10:00
    assert any("later than the limit" in p for p in briefing.problems(SMALL, mission, b))
    b["phases"]["Destroy the SAM truck"]["pace"] = "~05:00"
    assert briefing.problems(SMALL, mission, b) == []


def test_build_and_install_remind_the_agent_to_write_the_briefing(cli, tmp_path):
    name = "brief_nudge"
    sp = tmp_path / "spec.json"
    sp.write_text(json.dumps(dict(copy.deepcopy(SMALL), name=name)), encoding="utf-8")
    r = cli("missionEngine", "build", name, "--spec", str(sp))
    assert r.returncode == 0 and "REMINDER: the player's briefing has not been written" in r.stdout and "quick or simple" in r.stdout
    r = cli("missionEngine", "install", name, "--to", "local", "--logs", "none")
    assert r.returncode == 0 and "REMINDER" in r.stdout


def test_the_page_zooms_to_fill_the_window_but_never_in_print():
    js = open(os.path.join(briefing.TEMPLATES, "partials", "shared.js"), encoding="utf-8").read()
    css = open(os.path.join(briefing.TEMPLATES, "partials", "shared.css"), encoding="utf-8").read()
    assert "window.innerHeight" in js and "Math.min(" in js          # both the width and the height limit the zoom, up as well as down
    assert "zoom:1 !important" in css                                 # a printed page is never zoomed, whatever the script left on the sheet


# ---- what the page says matches the mission ----------------------------------------------------------------------------------------------------
def _facts(spec):
    mission = compile_spec(copy.deepcopy(spec))["mission"]
    return mission, briefing.Facts(spec, mission)


def test_every_write_placeholder_is_refused():
    for text in ("<WRITE callsign>", "<WRITE: the situation>", "TODO", "TODO: write"):
        assert briefing.TODO_RE.match(text), text


def test_an_asset_to_protect_is_never_a_target():
    spec = _protect(SMALL)
    mission, f = _facts(spec)
    assert "Convoy lost" not in [e["id"] for e in f.phases] and f.protected() == ["Convoy Truck"]
    b = small_brief(spec, mission)
    b["phases"]["Convoy lost"] = {"title": "Convoy"}                 # an older brief still renders, with a warning
    b["targets"]["Convoy Truck"] = {"label": "Supply truck", "note": ""}
    assert briefing.problems(spec, mission, b) == []
    assert any("Convoy lost" in w for w in briefing.warnings(spec, mission, b))
    data = briefing.view(spec, mission, b)
    assert "Convoy Truck" not in [r["unit"] for r in data["rows"]] and "PROTECT" in data["map_svg"]
    assert {"lead": "PROTECT", "text": "Supply truck destroyed: Mission Failure"} in data["limfacs"]


def test_the_limit_is_the_earliest_clock_a_chain_of_timers_included():
    spec = copy.deepcopy(SMALL)
    spec["events"] += [{"id": "Column sets out", "hidden": True, "when": {"seconds": 120}, "do": [{"message": "Column moving"}]},
                       {"id": "Column arrives", "hidden": True, "after": "Column sets out", "when": {"seconds": 300}, "do": [{"end": {"result": "Defeat"}}]}]
    mission, f = _facts(spec)
    assert f.limit == 420
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert data["limit"]["text"] == "07:00" and not any("Out of time" in x["text"] for x in data["limfacs"])


def test_every_armed_enemy_there_from_the_start_is_listed():
    spec = copy.deepcopy(SMALL)
    for i in range(8):
        spec["units"].append({"kind": "vehicle", "id": f"Tank {i}", "type": "MBT1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -28000 + 400 * i, "z": 22000}}})
    spec["events"].append({"id": "Armour arrives", "when": {"seconds": 240}, "do": [{"spawn": ["Tank 6", "Tank 7"]}, {"message": "Armour"}]})
    mission, _f = _facts(spec)
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert [x["label"] for x in data["extras"]] == ["6x Spearhead MBT"]


def test_a_mixed_group_lists_each_armed_type_in_it():   # its air defence is not taken for another tank, and an armed cluster is not left out
    spec = copy.deepcopy(SMALL)
    spec["units"] += [{"kind": "convoy", "id": "Column", "types": ["MBT1", "MBT1", "Linebreaker_SAM"], "faction": "Primeva", "for": {"MBT1": "tanks", "Linebreaker_SAM": "cover"},
                       "route": [{"auto": "land", "near": {"x": -28000, "z": 22000}}, {"auto": "land", "near": {"x": -27000, "z": 22000}}]},
                      {"kind": "cluster", "id": "Park", "types": ["RadarSAM1", "MBT1"], "count": 4, "faction": "Primeva", "radius": 60, "at": {"auto": "land", "near": {"x": -24000, "z": 25000}}}]
    spec["intent"] = {"request": "tanks with air defence", "plan": [
        {"id": "tanks", "side": "Primeva", "type": "MBT1", "where": "north", "why": "tanks"},
        {"id": "cover", "side": "Primeva", "type": "Linebreaker_SAM", "where": "north", "why": "with air defence"}]}
    mission, f = _facts(spec)
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert {x["label"] for x in data["extras"]} == {"2x Boltstrike", "Linebreaker SAM", "4x Spearhead MBT"}
    assert f.type_label("Column") == "2x Spearhead MBT + Linebreaker SAM"
    assert [f.plan_of(f"Column_{i}")["id"] for i in (1, 2, 3)] == ["tanks", "tanks", "cover"]


def test_positions_are_the_games_grid_references(island):
    import grid
    data = briefing.view(*island)
    for r in data["rows"]:
        x, z = grid.decode(r["near"], "Terrain_naval")
        assert abs(x - r["x"]) <= 500 and abs(z - r["z"]) <= 500


def test_a_capture_has_a_place_and_is_not_a_kill():
    with open(os.path.join(ROOT, "eval", "fixtures", "capture_airbase.spec.json"), encoding="utf-8") as fh:
        spec = json.load(fh)
    mission, _f = _facts(spec)
    b = small_brief(spec, mission)
    data = briefing.view(spec, mission, b)
    assert data["rows"][-1]["near"] and data["kills_only"] is False and data["success_when"] == "at once"
    page = briefing.render(data)
    assert "REQUIRED DONE" in page and "REQUIRED DOWN" not in page


def test_an_air_start_shows_what_is_on_board():
    mission, f = _facts(SMALL)
    on_board = f.carried()
    assert on_board and [x["weapon"] for x in briefing.draft(SMALL, mission)["loadout"]] == list(on_board)[:5]
    b = small_brief(SMALL, mission)
    missing = next(n for _k, (n, _c, _r) in briefing.aircraft_weapons("CAS1").items() if n not in on_board and len(n) <= 40)
    b["loadout"] = [{"weapon": missing, "use": "x"}]
    assert any("does not carry" in w for w in briefing.warnings(SMALL, mission, b))


def test_every_catalog_weapon_name_fits_the_brief():
    with open(briefing.SCHEMA, encoding="utf-8") as fh:
        room = json.load(fh)["properties"]["loadout"]["items"]["properties"]["weapon"]["maxLength"]
    assert max(len(n) for k in briefing.catalog()["aircraft"] for n, _c, _r in briefing.aircraft_weapons(k).values()) <= room


@pytest.mark.parametrize("name", ["Terrain1", "Terrain_naval", "Terrain_inland1"])
def test_the_ground_is_drawn_for_every_map(name):
    import briefmap
    png = briefmap.ground(name, -20000, 20000, 200, 200, 200)
    assert png.startswith(b"\x89PNG") and 1000 < len(png) < 60000


def test_many_types_of_enemy_get_the_variant_that_lists_them():
    spec = copy.deepcopy(SMALL)
    for i, typ in enumerate(("MBT1", "RadarSAM1", "SAMTrailer1", "SPAAG2", "Linebreaker_IFV")):
        spec["units"].append({"kind": "vehicle", "id": f"E{i}", "type": typ, "faction": "Primeva", "at": {"auto": "land", "near": {"x": -28000 + 500 * i, "z": 22000}}})
    assert _variant(spec) == "full"


def _with_struck_site():
    """SMALL with a depot 60 km from the truck that the script removes, and no other word of it."""
    spec = copy.deepcopy(SMALL)
    spec["units"].append({"kind": "building", "id": "Depot", "type": "factory_large", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 15000, "z": -15000}}})
    spec["events"].append({"id": "Depot strike", "when": {"seconds": 240}, "do": [{"remove": ["Depot"]}, {"message": "Depot is gone."}]})
    mission, _f = _facts(spec)
    return spec, mission, small_brief(spec, mission)


def test_a_named_site_that_is_no_target_is_on_the_map():   # control test: two of three struck sites were missing
    spec, mission, brief = _with_struck_site()
    assert any(w.startswith("sites:") and "Depot" in w for w in briefing.warnings(spec, mission, brief))
    assert "DEPOT" not in briefing.view(spec, mission, brief)["map_svg"]
    brief["sites"] = [{"label": "DEPOT", "at": "Depot"}]
    assert briefing.problems(spec, mission, brief) == []
    assert not any(w.startswith("sites:") for w in briefing.warnings(spec, mission, brief))
    assert "DEPOT" in briefing.view(spec, mission, brief)["map_svg"]


def test_the_ring_legend_names_only_rings_on_the_map():
    spec = copy.deepcopy(SMALL)
    spec["units"].append({"kind": "vehicle", "id": "Far SAM", "type": "Linebreaker_SAM", "faction": "Primeva", "at": {"auto": "land", "near": {"x": 25000, "z": -25000}}})
    mission, _f = _facts(spec)
    brief = small_brief(spec, mission)
    assert not any(x["weapon"] == "IRM-S2" for x in briefing.view(spec, mission, brief)["map_legend"])
    brief["sites"] = [{"label": "FAR", "at": "Far SAM"}]
    spec["units"][-1]["at"]["near"] = {"x": -27000, "z": 22000}
    mission, _f = _facts(spec)
    assert any(x["weapon"] == "IRM-S2" for x in briefing.view(spec, mission, brief)["map_legend"])


def test_a_launcher_without_radar_is_no_live_threat():
    spec = copy.deepcopy(SMALL)
    sam = {"kind": "vehicle", "id": "Long SAM", "type": "SAMTrailer1", "faction": "Primeva", "at": {"auto": "land", "near": {"x": -27000, "z": 22000}}}
    spec["units"].append(sam)
    mission, _f = _facts(spec)
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert "StratoLance R9" not in [x["weapon"] for x in data["map_legend"]]
    assert any(x["note"] == "no radar: should not fire" for x in data["extras"])
    spec["units"].append({"kind": "vehicle", "id": "Radar", "type": "HLT-R", "faction": "Primeva", "at": {"unit": "Long SAM", "range": 40, "bearing": 90}})
    mission, _f = _facts(spec)
    data = briefing.view(spec, mission, small_brief(spec, mission))
    assert "StratoLance R9" in [x["weapon"] for x in data["map_legend"]]
    assert not any("no radar" in x["note"] for x in data["extras"])


# ---- objectives: one colour each, planned times, the time bar -------------------------------------------------------------------------------------
def test_every_objective_has_its_own_colour_on_the_page_the_map_and_the_bar(island):
    v = briefing.view(*island, "full")
    data, colours = json.loads(v["data_json"]), {p["id"]: p["color"] for p in v["phases"]}
    assert len(set(colours.values())) == len(colours)
    row_colour = {r["key"]: r["color"] for r in v["rows"]}
    assert all(row_colour[k] == colours[p["id"]] for p in data["phases"] for k in p["rows"])
    assert all(p["color"] == row_colour[p["key"]] for p in json.loads(v["map_json"])["pins"] if p["key"].startswith("t"))
    assert {s["id"]: s["cls"] for s in v["timebar"]["segments"]} == {p["id"]: p["color"] for p in v["phases"] if p["required"]}   # optional ones are not on the bar


def test_required_objectives_get_planned_times_in_order(island):
    spec, mission, brief = island
    brief = copy.deepcopy(brief)
    for p in brief["phases"].values():
        p["pace"] = ""
    v = briefing.view(spec, mission, brief)
    due = [p["due_s"] for p in v["phases"] if p["required"]]
    assert all(due) and due == sorted(due) and due[-1] < 2700 and all(p["pace"].startswith("by ") for p in v["phases"] if p["required"])
    assert not any(p["due_s"] for p in v["phases"] if p["optional"])
    first = next(p for p in v["phases"] if p["required"])
    brief["phases"][first["event"]]["pace"] = "~05:00"      # a time the brief gives stays, and the next one still comes after it
    due = [p["due_s"] for p in briefing.view(spec, mission, brief)["phases"] if p["required"]]
    assert due[0] == 300 and due[1] > 300


def test_a_late_target_keeps_its_time_to_itself(island):
    import timeplan
    spec, mission, _ = island
    f = briefing.Facts(spec, mission)
    e = f.phases[1]
    f.arrivals[f.rows_of(e)[0]] = {"id": "x", "when": {"seconds": 900}}
    assert e["id"] not in timeplan.deadlines(f) and f.phases[0]["id"] in timeplan.deadlines(f)
    assert timeplan.estimate(f)["phases"][1]["done"] > 900      # but the estimate waits for it


def test_length_scales_with_the_work_and_reports_a_limit_that_does_not_fit(island):
    import timeplan
    spec, mission, _ = island
    long = timeplan.finding(spec, mission)
    small = SMALL
    m = compile_spec(copy.deepcopy(small))["mission"]
    assert timeplan.finding(small, m)["limit_s"] < long["limit_s"]
    tight = copy.deepcopy(spec)
    for e in tight["events"]:
        if (e.get("when") or {}).get("seconds") == 2700:
            e["when"]["seconds"] = 300
    assert "TOO SHORT" in timeplan.finding(tight, mission)["text"]


def test_too_much_work_is_said_and_never_called_a_fit(island, monkeypatch):
    import timeplan
    spec, mission, _ = island
    monkeypatch.setattr(timeplan, "TASK_SETUP_S", 9000.0)
    assert "TOO MUCH" in timeplan.finding(spec, mission)["text"]


def test_planned_times_do_not_tell_when_a_late_target_comes(island, monkeypatch):
    import timeplan
    spec, mission, _ = island
    f = briefing.Facts(spec, mission)
    seen = []
    for at in (300, 1500):
        f.arrivals[f.rows_of(f.phases[0])[0]] = {"id": "x", "when": {"seconds": at}}
        seen.append(timeplan.deadlines(f))
    assert seen[0] == seen[1] and seen[0]


def test_a_ring_goes_only_with_a_launcher_marked_destroyed(island):
    spec, mission, brief = island
    v = briefing.view(spec, mission, brief, "full")
    kills = {r["key"] for r in v["rows"] if r["kill"]} | {x["key"] for x in v["extras"]}
    keyed = {k for ring in re.findall(r'<circle class="m-ring[^>]*data-keys="([^"]*)"', v["map_svg"]) for k in ring.split()}
    assert keyed and keyed <= kills
    spot = copy.deepcopy(spec)
    e = next(e for e in spot["events"] if e["id"] == "Destroy the StratoLance launchers")
    e["when"] = {"spot": e["when"]["destroyed"]}
    v = briefing.view(spot, mission, brief, "full")
    spotted = {r["key"] for r in v["rows"] if not r["kill"]}
    assert spotted and not any(spotted & set(ring.split()) for ring in re.findall(r'<circle class="m-ring[^>]*data-keys="([^"]*)"', v["map_svg"]))


def test_objectives_planned_for_the_same_time_share_the_stretch(island):
    spec, mission, brief = island
    brief = copy.deepcopy(brief)
    for p in brief["phases"].values():
        p["pace"] = "~10:00"
    widths = [float(s["width"]) for s in briefing.view(spec, mission, brief)["timebar"]["segments"]]
    assert len(widths) == 2 and all(w > 5 for w in widths)


CLICK_PROBE = r"""<script>
(function () {
  var out = {}, cfg = JSON.parse(document.getElementById('brief-data').textContent), p = cfg.phases[0], k = p.rows[0];
  function q(s) { return document.querySelector(s); }
  function on(key) { return key in (JSON.parse(localStorage.getItem(cfg.key) || '{"kills":{}}').kills); }
  function marks(key) { return Array.prototype.filter.call(document.querySelectorAll('.map-svg [data-keys]'), function (e) { return e.getAttribute('data-keys') === key; }); }
  q('tr[data-row="' + k + '"] td:nth-child(5)').click();
  out.row = on(k); out.grey = marks(k).length > 0 && marks(k).every(function (e) { return e.classList.contains('gone'); });
  out.part = q('[data-seg="' + p.id + '"]').classList.contains('done');
  q('[data-phase-click="' + p.id + '"]').click();
  out.phase = p.rows.every(on); out.filled = q('[data-seg="' + p.id + '"]').classList.contains('done');
  out.now = parseFloat(q('.tb-now').style.left); out.want = 100 * 754 / cfg.scale;
  document.querySelector('.map-btns button').click();
  var side = document.querySelectorAll('.mb-side .mb-obj button:first-child');
  out.listed = side.length === cfg.phases.length && side[0].classList.contains('down');
  side[0].click(); out.undone = !p.rows.some(on) && !q('[data-seg="' + p.id + '"]').classList.contains('done') && !document.querySelector('.map-svg .gone');
  var pre = document.createElement('pre'); pre.id = 'probe-out'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
})();
</script>"""


@pytest.mark.skipif(not briefing.find_browser(), reason="no Chrome or Edge to load the page in")
def test_a_click_on_a_row_marks_it_everywhere(island, tmp_path):
    import subprocess
    page = briefing.render(briefing.view(*island, "full"))
    key = json.loads(re.search(r'<script id="brief-data" type="application/json">(.*?)</script>', page, re.S).group(1))["key"]
    seed = f"<script>localStorage.setItem({json.dumps(key)}, JSON.stringify({{clock:{{acc:754,since:null}},kills:{{}},fills:{{}}}}));</script>"
    f = tmp_path / "p.html"
    f.write_text(page.replace("<head>", "<head>" + seed, 1).replace("</body>", CLICK_PROBE + "</body>"), encoding="utf-8")
    dom = subprocess.run([briefing.find_browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'u'}", "--window-size=1200,1700",
                          "--virtual-time-budget=3000", "--dump-dom", f.resolve().as_uri()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
    m = re.search(r'<pre id="probe-out">(.*?)</pre>', dom, re.S)
    assert m, dom[-500:]
    out = json.loads(m.group(1).replace("&quot;", '"'))
    assert out["row"] and out["grey"] and not out["part"] and out["phase"] and out["filled"] and out["listed"] and out["undone"], out
    assert abs(out["now"] - out["want"]) < 0.1, out      # the time marker stays at the clock's time


# ---- marking from the game's recording ------------------------------------------------------------------------------------------------------
def test_the_page_knows_what_to_look_for_in_a_recording(island):
    d = json.loads(briefing.view(*island, "full")["data_json"])
    f = briefing.Facts(*island[:2])
    assert d["track"]["ours"] == briefing.RECORDING_COLOUR[f.faction]
    for p, e in zip(d["phases"], f.shown_phases()):
        for key, rid in zip(p["rows"], f.rows_of(e)):
            row = d["track"]["rows"][key]
            assert row["k"] == "gone" and [m[0] for m in row["m"]] == [f.type_of[m] for m in f.members(rid)]


def test_a_place_counts_only_once_its_task_has_started():
    ev = [{"id": "Out", "when": {"reached": [{"x": 1, "z": 2, "alt": 3}]}, "do": []},
          {"id": "Wait", "when": {"seconds": 30}, "after": "Out", "do": []},
          {"id": "Back", "when": {"reached": [{"x": 1, "z": 2, "alt": 3}]}, "after": "Wait", "do": []},
          {"id": "Talk", "when": {"dialogue": {}}, "do": []},
          {"id": "Home", "when": {"reached": [{"x": 1, "z": 2, "alt": 3}]}, "after": "Talk", "do": []}]
    f = briefing.Facts({"events": ev}, {})
    ids = {"Out": "p1", "Back": "p2", "Home": "p3"}
    assert briefing.gate(f, f.by_id["Out"], ids) == {"p": [], "t": 0}
    assert briefing.gate(f, f.by_id["Back"], ids) == {"p": ["p1"], "t": 30}
    assert briefing.gate(f, f.by_id["Home"], ids) is None   # a dialogue's click is not in the recording


REC_PROBE = r"""<script>
(function () {
  var pick = document.querySelector('#rec-box input'), files = new DataTransfer();
  files.items.add(new File([RECORDING], 'Tacview-1-x.acmi')); pick.files = files.files; pick.dispatchEvent(new Event('change'));
  setTimeout(function () {
    var cfg = JSON.parse(document.getElementById('brief-data').textContent), st = JSON.parse(localStorage.getItem(cfg.key)) || {}, pre = document.createElement('pre');
    pre.id = 'probe-out'; pre.textContent = JSON.stringify({ kills: st.kills, by: st.by, clock: st.clock && st.clock.acc, says: document.querySelector('#rec-box p').textContent,
      badges: Object.fromEntries([...document.querySelectorAll('tr[data-row]')].map(function (e) { var b = e.querySelector('.badge'); return [e.dataset.row, b ? b.textContent : '']; })),
      bars: Object.fromEntries([...document.querySelectorAll('tr[data-row] .prog')].map(function (e) { return [e.closest('tr').dataset.row, [e.style.width, e.lastChild.style.width]]; })) });
    document.body.appendChild(pre);
  }, 1500);
})();
</script>"""


def _recording(track, title, hits):
    """A made-up recording: every tracked unit in place from the start; hits: {row key: (seconds, the shooter's object id[, how many of its units])}, the unit gone with a missile beside it."""
    place = lambda x, z, h=100: f"T=0|0|{h}|0|0|0|{x}|{z}|0"
    out = ["\ufeffFileType=text/acmi/tacview", "FileVersion=2.2", "0,Author=Tester", f"0,Title={title}", "#500",
           f"A1,{place(90000, 90000)},Type=Air+FixedWing,Name=Fighter1,Color=Violet,Pilot=Tester", f"A2,{place(80000, 80000)},Type=Air+FixedWing,Name=CAS1,Color=Violet"]
    units, n = {}, 0x100
    for key, row in track["rows"].items():
        for typ, x, z, _ in row.get("m", []) if row["k"] == "gone" else []:
            n += 1
            units.setdefault(key, []).append((f"{n:X}", x, z))
            out.append(f"{n:X},{place(x, z)},Type=Ground+Vehicle,Name={typ},Color=Orange")
    for key, (t, by, *some) in sorted(hits.items(), key=lambda kv: kv[1][0]):
        x0 = 90000 if by == "A1" else 80000
        out += [f"#{500 + t - 5}", f"F{by},{place(x0, x0)},Type=Weapon+Missile,Name=AGM1,Color=Violet"]
        for uid, x, z in units[key][:some[0] if some else None]:
            out += [f"#{500 + t}", f"F{by},{place(x, z)}", f"-{uid}"]
        out.append(f"-F{by}")
    return "\n".join(out + ["#700", ""])


@pytest.mark.skipif(not briefing.find_browser(), reason="no Chrome or Edge to load the page in")
@pytest.mark.parametrize("title, found", [("x", True), ("another mission", False)])
def test_a_finished_recording_marks_the_page(island, tmp_path, title, found):
    data = briefing.view(*island, "full")
    track = json.loads(data["data_json"])["track"]
    keys = [k for k in track["rows"] if k.startswith("t")][:2]
    begun = next(k for k, row in track["rows"].items() if k not in keys and len(row.get("m", [])) > 1)   # one of its units gone, by friendly forces
    text = _recording(track if found else {"rows": {}}, title, {keys[0]: (60, "A1"), keys[1]: (90, "A2"), begun: (120, "A2", 1)} if found else {})
    page = briefing.render(data).replace("</body>", REC_PROBE.replace("RECORDING", json.dumps(text)) + "</body>")
    f = tmp_path / "p.html"
    f.write_text(page, encoding="utf-8")
    dom = subprocess.run([briefing.find_browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'u'}", "--window-size=1200,1700",
                          "--virtual-time-budget=5000", "--dump-dom", f.resolve().as_uri()], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90).stdout
    out = json.loads(html.unescape(re.search(r'<pre id="probe-out">(.*?)</pre>', dom, re.S).group(1)))
    if not found:
        assert not out.get("kills") and "not of this mission" in out["says"]
        return
    assert out["kills"] == {keys[0]: 60, keys[1]: 90} and out["clock"] == 200
    assert out["by"][keys[0]]["you"] == len(track["rows"][keys[0]]["m"]) and out["by"][keys[1]]["ai"] == len(track["rows"][keys[1]]["m"])
    assert out["badges"][keys[0]] == "YOU" and out["badges"][keys[1]] == "FRIENDLY" and not out["badges"][begun]
    (width, striped), = [out["bars"].pop(begun)]
    assert float(width[:-1]) == pytest.approx(100 / len(track["rows"][begun]["m"]), abs=0.1) and striped == "100%" and not out["bars"]
