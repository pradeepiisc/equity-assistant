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
        CREATE TABLE stocks (sid TEXT PRIMARY KEY, nse_symbol TEXT, bse_code TEXT,
            in_portfolio INTEGER DEFAULT 0, in_watchlist INTEGER DEFAULT 0, in_notes INTEGER DEFAULT 0);
        CREATE TABLE technicals (sid TEXT PRIMARY KEY, d TEXT, close REAL);
        CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT);
        CREATE TABLE events (id INTEGER PRIMARY KEY, sid TEXT, ts TEXT, d TEXT, kind TEXT, type TEXT, severity TEXT,
            title TEXT, detail TEXT, value_cr REAL, url TEXT, source TEXT, data TEXT, backfill INTEGER, dedupe TEXT UNIQUE,
            created_at TEXT);
        INSERT INTO stocks (sid, nse_symbol, bse_code, in_portfolio) VALUES ('E2E', 'E2E', '543000', 1), ('ABCBSE', NULL, '544304', 0);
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


class TableTest(unittest.TestCase):
    def test_one_row_per_ff_stock_with_both_views(self):
        conn = _db()
        ff.store(conn, {"tracked": TRACKED, "targets": TARGETS})
        conn.execute("CREATE TABLE quality_grades (sid TEXT PRIMARY KEY, grade TEXT, reason TEXT)")
        conn.execute("INSERT INTO quality_grades VALUES ('E2E', 'moderate', 'ROCE 12%')")
        rows = {r["ff_symbol"]: r for r in ff.table(conn)["rows"]}
        self.assertEqual(len(rows), 3)
        e = rows["E2E"]
        self.assertTrue(e["held"] and e["followed"])
        self.assertEqual(e["quarters"][0], ["Q2FY27", "beat"])
        self.assertEqual((e["beats4"], e["misses4"]), (1, 1))
        self.assertAlmostEqual(e["base_cagr"], 51.2, delta=0.2)
        self.assertEqual((e["quality_grade"], e["our_grade"]), ("poor", "moderate"))
        self.assertIsNone(rows["NOTFOLLOWED"]["price"])        # no close anywhere: no CAGR
        self.assertFalse(rows["544304"]["held"])


class ClientTest(unittest.TestCase):
    def test_web_page_instead_of_json_is_login_needed(self):
        from tracker import ff_client

        class R:
            headers = {}
            def __init__(self, body): self.body = body
            def read(self): return self.body
            def __enter__(self): return self
            def __exit__(self, *a): return False

        class Op:
            def __init__(self, body): self.body = body
            def open(self, req, timeout=0):
                self.req = req
                return R(self.body)

        op = Op(b'{"a": 1}')
        self.assertEqual(ff_client.get(op, "https://tools-mmt.financiallyfree.in/", "/api/mood"), {"a": 1})
        self.assertEqual(op.req.get_header("Referer"), "https://tools-mmt.financiallyfree.in/")
        with self.assertRaises(ff_client.LoginNeeded):
            ff_client.get(Op(b"<!DOCTYPE html><html>sign in</html>"), "https://x", "/api")
        self.assertIs(ff.LoginNeeded, ff_client.LoginNeeded)     # one exception class for every FF tool

    def test_missing_cookie_file(self):
        from pathlib import Path
        from tracker import ff_client
        with self.assertRaises(ff_client.LoginNeeded):
            ff_client.opener(Path("/nonexistent/cookies.txt"))


class RenewTest(unittest.TestCase):
    def _cookie_file(self, tmp):
        import time
        from pathlib import Path
        p = Path(tmp) / "cookies.txt"
        soon, later = int(time.time()) + 3600, int(time.time()) + 20 * 86400
        p.write_text("# Netscape HTTP Cookie File\n"
                     f"#HttpOnly_.financiallyfree.in\tTRUE\t/\tTRUE\t{soon}\tff_session\told\n"
                     f"#HttpOnly_www.financiallyfree.in\tFALSE\t/\tTRUE\t{later}\t__Secure-next-auth.session-token\ttok\n")
        return p

    def test_signed_out_raises_and_leaves_the_file(self):
        import tempfile
        from unittest import mock
        from tracker import ff_client
        with tempfile.TemporaryDirectory() as tmp:
            p = self._cookie_file(tmp)
            before = p.read_text()
            with mock.patch.object(ff_client, "get", return_value={}), \
                    mock.patch.object(ff_client.urllib.request, "build_opener", return_value=object()):
                with self.assertRaises(ff_client.LoginNeeded):
                    ff_client.renew(p)
            self.assertEqual(p.read_text(), before)

    def test_renew_drops_expiring_tool_cookie_and_saves_privately(self):
        import os
        import tempfile
        from unittest import mock
        from tracker import ff_client

        class R:
            def read(self): return b""
            def __enter__(self): return self
            def __exit__(self, *a): return False

        class Op:
            def open(self, req, timeout=0): return R()

        with tempfile.TemporaryDirectory() as tmp:
            p = self._cookie_file(tmp)
            with mock.patch.object(ff_client, "get", return_value={"user": {"name": "x"}}), \
                    mock.patch.object(ff_client.urllib.request, "build_opener", return_value=Op()):
                res = ff_client.renew(p)
            self.assertFalse(res["has_tool_cookie"])          # expiring in 1 h: dropped (the real site issues a new one)
            self.assertIn("session-token", p.read_text())
            self.assertEqual(os.stat(p).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
