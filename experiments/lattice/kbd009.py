#!/usr/bin/env python3.12
"""KBD-009: harmonic-template keyboards for other scale designs, on a
rectangular grid and on Wilsonic's hexagons.

KBD-001 to KBD-008 used one kind of scale, the eikosany. Marcus's goal
is a generalized keyboard for every scale design, on a rectangular
surface (he has a LinnStrument 128, 16 columns by 8 rows) and on the
hexagons Wilsonic draws. This run asks three things of ten scales from
five designs.

1. Does the method hold? For each scale, the complete list of templates
   with 3/2 and 2/1 a basis and every tone within 13 cents of a pitch
   grid, inside a 12-key cap (KBD-005's enumerator, with the grid bounds
   of gral 5b77ee5).

2. Do the two surfaces want the same keyboard? Marcus's rule is: basis
   and grid required, smallest footprint breaks ties.
   Rectangular: gral's box objective (width + 1.01 height + 1e-4 times
   the summed key distances), among templates whose one-octave box fits
   16 x 8.
   Hexagonal: Wilsonic rotates its Gral view, so a box means little
   there. I use the largest hexagon distance between two tones of the
   scale, then the summed hexagon distances. The six neighbours are
   those of TuningImp::transformGral2Hex: (1,0), (0,1), (1,-1) and
   their opposites.

3. Can the plugin find it without a search? A fast mapper: choose the
   key vectors of 2/1 and 3/2, which fixes the pitch grid exactly, then
   put every other harmonic on a key whose grid pitch is within the
   tolerance of it. Two rules for which key: nearest in pitch, or
   nearest to the origin. A third rule lets the grid float: it takes
   every key within twice the tolerance and tests each combination
   exactly. The results are set against the complete list.

Pure Python, no solver and no third-party imports.

    python3.12 kbd009.py

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from fractions import Fraction
from itertools import combinations
from itertools import product as iproduct
from math import log2
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd008 as k8  # noqa: E402

RESULTS = HERE / "results" / "kbd009.json"
EXPERIMENT_VERSION = "1.0.0"
TOL = k5.TOL
CAP = k5.CAP
R = k5.R
SURFACE = (16, 8)            # LinnStrument 128: columns, rows
TOP_N = 10
HEX = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1))

F = Fraction


def reduce_octave(r: Fraction) -> Fraction:
    while r >= 2:
        r /= 2
    while r < 1:
        r *= 2
    return r


def product(xs) -> Fraction:
    out = F(1)
    for x in xs:
        out *= x
    return out


def cps(seeds, k) -> list:
    return [product(c) for c in combinations(seeds, k)]


def euler_genus(seeds) -> list:
    return [product(c) for k in range(len(seeds) + 1)
            for c in combinations(seeds, k)]


def diamond(seeds) -> list:
    return [F(a, b) for a in seeds for b in seeds]


def tritriadic(mediant, dominant) -> list:
    """Three triads 1 : mediant : dominant on the subdominant, the tonic
    and the dominant."""
    return [root * part for root in (1 / dominant, F(1), dominant)
            for part in (F(1), mediant, dominant)]


PARTCH_43 = """1/1 81/80 33/32 21/20 16/15 12/11 11/10 10/9 9/8 8/7 7/6
32/27 6/5 11/9 5/4 14/11 9/7 21/16 4/3 27/20 11/8 7/5 10/7 16/11 40/27 3/2
32/21 14/9 11/7 8/5 18/11 5/3 27/16 12/7 7/4 16/9 9/5 20/11 11/6 15/8
40/21 64/33 160/81""".split()

SCALES = {
    "hexany_1_3_5_7": ("Combination Product Sets", "Hexany 1·3·5·7",
                       cps((1, 3, 5, 7), 2)),
    "dekany_1_3_5_7_9": ("Combination Product Sets", "Dekany 1·3·5·7·9 (2 of 5)",
                         cps((1, 3, 5, 7, 9), 2)),
    "eikosany_canonical": ("Combination Product Sets",
                           "Eikosany 1·3·5·7·9·11",
                           cps((1, 3, 5, 7, 9, 11), 3)),
    "eikosany_flagship": ("Combination Product Sets",
                          "Eikosany 1·7·9·11·15·29",
                          cps((1, 7, 9, 11, 15, 29), 3)),
    "eikosany_marcus": ("Combination Product Sets",
                        "Eikosany 1·45·135·225·19·377",
                        cps((1, 45, 135, 225, 19, 377), 3)),
    "euler_genus_1_3_5_7_9_11": ("Euler Genus 6", "Euler genus 1·3·5·7·9·11",
                                 euler_genus((1, 3, 5, 7, 9, 11))),
    "diamond_1_3_5_7": ("Diamonds", "Tetradic diamond 1·3·5·7",
                        diamond((1, 3, 5, 7))),
    "diamond_1_3_5_7_9_11": ("Diamonds", "Hexadic diamond 1·3·5·7·9·11",
                             diamond((1, 3, 5, 7, 9, 11))),
    "partch_43": ("Partch", "Partch's 43 tones",
                  [F(s) for s in PARTCH_43]),
    "tritriadic_4_5_6": ("Tritriadic", "Tritriadic, mediant 5/4, dominant 3/2",
                         tritriadic(F(5, 4), F(3, 2))),
}


def scale_points(tones) -> dict:
    """Octave-reduce, drop duplicates, put the lowest tone on 1/1 and
    add 2/1. `ratio` gives each point's ratio in the scale as written."""
    reduced = sorted({reduce_octave(F(t)) for t in tones})
    low = reduced[0]
    points = sorted({reduce_octave(t / low) for t in reduced})
    ratio = {p: reduce_octave(p * low) for p in points}
    return {"points": tuple(points) + (F(2),), "low": low,
            "ratio": {str(p): str(r) for p, r in ratio.items()} | {"2": "2/1"}}


# ---------------------------------------------------------------------------
# measures
# ---------------------------------------------------------------------------


def hex_distance(a, b) -> int:
    dx, dy = b[0] - a[0], b[1] - a[1]
    return abs(dx) + abs(dy) if dx * dy >= 0 else max(abs(dx), abs(dy))


def hex_measure(keys) -> tuple[int, int]:
    """(largest, summed) hexagon distance over all pairs of keys."""
    keys = list(keys)
    ds = [hex_distance(a, b) for i, a in enumerate(keys) for b in keys[i + 1:]]
    return (max(ds), sum(ds)) if ds else (0, 0)


def fits(width, height, surface=SURFACE) -> bool:
    return width <= surface[0] and height <= surface[1]


def octaves_on_surface(positions, octave, surface=SURFACE) -> int:
    """Most complete octaves of the scale (without the 2/1 key, which is
    the next octave's 1/1) on the rectangle, over every translation."""
    pts = [tuple(xy) for p, xy in positions.items() if p != "2"]
    cols, rows = surface
    best = 0
    span = range(-8, 9)
    shifted = [[(x + n * octave[0], y + n * octave[1]) for x, y in pts]
               for n in span]
    xs = [x for o in shifted for x, _ in o]
    ys = [y for o in shifted for _, y in o]
    for tx in range(-max(xs), cols - min(xs)):
        for ty in range(-max(ys), rows - min(ys)):
            n = sum(all(0 <= x + tx < cols and 0 <= y + ty < rows
                        for x, y in o) for o in shifted)
            best = max(best, n)
    return best


def assess(points, harmonics, template, model) -> dict | None:
    """A template's row, or None unless pitch is increasing, the exact
    grid of gral 5b77ee5 holds, and it is valid over two octaves."""
    m = k2.measure(template, harmonics, points)
    if not m["feasible"]:
        return None
    if k8.grid(m["positions"], TOL, *model) is None:
        return None
    octave = k4.octave_of(m)
    if k5.two_octave_violations(m["positions"], octave):
        return None
    hd, hs = hex_measure(m["positions"].values())
    return {"template": [list(t) for t in template],
            "octave": list(octave),
            "gral_objective": m["gral_objective"],
            "width": m["width"], "height": m["height"],
            "fits": fits(m["width"], m["height"]),
            "hex_diameter": hd, "hex_sum": hs,
            "max_residual_cents": m["grid_fit"]["max_residual_cents"]}


def rect_key(r):
    return (r["gral_objective"], r["template"])


def hex_key(r):
    return (r["hex_diameter"], r["hex_sum"], r["template"])


def transpose(template) -> list:
    return [[y, x] for x, y in template]


def same_keyboard(a, b) -> bool:
    return a["template"] == b["template"] or a["template"] == transpose(
        b["template"])


def digest(rows) -> str:
    listed = sorted(rows, key=lambda r: (r["gral_objective"], r["template"]))
    return hashlib.sha256(json.dumps(
        [r["template"] for r in listed]).encode()).hexdigest()


# ---------------------------------------------------------------------------
# the complete list
# ---------------------------------------------------------------------------


def exact_list(points, harmonics) -> list:
    model = k8.models(points)["new"]
    saved = k5.G_MAX
    k5.G_MAX = model[0] / R
    try:
        templates = list(k5.enumerate_templates(points, harmonics))
    finally:
        k5.G_MAX = saved
    rows = []
    for template in templates:
        r = assess(points, harmonics, template, model)
        if r:
            rows.append(r)
    return rows


def surfaces(rows, positions_of) -> dict:
    """The best keyboard for each surface and how they compare."""
    if not rows:
        return {"feasible": 0}
    fitting = [r for r in rows if r["fits"]]
    best_hex = min(rows, key=hex_key)
    out = {"feasible": len(rows), "fit_16x8": len(fitting),
           "best_hex": best_hex,
           "top_hex": sorted(rows, key=hex_key)[:TOP_N]}
    if not fitting:
        out["best_rect"] = None
        return out
    best_rect = min(fitting, key=rect_key)
    best_rect = dict(best_rect, octaves_on_16x8=octaves_on_surface(
        positions_of(best_rect), best_rect["octave"]))
    out["best_rect"] = best_rect
    out["top_rect"] = sorted(fitting, key=rect_key)[:TOP_N]
    hx = (best_hex["hex_diameter"], best_hex["hex_sum"])
    out["same_keyboard"] = same_keyboard(best_rect, best_hex)
    out["rect_has_best_hex_diameter"] = (
        best_rect["hex_diameter"] == best_hex["hex_diameter"])
    out["rect_has_best_hex_measure"] = (
        (best_rect["hex_diameter"], best_rect["hex_sum"]) == hx)
    out["rect_rank_on_hex"] = 1 + sum(
        (r["hex_diameter"], r["hex_sum"])
        < (best_rect["hex_diameter"], best_rect["hex_sum"]) for r in rows)
    out["hex_fits_16x8"] = best_hex["fits"]
    out["hex_rank_on_rect"] = (1 + sum(
        r["gral_objective"] < best_hex["gral_objective"] for r in fitting)
        if best_hex["fits"] else None)
    out["hex_objective_over_best"] = round(
        best_hex["gral_objective"] / best_rect["gral_objective"], 4)
    return out


# ---------------------------------------------------------------------------
# the fast mapper
# ---------------------------------------------------------------------------


def grid_from_basis(octave, fifth):
    """The grid steps (cents per key in x and y) that put 2/1 and 3/2
    exactly on their keys, or None if the two keys do not form a basis
    or a step is not positive."""
    (ox, oy), (fx, fy) = octave, fifth
    det = ox * fy - oy * fx
    if abs(det) != 1:
        return None
    co, cf = 1200.0, 1200 * log2(1.5)
    gx = (co * fy - cf * oy) / det
    gy = (cf * ox - co * fx) / det
    if gx <= 0 or gy <= 0:
        return None
    return gx, gy


def place_harmonic(cents, g, rule, cap=CAP, tol=TOL):
    """A key within the cap whose grid pitch is within tol of `cents`.
    rule 'pitch': the nearest in pitch. rule 'key': the nearest to the
    origin, then the nearest in pitch."""
    gx, gy = g
    best = None
    for x in range(-cap, cap + 1):
        y0 = round((cents - gx * x) / gy)
        for y in (y0 - 1, y0, y0 + 1):
            if abs(y) > cap:
                continue
            err = abs(gx * x + gy * y - cents)
            if err > tol:
                continue
            key = ((err, abs(x) + abs(y)) if rule == "pitch"
                   else (abs(x) + abs(y), err)) + (x, y)
            if best is None or key < best:
                best = key
    return None if best is None else (best[-2], best[-1])


def keys_near(cents, g, window, cap=CAP) -> list:
    """Every key within the cap whose grid pitch is within `window` of
    `cents`."""
    gx, gy = g
    out = []
    for x in range(-cap, cap + 1):
        y0 = round((cents - gx * x) / gy)
        reach = int(window / gy) + 1
        for y in range(y0 - reach, y0 + reach + 1):
            if abs(y) <= cap and abs(gx * x + gy * y - cents) <= window:
                out.append((x, y))
    return out


FLOAT_WINDOW = 2 * TOL       # cents, for the 'float' rule


def fast_templates(points, harmonics, rule, cap=CAP):
    """Templates from every choice of the keys of 2/1 and 3/2. Rules
    'pitch' and 'key' give one template per choice. Rule 'float' gives
    every combination of keys within FLOAT_WINDOW of each harmonic on
    the pure-fifth grid, and leaves the grid to the exact test."""
    zero = k5.tied(points, harmonics)
    i_oct = harmonics.index(k2.OCTAVE)
    i_fifth = harmonics.index(k2.FIFTH)
    others = [i for i in range(len(harmonics))
              if i not in (i_oct, i_fifth) and i not in zero]
    cents = [1200 * log2(h) for h in harmonics]
    rng = range(-cap, cap + 1)
    for ox in rng:
        for oy in rng:
            for fx in rng:
                for fy in rng:
                    g = grid_from_basis((ox, oy), (fx, fy))
                    if g is None:
                        continue
                    A = [None] * len(harmonics)
                    A[i_oct], A[i_fifth] = (ox, oy), (fx, fy)
                    for j in zero:
                        A[j] = (0, 0)
                    if rule == "float":
                        if max(g) > 1200 + TOL:
                            continue
                        options = [keys_near(cents[j], g, FLOAT_WINDOW, cap)
                                   for j in others]
                        if all(options):
                            for combo in iproduct(*options):
                                for j, key in zip(others, combo):
                                    A[j] = key
                                yield tuple(A)
                        continue
                    for j in others:
                        A[j] = place_harmonic(cents[j], g, rule, cap)
                        if A[j] is None:
                            break
                    else:
                        yield tuple(A)


def fast_run(points, harmonics, rule, exact_rows) -> dict:
    model = k8.models(points)["new"]
    t0 = time.time()
    seen = set()
    rows = []
    tried = 0
    for template in fast_templates(points, harmonics, rule):
        tried += 1
        if template in seen:
            continue
        seen.add(template)
        r = assess(points, harmonics, template, model)
        if r:
            rows.append(r)
    seconds = round(time.time() - t0, 1)
    listed = {json.dumps(r["template"]) for r in exact_rows}
    out = {"rule": rule, "templates": tried, "distinct": len(seen),
           "feasible": len(rows), "seconds": seconds,
           "outside_exact_list": sum(json.dumps(r["template"]) not in listed
                                     for r in rows)}
    fitting = [r for r in rows if r["fits"]]
    exact_fit = [r for r in exact_rows if r["fits"]]
    if fitting and exact_fit:
        b, e = min(fitting, key=rect_key), min(exact_fit, key=rect_key)
        out["best_rect"] = b
        out["rect_matches_exact"] = (
            b["gral_objective"] == e["gral_objective"])
        out["rect_objective_over_exact"] = round(
            b["gral_objective"] / e["gral_objective"], 4)
    else:
        out["best_rect"] = None
        out["rect_matches_exact"] = None if not exact_fit else False
    if rows and exact_rows:
        b, e = min(rows, key=hex_key), min(exact_rows, key=hex_key)
        out["best_hex"] = b
        out["hex_matches_exact"] = (
            (b["hex_diameter"], b["hex_sum"])
            == (e["hex_diameter"], e["hex_sum"]))
        out["hex_diameter_over_exact"] = b["hex_diameter"] - e["hex_diameter"]
    else:
        out["best_hex"] = None
        out["hex_matches_exact"] = None if not exact_rows else False
    return out


# ---------------------------------------------------------------------------


def run_scale(name) -> dict:
    design, title, tones = SCALES[name]
    sp = scale_points(tones)
    points = sp["points"]
    harmonics = k2.harmonics_of(points)
    out = {"design": design, "title": title,
           "tones": len(points) - 1,
           "points": [str(p) for p in points], "ratio": sp["ratio"],
           "low": str(sp["low"]),
           "harmonics": [str(h) for h in harmonics],
           "smallest_step_cents": round(min(
               1200 * log2(b / a) for a, b in zip(points, points[1:])), 3)}
    t0 = time.time()
    rows = exact_list(points, harmonics)
    out["exact_seconds"] = round(time.time() - t0, 1)
    out["exact_sha256"] = digest(rows)

    def positions_of(r):
        pos = k2.place([tuple(t) for t in r["template"]], harmonics, points)
        return {str(p): list(xy) for p, xy in pos.items()}

    out["surfaces"] = surfaces(rows, positions_of)
    for key in ("best_rect", "best_hex"):
        r = out["surfaces"].get(key)
        if r:
            r["positions"] = positions_of(r)
    out["fast"] = {rule: fast_run(points, harmonics, rule, rows)
                   for rule in ("pitch", "key", "float")}
    return out


def main() -> None:
    out = {"experiment": "KBD-009", "experiment_version": EXPERIMENT_VERSION,
           "scorer": None, "gral_commit": k8.NEW_COMMIT,
           "tolerance_cents": TOL, "cap": CAP, "surface": list(SURFACE),
           "hex_neighbours": [list(v) for v in HEX], "scales": {}}
    if RESULTS.exists():
        out["scales"] = json.loads(RESULTS.read_text()).get("scales", {})
    for name in SCALES:
        if name in out["scales"]:
            continue
        e = run_scale(name)
        out["scales"][name] = e
        s = e["surfaces"]
        br, bh = s.get("best_rect"), s.get("best_hex")
        print(name, e["tones"], "tones", e["exact_seconds"], "s",
              "feasible", s["feasible"], "fit", s.get("fit_16x8"),
              "rect", br and (br["template"], f"{br['width']}x{br['height']}",
                              br["gral_objective"], br["octaves_on_16x8"]),
              "hex", bh and (bh["template"], bh["hex_diameter"],
                             bh["hex_sum"]),
              "same", s.get("same_keyboard"),
              "rect has best hex diameter",
              s.get("rect_has_best_hex_diameter"),
              {rule: (f["feasible"], f["seconds"], f["rect_matches_exact"],
                      f["hex_matches_exact"])
               for rule, f in e["fast"].items()}, flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
