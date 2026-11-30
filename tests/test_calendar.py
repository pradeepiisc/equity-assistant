"""
Calendar and price edge cases: holidays, a plan for a day that never became a session, a split or bonus ex-date inside
a ledger horizon and on the day itself, a halted stock, SMEs, too few stocks for a baseline, the 15:10 closing call, IST
around midnight, and Saturday.

    python -m unittest tests.test_calendar -v
"""
from __future__ import annotations

import json
import unittest
from datetime import date, datetime

from tests import fixtures as fx
from tracker import jobs, ledger, pm, prices, zones
from tracker.util import IST

D, P = fx.D, fx.P


def universe(db, n: int = 25, end: date = date(2026, 12, 31)):
    for i in range(n):
        db.stock(f"U{i:02d}", held=False, watch=True)
        db.prices(f"U{i:02d}", [100.0] * 60, end)


class Sessions(unittest.TestCase):
    def test_holidays_are_skipped_both_ways(self):
        cal = pm.Sessions(holidays={date(2026, 12, 1)})
        self.assertEqual(cal.next(date(2026, 11, 30)), date(2026, 12, 2))
        self.assertEqual(cal.prev(date(2026, 12, 2)), date(2026, 11, 30))
        self.assertEqual(cal.ahead(date(2026, 11, 27), 2), date(2026, 12, 2))

    def test_decision_day_around_midnight_ist(self):
        cal = pm.Sessions(holidays=set())
        self.assertEqual(pm.decision_day(datetime(2026, 11, 30, 23, 59, tzinfo=IST), cal), date(2026, 12, 1))
        self.assertEqual(pm.decision_day(datetime(2026, 12, 1, 0, 1, tzinfo=IST), cal), date(2026, 12, 1))
        self.assertEqual(pm.decision_day(datetime(2026, 11, 28, 12, 0, tzinfo=IST), cal), date(2026, 11, 30))   # Saturday

    def test_the_closing_call_boundary(self):
        s = fx.settings()
        self.assertEqual(zones.phase(fx.at(D, "15:09"), s), "intraday")
        self.assertEqual(zones.phase(fx.at(D, "15:10"), s), "closing")
        self.assertEqual(zones.phase(fx.at(D, "15:29"), s), "closing")
        self.assertEqual(zones.phase(fx.at(D, "15:30"), s), "closed")

    @fx.known("F27")                          # feed_cadence counts Saturday as a market day (weekday() <= 5)
    def test_saturday_is_not_a_market_day_for_the_feeds(self):
        sch = fx.settings()["schedule"]
        sat = datetime(2026, 11, 28, 11, 0, tzinfo=IST)
        mon = datetime(2026, 11, 30, 11, 0, tzinfo=IST)
        self.assertNotEqual(jobs.feed_cadence(sat, "announcements", sch), jobs.feed_cadence(mon, "announcements", sch))


class LedgerAndTheCalendar(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()
        universe(self.db)
        self.db.stock("AAA")

    def tearDown(self):
        self.db.close()

    @fx.known("F27")                          # a GTT planned for a day with no session stays open forever
    def test_a_plan_for_a_holiday_does_not_stay_open_forever(self):
        bars = [d for d in fx.sessions(date(2026, 12, 31), 60) if d.isoformat() != D]
        for d in bars:
            self.db.conn.execute("INSERT INTO prices(exch, code, d, open, high, low, close, prev_close, volume, turnover) "
                                 "VALUES('NSE','AAA',?,100,101,95,100,100,1e5,5e8)", (d.isoformat(),))
        ledger.record(self.db.conn, sid="AAA", agent="swing", side="buy", d=D, ref_price=99.0, setup=ledger.SWING_SETUP,
                      entry=99.0, horizon_days=5)
        ledger.score(self.db.conn)
        self.assertNotEqual(self.db.conn.execute("SELECT status FROM proposals").fetchone()[0], "open")

    def test_a_halted_stock_is_not_scored_until_it_trades(self):
        self.db.prices("AAA", [100.0] * 20, date(2026, 11, 27))             # no bar on or after the call
        ledger.record(self.db.conn, sid="AAA", agent="zone", side="add", d=D, ref_price=100.0)
        self.assertEqual(ledger.score(self.db.conn), 0)
        self.assertEqual(self.db.conn.execute("SELECT status FROM proposals").fetchone()[0], "open")

    def test_the_baseline_needs_twenty_stocks_and_leaves_out_smes(self):
        def vs_universe(n_main: int) -> float | None:
            db = fx.Scratch()
            try:
                for i in range(n_main):
                    db.stock(f"M{i:02d}", held=False, watch=True)
                    db.prices(f"M{i:02d}", [100.0] * 30, date(2026, 12, 31))
                for i in range(5):                                       # SMEs never count toward the median
                    db.stock(f"S{i}", held=False, watch=True, sme=True)
                    db.prices(f"S{i}", [100.0] * 30, date(2026, 12, 31))
                db.stock("AAA")
                db.prices("AAA", [100.0] * 30, date(2026, 12, 31))
                ledger.record(db.conn, sid="AAA", agent="zone", side="add", d=D, ref_price=100.0)
                ledger.score(db.conn)
                return db.conn.execute("SELECT vs_universe_pct FROM outcomes WHERE horizon=1").fetchone()[0]
            finally:
                db.close()
        self.assertIsNone(vs_universe(18))                 # 18 + AAA = 19 non-SME stocks: no baseline
        self.assertEqual(vs_universe(19), 0.0)             # 20: the median exists (and is flat here)


class SplitDays(unittest.TestCase):
    """A 1:1 bonus (factor 0.5) with its ex-date three sessions after the call: raw ₹1,000 → ₹500, no real move."""

    def setUp(self):
        self.db = fx.Scratch()
        universe(self.db)
        self.db.stock("AAA")
        days = fx.sessions(date(2026, 12, 31), 60)
        self.ex = days[days.index(date(2026, 11, 30)) + 3].isoformat()
        for d in days:
            px = 1000.0 if d.isoformat() < self.ex else 500.0
            self.db.conn.execute("INSERT INTO prices(exch, code, d, open, high, low, close, prev_close, volume, turnover) "
                                 "VALUES('NSE','AAA',?,?,?,?,?,?,1e5,5e8)", (d.isoformat(), px, px * 1.002, px * 0.998, px, px))
        from tracker import corpactions
        corpactions.ensure_schema(self.db.conn)
        self.db.conn.execute("INSERT INTO corp_actions(exch, code, ex_date, purpose, factor, source) "
                             "VALUES('NSE','AAA',?,'Bonus 1:1',0.5,'test')", (self.ex,))

    def tearDown(self):
        self.db.close()

    def test_the_adjusted_series_is_flat(self):
        st = self.db.conn.execute("SELECT * FROM stocks WHERE sid='AAA'").fetchone()
        c = prices.adjusted_series(self.db.conn, st)["close"]
        self.assertAlmostEqual(float(c.max()), float(c.min()), places=6)

    @fx.known("F11")                          # the raw call price is compared with back-adjusted bars
    def test_a_call_before_a_bonus_scores_no_move(self):
        ledger.record(self.db.conn, sid="AAA", agent="zone", side="add", d=D, ref_price=1000.0)
        ledger.score(self.db.conn)
        r = self.db.conn.execute("SELECT ret_pct FROM outcomes WHERE horizon=5").fetchone()[0]
        self.assertAlmostEqual(r, 0.0, delta=0.5)

    @fx.known("F11")                          # the adjusted low makes every GTT before the ex-date look filled
    def test_a_gtt_below_the_day_s_low_does_not_fill_before_a_bonus(self):
        ledger.record(self.db.conn, sid="AAA", agent="swing", side="buy", d=D, ref_price=990.0, setup=ledger.SWING_SETUP,
                      entry=990.0, horizon_days=5)
        ledger.score(self.db.conn)
        self.assertEqual(self.db.conn.execute("SELECT filled FROM outcomes WHERE horizon=1").fetchone()[0], 0)


class ExDateInZones(unittest.TestCase):
    @fx.known("F12")                          # pre-split averages and levels against the post-split live price
    def test_the_ex_date_is_not_a_break_below_the_bear_case(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            db.prices("AAA", fx.uptrend(260, 600.0, 0.002), date(2026, 11, 27))       # ≈ ₹1,007 on Friday, raw
            db.levels("AAA", "2026-11-27", 800.0, 1000.0, 1200.0)                     # pre-bonus rupees
            from tracker import corpactions
            corpactions.ensure_schema(db.conn)
            db.conn.execute("INSERT INTO corp_actions(exch, code, ex_date, purpose, factor, source) "
                            "VALUES('NSE','AAA',?,'Bonus 1:1',0.5,'test')", (D,))
            db.quote("AAA", fx.at(D, "10:15"), 505.0, 503.5)                          # NSE quotes the adjusted prev close
            db.conn.commit()
            zones.run(db.conn, fx.settings(), now=fx.at(D, "10:15"), ai=False)
            z = db.conn.execute("SELECT zone, situation FROM zone_signals WHERE sid='AAA'").fetchone()
            self.assertNotIn(z["zone"], ("below_bear", "bear"), dict(z))
            self.assertFalse(str(z["situation"]).startswith("break"), dict(z))
        finally:
            db.close()


class PriceSync(unittest.TestCase):
    @fx.known("F27")                          # an error page served with HTTP 200 marks a past weekday a holiday forever
    def test_an_error_page_is_not_a_holiday(self):
        db = fx.Scratch()

        class R:
            status_code, content, text = 200, b"<html>Access denied</html>", "<html>Access denied</html>"

        class H:
            def get(self, url, **kw):
                return R()

        saved = (prices.read_cache, prices._write_cache)
        prices.read_cache = lambda *a, **k: None
        prices._write_cache = lambda *a, **k: None
        try:
            prices.sync(db.conn, H(), days=3, log=lambda *a: None, until=date(2026, 11, 27))
            marked = db.conn.execute("SELECT COUNT(*) FROM trading_days WHERE d='2026-11-26' AND rows=0").fetchone()[0]
            self.assertEqual(marked, 0)
        finally:
            prices.read_cache, prices._write_cache = saved
            db.close()


if __name__ == "__main__":
    unittest.main()
