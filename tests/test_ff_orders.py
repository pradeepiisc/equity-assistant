import sqlite3
import unittest
from datetime import date

from tracker import db as tdb
from tracker import discovery, ff_orders as fo, ff_orders_validate as fv
from tracker.api_orders import decide


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(tdb.SCHEMA)
    for stmt in tdb.MIGRATIONS:
        try:
            conn.execute(stmt)
        except sqlite3.OperationalError:
            pass
    conn.executemany("INSERT INTO refdata(exch, code, isin, symbol, series, name, norm_name) VALUES(?,?,?,?,?,?,?)", [
        ("NSE", "AVALON", "INE0LCL01028", "AVALON", "EQ", "Avalon Technologies Limited", "avalon technologies"),
        ("BSE", "543896", "INE0LCL01028", "AVALON", "A", "Avalon Technologies Limited", "avalon technologies"),
        ("NSE", "HELD", "INE000000011", "HELD", "EQ", "Held Industries Limited", "held industries"),
    ])
    conn.execute("INSERT INTO stocks(sid, isin, name, nse_symbol, in_portfolio) VALUES('HELD','INE000000011','Held Industries Limited','HELD',1)")
    return conn


# shaped like /api/order-book-timeline and /api/orders (values made up)
DATA = {
    "timeline": {"data": [
        {"id": 7, "company_id": 70, "nse_code": "AVALON", "bse_code": "543896", "company_name": "Avalon Technologies Ltd",
         "manually_verified": True, "revenue_cr": 1100.0, "revenue_year": "FY26", "revenue_basis": "annual",
         "order_book_timeline": [
             {"as_of_date": "30-09-2026", "unit_scale": "cr", "order_book": {"total": 2000},
              "history_order_book": {"Q4FY26": 1600, "Q1FY27": "1800cr"},
              "sources": [{"source_url": "https://nsearchives.nseindia.com/corporate/AVALON_12112026225914_Q2IP.pdf",
                           "retrieved_at": "12-Nov-2026 23:00:00"}],
              "evidence": {"method": "hybrid", "text": "Order book of Rs 2,000 crore"}},
             {"as_of_date": "30-06-2026", "unit_scale": "mn", "order_book": {"total": 17000},
              "sources": [{"source_url": "https://x/q1.pdf", "retrieved_at": "10-Aug-2026 10:00:00"}]}]},
        {"id": 8, "nse_code": "HELD", "company_name": "Held Industries Ltd", "order_book_timeline": [
            {"order_book": {"total": 300}, "sources": [{}]}]},
        {"id": 9, "nse_code": "NOSUCH", "company_name": "Nowhere Ltd", "order_book_timeline": []}]},
    "orders": [
        {"id": 101, "company_name": "Avalon", "company_url": "https://www.screener.in/company/AVALON/consolidated/",
         "announcement_date": "2026-12-01", "customer_name": "Indian Railways", "order_type": "Domestic",
         "contract_value": 1.25e9, "annual_value_formatted": "₹62.5 Cr", "order_percentage": 5.7,
         "company_revenue_formatted": "₹1,100 Cr (FY26)", "pdf_url": "https://x/order.pdf"}],
}


class ParsersTest(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(fo.dmy("31-03-2025"), date(2025, 3, 31))
        self.assertIsNone(fo.dmy("31/03/2025"))
        self.assertIsNone(fo.dmy("31-02-2025"))
        self.assertEqual(fo.retrieved("27-May-2025 17:51:32"), date(2025, 5, 27))
        self.assertEqual(fo.label_date("31st March 2025"), date(2025, 3, 31))
        self.assertEqual(fo.label_date("Q1FY26"), date(2025, 6, 30))
        self.assertEqual(fo.label_date("Q4 FY26"), date(2026, 3, 31))
        self.assertEqual(fo.label_date("9MFY25"), date(2024, 12, 31))
        self.assertEqual(fo.label_date("H1FY26"), date(2025, 9, 30))
        self.assertEqual(fo.label_date("YTD Mar 25"), date(2025, 3, 31))
        self.assertEqual(fo.label_date("FY25"), date(2025, 3, 31))
        self.assertIsNone(fo.label_date("latest"))

    def test_quarters(self):
        self.assertEqual(fo.quarter_end(date(2026, 12, 30)), date(2026, 9, 30))
        self.assertEqual(fo.quarter_end(date(2026, 12, 31)), date(2026, 12, 31))
        self.assertEqual(fo.quarter_end(date(2026, 2, 1)), date(2025, 12, 31))
        self.assertEqual(fo.fy_label(date(2026, 9, 30)), "Q2FY27")
        self.assertEqual(fo.fy_label(date(2026, 3, 31)), "Q4FY26")

    def test_money_and_values(self):
        self.assertEqual(fo._money_cr("₹2.3 Cr"), 2.3)
        self.assertEqual(fo._money_cr("₹4.0 L"), 0.04)
        self.assertEqual(fo._rev_cr("₹1,100 Cr (FY26)"), 1100.0)
        self.assertEqual(fo._value("850cr"), 850.0)
        self.assertEqual(fo._value({"value": 12}), 12.0)
        self.assertEqual(fo._screener_sym("https://www.screener.in/company/543896/"), "543896")
        self.assertEqual(fo.url_date("https://n/AVALON_12112026225914_Q2IP.pdf"), "2026-11-12")
        self.assertIsNone(fo.url_date("https://n/q1.pdf"))

    def test_js_months_back(self):
        # JavaScript setMonth keeps the day and overflows: 31 Dec − 3 months → "31 Sep" → 1 Oct
        self.assertEqual(fo._js_months_back(date(2026, 12, 31), 3), date(2026, 10, 1))
        self.assertEqual(fo._js_months_back(date(2026, 9, 30), 12), date(2025, 9, 30))


def _row(kind, as_of, v, retrieved=None, dated_by="as_of"):
    return {"kind": kind, "as_of": as_of, "value_cr": v, "retrieved_at": retrieved, "dated_by": dated_by}


class MimicTest(unittest.TestCase):
    def test_series_one_per_quarter_later_wins(self):
        rows = [_row("history", "2026-03-31", 1600, "2026-11-12"), _row("history", "2026-06-30", 1800, "2026-11-12"),
                _row("point", "2026-09-30", 2000), _row("point", "2026-08-15", 1900),    # same quarter (Jun) as 1800
                _row("history", "2027-03-31", 9999, "2026-11-12")]                       # after its retrieval: dropped
        ser = fo.series(rows, today=date(2026, 12, 31))
        self.assertEqual([p["q_end"] for p in ser], ["2026-03-31", "2026-06-30", "2026-09-30"])
        self.assertEqual(ser[1]["value_cr"], 1900)

    def test_growth(self):
        ser = [{"q_end": "2025-09-30", "value_cr": 1000}, {"q_end": "2026-06-30", "value_cr": 1800},
               {"q_end": "2026-09-30", "value_cr": 2000}]
        self.assertEqual(fo.growth(ser, 3), 11.1)
        self.assertEqual(fo.growth(ser, 12), 100.0)
        self.assertIsNone(fo.growth(ser[1:], 12))       # nearest is 3 months off a 12-month window: too far
        self.assertIsNone(fo.growth(ser[:1], 3))

    def test_latest_counts_undated_entry(self):
        rows = [_row("point", "2026-06-30", 1700), _row("point", "2026-09-30", 2000), _row("history", "2026-12-31", 5)]
        self.assertEqual(fo.latest(rows)["value_cr"], 2000)
        self.assertEqual(fo.latest(rows)["shown_as_of"], "2026-09-30")
        undated = [_row("history", "2026-06-30", 280, "2026-08-01"), _row("point", None, 300, dated_by=None)]
        lt = fo.latest(undated)
        self.assertEqual(lt["value_cr"], 300)
        self.assertEqual(lt["shown_as_of"], "2026-06-30")


class StoreTest(unittest.TestCase):
    def test_store_and_view(self):
        conn = _db()
        out = fo.store(conn, DATA)
        self.assertEqual(out["companies"], 3)
        self.assertEqual(out["orders"], 1)
        self.assertIn("Nowhere Ltd", out["unresolved"])
        self.assertEqual(out["added"], 1)            # AVALON is new; HELD was already followed
        self.assertEqual(out["tagged"], 1)
        st = conn.execute("SELECT * FROM stocks WHERE sid='AVALON'").fetchone()
        self.assertEqual((st["added_by"], st["in_discovery"]), ("discovery", 1))
        held = conn.execute("SELECT added_by, in_discovery FROM stocks WHERE sid='HELD'").fetchone()
        self.assertEqual(tuple(held), (None, 1))     # a followed stock stays followed, only tagged
        self.assertEqual(discovery.only_sids(conn), {"AVALON"})
        n = conn.execute(f"SELECT count(*) FROM stocks WHERE {discovery.not_only_sql()}").fetchone()[0]
        self.assertEqual(n, 1)                       # the feeds / prices / technicals gate keeps only HELD
        mn = conn.execute("SELECT value_cr FROM ff_ot_points WHERE ff_id=7 AND seq=1 AND sub=999").fetchone()[0]
        self.assertEqual(mn, 1700.0)                 # 17,000 Mn = ₹1,700 cr
        o = conn.execute("SELECT * FROM ff_ot_orders").fetchone()
        self.assertEqual((o["sid"], o["value_cr"], o["annual_value_cr"], o["revenue_cr"]), ("AVALON", 125.0, 62.5, 1100.0))
        v = {x["sid"]: x for x in fo.view(conn).values() if x["sid"]}
        av = v["AVALON"]
        self.assertEqual(av["latest"]["value_cr"], 2000)
        self.assertEqual([p["quarter"] for p in av["series"]], ["Q4FY26", "Q1FY27", "Q2FY27"])
        self.assertEqual(av["series"][1]["value_cr"], 1700)   # the Jun entry (Mn) beats the history label for Jun
        self.assertEqual(av["g3"], 17.6)
        self.assertEqual(av["book_to_revenue"], 1.82)
        self.assertEqual(v["HELD"]["latest"]["value_cr"], 300)
        q = fo.queue_rereads(conn)
        self.assertEqual(q, {"books": 2, "orders": 1})
        filed = {r[0]: r[1] for r in conn.execute("SELECT url, filed_at FROM documents WHERE backfill=2")}
        self.assertEqual(filed["https://nsearchives.nseindia.com/corporate/AVALON_12112026225914_Q2IP.pdf"], "2026-11-12")
        self.assertEqual(filed["https://x/q1.pdf"], "2026-08-10")
        self.assertEqual(fo.queue_rereads(conn), {"books": 0, "orders": 0})
        # a second pull replaces the points and keeps the order's first_seen
        first = conn.execute("SELECT first_seen FROM ff_ot_orders").fetchone()[0]
        fo.store(conn, DATA)
        self.assertEqual(conn.execute("SELECT count(*) FROM ff_ot_points WHERE ff_id=7").fetchone()[0], 4)
        self.assertEqual(conn.execute("SELECT first_seen FROM ff_ot_orders").fetchone()[0], first)


def _v(series, latest_as_of="2026-09-30", latest_v=2000):
    return {"latest": {"value_cr": latest_v, "shown_as_of": latest_as_of, "as_of": latest_as_of}, "series": series,
            "g3": None, "g6": None, "g12": None, "book_to_revenue": None, "revenue_cr": None, "revenue_year": None,
            "revenue_basis": None, "mcap_cr": None, "verified": 1}


class DecideTest(unittest.TestCase):
    SER = [{"q_end": "2026-09-30", "value_cr": 2000, "as_of": "2026-09-30", "quarter": "Q2FY27"}]

    def ctx(self, verdict=None, flip=False):
        checks = {("S", "2026-09-30", 2000.0): {"verdict": verdict}} if verdict else {}
        return {"checks": checks, "flip": flip}

    def test_agree_shows_ours(self):
        d = decide("S", {"value_cr": 2050, "as_of": "2026-09-30"}, _v(self.SER), self.ctx())
        self.assertEqual((d["source"], d["value_cr"], d["differs"]), ("both", 2050, False))

    def test_differs_goes_by_triage(self):
        ours = {"value_cr": 2400, "as_of": "2026-09-30"}
        self.assertEqual(decide("S", ours, _v(self.SER), self.ctx())["source"], "ff")              # unchecked → FF
        self.assertEqual(decide("S", ours, _v(self.SER), self.ctx("ours-wrong"))["source"], "ff")
        self.assertEqual(decide("S", ours, _v(self.SER), self.ctx("FF-wrong"))["source"], "ours")
        self.assertEqual(decide("S", ours, _v(self.SER), self.ctx("unresolved", flip=True))["source"], "ours")
        self.assertEqual(decide("S", ours, _v(self.SER), self.ctx("ours-wrong", flip=True))["source"], "ff")
        self.assertTrue(decide("S", ours, _v(self.SER), self.ctx())["differs"])

    def test_newer_quarter_wins(self):
        d = decide("S", {"value_cr": 1500, "as_of": "2026-06-30"}, _v(self.SER), self.ctx())
        self.assertEqual((d["source"], d.get("newer")), ("ff", "ff"))
        d = decide("S", {"value_cr": 2600, "as_of": "2026-12-31"}, _v(self.SER), self.ctx())
        self.assertEqual(d["source"], "ours")

    def test_one_side_only(self):
        self.assertEqual(decide("S", None, _v(self.SER), self.ctx())["verdict"], "not checked")
        self.assertEqual(decide("S", {"value_cr": 9, "as_of": "2026-09-30"}, None, self.ctx())["source"], "ours")


class TriageHelpersTest(unittest.TestCase):
    def test_found_in_units(self):
        pages = ["Revenue grew 20%", "Order book stood at Rs 2,000 crore", "Order backlog of INR 17,000 Mn"]
        self.assertEqual(fv.found_in(pages, 2000), 2)
        self.assertEqual(fv.found_in(pages, 1700), 3)
        self.assertIsNone(fv.found_in(pages, 1234))
        self.assertIsNone(fv.found_in(["Revenue Rs 2,000 crore"], 2000))      # not a page about the order book

    def test_date_slip(self):
        f = {"as_of": "2026-09-30", "value_cr": 2000}
        p = {"value_cr": 1700}
        ff_q = {"2026-06-30": 1700, "2026-09-30": 2000}
        our_q = {"2026-09-30": 1700}
        self.assertEqual(fv.date_slip(f, p, ff_q, our_q), "ours")
        self.assertEqual(fv.date_slip(f, p, {"2026-09-30": 2000}, {"2026-06-30": 2000, "2026-09-30": 1700}), "FF")
        self.assertIsNone(fv.date_slip(f, p, {"2026-09-30": 2000}, our_q))

    def test_same_order_and_near(self):
        self.assertTrue(fv.same_order({"value_cr": 100}, {"value_cr": 120}))
        self.assertFalse(fv.same_order({"value_cr": 100}, {"value_cr": 200}))
        self.assertTrue(fv.same_order({"value_cr": 100, "customer": "NTPC Ltd"}, {"value_cr": 300, "customer": "N.T.P.C. ltd"}))
        self.assertTrue(fv.same_order({}, {}))
        self.assertTrue(fv._near("2026-12-01", "2026-12-04"))
        self.assertTrue(fv._near("2026-12-01", "2026-12-01"))     # 0 days is near (the old `or 99` bug)
        self.assertFalse(fv._near("2026-12-01", "2026-12-08"))
        self.assertTrue(fv.within(102, 100, 2))
        self.assertFalse(fv.within(106, 100, 5))


if __name__ == "__main__":
    unittest.main()
