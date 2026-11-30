"""
Contracts between agents: the columns and JSON keys each reader takes from another agent's table or file, produced
by the real writers where possible (zones.run, swing.live.make_plan, ledger.record_zone), so a renamed field fails
here before it silently turns a reader's input into "no opinion".

    python -m unittest tests.test_contracts -v
"""
from __future__ import annotations

import json
import unittest
from datetime import date

from tests import fixtures as fx
from tracker import ledger, pm, zones

D, P = fx.D, fx.P


def cols(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


class Tables(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()

    def tearDown(self):
        self.db.close()

    def test_the_columns_readers_rely_on(self):
        need = {
            "thesis_state": {"sid", "state", "as_of", "reasons", "evidence", "levels", "updated_by"},      # pm, zones, conviction
            "proposals": {"id", "created_at", "d", "sid", "agent", "setup", "side", "held", "ref_price", "entry", "target",
                          "horizon_days", "evidence", "expected", "acted", "status", "source"},           # pm, scorecard, review
            "outcomes": {"proposal_id", "horizon", "scored_on", "filled", "fill_price", "ret_pct", "max_fav_pct",
                         "max_adv_pct", "hit", "vs_universe_pct", "trade_ret_pct", "trade_why"},
            "decisions": {"id", "d", "sid", "book", "action", "sources", "reason", "reason_rule", "rules", "size", "rank",
                          "status", "vetoed_by", "made_at", "ledger_id"},
            "challenges": {"id", "created_at", "from_agent", "to_agent", "sid", "proposal_id", "claim", "status", "answer",
                           "answered_at"},
            "zone_signals": {"sid", "d", "ts", "price", "zone", "situation", "verdict", "data", "rule", "ai", "ai_ts", "sig"},
            "conviction_checks": {"sid", "d", "score", "qualified", "eligible", "items", "weight", "target", "gap_inr",
                                  "chase", "proposal_id", "mode"},
            "scenario_history": {"sid", "d", "close", "bear", "base", "bull", "anchor_d", "triggers"},
        }
        for table, want in need.items():
            self.assertLessEqual(want, cols(self.db.conn, table), table)

    def test_the_states_pm_understands(self):
        for st in ("intact", "weakening", "broken", "unknown"):
            self.db.thesis_state("AAA", st)
            got = self.db.conn.execute("SELECT state FROM thesis_state WHERE sid='AAA'").fetchone()[0]
            self.assertIn(got, ("intact", "weakening", "broken", "unknown"))

    def test_the_ledger_sides_cover_every_strong_verdict(self):
        for v in zones.STRONG:
            self.assertIn(v, ledger.SIDE, v)
        self.assertEqual(set(ledger.SIDE.values()) - ledger.DOWN, {"add", "buy"})


class ZoneRowsForPm(unittest.TestCase):
    """pm._zone reads zone_signals.data["phase"], rule why/act, and the ledger evidence's verdict / why / act / at."""

    def test_zones_run_writes_what_pm_reads(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            closes = fx.uptrend(260, 300.0, 0.002)
            db.prices("AAA", closes, date(2026, 11, 27))
            db.levels("AAA", "2026-11-27", 350.0, 430.0, 520.0)
            db.quote("AAA", fx.at(D, "10:15"), 515.0, closes[-1])
            db.conn.commit()
            zones.run(db.conn, fx.settings(), now=fx.at(D, "10:15"), ai=False)
            z = db.conn.execute("SELECT * FROM zone_signals WHERE sid='AAA'").fetchone()
            data, rl = json.loads(z["data"]), json.loads(z["rule"])
            self.assertIn(data["phase"], ("intraday", "closing", "closed"))
            self.assertTrue({"why", "act", "verdict", "situation", "side", "evidence"} <= set(rl))
            p = db.conn.execute("SELECT * FROM proposals WHERE agent='zone'").fetchone()
            ev = json.loads(p["evidence"])
            self.assertTrue({"verdict", "rule_verdict", "why", "act", "at", "ai", "ai_agrees", "levels"} <= set(ev), ev)
            zp = pm._zone(db.conn, D, P)["AAA"]
            self.assertEqual((zp["verdict"], zp["pid"]), ("Book profits", p["id"]))
        finally:
            db.close()


class SwingPlanForLedgerAndPm(unittest.TestCase):
    """ledger.ingest_swing and pm._swing read the plan JSON swing.live writes."""

    def setUp(self):
        from swing import live
        c = fx.uptrend(260, 300.0, 0.002, [-0.03, -0.03, -0.03])
        panel = fx.swing_panel({"KTK": c, "OTH": fx.uptrend(len(c), 200.0)}, date(2026, 11, 27))
        self.w = fx.SwingWorld(panel, ["KTK", "OTH"], live.new_book("2026-11-01", capital=500000, slots=5))
        self.plan = self.w.plan()

    def tearDown(self):
        self.w.close()

    def test_every_key_the_readers_use_is_written(self):
        p = self.plan
        self.assertTrue({"plan_for", "data_day", "made_at", "book", "buys", "sells", "maybe_filled", "delete_gtts"} <= set(p))
        self.assertTrue({"free", "cash_next", "equity"} <= set(p["book"]))
        for b in p["buys"]:
            self.assertTrue({"sym", "trigger", "qty", "close", "rsi2", "below", "target"} <= set(b), b)

    def test_the_plan_round_trips_through_the_ledger_and_pm(self):
        db = fx.Scratch()
        saved = (ledger.SWING_LIVE, pm.SWING_LIVE)
        try:
            db.stock("KTK", held=False, watch=True)
            self.w.save_plan(self.plan)
            ledger.SWING_LIVE = pm.SWING_LIVE = self.w.live.LIVE
            self.assertEqual(ledger.ingest_swing(db.conn), 1)
            sw = pm._swing(db.conn, D)
            self.assertEqual((sw["free"], sw["cash"], [b["sid"] for b in sw["buys"]]), (5, 500000.0, ["KTK"]))
        finally:
            ledger.SWING_LIVE, pm.SWING_LIVE = saved
            db.close()

    @fx.known("F26")                          # one plan with a missing key aborts the whole ledger pass, scoring included
    def test_a_malformed_plan_does_not_stop_scoring(self):
        db = fx.Scratch()
        saved = ledger.SWING_LIVE
        try:
            bad = dict(self.plan)
            bad["buys"] = [{k: v for k, v in b.items() if k != "rsi2"} for b in self.plan["buys"]]
            self.w.save_plan(bad)
            ledger.SWING_LIVE = self.w.live.LIVE
            db.stock("KTK", held=False, watch=True)
            try:
                out = ledger.run(db.conn, force=True)
            except KeyError as exc:
                self.fail(f"ledger.run raised {exc!r} on one malformed plan")
            self.assertIn("scored", out)
        finally:
            ledger.SWING_LIVE = saved
            db.close()


if __name__ == "__main__":
    unittest.main()
