#!/usr/bin/env python3.12
"""KBD-006: the complete lists of KBD-005, re-ranked by contiguity.

KBD-005 listed every basis + 13 cent template inside the cap and ranked
them by the summed box sizes of the 72 subsets. That objective does not
count pieces, and "can I play this subset without jumping" is a question
about pieces. This run makes the same lists again and ranks them by how
contiguous the subsets are.

Rule. A subset may be played in any one-octave window that starts on one
of its tones (KBD-004). Its pieces are the fewest connected groups of
keys over those windows. A template's score is its excess pieces: the
sum over all 72 subsets of (pieces - 1). Zero would mean every subset is
in one piece. Ties are broken by KBD-005's objective, then by the
template itself.

Adjacency. The registered ranking uses the adjacency of KBD-002 to
KBD-005: keys touch by an edge or a corner of a square grid. Because a
real generalized keyboard is hexagonal, the excess is also computed for
the two ways of turning the square grid into hexagons (dropping one
diagonal or the other), and the winners under those are reported.

Pure Python, no solver and no third-party imports.

    python3.12 kbd006.py

No scorer is involved: keyboard geometry only.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd001 as k1  # noqa: E402
import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402

RESULTS = HERE / "results" / "kbd006.json"
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = k2.SEEDSETS
TOP_N = 25
ADJACENCY = {
    "square": tuple(k2.KING),
    "hex_a": ((1, 0), (-1, 0), (0, 1), (0, -1), (1, -1), (-1, 1)),
    "hex_b": ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1)),
}
KINDS = k4.KINDS


def components(keys, neighbours) -> int:
    left = set(keys)
    n = 0
    while left:
        n += 1
        stack = [left.pop()]
        while stack:
            x, y = stack.pop()
            for dx, dy in neighbours:
                q = (x + dx, y + dy)
                if q in left:
                    left.remove(q)
                    stack.append(q)
    return n


def best_window(points, positions, octave, neighbours) -> dict:
    """Fewest pieces, then the smallest box (width + 1.01 height), then
    the lowest start."""
    best = None
    for start in range(len(points)):
        keys = k4.window_keys(points, positions, octave, start)
        key = (components(keys, neighbours), k4.box_cost(keys)[0], start)
        if best is None or key < best[0]:
            best = (key, keys)
    (pieces, _, start), keys = best
    xs = [q[0] for q in keys]
    ys = [q[1] for q in keys]
    return {"start": start, "keys": keys, "components": pieces,
            "width": max(xs) - min(xs) + 1, "height": max(ys) - min(ys) + 1}


def contiguity(subs, positions, octave) -> dict:
    """Excess pieces under each adjacency, and for the square grid the
    number of subsets in one piece, by kind."""
    out = {}
    for name, nb in ADJACENCY.items():
        pieces = [min(components(k4.window_keys(s["points"], positions,
                                                octave, start), nb)
                      for start in range(len(s["points"]))) for s in subs]
        out[f"excess_{name}"] = sum(pieces) - len(pieces)
        if name == "square":
            out["one_piece"] = {
                kind: sum(p == 1 for p, s in zip(pieces, subs)
                          if s["kind"] in kinds)
                for kind, kinds in KINDS.items()}
            out["one_piece_total"] = sum(p == 1 for p in pieces)
    return out


def window_table(seeds, top, positions, octave) -> dict:
    """KBD-004's table, with each subset's window chosen for contiguity
    (square adjacency) instead of for box size."""
    rows = []
    for s in k4.subset_points(seeds, top):
        b = best_window(s["points"], positions, octave, ADJACENCY["square"])
        rows.append({
            "name": s["name"], "kind": s["kind"],
            "start": s["labels"][b["start"]],
            "up": s["labels"][:b["start"]],
            "keys": {lab: list(q) for lab, q in zip(s["labels"], b["keys"])},
            "width": b["width"], "height": b["height"],
            "components": b["components"],
            "shape": [list(q) for q in k2.shape(b["keys"])],
        })
    summary = {}
    for name, kinds in KINDS.items():
        sel = [r for r in rows if r["kind"] in kinds]
        summary[name] = {
            "count": len(sel),
            "distinct_shapes": len({json.dumps(r["shape"]) for r in sel}),
            "one_piece": sum(r["components"] == 1 for r in sel),
            "excess_pieces": sum(r["components"] - 1 for r in sel),
            "moved": sum(bool(r["up"]) for r in sel),
            "mean_box_keys": round(sum(r["width"] * r["height"] for r in sel)
                                   / len(sel), 2),
        }
    return {"rows": rows, "summary": summary}


def score_template(seeds, top, harmonics, subs, template) -> dict | None:
    """None unless the template is in KBD-005's feasible list."""
    row = k5.assess(seeds, top, harmonics, template)
    if row is None:
        return None
    pos = k2.place(template, harmonics, top["points"])
    positions = {str(p): list(xy) for p, xy in pos.items()}
    octave = tuple(positions["2"])
    out = {key: row[key] for key in (
        "template", "gral_objective", "width", "height", "hnf",
        "periodic_violations", "two_octave_violations")}
    out["objective"] = row.get("objective")
    out.update(contiguity(subs, positions, octave))
    return out


def rank_key(adjacency):
    return lambda r: (r[f"excess_{adjacency}"], r["objective"], r["template"])


def case_for_page(seeds, row) -> dict:
    top = k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    m = k2.measure([tuple(t) for t in row["template"]], harmonics,
                   top["points"])
    case = {"basis": True, "pitch_grid_tol": k5.TOL,
            "solver": {"status": "ENUMERATED"},
            "measure": m,
            "subsets": k2.subset_table(seeds, top, m["positions"]),
            "windows": window_table(seeds, top, m["positions"],
                                    k4.octave_of(m))}
    case["same_family_as_wilson"] = k2.wilson_family(case)
    return case


def run(seeds) -> dict:
    top = k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    subs = k4.subset_points(seeds, top)
    t0 = time.time()
    rows = []
    for template in k5.enumerate_templates(top["points"], harmonics):
        r = score_template(seeds, top, harmonics, subs, template)
        if r:
            rows.append(r)
    listed = sorted(rows, key=lambda r: (r["gral_objective"], r["template"]))
    digest = hashlib.sha256(json.dumps(
        [r["template"] for r in listed]).encode()).hexdigest()
    assert all(r["objective"] is not None for r in rows)
    ranked = sorted(rows, key=rank_key("square"))
    hist = {}
    for r in ranked:
        hist[r["excess_square"]] = hist.get(r["excess_square"], 0) + 1
    out = {
        "harmonics": [str(h) for h in harmonics],
        "seconds": round(time.time() - t0, 1),
        "feasible": len(rows), "feasible_sha256": digest,
        "winner": ranked[0],
        "top": ranked[:TOP_N],
        "excess_histogram": {str(k): hist[k] for k in sorted(hist)},
        "winner_hex_a": min(rows, key=rank_key("hex_a")),
        "winner_hex_b": min(rows, key=rank_key("hex_b")),
        "_rows": ranked,
    }
    return out


def find(rows, positions_of, target_positions):
    for i, r in enumerate(rows):
        if positions_of(r) == target_positions:
            return i + 1, r
    return None, None


def main() -> None:
    kbd002 = json.loads(k5.KBD002.read_text())
    kbd005 = json.loads(k5.RESULTS.read_text())
    out = {"experiment": "KBD-006", "experiment_version": EXPERIMENT_VERSION,
           "scorer": None,
           "rule": "sum over 72 subsets of (fewest pieces over its "
                   "one-octave windows - 1); ties by KBD-005 objective",
           "adjacency": {k: [list(v) for v in nb]
                         for k, nb in ADJACENCY.items()},
           "seedsets": {}}
    for name, seeds in SEEDSETS.items():
        entry = run(seeds)
        rows = entry.pop("_rows")
        top = k2.top_level(seeds)
        harmonics = k2.harmonics_of(top["points"])

        def positions_of(r):
            pos = k2.place([tuple(t) for t in r["template"]], harmonics,
                           top["points"])
            return {str(p): list(xy) for p, xy in pos.items()}

        entry["seeds"] = list(seeds)
        entry["same_list_as_kbd005"] = (
            entry["feasible_sha256"]
            == kbd005["seedsets"][name]["feasible_sha256"])
        ref = {}
        for label, target in (
                ("kbd002", kbd002["arm_b"][name]["cases"]["basis_grid13"]
                 ["measure"]["positions"]),
                ("kbd005_best", kbd005["seedsets"][name]["best_case"]
                 ["measure"]["positions"])):
            rank, r = find(rows, positions_of, target)
            ref[label] = {"rank": rank, "row": r}
        entry["references"] = ref
        entry["winner_case"] = case_for_page(seeds, entry["winner"])
        if entry["harmonics"] == [str(h) for h in k1.HARMONICS]:
            wil = [list(h) for h in k1.hnf2(k1.WILSON_TEMPLATE)]
            entry["winner"]["ervs_family"] = entry["winner"]["hnf"] == wil
        out["seedsets"][name] = entry
        w = entry["winner"]
        print(name, entry["seconds"], "s", entry["feasible"],
              "same list", entry["same_list_as_kbd005"], "winner",
              w["excess_square"], w["one_piece"], w["template"],
              f"{w['width']}x{w['height']}", w["objective"],
              "kbd002 rank", ref["kbd002"]["rank"],
              ref["kbd002"]["row"]["excess_square"],
              "kbd005 rank", ref["kbd005_best"]["rank"],
              ref["kbd005_best"]["row"]["excess_square"],
              "hex", w["excess_hex_a"], w["excess_hex_b"],
              entry["winner_hex_a"]["template"] == w["template"],
              entry["winner_hex_b"]["template"] == w["template"],
              flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
