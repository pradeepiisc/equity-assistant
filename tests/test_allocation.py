"""
The allocation agent on a scratch database: each rule (add on a 52-week high, blow-off / cap / cooldown / SME skips,
trim to the floor, exit on a broken thesis, the panic-low wait, re-entry at a third or one lot), the young-listing
level, and two sessions end to end (order → fill at the next close → book, cash and edge), the once-a-day guard and
the replay agreeing with the live run. Run 2: the exit of a broken name without support (X2) and the hold with it (H2),
the trim of a reversing run (T2), adds near the high (A5), new names (E1) and the breadth gate, the company review's
follow / reduce / skip (model stubbed) and the agent and rules books filling apart. No network, no model.

    python -m unittest tests.test_allocation -v
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from tracker import allocation as al, db

C = al.cfg({})
P = {k: C[k] for k in al.SIGNAL_KEYS}


def feat(close=110.0, hi=100.0, lo=50.0, vr=1.0, sessions=300, **kw):
    f = {"close": close, "sessions": sessions, "vol_ratio": vr, "cloc": 0.8, "sma50": 95.0, "sma200": 80.0,
         "hi60": hi, "hi120": hi, "hi250": hi, "lo60": lo, "lo120": lo, "lo250": lo, "hi_all": hi, "lo_all": lo}
    f.setdefault("hi20", None)
    f.setdefault("lo20", None)
    f.update(kw)
    return f


def pos(held=True, weight=1.0, nav=1e7, sme=False, thesis="intact", **kw):
    p = {"held": held, "value": weight / 100 * nav, "weight": weight, "sme": sme, "thesis": thesis, "pending": False,
         "sessions_since_add": None, "exit_value": None, "lot_inr": None, "devs": {}, "eps_rev": None}
    p.update(kw)
    return p


CTX = {"nav": 1e7, "sme_pct": 5.0}


class Rules(unittest.TestCase):
    def test_add_on_52w_high(self):
        r = al.rule(feat(), pos(weight=1.0), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("A1", "buy", 100000))

    def test_add_capped(self):
        r = al.rule(feat(), pos(weight=4.5), CTX, P, C)
        self.assertEqual(r["inr"], 50000)
        r = al.rule(feat(), pos(weight=5.2), CTX, P, C)
        self.assertEqual(r["action"], "skip")

    def test_spike_half_step_or_news(self):
        r = al.rule(feat(vr=3.5), pos(), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("A3", "buy", 50000))          # no known development
        dv = {"pos": ["2026-11-20 market share 6%"], "neg": [], "n_pos": 1, "n_neg": 0, "capital_90d": False}
        r = al.rule(feat(vr=3.5), pos(devs=dv), CTX, P, C)
        self.assertEqual((r["rule"], r["inr"]), ("A2", 100000))
        self.assertIn("market share", r["reason"])

    def test_outlook_blocks(self):
        neg = {"pos": [], "neg": ["promoter sold ₹5 Cr"], "n_pos": 0, "n_neg": 1, "capital_90d": False}
        self.assertIn("selling", al.rule(feat(), pos(devs=neg), CTX, P, C)["reason"])
        self.assertEqual(al.rule(feat(), pos(eps_rev=-0.15), CTX, P, C)["action"], "skip")
        self.assertEqual(al.rule(feat(), pos(eps_rev=-0.05), CTX, P, C)["action"], "buy")

    def test_revision_led_add(self):
        f = feat(close=95.0, hi=120.0, hi20=90.0, sma50=92.0)                            # under the 52-week high
        r = al.rule(f, pos(eps_rev=0.32), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("A4", "buy", 50000))
        self.assertIsNone(al.rule(f, pos(eps_rev=0.05), CTX, P, C))
        self.assertIsNone(al.rule(feat(close=95.0, hi=120.0, hi20=96.0, sma50=92.0), pos(eps_rev=0.32), CTX, P, C))

    def test_fund_raise_trims_not_exits(self):
        cap = {"pos": [], "neg": [], "n_pos": 0, "n_neg": 0, "capital_90d": True}
        r = al.rule(feat(close=45.0, vr=0.8), pos(weight=2.0, thesis="broken", devs=cap), CTX, P, C)
        self.assertEqual(r["rule"], "T1")
        self.assertIn("raised", r["reason"])

    def test_broken_thesis_no_add(self):
        self.assertEqual(al.rule(feat(), pos(thesis="broken"), CTX, P, C)["action"], "skip")

    def test_cooldown(self):
        r = al.rule(feat(), pos(sessions_since_add=2), CTX, P, C)
        self.assertEqual(r["action"], "skip")
        self.assertEqual(al.rule(feat(), pos(sessions_since_add=5), CTX, P, C)["action"], "buy")

    def test_sme(self):
        big = {"nav": 1e8, "sme_pct": 5.0}
        r = al.rule(feat(), pos(sme=True, weight=0.2, nav=1e8, lot_inr=150000), big, P, C)
        self.assertEqual((r["action"], r["inr"]), ("buy", 150000))
        r = al.rule(feat(), pos(sme=True, weight=0.4, nav=1e8, lot_inr=150000), big, P, C)
        self.assertIn("SME cap", r["reason"])
        r = al.rule(feat(), pos(sme=True, weight=0.2, nav=1e8, lot_inr=150000), {"nav": 1e8, "sme_pct": 23.0}, P, C)
        self.assertEqual(r["action"], "skip")
        self.assertIn("23.0% of the book", r["reason"])

    def test_trim_exit_wait(self):
        bd = feat(close=45.0, vr=0.8)
        r = al.rule(bd, pos(weight=2.0), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("T1", "trim", 150000))
        r = al.rule(bd, pos(weight=2.0, thesis="weakening"), CTX, P, C)
        self.assertEqual(r["rule"], "T1")
        r = al.rule(bd, pos(weight=2.0, thesis="broken"), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("X1", "exit", 200000))
        r = al.rule(feat(close=45.0, vr=2.5), pos(weight=2.0, thesis="broken"), CTX, P, C)
        self.assertEqual((r["rule"], r["action"]), ("W1", "hold"))
        self.assertIsNone(al.rule(feat(close=45.0, vr=1.5), pos(weight=2.0), CTX, P, C))
        self.assertEqual(al.rule(bd, pos(weight=0.4), CTX, P, C)["action"], "skip")

    def test_reentry(self):
        r = al.rule(feat(), pos(held=False, weight=0, exit_value=900000), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("R1", "buy", 300000))
        r = al.rule(feat(), pos(held=False, weight=0, exit_value=900000, sme=True, lot_inr=120000), CTX, P, C)
        self.assertEqual(r["inr"], 120000)
        r = al.rule(feat(close=105.0, hi=120.0, vr=2.5, hi60=100.0), pos(held=False, weight=0, exit_value=900000), CTX, P, C)
        self.assertEqual(r["rule"], "R2")
        self.assertIsNone(al.rule(feat(close=105.0, hi=120.0, vr=14.0, hi60=100.0),
                                  pos(held=False, weight=0, exit_value=900000), CTX, P, C))       # a spike: no re-entry
        self.assertIsNone(al.rule(feat(), pos(held=False, weight=0, exit_value=900000, thesis="broken"), CTX, P, C))
        self.assertIsNone(al.rule(feat(), pos(held=False, weight=0, exit_value=None), CTX, P, C))

    def test_young_listing(self):
        f = feat(sessions=90, hi250=None, lo250=None, hi_all=100.0)
        r = al.rule(f, pos(), CTX, P, C)
        self.assertIn("since listing", r["reason"])
        f["young"] = False                       # an old BSE company new to NSE: its short history is not a 52-week high
        self.assertIsNone(al.rule(f, pos(), CTX, P, C))
        f = feat(sessions=40, hi250=None, lo250=None, hi120=None, lo120=None, hi60=None, lo60=None)
        self.assertIsNone(al.rule(f, pos(), CTX, P, C))


NOSUP = {"promoter": None, "results": None, "any": False}
SUP = {"promoter": "2026-12-01 Promoter X bought 1,00,000 shares", "results": None, "any": True}


def v2(close=100.0, hi=200.0, **kw):
    """Run-2 features: no breakout or breakdown (inside the 52-week range), a month's moves set by kw."""
    base = dict(lo=40.0, r20=0.0, run=0.0, hi10=close, sma10=close, up20=0.05, sma50=close / 1.05, to20=50e5)
    return feat(close=close, hi=hi, **{**base, **kw})


class RulesRun2(unittest.TestCase):
    def test_broken_without_support_exits_and_with_support_holds(self):
        r = al.rule(v2(close=100, hi=200, up20=0.3), pos(support=NOSUP), CTX, P, C)
        self.assertEqual((r["rule"], r["action"]), ("X2", "exit"))
        self.assertIn("sell into the bounce", r["reason"])
        r = al.rule(v2(close=100, hi=200), pos(support=SUP), CTX, P, C)
        self.assertEqual((r["rule"], r["action"]), ("H2", "hold"))
        self.assertIn("Promoter X", r["reason"])

    def test_replays_without_support_keep_run2_off(self):
        self.assertIsNone(al.rule(v2(close=100, hi=200), pos(), CTX, P, C))

    def test_reversing_run_trims_a_third_running_one_is_left(self):
        rev = dict(close=100, hi=130, run=0.40, hi10=120, sma10=110)
        r = al.rule(v2(**rev), pos(support=NOSUP, weight=2.0), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["frac"]), ("T2", "trim", C["trim_frac"]))
        self.assertAlmostEqual(r["inr"], 2e5 / 3, delta=1)
        self.assertEqual(al.rule(v2(**rev), pos(support=SUP), CTX, P, C)["rule"], "H2")
        running = dict(close=119, hi=125, run=0.40, hi10=120, sma10=110, r20=0.30)
        self.assertIsNone(al.rule(v2(**running), pos(support=NOSUP), CTX, P, C))

    def test_add_near_the_high_not_after_a_spike_unless_supported(self):
        r = al.rule(v2(close=100, hi=105, r20=0.08), pos(support=NOSUP), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("A5", "buy", 50000))
        self.assertIsNone(al.rule(v2(close=100, hi=105, r20=0.30), pos(support=NOSUP), CTX, P, C))
        self.assertEqual(al.rule(v2(close=100, hi=105, r20=0.30), pos(support=SUP), CTX, P, C)["rule"], "A5")

    def test_new_name_and_the_breadth_gate(self):
        new = dict(held=False, weight=0.0, candidate=True, support=NOSUP)
        r = al.rule(v2(close=100, hi=105, r20=0.08), pos(**new), CTX, P, C)
        self.assertEqual((r["rule"], r["action"], r["inr"]), ("E1", "buy", 100000))
        r = al.rule(v2(close=100, hi=105, r20=0.08), pos(**new, regime=-1), CTX, P, C)
        self.assertEqual((r["rule"], r["action"]), ("E1", "skip"))
        self.assertIsNone(al.rule(v2(close=100, hi=105, r20=0.08, to20=1e5), pos(**new), CTX, P, C))

    def test_caps(self):
        rows = [{"r": {"rule": "X2", "action": "exit", "inr": 1, "reason": "x", "depth": d}} for d in (-0.4, -0.7, -0.5)]
        al._caps(rows, C)
        self.assertEqual([x["r"]["action"] for x in rows], ["skip", "exit", "exit"])


class Review(unittest.TestCase):
    def call(self, decision, r, held=True, sme=False):
        from unittest import mock
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript(db.SCHEMA)
        al.ensure(conn)
        st = {"sid": "AAA", "name": "AAA Ltd", "is_sme": int(sme)}
        with mock.patch("tracker.extract.llm_json", return_value={"decision": decision, "confidence": 4, "reason": "because"}):
            return al.review(conn, {"llm": {"client": "x"}}, C, st, v2(), pos(held=held, sme=sme, support=NOSUP), r,
                             "2026-12-18", type("B", (), {"get": lambda self, s: None})())

    def test_mapping(self):
        ex = {"rule": "X2", "action": "exit", "inr": 300000, "reason": "deep"}
        self.assertEqual(self.call("follow", ex)["action"], "exit")
        x = self.call("reduce", ex)
        self.assertEqual((x["action"], round(x["frac"], 3)), ("trim", 0.333))
        self.assertEqual(self.call("skip", ex)["action"], "hold")
        buy = {"rule": "A5", "action": "buy", "inr": 50000, "reason": "near the high"}
        self.assertEqual(self.call("reduce", buy)["inr"], 25000)
        self.assertEqual(self.call("skip", buy)["action"], "skip")
        self.assertEqual(self.call("nonsense", buy)["review"]["decision"], "follow")


def sessions(n: int, end: date) -> list[str]:
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = sqlite3.connect(Path(self.tmp.name) / "t.db")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        al.OUT_DIR = Path(self.tmp.name) / "alloc"
        self.days = sessions(302, date(2026, 12, 4))
        for sid, sme in (("AAA", 0), ("BBB", 0), ("FIL", 0)):
            self.conn.execute("INSERT INTO stocks(sid, isin, name, nse_symbol, price_exch, in_portfolio, is_sme) "
                              "VALUES(?,?,?,?, 'NSE', 1, ?)", (sid, "IN" + sid, sid + " Ltd", sid, sme))
            self.conn.execute("INSERT INTO holdings(account, isin, sid, quantity, avg_price, last_price) VALUES('X',?,?,?,100,100)",
                              ("IN" + sid, sid, 100000 if sid == "FIL" else 1000))
        # AAA flat at 100 then a new high on the second-to-last day; BBB flat at 100 then a quiet new low
        for i, d in enumerate(self.days[:-1]):
            a = 100.0 if i < 300 else 120.0
            b = 100.0 if i < 300 else 80.0
            self.bar("AAA", d, a, 1000)
            self.bar("BBB", d, b, 500)
            self.bar("FIL", d, 100.0, 1000)
        self.conn.execute("CREATE TABLE IF NOT EXISTS exits (sid TEXT NOT NULL, account TEXT NOT NULL, exited_on TEXT NOT NULL, "
                          "quantity REAL, avg_price REAL, PRIMARY KEY (sid, account, exited_on))")
        self.conn.execute("INSERT INTO exits(sid, account, exited_on, quantity, avg_price) VALUES('ZZZ','X','2026-06-01',10,10)")

    def bar(self, sid, d, c, v):
        self.conn.execute("INSERT INTO prices(exch, code, d, isin, series, open, high, low, close, prev_close, volume, turnover) "
                          "VALUES('NSE',?,?,?,'EQ',?,?,?,?,?,?,?)", (sid, d, "IN" + sid, c, c, c, c, c, v, v * c))

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_two_sessions(self):
        out = al.run(self.conn, {})
        self.assertEqual(out["d"], self.days[-2])
        calls = {r["sid"]: dict(r) for r in self.conn.execute("SELECT * FROM alloc_daily WHERE rule IS NOT NULL")}
        self.assertEqual(calls["AAA"]["rule"], "A1")
        self.assertEqual(calls["BBB"]["rule"], "T1")
        self.assertEqual(al.run(self.conn, {})["skipped"][:4], "done")
        led = {(r["sid"], r["side"]) for r in self.conn.execute("SELECT sid, side FROM proposals WHERE agent='alloc'")}
        self.assertEqual(led, {("AAA", "add"), ("BBB", "reduce")})
        nav0 = sum(r["value"] for r in self.conn.execute("SELECT value FROM alloc_book WHERE book='agent'"))
        self.assertAlmostEqual(nav0, 1000 * 120 + 1000 * 80 + 100000 * 100)
        # next session: both fill at its close
        self.bar("AAA", self.days[-1], 121.0, 1000)
        self.bar("BBB", self.days[-1], 80.0, 500)
        self.bar("FIL", self.days[-1], 100.0, 1000)
        out = al.run(self.conn, {})
        st = {r["sid"]: r["status"] for r in self.conn.execute("SELECT sid, status FROM alloc_orders")}
        self.assertEqual(st, {"AAA": "filled", "BBB": "filled"})
        b = {r["sid"]: r["value"] for r in self.conn.execute("SELECT sid, value FROM alloc_book WHERE book='agent'")}
        buy = round(0.01 * nav0)                                       # 1% of the book on the decision day
        self.assertAlmostEqual(b["AAA"], 121000 + buy * (1 - C["cost"]), delta=1)
        nav1 = 121000 + buy * (1 - C["cost"]) + 80000 + 1e7
        self.assertAlmostEqual(b["BBB"], 0.005 * nav1, delta=5)         # trimmed to 0.5% at the fill
        cin, cout = al._cash(self.conn)
        self.assertEqual(round(cin), buy)
        self.assertGreater(cout, 0)
        self.assertEqual(out["session"], 2)
        # the replay of the same sessions under the same parameters makes the same fills
        rp = al.replay(self.conn, P, C, al.counted(self.conn))
        self.assertEqual(rp["trades"], 2)
        self.assertTrue((al.OUT_DIR / f"day-{self.days[-1]}.md").exists())

    def test_review_splits_the_books(self):
        from unittest import mock
        ans = lambda conn, settings, prompt, **kw: {"decision": "reduce" if "BBB" in prompt else "follow", "reason": "r"}  # noqa: E731
        with mock.patch("tracker.extract.llm_json", side_effect=ans):
            al.run(self.conn, {"llm": {"client": "x"}})
        self.bar("AAA", self.days[-1], 121.0, 1000)
        self.bar("BBB", self.days[-1], 80.0, 500)
        self.bar("FIL", self.days[-1], 100.0, 1000)
        al.run(self.conn, {})
        b = {(r["book"], r["sid"]): r["value"] for r in self.conn.execute("SELECT book, sid, value FROM alloc_book")}
        self.assertAlmostEqual(b[("agent", "BBB")], 80000 * 2 / 3, delta=1)        # the review: a third only
        self.assertLess(b[("rules", "BBB")], 60000)                                # the rule: down to 0.5% of the book
        self.assertAlmostEqual(b[("frozen", "BBB")], 80000, delta=1)
        nav = {r["book"]: r for r in self.conn.execute("SELECT * FROM alloc_nav WHERE d=?", (self.days[-1],))}
        self.assertEqual(set(nav), {"agent", "rules", "frozen"})

    def test_feedback_and_milestone(self):
        al.run(self.conn, {})
        al.add_feedback(self.conn, "don't trim names with promoter buying")
        out = al.milestone(self.conn, 1, {}, notify=False)
        text = Path(out["report"]).read_text()
        self.assertIn("promoter buying", text)
        self.assertIn("Agent (rules + review) vs frozen", text)


if __name__ == "__main__":
    unittest.main()
