"""breakouts: the signal, the stage of a breakout day by day, the "N-month high" label and the live check.
Synthetic prices; an in-memory database; no network.

    python -m unittest tests.test_breakouts -v
"""
from __future__ import annotations

import sqlite3
import unittest

import numpy as np
import pandas as pd

from tracker import breakouts as B


def panel(days: int = 200, jump_at: int = 190, jump: float = 0.10, base_high: float = 104.0) -> dict:
    """Three stocks: A trades in a 96–104 range then jumps 10% on 20× value at `jump_at`; B never moves; C jumps from
    far below its old high (a spike, not a breakout)."""
    idx = pd.bdate_range("2026-01-01", periods=days)
    rng = np.random.default_rng(0)
    c = {"A": 100 + 2 * np.sin(np.arange(days) / 3), "B": np.full(days, 50.0), "C": np.full(days, 60.0)}
    c["C"][95:105] = 100.0                            # an old high (inside 120 sessions) C stays far under
    c["A"][jump_at:] = c["A"][jump_at - 1] * (1 + jump)
    c["C"][jump_at:] = 60 * 1.10
    C = pd.DataFrame(c, index=idx)
    H, L = C * 1.005, C * 0.995
    H.loc[idx[:jump_at], "A"] = np.minimum(H.loc[idx[:jump_at], "A"], base_high)
    O = C.shift(1).fillna(C)
    V = pd.DataFrame(1e6, index=idx, columns=C.columns) * (1 + 0.01 * rng.random((days, 3)))
    V.iloc[jump_at] = 2e7
    return {"open": O, "high": H, "low": L, "close": C, "volume": V, "turnover": V * C,
            "series": pd.DataFrame("EQ", index=idx, columns=C.columns)}


class SignalTest(unittest.TestCase):
    def test_breakout_and_spike(self):
        F = B.frames(panel())
        t = 190
        self.assertTrue(F["brk"].iloc[t]["A"])
        self.assertFalse(F["brk"].iloc[t]["B"])
        self.assertFalse(F["ign"].iloc[t]["B"])
        self.assertTrue(F["spike"].iloc[t]["C"])     # +10% on 20× value but 34% under its 120-day high
        self.assertFalse(F["brk"].iloc[t]["C"])
        self.assertEqual(int(F["brk"]["A"].sum()), 1)

    def test_close_within_2pct_of_the_old_high_counts(self):
        """Parag Milk 18 Dec 2026: high ₹399.5 over the ₹393.9 top, close ₹393.0 just under it."""
        p = panel(jump=0.05, base_high=104.0)
        p["high"].iloc[190, 0] = 106.0
        p["close"].iloc[190, 0] = 103.5
        p["low"].iloc[190, 0] = 98.0
        p["close"].iloc[189, 0] = 98.5
        F = B.frames(p)
        self.assertTrue(F["brk"].iloc[190]["A"])


class StageTest(unittest.TestCase):
    H0, L0 = 110.0, 100.0                             # breakout day: midpoint 105, low 100, close 108

    def st(self, closes):
        c = np.array([98.0, 108.0] + closes)
        return B.stage(c, self.H0, self.L0, 1, len(c) - 1)

    def test_stages(self):
        self.assertEqual(self.st([]), "breakout")
        self.assertEqual(self.st([106.0]), "pullback")             # first down close, holds 105
        self.assertEqual(self.st([110.0, 107.0]), "pullback")      # up first, then the first down close
        self.assertEqual(self.st([106.0, 107.0]), "holding")       # the pullback was yesterday
        self.assertEqual(self.st([104.0]), "weak")                 # first down close lost the midpoint
        self.assertEqual(self.st([115.0, 125.0]), "extended")      # 15%+ over 108
        self.assertEqual(self.st([99.0, 109.0]), "failed")         # a close under the breakout low ends it

    def test_first_pullback_only_counts_within_5_sessions(self):
        c = np.array([98.0, 108.0, 109, 110, 111, 112, 113, 112.0])
        self.assertIsNone(B.first_pullback(c, self.H0, self.L0, 1, 7))
        self.assertEqual(B.first_pullback(c[:7].tolist() + [112.0], self.H0, self.L0, 1, 6), None)


class LabelTest(unittest.TestCase):
    def test_months_since_a_higher_high(self):
        idx = pd.bdate_range("2026-01-01", periods=250)
        h = np.full(250, 90.0)
        h[5] = 120.0                                   # 8 Jan; session 249 is 14 Dec
        lab, then = B.since_label(h, idx, 249, 110.0)
        self.assertEqual(lab, "11-month high")
        self.assertEqual(then, idx[5].date().isoformat())
        lab, then = B.since_label(h, idx, 249, 130.0)
        self.assertIn("all data", lab)
        self.assertIsNone(then)


def db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript("""
        CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT);
        CREATE TABLE events (id INTEGER PRIMARY KEY, sid TEXT, ts TEXT, d TEXT, kind TEXT, type TEXT, severity TEXT,
          title TEXT, detail TEXT, value_cr REAL, url TEXT, source TEXT, data TEXT, backfill INT, dedupe TEXT UNIQUE, created_at TEXT);
        CREATE TABLE holdings (account TEXT, isin TEXT, sid TEXT, quantity REAL, last_price REAL);
        CREATE TABLE stocks (sid TEXT, nse_symbol TEXT, name TEXT, in_portfolio INT, in_watchlist INT, in_notes INT,
          exited_on TEXT, is_sme INT);
        CREATE TABLE valuations (id INTEGER PRIMARY KEY, sid TEXT, created_at TEXT, memo TEXT);
        CREATE TABLE corp_actions (exch TEXT, code TEXT, ex_date TEXT, purpose TEXT, factor REAL, source TEXT);
        CREATE TABLE intraday_wide (sym TEXT, d TEXT, hhmm TEXT, ltp REAL, prev_close REAL, volume REAL, value REAL,
          isin TEXT, kind TEXT);
    """)
    c.executemany("INSERT INTO stocks VALUES(?,?,?,?,?,?,?,?)", [
        ("A1", "A", "Alpha", 1, 0, 0, None, 0), ("B1", "B", "Beta", 1, 0, 0, None, 0), ("C1", "C", "Gamma", 0, 1, 0, None, 0)])
    c.executemany("INSERT INTO holdings VALUES(?,?,?,?,?)", [
        ("X", "i1", "A1", 1, 400.0), ("X", "i2", "B1", 1, 99_600.0)])   # A 0.4%, B 99.6% of the portfolio
    return c


class CardTest(unittest.TestCase):
    def test_followed_weight_and_scan(self):
        c = db()
        fol = B.followed(c)
        self.assertEqual(fol["A"]["who"], "held")
        self.assertAlmostEqual(fol["A"]["weight"], 0.004)
        self.assertEqual(fol["C"]["who"], "watch")
        card = B.scan(c, panel(days=193))             # three sessions after the jump
        self.assertEqual([r["sym"] for r in card["rows"]], ["A"])
        self.assertEqual(card["rows"][0]["day_n"], 3)
        self.assertEqual([r["sym"] for r in card["spikes"]], ["C"])

    def test_heavy_holding_left_out(self):
        c = db()
        c.execute("UPDATE holdings SET quantity=1000 WHERE sid='A1'")     # now A is 80% of the portfolio
        self.assertEqual(B.scan(c, panel(days=193))["rows"], [])

    def test_live_breaking_and_alert_once(self):
        c = db()
        p = panel(days=150, jump_at=149, jump=0.0)
        F = B.frames(p)
        F.update(V=p["volume"], S=p["series"])
        lv = B.levels(F, len(F["C"]) - 1)
        as_of = F["C"].index[-1].date().isoformat()
        B.kv_set(c, B.KV_LEVELS, {"as_of": as_of, "levels": lv})
        d = "2099-01-02"
        hi_a = lv["A"][0]
        c.executemany("INSERT INTO intraday_wide VALUES(?,?,?,?,?,?,?,?,?)", [
            ("A", d, "10:00", hi_a * 1.02, hi_a * 1.02 / 1.07, 4e6, 0, None, "grid"),     # +7%, 4M by 10:00 ≈ 27× pace
            ("B", d, "10:00", 56.0, 50.0, 4e6, 0, None, "grid"),                         # B is a big holding
            ("C", d, "10:00", 66.0, 60.0, 4e6, 0, None, "grid")])                        # C under its old high
        self.assertEqual(B.live_alerts(c, f"{d}T10:00:05+05:30"), 1)
        self.assertEqual(B.live_alerts(c, f"{d}T10:05:05+05:30"), 0)                     # once a day
        e = c.execute("SELECT sid, type, severity FROM events").fetchone()
        self.assertEqual(tuple(e), ("A1", "breakout_live", "high"))
        c.execute("INSERT INTO corp_actions VALUES('NSE','A',?,'SPLIT',0.5,'t')", (d,))
        self.assertEqual(B.breaking(c, d, "10:00", [("A", hi_a * 1.02, hi_a, 4e6)], lv, B.followed(c)), [])


if __name__ == "__main__":
    unittest.main()
