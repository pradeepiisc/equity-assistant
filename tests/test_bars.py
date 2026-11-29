"""live_bars: capture, survival of the live_quotes purge, no duplicates, backfill, summary. No network.

    python -m unittest tests.test_bars -v
"""
from __future__ import annotations

import sqlite3
import unittest

from tracker import bars


def mk() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE live_quotes (sid TEXT NOT NULL, ts TEXT NOT NULL, d TEXT NOT NULL, ltp REAL, open REAL, "
              "high REAL, low REAL, prev_close REAL, volume REAL, source TEXT, PRIMARY KEY (sid, ts))")
    return c


def q(c, sid, ts, ltp, **kw):
    c.execute("INSERT OR REPLACE INTO live_quotes VALUES(?,?,?,?,?,?,?,?,?,?)",
              (sid, ts, ts[:10], ltp, kw.get("open", 100), kw.get("high"), kw.get("low"), 99.0, 5e4, "nse"))


class T(unittest.TestCase):
    def setUp(self):
        bars._READY.clear()

    def test_empty(self):
        self.assertEqual(bars.summary(mk()), "none yet")

    def test_capture_survives_purge_and_repeats(self):
        c = mk()
        bars.ensure(c)
        q(c, "A", "2026-11-30T09:30:05+05:30", 101)
        q(c, "B", "2026-11-30T09:30:05+05:30", 50)
        self.assertEqual(bars.capture(c, "2026-11-30T09:30:05+05:30"), 2)
        c.execute("UPDATE live_quotes SET high=105 WHERE sid='A'")        # the BSE range lands, then a re-capture
        bars.capture(c, "2026-11-30T09:30:05+05:30")
        c.execute("DELETE FROM live_quotes")
        r = c.execute("SELECT sid, hhmm, ltp, high, prev_close FROM live_bars ORDER BY sid").fetchall()
        self.assertEqual([tuple(x) for x in r], [("A", "09:30", 101, 105, 99.0), ("B", "09:30", 50, None, 99.0)])
        self.assertIn("2 rows", bars.summary(c))

    def test_backfill(self):
        c = mk()
        q(c, "A", "2026-11-10T09:30:05+05:30", 90)
        q(c, "A", "2026-11-10T09:45:07+05:30", 91)
        bars.ensure(c)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM live_bars").fetchone()[0], 2)
        bars._READY.clear()
        bars.ensure(c)                                                     # again: still two
        self.assertEqual(c.execute("SELECT COUNT(*) FROM live_bars").fetchone()[0], 2)


if __name__ == "__main__":
    unittest.main()
