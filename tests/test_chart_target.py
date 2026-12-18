import unittest

import numpy as np

from swing import chart_target as CT


def arrays(close, sma20, sma50, high=None):
    n = len(close)
    f = lambda v: np.array(v, dtype=float).reshape(n, 1)          # noqa: E731
    return {"open": f(close), "high": f(high or close), "close": f(close), "sma20": f(sma20), "sma50": f(sma50)}


class ChartTarget(unittest.TestCase):
    def test_nearest_level_above_rule_and_close(self):
        n = 10
        P = arrays([100] * n, [105] * n, [110] * n)
        px, lvl = CT.chart_limit(P, n - 1, 0, 100.0, 101.0)
        self.assertEqual(lvl, "20 DMA")
        self.assertAlmostEqual(px, 104.79, 2)                     # 0.2% under 105, on the 0.01 tick

    def test_no_level_keeps_rule(self):
        n = 10
        P = arrays([100] * n, [90] * n, [95] * n)
        self.assertEqual(CT.chart_limit(P, n - 1, 0, 100.0, 101.0), (101.0, "rule"))

    def test_level_above_cap_ignored_and_never_below_rule(self):
        n = 10
        P = arrays([100] * n, [150] * n, [90] * n)
        self.assertEqual(CT.chart_limit(P, n - 1, 0, 100.0, 101.0)[1], "rule")

    def test_pivot_needs_sessions_after_it(self):
        hi = [100] * 12
        hi[8] = 120                                               # t=11 → 3 sessions after: counts
        P = arrays([100] * 12, [0] * 12, [0] * 12, hi)
        self.assertIn(("swing high", 120.0), CT.levels(P, 11, 0))
        self.assertNotIn(("swing high", 120.0), CT.levels(P, 10, 0))   # only 2 sessions after: no look-ahead


if __name__ == "__main__":
    unittest.main()
