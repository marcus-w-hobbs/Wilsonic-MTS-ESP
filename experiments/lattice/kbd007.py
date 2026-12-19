#!/usr/bin/env python3.12
"""KBD-007: the contiguity ranking of KBD-006 on the Lumatone's hexagons.

KBD-006 ranked KBD-005's complete lists by excess pieces on a square
grid with corners, and showed that the answer changes when the grid is
made hexagonal. Marcus chose the Lumatone. This run makes the Lumatone's
adjacency the registered one.

Geometry. A Lumatone has 280 hexagonal keys in horizontal rows, each
row half a key along from the one above, on five identical boards of 56
keys (rows of 2, 5, 6, 6, 6, 6, 6, 6, 6, 5, 2). I use x for one key to
the right and y for one key down and to the right, toward the player.
In those coordinates a key's six neighbours are (1,0), (-1,0), (0,1),
(0,-1), (1,-1), (-1,1), which is KBD-006's `hex_a`, and each board is
the one before it moved by (5,2). The same adjacency holds if y is read
up and to the right instead, and then the board step is (7,-2). Sources
for the board shape and the step are named in LOG.md.

Rule. As KBD-006: a subset may be played in any one-octave window that
starts on one of its tones; its pieces are the fewest connected groups
of keys over those windows; a template's score is the sum over the 72
subsets of (pieces - 1); ties are broken by KBD-005's objective, then by
the template.

Also measured, for the top of each ranking and the earlier keyboards:
how many complete octaves of the eikosany fit on the 280 keys, with y
read either way and the keyboard moved anywhere, and whether 2/1 sits on
the board step, so that every board carries the same layout.

Pure Python, no solver and no third-party imports.

    python3.12 kbd007.py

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
import kbd006 as k6  # noqa: E402

RESULTS = HERE / "results" / "kbd007.json"
KBD006 = k6.RESULTS
EXPERIMENT_VERSION = "1.0.0"

SEEDSETS = k2.SEEDSETS
TOP_N = 25
KINDS = k4.KINDS
LUMATONE = k6.ADJACENCY["hex_a"]

# One board, top row first: (keys in the row, x of its first key), with
# x to the right and y down and to the right.
BOARD_ROWS = ((2, 0), (5, 0), (6, -1), (6, -1), (6, -2), (6, -2),
              (6, -3), (6, -3), (6, -4), (5, -3), (2, -1))
BOARD_STEP = (5, 2)
BOARDS = 5
BOARD_STEP_UP = (7, -2)   # the same step when y is read up and right


def board() -> list:
    return [(x0 + i, y) for y, (n, x0) in enumerate(BOARD_ROWS)
            for i in range(n)]


def lumatone() -> frozenset:
    """All 280 keys in (right, down-right) coordinates."""
    return frozenset((x + b * BOARD_STEP[0], y + b * BOARD_STEP[1])
                     for b in range(BOARDS) for x, y in board())


def to_down(xy) -> tuple:
    """A key given with y up and to the right, in (right, down-right)."""
    return (xy[0] + xy[1], -xy[1])


def fit(positions, octave, keys=None) -> dict:
    """Most complete octaves of the eikosany on the Lumatone, over both
    readings of y and every translation; then most tones on keys."""
    keys = keys or lumatone()
    kx = [q[0] for q in keys]
    ky = [q[1] for q in keys]
    best = None
    for reading in ("down_right", "up_right"):
        conv = (lambda q: tuple(q)) if reading == "down_right" else to_down
        pts = [conv(q) for q in positions]
        o = conv(octave)
        shifted = []
        for n in range(-8, 9):
            shifted.append([(x + n * o[0], y + n * o[1]) for x, y in pts])
        x0, y0 = pts[0]
        for tx in range(min(kx) - x0, max(kx) - x0 + 1):
            for ty in range(min(ky) - y0, max(ky) - y0 + 1):
                if (x0 + tx, y0 + ty) not in keys:
                    continue   # octave 0's first tone must be on a key
                complete = 0
                tones = 0
                for octv in shifted:
                    on = sum((x + tx, y + ty) in keys for x, y in octv)
                    tones += on
                    complete += on == len(octv)
                key = (-complete, -tones, reading != "down_right", tx, ty)
                if best is None or key < best:
                    best = key
    return {"complete_octaves": -best[0], "tones_on_keys": -best[1],
            "reading": "up_right" if best[2] else "down_right",
            "shift": [best[3], best[4]]}


def on_board_step(octave) -> str | None:
    if tuple(octave) == BOARD_STEP:
        return "down_right"
    if tuple(octave) == BOARD_STEP_UP:
        return "up_right"
    return None


def contiguity(subs, positions, octave) -> dict:
    pieces = [min(k6.components(k4.window_keys(s["points"], positions,
                                               octave, start), LUMATONE)
                  for start in range(len(s["points"]))) for s in subs]
    return {
        "excess": sum(pieces) - len(pieces),
        "one_piece": {kind: sum(p == 1 for p, s in zip(pieces, subs)
                                if s["kind"] in kinds)
                      for kind, kinds in KINDS.items()},
        "one_piece_total": sum(p == 1 for p in pieces),
    }


def window_table(seeds, top, positions, octave) -> dict:
    """KBD-006's page table with the Lumatone's adjacency."""
    subs = k4.subset_points(seeds, top)
    rows = []
    for s in subs:
        b = k6.best_window(s["points"], positions, octave, LUMATONE)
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
        rs = [r for r in rows if r["kind"] in kinds]
        summary[name] = {
            "count": len(rs),
            "one_piece": sum(r["components"] == 1 for r in rs),
            "excess_pieces": sum(r["components"] - 1 for r in rs),
            "mean_box_keys": round(sum(r["width"] * r["height"]
                                       for r in rs) / len(rs), 2),
            "distinct_shapes": len({json.dumps(r["shape"]) for r in rs}),
        }
    return {"rows": rows, "summary": summary}


def score_template(seeds, top, harmonics, subs, template) -> dict | None:
    row = k5.assess(seeds, top, harmonics, template)
    if row is None:
        return None
    pos = k2.place(template, harmonics, top["points"])
    positions = {str(p): list(xy) for p, xy in pos.items()}
    octave = tuple(positions["2"])
    out = {key: row[key] for key in (
        "template", "gral_objective", "width", "height", "hnf")}
    out["objective"] = row.get("objective")
    out["octave"] = list(octave)
    out["board_step"] = on_board_step(octave)
    out.update(contiguity(subs, positions, octave))
    return out


def rank_key(r):
    return (r["excess"], r["objective"], r["template"])


def positions_of(seeds, template):
    top = k2.top_level(seeds)
    harmonics = k2.harmonics_of(top["points"])
    pos = k2.place([tuple(t) for t in template], harmonics, top["points"])
    return {str(p): list(xy) for p, xy in pos.items()}


def with_fit(seeds, row) -> dict:
    top = k2.top_level(seeds)
    pos = positions_of(seeds, row["template"])
    pts = [pos[str(p)] for p in top["points"]]
    return dict(row, lumatone_fit=fit(pts, row["octave"]))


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
    ranked = sorted(rows, key=rank_key)
    hist = {}
    for r in ranked:
        hist[r["excess"]] = hist.get(r["excess"], 0) + 1
    stepped = [r for r in ranked if r["board_step"]]
    return {
        "harmonics": [str(h) for h in harmonics],
        "seconds": round(time.time() - t0, 1),
        "feasible": len(rows), "feasible_sha256": digest,
        "excess_histogram": {str(k): hist[k] for k in sorted(hist)},
        "on_board_step": len(stepped),
        "_rows": ranked, "_stepped": stepped,
    }


def find(rows, seeds, target_positions):
    for i, r in enumerate(rows):
        if positions_of(seeds, r["template"]) == target_positions:
            return i + 1, r
    return None, None


def main() -> None:
    kbd002 = json.loads(k5.KBD002.read_text())
    kbd005 = json.loads(k5.RESULTS.read_text())
    kbd006 = json.loads(KBD006.read_text())
    out = {"experiment": "KBD-007", "experiment_version": EXPERIMENT_VERSION,
           "scorer": None,
           "rule": "sum over 72 subsets of (fewest pieces over its "
                   "one-octave windows - 1) with the Lumatone's six "
                   "neighbours; ties by KBD-005 objective",
           "adjacency": [list(v) for v in LUMATONE],
           "lumatone": {"keys": len(lumatone()), "boards": BOARDS,
                        "board_rows": [list(r) for r in BOARD_ROWS],
                        "board_step": list(BOARD_STEP),
                        "board_step_up_right": list(BOARD_STEP_UP)},
           "seedsets": {}}
    for name, seeds in SEEDSETS.items():
        entry = run(seeds)
        rows = entry.pop("_rows")
        stepped = entry.pop("_stepped")
        entry["seeds"] = list(seeds)
        old = kbd006["seedsets"][name]
        entry["same_list_as_kbd005"] = (
            entry["feasible_sha256"]
            == kbd005["seedsets"][name]["feasible_sha256"])
        entry["same_winner_as_kbd006_hex_a"] = (
            rows[0]["template"] == old["winner_hex_a"]["template"]
            and rows[0]["excess"] == old["winner_hex_a"]["excess_hex_a"])
        entry["tied_at_lowest"] = sum(r["excess"] == rows[0]["excess"]
                                      for r in rows)
        entry["winner"] = with_fit(seeds, rows[0])
        entry["top"] = [with_fit(seeds, r) for r in rows[:TOP_N]]
        entry["best_on_board_step"] = (
            {"rank": rows.index(stepped[0]) + 1,
             "row": with_fit(seeds, stepped[0])} if stepped else None)
        ref = {}
        for label, target in (
                ("kbd002", kbd002["arm_b"][name]["cases"]["basis_grid13"]
                 ["measure"]["positions"]),
                ("kbd005_best", kbd005["seedsets"][name]["best_case"]
                 ["measure"]["positions"]),
                ("kbd006_winner", old["winner_case"]["measure"]
                 ["positions"])):
            rank, r = find(rows, seeds, target)
            ref[label] = {"rank": rank, "row": with_fit(seeds, r)}
        entry["references"] = ref
        entry["winner_case"] = case_for_page(seeds, entry["winner"])
        if entry["harmonics"] == [str(h) for h in k1.HARMONICS]:
            wil = [list(h) for h in k1.hnf2(k1.WILSON_TEMPLATE)]
            entry["winner"]["ervs_family"] = entry["winner"]["hnf"] == wil
        out["seedsets"][name] = entry
        w = entry["winner"]
        print(name, entry["seconds"], "s", entry["feasible"],
              "C4", entry["same_list_as_kbd005"],
              "C5", entry["same_winner_as_kbd006_hex_a"],
              "winner", w["excess"], w["one_piece"], w["template"],
              f"{w['width']}x{w['height']}", w["lumatone_fit"],
              "tied", entry["tied_at_lowest"],
              "on step", entry["on_board_step"],
              entry["best_on_board_step"] and (
                  entry["best_on_board_step"]["rank"],
                  entry["best_on_board_step"]["row"]["excess"],
                  entry["best_on_board_step"]["row"]["lumatone_fit"]),
              {k: (v["rank"], v["row"]["excess"],
                   v["row"]["one_piece_total"],
                   v["row"]["lumatone_fit"]["complete_octaves"])
               for k, v in ref.items()}, flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
