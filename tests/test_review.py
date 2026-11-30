"""
The self-review (tracker/review.py) on synthetic data: a known effect is supported, noise is inconclusive, too little
data is insufficient with no change, a placebo leak and a single dominant stock are caught, Holm is applied, the data
checks fire, the version stamps are written and a re-run changes nothing. No network, no model.

    python -m unittest tests.test_review -v
"""
from __future__ import annotations

import dataclasses
import inspect
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from tracker import db, hypotheses as H, ledger, pm, review, thesis, versions

SOURCE = "source" in inspect.signature(ledger.score).parameters     # the ledger's live / backtest / shadow split
DAYS = [d.date().isoformat() for d in pd.bdate_range("2027-01-04", periods=60)]


class FakeCtx:
    """What review.evaluate needs from the context: sessions, the source, and the placebo pools."""

    def __init__(self, rows, pool_mu=0.0, pool_sd=1.0, seed=1):
        self.rows_, self.sessions, self.source, self.as_of = rows, DAYS, "live", DAYS[-1]
        self.pool_mu, self.pool_sd, self.rng = pool_mu, pool_sd, np.random.default_rng(seed)
        self._pools = {}

    def pool(self, d, h, kind):
        if d not in self._pools:
            self._pools[d] = {f"P{i}": float(x) for i, x in enumerate(self.rng.normal(self.pool_mu, self.pool_sd, 60))}
        return self._pools[d]


def rows_one(mu, sd=1.0, n=40, stocks=12, days=15, seed=0):
    rng = np.random.default_rng(seed)
    return [{"id": f"proposals:{i}", "sid": f"S{i % stocks}", "d": DAYS[i % days], "value": float(rng.normal(mu, sd))}
            for i in range(n)]


def hyp(kind="one", direction=+1, **kw):
    base = H.BY_ID["H11"]
    return dataclasses.replace(base, id=kw.pop("id", "T1"), kind=kind, direction=direction,
                               population=lambda ctx, h: ctx.rows_, **kw)


def pad(res):
    """The test's result plus 14 insufficient ones, so Holm runs across 15 as in the review."""
    filler = []
    for i in range(14):
        h = hyp(id=f"X{i}")
        filler.append(review.evaluate(h, FakeCtx([]), None))
    return review.judge([res] + filler)[0]


class Stats(unittest.TestCase):
    def test_known_effect_supported(self):
        h = hyp()
        r = pad(review.evaluate(h, FakeCtx(rows_one(3.0)), None))
        self.assertEqual(r["status"], "supported")
        self.assertGreater(r["ci_lo"], 0)
        self.assertLess(r["p_holm"], 0.05)
        props = review.refute([r])
        self.assertEqual(len(props), 1)
        self.assertEqual(sorted(props[0]["evidence"]), sorted(x["id"] for x in r["rows"]))

    def test_known_effect_other_way_refuted(self):
        r = pad(review.evaluate(hyp(direction=-1), FakeCtx(rows_one(3.0)), None))
        self.assertEqual(r["status"], "refuted")

    def test_noise_inconclusive(self):
        r = pad(review.evaluate(hyp(), FakeCtx(rows_one(0.0, seed=3)), None))
        self.assertEqual(r["status"], "inconclusive")
        self.assertEqual(review.refute([r]), [])

    def test_below_min_n_insufficient_and_no_change(self):
        for rows in (rows_one(3.0, n=29), rows_one(3.0, n=40, stocks=9), rows_one(3.0, n=40, days=9)):
            r = pad(review.evaluate(hyp(), FakeCtx(rows), None))
            self.assertEqual(r["status"], "insufficient")
        out = {"proposals": review.refute([r])}
        self.assertEqual(out["proposals"], [])
        self.assertEqual(review.recommendation(out), "No change.")

    def test_two_group_needs_min_n_in_each_group(self):
        rows = rows_one(3.0, n=60)
        for i, r in enumerate(rows):
            r["group"] = int(i < 50)                      # 50 vs 10
        r = pad(review.evaluate(hyp(kind="two"), FakeCtx(rows), None))
        self.assertEqual(r["status"], "insufficient")

    def test_placebo_leak_caught(self):
        # the metric is +3 for every stock (a biased baseline): the interval excludes 0 but random stocks do as well
        r = pad(review.evaluate(hyp(), FakeCtx(rows_one(3.0), pool_mu=3.0), None))
        self.assertGreater(r["ci_lo"], 0)
        self.assertEqual(r["status"], "inconclusive")
        self.assertEqual(review.refute([r]), [])

    def test_holm_applied(self):
        self.assertEqual([round(x, 4) for x in review.holm([0.01, 0.04, 0.03])], [0.03, 0.06, 0.06])
        r = review.evaluate(hyp(), FakeCtx(rows_one(3.0)), None)
        r["p"] = 0.01                                     # below 0.05 alone, 0.15 after Holm across 15
        r = pad(r)
        self.assertAlmostEqual(r["p_holm"], 0.15)
        self.assertEqual(r["status"], "inconclusive")

    def test_dominant_stock_flagged_by_leave_one_out(self):
        rows = [{"id": f"p:{i}", "sid": f"S{i % 10}", "d": DAYS[i % 12], "value": -0.1} for i in range(30)]
        rows += [{"id": f"q:{i}", "sid": "BIG", "d": DAYS[i], "value": 5.0} for i in range(10)]
        h = hyp()
        rb = review.robustness(h, rows, +1, 0.0)
        self.assertFalse(rb["loo_ok"])
        self.assertEqual(rb["loo_worst"]["sid"], "BIG")
        r = pad(review.evaluate(h, FakeCtx(rows), None))
        r["status"], r["p_holm"] = "supported", 0.001     # even if it had passed the interval and the placebo
        self.assertFalse(r["loo_ok"])
        self.assertEqual(review.refute([r]), [])

    def test_halves_must_agree(self):
        rows = [{"id": f"p:{i}", "sid": f"S{i % 12}", "d": DAYS[i % 14], "value": 4.0 if i % 14 < 7 else -1.0}
                for i in range(42)]
        self.assertFalse(review.robustness(hyp(), rows, +1, 0.0)["halves_ok"])

    def test_deterministic(self):
        a = review.evaluate(hyp(), FakeCtx(rows_one(1.0)), None)
        b = review.evaluate(hyp(), FakeCtx(rows_one(1.0)), None)
        self.assertEqual((a["ci_lo"], a["ci_hi"], a["p"]), (b["ci_lo"], b["ci_hi"], b["p"]))

    def test_register_hashes_and_refuses_silent_edit(self):
        conn = sqlite3.connect(":memory:")
        self.assertEqual(H.register(conn), [])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0], 15)
        conn.execute("UPDATE hypotheses SET hash='x' WHERE id='H3'")
        self.assertTrue(any("H3 v1 changed without a version bump" in p for p in H.register(conn)))
        self.assertEqual(conn.execute("SELECT hash FROM hypotheses WHERE id='H3'").fetchone()[0], "x")   # not overwritten
        self.assertEqual(len(H.HYPOTHESES), 15)
        self.assertEqual({h.min_n for h in H.HYPOTHESES if h.id != "H8"}, {30})
        self.assertEqual(H.BY_ID["H8"].min_n, 20)


class Scratch(unittest.TestCase):
    """A scratch database: stocks, bars, sessions, ledger rows."""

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
        ledger.ensure(self.conn)
        pm.ensure(self.conn)
        thesis.ensure(self.conn)
        self.days = DAYS[:30]
        for d in self.days:
            self.conn.execute("INSERT INTO trading_days VALUES('NSE', ?, 100, ?)", (d, d))
        for i in range(3):
            sid = f"S{i}"
            self.conn.execute("INSERT INTO stocks(sid, name, nse_symbol, price_exch, in_portfolio) VALUES(?,?,?,'NSE',1)",
                              (sid, sid, sid))
            for k, d in enumerate(self.days):
                if sid == "S2" and k == len(self.days) - 1:
                    continue                                       # S2 has no price on the last session
                c = 100.0 + k
                if sid == "S1" and k >= 3:
                    c = c / 2                                      # a 1:1 bonus on the 4th session (inferred factor 2)
                self.conn.execute("INSERT INTO prices(exch, code, d, open, high, low, close, prev_close, volume) "
                                  "VALUES('NSE',?,?,?,?,?,?,?,1000)", (sid, d, c, c * 1.01, c * 0.99, c, c))
        self.as_of = self.days[-1]

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_version_stamps_written(self):
        ledger.record(self.conn, sid="S0", agent="zone", side="book", d=self.days[0], ref_price=100.0,
                      evidence={"ai": True})
        ledger.record(self.conn, sid="S0", agent="conviction", side="add", d=self.days[0], ref_price=100.0)
        if SOURCE:
            ledger.record(self.conn, sid="S0", agent="zone~bull_trail", side="book", d=self.days[0], ref_price=100.0,
                          source="shadow")
        got = {r["agent"]: r for r in self.conn.execute("SELECT * FROM proposals")}
        st = versions.STAMPS
        self.assertEqual(got["zone"]["rule_version"], st["zone"]["rule_version"])
        self.assertEqual(got["zone"]["code_sha"], st["zone"]["code_sha"])
        self.assertIsNotNone(got["zone"]["code_sha"])
        self.assertEqual(got["conviction"]["code_sha"], st["conviction"]["code_sha"])
        self.assertIsNone(got["conviction"]["model"])                     # a rule-only agent
        if SOURCE:
            self.assertEqual(got["zone~bull_trail"]["rule_version"], st["zone"]["rule_version"])   # base agent's stamps
            self.assertEqual(got["zone~bull_trail"]["source"], "shadow")
        dec = {"sid": "S0", "book": "long", "action": "hold", "sources": [], "reason_rule": "r", "rules": {}, "size": {},
               "rank": None, "status": "recommended", "vetoed_by": []}
        ids, _ = pm.persist(self.conn, self.days[0], [dec], "t")
        r = self.conn.execute("SELECT * FROM decisions WHERE id=?", (ids[0],)).fetchone()
        self.assertEqual((r["rule_version"], r["code_sha"]), (st["pm"]["rule_version"], st["pm"]["code_sha"]))

    @unittest.skipUnless(SOURCE, "ledger without the source split")
    def test_shadow_scored_apart(self):
        ledger.record(self.conn, sid="S0", agent="zone~cand", side="book", d=self.days[0], ref_price=100.0,
                      horizon_days=20, source="shadow")
        self.assertEqual(ledger.score(self.conn), 0)                       # live only
        self.assertGreater(ledger.score(self.conn, source="shadow"), 0)

    def test_data_flags_fire(self):
        d0 = self.days[0]
        # an open proposal never scored, 25 sessions on
        self.conn.execute("INSERT INTO proposals(d, sid, agent, side, status) VALUES(?, 'S0', 'zone', 'book', 'open')",
                          (d0,))
        # a scored call whose 5-session horizon spans S1's bonus
        ledger.record(self.conn, sid="S1", agent="zone", side="book", d=self.days[1], ref_price=101.0, setup="bull_zone")
        pid = self.conn.execute("SELECT id FROM proposals WHERE sid='S1'").fetchone()[0]
        self.conn.execute("INSERT INTO outcomes(proposal_id, horizon, scored_on, filled, ret_pct, vs_universe_pct) "
                          "VALUES(?, 5, ?, 1, -48.0, -48.0)", (pid, self.days[8]))
        # an agent whose job ran ok but which has written nothing for 5 sessions
        self.conn.execute("INSERT INTO zone_signals(sid, d) VALUES('S0', ?)", (self.days[-6],))
        self.conn.execute("INSERT INTO job_runs(job, started_at, ok) VALUES('zones', ?, 1)", (self.as_of + "T15:00",))
        # a stale thesis and a sha changed without a bump
        self.conn.execute("INSERT INTO thesis_state(sid, state, as_of) VALUES('S0', 'intact', ?)", (self.days[-5],))
        self.conn.execute("UPDATE proposals SET rule_version='zone-r1', prompt_version='zone-p1', code_sha='aaaa' "
                          "WHERE id=?", (pid,))
        self.conn.execute("INSERT INTO proposals(d, sid, agent, side, status, rule_version, prompt_version, code_sha) "
                          "VALUES(?, 'S2', 'zone', 'book', 'scored', 'zone-r1', 'zone-p1', 'bbbb')",
                          (self.days[2],))
        ctx = review.Ctx(self.conn, self.as_of)
        self.assertEqual(ctx.ledger("zone", ("book",), 5), [])               # left out ...
        flags = {f["check"]: f for f in review.data_checks(self.conn, ctx)}
        self.assertIn(f"proposals:{pid}", flags["ex_date"]["ids"])          # ... and flagged
        self.assertIn("open_past_horizon", flags)
        self.assertIn("stale_prices", flags)
        self.assertIn("stocks:S2", flags["stale_prices"]["ids"])
        self.assertIn("agent_silent", flags)
        self.assertIn("stale_thesis", flags)
        self.assertIn("missing_zone_day", flags)
        self.assertIn("sha_without_bump", flags)

    def test_rerun_idempotent_and_low_event(self):
        rdir = Path(self.tmp.name) / "reviews"
        a = review.run(self.conn, self.as_of, reviews_dir=rdir)
        self.conn.commit()
        snap = lambda: [tuple(r) for r in self.conn.execute(
            "SELECT * FROM hypothesis_results ORDER BY hid, win, horizon")]
        first, md1 = snap(), (rdir / f"review-{self.as_of}.md").read_text()
        b = review.run(self.conn, self.as_of, reviews_dir=rdir)
        self.conn.commit()
        self.assertEqual(a["review_id"], b["review_id"])
        self.assertEqual(snap(), first)
        self.assertEqual((rdir / f"review-{self.as_of}.md").read_text(), md1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0], 1)
        ev = self.conn.execute("SELECT * FROM events WHERE type='review'").fetchall()
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["severity"], ev[0]["kind"]), ("low", "system"))
        self.assertTrue(all(r["status"] == "insufficient" for r in a["results"]))
        self.assertEqual(review.recommendation(a), "No change.")
        self.assertIn("No change.", md1)
        self.assertTrue((rdir / "hypotheses.md").exists())

    def test_schedule_every_5th_scored_session(self):
        from unittest import mock
        with mock.patch.object(review, "default_as_of", lambda conn: self.as_of):
            self.assertIsNone(review.due(self.conn))                        # the ledger hasn't scored the session
            db.kv_set(self.conn, "ledger_scored_for", self.as_of)
            self.assertEqual(review.due(self.conn), self.as_of)             # first review
            db.kv_set(self.conn, "review_last", self.days[-5])              # 4 sessions ago
            self.assertIsNone(review.due(self.conn))
            db.kv_set(self.conn, "review_last", self.days[-6])              # 5 sessions ago
            self.assertEqual(review.due(self.conn), self.as_of)
            with mock.patch.object(review, "run", lambda conn, as_of: {"results": [], "flags": [], "proposals": [],
                                                                         "md_path": Path("review-x.md")}):
                self.assertEqual(review.scheduled(self.conn)["as_of"], self.as_of)
            self.assertEqual(db.kv_get(self.conn, "review_last"), self.as_of)
            self.assertEqual(review.scheduled(self.conn), {})               # not due again until 5 more sessions

    def test_dry_run_writes_nothing(self):
        out = review.run(self.conn, self.as_of, dry_run=True, reviews_dir=Path(self.tmp.name) / "r")
        self.assertIn("# Tracker review", out["md"])
        self.assertFalse((Path(self.tmp.name) / "r").exists())
        self.assertIsNone(self.conn.execute("SELECT name FROM sqlite_master WHERE name='reviews'").fetchone())


if __name__ == "__main__":
    unittest.main()
