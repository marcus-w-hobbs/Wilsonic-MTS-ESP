"""Unit tests for kbd004.py (KBD-004). Pure Python: gral and OR-tools
are not CI dependencies, so these tests pin the parts around the solver
and re-derive the committed receipt.

Pins: a subset's window 0 is exactly its inherited keys from KBD-002; a
window only ever moves tones by whole octave vectors; the best window is
never worse than the inherited one; arm A is re-derived from KBD-002's
receipt; every arm B template is feasible, keeps the constraints it
claims, and its tables re-derive; and the solver's objective equals the
objective recomputed from the returned template.

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from math import log2
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd004 as k  # noqa: E402


def norm(x):
    return json.loads(json.dumps(x))


class TestWindows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r2 = json.loads(k.KBD002.read_text())

    def test_window_zero_is_the_inherited_layout(self):
        for name, seeds in k.SEEDSETS.items():
            top = k2.top_level(seeds)
            for cname, case in self.r2["arm_b"][name]["cases"].items():
                pos = case["measure"]["positions"]
                octave = k.octave_of(case["measure"])
                rows = {r["name"]: r for r in case["subsets"]["rows"]}
                for s in k.subset_points(seeds, top):
                    keys = k.window_keys(s["points"], pos, octave, 0)
                    self.assertEqual(
                        {lab: list(q) for lab, q in zip(s["labels"], keys)},
                        rows[s["name"]]["keys"])

    def test_subset_points_in_pitch_order(self):
        for seeds in k.SEEDSETS.values():
            top = k2.top_level(seeds)
            subs = k.subset_points(seeds, top)
            self.assertEqual(len(subs), 72)
            for s in subs:
                self.assertEqual(s["points"], sorted(s["points"]))
                self.assertTrue(all(1 <= p < 2 for p in s["points"]))

    def test_window_moves_by_octaves_only(self):
        pts = [F(1), F(5, 4), F(3, 2)]
        pos = {"1": [0, 0], "5/4": [2, 0], "3/2": [3, 1]}
        self.assertEqual(k.window_keys(pts, pos, (5, 2), 0),
                         [(0, 0), (2, 0), (3, 1)])
        self.assertEqual(k.window_keys(pts, pos, (5, 2), 2),
                         [(5, 2), (7, 2), (3, 1)])

    def test_best_window_picks_the_smaller_box(self):
        # 1 and 15/8 are far apart in the eikosany's octave and adjacent
        # once 1 is taken an octave up.
        pts = [F(1), F(15, 8)]
        pos = {"1": [0, 0], "15/8": [4, 2]}
        b = k.best_window(pts, pos, (5, 2))
        self.assertEqual((b["start"], b["keys"]), (1, [(5, 2), (4, 2)]))
        self.assertEqual((b["width"], b["height"], b["components"]),
                         (2, 1, 1))
        self.assertTrue(b["one_piece_in_some_window"])

    def test_best_window_never_worse_than_inherited(self):
        for name, seeds in k.SEEDSETS.items():
            top = k2.top_level(seeds)
            case = self.r2["arm_b"][name]["cases"]["basis_grid13"]
            pos = case["measure"]["positions"]
            octave = k.octave_of(case["measure"])
            for s in k.subset_points(seeds, top):
                b = k.best_window(s["points"], pos, octave)
                c0 = k.box_cost(k.window_keys(s["points"], pos, octave, 0))
                self.assertLessEqual(k.box_cost(b["keys"]), c0)


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.r2 = json.loads(k.KBD002.read_text())

    def test_arm_a_rederives_from_kbd002(self):
        self.assertEqual(self.r["arm_a"], norm(k.arm_a(self.r2)))

    def test_arm_a_keys_are_octave_copies(self):
        for name in k.SEEDSETS:
            for cname, table in self.r["arm_a"][name].items():
                case = self.r2["arm_b"][name]["cases"][cname]
                octave = k.octave_of(case["measure"])
                inh = {r["name"]: r for r in case["subsets"]["rows"]}
                for row in table["rows"]:
                    for lab, q in row["keys"].items():
                        base = inh[row["name"]]["keys"][lab]
                        n = 1 if lab in row["up"] else 0
                        self.assertEqual(q, [base[0] + n * octave[0],
                                             base[1] + n * octave[1]])
                    self.assertLessEqual(
                        row["width"] + k.Y_WEIGHT * row["height"],
                        inh[row["name"]]["width"]
                        + k.Y_WEIGHT * inh[row["name"]]["height"] + 1e-9)

    def test_arm_b(self):
        self.assertEqual(set(self.r["arm_b"]), set(k.SEEDSETS))
        for name, seeds in k.SEEDSETS.items():
            top = k2.top_level(seeds)
            hs = k2.harmonics_of(top["points"])
            cases = self.r["arm_b"][name]
            self.assertEqual(list(cases), [c[0] for c in k.ARM_B_CONFIGS])
            for cname, basis, tol in k.ARM_B_CONFIGS:
                case = cases[cname]
                tag = f"{name}/{cname}"
                self.assertEqual((case["basis"], case["pitch_grid_tol"]),
                                 (basis, tol))
                self.assertIn(case["solver"]["status"],
                              ("OPTIMAL", "FEASIBLE"), tag)
                m = case["measure"]
                template = tuple(tuple(m["template"][str(h)]) for h in hs)
                self.assertEqual(norm(k2.measure(template, hs,
                                                 top["points"])), m, tag)
                self.assertTrue(m["feasible"], tag)
                self.assertLessEqual(m["width"] - 1, 2 * k.CAP)
                if basis:
                    self.assertEqual(abs(m["det_fifth_octave"]), 1, tag)
                if tol is not None:
                    g = case["solver"]["grid_steps_cents"]
                    for p, (x, y) in m["positions"].items():
                        err = abs(g["x"] * x + g["y"] * y
                                  - 1200 * log2(F(p)))
                        self.assertLessEqual(err, tol + 0.011, f"{tag} {p}")
                self.assertEqual(case["subsets"], norm(k2.subset_table(
                    seeds, top, m["positions"])), tag)
                w = k.window_table(seeds, top, m["positions"],
                                   k.octave_of(m))
                self.assertEqual(case["windows"], norm(w), tag)
                self.assertAlmostEqual(
                    case["solver"]["objective"],
                    w["subset_objective"]
                    + k.EIKOSANY_WEIGHT * k.eikosany_span(m),
                    places=4, msg=tag)
                self.assertLessEqual(case["solver"]["best_bound"],
                                     case["solver"]["objective"] + 1e-6, tag)

    def test_arm_b_search_did_not_leave_its_start(self):
        """The reported result: all six searches ended on KBD-002's
        keyboard, unproved."""
        same = {"subsets_free": "free",
                "subsets_basis_grid13": "basis_grid13"}
        for name in k.SEEDSETS:
            for cname, case in self.r["arm_b"][name].items():
                self.assertEqual(case["solver"]["status"], "FEASIBLE")
                ref = self.r2["arm_b"][name]["cases"][same[cname]]
                self.assertEqual(case["measure"]["positions"],
                                 ref["measure"]["positions"])
                self.assertEqual(case["windows"],
                                 self.r["arm_a"][name][same[cname]])
                self.assertEqual(case["measure"]["periodic_violations"], 0)

    def test_reported_arm_a_numbers(self):
        got = {n: self.r["arm_a"][n]["basis_grid13"]["summary"]["hexany"]
               for n in k.SEEDSETS}
        self.assertEqual({n: (v["one_piece"], v["mean_box_keys"],
                              v["distinct_shapes"], v["moved"])
                          for n, v in got.items()},
                         {"canonical": (4, 19.47, 19, 23),
                          "flagship": (6, 20.0, 16, 19),
                          "marcus": (2, 22.8, 21, 18)})

    def test_arm_b_is_no_worse_than_its_start(self):
        for name, seeds in k.SEEDSETS.items():
            top = k2.top_level(seeds)
            hs = k2.harmonics_of(top["points"])
            for cname, case in self.r["arm_b"][name].items():
                st = case["solver"]["start"]
                m0 = k2.measure([tuple(t) for t in st["template"]], hs,
                                top["points"])
                w0 = k.window_table(seeds, top, m0["positions"],
                                    k.octave_of(m0))
                start_obj = (w0["subset_objective"]
                             + k.EIKOSANY_WEIGHT * k.eikosany_span(m0))
                self.assertLessEqual(case["solver"]["objective"],
                                     start_obj + 1e-6, (name, cname))


if __name__ == "__main__":
    unittest.main()
