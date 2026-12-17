"""Unit tests for kbd002.py (KBD-002). Pure Python: the solver (gral +
OR-tools) is not a CI dependency, so these tests pin the parts around it
and re-derive the committed receipt.

Pins: the top-level object is the scorer-canonical eikosany moved to its
lowest tone; the subset list equals SUBSET-MEL-000's census (names and
tones); exponents multiply back for seed sets with primes up to 29; the
periodic check passes Erv's template and catches a planted conflict;
pieces and shapes on small cases; and every case in the receipt, when
re-measured from its template, gives the receipt's numbers, the
constraints it claims (basis determinant, pitch-grid tolerance) and its
subset table.

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from itertools import combinations
from math import log2, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "triads"))

import kbd001 as k1  # noqa: E402
import kbd002 as k  # noqa: E402


class TestObjects(unittest.TestCase):
    def test_top_level_is_canonical_eikosany_on_lowest_tone(self):
        from scorer import canonical_rational_scale
        for seeds in k.SEEDSETS.values():
            top = k.top_level(seeds)
            canon = canonical_rational_scale(
                prod(c) for c in combinations(seeds, 3))
            self.assertEqual(len(canon), 20)
            self.assertEqual(top["origin_tone"], canon[0])
            self.assertEqual(top["points"][:-1],
                             tuple(t / canon[0] for t in canon))
            self.assertEqual(top["points"][0], 1)
            self.assertEqual(top["points"][-1], 2)
            self.assertTrue(all(1 <= p < 2 for p in top["points"][:-1]))

    def test_arm_a_object_is_kbd001s(self):
        self.assertEqual(k.tonic_135_points(), k1.eikosany_points())

    def test_subsets_match_subsetmel000(self):
        import subsetmel000 as sm
        from scorer import canonical_rational_scale
        for seeds in k.SEEDSETS.values():
            ours = k.subsets(seeds)
            theirs = sm.enumerate_subsets(seeds)
            self.assertEqual([s["name"] for s in ours],
                             [s.name for s in theirs])
            for a, b in zip(ours, theirs):
                self.assertEqual(
                    canonical_rational_scale(prod(c) for c in a["triples"]),
                    b.tones)
        kinds = [s["kind"] for s in k.subsets(k.SEEDSETS["canonical"])]
        self.assertEqual((kinds.count("dekany_in") + kinds.count("dekany_out"),
                          kinds.count("hexany"),
                          kinds.count("tetrad_in") + kinds.count("tetrad_out")),
                         (12, 30, 30))

    def test_exponents_multiply_back(self):
        for seeds in k.SEEDSETS.values():
            pts = k.top_level(seeds)["points"]
            hs = k.harmonics_of(pts)
            self.assertEqual(hs[0], 2)
            for r in pts:
                p = F(1)
                for h, e in zip(hs, k.exponents(r, hs)):
                    p *= h ** e
                self.assertEqual(p, r)

    def test_harmonics(self):
        self.assertEqual(k.harmonic(3), F(3, 2))
        self.assertEqual(k.harmonic(13), F(13, 8))
        self.assertEqual(k.harmonic(29), F(29, 16))
        self.assertEqual(
            k.harmonics_of(k.top_level(k.SEEDSETS["marcus"])["points"]),
            (F(2), F(3, 2), F(5, 4), F(13, 8), F(19, 16), F(29, 16)))
        self.assertEqual(k.harmonics_of(k.tonic_135_points()), k1.HARMONICS)


class TestGeometry(unittest.TestCase):
    def test_measure_agrees_with_kbd001_on_wilson(self):
        pts = k.tonic_135_points()
        a = k.measure(k1.WILSON_TEMPLATE, k1.HARMONICS, pts)
        b = k1.measure(k1.WILSON_TEMPLATE, pts)
        for key in ("positions", "width", "height", "area", "hnf",
                    "det_fifth_octave", "gral_objective", "feasible"):
            self.assertEqual(a[key], b[key], key)
        self.assertEqual(a["grid_fit"], k1.grid_fit(k1.WILSON_TEMPLATE, pts))

    def test_wilson_repeats_cleanly(self):
        pts = k.tonic_135_points()
        pos = k.place(k1.WILSON_TEMPLATE, k1.HARMONICS, pts)
        self.assertEqual(k.periodic_violations(pos, (2, 5)), 0)

    def test_periodic_check_catches_a_conflict(self):
        # 3/2 at (1, 0) and the octave at (1, 0): 3/2 lands on 2/1's key
        pos = {F(1): (0, 0), F(3, 2): (1, 0)}
        self.assertGreater(k.periodic_violations(pos, (1, 0)), 0)

    def test_components_and_shape(self):
        self.assertEqual(k.components([(0, 0), (1, 1), (3, 3)]), 2)
        self.assertEqual(k.components([(0, 0), (0, 1), (1, 2)]), 1)
        self.assertEqual(k.shape([(5, 5), (6, 7)]), k.shape([(0, 0), (1, 2)]))
        self.assertNotEqual(k.shape([(0, 0), (1, 2)]), k.shape([(0, 0), (2, 1)]))


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())

    @staticmethod
    def _template(m):
        return tuple(tuple(m["template"][h]) for h in m["harmonics"])

    def _check_case(self, case, points, name):
        m = case["measure"]
        hs = tuple(F(h) for h in m["harmonics"])
        self.assertEqual(hs, k.harmonics_of(points), name)
        self.assertEqual(k.measure(self._template(m), hs, points), m, name)
        self.assertTrue(m["feasible"], name)
        if case["basis"]:
            self.assertEqual(abs(m["det_fifth_octave"]), 1, name)
        tol = case["pitch_grid_tol"]
        if tol is not None:
            g = case["solver"]["grid_steps_cents"]
            for p, (x, y) in m["positions"].items():
                # gral rounds cents to 0.01 before comparing
                err = abs(g["x"] * x + g["y"] * y - 1200 * log2(F(p)))
                self.assertLessEqual(err, tol + 0.011, f"{name} {p}")
        self.assertAlmostEqual(case["solver"]["objective"],
                               m["gral_objective"], places=4, msg=name)
        self.assertLessEqual(case["solver"]["best_bound"],
                             case["solver"]["objective"] + 1e-6, name)

    def test_arm_a(self):
        pts = k.tonic_135_points()
        self.assertEqual(self.r["arm_a"]["points"], [str(p) for p in pts])
        self.assertEqual(self.r["arm_a"]["wilson"],
                         k.measure(k1.WILSON_TEMPLATE, k1.HARMONICS, pts))
        self.assertEqual(sorted(map(int, self.r["arm_a"]["cases"])),
                         sorted(k.ARM_A_TOLERANCES))
        for tol, case in self.r["arm_a"]["cases"].items():
            self.assertTrue(case["basis"])
            self.assertEqual(case["pitch_grid_tol"], int(tol))
            if "measure" in case:
                self._check_case(case, pts, f"A{tol}")
                self.assertEqual(case["same_family_as_wilson"],
                                 k.wilson_family(case))

    def test_grid13_returns_ervs_template_turned(self):
        turned = {str(h): [y, x] for h, (x, y)
                  in zip(k1.HARMONICS, k1.WILSON_TEMPLATE)}
        a13 = self.r["arm_a"]["cases"]["13"]
        self.assertEqual(a13["measure"]["template"], turned)
        self.assertTrue(a13["same_family_as_wilson"])
        b13 = self.r["arm_b"]["canonical"]["cases"]["basis_grid13"]
        self.assertEqual(b13["measure"]["template"], turned)
        for t in ("5", "8", "20", "30"):
            self.assertFalse(
                self.r["arm_a"]["cases"][t]["same_family_as_wilson"])

    def test_every_solve_proved_optimal(self):
        cases = list(self.r["arm_a"]["cases"].values())
        for e in self.r["arm_b"].values():
            cases += list(e["cases"].values())
        self.assertEqual(len(cases), 17)
        for c in cases:
            self.assertEqual(c["solver"]["status"], "OPTIMAL")
            self.assertEqual(c["measure"]["periodic_violations"], 0)

    def test_arm_b(self):
        self.assertEqual(set(self.r["arm_b"]), set(k.SEEDSETS))
        for name, seeds in k.SEEDSETS.items():
            entry = self.r["arm_b"][name]
            top = k.top_level(seeds)
            self.assertEqual(entry["points"], [str(p) for p in top["points"]])
            self.assertEqual(entry["labels"],
                             {str(p): k.label(c)
                              for p, c in top["triple_of"].items()})
            self.assertEqual(list(entry["cases"]),
                             [c[0] for c in k.ARM_B_CONFIGS])
            for cname, basis, tol in k.ARM_B_CONFIGS:
                case = entry["cases"][cname]
                self.assertEqual((case["basis"], case["pitch_grid_tol"]),
                                 (basis, tol))
                if "measure" not in case:
                    continue
                self._check_case(case, top["points"], f"{name}/{cname}")
                self.assertEqual(
                    case["subsets"],
                    json.loads(json.dumps(k.subset_table(
                        seeds, top, case["measure"]["positions"]))),
                    f"{name}/{cname}")

    def test_every_subset_uses_the_eikosanys_keys(self):
        for name, entry in self.r["arm_b"].items():
            for cname, case in entry["cases"].items():
                if "measure" not in case:
                    continue
                by_label = {entry["labels"][p]: xy for p, xy in
                            case["measure"]["positions"].items()
                            if p in entry["labels"]}
                for row in case["subsets"]["rows"]:
                    for lab, xy in row["keys"].items():
                        self.assertEqual(xy, by_label[lab])


class TestPage(unittest.TestCase):
    def test_page_data_covers_the_receipt(self):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        import kbd002_page as page
        r = json.loads(k.RESULTS.read_text())
        d = page.page_data(r)
        self.assertEqual(set(d["seedsets"]), set(k.SEEDSETS))
        for name, ss in d["seedsets"].items():
            self.assertEqual(len(ss["tones"]), 21)
            self.assertEqual(len(ss["subsets"]), 72)
            self.assertEqual(ss["tones"][0]["cents"], 0.0)
            labels = {t["label"] for t in ss["tones"]}
            for s in ss["subsets"]:
                self.assertTrue(set(s["labels"]) <= labels)
            for cname, c in ss["cases"].items():
                m = r["arm_b"][name]["cases"][cname].get("measure")
                if m:
                    self.assertEqual(c["positions"], m["positions"])
        self.assertEqual(len(d["arm_a"]), 1 + len(k.ARM_A_TOLERANCES))

    def test_committed_page_matches_receipt(self):
        import kbd002_page as page
        if not (k.RESULTS.exists() and page.PAGE.exists()):
            raise unittest.SkipTest("no page on this ref")
        r = json.loads(k.RESULTS.read_text())
        data = json.dumps(page.page_data(r), separators=(",", ":"),
                          ensure_ascii=False).replace("</", "<\\/")
        self.assertEqual(page.PAGE.read_text(),
                         page.HTML.replace("__DATA__", data))


if __name__ == "__main__":
    unittest.main()
