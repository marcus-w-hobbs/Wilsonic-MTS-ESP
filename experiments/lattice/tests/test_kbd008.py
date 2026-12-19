"""Unit tests for kbd008.py (KBD-008). Pure Python.

Neither the solver nor the enumeration is rerun here. What is pinned:
the exact grid test under the three bound models; and the receipt (the
voiding checks C6 and C7, the solves against KBD-002's receipt, and the
winners of KBD-005, KBD-006 and KBD-007 tested again one by one).

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd006 as k6  # noqa: E402
import kbd007 as k7  # noqa: E402
import kbd008 as k  # noqa: E402


class TestGrid(unittest.TestCase):
    def test_bound_of_the_new_commit(self):
        self.assertEqual(k.cents_ub([F(1), F(3, 2), F(2)]), 121300)
        self.assertEqual(k.cents_ub([F(1), F(3, 2)], tol=5),
                         round(100 * 701.955) + 500)

    def test_old_bound_only_lets_the_octave_be_flat(self):
        def passes(pos):
            return {name: k.grid(pos, 13, *m) is not None
                    for name, m in k.models(pos).items()}
        # 19/14 is 528.7 cents and 3/2 is 702.0, so a key that is one
        # step of each has to be fitted at 1204.6 cents or more.
        # With 2/1 on that key the old bound on fitted pitches fails,
        # and the two others pass with both steps under 1200.
        pos = {F(1): (0, 0), F(19, 14): (1, 0), F(3, 2): (0, 1),
               F(2): (1, 1)}
        self.assertEqual(passes(pos),
                         {"old": False, "kbd005": True, "new": True})
        # The same pitches with 2/1 one step of x from 1/1: now a single
        # step has to be above 1200 cents, which only the new bound
        # allows.
        pos = {F(1): (0, 0), F(19, 14): (1, -1), F(3, 2): (0, 1),
               F(2): (1, 0)}
        self.assertEqual(passes(pos),
                         {"old": False, "kbd005": False, "new": True})
        # An octave that can be fitted flat passes all three.
        pos = {F(1): (0, 0), F(4, 3): (1, 0), F(3, 2): (0, 1), F(2): (1, 1)}
        self.assertEqual(passes(pos),
                         {"old": True, "kbd005": True, "new": True})

    def test_agrees_with_kbd005_on_its_own_model(self):
        seeds = (1, 3, 5, 13, 17, 19)    # not a registered seed set
        top = k2.top_level(seeds)
        harmonics = k2.harmonics_of(top["points"])
        smax, lo, hi = k.models(top["points"])["kbd005"]
        seen = 0
        for template in k5.enumerate_templates(top["points"], harmonics):
            m = k2.measure(template, harmonics, top["points"])
            if not m["feasible"]:
                continue
            self.assertEqual(
                k5.gral_grid(m["positions"]) is not None,
                k.grid(m["positions"], k.TOL, smax, lo, hi) is not None)
            seen += 1
            if seen == 40:
                break
        self.assertEqual(seen, 40)

    def test_old_model_is_never_looser(self):
        pos = {F(1): (0, 0), F(2): (2, 5), F(3, 2): (1, 3)}
        m = k.models(pos)
        old = k.grid(pos, 13, *m["old"])
        self.assertIsNotNone(old)
        for model in ("kbd005", "new"):
            self.assertIsNotNone(k.grid(pos, 13, *m[model]))


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.r2 = json.loads(k2.RESULTS.read_text())
        cls.r5 = json.loads(k5.RESULTS.read_text())
        cls.r6 = json.loads(k6.RESULTS.read_text())
        cls.r7 = json.loads(k7.RESULTS.read_text())

    def test_c6_gral_is_the_new_commit(self):
        self.assertTrue(self.r["gral_is_new_commit"])
        self.assertEqual(self.r["gral"]["commit"], k.NEW_COMMIT)
        self.assertEqual(self.r["gral"]["src_diff_sha256"], k.SRC_DIFF_SHA256)
        self.assertEqual(self.r["old_gral_commit"], self.r2["gral_commit"])

    def test_solves_are_compared_with_kbd002(self):
        s = self.r["solves"]
        self.assertEqual(len(s), 11)
        for tol in k2.ARM_A_TOLERANCES:
            old = self.r2["arm_a"]["cases"][str(tol)]["solver"]
            self.assertEqual(s[f"arm_a/{tol}"]["old_objective"],
                             old["objective"])
        for name in k.SEEDSETS:
            for cname, _, _ in k.GRID_B:
                old = self.r2["arm_b"][name]["cases"][cname]
                got = s[f"arm_b/{name}/{cname}"]
                self.assertEqual(got["old_objective"],
                                 old["solver"]["objective"])
                self.assertEqual(got["old_template"],
                                 old["measure"]["template"])
        for v in s.values():
            self.assertEqual(v["same_objective"],
                             v["objective"] == v["old_objective"])

    def test_c7_lists_reproduce_kbd005(self):
        self.assertEqual(set(self.r["lists"]), set(k.SEEDSETS))
        for name, e in self.r["lists"].items():
            self.assertTrue(e["reproduces_kbd005"])
            self.assertEqual(e["sha256"]["kbd005"],
                             self.r5["seedsets"][name]["feasible_sha256"])
            self.assertEqual(e["count"]["kbd005"],
                             self.r5["seedsets"][name]["feasible"])
            self.assertEqual(e["count"]["kbd005"] - e["count"]["old"],
                             len(e["dropped_by_old"]))
            self.assertEqual(e["new_equals_kbd005"],
                             not e["added_by_new"] and not e["dropped_by_new"])

    def test_winners_tested_again(self):
        for name, e in self.r["lists"].items():
            seeds = k.SEEDSETS[name]
            top = k2.top_level(seeds)
            harmonics = k2.harmonics_of(top["points"])
            mods = k.models(top["points"])
            want = {
                "kbd005": self.r5["seedsets"][name]["top"][0]["template"],
                "kbd006": self.r6["seedsets"][name]["winner"]["template"],
                "kbd007": self.r7["seedsets"][name]["winner"]["template"],
            }
            for label, template in want.items():
                w = e["winners"][label]
                self.assertEqual(w["template"], template)
                m = k2.measure([tuple(t) for t in template], harmonics,
                               top["points"])
                self.assertEqual(
                    k.grid(m["positions"], k.TOL, *mods["new"]) is not None,
                    w["in_new_list"])
                self.assertEqual(
                    k.grid(m["positions"], k.TOL, *mods["old"]) is not None,
                    w["in_old_list"])


    def test_reported_results(self):
        # The numbers quoted in LOG.md, FINDINGS.md and G-050.
        s = self.r["solves"]
        changed = [key for key, v in s.items() if not v["same_objective"]]
        self.assertEqual(changed, ["arm_a/13"])
        self.assertTrue(all(v["status"] == "OPTIMAL" for v in s.values()))
        self.assertTrue(all(v["same_keys"] for key, v in s.items()
                            if key != "arm_a/13"))
        a = s["arm_a/13"]
        self.assertEqual((a["objective"], a["old_objective"]),
                         (11.133594, 12.131768))
        self.assertFalse(a["ervs_family"])
        self.assertTrue(
            self.r2["arm_a"]["cases"]["13"]["same_family_as_wilson"])
        # The new keyboard needs 2/1 fitted sharp, which the old bound
        # did not allow.
        pts = k2.tonic_135_points()
        hs = k2.harmonics_of(pts)
        m = k2.measure([tuple(a["template"][str(h)]) for h in hs], hs, pts)
        self.assertEqual((m["width"], m["height"]), (7, 6))
        mods = k.models(pts)
        self.assertIsNone(k.grid(m["positions"], k.TOL, *mods["old"]))
        self.assertIsNotNone(k.grid(m["positions"], k.TOL, *mods["new"]))
        want = {"canonical": (5830, 6792), "flagship": (15912, 20724),
                "marcus": (2498, 2878)}
        for name, (old, new) in want.items():
            e = self.r["lists"][name]
            self.assertEqual((e["count"]["old"], e["count"]["new"]),
                             (old, new))
            self.assertTrue(e["new_equals_kbd005"])
            for w in e["winners"].values():
                self.assertTrue(w["in_old_list"] and w["stands"])
            # Nothing the old bound dropped beats a winner.
            d = [x for x in e["dropped_by_old"] if "objective" in x]
            self.assertGreater(min(x["objective"] for x in d),
                               e["winners"]["kbd005"]["score"])
            self.assertGreater(min(x["excess_square"] for x in d),
                               e["winners"]["kbd006"]["score"])
            self.assertGreater(min(x["excess_lumatone"] for x in d),
                               e["winners"]["kbd007"]["score"])

if __name__ == "__main__":
    unittest.main()
