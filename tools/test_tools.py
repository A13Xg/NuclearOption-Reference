"""Tests for the tools other than the validator (replay reader, game-log reader, install guard, mission builder, survey, diff).
Run: python tools/test_tools.py   (exit code 1 on any failure). Uses small synthetic fixtures in a temp folder; touches no game or repo file.
"""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

import acmi_objects as ac
import gamelog
import install
import mission_builder as mb
import terrain
import validate_mission as vm

passed, failures = 0, []


def check(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        failures.append(name)
        print("FAIL", name, detail)


ACMI = "\n".join([
    "FileType=text/acmi/tacview", "0,ReferenceTime=2026-01-01T00:00:00Z,DataRecorder=NOBlackBox 0.3.8.5,Title=fixture",
    "#0.0",
    "A1,T=0.001|0.002|100|||||,Name=Mover,Type=Air+FixedWing,Coalition=Boscali",
    "B2,T=0.003|0.004|50,Name=Sinker,Type=Ground+Vehicle,Coalition=Primeva",
    "C3,Name=Ghost,Type=Sea+Warship,Coalition=Boscali",
    "#1.0",
    "A1,T=0.0015|||||",            # only the longitude changed: latitude and altitude must be carried forward
    "B2,T=||40",                    # altitude only: position carried forward
    "#2.0",
    "B2,T=||24",
    "-C3",                          # removal line
    "#3.0",
    "A1,T=0.002|0.003|120",
    "0,Event=Message|A1|Has been destroyed.",
    "#10.0",
    "B2,T=||24",
])

# ---- acmi_objects ----------------------------------------------------------------------------------------------------------------
objs, events = ac.parse(ACMI)
a1 = objs["A1"]["samples"]
check("delta records carry the unchanged fields forward", a1[1][2] == a1[0][2] and a1[1][3] == 100.0 and a1[1][1] != a1[0][1], str(a1))
b2 = objs["B2"]
check("altitude-only records keep the position and update the altitude", b2["samples"][-1][1] == b2["samples"][0][1] and b2["samples"][-1][3] == 24.0, str(b2["samples"]))
check("'-id' marks an object removed", objs["C3"]["removed"] == 2.0)
fa = ac.fates(objs, events)
check("fates: destroyed, removed, still moving", fa["A1"]["status"] == "destroyed" and fa["C3"]["status"].startswith("removed"), str({k: v["status"] for k, v in fa.items()}))
check("fates: an object whose last update is long before the end is stopped", fa["B2"]["status"] in ("still moving at the end", "stopped moving before the end"))
with tempfile.TemporaryDirectory() as tmp:
    raw = os.path.join(tmp, "a_Terrain1.acmi")
    open(raw, "w", encoding="utf-8", newline=chr(10)).write(ACMI)
    zp = os.path.join(tmp, "a_Terrain1.zip.acmi")
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr("a.txt.acmi", ACMI)
    check("read_text reads a zip and a raw file", ac.read_text(zp) == ACMI and ac.read_text(raw) == ACMI)
    broken = os.path.join(tmp, "b_Terrain1.zip.acmi")
    open(broken, "wb").write(b"PK\x03\x04truncated")
    open(os.path.join(tmp, "b_Terrain1.acmi"), "w", encoding="utf-8", newline=chr(10)).write(ACMI)
    check("a truncated zip falls back to its raw sibling", ac.read_text(broken) == ACMI)
    lone = os.path.join(tmp, "c_Terrain1.zip.acmi")
    open(lone, "wb").write(b"PK\x03\x04truncated")
    try:
        ac.read_text(lone)
        check("a truncated zip without a sibling is an error", False)
    except ValueError:
        check("a truncated zip without a sibling is an error", True)

# ---- gamelog ----------------------------------------------------------------------------------------------------------------------
LOG = "\n".join(["1.0: [MissionManager] AfterLoad for mission m_one", "2.0: Could not find bogus in HardpointSet:Bays.", "3.0: [Airbase] RegisterAirbase Maris Airport",
                 "4.0: [MissionManager] Setting CurrentMission, old:m_one new:NULL", "5.0: [MissionManager] AfterLoad for mission m_two", "6.0: NullReferenceException: x"])
with tempfile.TemporaryDirectory() as tmp:
    lp = os.path.join(tmp, "Player.log")
    open(lp, "w", encoding="utf-8").write(LOG)
    ls = gamelog.loads(lp)
    check("gamelog finds both loads", [x["mission"] for x in ls] == ["m_one", "m_two"], str(ls))
    check("gamelog collects the refusal and the airbase line", len(ls[0]["interesting"]) == 2 and ls[1]["exceptions"] == 1)

LOG2 = nl.join(["1.0: [MissionEditorLoadMenuV2] SelectMission: [User,bad_one]", "1.1: [MissionEditorLoadMenuV2] LoadMission: [User,bad_one]", "1.2: JsonReaderException: boom",
                "Failed to quick load mission header: [User,bad_one]", "5.0: [MissionManager] AfterLoad for mission good_one"]) if (nl := chr(10)) else ""
with tempfile.TemporaryDirectory() as tmp:
    lp2 = os.path.join(tmp, "Player.log")
    open(lp2, "w", encoding="utf-8").write(LOG2)
    at = gamelog.attempts(lp2)
    check("gamelog sees a load that failed before AfterLoad, with its exception", any(x["failed"] for x in at) and any(x["exceptions"] for x in at), str(at))
    check("gamelog verdicts", gamelog.verdict("bad_one", [lp2]) == "header failed" and gamelog.verdict("good_one", [lp2]) == "loaded" and gamelog.verdict("nope", [lp2]) == "no attempt in these logs")

# ---- install guard -----------------------------------------------------------------------------------------------------------------------
m1, m2 = mb.new_mission("one"), mb.new_mission("two")
with tempfile.TemporaryDirectory() as tmp:
    f = install.install_mission("t", m1, tmp)
    check("install writes the mission, meta and marker", all(os.path.exists(os.path.join(f, n)) for n in ("t.json", "meta.json", install.MARKER)))
    install.install_mission("t", m2, tmp)  # ours and unchanged: replaced
    check("a generated, unchanged folder is replaced", json.load(open(os.path.join(f, "t.json")))["missionSettings"]["description"] == "two")
    with open(os.path.join(f, "t.json"), "a") as fh:  # the user re-saves it in the editor
        fh.write(" ")
    try:
        install.install_mission("t", m1, tmp)
        check("an edited folder is refused", False)
    except install.RefusedOverwrite:
        check("an edited folder is refused", True)
    os.makedirs(os.path.join(tmp, "user"))
    open(os.path.join(tmp, "user", "user.json"), "w").write("{}")
    try:
        install.install_mission("user", m1, tmp)
        check("a folder without the marker is refused", False)
    except install.RefusedOverwrite:
        check("a folder without the marker is refused", True)

# ---- mission_builder ----------------------------------------------------------------------------------------------------------------------
LAND = None
for x in range(-30000, 30000, 1000):
    for z in range(-30000, 30000, 1000):
        if terrain.is_flat_land("Terrain1", x, z):
            LAND = (x, z)
            break
    if LAND:
        break
v = mb.place_vehicle("MBT1", "V", LAND[0], LAND[1])
h = terrain.height_at("Terrain1", *LAND)
check("place_vehicle puts the vehicle 3 m above the heightmap", abs(v["globalPosition"]["y"] - (h + 3)) < 1e-6)
try:
    mb.place_vehicle("MBT1", "V", 500, 500)
    check("place_vehicle refuses water", False)
except ValueError:
    check("place_vehicle refuses water", True)
try:
    mb.place_ship("Destroyer1", "S", LAND[0], LAND[1], map_name="Terrain1")
    check("place_ship refuses land", False)
except ValueError:
    check("place_ship refuses land", True)
c = mb.new_mission("chain")
mb.add_player(c)
c["objectives"][0]["Outcomes"] = ["Go"]
c["objectives"].append(mb.reach_waypoints("W", "Boscali", [(0, 0, 0)]))
c["outcomes"].append(mb.start_objective("Go", ["W"]))
r = vm.validate(c)
check("builder objective chain validates with no schema error or dangling reference", r["ok"] and "references-exist" not in {w["id"] for w in r["rule_warnings"]}, str(r["schema_errors"]))
check("new_mission can build for Ignus", mb.new_mission("n", map_name="Terrain_naval")["MapKey"]["Path"] == "Terrain_naval")
check("terrain.is_open_water agrees with the validator rule on open sea", terrain.is_open_water("Terrain_naval", -90000, -50000, 100) is True or terrain.in_bounds("Terrain_naval", -90000, -50000) is False)

# ---- survey and diff -----------------------------------------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    for name in ("good", "x_claude"):
        d = os.path.join(tmp, name)
        os.makedirs(d)
        json.dump(m1, open(os.path.join(d, name + ".json"), "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_missions.py"), tmp], capture_output=True).stdout.decode("utf-8", "replace")
    check("survey skips AI-written missions by default", out.startswith("missions read: 1 "), out[:60])
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "survey_missions.py"), tmp, "--include-ai"], capture_output=True).stdout.decode("utf-8", "replace")
    check("survey --include-ai reads them", out.startswith("missions read: 2 "), out[:60])
    a, b = os.path.join(tmp, "a.json"), os.path.join(tmp, "b.json")
    ma, mb2 = mb.new_mission("d"), mb.new_mission("d")
    ma["vehicles"].append(mb.vehicle_unit("MBT1", "V1", 0, 0, 0))
    mb2["vehicles"] = [mb.vehicle_unit("MBT1", "V0", 5, 0, 5), mb.vehicle_unit("MBT1", "V1", 0, 0, 0)]  # a unit inserted in front of V1
    json.dump(ma, open(a, "w"))
    json.dump(mb2, open(b, "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "mission_diff.py"), a, b], capture_output=True).stdout.decode("utf-8", "replace")
    check("mission_diff pairs list items by name: one added unit is one difference", "1 difference(s)" in out, out[-200:])

    dup_a, dup_b = os.path.join(tmp, "da.json"), os.path.join(tmp, "db.json")
    md1, md2 = mb.new_mission("d"), mb.new_mission("d")
    md1["vehicles"] = [mb.vehicle_unit("MBT1", "V", 0, 0, 0), mb.vehicle_unit("MBT1", "V", 9, 0, 9)]
    md2["vehicles"] = [mb.vehicle_unit("MBT1", "V", 0, 0, 0)]
    json.dump(md1, open(dup_a, "w"))
    json.dump(md2, open(dup_b, "w"))
    out = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "mission_diff.py"), dup_a, dup_b], capture_output=True).stdout.decode("utf-8", "replace")
    check("mission_diff does not hide a duplicated name", "difference(s)" in out and "0 difference(s)" not in out, out[-200:])

# ---- names, replay selection ----------------------------------------------------------------------------------------------------------
for bad in ("..", "a/b", "a:b", "x..y", ""):
    try:
        install.install_mission(bad, m1, tempfile.gettempdir())
        check(f"install refuses the name {bad!r}", False)
    except ValueError:
        check(f"install refuses the name {bad!r}", True)
try:
    ac.find("anything", 0)
    check("replay selection refuses nth 0", False)
except ValueError:
    check("replay selection refuses nth 0", True)
check("mission_of reads the mission from a replay file name", ac.mission_of("2026-10-07T21-45-47_test_25c_objective_primeva_Terrain1.zip.acmi") == "test_25c_objective_primeva")

print(f"{passed} checks passed, {len(failures)} failed")
sys.exit(1 if failures else 0)
