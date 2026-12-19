"""Unit tests for kbd005.py (KBD-005). Pure Python.

The enumeration itself takes minutes per seed set, so it is not rerun
here. What is pinned instead: the enumerator against a brute-force list
on a five-note scale; the exact grid test against templates whose
feasibility CP-SAT decided in KBD-002; the polygon clipping; and the
receipt (the voiding checks C1 and C2, every listed template re-assessed
from scratch, and the ordering of the list).

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from itertools import product
from math import log2
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import kbd001 as k1  # noqa: E402
import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k  # noqa: E402


def norm(x):
    return json.loads(json.dumps(x))


class TestPolygon(unittest.TestCase):
    SQ = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]

    def test_clip(self):
        half = k.clip(self.SQ, 1, 0, 4)
        self.assertEqual(sorted(half), [(0.0, 0.0), (0.0, 10.0),
                                        (4.0, 0.0), (4.0, 10.0)])
        self.assertEqual(k.clip(self.SQ, 1, 0, -1), [])
        self.assertEqual(len(k.clip(self.SQ, 1, 1, 100)), 4)

    def test_strip_and_reaches(self):
        s = k.clip_strip(self.SQ, (1, 1), 10, 1)
        self.assertTrue(all(9 - 1e-6 <= x + y <= 11 + 1e-6 for x, y in s))
        self.assertTrue(k.reaches(self.SQ, (1, 1), 19, 1))
        self.assertFalse(k.reaches(self.SQ, (1, 1), 22, 1))
        self.assertFalse(k.reaches(self.SQ, (1, -1), -12, 1))

    def test_integer_division_helpers(self):
        from math import ceil, floor
        for a in range(-7, 8):
            for b in (-3, -2, -1, 1, 2, 3):
                self.assertEqual(k.ceil_div(a, b), ceil(F(a, b)))
                self.assertEqual(k.floor_div(a, b), floor(F(a, b)))


class TestGralGrid(unittest.TestCase):
    def check(self, positions, g, tol):
        for p, (x, y) in positions.items():
            c = round(k.R * 1200 * log2(F(p)))
            self.assertLessEqual(abs(g[0] * x + g[1] * y - c), k.R * tol, p)
        self.assertTrue(0 <= g[0] <= 120000 and 0 <= g[1] <= 120000)

    def test_agrees_with_cp_sat_on_kbd002(self):
        r2 = json.loads(k.KBD002.read_text())
        a = r2["arm_a"]["cases"]
        for tol, case in a.items():
            pos = case["measure"]["positions"]
            g = k.gral_grid(pos, int(tol))
            self.assertIsNotNone(g, tol)
            self.check(pos, g, int(tol))
        # Erv's turned template is the proved optimum at 13 cents and is
        # dearer than the 5 and 8 cent optima only because it is
        # infeasible there; the 6 x 6 keyboard is cheaper than Erv's and
        # so must be infeasible at 13.
        erv = a["13"]["measure"]["positions"]
        self.assertIsNone(k.gral_grid(erv, 8))
        self.assertIsNone(k.gral_grid(erv, 5))
        self.assertIsNone(k.gral_grid(a["20"]["measure"]["positions"], 13))
        for name in k.SEEDSETS:
            for cname in ("basis_grid13", "basis_grid30"):
                case = r2["arm_b"][name]["cases"][cname]
                g = k.gral_grid(case["measure"]["positions"],
                                case["pitch_grid_tol"])
                self.assertIsNotNone(g, (name, cname))
                self.check(case["measure"]["positions"], g,
                           case["pitch_grid_tol"])

    def test_small_cases(self):
        self.assertEqual(k.gral_grid({"1": [0, 0], "2": [1, 0]}), (118700, 0))
        self.assertIsNone(k.gral_grid({"1": [0, 0], "2": [0, 0]}))
        self.assertIsNone(k.gral_grid({"1": [0, 0], "3/2": [1, 0],
                                       "2": [1, 0]}))


class TestEnumerator(unittest.TestCase):
    POINTS = (F(1), F(5, 4), F(3, 2), F(15, 8), F(2))
    HARM = (F(2), F(3, 2), F(5, 4))

    def brute(self, cap, tol):
        out = set()
        rng = range(-cap, cap + 1)
        cells = list(product(rng, rng))
        for o in cells:
            for f in cells:
                if abs(f[0] * o[1] - f[1] * o[0]) != 1:
                    continue
                for v in cells:
                    t = (o, f, v)
                    pos = k2.place(t, self.HARM, self.POINTS)
                    if any(abs(c) > cap for xy in pos.values() for c in xy):
                        continue
                    if k.gral_grid({str(p): list(xy)
                                    for p, xy in pos.items()}, tol) is None:
                        continue
                    out.add(t)
        return out

    def enumerated(self, cap, tol):
        out = set()
        for t in k.enumerate_templates(self.POINTS, self.HARM, cap, tol):
            pos = k2.place(t, self.HARM, self.POINTS)
            if k.gral_grid({str(p): list(xy) for p, xy in pos.items()},
                           tol) is not None:
                out.add(tuple(t))
        return out

    def test_matches_brute_force(self):
        for cap, tol in ((2, 40), (3, 25)):
            b = self.brute(cap, tol)
            self.assertGreater(len(b), 0, (cap, tol))
            self.assertEqual(self.enumerated(cap, tol), b, (cap, tol))

    def test_tied_harmonics(self):
        top = k2.top_level(k.SEEDSETS["marcus"])
        hs = k2.harmonics_of(top["points"])
        self.assertEqual({hs[j]: hs[i]
                          for j, i in k.tied(top["points"], hs).items()},
                         {F(29, 16): F(13, 8)})
        for name in ("canonical", "flagship"):
            top = k2.top_level(k.SEEDSETS[name])
            self.assertEqual(k.tied(top["points"],
                                    k2.harmonics_of(top["points"])), {})

    def test_two_octave_violations(self):
        ok = {"1": [0, 0], "3/2": [1, 0], "2": [2, 0]}
        self.assertEqual(k.two_octave_violations(ok, (2, 0)), 0)
        # 3/2 on the octave's own key
        bad = {"1": [0, 0], "3/2": [1, 1], "2": [1, 1]}
        self.assertGreater(k.two_octave_violations(bad, (1, 1)), 0)


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.r2 = json.loads(k.KBD002.read_text())

    def test_voiding_checks(self):
        self.assertEqual(set(self.r["seedsets"]), set(k.SEEDSETS))
        for name, e in self.r["seedsets"].items():
            case = self.r2["arm_b"][name]["cases"]["basis_grid13"]
            # C1: the list's smallest gral objective is CP-SAT's optimum
            self.assertAlmostEqual(
                e["smallest_gral_objective"]["gral_objective"],
                case["solver"]["objective"], places=6, msg=name)
            self.assertTrue(e["against_kbd002"]["gral_optimum_reproduced"])
            # C2: KBD-002's keyboard is in the list, at its stated rank
            obj = e["against_kbd002"]["kbd002_objective"]
            self.assertIn(obj, e["objectives"], name)
            self.assertEqual(
                e["against_kbd002"]["rank_of_kbd002"],
                1 + sum(o < obj - 1e-9 for o in e["objectives"]))

    def test_list_is_ordered_and_counted(self):
        for name, e in self.r["seedsets"].items():
            self.assertEqual(e["objectives"], sorted(e["objectives"]))
            self.assertEqual(len(e["objectives"]), e["two_octave_valid"])
            self.assertLessEqual(e["clean_at_three_octaves"],
                                 e["two_octave_valid"])
            self.assertLessEqual(e["two_octave_valid"], e["feasible"])
            self.assertLessEqual(e["feasible"],
                                 e["passed_real_conditions"])
            self.assertEqual([t["objective"] for t in e["top"]],
                             e["objectives"][:len(e["top"])])
            self.assertEqual(e["best"]["objective"], e["objectives"][0])

    def test_reported_results(self):
        e = self.r["seedsets"]
        self.assertEqual({n: (v["feasible"], v["two_octave_valid"],
                              v["clean_at_three_octaves"],
                              v["against_kbd002"]["rank_of_kbd002"])
                          for n, v in e.items()},
                         {"canonical": (6792, 6792, 6792, 1),
                          "flagship": (20724, 20724, 20724, 9),
                          "marcus": (2878, 2878, 2878, 2)})
        self.assertTrue(e["canonical"]["best"]["ervs_family"])
        self.assertEqual(
            e["canonical"]["best"]["template"],
            [[y, x] for x, y in k1.WILSON_TEMPLATE])
        self.assertEqual(
            {n: (v["best"]["summary"]["hexany"]["one_piece"],
                 v["best"]["summary"]["hexany"]["mean_box_keys"])
             for n, v in e.items()},
            {"canonical": (4, 19.47), "flagship": (8, 14.73),
             "marcus": (4, 23.6)})

    def test_listed_templates_reassess(self):
        for name, e in self.r["seedsets"].items():
            seeds = k.SEEDSETS[name]
            top = k2.top_level(seeds)
            hs = k2.harmonics_of(top["points"])
            self.assertEqual(e["harmonics"], [str(h) for h in hs])
            rows = e["top"] + [e["smallest_gral_objective"]]
            for row in rows:
                t = [tuple(v) for v in row["template"]]
                got = norm(k.assess(seeds, top, hs, t))
                got.pop("summary", None)
                want = {key: v for key, v in row.items()
                        if key not in ("summary", "ervs_family")}
                want.pop("grid_steps_cents")
                got.pop("grid_steps_cents")
                self.assertEqual(got, want, (name, row["template"]))
                m = k2.measure(t, hs, top["points"])
                self.assertEqual(abs(m["det_fifth_octave"]), 1)
                self.assertTrue(all(abs(c) <= k.CAP for xy in
                                    m["positions"].values() for c in xy))
                g = [round(k.R * v) for v in row["grid_steps_cents"]]
                for p, (x, y) in m["positions"].items():
                    c = round(k.R * 1200 * log2(F(p)))
                    self.assertLessEqual(abs(g[0] * x + g[1] * y - c),
                                         k.R * k.TOL)

    def test_best_case_rederives(self):
        for name, e in self.r["seedsets"].items():
            self.assertEqual(e["best_case"],
                             norm(k.best_case(k.SEEDSETS[name], e["best"])))
            self.assertEqual(e["best_case"]["windows"]["summary"],
                             e["best"]["summary"])
            if name == "canonical":
                wil = [list(h) for h in k1.hnf2(k1.WILSON_TEMPLATE)]
                self.assertEqual(e["best"]["ervs_family"],
                                 e["best"]["hnf"] == wil)

    def test_kbd002_scored_as_kbd004_did(self):
        r4 = json.loads(k4.RESULTS.read_text())
        for name, e in self.r["seedsets"].items():
            w = r4["arm_a"][name]["basis_grid13"]
            self.assertEqual(e["against_kbd002"]["kbd002_summary"],
                             w["summary"])


if __name__ == "__main__":
    unittest.main()
