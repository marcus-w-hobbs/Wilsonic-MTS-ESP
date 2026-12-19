#!/usr/bin/env python3.12
"""Build docs/keyboard-surfaces-playground.html from results/kbd009.json.

A view of the receipt: for each scale of KBD-009, the best keyboard for
a 16 x 8 rectangular surface and the best for hexagons, each drawn on
both surfaces. Nothing is computed here that the receipt does not
determine; the placement on the pads is re-derived from the stored
positions.

    python3.12 kbd009_page.py
"""

from __future__ import annotations

import json
import sys
from math import log2
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd009 as k  # noqa: E402

OUT = HERE.parent.parent / "docs" / "keyboard-surfaces-playground.html"
POSTHOC = HERE / "results" / "kbd009_posthoc.json"


def placement(positions, octave, surface=k.SURFACE) -> dict:
    """The translation that puts the most complete octaves on the pads,
    then the most tones; ties go to the lowest shift."""
    pts = {p: tuple(xy) for p, xy in positions.items() if p != "2"}
    cols, rows = surface
    span = range(-8, 9)
    shifted = [(n, {p: (x + n * octave[0], y + n * octave[1])
                    for p, (x, y) in pts.items()}) for n in span]
    xs = [x for _, o in shifted for x, _ in o.values()]
    ys = [y for _, o in shifted for _, y in o.values()]
    best = None
    for tx in range(-max(xs), cols - min(xs)):
        for ty in range(-max(ys), rows - min(ys)):
            complete = tones = 0
            for _, o in shifted:
                on = sum(0 <= x + tx < cols and 0 <= y + ty < rows
                         for x, y in o.values())
                tones += on
                complete += on == len(o)
            key = (-complete, -tones, tx, ty)
            if best is None or key < best:
                best = key
    return {"complete": -best[0], "tones": -best[1],
            "shift": [best[2], best[3]]}


def keyboard(entry, row) -> dict | None:
    if not row:
        return None
    pl = placement(row["positions"], row["octave"])
    return {"positions": row["positions"], "octave": row["octave"],
            "template": row["template"],
            "width": row["width"], "height": row["height"],
            "fits": row["fits"], "hex_diameter": row["hex_diameter"],
            "hex_sum": row["hex_sum"],
            "gral_objective": row["gral_objective"],
            "residual": row["max_residual_cents"], "pads": pl}


def page_data(receipt, posthoc) -> dict:
    out = {"surface": receipt["surface"], "scales": {}}
    for name, e in receipt["scales"].items():
        s = e["surfaces"]
        p = posthoc["scales"][name]
        one = p["one_template"]
        one_row = dict(one, fits=True) if "template" in one else None
        out["scales"][name] = {
            "title": e["title"], "design": e["design"], "tones": e["tones"],
            "harmonics": e["harmonics"],
            "feasible": s["feasible"], "fit": s.get("fit_16x8", 0),
            "same": s.get("same_keyboard"),
            "rect_best_diameter": s.get("rect_has_best_hex_diameter"),
            "ratio": e["ratio"],
            "cents": {p: round(1200 * log2(Fraction(p)), 1)
                      for p in e["points"]},
            "rect": keyboard(e, s.get("best_rect")),
            "hex": keyboard(e, s.get("best_hex")),
            "one": keyboard(e, one_row),
            "one_over": one.get("objective_over_best_rect"),
            "turned": p["symmetry_rect_to_hex"] is not None,
            "fast": {rule: {"feasible": f["feasible"],
                            "seconds": f["seconds"],
                            "rect": f["rect_matches_exact"],
                            "hex": f["hex_matches_exact"]}
                     for rule, f in e["fast"].items()},
            "exact_seconds": e["exact_seconds"],
        }
    return out


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Keyboard Surfaces Playground</title>
<style>
:root { --bg: #f3f2ed; --panel: #fcfcfa; --ink: #1f2a30; --dim: #5f6d74; --line: #d8dbd4;
  --key: #ffffff; --o0: #dcefeb; --o1: #f3e6cf; --o2: #e6dff0; --o3: #dfe9f5; --om: #f4dcdc;
  --edge: #8aa; --accent: #1f6f6b; }
@media (prefers-color-scheme: dark) {
  :root { --bg: #161b1e; --panel: #1e2529; --ink: #e6ebec; --dim: #9aa8ae; --line: #343e44;
    --key: #262d32; --o0: #1f403c; --o1: #45381f; --o2: #352c47; --o3: #24364d; --om: #4a2a2a;
    --edge: #567; --accent: #6cc5bf; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--ink);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1180px; margin: 0 auto; padding: 26px 18px 80px; }
h1 { font-size: 26px; margin: 0 0 8px; }
h2 { font-size: 18px; margin: 26px 0 8px; }
p { max-width: 760px; }
.dim { color: var(--dim); }
.controls { display: flex; gap: 16px; flex-wrap: wrap; margin: 16px 0; }
label { font-size: 13px; color: var(--dim); display: grid; gap: 4px; }
select { font: inherit; padding: 6px 8px; border-radius: 6px; border: 1px solid var(--line);
  background: var(--panel); color: var(--ink); }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 14px; margin: 12px 0; overflow-x: auto; }
svg text { font: 10px ui-monospace, Menlo, monospace; fill: var(--ink); text-anchor: middle; }
svg text.c { fill: var(--dim); font-size: 9px; }
.pad { fill: var(--key); stroke: var(--line); }
.hexk { stroke: var(--edge); }
table { border-collapse: collapse; font-size: 14px; }
th, td { text-align: left; padding: 4px 14px 4px 0; border-bottom: 1px solid var(--line); }
.legend span { display: inline-block; margin-right: 14px; font-size: 13px; color: var(--dim); }
.sw { display: inline-block; width: 12px; height: 12px; border-radius: 3px; vertical-align: -2px;
  margin-right: 4px; border: 1px solid var(--line); }
</style>
</head>
<body>
<main>
<h1>Keyboard Surfaces Playground</h1>
<p>This page shows the result of experiment KBD-009. For ten scales from five of Wilsonic's scale
designs I listed every harmonic-template keyboard in which 3/2 and 2/1 form a basis and every tone
is within 13¢ of a pitch grid, and then picked the best one for each of two surfaces: the 16 × 8 pads
of a LinnStrument 128, and the hexagons of Wilsonic's Gral view.</p>
<p>The run compared the two by template, and by that test they were different on all ten scales.
When I looked at the pairs I saw that on five scales the two are the same hexagonal layout turned by
a sixth of a circle or mirrored, so after the run I measured a third keyboard: the best hexagonal
layout, in whichever of its turned forms has the smallest box on the pads. That one is the third
choice in the menu below, and the table at the bottom says what it costs.</p>
<p class="dim">Choose a scale, and choose which of its keyboards to draw. The same keyboard is
drawn on both surfaces, so you can see what each one costs on the surface it was not chosen for.
Each key shows its ratio and its cents above the lowest tone. Colour marks the octave.</p>

<div class="controls">
  <label>Scale <select id="scale"></select></label>
  <label>Keyboard <select id="which">
    <option value="rect">Best for the 16 × 8 pads</option>
    <option value="hex">Best for hexagons</option>
    <option value="one">Best for hexagons, turned to suit the pads</option></select></label>
</div>

<div class="panel"><table id="facts"></table></div>

<h2>On 16 × 8 pads</h2>
<div class="panel" id="pads"></div>
<h2>On Wilsonic's hexagons</h2>
<div class="panel" id="hexes"></div>
<p class="legend"><span><i class="sw" style="background:var(--o0)"></i>the first octave</span><span><i class="sw" style="background:var(--o1)"></i>one octave up</span>
<span><i class="sw" style="background:var(--om)"></i>one octave down</span>
<span><i class="sw" style="background:var(--o2)"></i>two up</span>
<span>On the pads the octaves and the cents are counted from the lowest pad that sounds.</span></p>

<h2>All ten scales</h2>
<div class="panel"><table id="all"></table></div>
</main>
<script>
const DATA = __DATA__;
const $ = id => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return e;
}
function row(t, cells, head) {
  const tr = document.createElement('tr');
  cells.forEach(c => { const td = document.createElement(head ? 'th' : 'td'); td.textContent = c; tr.appendChild(td); });
  t.appendChild(tr);
}
const OCT = {'-2': 'var(--om)', '-1': 'var(--om)', '0': 'var(--o0)', '1': 'var(--o1)', '2': 'var(--o2)', '3': 'var(--o3)'};
function octFill(n) { return OCT[String(Math.max(-2, Math.min(3, n)))]; }

function cells(sc, kb, lo, hi) {
  const out = [];
  for (let n = lo; n <= hi; n++) for (const p in kb.positions) {
    if (p === '2') continue;
    const [x, y] = kb.positions[p];
    out.push({p, n, x: x + n * kb.octave[0], y: y + n * kb.octave[1],
      ratio: sc.ratio[p], cents: sc.cents[p] + 1200 * n});
  }
  return out;
}

function drawPads(sc, kb) {
  const host = $('pads'); host.textContent = '';
  const [cols, rows] = DATA.surface;
  const W = 68, H = 44, pad = 6;
  const svg = el('svg', {width: cols * W + 2 * pad, height: rows * H + 2 * pad, role: 'img',
    'aria-label': sc.title + ' on 16 by 8 pads'});
  for (let x = 0; x < cols; x++) for (let y = 0; y < rows; y++)
    svg.appendChild(el('rect', {class: 'pad', x: pad + x * W + 2, y: pad + (rows - 1 - y) * H + 2,
      width: W - 4, height: H - 4, rx: 6}));
  const [tx, ty] = kb.pads.shift;
  const seen = cells(sc, kb, -8, 8).filter(q => {
    const x = q.x + tx, y = q.y + ty;
    return x >= 0 && x < cols && y >= 0 && y < rows;
  });
  // count octaves and cents from the lowest tone on the pads
  const base = Math.min(...seen.map(q => q.cents));
  seen.forEach(q => {
    const x = q.x + tx, y = q.y + ty;
    q = Object.assign({}, q, {n: Math.floor((q.cents - base) / 1200 + 1e-9), cents: q.cents - base});
    const g = el('g', {transform: 'translate(' + (pad + x * W) + ',' + (pad + (rows - 1 - y) * H) + ')'});
    g.appendChild(el('rect', {x: 2, y: 2, width: W - 4, height: H - 4, rx: 6, fill: octFill(q.n), stroke: 'var(--edge)'}));
    const t = {x: W / 2, y: 19};
    if (q.ratio.length > 9) { t.textLength = W - 10; t.lengthAdjust = 'spacingAndGlyphs'; }
    g.appendChild(el('text', t, q.ratio));
    g.appendChild(el('text', {class: 'c', x: W / 2, y: 33}, q.cents.toFixed(0) + '¢'));
    g.appendChild(el('title', {}, q.ratio + ', ' + q.cents.toFixed(1) + '¢'));
    svg.appendChild(g);
  });
  host.appendChild(svg);
}

function drawHexes(sc, kb) {
  // Wilsonic's Gral view: column x + y, and a hexagon moves half a row
  // down for x and half a row up for y (TuningImp::transformGral2Hex).
  const host = $('hexes'); host.textContent = '';
  const S = 30, HW = 2 * S, HH = Math.sqrt(3) * S, pad = 10;
  const qs = cells(sc, kb, -1, 1).map(q => Object.assign(q, {cx: (q.x + q.y) * 0.75 * HW, cy: (q.x - q.y) * HH / 2}));
  const xs = qs.map(q => q.cx), ys = qs.map(q => q.cy);
  const x0 = Math.min(...xs) - S, y0 = Math.min(...ys) - HH / 2;
  const svg = el('svg', {width: Math.max(...xs) - x0 + S + 2 * pad, height: Math.max(...ys) - y0 + HH / 2 + 2 * pad,
    role: 'img', 'aria-label': sc.title + ' on hexagons'});
  const pts = [];
  for (let i = 0; i < 6; i++) pts.push((S * Math.cos(Math.PI / 3 * i)).toFixed(2) + ',' + (S * Math.sin(Math.PI / 3 * i)).toFixed(2));
  qs.forEach(q => {
    const g = el('g', {transform: 'translate(' + (pad + q.cx - x0) + ',' + (pad + q.cy - y0) + ')'});
    g.appendChild(el('polygon', {class: 'hexk', points: pts.join(' '), fill: octFill(q.n)}));
    const t = {x: 0, y: -1};
    if (q.ratio.length > 8) { t.textLength = HW - 16; t.lengthAdjust = 'spacingAndGlyphs'; }
    g.appendChild(el('text', t, q.ratio));
    g.appendChild(el('text', {class: 'c', x: 0, y: 11}, q.cents.toFixed(0) + '¢'));
    g.appendChild(el('title', {}, q.ratio + ', ' + q.cents.toFixed(1) + '¢'));
    svg.appendChild(g);
  });
  host.appendChild(svg);
}

function yes(v) { return v === null || v === undefined ? 'n/a' : v ? 'yes' : 'no'; }

function draw() {
  const sc = DATA.scales[$('scale').value];
  const kb = sc[$('which').value];
  const f = $('facts'); f.textContent = '';
  if (!kb) {
    $('pads').textContent = $('which').value === 'rect'
      ? 'No keyboard in the list fits 16 × 8 for this scale.' : 'The list is empty for this scale.';
    $('hexes').textContent = '';
    row(f, ['Keyboards in the complete list', sc.feasible]);
    row(f, ['Of those, fitting 16 × 8', sc.fit]);
    return;
  }
  row(f, ['Design', sc.design]);
  row(f, ['Tones', sc.tones]);
  row(f, ['Keyboards in the complete list', sc.feasible + ' (' + sc.fit + ' fit 16 × 8)']);
  row(f, ['Template', sc.harmonics.map((h, i) => (h === '2' ? '2/1' : h) + ' (' + kb.template[i].join(',') + ')').join('   ')]);
  row(f, ['One-octave box', kb.width + ' × ' + kb.height + (kb.fits ? '' : ', which does not fit 16 × 8')]);
  row(f, ['Complete octaves on the pads', kb.pads.complete + ' (' + kb.pads.tones + ' tones on pads)']);
  row(f, ['Largest hexagon distance between two tones', kb.hex_diameter]);
  row(f, ['Best for pads and best for hexagons are the same layout, turned', yes(sc.turned)]);
  row(f, ['Box of the turned hexagonal keyboard over the best box', sc.one_over ? ((sc.one_over - 1) * 100).toFixed(2) + '% larger' : 'n/a']);
  drawPads(sc, kb); drawHexes(sc, kb);
}

function drawAll() {
  const t = $('all');
  row(t, ['Scale', 'Tones', 'In list', 'Fit 16 × 8', 'Best box', 'Octaves on pads', 'Same layout, turned', 'Cost of one keyboard',
    'Fast rules that find the best box', 'List time'], true);
  for (const name in DATA.scales) {
    const s = DATA.scales[name];
    const found = Object.keys(s.fast).filter(r => s.fast[r].rect).join(', ') || 'none';
    row(t, [s.title, s.tones, s.feasible, s.fit, s.rect ? s.rect.width + ' × ' + s.rect.height : 'none',
      s.rect ? s.rect.pads.complete : 'n/a', yes(s.turned),
      s.one_over ? '+' + ((s.one_over - 1) * 100).toFixed(2) + '%' : 'n/a', found, s.exact_seconds + ' s']);
  }
}

for (const name in DATA.scales) {
  const o = document.createElement('option'); o.value = name; o.textContent = DATA.scales[name].title;
  $('scale').appendChild(o);
}
$('scale').addEventListener('change', draw);
$('which').addEventListener('change', draw);
draw(); drawAll();
</script>
</body>
</html>
"""


def load_data() -> dict:
    return page_data(json.loads(k.RESULTS.read_text()),
                     json.loads(POSTHOC.read_text()))


def build() -> str:
    return HTML.replace("__DATA__", json.dumps(load_data(),
                                               separators=(",", ":")))


def main() -> None:
    OUT.write_text(build())
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    sys.exit(main())
