"""
The thesis analyst on a scratch database: each flag fires and clears, price counts once, the three broken rules,
broken staying broken until a repair signal, unknown, the column contract pm.py reads, the challenges channel
(confirm / re-underwrite), the number check on the written reason, and shadow mode. No network, no model.

    python -m unittest tests.test_thesis -v
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from tracker import db, thesis, valuation
from tracker.util import IST

NOW = datetime(2026, 11, 30, 18, 0, tzinfo=IST)
C = thesis.cfg({})
CALM = {"d": "2026-11-27", "last10": [500.0] * 10, "below200": 0, "above200": 20, "r40": 0.02, "rel40": 1.0}
WEAK = {"d": "2026-11-27", "last10": [500.0] * 10, "below200": 15, "above200": 5, "r40": -0.2, "rel40": -18.0}
MID = {"d": "2026-11-27", "last10": [500.0] * 10, "below200": 8, "above200": 12, "r40": -0.05, "rel40": -4.0}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = sqlite3.connect(Path(self.tmp.name) / "t.db")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                self.conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
        thesis.ensure(self.conn)
        self.conn.execute("INSERT INTO stocks(sid, name, nse_symbol, price_exch, in_portfolio) VALUES('AAA','Aaa Ltd','AAA','NSE',1)")
        # levels: bear 400 / base 600 / bull 900, anchored 1 Oct
        self.conn.execute("INSERT INTO scenario_history(sid, d, close, bear, base, bull, anchor_d, triggers) VALUES"
                          "('AAA','2026-10-01',500,400,600,900,'2026-10-01','{\"kinds\": [], \"text\": []}')")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def s(self):
        return self.conn.execute("SELECT * FROM stocks WHERE sid='AAA'").fetchone()

    def derive(self, price=CALM, prev=None, c=C):
        return thesis.derive(self.conn, self.s(), prev, price, c, NOW)

    # fixtures
    def review(self, period, end, verdict, updated="2026-11-10T18:00:00+05:30"):
        self.conn.execute("INSERT INTO results_reviews(sid, period, period_end, review, updated_at) VALUES('AAA',?,?,?,?)",
                          (period, end, json.dumps({"verdict": verdict}), updated))

    def quarter(self, end, pat, filed="2026-11-10"):
        self.conn.execute("INSERT INTO financials_q(sid, period_end, months, basis, revenue_cr, pat_cr, filed_at) "
                          "VALUES('AAA',?,3,'consolidated',100,?,?)", (end, pat, filed))

    def event(self, typ, d="2026-11-20", severity="high", data=None, kind="filing"):
        self.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title, data, backfill) VALUES"
                          "('AAA',?,?,?,?,?,?,?,0)", (d + "T10:00:00+05:30", d, kind, typ, severity, typ, json.dumps(data or {})))

    def stored(self, r, at="2026-11-01T18:00:00+05:30"):
        prev = thesis.get(self.conn, "AAA")
        thesis._write(self.conn, "AAA", r, prev, "rules", at)
        return thesis.get(self.conn, "AAA")


class Flags(Base):
    def test_clean_is_intact(self):
        r = self.derive()
        self.assertEqual((r["state"], r["flags"]), ("intact", []))

    def test_each_flag(self):
        self.review("Q2 FY27", "2026-09-30", "behind")                                     # F1
        self.quarter("2025-09-30", 10.0, "2025-11-10")
        self.quarter("2026-09-30", 8.5)                                                    # F2: −15%
        for st in ("missed", "missed", "delivered"):                                       # F3: 33% of 3
            self.conn.execute("INSERT INTO commitment_checks(sid, status) VALUES('AAA', ?)", (st,))
        r = self.derive(WEAK)                                                              # F9
        self.assertEqual(r["flags"], ["F1", "F2", "F3", "F9"])
        self.assertEqual(r["state"], "broken")
        self.assertEqual(r["evidence"]["F3"][0]["t"], "commitment_checks")

    def test_order_book_fall_unless_recent_wins(self):
        for i, (d, v) in enumerate((("2025-09-30", 1000), ("2026-09-30", 850))):
            self.conn.execute("INSERT INTO order_book_history(sid, as_of, value_cr, scope, verified, method, doc_id) "
                              "VALUES('AAA',?,?,'total',1,'llm',?)", (d, v, i + 1))
        self.assertIn("F4", self.derive()["flags"])
        self.conn.execute("INSERT INTO orders(sid, announced_on, value_cr, dated) VALUES('AAA','2026-11-15',90,1)")
        self.assertNotIn("F4", self.derive()["flags"])                                     # 90 ≥ 10% of 850

    def test_view_trigger_missed_not_delayed(self):
        v = {"triggers": [{"trigger": "plant", "status": "delayed"}]}
        self.conn.execute("INSERT INTO company_view(sid, view, updated_at) VALUES('AAA', ?, '2026-11-01')", (json.dumps(v),))
        self.assertNotIn("F5", self.derive()["flags"])
        v["triggers"][0]["status"] = "missed"
        self.conn.execute("UPDATE company_view SET view=?", (json.dumps(v),))
        self.assertIn("F5", self.derive()["flags"])

    def test_news_calibration(self):
        self.event("anchor_exit", severity="medium", data={"from": 1.1, "to": None}, kind="shareholding")
        self.event("litigation", severity="medium")
        self.event("promoters_down", severity="medium", data={"from": 60.0, "to": 59.0}, kind="shareholding")
        self.event("litigation", d="2026-07-01")                                           # older than 90 days
        self.assertNotIn("F6", self.derive()["flags"])
        self.event("investor_exit", data={"from": 3.5, "to": None}, kind="shareholding")
        r = self.derive()
        self.assertIn("F6", r["flags"])
        self.assertEqual(r["state"], "weakening")

    def test_story_test_commitments_not_counted_twice(self):
        self.conn.execute("UPDATE scenario_history SET triggers=?", (json.dumps(
            {"kinds": ["commitments", "margin"], "text": ["only 40% of 5 checked commitments kept", "margin -3.0 pts"]}),))
        r = self.derive()
        self.assertEqual(r["flags"], ["F7"])
        self.assertEqual(len(r["evidence"]["F7"]), 1)

    def test_below_bear(self):
        p = dict(CALM, last10=[370.0] * 6 + [420.0] * 4)                                   # 6 under 380
        self.assertIn("F8", self.derive(p)["flags"])

    def test_unknown(self):
        self.conn.execute("DELETE FROM scenario_history")
        self.assertEqual(self.derive(None)["state"], "unknown")


class Broken(Base):
    def test_price_counts_once(self):
        self.quarter("2025-09-30", 10.0, "2025-11-10")
        self.quarter("2026-09-30", 8.0)                                                    # F2
        p = dict(WEAK, last10=[370.0] * 10)                                                # F8 + F9
        r = self.derive(p)
        self.assertEqual((r["n"], r["state"]), (2, "weakening"))

    def test_two_quarters_behind_with_pat_down(self):
        self.review("Q1 FY27", "2026-06-30", "behind")
        self.review("Q2 FY27", "2026-09-30", "behind")
        self.quarter("2025-09-30", 10.0, "2025-11-10")
        self.quarter("2026-09-30", 7.0)                                                    # −30%
        r = self.derive()
        self.assertEqual((r["n"], r["state"]), (2, "broken"))
        self.assertIn("both behind", r["reasons"][0])

    def test_pledge_and_promoter_selling(self):
        self.event("pledge")
        self.assertEqual(self.derive()["state"], "weakening")
        self.event("bulk_deal_sell", kind="deal", data={"client_type": "promoter"})
        self.assertEqual(self.derive()["state"], "broken")


class Transitions(Base):
    def test_broken_waits_for_repair_then_weakening_then_intact(self):
        self.review("Q2 FY27", "2026-09-30", "behind", updated="2026-10-20T18:00:00+05:30")
        for st in ("missed", "missed", "delivered"):
            self.conn.execute("INSERT INTO commitment_checks(sid, status) VALUES('AAA', ?)", (st,))
        st = self.stored(self.derive(WEAK), at="2026-11-01T18:00:00+05:30")               # F1 F3 F9 → broken
        self.assertEqual(st["state"], "broken")
        self.conn.execute("DELETE FROM commitment_checks")                                 # rule cleared, price neutral
        r = self.derive(MID, prev=st)
        self.assertEqual(r["state"], "broken")
        self.assertIn("waiting for a repair signal", r["reasons"][0])
        self.assertIn("F9", r["flags"])                                                    # price not yet recovered
        self.conn.execute("UPDATE results_reviews SET review=?, updated_at='2026-11-20T18:00:00+05:30'",
                          (json.dumps({"verdict": "ahead"}),))
        r = self.derive(CALM, prev=st)                                                     # results ahead + price back
        self.assertEqual(r["state"], "weakening")
        self.assertTrue(any("results ahead" in x for x in r["repair"]))
        st = self.stored(r, at="2026-11-25T18:00:00+05:30")
        self.assertEqual(self.derive(CALM, prev=st)["state"], "intact")

    def test_history_records_transitions_only(self):
        self.stored(self.derive())
        self.stored(self.derive(), at="2026-11-02T18:00:00+05:30")
        self.event("pledge")
        self.stored(self.derive(), at="2026-11-03T18:00:00+05:30")
        h = [tuple(r) for r in self.conn.execute("SELECT from_state, to_state FROM thesis_history ORDER BY id")]
        self.assertEqual(h, [(None, "intact"), ("intact", "weakening")])


class Contract(Base):
    def test_pm_reads_the_columns(self):
        self.stored(self.derive())
        r = self.conn.execute("SELECT state, as_of, reasons FROM thesis_state WHERE sid=? AND substr(as_of,1,10) <= ? "
                              "ORDER BY as_of DESC LIMIT 1", ("AAA", "2026-11-30")).fetchone()       # pm.gather's query
        self.assertEqual(r["state"], "intact")
        self.assertIsInstance(json.loads(r["reasons"]), list)
        cols = [x[1] for x in self.conn.execute("PRAGMA table_info(thesis_state)")]
        self.assertEqual(cols, ["sid", "state", "as_of", "reasons", "evidence", "levels", "updated_by"])
        lv = thesis.get(self.conn, "AAA")["levels"]
        self.assertEqual((lv["bear"], lv["base"], lv["bull"]), (400, 600, 900))

    def test_for_zone(self):
        self.event("pledge")
        self.stored(self.derive())
        self.assertTrue(thesis.for_zone(self.conn, "AAA").startswith("Thesis analyst: weakening since 2026-11-01"))


class Challenges(Base):
    def setUp(self):
        super().setUp()
        self.conn.execute("INSERT INTO valuations(sid, created_at, memo) VALUES('AAA', ?, '{}')", (NOW.isoformat(),))
        self.conn.execute("UPDATE scenario_history SET anchor_d='2026-11-28', d='2026-11-28'")

    def test_confirmed(self):
        self.stored(self.derive())
        cid = thesis.challenge(self.conn, "auditor", "AAA", "the story is broken", proposal_id=7)
        res = thesis.answer(self.conn, {}, cid, now=NOW)
        self.assertTrue(res["answer"].startswith("confirmed: intact"), res)
        row = self.conn.execute("SELECT * FROM challenges WHERE id=?", (cid,)).fetchone()
        self.assertEqual((row["status"], row["proposal_id"], row["to_agent"]), ("answered", 7, "thesis"))
        self.assertIsNone(valuation.stale(self.conn, "AAA", {}))
        thesis.close(self.conn, cid)
        self.assertEqual(self.conn.execute("SELECT status FROM challenges WHERE id=?", (cid,)).fetchone()[0], "closed")

    def test_reunderwrite_writes_a_valuation_request(self):
        self.stored(self.derive())
        self.conn.execute("UPDATE scenario_history SET anchor_d='2026-10-01', d='2026-10-01'")
        self.review("Q2 FY27", "2026-09-30", "in_line", updated="2026-11-10T18:00:00+05:30")   # after the anchor
        cid = thesis.challenge(self.conn, "auditor", "AAA", "the levels look old")
        res = thesis.answer(self.conn, {}, cid, now=NOW)
        self.assertTrue(res["answer"].startswith("re-underwriting:"), res)
        self.assertTrue(valuation.stale(self.conn, "AAA", {}).startswith("requested:"))
        self.assertEqual(thesis.get(self.conn, "AAA")["updated_by"], f"challenge:{cid}")

    def test_run_answers_open_challenges_and_stays_shadow(self):
        from tracker.db import kv_set
        kv_set(self.conn, "scenario_watch_day", "2026-11-27")
        kv_set(self.conn, "thesis_price", {"day": "2026-11-27", "median_r40": 0.0, "rows": {"AAA": CALM}})
        cid = thesis.challenge(self.conn, "auditor", "AAA", "check it")
        n_ev = self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        out = thesis.run(self.conn, {}, now=NOW, ai=False)
        self.assertEqual((out["full"], out["evaluated"], out.get("answered")), (True, 1, 1))
        self.assertEqual(self.conn.execute("SELECT status FROM challenges WHERE id=?", (cid,)).fetchone()[0], "answered")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM events").fetchone()[0], n_ev)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0], 0)
        out = thesis.run(self.conn, {}, now=NOW, ai=False)                                 # nothing new
        self.assertEqual((out["full"], out["evaluated"]), (False, 0))
        self.event("pledge")                                                               # a new event → that stock only
        out = thesis.run(self.conn, {}, now=NOW, ai=False)
        self.assertEqual((out["evaluated"], out["changed"]), (1, 1))


class Written(Base):
    def test_number_check_on_the_reason(self):
        self.stored(self.derive())
        self.event("pledge")
        ch = {"sid": "AAA", "name": "Aaa", "from": "intact", "to": "weakening", "reasons": ["news 2026-11-20: pledge"]}
        self.stored(self.derive(), at="2026-11-21T18:00:00+05:30")
        out = thesis.write_reasons(self.conn, {}, C, [ch], ask=lambda p: {"reason": "A pledge of 37% weakens the story."})
        self.assertEqual((out["ai"], out["ai_dropped"]), (0, 1))
        out = thesis.write_reasons(self.conn, {}, C, [ch], ask=lambda p: {"reason": "A promoter pledge on 20 Nov weakens the story."})
        self.assertEqual(out["ai"], 1)
        w = self.conn.execute("SELECT written FROM thesis_history ORDER BY id DESC LIMIT 1").fetchone()[0]
        self.assertIn("promoter pledge", w)
        self.assertEqual(thesis.get(self.conn, "AAA")["updated_by"], "rules+gpt-4.1")


if __name__ == "__main__":
    unittest.main()
