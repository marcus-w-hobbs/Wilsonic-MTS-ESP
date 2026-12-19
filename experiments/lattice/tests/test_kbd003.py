"""Unit tests for kbd003.py (KBD-003). Pure Python: OR-tools is not a CI
dependency, so these tests pin the parts around the solver and re-derive
the committed receipt.

Pins: every family member's tones are the subset's own tones, in pitch
order within one octave of the lowest; a slot template gives every
member of a family the same set of keys up to octaves and a translation;
the increasing-pitch check passes a known-good layout and catches a
planted conflict; the modulo-octave class used for remapping; and every
number in the receipt, when re-measured from its slot and octave
vectors, is the receipt's number.

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction as F
from math import prod
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd003 as k  # noqa: E402


class TestMembers(unittest.TestCase):
    def test_floor_log2(self):
        for r, n in ((F(1), 0), (F(3, 2), 0), (F(2), 1), (F(7, 2), 1),
                     (F(4), 2), (F(1, 2), -1), (F(3, 8), -2), (F(1, 4), -2)):
            self.assertEqual(k.floor_log2(r), n, r)

    def test_family_sizes(self):
        for seeds in k.SEEDSETS.values():
            sizes = {kind: (len(k.members(seeds, kind)),
                            len(k.members(seeds, kind)[0]["tones"]))
                     for kind in k.FAMILIES}
            self.assertEqual(sizes, {
                "dekany_in": (6, 10), "dekany_out": (6, 10),
                "hexany": (30, 6), "tetrad_in": (15, 4),
                "tetrad_out": (15, 4)})

    def test_tones_are_the_subsets_tones_in_pitch_order(self):
        for seeds in k.SEEDSETS.values():
            subs = {s["name"]: s for s in k2.subsets(seeds)}
            for kind in k.FAMILIES:
                for m in k.members(seeds, kind):
                    triples = sorted(tuple(sorted(t))
                                     for t in subs[m["name"]]["triples"])
                    got = [tuple(int(v) for v in t["label"].split("·"))
                           for t in m["tones"]]
                    self.assertEqual(sorted(got), triples)
                    cls = [k2.reduce_octave(F(prod(t))) for t in got]
                    low = cls[0]
                    rel = [c / low if c >= low else 2 * c / low for c in cls]
                    self.assertEqual(rel, [t["pitch"] for t in m["tones"]])
                    self.assertEqual(rel, sorted(rel))
                    self.assertEqual(rel[0], 1)
                    self.assertTrue(all(1 <= p < 2 for p in rel))
                    self.assertEqual(len(set(rel)), len(rel))

    def test_slots_are_sorted_by_reduced_pitch(self):
        for seeds in k.SEEDSETS.values():
            for kind in k.FAMILIES:
                for m in k.members(seeds, kind):
                    red = [k2.reduce_octave(F(v)) for v in m["slot_seeds"]]
                    self.assertEqual(red, sorted(red))


class TestGeometry(unittest.TestCase):
    S = [(0, 0), (-1, 1), (0, 1), (1, 1)]
    O = (3, 0)

    def test_same_keys_for_every_member(self):
        seeds = k.SEEDSETS["marcus"]
        patterns = set()
        for m in k.members(seeds, "hexany"):
            keys = k.window(m, self.S, self.O)
            self.assertEqual(keys[0], (0, 0))
            classes = sorted(k.mod_octave(xy, self.O) for xy in keys)
            # up to translation: subtract nothing, compare difference sets
            diffs = frozenset(
                k.mod_octave((a[0] - b[0], a[1] - b[1]), self.O)
                for a in keys for b in keys)
            patterns.add(diffs)
            self.assertEqual(len(set(classes)), 6)
        self.assertEqual(len(patterns), 1)

    def test_violations_zero_and_caught(self):
        m = k.members(k.SEEDSETS["canonical"], "hexany")[0]
        self.assertEqual(k.violations(m, self.S, self.O), 0)
        # everything on one key
        self.assertGreater(k.violations(m, [(0, 0)] * 4, (1, 0)), 0)
        # octave pointing left: pitch falls along the row
        self.assertGreater(k.violations(m, self.S, (-3, 0)), 0)

    def test_box_includes_octave_key(self):
        self.assertEqual(k.box([(0, 0), (1, 1)], (3, 0)), (4, 2))
        self.assertEqual(k.box([(0, 0), (-1, 2)], (1, 1)), (3, 3))

    def test_mod_octave(self):
        O = (3, 1)
        self.assertEqual(k.mod_octave((2, 5), O), k.mod_octave((5, 6), O))
        self.assertEqual(k.mod_octave((2, 5), O), k.mod_octave((-4, 3), O))
        self.assertNotEqual(k.mod_octave((2, 5), O), k.mod_octave((3, 5), O))
        self.assertNotEqual(k.mod_octave((0, 0), (2, 0)),
                            k.mod_octave((1, 0), (2, 0)))

    def test_kept_counts_best_translation(self):
        a = {"tones": [{"label": x} for x in "pqr"]}
        b = {"tones": [{"label": x} for x in "pqrs"]}
        ka = [(0, 0), (1, 0), (0, 1)]
        kb = [(2, 2), (3, 2), (5, 5), (0, 0)]
        self.assertEqual(k.kept(a, ka, b, kb, (7, 0)), (3, 2))
        self.assertEqual(k.kept(a, ka, {"tones": [{"label": "z"}]},
                                [(0, 0)], (7, 0)), (0, 0))


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.k2 = json.loads(k.KBD002.read_text())

    def test_covers_every_family(self):
        self.assertEqual(set(self.r["seedsets"]), set(k.SEEDSETS))
        for e in self.r["seedsets"].values():
            self.assertEqual(list(e["families"]), list(k.FAMILIES))

    def test_measures_rederive(self):
        for name, e in self.r["seedsets"].items():
            seeds = tuple(e["seeds"])
            self.assertEqual(seeds, tuple(k.SEEDSETS[name]))
            for kind, f in e["families"].items():
                mems = k.members(seeds, kind)
                s = f["solver"]
                self.assertEqual(s["status"], "OPTIMAL", (name, kind))
                m = k.measure(mems, s["slots"], s["octave"])
                self.assertEqual(json.loads(json.dumps(m)), f["measure"],
                                 (name, kind))
                self.assertEqual(m["violations"], 0)
                self.assertAlmostEqual(s["objective"], m["objective"],
                                       places=4)
                self.assertLessEqual(s["best_bound"], s["objective"] + 1e-3)
                self.assertEqual(f["inherited"],
                                 k.inherited(self.k2, name, kind))

    def test_members_alone(self):
        for name, e in self.r["seedsets"].items():
            seeds = tuple(e["seeds"])
            for kind, f in e["families"].items():
                mems = k.members(seeds, kind)
                self.assertEqual([a["name"] for a in f["alone"]],
                                 [m["name"] for m in mems])
                fam = f["measure"]["width"] + f["measure"]["height"]
                for a, m in zip(f["alone"], mems):
                    self.assertEqual(a["status"], "OPTIMAL")
                    self.assertEqual(
                        k.box(k.window(m, a["slots"], a["octave"]),
                              a["octave"]), (a["width"], a["height"]))
                    self.assertEqual(
                        k.violations(m, a["slots"], a["octave"]), 0)
                    self.assertAlmostEqual(
                        a["objective"],
                        k.objective([m], a["slots"], a["octave"]), places=4)
                    # one member can never need more than the whole family
                    self.assertLessEqual(a["objective"],
                                         f["solver"]["objective"] + 1e-6)
                    self.assertLessEqual(a["width"] + a["height"], fam)

    def test_reported_verdict_numbers(self):
        fam = lambda n, kd: self.r["seedsets"][n]["families"][kd]  # noqa: E731
        for n in k.SEEDSETS:
            h = fam(n, "hexany")["measure"]
            self.assertEqual((h["width"], h["height"], h["one_piece"]),
                             (5, 2, 30))
            self.assertEqual(h["remap"]["kept_fraction"], 0.7333)
            for kd in ("tetrad_in", "tetrad_out"):
                t = fam(n, kd)["measure"]
                self.assertEqual((t["width"], t["height"]), (3, 2))
        cost = {}
        for n in k.SEEDSETS:
            for kd in k.FAMILIES:
                f = fam(n, kd)
                cost[n, kd] = (f["measure"]["width"] + f["measure"]["height"]
                               - max(a["width"] + a["height"]
                                     for a in f["alone"]))
        self.assertEqual(cost["flagship", "dekany_in"], 0)
        self.assertTrue(all(v == 0 for (n, kd), v in cost.items()
                            if kd.startswith("tetrad")))
        self.assertTrue(all(v > 0 for (n, kd), v in cost.items()
                            if not kd.startswith("tetrad")
                            and (n, kd) != ("flagship", "dekany_in")))


class TestPage(unittest.TestCase):
    def test_family_data_matches_receipt(self):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        import kbd002_page as page
        r = json.loads(k.RESULTS.read_text())
        d = page.family_data(r)
        for name, e in r["seedsets"].items():
            for kind, f in e["families"].items():
                fd = d[name][kind]
                self.assertEqual(fd["slots"], f["measure"]["slots"])
                self.assertEqual(len(fd["members"]),
                                 len(f["measure"]["members"]))
                for pm, rm in zip(fd["members"], f["measure"]["members"]):
                    self.assertEqual({q["label"]: [q["x"], q["y"]]
                                      for q in pm["keys"]}, rm["keys"])
                    self.assertEqual(
                        sorted(q["cents"] for q in pm["keys"])[0], 0.0)


if __name__ == "__main__":
    unittest.main()
