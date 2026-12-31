"""ff_mood / ff_mood_validate: FF feed parsing, our measures, the date split, the implied count, labels, the card strip.
Synthetic data; no network, no tracker database (an in-memory SQLite).

    python -m unittest tests.test_ff_mood -v
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from tracker import breadth as br
from tracker import ff_mood as fm
from tracker import ff_mood_validate as fv

IST0 = 1798655400000          # 31 Dec 2026 00:00 IST in epoch ms


def ms(k: int) -> int:
    return IST0 - k * 86400000


def feeds() -> dict:
    pts = [{"time": ms(2), "belowPct": 60.0}, {"time": ms(1), "belowPct": 66.0}, {"time": ms(0), "belowPct": 66.125}]
    widget = lambda key, vals: {"timeSeriesData": [{"time": ms(i), "values": {key: v}} for i, v in vals]}
    return {
        "mood": {"score": "66.125", "classification": "Bull Market", "points": pts},
        "rsi": {"score": "21.5", "classification": "Extreme Weak",
                "points": [{"time": ms(1), "abovePct": 30.0}, {"time": ms(0), "abovePct": 21.5}]},
        "breadth": {"data": [{"time": ms(0), "date": "31 Dec 2026", "up 3%+ today": 211, "5%+ today": 64,
                              "10%+ today": 12, "20%+ today": 0, "down 3%+ today": 87, "down 5%+ today": 19,
                              "down 10%+ today": 3, "down 20%+ today": 1}]},
        "breadth-below-200dma": widget("% below 200 dma", [(0, 66.125)]),
        "breadth-52w-high-low": {"timeSeriesData": [{"time": ms(0), "values": {"high": 31, "low": 205}}]},
        "monthly-trade-nifty500": {"timeSeriesData": [{"time": 1796063400000,
                                                       "values": {"Monthly Traded Volume in K cr": 3.5, "Moving Avg": 3.75}}]},
    }


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT)")
    fm.ensure(conn)
    return conn


class ParseTest(unittest.TestCase):
    def test_days_are_ist_dates(self):
        self.assertEqual(fm._day(IST0), "2026-12-31")

    def test_metrics_and_latest_label(self):
        rows, facts = fm.parse(feeds())
        by = {(r["d"], r["metric"]): r for r in rows}
        self.assertEqual(by[("2026-12-31", "mood")]["value"], 66.125)
        self.assertEqual(by[("2026-12-31", "mood")]["label"], "Bull Market")
        self.assertIsNone(by[("2026-12-30", "mood")]["label"])            # FF labels only its latest day
        self.assertEqual(by[("2026-12-31", "rsi")]["label"], "Extreme Weak")
        self.assertEqual(by[("2026-12-31", "up3")]["value"], 211)
        self.assertEqual(by[("2026-12-31", "dn20")]["value"], 1)
        self.assertEqual(by[("2026-12-31", "below200")]["value"], 66.125)
        self.assertEqual(by[("2026-12-31", "lo52")]["value"], 205)
        self.assertEqual(by[("2026-12-01", "trade_ma")]["value"], 3.75)
        self.assertEqual(facts["mood"]["label"], "Bull Market")

    def test_store_keeps_a_stated_label(self):
        conn = db()
        rows, _ = fm.parse(feeds())
        fm.store(conn, rows)
        later = [dict(r, label=None, value=r["value"] + 1) if r["metric"] == "mood" else r for r in rows]
        fm.store(conn, later)
        r = conn.execute("SELECT value, label FROM ff_mood_daily WHERE d='2026-12-31' AND metric='mood'").fetchone()
        self.assertAlmostEqual(r["value"], 67.125)
        self.assertEqual(r["label"], "Bull Market")

    def test_load_dir_takes_the_feed_not_its_namesakes(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "breadth-2027-01-01.json.gz").write_bytes(gzip.compress(json.dumps({"data": [1]}).encode()))
            (t / "breadth-52w-high-low-2027-01-01.json.gz").write_bytes(gzip.compress(b'{"x": 2}'))
            (t / "breadth-below-50dma-2027-01-01.json").write_text('{"y": 3}')
            got = fm.load_dir(t)
            self.assertEqual(got["breadth"], {"data": [1]})
            self.assertEqual(got["breadth-52w-high-low"], {"x": 2})
            self.assertEqual(got["breadth-below-50dma"], {"y": 3})

    def test_login_needed_is_an_event_not_a_crash(self):
        conn = db()
        with mock.patch.object(fm, "fetch", side_effect=fm.LoginNeeded("no cookie file")), \
                mock.patch("tracker.ff_client.login_needed_event") as ev:
            res = fm.run(conn)
        self.assertFalse(res["ok"])
        ev.assert_called_once()
        self.assertEqual(ev.call_args.args[1], "Market Mood")


class LabelTest(unittest.TestCase):
    def test_bands_from_ffs_page(self):
        self.assertEqual([fm.band(v) for v in (0, 24.99, 25, 49.9, 50, 74.9, 75, 100)],
                         ["Extreme Weak", "Extreme Weak", "Weak", "Weak", "Strong", "Strong", "Extreme Strong", "Extreme Strong"])
        self.assertIsNone(fm.band(None))

    def test_mood_rule_both_readings(self):
        below = {"kind": "below", "lo": 35, "hi": 65}
        self.assertEqual(fm.mood_label(66.125, below), "Bull Market")       # the contrarian reading
        self.assertEqual(fm.mood_label(50, below), "Dull Market")
        self.assertEqual(fm.mood_label(20, below), "Bear Market")
        self.assertEqual(fm.mood_label(66.125, {"kind": "above", "lo": 35, "hi": 65}), "Bear Market")

    def test_mood_rules_pick_the_reading_that_agrees(self):
        conn = db()
        fm.store(conn, [{"d": "2026-12-31", "metric": "mood", "value": 66.125, "label": "Bull Market"}])
        r = fv.mood_rules(conn)
        self.assertEqual(r["labelled_days"], 1)
        self.assertEqual(r["rule"]["kind"], "below")
        self.assertFalse(r["enough"])


def panel(days: int = 260, n: int = 40) -> dict:
    """n stocks: the first half rise 0.5 % a day, the second half fall; series EQ, market caps 100 … 4,000 cr."""
    idx = pd.bdate_range("2025-01-01", periods=days)
    cols = [f"S{k}" for k in range(n)]
    C = pd.DataFrame({c: 100 * np.cumprod(np.full(days, 1.005 if k < n // 2 else 0.995)) for k, c in enumerate(cols)},
                     index=idx)
    S = pd.DataFrame("EQ", index=idx, columns=cols)
    MC = pd.DataFrame({c: np.full(days, 100.0 * (k + 1)) for k, c in enumerate(cols)}, index=idx)
    return {"C": C, "H": C * 1.01, "L": C * 0.99, "raw": C, "S": S, "T": C * 1e6, "MC": MC}


class MeasureTest(unittest.TestCase):
    def test_ema_and_share_below(self):
        M = panel()
        U = fm.universe(M, "eq")
        s = fm.pct_below(M["C"], U, fm.moving(M["C"], 20, "ema", 1))
        self.assertAlmostEqual(s.iloc[-1], 50.0)
        sma = fm.moving(M["C"], 20, "sma", 20)
        self.assertTrue(sma.iloc[:19].isna().all().all())

    def test_market_cap_universe(self):
        M = panel()
        U = fm.universe(M, "eq_mc500")
        self.assertEqual(int(U.iloc[-1].sum()), 36)                        # caps 500 … 4,000 cr

    def test_listed_universe_leaves_out_permitted(self):
        M = panel()
        M["PERM"] = pd.DataFrame(False, index=M["C"].index, columns=M["C"].columns)
        M["PERM"].iloc[-10:, :5] = True                                    # five stocks become 'Permitted' late on
        U = fm.universe(M, "eq_listed")
        self.assertEqual(int(U.iloc[0].sum()), 40)
        self.assertEqual(int(U.iloc[-1].sum()), 35)
        self.assertEqual(int(fm.universe(M, "eq").iloc[-1].sum()), 40)

    def test_rsi_extremes(self):
        M = panel()
        R = fm.rsi(M["C"], 14)
        self.assertGreater(R["S0"].iloc[-1], 99)                            # only rises
        self.assertLess(R["S39"].iloc[-1], 1)                               # only falls
        self.assertAlmostEqual(fm.pct_rsi_above(R, fm.universe(M, "eq"), 50).iloc[-1], 50.0)

    def test_52_week_and_moves(self):
        M = panel()
        hi, lo = fm.hl52(M, 250, "close")
        self.assertEqual(int(hi.iloc[-1].sum()), 20)
        self.assertEqual(int(lo.iloc[-1].sum()), 20)
        mv = fm.day_moves(M["C"])
        self.assertAlmostEqual(mv["S0"].iloc[-1], 0.5)

    def test_measures_and_rebuild_and_strip(self):
        M = panel()
        conn = db()
        conn.execute("INSERT INTO kv VALUES('market_breadth', '{}', '')")
        with mock.patch.object(fm, "nifty500", return_value=["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9",
                                                                "S30", "S31"]):
            res = fm.rebuild(conn, M, dict(fm.DEFAULT_DEFS, dma={"universe": "eq", "kind": "ema", "minp": 1},
                                           rsi={"universe": "eq", "n": 14, "method": "wilder", "level": 50},
                                           obos={"universe": "eq", "n": 14, "method": "wilder", "lo": 30, "hi": 70},
                                           hl52={"universe": "eq", "window": 250, "src": "close"},
                                           moves={"universe": "eq"}))
        self.assertEqual(res["last"], M["C"].index[-1].date().isoformat())
        self.assertIsNone(conn.execute("SELECT v FROM kv WHERE k='market_breadth'").fetchone())   # card rebuilt next read
        fm.store(conn, [{"d": res["last"], "metric": "mood", "value": 49.0, "label": "Dull Market"},
                        {"d": res["last"], "metric": "rsi", "value": 51.0, "label": "Strong"}])
        st = fm.strip(conn)
        self.assertEqual(st["ours"]["score"], 50.0)
        self.assertEqual(st["ours"]["label"], "Dull Market")
        self.assertEqual(st["ff"]["label"], "Dull Market")
        self.assertEqual(st["gap"], 1.0)
        self.assertEqual(st["ff"]["band"], "Strong")
        rows = fm.chart_rows(conn, [res["last"]])
        self.assertEqual(rows[res["last"]]["m50"], 0.5)


class ValidateTest(unittest.TestCase):
    def test_split_by_date_not_hash(self):
        idx = pd.bdate_range("2026-01-01", periods=100)
        fit, held = fv.split(idx[::-1])
        self.assertEqual(len(fit), 75)
        self.assertLess(fit.max(), held.min())

    def test_err_counts_within_2pt_of_universe(self):
        idx = pd.bdate_range("2026-01-01", periods=4)
        ours, ff = pd.Series([100, 110, 130, 100.0], idx), pd.Series([100, 100, 100, 100.0], idx)
        e = fv.err(ours, ff, idx, denom=pd.Series(1000, idx))
        self.assertEqual(e["within2"], 75.0)                               # 30 of 1,000 is 3 pt
        self.assertAlmostEqual(e["mae"], 10.0)

    def test_implied_count(self):
        idx = pd.bdate_range("2026-01-01", periods=3)
        n = 1776
        FF = {f"below{w}": pd.Series([round(k / n * 100, 4) for k in ks], idx)
              for w, ks in ((20, (1325, 1100, 900)), (50, (1305, 1001, 777)), (200, (1198, 1111, 1013)))}
        got = fv.implied_count(FF, 1000, 4000)
        self.assertTrue((got == n).all())


class BacktestZTest(unittest.TestCase):
    def test_given_regime_equals_the_default(self):
        idx = pd.bdate_range("2025-01-01", periods=200)
        rng = np.random.default_rng(3)
        C = pd.DataFrame(100 * np.cumprod(1 + rng.normal(0.001, 0.02, (200, 20)), axis=0), index=idx,
                         columns=[f"S{k}" for k in range(20)])
        F = br.frame(C)
        a = br.backtest(F, window=120)
        b = br.backtest(F, window=120, z=br.regimes(F["above50"]))
        self.assertEqual(a, b)
        c = br.backtest(F, window=120, z=pd.Series(1.0, index=F.index))
        self.assertEqual(c["book"]["exposure"], 100)


if __name__ == "__main__":
    unittest.main()
