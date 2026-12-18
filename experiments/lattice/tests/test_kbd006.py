"""Unit tests for kbd006.py (KBD-006). Pure Python.

The enumeration takes minutes per seed set and is not rerun here. What
is pinned: the three adjacencies on small shapes; the contiguity-first
window; the agreement between the score and the page table; and the
receipt (the voiding check C3, the ordering of the ranking, and every
listed template re-scored from scratch).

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
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd006 as k  # noqa: E402


def norm(x):
    return json.loads(json.dumps(x))


class TestAdjacency(unittest.TestCase):
    def test_square_is_kbd002s(self):
        for keys in ([(0, 0), (1, 1), (3, 3)], [(0, 0), (0, 1), (1, 2)],
                     [(0, 0), (1, -1), (5, 5), (5, 6)]):
            self.assertEqual(k.components(keys, k.ADJACENCY["square"]),
                             k2.components(keys))

    def test_hexagons_drop_one_diagonal_each(self):
        up = [(0, 0), (1, 1)]       # the / diagonal
        down = [(0, 0), (1, -1)]    # the \\ diagonal
        self.assertEqual(k.components(up, k.ADJACENCY["square"]), 1)
        self.assertEqual(k.components(down, k.ADJACENCY["square"]), 1)
        self.assertEqual(k.components(up, k.ADJACENCY["hex_a"]), 2)
        self.assertEqual(k.components(down, k.ADJACENCY["hex_a"]), 1)
        self.assertEqual(k.components(up, k.ADJACENCY["hex_b"]), 1)
        self.assertEqual(k.components(down, k.ADJACENCY["hex_b"]), 2)
        for name in ("hex_a", "hex_b"):
            nb = k.ADJACENCY[name]
            self.assertEqual(len(nb), 6)
            self.assertEqual({(-x, -y) for x, y in nb}, set(nb))
            self.assertTrue(set(nb) < set(k.ADJACENCY["square"]))

    def test_window_prefers_fewer_pieces_over_smaller_box(self):
        # In window 0 the three keys are a compact 2 x 2 corner cut in
        # two pieces only if 1 is far; build a case where the smaller
        # box has two pieces and a larger box has one.
        pts = [F(1), F(5, 4), F(3, 2)]
        pos = {"1": [0, 0], "5/4": [2, 0], "3/2": [3, 0]}
        octave = (4, 1)
        box_first = k4.best_window(pts, pos, octave)
        self.assertEqual((box_first["start"], box_first["components"]),
                         (0, 2))
        b = k.best_window(pts, pos, octave, k.ADJACENCY["square"])
        self.assertEqual((b["start"], b["components"]), (1, 1))
        self.assertEqual(b["keys"], [(4, 1), (2, 0), (3, 0)])


class TestScore(unittest.TestCase):
    def test_score_matches_page_table(self):
        r2 = json.loads(k5.KBD002.read_text())
        for name, seeds in k.SEEDSETS.items():
            top = k2.top_level(seeds)
            hs = k2.harmonics_of(top["points"])
            subs = k4.subset_points(seeds, top)
            m = r2["arm_b"][name]["cases"]["basis_grid13"]["measure"]
            t = [tuple(m["template"][str(h)]) for h in hs]
            row = k.score_template(seeds, top, hs, subs, t)
            self.assertIsNotNone(row)
            table = k.window_table(seeds, top, m["positions"],
                                   k4.octave_of(m))
            self.assertEqual(
                sum(v["excess_pieces"] for v in table["summary"].values()),
                row["excess_square"])
            self.assertEqual({kd: v["one_piece"]
                              for kd, v in table["summary"].items()},
                             row["one_piece"])
            self.assertEqual(sum(row["one_piece"].values()),
                             row["one_piece_total"])
            # a hexagon has fewer neighbours, so never fewer pieces
            self.assertGreaterEqual(row["excess_hex_a"], row["excess_square"])
            self.assertGreaterEqual(row["excess_hex_b"], row["excess_square"])
            # choosing the window for pieces can only help the count
            r4 = json.loads(k4.RESULTS.read_text())
            by_box = r4["arm_a"][name]["basis_grid13"]["summary"]
            for kd in k.KINDS:
                self.assertGreaterEqual(row["one_piece"][kd],
                                        by_box[kd]["one_piece"])
                self.assertEqual(row["one_piece"][kd],
                                 by_box[kd]["one_piece_in_some_window"])


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.r5 = json.loads(k5.RESULTS.read_text())

    def test_c3_same_lists_as_kbd005(self):
        self.assertEqual(set(self.r["seedsets"]), set(k.SEEDSETS))
        for name, e in self.r["seedsets"].items():
            self.assertTrue(e["same_list_as_kbd005"])
            self.assertEqual(e["feasible_sha256"],
                             self.r5["seedsets"][name]["feasible_sha256"])
            self.assertEqual(e["feasible"],
                             self.r5["seedsets"][name]["feasible"])
            self.assertEqual(sum(e["excess_histogram"].values()),
                             e["feasible"])

    def test_ranking(self):
        for name, e in self.r["seedsets"].items():
            keys = [(r["excess_square"], r["objective"], r["template"])
                    for r in e["top"]]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(e["winner"]["template"],
                             e["top"][0]["template"])
            self.assertEqual(str(e["winner"]["excess_square"]),
                             min(e["excess_histogram"], key=int))
            for ref in e["references"].values():
                self.assertIsNotNone(ref["rank"])
                self.assertGreaterEqual(ref["row"]["excess_square"],
                                        e["winner"]["excess_square"])
                if ref["rank"] <= len(e["top"]):
                    self.assertEqual(e["top"][ref["rank"] - 1]["template"],
                                     ref["row"]["template"])
            for adj in ("hex_a", "hex_b"):
                w = e[f"winner_{adj}"]
                for r in e["top"] + [x["row"]
                                     for x in e["references"].values()]:
                    self.assertLessEqual(
                        (w[f"excess_{adj}"], w["objective"]),
                        (r[f"excess_{adj}"], r["objective"]))

    def test_listed_templates_rescore(self):
        for name, e in self.r["seedsets"].items():
            seeds = k.SEEDSETS[name]
            top = k2.top_level(seeds)
            hs = k2.harmonics_of(top["points"])
            subs = k4.subset_points(seeds, top)
            rows = (e["top"] + [e["winner_hex_a"], e["winner_hex_b"]]
                    + [x["row"] for x in e["references"].values()])
            for row in rows:
                got = norm(k.score_template(
                    seeds, top, hs, subs,
                    [tuple(v) for v in row["template"]]))
                want = {a: b for a, b in row.items() if a != "ervs_family"}
                self.assertEqual(got, want, (name, row["template"]))

    def test_references_are_the_earlier_keyboards(self):
        r2 = json.loads(k5.KBD002.read_text())
        for name, e in self.r["seedsets"].items():
            top = k2.top_level(k.SEEDSETS[name])
            hs = k2.harmonics_of(top["points"])
            for label, target in (
                    ("kbd002", r2["arm_b"][name]["cases"]["basis_grid13"]),
                    ("kbd005_best", self.r5["seedsets"][name]["best_case"])):
                t = [tuple(v) for v in
                     e["references"][label]["row"]["template"]]
                pos = k2.place(t, hs, top["points"])
                self.assertEqual({str(p): list(xy) for p, xy in pos.items()},
                                 target["measure"]["positions"])

    def test_reported_results(self):
        # The numbers quoted in LOG.md, FINDINGS.md and G-048.
        want = {
            "canonical": (90, 20, (9, 7), 59, 140, 8),
            "flagship": (72, 22, (7, 9), 261, 124, 12),
            "marcus": (108, 10, (10, 6), 19, 134, 4),
        }
        for name, (ex, one, box, rank, ex2, one2) in want.items():
            e = self.r["seedsets"][name]
            w = e["winner"]
            self.assertEqual(w["excess_square"], ex)
            self.assertEqual(w["one_piece_total"], one)
            self.assertEqual((w["width"], w["height"]), box)
            ref = e["references"]["kbd002"]
            self.assertEqual(ref["rank"], rank)
            self.assertEqual(ref["row"]["excess_square"], ex2)
            self.assertEqual(ref["row"]["one_piece_total"], one2)
        s = self.r["seedsets"]
        self.assertTrue(s["canonical"]["winner"]["ervs_family"])
        self.assertNotEqual(s["canonical"]["winner"]["template"],
                            s["canonical"]["references"]["kbd002"]["row"]["template"])
        for name in ("flagship", "marcus"):
            self.assertEqual(s[name]["references"]["kbd005_best"]["rank"], 1)
            self.assertEqual(s[name]["winner_hex_b"]["template"],
                             s[name]["winner"]["template"])
        self.assertEqual(s["marcus"]["winner"]["one_piece"]["dekany"], 0)

    def test_winner_case_rederives(self):
        for name, e in self.r["seedsets"].items():
            self.assertEqual(e["winner_case"],
                             norm(k.case_for_page(k.SEEDSETS[name],
                                                  e["winner"])))
            s = e["winner_case"]["windows"]["summary"]
            self.assertEqual(sum(v["excess_pieces"] for v in s.values()),
                             e["winner"]["excess_square"])
            self.assertEqual({kd: v["one_piece"] for kd, v in s.items()},
                             e["winner"]["one_piece"])


if __name__ == "__main__":
    unittest.main()
