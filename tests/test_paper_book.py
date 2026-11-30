"""
The swing paper book (swing/live.py paper_book): every GTT in the evening plan treated as placed, filled by the
day's low, sold by the plan's rule, charges included — beside your recorded book in the weekly review
(tracker/review.py swing_books). Synthetic panels and temp folders only.

    python -m unittest tests.test_paper_book -v
"""
from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import ExitStack
from datetime import date
from pathlib import Path
from unittest import mock

from swing import engine as E
from tests import fixtures as fx
from tracker import review

D = fx.D


class PaperBook(unittest.TestCase):
    """Friday's plan has one GTT (KTK); Monday's low runs through it; you record nothing."""

    def setUp(self):
        from swing import live
        self.live = live
        self.c = fx.uptrend(260, 300.0, 0.002, [-0.03, -0.03, -0.03])
        self.n = len(self.c)
        self.other = fx.uptrend(self.n, 200.0, 0.002)
        full = fx.swing_panel({"KTK": self.c, "OTH": self.other}, date(2026, 11, 30))
        self.book = live.new_book("2026-11-30", capital=500000, slots=5)
        self.w = fx.SwingWorld(fx.truncate(full, self.n - 1), ["KTK", "OTH"], self.book)
        p0 = self.w.plan()
        self.w.save_plan(p0)
        self.trig = p0["buys"][0]["trigger"]
        self.filled = fx.swing_panel({"KTK": self.c, "OTH": self.other}, date(2026, 11, 30),
                                     lows={"KTK": {self.n - 1: self.trig * 0.99}})

    def tearDown(self):
        self.w.close()

    def paper(self, panel=None):
        if panel is not None:
            self.w.panel = panel
        return self.live.paper_book(self.book, self.live.replay(self.book))

    def test_the_rule_buys_what_you_did_not_record(self):
        p = self.paper(self.filled)
        self.assertEqual([(o["sym"], o["qty"], o["buy"]) for o in p["open"]], [("KTK", 214, D)])
        self.assertAlmostEqual(p["open"][0]["entry"], self.trig, delta=0.05)        # the engine's unrounded trigger
        self.assertEqual(self.w.plan(self.filled)["book"]["free"], 5)               # your book: nothing bought

    def test_it_sells_by_the_plan_s_rule_net_of_charges(self):
        up = self.c + [self.c[-1] * 1.05]
        panel = fx.swing_panel({"KTK": up, "OTH": fx.uptrend(len(up), 200.0)}, date(2026, 12, 1),
                               lows={"KTK": {self.n - 1: self.trig * 0.99}})
        panel["open"].iloc[-1, 0] = self.c[-1] * 1.05                               # Tuesday opens above the +4% limit
        p = self.paper(panel)
        self.assertEqual([t["sym"] for t in p["trades"]], ["KTK"])
        t = p["trades"][0]
        cost = t["qty"] * t["entry"] + E.buy_cost(t["qty"] * t["entry"])
        proceeds = t["qty"] * t["exit"] - E.sell_cost(t["qty"] * t["exit"])
        self.assertAlmostEqual(t["pnl"], proceeds - cost, delta=1.0)        # from 2-dp prices
        self.assertGreater(t["pnl"], 0)
        self.assertAlmostEqual(p["equity"], 500_000 + t["pnl"], delta=1)
        self.assertEqual(p["open"], [])

    def test_your_corrections_do_not_move_the_paper_book(self):
        before = self.paper(self.filled)
        self.book["corrections"].append({"kind": "bought", "sym": "KTK", "date": D, "qty": 100, "price": self.trig * 1.02})
        after = self.paper(self.filled)
        self.assertEqual(before["open"], after["open"])
        self.assertEqual(before["equity"], after["equity"])

    def test_the_baseline_index_return_is_from_the_session_before_the_start(self):
        p = self.paper(self.filled)
        self.assertIsNotNone(p["index_ret"])
        self.assertEqual(p["data_day"], D)
        self.assertEqual(p["curve"][-1][0], D)

    def _evening(self, **patch):
        self.w.panel = self.filled
        self.live.save_book(self.book)
        with ExitStack() as es:
            es.enter_context(mock.patch.object(self.live, "ensure_data",
                                               lambda log=print: {"latest": date(2026, 11, 30), "waiting": False}))
            es.enter_context(mock.patch.object(self.live, "ROOT", self.live.MD.parent))     # plan.md's path in the log line
            for k, v in patch.items():
                es.enter_context(mock.patch.object(self.live, k, v))
            return self.live.evening(force=True, quiet=True, log=lambda *a: None)

    def test_the_evening_run_writes_the_paper_file(self):
        self._evening()
        js = json.loads(self.live.PAPER.read_text())
        self.assertEqual([o["sym"] for o in js["open"]], ["KTK"])
        self.assertFalse(self.live.PAPER.with_suffix(".json.tmp").exists())

    def test_a_paper_failure_never_stops_the_plan(self):
        boom = mock.Mock(side_effect=RuntimeError("panel broke"))
        plan = self._evening(paper_book=boom)
        self.assertTrue((self.live.PLANS / f"plan_{plan['plan_for']}.json").exists())
        self.assertFalse(self.live.PAPER.exists())


class InTheReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "plans").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, data_day, equity, closed=(), sells=()):
        (self.d / "plans" / f"plan_{data_day}x.json").write_text(json.dumps(
            {"plan_for": data_day, "data_day": data_day, "book": {"capital": 500000, "slots": 5, "start": "2026-11-30",
                                                                "equity": equity, "max_dd": -0.01},
             "closed": list(closed), "sells": list(sells)}))

    def paper(self, data_day, trades, equity, curve):
        (self.d / "paper.json").write_text(json.dumps(
            {"start": "2026-11-30", "data_day": data_day, "capital": 500000.0, "slots": 5, "equity": equity,
             "max_dd": -0.02, "curve": curve, "trades": trades, "open": [], "index_ret": 0.012}))

    def test_paper_and_yours_side_by_side_with_n_and_a_baseline(self):
        t = [{"sym": "A", "pnl": 3000.0}, {"sym": "B", "pnl": -1000.0}]
        self.paper("2026-12-08", t, 502000.0, [["2026-12-04", 501000.0], ["2026-12-08", 502000.0]])
        self.plan("2026-12-04", 500500.0)
        self.plan("2026-12-08", 501000.0, closed=[{"sym": "A", "pnl": 1000.0}])
        sb = review.swing_books("2026-12-08", self.d)
        self.assertEqual((sb["paper"]["closed"], sb["paper"]["won"], sb["paper"]["pnl"]), (2, 1, 2000.0))
        self.assertAlmostEqual(sb["paper"]["ret"], 0.004)
        self.assertEqual((sb["real"]["closed"], sb["real"]["equity"]), (1, 501000.0))
        self.assertEqual([w["week_to"] for w in sb["weeks"]], ["2026-12-04", "2026-12-08"])
        self.assertEqual(sb["weeks"][0]["real"], 500500.0)
        md = "\n".join(review._books_md(sb))
        self.assertIn("the rule followed exactly (paper)", md)
        self.assertIn("+1.20%", md)                                   # the index baseline
        self.assertIn("n = 2 closed paper trades: too few", md)
        self.assertEqual(sb["flags"], [])

    def test_no_paper_file_is_a_flag_not_an_error(self):
        self.plan("2026-11-30", 500000.0)
        sb = review.swing_books("2026-11-30", self.d)
        self.assertIsNone(sb["paper"])
        self.assertEqual([f["check"] for f in sb["flags"]], ["paper_book_missing"])
        self.assertIn("yours, as recorded", "\n".join(review._books_md(sb)))

    def test_a_stale_paper_book_is_flagged(self):
        self.paper("2026-12-04", [], 500000.0, [["2026-12-04", 500000.0]])
        self.plan("2026-12-08", 500000.0)
        self.assertEqual([f["check"] for f in review.swing_books("2026-12-08", self.d)["flags"]], ["paper_book_stale"])

    def test_a_broken_swing_folder_never_stops_the_review(self):
        db = fx.Scratch()
        try:
            with mock.patch.object(review, "swing_books", side_effect=ValueError("bad json")):
                out = review.run_review(db.conn, D)
            self.assertIn("paper_book_error", [f["check"] for f in out["flags"]])
            self.assertIn("# Tracker review", review.markdown(out))
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
