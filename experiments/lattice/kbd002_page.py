"""Build docs/genus-keyboard-playground.html from results/kbd002.json.

The page is a view of the KBD-002 receipt: it draws each case's keyboard
with every key labelled by its three seeds and highlights one subset at a
time. It adds no measure. Pure Python, no third-party imports.

    python3.12 kbd002_page.py
"""

from __future__ import annotations

import json
import sys
from fractions import Fraction
from math import log2
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k  # noqa: E402
import kbd003 as k3  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd006 as k6  # noqa: E402
import kbd007 as k7  # noqa: E402
import kbd008 as k8  # noqa: E402

PAGE = HERE.parent.parent / "docs" / "genus-keyboard-playground.html"

CASE_TITLES = {
    "free": "Smallest box (no other constraint)",
    "basis": "3/2 and 2/1 form a basis",
    "basis_grid13": "Basis, and a pitch grid within 13¢",
    "basis_grid30": "Basis, and a pitch grid within 30¢",
    "subsets_free": "Chosen for the subsets (no other constraint)",
    "subsets_basis_grid13": "Chosen for the subsets, basis and 13¢ grid",
    "exact_basis_grid13": "Best for the subsets, basis and 13¢ (exact)",
    "contig_basis_grid13": "Most contiguous subsets, basis and 13¢ (exact)",
    "lumatone_basis_grid13":
        "Fewest jumps on Lumatone keys, basis and 13¢ (exact)",
    "lumatone_fit_basis_grid13":
        "Same fewest jumps, most octaves on a Lumatone (post hoc)",
}
SEED_TITLES = {
    "canonical": "1·3·5·7·9·11 (canonical)",
    "flagship": "1·7·9·11·15·29 (first strictly proper eikosany)",
    "marcus": "1·45·135·225·19·377 (Marcus)",
}


FAMILY_TITLES = {
    "dekany_in": "Dekanies with one seed in every tone",
    "dekany_out": "Dekanies with one seed in no tone",
    "hexany": "Hexanies",
    "tetrad_in": "Tetrads with two seeds in every tone",
    "tetrad_out": "Tetrads with two seeds in no tone",
}


def family_data(receipt3: dict) -> dict:
    """KBD-003: one shared shape per subset family."""
    out = {}
    for name, entry in receipt3["seedsets"].items():
        seeds = tuple(entry["seeds"])
        subs = {s["name"]: s for s in k.subsets(seeds)}
        fams = {}
        for kind, f in entry["families"].items():
            m = f.get("measure")
            if not m:
                continue
            mems = {mm["name"]: mm for mm in k3.members(seeds, kind)}
            rows = []
            for r in m["members"]:
                cents = {t["label"]: round(1200 * log2(t["pitch"]), 1)
                         for t in mems[r["name"]]["tones"]}
                sub = subs[r["name"]]
                rows.append({
                    "kind": kind, "in": sub["fixed_in"],
                    "out": sub["fixed_out"], "slots": r["slot_seeds"],
                    "pieces": r["components"],
                    "keys": [{"label": lab, "x": xy[0], "y": xy[1],
                              "cents": cents[lab]}
                             for lab, xy in r["keys"].items()]})
            alone = [a["width"] + a["height"] for a in f["alone"]
                     if "width" in a]
            fams[kind] = {
                "title": FAMILY_TITLES[kind], "status": f["solver"]["status"],
                "slots": m["slots"], "octave": m["octave"],
                "width": m["width"], "height": m["height"],
                "one_piece": m["one_piece"], "violations": m["violations"],
                "kept": m["remap"]["kept_fraction"],
                "alone_max": max(alone) if alone else None,
                "inherited": f["inherited"], "members": rows}
        out[name] = fams
    return out


def page_case(cname: str, case: dict, windows: dict | None) -> dict:
    c = {"title": CASE_TITLES[cname], "solver": case["solver"]}
    m = case.get("measure")
    if m:
        c.update({key: m[key] for key in (
            "template", "positions", "width", "height", "area",
            "occupancy", "det_fifth_octave", "periodic_violations",
            "grid_fit")})
        c["summary"] = case["subsets"]["summary"]
        c["wilson_family"] = case.get("same_family_as_wilson")
        if windows:
            c["win"] = {"up": [r["up"] for r in windows["rows"]],
                        "summary": windows["summary"]}
    return c


def best_fitting_tie(entry: dict | None) -> dict | None:
    """Among the templates tied with KBD-007's winner, the one that fits
    the most complete octaves (then tones) on the Lumatone's keys."""
    if not entry:
        return None
    low = entry["winner"]["excess"]
    tied = [r for r in entry["top"] if r["excess"] == low]
    return max(tied, key=lambda r: (r["lumatone_fit"]["complete_octaves"],
                                    r["lumatone_fit"]["tones_on_keys"]))


def page_data(receipt: dict, receipt3: dict | None = None,
              receipt4: dict | None = None,
              receipt5: dict | None = None,
              receipt6: dict | None = None,
              receipt7: dict | None = None,
              receipt8: dict | None = None) -> dict:
    out = {"seedsets": {}, "arm_a": []}
    if receipt3 is not None:
        out["families"] = family_data(receipt3)
    for name, entry in receipt["arm_b"].items():
        seeds = tuple(entry["seeds"])
        low = Fraction(entry["origin_tone"])
        tones = []
        for p in entry["points"]:
            f = Fraction(p)
            tones.append({
                "p": p,
                "label": entry["labels"].get(p, "octave"),
                "ratio": str(f * low) if p in entry["labels"] else "2/1",
                "cents": round(1200 * log2(f), 1),
            })
        cases = {}
        for cname, case in entry["cases"].items():
            win = receipt4["arm_a"][name][cname] if receipt4 else None
            cases[cname] = page_case(cname, case, win)
        if receipt4:
            # An arm B case is listed only if the search left its start;
            # otherwise it is the KBD-002 keyboard already in the list.
            for cname, case in receipt4["arm_b"].get(name, {}).items():
                m = case.get("measure")
                if m and not any(c.get("positions") == m["positions"]
                                 for c in cases.values()):
                    cases[cname] = page_case(cname, case,
                                             case.get("windows"))
        if receipt5:
            case = receipt5["seedsets"].get(name, {}).get("best_case")
            if case and not any(
                    c.get("positions") == case["measure"]["positions"]
                    for c in cases.values()):
                cases["exact_basis_grid13"] = page_case(
                    "exact_basis_grid13", case, case["windows"])
        if receipt6:
            case = receipt6["seedsets"].get(name, {}).get("winner_case")
            if case and not any(
                    c.get("positions") == case["measure"]["positions"]
                    for c in cases.values()):
                cases["contig_basis_grid13"] = page_case(
                    "contig_basis_grid13", case, case["windows"])
        if receipt7:
            case = receipt7["seedsets"].get(name, {}).get("winner_case")
            if case and not any(
                    c.get("positions") == case["measure"]["positions"]
                    for c in cases.values()):
                cases["lumatone_basis_grid13"] = page_case(
                    "lumatone_basis_grid13", case, case["windows"])
            row = best_fitting_tie(receipt7["seedsets"].get(name))
            if row:
                case = k7.case_for_page(seeds, row)
                case = json.loads(json.dumps(case))
                if not any(c.get("positions") == case["measure"]["positions"]
                           for c in cases.values()):
                    cases["lumatone_fit_basis_grid13"] = page_case(
                        "lumatone_fit_basis_grid13", case, case["windows"])
        out["seedsets"][name] = {
            "title": SEED_TITLES[name], "seeds": list(seeds),
            "origin": entry["origin_triple"], "tones": tones,
            "subsets": [{"name": s["name"], "kind": s["kind"],
                         "in": s["fixed_in"], "out": s["fixed_out"],
                         "labels": [k.label(c) for c in s["triples"]]}
                        for s in k.subsets(seeds)],
            "cases": cases,
        }
    w = receipt["arm_a"]["wilson"]
    out["arm_a"].append({"name": "Erv's fig-24 template", "tol": None,
                         "box": f"{w['width']} × {w['height']}",
                         "fit": w["grid_fit"]["max_residual_cents"],
                         "family": True, "status": "reference"})
    for tol, case in receipt["arm_a"]["cases"].items():
        m = case.get("measure")
        out["arm_a"].append({
            "name": f"box-opt, basis, grid within {tol}¢", "tol": int(tol),
            "box": f"{m['width']} × {m['height']}" if m else "none",
            "fit": m["grid_fit"]["max_residual_cents"] if m else None,
            "family": case.get("same_family_as_wilson"),
            "status": case["solver"]["status"]})
        new = (receipt8 or {}).get("solves", {}).get(f"arm_a/{tol}")
        if new and not new["same_keys"]:
            # KBD-008: gral 5b77ee5 widened the pitch-grid bounds and
            # this solve changed.
            pts = k.tonic_135_points()
            hs = k.harmonics_of(pts)
            m8 = k.measure([tuple(new["template"][str(h)]) for h in hs],
                           hs, pts)
            out["arm_a"].append({
                "name": f"the same on gral 5b77ee5 (KBD-008), {tol}¢",
                "tol": int(tol),
                "box": f"{m8['width']} × {m8['height']}",
                "fit": m8["grid_fit"]["max_residual_cents"],
                "family": new.get("ervs_family"),
                "status": new["status"]})
    return out


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Genus Keyboard Playground</title>
<style>
:root {
  --bg: #f2f3ef; --paper: #fbfbf8; --fg: #1d2429; --muted: #5c6a72;
  --line: #cfd6d3; --accent: #0c6f68; --accent-soft: rgba(12,111,104,0.14);
  --harm: #b2671a; --harm-soft: rgba(178,103,26,0.16);
  --key: #ffffff; --key-dim: #eceeea; --ghost: rgba(30,50,60,0.05);
  --font-body: "Libre Franklin", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "IBM Plex Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #15191c; --paper: #1c2125; --fg: #e6e9e7; --muted: #9aa7ad;
    --line: #35403f; --accent: #4fc3b6; --accent-soft: rgba(79,195,182,0.18);
    --harm: #e0a05a; --harm-soft: rgba(224,160,90,0.2);
    --key: #262d32; --key-dim: #1f2529; --ghost: rgba(180,210,220,0.05);
    color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #15191c; --paper: #1c2125; --fg: #e6e9e7; --muted: #9aa7ad;
  --line: #35403f; --accent: #4fc3b6; --accent-soft: rgba(79,195,182,0.18);
  --harm: #e0a05a; --harm-soft: rgba(224,160,90,0.2);
  --key: #262d32; --key-dim: #1f2529; --ghost: rgba(180,210,220,0.05);
  color-scheme: dark;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg);
  font: 15px/1.55 var(--font-body); }
main { max-width: 1120px; margin: 0 auto; padding: 28px 20px 64px; }
h1 { font-size: 26px; margin: 0 0 6px; text-wrap: balance; }
h2 { font-size: 17px; margin: 28px 0 8px; }
p { margin: 0 0 12px; max-width: 72ch; }
.muted { color: var(--muted); }
.controls { display: flex; flex-wrap: wrap; gap: 12px 18px; margin: 18px 0 12px; }
.controls label { display: flex; flex-direction: column; gap: 4px;
  font-size: 12px; color: var(--muted); }
select, button { font: inherit; color: var(--fg); background: var(--paper);
  border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px; }
button { cursor: pointer; }
button:hover { border-color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.panel { background: var(--paper); border: 1px solid var(--line);
  border-radius: 10px; padding: 14px; }
.board { overflow-x: auto; }
svg { display: block; margin: 0 auto; }
.key rect { fill: var(--key); stroke: var(--line); }
.key.dim rect { fill: var(--key-dim); }
.key.dim text { fill: var(--muted); opacity: 0.55; }
.key.on rect { fill: var(--accent-soft); stroke: var(--accent); stroke-width: 2; }
.key.origin rect { stroke: var(--harm); stroke-width: 2; }
.key.oct rect { fill: var(--harm-soft); stroke: var(--harm); }
.key.ghost rect { fill: var(--ghost); stroke: var(--line); stroke-dasharray: 3 3; }
.key.ghost text { fill: var(--muted); opacity: 0.6; }
.key.ghost.on rect { fill: var(--accent-soft); stroke: var(--accent); }
.key text { fill: var(--fg); font-family: var(--font-mono);
  font-variant-numeric: tabular-nums; text-anchor: middle; }
.key .seed { font-size: 12px; font-weight: 600; }
.key .ratio, .key .cents { font-size: 10px; fill: var(--muted); }
.grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 14px; margin-top: 14px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 4px 8px 4px 0; border-bottom: 1px solid var(--line);
  vertical-align: top; }
th { color: var(--muted); font-weight: 500; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums;
  font-family: var(--font-mono); }
.tablewrap { overflow-x: auto; }
.legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 12px;
  color: var(--muted); margin-top: 8px; }
.sw { display: inline-block; width: 12px; height: 12px; border-radius: 3px;
  border: 1px solid var(--line); vertical-align: -2px; margin-right: 4px; }
</style>
</head>
<body>
<main>
<h1>Genus Keyboard Playground</h1>
<p>This page shows the result of experiment KBD-002. I took the eikosany of
three seed sets, asked Naren Ratan's box-opt solver for one harmonic template
for the whole eikosany under four different sets of constraints, and then
laid out every dekany, hexany and tetrad on the keys its tones already have.
The eikosany stays the mapping and a subset only filters it, which is what
Genus Space does on the linear keyboard in Wilsonic 0.44.</p>
<p class="muted">Each key shows its three seeds, its ratio in the eikosany
and its cents above the lowest tone. Pitch rises along every row and up
every column. Use the left and right arrow keys to step through the
subsets.</p>

<div class="controls">
  <label>Seeds <select id="seedset"></select></label>
  <label>Constraints <select id="case"></select></label>
  <label>Subset <select id="subset"></select></label>
  <label>Subset keys <select id="win">
    <option value="0">In the eikosany's octave</option>
    <option value="1">In the subset's own best octave</option></select></label>
  <label>Key rows <select id="rows">
    <option value="0">Square grid</option>
    <option value="1">Lumatone (each row half a key along)</option></select></label>
  <label>Neighboring octaves <select id="ghost">
    <option value="0">Hide</option><option value="1">Show</option></select></label>
  <label>&nbsp;<span><button id="prev" type="button">Previous subset</button>
    <button id="next" type="button">Next subset</button></span></label>
</div>

<div class="panel board"><div id="board"></div>
<div class="legend">
  <span><span class="sw" style="background:var(--accent-soft);border-color:var(--accent)"></span>in the selected subset</span>
  <span><span class="sw" style="border-color:var(--harm)"></span>lowest tone (keyboard origin)</span>
  <span><span class="sw" style="background:var(--harm-soft);border-color:var(--harm)"></span>octave above the origin</span>
  <span><span class="sw" style="border-style:dashed"></span>same layout one octave up or down</span>
</div></div>

<div class="grid2">
  <div class="panel"><h2 style="margin-top:0">This keyboard</h2>
    <div class="tablewrap"><table id="facts"></table></div></div>
  <div class="panel"><h2 style="margin-top:0">Template</h2>
    <p class="muted">Where 2/1 and each octave-reduced harmonic sit. A tone is
    placed at the sum of the positions of its factors.</p>
    <div class="tablewrap"><table id="template"></table></div></div>
  <div class="panel"><h2 style="margin-top:0">Selected subset</h2>
    <div class="tablewrap"><table id="subfacts"></table></div></div>
  <div class="panel"><h2 style="margin-top:0">All subsets on this keyboard</h2>
    <div class="tablewrap"><table id="summary"></table></div></div>
</div>

<h2>Does box-opt find Erv's template when asked for his constraints?</h2>
<p>This is the canonical eikosany on the 1·3·5 tonic, with 3/2 and 2/1 forced
to form a basis and the pitch-grid tolerance swept. "Erv's family" means the
template is Erv's D'Alessandro template up to a change of keyboard basis.
The first rows are from gral 332cf51, where no tone could be fitted above
1200¢. Naren has since widened that bound, and I reran every row in KBD-008.
A row that changed is repeated underneath with its new result.</p>
<div class="panel tablewrap"><table id="arma"></table></div>

<div id="famsection" hidden>
<h2>One hand shape for every subset of a family</h2>
<p>This is experiment KBD-003. The keyboards above map the eikosany once and
a subset inherits whatever keys its tones have, so the subsets come out
scattered. Here I asked for the opposite: one template for all the hexanies,
one for each kind of dekany and one for each kind of tetrad, so that every
member of a family is played with the same hand shape. The seeds of a subset
are sorted by pitch within the octave and each takes a slot, and a tone sits
at the sum of the vectors of its slots.</p>
<p class="muted">Step through a family and the shape stays put while the
tones change. The dashed keys are the same layout one octave down and one
octave up. There is no pitch grid here, so the same key carries different
pitches in different subsets.</p>
<div class="controls">
  <label>Seeds <select id="fseed"></select></label>
  <label>Family <select id="ffam"></select></label>
  <label>Member <select id="fmem"></select></label>
  <label>&nbsp;<span><button id="fprev" type="button">Previous member</button>
    <button id="fnext" type="button">Next member</button></span></label>
</div>
<div class="panel board"><div id="fboard"></div></div>
<div class="grid2">
  <div class="panel"><h2 style="margin-top:0">This family's shape</h2>
    <div class="tablewrap"><table id="ffacts"></table></div></div>
  <div class="panel"><h2 style="margin-top:0">Slots</h2>
    <p class="muted" style="margin:0 0 8px">The vector of each slot, and the
    seed of this member that takes it.</p>
    <div class="tablewrap"><table id="fslots"></table></div></div>
</div>
</div>

<p class="muted" style="margin-top:24px">Receipts:
<code>experiments/lattice/results/kbd002.json</code> and
<code>kbd003.json</code>. Solver: box-opt from github.com/narenratan/gral
(MIT) for the eikosany keyboards, and its increasing-pitch rule on a slot
template for the family shapes, both on CP-SAT. No scorer is involved; this
is keyboard geometry only.</p>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const DATA = JSON.parse(document.getElementById('data').textContent);
const $ = id => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';
const KIND = {dekany_in: 'Dekany', dekany_out: 'Dekany', hexany: 'Hexany',
              tetrad_in: 'Tetrad', tetrad_out: 'Tetrad'};

function el(tag, attrs, text) {
  const e = document.createElementNS(SVG, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return e;
}
function option(sel, value, text) {
  const o = document.createElement('option');
  o.value = value; o.textContent = text; sel.appendChild(o);
}
function subsetTitle(s) {
  const k = KIND[s.kind];
  if (s.kind === 'hexany') return k + ': ' + s.in[0] + ' in every tone, ' + s.out[0] + ' in none';
  if (s.in.length) return k + ': ' + s.in.join(' and ') + ' in every tone';
  return k + ': ' + s.out.join(' and ') + ' in no tone';
}
function row(table, cells, head) {
  const tr = document.createElement('tr');
  cells.forEach((c, i) => {
    const td = document.createElement(head ? 'th' : 'td');
    td.textContent = c;
    if (i > 0 && typeof c === 'number') td.className = 'num';
    tr.appendChild(td);
  });
  table.appendChild(tr);
}
function pieces(keys) {
  const left = new Set(keys.map(k => k.join(',')));
  let n = 0;
  while (left.size) {
    n++;
    const first = left.values().next().value; left.delete(first);
    const stack = [first.split(',').map(Number)];
    while (stack.length) {
      const [x, y] = stack.pop();
      for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) {
        const q = (x + dx) + ',' + (y + dy);
        if (left.has(q)) { left.delete(q); stack.push([x + dx, y + dy]); }
      }
    }
  }
  return n;
}

function fillSelectors() {
  for (const name in DATA.seedsets) option($('seedset'), name, DATA.seedsets[name].title);
  fillCases(); fillSubsets();
}
function fillCases() {
  const ss = DATA.seedsets[$('seedset').value];
  const keep = $('case').value;
  $('case').textContent = '';
  for (const name in ss.cases) option($('case'), name, ss.cases[name].title);
  if (keep in ss.cases) $('case').value = keep;
}
function fillSubsets() {
  const ss = DATA.seedsets[$('seedset').value];
  const keep = $('subset').selectedIndex;
  $('subset').textContent = '';
  option($('subset'), '-1', 'Whole eikosany');
  ss.subsets.forEach((s, i) => option($('subset'), String(i), subsetTitle(s)));
  if (keep > 0) $('subset').selectedIndex = keep;
}

function draw() {
  const ss = DATA.seedsets[$('seedset').value];
  const c = ss.cases[$('case').value];
  const si = Number($('subset').value);
  const sub = si >= 0 ? ss.subsets[si] : null;
  const board = $('board');
  board.textContent = '';
  for (const id of ['facts', 'template', 'subfacts', 'summary']) $(id).textContent = '';
  if (!c.positions) {
    board.textContent = 'The solver returned ' + c.solver.status + ' for this case, so there is no layout to draw.';
    return;
  }
  const on = sub ? new Set(sub.labels) : null;
  const oct = c.template['2'];
  const moved = !!(sub && c.win && $('win').value === '1');
  const up = new Set(moved ? c.win.up[si] : []);
  const ghosts = $('ghost').value === '1' || up.size > 0;
  const cells = [];
  ss.tones.forEach(t => {
    const [x, y] = c.positions[t.p];
    cells.push({t, x, y, ghost: false});
    if (ghosts && t.label !== 'octave') {
      cells.push({t, x: x + oct[0], y: y + oct[1], ghost: true, shift: 1});
      cells.push({t, x: x - oct[0], y: y - oct[1], ghost: true, shift: -1});
    }
  });
  const real = cells.filter(q => !q.ghost);
  const taken = new Set(real.map(q => q.x + ',' + q.y));
  const shown = cells.filter(q => !q.ghost || !taken.has(q.x + ',' + q.y));
  const skew = $('rows').value === '1' ? 0.5 : 0;
  shown.forEach(q => { q.sx = q.x + skew * q.y; });
  const xs = shown.map(q => q.sx), ys = shown.map(q => q.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const W = 86, H = 58, pad = 8;
  const svg = el('svg', {width: (x1 - x0 + 1) * W + 2 * pad, height: (y1 - y0 + 1) * H + 2 * pad,
    role: 'img', 'aria-label': 'Keyboard layout, ' + ss.title + ', ' + c.title});
  shown.forEach(q => {
    const isOct = q.t.label === 'octave';
    const lit = !on ? !q.ghost : !on.has(q.t.label) ? false
      : !moved ? true : up.has(q.t.label) ? q.shift === 1 : !q.ghost;
    let cls = 'key';
    if (q.ghost) cls += ' ghost';
    if (isOct) cls += ' oct';
    else if (on && lit) cls += ' on';
    else if (on) cls += ' dim';
    if (!q.ghost && q.t.cents === 0) cls += ' origin';
    const g = el('g', {class: cls, transform: 'translate(' + (pad + (q.sx - x0) * W) + ',' + (pad + (y1 - q.y) * H) + ')'});
    g.appendChild(el('rect', {x: 2, y: 2, width: W - 4, height: H - 4, rx: skew ? 18 : 7}));
    g.appendChild(el('text', {class: 'seed', x: W / 2, y: 21}, isOct ? '2/1' : q.t.label));
    const rt = isOct ? 'octave' : q.t.ratio;
    const ra = {class: 'ratio', x: W / 2, y: 35};
    if (rt.length > 13) { ra.textLength = W - 8; ra.lengthAdjust = 'spacingAndGlyphs'; }
    g.appendChild(el('text', ra, rt));
    const cents = q.t.cents + (q.shift || 0) * 1200;
    g.appendChild(el('text', {class: 'cents', x: W / 2, y: 48}, cents.toFixed(0) + '¢'));
    const title = el('title', {}, (isOct ? 'octave' : q.t.label + ' = ' + q.t.ratio) + ', ' + cents.toFixed(1) + '¢, key (' + q.x + ', ' + q.y + ')');
    g.appendChild(title);
    svg.appendChild(g);
  });
  board.appendChild(svg);

  const f = $('facts');
  row(f, ['Solver', c.solver.wall_seconds === undefined ? ($('case').value.indexOf('lumatone') === 0 ? 'fewest pieces on Lumatone keys in a complete list of templates (KBD-007)' : $('case').value.indexOf('contig') === 0 ? 'fewest pieces in a complete list of templates (KBD-006)' : 'best of a complete list of templates (KBD-005)')
    : c.solver.status + ' in ' + c.solver.wall_seconds + ' s']);
  row(f, ['Box', c.width + ' × ' + c.height + ' = ' + c.area + ' keys']);
  row(f, ['Keys used', '21 of ' + c.area + ' (' + Math.round(c.occupancy * 100) + '%)']);
  row(f, ['3/2 and 2/1', c.det_fifth_octave === null ? 'no 3/2 in the template'
    : Math.abs(c.det_fifth_octave) === 1 ? 'form a basis (one chain of fifths)'
    : 'determinant ' + c.det_fifth_octave + ' (' + Math.abs(c.det_fifth_octave) + ' chains of fifths)']);
  row(f, ['Nearest regular grid', c.grid_fit.max_residual_cents === null ? 'not defined'
    : 'x step ' + c.grid_fit.x_step_cents.toFixed(1) + '¢, y step ' + c.grid_fit.y_step_cents.toFixed(1) + '¢, worst tone off by ' + c.grid_fit.max_residual_cents.toFixed(1) + '¢']);
  row(f, ['Repeats cleanly at every octave', c.periodic_violations === 0 ? 'yes' : 'no, ' + c.periodic_violations + ' conflicts']);
  if (c.wilson_family !== null && c.wilson_family !== undefined)
    row(f, ["In Erv's D'Alessandro family", c.wilson_family ? 'yes' : 'no']);

  const tt = $('template');
  row(tt, ['Harmonic', 'x', 'y'], true);
  for (const h in c.template) row(tt, [h === '2' ? '2/1' : h, c.template[h][0], c.template[h][1]]);

  const sf = $('subfacts');
  if (!sub) row(sf, ['Pick a subset to see its keys light up.']);
  else {
    const keys = ss.tones.filter(t => on.has(t.label)).map(t => {
      const k = c.positions[t.p];
      return up.has(t.label) ? [k[0] + oct[0], k[1] + oct[1]] : k;
    });
    if (moved) row(sf, ['Window', up.size ? up.size + ' of its tones taken one octave up' : 'the eikosany\'s octave is already its best']);
    const kx = keys.map(k => k[0]), ky = keys.map(k => k[1]);
    row(sf, ['Subset', subsetTitle(sub)]);
    row(sf, ['Tones', keys.length]);
    row(sf, ['Box', (Math.max(...kx) - Math.min(...kx) + 1) + ' × ' + (Math.max(...ky) - Math.min(...ky) + 1)]);
    const n = pieces(keys);
    row(sf, ['Touching keys', n === 1 ? 'all in one piece' : n + ' separate pieces']);
  }

  const sm = $('summary');
  row(sm, ['', 'Count', 'Different shapes', 'In one piece', 'In one piece, own best octave', 'Largest box'], true);
  for (const kind of ['dekany', 'hexany', 'tetrad']) {
    const s = c.summary[kind];
    row(sm, [{dekany: 'Dekanies', hexany: 'Hexanies', tetrad: 'Tetrads'}[kind], s.count, s.distinct_shapes, s.one_piece, c.win ? c.win.summary[kind].one_piece : '', s.max_width + ' × ' + s.max_height]);
  }
  row(sm, ['Twin hexanies with the same shape', c.summary.hexany_twin_pairs_same_shape + ' of ' + c.summary.hexany_twin_pairs, '', '', '', '']);
}

function drawArmA() {
  const t = $('arma');
  row(t, ['Template', 'Box', 'Worst tone off the grid', "Erv's family", 'Solver'], true);
  DATA.arm_a.forEach(r => row(t, [r.name, r.box, r.fit === null ? 'n/a' : r.fit.toFixed(1) + '¢',
    r.family === null || r.family === undefined ? 'n/a' : r.family ? 'yes' : 'no', r.status]));
}
function step(d) {
  const s = $('subset'), n = s.options.length;
  s.selectedIndex = (s.selectedIndex + d + n) % n; draw();
}
function famInit() {
  if (!DATA.families) return;
  $('famsection').hidden = false;
  for (const name in DATA.families) option($('fseed'), name, DATA.seedsets[name].title);
  for (const kind in DATA.families[$('fseed').value]) option($('ffam'), kind, DATA.families[$('fseed').value][kind].title);
  $('fseed').value = 'marcus'; $('ffam').value = 'hexany';
  famMembers(); famDraw();
  $('fseed').addEventListener('change', () => { famMembers(); famDraw(); });
  $('ffam').addEventListener('change', () => { famMembers(); famDraw(); });
  $('fmem').addEventListener('change', famDraw);
  $('fprev').addEventListener('click', () => famStep(-1));
  $('fnext').addEventListener('click', () => famStep(1));
}
function fam() { return DATA.families[$('fseed').value][$('ffam').value]; }
function famMembers() {
  const keep = $('fmem').selectedIndex;
  $('fmem').textContent = '';
  fam().members.forEach((m, i) => option($('fmem'), i, subsetTitle(m)));
  if (keep > 0 && keep < fam().members.length) $('fmem').selectedIndex = keep;
}
function famStep(d) {
  const s = $('fmem'), n = s.options.length;
  s.selectedIndex = (s.selectedIndex + d + n) % n; famDraw();
}
function famDraw() {
  const f = fam(), m = f.members[$('fmem').selectedIndex], O = f.octave;
  const cells = [];
  for (const j of [-1, 0, 1]) m.keys.forEach(q => cells.push({
    label: q.label, x: q.x + j * O[0], y: q.y + j * O[1], cents: q.cents + 1200 * j, ghost: j !== 0}));
  const xs = cells.map(q => q.x), ys = cells.map(q => q.y);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const W = 86, H = 46, pad = 8;
  const svg = el('svg', {width: (x1 - x0 + 1) * W + 2 * pad, height: (y1 - y0 + 1) * H + 2 * pad,
    role: 'img', 'aria-label': 'Family keyboard layout, ' + f.title});
  cells.forEach(q => {
    let cls = 'key';
    if (q.ghost) cls += ' ghost'; else cls += ' on';
    if (!q.ghost && q.cents === 0) cls += ' origin';
    const g = el('g', {class: cls, transform: 'translate(' + (pad + (q.x - x0) * W) + ',' + (pad + (y1 - q.y) * H) + ')'});
    g.appendChild(el('rect', {x: 2, y: 2, width: W - 4, height: H - 4, rx: 7}));
    g.appendChild(el('text', {class: 'seed', x: W / 2, y: 20}, q.label));
    g.appendChild(el('text', {class: 'cents', x: W / 2, y: 35}, q.cents.toFixed(0) + '¢'));
    g.appendChild(el('title', {}, q.label + ', ' + q.cents.toFixed(1) + '¢, key (' + q.x + ', ' + q.y + ')'));
    svg.appendChild(g);
  });
  $('fboard').textContent = ''; $('fboard').appendChild(svg);
  const t = $('ffacts'); t.textContent = '';
  const n = f.members.length, inh = f.inherited;
  row(t, ['Solver', f.status]);
  row(t, ['Box, octave key included', f.width + ' × ' + f.height + ' (widest by tallest member)']);
  row(t, ['Octave vector', '(' + O[0] + ', ' + O[1] + ')']);
  row(t, ['Members in one piece', f.one_piece + ' of ' + n]);
  row(t, ['Same subsets on inherited keys', inh.free.one_piece + ' of ' + n + ' in one piece, mean box ' + inh.free.mean_box_keys + ' keys (smallest-box eikosany); ' + inh.basis_grid13.one_piece + ' of ' + n + ', ' + inh.basis_grid13.mean_box_keys + ' keys (basis and 13¢ grid)']);
  row(t, ['Largest member solved alone', 'width + height ' + f.alone_max + ', against ' + (f.width + f.height) + ' for the shared shape']);
  row(t, ['Shared tones that keep their key between members', f.kept === null ? 'no two members share two tones' : Math.round(100 * f.kept) + '%']);
  row(t, ['Repeats cleanly at every octave', f.violations === 0 ? 'yes' : 'no (' + f.violations + ' conflicts)']);
  const sl = $('fslots'); sl.textContent = '';
  row(sl, ['Slot', 'x', 'y', 'Seed in this member'], true);
  f.slots.forEach((v, i) => row(sl, [String(i + 1), v[0], v[1], String(m.slots[i])]));
}
fillSelectors(); famInit();
$('seedset').value = 'marcus'; fillCases(); fillSubsets();
$('case').value = 'basis_grid13';
draw(); drawArmA();
$('seedset').addEventListener('change', () => { fillCases(); fillSubsets(); draw(); });
$('case').addEventListener('change', () => {
  if ($('case').value.indexOf('lumatone') === 0) $('rows').value = '1';
});
for (const id of ['case', 'subset', 'ghost', 'win', 'rows']) $(id).addEventListener('change', draw);
$('prev').addEventListener('click', () => step(-1));
$('next').addEventListener('click', () => step(1));
document.addEventListener('keydown', e => {
  if (e.target.tagName === 'SELECT') return;
  if (e.key === 'ArrowRight') { step(1); e.preventDefault(); }
  if (e.key === 'ArrowLeft') { step(-1); e.preventDefault(); }
});
</script>
</body>
</html>
"""


def load_data() -> dict:
    receipt = json.loads(k.RESULTS.read_text())
    receipt3 = (json.loads(k3.RESULTS.read_text())
                if k3.RESULTS.exists() else None)
    receipt4 = (json.loads(k4.RESULTS.read_text())
                if k4.RESULTS.exists() else None)
    receipt5 = (json.loads(k5.RESULTS.read_text())
                if k5.RESULTS.exists() else None)
    receipt6 = (json.loads(k6.RESULTS.read_text())
                if k6.RESULTS.exists() else None)
    receipt7 = (json.loads(k7.RESULTS.read_text())
                if k7.RESULTS.exists() else None)
    receipt8 = (json.loads(k8.RESULTS.read_text())
                if k8.RESULTS.exists() else None)
    return page_data(receipt, receipt3, receipt4, receipt5, receipt6,
                     receipt7, receipt8)


def main() -> None:
    data = json.dumps(load_data(), separators=(",", ":"),
                      ensure_ascii=False).replace("</", "<\\/")
    PAGE.write_text(HTML.replace("__DATA__", data))
    print(f"wrote {PAGE} ({PAGE.stat().st_size} bytes)")


if __name__ == "__main__":
    sys.exit(main())
