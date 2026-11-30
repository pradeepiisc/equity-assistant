"""
Failure injection: a job that raises, a hook that raises inside zones, the model erroring or out of budget, an AI
override whose own text was dropped, a locked database, a tick step outside the job guard, and the network down.
The rule: one failure must never stop zones or the tick, and must leave a trace.

    python -m unittest tests.test_failures -v
"""
from __future__ import annotations

import json
import sqlite3
import unittest
from datetime import date
from unittest import mock

from tests import fixtures as fx
from tracker import db as tdb
from tracker import jobs, ledger, zones

D, P = fx.D, fx.P


class ScratchPaths:
    """Point tracker.db.connect() / session() at the scratch database for the duration of a test."""

    def __init__(self, scratch: fx.Scratch):
        self.p = [mock.patch.object(tdb, "DB_PATH", scratch.path), mock.patch.object(tdb, "TRACKER_DIR", scratch.dir)]

    def __enter__(self):
        for p in self.p:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.p:
            p.stop()


class JobGuard(unittest.TestCase):
    def test_a_raising_job_is_logged_and_does_not_raise(self):
        s = fx.Scratch()
        try:
            with ScratchPaths(s), mock.patch("builtins.print"):
                def boom(conn):
                    raise RuntimeError("hook broke")
                self.assertFalse(jobs._run("pm", boom))
            r = s.conn.execute("SELECT job, ok, message FROM job_runs").fetchone()
            self.assertEqual((r["job"], r["ok"]), ("pm", 0))
            self.assertIn("hook broke", r["message"])
        finally:
            s.close()

    def test_a_locked_database_fails_the_job_without_raising(self):
        s = fx.Scratch()
        holder = sqlite3.connect(s.path)
        holder.execute("BEGIN EXCLUSIVE")
        try:
            real = sqlite3.connect
            with ScratchPaths(s), mock.patch("builtins.print"), \
                    mock.patch.object(tdb.sqlite3, "connect", lambda p, timeout=60: real(p, timeout=0.05)):
                self.assertFalse(jobs._run("ledger", lambda conn: conn.execute("INSERT INTO kv(k, v) VALUES('x','1')")))
        finally:
            holder.rollback()
            holder.close()
            s.close()

    @fx.known("F28")                          # a step outside _run (reconcile_candidates) raising skips zones and the rest
    def test_a_tick_step_outside_the_guard_does_not_skip_zones(self):
        s = fx.Scratch()
        called = []
        stubs = {n: mock.patch.object(jobs, n, (lambda n: lambda *a, **k: called.append(n))(n))
                 for n in dir(jobs) if n.endswith("_job")}
        try:
            with ScratchPaths(s), mock.patch("builtins.print"), mock.patch.object(jobs, "due_feeds", lambda *a: []), \
                    mock.patch.object(jobs, "_sh_signature", lambda: "x"), \
                    mock.patch("tracker.notes.changed", lambda conn: False), \
                    mock.patch("tracker.financials.reconcile_candidates", side_effect=RuntimeError("bad kv")):
                for p in stubs.values():
                    p.start()
                try:
                    jobs._tick(push=False, force=False)
                except RuntimeError:
                    pass
                finally:
                    for p in stubs.values():
                        p.stop()
            self.assertIn("zones_job", called)
        finally:
            s.close()


class ZonesWorld(unittest.TestCase):
    """A held stock at its bull case at 10:15 — the rule says Book profits; the model is on."""

    def setUp(self):
        self.db = fx.Scratch()
        self.db.stock("AAA")
        closes = fx.uptrend(260, 300.0, 0.002)
        self.db.prices("AAA", closes, date(2026, 11, 27))
        self.db.levels("AAA", "2026-11-27", 350.0, 430.0, 520.0)
        self.db.quote("AAA", fx.at(D, "10:15"), 515.0, closes[-1])
        self.db.conn.commit()
        self.s = fx.settings(llm=True)
        self.s["llm"]["enabled"] = True
        self.paths = ScratchPaths(self.db)
        self.paths.__enter__()

    def tearDown(self):
        self.paths.__exit__(None, None, None)
        self.db.close()

    def run_zones(self, hm="10:15", ai=True):
        with mock.patch("builtins.print"):
            return zones.run(self.db.conn, self.s, now=fx.at(D, hm), ai=ai)

    def verdict_event(self):
        return self.db.conn.execute("SELECT severity, title, detail, data, source FROM events WHERE type='zone_verdict'").fetchone()

    def test_a_model_error_falls_back_to_the_rule_and_is_reported(self):
        with mock.patch.object(zones, "ask_ai", side_effect=TimeoutError("azure")):
            out = self.run_zones()
        self.assertTrue(out.get("ai_errors"))
        ev = self.verdict_event()
        self.assertEqual(json.loads(ev["data"])["verdict"], "Book profits")
        self.assertNotIn("gpt-4.1", ev["source"])

    @fx.known("F22")                          # zone_signals keeps no reason for a missing AI verdict
    def test_the_stored_row_says_why_there_is_no_ai_verdict(self):
        with mock.patch.object(zones, "ask_ai", side_effect=TimeoutError("azure")):
            self.run_zones()
        r = self.db.conn.execute("SELECT * FROM zone_signals WHERE sid='AAA'").fetchone()
        self.assertTrue("ai_status" in r.keys() or (r["ai"] and "error" in r["ai"]), dict(r))

    @fx.known("F22")                          # after one error the same situation is never asked again that day
    def test_a_model_error_is_retried_on_the_next_pass(self):
        with mock.patch.object(zones, "ask_ai", side_effect=TimeoutError("azure")):
            self.run_zones("10:15")
        ok = {"verdict": "Book profits", "agrees_with_rule": True, "headline": "h", "reasons": [], "risks": [], "plan": ""}
        self.db.quote("AAA", fx.at(D, "10:30"), 515.0, 503.66)
        with mock.patch.object(zones, "ask_ai", return_value=ok) as m:
            self.run_zones("10:30")
        self.assertTrue(m.called)

    def test_a_ledger_hook_error_does_not_stop_zones(self):
        with mock.patch.object(ledger, "record", side_effect=sqlite3.OperationalError("locked")):
            out = self.run_zones(ai=False)
        self.assertEqual(out["events"], 1)

    @fx.known("F26")                          # the zones → ledger hook swallows the error and nothing records it
    def test_a_ledger_hook_error_is_counted(self):
        with mock.patch.object(ledger, "record", side_effect=sqlite3.OperationalError("locked")):
            out = self.run_zones(ai=False)
        self.assertTrue(out.get("ledger_errors"), out)

    @fx.known("F5")                           # an AI override whose own text was dropped shows the rule's text
    def test_an_override_never_shows_the_rule_s_reasoning(self):
        ai = {"verdict": "Exit", "agrees_with_rule": False, "override": "", "headline": "", "reasons": [], "risks": [],
              "plan": "", "confidence": "high"}
        with mock.patch.object(zones, "ask_ai", return_value=ai):
            self.run_zones()
        ev = self.verdict_event()
        self.assertEqual(json.loads(ev["data"])["verdict"], "Exit")
        self.assertNotIn("the market already pays the upside", ev["title"] + ev["detail"])


class NetworkDown(unittest.TestCase):
    def test_price_sync_survives_a_dead_network_and_marks_nothing(self):
        from tracker import prices
        s = fx.Scratch()

        class H:
            def get(self, url, **kw):
                raise ConnectionError("no route to host")

        saved = prices.read_cache
        prices.read_cache = lambda *a, **k: None
        try:
            out = prices.sync(s.conn, H(), days=3, log=lambda *a: None, until=date(2026, 11, 27))
            self.assertEqual(out["holidays"], 0)
            self.assertEqual(s.conn.execute("SELECT COUNT(*) FROM trading_days").fetchone()[0], 0)
        finally:
            prices.read_cache = saved
            s.close()


if __name__ == "__main__":
    unittest.main()
