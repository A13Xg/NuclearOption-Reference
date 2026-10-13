"""Write registries/aircraft-hardpoints.json and registries/weapon-mounts.json (all game mounts, flagged on_station) from candidates/, after checking that
the bulk loadout missions (test_16a, test_16b, test_17) carried every station option on the station it belongs to.
Usage: python tools/promote_loadout_registries.py          (check: says whether the two registry files match what the candidates give; exit 1 when they differ)
       python tools/promote_loadout_registries.py --write  (rewrite them)
"""
import argparse
import json
import os
import sys

import paths

_ap = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
_ap.add_argument("--write", action="store_true", help="rewrite the two registry files")
_args = _ap.parse_args()

ROOT = paths.REPO
load = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))

hp = load("candidates", "aircraft-hardpoints.json")["WeaponManager"]
mounts = {m["key"]: m for m in load("candidates", "weapon-mounts.json")["WeaponMount"]}
aircraft_names = {u["key"]: u["display_name"] for u in load("registries", "aircraft.json")["unit_types"]}

carried = set()
for n in ("test_16a_loadouts_all", "test_16b_loadouts_all", "test_17_loadouts_flagged"):
    for a in load("test_cases", n, n + ".json")["aircraft"]:
        for i, s in enumerate(a["savedLoadout"]["Selected"]):
            carried.add((a["type"], i, s["Key"]))

stations_out, used = [], set()
for key in sorted(hp):
    if key not in aircraft_names:
        sys.exit(f"aircraft {key} is not in registries/aircraft.json")
    stations = []
    for st in hp[key]:
        for o in st["options"]:
            if (key, st["index"], o) not in carried:
                sys.exit(f"never carried in a test: {key} station {st['index']} {o!r}")
            if o:
                if o not in mounts:
                    sys.exit(f"mount {o!r} is not in candidates/weapon-mounts.json")
                used.add(o)
        stations.append({"index": st["index"], "name": st["name"], "options": st["options"],
                         "excludes": sorted(st["precluding_hardpoint_sets"])})
    stations_out.append({"key": key, "stations": stations})

# the game logs this mount as "CBO-400 x2" (test_16b/test_17); the extracted mountName is "CBO-400"
NAME_FROM_LOG = {"bomb_cluster1_dual_internal": "CBO-400 x2"}
mounts_out = []
for k in sorted(mounts):
    m = mounts[k]
    mounts_out.append({"key": k, "display_name": NAME_FROM_LOG.get(k, m["display_name"]), "disabled": bool(m["disabled"]),
                       "requires_event_content": bool(m["is_event_content"]), "on_station": k in used})
# every mount key is a string in the game's asset files; the ones with on_station false are on no aircraft's station list
# (they are in the game data and some are used by Workshop missions), so a loadout can name them but no station offers them
outputs = {os.path.join(ROOT, "registries", "aircraft-hardpoints.json"): {"aircraft": stations_out},
           os.path.join(ROOT, "registries", "weapon-mounts.json"): {"mounts": mounts_out}}
write = _args.write
differs = []
for path, data in outputs.items():
    current = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None
    if current != data:
        differs.append(os.path.basename(path))
    if write:
        json.dump(data, open(path, "w", encoding="utf-8"), indent=1)
print(f"{len(stations_out)} aircraft, {sum(len(a['stations']) for a in stations_out)} stations, {len(mounts_out)} mounts "
      f"({sum(m['disabled'] for m in mounts_out)} disabled, {sum(m['requires_event_content'] for m in mounts_out)} event content, "
      f"{sum(not m['on_station'] for m in mounts_out)} on no station)")
print(("written" if write else "registry files differ from the candidates: " + ", ".join(differs) + " (run with --write)") if (write or differs) else "registry files match the candidates")
sys.exit(1 if differs and not write else 0)
