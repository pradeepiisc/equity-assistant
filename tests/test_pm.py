"""
The portfolio manager on hand-built cases: conflicts between the swing and zone calls, slots and cash, every risk veto
at its boundary, the timing of the zone calls, and a full pass on a scratch database (ledger, superseding, the model's
phrasing and its number check). No network, no model.

    python -m unittest tests.test_pm -v
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from tracker import db, ledger, pm
from tracker.util import IST

D, P = "2026-11-30", "2026-11-27"            # Monday's decisions; Friday was the last session
C = pm.cfg({})


def F(**kw) -> dict:
    """A clean stock: held 1,000 at ₹500 (₹5 lakh of a ₹4 crore portfolio), liquid, 20% band, nothing on file."""
    f = {"name": "X", "is_sme": False, "in_portfolio": True, "held_qty": 1000, "held_value": 500_000.0, "price": 500.0,
         "swing_qty": 0, "swing_value": 0.0, "exited_on": None, "thesis": None, "meetings": [], "pledges": [],
         "auditor": [], "turnover_med": 5e8, "band": 20.0, "series": "EQ", "surveillance": [], "circuit_hits": []}
    f.update(kw)
    return f


def B(sid: str, rank: int, pid: int | None = None, qty: int = 200, trigger: float = 500.0) -> dict:
    return {"pid": pid or 100 + rank, "sid": sid, "sym": sid, "rank": rank, "qty": qty, "trigger": trigger,
            "value": qty * trigger, "target": trigger * 1.04, "close": trigger * 1.05, "rsi2": 3.0, "below": -0.05}


def Z(verdict: str, pid: int = 200, day: str = P, earlier: list | None = None, **kw) -> dict:
    z = {"day": day, "verdict": verdict, "situation": "break50", "why": "test why", "act": "", "phase": "closed",
         "at": "15:31", "pid": pid if verdict in pm.ZONE_ACTION else None, "ref_price": 500.0, "earlier": earlier or []}
    z.update(kw)
    return z


def INP(buys=(), zone=None, facts=None, free=5, cash=500_000.0, pv=4e7) -> dict:
    facts = dict(facts or {})
    for b in buys:
        facts.setdefault(b["sid"], F())
    for sid in zone or {}:
        facts.setdefault(sid, F())
    return {"d": D, "prev": P, "results_until": "2026-12-02",
            "swing": {"plan": True, "free": free, "cash": cash, "equity": 500_000.0, "buys": list(buys), "positions": {}},
            "zone": zone or {}, "facts": facts, "portfolio_value": pv,
            "data": {"bands": D, "surveillance": D, "surveillance_error": None, "thesis_state": True}}


def one(decs, sid, book):
    got = [d for d in decs if d["sid"] == sid and d["book"] == book]
    assert len(got) == 1, (sid, book, decs)
    return got[0]


class Conflicts(unittest.TestCase):
    def test_zone_exit_skips_the_gtt(self):
        decs = pm.decide(INP([B("A", 1)], {"A": Z("Exit")}), C)
        s, l = one(decs, "A", "swing"), one(decs, "A", "long")
        self.assertEqual((s["action"], s["status"]), ("skip", "recommended"))
        self.assertEqual(s["rules"]["conflict"], "zone_exit")
        self.assertEqual(s["sources"], [101, 200])
        self.assertEqual((l["action"], l["status"], l["size"]["qty"]), ("exit", "recommended", 1000))

    def test_price_only_sell_leaves_both_standing(self):
        decs = pm.decide(INP([B("A", 1)], {"A": Z("Reduce")}), C)
        self.assertEqual(one(decs, "A", "swing")["action"], "buy")
        l = one(decs, "A", "long")
        self.assertEqual((l["action"], l["size"]["qty"]), ("reduce", 333))          # a third of 1,000

    def test_sizes_of_the_sells(self):
        for verdict, action, qty in (("Book profits", "reduce", 500), ("Sell the rest", "exit", 1000)):
            l = one(pm.decide(INP(zone={"A": Z(verdict)}), C), "A", "long")
            self.assertEqual((l["action"], l["size"]["qty"]), (action, qty), verdict)

    def test_add_is_a_quarter_and_watch_buy_is_50k(self):
        l = one(pm.decide(INP(zone={"A": Z("Add more")}), C), "A", "long")
        self.assertEqual((l["action"], l["size"]["qty"], l["status"]), ("add", 250, "recommended"))
        w = one(pm.decide(INP(zone={"W": Z("Buy", ref_price=400.0)}, facts={"W": F(held_qty=0, held_value=0.0)}), C), "W", "long")
        self.assertEqual((w["action"], w["size"]["qty"]), ("buy", 125))             # ₹50,000 / ₹400 at the call

    def test_confluence_with_intact_thesis_takes_the_last_slot(self):
        inp = INP([B("X", 1), B("Y", 2)], {"Y": Z("Add more")}, {"Y": F(thesis={"state": "intact"})}, free=1)
        decs = pm.decide(inp, C)
        y, x = one(decs, "Y", "swing"), one(decs, "X", "swing")
        self.assertEqual((y["action"], y["rank"], y["sources"]), ("buy", 1, [102, 200]))
        self.assertEqual((x["action"], x["rules"].get("slots")), ("skip", "full"))
        self.assertEqual(one(decs, "Y", "long")["action"], "add")                    # the long-term add stands too

    def test_confluence_without_a_thesis_still_goes_first(self):
        decs = pm.decide(INP([B("X", 1), B("Y", 2)], {"Y": Z("Add more")}, free=1), C)
        self.assertEqual(one(decs, "Y", "swing")["action"], "buy")
        self.assertEqual(one(decs, "X", "swing")["action"], "skip")

    def test_weakening_thesis_gets_no_priority(self):
        inp = INP([B("X", 1), B("Y", 2)], {"Y": Z("Add more")}, {"Y": F(thesis={"state": "weakening"})}, free=1)
        decs = pm.decide(inp, C)
        self.assertEqual(one(decs, "X", "swing")["action"], "buy")
        self.assertEqual(one(decs, "Y", "swing")["action"], "skip")


class SlotsAndCash(unittest.TestCase):
    def test_six_gtts_five_slots(self):
        decs = pm.decide(INP([B(f"S{i}", i) for i in range(1, 7)]), C)
        self.assertEqual([one(decs, f"S{i}", "swing")["action"] for i in range(1, 7)], ["buy"] * 5 + ["skip"])

    def test_usable_cash(self):
        decs = pm.decide(INP([B(f"S{i}", i) for i in range(1, 4)], cash=250_000.0), C)
        acts = [one(decs, f"S{i}", "swing") for i in range(1, 4)]
        self.assertEqual([a["action"] for a in acts], ["buy", "buy", "skip"])
        self.assertEqual(acts[2]["rules"].get("cash"), "short")

    def test_a_vetoed_gtt_uses_no_slot(self):
        decs = pm.decide(INP([B("X", 1), B("Y", 2)], facts={"X": F(band=5.0)}, free=1), C)
        self.assertEqual(one(decs, "X", "swing")["status"], "vetoed")
        self.assertEqual(one(decs, "Y", "swing")["action"], "buy")


class Vetoes(unittest.TestCase):
    def check(self, facts: dict, vetoed_by: str | None, book: str = "swing", **inp_kw):
        if book == "swing":
            d = one(pm.decide(INP([B("A", 1)], facts={"A": F(**facts)}, **inp_kw), C), "A", "swing")
        else:
            d = one(pm.decide(INP(zone={"A": Z("Add more")}, facts={"A": F(**facts)}, **inp_kw), C), "A", "long")
        if vetoed_by:
            self.assertEqual(d["status"], "vetoed", d)
            self.assertIn(vetoed_by, d["vetoed_by"])
        else:
            self.assertEqual(d["status"], "recommended", d)
        return d

    def test_results_due(self):
        self.check({"meetings": [{"date": "2026-12-02", "title": "Board meeting: results"}]}, "results_due")
        self.check({"meetings": [{"date": "2026-11-30", "title": "Board meeting"}]}, "results_due")   # purpose unread
        self.check({"meetings": [{"date": "2026-12-03", "title": "Board meeting: results"}]}, None)
        self.check({"meetings": [{"date": "2026-12-01", "title": "Board meeting: fund raising"}]}, None)
        self.check({"meetings": [{"date": "2026-12-01", "title": "Board meeting: bonus / split / buyback"}]}, None)

    def test_pledge_30_days(self):
        self.check({"pledges": [{"d": "2026-11-01", "title": "Promoter pledge"}]}, "pledge")          # 29 days
        self.check({"pledges": [{"d": "2026-10-30", "title": "Promoter pledge"}]}, None)              # 31 days

    def test_auditor_90_days(self):
        self.check({"auditor": [{"d": "2026-09-02", "title": "Auditor resigns"}]}, "auditor")         # 89 days
        self.check({"auditor": [{"d": "2026-08-31", "title": "Auditor resigns"}]}, None)              # 91 days

    def test_surveillance(self):
        self.check({"surveillance": ["ASM longterm Stage I"]}, "surveillance")
        d = self.check({"surveillance": None}, None)                                                  # no data: no veto
        self.assertIn("ASM/GSM", d["rules"]["no_data"])

    def test_band_and_series(self):
        self.check({"band": 5.0}, "band")
        self.check({"band": 2.0}, "band")
        self.check({"band": 10.0}, None)
        self.check({"band": 0.0}, None)                                                               # no band (F&O)
        self.check({"series": "BE"}, "band")
        d = self.check({"band": None, "circuit_hits": None}, None)
        self.assertIn("price band", d["rules"]["no_data"])

    def test_circuit(self):
        self.check({"circuit_hits": [{"d": "2026-11-26", "chg_pct": 19.9}]}, "circuit")

    def test_sme(self):
        self.check({"is_sme": True}, "sme")                                       # no swing buys in SMEs
        self.check({"is_sme": True}, None, book="long")                           # a zone add passes the other checks
        self.check({"is_sme": True, "band": 5.0}, "band", book="long")

    def test_turnover(self):
        self.check({"turnover_med": 4e6}, "turnover")                             # median under ₹50 lakh
        self.check({"turnover_med": 4e6}, "turnover", book="long")
        self.check({"turnover_med": 4.9e6}, "turnover")                           # just under the floor
        share = lambda qty: one(pm.decide(INP([B("A", 1, qty=qty)], facts={"A": F(turnover_med=7e6)}), C), "A", "swing")  # noqa
        self.assertEqual(share(300)["vetoed_by"], ["turnover"])                   # ₹1.5 lakh = 2.14% of ₹70 lakh
        self.assertEqual(share(280)["status"], "recommended")                     # ₹1.4 lakh = 2.0%

    def test_concentration(self):
        self.check({"held_value": 1.95e6}, "concentration")                       # 4.9% + ₹1 lakh > 5%
        self.check({"held_value": 1.85e6}, None)

    def test_concentration_counts_both_books(self):
        f = {"A": F(held_qty=3600, held_value=1.8e6)}                             # 4.5% held; swing +₹1L, add 900 × ₹500
        decs = pm.decide(INP([B("A", 1)], {"A": Z("Add more")}, f), C)
        self.assertEqual(one(decs, "A", "swing")["status"], "recommended")
        long = one(decs, "A", "long")
        self.assertEqual((long["status"], long["vetoed_by"]), ("vetoed", ["concentration"]))

    def test_thesis(self):
        self.check({"thesis": {"state": "broken", "reasons": "order book shrinking"}}, "thesis_broken")
        self.check({"thesis": {"state": "broken"}}, "thesis_broken", book="long")
        self.check({"thesis": None}, None)                                        # missing / unknown: no opinion

    def test_sells_are_never_vetoed(self):
        bad = F(meetings=[{"date": D, "title": "Board meeting: results"}], pledges=[{"d": D, "title": "p"}], band=5.0,
                is_sme=True, turnover_med=1e5, surveillance=["GSM"], thesis={"state": "broken"})
        for verdict in ("Exit", "Reduce", "Book profits", "Sell the rest"):
            l = one(pm.decide(INP(zone={"A": Z(verdict)}, facts={"A": bad}), C), "A", "long")
            self.assertEqual((l["status"], l["vetoed_by"]), ("recommended", []), verdict)

    def test_a_sale_of_a_stock_no_longer_held(self):
        l = one(pm.decide(INP(zone={"A": Z("Exit")}, facts={"A": F(held_qty=0, held_value=0.0,
                                                                     exited_on="2026-11-25")}), C), "A", "long")
        self.assertEqual(l["action"], "skip")
        self.assertIn("2026-11-25", l["reason_rule"])


class Calendar(unittest.TestCase):
    def test_sessions_skip_a_holiday(self):
        cal = pm.Sessions(holidays={date(2026, 12, 1)})
        self.assertEqual(cal.ahead(date(2026, 11, 30), 2), date(2026, 12, 3))
        self.assertEqual(cal.prev(date(2026, 11, 30)), date(2026, 11, 27))

    def test_decision_day(self):
        cal = pm.Sessions(holidays=set())
        self.assertEqual(pm.decision_day(datetime(2026, 11, 29, 22, 0, tzinfo=IST), cal), date(2026, 11, 30))   # Sunday
        self.assertEqual(pm.decision_day(datetime(2026, 11, 30, 10, 0, tzinfo=IST), cal), date(2026, 11, 30))
        self.assertEqual(pm.decision_day(datetime(2026, 11, 30, 16, 0, tzinfo=IST), cal), date(2026, 12, 1))

    def test_results_window_across_a_holiday(self):
        inp = INP([B("A", 1)], facts={"A": F(meetings=[{"date": "2026-12-03", "title": "Board meeting: results"}])})
        inp["results_until"] = pm.Sessions(holidays={date(2026, 12, 1)}).ahead(date(2026, 11, 30), 2).isoformat()
        self.assertEqual(one(pm.decide(inp, C), "A", "swing")["vetoed_by"], ["results_due"])


# ── on a scratch database ───────────────────────────────────────────────────

class ScratchDB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        path = Path(self.tmp.name) / "t.db"
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                self.conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
        ledger.ensure(self.conn)
        pm.ensure(self.conn)
        self.live = Path(self.tmp.name) / "live"
        (self.live / "plans").mkdir(parents=True)
        self._saved = (pm.SWING_LIVE, ledger.SWING_LIVE)
        pm.SWING_LIVE = ledger.SWING_LIVE = self.live
        self.conn.execute("INSERT INTO kv(k, v) VALUES('nse_holidays:2026', '[]')")
        for sid in ("AAA", "BBB", "CCC"):
            self.conn.execute("INSERT INTO stocks(sid, name, nse_symbol, nse_series, price_exch, in_portfolio, is_sme) "
                              "VALUES(?,?,?,?,?,1,0)", (sid, sid, sid, "EQ", "NSE"))
            self.conn.execute("INSERT INTO holdings(account, isin, sid, quantity, avg_price, last_price, as_of) "
                              "VALUES('ZV', ?, ?, 1000, 400, 500, '2026-11-26')", (f"IN{sid}", sid))
            self.conn.execute("INSERT INTO technicals(sid, d, close) VALUES(?, ?, 500)", (sid, P))
            for i in range(20):
                self.conn.execute("INSERT INTO prices(exch, code, d, open, high, low, close, prev_close, volume, turnover) "
                                  "VALUES('NSE', ?, ?, 500, 510, 490, 500, 500, 1e5, 5e8)", (sid, f"2026-11-{i + 1:02d}"))
        self.conn.execute("INSERT INTO holdings(account, isin, sid, quantity, avg_price, last_price, as_of) "
                          "VALUES('ZV', 'INBIG', 'BIG', 80000, 400, 500, '2026-11-26')")          # a ₹4 crore portfolio
        self.conn.execute("INSERT INTO pm_bands VALUES('AAA','EQ','20','-',?), ('BBB','EQ','20','-',?), "
                          "('CCC','EQ','20','-',?)", (D, D, D))
        self.conn.execute("INSERT INTO kv(k, v) VALUES('pm_surveillance_status', ?)", (json.dumps({"as_of": D, "ok": True}),))
        self.now = datetime(2026, 11, 29, 23, 0, tzinfo=IST)

    def tearDown(self):
        pm.SWING_LIVE, ledger.SWING_LIVE = self._saved
        self.conn.close()
        self.tmp.cleanup()

    def plan(self, syms):
        buys = [{"sym": s, "trigger": 480.0, "qty": 208, "value": 99840, "close": 500.0, "rsi2": 2.0, "below": -0.04,
                 "target": 499.2} for s in syms]
        (self.live / "plans" / f"plan_{D}.json").write_text(json.dumps(
            {"plan_for": D, "data_day": P, "made_at": f"{P}T22:00+05:30", "sells": [], "buys": buys,
             "book": {"free": 5, "cash_next": 500000, "equity": 500000}}))
        ledger.ingest_swing(self.conn)

    def zone(self, sid, day, verdict, at, phase="closed", record=True):
        if record and verdict in ledger.SIDE:
            ledger.record(self.conn, sid=sid, agent="zone", side=ledger.SIDE[verdict], d=day, ref_price=500.0,
                          setup="break50", held=True, evidence={"verdict": verdict, "why": "w", "at": f"{day}T{at}:00"})
        self.conn.execute("INSERT OR REPLACE INTO zone_signals(sid, d, ts, price, verdict, situation, data, rule) "
                          "VALUES(?,?,?,?,?,?,?,?)", (sid, day, f"{day}T{at}:00", 500.0, verdict, "break50",
                                                      json.dumps({"phase": phase}), json.dumps({"why": "w"})))

    def gather(self, day=D):
        return pm.gather(self.conn, date.fromisoformat(day), pm.Sessions(self.conn), C)

    # timing: within a day the later verdict wins; the last close's call stands into the next session
    def test_close_takes_back_an_intraday_add(self):
        self.zone("AAA", D, "Add more", "11:00", "intraday")
        self.zone("AAA", D, "Hold", "15:31", "closed", record=False)
        z = self.gather()["zone"]["AAA"]
        l = one(pm.decide(self.gather(), C), "AAA", "long")
        self.assertEqual((z["verdict"], l["action"]), ("Hold", "hold"))
        self.assertEqual(len(l["sources"]), 1)

    def test_a_later_exit_replaces_an_earlier_add(self):
        self.zone("AAA", D, "Add more", "11:00", "intraday")
        self.zone("AAA", D, "Exit", "15:15", "closing")
        l = one(pm.decide(self.gather(), C), "AAA", "long")
        self.assertEqual((l["action"], len(l["sources"])), ("exit", 2))

    def test_last_close_exit_carries_into_the_next_gtt(self):
        self.zone("AAA", P, "Exit", "15:31")
        self.plan(["AAA", "BBB"])
        decs = pm.decide(self.gather(), C)
        self.assertEqual(one(decs, "AAA", "swing")["action"], "skip")
        self.assertEqual(one(decs, "BBB", "swing")["action"], "buy")

    def test_an_intraday_wait_doesnt_cancel_the_last_close(self):
        self.zone("AAA", P, "Exit", "15:31")
        self.zone("AAA", D, "Wait for the close", "11:00", "intraday", record=False)
        self.assertEqual(self.gather()["zone"]["AAA"]["verdict"], "Exit")

    def test_facts_from_the_tables(self):
        self.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title, data) VALUES('AAA', ?, ?, "
                          "'filing', 'board_meeting', 'low', 'Board meeting: results', ?)",
                          (f"{P}T10:00:00", P, json.dumps({"meeting_date": "02-Dec-2026"})))
        self.conn.execute("INSERT INTO pm_surveillance VALUES('BBB', 'ASM longterm', 'Stage I', ?)", (D,))
        self.conn.execute("UPDATE prices SET close=600, high=600, prev_close=500 WHERE code='CCC' AND d='2026-11-20'")
        self.plan(["AAA", "BBB", "CCC"])
        decs = {d["sid"]: d for d in pm.decide(self.gather(), C)}
        self.assertEqual(decs["AAA"]["vetoed_by"], ["results_due"])
        self.assertEqual(decs["BBB"]["vetoed_by"], ["surveillance"])
        self.assertEqual(decs["CCC"]["vetoed_by"], ["circuit"])

    def test_missing_thesis_table_is_no_opinion_and_present_one_is_read(self):
        self.assertFalse(self.gather()["data"]["thesis_state"])
        self.conn.execute("CREATE TABLE thesis_state (sid TEXT, state TEXT, as_of TEXT, reasons TEXT)")
        self.conn.execute("INSERT INTO thesis_state VALUES('AAA', 'broken', '2026-11-28', 'guidance cut')")
        self.conn.execute("INSERT INTO thesis_state VALUES('BBB', 'unknown', '2026-11-28', NULL)")
        self.plan(["AAA", "BBB"])
        decs = {d["sid"]: d for d in pm.decide(self.gather(), C)}
        self.assertEqual(decs["AAA"]["vetoed_by"], ["thesis_broken"])
        self.assertEqual(decs["BBB"]["status"], "recommended")

    # the whole pass
    def test_run_ledger_supersede_and_phrasing(self):
        self.plan(["AAA", "BBB"])
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return {"reasons": {"AAA/swing": "Place the GTT for 208 shares at ₹480.",          # figures from the rule
                                "BBB/swing": "Place the GTT for 250 shares at ₹470."}}         # invented: dropped
        r = pm.run(self.conn, {}, now=self.now, fetch=False, ask=ask)
        self.assertEqual((r["d"], r["new"], r["ledger"]), (D, 2, 2))
        self.assertEqual((r["ai"], r["ai_dropped"]), (1, 1))
        rows = {x["sid"]: x for x in self.conn.execute("SELECT * FROM decisions WHERE d=?", (D,))}
        self.assertEqual(rows["AAA"]["reason"], "Place the GTT for 208 shares at ₹480.")
        self.assertEqual(rows["BBB"]["reason"], rows["BBB"]["reason_rule"])
        pmp = self.conn.execute("SELECT * FROM proposals WHERE agent='pm'").fetchall()
        self.assertEqual({(p["sid"], p["side"], p["setup"], p["status"]) for p in pmp},
                         {("AAA", "buy", ledger.SWING_SETUP, "open"), ("BBB", "buy", ledger.SWING_SETUP, "open")})
        self.assertTrue(self.conn.execute("SELECT summary FROM pm_days WHERE d=?", (D,)).fetchone()[0])
        # nothing changed: the pass returns at once, no model call
        self.assertEqual(pm.run(self.conn, {}, now=self.now, fetch=False, ask=ask).get("skipped"), "no change")
        self.assertEqual(len(asked), 1)
        # a pledge on BBB: its buy is vetoed, the old decision superseded, its ledger call withdrawn
        self.conn.execute("INSERT INTO events(sid, ts, d, kind, type, severity, title) VALUES('BBB', ?, ?, 'filing', "
                          "'pledge', 'high', 'Promoter pledge')", (f"{P}T12:00:00", P))
        r = pm.run(self.conn, {}, now=self.now, fetch=False, ask=lambda p: {})
        self.assertEqual((r["new"], r["superseded"]), (1, 1))
        cur = self.conn.execute("SELECT status, vetoed_by FROM decisions WHERE d=? AND sid='BBB' AND status != "
                                "'superseded'", (D,)).fetchone()
        self.assertEqual((cur["status"], cur["vetoed_by"]), ("vetoed", "pledge"))
        st = lambda: self.conn.execute("SELECT status FROM proposals WHERE agent='pm' AND sid='BBB'").fetchone()[0]  # noqa
        self.assertEqual(st(), "withdrawn")
        # the filing turns out to be about another company: recommended again, the ledger call reopened
        self.conn.execute("DELETE FROM events WHERE sid='BBB'")
        pm.run(self.conn, {}, now=self.now, fetch=False, ask=lambda p: {})
        self.assertEqual(st(), "open")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM decisions WHERE d=? AND status != 'superseded'",
                                           (D,)).fetchone()[0], 2)
        # shadow mode writes no events and no alerts
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM events WHERE type LIKE 'pm%'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
