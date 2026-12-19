"""KBD-002 — a Gral keyboard for a whole eikosany and every subset of it.

Pre-registered in LOG.md 2026-12-17 BEFORE the run (G-042 (b), Marcus:
"register KBD-002 with the basis and pitch-grid constraints. I want to
see how this mapping works with my favorite seeds for euler genus").

Uses Naren Ratan's box-opt model (github.com/narenratan/gral, MIT, commit
GRAL_COMMIT) with two of its own options that KBD-001 left off:

- basis: the key positions of 3/2 and 2/1 must have determinant +1 or -1
  (a Bosanquet-style keyboard, one chain of fifths);
- pitch grid: there must be an x step and a y step in cents such that
  every tone is within TOL cents of x_step * x + y_step * y (equal moves
  on the keyboard are then nearly equal intervals).

Arm A repeats KBD-001's object (canonical eikosany, 1.3.5 tonic) with the
basis constraint and a sweep of the pitch-grid tolerance. Arm B takes the
eikosany of each seed set as the top-level object, the way Genus Space
holds it as the tuning table, finds one template for it under each
configuration, and then lays out every subset (12 dekanies, 30 hexanies,
30 tetrads) on the keys its tones already have.

Everything except `solve()` is pure Python, so the tests re-derive the
receipt without gral or OR-tools (not CI dependencies; install steps in
kbd001.py's docstring).

    PYTHONPATH=gral/src venv/bin/python kbd002.py

No scorer is used: this measures keyboard geometry only.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction
from itertools import combinations
from math import log2, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from kbd001 import GRAL_COMMIT, WILSON_TEMPLATE, hnf2  # noqa: E402
from kbd001 import HARMONICS as CANON_HARMONICS  # noqa: E402

RESULTS = HERE / "results" / "kbd002.json"
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = {
    "canonical": (1, 3, 5, 7, 9, 11),
    "flagship": (1, 7, 9, 11, 15, 29),
    "marcus": (1, 45, 135, 225, 19, 377),
}

OBJECTIVE_WEIGHTS = {"box": 1.0, "X_diff": 1e-4}
DIRECTION_WEIGHTS = {"x": 1.0, "y": 1.01}
TIME_LIMIT = 300.0
NUM_WORKERS = 4
RANDOM_SEED = 0

FIFTH, OCTAVE = Fraction(3, 2), Fraction(2)

#: Arm A: pitch-grid tolerances in cents, basis constraint always on.
ARM_A_TOLERANCES = (5, 8, 13, 20, 30)
#: Arm B configurations: (name, basis?, pitch-grid tolerance or None).
ARM_B_CONFIGS = (("free", False, None), ("basis", True, None),
                 ("basis_grid13", True, 13), ("basis_grid30", True, 30))

KING = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx, dy) != (0, 0)]


# ---------------------------------------------------------------------------
# objects
# ---------------------------------------------------------------------------


def reduce_octave(r: Fraction) -> Fraction:
    while r < 1:
        r *= 2
    while r >= 2:
        r /= 2
    return r


def label(triple) -> str:
    return "·".join(str(v) for v in triple)


def top_level(seeds) -> dict:
    """The eikosany as Genus Space holds it: every product of three seeds
    octave-reduced to [1, 2), in pitch order. The keyboard origin is the
    lowest tone, so each point is tone / lowest (no re-reduction, the
    order is unchanged), and 2/1 above the origin is added so the octave
    vector is part of the layout. Returns points (Fractions, with 2 last)
    and the triple label of each point."""
    tones = {}
    for c in combinations(seeds, 3):
        t = reduce_octave(Fraction(prod(c)))
        if t in tones:
            raise ValueError(f"{seeds}: {c} and {tones[t]} are the same tone")
        tones[t] = tuple(sorted(c))
    low = min(tones)
    by_point = {t / low: c for t, c in tones.items()}
    points = tuple(sorted(by_point)) + (OCTAVE,)
    return {"points": points, "triple_of": by_point,
            "origin_triple": tones[low], "origin_tone": low}


def tonic_135_points() -> tuple[Fraction, ...]:
    """KBD-001's object: canonical eikosany on the 1.3.5 tonic, plus 2/1."""
    tones = {reduce_octave(Fraction(prod(c), 15))
             for c in combinations(SEEDSETS["canonical"], 3)}
    return tuple(sorted(tones)) + (OCTAVE,)


def subsets(seeds) -> list[dict]:
    """The 72 subsets of the SUBSET-MEL-000 census, as lists of triples."""
    seeds = tuple(sorted(seeds))
    out = []

    def make(kind, fixed_in, fixed_out):
        triples = [c for c in combinations(seeds, 3)
                   if all(v in c for v in fixed_in)
                   and not any(v in c for v in fixed_out)]
        fi = "-".join(map(str, fixed_in)) or "none"
        fo = "-".join(map(str, fixed_out)) or "none"
        out.append({"name": f"{kind}[in={fi},out={fo}]", "kind": kind,
                    "fixed_in": list(fixed_in), "fixed_out": list(fixed_out),
                    "triples": triples})

    for x in seeds:
        make("dekany_in", (x,), ())
    for x in seeds:
        make("dekany_out", (), (x,))
    for x in seeds:
        for y in seeds:
            if x != y:
                make("hexany", (x,), (y,))
    for x, y in combinations(seeds, 2):
        make("tetrad_in", (x, y), ())
    for x, y in combinations(seeds, 2):
        make("tetrad_out", (), (x, y))
    return out


# ---------------------------------------------------------------------------
# templates
# ---------------------------------------------------------------------------


def primes_of(points) -> tuple[int, ...]:
    found = set()
    for r in points:
        for n in (r.numerator, r.denominator):
            p = 3
            while n > 1 and n % 2 == 0:
                n //= 2
            while p * p <= n:
                while n % p == 0:
                    found.add(p)
                    n //= p
                p += 2
            if n > 1:
                found.add(n)
    return tuple(sorted(found))


def harmonic(p: int) -> Fraction:
    """Octave-reduced harmonic of an odd prime: 3 -> 3/2, 13 -> 13/8."""
    return Fraction(p, 2 ** (p.bit_length() - 1))


def harmonics_of(points) -> tuple[Fraction, ...]:
    """Template columns: 2/1 first, then the reduced odd-prime harmonics."""
    return (OCTAVE,) + tuple(harmonic(p) for p in primes_of(points))


def exponents(r: Fraction, harmonics) -> tuple[int, ...]:
    n, d = r.numerator, r.denominator
    twos = 0
    while n % 2 == 0:
        n //= 2
        twos += 1
    while d % 2 == 0:
        d //= 2
        twos -= 1
    e = []
    for h in harmonics[1:]:
        p = h.numerator
        k = 0
        while n % p == 0:
            n //= p
            k += 1
        while d % p == 0:
            d //= p
            k -= 1
        e.append(k)
        twos += k * (p.bit_length() - 1)  # p = 2^m * (p / 2^m)
    if n != 1 or d != 1:
        raise ValueError(f"{r} has a prime outside {harmonics}")
    return (twos, *e)


def place(template, harmonics, points) -> dict[Fraction, tuple[int, int]]:
    out = {}
    for r in points:
        v = exponents(r, harmonics)
        out[r] = (sum(k * t[0] for k, t in zip(v, template)),
                  sum(k * t[1] for k, t in zip(v, template)))
    return out


def periodic_violations(pos, octave_vec, span=3) -> int:
    """The keyboard repeats by the octave vector. Count pairs of keys in
    octaves -span..span that share a key, or share a row or column with
    pitch not rising. Zero means the layout works at every octave and for
    every choice of tonic, not only in the one-octave window solved."""
    keys = []
    for r, (x, y) in pos.items():
        if r == OCTAVE:
            continue
        for k in range(-span, span + 1):
            keys.append((log2(r) + k, x + k * octave_vec[0],
                         y + k * octave_vec[1]))
    keys.sort()
    bad = 0
    for i, (pa, xa, ya) in enumerate(keys):
        for pb, xb, yb in keys[i + 1:]:
            if (xa, ya) == (xb, yb):
                bad += 1
            elif ya == yb and not xa < xb:
                bad += 1
            elif xa == xb and not ya < yb:
                bad += 1
    return bad


def components(keys) -> int:
    """Connected groups of keys, touching by an edge or a corner."""
    left = set(keys)
    n = 0
    while left:
        n += 1
        stack = [left.pop()]
        while stack:
            x, y = stack.pop()
            for dx, dy in KING:
                q = (x + dx, y + dy)
                if q in left:
                    left.remove(q)
                    stack.append(q)
    return n


def shape(keys) -> tuple:
    """Key set up to translation."""
    x0 = min(k[0] for k in keys)
    y0 = min(k[1] for k in keys)
    return tuple(sorted((x - x0, y - y0) for x, y in keys))


def grid_fit(pos) -> dict:
    """Least-squares fit of cents = gx * x + gy * y, largest residual."""
    rows = [(x, y, 1200 * log2(r)) for r, (x, y) in pos.items()]
    sxx = sum(x * x for x, _, _ in rows)
    sxy = sum(x * y for x, y, _ in rows)
    syy = sum(y * y for _, y, _ in rows)
    sxc = sum(x * c for x, _, c in rows)
    syc = sum(y * c for _, y, c in rows)
    det = sxx * syy - sxy * sxy
    if det == 0:
        return {"x_step_cents": None, "y_step_cents": None,
                "max_residual_cents": None}
    gx = (sxc * syy - syc * sxy) / det
    gy = (syc * sxx - sxc * sxy) / det
    worst = max(abs(gx * x + gy * y - c) for x, y, c in rows)
    return {"x_step_cents": round(gx, 3), "y_step_cents": round(gy, 3),
            "max_residual_cents": round(worst, 3)}


def measure(template, harmonics, points) -> dict:
    pos = place(template, harmonics, points)
    pts = sorted(points)
    keys = [pos[r] for r in pts]
    violations = 0
    for i, s in enumerate(pts):
        for t in pts[i + 1:]:
            (xs, ys), (xt, yt) = pos[s], pos[t]
            if (ys == yt and not xs < xt) or (xs == xt and not ys < yt):
                violations += 1
    xs = [k[0] for k in keys] + [0]
    ys = [k[1] for k in keys] + [0]
    sx, sy = max(xs) - min(xs), max(ys) - min(ys)
    spread = sum(abs(pos[s][0] - pos[t][0]) * DIRECTION_WEIGHTS["x"]
                 + abs(pos[s][1] - pos[t][1]) * DIRECTION_WEIGHTS["y"]
                 for s, t in combinations(pts, 2))
    t_of = dict(zip(harmonics, template))
    octave = t_of[OCTAVE]
    fifth = t_of.get(FIFTH)
    h0, h1 = hnf2(template)
    return {
        "harmonics": [str(h) for h in harmonics],
        "template": {str(h): list(t) for h, t in zip(harmonics, template)},
        "positions": {str(r): list(pos[r]) for r in pts},
        "distinct_keys": len(set(keys)) == len(keys),
        "monotone_violations": violations,
        "feasible": len(set(keys)) == len(keys) and violations == 0,
        "periodic_violations": periodic_violations(pos, octave),
        "width": sx + 1, "height": sy + 1,
        "width_plus_height": sx + sy + 2,
        "area": (sx + 1) * (sy + 1),
        "occupancy": round(len(points) / ((sx + 1) * (sy + 1)), 4),
        "det_fifth_octave": (None if fifth is None else
                             fifth[0] * octave[1] - fifth[1] * octave[0]),
        "hnf": [list(h0), list(h1)],
        "grid_fit": grid_fit(pos),
        "gral_objective": round(
            OBJECTIVE_WEIGHTS["box"] * (DIRECTION_WEIGHTS["x"] * sx
                                        + DIRECTION_WEIGHTS["y"] * sy)
            + OBJECTIVE_WEIGHTS["X_diff"] * spread, 6),
    }


def subset_table(seeds, top, positions) -> dict:
    """Every subset on the keys its tones already have in the eikosany."""
    key_of = {}
    for point, triple in top["triple_of"].items():
        key_of[triple] = tuple(positions[str(point)])
    rows = []
    for s in subsets(seeds):
        keys = [key_of[tuple(c)] for c in s["triples"]]
        xs = [k[0] for k in keys]
        ys = [k[1] for k in keys]
        rows.append({
            "name": s["name"], "kind": s["kind"],
            "fixed_in": s["fixed_in"], "fixed_out": s["fixed_out"],
            "keys": {label(c): list(key_of[tuple(c)]) for c in s["triples"]},
            "width": max(xs) - min(xs) + 1,
            "height": max(ys) - min(ys) + 1,
            "components": components(keys),
            "shape": [list(k) for k in shape(keys)],
        })
    by_name = {r["name"]: r for r in rows}
    hexes = [r for r in rows if r["kind"] == "hexany"]
    same = 0
    pairs = 0
    for r in hexes:
        x, y = r["fixed_in"][0], r["fixed_out"][0]
        if x < y:
            pairs += 1
            twin = by_name[f"hexany[in={y},out={x}]"]
            same += r["shape"] == twin["shape"]

    def kind_summary(kinds):
        sel = [r for r in rows if r["kind"] in kinds]
        return {
            "count": len(sel),
            "distinct_shapes": len({json.dumps(r["shape"]) for r in sel}),
            "one_piece": sum(r["components"] == 1 for r in sel),
            "max_width": max(r["width"] for r in sel),
            "max_height": max(r["height"] for r in sel),
            "mean_box_keys": round(sum(r["width"] * r["height"]
                                       for r in sel) / len(sel), 2),
        }

    return {
        "rows": rows,
        "summary": {
            "dekany": kind_summary(("dekany_in", "dekany_out")),
            "hexany": kind_summary(("hexany",)),
            "tetrad": kind_summary(("tetrad_in", "tetrad_out")),
            "hexany_twin_pairs": pairs,
            "hexany_twin_pairs_same_shape": same,
        },
    }


# ---------------------------------------------------------------------------
# solver (gral + OR-tools; not a CI dependency)
# ---------------------------------------------------------------------------


def solve(points, harmonics, basis: bool, tol) -> dict:
    import ortools
    from ortools.sat.python import cp_model
    from gral import box_opt as bo

    scale = list(points)
    model = bo.Model()
    X, A = bo.add_decision_variables(model, scale)
    bo.add_increasing_pitch_constraint(model, scale, X)
    if basis:
        # gral's own constraint, applied to the template columns of 3/2
        # and 2/1 (A is keyed (direction, harmonic), as X is (direction,
        # note)), so it does not need 3/2 to be a tone of the scale.
        bo.add_basis_constraint(model, A, [FIFTH, OCTAVE])
    g = {}
    if tol is not None:
        g = bo.add_pitch_grid_constraint(model, scale, X, tol)
    bo.add_objective(model, scale, X, OBJECTIVE_WEIGHTS)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = TIME_LIMIT
    solver.parameters.num_workers = NUM_WORKERS
    solver.parameters.random_seed = RANDOM_SEED
    t0 = time.time()
    status = solver.status_name(solver.solve(model))
    wall = round(time.time() - t0, 1)
    out = {"status": status, "wall_seconds": wall,
           "ortools_version": ortools.__version__}
    if status not in ("OPTIMAL", "FEASIBLE"):
        return out
    out["objective"] = round(solver.objective_value, 6)
    out["best_bound"] = round(solver.best_objective_bound, 6)
    out["template"] = tuple(
        (solver.value(A["x", h]), solver.value(A["y", h])) for h in harmonics)
    out["solver_positions"] = {
        str(r): [solver.value(X["x", r]), solver.value(X["y", r])]
        for r in points}
    if g:
        out["grid_steps_cents"] = {d: solver.value(v) / bo.R
                                   for d, v in g.items()}
    return out


def run_case(points, basis, tol) -> dict:
    harmonics = harmonics_of(points)
    s = solve(points, harmonics, basis, tol)
    case = {"basis": basis, "pitch_grid_tol": tol,
            "solver": {k: s[k] for k in ("status", "wall_seconds", "objective",
                                         "best_bound", "grid_steps_cents")
                       if k in s}}
    if "template" not in s:
        return case
    m = measure(s["template"], harmonics, points)
    assert m["positions"] == {k: s["solver_positions"][k]
                              for k in m["positions"]}
    assert m["feasible"]
    case["measure"] = m
    return case


def wilson_family(case) -> bool | None:
    """Is the case's template in Erv's fig-24 family? Canonical only."""
    m = case.get("measure")
    if not m or m["harmonics"] != [str(h) for h in CANON_HARMONICS]:
        return None
    return m["hnf"] == [list(h) for h in hnf2(WILSON_TEMPLATE)]


def main() -> None:
    out = {
        "experiment": "KBD-002", "experiment_version": EXPERIMENT_VERSION,
        "scorer": None, "gral_commit": GRAL_COMMIT,
        "objective_weights": OBJECTIVE_WEIGHTS,
        "direction_weights": DIRECTION_WEIGHTS,
        "solver_params": {"max_time_in_seconds": TIME_LIMIT,
                          "num_workers": NUM_WORKERS,
                          "random_seed": RANDOM_SEED},
        "arm_a": {}, "arm_b": {},
    }

    pts = tonic_135_points()
    out["arm_a"]["points"] = [str(p) for p in pts]
    out["arm_a"]["wilson"] = measure(WILSON_TEMPLATE, CANON_HARMONICS, pts)
    out["arm_a"]["cases"] = {}
    for tol in ARM_A_TOLERANCES:
        case = run_case(pts, True, tol)
        case["same_family_as_wilson"] = wilson_family(case)
        out["arm_a"]["cases"][str(tol)] = case
        print("A", tol, case["solver"], flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")

    for name, seeds in SEEDSETS.items():
        top = top_level(seeds)
        entry = {
            "seeds": list(seeds),
            "points": [str(p) for p in top["points"]],
            "labels": {str(p): label(c) for p, c in top["triple_of"].items()},
            "origin_triple": label(top["origin_triple"]),
            "origin_tone": str(top["origin_tone"]),
            "cases": {},
        }
        for cname, basis, tol in ARM_B_CONFIGS:
            case = run_case(top["points"], basis, tol)
            if "measure" in case:
                case["subsets"] = subset_table(seeds, top,
                                               case["measure"]["positions"])
                case["same_family_as_wilson"] = wilson_family(case)
            entry["cases"][cname] = case
            print("B", name, cname, case["solver"], flush=True)
            out["arm_b"][name] = entry
            RESULTS.write_text(json.dumps(out, indent=1) + "\n")

    out["ortools_version"] = __import__("ortools").__version__
    RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
