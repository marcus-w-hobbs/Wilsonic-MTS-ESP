"""Unit tests for kbd009.py and kbd009_posthoc.py (KBD-009). Pure Python.

The enumeration is not rerun here. What is pinned: the scale builders,
the two surface measures, the fast mapper's grid, and the receipts (the
voiding check C8, the numbers the write-up reports, and the post hoc
measurements).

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
import kbd008 as k8  # noqa: E402
import kbd009 as k  # noqa: E402
import kbd009_page as page  # noqa: E402
import kbd009_posthoc as ph  # noqa: E402

ORDER = ["hexany_1_3_5_7", "dekany_1_3_5_7_9", "eikosany_canonical",
         "eikosany_flagship", "eikosany_marcus", "euler_genus_1_3_5_7_9_11",
         "diamond_1_3_5_7", "diamond_1_3_5_7_9_11", "partch_43",
         "tritriadic_4_5_6"]


class TestScales(unittest.TestCase):
    def test_ten_scales_in_the_registered_order(self):
        self.assertEqual(list(k.SCALES), ORDER)

    def test_tone_counts(self):
        counts = [len(k.scale_points(k.SCALES[n][2])["points"]) - 1
                  for n in ORDER]
        self.assertEqual(counts, [6, 10, 20, 20, 20, 32, 13, 29, 43, 7])

    def test_partch_has_43_tones_and_is_its_own_inversion(self):
        tones = [F(s) for s in k.PARTCH_43]
        self.assertEqual(len(set(tones)), 43)
        self.assertEqual(tones, sorted(tones))
        self.assertEqual({k.reduce_octave(1 / t) for t in tones}, set(tones))
        for r in ("81/80", "11/8", "16/11", "160/81"):
            self.assertIn(F(r), tones)

    def test_diamond_holds_partchs_11_limit_diamond(self):
        d = {k.reduce_octave(t) for t in k.diamond((1, 3, 5, 7, 9, 11))}
        self.assertEqual(len(d), 29)
        self.assertLess(d, {F(s) for s in k.PARTCH_43})

    def test_tritriadic_is_the_just_major_scale(self):
        got = sorted({k.reduce_octave(t)
                      for t in k.tritriadic(F(5, 4), F(3, 2))})
        self.assertEqual(got, [F(1), F(9, 8), F(5, 4), F(4, 3), F(3, 2),
                               F(5, 3), F(15, 8)])

    def test_scale_points_start_on_the_lowest_tone(self):
        sp = k.scale_points(k.cps((1, 3, 5, 7), 2))
        self.assertEqual(sp["points"][0], 1)
        self.assertEqual(sp["points"][-1], 2)
        self.assertEqual(sp["low"], F(35, 32))
        self.assertEqual(sp["ratio"]["1"], "35/32")
        self.assertEqual(sp["ratio"]["2"], "2/1")

    def test_euler_genus_contains_the_eikosany(self):
        g = {k.reduce_octave(t) for t in k.euler_genus((1, 3, 5, 7, 9, 11))}
        e = {k.reduce_octave(t) for t in k.cps((1, 3, 5, 7, 9, 11), 3)}
        self.assertEqual(len(g), 32)
        self.assertLess(e, g)


class TestMeasures(unittest.TestCase):
    def test_hexagon_neighbours_are_at_distance_one(self):
        for d in k.HEX:
            self.assertEqual(k.hex_distance((0, 0), d), 1)
        self.assertEqual(k.hex_distance((0, 0), (1, 1)), 2)
        self.assertEqual(k.hex_distance((0, 0), (-1, -1)), 2)
        self.assertEqual(k.hex_distance((2, 3), (5, -1)), 4)
        self.assertEqual(k.hex_distance((5, -1), (2, 3)), 4)

    def test_hexagon_neighbours_match_the_plugin_layout(self):
        # TuningImp::transformGral2Hex: column x + y, and the row moves
        # half a hexagon down for x and half up for y. Two hexagons
        # touch when their centres are one hexagon apart.
        def centre(x, y):
            return ((x + y) * 1.5, (x - y) * 3 ** 0.5 / 2)
        near = set()
        for x in range(-2, 3):
            for y in range(-2, 3):
                cx, cy = centre(x, y)
                if abs((cx * cx + cy * cy) ** 0.5 - 3 ** 0.5) < 1e-9:
                    near.add((x, y))
        self.assertEqual(near, set(k.HEX))

    def test_hex_measure(self):
        self.assertEqual(k.hex_measure([(0, 0)]), (0, 0))
        self.assertEqual(k.hex_measure([(0, 0), (1, 0), (1, -1)]), (1, 3))
        self.assertEqual(k.hex_measure([(0, 0), (1, 1)]), (2, 2))

    def test_fits(self):
        self.assertTrue(k.fits(16, 8))
        self.assertFalse(k.fits(17, 8))
        self.assertFalse(k.fits(8, 9))
        self.assertFalse(k.fits(8, 16))

    def test_octaves_on_surface(self):
        # three keys in a row, octave three keys to the right
        pos = {"1": [0, 0], "5/4": [1, 0], "3/2": [2, 0], "2": [3, 0]}
        self.assertEqual(k.octaves_on_surface(pos, (3, 0)), 5)
        self.assertEqual(k.octaves_on_surface(pos, (3, 0), (5, 1)), 1)
        self.assertEqual(k.octaves_on_surface(pos, (0, 1)), 8)
        self.assertEqual(k.octaves_on_surface(pos, (3, 0), (2, 8)), 0)

    def test_same_keyboard_allows_an_exchange_of_axes_only(self):
        a = {"template": [[3, 2], [2, 1]]}
        self.assertTrue(k.same_keyboard(a, {"template": [[2, 3], [1, 2]]}))
        self.assertFalse(k.same_keyboard(a, {"template": [[-3, 5], [-2, 3]]}))


class TestFastMapper(unittest.TestCase):
    def test_grid_puts_the_octave_and_fifth_on_their_keys(self):
        gx, gy = k.grid_from_basis((2, 5), (1, 3))
        self.assertAlmostEqual(2 * gx + 5 * gy, 1200)
        self.assertAlmostEqual(gx + 3 * gy, 1200 * log2(1.5))
        self.assertIsNone(k.grid_from_basis((2, 4), (1, 3)))
        # a basis whose grid would need a negative step
        self.assertIsNone(k.grid_from_basis((1, 0), (0, -1)))

    def test_place_harmonic(self):
        g = k.grid_from_basis((2, 5), (1, 3))
        cents = 1200 * log2(5 / 4)
        for rule in ("pitch", "key"):
            x, y = k.place_harmonic(cents, g, rule)
            self.assertLessEqual(abs(g[0] * x + g[1] * y - cents), k.TOL)
        self.assertIn(k.place_harmonic(cents, g, "pitch"),
                      k.keys_near(cents, g, k.FLOAT_WINDOW))

    def test_every_fast_template_has_a_basis(self):
        sp = k.scale_points(k.SCALES["tritriadic_4_5_6"][2])
        h = k2.harmonics_of(sp["points"])
        io, i5 = h.index(k2.OCTAVE), h.index(k2.FIFTH)
        n = 0
        for t in k.fast_templates(sp["points"], h, "key"):
            n += 1
            self.assertEqual(abs(t[io][0] * t[i5][1] - t[io][1] * t[i5][0]), 1)
        self.assertEqual(n, 90)


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(k.RESULTS.read_text())
        cls.s = cls.r["scales"]
        cls.k5 = json.loads((HERE / "results" / "kbd005.json").read_text())

    def col(self, f):
        return [f(self.s[n]) for n in ORDER]

    def test_header(self):
        self.assertEqual(self.r["experiment"], "KBD-009")
        self.assertIsNone(self.r["scorer"])
        self.assertTrue(self.r["gral_commit"].startswith("5b77ee5"))
        self.assertEqual(self.r["surface"], [16, 8])
        self.assertEqual(list(self.s), ORDER)

    def test_c8_eikosany_lists_are_those_of_kbd005(self):
        for short in ("canonical", "flagship", "marcus"):
            self.assertEqual(self.s["eikosany_" + short]["exact_sha256"],
                             self.k5["seedsets"][short]["feasible_sha256"])

    def test_list_sizes(self):
        self.assertEqual(self.col(lambda e: e["surfaces"]["feasible"]),
                         [14662, 6364, 6792, 20724, 2878, 2100, 3700, 2994,
                          1194, 1626])
        self.assertEqual(self.col(lambda e: e["surfaces"]["fit_16x8"]),
                         [1588, 449, 87, 184, 27, 14, 325, 40, 9, 325])

    def test_best_rectangular_keyboards(self):
        self.assertEqual(
            self.col(lambda e: (e["surfaces"]["best_rect"]["width"],
                                e["surfaces"]["best_rect"]["height"])),
            [(5, 4), (5, 4), (7, 6), (8, 6), (8, 6), (8, 8), (6, 5),
             (12, 8), (12, 8), (4, 3)])
        self.assertEqual(
            self.col(lambda e: e["surfaces"]["best_rect"]["octaves_on_16x8"]),
            [3, 3, 2, 1, 1, 1, 2, 1, 1, 4])

    def test_euler_genus_best_rectangular_keyboard_is_ervs_template(self):
        import kbd001 as k1
        wilson = [list(t) for t in k1.WILSON_TEMPLATE]
        e = self.s["euler_genus_1_3_5_7_9_11"]
        self.assertEqual(e["harmonics"], ["2", "3/2", "5/4", "7/4", "11/8"])
        self.assertEqual(e["surfaces"]["best_rect"]["template"], wilson)

    def test_best_keyboards_obey_the_rule(self):
        for n in ORDER:
            for key in ("best_rect", "best_hex"):
                b = self.s[n]["surfaces"][key]
                # max_residual_cents is a least-squares fit and may pass
                # 13; the rule is the exact grid test of gral 5b77ee5
                pos = {F(p): tuple(xy) for p, xy in b["positions"].items()}
                model = k8.models(sorted(pos))["new"]
                self.assertIsNotNone(k8.grid(pos, k.TOL, *model))
                o, f = b["template"][0], b["template"][1]
                self.assertEqual(abs(o[0] * f[1] - o[1] * f[0]), 1)
                self.assertEqual(
                    list(k.hex_measure(b["positions"].values())),
                    [b["hex_diameter"], b["hex_sum"]])
                keys = [tuple(v) for v in b["positions"].values()]
                self.assertEqual(len(set(keys)), len(keys))

    def test_d4_columns(self):
        self.assertEqual(self.col(lambda e: e["surfaces"]["same_keyboard"]),
                         [False] * 10)
        self.assertEqual(
            self.col(lambda e: e["surfaces"]["rect_has_best_hex_diameter"]),
            [True, True, True, False, True, True, False, True, True, False])
        self.assertEqual(
            self.col(lambda e: e["surfaces"]["rect_has_best_hex_measure"]),
            [True, True, True, False, True, True, False, False, False, False])
        self.assertEqual(
            self.col(lambda e: e["surfaces"]["rect_rank_on_hex"]),
            [1, 1, 1, 37, 1, 1, 9, 5, 9, 5])
        self.assertEqual(
            self.col(lambda e: e["surfaces"]["hex_fits_16x8"]),
            [True, True, True, True, False, False, True, False, False, True])

    def test_fast_rules(self):
        for rule, want in (("pitch", [False] * 10), ("key", [False] * 10),
                           ("float", [False] * 7 + [True, True, True])):
            got = self.col(lambda e: bool(e["fast"][rule]["rect_matches_exact"]))
            self.assertEqual(got, want, rule)
        self.assertEqual(
            self.col(lambda e: e["fast"]["float"]["feasible"]),
            [782, 722, 3460, 11414, 0, 2788, 722, 2704, 2654, 268])
        # no fast keyboard beats the list on either surface
        for n in ORDER:
            for f in self.s[n]["fast"].values():
                self.assertGreaterEqual(f.get("rect_objective_over_exact", 1), 1)
                self.assertGreaterEqual(f.get("hex_diameter_over_exact", 0), 0)

    def test_times(self):
        t = self.col(lambda e: e["exact_seconds"])
        self.assertLess(max(t), 60)
        for n, sec in zip(ORDER, t):
            if self.s[n]["tones"] <= 13:
                self.assertLess(sec, 10)


class TestPostHoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = json.loads(ph.RESULTS.read_text())["scales"]
        cls.s = json.loads(k.RESULTS.read_text())["scales"]

    def test_twelve_symmetries_keep_hexagon_distance(self):
        syms = ph.hex_symmetries()
        self.assertEqual(len(syms), 12)
        a, b = (2, 3), (5, -1)
        for m in syms:
            ia, ib = ph.image([a], m)[0], ph.image([b], m)[0]
            self.assertEqual(k.hex_distance(ia, ib), k.hex_distance(a, b))

    def test_symmetry_between(self):
        self.assertEqual(ph.symmetry_between([[3, 2], [2, 1]],
                                             [[-3, 5], [-2, 3]]),
                         [-1, 0, 1, 1])
        self.assertIsNone(ph.symmetry_between([[3, 2]], [[4, 4]]))

    def test_five_scales_have_one_keyboard_for_both_surfaces(self):
        same = [self.p[n]["symmetry_rect_to_hex"] is not None for n in ORDER]
        self.assertEqual(same, [True, True, True, False, True, True, False,
                                False, False, False])
        # and it agrees with the registered measure
        self.assertEqual(same, [
            self.s[n]["surfaces"]["rect_has_best_hex_measure"] for n in ORDER])

    def test_one_template_costs(self):
        over = [self.p[n]["one_template"]["objective_over_best_rect"]
                for n in ORDER]
        self.assertEqual(over, [1.0, 1.0, 1.0, 1.0839, 1.0, 1.0, 1.0005,
                                1.056, 1.0544, 1.0001])
        for n in ORDER:
            o = self.p[n]["one_template"]
            self.assertEqual(o["octaves_on_16x8"],
                             o["best_rect_octaves_on_16x8"])
            b = self.s[n]["surfaces"]["best_hex"]
            self.assertEqual([o["hex_diameter"], o["hex_sum"]],
                             [b["hex_diameter"], b["hex_sum"]])

    def test_fast_keyboards_outside_the_list_break_the_cap(self):
        for n in ORDER:
            for rule, o in self.p[n]["outside_list"].items():
                self.assertEqual(o["of_those_inside_cap"], 0, (n, rule))
                self.assertEqual(
                    o["outside"], self.s[n]["fast"][rule]["outside_exact_list"])


class TestPage(unittest.TestCase):
    def test_placement_agrees_with_the_receipt(self):
        s = json.loads(k.RESULTS.read_text())["scales"]
        for n in ("hexany_1_3_5_7", "eikosany_flagship", "tritriadic_4_5_6"):
            b = s[n]["surfaces"]["best_rect"]
            pl = page.placement(b["positions"], b["octave"])
            self.assertEqual(pl["complete"], b["octaves_on_16x8"])

    def test_page_holds_every_scale(self):
        d = page.load_data()
        self.assertEqual(list(d["scales"]), ORDER)
        self.assertIn("__DATA__", page.HTML)
        self.assertNotIn("__DATA__", page.build())


if __name__ == "__main__":
    unittest.main()
