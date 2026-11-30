"""
Money math: NSE tick sizes, Zerodha delivery charges, the swing book's slot quantity, usable cash after a sale,
confirm_fills, the ledger's fill test, and the pm sizes. Numbers are worked by hand in the comments.

    python -m unittest tests.test_money -v
"""
from __future__ import annotations

import unittest
from datetime import date

from swing import engine as E
from tests import fixtures as fx
from tests.test_pm import C, F, INP, Z, one
from tracker import ledger, pm

D = fx.D


class TickSizes(unittest.TestCase):
    def test_bands(self):
        from swing import live
        for px, t in ((249.99, 0.01), (250.0, 0.05), (999.95, 0.05), (1000.0, 0.10), (4999.9, 0.10), (5000.0, 0.50),
                      (19999.0, 1.00), (25000.0, 5.0)):
            self.assertEqual(live.tick(px), t, px)

    def test_buy_rounds_down_and_target_rounds_up(self):
        from swing import live
        self.assertEqual(live.down(311.17), 311.15)          # KTKBANK's 1 Dec trigger
        self.assertEqual(live.up(323.56), 323.6)
        self.assertEqual(live.down(249.999), 249.99)


class Charges(unittest.TestCase):
    def test_delivery_charges_on_one_lakh(self):
        # buy: STT 0.1% + stamp 0.015% + (NSE 0.00297% + SEBI 0.0001%) × 1.18 GST = ₹118.62
        self.assertAlmostEqual(E.buy_cost(100_000), 118.62, places=2)
        # sell: STT 0.1% + (0.00297% + 0.0001%) × 1.18 + DP ₹15.93 = ₹119.55
        self.assertAlmostEqual(E.sell_cost(100_000), 119.55, places=2)

    def test_round_trip_is_about_a_quarter_percent(self):
        rt = (E.buy_cost(100_000) + E.sell_cost(101_510)) / 100_000
        self.assertAlmostEqual(rt, 0.0024, places=4)         # audit F18: the +1.51% gross trade nets ≈ +1.27%


class SwingBook(unittest.TestCase):
    def setUp(self):
        from swing import live
        self.c = fx.uptrend(260, 300.0, 0.002, [-0.03, -0.03, -0.03])
        self.n = len(self.c)
        self.other = fx.uptrend(self.n, 200.0, 0.002)
        panel = fx.swing_panel({"KTK": self.c, "OTH": self.other}, date(2026, 11, 27))
        self.w = fx.SwingWorld(panel, ["KTK", "OTH"], live.new_book("2026-11-01", capital=500000, slots=5))

    def tearDown(self):
        self.w.close()

    def test_one_slot_is_a_fifth_of_equity_at_the_trigger(self):
        p = self.w.plan()
        b = p["buys"][0]
        self.assertEqual(b["qty"], int(100_000 // b["trigger"]))
        self.assertLessEqual(b["qty"] * b["trigger"], 100_000)
        self.assertEqual((p["book"]["free"], p["book"]["cash_next"]), (5, 500_000))

    def test_confirm_fills_is_on_by_default(self):
        self.assertTrue(self.w.book["confirm_fills"])
        p = self.w.plan()
        self.assertEqual((p["sells"], p["book"]["equity"]), ([], 500_000))

    def test_a_recorded_buy_costs_its_charges_and_a_sale_frees_its_cash_next_session(self):
        # recorded buy on the last bar (27 Nov) at ₹466.95 × 214; Monday opens 5% higher → the +4% limit fills at the open
        trig = self.w.plan()["buys"][0]["trigger"]
        self.w.book["corrections"].append({"kind": "bought", "sym": "KTK", "date": "2026-11-27", "qty": 214, "price": trig})
        p = self.w.plan()
        cost = 214 * trig + E.buy_cost(214 * trig)
        self.assertAlmostEqual(p["book"]["cash_next"], 500_000 - cost, delta=1)
        up = self.c + [self.c[-1] * 1.05]
        panel = fx.swing_panel({"KTK": up, "OTH": fx.uptrend(len(up), 200.0)}, date(2026, 11, 30))
        panel["open"].iloc[-1, 0] = self.c[-1] * 1.05
        p2 = self.w.plan(panel)
        self.assertEqual([s["sym"] for s in p2["sold_today"]], ["KTK"])
        x = p2["sold_today"][0]["exit"]
        proceeds = 214 * x - E.sell_cost(214 * x)
        # the engine counts sale proceeds as usable on the next session (ARCHITECTURE.md says "T+2": a doc mismatch)
        self.assertAlmostEqual(p2["book"]["cash_next"], 500_000 - cost + proceeds, delta=1)
        self.assertEqual(p2["book"]["free"], 5)


class LedgerFill(unittest.TestCase):
    """A GTT counts as filled only when the session's low trades 0.1% through the trigger; the fill is the lower of
    the open and the trigger."""

    def setUp(self):
        self.db = fx.Scratch()
        self.db.stock("AAA", held=False, watch=True)
        for i in range(25):
            self.db.stock(f"U{i:02d}", held=False, watch=True)
            self.db.prices(f"U{i:02d}", [100.0] * 40, date(2026, 12, 31))

    def tearDown(self):
        self.db.close()

    def gtt(self, low: float, open_: float = 101.0):
        bars = {D: {"open": open_, "low": low, "high": 102.0, "close": 101.0}}
        self.db.prices("AAA", [101.0] * 40, date(2026, 12, 31), bars=bars)
        ledger.record(self.db.conn, sid="AAA", agent="swing", side="buy", d=D, ref_price=100.0, setup=ledger.SWING_SETUP,
                      entry=100.0, horizon_days=5)
        ledger.score(self.db.conn)
        return self.db.conn.execute("SELECT filled, fill_price FROM outcomes WHERE horizon=5").fetchone()

    def test_a_touch_is_not_a_fill(self):
        self.assertEqual(self.gtt(low=99.95)["filled"], 0)           # 0.05% through

    def test_through_by_a_tenth_fills_at_the_trigger(self):
        r = self.gtt(low=99.85)
        self.assertEqual((r["filled"], r["fill_price"]), (1, 100.0))

    def test_a_gap_down_fills_at_the_open(self):
        r = self.gtt(low=97.0, open_=98.0)
        self.assertEqual((r["filled"], r["fill_price"]), (1, 98.0))


class PmSizes(unittest.TestCase):
    def test_exit_sells_everything_and_reduce_a_third(self):
        for verdict, action, qty in (("Exit", "exit", 1000), ("Reduce", "reduce", 333), ("Book profits", "reduce", 500)):
            l = one(pm.decide(INP(zone={"A": Z(verdict)}), C), "A", "long")
            self.assertEqual((l["action"], l["size"]["qty"]), (action, qty), verdict)

    def test_nothing_held_nothing_to_sell(self):
        l = one(pm.decide(INP(zone={"A": Z("Exit")}, facts={"A": F(held_qty=0, held_value=0.0)}), C), "A", "long")
        self.assertEqual(l["action"], "skip")


if __name__ == "__main__":
    unittest.main()
