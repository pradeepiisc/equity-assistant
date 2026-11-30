"""tomorrow: the shared signals (an uptrend reclaim vs a reclaim under the 200-day line, a lost EMA50, a falling
trendline) and the buckets they put a stock in. Synthetic prices; no database, no network.

    python -m unittest tests.test_tomorrow -v
"""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from tracker import tomorrow as tm


def frame(closes: list[float]) -> tuple:
    idx = pd.bdate_range("2025-01-01", periods=len(closes))
    c = pd.DataFrame({"X": closes}, index=idx)
    return c, c * 1.01, c * 0.99, pd.DataFrame({"X": [1e5] * len(closes)}, index=idx)


def last(closes: list[float]) -> dict:
    ln = tm.lines(*frame(closes))
    return {k: bool(v[-1, 0]) for k, v in tm.flags(ln).items()}


def uptrend_then_dip(n_dip: int) -> list[float]:
    up = list(np.linspace(100, 200, 260))                  # a long rise: SMA50 over a rising SMA200
    dip = list(np.linspace(180, 172, n_dip))               # under SMA50 for n_dip sessions
    return up + dip + [215.0]                              # and back over it


def row(**kw) -> dict:
    base = {"sid": "X", "name": "X", "sym": "X", "held": True, "exited_on": None, "watch": False, "close": 100.0,
            "chg_pct": 1.0, "vol_x": 1.0, "clv": 0.5, "hi52": 120.0, "uptrend": True, "has200": True, "bars": 300,
            "trendline": None, "signals": [], "news": [],
            "lines": {"sma40": 98.0, "sma50": 97.0, "ema50": 97.5, "sma100": 95.0, "sma200": 90.0, "ema200": 91.0, "tl": None},
            "story": {"state": "intact", "reasons": [], "negative": [], "results_recent": False, "q": None}}
    base.update(kw)
    base["dist"] = {k: (None if v is None else round((base["close"] / v - 1) * 100, 1)) for k, v in base["lines"].items()}
    return base


def sig(key: str, ago: int = 0) -> dict:
    return {"key": key, "label": tm.LABEL[key], "ago": ago, "d": "2026-11-30", "crossed": {"up": [], "down": []}}


ST = {"signals": {"high52_again": {"med120": 5.3}, "uptrend_reclaim": {"med120": 2.1}, "early_turn": {"med120": -0.8}}}


class Signals(unittest.TestCase):
    def test_reclaim_in_uptrend(self):
        f = last(uptrend_then_dip(20))
        self.assertTrue(f["uptrend_reclaim"])
        self.assertFalse(f["early_turn"])

    def test_short_dip_is_a_dip_reclaim(self):
        f = last(uptrend_then_dip(5))
        self.assertTrue(f["dip_reclaim"])
        self.assertFalse(f["uptrend_reclaim"])

    def test_reclaim_under_the_200_day_line_is_an_early_turn(self):
        down = list(np.linspace(200, 100, 260)) + [95.0] * 20 + [112.0]
        f = last(down)
        self.assertTrue(f["early_turn"])
        self.assertFalse(f["uptrend_reclaim"])

    def test_lost_ema50(self):
        closes = list(np.linspace(100, 200, 260)) + [150.0]
        self.assertTrue(last(closes)["lost_ema50"])

    def test_falling_trendline_through_lower_highs(self):
        h = np.array([10, 11, 20, 11, 10, 9, 10, 11, 12, 16, 12, 11, 10, 9, 9, 9, 9, 9, 9, 9], float)
        line, pairs = tm.falling_trendline(h, w=2)
        self.assertEqual(pairs[-1], (2, 9))                # the two tops 20 → 16
        self.assertAlmostEqual(line[-1], 16 + (16 - 20) / 7 * (len(h) - 1 - 9))

    def test_rising_tops_give_no_line(self):
        h = np.array([10, 11, 16, 11, 10, 9, 10, 11, 12, 20, 12, 11, 10, 9, 9], float)
        line, _ = tm.falling_trendline(h, w=2)
        self.assertTrue(np.isnan(line[-1]))


class Buckets(unittest.TestCase):
    def test_uptrend_signal_is_a_buy_with_a_stop(self):
        r = tm.place(row(signals=[sig("uptrend_reclaim")]), ST)
        self.assertEqual((r["bucket"], r["action"]), ("buy", "Add"))
        self.assertIn("stop", r["next"][0])

    def test_exited_stock_is_a_buy_back(self):
        r = tm.place(row(held=False, exited_on="2026-11-20", signals=[sig("high52_again")]), ST)
        self.assertEqual(r["action"], "Buy back")

    def test_broken_story_blocks_a_buy(self):
        r = tm.place(row(signals=[sig("uptrend_reclaim")], story={"state": "broken", "reasons": ["x"], "negative": [],
                                                                  "results_recent": False, "q": None}), ST)
        self.assertNotEqual((r or {}).get("bucket"), "buy")

    def test_lost_ema50_with_weak_story_is_an_exit_review(self):
        r = tm.place(row(close=96.0, signals=[sig("lost_ema50")],
                         story={"state": "weakening", "reasons": ["margin down"], "negative": [], "results_recent": False,
                                "q": None}), ST)
        self.assertEqual((r["bucket"], r["action"]), ("exit", "Trim"))

    def test_lost_ema50_with_intact_story_over_200_is_caution(self):
        r = tm.place(row(close=96.0, signals=[sig("lost_ema50")]), ST)
        self.assertEqual(r["bucket"], "caution")

    def test_reclaim_under_200_is_early_with_the_confirming_level(self):
        r = tm.place(row(close=100.0, uptrend=False, signals=[sig("early_turn")],
                         lines={"sma40": 98.0, "sma50": 97.0, "ema50": 99.0, "sma100": 105.0, "sma200": 120.0,
                                "ema200": 118.0, "tl": None}), ST)
        self.assertEqual(r["bucket"], "early")
        self.assertTrue(any("EMA200" in n for n in r["next"]))

    def test_fresh_filing_without_a_price_signal_is_news(self):
        n = {"kind": "acquisition", "title": "Acquisition of 80% of Y", "filed_at": "2026-11-27T20:20", "summary": "",
             "url": None, "fresh": True}
        r = tm.place(row(close=96.0, news=[n]), ST)
        self.assertEqual(r["bucket"], "news")

    def test_nothing_happened_is_left_out(self):
        self.assertIsNone(tm.place(row(), ST))


if __name__ == "__main__":
    unittest.main()
