"""portfolio_history: positions walked back from a Kite save (T1 buys, the day's sells), forward from nothing, a split,
an IPO allotment, and the day's return net of money added. Synthetic tradebooks and bhavcopies in a temp folder.

    python -m unittest tests.test_portfolio_history -v
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from tracker import db, portfolio_history as ph, prices

DAYS = [date(2026, 3, 2) + timedelta(days=i) for i in range(5)]           # Mon–Fri
TB_COLS = ["symbol", "isin", "trade_date", "exchange", "segment", "series", "trade_type", "auction", "quantity",
           "price", "trade_id", "order_id", "order_execution_time"]
A, B, C = "INE000A01011", "INE000B01011", "INE000C01011"


class Env:
    """closes: isin → five closes (None = not listed yet); trades: account → [(day index, isin, side, qty, price)];
    saves: account → {"day": day index, "holdings": {isin: Kite quantity}, "net": {isin: (net qty, avg price)}}."""

    def __init__(self, closes, trades, saves=None):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        raw, tb, pf = root / "raw", root / "tradebook", root / "portfolio"
        tb.mkdir()
        for i, d in enumerate(DAYS):
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=prices.FIELDS)
            w.writeheader()
            for isin, c in closes.items():
                if c[i] is not None:
                    prev = c[i - 1] if i and c[i - 1] is not None else (90.0 if isin == C else c[i])
                    w.writerow({**{k: "" for k in prices.FIELDS}, "d": d.isoformat(), "exch": "NSE", "code": isin[-6:],
                                "symbol": isin[-6:], "isin": isin, "series": "EQ", "open": c[i], "high": c[i],
                                "low": c[i], "close": c[i], "prev_close": prev, "volume": 1, "turnover": 1})
            p = raw / "bhavcopy" / "nse" / str(d.year) / f"{d:%Y%m%d}.csv.gz"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(gzip.compress(buf.getvalue().encode()))
        for acct, ts in trades.items():
            with open(tb / f"tradebook-{acct}-EQ.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(TB_COLS)
                for k, (i, isin, side, q, px) in enumerate(ts):
                    w.writerow([isin[-6:], isin, DAYS[i].isoformat(), "NSE", "EQ", "EQ", side, "false", q, px,
                                f"{acct}{k}", k, ""])
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for acct, sv in (saves or {}).items():
            base = pf / acct / "holdings"
            base.mkdir(parents=True)
            (base / "holdings.json").write_text(json.dumps(
                [{"symbol": i[-6:], "isin": i, "quantity": q} for i, q in sv["holdings"].items()]))
            (base / "positions.json").write_text(json.dumps({"day": [
                {"symbol": i[-6:], "quantity": n, "buy_price": px if n > 0 else 0, "sell_price": px if n < 0 else 0,
                 "product": "CNC"} for i, (n, px) in sv.get("net", {}).items()]}))
            db.kv_set(self.conn, f"kite_daily:{acct}", {"status": "saved", "day": DAYS[sv["day"]].isoformat()})
        self.patches = [mock.patch.object(ph, "TB_DIR", tb), mock.patch.object(ph, "PORTFOLIO_DIR", pf),
                        mock.patch.object(prices, "RAW_DIR", raw)]

    def __enter__(self):
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *a):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def build(self, accounts):
        return ph.build(self.conn, accounts, log=lambda *_: None)

    def pos(self, acct, i):
        return {r["isin"]: r["qty"] for r in self.conn.execute(
            "SELECT isin, qty FROM pf_positions WHERE account=? AND d=?", (acct, DAYS[i].isoformat()))}

    def day(self, acct, i):
        return dict(self.conn.execute("SELECT * FROM pf_daily WHERE account=? AND d=?",
                                      (acct, DAYS[i].isoformat())).fetchone())


class WalkBack(unittest.TestCase):
    def test_kite_quantity_leaves_out_t1_buys_and_already_has_the_days_sells_off(self):
        closes = {A: [100.0] * 5, B: [50.0] * 5}
        trades = {"X": [(0, A, "buy", 10, 100), (1, A, "buy", 20, 100), (3, B, "buy", 40, 50)]}
        # saved Fri 16:00: B bought Thu is T1 (not in quantity); 5 A sold on Fri are already off
        saves = {"X": {"day": 4, "holdings": {A: 25}, "net": {A: (-5, 100)}}}
        with Env(closes, trades, saves) as e:
            rep = e.build(["X"])
            self.assertEqual(e.pos("X", 3), {A: 30, B: 40})
            self.assertEqual(e.pos("X", 4), {A: 25, B: 40})
            self.assertEqual(e.pos("X", 0), {A: 10})
            self.assertEqual(rep["accounts"]["X"]["negative"], {})

    def test_split_changes_the_share_count_not_the_value(self):
        closes = {A: [100.0, 100.0, 50.0, 50.0, 51.0]}                   # 1:2 split on Wed
        trades = {"X": [(0, A, "buy", 10, 100)]}
        saves = {"X": {"day": 4, "holdings": {A: 20}}}
        with Env(closes, trades, saves) as e:
            e.build(["X"])
            self.assertEqual(e.pos("X", 1), {A: 10})
            self.assertEqual(e.pos("X", 2), {A: 20})
            self.assertAlmostEqual(e.day("X", 2)["ret"], 0.0)
            self.assertAlmostEqual(e.day("X", 4)["ret"], 0.02)


class Forward(unittest.TestCase):
    def test_from_nothing_with_money_added_not_counted_as_growth(self):
        closes = {A: [100.0, 110.0, 110.0, 99.0, 99.0]}
        trades = {"Y": [(0, A, "buy", 10, 100), (2, A, "buy", 10, 110), (4, A, "sell", 20, 99)]}
        with Env(closes, trades) as e:
            e.build(["Y"])
            self.assertAlmostEqual(e.day("Y", 1)["ret"], 0.10)
            d2 = e.day("Y", 2)
            self.assertAlmostEqual(d2["flow"], 1100)
            self.assertAlmostEqual(d2["pnl"], -d2["charges"])          # bought at the close: no growth, just charges
            self.assertAlmostEqual(e.day("Y", 3)["ret"], -0.10, places=3)
            self.assertEqual(e.pos("Y", 4), {})
            self.assertAlmostEqual(e.day("Y", 4)["value"], 0.0)

    def test_ipo_allotment_arrives_at_the_issue_price_on_listing(self):
        closes = {A: [100.0] * 5, C: [None, None, 120.0, 120.0, 120.0]}  # C lists Wed, issue price 90
        trades = {"X": [(0, A, "buy", 10, 100)]}
        saves = {"X": {"day": 4, "holdings": {A: 10, C: 5}}}
        with Env(closes, trades, saves) as e:
            rep = e.build(["X"])
            self.assertEqual(list(rep["accounts"]["X"]["allotments"].values()), [5.0])
            d = e.day("X", 2)
            self.assertAlmostEqual(d["flow"], 450)
            self.assertAlmostEqual(d["pnl"], 150)                      # listing gain: (120 − 90) × 5


if __name__ == "__main__":
    unittest.main()
