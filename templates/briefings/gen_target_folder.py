import json, math, html, os

HERE = os.path.dirname(os.path.abspath(__file__))
P = {p["name"]: p for p in json.load(open(os.path.join(HERE, "points.json"), encoding="utf-8"))}
X0, X1, Z0, Z1 = -8500, 5000, -3000, 3500
W, H = 660, 330


def px(x):
    return (x - X0) / (X1 - X0) * W


def py(z):
    return (Z1 - z) / (Z1 - Z0) * H


def d_km(a, b):
    return math.hypot(P[a]["x"] - P[b]["x"], P[a]["z"] - P[b]["z"]) / 1000


svg = [f'<svg viewBox="-40 -30 {W + 80} {H + 60}" role="img" aria-label="Plan of the target area, scaled to the mission coordinates">']
for km in range(-8, 6):
    x = px(km * 1000)
    svg.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{H}" class="g"/><text x="{x:.1f}" y="{H + 14}" class="ax" text-anchor="middle">{km}</text>')
for km in range(-3, 4):
    y = py(km * 1000)
    svg.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}" class="g"/><text x="-6" y="{y + 3:.1f}" class="ax" text-anchor="end">{km}</text>')
svg.append(f'<text x="{W / 2}" y="{H + 28}" class="ax" text-anchor="middle">x, km from origin</text>')
svg.append(f'<text x="-30" y="-12" class="ax">z, km</text>')
svg.append(f'<rect x="0" y="0" width="{W}" height="{H}" class="frame"/>')


def dot(name, cls, label, dx=6, dy=3, anchor="start"):
    p = P[name]
    cx, cy = px(p["x"]), py(p["z"])
    r = 6 if cls == "tgt" else 4
    svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" class="{cls}"/>')
    if label:
        svg.append(f'<text x="{cx + dx:.1f}" y="{cy + dy:.1f}" class="lbl" text-anchor="{anchor}">{html.escape(label)}</text>')


for n in ["City Blocks_1", "City Blocks_2", "City Blocks_3", "City Blocks_4", "City Blocks_5", "City Blocks_6"]:
    dot(n, "bld", "")
for n in ["Bunker AAA_1", "Bunker AAA_2", "Bunker AAA_3", "Bunker AAA_4", "Coastal AAA_1", "Coastal AAA_2", "Coastal AAA_3"]:
    dot(n, "aaa", "")
dot("Early Warning Radar", "thr", "Early warning radar", -8, -4, "end")
dot("Bravo Launcher", "thr", "", 0, 0)
dot("Bravo Radar", "tgt", "B: Bravo radar + StratoLance launcher (not a target)", 9, -12)
dot("Charlie Boltstrike 1", "tgt", "B: Charlie Boltstrike 1", 9, 4)
dot("Leadership Bunker", "tgt", "A: Leadership Bunker", -9, 24, "end")
dot("Command Radar", "tgt", "C: Command radar", -9, -4, "end")
dot("Command Post", "tgt", "C: Command post", -9, 9, "end")
svg.append("</svg>")
PLAN = "\n".join(svg)


def threat_rows(target, radius=5.0):
    rows = []
    for n, p in P.items():
        if p["faction"] != "Primeva" or n == target:
            continue
        if p["list"] not in ("buildings", "vehicles"):
            continue
        # air defence and radars only: the bunker, the factories and the command post are not threats
        if not any(k in p["type"] for k in ("Emplacement", "SAM", "adar", "Truck2-RSAM")):
            continue
        d = d_km(target, n)
        if d <= radius:
            rows.append((d, n, p["type"]))
    return sorted(rows)[:8]


def threat_table(target):
    rows = threat_rows(target)
    if not rows:
        return "<p>No Primeva air defence or radar within 5 km.</p>"
    body = "".join(
        f"<tr><td>{html.escape(n)}</td><td>{html.escape(t)}</td><td class='num'>{d:.2f} km</td></tr>" for d, n, t in rows)
    return ("<table><thead><tr><th>Unit</th><th>Type</th><th class='num'>From target</th></tr></thead>"
            f"<tbody>{body}</tbody></table>")


def target_block(letter, name, title, role, notes):
    p = P[name]
    items = "".join(f"<li>{html.escape(x)}</li>" for x in notes)
    return f"""
<section class="sheet">
  <div class="sh-head"><span class="set">Set {letter}</span><h2>{html.escape(title)}</h2><span class="grid">{p['grid']}</span></div>
  <dl class="facts">
    <div><dt>Unit</dt><dd>{html.escape(name)}</dd></div>
    <div><dt>Type</dt><dd>{html.escape(p['type'])}</dd></div>
    <div><dt>Position</dt><dd>x {p['x']:,.0f} &middot; z {p['z']:,.0f} m</dd></div>
    <div><dt>Role</dt><dd>{html.escape(role)}</dd></div>
  </dl>
  <h3>Primeva within 5 km (from the mission file)</h3>
  {threat_table(name)}
  <h3>Notes</h3>
  <ul>{items}</ul>
  <div class="checks"><span>Destroyed <i></i></span><span>Time <i></i></span><span>Weapons used <i></i></span></div>
</section>"""


sheets = "".join([
    target_block("A", "Leadership Bunker", "Leadership bunker", "Required, 1 of 1. Opens the second wave.", [
        "Six City Blocks factories stand around it. They are not objectives, but they are in the way.",
        "The tier-8 bunker survived seven AGM-1 hits in the game's own tests (combat.armour-tier-observed). Plan more than one weapon.",
        "Four bunker AAA sit within about 1 km of it: two 23 mm guns and two MANPADS.",
    ]),
    target_block("B", "Bravo Radar", "Bravo radar", "Required, 2 of 2 with Charlie Boltstrike 1. Suppress air defence.", [
        "The Bravo Launcher (Truck2-RSAM) is not an objective, but it stands next to the radar.",
        "StratoLance fire is recorded only with a radar within 250 m. Whether the Bravo Launcher fires is unproven (ROADMAP, open questions).",
        "Charlie Boltstrike 1 is the second required target in this set: a RadarSAM1 about 4.8 km from the bunker.",
    ]),
    target_block("C", "Command Radar", "Command site", "Required, 2 of 2. Destroy the command site.", [
        "Command Radar and Command Post stand together, about 0.1 km apart.",
        "No Primeva air defence sits within 5 km of this site in the mission file.",
    ]),
])

doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Target Folder: Opening Night</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@400;600;700&family=Barlow:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root {{
    --ink: #17191c;
    --soft: #5a5f66;
    --rule: #cfd3d8;
    --accent: #b5462b;
    --cond: "Barlow Condensed", "Arial Narrow", sans-serif;
    --body: "Barlow", Arial, sans-serif;
  }}
  @page {{ size: A4; margin: 14mm 14mm 16mm; }}
  * {{ box-sizing: border-box; }}
  html, body {{ background: #fff; color: var(--ink); margin: 0; }}
  body {{ font: 10pt/1.4 var(--body); max-width: 182mm; margin: 0 auto; padding: 10mm 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}

  /* Each target set starts on its own sheet when printed. */
  .sheet {{ break-before: page; padding-top: 2mm; }}

  .cover {{ border-bottom: 6pt solid var(--ink); padding-bottom: 6mm; }}
  .cover .kicker {{ font: 600 10pt/1 var(--cond); letter-spacing: .16em; text-transform: uppercase; color: var(--accent); }}
  .cover h1 {{ font: 700 44pt/0.95 var(--cond); text-transform: uppercase; margin: 3mm 0 2mm; letter-spacing: -.01em; }}
  .cover p {{ margin: 0; color: var(--soft); max-width: 140mm; }}

  .index {{ width: 100%; border-collapse: collapse; margin-top: 8mm; }}
  .index th {{ font: 600 9pt/1 var(--cond); text-transform: uppercase; letter-spacing: .1em; text-align: left; color: var(--soft); border-bottom: 1.5pt solid var(--ink); padding: 0 0 2mm; }}
  .index td {{ padding: 3mm 3mm 3mm 0; border-bottom: 0.5pt solid var(--rule); vertical-align: top; }}
  .index td.set {{ font: 700 26pt/1 var(--cond); color: var(--accent); width: 16mm; }}
  .index td.grid {{ font: 600 14pt/1 var(--cond); white-space: nowrap; }}

  .plan {{ break-before: page; }}
  .plan h2, .sh-head h2 {{ font: 700 24pt/1 var(--cond); text-transform: uppercase; margin: 0; letter-spacing: -.005em; }}
  .plan svg {{ width: 100%; height: auto; display: block; margin-top: 3mm; }}
  .plan .g {{ stroke: var(--rule); stroke-width: .6; }}
  .plan .frame {{ fill: none; stroke: var(--ink); stroke-width: .8; }}
  .plan .ax {{ font: 500 7px var(--body); fill: var(--soft); }}
  .plan .lbl {{ font: 600 8.5px var(--body); fill: var(--ink); }}
  .plan .tgt {{ fill: var(--accent); stroke: var(--ink); stroke-width: .6; }}
  .plan .aaa {{ fill: var(--ink); }}
  .plan .bld {{ fill: none; stroke: var(--soft); stroke-width: .8; }}
  .plan .thr {{ fill: #fff; stroke: var(--ink); stroke-width: 1.2; }}
  .plan .key {{ font: 500 8.5pt/1.35 var(--body); color: var(--soft); margin: 3mm 0 0; }}
  .plan .key b {{ color: var(--ink); }}

  .sh-head {{ display: grid; grid-template-columns: auto 1fr auto; align-items: baseline; gap: 4mm; border-bottom: 2pt solid var(--ink); padding-bottom: 2mm; }}
  .sh-head .set {{ font: 700 13pt/1 var(--cond); color: var(--accent); text-transform: uppercase; letter-spacing: .08em; }}
  .sh-head .grid {{ font: 700 20pt/1 var(--cond); }}
  .facts {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 4mm 0 2mm; }}
  .facts dt {{ font: 600 8pt/1 var(--cond); text-transform: uppercase; letter-spacing: .1em; color: var(--soft); }}
  .facts dd {{ margin: 1mm 0 0; font-weight: 500; }}
  h3 {{ font: 600 11pt/1 var(--cond); text-transform: uppercase; letter-spacing: .08em; margin: 5mm 0 2mm; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th {{ font: 600 8pt/1 var(--cond); text-transform: uppercase; letter-spacing: .08em; color: var(--soft); text-align: left; border-bottom: 0.8pt solid var(--ink); padding: 0 0 1.5mm; }}
  td {{ padding: 1.6mm 0; border-bottom: 0.4pt solid var(--rule); }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  ul {{ margin: 0; padding-left: 5mm; }} li {{ margin-bottom: 1.5mm; }}
  .checks {{ display: flex; gap: 8mm; margin-top: 6mm; font: 600 9pt/1 var(--cond); text-transform: uppercase; letter-spacing: .06em; }}
  .checks i {{ display: inline-block; width: 26mm; border-bottom: 0.8pt solid var(--ink); margin-left: 2mm; }}

  @media print {{ body {{ padding: 0; max-width: none; }} }}
</style>
</head>
<body>

<header class="cover">
  <div class="kicker">Target folder &middot; Ignus Archipelago &middot; game use only</div>
  <h1>Opening Night</h1>
  <p>Three target sets for one strike flight. Grid references and positions come from the mission file. Each set has its own sheet; the plan shows them together.</p>
</header>

<table class="index">
  <thead><tr><th>Set</th><th>Target</th><th>Grid</th><th>Status</th><th>Needed</th></tr></thead>
  <tbody>
    <tr><td class="set">A</td><td>Leadership bunker</td><td class="grid">Hi117</td><td>&#9744; open</td><td>1 of 1, required</td></tr>
    <tr><td class="set">B</td><td>Bravo radar &middot; Charlie Boltstrike 1</td><td class="grid">Hi112 &middot; Ic118</td><td>&#9744; open</td><td>2 of 2, required</td></tr>
    <tr><td class="set">C</td><td>Command radar &middot; Command post</td><td class="grid">Hj124</td><td>&#9744; open</td><td>2 of 2, required</td></tr>
  </tbody>
</table>

<section class="plan">
  <h2>Plan of the target area</h2>
  {PLAN}
  <p class="key"><b>Orange</b>: required targets. <b>Black</b>: anti-aircraft. <b>Open circle</b>: radar or launcher. <b>Grey outline</b>: buildings (the city). Off the plan: the carrier group, about 60 km south of the bunker, and the strike flight's start. Drawn to scale in game metres, not to any real geography.</p>
</section>
{sheets}

</body>
</html>
"""

out = os.path.join(HERE, "03_target_folder.html")
open(out, "w", encoding="utf-8").write(doc)
print("written", out, len(doc))
