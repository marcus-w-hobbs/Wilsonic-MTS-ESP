#!/usr/bin/env python3.12
"""KBD-004: the translate-only hybrid.

KBD-002 mapped the eikosany once and every subset inherited its keys in
the eikosany's own octave window, where the subsets came out scattered.
KBD-003 gave every family one shared shape and lost the pitch grid, and
tones changed key between subsets.

The hybrid keeps the eikosany's template, so a tone never changes key
and the pitch grid stays, and gives a subset only the freedom the
keyboard already has: the layout repeats at the octave vector, so each
subset may be played in whichever one-octave window suits it. A window
starts on one of the subset's own tones; the tones below the start are
taken one octave vector up. A subset with N tones has N windows, and its
window is the one with the smallest box.

Arm A (pure Python, no solver): the twelve templates KBD-002 returned,
with every subset moved to its best window.

Arm B (gral + OR-tools): the eikosany template is chosen for the
subsets. The model is KBD-002's (gral's increasing-pitch rule on the
eikosany, and for one configuration its basis and 13 cent pitch-grid
constraints), with the objective replaced by the sum over all 72 subsets
of the best window's width plus 1.01 times its height, and the
eikosany's own box as a small tie-break.

Everything except `solve()` is pure Python and the tests re-derive the
receipt without the solver. Install as for kbd002.py.

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402

RESULTS = HERE / "results" / "kbd004.json"
KBD002 = HERE / "results" / "kbd002.json"
KBD003 = HERE / "results" / "kbd003.json"
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = k2.SEEDSETS
Y_WEIGHT = 1.01
EIKOSANY_WEIGHT = 0.01     # tie-break: the eikosany's own box
CAP = 12                   # the eikosany lies within CAP keys of its origin
TIME_LIMIT = 300.0
NUM_WORKERS = 4
RANDOM_SEED = 0
ARM_B_CONFIGS = (("subsets_free", False, None),
                 ("subsets_basis_grid13", True, 13))
KINDS = {"dekany": ("dekany_in", "dekany_out"), "hexany": ("hexany",),
         "tetrad": ("tetrad_in", "tetrad_out")}


# ---------------------------------------------------------------------------
# windows (pure Python)
# ---------------------------------------------------------------------------


def subset_points(seeds, top) -> list[dict]:
    """Each subset as its eikosany points in pitch order."""
    point_of = {tuple(t): p for p, t in top["triple_of"].items()}
    out = []
    for s in k2.subsets(seeds):
        pts = sorted(point_of[tuple(c)] for c in s["triples"])
        out.append({"name": s["name"], "kind": s["kind"], "points": pts,
                    "labels": [k2.label(top["triple_of"][p]) for p in pts]})
    return out


def window_keys(points, positions, octave, start) -> list[tuple[int, int]]:
    """Keys of a subset in the window that starts on its `start`-th tone:
    the tones below it go one octave vector up."""
    keys = []
    for i, p in enumerate(points):
        x, y = positions[str(p)]
        if i < start:
            x, y = x + octave[0], y + octave[1]
        keys.append((x, y))
    return keys


def box_cost(keys) -> tuple[float, int]:
    xs = [q[0] for q in keys]
    ys = [q[1] for q in keys]
    w = max(xs) - min(xs) + 1
    h = max(ys) - min(ys) + 1
    return (round(w + Y_WEIGHT * h, 6), k2.components(keys))


def best_window(points, positions, octave) -> dict:
    """Smallest box (width + 1.01 height), then fewest pieces, then the
    lowest start. Start 0 is the inherited layout of KBD-002."""
    options = []
    for start in range(len(points)):
        keys = window_keys(points, positions, octave, start)
        options.append((box_cost(keys), start, keys))
    (_, pieces), start, keys = min(options, key=lambda o: (o[0], o[1]))
    xs = [q[0] for q in keys]
    ys = [q[1] for q in keys]
    return {"start": start, "keys": keys,
            "width": max(xs) - min(xs) + 1, "height": max(ys) - min(ys) + 1,
            "components": pieces,
            "one_piece_in_some_window": any(o[0][1] == 1 for o in options)}


def window_table(seeds, top, positions, octave) -> dict:
    rows = []
    for s in subset_points(seeds, top):
        b = best_window(s["points"], positions, octave)
        rows.append({
            "name": s["name"], "kind": s["kind"],
            "start": s["labels"][b["start"]],
            "up": s["labels"][:b["start"]],
            "keys": {lab: list(q) for lab, q in zip(s["labels"], b["keys"])},
            "width": b["width"], "height": b["height"],
            "components": b["components"],
            "one_piece_in_some_window": b["one_piece_in_some_window"],
            "shape": [list(q) for q in k2.shape(b["keys"])],
        })
    summary = {}
    for name, kinds in KINDS.items():
        sel = [r for r in rows if r["kind"] in kinds]
        summary[name] = {
            "count": len(sel),
            "distinct_shapes": len({json.dumps(r["shape"]) for r in sel}),
            "one_piece": sum(r["components"] == 1 for r in sel),
            "one_piece_in_some_window": sum(r["one_piece_in_some_window"]
                                            for r in sel),
            "moved": sum(bool(r["up"]) for r in sel),
            "max_width": max(r["width"] for r in sel),
            "max_height": max(r["height"] for r in sel),
            "mean_box_keys": round(sum(r["width"] * r["height"] for r in sel)
                                   / len(sel), 2),
        }
    total = round(sum(r["width"] + Y_WEIGHT * r["height"] for r in rows)
                  - (1 + Y_WEIGHT) * len(rows), 6)
    return {"rows": rows, "summary": summary, "subset_objective": total}


def octave_of(measure) -> tuple[int, int]:
    return tuple(measure["template"]["2"])


def eikosany_span(measure) -> int:
    """gral's box term for the eikosany: (width - 1) + 1.01 (height - 1)."""
    return round((measure["width"] - 1) + Y_WEIGHT * (measure["height"] - 1), 6)


# ---------------------------------------------------------------------------
# solver (gral + OR-tools; not a CI dependency)
# ---------------------------------------------------------------------------


def solve(seeds, top, basis: bool, tol) -> dict:
    import ortools
    from ortools.sat.python import cp_model
    from gral import box_opt as bo

    points = top["points"]
    harmonics = k2.harmonics_of(points)
    scale = list(points)
    # Subsets are played in other octave windows, so the increasing-pitch
    # rule is required over two adjacent octaves and not only in the
    # eikosany's own window.
    two_octaves = scale + [2 * p for p in points if 1 < p < 2]
    model = bo.Model()
    X2, A = bo.add_decision_variables(model, two_octaves)
    bo.add_increasing_pitch_constraint(model, two_octaves, X2)
    X = {(d, p): v for (d, p), v in X2.items() if p <= 2}
    if basis:
        bo.add_basis_constraint(model, A, [k2.FIFTH, k2.OCTAVE])
    g = {}
    if tol is not None:
        g = bo.add_pitch_grid_constraint(model, scale, X, tol)
    box_up, box_down = bo.add_box_variables(model, X)
    for d in bo.DIRECTIONS:
        model.add(box_up[d] <= CAP)
        model.add(box_down[d] <= CAP)

    # Start from KBD-002's answer for the same constraints (gral's own
    # objective), so the search begins at the inherited keyboard.
    first = k2.solve(points, harmonics, basis, tol)
    if "template" in first:
        for h, (x, y) in zip(harmonics, first["template"]):
            model.add_hint(A["x", h], x)
            model.add_hint(A["y", h], y)
        for p in points:
            x, y = first["solver_positions"][str(p)]
            model.add_hint(X["x", p], x)
            model.add_hint(X["y", p], y)

    D = bo.DIRECTIONS
    weight = {"x": 1.0, "y": Y_WEIGHT}
    obj = EIKOSANY_WEIGHT * sum(weight[d] * (box_up[d] + box_down[d])
                                for d in D)
    big = 3 * CAP
    for si, s in enumerate(subset_points(seeds, top)):
        n = len(s["points"])
        pick = [model.new_bool_var(f"pick{si}_{r}") for r in range(n)]
        model.add_exactly_one(pick)
        size = {d: model.new_int_var(0, big, f"size{si}{d}") for d in D}
        for r in range(n):
            for d in D:
                lo = model.new_int_var(-big, big, f"lo{si}_{r}{d}")
                hi = model.new_int_var(-big, big, f"hi{si}_{r}{d}")
                for i, p in enumerate(s["points"]):
                    e = X[d, p] + (X[d, k2.OCTAVE] if i < r else 0)
                    model.add(lo <= e)
                    model.add(e <= hi)
                model.add(size[d] >= hi - lo).only_enforce_if(pick[r])
        obj += sum(weight[d] * size[d] for d in D)
    model.minimize(obj)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = TIME_LIMIT
    solver.parameters.num_workers = NUM_WORKERS
    solver.parameters.random_seed = RANDOM_SEED
    t0 = time.time()
    status = solver.status_name(solver.solve(model))
    out = {"status": status, "wall_seconds": round(time.time() - t0, 1),
           "ortools_version": ortools.__version__,
           "start": {key: first.get(key) for key in ("status", "objective")}}
    if "template" in first:
        out["start"]["template"] = [list(t) for t in first["template"]]
    if status not in ("OPTIMAL", "FEASIBLE"):
        return out
    out["objective"] = round(solver.objective_value, 6)
    out["best_bound"] = round(solver.best_objective_bound, 6)
    out["template"] = tuple(
        (solver.value(A["x", h]), solver.value(A["y", h])) for h in harmonics)
    if g:
        out["grid_steps_cents"] = {d: solver.value(v) / bo.R
                                   for d, v in g.items()}
    return out


def run_case(seeds, top, basis, tol) -> dict:
    s = solve(seeds, top, basis, tol)
    case = {"basis": basis, "pitch_grid_tol": tol,
            "solver": {key: s[key] for key in (
                "status", "wall_seconds", "objective", "best_bound",
                "grid_steps_cents", "start") if key in s}}
    if "template" not in s:
        return case
    m = k2.measure(s["template"], k2.harmonics_of(top["points"]),
                   top["points"])
    assert m["feasible"]
    case["measure"] = m
    case["subsets"] = k2.subset_table(seeds, top, m["positions"])
    case["windows"] = window_table(seeds, top, m["positions"], octave_of(m))
    case["same_family_as_wilson"] = k2.wilson_family(case)
    return case


def arm_a(kbd002) -> dict:
    out = {}
    for name, seeds in SEEDSETS.items():
        top = k2.top_level(seeds)
        out[name] = {}
        for cname, case in kbd002["arm_b"][name]["cases"].items():
            m = case["measure"]
            out[name][cname] = window_table(seeds, top, m["positions"],
                                            octave_of(m))
    return out


def main() -> None:
    kbd002 = json.loads(KBD002.read_text())
    out = {
        "experiment": "KBD-004", "experiment_version": EXPERIMENT_VERSION,
        "scorer": None, "gral_commit": k2.GRAL_COMMIT,
        "params": {"y_weight": Y_WEIGHT, "eikosany_weight": EIKOSANY_WEIGHT,
                   "cap": CAP,
                   "max_time_in_seconds": TIME_LIMIT,
                   "num_workers": NUM_WORKERS, "random_seed": RANDOM_SEED},
        "arm_a": arm_a(kbd002), "arm_b": {},
    }
    RESULTS.write_text(json.dumps(out, indent=1) + "\n")
    if "--arm-a-only" in sys.argv:
        return
    for name, seeds in SEEDSETS.items():
        top = k2.top_level(seeds)
        out["arm_b"][name] = {}
        for cname, basis, tol in ARM_B_CONFIGS:
            case = run_case(seeds, top, basis, tol)
            out["arm_b"][name][cname] = case
            w = case.get("windows", {})
            print("B", name, cname, case["solver"],
                  {kd: (v["one_piece"], v["mean_box_keys"])
                   for kd, v in w.get("summary", {}).items()}, flush=True)
            RESULTS.write_text(json.dumps(out, indent=1) + "\n")
    out["ortools_version"] = __import__("ortools").__version__
    RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
