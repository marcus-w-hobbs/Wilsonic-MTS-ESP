"""CATALOG-001 goldens (G-045), written before the first run: the sum/triad
bijection, the complete small lists, the packed-vector occurrence counter
against the frozen scorer, inversion, and the exact cover search."""

from __future__ import annotations

import sys
import unittest
from math import gcd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import catalog001 as cat  # noqa: E402
import scorer  # noqa: E402
from families.cps import cps_products  # noqa: E402


class TestSums(unittest.TestCase):
    def test_five_limit_sums_are_the_seventeen_listed_by_oeis(self):
        self.assertEqual(set(cat.coprime_sums((2, 3, 5), 10_000)), {
            (1, 1, 2), (1, 2, 3), (1, 3, 4), (1, 4, 5), (1, 5, 6), (1, 8, 9),
            (1, 9, 10), (1, 15, 16), (1, 24, 25), (1, 80, 81), (2, 3, 5),
            (2, 25, 27), (3, 5, 8), (3, 125, 128), (4, 5, 9), (5, 27, 32),
            (9, 16, 25)})

    def test_smooth_numbers(self):
        self.assertEqual(cat.smooth_numbers((2, 3), 20), (1, 2, 3, 4, 6, 8, 9, 12, 16, 18))


class TestBijection(unittest.TestCase):
    def test_known_triads(self):
        self.assertEqual(cat.sum_to_triad((2, 3, 5)), (4, 5, 6))
        self.assertEqual(cat.sum_to_triad((3, 5, 8)), (3, 4, 5))
        self.assertEqual(cat.sum_to_triad((1, 2, 3)), (2, 3, 4))

    def test_round_trip_and_primitive(self):
        for s in cat.coprime_sums((2, 3, 5, 7), 5000):
            if s == (1, 1, 2):
                continue
            a, b, c = cat.sum_to_triad(s)
            self.assertEqual(a + c, 2 * b)
            self.assertEqual(gcd(gcd(a, b), c), 1)
            self.assertEqual(cat.triad_to_sum((a, b, c)), s)

    def test_brute_force_agrees_below_200(self):
        smooth = set(cat.smooth_numbers((2, 3, 5, 7, 11), 200))
        brute = {(a, b, 2 * b - a) for b in smooth for a in smooth
                 if a < b and 2 * b - a in smooth and 2 * b - a <= 2 * a
                 and gcd(a, b) == 1}
        listed = {t for t in cat.catalogue(11, 20_000) if t[2] <= 200}
        self.assertEqual(listed, brute)


class TestOccurrences(unittest.TestCase):
    def setUp(self):
        self.shapes = cat.catalogue(11, 20_000)

    def test_matches_frozen_scorer(self):
        for seeds in ((1, 3, 5, 7, 9, 11), (1, 3, 5, 7, 9, 15),
                      (1, 5, 11, 49, 77, 99), (3, 7, 25, 45, 63, 81)):
            counts = cat.occurrences(cat.cps_vectors(seeds, 3), cat.offsets(self.shapes))
            self.assertEqual(sum(counts), scorer.score(cps_products(seeds, 3)).proportional)

    def test_mirror_matches_scorer_subcontrary_off_the_diagonal(self):
        seeds = (1, 3, 5, 7, 9)  # CPS(5,2) is not its own inversion
        tones = cat.cps_vectors(seeds, 2)
        res = scorer.score(cps_products(seeds, 2))
        self.assertEqual(sum(cat.occurrences(tones, cat.offsets(self.shapes))), res.proportional)
        self.assertEqual(sum(cat.occurrences(tones, cat.offsets(self.shapes, mirror=True))),
                         res.subcontrary)

    def test_collisions_are_deduplicated(self):
        self.assertEqual(len(cat.cps_vectors((1, 3, 5, 7, 9, 15), 3)), 16)


class TestCoverAndRank(unittest.TestCase):
    def test_minimum_cover_is_exact(self):
        # greedy takes 0b001111 first and then needs three; the optimum is two
        masks = (0b001111, 0b010101, 0b101010)
        self.assertEqual(len(cat.minimum_cover(masks, 0b111111)), 2)

    def test_uncoverable_raises(self):
        with self.assertRaises(ValueError):
            cat.minimum_cover((0b01,), 0b11)

    def test_spearman(self):
        self.assertAlmostEqual(cat.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(cat.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertAlmostEqual(cat.spearman([1, 1, 2, 2], [1, 1, 2, 2]), 1.0)


class TestReach(unittest.TestCase):
    def test_scope_matters_for_the_collided_set(self):
        # 490:729:968 is absent from every 20-tone set but not from this one
        shapes = cat.catalogue(11, 20_000)
        seeds = (11, 35, 63, 77, 81, 99)
        tones = cat.cps_vectors(seeds, 3)
        counts = cat.occurrences(tones, cat.offsets(shapes))
        self.assertEqual((len(tones), counts[shapes.index((490, 729, 968))]), (18, 1))

    def test_reach_and_cover_reports_missing_shapes(self):
        shapes = ((2, 3, 4), (3, 4, 5))
        row = {"seeds": (1,), "N": 1, "P": 1, "coverage": 1, "counts": (1, 0), "mask": 1}
        got = cat.reach_and_cover((row,), shapes)
        self.assertEqual((got["reached"], got["unreached_shapes"], got["minimum_cover_size"]),
                         (1, [[3, 4, 5]], 1))


class TestDomain(unittest.TestCase):
    def test_seed_pool(self):
        self.assertEqual(cat.seed_pool(), (1, 3, 5, 7, 9, 11, 15, 21, 25, 27, 33,
                                           35, 45, 49, 55, 63, 75, 77, 81, 99))

    def test_sets_are_primitive(self):
        sets = cat.seed_sets()
        self.assertNotIn((3, 9, 15, 21, 27, 33), sets)
        self.assertIn((1, 3, 5, 7, 9, 11), sets)


if __name__ == "__main__":
    unittest.main()
