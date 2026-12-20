"""The observation agent and the plain-words disclosures: timelines → quarters, the card diff, the brain's number and
no-recommendation checks, feedback / lessons / scorecard, and the insider / SAST reading (checks, unit slips, severity,
words). No network, no model; in-memory databases.

    python -m unittest tests.test_agent -v
"""
from __future__ import annotations

import sqlite3
import unittest
from datetime import date

from tracker import disclosures as D
from tracker.agent import brain, external, memory, observe as O


class Timeline(unittest.TestCase):
    def test_quarters(self):
        self.assertEqual(O.fq(date(2026, 4, 1)), (2027, 1))
        self.assertEqual(O.fq(date(2027, 3, 31)), (2027, 4))
        self.assertEqual(O.fq(date(2026, 12, 19)), (2027, 3))
        self.assertEqual(O.qadd(2027, 4, 1), (2028, 1))
        self.assertEqual(O.qlabel(2028, 1), "Q1 FY28")

    def test_timeline_text(self):
        t = O.timeline_quarter
        self.assertEqual((t("Phase 1 production expected by June 2027")["fy"], t("Phase 1 production expected by June 2027")["q"]), (2028, 1))
        self.assertEqual(t("Commercial supplies expected to commence in H2 FY27")["q"], 3)
        self.assertEqual(t("Q4FY26")["fy"], 2026)
        self.assertEqual(t("by end of FY28")["q"], 4)
        self.assertIsNone(t("FY27")["q"])
        self.assertTrue(t("Plant commissioned")["done"])
        self.assertTrue(t("Inauguration on 2026-03-11")["done"])
        self.assertIsNone(t("soon"))


def card(close=100.0, chg=1.0, d50=2.0, d200=5.0, results=None, filings=(), state="intact", base=150.0, weight=1.0, held=True):
    return {"sid": "X", "name": "X Ltd", "sme": False, "held": held, "d": "2026-12-18",
            "L1": {"price": {"close": close, "chg_pct": chg, "vs_dma50": d50, "vs_dma200": d200, "dma50": 98.0, "dma200": 95.0,
                             "from_high": -10.0, "vol_x": 1.0},
                   "position": {"weight": weight, "qty": 10}, "results": results, "filings": list(filings), "developments": [],
                   "capacity": [], "guidance": [], "notes": [], "orders": None},
            "story": {"state": state, "reasons": ["r"]}, "L2": [], "L3": [],
            "L4": {"close": close, "base": {"price": base}, "bear": {"price": 70.0}, "bull": {"price": 240.0}}}


class Diff(unittest.TestCase):
    def test_first_card_only_price(self):
        ch = O.diff(None, card(chg=9.0))
        self.assertEqual([c["kind"] for c in ch], ["move"])
        self.assertEqual(ch[0]["score"], 3)

    def test_changes(self):
        prev = card()
        cur = card(d200=-1.0, results={"period": "Q3 FY27", "sales": 100, "sales_yoy": 20, "pat": 10, "pat_yoy": 30},
                   filings=[{"id": 5, "title": "Order win ₹50 Cr", "severity": "high"}], state="weakening", base=120.0)
        kinds = {c["kind"]: c for c in O.diff(prev, cur)}
        self.assertIn("cross_vs_dma200", kinds)
        self.assertIn("below its 200-day average ₹95.00", kinds["cross_vs_dma200"]["text"])
        self.assertIn("results", kinds)
        self.assertEqual(kinds["filing"]["score"], 3)
        self.assertIn("thesis", kinds)
        self.assertIn("base", kinds)                    # 150 → 120 is −20%

    def test_materiality_prefers_big_positions(self):
        ch = [{"score": 2}]
        self.assertGreater(O.materiality(card(weight=3.0), ch), O.materiality(card(weight=0.2), ch))
        self.assertEqual(O.materiality(card(), []), 0.0)


class BrainChecks(unittest.TestCase):
    EV = brain.evidence_numbers("close 1555.2 revenue 196.7 Cr up 20.9% PAT 51.81 value 52300000 order book 1500")

    def test_numbers(self):
        c = brain.check_line
        self.assertEqual(c("Revenue ₹196.7 Cr, +20.9% YoY in Q2 FY27", self.EV), "Revenue ₹196.7 Cr, +20.9% YoY in Q2 FY27")
        self.assertIsNone(c("Revenue ₹210 Cr", self.EV))                       # a figure nobody gave it
        self.assertIsNotNone(c("Value ₹5.23 Cr", self.EV))                    # rupees written in crore
        self.assertIsNotNone(c("Plant due by June 2027, 3 quarters away", self.EV))   # dates and small counts
        self.assertIsNotNone(c("Price above its 200-day average", self.EV))

    def test_no_recommendation(self):
        self.assertIsNone(brain.check_line("You should buy more on dips", self.EV))
        self.assertIsNone(brain.check_line("We recommend trimming", self.EV))
        self.assertIsNone(brain.check_line("Exit the stock.", self.EV))
        self.assertIsNotNone(brain.check_line("Promoter buy in the market, order book 1500 Cr", self.EV))

    def test_verify_counts(self):
        b = {"headline": "Revenue 196.7", "market": ["DXY 999"], "stocks": [{"sid": "$x", "why_now": "close 1555.2",
                                                                           "L1": ["PAT 51.81", "PAT 77"], "L2": []}]}
        out, kept, dropped = brain.verify(b, "196.7 1555.2 51.81")
        self.assertEqual((kept, dropped), (3, 2))
        self.assertEqual(out["stocks"][0]["sid"], "X")
        self.assertEqual(out["market"], [])


class Memory(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        self.c.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
        self.c.execute("CREATE TABLE prices (exch TEXT, code TEXT, d TEXT, close REAL)")
        self.c.execute("CREATE TABLE stocks (sid TEXT, price_exch TEXT, nse_symbol TEXT, bse_code TEXT, in_portfolio INT, in_watchlist INT)")
        memory.ensure(self.c)

    def test_feedback_lessons_scorecard(self):
        bid = memory.save_brief(self.c, "2026-12-18", "A", {"stocks": [{"sid": "X"}]}, 17.0, 40, 30, 2, "s")
        memory.save_brief(self.c, "2026-12-18", "B", {"stocks": [{"sid": "Y"}]}, 140.0, 150, 20, 0, "t")
        memory.feedback(self.c, bid, "X", "useful")
        memory.feedback(self.c, bid, "X", "wrong", "the order book figure was old")     # replaces the first rating
        with self.assertRaises(ValueError):
            memory.feedback(self.c, bid, "X", "great")
        memory.lesson(self.c, "Ignore ESOP allotments")
        ls = memory.lessons(self.c, "X")
        self.assertIn("Ignore ESOP allotments", ls)
        self.assertTrue(any("order book figure was old" in x for x in ls))           # a wrong rating's note becomes a lesson
        sc = memory.scorecard(self.c)
        self.assertEqual(sc["variants"]["A"]["ratings"], {"wrong": 1})
        self.assertEqual(sc["variants"]["A"]["wrong_pct"], 100)
        self.assertEqual(sc["variants"]["B"]["cost_inr_avg"], 140.0)
        self.assertEqual(sc["sessions"], 1)
        b = memory.briefs(self.c)
        self.assertEqual(b["variants"]["A"]["feedback"]["X"]["rating"], "wrong")


class VideoLines(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        self.c.execute("CREATE TABLE stocks (sid TEXT, in_portfolio INT, in_watchlist INT)")
        self.c.execute("CREATE TABLE note_mentions (note_id TEXT, sid TEXT)")
        self.c.executemany("INSERT INTO stocks VALUES(?,?,?)", [("BLS", 1, 0), ("SBIN", 0, 0), ("NEWCO", 0, 0)])

    def test_market_recap_keeps_followed_only(self):
        lines = ["---", "title: x", "$BLS mention — WI: up.", "$SBIN mention — WI: banks rallied.", "UNRESOLVED(NVIDIA) mention"]
        keep, held = external.keep_lines(self.c, lines, {"track_new": False}, "wi.md")
        self.assertEqual(keep, ["---", "title: x", "$BLS mention — WI: up."])
        self.assertEqual(len(held), 2)

    def test_ideas_channel_tracks_a_handful(self):
        lines = ["$NEWCO watch — FF: capacity doubling.", "$BLS mention — FF"]
        keep, _ = external.keep_lines(self.c, lines, {"track_new": True}, "ff.md")
        self.assertEqual(len(keep), 2)
        many = [f"$S{i} mention" for i in range(10)]
        keep, held = external.keep_lines(self.c, many, {"track_new": True}, "ff.md")
        self.assertEqual((len(keep), len(held)), (0, 10))          # 10 names: a recap, not ideas


class Disclosures(unittest.TestCase):
    TEXT = ("Before the acquisition: a) Shares carrying voting rights 2,40,16,398 24.95 24.95 e) Total 2,61,38,742 27.16 "
            "acquired 1,58,033 0.16 0.16 After: 2,41,74,431 25.11 25.11")

    def test_check_keeps_printed_figures_only(self):
        e = D.check({"name": "A", "shares": "1,58,033", "change_pct": "0.16", "before_pct": "24.95", "after_pct": "25.11",
                     "value_inr": "9,99,999"}, self.TEXT)
        self.assertEqual(e["shares"], 158033)
        self.assertEqual((e["before_pct"], e["after_pct"]), (24.95, 25.11))
        self.assertIsNone(e["value_inr"])                                    # not in the filing

    def test_reconcile_unit_slip(self):
        # a PIT XML that wrote 0.3545 for 7,800 shares of a 12.7 Cr-share company
        e = D.reconcile([{"shares": 2500, "change_pct": 11.4, "before_pct": 35.45, "after_pct": 24.09,
                          "pre_qty": 7800, "post_qty": 5300}], 127.1e6)[0]
        self.assertLess(e["change_pct"], 0.01)
        self.assertLess(e["before_pct"], 0.01)
        ok = D.reconcile([{"shares": 8445, "change_pct": 0.05, "before_pct": 47.05, "after_pct": 47.10}], 1.702e7)[0]
        self.assertEqual((ok["before_pct"], ok["after_pct"]), (47.05, 47.10))     # consistent: left alone

    def test_judge(self):
        buy = [{"name": "R Agarwal", "role": "promoter and director", "action": "buy", "shares": 8445, "value_inr": 52.3e5, "mode": "Market Purchase"}]
        self.assertEqual(D.judge(buy, held=True, tracked_investor=False, close=600), ("high", "pos"))
        gift = [{"name": "S", "role": "promoter group", "action": "gift_received", "shares": 158033, "mode": "gift"}]
        self.assertEqual(D.judge(gift, held=True, tracked_investor=False, close=1700)[0], "low")
        small = [{"name": "E", "role": "designated person", "action": "sell", "shares": 100, "value_inr": 30000}]
        self.assertEqual(D.judge(small, held=True, tracked_investor=False, close=300)[0], "low")
        fund = [{"name": "Fund", "role": "investor", "action": "sell", "shares": 2e6, "change_pct": 2.04}]
        self.assertEqual(D.judge(fund, held=True, tracked_investor=False, close=1650), ("high", "neg"))
        pledge = [{"name": "P", "role": "promoter", "action": "pledge_created", "shares": 1e6}]
        self.assertEqual(D.judge(pledge, held=False, tracked_investor=False, close=100), ("high", "neg"))

    def test_words(self):
        title, detail = D.words([{"name": "Mr. Rajendra Nagin Agarwal", "role": "promoter and director", "action": "buy",
                                  "shares": 8445, "change_pct": 0.05, "before_pct": 47.05, "after_pct": 47.10,
                                  "value_inr": 52.3e5, "price": 618.92, "mode": "Market Purchase", "date": "2026-12-17"}], 600)
        self.assertTrue(title.startswith("Promoter Rajendra Nagin Agarwal bought 8,445 sh ₹52.3 L"))
        self.assertIn("47.05%→47.10%", title)
        self.assertLessEqual(len(title), 80)
        self.assertIn("for ₹52.3 L at ₹618.92", detail)
        g, gd = D.words([{"name": "Selena Bijli", "role": "promoter group", "action": "gift_received", "shares": 158033,
                          "change_pct": 0.16, "counterparty": "Ajay Bijli", "mode": "gift"}], 1700)
        self.assertIn("received as a gift 1.58 L sh (0.16%)", g)
        self.assertNotIn("₹", gd)                                           # no value on a gift

    def test_pit_xml(self):
        xml = ('<in-bse-co:Symbol contextRef="MainI">X</in-bse-co:Symbol>'
               '<in-bse-co:CategoryOfPerson contextRef="Disclosure1">Promoter</in-bse-co:CategoryOfPerson>'
               '<in-bse-co:NameOfThePerson contextRef="Disclosure1">A B</in-bse-co:NameOfThePerson>'
               '<in-bse-co:TypeOfInstrument contextRef="Disclosure1">Equity</in-bse-co:TypeOfInstrument>'
               '<in-bse-co:SecuritiesAcquiredOrDisposedTransactionType contextRef="Disclosure1">Buy</in-bse-co:SecuritiesAcquiredOrDisposedTransactionType>'
               '<in-bse-co:SecuritiesAcquiredOrDisposedNumberOfSecurity contextRef="Disclosure1">1000</in-bse-co:SecuritiesAcquiredOrDisposedNumberOfSecurity>'
               '<in-bse-co:SecuritiesAcquiredOrDisposedValueOfSecurity contextRef="Disclosure1">500000</in-bse-co:SecuritiesAcquiredOrDisposedValueOfSecurity>'
               '<in-bse-co:SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding contextRef="Disclosure1">0.10</in-bse-co:SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding>'
               '<in-bse-co:SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding contextRef="Disclosure1">0.11</in-bse-co:SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding>'
               '<in-bse-co:ModeOfAcquisitionOrDisposal contextRef="Disclosure1">Market Purchase</in-bse-co:ModeOfAcquisitionOrDisposal>')
        e = D.read_pit_xml(xml)[0]
        self.assertEqual((e["action"], e["shares"], e["price"]), ("buy", 1000, 500))
        self.assertAlmostEqual(e["after_pct"], 11.0)


if __name__ == "__main__":
    unittest.main()


class NewPieces(unittest.TestCase):
    """Signal tags, the critique, the context trim, compact tool answers, the consultant's cache key, price legs and
    outcomes, event ratings."""

    def test_signals_and_left_out(self):
        b = {"headline": "x", "stocks": [{"sid": "X", "why_now": "close 100", "L1": ["close 100"],
                                          "signals": [{"kind": "promoter_buy", "lean": "+"}, {"kind": "made_up", "lean": "down"},
                                                      {"kind": "valuation_rich", "lean": "neutral"}]}],
             "left_out": [{"sid": "Y", "why": "no new filing"}, {"sid": "Z", "why": "fell 77%"}]}
        out, kept, dropped = brain.verify_all(b, "100")
        self.assertEqual(out["stocks"][0]["signals"], [{"kind": "promoter_buy", "lean": "+"}, {"kind": "other", "lean": "-"},
                                                       {"kind": "valuation_rich", "lean": "0"}])
        self.assertEqual([x["sid"] for x in out["left_out"]], ["Y"])          # Z's figure was never given
        self.assertEqual(dropped, 1)

    def test_trim_context(self):
        msgs = [{"role": "system", "content": "s"}] + [{"role": "tool", "content": "x" * 5000} for _ in range(5)]
        brain._trim_context(msgs, 12000)
        self.assertLessEqual(sum(len(m["content"]) for m in msgs), 12000 + 500)
        self.assertTrue(msgs[1]["content"].endswith("you read this earlier]"))
        self.assertEqual(len(msgs[5]["content"]), 5000)                      # the newest stays whole

    def test_compact(self):
        from tracker.agent import tools
        s = tools.compact({"a": 1.23456, "url": "http://x", "b": None, "c": [], "d": {"e": ""}, "f": "ok"})
        self.assertEqual(s, '{"a":1.23,"f":"ok"}')
        self.assertEqual(tools.compact({"text": "card"}), "card")

    def test_consult_key_ignores_ticks(self):
        from tracker.agent import knowledge
        a, b = card(close=100, chg=1.0), card(close=101, chg=2.0)
        self.assertEqual(knowledge.card_sig(a), knowledge.card_sig(b))       # a day's tick: same answer, no new call
        c = card(results={"period": "Q3 FY27", "sales": 1, "pat": 1})
        self.assertNotEqual(knowledge.card_sig(a), knowledge.card_sig(c))     # new results: ask again


class LearnFromPrice(unittest.TestCase):
    def setUp(self):
        from tracker.agent import learn
        self.L = learn
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        self.c.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
        self.c.execute("CREATE TABLE prices (exch TEXT, code TEXT, d TEXT, close REAL, volume REAL)")
        self.c.execute("CREATE TABLE stocks (sid TEXT, name TEXT, price_exch TEXT, nse_symbol TEXT, bse_code TEXT, in_portfolio INT, in_watchlist INT)")
        for sid in ("UP", "FLAT", "DOWN"):
            self.c.execute("INSERT INTO stocks VALUES(?,?,?,?,?,?,?)", (sid, sid, "NSE", sid, None, 1, 0))
        days = [f"2026-12-{d:02d}" for d in range(1, 31) if date(2026, 12, d).weekday() < 5]
        for i, d in enumerate(days):
            for sid, px in (("UP", 100 * (1.02 ** i)), ("FLAT", 100.0), ("DOWN", 100 * (0.99 ** i))):
                self.c.execute("INSERT INTO prices VALUES('NSE',?,?,?,?)", (sid, d, px, 1000 if not (sid == "UP" and i == 3) else 9000))
        self.days = days
        memory.ensure(self.c)
        learn.ensure(self.c)

    def test_outcomes_and_stats(self):
        d0 = self.days[0]
        memory.save_brief(self.c, d0, "A", {"stocks": [{"sid": "UP", "signals": [{"kind": "promoter_buy", "lean": "+"}]},
                                                    {"sid": "DOWN", "signals": [{"kind": "results_strong", "lean": "+"}]}]},
                          10, 10, 1, 0, "s")
        self.assertGreater(self.L.outcomes(self.c)["new"], 0)
        st = self.L.signal_stats(self.c, 10)
        by = {x["kind"]: x for x in st["kinds"]}
        self.assertEqual(by["promoter_buy"]["hit_pct"], 100)
        self.assertEqual(by["results_strong"]["hit_pct"], 0)
        self.assertEqual(st["designs"]["A"]["hit_pct"], 50)
        self.assertEqual(self.L.outcomes(self.c)["new"], 0)                  # each outcome once

    def test_price_path_legs(self):
        self.c.execute("UPDATE prices SET close=close*1.08 WHERE code='FLAT' AND d>=?", (self.days[5],))
        path, legs = self.L.price_path(self.c, "FLAT", self.days[2], self.days[10])
        self.assertEqual([g["d"] for g in legs], [self.days[5]])
        self.assertIn("+8.0%", path)


class EventRatings(unittest.TestCase):
    def test_rate_and_usefulness(self):
        c = sqlite3.connect(":memory:")
        c.row_factory = sqlite3.Row
        c.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
        c.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, kind TEXT, type TEXT, sid TEXT)")
        c.executemany("INSERT INTO events VALUES(?,?,?,?)", [(1, "investor", "investor_news", None), (2, "price", "zone_verdict", "X"),
                                                             (3, "investor", "investor_news", "Y")])
        memory.rate_event(c, 1, "useful")
        memory.rate_event(c, 3, "useful")
        memory.rate_event(c, 2, "noise")
        self.assertEqual(memory.source_usefulness(c), {"investor_news": {"useful": 2, "noise": 0},
                                                       "zone_verdict": {"useful": 0, "noise": 1}})
        memory.rate_event(c, 2, "clear")
        self.assertNotIn("zone_verdict", memory.source_usefulness(c))
