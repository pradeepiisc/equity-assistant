import sqlite3
import unittest
from datetime import date

from tracker import ff_master as ff

# shaped like /api/stocks/tracked and /api/valuation/fy-targets (values made up, symbols real)
TRACKED = [
    {"tracking_status": "active", "priority": 3, "key_triggers": "GPU fill rate", "thesis_doc_link": "https://doc",
     "thesis_video": None, "valuation_sheet_link": None, "support_1": 400, "support_2": None, "support_3": None,
     "created_at": "2026-05-31T12:20:00", "updated_at": "2026-11-15T12:02:28",
     "stock": {"symbol": "E2E", "company_name": "E2E Networks Limited", "sector": "Technology", "industry": "Software"},
     "quarterly_performances": [
         {"quarter": "Q2FY27", "color": "green", "guidance": "EBITDA >=70%", "actual": "OPM 76.6%",
          "revenue_growth_guidance": 411, "pat_growth_guidance": None, "ebitda_margin": 77},
         {"quarter": "Q1FY26", "color": "red", "guidance": None, "actual": None},
         {"quarter": "Q4FY26", "color": "white", "guidance": "x", "actual": "y"}],
     "business_quality": {"grade": "poor", "source": "ai", "summary": "ROCE 10.9% (5y median)",
                          "assessed_at": "2026-11-28T16:46:28Z"}},
    {"tracking_status": "passive", "priority": 0, "stock": {"symbol": "NOTFOLLOWED", "company_name": "Other Ltd"},
     "quarterly_performances": [], "business_quality": None},
    {"tracking_status": "active", "stock": {"symbol": "544304", "company_name": "BSE-only Ltd"},
     "quarterly_performances": [], "business_quality": {"grade": "good", "source": "admin", "summary": "s",
                                                        "assessed_at": "2026-11-01T00:00:00Z"}},
]
TARGETS = {"targets": {
    "E2E": {"targetPrice": 704.76, "targetYear": "FY2028", "perYear": {}, "updatedAt": "2026-11-02",
            "cases": {"base": {"targetPrice": 704.76, "targetYear": "FY2028", "valuationMethod": "ev_ebitda"},
                      "bull": {"targetPrice": 826.19, "targetYear": "FY2028", "valuationMethod": "ev_ebitda"},
                      "bear": {"targetPrice": 547.62, "targetYear": "FY2028", "valuationMethod": "ev_ebitda"},
                      "management": {"targetPrice": None, "targetYear": None}}}}}


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE stocks (sid TEXT PRIMARY KEY, nse_symbol TEXT, bse_code TEXT);
        CREATE TABLE technicals (sid TEXT PRIMARY KEY, d TEXT, close REAL);
        CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT);
        CREATE TABLE events (id INTEGER PRIMARY KEY, sid TEXT, ts TEXT, d TEXT, kind TEXT, type TEXT, severity TEXT,
            title TEXT, detail TEXT, value_cr REAL, url TEXT, source TEXT, data TEXT, backfill INTEGER, dedupe TEXT UNIQUE,
            created_at TEXT);
        INSERT INTO stocks VALUES ('E2E', 'E2E', '543000'), ('ABCBSE', NULL, '544304');
        INSERT INTO technicals VALUES ('E2E', '2026-12-31', 420.85);
    """)
    return conn


class CagrTest(unittest.TestCase):
    def test_matches_ff_site(self):
        # FF's Base CAGR column on 31 Dec 2026: E2E +51.2 %, Jamna Auto +30.2 %, KSH Intl +0.1 %
        d = date(2026, 12, 31)
        self.assertAlmostEqual(ff.cagr(420.85, 704.76, "FY2028", d), 51.2, delta=0.2)
        self.assertAlmostEqual(ff.cagr(115.15, 160, "FY2028", d), 30.2, delta=0.2)
        self.assertAlmostEqual(ff.cagr(1108.3, 1109.5, "FY2028", d), 0.1, delta=0.1)

    def test_edges(self):
        d = date(2026, 12, 31)
        self.assertIsNone(ff.cagr(None, 100, "FY2028", d))
        self.assertIsNone(ff.cagr(100, 120, "2028", d))
        self.assertEqual(ff.cagr(100, 110, "FY2027", date(2027, 3, 31)), 10.0)   # year over: plain return
        self.assertLess(ff.cagr(100, 80, "FY2028", d), 0)

    def test_vscore_bands(self):
        self.assertEqual(ff.vscore(-3), 0)
        self.assertEqual(ff.vscore(0), 1)
        self.assertEqual(ff.vscore(4.9), 1)
        self.assertEqual(ff.vscore(11), 3)       # FF's example: 11 % → V3
        self.assertEqual(ff.vscore(37), 8)
        self.assertIsNone(ff.vscore(None))

    def test_qkey_and_fy_end(self):
        self.assertEqual(ff.qkey("Q2FY27"), 20272)
        self.assertEqual(ff.qkey("Q4 FY26"), 20264)
        self.assertIsNone(ff.qkey("FY27"))
        self.assertEqual(ff.fy_end("FY2029"), date(2029, 3, 31))
        self.assertEqual(ff.fy_end("FY28"), date(2028, 3, 31))


class StoreTest(unittest.TestCase):
    def test_store_and_get(self):
        conn = _db()
        res = ff.store(conn, {"tracked": TRACKED, "targets": TARGETS})
        self.assertEqual(res, {"stocks": 3, "followed": 2, "quarters": 3, "targets": 1})
        g = ff.get(conn, "E2E")
        self.assertEqual(g["quality_grade"], "poor")
        self.assertEqual(g["supports"], [400])
        self.assertEqual([q["quarter"] for q in g["quarters"]], ["Q2FY27", "Q4FY26", "Q1FY26"])
        self.assertEqual([q["verdict"] for q in g["quarters"]], ["beat", "neutral", "missed"])
        v = g["valuation"]
        self.assertAlmostEqual(v["base_cagr"], 51.2, delta=0.2)
        self.assertEqual(v["vscore"], 11)
        self.assertNotIn("management", v["cases"])
        self.assertEqual(ff.get(conn, "ABCBSE")["quality_source"], "admin")   # BSE code → sid
        self.assertIsNone(ff.get(conn, "NOPE"))
        # a second pull replaces, and keeps the grade history once
        ff.store(conn, {"tracked": TRACKED, "targets": TARGETS})
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM ff_mt_quality_log").fetchone()[0], 2)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM ff_mt_quarters").fetchone()[0], 3)

    def test_summary(self):
        conn = _db()
        ff.store(conn, {"tracked": TRACKED, "targets": TARGETS})
        s = {r["ff_symbol"]: r for r in ff.summary(conn)}
        self.assertEqual(s["E2E"]["last_verdict"], "beat")
        self.assertIsNone(s["NOTFOLLOWED"]["base_cagr"])

    def test_login_needed_event_once_a_day(self):
        conn = _db()
        orig = ff.fetch
        ff.fetch = lambda: (_ for _ in ()).throw(ff.LoginNeeded("HTTP 401"))
        try:
            self.assertFalse(ff.run(conn)["ok"])
            ff.run(conn)
        finally:
            ff.fetch = orig
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM events WHERE type='ff_login'").fetchone()[0], 1)
        self.assertFalse(ff.due(conn))              # retries after a day, not every tick


if __name__ == "__main__":
    unittest.main()
