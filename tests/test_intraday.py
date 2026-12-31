"""python -m unittest tests.test_intraday — the intraday paper test: charges, fills, filters, slots, checkpoints, final."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tracker import intraday as I

TIMES = ["09:15", "09:28", "09:41", "09:55", "10:30", "11:00", "12:00", "13:30", "14:20", "15:12", "15:31"]


def feat(grp="basket", atr=0.02, turn=10.0, close=100.0, label="held"):
    f = {"grp": grp, "atr": atr, "turn_cr": turn, "close": close, "vol_med": 1e5, "ret5": 0.0, "dma20": 0.0,
         "isin": None, "name": "X"}
    if grp == "basket":
        f.update(sid="S", label=label)
    return f


def day(d, paths: dict, feats: dict, results=None, news=None):
    """paths: sym -> list of prices, one per TIMES entry (None = no reading); previous close 100."""
    readings = {}
    for i, hh in enumerate(TIMES):
        readings[hh] = {s: (px[i], 100.0, 1e5 * (i + 1)) for s, px in paths.items() if i < len(px) and px[i] is not None}
    return I.Day(d, TIMES, readings, feats, {hh: -0.005 for hh in TIMES}, news or {}, results or {}, "wide",
                 {s: px[0] / 100 - 1 for s, px in paths.items()})


def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT, updated_at TEXT)")
    c.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, sid TEXT, ts TEXT, d TEXT, kind TEXT, type TEXT, severity TEXT, "
              "title TEXT, detail TEXT, value_cr REAL, url TEXT, source TEXT, data TEXT, backfill INT, dedupe TEXT UNIQUE, created_at TEXT)")
    I._READY.clear()
    I.ensure(c)
    return c


P = {**I.V1, "entry": "zone"}          # most tests pin the zone entry; the turn has its own


class Charges(unittest.TestCase):
    def test_zerodha_intraday(self):
        ch = I.charges(100.0, 101.0, 1000)
        self.assertEqual(ch["brokerage"], 40.0)                 # ₹20 cap on each ₹1 lakh order
        self.assertEqual(ch["stt"], 25.25)                      # 0.025% on the sell
        self.assertEqual(ch["stamp"], 3.0)                      # 0.003% on the buy
        self.assertAlmostEqual(ch["exchange"], 6.17, places=2)  # NSE 0.00307% both sides
        self.assertAlmostEqual(ch["total"], 82.98, delta=0.05)

    def test_small_order_brokerage_is_percent(self):
        self.assertEqual(I.charges(100.0, 100.0, 100)["brokerage"], 6.0)


class Simulate(unittest.TestCase):
    def test_zone_entry_and_time_exit(self):
        dy = day("2026-12-01", {"A": [99, 94, 95, 96, 97, 97, 97, 97, 97, 97.5, 98]}, {"A": feat()})
        r = I.simulate(dy, P)
        t, = r["trades"]
        self.assertEqual(t["entry_hhmm"], "09:28")              # line = 100 × (1 − max(2.5×2%, 3%)) = 95
        self.assertAlmostEqual(t["entry"], 94 * 1.001)
        self.assertEqual((t["exit_hhmm"], t["exit_why"]), ("15:12", "time"))
        self.assertAlmostEqual(t["exit"], 97.5 * 0.999)
        self.assertAlmostEqual(t["net"], t["gross"] - t["charges"]["total"], places=2)
        self.assertIn("fell 6.0%", t["reason"])

    def test_not_deep_enough(self):
        dy = day("2026-12-01", {"A": [99, 95.5, 96, 97]}, {"A": feat()})
        self.assertEqual(I.simulate(dy, P)["trades"], [])

    def test_results_and_thin_are_skipped(self):
        dy = day("2026-12-01", {"A": [99, 90], "B": [99, 90]}, {"A": feat(), "B": feat(turn=1.0)},
                 results={"A": ["2026-11-30T18:00:00+05:30"]})
        r = I.simulate(dy, P)
        self.assertEqual(r["trades"], [])
        st = {c["sym"]: c["status"] for c in r["cands"]}
        self.assertTrue(st["A"].startswith("results"))
        self.assertTrue(st["B"].startswith("thin"))

    def test_news_counts_only_once_fetched(self):
        news = {"A": [("2026-12-01T10:00:00+05:30", "Resignation of CFO")],
                "B": [("2026-12-01T10:00:00+05:30", "Resignation of CFO")]}
        dy = day("2026-12-01", {"A": [99, 94, 95], "B": [99, 99, 99, 99, 94]}, {"A": feat(), "B": feat()}, news=news)
        r = I.simulate(dy, P)
        self.assertEqual([t["sym"] for t in r["trades"]], ["A"])          # A fell before the news was known
        self.assertTrue(next(c for c in r["cands"] if c["sym"] == "B")["status"].startswith("news"))

    def test_three_slots_basket_first_wide_cap(self):
        paths = {s: [99, 85] for s in ("W1", "W2", "W3", "B1")}
        feats = {"W1": feat("wide"), "W2": feat("wide"), "W3": feat("wide"), "B1": feat()}
        r = I.simulate(day("2026-12-01", paths, feats), P)
        syms = [t["sym"] for t in r["trades"]]
        self.assertEqual(syms[0], "B1")
        self.assertEqual(len(syms), 3)
        self.assertEqual(sum(s.startswith("W") for s in syms), 2)

    def test_disaster_stop(self):
        dy = day("2026-12-01", {"A": [99, 94, 90, 86, 88]}, {"A": feat()})
        t, = I.simulate(dy, P)["trades"]
        self.assertEqual((t["exit_why"], t["exit_hhmm"]), ("stop", "09:55"))

    def test_turn_entry(self):
        dy = day("2026-12-01", {"A": [99, 94, 93, 93.6, 95, 95, 95, 95, 95, 96]}, {"A": feat()})
        t, = I.simulate(dy, {**P, "entry": "turn"})["trades"]
        self.assertEqual(t["entry_hhmm"], "09:55")

    def test_target(self):
        dy = day("2026-12-01", {"A": [99, 94, 97, 95, 95, 95, 95, 95, 95, 95]}, {"A": feat()})
        t, = I.simulate(dy, {**P, "target": 0.02})["trades"]
        self.assertEqual(t["exit_why"], "target")
        self.assertAlmostEqual(t["exit"], t["entry"] * 1.02)

    def test_upto_is_causal(self):
        dy = day("2026-12-01", {"A": [99, 94, 95, 96, 97, 97, 97, 97, 97, 97.5, 98]}, {"A": feat()})
        early = I.simulate(dy, P, upto="10:30")["trades"][0]
        self.assertEqual(early["exit_why"], "open")
        self.assertEqual(early["entry"], I.simulate(dy, P)["trades"][0]["entry"])


class Checkpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (I.OUT_DIR, I.load_day, I.START, I._llm_filters, I.MIN_READINGS)
        I.MIN_READINGS = 8                       # the synthetic days have 11 readings
        I.OUT_DIR = Path(self.tmp.name)
        I._llm_filters = lambda *a, **k: ([], "")
        self.c = conn()
        self.c.execute("UPDATE intraday_rules SET params=? WHERE version=1", (json.dumps(P),))   # these were written for the zone entry

    def tearDown(self):
        I.OUT_DIR, I.load_day, I.START, I._llm_filters, I.MIN_READINGS = self.saved
        self.tmp.cleanup()

    def _run(self, path, n=15):
        ds = [f"2026-12-{i:02d}" for i in range(1, n + 1)]
        days = {d: day(d, {"A": path, "B": path}, {"A": feat(), "B": feat("wide")}) for d in ds}
        I.load_day = lambda conn, d: days[d]
        I.START = ds[0]
        return [I.finalize(self.c, d) for d in ds]

    def test_checkpoint_adopts_a_target_when_the_bounce_fades(self):
        # every day: into the zone, +4% bounce, then back under the entry by the close — a target wins every day
        out = self._run([99, 94, 98, 96, 94, 93, 93, 93, 93, 92.5, 92])
        self.assertTrue(out[4]["checkpoint"]["changed"])
        v, p = I.rule_for(self.c, "2026-12-06")
        self.assertEqual(v, 2)
        self.assertTrue(p["target"])
        self.assertTrue((I.OUT_DIR / "review-1.md").exists())
        self.assertTrue((I.OUT_DIR / "final.md").exists())
        ev = self.c.execute("SELECT severity, title FROM events WHERE type='intraday_report'").fetchone()
        self.assertEqual(ev[0], "high")
        card = json.loads(self.c.execute("SELECT v FROM kv WHERE k='intraday_card'").fetchone()[0])
        self.assertIn("Day 15 of 15", card["line"])
        self.assertTrue(card["final"])

    def test_no_change_when_nothing_is_better(self):
        out = self._run([99, 94, 95, 96, 97, 97, 97, 97, 97, 98, 98], n=5)   # steady recovery to the close
        self.assertFalse(out[4]["checkpoint"]["changed"])
        self.assertEqual(I.rule_for(self.c, "2026-12-06")[0], 1)

    def test_a_short_day_does_not_count(self):
        ds = ["2026-12-01", "2026-12-02"]
        days = {"2026-12-01": day(ds[0], {"A": [99, 99]}, {"A": feat()}), "2026-12-02": day(ds[1], {"A": [99] * 11}, {"A": feat()})}
        days["2026-12-01"].times = TIMES[:5]
        I.load_day = lambda conn, d: days[d]
        I.START = ds[0]
        a, b = I.finalize(self.c, ds[0]), I.finalize(self.c, ds[1])
        self.assertIsNone(a["n"])
        self.assertEqual(b["n"], 1)


class ExDateTest(unittest.TestCase):
    def test_bonus_ex_date_previous_close_scaled(self):
        """CHOICEIN 18 Dec 2026: 1:1 bonus, NSE's previous close ₹773.25 against ₹384 — not a 50% fall."""
        c = conn()
        c.execute("CREATE TABLE corp_actions (exch TEXT, code TEXT, ex_date TEXT, purpose TEXT, factor REAL, source TEXT)")
        c.execute("INSERT INTO corp_actions VALUES('NSE','CHOICEIN','2026-12-18','BONUS 1:1',0.5,'t')")
        c.execute("INSERT INTO corp_actions VALUES('NSE','OTHER','2026-12-18','DIVIDEND',NULL,'t')")
        rd = {"09:45": {"CHOICEIN": (384.23, 773.25, 1e6), "OTHER": (95.0, 100.0, 1e5)}}
        I.ex_date_adjust(c, "2026-12-18", rd)
        self.assertAlmostEqual(rd["09:45"]["CHOICEIN"][1], 386.625)
        self.assertEqual(rd["09:45"]["OTHER"][1], 100.0)
        I.ex_date_adjust(sqlite3.connect(":memory:"), "2026-12-18", rd)      # no table: left alone


if __name__ == "__main__":
    unittest.main()


# ── 1 Dec 2026: 5-minute / 1-minute readings, trend states, the momentum shadow book ─────────────────────────

import gzip  # noqa: E402
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from tracker import intraday_reader as R  # noqa: E402


class GridAndFine(unittest.TestCase):
    def _day(self):
        dy = day("2026-12-02", {"A": [99, 99, 94, 95, 93, 96, 97, 97, 97, 97.5, 98]}, {"A": feat()})
        dy.kinds = {hh: "grid" for hh in TIMES}
        dy.kinds["09:41"] = "fine"            # the fall to 94 is seen only on a 1-minute reading
        return dy

    def test_entries_only_on_grid(self):
        t, = I.simulate(self._day(), P)["trades"]
        self.assertEqual(t["entry_hhmm"], "09:55")      # 95 → line 95 reached on the next grid reading

    def test_exits_use_fine_readings_only_when_played(self):
        dy = day("2026-12-02", {"A": [99, 94, 85, 95, 95, 96, 97, 97, 97, 97.5, 98]}, {"A": feat()})
        dy.kinds = {hh: "grid" for hh in TIMES}
        dy.kinds["09:41"] = "fine"
        played = I.simulate(dy, P)["trades"][0]
        compared = I.simulate(dy, P, fine=False)["trades"][0]
        self.assertEqual(played["exit_why"], "stop")    # 85 on the 1-minute reading
        self.assertEqual(compared["exit_why"], "time")  # variants never see it

    def test_tick_readings_are_entries_only_without_grid(self):
        dy = day("2026-12-02", {"A": [99, 94]}, {"A": feat()})
        dy.kinds = {"09:15": "tick", "09:28": "tick"}
        self.assertEqual(len(I.simulate(dy, P)["trades"]), 1)


class Capture(unittest.TestCase):
    def setUp(self):
        self.c = conn()
        self.c.execute("CREATE TABLE stocks (sid TEXT, nse_symbol TEXT, in_portfolio INT, in_watchlist INT)")
        self.c.execute("INSERT INTO stocks VALUES ('B','BAS',1,0)")

    def _traded(self, moves):
        return [{"symbol": s, "series": "EQ", "lastPrice": str(100 * (1 + m)), "previousClose": "100",
                 "totalTradedVolumecsv": "1000", "totalTradedValuecsv": "5"} for s, m in moves.items()]

    def test_first_reading_then_movers_and_basket(self):
        quiet = {f"Q{i}": 0.001 for i in range(60)}
        I.capture_wide(self.c, "2026-12-02T09:15:02+05:30", self._traded({**quiet, "BAS": 0.0, "MOV": 0.0}), "grid")
        I.capture_wide(self.c, "2026-12-02T09:20:02+05:30", self._traded({**quiet, "BAS": 0.0, "MOV": -0.03}), "grid")
        I.capture_wide(self.c, "2026-12-02T09:25:02+05:30", self._traded({**quiet, "BAS": 0.0, "MOV": -0.01}), "grid")
        n = dict(self.c.execute("SELECT sym, COUNT(*) FROM intraday_wide GROUP BY sym").fetchall())
        self.assertEqual(n["Q0"], 1)              # quiet: the first reading only
        self.assertEqual(n["BAS"], 3)             # the basket: always
        self.assertEqual(n["MOV"], 3)             # moved 3% at 09:20: kept from then on, at -1% too
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM intraday_market").fetchone()[0], 3)

    def test_tick_reading_skipped_when_the_reader_ran(self):
        quiet = {f"Q{i}": 0.0 for i in range(60)}
        I.capture_wide(self.c, "2026-12-02T09:15:02+05:30", self._traded(quiet), "grid")
        self.assertEqual(I.capture_wide(self.c, "2026-12-02T09:28:11+05:30", self._traded(quiet), "tick"), 0)


class TrendState(unittest.TestCase):
    def test_states(self):
        self.assertEqual(I.trend_state({"vs50": 0.1, "vs200": 0.5, "d50_up": True, "lower_highs": False}), "momentum")
        self.assertEqual(I.trend_state({"vs50": 0.05, "vs200": 0.3, "d50_up": True, "lower_highs": True}),
                         "above both, lower highs")
        self.assertEqual(I.trend_state({"vs50": -0.07, "vs200": 0.1}), "below DMA50, above DMA200")
        self.assertEqual(I.trend_state({"vs50": -0.15, "vs200": -0.3}), "below both")
        self.assertEqual(I.trend_state({"vs50": None, "vs200": 0.1}), "other")


class Momentum(unittest.TestCase):
    def _feat(self, **kw):
        f = feat(**{k: v for k, v in kw.items() if k in ("grp", "turn")})
        f.update(vol_med=1e4, state=kw.get("state", "momentum"), vs50=0.1, vs200=0.3, d50_up=True, lower_highs=False)
        return f

    def test_calls_scores_and_first3(self):
        # M rises 4% by 10:30 on heavy volume, reaches +2% more, fades into the close; L has light volume
        paths = {"M": [100, 101, 102, 103, 104, 106.5, 105, 104, 103, 102, 102], "L": [100, 101, 102, 103, 104, 104]}
        dy = day("2026-12-02", paths, {"M": self._feat(), "L": self._feat()})
        for hh in dy.readings:                                     # L: far under its usual pace all day
            if "L" in dy.readings[hh]:
                dy.readings[hh]["L"] = (dy.readings[hh]["L"][0], 100.0, 10.0)
        c, = I.simulate_mom(dy)
        self.assertEqual((c["sym"], c["entry_hhmm"], c["state"], c["first3"]), ("M", "09:55", "momentum", 1))
        self.assertGreater(c["target_net"], 0)                    # 106.5 ≥ entry × 1.02
        self.assertLess(c["close_net"], 0)                        # 102 at 15:12
        self.assertGreater(c["trail_net"], c["close_net"])        # out at 105 after the 106.5 high
        self.assertIn("momentum", c["reason"])

    def test_results_day_jump_is_not_a_call(self):
        dy = day("2026-12-02", {"M": [100, 104, 104]}, {"M": self._feat()}, results={"M": ["2026-12-01T18:00:00+05:30"]})
        self.assertEqual(I.simulate_mom(dy), [])

    def test_next_open_filled_with_delivery_charges(self):
        c = conn()
        dy = day("2026-12-02", {"M": [100, 101, 102, 103, 104, 104, 104, 104, 104, 104, 104]}, {"M": self._feat()})
        I._persist_mom(c, "2026-12-02", I.simulate_mom(dy))
        nxt = day("2026-12-03", {"M": [106, 106]}, {"M": self._feat()})
        self.assertEqual(I._fill_next_open(c, nxt), 1)
        px, net = c.execute("SELECT next_open, next_open_net FROM intraday_mom WHERE kind='jump'").fetchone()
        self.assertAlmostEqual(px, 106 * 0.999, places=2)
        self.assertGreater(I.charges_delivery(104, 106, 960)["total"], I.charges(104, 106, 960)["total"])


class Features(unittest.TestCase):
    def test_split_is_back_adjusted(self):
        tmp = tempfile.TemporaryDirectory()
        saved = (I.BHAV_DIR, I.OUT_DIR)
        I.BHAV_DIR, I.OUT_DIR = Path(tmp.name) / "bhav", Path(tmp.name) / "out"
        try:
            (I.BHAV_DIR / "2026").mkdir(parents=True)
            import datetime as dt
            d0 = dt.date(2026, 6, 1)
            px = 200.0
            for i in range(80):                      # 80 sessions rising 0.5% a day, a 1:2 split on session 60
                day_ = d0 + dt.timedelta(days=i)
                prev = px
                px *= 1.005
                if i == 60:
                    prev, px = prev / 2, px / 2
                row = f"{day_},NSE,S,S,INE1,EQ,S LTD,{px},{px * 1.01},{px * 0.99},{px},{prev},1000,{px * 1000 * 300}\n"
                (I.BHAV_DIR / "2026" / f"{day_:%Y%m%d}.csv.gz").write_bytes(gzip.compress(
                    ("d,exch,code,symbol,isin,series,name,open,high,low,close,prev_close,volume,turnover\n" + row).encode()))
            c = conn()
            c.execute("CREATE TABLE stocks (sid TEXT, nse_symbol TEXT, in_portfolio INT, in_watchlist INT, exited_on TEXT, is_sme INT)")
            f = I.features(c, "2026-12-01")["S"]
            self.assertGreater(f["vs50"], 0)                    # without the adjustment the split reads as a crash
            self.assertLess(f["vs50"], 0.2)
            self.assertTrue(f["d50_up"])
            self.assertEqual(f["state"], "other")               # no 200 sessions yet
        finally:
            I.BHAV_DIR, I.OUT_DIR = saved
            tmp.cleanup()


class ReaderTiming(unittest.TestCase):
    IST = ZoneInfo("Asia/Kolkata")

    def test_next_due(self):
        t = datetime(2026, 12, 2, 10, 2, 30, tzinfo=self.IST)
        self.assertEqual(R.next_due(t, False).strftime("%H:%M"), "10:05")
        self.assertEqual(R.next_due(t, True).strftime("%H:%M"), "10:03")
        self.assertEqual(R.next_due(datetime(2026, 12, 2, 9, 10, tzinfo=self.IST), False).strftime("%H:%M"), "09:15")

    def test_kind(self):
        self.assertEqual(R.kind_of(datetime(2026, 12, 2, 10, 5, 3, tzinfo=self.IST)), "grid")
        self.assertEqual(R.kind_of(datetime(2026, 12, 2, 10, 6, 3, tzinfo=self.IST)), "fine")


# ── 1 Dec 2026 evening: overbought, quiet-then-jump, dips in recent jumpers, a 1% stop ─────────────────────────

class Overbought(unittest.TestCase):
    def test_overbought_dip_is_skipped_and_logged(self):
        f = feat()
        f.update(overbought=True, rsi14=76.0, dma20=0.18)
        r = I.simulate(day("2026-12-02", {"A": [99, 94, 95]}, {"A": f}), P)
        self.assertEqual(r["trades"], [])
        self.assertTrue(r["cands"][0]["status"].startswith("overbought"))
        self.assertEqual(len(I.simulate(day("2026-12-02", {"A": [99, 94, 95]}, {"A": f}), {**P, "skip_overbought": False})["trades"]), 1)

    def test_grid_has_the_opposite(self):
        self.assertTrue(any(not v["skip_overbought"] for v in I.variants(P)))
        self.assertEqual(len(I.variants(P)), 144)

    def test_rsi(self):
        self.assertEqual(I._rsi([100 + i for i in range(40)]), 100.0)
        self.assertLess(I._rsi([100 - i * 0.5 for i in range(40)]), 5)
        self.assertIsNone(I._rsi([100] * 10))


class ShadowKinds(unittest.TestCase):
    def _f(self, **kw):
        f = feat(**{k: v for k, v in kw.items() if k in ("grp",)})
        f.update(vol_med=1e4, state="momentum", vs50=0.1, vs200=0.3, d50_up=True, lower_highs=False, rsi14=60,
                 overbought=False, recent_jump=kw.get("recent_jump", False), days_since_jump=kw.get("dsj"),
                 jump_quiet=kw.get("jq", False))
        return f

    def test_dip_in_recent_jumper(self):
        dy = day("2026-12-02", {"J": [100, 99.5, 98.8, 98.5, 99, 100, 101, 101, 101, 101.5, 101.5],
                                "N": [100, 99.5, 98.8, 98.5]},
                 {"J": self._f(recent_jump=True, dsj=2), "N": self._f()})
        c, = I.simulate_mom(dy)
        self.assertEqual((c["sym"], c["kind"], c["entry_hhmm"]), ("J", "dip", "09:41"))
        self.assertGreater(c["close_net"], 0)
        self.assertIn("after a jump day", c["reason"])

    def test_stop1_and_quiet_flag(self):
        dy = day("2026-12-02", {"Q": [100, 101, 102, 103.5, 102.3, 104, 106, 106, 106, 106, 106]},
                 {"Q": self._f(jq=True)})
        c, = I.simulate_mom(dy)
        self.assertEqual(c["factors"]["jump_quiet"], 1)
        self.assertLess(c["stop1_net"], 0)               # 102.3 ≤ entry × 0.99 at 10:30
        self.assertGreater(c["close_net"], 0)            # the close at 106 would have paid
        self.assertIn("quiet", c["reason"])

    def test_report_groups(self):
        c = conn()
        dy = day("2026-12-02", {"Q": [100, 101, 102, 103.5, 104, 104, 104, 104, 104, 104, 104]}, {"Q": self._f(jq=True)})
        I._persist_mom(c, "2026-12-02", I.simulate_mom(dy))
        txt = "\n".join(I.mom_rows(c))
        self.assertIn("after quiet sessions", txt)
        self.assertIn("1% stop", txt)


class FeaturesJumps(unittest.TestCase):
    def test_jump_then_quiet(self):
        tmp = tempfile.TemporaryDirectory()
        saved = (I.BHAV_DIR, I.OUT_DIR)
        I.BHAV_DIR, I.OUT_DIR = Path(tmp.name) / "bhav", Path(tmp.name) / "out"
        try:
            (I.BHAV_DIR / "2026").mkdir(parents=True)
            import datetime as dt
            px, d0 = 100.0, dt.date(2026, 9, 1)
            for i in range(60):                     # flat, then a +8% jump on 5x volume, then two quiet sessions
                prev = px
                vol = 1000
                if i == 57:
                    px, vol = px * 1.08, 5000
                elif i > 57:
                    px, vol = px * 1.002, 900
                day_ = d0 + dt.timedelta(days=i)
                row = f"{day_},NSE,S,S,INE1,EQ,S LTD,{px},{px * 1.01},{px * 0.99},{px},{prev},{vol},{px * vol * 300}\n"
                (I.BHAV_DIR / "2026" / f"{day_:%Y%m%d}.csv.gz").write_bytes(gzip.compress(
                    ("d,exch,code,symbol,isin,series,name,open,high,low,close,prev_close,volume,turnover\n" + row).encode()))
            c = conn()
            c.execute("CREATE TABLE stocks (sid TEXT, nse_symbol TEXT, in_portfolio INT, in_watchlist INT, exited_on TEXT, is_sme INT)")
            f = I.features(c, "2026-12-01")["S"]
            self.assertEqual(f["days_since_jump"], 3)
            self.assertTrue(f["recent_jump"])
            self.assertTrue(f["jump_quiet"])
            self.assertIsNotNone(f["rsi14"])
        finally:
            I.BHAV_DIR, I.OUT_DIR = saved
            tmp.cleanup()


class ReaderGuard(unittest.TestCase):
    def test_after_hours_is_not_stored(self):
        r = R.read_once(None, datetime(2026, 12, 2, 17, 56, tzinfo=ZoneInfo("Asia/Kolkata")))
        self.assertEqual(r["stored"], 0)
        self.assertIn("skipped", r)


# ── 1 Jan 2027: a lock or a stuck network call no longer costs the day ─────────────────────────────────────────────

import contextlib  # noqa: E402
import sqlite3  # noqa: E402
import time as _time  # noqa: E402
from datetime import timedelta  # noqa: E402
from unittest import mock  # noqa: E402


class ReaderSurvivesLocks(unittest.TestCase):
    IST = ZoneInfo("Asia/Kolkata")

    def setUp(self):
        R._pending.clear()
        self.written = []
        self.locked = 1                        # the first write meets a locked database

        def capture(conn, ts, rows, kind="tick"):
            if self.locked:
                self.locked -= 1
                raise sqlite3.OperationalError("database is locked")
            self.written.append((ts, kind, [r["symbol"] for r in rows]))
            return len(rows)
        self.conn = mock.MagicMock()
        patches = [mock.patch.object(R.intraday, "capture_wide", capture),
                   mock.patch.object(R.intraday, "step", lambda conn, now, today=True: {"trades": 0}),
                   mock.patch.object(R, "session", contextlib.contextmanager(lambda: (yield self.conn))),
                   mock.patch.object(R, "kv_set", lambda *a: None),
                   mock.patch("tracker.breakouts.live_alerts", lambda conn, ts: None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(R._pending.clear)

    def _rows(self, *syms):
        return [{"symbol": s, "series": "EQ", "lastPrice": 10, "previousClose": 11, "pchange": -9} for s in syms] + \
               [{"symbol": "SMEX", "series": "SM", "lastPrice": 5}]

    def test_reading_held_through_a_lock_is_written_later_with_its_own_time(self):
        t1, t2 = datetime(2026, 12, 31, 15, 0, 2, tzinfo=self.IST), datetime(2026, 12, 31, 15, 10, 2, tzinfo=self.IST)
        with mock.patch.object(R, "fetch_traded", lambda http: self._rows("A", "B")):
            with self.assertRaises(sqlite3.OperationalError):
                R.read_once(None, t1)
            self.assertEqual(len(R._pending), 1)               # kept, not thrown away
            r = R.read_once(None, t2)
        self.assertEqual([w[0][11:16] for w in self.written], ["15:00", "15:10"])   # oldest first, own times
        self.assertEqual(self.written[0][1], "grid")
        self.assertEqual(self.written[0][2], ["A", "B"])        # EQ rows only, trimmed to the fields kept
        self.assertEqual(r["late"], 1)
        self.assertEqual(R._pending, [])

    def test_held_readings_are_capped(self):
        self.locked = 10 ** 6
        with mock.patch.object(R, "fetch_traded", lambda http: self._rows("A")):
            for m in range(R.PENDING_MAX + 5):
                with self.assertRaises(sqlite3.OperationalError):
                    R.read_once(None, datetime(2026, 12, 31, 10, 0, tzinfo=self.IST) + timedelta(minutes=m))
        self.assertEqual(len(R._pending), R.PENDING_MAX)
        self.assertEqual(R._pending[0][0][11:16], "10:05")        # the oldest went first

    def test_closing_write_retries_on_a_lock(self):
        R._pending.append(("2026-12-31T15:35:02+05:30", "grid", self._rows("A")[:1]))
        with mock.patch.object(R.time, "sleep", lambda s: None):
            res = R.finish(datetime(2026, 12, 31, 15, 37, tzinfo=self.IST))
        self.assertEqual(res, {"trades": 0})
        self.assertEqual(len(self.written), 1)

    def test_closing_write_gives_up_on_other_errors(self):
        with mock.patch.object(R.intraday, "step", mock.Mock(side_effect=sqlite3.OperationalError("disk I/O error"))):
            self.locked = 0
            with self.assertRaises(sqlite3.OperationalError):
                R.finish(datetime(2026, 12, 31, 15, 37, tzinfo=self.IST))


class FetchDeadline(unittest.TestCase):
    def test_a_stuck_call_times_out(self):
        with mock.patch.object(R, "FETCH_DEADLINE", 0.2), \
                mock.patch.object(R.live, "_nse", lambda http, path: _time.sleep(3)):
            t0 = _time.monotonic()
            with self.assertRaises(TimeoutError):
                R.fetch_traded(None)
            self.assertLess(_time.monotonic() - t0, 1.5)

    def test_answer_and_errors_pass_through(self):
        with mock.patch.object(R.live, "_nse", lambda http, path: {"total": {"data": [{"symbol": "A"}]}}):
            self.assertEqual(R.fetch_traded(None), [{"symbol": "A"}])
        with mock.patch.object(R.live, "_nse", mock.Mock(side_effect=RuntimeError("NSE: HTTP 403"))):
            with self.assertRaises(RuntimeError):
                R.fetch_traded(None)
