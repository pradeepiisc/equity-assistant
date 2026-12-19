"""breadth: green / red counts, % above DMA50, the regime with its confirmation, washout days and the back-test.
Synthetic prices; no database, no network.

    python -m unittest tests.test_breadth -v
"""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from tracker import breadth as br


def closes(n_up: int, n_down: int, days: int = 120, turn: int | None = None) -> pd.DataFrame:
    """n_up stocks rising 1% a day and n_down falling 1% a day; after `turn` every stock reverses."""
    idx = pd.bdate_range("2025-01-01", periods=days)
    cols = {}
    for k in range(n_up + n_down):
        r = np.full(days, 0.01 if k < n_up else -0.01)
        if turn is not None:
            r[turn:] = -r[turn:]
        r[0] = 0
        cols[f"S{k}"] = 100 * np.cumprod(1 + r)
    return pd.DataFrame(cols, index=idx)


class RegimeTest(unittest.TestCase):
    def test_thresholds_and_confirmation(self):
        s = pd.Series([0.5, 0.7, 0.5, 0.7, 0.7, 0.3, 0.3, np.nan, 0.3])
        self.assertEqual(br.regimes(s, 0.4, 0.6, 2).tolist(), [0, 0, 0, 0, 1, 1, -1, -1, -1])
        self.assertEqual(br.regimes(s, 0.4, 0.6, 1).tolist(), [0, 1, 0, 1, 1, -1, -1, -1, -1])

    def test_nan_before_the_first_reading(self):
        z = br.regimes(pd.Series([np.nan, np.nan, 0.65]), 0.4, 0.6, 2)
        self.assertTrue(z.iloc[:2].isna().all())
        self.assertEqual(z.iloc[2], 1)


class FrameTest(unittest.TestCase):
    def test_counts_breadth_and_regime(self):
        F = br.frame(closes(14, 6))
        last = F.iloc[-1]
        self.assertEqual((last.green, last.red, last.n), (14, 6, 20))
        self.assertAlmostEqual(last.net, 0.4)
        self.assertAlmostEqual(last.above50, 0.7)
        self.assertEqual(last.regime, 1)
        self.assertTrue(F["above50"].iloc[:48].isna().all())   # DMA50 needs 50 closes (day 0 has no return: dropped)

    def test_broad_reversal_turns_to_hold_cash_and_marks_washouts(self):
        C = closes(18, 2, turn=80)
        F = br.frame(C)
        before, at = C.index[79], C.index[80]
        self.assertEqual(F.loc[before, "regime"], 1)
        self.assertFalse(F.loc[before, "washout"])
        self.assertTrue(F.loc[at, "washout"])                     # 18 of 20 red
        self.assertEqual(F["regime"].iloc[-1], -1)

    def test_bad_prints_are_not_moves(self):
        C = closes(20, 0)
        C.iat[60, 0] = C.iat[60, 0] * 3
        self.assertEqual(br.frame(C).loc[C.index[60], "green"], 19)


class BacktestTest(unittest.TestCase):
    def test_book_avoids_the_fall(self):
        bt = br.backtest(br.frame(closes(18, 2, days=160, turn=100)))
        self.assertEqual(set(bt["regimes"]), {"Deploy", "Hold", "Hold cash"})
        self.assertGreater(bt["book"]["mdd"], bt["invested"]["mdd"])
        self.assertGreater(bt["regimes"]["Deploy"]["days"], 0)
        self.assertGreater(bt["regimes"]["Hold cash"]["days"], 0)


if __name__ == "__main__":
    unittest.main()
