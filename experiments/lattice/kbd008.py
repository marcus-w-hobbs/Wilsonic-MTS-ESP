#!/usr/bin/env python3.12
"""KBD-008: the pitch-grid cases again on gral's new commit.

KBD-001 to KBD-007 are pinned to gral 332cf51. On 2026-12-17 Naren Ratan
changed `add_pitch_grid_constraint` (commit 5b77ee5): the grid steps and
the fitted pitches used to be bounded by 1200 cents, and are now bounded
by the highest pitch in the scale plus the tolerance, which for a scale
that contains 2/1 at 13 cents is 1213 cents. Nothing else in the solver
changed. The old bound meant that no tone could be fitted above 1200
cents, so 2/1 could only be fitted flat. This run asks whether anything
I reported moves.

Two parts.

`solve` (needs OR-tools and gral at NEW_COMMIT on PYTHONPATH): every
KBD-002 solve that used the pitch grid, with KBD-002's own `solve` and
settings. The 13 cent solves are the primary ones.

`lists` (pure Python): the complete basis + 13 cent lists again, with
the step bound widened to the new one, and each template tested exactly
under three versions of the grid constraint: the old one (steps and
fitted pitches in [0, 1200]), the one KBD-005 enumerated (steps in
[0, 1200], fitted pitches unbounded), and the new one (steps and fitted
pitches in [0, 1213]). If the new list differs from KBD-005's, the
winners of KBD-005, KBD-006 and KBD-007 are found again in it.

    PYTHONPATH=<gral at NEW_COMMIT>/src python3.12 kbd008.py solve
    python3.12 kbd008.py lists

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from fractions import Fraction
from math import ceil, floor, log2
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd006 as k6  # noqa: E402
import kbd007 as k7  # noqa: E402

RESULTS = HERE / "results" / "kbd008.json"
EXPERIMENT_VERSION = "1.0.0"
OLD_COMMIT = k2.GRAL_COMMIT if hasattr(k2, "GRAL_COMMIT") else None
NEW_COMMIT = "5b77ee5d474ab57a1344922089679b453ff282d5"
# sha256 of `git diff 332cf51 5b77ee5 -- src`: nine lines of box_opt.py,
# all inside add_pitch_grid_constraint.
SRC_DIFF_SHA256 = ("97ea15d7fd828ea2963c2475ce191dd74d081b85a5219b00b4cd3f48"
                   "e184c02a")

SEEDSETS = k2.SEEDSETS
TOL = k5.TOL
R = k5.R
GRID_B = tuple(c for c in k2.ARM_B_CONFIGS if c[2] is not None)


def cents_ub(points, tol=TOL) -> int:
    """gral 5b77ee5: max(round(R cents)) + R tol."""
    return max(round(R * 1200 * log2(Fraction(p))) for p in points) + R * tol


def grid(positions, tol, step_max, pitch_lo, pitch_hi):
    """Exact test of a pitch-grid constraint: integer steps (gx, gy) in
    [0, step_max] with |gx x + gy y - round(R cents)| <= R tol and
    pitch_lo <= gx x + gy y <= pitch_hi for every point (a bound of None
    is not applied). Returns one such pair, or None."""
    lim = R * tol
    rows = []
    for p, (x, y) in positions.items():
        c = round(R * 1200 * log2(Fraction(p)))
        a, b = c - lim, c + lim
        if pitch_lo is not None:
            a = max(a, pitch_lo)
        if pitch_hi is not None:
            b = min(b, pitch_hi)
        if a > b:
            return None
        if (x, y) == (0, 0):
            if a > 0 or b < 0:
                return None
            continue
        rows.append((x, y, a, b))
    top = float(step_max)
    poly = [(0.0, 0.0), (top, 0.0), (top, top), (0.0, top)]
    for x, y, a, b in rows:
        poly = k5.clip_strip(poly, (x, y), (a + b) / 2, (b - a) / 2 + 0.5)
        if not poly:
            return None
    lo = max(0, floor(min(p[0] for p in poly)) - 1)
    hi = min(step_max, ceil(max(p[0] for p in poly)) + 1)
    for gx in range(lo, hi + 1):
        ylo, yhi = 0, step_max
        ok = True
        for x, y, a, b in rows:
            a2, b2 = a - gx * x, b - gx * x          # a2 <= gy*y <= b2
            if y == 0:
                if a2 > 0 or b2 < 0:
                    ok = False
                    break
            elif y > 0:
                ylo = max(ylo, -((-a2) // y))
                yhi = min(yhi, b2 // y)
            else:
                ylo = max(ylo, k5.ceil_div(b2, y))
                yhi = min(yhi, k5.floor_div(a2, y))
            if ylo > yhi:
                ok = False
                break
        if ok:
            return (gx, ylo)
    return None


def models(points) -> dict:
    ub = cents_ub(points)
    return {"old": (R * 1200, 0, R * 1200),
            "kbd005": (R * 1200, None, None),
            "new": (ub, 0, ub)}


def classify(seeds) -> dict:
    """Every template of the widened enumeration that has increasing
    pitch, with the set of grid models it passes."""
    top = k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    mods = models(top["points"])
    wide = max(v[0] for v in mods.values())
    saved = k5.G_MAX
    k5.G_MAX = wide / R
    try:
        templates = list(k5.enumerate_templates(top["points"], harmonics))
    finally:
        k5.G_MAX = saved
    rows = []
    for template in templates:
        m = k2.measure(template, harmonics, top["points"])
        if not m["feasible"]:
            continue
        passes = [name for name, (smax, lo, hi) in mods.items()
                  if grid(m["positions"], TOL, smax, lo, hi)]
        if passes:
            rows.append({"template": [list(t) for t in template],
                         "gral_objective": m["gral_objective"],
                         "passes": passes})
    return {"top": top, "harmonics": harmonics, "rows": rows,
            "candidates": len(templates), "cents_ub": mods["new"][0]}


def digest(rows) -> str:
    listed = sorted(rows, key=lambda r: (r["gral_objective"], r["template"]))
    return hashlib.sha256(json.dumps(
        [r["template"] for r in listed]).encode()).hexdigest()


def rescore(seeds, top, harmonics, template) -> dict | None:
    """KBD-005's objective and the excess of KBD-006 and KBD-007 for a
    template, whatever grid model it passes."""
    m = k2.measure(template, harmonics, top["points"])
    octave = k4.octave_of(m)
    if k5.two_octave_violations(m["positions"], octave):
        return None
    w = k4.window_table(seeds, top, m["positions"], octave)
    subs = k4.subset_points(seeds, top)
    return {
        "template": [list(t) for t in template],
        "gral_objective": m["gral_objective"],
        "objective": round(w["subset_objective"]
                           + k4.EIKOSANY_WEIGHT * k4.eikosany_span(m), 6),
        "excess_square": k6.contiguity(subs, m["positions"],
                                       octave)["excess_square"],
        "excess_lumatone": k7.contiguity(subs, m["positions"],
                                         octave)["excess"],
    }


def lists_entry(seeds, name, kbd005, kbd006, kbd007) -> dict:
    t0 = time.time()
    c = classify(seeds)
    rows = c["rows"]
    by = {m: [r for r in rows if m in r["passes"]]
          for m in ("old", "kbd005", "new")}
    out = {
        "seeds": list(seeds), "cents_ub": c["cents_ub"],
        "candidates": c["candidates"],
        "count": {m: len(v) for m, v in by.items()},
        "sha256": {m: digest(v) for m, v in by.items()},
        "kbd005_sha256": kbd005["seedsets"][name]["feasible_sha256"],
    }
    out["reproduces_kbd005"] = out["sha256"]["kbd005"] == out["kbd005_sha256"]
    out["new_equals_kbd005"] = out["sha256"]["new"] == out["sha256"]["kbd005"]
    out["old_equals_kbd005"] = out["sha256"]["old"] == out["sha256"]["kbd005"]
    in5 = {json.dumps(r["template"]) for r in by["kbd005"]}
    innew = {json.dumps(r["template"]) for r in by["new"]}
    inold = {json.dumps(r["template"]) for r in by["old"]}
    top, harmonics = c["top"], c["harmonics"]

    def scored(keys):
        got = []
        for key in sorted(keys):
            template = [tuple(t) for t in json.loads(key)]
            got.append(rescore(seeds, top, harmonics, template)
                       or {"template": json.loads(key),
                           "two_octave_violations": True})
        return got

    out["added_by_new"] = scored(innew - in5)
    out["dropped_by_new"] = scored(in5 - innew)
    out["dropped_by_old"] = scored(in5 - inold)
    winners = {
        "kbd005": kbd005["seedsets"][name]["top"][0]["template"],
        "kbd006": kbd006["seedsets"][name]["winner"]["template"],
        "kbd007": kbd007["seedsets"][name]["winner"]["template"],
    }
    best = {
        "kbd005": kbd005["seedsets"][name]["top"][0]["objective"],
        "kbd006": kbd006["seedsets"][name]["winner"]["excess_square"],
        "kbd007": kbd007["seedsets"][name]["winner"]["excess"],
    }
    field = {"kbd005": "objective", "kbd006": "excess_square",
             "kbd007": "excess_lumatone"}
    out["winners"] = {}
    for label, template in winners.items():
        key = json.dumps(template)
        beaten = [r for r in out["added_by_new"]
                  if field[label] in r and r[field[label]] < best[label]]
        out["winners"][label] = {
            "template": template, "score": best[label],
            "in_new_list": key in innew, "in_old_list": key in inold,
            "beaten_by_added": beaten,
            "stands": key in innew and not beaten,
        }
    out["seconds"] = round(time.time() - t0, 1)
    return out


def same_keys(case, old_case) -> bool:
    return (case.get("measure", {}).get("positions")
            == old_case.get("measure", {}).get("positions"))


def compare(case, old_case) -> dict:
    return {
        "status": case["solver"]["status"],
        "old_status": old_case["solver"]["status"],
        "objective": case["solver"].get("objective"),
        "old_objective": old_case["solver"].get("objective"),
        "same_objective": (case["solver"].get("objective")
                           == old_case["solver"].get("objective")),
        "same_keys": same_keys(case, old_case),
        "template": case.get("measure", {}).get("template"),
        "old_template": old_case.get("measure", {}).get("template"),
        "wall_seconds": case["solver"].get("wall_seconds"),
        "grid_steps_cents": case["solver"].get("grid_steps_cents"),
    }


def gral_state() -> dict:
    import gral
    root = Path(gral.__file__).resolve().parents[2]

    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], check=True,
                              capture_output=True, text=True).stdout
    diff = git("diff", OLD_COMMIT, "HEAD", "--", "src")
    return {"commit": git("rev-parse", "HEAD").strip(),
            "clean": git("status", "--porcelain", "--", "src").strip() == "",
            "src_diff_sha256": hashlib.sha256(diff.encode()).hexdigest()}


def load() -> dict:
    if RESULTS.exists():
        return json.loads(RESULTS.read_text())
    return {"experiment": "KBD-008", "experiment_version": EXPERIMENT_VERSION,
            "scorer": None, "old_gral_commit": OLD_COMMIT,
            "new_gral_commit": NEW_COMMIT,
            "src_diff_sha256": SRC_DIFF_SHA256}


def main_solve() -> None:
    kbd002 = json.loads(k2.RESULTS.read_text())
    out = load()
    state = gral_state()
    out["gral"] = state
    out["gral_is_new_commit"] = (
        state["commit"] == NEW_COMMIT and state["clean"]
        and state["src_diff_sha256"] == SRC_DIFF_SHA256)
    if not out["gral_is_new_commit"]:
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")
        raise SystemExit(f"gral is not at {NEW_COMMIT}: {state}")
    solves = {}
    pts = k2.tonic_135_points()
    for tol in k2.ARM_A_TOLERANCES:
        case = k2.run_case(pts, True, tol)
        case["same_family_as_wilson"] = k2.wilson_family(case)
        cmp = compare(case, kbd002["arm_a"]["cases"][str(tol)])
        cmp["ervs_family"] = case["same_family_as_wilson"]
        solves[f"arm_a/{tol}"] = cmp
        print("A", tol, cmp, flush=True)
        out["solves"] = solves
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")
    for name, seeds in SEEDSETS.items():
        top = k2.top_level(seeds)
        for cname, basis, tol in GRID_B:
            case = k2.run_case(top["points"], basis, tol)
            cmp = compare(case, kbd002["arm_b"][name]["cases"][cname])
            solves[f"arm_b/{name}/{cname}"] = cmp
            print("B", name, cname, cmp, flush=True)
            out["solves"] = solves
            RESULTS.write_text(json.dumps(out, indent=1) + "\n")
    out["ortools_version"] = __import__("ortools").__version__
    RESULTS.write_text(json.dumps(out, indent=1) + "\n")


def main_lists() -> None:
    kbd005 = json.loads(k5.RESULTS.read_text())
    kbd006 = json.loads(k6.RESULTS.read_text())
    kbd007 = json.loads(k7.RESULTS.read_text())
    out = load()
    out["grid_models"] = {
        "old": "steps and fitted pitches in [0, 1200 R] (gral 332cf51)",
        "kbd005": "steps in [0, 1200 R], fitted pitches unbounded "
                  "(what kbd005.py enumerated)",
        "new": "steps and fitted pitches in [0, max cents + R tol] "
               "(gral 5b77ee5)"}
    out.setdefault("lists", {})
    for name, seeds in SEEDSETS.items():
        e = lists_entry(seeds, name, kbd005, kbd006, kbd007)
        out["lists"][name] = e
        print(name, e["seconds"], "s", e["count"],
              "C7", e["reproduces_kbd005"], "new=k5", e["new_equals_kbd005"],
              "old=k5", e["old_equals_kbd005"],
              "added", len(e["added_by_new"]),
              "dropped", len(e["dropped_by_new"]),
              "dropped by old", len(e["dropped_by_old"]),
              {k: v["stands"] for k, v in e["winners"].items()}, flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else ""
    if part == "solve":
        sys.exit(main_solve())
    if part == "lists":
        sys.exit(main_lists())
    sys.exit("usage: kbd008.py solve | lists")
