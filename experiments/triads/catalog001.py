"""CATALOG-001 (G-045): the complete list of just proportional triads within
an octave through the 13-limit, and how much of it one eikosany can hold.

A primitive triad a:b:c with a + c = 2b is a coprime sum x + y = z in other
clothes. De Weger proved there are exactly 545 such sums with primes <= 13,
so finding 545 certifies the list. Pre-registration: LOG.md, 2026-12-16.

Run from experiments/triads/:  python3.12 catalog001.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from itertools import combinations
from math import gcd, log2
from pathlib import Path
from typing import Iterable, Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import scorer  # noqa: E402
from families.cps import cps_products, wilsonic_recreation_lines  # noqa: E402
from scala import write_scl  # noqa: E402

VERSION = "1.1.0"  # 1.1.0: reach and cover reported for both scopes
PRIMES = (2, 3, 5, 7, 11, 13)
#: Coprime sums x + y = z (x <= y) by prime limit, OEIS A362593; the
#: 13-limit value is de Weger 1989, Theorem 6.3.
KNOWN_SUMS = {3: 4, 5: 17, 7: 63, 11: 190, 13: 545}
#: Enumeration bound. It needs no proof: hitting KNOWN_SUMS is the proof.
HEIGHT = 2_000_000
SEED_MAX = 99
CANONICAL = (1, 3, 5, 7, 9, 11)
SCORER_STRIDE = 97
PACK = 1 << 12  # exponent vectors packed base 4096; exponents stay tiny

Triad = tuple[int, int, int]


class RailFailure(RuntimeError):
    """A registered rail broke: the code is wrong, not the hypothesis."""


# --- the catalogue ----------------------------------------------------------

def smooth_numbers(primes: Iterable[int], height: int) -> tuple[int, ...]:
    """Every number up to height whose primes all lie in primes."""
    found = (1,)
    for p in primes:
        powers = tuple(p ** k for k in range(int(log2(height) / log2(p)) + 2))
        found = tuple(x * q for x in found for q in powers if x * q <= height)
    return tuple(sorted(found))


def coprime_sums(primes: Sequence[int], height: int) -> tuple[Triad, ...]:
    """All coprime x + y = z with x <= y, every term smooth, z <= height."""
    smooth = smooth_numbers(primes, height)
    members = frozenset(smooth)
    return tuple((x, z - x, z) for z in smooth
                 for x in smooth[:_first_above(smooth, z // 2)]
                 if z - x in members and gcd(x, z) == 1)


def _first_above(values: Sequence[int], limit: int) -> int:
    lo, hi = 0, len(values)
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (mid + 1, hi) if values[mid] <= limit else (lo, mid)
    return lo


def sum_to_triad(s: Triad) -> Triad:
    x, y, z = s
    return (x, z // 2, y) if z % 2 == 0 else (2 * x, z, 2 * y)


def triad_to_sum(t: Triad) -> Triad:
    a, b, c = t
    return (a, c, 2 * b) if a % 2 else (a // 2, c // 2, b)


def catalogue(limit: int, height: int = HEIGHT) -> tuple[Triad, ...]:
    """Primitive proportional triads of a prime limit, outer span <= 2/1."""
    primes = tuple(p for p in PRIMES if p <= limit)
    triads = (sum_to_triad(s) for s in coprime_sums(primes, height) if s[0] != s[1])
    return tuple(sorted((t for t in triads if t[2] <= 2 * t[0]),
                        key=lambda t: (t[2], t)))


# --- occurrences in a scale -------------------------------------------------

def vector(n: int) -> int:
    """Octave-reduced class of an 11-limit integer, packed (3, 5, 7, 11)."""
    while n % 2 == 0:
        n //= 2
    packed = 0
    for i, p in enumerate((3, 5, 7, 11)):
        while n % p == 0:
            n //= p
            packed += PACK ** i
    if n != 1:
        raise ValueError("not an 11-limit integer")
    return packed


def offsets(shapes: Iterable[Triad], mirror: bool = False) -> tuple[tuple[int, int], ...]:
    """Outer tones relative to the middle; mirror gives the subcontrary."""
    sign = -1 if mirror else 1
    return tuple((sign * (vector(a) - vector(b)), sign * (vector(c) - vector(b)))
                 for a, b, c in shapes)


def cps_vectors(seeds: Sequence[int], k: int) -> frozenset[int]:
    return frozenset(sum(c) for c in combinations(tuple(vector(s) for s in seeds), k))


def occurrences(tones: frozenset[int], offs: Sequence[tuple[int, int]]) -> tuple[int, ...]:
    """Per shape, how many tones serve as its middle."""
    return tuple(sum(1 for t in tones if t + lo in tones and t + hi in tones)
                 for lo, hi in offs)


# --- the eikosany domain ----------------------------------------------------

def seed_pool() -> tuple[int, ...]:
    return tuple(n for n in smooth_numbers((3, 5, 7, 11), SEED_MAX))


def seed_sets() -> tuple[tuple[int, ...], ...]:
    return tuple(s for s in combinations(seed_pool(), 6) if gcd(*s) == 1)


def sweep(shapes: Sequence[Triad]) -> tuple[dict, ...]:
    """One row per seed set; rails R3 (every 97th row) and R4 enforced here."""
    plain, mirrored = offsets(shapes), offsets(shapes, mirror=True)
    rows = []
    for i, seeds in enumerate(seed_sets()):
        tones = cps_vectors(seeds, 3)
        counts = occurrences(tones, plain)
        if len(tones) == 20 and occurrences(tones, mirrored) != counts:
            raise RailFailure(f"R4: {seeds} is not inversion-symmetric")
        row = {"seeds": seeds, "N": len(tones), "P": sum(counts),
               "coverage": sum(1 for c in counts if c), "counts": counts,
               "mask": sum(1 << j for j, c in enumerate(counts) if c)}
        if i % SCORER_STRIDE == 0:
            check_scorer(row)
        rows.append(row)
    return tuple(rows)


def check_scorer(row: dict) -> None:
    scored = scorer.score(cps_products(row["seeds"], 3)).proportional
    if scored != row["P"]:
        raise RailFailure(f"R3: {row['seeds']} counts {row['P']}, scorer {scored}")


# --- statistics -------------------------------------------------------------

def _ranks(values: Sequence[float]) -> tuple[float, ...]:
    seen, position = {}, 1
    for value, n in sorted(Counter(values).items()):
        seen[value] = position + (n - 1) / 2
        position += n
    return tuple(seen[v] for v in values)


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float:
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((x - mx) * (y - my) for x, y in zip(rx, ry))
    return cov / (sum((x - mx) ** 2 for x in rx) * sum((y - my) ** 2 for y in ry)) ** 0.5


def _search(masks: Sequence[int], missing: int, budget: int, widest: int):
    """A cover of missing with at most budget masks, or None."""
    if not missing:
        return ()
    if budget * widest < missing.bit_count():
        return None
    bits = (1 << i for i in range(missing.bit_length()) if missing >> i & 1)
    branch = min(([m for m in masks if m & b] for b in bits), key=len)
    for m in sorted(branch, key=lambda m: (-(m & missing).bit_count(), m)):
        rest = _search(masks, missing & ~m, budget - 1, widest)
        if rest is not None:
            return (m, *rest)
    return None


def minimum_cover(masks: Iterable[int], target: int) -> tuple[int, ...]:
    """Fewest masks whose union is target; exact, by iterative deepening."""
    unique = sorted(set(masks), key=lambda m: (-m.bit_count(), m))
    union = 0
    for m in unique:
        union |= m
    if target & ~union:
        raise ValueError("target is not coverable")
    maximal: list[int] = []
    for m in unique:
        if not any(m & ~k == 0 for k in maximal):
            maximal = [*maximal, m]
    widest = max(m.bit_count() for m in maximal)
    for budget in range(1, target.bit_count() + 1):
        found = _search(maximal, target, budget, widest)
        if found is not None:
            return found
    raise ValueError("target is not coverable")


# --- the run ----------------------------------------------------------------

def certify() -> dict:
    """Rails R1 and R2, and the catalogue for every limit."""
    out = {}
    for limit, known in KNOWN_SUMS.items():
        sums = coprime_sums(tuple(p for p in PRIMES if p <= limit), HEIGHT)
        if len(sums) != known:
            raise RailFailure(f"R1: {limit}-limit has {len(sums)} sums, not {known}")
        if any(triad_to_sum(sum_to_triad(s)) != s for s in sums if s[0] != s[1]):
            raise RailFailure(f"R2: {limit}-limit round trip")
        shapes = catalogue(limit)
        out[str(limit)] = {"sums": len(sums), "largest_z": max(s[2] for s in sums),
                           "triads_any_span": len(sums) - 1,
                           "triads_within_octave": len(shapes),
                           "shapes": [list(t) for t in shapes]}
    return out


def _public(row: dict, shapes: Sequence[Triad]) -> dict:
    counts = row["counts"]
    return {"seeds": list(row["seeds"]), "N": row["N"], "P": row["P"],
            "coverage": row["coverage"],
            "P_without_2_3_4": row["P"] - counts[shapes.index((2, 3, 4))],
            "shapes": {":".join(map(str, s)): c for s, c in zip(shapes, counts) if c}}


def _verdict(kept: bool, **evidence) -> dict:
    return {"verdict": "KEPT" if kept else "REFUTED", **evidence}


def reach_and_cover(rows: Sequence[dict], shapes: Sequence[Triad]) -> dict:
    """Which shapes these rows hold between them, and the fewest rows that do."""
    best = {r["mask"]: r for r in sorted(rows, key=lambda r: (r["P"], r["seeds"]))}
    reach = 0
    for m in best:
        reach |= m
    cover = minimum_cover(best, reach)
    return {"reached": reach.bit_count(),
            "unreached_shapes": [list(s) for j, s in enumerate(shapes) if not reach >> j & 1],
            "minimum_cover_size": len(cover),
            "minimum_cover": [_public(best[m], shapes) for m in cover]}


def summarize(rows: Sequence[dict], shapes: Sequence[Triad], lists: dict) -> dict:
    full = tuple(r for r in rows if r["N"] == 20)
    best_cov, best_p = max(r["coverage"] for r in full), max(r["P"] for r in full)
    cov_lead = tuple(r for r in full if r["coverage"] == best_cov)
    p_lead = tuple(r for r in full if r["P"] == best_p)
    for r in (*cov_lead, *p_lead):
        check_scorer(r)
    scopes = {"20_tone_sets": reach_and_cover(full, shapes),
              "whole_domain": reach_and_cover(rows, shapes)}
    widest = scopes["whole_domain"]
    rho = spearman([r["coverage"] for r in full], [r["P"] for r in full])
    canonical = next(r for r in full if r["seeds"] == CANONICAL)
    shared = {r["seeds"] for r in cov_lead} & {r["seeds"] for r in p_lead}
    return {
        "experiment": "CATALOG-001", "version": VERSION, "gate": "G-045",
        "scorer_version": scorer.SCORER_VERSION,
        "scorer_sha256": (HERE / "scorer.sha256").read_text().split()[0],
        "catalogue": lists,
        "domain": {"seed_pool": list(seed_pool()), "seed_sets": len(rows),
                   "with_20_tones": len(full)},
        "predictions": {
            "C1": _verdict(best_cov <= 20, max_coverage=best_cov, of=len(shapes)),
            "C2": _verdict(canonical["coverage"] < best_cov,
                           canonical_coverage=canonical["coverage"],
                           sets_covering_more=sum(r["coverage"] > canonical["coverage"] for r in full)),
            "C3": _verdict(not shared, shared=sorted(map(list, shared))),
            "C4": _verdict(rho > 0.5, spearman=round(rho, 4)),
            "C5": _verdict(bool(widest["unreached_shapes"]) or widest["minimum_cover_size"] > 2,
                           minimum_cover_size={k: v["minimum_cover_size"] for k, v in scopes.items()}),
        },
        "canonical": {**_public(canonical, shapes),
                      "sets_with_more_P": sum(r["P"] > canonical["P"] for r in full)},
        "coverage_leaders": [_public(r, shapes) for r in sorted(cov_lead, key=lambda r: (-r["P"], r["seeds"]))],
        "P_leaders": [_public(r, shapes) for r in p_lead],
        "best_P_by_coverage": {str(k): max(r["P"] for r in full if r["coverage"] == k)
                               for k in sorted({r["coverage"] for r in full})},
        "shape_reach": {":".join(map(str, s)): sum(1 for r in full if r["counts"][j])
                        for j, s in enumerate(shapes)},
        "reach": scopes,
    }


def export(summary: dict) -> tuple[str, ...]:
    folder = HERE / "results" / "scl" / "catalog001"
    folder.mkdir(parents=True, exist_ok=True)
    picks = {"coverage_leader": summary["coverage_leaders"][0],
             "P_leader": summary["P_leaders"][0], "canonical": summary["canonical"]}
    names = []
    for role, row in picks.items():
        tag = "-".join(map(str, row["seeds"]))
        name = f"catalog001_{role}_{tag}.scl"
        write_scl(folder / name,
                  f"eikosany {tag}  {row['coverage']} of 39 triad shapes, P = S = {row['P']}",
                  cps_products(row["seeds"], 3),
                  [*wilsonic_recreation_lines(row["seeds"], 3),
                   f"PROVENANCE: CATALOG-001 {VERSION}, {role}, scorer {scorer.SCORER_VERSION}"])
        names.append(name)
    return tuple(names)


def main() -> None:
    lists = certify()
    shapes = catalogue(11)
    rows = sweep(shapes)
    summary = summarize(rows, shapes, lists)
    out = HERE / "results" / "catalog001.json"
    out.write_text(json.dumps(summary, indent=1) + "\n", encoding="ascii")
    print(json.dumps({k: summary[k] for k in ("domain", "predictions", "best_P_by_coverage")}, indent=1))
    print("exported", *export(summary))


if __name__ == "__main__":
    main()
