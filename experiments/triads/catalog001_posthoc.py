"""CATALOG-001 post-hoc checks (G-045), run after the registered results.

1. The four shapes no 20-tone set in the domain reaches do occur once the
   seeds may exceed 99: seeding an eikosany with the triad's own odd parts holds it.
2. The exported scales at the LOCK and EAR reporting tiers, with the size of
   their smallest and largest steps.

Run from experiments/triads/:  python3.12 catalog001_posthoc.py
"""

from __future__ import annotations

import json
from math import log2
from pathlib import Path

import catalog001 as cat
import epstier002 as ear
import scorer
from families.cps import cps_products, cps_scale

HERE = Path(__file__).resolve().parent


def odd_part(n: int) -> int:
    while n % 2 == 0:
        n //= 2
    return n


def reach_with_large_seeds(shape: tuple[int, int, int]) -> dict:
    own = tuple(odd_part(n) for n in shape)
    fill = tuple(n for n in (3, 5, 7, 9, 11) if n not in own)[:3]
    seeds = tuple(sorted((*own, *fill)))
    count = cat.occurrences(cat.cps_vectors(seeds, 3), cat.offsets((shape,)))[0]
    return {"shape": list(shape), "seeds": list(seeds), "occurrences": count,
            "scorer_P": scorer.score(cps_products(seeds, 3)).proportional}


def tiers_of(seeds: tuple[int, ...], ts: dict) -> dict:
    scale = cps_scale(seeds, 3)
    cents = tuple(1200 * log2(r) for r in scale)
    steps = tuple(b - a for a, b in zip(cents, (*cents[1:], cents[0] + 1200)))
    return {"seeds": list(seeds), "smallest_step": round(min(steps), 3),
            "largest_step": round(max(steps), 3),
            "tiers": {t: ear.score_tier(cents, ts[t], True) for t in ("LOCK", "EAR5", "EAR")}}


def main() -> None:
    summary = json.loads((HERE / "results" / "catalog001.json").read_text())
    ts = ear.tiers()
    out = {
        "experiment": "CATALOG-001 post-hoc",
        "unreached_by_20_tone_sets": [reach_with_large_seeds(tuple(s)) for s in summary["reach"]["20_tone_sets"]["unreached_shapes"]],
        "exported": {role: tiers_of(tuple(row["seeds"]), ts) for role, row in (
            ("coverage_leader", summary["coverage_leaders"][0]),
            ("P_leader", summary["P_leaders"][0]), ("canonical", summary["canonical"]))},
    }
    (HERE / "results" / "catalog001_posthoc.json").write_text(json.dumps(out, indent=1) + "\n", encoding="ascii")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
