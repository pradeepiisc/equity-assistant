"""
Running a pass again must change nothing: the ledger's first call of the day stands, a re-ingested plan adds no rows,
scoring twice writes no new outcomes, pm / thesis / conviction re-runs keep their tables, zones re-runs raise no
second alert. A swing plan re-made the same evening must leave the ledger matching the last plan.

    python -m unittest tests.test_idempotency -v
"""
from __future__ import annotations

import json
import unittest
from datetime import date

from tests import fixtures as fx
from tracker import conviction, ledger, pm, thesis, zones

D, P = fx.D, fx.P


def count(conn, table: str, where: str = "1") -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}").fetchone()[0]


class LedgerOnce(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()
        self.db.stock("AAA")
        self.live = self.db.dir / "live"
        (self.live / "plans").mkdir(parents=True)
        self.saved = (ledger.SWING_LIVE, pm.SWING_LIVE)
        ledger.SWING_LIVE = pm.SWING_LIVE = self.live

    def tearDown(self):
        ledger.SWING_LIVE, pm.SWING_LIVE = self.saved
        self.db.close()

    def plan(self, syms, free=5, day=D):
        buys = [{"sym": s, "trigger": 100.0, "qty": 999, "value": 99900, "close": 104.0, "rsi2": 3.0, "below": -0.04,
                 "target": 104.0} for s in syms]
        (self.live / "plans" / f"plan_{day}.json").write_text(json.dumps(
            {"plan_for": day, "data_day": P, "made_at": f"{P}T19:10+05:30", "buys": buys, "sells": [],
             "book": {"free": free, "cash_next": 500000, "equity": 500000}}))

    def test_the_first_call_of_the_day_stands(self):
        a = ledger.record(self.db.conn, sid="AAA", agent="zone", side="book", d=D, ref_price=600.0)
        b = ledger.record(self.db.conn, sid="AAA", agent="zone", side="book", d=D, ref_price=640.0)
        self.assertEqual((a, b), (True, False))
        self.assertEqual(self.db.conn.execute("SELECT ref_price FROM proposals").fetchone()[0], 600.0)

    def test_ingesting_the_same_plan_twice_adds_nothing(self):
        self.plan(["AAA", "BBB"])
        self.assertEqual(ledger.ingest_swing(self.db.conn), 2)
        self.assertEqual(ledger.ingest_swing(self.db.conn), 0)
        self.assertEqual(count(self.db.conn, "proposals"), 2)

    @fx.known("F26")                          # a re-made plan that drops a GTT leaves the old GTT open in the ledger
    def test_a_gtt_dropped_by_a_re_made_plan_is_withdrawn(self):
        self.plan(["AAA", "BBB"])
        ledger.ingest_swing(self.db.conn)
        self.plan(["AAA"])                                   # 19:40: the same evening, BBB no longer a candidate
        ledger.ingest_swing(self.db.conn)
        st = self.db.conn.execute("SELECT status FROM proposals WHERE json_extract(evidence,'$.sym')='BBB'").fetchone()[0]
        self.assertEqual(st, "withdrawn")

    @fx.known("F26")                          # a re-made plan with no free slot is skipped, so its GTTs stay "placed"
    def test_a_re_made_plan_with_no_free_slot_withdraws_its_gtts(self):
        self.plan(["AAA"])
        ledger.ingest_swing(self.db.conn)
        self.plan(["AAA"], free=0)
        ledger.ingest_swing(self.db.conn)
        self.assertEqual(count(self.db.conn, "proposals", "status='open'"), 0)

    def test_scoring_twice_writes_nothing_new(self):
        for i in range(25):
            self.db.stock(f"U{i:02d}", held=False, watch=True)
            self.db.prices(f"U{i:02d}", [100.0] * 40, date(2026, 12, 31))
        self.db.prices("AAA", [100.0 + i for i in range(40)], date(2026, 12, 31))
        ledger.record(self.db.conn, sid="AAA", agent="zone", side="add", d=D, ref_price=110.0)
        first = ledger.score(self.db.conn)
        self.assertEqual(first, 3)
        self.assertEqual(ledger.score(self.db.conn), 0)
        self.assertEqual(count(self.db.conn, "outcomes"), 3)


class PmTwice(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()
        self.db.stock("AAA")
        self.db.prices("AAA", [500.0] * 30, date(2026, 11, 27))
        self.db.conn.execute("INSERT INTO pm_bands VALUES('AAA','EQ','20','-',?)", (D,))
        self.db.conn.execute("INSERT INTO kv(k, v) VALUES('pm_surveillance_status', ?)", (json.dumps({"as_of": D, "ok": True}),))
        ledger.record(self.db.conn, sid="AAA", agent="zone", side="reduce", d=D, ref_price=500.0, setup="break50",
                      held=True, evidence={"verdict": "Reduce", "why": "w", "at": f"{D}T15:31:00"})
        self.db.conn.execute("INSERT INTO zone_signals(sid, d, ts, price, verdict, situation, data, rule) VALUES(?,?,?,?,?,?,?,?)",
                             ("AAA", D, f"{D}T15:31:00", 500.0, "Reduce", "break50", json.dumps({"phase": "closed"}),
                              json.dumps({"why": "w", "act": "a"})))
        self.now = fx.at(D, "11:00")

    def tearDown(self):
        self.db.close()

    def test_a_second_pass_is_skipped_and_a_forced_one_duplicates_nothing(self):
        r1 = pm.run(self.db.conn, {}, now=self.now, fetch=False, ai=False)
        self.assertEqual(r1["new"], 1)
        r2 = pm.run(self.db.conn, {}, now=self.now, fetch=False, ai=False)
        self.assertEqual(r2.get("skipped"), "no change")
        pm.run(self.db.conn, {}, now=self.now, fetch=False, ai=False, force=True)
        self.assertEqual(count(self.db.conn, "decisions", "status='recommended'"), 1)
        self.assertEqual(count(self.db.conn, "proposals", "agent='pm'"), 1)


class ThesisAndConvictionTwice(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()
        for sid in ("AAA", "BBB"):
            self.db.stock(sid)
            self.db.prices(sid, fx.uptrend(260, 100.0), date(2026, 11, 30))
            self.db.levels(sid, "2026-11-27", 80.0, 150.0, 200.0)
        self.now = fx.at(D, "19:00")

    def tearDown(self):
        self.db.close()

    def test_thesis_forced_twice_changes_no_state(self):
        thesis.run(self.db.conn, {}, now=self.now, force=True, ai=False)
        h1 = count(self.db.conn, "thesis_history")
        s1 = [tuple(r) for r in self.db.conn.execute("SELECT sid, state FROM thesis_state ORDER BY sid")]
        r2 = thesis.run(self.db.conn, {}, now=self.now, force=True, ai=False)
        self.assertEqual(r2["changed"], 0)
        self.assertEqual(count(self.db.conn, "thesis_history"), h1)
        self.assertEqual([tuple(r) for r in self.db.conn.execute("SELECT sid, state FROM thesis_state ORDER BY sid")], s1)

    def test_conviction_runs_once_a_session_and_a_forced_rerun_writes_no_second_proposal(self):
        r1 = conviction.run(self.db.conn, {}, now=self.now)
        self.assertEqual(r1["checked"], 2)
        self.assertIn("skipped", conviction.run(self.db.conn, {}, now=self.now))
        n = count(self.db.conn, "proposals", "agent='conviction'")
        conviction.run(self.db.conn, {}, now=self.now, force=True)
        self.assertEqual(count(self.db.conn, "proposals", "agent='conviction'"), n)
        self.assertEqual(count(self.db.conn, "conviction_checks"), 2)


class ZonesTwice(unittest.TestCase):
    def test_the_same_reading_raises_one_alert(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            closes = fx.uptrend(260, 300.0, 0.002)
            db.prices("AAA", closes, date(2026, 11, 27))
            db.levels("AAA", "2026-11-27", 350.0, 430.0, 520.0)
            db.quote("AAA", fx.at(D, "10:15"), 515.0, closes[-1])
            db.conn.commit()
            s = fx.settings()
            zones.run(db.conn, s, now=fx.at(D, "10:15"), ai=False)
            zones.run(db.conn, s, now=fx.at(D, "10:18"), ai=False)
            self.assertEqual(count(db.conn, "events", "type='zone_verdict'"), 1)
            self.assertEqual(count(db.conn, "zone_signals"), 1)
            self.assertEqual(count(db.conn, "proposals", "agent='zone'"), 1)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
