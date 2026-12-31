import sqlite3
import unittest

from tracker import quality as q
from tracker import quality_validate as qv


def _tbl(section, cols, rows):
    head = "".join(f"<th>{c}</th>" for c in ["", *cols])
    body = "".join("<tr><td>" + k + "</td>" + "".join(f"<td>{v}</td>" for v in vals) + "</tr>" for k, vals in rows)
    return f'<section id="{section}"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'


YEARS = [f"Mar {y}" for y in range(2020, 2027)]
HTML = "<html><body>" + _tbl("profit-loss", YEARS + ["TTM"], [
    ("Sales +", ["1,000", "1,100", "1,300", "1,500", "1,800", "2,100", "2,500", "2,700"]),
    ("Operating Profit", ["150", "160", "200", "230", "280", "330", "400", "430"]),
    ("Interest", ["10", "10", "10", "12", "12", "15", "15", "16"]),
    ("Profit before tax", ["100", "110", "150", "170", "210", "250", "310", "330"]),
    ("Net Profit +", ["75", "80", "110", "-5", "160", "190", "235", "250"]),
]) + _tbl("balance-sheet", YEARS + ["Sep 2026"], [
    ("Equity Capital", ["10"] * 8),
    ("Reserves", ["490", "560", "650", "640", "790", "970", "1,190", "1,300"]),
    ("Borrowings +", ["100", "100", "120", "150", "150", "200", "300", "60"]),
]) + _tbl("cash-flow", YEARS, [
    ("Cash from Operating Activity +", ["50", "70", "90", "100", "150", "160", "210"]),
    ("Free Cash Flow", ["10", "20", "-5", "30", "40", "50", "60"]),
]) + _tbl("ratios", YEARS, [("ROCE %", ["18%", "18%", "22%", "21%", "24%", "25%", "26%"])]) + _tbl(
    "shareholding", ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026", "Dec 2026"],
    [("Promoters +", ["60.00%", "60.00%", "59.00%", "58.00%", "55.50%"])]) + "</body></html>"


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.d = q.parse(HTML)

    def test_year_end_columns_only(self):
        self.assertEqual(self.d["borrowings"][2026], 300)          # Mar 2026, not the Sep 2026 half-year
        self.assertEqual(self.d["bs_latest"]["borrowings"], 60)
        self.assertNotIn("TTM", self.d["sales"])
        self.assertEqual(q.latest_year(self.d), 2026)

    def test_metrics(self):
        m = q.metrics(self.d)
        self.assertEqual(m["roce_med5"], 24)                        # 21, 24, 25, 26, 22 → 24
        self.assertAlmostEqual(m["rev_cagr5"], 17.8, delta=0.1)     # 1,100 → 2,500 in 5 years
        self.assertAlmostEqual(m["rev_cagr3"], 18.6, delta=0.1)
        self.assertEqual(q.metrics(self.d, 2025)["pat_cagr5"], 20.4)  # FY20 PAT 75 → FY25 190
        self.assertIsNone(q.metrics(self.d, 2024)["pat_cagr5"])      # base year FY19 missing
        self.assertEqual(m["loss_years5"], 1)
        self.assertEqual(m["cfo_pat5"], round(710 / 690 * 100))     # cumulative 5y
        self.assertEqual(m["de"], 0.25)
        self.assertEqual(m["de_latest"], 0.05)
        self.assertEqual(m["promoter"], 55.5)
        self.assertEqual(m["promoter_chg"], -4.5)
        self.assertEqual(q.metrics(self.d, 2025)["rev_cagr5"], 16.0)   # stop a year earlier

    def test_roce_methods(self):
        end = q.roce_series(self.d, "end")
        self.assertEqual(end[2026], round((310 + 15) / (10 + 1190 + 300) * 100, 1))
        avg = q.roce_series(self.d, "avg")
        self.assertEqual(avg[2026], round(325 / ((1500 + 1180) / 2) * 100, 1))
        self.assertNotIn(2020, avg)


class FFNumbersTest(unittest.TestCase):
    def test_phrasings(self):
        self.assertEqual(q.ff_numbers("ROCE 28.0% 5y median, revenue CAGR 5y 19.2% and PAT CAGR 5y 25.9%; CFO/PAT 5y 139%"),
                         {"roce_med5": 28.0, "rev_cagr5": 19.2, "pat_cagr5": 25.9, "cfo_pat5": 139.0})
        n = q.ff_numbers("ROCE 10.9% (5y median), revenue 3y CAGR 61.0%, one loss year and promoter holding 39.4%.")
        self.assertEqual(n, {"roce_med5": 10.9, "rev_cagr3": 61.0, "loss_years5": 1.0, "promoter": 39.4})
        self.assertEqual(q.ff_numbers("2 loss years in last 5; 5y median ROCE 12.6%")["roce_med5"], 12.6)
        self.assertNotIn("cfo_pat5", q.ff_numbers("ROCE median 28.2%, D/E 0.03, poor cash conversion (3y CFO/PAT 9%)"))
        self.assertEqual(q.ff_numbers("ROCE 22.3% 2y median, D/E 0.00")["de"], 0.0)
        self.assertNotIn("pat_cagr5", q.ff_numbers("revenue 5y CAGR 14.5%, cumulative CFO/PAT 5y 109%"))
        self.assertNotIn("roce_med5", q.ff_numbers("ROCE 22.3% 2y median, D/E 0.00"))


class GradeTest(unittest.TestCase):
    def test_grades(self):
        good = {"years": 10, "roce_med5": 28, "rev_cagr5": 20, "cfo_pat5": 120, "de": 0.1, "loss_years5": 0}
        poor = {"years": 10, "roce_med5": 7, "rev_cagr5": 8, "cfo_pat5": None, "cfo_sum5": -40, "de": 2.0, "loss_years5": 2}
        self.assertEqual(q.grade(good)[0], "good")
        self.assertEqual(q.grade(poor)[0], "poor")
        self.assertEqual(q.grade({"years": 2, "roce_med5": 30})[0], None)
        self.assertIn("ROCE 28.0% 5y median", q.grade(good)[1])
        burn = {**good, "cfo_pat5": -40, "cfo_sum5": -120}           # negative CFO: Poor despite ROCE and growth
        self.assertEqual(q.grade(burn)[0], "poor")
        self.assertIn("cumulative 5y CFO negative", q.grade(burn)[1])
        self.assertEqual(q.grade({**good, "cfo_pat5": 15}, q.Rule(cfo_good=50))[0], "moderate")
        self.assertEqual(q.grade({**good, "loss_years5": 1})[0], "moderate")   # one loss year: not Good
        self.assertEqual(q.grade({**good, "rev_cagr5": None, "rev_cagr3": 25})[0], "good")   # 3y when 5y missing
        lender = {"years": 10, "roce_med5": None, "roe_med5": 16, "rev_cagr5": 25, "cfo_pat5": -300, "cfo_sum5": -900,
                  "de": 3.5, "loss_years5": 0, "is_bank": True}
        self.assertEqual(q.grade(lender)[0], "moderate")              # negative CFO / high D/E are a lender's business
        self.assertIn("ROE 16.0% 5y median", q.grade(lender)[1])

    def test_split_is_stable_and_stratified(self):
        rows = [(f"S{i}", ("good", "moderate", "poor")[i % 3]) for i in range(40)]
        a, b = qv.split(rows), qv.split(list(reversed(rows)))
        self.assertEqual(a, b)
        train, test = a
        self.assertEqual(len(train) + len(test), 40)
        self.assertFalse(train & test)
        self.assertEqual(sum(1 for s, g in rows if g == "good" and s in train), 10)   # 75 % of 13/14 per grade


class StoreTest(unittest.TestCase):
    def test_grade_stock_and_get(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE stocks (sid TEXT PRIMARY KEY, nse_symbol TEXT, bse_code TEXT)")
        conn.execute("INSERT INTO stocks VALUES ('ABC', 'ABC', NULL)")
        orig = q.load
        q.load = lambda sym, fetch_missing=True: (q.parse(HTML), "consolidated")
        try:
            row = q.grade_stock(conn, "ABC", q.Rule())
        finally:
            q.load = orig
        self.assertIn(row["grade"], ("good", "moderate", "poor"))
        g = q.get(conn, "ABC")
        self.assertEqual(g["basis"], "consolidated")
        self.assertEqual(g["metrics"]["roce_med5"], 24)


class WeeklyTest(unittest.TestCase):
    def _conn(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE ff_mt_quality_log (ff_symbol TEXT, assessed_at TEXT, grade TEXT, source TEXT, summary TEXT)")
        conn.executemany("INSERT INTO ff_mt_quality_log VALUES (?,?,?,?,?)", [
            ("AAA", "2026-11-01", "good", "ai", ""), ("AAA", "2026-12-20", "moderate", "ai", ""),
            ("BBB", "2026-11-01", "poor", "ai", ""), ("BBB", "2026-12-20", "poor", "ai", ""),
            ("CCC", "2026-10-01", "moderate", "ai", ""), ("CCC", "2026-11-05", "poor", "admin", "")])
        return conn

    def test_grade_changes_since_last_check(self):
        conn = self._conn()
        self.assertEqual([(c["ff_symbol"], c["from"], c["to"]) for c in qv.grade_changes(conn, "2026-12-01")],
                         [("AAA", "good", "moderate")])
        self.assertEqual(len(qv.grade_changes(conn, None)), 2)

    def test_adopt_keeps_the_old_rule_and_queues_regrades(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            old = (qv.QDIR, qv.RULE, qv.PROPOSED)
            qv.QDIR, qv.RULE, qv.PROPOSED = Path(tmp), Path(tmp) / "rule.json", Path(tmp) / "rule-proposed.json"
            try:
                qv.RULE.write_text(json.dumps({"roce_good": 18, "test_acc": 0.69}))
                qv.PROPOSED.write_text(json.dumps({"roce_good": 20, "test_acc": 0.72, "fitted_at": "2027-01-07"}))
                conn = sqlite3.connect(":memory:")
                q.ensure(conn)
                conn.execute("INSERT INTO quality_grades (sid, grade, graded_at) VALUES ('X', 'good', '2026-12-31')")
                res = qv.adopt(conn)
                self.assertEqual(res["regrade_queued"], 1)
                self.assertEqual(json.loads(qv.RULE.read_text())["roce_good"], 20)
                self.assertEqual(len(list(Path(tmp).glob("rule-2*.json"))), 1)       # the old rule, kept
                self.assertEqual(conn.execute("SELECT graded_at FROM quality_grades").fetchone()[0][:4], "2000")
            finally:
                qv.QDIR, qv.RULE, qv.PROPOSED = old


class ModelsTest(unittest.TestCase):
    def test_compare_picks_by_cv_and_is_repeatable(self):
        from tracker import quality_models as qm
        def item(i):
            roce = 5 + (i * 7) % 30
            g = "good" if roce >= 25 else "poor" if roce < 10 else "moderate"
            return ({"roce_med5": roce, "roce_last": roce, "rev_cagr3": 10, "rev_cagr5": 12, "pat_cagr5": 12,
                     "cfo_pat5": 90, "fcf_pos5": 3, "loss_years5": 0, "de": 0.3, "promoter": 60, "promoter_chg": 0,
                     "opm_sd": 2, "is_bank": False}, g)
        tr, te = [item(i) for i in range(60)], [item(i) for i in range(60, 80)]
        a = qm.compare(tr, te)
        b = qm.compare(tr, te)
        self.assertEqual(a, b)                                    # same input, same answer
        self.assertNotIn("gates", a["models"])
        self.assertGreaterEqual(a["models"]["tree"]["test"], 0.9)  # a one-number rule: the tree finds it
        self.assertEqual(a["best_challenger"], max(a["models"], key=lambda k: a["models"][k]["cv"]))
        self.assertTrue(any("roce" in r for r in a["models"]["tree"]["rules"]))


if __name__ == "__main__":
    unittest.main()
