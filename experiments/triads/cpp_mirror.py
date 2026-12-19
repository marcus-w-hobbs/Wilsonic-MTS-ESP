"""Bit-exact float32 mirror of the plugin's numeric conventions.

Purpose: an executable, independently-reviewable model of what the C++
actually computes — the bridge between the plugin (float32) and the exact
rational scorer. Fidelity is PROVEN, not assumed: crossval001.py compares
every function here against the real compiled C++ (cpp_receipts/) at the
IEEE-754 bit level.

Why this works: Python floats are IEEE binary64. For float32 operands,
computing +, -, *, / in binary64 and rounding the result to binary32 gives
exactly the same bits as native binary32 arithmetic (binary64 has 53 >=
2*24 + 2 significand bits, so no double-rounding hazard). f32() performs
that rounding via ctypes.

Mirrored code, with sources:
- Microtone::octaveReduce float path      (Source/Microtone.cpp:526-556)
- Microtone::octaveReduce rational path   (Source/Microtone.cpp:493-525)
  including Fraction::floatValue = float(num)/float(den) (Fraction.h:34)
- CPSTuningBase::multiplyByCommonTones    (CPSTuningBase.cpp:94-125)
  NOTE: tones multiply in shortDescriptionText string-sort order
  (CPSTuningBase.h:100-104). Float multiplication is bitwise commutative,
  so order is irrelevant for k=2 (hexany); for k>=3 associativity makes
  order matter and the mirror replicates the string sort.
- TuningImp::_analyzeProportionalTriads   (Source/TuningImp.cpp, search
  loop and NPO-map transform) as the plugin stands after PR #61 (cents
  tolerance, merged 2026-10-17) and PR #150 (wrapped triads kept, issue
  #117), with each of its deviations from the exact scorer individually
  toggleable so divergence can be attributed. Proportional (arithmetic
  mean), subcontrary (harmonic mean) and, since PR #59, geometric (sqrtf
  of the product) triads are all mirrored and all three counts are
  cross-validated against the real compiled analyzer by crossval002.py
  (P, S) and crossval003.py (P, S, G).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Optional, Sequence

# Before PR #61 the analyzer tested |mean - degree| < 0.0005 (a double,
# absolute, in linear frequency). Kept for regenerating old receipts only.
LEGACY_LINEAR_TOLERANCE = 0.0005
F32_TOLERANCE = LEGACY_LINEAR_TOLERANCE  # old name, kept for old scripts
MAJOR_2ND = None  # set below: float(9.f/8.f)
FOURTH = None  # set below: float(4.f/3.f)
TOLERANCE_CENTS = None  # set below: constexpr float toleranceCents = 0.865f


def f32(x: float) -> float:
    """Round a binary64 value to the nearest binary32 (returned as float)."""
    return ctypes.c_float(x).value


MAJOR_2ND = f32(9.0 / 8.0)  # TuningImp.cpp, constexpr float major_2nd
FOURTH = f32(4.0 / 3.0)  # TuningImp.cpp, constexpr float fourth
TOLERANCE_CENTS = f32(0.865)  # TuningImp.cpp, PR #61


def _load_libm_log2f() -> Optional[Callable[[float], float]]:
    """The platform's own log2f, the function the compiled analyzer calls."""
    for name in (ctypes.util.find_library("m"), None):
        try:
            fn = ctypes.CDLL(name).log2f
        except (OSError, AttributeError):
            continue
        fn.restype = ctypes.c_float
        fn.argtypes = [ctypes.c_float]
        return fn
    return None


_LIBM_LOG2F = _load_libm_log2f()


def log2f(x: float) -> float:
    """Mirror of log2f on a float32 argument.

    Uses the platform libm's log2f through ctypes when it can be loaded,
    which is the same function tests/research_cli calls on this machine.
    Otherwise it falls back to math.log2 rounded to binary32, which is the
    correctly rounded result except in cases far rarer than any count here
    could notice (tests/test_cpp_mirror.py checks the two agree on a dense
    sweep of ratios near 1)."""
    x = f32(x)
    if _LIBM_LOG2F is not None:
        return _LIBM_LOG2F(x)
    return f32(math.log2(x))


def within_tolerance_cents(mean: float, degree: float) -> bool:
    """Mirror of the analyzer's isWithinTolerance lambda (PR #61):
    fabsf(1200.f * log2f(mean / degree)) < toleranceCents, all float32.
    mean / degree is rounded to binary32 first, as the C++ divides two
    floats; the product with 1200.f is rounded again before the compare."""
    ratio = f32(f32(mean) / f32(degree))
    cents = f32(f32(1200.0) * log2f(ratio))
    return abs(cents) < TOLERANCE_CENTS


def microtone_octave_reduce_float(f: float, period: float = 2.0) -> float:
    """Mirror of Microtone::octaveReduce, float path, Space::Linear."""
    if f <= 0.0:
        raise ValueError("frequency must be positive")
    f = f32(f)
    period = f32(period)
    while f < 1.0:
        f = f32(f * period)
    while f >= period:
        f = f32(f / period)
    return f


def fraction_float_value(fr: Fraction) -> float:
    """Mirror of Fraction::floatValue: float(num) / float(den)."""
    return f32(f32(float(fr.numerator)) / f32(float(fr.denominator)))


def microtone_octave_reduce_rational(fr: Fraction, period: int = 2) -> Fraction:
    """Mirror of Microtone::octaveReduce, rational path.

    The arithmetic is exact (Fraction mult/div) but the LOOP CONDITIONS
    compare floatValue() — reproducing the plugin's boundary behavior,
    e.g. (2**25-1)/2**24 reduces to 33554431/33554432 < 1 because its
    floatValue rounds to exactly 2.0f (receipt: cpp_receipts case
    r_boundary_2e25).
    """
    if fr <= 0:
        raise ValueError("ratio must be positive")
    period_r = Fraction(period)
    while fraction_float_value(fr) >= float(period):
        fr = fr / period_r
    while fraction_float_value(fr) < 1.0:
        fr = fr * period_r
    return fr


def cps_product_reduce(seeds: Sequence[float]) -> float:
    """Mirror of one CPS tone: multiplyByCommonTones product (float,
    string-sort order) then octave reduction at period 2."""
    ordered = sorted((f32(s) for s in seeds), key=lambda v: str(v))
    f = f32(1.0)
    for s in ordered:
        f = f32(f * s)
    return microtone_octave_reduce_float(f)


def hexany_frequencies_f32(seeds: Sequence[float]) -> tuple[float, ...]:
    """The plugin-canonical hexany: octave-reduced pairwise float products,
    sorted ascending, duplicates KEPT (CPSTuningBase never uniquifies)."""
    if len(seeds) != 4:
        raise ValueError("hexany needs 4 seeds")
    tones = []
    for i in range(4):
        for j in range(i + 1, 4):
            tones.append(cps_product_reduce([seeds[i], seeds[j]]))
    return tuple(sorted(tones))


@dataclass(frozen=True)
class AnalyzerCounts:
    proportional: int
    subcontrary: int
    geometric: int = 0

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.proportional, self.subcontrary, self.geometric)


def analyze_proportional_triads(
    frequencies: Sequence[float],
    octave: float = 2.0,
    interval_filter: bool = True,
    npo_map_filter: bool = False,
    linear_tolerance: Optional[float] = None,
) -> AnalyzerCounts:
    """Mirror of TuningImp::_analyzeProportionalTriads as of PR #61 (cents
    tolerance) and PR #150 (wrapped triads kept). Validated against the
    real compiled analyzer by tests/test_tuning (2026-07-20, P and S),
    crossval003.py (2026-10-17, P, S and G) and crossval002/003 rerun on
    2026-12-18 against PR #150's analyzer.

    frequencies: the _processedArray, octave-reduced float frequencies
    sorted ascending (the analyzer assumes sorted input).

    Plugin semantics mirrored exactly:
    - i (root) over [0, npo); j (fifth) over [i+2, npo+2) wrapping one
      degree past the octave with a single octave factor; k (third)
      strictly between.
    - major = (imf + jmf) / 2; minor = 2*(imf*jmf)/(imf+jmf);
      geometric = sqrtf(imf * jmf), all float32. The product imf*jmf is
      rounded to float32 first, then square-rooted. Python's math.sqrt is
      the correctly rounded binary64 sqrt; rounding that to binary32 gives
      the same bits as sqrtf of the float32 product (binary64 carries
      53 >= 2*24 + 2 significand bits, so this double rounding is
      innocuous for float32 operands).
    - interval filter: mean/root strictly between 9/8 and 4/3 (float32);
      the same window gates all three means.
    - tolerance (PR #61): fabsf(1200.f * log2f(mean / kmf)) < 0.865f, see
      within_tolerance_cents. 0.865 cents is the old 0.0005 evaluated at
      frequency 1, so the bottom of the octave behaves as before and the
      top loosens to match.
    - dedup by unordered WRAPPED index set {i, k%npo, j%npo}, but the
      stored triad keeps the UNWRAPPED (i, k, j) of its FIRST discovery.
      Each type has its own dedup map (pmt, smt, gmt), so one index set
      can be counted once as P, once as S and once as G.
    - NPO-map transform (PR #150): each degree d is looked up as d % npo
      and shifted by d / npo periods, so with no NPO override every triad
      the loop finds is reported, including those that wrap the octave.

    Toggles, all off by default so the default is the current plugin:
    - interval_filter=False disables the 9/8..4/3 gate (attribution only).
    - npo_map_filter=True reproduces the analyzer before PR #150, whose
      filter kept only triads with every stored UNWRAPPED index < npo and
      so silently dropped every triad that wraps the octave (the
      2026-07-20 finding: it reported (1, 2) for the 1-3-5-7 hexany where
      the loop finds (2, 2)).
    - linear_tolerance=LEGACY_LINEAR_TOLERANCE reproduces the analyzer
      before PR #61: |mean - kmf| < 0.0005, absolute in linear frequency,
      a double compare of the float32 difference.
    Both historical settings together reproduce the receipts made from
    July to October 2026.
    """
    npo = len(frequencies)
    if npo < 3:
        return AnalyzerCounts(0, 0, 0)
    freqs = [f32(f) for f in frequencies]
    octave = f32(octave)

    if linear_tolerance is None:
        lands = within_tolerance_cents
    else:
        def lands(mean: float, degree: float) -> bool:
            return abs(f32(mean - degree)) < linear_tolerance

    pmt: dict[frozenset, tuple[int, int]] = {}
    smt: dict[frozenset, tuple[int, int]] = {}
    gmt: dict[frozenset, tuple[int, int]] = {}
    for i in range(npo):
        imf = freqs[i]
        for j in range(i + 2, npo + 2):
            ji = j % npo
            jfac = octave if ji < j else f32(1.0)
            jmf = f32(jfac * freqs[ji])
            major = f32(f32(imf + jmf) / f32(2.0))
            geo = f32(math.sqrt(f32(imf * jmf)))
            minor = f32(f32(2.0 * f32(imf * jmf)) / f32(imf + jmf))
            major_ratio = f32(major / imf)
            geo_ratio = f32(geo / imf)
            minor_ratio = f32(minor / imf)
            major_in = MAJOR_2ND < major_ratio < FOURTH if interval_filter else True
            geo_in = MAJOR_2ND < geo_ratio < FOURTH if interval_filter else True
            minor_in = MAJOR_2ND < minor_ratio < FOURTH if interval_filter else True
            for k in range(i + 1, j):
                ki = k % npo
                kfac = octave if ki < k else f32(1.0)
                kmf = f32(kfac * freqs[ki])
                if major_in and lands(major, kmf):
                    key = frozenset({i, ki, ji})
                    if key not in pmt:
                        pmt[key] = (k, j)
                if minor_in and lands(minor, kmf):
                    key = frozenset({i, ki, ji})
                    if key not in smt:
                        smt[key] = (k, j)
                if geo_in and lands(geo, kmf):
                    key = frozenset({i, ki, ji})
                    if key not in gmt:
                        gmt[key] = (k, j)

    def _count(found: dict) -> int:
        if not npo_map_filter:
            return len(found)
        return sum(1 for (k, j) in found.values() if k < npo and j < npo)

    return AnalyzerCounts(_count(pmt), _count(smt), _count(gmt))
