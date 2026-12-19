#!/usr/bin/env python3.12
"""KBD-003: one keyboard template per subset family.

KBD-002 mapped the eikosany once and let every subset inherit its keys.
The subsets came out scattered and almost no two shared a shape. This
run asks the opposite question: if every subset of one family (all 30
hexanies, say) must be played with the same hand shape, how large is
that shape, and how many tones change key when I move from one subset to
another?

Slot template. A family is the CPS(m, k) pattern its members share:

    dekany_in   x * (pairs of the other 5 seeds)       m=5 k=2
    dekany_out  triples of 5 seeds                     m=5 k=3
    hexany      x * (pairs of 4 seeds)                 m=4 k=2
    tetrad_in   x * y * (one of 4 seeds)               m=4 k=1
    tetrad_out  triples of 4 seeds                     m=4 k=3

A member's m free seeds are octave-reduced to [1, 2) and sorted, and the
i-th of them takes slot i. The template is one integer vector per slot,
S_1..S_m, and one octave vector O. A tone that uses slots C sits at the
sum of S_i for i in C, give or take whole octave vectors. The set of
keys {sum_C S + n O} is therefore the same for every member of the
family, which is what "same hand shape" means here.

Each member is laid out as KBD-002 laid out the eikosany: its lowest
tone at the origin, the other tones in the octave above it, and the
octave itself at O. The constraint is gral's increasing-pitch rule
(two keys in one row must rise in pitch left to right, two keys in one
column must rise bottom to top), applied to every member over two
adjacent octaves. The objective is gral's: the widest member window
plus 1.01 times the tallest, with a small tie-break on the vectors.

The model is written here directly on OR-tools CP-SAT because gral's
`box_opt` maps prime harmonics, and a slot is not a prime. The
increasing-pitch rule is a reimplementation of
`gral.box_opt.add_increasing_pitch_constraint` (commit 332cf51, MIT).

Everything except `solve()` is pure Python, and the tests re-derive the
receipt without the solver.

    python3.12 -m venv venv && venv/bin/pip install ortools
    venv/bin/python kbd003.py

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction
from itertools import combinations
from math import prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402

RESULTS = HERE / "results" / "kbd003.json"
KBD002 = HERE / "results" / "kbd002.json"
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = k2.SEEDSETS
FAMILIES = {  # kind: (free seeds m, slots per tone k)
    "dekany_in": (5, 2),
    "dekany_out": (5, 3),
    "hexany": (4, 2),
    "tetrad_in": (4, 1),
    "tetrad_out": (4, 3),
}
BOUND = 30            # slot and octave vector coordinates lie in [-BOUND, BOUND]
Y_WEIGHT = 1.01       # gral's direction weight
TIE_WEIGHT = 1e-4
FAMILY_TIME_LIMIT = 300.0
MEMBER_TIME_LIMIT = 60.0
NUM_WORKERS = 4
RANDOM_SEED = 0
SPAN = 3              # octaves each way in the periodic check


# ---------------------------------------------------------------------------
# members
# ---------------------------------------------------------------------------


def floor_log2(r: Fraction) -> int:
    """The integer n with 2**n <= r < 2**(n+1), exactly."""
    n = 0
    while r >= 2:
        r /= 2
        n += 1
    while r < 1:
        r *= 2
        n -= 1
    return n


def members(seeds, kind) -> list[dict]:
    """Every subset of one family, with its tones written on slots.

    Each tone carries: its label, the slots it uses, `shift` (how many
    octave vectors to subtract so that it lies in the octave above the
    member's lowest tone) and `pitch` (its ratio above that lowest tone,
    in [1, 2)). Tones are in pitch order, so the first is the origin."""
    m, k = FAMILIES[kind]
    out = []
    for s in k2.subsets(seeds):
        if s["kind"] != kind:
            continue
        fixed = tuple(s["fixed_in"])
        free = [v for v in sorted(seeds)
                if v not in fixed and v not in s["fixed_out"]]
        assert len(free) == m and k + len(fixed) == 3
        slots = sorted(free, key=lambda v: (k2.reduce_octave(Fraction(v)), v))
        red = [k2.reduce_octave(Fraction(v)) for v in slots]
        raw = []
        for c in combinations(range(m), k):
            triple = tuple(sorted(fixed + tuple(slots[i] for i in c)))
            raw.append((prod(red[i] for i in c), c, triple))
        low = min(u for u, _, _ in raw)
        tones = []
        for u, c, triple in raw:
            n = floor_log2(u / low)
            tones.append({"label": k2.label(triple), "slots": list(c),
                          "shift": n, "pitch": u / low / 2 ** n})
        tones.sort(key=lambda t: t["pitch"])
        assert tones[0]["pitch"] == 1 and tones[0]["shift"] == 0
        assert sorted(tuple(sorted(t)) for t in s["triples"]) == sorted(
            tuple(sorted(int(v) for v in t["label"].split("·")))
            for t in tones)
        out.append({"name": s["name"], "slot_seeds": slots, "tones": tones})
    return out


# ---------------------------------------------------------------------------
# geometry (pure Python)
# ---------------------------------------------------------------------------


def window(member, S, O) -> list[tuple[int, int]]:
    """Key of every tone of a member, lowest tone at (0, 0)."""
    base = member["tones"][0]["slots"]
    bx = sum(S[i][0] for i in base)
    by = sum(S[i][1] for i in base)
    keys = []
    for t in member["tones"]:
        x = sum(S[i][0] for i in t["slots"]) - bx - t["shift"] * O[0]
        y = sum(S[i][1] for i in t["slots"]) - by - t["shift"] * O[1]
        keys.append((x, y))
    return keys


def violations(member, S, O, span=SPAN) -> int:
    """gral's rule over octaves -span..span: pairs of keys that coincide,
    or share a row or a column without pitch rising."""
    keys = []
    for t, (x, y) in zip(member["tones"], window(member, S, O)):
        for j in range(-span, span + 1):
            keys.append((t["pitch"] * Fraction(2) ** j,
                         x + j * O[0], y + j * O[1]))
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


def box(keys, O) -> tuple[int, int]:
    """Width and height of the window, octave key included."""
    pts = list(keys) + [tuple(O)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def objective(mems, S, O) -> float:
    boxes = [box(window(m, S, O), O) for m in mems]
    w = max(b[0] for b in boxes) - 1
    h = max(b[1] for b in boxes) - 1
    tie = sum(abs(v) for s in S for v in s) + abs(O[0]) + abs(O[1])
    return round(w + Y_WEIGHT * h + TIE_WEIGHT * tie, 6)


def mod_octave(d, O) -> tuple:
    """A canonical name for the class of d modulo whole octave vectors."""
    ox, oy = O
    cross = d[0] * oy - d[1] * ox           # unchanged by adding O
    if (ox, oy) == (0, 0):
        return (cross, d[0], d[1])
    along = d[0] * ox + d[1] * oy           # changes by |O|^2 per octave
    return (cross, along % (ox * ox + oy * oy))


def kept(a, keys_a, b, keys_b, O) -> tuple[int, int]:
    """Shared tones of two members, and how many of them keep their key
    (up to octaves) under the best single translation of one layout."""
    pa = {t["label"]: xy for t, xy in zip(a["tones"], keys_a)}
    pb = {t["label"]: xy for t, xy in zip(b["tones"], keys_b)}
    shared = sorted(set(pa) & set(pb))
    if not shared:
        return 0, 0
    classes = {}
    for lab in shared:
        d = (pb[lab][0] - pa[lab][0], pb[lab][1] - pa[lab][1])
        c = mod_octave(d, O)
        classes[c] = classes.get(c, 0) + 1
    return len(shared), max(classes.values())


def measure(mems, S, O) -> dict:
    S = [tuple(s) for s in S]
    O = tuple(O)
    rows = []
    for m in mems:
        keys = window(m, S, O)
        w, h = box(keys, O)
        rows.append({
            "name": m["name"],
            "slot_seeds": m["slot_seeds"],
            "keys": {t["label"]: list(xy) for t, xy in zip(m["tones"], keys)},
            "width": w, "height": h,
            "components": k2.components(keys),
            "violations": violations(m, S, O),
        })
    pairs = shared = same = 0
    for a, b in combinations(range(len(mems)), 2):
        n, kp = kept(mems[a], window(mems[a], S, O),
                     mems[b], window(mems[b], S, O), O)
        if n >= 2:
            pairs += 1
            shared += n
            same += kp
    return {
        "slots": [list(s) for s in S], "octave": list(O),
        "width": max(r["width"] for r in rows),
        "height": max(r["height"] for r in rows),
        "objective": objective(mems, S, O),
        "one_piece": sum(r["components"] == 1 for r in rows),
        "violations": sum(r["violations"] for r in rows),
        "remap": {"pairs_sharing_2_or_more": pairs, "shared_tones": shared,
                  "kept": same,
                  "kept_fraction": round(same / shared, 4) if shared else None},
        "members": rows,
    }


def inherited(kbd002, seedset, kind) -> dict:
    """What KBD-002 measured for the same subsets on inherited keys."""
    out = {}
    for case in ("free", "basis_grid13"):
        rows = [r for r in
                kbd002["arm_b"][seedset]["cases"][case]["subsets"]["rows"]
                if r["kind"] == kind]
        out[case] = {
            "mean_box_keys": round(sum(r["width"] * r["height"] for r in rows)
                                   / len(rows), 2),
            "max_box": [max(r["width"] for r in rows),
                        max(r["height"] for r in rows)],
            "one_piece": sum(r["components"] == 1 for r in rows),
        }
    return out


# ---------------------------------------------------------------------------
# solver
# ---------------------------------------------------------------------------


def solve(mems, m, time_limit) -> dict:
    import ortools
    from ortools.sat.python import cp_model

    model = cp_model.CpModel()
    S = [[model.new_int_var(-BOUND, BOUND, f"S{i}{d}") for d in "xy"]
         for i in range(m)]
    O = [model.new_int_var(-BOUND, BOUND, f"O{d}") for d in "xy"]
    for d in range(2):          # only differences of slot sums matter
        model.add(S[0][d] == 0)
    W = [model.new_int_var(0, 6 * BOUND, f"W{d}") for d in "xy"]

    for mi, mem in enumerate(mems):
        base = mem["tones"][0]["slots"]
        pos = []                # (pitch, [x expr, y expr]) over two octaves
        win = []
        for t in mem["tones"]:
            e = [sum(S[i][d] for i in t["slots"]) - sum(S[i][d] for i in base)
                 - t["shift"] * O[d] for d in range(2)]
            win.append(e)
            pos.append((t["pitch"], e))
            pos.append((t["pitch"] * 2, [e[d] + O[d] for d in range(2)]))
        pos.sort(key=lambda p: p[0])
        for a in range(len(pos)):
            for b in range(a + 1, len(pos)):
                ea, eb = pos[a][1], pos[b][1]
                same = [model.new_bool_var(f"same{mi}_{a}_{b}_{d}")
                        for d in range(2)]
                for d in range(2):
                    model.add(ea[d] == eb[d]).only_enforce_if(same[d])
                    model.add(ea[d] != eb[d]).only_enforce_if(~same[d])
                    model.add(ea[d] < eb[d]).only_enforce_if(same[1 - d])
        for d in range(2):
            lo = model.new_int_var(-3 * BOUND, 0, f"lo{mi}{d}")
            hi = model.new_int_var(0, 3 * BOUND, f"hi{mi}{d}")
            for e in win + [O]:
                model.add(lo <= (e[d] if e is not O else O[d]))
                model.add((e[d] if e is not O else O[d]) <= hi)
            model.add(W[d] >= hi - lo)

    tie = 0
    for v in [s[d] for s in S for d in range(2)] + O:
        a = model.new_int_var(0, BOUND, "")
        model.add_abs_equality(a, v)
        tie += a
    model.minimize(W[0] + Y_WEIGHT * W[1] + TIE_WEIGHT * tie)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = NUM_WORKERS
    solver.parameters.random_seed = RANDOM_SEED
    t0 = time.time()
    status = solver.status_name(solver.solve(model))
    out = {"status": status, "wall_seconds": round(time.time() - t0, 1),
           "ortools_version": ortools.__version__}
    if status in ("OPTIMAL", "FEASIBLE"):
        out["objective"] = round(solver.objective_value, 6)
        out["best_bound"] = round(solver.best_objective_bound, 6)
        out["slots"] = [[solver.value(v) for v in s] for s in S]
        out["octave"] = [solver.value(v) for v in O]
    return out


def run_family(seeds, kind, kbd002=None, seedset=None, alone=True) -> dict:
    m, _ = FAMILIES[kind]
    mems = members(seeds, kind)
    s = solve(mems, m, FAMILY_TIME_LIMIT)
    out = {"solver": s}
    if "slots" in s:
        out["measure"] = measure(mems, s["slots"], s["octave"])
    if alone:
        rows = []
        for mem in mems:
            a = solve([mem], m, MEMBER_TIME_LIMIT)
            row = {"name": mem["name"], "status": a["status"],
                   "wall_seconds": a["wall_seconds"]}
            if "slots" in a:
                w, h = box(window(mem, a["slots"], a["octave"]), a["octave"])
                row.update(slots=a["slots"], octave=a["octave"],
                           width=w, height=h, objective=a["objective"],
                           best_bound=a["best_bound"],
                           violations=violations(mem, a["slots"], a["octave"]))
            rows.append(row)
        out["alone"] = rows
    if kbd002 is not None:
        out["inherited"] = inherited(kbd002, seedset, kind)
    return out


def main() -> None:
    kbd002 = json.loads(KBD002.read_text())
    out = {
        "experiment": "KBD-003", "experiment_version": EXPERIMENT_VERSION,
        "scorer": None,
        "model": "slot template on CP-SAT; increasing-pitch rule after "
                 "gral.box_opt (332cf51)",
        "params": {"bound": BOUND, "y_weight": Y_WEIGHT,
                   "tie_weight": TIE_WEIGHT,
                   "family_time_limit": FAMILY_TIME_LIMIT,
                   "member_time_limit": MEMBER_TIME_LIMIT,
                   "num_workers": NUM_WORKERS, "random_seed": RANDOM_SEED,
                   "periodic_span": SPAN},
        "families": {k: list(v) for k, v in FAMILIES.items()},
        "seedsets": {},
    }
    for name, seeds in SEEDSETS.items():
        entry = {"seeds": list(seeds), "families": {}}
        out["seedsets"][name] = entry
        for kind in FAMILIES:
            f = run_family(seeds, kind, kbd002, name)
            entry["families"][kind] = f
            s = f["solver"]
            msr = f.get("measure", {})
            print(name, kind, s["status"], s["wall_seconds"],
                  s.get("objective"), s.get("best_bound"),
                  msr.get("width"), msr.get("height"), msr.get("one_piece"),
                  msr.get("violations"), msr.get("remap"),
                  "alone max w+h",
                  max((r.get("width", 0) + r.get("height", 0)
                       for r in f["alone"]), default=None),
                  flush=True)
            RESULTS.write_text(json.dumps(out, indent=1, default=str) + "\n")
    import ortools
    out["ortools_version"] = ortools.__version__
    RESULTS.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print("wrote", RESULTS)


if __name__ == "__main__":
    sys.exit(main())
