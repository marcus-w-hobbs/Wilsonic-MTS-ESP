"""Unit tests for kbd001.py (KBD-001). Pure Python: the solver (gral +
OR-tools) is not a CI dependency, so these tests pin the parts around it
and re-derive every property the committed receipt reports.

Pins: the eikosany point set equals the Scala archive's eikosany.scl;
exponents over (2/1, 3/2, 5/4, 7/4, 11/8) multiply back to the ratio;
the Hermite normal form reproduces the family table in Ratan 2026
(Table of Hermite normal forms: A1, A2, A3 one family, A4 another);
`measure` flags shared keys and non-rising rows; and the receipt's
templates, when re-measured here, give exactly the receipt's numbers,
its feasibility claims and its prediction verdicts.

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import kbd001 as k  # noqa: E402

REPO = Path(__file__).resolve().parents[3]


class TestObject(unittest.TestCase):
    def test_matches_scala_archive(self):
        lines = [ln.strip() for ln in
                 (REPO / "scl" / "eikosany.scl").read_text().splitlines()
                 if ln.strip() and not ln.startswith("!")]
        tones = tuple(F(x) for x in lines[2:])
        self.assertEqual(len(tones), 20)
        self.assertEqual(k.eikosany_points(), (F(1),) + tones)

    def test_exponents_multiply_back(self):
        for r in k.eikosany_points():
            prod = F(1)
            for h, e in zip(k.HARMONICS, k.exponents(r)):
                prod *= h ** e
            self.assertEqual(prod, r)

    def test_exponents_rejects_higher_primes(self):
        with self.assertRaises(ValueError):
            k.exponents(F(13, 8))


class TestHermite(unittest.TestCase):
    # Ratan 2026, Appendix B; columns 3/2, 2/1, 5/4, 7/4.
    A1 = ((2, 1), (3, 2), (2, 0), (2, 2))
    A2 = ((3, 1), (5, 2), (2, 0), (4, 2))
    A3 = ((4, 3), (7, 5), (2, 2), (6, 4))
    A4 = ((2, 1), (3, 2), (0, 1), (4, 1))
    A5 = ((1, 2), (3, 3), (1, 1), (1, 3))

    def test_published_forms(self):
        self.assertEqual(k.hnf2(self.A1), ((1, 0, 4, -2), (0, 1, -2, 2)))
        self.assertEqual(k.hnf2(self.A4), ((1, 0, -3, 5), (0, 1, 2, -2)))
        self.assertEqual(k.hnf2(self.A5), ((1, 0, 0, 2), (0, 3, 1, -1)))

    def test_families(self):
        self.assertEqual(k.hnf2(self.A2), k.hnf2(self.A1))
        self.assertEqual(k.hnf2(self.A3), k.hnf2(self.A1))
        self.assertNotEqual(k.hnf2(self.A4), k.hnf2(self.A1))

    def test_invariant_under_basis_change(self):
        # swap x and y, then shear: both unimodular
        swapped = tuple((y, x) for x, y in k.WILSON_TEMPLATE)
        sheared = tuple((x + 3 * y, y) for x, y in k.WILSON_TEMPLATE)
        self.assertEqual(k.hnf2(swapped), k.hnf2(k.WILSON_TEMPLATE))
        self.assertEqual(k.hnf2(sheared), k.hnf2(k.WILSON_TEMPLATE))


class TestMeasure(unittest.TestCase):
    def test_shared_key_is_infeasible(self):
        # 81/80 mapped to (0, 0): 1/1 and 81/80 share a key
        t = ((0, 1), (1, 0), (4, -2), (0, 0), (0, 0))
        m = k.measure(t, (F(1), F(81, 80)))
        self.assertFalse(m["distinct_keys"])
        self.assertFalse(m["feasible"])

    def test_falling_row_is_flagged(self):
        t = ((1, 0), (-1, 0), (0, 1), (0, 0), (0, 0))  # 3/2 left of 1/1
        m = k.measure(t, (F(1), F(3, 2)))
        self.assertEqual(m["monotone_violations"], [["1", "3/2", "row"]])

    def test_box_includes_origin(self):
        t = ((0, 1), (3, 0), (0, 0), (0, 0), (0, 0))
        m = k.measure(t, (F(3, 2),))
        self.assertEqual((m["width"], m["height"]), (4, 1))


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.points = k.eikosany_points()

    def _template(self, name):
        t = self.r[name]["template"]
        return tuple(tuple(t[str(h)]) for h in k.HARMONICS)

    def test_object_is_the_registered_one(self):
        self.assertEqual(self.r["object"]["points"],
                         [str(p) for p in self.points])
        self.assertEqual(self.r["gral_commit"], k.GRAL_COMMIT)

    def test_wilson_is_the_registered_reference(self):
        self.assertEqual(self._template("wilson"), k.WILSON_TEMPLATE)

    def test_measures_rederive(self):
        for name in ("wilson", "boxopt"):
            self.assertEqual(k.measure(self._template(name), self.points),
                             self.r[name], name)

    def test_boxopt_is_feasible(self):
        self.assertTrue(self.r["boxopt"]["feasible"])

    def test_solver_objective_matches_recomputation(self):
        self.assertAlmostEqual(self.r["solver"]["objective"],
                               self.r["boxopt"]["gral_objective"], places=4)
        self.assertLessEqual(self.r["solver"]["best_bound"],
                             self.r["solver"]["objective"] + 1e-6)

    def test_wilson_is_not_better_than_reported_optimum(self):
        # only meaningful when Erv's template meets the constraints
        if self.r["wilson"]["feasible"] and self.r["solver"]["status"] == "OPTIMAL":
            self.assertGreaterEqual(self.r["wilson"]["gral_objective"],
                                    self.r["boxopt"]["gral_objective"] - 1e-6)

    def test_prediction_verdicts(self):
        w, b, p = self.r["wilson"], self.r["boxopt"], self.r["predictions"]
        self.assertEqual(p["P-K1"], w["feasible"])
        self.assertEqual(p["P-K2"],
                         b["width_plus_height"] < w["width_plus_height"])
        self.assertEqual(p["P-K3"], b["hnf"] != w["hnf"])
        self.assertEqual(p["P-K4"], self.r["solver"]["status"] == "OPTIMAL")

    def test_grids_show_every_point_once(self):
        for name in ("wilson", "boxopt"):
            cells = " ".join(self.r[f"{name}_grid"]).split()
            shown = [c for c in cells if c != "."]
            if self.r[name]["distinct_keys"]:
                self.assertEqual(sorted(shown),
                                 sorted(str(p) for p in self.points))


class TestPosthocReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (k.POSTHOC.exists() and k.RESULTS.exists()):
            raise unittest.SkipTest("no post-hoc receipt on this ref")
        cls.r = json.loads(k.POSTHOC.read_text())
        cls.points = k.eikosany_points()
        t = cls.r["boxopt_basis"]["template"]
        cls.template = tuple(tuple(t[str(h)]) for h in k.HARMONICS)

    def test_measures_rederive(self):
        self.assertEqual(k.measure(self.template, self.points),
                         self.r["boxopt_basis"])

    def test_fifth_and_octave_form_a_basis(self):
        self.assertEqual(abs(self.r["boxopt_basis"]["det_fifth_octave"]), 1)
        self.assertTrue(self.r["boxopt_basis"]["feasible"])

    def test_family_claim(self):
        same = k.hnf2(self.template) == k.hnf2(k.WILSON_TEMPLATE)
        self.assertEqual(self.r["same_family_as_wilson"], same)

    def test_grid_fit_rederives(self):
        fits = {"wilson": k.WILSON_TEMPLATE,
                "boxopt": k.registered_boxopt_template(),
                "boxopt_basis": self.template}
        for name, t in fits.items():
            self.assertEqual(k.grid_fit(t, self.points),
                             self.r["grid_fit"][name], name)

    def test_grid_fit_is_exact_on_a_regular_grid(self):
        # 12-EDO-like points are not available as ratios, so use a pure
        # chain: 1, 3/2, 9/8 on a template with 3/2 one key right and 2/1
        # on its own axis fit with zero residual.
        t = ((0, 1), (1, 0), (0, 0), (0, 0), (0, 0))
        fit = k.grid_fit(t, (F(1), F(3, 2), F(9, 8), F(2)))
        self.assertEqual(fit["max_residual_cents"], 0.0)


if __name__ == "__main__":
    unittest.main()
