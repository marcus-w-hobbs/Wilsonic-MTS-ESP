"""Unit tests for kbd007.py (KBD-007). Pure Python.

The enumeration takes minutes per seed set and is not rerun here. What
is pinned: the Lumatone key map (against the two layout tools it was
read from); the adjacency; the fit on shapes with known answers; and
the receipt (voiding checks C4 and C5, the order of the ranking, every
listed template re-scored from scratch, and the reported numbers).

Run from experiments/lattice/:
    python3.12 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import kbd002 as k2  # noqa: E402
import kbd004 as k4  # noqa: E402
import kbd005 as k5  # noqa: E402
import kbd006 as k6  # noqa: E402
import kbd007 as k  # noqa: E402


def norm(x):
    return json.loads(json.dumps(x))


class TestLumatone(unittest.TestCase):
    def test_board_matches_ltn_mapping_tool(self):
        # ZymoXyl/lumatone_isomorphic_mappings, ltn_mapping.py: (row,
        # column) with columns counted in half keys.
        sizes = [2, 5, 6, 6, 6, 6, 6, 6, 6, 5, 2]
        valid = set()
        for row, n in enumerate(sizes):
            if row == 9:
                cols = [2 * i + 3 for i in range(n)]
            elif row == 10:
                cols = [2 * i + 8 for i in range(n)]
            elif row % 2 == 0:
                cols = [2 * i for i in range(n)]
            else:
                cols = [2 * i + 1 for i in range(n)]
            valid |= {(row, c) for c in cols}
        self.assertEqual({(y, 2 * x + y) for x, y in k.board()}, valid)
        self.assertEqual(len(k.board()), 56)

    def test_board_matches_layout_hs(self):
        # JeffreyBenjaminBrown/lumatone-isomorphic, app/Layout.hs: the
        # first keys of key_xy_map, in key order.
        first = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1),
                 (-1, 2), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2),
                 (-1, 3), (0, 3), (1, 3), (2, 3), (3, 3), (4, 3),
                 (-2, 4), (-1, 4), (0, 4), (1, 4), (2, 4), (3, 4)]
        self.assertEqual(k.board()[:len(first)], first)
        self.assertEqual(k.BOARD_STEP, (5, 2))   # app/Lib.hs

    def test_five_boards_tile_without_overlap_or_gap(self):
        keys = k.lumatone()
        self.assertEqual(len(keys), 280)
        # Every row of the instrument is one unbroken run of keys.
        for y in {q[1] for q in keys}:
            xs = sorted(q[0] for q in keys if q[1] == y)
            self.assertEqual(xs, list(range(xs[0], xs[-1] + 1)))

    def test_adjacency_is_six_neighbours_either_reading(self):
        self.assertEqual(k.LUMATONE, k6.ADJACENCY["hex_a"])
        self.assertEqual(len(set(k.LUMATONE)), 6)
        # Reading y up and to the right gives the same neighbours.
        self.assertEqual({k.to_down(v) for v in k.LUMATONE}, set(k.LUMATONE))
        self.assertEqual(k.to_down(k.BOARD_STEP_UP), k.BOARD_STEP)
        # In half-key columns the six neighbours are the tool's:
        # (row, column) +-(0, 2), +-(1, 1), +-(1, -1).
        self.assertEqual({(y, 2 * x + y) for x, y in k.LUMATONE},
                         {(0, 2), (0, -2), (1, 1), (-1, -1), (1, -1),
                          (-1, 1)})


class TestFit(unittest.TestCase):
    def test_a_board_on_itself(self):
        f = k.fit(k.board(), k.BOARD_STEP)
        self.assertEqual((f["complete_octaves"], f["tones_on_keys"]),
                         (5, 280))
        up = [(x + y, -y) for x, y in k.board()]
        f = k.fit(up, k.BOARD_STEP_UP)
        self.assertEqual((f["complete_octaves"], f["tones_on_keys"],
                          f["reading"]), (5, 280, "up_right"))

    def test_one_key_along_a_row(self):
        # The longest row has 28 keys.
        keys = k.lumatone()
        longest = max(sum(q[1] == y for q in keys)
                      for y in {q[1] for q in keys})
        f = k.fit([(0, 0)], (1, 0))
        self.assertEqual(f["tones_on_keys"], min(longest, 17))

    def test_board_step(self):
        self.assertEqual(k.on_board_step((5, 2)), "down_right")
        self.assertEqual(k.on_board_step((7, -2)), "up_right")
        self.assertIsNone(k.on_board_step((2, 5)))


class TestScore(unittest.TestCase):
    def test_excess_is_kbd006s_hex_a(self):
        seeds = (1, 3, 5, 13, 17, 19)    # not a registered seed set
        top = k2.top_level(seeds)
        harmonics = k2.harmonics_of(top["points"])
        subs = k4.subset_points(seeds, top)
        for template in k5.enumerate_templates(top["points"], harmonics):
            r = k.score_template(seeds, top, harmonics, subs, template)
            if r:
                break
        r6 = k6.score_template(seeds, top, harmonics, subs, template)
        self.assertEqual(r["excess"], r6["excess_hex_a"])
        pos = k.positions_of(seeds, r["template"])
        table = k.window_table(seeds, top, pos, tuple(r["octave"]))
        self.assertEqual(sum(v["excess_pieces"]
                             for v in table["summary"].values()),
                         r["excess"])
        self.assertEqual(
            {kind: v["one_piece"] for kind, v in table["summary"].items()},
            r["one_piece"])


class TestReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not k.RESULTS.exists():
            raise unittest.SkipTest("no receipt on this ref")
        cls.r = json.loads(k.RESULTS.read_text())
        cls.r5 = json.loads(k5.RESULTS.read_text())
        cls.r6 = json.loads(k6.RESULTS.read_text())

    def test_voiding_checks(self):
        self.assertEqual(set(self.r["seedsets"]), set(k.SEEDSETS))
        for name, e in self.r["seedsets"].items():
            self.assertTrue(e["same_list_as_kbd005"])
            self.assertEqual(e["feasible_sha256"],
                             self.r5["seedsets"][name]["feasible_sha256"])
            self.assertTrue(e["same_winner_as_kbd006_hex_a"])
            old = self.r6["seedsets"][name]["winner_hex_a"]
            self.assertEqual(e["winner"]["template"], old["template"])
            self.assertEqual(e["winner"]["excess"], old["excess_hex_a"])

    def test_ranking(self):
        for e in self.r["seedsets"].values():
            keys = [k.rank_key(r) for r in e["top"]]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(e["top"][0]["template"], e["winner"]["template"])
            self.assertEqual(sum(e["excess_histogram"].values()),
                             e["feasible"])
            low = min(map(int, e["excess_histogram"]))
            self.assertEqual(low, e["winner"]["excess"])
            self.assertEqual(e["excess_histogram"][str(low)],
                             e["tied_at_lowest"])

    def test_listed_templates_rescore(self):
        for name, e in self.r["seedsets"].items():
            seeds = k.SEEDSETS[name]
            top = k2.top_level(seeds)
            harmonics = k2.harmonics_of(top["points"])
            subs = k4.subset_points(seeds, top)
            rows = e["top"][:3] + [v["row"] for v in e["references"].values()]
            if e["best_on_board_step"]:
                rows.append(e["best_on_board_step"]["row"])
            for row in rows:
                again = k.score_template(
                    seeds, top, harmonics, subs,
                    [tuple(t) for t in row["template"]])
                again = norm(k.with_fit(seeds, again))
                self.assertEqual(again, {key: row[key] for key in again})

    def test_references_are_the_earlier_keyboards(self):
        for name, e in self.r["seedsets"].items():
            seeds = k.SEEDSETS[name]
            ref = e["references"]
            self.assertEqual(
                k.positions_of(seeds, ref["kbd006_winner"]["row"]["template"]),
                self.r6["seedsets"][name]["winner_case"]["measure"]
                ["positions"])
            self.assertEqual(
                ref["kbd002"]["row"]["excess"],
                self.r6["seedsets"][name]["references"]["kbd002"]["row"]
                ["excess_hex_a"])

    def test_reported_results(self):
        # The numbers quoted in LOG.md, FINDINGS.md and G-049.
        want = {  # excess, one piece, tied, winner octaves, on step,
                  # best on step (rank, excess), KBD-002 (rank, excess,
                  # one piece, octaves), KBD-006 winner (rank, excess)
            "canonical": (128, 4, 16, 3, 376, (81, 182), (81, 182, 4, 4),
                          (27, 160)),
            "flagship": (96, 16, 4, 1, 575, (2, 96), (103, 132, 12, 2),
                         (73, 126)),
            "marcus": (126, 6, 4, 2, 128, (28, 210), (27, 210, 2, 2),
                       (5, 140)),
        }
        for name, (ex, one, tied, octs, step, bs, k2ref, k6ref) in \
                want.items():
            e = self.r["seedsets"][name]
            w = e["winner"]
            self.assertEqual((w["excess"], w["one_piece_total"]), (ex, one))
            self.assertEqual(e["tied_at_lowest"], tied)
            self.assertEqual(w["lumatone_fit"]["complete_octaves"], octs)
            self.assertEqual(e["on_board_step"], step)
            b = e["best_on_board_step"]
            self.assertEqual((b["rank"], b["row"]["excess"]), bs)
            self.assertEqual(b["row"]["lumatone_fit"]["complete_octaves"], 4)
            r = e["references"]["kbd002"]
            self.assertEqual((r["rank"], r["row"]["excess"],
                              r["row"]["one_piece_total"],
                              r["row"]["lumatone_fit"]["complete_octaves"]),
                             k2ref)
            r = e["references"]["kbd006_winner"]
            self.assertEqual((r["rank"], r["row"]["excess"]), k6ref)
        flag = self.r["seedsets"]["flagship"]
        tied = [t for t in flag["top"] if t["excess"] == 96]
        self.assertEqual(sorted(tuple(t["octave"]) for t in tied
                                if t["board_step"]), [(5, 2), (7, -2)])

    def test_winner_case_rederives(self):
        for name, e in self.r["seedsets"].items():
            seeds = k.SEEDSETS[name]
            self.assertEqual(norm(k.case_for_page(seeds, e["winner"])),
                             e["winner_case"])
            s = e["winner_case"]["windows"]["summary"]
            self.assertEqual({kind: v["one_piece"] for kind, v in s.items()},
                             e["winner"]["one_piece"])


if __name__ == "__main__":
    unittest.main()
