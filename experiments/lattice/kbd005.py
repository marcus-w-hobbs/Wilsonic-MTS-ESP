#!/usr/bin/env python3.12
"""KBD-005: every basis + 13 cent template inside a cap, scored exactly.

KBD-004's arm B searched for an eikosany template chosen for the subsets
and proved nothing: six five-minute searches ended where they started.
This run replaces the search with an enumeration. It lists every
harmonic template that

  * keeps every tone of the eikosany window within CAP keys of the
    origin in each direction,
  * has 3/2 and 2/1 as a basis (determinant +-1),
  * lies within 13 cents of a regular pitch grid, exactly as gral states
    it (integer grid steps in hundredths of a cent, cents rounded to
    hundredths), and
  * obeys gral's increasing-pitch rule in the eikosany's window,

and scores each one with KBD-004's objective (every subset in its best
octave window). The best of a complete list is the optimum, with no
bound to argue about.

How the list is made complete. Templates are built one harmonic at a
time, 2/1 first and 3/2 second. A partial template is kept only while a
real-valued grid step g still exists that satisfies every condition
already decidable: for two tones p < q whose difference involves only
assigned harmonics, the keys differ by a known vector d, so
|g.d - cents(q/p)| <= 2T and |d| <= 2 CAP (with T and CAP in place of
2T and 2 CAP when p is the origin). These are necessary conditions, so
nothing feasible is pruned. The feasible g form a convex polygon that is
clipped as harmonics are added. T is widened by 0.006 cents here to
cover gral's rounding; the exact integer test is applied to every
complete template afterwards.

Pure Python, no solver and no third-party imports.

    python3.12 kbd005.py

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from fractions import Fraction
from math import ceil, floor, log2
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd001 as k1  # noqa: E402
import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402

RESULTS = HERE / "results" / "kbd005.json"
KBD002 = HERE / "results" / "kbd002.json"
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = k2.SEEDSETS
CAP = k4.CAP                 # 12 keys each way, as in KBD-004
TOL = 13                     # cents
R = 100                      # gral's rounding factor
G_MAX = 1200.0               # gral bounds each grid step by 1200 cents
SLACK = 0.006                # covers rounding of cents to 1/R
EPS = 1e-9
TOP_N = 25


# ---------------------------------------------------------------------------
# convex polygon of feasible grid steps
# ---------------------------------------------------------------------------


def clip(poly, a, b, c):
    """Keep the part of a convex polygon where a*gx + b*gy <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp = a * p[0] + b * p[1] - c
        fq = a * q[0] + b * q[1] - c
        if fp <= EPS:
            out.append(p)
        if (fp < -EPS and fq > EPS) or (fp > EPS and fq < -EPS):
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def clip_strip(poly, d, centre, tol):
    """Keep g with |g.d - centre| <= tol."""
    poly = clip(poly, d[0], d[1], centre + tol)
    if poly:
        poly = clip(poly, -d[0], -d[1], tol - centre)
    return poly


def reaches(poly, d, centre, tol) -> bool:
    """Could some g in the polygon satisfy |g.d - centre| <= tol?"""
    lo = hi = None
    for gx, gy in poly:
        v = gx * d[0] + gy * d[1]
        if lo is None or v < lo:
            lo = v
        if hi is None or v > hi:
            hi = v
    return lo <= centre + tol + EPS and hi >= centre - tol - EPS


# ---------------------------------------------------------------------------
# enumeration
# ---------------------------------------------------------------------------


def conditions(points, harmonics, cap, tol):
    """One condition per distinct difference of two points: the exponent
    difference, the pitch difference in cents, the tolerance and the key
    distance allowed. A difference from the origin is the tone itself."""
    exps = {p: k2.exponents(p, harmonics) for p in points}
    pts = sorted(points)
    best = {}
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            d = tuple(b - a for a, b in zip(exps[p], exps[q]))
            origin = p == 1
            c = (1200 * log2(q / p), (1 if origin else 2) * (tol + SLACK),
                 (1 if origin else 2) * cap)
            old = best.get(d)
            if old is None or c[1] < old[1]:
                best[d] = c
    return [(d,) + c for d, c in best.items()]


def tied(points, harmonics) -> dict:
    """Harmonics that only ever appear with the same exponent as an
    earlier one (13 and 29 inside 377). The later one is put at (0, 0):
    only the sum of the two vectors reaches any key."""
    exps = [k2.exponents(p, harmonics) for p in points]
    out = {}
    for j in range(len(harmonics)):
        for i in range(1, j):
            if i not in out and all(e[i] == e[j] for e in exps):
                out[j] = i
                break
    return out


def enumerate_templates(points, harmonics, cap=CAP, tol=TOL, basis=True):
    """Every integer template that passes the real-valued conditions.
    Yields tuples of (x, y) per harmonic, in the order of `harmonics`."""
    nh = len(harmonics)
    conds = conditions(points, harmonics, cap, tol)
    zero = tied(points, harmonics)
    i_oct = harmonics.index(k2.OCTAVE)
    i_fifth = harmonics.index(k2.FIFTH) if k2.FIFTH in harmonics else None
    order = [i_oct] + ([i_fifth] if i_fifth is not None else []) + [
        i for i in range(nh) if i not in (i_oct, i_fifth) and i not in zero]

    start_poly = [(0.0, 0.0), (G_MAX, 0.0), (G_MAX, G_MAX), (0.0, G_MAX)]
    A = [None] * nh
    for j in zero:
        A[j] = (0, 0)

    # conditions that become decidable when each harmonic is assigned
    plan = []
    done = set(zero)
    for h in order:
        done.add(h)
        new = [c for c in conds if c[0][h] != 0
               and all(e == 0 or j in done for j, e in enumerate(c[0]))]
        if not new:
            raise ValueError(f"harmonic {harmonics[h]} is never decidable")
        gen = min(new, key=lambda c: (abs(c[0][h]), c[3], c[2]))
        plan.append((h, gen, new))

    def walk(level, poly):
        if level == len(plan):
            yield tuple(A)
            return
        h, gen, new = plan[level]
        d, centre, gtol, gcap = gen
        coef = d[h]
        kx = sum(e * A[j][0] for j, e in enumerate(d) if e and j != h)
        ky = sum(e * A[j][1] for j, e in enumerate(d) if e and j != h)
        for wx in range(-gcap, gcap + 1):
            if (wx - kx) % coef:
                continue
            for wy in range(-gcap, gcap + 1):
                if (wy - ky) % coef:
                    continue
                if not reaches(poly, (wx, wy), centre, gtol):
                    continue
                A[h] = ((wx - kx) // coef, (wy - ky) // coef)
                if basis and h == i_fifth:
                    o, f = A[i_oct], A[h]
                    if abs(f[0] * o[1] - f[1] * o[0]) != 1:
                        continue
                p2 = poly
                for d2, c2, t2, cap2 in new:
                    vx = sum(e * A[j][0] for j, e in enumerate(d2) if e)
                    vy = sum(e * A[j][1] for j, e in enumerate(d2) if e)
                    if abs(vx) > cap2 or abs(vy) > cap2:
                        p2 = None
                        break
                    p2 = clip_strip(p2, (vx, vy), c2, t2)
                    if not p2:
                        break
                if p2:
                    yield from walk(level + 1, p2)
        A[h] = None

    yield from walk(0, start_poly)


# ---------------------------------------------------------------------------
# exact tests on a complete template
# ---------------------------------------------------------------------------


def gral_grid(positions, tol=TOL):
    """gral's pitch-grid constraint, exactly: integer steps (gx, gy) in
    [0, 1200 R] with |gx x + gy y - round(R cents)| <= R tol for every
    point. Returns one such pair, or None."""
    rows = [(x, y, round(R * 1200 * log2(Fraction(p))))
            for p, (x, y) in positions.items()]
    lim = R * tol
    top = round(R * G_MAX)
    # real-valued polygon first, to bound gx
    poly = [(0.0, 0.0), (float(top), 0.0), (float(top), float(top)),
            (0.0, float(top))]
    for x, y, c in rows:
        if (x, y) == (0, 0):
            if abs(c) > lim:
                return None
            continue
        poly = clip_strip(poly, (x, y), c, lim + 0.5)
        if not poly:
            return None
    lo = max(0, floor(min(p[0] for p in poly)) - 1)
    hi = min(top, ceil(max(p[0] for p in poly)) + 1)
    for gx in range(lo, hi + 1):
        ylo, yhi = 0, top
        ok = True
        for x, y, c in rows:
            a, b = c - lim - gx * x, c + lim - gx * x     # a <= gy*y <= b
            if y == 0:
                if a > 0 or b < 0:
                    ok = False
                    break
            elif y > 0:
                ylo = max(ylo, -((-a) // y))
                yhi = min(yhi, b // y)
            else:
                ylo = max(ylo, ceil_div(b, y))
                yhi = min(yhi, floor_div(a, y))
            if ylo > yhi:
                ok = False
                break
        if ok:
            return (gx, ylo)
    return None


def ceil_div(a: int, b: int) -> int:
    return -((-a) // b)


def floor_div(a: int, b: int) -> int:
    return a // b


def two_octave_violations(positions, octave) -> int:
    """gral's rule over the eikosany's window and the octave above it,
    which is the rule KBD-004's arm B imposed."""
    keys = []
    for p, (x, y) in positions.items():
        f = Fraction(p)
        if f == 2:
            continue
        keys.append((f, x, y))
        keys.append((2 * f, x + octave[0], y + octave[1]))
    keys.sort()
    bad = 0
    for i, (_, xa, ya) in enumerate(keys):
        for _, xb, yb in keys[i + 1:]:
            if (xa, ya) == (xb, yb):
                bad += 1
            elif ya == yb and not xa < xb:
                bad += 1
            elif xa == xb and not ya < yb:
                bad += 1
    return bad


def assess(seeds, top, harmonics, template) -> dict | None:
    """None unless the template is in KBD-002's feasible set (within the
    cap): increasing pitch in the window and gral's exact grid."""
    m = k2.measure(template, harmonics, top["points"])
    if not m["feasible"]:
        return None
    g = gral_grid(m["positions"])
    if g is None:
        return None
    octave = k4.octave_of(m)
    two = two_octave_violations(m["positions"], octave)
    row = {
        "template": [list(t) for t in template],
        "gral_objective": m["gral_objective"],
        "width": m["width"], "height": m["height"],
        "grid_steps_cents": [g[0] / R, g[1] / R],
        "two_octave_violations": two,
        "periodic_violations": m["periodic_violations"],
        "hnf": m["hnf"],
    }
    if two == 0:
        w = k4.window_table(seeds, top, m["positions"], octave)
        row["subset_objective"] = w["subset_objective"]
        row["objective"] = round(
            w["subset_objective"]
            + k4.EIKOSANY_WEIGHT * k4.eikosany_span(m), 6)
        row["summary"] = w["summary"]
    return row


def run(seeds, top=None) -> dict:
    top = top or k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    t0 = time.time()
    passed = 0
    rows = []
    for template in enumerate_templates(top["points"], harmonics):
        passed += 1
        row = assess(seeds, top, harmonics, template)
        if row:
            rows.append(row)
    rows.sort(key=lambda r: (r["gral_objective"], r["template"]))
    digest = hashlib.sha256(json.dumps(
        [r["template"] for r in rows]).encode()).hexdigest()
    valid = sorted((r for r in rows if "objective" in r),
                   key=lambda r: (r["objective"], r["template"]))
    clean = [r for r in valid if r["periodic_violations"] == 0]
    return {
        "harmonics": [str(h) for h in harmonics],
        "seconds": round(time.time() - t0, 1),
        "passed_real_conditions": passed,
        "feasible": len(rows),
        "feasible_sha256": digest,
        "two_octave_valid": len(valid),
        "clean_at_three_octaves": len(clean),
        "smallest_gral_objective": rows[0] if rows else None,
        "best": valid[0] if valid else None,
        "best_clean": clean[0] if clean else None,
        "top": [{k: v for k, v in r.items() if k != "summary"}
                for r in valid[:TOP_N]],
        "objectives": [r["objective"] for r in valid],
    }


def compare(entry, kbd002_case, seeds) -> dict:
    """KBD-002's keyboard for the same constraints, scored the same way,
    and where it stands in the complete list."""
    top = k2.top_level(seeds)
    m = kbd002_case["measure"]
    w = k4.window_table(seeds, top, m["positions"], k4.octave_of(m))
    obj = round(w["subset_objective"]
                + k4.EIKOSANY_WEIGHT * k4.eikosany_span(m), 6)
    return {
        "kbd002_gral_objective": kbd002_case["solver"]["objective"],
        "kbd002_objective": obj,
        "kbd002_summary": w["summary"],
        "rank_of_kbd002": 1 + sum(o < obj - 1e-9
                                  for o in entry["objectives"]),
        "gral_optimum_reproduced": (
            entry["smallest_gral_objective"] is not None
            and abs(entry["smallest_gral_objective"]["gral_objective"]
                    - kbd002_case["solver"]["objective"]) < 1e-6),
    }


def best_case(seeds, best) -> dict:
    """The winning template in the shape KBD-002 and KBD-004 use for a
    case, so the viewer page can draw it."""
    top = k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    m = k2.measure([tuple(t) for t in best["template"]], harmonics,
                   top["points"])
    case = {"basis": True, "pitch_grid_tol": TOL,
            "solver": {"status": "ENUMERATED",
                       "objective": best["objective"],
                       "grid_steps_cents": {"x": best["grid_steps_cents"][0],
                                            "y": best["grid_steps_cents"][1]}},
            "measure": m,
            "subsets": k2.subset_table(seeds, top, m["positions"]),
            "windows": k4.window_table(seeds, top, m["positions"],
                                       k4.octave_of(m))}
    case["same_family_as_wilson"] = k2.wilson_family(case)
    return case


def main() -> None:
    kbd002 = json.loads(KBD002.read_text())
    out = {"experiment": "KBD-005", "experiment_version": EXPERIMENT_VERSION,
           "scorer": None,
           "params": {"cap": CAP, "tol_cents": TOL, "rounding": R,
                      "slack_cents": SLACK, "y_weight": k4.Y_WEIGHT,
                      "eikosany_weight": k4.EIKOSANY_WEIGHT},
           "seedsets": {}}
    for name, seeds in SEEDSETS.items():
        entry = run(seeds)
        entry["seeds"] = list(seeds)
        case = kbd002["arm_b"][name]["cases"]["basis_grid13"]
        entry["against_kbd002"] = compare(entry, case, seeds)
        if entry["harmonics"] == [str(h) for h in k1.HARMONICS]:
            wil = [list(h) for h in k1.hnf2(k1.WILSON_TEMPLATE)]
            for key in ("best", "best_clean"):
                if entry[key]:
                    entry[key]["ervs_family"] = entry[key]["hnf"] == wil
        if entry["best"]:
            entry["best_case"] = best_case(seeds, entry["best"])
        out["seedsets"][name] = entry
        b = entry["best"] or {}
        print(name, entry["seconds"], "s", entry["passed_real_conditions"],
              entry["feasible"], entry["two_octave_valid"],
              entry["clean_at_three_octaves"], "best", b.get("objective"),
              b.get("template"), entry["against_kbd002"]["kbd002_objective"],
              "rank", entry["against_kbd002"]["rank_of_kbd002"],
              "gral ok", entry["against_kbd002"]["gral_optimum_reproduced"],
              flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
