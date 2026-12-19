"""KBD-001 — box-opt on the eikosany (harmonic-template keyboard mapping).

Pre-registered in LOG.md 2026-12-17 BEFORE the run. Runs Naren Ratan's
`box-opt` model (github.com/narenratan/gral, MIT, commit GRAL_COMMIT) on
the canonical 1.3.5.7.9.11 eikosany with the 1.3.5 tonic, and compares
the template it returns with Erv Wilson's fig-24 D'Alessandro template.

A harmonic template gives an integer key position (x, y) to 2/1 and to
each octave-reduced harmonic (3/2, 5/4, 7/4, 11/8). A tone is placed at
the sum of the positions of its factors.

Everything except `solve()` is pure Python with no third-party imports,
so the test suite can re-derive every number in the receipt. `solve()`
needs gral and OR-tools, which are NOT CI dependencies:

    python3.12 -m venv venv
    venv/bin/pip install ortools pandas sympy numpy tuning-library
    git clone https://github.com/narenratan/gral && git -C gral checkout <GRAL_COMMIT>
    PYTHONPATH=gral/src venv/bin/python kbd001.py

No scorer is used: this measures keyboard geometry only.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction
from itertools import combinations
from math import gcd
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results" / "kbd001.json"

EXPERIMENT_VERSION = "1.0.0"
GRAL_COMMIT = "332cf5115a92ce17fb80eaebf89de77a55c335ce"

SEEDS = (1, 3, 5, 7, 9, 11)
TONIC = (1, 3, 5)

#: Column order of every template in this module.
HARMONICS = (Fraction(2), Fraction(3, 2), Fraction(5, 4), Fraction(7, 4),
             Fraction(11, 8))
PRIMES = (2, 3, 5, 7, 11)

#: Erv Wilson's fig-24 D'Alessandro template on the 4/7 keyboard
#: (Ratan 2026, Appendix A; BRIDGE000_TRANSCRIPTION.md), as (x, y) per
#: harmonic in HARMONICS order.
WILSON_TEMPLATE = ((2, 5), (1, 3), (0, 2), (0, 5), (-2, 4))

#: box-opt command-line defaults (gral box_opt.py).
OBJECTIVE_WEIGHTS = {"box": 1.0, "X_diff": 1e-4}
DIRECTION_WEIGHTS = {"x": 1.0, "y": 1.01}
SOLVER_PARAMS = {"max_time_in_seconds": 600.0, "num_workers": 8,
                 "random_seed": 0}


def reduce_octave(r: Fraction) -> Fraction:
    while r < 1:
        r *= 2
    while r >= 2:
        r /= 2
    return r


def eikosany_points() -> tuple[Fraction, ...]:
    """The 20 eikosany tones on the 1.3.5 tonic in [1, 2), plus 2/1."""
    tonic = TONIC[0] * TONIC[1] * TONIC[2]
    tones = {reduce_octave(Fraction(a * b * c, tonic))
             for a, b, c in combinations(SEEDS, 3)}
    assert len(tones) == 20 and Fraction(1) in tones
    return tuple(sorted(tones)) + (Fraction(2),)


def exponents(r: Fraction) -> tuple[int, ...]:
    """Exponents of r over HARMONICS (2/1, 3/2, 5/4, 7/4, 11/8)."""
    e = []
    n, d = r.numerator, r.denominator
    for p in PRIMES:
        k = 0
        while n % p == 0:
            n //= p
            k += 1
        while d % p == 0:
            d //= p
            k -= 1
        e.append(k)
    if n != 1 or d != 1:
        raise ValueError(f"{r} is not an 11-limit ratio")
    two, three, five, seven, eleven = e
    # 3 = 2*(3/2), 5 = 4*(5/4), 7 = 4*(7/4), 11 = 8*(11/8)
    return (two + three + 2 * five + 2 * seven + 3 * eleven,
            three, five, seven, eleven)


def place(template, points) -> dict[Fraction, tuple[int, int]]:
    out = {}
    for r in points:
        v = exponents(r)
        out[r] = (sum(k * t[0] for k, t in zip(v, template)),
                  sum(k * t[1] for k, t in zip(v, template)))
    return out


def hnf2(template) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Row-style Hermite normal form of the 2 x k matrix whose columns are
    the template positions. Two templates are in the same family (related
    by a unimodular change of keyboard basis) iff their forms are equal."""
    r0 = [t[0] for t in template]
    r1 = [t[1] for t in template]
    k = len(r0)
    col = 0
    while col < k and r0[col] == 0 and r1[col] == 0:
        col += 1
    if col == k:
        return tuple(r0), tuple(r1)
    while r1[col] != 0:  # Euclid on the pivot column
        q = r0[col] // r1[col]
        r0, r1 = r1, [a - q * b for a, b in zip(r0, r1)]
    if r0[col] < 0:
        r0 = [-a for a in r0]
    col2 = col + 1
    while col2 < k and r1[col2] == 0:
        col2 += 1
    if col2 < k:
        if r1[col2] < 0:
            r1 = [-a for a in r1]
        q = r0[col2] // r1[col2]
        r0 = [a - q * b for a, b in zip(r0, r1)]
    return tuple(r0), tuple(r1)


def measure(template, points) -> dict:
    """Every reported property of a template on a point set."""
    pos = place(template, points)
    keys = list(pos.values())
    distinct = len(set(keys)) == len(keys)
    violations = []
    pts = sorted(points)
    for i, s in enumerate(pts):
        for t in pts[i + 1:]:
            (xs, ys), (xt, yt) = pos[s], pos[t]
            if ys == yt and not xs < xt:
                violations.append([str(s), str(t), "row"])
            if xs == xt and not ys < yt:
                violations.append([str(s), str(t), "column"])
    xs = [p[0] for p in keys] + [0]
    ys = [p[1] for p in keys] + [0]
    width = max(xs) - min(xs) + 1
    height = max(ys) - min(ys) + 1
    fifth, octave = template[1], template[0]
    spread = sum(abs(pos[s][0] - pos[t][0]) * DIRECTION_WEIGHTS["x"]
                 + abs(pos[s][1] - pos[t][1]) * DIRECTION_WEIGHTS["y"]
                 for s, t in combinations(pts, 2))
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    h0, h1 = hnf2(template)
    return {
        "template": {str(h): list(t) for h, t in zip(HARMONICS, template)},
        "positions": {str(r): list(pos[r]) for r in pts},
        "distinct_keys": distinct,
        "monotone_violations": violations,
        "feasible": distinct and not violations,
        "width": width,
        "height": height,
        "width_plus_height": width + height,
        "area": width * height,
        "occupancy": round(len(points) / (width * height), 4),
        "det_fifth_octave": fifth[0] * octave[1] - fifth[1] * octave[0],
        "hnf": [list(h0), list(h1)],
        # gral's objective, recomputed: spans (keys - 1) weighted 1 / 1.01,
        # plus 1e-4 x the weighted pairwise L1 distance.
        "gral_box_term": round(DIRECTION_WEIGHTS["x"] * span_x
                               + DIRECTION_WEIGHTS["y"] * span_y, 6),
        "gral_objective": round(
            OBJECTIVE_WEIGHTS["box"] * (DIRECTION_WEIGHTS["x"] * span_x
                                        + DIRECTION_WEIGHTS["y"] * span_y)
            + OBJECTIVE_WEIGHTS["X_diff"] * spread, 6),
    }


def grid(positions: dict[str, list[int]]) -> list[str]:
    """Text picture of a layout, top row first; '.' is an empty key."""
    xs = [p[0] for p in positions.values()] + [0]
    ys = [p[1] for p in positions.values()] + [0]
    at = {tuple(p): r for r, p in positions.items()}
    w = max(len(r) for r in positions) + 1
    rows = []
    for y in range(max(ys), min(ys) - 1, -1):
        rows.append("".join(f"{at.get((x, y), '.'):<{w}}"
                            for x in range(min(xs), max(xs) + 1)).rstrip())
    return rows


def solve(points, basis=None) -> dict:
    """Build gral's box-opt model and solve it, keeping the solver's
    status, objective and bound (which gral's own solve call discards).
    `basis` is gral's --basis option: two scale notes whose key positions
    must have determinant +1 or -1."""
    import ortools
    from ortools.sat.python import cp_model
    from gral import box_opt as bo

    model = bo.Model()
    X, A = bo.add_decision_variables(model, list(points))
    bo.add_increasing_pitch_constraint(model, list(points), X)
    if basis:
        bo.add_basis_constraint(model, X, list(basis))
    bo.add_objective(model, list(points), X, OBJECTIVE_WEIGHTS)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = SOLVER_PARAMS["max_time_in_seconds"]
    solver.parameters.num_workers = SOLVER_PARAMS["num_workers"]
    solver.parameters.random_seed = SOLVER_PARAMS["random_seed"]
    t0 = time.time()
    status = solver.solve(model)
    wall = time.time() - t0
    name = solver.status_name(status)
    if name not in ("OPTIMAL", "FEASIBLE"):
        raise RuntimeError(f"box-opt returned {name}")
    # A harmonic the scale never uses has no variable; it is left at (0, 0).
    template = tuple((solver.value(A["x", h]) if ("x", h) in A else 0,
                      solver.value(A["y", h]) if ("y", h) in A else 0)
                     for h in HARMONICS)
    solved_pos = {str(r): [solver.value(X["x", r]), solver.value(X["y", r])]
                  for r in points}
    return {
        "template": template,
        "solver_positions": solved_pos,
        "status": name,
        "objective": round(solver.objective_value, 6),
        "best_bound": round(solver.best_objective_bound, 6),
        "wall_seconds": round(wall, 1),
        "ortools_version": ortools.__version__,
    }


def main() -> None:
    points = eikosany_points()
    wilson = measure(WILSON_TEMPLATE, points)
    s = solve(points)
    boxopt = measure(s["template"], points)
    # The solver's own positions must equal this module's placement.
    assert boxopt["positions"] == {k: s["solver_positions"][k]
                                   for k in boxopt["positions"]}
    assert boxopt["feasible"]
    proved = s["status"] == "OPTIMAL"
    out = {
        "experiment": "KBD-001",
        "experiment_version": EXPERIMENT_VERSION,
        "scorer": None,
        "gral_commit": GRAL_COMMIT,
        "ortools_version": s["ortools_version"],
        "objective_weights": OBJECTIVE_WEIGHTS,
        "direction_weights": DIRECTION_WEIGHTS,
        "solver_params": SOLVER_PARAMS,
        "object": {"seeds": list(SEEDS), "tonic": list(TONIC),
                   "points": [str(p) for p in points]},
        "harmonics": [str(h) for h in HARMONICS],
        "solver": {k: s[k] for k in ("status", "objective", "best_bound",
                                     "wall_seconds")},
        "wilson": wilson,
        "boxopt": boxopt,
        "wilson_grid": grid(wilson["positions"]),
        "boxopt_grid": grid(boxopt["positions"]),
        "predictions": {
            "P-K1": wilson["feasible"],
            "P-K2": boxopt["width_plus_height"] < wilson["width_plus_height"],
            "P-K3": boxopt["hnf"] != wilson["hnf"],
            "P-K4": proved,
        },
    }
    RESULTS.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("solver", "predictions")}, indent=1))
    for name in ("wilson", "boxopt"):
        m = out[name]
        print(name, m["template"], f"{m['width']}x{m['height']}",
              "feasible" if m["feasible"] else "INFEASIBLE")
        print("\n".join(out[f"{name}_grid"]))


def grid_fit(template, points) -> dict:
    """Least-squares fit of pitch (cents) = gx * x + gy * y over the
    points, and the largest residual. A small residual means the layout
    is close to a regular pitch grid (a rank-2 temperament would play on
    it); a large one means equal moves on the keyboard are not close to
    equal intervals."""
    from math import log2
    pos = place(template, points)
    rows = [(pos[r][0], pos[r][1], 1200 * log2(r)) for r in points]
    sxx = sum(x * x for x, _, _ in rows)
    sxy = sum(x * y for x, y, _ in rows)
    syy = sum(y * y for _, y, _ in rows)
    sxc = sum(x * c for x, _, c in rows)
    syc = sum(y * c for _, y, c in rows)
    det = sxx * syy - sxy * sxy
    gx = (sxc * syy - syc * sxy) / det
    gy = (syc * sxx - sxc * sxy) / det
    worst = max(rows, key=lambda t: abs(gx * t[0] + gy * t[1] - t[2]))
    return {"x_step_cents": round(gx, 3), "y_step_cents": round(gy, 3),
            "max_residual_cents": round(
                abs(gx * worst[0] + gy * worst[1] - worst[2]), 3)}


POSTHOC = HERE / "results" / "kbd001_posthoc.json"
POSTHOC_BASIS = (Fraction(3, 2), Fraction(2))


def registered_boxopt_template():
    t = json.loads(RESULTS.read_text())["boxopt"]["template"]
    return tuple(tuple(t[str(h)]) for h in HARMONICS)


def posthoc() -> None:
    """EXPLORATORY, not registered: the same model with gral's basis
    constraint on 3/2 and 2/1, i.e. the smallest box among templates on
    which the fifth and the octave form a keyboard basis, as they do on
    Erv's. Run after the registered result showed the unconstrained
    optimum has determinant 4 there."""
    points = eikosany_points()
    s = solve(points, basis=POSTHOC_BASIS)
    m = measure(s["template"], points)
    assert m["positions"] == {k: s["solver_positions"][k]
                              for k in m["positions"]}
    assert m["feasible"] and abs(m["det_fifth_octave"]) == 1
    out = {
        "experiment": "KBD-001 post hoc (exploratory, not registered)",
        "experiment_version": EXPERIMENT_VERSION,
        "scorer": None,
        "gral_commit": GRAL_COMMIT,
        "ortools_version": s["ortools_version"],
        "basis_constraint": [str(b) for b in POSTHOC_BASIS],
        "solver_params": SOLVER_PARAMS,
        "solver": {k: s[k] for k in ("status", "objective", "best_bound",
                                     "wall_seconds")},
        "boxopt_basis": m,
        "boxopt_basis_grid": grid(m["positions"]),
        "grid_fit": {
            "wilson": grid_fit(WILSON_TEMPLATE, points),
            "boxopt": grid_fit(registered_boxopt_template(), points),
            "boxopt_basis": grid_fit(s["template"], points),
        },
        "same_family_as_wilson": m["hnf"] == [list(h) for h in
                                              hnf2(WILSON_TEMPLATE)],
    }
    POSTHOC.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["solver"]), m["template"],
          f"{m['width']}x{m['height']}", "hnf", m["hnf"],
          "same family as Wilson:", out["same_family_as_wilson"])
    print(json.dumps(out["grid_fit"], indent=1))
    print("\n".join(out["boxopt_basis_grid"]))


if __name__ == "__main__":
    sys.exit(posthoc() if "--posthoc" in sys.argv else main())
