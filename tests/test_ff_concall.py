"""ff_concall: reading FF's cell text, mapping companies, storing a matrix, agreement between figures, the causes of a
miss, the tag rule fitted on FF's figures, the pull cadence and the approval gate of the rule. No network, no LLM.

    python -m unittest tests.test_ff_concall -v
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from tracker import concall as cc
from tracker import ff_concall as fc


def payload(companies, periods=(("202609", "Q2 FY27"), ("202606", "Q1 FY27"), ("202603", "Q4 FY26"))):
    ps = [{"period": p, "quarter_name": q} for p, q in periods]
    return {"periods": ps, "all_periods": ps, "total": len(companies), "total_periods": len(ps), "companies": companies}


def cell(value, direction="new", scope="company", basis="value", derived=False, period="FY27", db=None, label=""):
    return {"basis": basis, "scope": scope, "value": value, "detail": "d", "period": period, "derived": derived,
            "direction": direction, "scope_label": label, "source_quote": "q", "direction_basis": db}


NP = {"value": "Not provided", "direction": "not provided", "basis": "value", "scope": "company"}


def quarter(sales=NP, margin=NP, profit=NP, others=()):
    return {"sales_growth": sales, "margin": margin, "profit_growth": profit, "others": list(others), "status": "analyzed",
            "call_date": "2026-11-10"}


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE stocks (sid TEXT PRIMARY KEY, nse_symbol TEXT, bse_code TEXT, name TEXT)")
    conn.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT)")
    conn.executemany("INSERT INTO stocks VALUES(?,?,?,?)", [("ACME", "ACME", "500001", "Acme Industries Ltd"),
                                                           ("543210", None, "543210", "Small Co Ltd"),
                                                           ("BETA", "BETA", None, "Beta Chemicals Limited")])
    return conn


class ParseValue(unittest.TestCase):
    def p(self, s, b="sales", basis=None):
        return fc.parse_value(s, b, basis)

    def test_ranges_and_bounds(self):
        self.assertEqual(self.p("16-18%")["low"], 16)
        self.assertEqual(self.p("16-18%")["high"], 18)
        x = self.p(">=30%")
        self.assertEqual((x["low"], x["high"], x["dir"]), (30, None, "ge"))
        x = self.p("up to 40%")
        self.assertEqual((x["low"], x["high"], x["dir"]), (None, 40, "le"))
        self.assertEqual(self.p("~20% (AUM)")["dir"], "approx")
        self.assertEqual(self.p("≈13.6–18.8%")["high"], 18.8)
        self.assertEqual(self.p("-40 to -50%")["low"], -50)
        self.assertIsNone(self.p("Not provided"))
        self.assertIsNone(self.p("+/-2% (EBITDA)", "margin"))

    def test_tags(self):
        self.assertEqual(self.p("20-25% (AUM)")["tag"], "AUM")
        self.assertEqual(self.p("17-18% (loan book)")["metric"], "loan_growth")
        self.assertEqual(self.p("14% (credit)")["tag"], "loan book")
        self.assertEqual(self.p(">=7%", basis="volume")["tag"], "volume")
        self.assertEqual(self.p("12-13% EBITDA", "margin")["metric"], "ebitda_margin")
        self.assertEqual(self.p("15-15.5% (gross)", "margin")["tag"], "gross")
        self.assertEqual(self.p("35-40% (type n/a)", "margin")["metric"], "margin")
        self.assertEqual(self.p("+200-300 bps (PAT margin)", "margin")["tag"], "PAT")
        self.assertEqual(self.p("12-15% (PAT)", "profit")["metric"], "pat_growth")
        self.assertEqual(self.p("10-12% (EBITDA)", "profit")["metric"], "ebitda_growth")

    def test_bps(self):
        x = self.p("+300-400 bps (EBITDA)", "margin")
        self.assertEqual((x["kind"], x["low"], x["high"]), ("bps", 300, 400))
        self.assertIsNone(self.p("+300 bps", "sales"))

    def test_slug(self):
        self.assertEqual(fc.slug_of("https://www.screener.in/company/20MICRONS/consolidated/"), "20MICRONS")
        self.assertEqual(fc.slug_of("https://www.screener.in/company/543210/"), "543210")
        self.assertIsNone(fc.slug_of(None))


class Store(unittest.TestCase):
    def test_mapping_and_cells(self):
        conn = db()
        cos = [
            {"company_id": 1, "company_name": "Acme Industries", "company_url": "https://www.screener.in/company/ACME/consolidated/",
             "market_cap_cr": 100, "quarters": {"202609": quarter(cell("16-18%", "maintained", db="vs Q1 FY27 guidance"),
                                                                   others=[{**cell("20% (AUM)"), "metric": "sales_growth"}])}},
            {"company_id": 2, "company_name": "Small Co", "company_url": "https://www.screener.in/company/543210/",
             "market_cap_cr": 10, "quarters": {"202606": quarter(margin=cell("12-13% EBITDA"))}},
            {"company_id": 3, "company_name": "Beta Chemicals Ltd.", "company_url": "https://www.screener.in/company/BETACHEM/",
             "market_cap_cr": 5, "quarters": {"202603": quarter()}},
            {"company_id": 4, "company_name": "Nobody Ltd", "company_url": "https://www.screener.in/company/NOBODY/",
             "market_cap_cr": 1, "quarters": {"202603": quarter()}},
        ]
        res = fc.store(conn, {"payloads": [payload(cos)], "shortlist": 0})
        self.assertEqual(res["mapped"], 3)
        self.assertEqual(res["map_by"], {"symbol": 1, "bse": 1, "name": 1, "unmapped": 1})
        r = conn.execute("SELECT * FROM ff_cc_cells WHERE ff_id=1 AND bucket='sales' AND idx=0").fetchone()
        self.assertEqual((r["sid"], r["quarter"], r["low"], r["high"], r["direction"], r["basis_q"]),
                         ("ACME", "Q2 FY27", 16, 18, "maintained", "Q1 FY27"))
        o = conn.execute("SELECT * FROM ff_cc_cells WHERE ff_id=1 AND bucket='sales' AND idx=1").fetchone()
        self.assertEqual(o["tag"], "AUM")
        # a second pull keeps first_seen, marks a changed value
        cos[0]["quarters"]["202609"]["sales_growth"] = cell("18-20%", "raised")
        fc.store(conn, {"payloads": [payload(cos)]})
        r2 = conn.execute("SELECT * FROM ff_cc_cells WHERE ff_id=1 AND bucket='sales' AND idx=0").fetchone()
        self.assertEqual((r2["low"], r2["first_seen"]), (18, r["first_seen"]))


def F(lo, hi, kind="pct", segment=None, derived=False, q="Q2 FY27", status=None, on=None, period="FY27"):
    lo_v = lo
    f = {"class": kind, "lo_v": lo_v, "hi_v": hi, "low": lo, "high": hi, "mid": cc.mid(lo, hi), "segment": segment,
         "derived": derived, "ff_derived": derived, "q": q, "status": status, "src": {"on": on}, "period": period,
         "t_fy": 2027}
    return f


class Agreement(unittest.TestCase):
    def test_agree(self):
        self.assertTrue(fc.agree(F(16, 18), F(17, 19)))              # overlap
        self.assertTrue(fc.agree(F(16, 16), F(17, 17)))              # mids 1 pt apart
        self.assertFalse(fc.agree(F(16, 16), F(17.5, 17.5)))
        self.assertTrue(fc.agree(F(30, None), F(32, 35)))            # ≥30 % holds 32–35 %
        self.assertFalse(fc.agree(F(16, 18), F(16, 18, "bps")))      # units must match
        self.assertTrue(fc.agree(F(1000, 1000, "cr"), F(1040, 1040, "cr")))
        self.assertFalse(fc.agree(F(1000, 1000, "cr"), F(1100, 1100, "cr")))

    def test_causes(self):
        ff = {"main": F(16, 18), "others": [], "row": {"call_date": "2026-11-10"}}
        ours = {"main": F(25, 25), "all": [F(25, 25), F(17, 17)]}
        self.assertEqual(fc.classify(ff, ours, []), ("differs", "metric picked"))
        ours = {"main": F(25, 25), "all": [F(25, 25), F(17, 17, segment="exports")]}
        self.assertEqual(fc.classify(ff, ours, []), ("differs", "segment"))
        ours = {"main": F(25, 25), "all": [F(25, 25)]}
        near = [{"main": F(17, 17), "all": [F(17, 17, on="2026-11-14")]}]
        self.assertEqual(fc.classify(ff, ours, near), ("differs", "quarter lag"))
        near = [{"main": F(17, 17), "all": [F(17, 17, on="2027-02-14")]}]      # a repeat next quarter is not a lag
        self.assertEqual(fc.classify(ff, ours, near), ("differs", "value"))
        ours = {"main": F(16, 17), "all": [F(16, 17)]}
        self.assertEqual(fc.classify(ff, ours, []), ("agree", None))


def seq(cid, figs):
    """FF-style main figures for one company: [(q, lo, hi, tag)]."""
    out = []
    for q, lo, hi, ff_tag in figs:
        m = {"metric": "revenue_growth", "kind": "pct", "low": lo, "high": hi, "dir": None, "period": "FY27", "scope": "total"}
        f = cc._figure(cid, q, m, {"kind": "ff", "rank": 0, "label": "FF", "on": None}, None, None, 1.0)
        cc.finish(f, {}, {**cc.RULE, "derive_cr": False})
        out.append((f, ff_tag))
    return out


class TagRule(unittest.TestCase):
    def test_score_and_fit(self):
        rows = seq("A", [("Q4 FY26", 16, 18, "new"), ("Q1 FY27", 16.4, 18.4, "raised"), ("Q2 FY27", 16.4, 18.4, "maintained")])
        figs = [f for f, _ in rows]
        truth = {(f["cid"], f["q"], "sales"): {"tag": t, "basis_q": None} for f, t in rows}
        cur = fc.tag_score(figs, truth, cc.RULE)
        self.assertAlmostEqual(cur["acc"], 66.7)            # 0.4 pt is within today's 0.5 pt tolerance → "maintained"
        rule, trail = fc.fit_rule(figs, truth)
        self.assertEqual(fc.tag_score(figs, truth, rule)["acc"], 100.0)
        self.assertLess(rule["tol_pct"], 0.4)
        self.assertEqual(fc.always_maintained(truth), 33.3)

    def test_gap_and_before(self):
        a = seq("A", [("Q2 FY26", 10, 12, "new"), ("Q2 FY27", 10, 12, "maintained")])        # four quarters later
        figs = [f for f, _ in a]
        truth = {(f["cid"], f["q"], "sales"): {"tag": t, "basis_q": None} for f, t in a}
        self.assertEqual(fc.tag_score(figs, truth, {**cc.RULE, "max_gap": 2})["acc"], 50.0)
        self.assertEqual(fc.tag_score(figs, truth, {**cc.RULE, "max_gap": 4})["acc"], 100.0)

    def test_compare_bounds(self):
        a = {"class": "pct", "mid": 18.0, "value": "16–20%", "lo_v": 16, "hi_v": 20}
        b = {"class": "pct", "mid": 17.0, "value": "16–18%", "lo_v": 16, "hi_v": 18}
        self.assertEqual(cc.compare(a, b, {**cc.RULE, "cmp": "bounds"}), "raised")
        self.assertEqual(cc.compare(a, b, {**cc.RULE, "tol_pct": 2}), "maintained")


def ours(q, lo, hi, cid="A", period="FY27"):
    m = {"metric": "revenue_growth", "kind": "pct", "low": lo, "high": hi, "dir": None, "period": period, "scope": "total"}
    return cc._figure(cid, q, m, cc._src("transcript", link=None, page=None, on="2026-11-14"), "quote", "text", 1.0)


def ffmain(q, lo, hi, tag, basis_q=None, cid="A"):
    m = {"metric": "revenue_growth", "kind": "pct", "low": lo, "high": hi, "dir": None, "period": "FY27", "scope": "total"}
    f = cc._figure(cid, q, m, {"kind": "ff", "rank": -1, "label": fc.LABEL, "link": None, "page": None, "on": None}, None, None, 1.0)
    f.update(ff_main=True, ff_lead=True, ff_status=tag, ff_basis_q=basis_q, ff_text=f"{lo}-{hi}%")
    return f


class Merge(unittest.TestCase):
    def test_ff_leads_ours_fills(self):
        figs = [ours("Q4 FY26", 10, 12), ffmain("Q1 FY27", 14, 16, "raised", "Q4 FY26"), ours("Q1 FY27", 20, 20),
                ours("Q2 FY27", 14, 16)]
        b = cc.assemble(figs, [], {})["A"]["cells"]
        c = b["Q1 FY27"]["sales"]
        self.assertEqual((c["src"]["kind"], c["value"], c["status"]), ("ff", "14–16%", "raised"))   # FF's figure and tag
        self.assertEqual(c["vs"]["q"], "Q4 FY26")
        self.assertEqual(c["others"][0]["value"], "20%")                                           # our reading kept
        self.assertEqual(b["Q4 FY26"]["sales"]["src"]["kind"], "transcript")                       # FF has none: ours
        self.assertEqual(b["Q2 FY27"]["sales"]["status"], "maintained")                            # ours vs FF's before

    def test_check_marks(self):
        merged = {"rows": [{"id": "A", "sid": "A", "cells": cc.assemble(
            [ffmain("Q1 FY27", 14, 16, "new"), ours("Q1 FY27", 15, 15), ffmain("Q2 FY27", 14, 16, "maintained"),
             ours("Q2 FY27", 25, 25), ffmain("Q3 FY27", 14, 16, "maintained"), ours("Q4 FY27", 15, 15, period="FY28")],
            [], {})["A"]["cells"]}]}
        mine = {"rows": [{"id": "A", "sid": "A", "cells": cc.assemble(
            [ours("Q1 FY27", 15, 15), ours("Q2 FY27", 25, 25), ours("Q4 FY27", 15, 15, period="FY28")], [], {})["A"]["cells"]}]}
        conn = db()
        fc.ensure(conn)
        out = fc.annotate(conn, merged, mine)["rows"][0]["cells"]
        self.assertEqual(out["Q1 FY27"]["sales"]["check"]["mark"], "agree")
        self.assertEqual(out["Q2 FY27"]["sales"]["check"]["mark"], "differs")
        self.assertEqual(out["Q2 FY27"]["sales"]["check"]["ours"]["value"], "25%")
        self.assertEqual(out["Q3 FY27"]["sales"]["check"]["mark"], "missing")
        self.assertEqual(out["Q4 FY27"]["sales"]["check"]["mark"], "ours_only")


def row(**k):
    r = {"low": 10, "high": 12, "kind": "pct", "bucket": "sales", "period_text": "FY27", "detail": "", "derived": 0,
         "numbers_match": 1, "quote_match": "exact", "quote": "we expect 10 to 12% growth"}
    r.update(k)
    return r


class HeldBack(unittest.TestCase):
    def test_doubts(self):
        self.assertEqual(fc.doubts(row()), [])
        self.assertEqual(fc.doubts(row(low=None, high=None)), [])                       # nothing to hold back
        self.assertEqual(fc.doubts(row(detail="sequential growth next quarter")), ["not_annual"])
        self.assertEqual(fc.doubts(row(period_text="Q4 FY26")), ["not_annual"])
        self.assertEqual(fc.doubts(row(bucket="margin", period_text="Q4 FY26")), [])     # a quarter's margin is fine
        self.assertEqual(fc.doubts(row(derived=1)), ["derived"])
        self.assertEqual(fc.doubts(row(numbers_match=0, quote="about 10-12 percent")), [])   # FF's flag, but the number is there
        self.assertEqual(fc.doubts(row(numbers_match=0, quote="double digit growth")), ["number_not_in_quote"])
        self.assertEqual(fc.doubts(row(kind="bps", low=100, high=100, bucket="margin", numbers_match=0,
                                       quote="margins up 1% next year")), [])               # 100 bps quoted as 1 %
        self.assertEqual(fc.doubts(row(quote_match="not_found")), ["quote_not_found"])

    def test_held_values_never_lead(self):
        conn = db()
        q = quarter(sales={**cell("10-15%"), "detail": "sequential growth"},
                    margin={**cell("18-20% EBITDA", derived=True)},
                    profit={**cell("20%"), "numbers_match": False, "source_quote": "PAT growth of 20 percent"})
        fc.store(conn, {"payloads": [payload([{"company_id": 1, "company_name": "Acme", "market_cap_cr": 1,
                                                "company_url": "https://www.screener.in/company/ACME/",
                                                "quarters": {"202609": q}}])]})
        figs, _ = fc.board_figures(conn)
        self.assertEqual([f["bucket"] for f in figs], ["profit"])                         # the two doubtful ones left out
        held = fc.held_cells(conn)
        self.assertEqual(set(held), {("ACME", "Q2 FY27", "sales"), ("ACME", "Q2 FY27", "margin")})
        board = {"rows": [{"id": "ACME", "sid": "ACME", "cells": {"Q2 FY27": {}}}]}
        out = fc.annotate(conn, board, {"rows": []})
        c = out["rows"][0]["cells"]["Q2 FY27"]["sales"]
        self.assertTrue(c["empty"])
        self.assertEqual((c["check"]["mark"], c["check"]["ff_text"]), ("ff_held", "10-15%"))
        self.assertEqual(out["ff"]["marks"]["ff_held"], 2)

    def test_segment_ff_figure_does_not_beat_ours(self):
        seg = ffmain("Q1 FY27", 30, 30, "new")
        seg.update(segment="Exports", ff_lead=False)
        b = cc.assemble([seg, ours("Q1 FY27", 12, 14)], [], {})["A"]["cells"]["Q1 FY27"]["sales"]
        self.assertEqual(b["src"]["kind"], "transcript")                                  # our company-wide figure leads


class RuleGate(unittest.TestCase):
    def test_only_approved_rule_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ff_rule.json"
            with mock.patch.object(cc, "RULE_FILE", p), mock.patch.object(fc, "RULE_FILE", p), \
                    mock.patch.object(fc, "PROPOSED", p.with_name("ff_rule-proposed.json")):
                self.assertEqual(cc.active_rule(), cc.RULE)
                p.write_text(json.dumps({"approved": False, "rule": {"tol_pct": 0}}))
                self.assertEqual(cc.active_rule()["tol_pct"], cc.RULE["tol_pct"])
                fc.adopt()
                self.assertEqual(cc.active_rule()["tol_pct"], 0)
                # a later fit becomes a proposal and leaves the approved rule alone
                fc._write_rule({"rule_fitted": {**cc.RULE, "tol_pct": 2}, "at": "2027-01-07T00:00:00",
                                "tags": {"test": {"fitted": {"acc": 1}, "current": {"acc": 1}, "always_maintained": 1}},
                                "numbers": {"test": {"agree_pct": 1}, "test_fitted_rule": {"agree_pct": 1}}})
                self.assertEqual(cc.active_rule()["tol_pct"], 0)
                self.assertTrue(p.with_name("ff_rule-proposed.json").exists())


class Cadence(unittest.TestCase):
    def test_due(self):
        conn = db()
        self.assertTrue(fc.due(conn))
        from tracker.util import now_ist
        from datetime import timedelta
        ok = (now_ist() - timedelta(days=4)).isoformat(timespec="seconds")
        fc.kv_set(conn, fc.FETCH_KV, {"ok": True, "ok_at": ok})
        self.assertTrue(fc.due(conn, today=date(2027, 2, 1)))      # results month: twice a week
        self.assertFalse(fc.due(conn, today=date(2027, 3, 1)))     # otherwise weekly


if __name__ == "__main__":
    unittest.main()
