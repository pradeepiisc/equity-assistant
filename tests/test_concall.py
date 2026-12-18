"""concall: the quarter a call belongs to, target periods, display, reading a note line, and the board's raised /
lowered / maintained / new against the company's earlier word. No database, no network.

    python -m unittest tests.test_concall -v
"""
from __future__ import annotations

import unittest
from datetime import date

from tracker import concall as cc


def fig(q: str, metric: str, lo, hi, period: str, kind: str | None = None, src: str = "transcript", scope: str = "total",
        cid: str = "X", d: str | None = None) -> dict:
    m = {"metric": metric, "kind": kind or cc.METRICS[metric][3], "low": lo, "high": hi, "dir": d, "period": period,
         "scope": scope}
    return cc._figure(cid, q, m, cc._src(src, link=None, page=None, on=None), "quote", "text", 1.0)


class Quarters(unittest.TestCase):
    def test_filing_date(self):
        self.assertEqual(cc.quarter_before(date(2026, 11, 14)), "Q2 FY27")
        self.assertEqual(cc.quarter_before(date(2026, 2, 15)), "Q3 FY26")
        self.assertEqual(cc.quarter_before(date(2026, 5, 20)), "Q4 FY26")
        self.assertEqual(cc.quarter_before(date(2026, 10, 10)), "Q1 FY27")      # too soon after September for its results
        self.assertEqual(cc.quarter_before(date(2026, 12, 18), 0), "Q2 FY27")

    def test_document_period(self):
        self.assertEqual(cc.concall_quarter("Q2 and H1 FY26", "2025-11-15"), "Q2 FY26")
        self.assertEqual(cc.concall_quarter("H1 FY27", "2026-11-20"), "Q2 FY27")
        self.assertEqual(cc.concall_quarter("H2 & FY26", "2026-05-20"), "Q4 FY26")
        self.assertEqual(cc.concall_quarter("Q3 & 9M FY26", "2026-02-10"), "Q3 FY26")
        self.assertEqual(cc.concall_quarter("9M FY26", "2026-02-10"), "Q3 FY26")
        self.assertEqual(cc.concall_quarter("Q2FY27", None), "Q2 FY27")
        self.assertEqual(cc.concall_quarter("Q3 FY27", "2026-11-20"), "Q2 FY27")  # a period not over yet: the filing date
        self.assertEqual(cc.concall_quarter("FY25-FY30", "2026-12-01"), "Q2 FY27")

    def test_targets(self):
        self.assertEqual(cc.target("FY27")[:2], (2027, "FY"))
        self.assertEqual(cc.target("FY2027")[2], "FY27")
        self.assertEqual(cc.target("H2 FY27")[1:], ("H", "H2 FY27"))
        self.assertEqual(cc.target("FY27-FY29")[:2], (2029, "range"))
        self.assertEqual(cc.target("FY25–30")[:2], (2030, "range"))
        self.assertEqual(cc.target("medium-term")[1:], ("open", "medium term"))
        self.assertEqual(cc.preferred_fy("Q2 FY27"), 2027)
        self.assertEqual(cc.preferred_fy("Q4 FY26"), 2027)


class Display(unittest.TestCase):
    def test_show(self):
        self.assertEqual(cc.show(18, 20, "pct"), "18–20%")
        self.assertEqual(cc.show(13, None, "pct", "ge"), "≥13%")
        self.assertEqual(cc.show(None, 5, "pct"), "≤5%")
        self.assertEqual(cc.show(30, 30, "pct", "approx"), "~30%")
        self.assertEqual(cc.show(300, 400, "bps"), "+300–400 bps")
        self.assertEqual(cc.show(5500, 6000, "cr"), "₹5,500–6,000 Cr")

    def test_direction(self):
        self.assertEqual(cc.direction("revenue growth of at least 25%"), "ge")
        self.assertEqual(cc.direction("margin 20%+"), "ge")
        self.assertEqual(cc.direction("capex up to ₹200 Cr"), "le")
        self.assertEqual(cc.direction("around 15% growth"), "approx")
        self.assertIsNone(cc.direction("over the medium term, 20% growth"))


class ParseLine(unittest.TestCase):
    def one(self, text):
        return [(f["bucket"], f["tag"], f["kind"], f["low"], f["high"], f["period"], f["scope"]) for f in cc.parse_line(text)]

    def test_metrics(self):
        self.assertEqual(self.one("FY26 revenue growth ~30% YoY, PAT margin 9-11%"),
                         [("sales", "", "pct", 30.0, 30.0, "FY26", "total"), ("margin", "PAT", "pct", 9.0, 11.0, "FY26", "total")])
        self.assertEqual(self.one("FY27 revenue guidance ₹3,800–4,100 Cr"), [("sales", "", "cr", 3800.0, 4100.0, "FY27", "total")])
        self.assertEqual(self.one("PAT to grow at least 25% in FY27"), [("profit", "", "pct", 25.0, None, "FY27", "total")])
        self.assertEqual(self.one("EBITDA margin to contract by 100 bps in FY27"), [("margin", "EBITDA", "bps", -100.0, -100.0, "FY27", "total")])
        self.assertEqual(self.one("Advances growth 30–35% YoY for FY27."), [("sales", "loan book", "pct", 30.0, 35.0, "FY27", "total")])
        self.assertEqual(self.one("FY25 revenue growth aspiration 12-15% CAGR")[0][1], "CAGR")

    def test_left_out(self):
        for t in ("Export revenue 7.5%-10% of total revenue", "Gross margin target: Delivered 34.6% YTD",
                  "Tax rate 25% for FY27", "Industry to grow 12% in FY27", "Capex ₹250 Cr for FY27"):
            self.assertEqual(cc.parse_line(t), [], t)

    def test_segments(self):
        self.assertEqual(self.one("EBITDA margin (tubes) 14–16%")[0][-1], "segment")
        self.assertEqual(self.one("Consumer business revenue to grow 30% in FY27")[0][-1], "segment")
        self.assertEqual(self.one("revenue growth for the business 20% in FY27")[0][-1], "total")


class Board(unittest.TestCase):
    def cells(self, figs, annual=None):
        return cc.assemble([f for f in figs if f], [], {"X": annual or {}})["X"]["cells"]

    def test_status_same_target(self):
        c = self.cells([fig("Q3 FY26", "revenue_growth", 18, 20, "FY27"), fig("Q4 FY26", "revenue_growth", 22, 25, "FY27"),
                        fig("Q1 FY27", "revenue_growth", 15, 18, "FY27"), fig("Q2 FY27", "revenue_growth", 15, 18, "FY27")])
        self.assertEqual([c[q]["sales"]["status"] for q in ("Q3 FY26", "Q4 FY26", "Q1 FY27", "Q2 FY27")],
                         ["new", "raised", "lowered", "maintained"])
        self.assertEqual(c["Q4 FY26"]["sales"]["vs"]["value"], "18–20%")

    def test_rolled_to_next_year(self):
        c = self.cells([fig("Q3 FY26", "ebitda_margin", 18, 20, "FY26"), fig("Q4 FY26", "ebitda_margin", 18, 20, "FY27")])
        self.assertEqual(c["Q4 FY26"]["margin"]["status"], "maintained")
        self.assertTrue(c["Q4 FY26"]["margin"]["vs"]["rolled"])

    def test_derived_growth_and_delivery(self):
        annual = {2025: {"sales": 5000.0}, 2026: {"sales": 5150.0, "sales_yoy": 3.0}}
        c = self.cells([fig("Q2 FY26", "revenue", 5500, 6000, "FY26"), fig("Q3 FY26", "revenue_growth", 5, 8, "FY26")], annual)
        s = c["Q2 FY26"]["sales"]
        self.assertEqual(s["value"], "10–20%")
        self.assertEqual(s["derived"]["base_fy"], "FY25")
        self.assertEqual(c["Q3 FY26"]["sales"]["status"], "lowered")
        self.assertEqual(c["Q3 FY26"]["sales"]["delivered"]["verdict"], "missed")

    def test_cell_choice(self):
        c = self.cells([fig("Q2 FY27", "revenue_growth", 40, 45, "FY27", scope="Wires"), fig("Q2 FY27", "revenue_growth", 20, 25, "FY27"),
                        fig("Q2 FY27", "revenue_growth", 20, 25, "FY27", src="presentation"),
                        fig("Q2 FY27", "volume", 10, 15, "FY28"), fig("Q2 FY27", "revenue_growth", 30, 30, "FY25")])
        s = c["Q2 FY27"]["sales"]
        self.assertEqual((s["value"], s["segment"]), ("20–25%", None))
        self.assertEqual(s["n_others"], 2)                 # the presentation's copy is one figure; FY25 is over
        self.assertEqual({o["value"] for o in s["others"]}, {"40–45%", "10–15%"})

    def test_later_filing_supersedes(self):
        old = fig("Q2 FY27", "revenue_growth", 25, 30, "FY27")
        old["src"]["on"] = "2026-11-19"
        new = fig("Q2 FY27", "revenue_growth", 20, 22, "FY27", src="press_release")
        new["src"]["on"] = "2026-11-25"                  # a corrected figure a week later, from a lower-ranked source
        c = self.cells([fig("Q1 FY27", "revenue_growth", 25, 30, "FY27"), old, new])["Q2 FY27"]["sales"]
        self.assertEqual((c["value"], c["status"]), ("20–22%", "lowered"))
        self.assertEqual([(o["value"], o["status"]) for o in c["others"]], [("25–30%", "superseded")])

    def test_notes_fill_only_empty_cells(self):
        c = self.cells([fig("Q2 FY27", "ebitda_margin", 12, 13, "FY27"), fig("Q2 FY27", "ebitda_margin", 15, 15, "FY27", src="note:concall"),
                        fig("Q1 FY27", "pat_growth", 20, 20, "FY27", src="note:reports")])
        self.assertEqual(c["Q2 FY27"]["margin"]["value"], "12–13%")
        self.assertEqual(c["Q2 FY27"]["margin"]["n_others"], 0)
        self.assertEqual(c["Q1 FY27"]["profit"]["src"]["label"], "Company note · earlier reports")


if __name__ == "__main__":
    unittest.main()
