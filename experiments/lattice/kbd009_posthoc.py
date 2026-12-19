#!/usr/bin/env python3.12
"""Post hoc measurements on KBD-009's receipt. None of this was
registered; LOG.md says why each was added after the run.

  (a) hexagon symmetry: is the best rectangular keyboard an image of
      the best hexagonal one under one of the twelve symmetries of the
      hexagon grid? The registered comparison only allowed an exchange
      of x and y.
  (b) one template for both surfaces: among the keyboards tied for the
      best hexagonal measure, the one with the smallest gral objective
      that fits 16 x 8, against the best rectangular keyboard.
  (c) the fast rules' keyboards that are not in the complete list: does
      each one put a tone, or a difference of two tones, beyond the
      12-key cap?

    python3.12 kbd009_posthoc.py
"""

from __future__ import annotations

import json
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd008 as k8  # noqa: E402
import kbd009 as k  # noqa: E402

RESULTS = HERE / "results" / "kbd009_posthoc.json"


def hex_symmetries() -> list:
    """The integer matrices (a, b, c, d), acting as (ax + by, cx + dy),
    that map the six hexagon neighbours onto themselves."""
    nb = set(k.HEX)
    return [m for m in product((-1, 0, 1), repeat=4)
            if {(m[0] * x + m[1] * y, m[2] * x + m[3] * y)
                for x, y in nb} == nb]


def image(template, m) -> list:
    return [[m[0] * x + m[1] * y, m[2] * x + m[3] * y] for x, y in template]


def symmetry_between(a, b):
    """A hexagon symmetry taking template a to template b, or None."""
    for m in hex_symmetries():
        if image(a, m) == [list(t) for t in b]:
            return list(m)
    return None


def beyond_cap(template, conds) -> bool:
    for d, _, _, cap in conds:
        vx = sum(e * template[j][0] for j, e in enumerate(d) if e)
        vy = sum(e * template[j][1] for j, e in enumerate(d) if e)
        if abs(vx) > cap or abs(vy) > cap:
            return True
    return False


def one_scale(name, entry) -> dict:
    sp = k.scale_points(k.SCALES[name][2])
    points = sp["points"]
    harmonics = k2.harmonics_of(points)
    model = k8.models(points)["new"]
    rows = k.exact_list(points, harmonics)
    assert k.digest(rows) == entry["exact_sha256"]
    s = entry["surfaces"]
    rect, hexa = s["best_rect"], s["best_hex"]
    out = {"symmetry_rect_to_hex": symmetry_between(
        rect["template"], hexa["template"])}

    hx = (hexa["hex_diameter"], hexa["hex_sum"])
    tied = [r for r in rows if (r["hex_diameter"], r["hex_sum"]) == hx]
    fitting = [r for r in tied if r["fits"]]
    shared = {"tied_for_best_hex": len(tied), "of_those_fit_16x8": len(fitting)}
    if fitting:
        b = min(fitting, key=k.rect_key)
        pos = k2.place([tuple(t) for t in b["template"]], harmonics, points)
        pos = {str(p): list(xy) for p, xy in pos.items()}
        shared.update({
            "template": b["template"], "octave": b["octave"],
            "width": b["width"], "height": b["height"],
            "gral_objective": b["gral_objective"],
            "objective_over_best_rect": round(
                b["gral_objective"] / rect["gral_objective"], 4),
            "rank_on_rect": 1 + sum(
                r["gral_objective"] < b["gral_objective"]
                for r in rows if r["fits"]),
            "octaves_on_16x8": k.octaves_on_surface(pos, b["octave"]),
            "best_rect_octaves_on_16x8": rect["octaves_on_16x8"],
            "hex_diameter": b["hex_diameter"], "hex_sum": b["hex_sum"],
            "max_residual_cents": b["max_residual_cents"],
            "positions": pos})
    out["one_template"] = shared

    listed = {json.dumps(r["template"]) for r in rows}
    conds = k5.conditions(points, harmonics, k.CAP, k.TOL)
    out["outside_list"] = {}
    for rule in ("pitch", "key", "float"):
        outside = inside_cap = 0
        for t in set(k.fast_templates(points, harmonics, rule)):
            r = k.assess(points, harmonics, t, model)
            if r and json.dumps(r["template"]) not in listed:
                outside += 1
                inside_cap += not beyond_cap(t, conds)
        assert outside == entry["fast"][rule]["outside_exact_list"]
        out["outside_list"][rule] = {"outside": outside,
                                     "of_those_inside_cap": inside_cap}
    return out


def main() -> None:
    receipt = json.loads(k.RESULTS.read_text())
    out = {"experiment": "KBD-009", "post_hoc": True,
           "hex_symmetries": len(hex_symmetries()), "scales": {}}
    for name, entry in receipt["scales"].items():
        out["scales"][name] = one_scale(name, entry)
        o = out["scales"][name]
        print(name, o["symmetry_rect_to_hex"],
              {a: b for a, b in o["one_template"].items() if a != "positions"},
              o["outside_list"], flush=True)
        RESULTS.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    sys.exit(main())
