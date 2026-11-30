"""
The audit's five traces (data/tracker/reviews/audit-2026-11-30.md §2), through the real code paths: zones.rule /
zones.run, pm.gather / pm.decide, swing.live.make_plan and the ledger. Each test states the behaviour the system
should have. One that fails because of a known audit finding is marked expectedFailure with the finding number; it
starts passing when that fix lands (and unittest then reports an "unexpected success" — remove the marker).

    python -m unittest tests.test_scenarios -v
"""
from __future__ import annotations

import json
import unittest
from datetime import date, timedelta

from tests import fixtures as fx
from tests.test_pm import B, C, F, INP, Z, one
from tracker import ledger, pm, zones

D, P = fx.D, fx.P
NO_NEWS = {"items": [], "negative": [], "results_recent": False}
LV = {"bear": 400.0, "base": 500.0, "bull": 600.0, "anchor_d": "2026-11-27", "fy": "FY28", "eps": 25.0, "base_pe": 20.0,
      "rule": "t", "trigger_kinds": [], "triggers": []}
FEAT = {"close": 410.0, "prev": 415.0, "vmed50": 1e5, "close20": 470.0, "sma": {20: 450.0, 50: 480.0, 100: 470.0, 200: 430.0},
        "fresh": {20: False, 50: False, 100: False, 200: False}, "yday_blowoff": False}


def sig(ltp: float, prev: float, low: float, high: float, hm: str = "15:31") -> dict:
    q = {"ltp": ltp, "prev_close": prev, "low": low, "high": high, "open": prev, "volume": 1e5, "ts": f"{D}T{hm}:00", "n": 20}
    return zones.signals(q, FEAT, LV, False, {}, fx.at(D, hm), 0.05)


# ── trace 1: a held stock falling for days near its bear case, thesis intact ──────────────────────────────

class Trace1BearZoneIntact(unittest.TestCase):
    def test_zone_adds_at_the_bear_case_on_a_recovering_close(self):
        s = sig(405.0, 412.0, 396.0, 414.0)                       # in the bear zone, closing at 50% of the range
        r = zones.rule(s, LV, {"intact": True, "flags": []}, NO_NEWS, True, "closed")
        self.assertEqual((r["situation"], r["verdict"]), ("bear_zone", "Add more"))

    @fx.known("F8")                                 # audit finding F8: below_bear counts as company bad news
    def test_the_below_bear_event_does_not_block_the_add(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            db.event("AAA", fx.at(P, "18:20"), "below_bear", "high", "AAA closed below its bear case", kind="valuation")
            nw = zones.news(db.conn, "AAA", fx.at(D, "15:31"))
            th = zones.thesis(db.conn, "AAA", LV, nw)
            r = zones.rule(sig(405.0, 412.0, 396.0, 414.0), LV, th, nw, True, "closed")
            self.assertEqual(r["verdict"], "Add more", (nw["negative"], r))
        finally:
            db.close()

    def test_pm_keeps_both_books_and_puts_the_agreeing_gtt_first(self):
        inp = INP([B("X", 1), B("A", 2)], {"A": Z("Add more")}, {"A": F(thesis={"state": "intact"})}, free=1)
        decs = pm.decide(inp, C)
        self.assertEqual((one(decs, "A", "swing")["action"], one(decs, "A", "swing")["rank"]), ("buy", 1))
        self.assertEqual(one(decs, "A", "long")["action"], "add")
        self.assertEqual(one(decs, "X", "swing")["action"], "skip")

    @fx.known("F3")                                 # audit finding F3 / §3 rule 7: pm does not read conviction rows
    def test_pm_weighs_a_conviction_add(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            ledger.record(db.conn, sid="AAA", agent="conviction", side="add", d=D, ref_price=410.0, setup="conviction",
                          held=True, horizon_days=20, evidence={"score": 6})
            inp = pm.gather(db.conn, date.fromisoformat(D), pm.Sessions(db.conn), C)
            decs = pm.decide(inp, C)
            self.assertTrue(any(d["sid"] == "AAA" and d["book"] == "long" for d in decs), decs)
        finally:
            db.close()


# ── trace 2: up 25%, conviction says add, zones says Book profits ─────────────────────────────────────────

class Trace2ConvictionVsBook(unittest.TestCase):
    def test_zone_books_half_at_the_bull_case(self):
        s = sig(598.0, 590.0, 588.0, 602.0, "10:15")
        r = zones.rule(s, LV, {"intact": True, "flags": []}, NO_NEWS, True, "intraday")
        self.assertEqual((r["situation"], r["verdict"]), ("bull_zone", "Book profits"))
        l = one(pm.decide(INP(zone={"A": Z("Book profits")}), C), "A", "long")
        self.assertEqual((l["action"], l["size"]["qty"]), ("reduce", 500))          # half of 1,000

    @fx.known("F3")                                 # audit finding F3 / §3 rule 7: the conviction add is never weighed
    def test_the_book_decision_cites_the_conviction_add(self):
        db = fx.Scratch()
        try:
            db.stock("AAA")
            pid = ledger.record(db.conn, sid="AAA", agent="conviction", side="add", d=D, ref_price=598.0,
                                setup="conviction", held=True, horizon_days=20, evidence={"score": 5})
            ledger.record(db.conn, sid="AAA", agent="zone", side="book", d=D, ref_price=598.0, setup="bull_zone",
                          held=True, evidence={"verdict": "Book profits", "why": "w", "at": f"{D}T10:15:00"})
            db.conn.execute("INSERT INTO zone_signals(sid, d, ts, price, verdict, situation, data, rule) VALUES(?,?,?,?,?,?,?,?)",
                            ("AAA", D, f"{D}T10:15:00", 598.0, "Book profits", "bull_zone", json.dumps({"phase": "intraday"}),
                             json.dumps({"why": "w"})))
            cid = db.conn.execute("SELECT id FROM proposals WHERE agent='conviction'").fetchone()[0]
            self.assertTrue(pid)
            inp = pm.gather(db.conn, date.fromisoformat(D), pm.Sessions(db.conn), C)
            l = one(pm.decide(inp, C), "AAA", "long")
            self.assertIn(cid, l["sources"], l)
        finally:
            db.close()


# ── trace 3: thesis broken, swing says buy (DELTACORP, 30 Nov) ───────────────────────────────────────────

class Trace3BrokenThesisSwingBuy(unittest.TestCase):
    def test_pm_vetoes_the_gtt(self):
        d = one(pm.decide(INP([B("DC", 3)], facts={"DC": F(thesis={"state": "broken"})}), C), "DC", "swing")
        self.assertEqual((d["status"], d["vetoed_by"]), ("vetoed", ["thesis_broken"]))

    def test_the_long_book_still_books_on_a_broken_thesis(self):
        l = one(pm.decide(INP(zone={"DC": Z("Book profits")}, facts={"DC": F(thesis={"state": "broken"})}), C), "DC", "long")
        self.assertEqual(l["action"], "reduce")                  # sells are never vetoed

    @fx.known("F4")                                 # audit finding F4: the plan you trade from never sees the veto
    def test_the_swing_plan_marks_a_broken_thesis(self):
        c = fx.uptrend(260, 60.0, 0.002, [-0.03, -0.03, -0.03])
        panel = fx.swing_panel({"DC": c, "OTH": fx.uptrend(len(c), 200.0)}, date(2026, 11, 27))
        from swing import live
        w = fx.SwingWorld(panel, ["DC", "OTH"], live.new_book("2026-11-01", capital=500000, slots=5))
        try:
            plan = w.plan()
            b = next(x for x in plan["buys"] if x["sym"] == "DC")
            self.assertTrue(any(k in b for k in ("veto", "vetoed_by", "thesis", "pm")), b)
        finally:
            w.close()


# ── trace 4: a GTT triggers, the buy isn't recorded (KTKBANK, 30 Nov → 1 Dec) ────────────────────────────

class Trace4UnrecordedFill(unittest.TestCase):
    def setUp(self):
        from swing import live
        self.c = fx.uptrend(260, 300.0, 0.002, [-0.03, -0.03, -0.03])
        self.n = len(self.c)
        self.other = fx.uptrend(self.n, 200.0, 0.002)
        full = fx.swing_panel({"KTK": self.c, "OTH": self.other}, date(2026, 11, 30))
        self.w = fx.SwingWorld(fx.truncate(full, self.n - 1), ["KTK", "OTH"], live.new_book("2026-11-01", capital=500000, slots=5))
        self.p0 = self.w.plan()                              # Friday's evening plan, for Monday
        self.w.save_plan(self.p0)
        trig = self.p0["buys"][0]["trigger"]
        filled = fx.swing_panel({"KTK": self.c, "OTH": self.other}, date(2026, 11, 30),
                                lows={"KTK": {self.n - 1: trig * 0.99}})       # Monday's low runs through the GTT
        self.p1 = self.w.plan(filled)                        # Monday's evening plan, for Tuesday

    def tearDown(self):
        self.w.close()

    def test_the_gtt_was_planned(self):
        self.assertEqual([b["sym"] for b in self.p0["buys"]], ["KTK"])
        self.assertEqual(self.p0["plan_for"], D)

    def test_the_trigger_is_flagged_as_may_have_filled(self):
        self.assertEqual([m["sym"] for m in self.p1["maybe_filled"]], ["KTK"])

    @fx.known("F2")                                 # audit finding F2: the same stock is planned again
    def test_an_unrecorded_fill_is_not_planned_again(self):
        self.assertNotIn("KTK", [b["sym"] for b in self.p1["buys"]], self.p1["buys"])

    @fx.known("F2")                                 # audit finding F2: the probable position gets no exit
    def test_an_unrecorded_fill_gets_an_exit_plan(self):
        self.assertTrue(self.p1["sells"] or any("limit" in m for m in self.p1["maybe_filled"]), self.p1)

    @fx.known("F2")                                 # audit finding F2: the slot still counts as free
    def test_an_unrecorded_fill_holds_a_slot(self):
        self.assertEqual(self.p1["book"]["free"], 4)

    def test_a_recorded_fill_is_a_position_with_an_exit(self):
        trig = self.p0["buys"][0]["trigger"]
        self.w.book["corrections"].append({"kind": "bought", "sym": "KTK", "date": D, "qty": 214, "price": trig})
        p = self.w.plan()
        self.assertEqual([s["sym"] for s in p["sells"]], ["KTK"])
        self.assertNotIn("KTK", [b["sym"] for b in p["buys"]])
        self.assertEqual(p["book"]["free"], 4)

    @fx.known("F2b")                                 # audit finding F2b: a second `bought` replaces the first
    def test_two_buys_the_same_day_add_up(self):
        from swing import live
        book = {"corrections": [{"kind": "bought", "sym": "KTKBANK", "date": D, "qty": 117, "price": 322.85},
                                {"kind": "bought", "sym": "KTKBANK", "date": D, "qty": 153, "price": 329.0}]}
        qty, _ = live.overrides(book)["buy"][("KTKBANK", D)]
        self.assertEqual(qty, 270)


# ── trace 5: results due tomorrow ────────────────────────────────────────────────────────────────────────

class Trace5ResultsTomorrow(unittest.TestCase):
    def setUp(self):
        self.db = fx.Scratch()
        self.db.stock("AAA")

    def tearDown(self):
        self.db.close()

    def meeting(self, data: dict, source: str = "NSE · Board_Meetings"):
        self.db.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title, source, data, dedupe, created_at) "
                             "VALUES('AAA', ?, ?, 'filing', 'board_meeting', 'low', 'Board meeting: results', ?, ?, ?, ?)",
                             (f"{D}T09:00:00+05:30", D, source, json.dumps(data), f"bm:{source}", f"{D}T09:00:00+05:30"))

    def facts(self) -> dict:
        return pm._facts(self.db.conn, "AAA", D, C, {}, True, True)

    def test_pm_vetoes_a_buy_the_day_before_results(self):
        self.meeting({"meeting_date": "01-Dec-2026"})
        f = self.facts()
        self.assertEqual(f["meetings"][0]["date"], "2026-12-01")
        d = one(pm.decide(INP([B("AAA", 1)], facts={"AAA": F(meetings=f["meetings"])}), C), "AAA", "swing")
        self.assertEqual((d["status"], d["vetoed_by"]), ("vetoed", ["results_due"]))

    @fx.known("F6")                                 # audit finding F6: a meeting with no parsed date passes
    def test_a_meeting_with_no_date_is_not_a_pass(self):
        self.meeting({"purpose": "Financial Results"}, source="BSE · announcements")
        self.assertTrue(self.facts()["meetings"], "a results meeting of unknown date should block, not vanish")

    @fx.known("F6")                                 # audit finding F6: zones cannot see a results meeting ahead
    def test_zones_knows_results_are_due(self):
        self.meeting({"meeting_date": "01-Dec-2026"})
        nw = zones.news(self.db.conn, "AAA", fx.at(D, "15:31"))
        self.assertTrue(nw.get("results_due") or any(i["type"] == "board_meeting" for i in nw["items"]), nw)


# ── a pushed verdict reversed the same day (ICIL / EIMCOELECO / THOMASCOTT, 30 Nov) ──────────────────────

class PushedVerdictReversed(unittest.TestCase):
    """zones.run twice on a scratch database: at 10:15 a held stock at its bull case gets a pushed Book profits; by
    13:00 the levels were re-set (an estimate change) and the stock sits at its new base case — no verdict."""

    def setUp(self):
        self.db = fx.Scratch()
        db = self.db
        db.stock("AAA", qty=1000, avg=700.0)                 # bought above today's price
        closes = fx.uptrend(260, 300.0, 0.002)
        self.prev = closes[-1]                              # ≈ ₹503.7 on Friday
        db.prices("AAA", closes, date(2026, 11, 27))
        db.levels("AAA", "2026-11-27", 350.0, 430.0, 520.0)
        db.conn.commit()
        self.s = fx.settings()

    def tearDown(self):
        self.db.close()

    def events(self):
        return self.db.conn.execute("SELECT type, severity, title, detail, data FROM events WHERE sid='AAA' AND "
                                    "type='zone_verdict' ORDER BY id").fetchall()

    def run_at(self, hm: str, ltp: float):
        self.db.quote("AAA", fx.at(D, hm), ltp, self.prev)
        self.db.conn.commit()
        return zones.run(self.db.conn, self.s, now=fx.at(D, hm), ai=False)

    def test_book_profits_at_the_bull_case_is_pushed(self):
        self.run_at("10:15", 515.0)
        ev = self.events()
        self.assertEqual(len(ev), 1)
        self.assertEqual((json.loads(ev[0]["data"])["verdict"], ev[0]["severity"]), ("Book profits", "high"))

    def test_a_let_it_run_flip_is_pushed_now(self):
        self.assertEqual(zones._severity(True, {"situation": "blowoff_below_bull", "side": "up"}, "Let it run"), "high")

    @fx.known("F1")                                 # audit finding F1: the verdict disappears without an event
    def test_the_reversal_of_a_pushed_verdict_is_pushed(self):
        self.run_at("10:15", 515.0)
        self.db.levels("AAA", D, 450.0, 515.0, 650.0)        # re-anchored: the old bull is the new base
        self.db.conn.commit()
        self.run_at("13:00", 512.0)
        ev = self.events()
        self.assertEqual(len(ev), 2, [dict(e) for e in ev])
        self.assertEqual(ev[1]["severity"], "high")

    @fx.known("F10")                                 # audit finding F10: "Book profits" on a position at a loss
    def test_a_sale_below_cost_says_so(self):
        self.run_at("10:15", 515.0)
        ev = self.events()[0]
        self.assertIn("cost", (ev["title"] + ev["detail"]).lower())


if __name__ == "__main__":
    unittest.main()
