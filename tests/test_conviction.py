"""
The conviction-add agent on a scratch database: each checklist item on / off / n/a, the qualifying rule (count, C1 or
C5, broken thesis), order dedupe and undated orders, promoter matching by name, the 1/N target with its cap and your
override, the 70% gap, the frequency rule (entry, 20 sessions, re-entry), the chase figures, the number check, and the
manual import from a tradebook (acted, idempotent). No network, no model.

    python -m unittest tests.test_conviction -v
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from tracker import conviction as cv, db, ledger
from tracker.util import IST

NOW = datetime(2026, 11, 30, 18, 0, tzinfo=IST)
D = date(2026, 11, 27)
C = cv.cfg({})


def sessions(n: int, end: date = D) -> list[str]:
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = sqlite3.connect(Path(self.tmp.name) / "t.db")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                self.conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
        cv.ensure(self.conn)
        ledger.ensure(self.conn)
        self.conn.execute("CREATE TABLE IF NOT EXISTS thesis_history (id INTEGER PRIMARY KEY AUTOINCREMENT, sid TEXT, "
                          "at TEXT, from_state TEXT, to_state TEXT, reasons TEXT, written TEXT, by TEXT)")
        self.stock("AAA")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    # fixtures
    def stock(self, sid, qty=100, last=100.0, closes=None):
        self.conn.execute("INSERT INTO stocks(sid, name, nse_symbol, price_exch, in_portfolio) VALUES(?,?,?,'NSE',1)",
                          (sid, sid + " Ltd", sid))
        self.conn.execute("INSERT INTO holdings(account, isin, sid, kite_symbol, exchange, quantity, last_price) "
                          "VALUES('ZV3899',?,?,?,'NSE',?,?)", ("IN" + sid, sid, sid, qty, last))
        days = sessions(80)
        cl = closes or [100.0] * 80
        for d, c in zip(days, cl):
            self.conn.execute("INSERT INTO prices(exch, code, d, isin, close) VALUES('NSE',?,?,?,?)", (sid, d, "IN" + sid, c))

    def s(self, sid="AAA"):
        return self.conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()

    def check(self, sid="AAA", d=D, known_by=None):
        return cv.checklist(self.conn, self.s(sid), d, C, known_by)

    def strong(self, sid="AAA"):
        """C1 (wins), C2, C3, C5, C6, C7 on."""
        self.conn.execute("INSERT INTO order_book_history(sid, as_of, value_cr, scope, verified, created_at) "
                          "VALUES(?,'2026-09-30',1000,'total',1,'2026-10-20T10:00:00+05:30')", (sid,))
        self.conn.execute("INSERT INTO orders(sid, announced_on, value_cr, dated) VALUES(?,'2026-11-10',150,1)", (sid,))
        for st in ("delivered", "delivered", "delivered"):
            self.conn.execute("INSERT INTO commitment_checks(sid, status, created_at) VALUES(?,?,'2026-11-01T10:00:00+05:30')",
                              (sid, st))
        self.quarter(sid, "2025-09-30", 100, 10, "2025-11-10")
        self.quarter(sid, "2026-09-30", 120, 12, "2026-11-10")
        self.event(sid, "update", "2026-11-20", "medium", "Plant commissioned")
        self.conn.execute("INSERT INTO thesis_history(sid, at, to_state, reasons) VALUES(?, '2026-11-01T00:00:00+05:30', "
                          "'intact', '[]')", (sid,))
        self.conn.execute("INSERT INTO scenario_history(sid, d, close, bear, base, bull, base_pe, eps, fy, anchor_d) VALUES"
                          "(?,'2026-11-01',100,80,150,250,20,7.5,'FY28E','2026-11-01')", (sid,))

    def quarter(self, sid, end, rev, pat, filed):
        self.conn.execute("INSERT INTO financials_q(sid, period_end, months, basis, revenue_cr, pat_cr, filed_at) "
                          "VALUES(?,?,3,'consolidated',?,?,?)", (sid, end, rev, pat, filed + "T18:00:00+05:30"))

    def event(self, sid, typ, d, severity, title, kind="filing"):
        self.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title, backfill) VALUES(?,?,?,?,?,?,?,0)",
                          (sid, d + "T10:00:00+05:30", d, kind, typ, severity, title))


class Items(Base):
    def test_all_na_or_off_when_empty(self):
        r = self.check()
        st = {k: it["state"] for k, it in r["items"].items()}
        self.assertEqual(st, {"C1": "n/a", "C2": "n/a", "C3": "n/a", "C4": "n/a", "C5": "off", "C6": "n/a", "C7": "n/a"})
        self.assertFalse(r["qualified"])

    def test_strong_qualifies(self):
        self.strong()
        r = self.check()
        self.assertEqual([k for k, it in r["items"].items() if it["state"] == "on"], ["C1", "C2", "C3", "C5", "C6", "C7"])
        self.assertTrue(r["qualified"])
        self.assertIn("15.0% of the book", r["items"]["C1"]["line"])

    def test_point_in_time(self):
        self.strong()
        r = self.check(d=date(2026, 11, 5))          # before the order, the results and the update
        self.assertEqual(r["items"]["C3"]["line"].startswith("no year-ago"), True)
        self.assertEqual(r["items"]["C5"]["state"], "off")
        self.assertEqual(r["items"]["C1"]["state"], "off")

    def test_orders_deduped_and_undated_skipped(self):
        self.strong()
        self.conn.execute("INSERT INTO orders(sid, announced_on, value_cr, dated) VALUES('AAA','2026-11-10',150,1)")
        self.conn.execute("INSERT INTO orders(sid, announced_on, value_cr, dated) VALUES('AAA','2026-11-12',800,0)")
        total, wins = cv.order_wins(self.conn, "AAA", D, 90)
        self.assertEqual((total, len(wins)), (150.0, 1))

    def test_ob_largest_scope_when_no_total(self):
        self.conn.execute("INSERT INTO order_book_history(sid, as_of, value_cr, scope, verified, created_at) "
                          "VALUES('AAA','2026-10-31',500,'Segment A',1,'2026-11-04')")
        self.conn.execute("INSERT INTO order_book_history(sid, as_of, value_cr, scope, verified, created_at) "
                          "VALUES('AAA','2026-10-31',900,'Segment B',1,'2026-11-04')")
        self.conn.execute("INSERT INTO order_book_history(sid, as_of, value_cr, scope, verified, created_at) "
                          "VALUES('AAA','2026-10-31',2000,'Segment C',0,'2026-11-04')")      # quote not found
        self.assertEqual([p["value_cr"] for p in cv.ob_points(self.conn, "AAA", D, 0.5)], [900])

    def test_results_pat_down_is_off(self):
        self.quarter("AAA", "2025-09-30", 100, 10, "2025-11-10")
        self.quarter("AAA", "2026-09-30", 140, 2, "2026-11-10")
        it = self.check()["items"]["C3"]
        self.assertEqual(it["state"], "off")
        self.assertIn("-80.0%", it["line"])

    def test_promoter_bulk_buy_by_name(self):
        self.conn.execute("INSERT INTO shareholding_holders(sid, qdate, grp, nkey, name, pct) VALUES"
                          "('AAA','2026-09-30','promoter',?,'Ravi Kumar Shah',3.0)", (cv_nkey("Ravi Kumar Shah"),))
        self.conn.execute("INSERT INTO deals(d, exch, kind, symbol, sid, client, side, qty, price, value_cr) VALUES"
                          "('2026-11-17','NSE','bulk','AAA','AAA','RAVI KUMAR SHAH','BUY',500000,151.33,7.57)")
        self.conn.execute("INSERT INTO deals(d, exch, kind, symbol, sid, client, side, qty, price, value_cr) VALUES"
                          "('2026-11-17','NSE','bulk','AAA','AAA','SOME FUND','BUY',900000,151.0,13.6)")
        self.event("AAA", "insider_trade", "2026-11-18", "high", "Insider trading disclosure (PIT)", kind="insider")
        it = self.check()["items"]["C4"]
        self.assertEqual(it["state"], "on")
        self.assertIn("500,000 @ ₹151.33 on 2026-11-17", it["line"])
        self.assertIn("direction unread", it["line"])
        self.assertNotIn("SOME FUND", it["line"])

    def test_promoter_sale_nets_out(self):
        self.conn.execute("INSERT INTO shareholding_holders(sid, qdate, grp, nkey, name, pct) VALUES"
                          "('AAA','2026-09-30','promoter',?,'Ravi Kumar Shah',3.0)", (cv_nkey("Ravi Kumar Shah"),))
        for side in ("BUY", "SELL"):
            self.conn.execute("INSERT INTO deals(d, exch, kind, symbol, sid, client, side, qty, price, value_cr) VALUES"
                              "('2026-11-17','NSE','bulk','AAA','AAA','RAVI KUMAR SHAH',?,500000,151.33,7.57)", (side,))
        self.assertEqual(self.check()["items"]["C4"]["state"], "off")

    def test_thesis_weakening_off_broken_blocks(self):
        self.strong()
        self.conn.execute("INSERT INTO thesis_history(sid, at, to_state, reasons) VALUES('AAA','2026-11-20T00:00:00+05:30',"
                          "'weakening','[\"x\"]')")
        r = self.check()
        self.assertEqual(r["items"]["C6"]["state"], "off")
        self.assertTrue(r["qualified"])                     # 5 of 6 still on
        self.conn.execute("INSERT INTO thesis_history(sid, at, to_state, reasons) VALUES('AAA','2026-11-21T00:00:00+05:30',"
                          "'broken','[]')")
        r = self.check()
        self.assertTrue(r["broken"])
        self.assertFalse(r["qualified"])

    def test_thesis_known_by(self):
        self.conn.execute("INSERT INTO thesis_history(sid, at, to_state, reasons) VALUES('AAA','2026-11-30T00:51:00+05:30',"
                          "'intact','[]')")
        self.assertEqual(self.check()["items"]["C6"]["state"], "n/a")
        self.assertEqual(self.check(known_by=NOW.isoformat())["items"]["C6"]["state"], "on")

    def test_needs_c1_or_c5(self):
        self.strong()
        self.conn.execute("DELETE FROM orders")
        self.conn.execute("DELETE FROM events")
        r = self.check()
        self.assertEqual(r["score"], 4)
        self.assertFalse(r["momentum"])
        self.assertFalse(r["qualified"])

    def test_valuation_above_base_off_and_chase(self):
        cl = [100.0] * 60 + [100 + 4 * i for i in range(1, 21)]        # 100 → 180 over the last 20 sessions
        self.conn.execute("DELETE FROM prices")
        self.conn.execute("DELETE FROM stocks")
        self.conn.execute("DELETE FROM holdings")
        self.stock("AAA", closes=cl)
        self.strong()
        r = self.check()
        self.assertEqual(r["items"]["C7"]["state"], "off")
        ch = r["chase"]
        self.assertEqual((ch["close"], ch["vs_base_pct"], ch["rise_pct"], ch["to_bull_pct"]), (180.0, 20.0, 80.0, 38.9))
        self.assertEqual(ch["sessions"], 20)
        self.assertIn("20.0% above the base case ₹150.0", ch["line"])

    def test_number_check_drops_a_bad_line(self):
        self.strong()
        orig = cv.c2
        cv.c2 = lambda *a: {**orig(*a), "line": "3 of 3 delivered, 97.3% on time"}
        try:
            it = self.check()["items"]["C2"]
        finally:
            cv.c2 = orig
        self.assertEqual(it["state"], "n/a")
        self.assertIn("number check", it["line"])


def cv_nkey(name):
    from tracker.holders import nkey
    return nkey(name)


class Allocation(Base):
    def test_one_over_n_capped(self):
        self.strong()
        rows = cv.assess(self.conn, {}, None, NOW)
        a = rows[0]["alloc"]
        self.assertEqual((a["weight"], a["target"]), (100.0, 5.0))          # one name: 1/1 capped at 5%
        self.assertFalse(a["under"])

    def test_gap_and_override(self):
        for i in range(30):
            self.stock(f"S{i:02d}")                                          # 31 names of ₹10,000 each
        self.strong()
        rows = {r["sid"]: r for r in cv.assess(self.conn, {}, None, NOW)}
        a = rows["AAA"]["alloc"]
        self.assertEqual((a["target"], round(a["weight"], 2)), (5.0, 3.23))
        self.assertTrue(a["under"])                                          # 3.23 < 0.7 × 5
        self.assertEqual(a["gap_inr"], round((5.0 - 3.2258) / 100 * 310000))
        self.conn.execute("INSERT INTO conviction_targets(sid, target_pct) VALUES('AAA', 4)")
        a = {r["sid"]: r for r in cv.assess(self.conn, {}, None, NOW)}["AAA"]["alloc"]
        self.assertEqual((a["target"], a["target_source"], a["under"]), (4.0, "yours", False))   # 3.23 ≥ 2.8


class Frequency(Base):
    def setUp(self):
        super().setUp()
        for i in range(30):
            self.stock(f"S{i:02d}")
        self.strong()

    def props(self):
        return [r["d"] for r in self.conn.execute("SELECT d FROM proposals WHERE agent='conviction' ORDER BY d")]

    def test_entry_then_quiet_then_20_sessions(self):
        out = cv.run(self.conn, {}, NOW, force=True)
        self.assertEqual(out["new"], 1)
        self.assertEqual(self.props(), [D.isoformat()])
        ev = json.loads(self.conn.execute("SELECT evidence FROM proposals WHERE agent='conviction'").fetchone()[0])
        self.assertEqual(ev["fired"], ["C1", "C2", "C3", "C5", "C6", "C7"])
        self.assertEqual(ev["mode"], "shadow")
        # the next session: still eligible → no new row
        nd = sessions(1, D + timedelta(days=3))[0]
        for sid in [f"S{i:02d}" for i in range(30)] + ["AAA"]:
            self.conn.execute("INSERT INTO prices(exch, code, d, isin, close) VALUES('NSE',?,?,?,100)", (sid, nd, "IN" + sid))
        self.assertEqual(cv.run(self.conn, {}, NOW, force=True)["new"], 0)
        # 20 sessions after the call → written again
        later = [x for x in sessions(25, D + timedelta(days=40)) if x > nd][:19]
        for d in later:
            for sid in [f"S{i:02d}" for i in range(30)] + ["AAA"]:
                self.conn.execute("INSERT INTO prices(exch, code, d, isin, close) VALUES('NSE',?,?,?,100)", (sid, d, "IN" + sid))
        self.assertEqual(cv.run(self.conn, {}, NOW, force=True)["new"], 1)

    def test_reentry_after_dropping_out(self):
        cv.run(self.conn, {}, NOW, force=True)
        nd = sessions(1, D + timedelta(days=3))[0]
        for sid in [f"S{i:02d}" for i in range(30)] + ["AAA"]:
            self.conn.execute("INSERT INTO prices(exch, code, d, isin, close) VALUES('NSE',?,?,?,100)", (sid, nd, "IN" + sid))
        self.conn.execute("INSERT INTO conviction_checks(sid, d, eligible) VALUES('AAA', ?, 0)",
                          ((D + timedelta(days=1)).isoformat(),))          # a day it dropped out
        self.assertEqual(cv.run(self.conn, {}, NOW, force=True)["new"], 1)

    def test_shadow_writes_no_events_or_alerts(self):
        n0 = self.conn.execute("SELECT (SELECT COUNT(*) FROM events) + (SELECT COUNT(*) FROM alerts)").fetchone()[0]
        cv.run(self.conn, {}, NOW, force=True)
        self.assertEqual(self.conn.execute("SELECT (SELECT COUNT(*) FROM events) + (SELECT COUNT(*) FROM alerts)").fetchone()[0], n0)

    def test_once_a_day(self):
        cv.run(self.conn, {}, NOW, force=True)
        self.assertIn("skipped", cv.run(self.conn, {}, NOW))


class Manual(Base):
    def test_tradebook_import(self):
        self.strong()
        p = Path(self.tmp.name) / "ZV3899" / "tradebook.csv"
        p.parent.mkdir()
        p.write_text("symbol,isin,trade_date,exchange,segment,series,trade_type,auction,quantity,price,trade_id,order_id,"
                     "order_execution_time\n"
                     "AAA,INAAA,2026-11-20,NSE,EQ,EQ,buy,false,30,100.00,t1,o1,2026-11-20T10:00:00\n"
                     "AAA,INAAA,2026-11-20,NSE,EQ,EQ,buy,false,10,104.00,t2,o2,2026-11-20T11:00:00\n"
                     "AAA,INAAA,2026-11-21,NSE,EQ,EQ,sell,false,5,110.00,t3,o3,2026-11-21T11:00:00\n"
                     "ZZZ,INZZZ,2026-11-20,NSE,EQ,EQ,buy,false,5,10.00,t4,o4,2026-11-20T11:00:00\n")
        rows = cv.manual(self.conn, [str(p)], dry_run=True)
        self.assertEqual([(r["sid"], r["d"], r["qty"], r["price"]) for r in rows], [("AAA", "2026-11-20", 40.0, 101.0)])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM proposals").fetchone()[0], 0)
        cv.manual(self.conn, [str(p)])
        cv.manual(self.conn, [str(p)])                                       # idempotent
        rs = self.conn.execute("SELECT * FROM proposals WHERE agent='manual'").fetchall()
        self.assertEqual(len(rs), 1)
        self.assertEqual((rs[0]["side"], rs[0]["acted"], rs[0]["ref_price"]), ("add", 1, 101.0))
        ev = json.loads(rs[0]["evidence"])
        self.assertEqual([x["qty"] for x in ev["lots"]], [30.0, 10.0])
        self.assertEqual(ev["lots"][0]["account"], "ZV3899")
        self.assertIn("approximate", ev["weight_note"])
        self.assertEqual(len(ev["checklist"]["items"]), 7)


if __name__ == "__main__":
    unittest.main()
