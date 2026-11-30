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


P = dict(I.V1)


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


if __name__ == "__main__":
    unittest.main()
