"""python -m unittest tests.test_ledger_backfill — the ledger's `source` column and the back-fill's idempotence."""
import sqlite3
import unittest

import pandas as pd

from tracker import ledger, ledger_backfill


def _conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE stocks (sid TEXT, nse_symbol TEXT, in_portfolio INT, in_watchlist INT, is_sme INT)")
    c.execute("INSERT INTO stocks VALUES ('S1','AAA',1,0,0)")
    return c


def _bars(n=40, start="2026-01-01", px=100.0):
    idx = pd.bdate_range(start, periods=n)
    c = pd.Series([px * (1 + 0.002 * i) for i in range(n)], index=idx)
    return {"open": pd.DataFrame({"AAA": c}), "high": pd.DataFrame({"AAA": c * 1.01}),
            "low": pd.DataFrame({"AAA": c * 0.99}), "close": pd.DataFrame({"AAA": c}), "volume": pd.DataFrame({"AAA": c * 0 + 1e5})}


class SourceColumn(unittest.TestCase):
    def test_alter_is_guarded_and_old_rows_read_live(self):
        c = sqlite3.connect(":memory:")
        c.row_factory = sqlite3.Row
        for q in ledger.DDL:                      # the table as it was before `source`
            c.execute(q)
        c.execute("INSERT INTO proposals(d, sid, agent, side) VALUES('2026-11-30','S1','zone','add')")
        ledger._READY.clear()
        ledger.ensure(c)
        ledger._READY.clear()
        ledger.ensure(c)                          # a second time: no error, no second column
        cols = [r[1] for r in c.execute("PRAGMA table_info(proposals)")]
        self.assertEqual(cols.count("source"), 1)
        self.assertEqual(c.execute("SELECT source FROM proposals").fetchone()[0], "live")

    def test_scorecard_list_and_score_honour_source(self):
        c = _conn()
        ledger._READY.clear()
        ledger.record(c, sid="S1", agent="zone", side="add", d="2026-01-05", ref_price=100.0, setup="bear_zone")
        ledger.record(c, sid="S1", agent="zone", side="add", d="2026-01-06", ref_price=100.0, setup="bear_zone", source="backtest")
        px = ledger_backfill.PanelPrices(c, _bars())
        self.assertGreater(ledger.score(c, px=px, source="backtest"), 0)
        self.assertEqual(ledger.scorecard(c, "live"), [])                 # the live row was not scored with it
        self.assertEqual(c.execute("SELECT COUNT(*) FROM outcomes o JOIN proposals p ON p.id=o.proposal_id "
                                   "WHERE p.source='live'").fetchone()[0], 0)
        self.assertTrue(ledger.scorecard(c, "backtest"))
        self.assertEqual(len(ledger.scorecard(c, "all")), len(ledger.scorecard(c, "backtest")))
        with self.assertRaises(ValueError):
            ledger.scorecard(c, "nope")

    def test_live_row_on_the_same_key_is_an_error(self):
        c = _conn()
        ledger._READY.clear()
        ledger.record(c, sid="S1", agent="zone", side="add", d="2026-01-05", ref_price=100.0)
        with self.assertRaises(RuntimeError):
            ledger_backfill._put(c, sid="S1", agent="zone", side="add", d="2026-01-05", ref_price=100.0)

    def test_backfill_put_is_idempotent(self):
        c = _conn()
        ledger._READY.clear()
        kw = dict(sid="S1", agent="zone", side="add", d="2026-01-06", ref_price=100.0, setup="bear_zone")
        self.assertEqual(ledger_backfill._put(c, **kw), 1)
        self.assertEqual(ledger_backfill._put(c, **kw), 0)
        px = ledger_backfill.PanelPrices(c, _bars())
        first = ledger.score(c, px=px, source="backtest")
        self.assertGreater(first, 0)
        self.assertEqual(ledger.score(c, px=px, source="backtest"), 0)   # status 'scored': nothing left to write


if __name__ == "__main__":
    unittest.main()
