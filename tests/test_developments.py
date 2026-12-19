"""
Developments on a scratch database: a PIT XBRL parsed (promoter, buy, value, mode, holding), the same trade filed
twice counted once, a same-day round trip in the deals left out, a promoter's bulk buy matched by the shareholding
names, holder changes between quarters, ESOPs left out of capital, the KPI filter (a "spurt in volume" letter is not a
KPI), the valuation block, the rewrite limits, and the EPS revision between memos. No network, no model.

    python -m unittest tests.test_developments -v
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from tracker import db, developments as dv
from tracker.util import now_ist

PIT = """<xbrli:xbrl><in-bse-co:Symbol contextRef="MainI">AAA</in-bse-co:Symbol>
<in-bse-co:DateOfFiling contextRef="MainI">2026-11-18</in-bse-co:DateOfFiling>
<in-bse-co:TypeOfInstrument contextRef="Disclosure1">Equity</in-bse-co:TypeOfInstrument>
<in-bse-co:CategoryOfPerson contextRef="Disclosure1">Promoter</in-bse-co:CategoryOfPerson>
<in-bse-co:NameOfThePerson contextRef="Disclosure1">Mr. Ram Shah</in-bse-co:NameOfThePerson>
<in-bse-co:SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding contextRef="Disclosure1">0.0306</in-bse-co:SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding>
<in-bse-co:SecuritiesAcquiredOrDisposedNumberOfSecurity contextRef="Disclosure1">500000</in-bse-co:SecuritiesAcquiredOrDisposedNumberOfSecurity>
<in-bse-co:SecuritiesAcquiredOrDisposedValueOfSecurity contextRef="Disclosure1">75891010</in-bse-co:SecuritiesAcquiredOrDisposedValueOfSecurity>
<in-bse-co:SecuritiesAcquiredOrDisposedTransactionType contextRef="Disclosure1">Buy</in-bse-co:SecuritiesAcquiredOrDisposedTransactionType>
<in-bse-co:SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding contextRef="Disclosure1">0.0367</in-bse-co:SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding>
<in-bse-co:DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyFromDate contextRef="Disclosure1">2026-11-17</in-bse-co:DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyFromDate>
<in-bse-co:ModeOfAcquisitionOrDisposal contextRef="Disclosure1">Market Purchase</in-bse-co:ModeOfAcquisitionOrDisposal>
</xbrli:xbrl>"""


class Dev(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = sqlite3.connect(Path(self.tmp.name) / "t.db")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for q in ("CREATE TABLE IF NOT EXISTS deals (d TEXT, exch TEXT, kind TEXT, symbol TEXT, security TEXT, isin TEXT, "
                  "sid TEXT, client TEXT, side TEXT, qty REAL, price REAL, value_cr REAL, client_type TEXT, investor TEXT, remarks TEXT)",
                  "CREATE TABLE IF NOT EXISTS shareholding_holders (sid TEXT, qdate TEXT, grp TEXT, nkey TEXT, name TEXT, "
                  "pct REAL, shares REAL, category TEXT, source TEXT, url TEXT)",
                  "CREATE TABLE IF NOT EXISTS valuations (id INTEGER PRIMARY KEY AUTOINCREMENT, sid TEXT, created_at TEXT, "
                  "model TEXT, inputs_hash TEXT, memo TEXT)"):
            self.conn.execute(q)
        dv.ensure(self.conn)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_pit_parsed_and_refiling_once(self):
        recs = dv.parse_pit(PIT)
        self.assertEqual((recs[0]["category"], recs[0]["type"], recs[0]["qty"], recs[0]["mode"]),
                         ("Promoter", "Buy", 500000.0, "Market Purchase"))
        self.assertEqual(dv.pit_rows(self.conn, "AAA", "IT_1.xml", "2026-11-18T15:55:00+05:30", recs), 1)
        self.assertEqual(dv.pit_rows(self.conn, "AAA", "IT_2.xml", "2026-11-18T16:01:00+05:30", recs), 0)   # re-filed
        r = self.conn.execute("SELECT * FROM developments").fetchone()
        self.assertEqual((r["kind"], r["direction"], r["material"]), ("insider", 1, 1))
        self.assertIn("₹7.59 Cr", r["text"])
        self.assertIn("3.06% → 3.67%", r["text"])

    def test_deals(self):
        self.conn.execute("INSERT INTO shareholding_holders VALUES('AAA','2026-09-30','promoter','ram shah','Ram Shah',3,0,'','','')")
        rows = [("2026-11-17", "AAA", "RAM SHAH", "BUY", 400000, 150.0, "other"),
                ("2026-11-17", "AAA", "TRADER X", "BUY", 419000, 151.0, "other"),
                ("2026-11-17", "AAA", "TRADER X", "SELL", 419000, 152.0, "other"),
                ("2026-11-18", "AAA", "BIG FUND", "SELL", 830015, 189.0, "fund")]
        for d, sym, cl, side, q, px, ct in rows:
            self.conn.execute("INSERT INTO deals(d, exch, kind, symbol, sid, client, side, qty, price, value_cr, client_type) "
                              "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (d, "NSE", "bulk", sym, sym, cl, side, q, px, q * px / 1e7, ct))
        dv.from_deals(self.conn)
        got = {(r["kind"], r["direction"]) : r["text"] for r in self.conn.execute("SELECT * FROM developments")}
        self.assertIn(("insider", 1), got)
        self.assertIn(("investor", -1), got)
        self.assertFalse(any("Trader X" in t for t in got.values()))          # a same-day round trip

    def test_holders(self):
        for q, name, pct in (("2026-06-30", "Mukul Agrawal", 1.2), ("2026-09-30", "Mukul Agrawal", 1.71),
                             ("2026-09-30", "New Fund", 1.5)):
            self.conn.execute("INSERT INTO shareholding_holders VALUES('AAA',?,'anchor',?,?,?,0,'','','')",
                              (q, dv._nkey(name), name, pct))
        dv.from_holders(self.conn)
        t = [r["text"] for r in self.conn.execute("SELECT text FROM developments ORDER BY text")]
        self.assertTrue(any("1.20% → 1.71%" in x for x in t))
        self.assertTrue(any("new holder at 1.50%" in x for x in t))

    def test_events_capital_kpi(self):
        ev = [("fund_raising", "Fund raising", {"instrument": "preferential", "insight": "Issue of 9 lakh shares at ₹1,522"}),
              ("allotment", "ESOP allotment", {"subject": "ESOP/ESOS/ESPS"}),
              ("update", "Ampere", {"insight": "Ampere hit 6.0% E2W market share with 7,956 registrations"}),
              ("update", "Spurt in Volume", {"insight": "the recent volume increase is market driven"})]
        for i, (t, title, data) in enumerate(ev):
            self.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title, data, dedupe) VALUES(?,?,?,?,?,?,?,?,?)",
                              ("AAA", "2026-11-20T11:00:00+05:30", "2026-11-20", "filing", t, "medium", title, json.dumps(data), f"e{i}"))
        dv.from_events(self.conn)
        kinds = sorted(r["kind"] for r in self.conn.execute("SELECT kind FROM developments"))
        self.assertEqual(kinds, ["capital", "kpi"])
        block = dv.for_valuation(self.conn, "AAA", days=3650)
        self.assertIn("RECENT DEVELOPMENTS", block)
        self.assertIn("market share", block)

    def test_rewrite_limits(self):
        dv._add(self.conn, sid="AAA", d="2026-11-20", known_at=now_ist().isoformat(), kind="kpi", direction=0, material=True,
                text="x", source="t", dedupe="t1")
        old = (now_ist() - timedelta(days=10)).isoformat(timespec="seconds")
        new = (now_ist() - timedelta(days=2)).isoformat(timespec="seconds")
        self.assertIn("new development", dv.rewrite_due(self.conn, "AAA", old) or "")
        self.assertIsNone(dv.rewrite_due(self.conn, "AAA", new))                # a week since the memo at most

    def test_news_rows_need_a_real_headline(self):
        heads = ["Greaves Electric sales jump 100% in November, overtakes Ola (ET Auto, 02 Dec 10:00)"]
        out = {"items": [{"headline": "Greaves Electric sales jump 100% in November, overtakes Ola", "kind": "kpi", "direction": 1},
                         {"headline": "Made-up headline", "kind": "kpi", "direction": 1}]}
        self.assertEqual(dv._news_rows(self.conn, "AAA", "2026-12-02", heads, out), 1)
        r = self.conn.execute("SELECT official, kind FROM developments").fetchone()
        self.assertEqual((r["official"], r["kind"]), (0, "kpi"))

    def test_eps_revision(self):
        for at, eps in (("2026-11-04T10:00:00+05:30", 5.28), ("2026-11-28T10:00:00+05:30", 6.97)):
            memo = {"projections": {"years": [{"label": "FY27", "eps": 4.0}, {"label": "FY28", "eps": eps}]}}
            self.conn.execute("INSERT INTO valuations(sid, created_at, memo) VALUES('AAA',?,?)", (at, json.dumps(memo)))
        r = dv.eps_revision(self.conn, "AAA", "2026-12-03")
        self.assertEqual((r["fy"], round(r["rev"], 2)), ("FY28", 0.32))

    def test_eps_revision_reads_text_eps(self):
        """Model-written memos carry "48.19", "~10" or "" (the alloc agent crashed on them, 10–18 Dec 2026)."""
        for at, eps in (("2026-11-04T10:00:00+05:30", "~5.28"), ("2026-11-28T10:00:00+05:30", "6.97")):
            memo = {"projections": {"years": [{"fy": "FY27", "eps": ""}, {"fy": "FY28", "eps": eps}, "note"]}}
            self.conn.execute("INSERT INTO valuations(sid, created_at, memo) VALUES('AAA',?,?)", (at, json.dumps(memo)))
        r = dv.eps_revision(self.conn, "AAA", "2026-12-03")
        self.assertEqual((r["fy"], round(r["rev"], 2)), ("FY28", 0.32))


if __name__ == "__main__":
    unittest.main()
