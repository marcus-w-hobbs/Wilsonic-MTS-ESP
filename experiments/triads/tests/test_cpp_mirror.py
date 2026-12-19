"""Pin the float32 mirror's behavior (hermetic — no compiler needed).

The mirror's fidelity to the real C++ is established by crossval001.py,
which compiles and runs the plugin's actual Microtone.cpp/Fraction.cpp and
asserts bit-level agreement (27/27 cases, 2026-07-20, results/
crossval001.json), and by crossval003.py, which runs the plugin's actual
analyzer through tests/research_cli and compares P, S and G counts
(2026-10-17, results/crossval003.json; rerun 2026-12-18 against the
analyzer with PR #61's cents tolerance and PR #150's wrapped triads).
These unit tests freeze the mirror itself so any drift is caught without
needing g++.

The default analyzer counts pinned here are the CURRENT plugin's: cents
tolerance (PR #61) and wrapped triads kept (PR #150, issue #117). The
historical behaviour (linear 0.0005 tolerance, wrap-drop) is pinned in
TestHistoricalAnalyzer because older receipts were made with it.
"""

from __future__ import annotations

import math
import struct
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cpp_mirror as cm  # noqa: E402


def bits(x: float) -> str:
    return format(struct.unpack("<I", struct.pack("<f", x))[0], "08x")


class TestFloatOctaveReduce(unittest.TestCase):
    def test_half_open_conventions(self):
        self.assertEqual(cm.microtone_octave_reduce_float(2.0), 1.0)
        self.assertEqual(cm.microtone_octave_reduce_float(1.0), 1.0)
        self.assertEqual(cm.microtone_octave_reduce_float(3.0), 1.5)
        self.assertEqual(bits(cm.microtone_octave_reduce_float(cm.f32(0.3))),
                         "3f99999a")  # cpp_receipts golden

    def test_boundary_neighbors(self):
        jb2 = cm.f32(2.0 - 2.0 ** -23)
        ja2 = cm.f32(2.0 + 2.0 ** -22)
        self.assertEqual(bits(cm.microtone_octave_reduce_float(jb2)), "3fffffff")
        self.assertEqual(bits(cm.microtone_octave_reduce_float(ja2)), "3f800001")


class TestRationalOctaveReduce(unittest.TestCase):
    def test_basic_conventions(self):
        self.assertEqual(cm.microtone_octave_reduce_rational(F(35, 16)), F(35, 32))
        self.assertEqual(cm.microtone_octave_reduce_rational(F(1, 3)), F(4, 3))
        self.assertEqual(cm.microtone_octave_reduce_rational(F(2)), F(1))

    def test_boundary_anomaly_reduces_below_one(self):
        # Receipt: cpp_receipts case r_boundary_2e25 (real plugin code).
        # floatValue of (2^25-1)/2^24 rounds to exactly 2.0f, so the loop
        # divides once too many and the exact rational leaves [1, 2).
        reduced = cm.microtone_octave_reduce_rational(F(2 ** 25 - 1, 2 ** 24))
        self.assertEqual(reduced, F(33554431, 33554432))
        self.assertLess(reduced, 1)  # invariant violation, faithfully mirrored

    def test_boundary_neighbor_stays_inside(self):
        reduced = cm.microtone_octave_reduce_rational(F(2 ** 24 - 1, 2 ** 23))
        self.assertEqual(reduced, F(2 ** 24 - 1, 2 ** 23))


class TestCpsProducts(unittest.TestCase):
    def test_hexany_1357_matches_exact_rationals(self):
        # Integer-seed products are exactly representable in float32, so
        # the plugin's float hexany equals the exact rational hexany.
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 7.0])
        exact = sorted(
            float(x) for x in
            (F(35, 32), F(5, 4), F(21, 16), F(3, 2), F(7, 4), F(15, 8)))
        self.assertEqual(list(freqs), exact)

    def test_duplicates_kept(self):
        # Seeds 1,3,5,15: products 15 and 15 collide; the plugin keeps both.
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 15.0])
        self.assertEqual(len(freqs), 6)
        self.assertEqual(len(set(freqs)), 5)


class TestAnalyzerMirror(unittest.TestCase):
    """Analyzer-mirror fidelity is established by EXECUTION: the real
    compiled analyzer (tests/test_tuning at the repo root, and
    tests/research_cli through crossval002/003) reports exactly these
    counts. Since PR #150 (issue #117) the plugin keeps the triads its
    search loop finds past the octave, so the default counts here are the
    loop-level counts that the 2026-07-20 mirror already predicted with
    npo_map_filter=False."""

    def test_hexany_1357_plugin_counts(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 7.0])
        counts = cm.analyze_proportional_triads(freqs)
        self.assertEqual((counts.proportional, counts.subcontrary), (2, 2))

    def test_hexany_1357_without_interval_filter(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 7.0])
        counts = cm.analyze_proportional_triads(freqs, interval_filter=False)
        self.assertEqual((counts.proportional, counts.subcontrary), (4, 2))

    def test_hexany_1359_plugin_counts(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 9.0])
        counts = cm.analyze_proportional_triads(freqs)
        self.assertEqual((counts.proportional, counts.subcontrary), (2, 2))

    def test_segment_plugin_counts(self):
        seg = sorted(cm.f32(h / 8.0) for h in range(8, 16))  # canonical, no dup 2
        counts = cm.analyze_proportional_triads(seg)
        self.assertEqual(counts.as_tuple(), (8, 1, 0))

    def test_just_major_scale_counts_the_wrapped_triad(self):
        # Issue #117's example: 3/2, 15/8, 9/4 is (4, 6, 8) unwrapped. PR #150
        # reports (3, 2, 0) from the real analyzer, where main reported (2, 2, 0).
        major = sorted(cm.f32(float(x)) for x in (
            F(1), F(9, 8), F(5, 4), F(4, 3), F(3, 2), F(5, 3), F(15, 8)))
        self.assertEqual(cm.analyze_proportional_triads(major).as_tuple(),
                         (3, 2, 0))

    def test_fewer_than_three_tones(self):
        counts = cm.analyze_proportional_triads([1.0, 1.5])
        self.assertEqual(counts.as_tuple(), (0, 0, 0))


class TestCentsTolerance(unittest.TestCase):
    """PR #61 replaced |mean - degree| < 0.0005 (linear frequency) with
    fabsf(1200.f * log2f(mean / degree)) < 0.865f (TuningImp.cpp)."""

    def test_tolerance_constant_is_float32(self):
        self.assertEqual(cm.TOLERANCE_CENTS, cm.f32(0.865))

    def test_register_independent(self):
        # 0.86 cents passes and 0.87 cents fails at the bottom and at the
        # top of the octave alike.
        for degree in (cm.f32(1.0), cm.f32(1.5), cm.f32(1.99)):
            inside = cm.f32(degree * 2.0 ** (0.86 / 1200.0))
            outside = cm.f32(degree * 2.0 ** (0.87 / 1200.0))
            self.assertTrue(cm.within_tolerance_cents(inside, degree))
            self.assertTrue(cm.within_tolerance_cents(degree, inside))
            self.assertFalse(cm.within_tolerance_cents(outside, degree))

    def test_linear_tolerance_was_register_dependent(self):
        # 0.6 cents at 1.99 is about 0.00069 in frequency: the old linear
        # test rejected it, the cents test accepts it.
        degree = cm.f32(1.99)
        mean = cm.f32(degree * 2.0 ** (0.6 / 1200.0))
        self.assertTrue(cm.within_tolerance_cents(mean, degree))
        self.assertFalse(abs(cm.f32(mean - degree)) < cm.LEGACY_LINEAR_TOLERANCE)

    def test_log2f_within_one_ulp_of_rounded_log2(self):
        # The mirror calls the platform's log2f when ctypes can reach it,
        # because that is what tests/research_cli calls. macOS's log2f is
        # not correctly rounded everywhere (3 of these 8001 ratios differ
        # from log2 rounded to binary32, by 1 ulp), so equality is not
        # asserted. 1 ulp moves the cents value by about 1e-7 cents, so a
        # count could only change for a mean within that distance of the
        # 0.865-cent edge; across this sweep the decision never differs.
        for n in range(-4000, 4001):
            x = cm.f32(1.0 + n * 1e-6)
            a, b = cm.log2f(x), cm.f32(math.log2(x))
            ulps = abs(struct.unpack("<i", struct.pack("<f", a))[0]
                       - struct.unpack("<i", struct.pack("<f", b))[0])
            self.assertLessEqual(ulps, 1, msg=repr(x))
            cents_a = abs(cm.f32(cm.f32(1200.0) * a)) < cm.TOLERANCE_CENTS
            cents_b = abs(cm.f32(cm.f32(1200.0) * b)) < cm.TOLERANCE_CENTS
            self.assertEqual(cents_a, cents_b, msg=repr(x))


class TestHistoricalAnalyzer(unittest.TestCase):
    """The analyzer as it was before PR #61 (linear tolerance) and PR #150
    (wrap-drop), reachable through explicit arguments so the July and
    October receipts can be regenerated. Counts were reported by the real
    compiled analyzer at the time (tests/test_tuning, 2026-07-20)."""

    HISTORICAL = dict(linear_tolerance=cm.LEGACY_LINEAR_TOLERANCE,
                      npo_map_filter=True)

    def test_hexany_1357_wrap_dropped(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 7.0])
        counts = cm.analyze_proportional_triads(freqs, **self.HISTORICAL)
        self.assertEqual((counts.proportional, counts.subcontrary), (1, 2))

    def test_hexany_1359_wrap_dropped(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 9.0])
        counts = cm.analyze_proportional_triads(freqs, **self.HISTORICAL)
        self.assertEqual((counts.proportional, counts.subcontrary), (1, 2))

    def test_segment_wrap_dropped(self):
        seg = sorted(cm.f32(h / 8.0) for h in range(8, 16))
        counts = cm.analyze_proportional_triads(seg, **self.HISTORICAL)
        self.assertEqual((counts.proportional, counts.subcontrary), (4, 1))

    def test_12_et_wrap_dropped(self):
        et12 = sorted(cm.f32(2.0 ** (k / 12)) for k in range(12))
        counts = cm.analyze_proportional_triads(et12, **self.HISTORICAL)
        self.assertEqual(counts.as_tuple(), (0, 0, 10))

    def test_tolerance_alone_moves_the_29_note_pythagorean_mos(self):
        # crossval003 on main (cents tolerance, wrap-drop still in place)
        # read (2, 2, 36) from the real C++ for g = 0.5849625 at level 7;
        # the linear tolerance gives (1, 2, 36). This is the one scale
        # where PR #61 and the stale mirror disagreed.
        from crossval002 import mos_frequencies_f32
        freqs = mos_frequencies_f32(0.5849625, 7)
        cents_drop = cm.analyze_proportional_triads(freqs, npo_map_filter=True)
        linear_drop = cm.analyze_proportional_triads(freqs, **self.HISTORICAL)
        self.assertEqual(cents_drop.as_tuple(), (2, 2, 36))
        self.assertEqual(linear_drop.as_tuple(), (1, 2, 36))


class TestGeometricMirror(unittest.TestCase):
    """Geometric triads (b^2 = ac) landed in the plugin analyzer with PR #59
    (TuningImp.cpp:813-815, 820, 853-862). The counts pinned here were
    reported by the real compiled analyzer (tests/test_tuning, PR #59) and
    then confirmed by crossval003.py over the hexany, MOS and ET-as-MOS
    corpus with 0 mismatches (2026-10-17, results/crossval003.json). With
    odd seeds a hexany has a geometric chain only when the seed set has a
    multiplicative coincidence a*d = b*c (a duplicated tone); of the 70
    odd-seed hexanies only 1-3-5-15 and 3-5-9-15 qualify. Until PR #150
    the 1-3-5-15 chain wrapped the octave and was dropped; now both
    report G = 2."""

    @staticmethod
    def _et(n: int) -> list[float]:
        return sorted(cm.f32(2.0 ** (k / n)) for k in range(n))

    def test_hexany_1357_has_no_geometric_triads(self):
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 7.0])
        counts = cm.analyze_proportional_triads(freqs)
        self.assertEqual(counts.as_tuple(), (2, 2, 0))

    def test_hexany_1359_has_no_geometric_triads(self):
        # 1-3-9 is a geometric seed progression, yet its chain 1, 3/2, 9/8
        # stacks fifths, which the window rejects as a middle tone.
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 9.0])
        counts = cm.analyze_proportional_triads(freqs)
        self.assertEqual(counts.geometric, 0)

    def test_window_hides_hexany_fifth_stacks(self):
        # Without the window the 1-3-5-9 hexany's fifth-stacks become
        # visible: the count is nonzero, so the window is what hides them.
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 9.0])
        gated = cm.analyze_proportional_triads(freqs)
        open_ = cm.analyze_proportional_triads(freqs, interval_filter=False)
        self.assertEqual(gated.geometric, 0)
        self.assertGreater(open_.geometric, 0)

    def test_hexany_35915_reports_two_geometric_triads(self):
        # 3*15 = 5*9 = 45: chain 27/16 : 45/32 : 75/64 has ratio 5/3, which
        # is 6/5 octave-reduced and inside the window; the duplicated 45/32
        # makes two index sets. Reported by the real C++ (crossval003).
        # Since PR #150 two subcontrary triads that wrap the octave count
        # as well: research_cli reports (0, 2, 2), main reported (0, 0, 2).
        freqs = cm.hexany_frequencies_f32([3.0, 5.0, 9.0, 15.0])
        counts = cm.analyze_proportional_triads(freqs)
        self.assertEqual(counts.as_tuple(), (0, 2, 2))
        dropped = cm.analyze_proportional_triads(freqs, npo_map_filter=True)
        self.assertEqual(dropped.as_tuple(), (0, 0, 2))

    def test_hexany_13515_wrapped_geometric_chain_is_counted(self):
        # 1*15 = 3*5: chain 3/2 : 15/8 : 75/64 (ratio 5/4) wraps the octave.
        # The search loop always found it twice; the NPO-map filter dropped
        # it until PR #150, and now the plugin reports it.
        freqs = cm.hexany_frequencies_f32([1.0, 3.0, 5.0, 15.0])
        reported = cm.analyze_proportional_triads(freqs)
        dropped = cm.analyze_proportional_triads(freqs, npo_map_filter=True)
        self.assertEqual(reported.geometric, 2)
        self.assertEqual(dropped.geometric, 0)

    def test_just_chain_reports_two_geometric_triads(self):
        # 1 9/8 5/4 25/16 3/2 15/8: degrees (0, 2, 4) = 1, 5/4, 25/16 with
        # (5/4)^2 = 25/16 exactly; 5/4 sits inside the window. PR #150 also
        # keeps a second chain that wraps the octave, and reports (3, 1, 2)
        # for this scale from the real analyzer, where main reported (2, 1, 1).
        chain = sorted(cm.f32(float(x)) for x in (
            F(1), F(9, 8), F(5, 4), F(25, 16), F(3, 2), F(15, 8)))
        counts = cm.analyze_proportional_triads(chain)
        self.assertEqual(counts.as_tuple(), (3, 1, 2))
        dropped = cm.analyze_proportional_triads(chain, npo_map_filter=True)
        self.assertEqual(dropped.as_tuple(), (2, 1, 1))

    def test_12_et_reports_twelve_geometric_triads(self):
        # 10 before PR #150; the two chains that wrap the octave now count.
        counts = cm.analyze_proportional_triads(self._et(12))
        self.assertEqual(counts.as_tuple(), (0, 0, 12))

    def test_6_et_reports_two_geometric_triads(self):
        counts = cm.analyze_proportional_triads(self._et(6))
        self.assertEqual(counts.as_tuple(), (0, 0, 2))

    def test_geometric_window_is_shared_with_p_and_s(self):
        # In 12-ET every equal-step triad (i, i+m, i+2m) is geometric; the
        # window 9/8 < 2^(m/12) < 4/3 keeps m in {3, 4} only.
        counts = cm.analyze_proportional_triads(
            self._et(12), interval_filter=False)
        self.assertGreater(counts.geometric, 12)

    def test_fewer_than_three_tones_geometric(self):
        counts = cm.analyze_proportional_triads([1.0, 1.5])
        self.assertEqual(counts.geometric, 0)

    def test_sqrt_double_rounding_matches_float32(self):
        # sqrt in binary64 then rounded to binary32 equals sqrtf for
        # float32 operands (53 >= 2*24 + 2). Spot-check against a
        # ctypes-free identity on exact squares and a non-square.
        for v in (cm.f32(1.5625), cm.f32(2.25), cm.f32(1.3)):
            g = cm.f32(math.sqrt(v))
            self.assertEqual(g, cm.f32(g))
        self.assertEqual(cm.f32(math.sqrt(cm.f32(1.5625))), 1.25)


if __name__ == "__main__":
    unittest.main()
