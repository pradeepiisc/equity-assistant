"""
Intraday dip-and-bounce paper test (forward test, 15 counted trading days from 1 Dec 2026). Nothing here places an order.

The idea (the user's, 2026-11-30): a sound stock that falls hard during the day and bounces back can be bought in the
fall and sold the same day. At most 3 paper trades a day of ₹1 lakh each; buy and sell the same day (intraday charges,
never touches long-term lots), out by the first reading at or after 15:10, an 8% disaster stop.

Rule v1 (from intraday_backtest.py — daily bars, 2024–Nov 2026, Zerodha intraday charges + 0.1% slippage a side):
  zone line = previous close × (1 − max(k × ATR14%, 3%)), k = 2.5 for the basket (held, exited, watchlist), 3.0 for
  the wider list (every NSE EQ stock trading ₹2 cr+ a day); a paper buy on the turn — the first reading 0.5%+ off the
  day's low after the stock was under the line, while still at least half the fall down (from 1 Dec 2026; before that
  at the first reading under the line), 09:15–14:30, if the stock has no results filed since the previous session and no material announcement known at
  that moment, trades ₹2 cr+ a day (20-day median) and costs ₹20+. Basket stocks go first in a reading; the wider list
  takes at most 2 of the 3 slots before 13:00. One trade per stock per day.
Readings (from 2 Dec 2026): intraday_reader.py, its own process (LaunchAgent com.equity-assistant.intraday), reads NSE's
stocksTraded list every 5 minutes ("grid" readings) and every minute while a paper trade is open ("fine" readings, used
for exits only); the tick's 15-minute fetch is the fallback ("tick" readings, used only on a day without grid readings).
`capture_wide` keeps every stock's first reading of the day and, after that, the basket and every stock that has moved
2.5%+ either way (the rest cannot trigger a rule), plus the market's median move per reading (intraday_market). Fills are paper fills at the reading's price + 0.1% (sells − 0.1%); a target sells at the
target. Every decision is reproducible: features come from the bhavcopy files before the day, news counts only once the
tracker had fetched it (feed_items.fetched_at ≤ the reading).

Checkpoints: after counted day 5 and day 10 the code replays a grid of variants (depth, entry on the turn, target, stop,
news filter) over every stored reading, gpt-4.1 reads the trade log and proposes up to two filters, and a change goes live
from the next session only if the replay beats the current rule by ₹250+ a trade, without its single best trade, on 6+
trades, and does not contradict the 2-year back-test (intraday_stats.json). After day 15 the final report is written and
a high-severity event pushes it. Reports: data/tracker/intraday/ (day-<d>.md, review-<n>.md, final.md); Today shows kv
`intraday_card`.

Momentum shadow book (the user's idea, 1 Dec 2026; no slots — daily bars say it loses as a same-day trade): a stock
up 3%+ at a grid reading 09:30–14:30 on 2×+ its usual volume pace, no results since the previous session, ₹2 cr+ a day.
Each call is labelled by its trend state before the day — momentum (above DMA50 and DMA200, DMA50 rising, no lower
highs over 10 sessions), above both but lower highs, below DMA50 above DMA200, below both — and scored four ways: sold at
the first reading after 15:10, a +2% target else the close, a 1.5% trail from the high since the buy, and the next day's
first reading (delivery charges), plus a 1% stop (the user's, 1 Dec: strict stops on overbought / rising stocks); jumps
after 1–3 quiet sessions and overbought ones (RSI14 > 70 or 15%+ over the 20-day) are flagged. A second kind of call,
also the user's idea: a dip of 1%+ in a momentum stock with a jump day in the last 5 sessions. Daily bars said neither
beats the charges. Table intraday_mom; a section in each day's report and in the 15-day report.
Rule v1 also skips a dip in a stock overbought the day before (added 1 Dec 2026, before the first counted day: such dips
made ₹842 a trade vs ₹2,641 on 2024–26 daily bars, all NSE).

CLI: python -m tracker.intraday status | replay DAY [--variant JSON] | finalize DAY [--force] | review N [--dry-run] | final
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import sqlite3
import statistics
import sys
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import RAW_DIR, TRACKER_DIR
from .db import add_event, kv_get, kv_set
from .util import now_ist

START = "2026-12-01"             # counted day 1 (30 Nov is a trial day, day 0)
DAYS = 15
CHECKPOINTS = (5, 10)
OUT_DIR = TRACKER_DIR / "intraday"
STATS_PATH = Path(__file__).resolve().parent / "intraday_stats.json"
BHAV_DIR = RAW_DIR / "bhavcopy" / "nse"
MIN_READINGS = 15                # a day counts with 15+ readings and one at/after the exit time

V1 = {
    # entry "turn" (1 Dec 2026, the user's call before day 1): the 60-session 5-minute replay (intraday_history.py)
    # made +₹40,477 on the turn vs +₹17,859 on entering the zone; without each one's best trade +₹14,585 vs −₹7,019
    "k_basket": 2.5, "k_wide": 3.0, "floor": 0.03, "entry": "turn", "bounce": 0.005, "target": None, "stop": 0.08,
    "entry_from": "09:15", "entry_to": "14:30", "exit_at": "15:10", "max_trades": 3, "wide_max_before_13": 2,
    "turn_min_cr": 2.0, "min_price": 20.0, "skip_results": True, "skip_news": True, "size": 100000.0, "slip": 0.001,
    "filters": [], "skip_overbought": True,       # added 1 Dec 2026, before the first counted day (the user's call)
}
FACTORS = {                      # what a trade records and an LLM-proposed filter may test (all known at entry)
    "depth_pct": "fall from the previous close, %",
    "depth_atr": "fall in multiples of the stock's ATR14%",
    "atr_pct": "ATR14 as % of price",
    "market_pct": "median move of liquid NSE stocks at that reading, %",
    "vol_pace": "volume so far ÷ (20-day median volume × share of the session gone)",
    "gap_pct": "move at the first reading of the day, %",
    "ret5_pct": "return over the 5 sessions before today, %",
    "dma20_pct": "previous close vs its 20-day average, %",
    "minute": "minutes since 09:15 at entry",
    "turn_cr": "20-day median traded value, ₹ cr",
    "vs_dma50_pct": "previous close vs its 50-day average, %",
    "vs_dma200_pct": "previous close vs its 200-day average, %",
    "dma50_up": "1 if the 50-day average is above its value 10 sessions earlier, else 0",
    "lower_highs": "1 if the last 10 sessions' high is below the 10 before them, or the last 5 sessions' high is 3%+ "
                   "under the peak of the 10 before them, else 0",
    "rsi14": "Wilder's 14-day RSI at the previous close",
    "overbought": "1 if RSI14 > 70 or the previous close is 15%+ above its 20-day average, else 0",
    "days_since_jump": "sessions since the last jump day (close +5% on 2x volume) within 10, else none",
}
MOM = {"up": 0.03, "dip": 0.01, "stop1": 0.01, "vol_pace": 2.0, "entry_from": "09:30", "entry_to": "14:30", "exit_at": "15:10", "target": 0.02,
       "trail": 0.015, "slip": 0.001, "size": 100000.0, "turn_min_cr": 2.0, "min_price": 20.0, "slots": 3}
STATES = ("momentum", "above both, lower highs", "below DMA50, above DMA200", "below both", "other")
STORE_MOVE = 0.025               # after its first reading, a stock is stored once it has moved this much either way
GRID = {"dk": (-0.5, 0.0, 0.5), "entry": ("zone", "turn"), "target": (None, 0.02, 0.03), "stop": (0.08, None),
        "skip_news": (True, False), "skip_overbought": (True, False)}
MATERIAL = re.compile(r"result|outcome of board|resign|cessation|default|fraud|raid|search|seizure|sebi|rating|"
                      r"insolven|nclt|pledge|invocation|cancel|terminat|loss|fire|accident|penalt|tax demand|"
                      r"show cause|litigation|auditor|forensic|suspen|warning", re.I)

DDL = [
    "CREATE TABLE IF NOT EXISTS intraday_wide (sym TEXT NOT NULL, d TEXT NOT NULL, hhmm TEXT NOT NULL, ltp REAL, "
    "prev_close REAL, volume REAL, value REAL, isin TEXT, PRIMARY KEY (sym, d, hhmm))",
    "CREATE INDEX IF NOT EXISTS ix_intraday_wide_d ON intraday_wide(d, hhmm)",
    "CREATE TABLE IF NOT EXISTS intraday_rules (version INTEGER PRIMARY KEY, params TEXT NOT NULL, after_day TEXT, "
    "created_at TEXT, reason TEXT, review TEXT)",
    "CREATE TABLE IF NOT EXISTS intraday_trades (d TEXT NOT NULL, version INTEGER, sym TEXT NOT NULL, sid TEXT, "
    "grp TEXT, label TEXT, entry_hhmm TEXT, entry REAL, qty INTEGER, exit_hhmm TEXT, exit REAL, exit_why TEXT, "
    "gross REAL, charges REAL, net REAL, mfe_pct REAL, mae_pct REAL, reason TEXT, factors TEXT, provisional INTEGER, "
    "updated_at TEXT, PRIMARY KEY (d, sym))",
    "CREATE TABLE IF NOT EXISTS intraday_days (d TEXT PRIMARY KEY, n INTEGER, version INTEGER, readings INTEGER, "
    "last_reading TEXT, counted INTEGER, trades INTEGER, net REAL, summary TEXT, report TEXT, data TEXT, created_at TEXT)",
    "CREATE TABLE IF NOT EXISTS intraday_market (d TEXT NOT NULL, hhmm TEXT NOT NULL, kind TEXT, median REAL, adv REAL, "
    "n INTEGER, PRIMARY KEY (d, hhmm))",
    "CREATE TABLE IF NOT EXISTS intraday_mom (d TEXT NOT NULL, sym TEXT NOT NULL, kind TEXT NOT NULL, sid TEXT, grp TEXT, "
    "label TEXT, state TEXT, entry_hhmm TEXT, entry REAL, qty INTEGER, close_px REAL, close_net REAL, target_net REAL, "
    "trail_net REAL, stop1_net REAL, next_open REAL, next_open_net REAL, mfe_pct REAL, mae_pct REAL, first3 INTEGER, "
    "overbought INTEGER, jump_quiet INTEGER, reason TEXT, factors TEXT, updated_at TEXT, PRIMARY KEY (d, sym, kind))",
]
MIGRATIONS = ["ALTER TABLE intraday_wide ADD COLUMN kind TEXT"]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    cols = [r[1] for r in conn.execute("PRAGMA table_info(intraday_mom)")]
    if cols and "kind" not in cols:                # the first shape (1 Dec 2026, one trial day): re-made by finalize
        conn.execute("DROP TABLE intraday_mom")
    for q in DDL:
        conn.execute(q)
    for q in MIGRATIONS:
        try:
            conn.execute(q)
        except sqlite3.OperationalError:          # already there
            pass
    if not conn.execute("SELECT 1 FROM intraday_rules").fetchone():
        conn.execute("INSERT INTO intraday_rules(version, params, after_day, created_at, reason) VALUES(1,?,?,?,?)",
                     (json.dumps(V1), "2000-01-01", now_ist().isoformat(timespec="seconds"),
                      "v1 from the daily-bar back-test (intraday_backtest.py)"))
    _READY.add(key)


# ── charges (Zerodha equity intraday, NSE — zerodha.com/charges read 2026-11-30) ──────────────────────────────

def charges(buy: float, sell: float, qty: int) -> dict:
    tb, ts = buy * qty, sell * qty
    brk = min(20.0, 0.0003 * tb) + min(20.0, 0.0003 * ts)
    stt = 0.00025 * ts
    exc = 0.0000307 * (tb + ts)
    sebi = 10 / 1e7 * (tb + ts)
    ipft = 0.01 / 1e7 * (tb + ts)
    stamp = 0.00003 * tb
    gst = 0.18 * (brk + exc + sebi + ipft)
    out = {"brokerage": brk, "stt": stt, "exchange": exc, "sebi": sebi + ipft, "stamp": stamp, "gst": gst}
    out = {k: round(v, 2) for k, v in out.items()}
    out["total"] = round(sum(out.values()), 2)
    return out


# ── readings ─────────────────────────────────────────────────────────────────────────────────────────────────

def capture_wide(conn: sqlite3.Connection, ts: str, traded: list[dict], kind: str = "tick") -> int:
    """One reading of NSE's stocksTraded list (EQ series). kind: 'grid' (the reader's 5-minute readings), 'fine' (its
    1-minute readings while a paper trade is open), 'tick' (live.fetch's 15-minute fallback). Stored: each stock's first
    reading of the day, then the basket and any stock that has moved 2.5%+ (or did earlier today); the market's median."""
    from .util import to_float
    ensure(conn)
    d, hh = ts[:10], ts[11:16]
    if kind == "tick" and conn.execute("SELECT 1 FROM intraday_market WHERE d=? AND kind='grid' LIMIT 1", (d,)).fetchone():
        return 0                                   # the reader is on today: its readings are the record
    have = {r[0] for r in conn.execute("SELECT DISTINCT sym FROM intraday_wide WHERE d=?", (d,))}
    moved = {r[0] for r in conn.execute("SELECT DISTINCT sym FROM intraday_wide WHERE d=? AND prev_close>0 "
                                        "AND abs(ltp/prev_close-1) >= ?", (d, STORE_MOVE))}
    basket = {r[0] for r in conn.execute("SELECT nse_symbol FROM stocks WHERE nse_symbol IS NOT NULL "
                                         "AND (in_portfolio=1 OR in_watchlist=1)")}
    rows, seen, moves, adv = [], set(), [], 0
    for x in traded:
        sym = x.get("symbol")
        if x.get("series") != "EQ" or not sym or sym in seen:
            continue
        ltp, pc = to_float(x.get("lastPrice")), to_float(x.get("previousClose"))
        if not ltp:
            continue
        seen.add(sym)
        mv = ltp / pc - 1 if pc else 0.0
        if pc and (to_float(x.get("totalTradedValuecsv")) or 0) > 0:
            moves.append(mv)
            adv += mv > 0
        if sym not in have or sym in moved or sym in basket or abs(mv) >= STORE_MOVE:
            rows.append((sym, d, hh, ltp, pc, to_float(x.get("totalTradedVolumecsv")),
                         to_float(x.get("totalTradedValuecsv")), x.get("isin") or None, kind))
    conn.executemany("INSERT OR REPLACE INTO intraday_wide(sym, d, hhmm, ltp, prev_close, volume, value, isin, kind) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", rows)
    if len(moves) >= 50:
        conn.execute("INSERT OR REPLACE INTO intraday_market VALUES(?,?,?,?,?,?)",
                     (d, hh, kind, statistics.median(moves), adv / len(moves), len(moves)))
    conn.execute("DELETE FROM intraday_wide WHERE d < ?", ((date.fromisoformat(d) - timedelta(days=75)).isoformat(),))
    return len(rows)


def _hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


@dataclass
class Day:
    d: str
    times: list[str]
    readings: dict[str, dict[str, tuple]]          # hhmm -> sym -> (ltp, prev_close, volume)
    feat: dict[str, dict]
    market: dict[str, float]
    news: dict[str, list[tuple[str, str]]]          # sym -> [(fetched_at, subject)]
    results: dict[str, list[str]]                   # sym -> [fetched_at]
    source: str = "wide"
    first: dict[str, float] = field(default_factory=dict)
    kinds: dict[str, str] = field(default_factory=dict)        # hhmm -> grid / fine / tick

    def entry_ok(self, hh: str) -> bool:
        """Entries are decided on the 5-minute grid (or the 15-minute fallback on a day without it)."""
        k = self.kinds.get(hh, "grid")
        return k == "grid" or (k == "tick" and not self.has_grid)

    @property
    def has_grid(self) -> bool:
        return "grid" in self.kinds.values()


def _bhav_files(before: str, n: int = 22) -> list[Path]:
    files = sorted(p for p in BHAV_DIR.glob("*/*.csv.gz") if p.name[:8] < before.replace("-", ""))
    return files[-n:]


def _bhav_rows(p: Path):
    rd = csv.reader(io.StringIO(gzip.decompress(p.read_bytes()).decode(errors="replace")))
    head = next(rd)
    ix = {k: head.index(k) for k in ("symbol", "series", "isin", "name", "open", "high", "low", "close", "prev_close",
                                      "volume", "turnover")}
    for r in rd:
        if r[ix["series"]] == "EQ":
            yield r, ix


def features(conn: sqlite3.Connection, d: str) -> dict[str, dict]:
    """sym -> what is known before the day opens: ATR14%, 20-day median value and volume, last close, 5-day return,
    distance from the 20-, 50- and 200-day averages, the 50-day's slope, lower highs, ISIN, and basket membership (sid,
    held / exited / watchlist). Prices before a split or bonus are scaled by the exchange's own adjusted previous close."""
    cache = OUT_DIR / "feat" / f"{d}.v4.json"
    if cache.exists():
        return json.loads(cache.read_text())
    hist: dict[str, list[list]] = {}
    meta: dict[str, tuple] = {}
    num = ("open", "high", "low", "close", "prev_close", "volume", "turnover")
    for p in _bhav_files(d, 215):
        for r, ix in _bhav_rows(p):
            try:
                hist.setdefault(r[ix["symbol"]], []).append([float(r[ix[k]] or 0) for k in num])
                meta[r[ix["symbol"]]] = (r[ix["isin"]], r[ix["name"]])
            except ValueError:
                continue
    basket = {}
    for s in conn.execute("SELECT sid, nse_symbol, in_portfolio, in_watchlist, exited_on, is_sme FROM stocks "
                          "WHERE nse_symbol IS NOT NULL AND (in_portfolio=1 OR in_watchlist=1)"):
        label = "held" if s["in_portfolio"] else ("exited" if s["exited_on"] else "watchlist")
        basket[s["nse_symbol"]] = {"sid": s["sid"], "label": label}
    out = {}
    for sym, rows in hist.items():
        if len(rows) < 15:
            continue
        # back-adjust: on an ex-date the exchange's previous close differs from the last close by the split factor
        fac = 1.0
        adj = [None] * len(rows)
        for i in range(len(rows) - 1, -1, -1):
            o, h, l, c, pc, v, t = rows[i]
            adj[i] = (o * fac, h * fac, l * fac, c * fac)
            if i and rows[i - 1][3] > 0 and pc > 0 and abs(pc / rows[i - 1][3] - 1) > 0.005:
                fac *= pc / rows[i - 1][3]
        closes = [x[3] for x in adj]
        highs = [x[1] for x in adj]
        last = rows[-1]
        trs = [max(r[1] - r[2], abs(r[1] - r[4]), abs(r[2] - r[4])) / r[3] for r in rows[-14:] if r[3] > 0 and r[4] > 0]
        cl = closes[-1]
        d50 = statistics.mean(closes[-50:]) if len(closes) >= 50 else None
        d50_10 = statistics.mean(closes[-60:-10]) if len(closes) >= 60 else None
        # a listing younger than 200 sessions: its own average since listing, once it has 120
        d200 = statistics.mean(closes[-200:]) if len(closes) >= 120 else None
        # lower highs: the last 10 sessions under the 10 before, or a fresh turn — the last 5 sessions' high 3%+ under
        # the peak of the 10 before them (Amanta, 1 Dec 2026: 246 → 224)
        lh = (max(highs[-10:]) < max(highs[-20:-10]) or max(highs[-5:]) < 0.97 * max(highs[-15:-5])) \
            if len(highs) >= 20 else None
        rsi = _rsi(closes)
        vols = [r[5] for r in rows]
        jumps = []                                    # sessions back (1 = yesterday) of jump days in the last 10
        quiet = []
        for back in range(1, min(11, len(rows))):
            i = len(rows) - back
            if i < 1 or closes[i - 1] <= 0:
                break
            mv = closes[i] / closes[i - 1] - 1
            vm = statistics.median(vols[max(0, i - 50):i]) if i >= 10 else None
            if vm and mv >= 0.05 and vols[i] >= 2 * vm:
                jumps.append(back)
            quiet.append(bool(vm) and abs(mv) < 0.02 and vols[i] < 1.2 * vm)
        last_jump = jumps[0] if jumps else None
        # jump → 1–3 quiet sessions → today: the jump 2–4 sessions back and every session since it quiet
        jq = bool(last_jump and 2 <= last_jump <= 4 and all(quiet[:last_jump - 1]))
        f = {"close": last[3], "atr": statistics.mean(trs) if trs else None,
             "turn_cr": statistics.median(r[6] for r in rows[-20:]) / 1e7,
             "vol_med": statistics.median(r[5] for r in rows[-20:]),
             "ret5": cl / closes[-6] - 1 if len(closes) >= 6 and closes[-6] else None,
             "dma20": cl / statistics.mean(closes[-20:]) - 1 if len(closes) >= 20 else None,
             "vs50": None if not d50 else cl / d50 - 1, "vs200": None if not d200 else cl / d200 - 1,
             "dma200_short": len(closes) < 200,
             "rsi14": rsi, "days_since_jump": last_jump, "recent_jump": bool(last_jump and last_jump <= 5),
             "jump_quiet": jq,
             "d50_up": None if not (d50 and d50_10) else d50 > d50_10, "lower_highs": lh,
             "isin": meta[sym][0], "name": meta[sym][1]}
        f["state"] = trend_state(f)
        f["overbought"] = bool((rsi is not None and rsi > 70) or (f["dma20"] is not None and f["dma20"] > 0.15))
        if sym in basket:
            f.update(grp="basket", **basket[sym])
        else:
            f["grp"] = "wide"
        out[sym] = f
    for sym, b in basket.items():                 # basket stocks without 15 sessions of EQ bars: known, not eligible
        out.setdefault(sym, {"grp": "basket", "close": None, "atr": None, "turn_cr": 0, "state": "other", **b})
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return out


def _rsi(closes: list[float], n: int = 14) -> float | None:
    """Wilder's RSI on the closes up to the previous session (None with fewer than 30)."""
    if len(closes) < 30:
        return None
    up = dn = 0.0
    a = 1 / n
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        up = (1 - a) * up + a * max(ch, 0)
        dn = (1 - a) * dn + a * max(-ch, 0)
    return 100.0 if dn == 0 else round(100 - 100 / (1 + up / dn), 1)


def trend_state(f: dict) -> str:
    """The user's reading of a chart (1 Dec 2026): in momentum, above both averages but making lower highs, a bounce
    under the 50-day (above or below the 200-day)."""
    a50, a200 = f.get("vs50"), f.get("vs200")
    if a50 is None or a200 is None:
        return "other"
    if a50 > 0 and a200 > 0:
        return "above both, lower highs" if f.get("lower_highs") else ("momentum" if f.get("d50_up") else "other")
    if a50 < 0:
        return "below DMA50, above DMA200" if a200 > 0 else "below both"
    return "other"


def _prev_session(d: str) -> str:
    files = _bhav_files(d, 1)
    if files:
        s = files[-1].name[:8]
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return (date.fromisoformat(d) - timedelta(days=1)).isoformat()


def ex_date_adjust(conn: sqlite3.Connection, d: str, readings: dict[str, dict[str, tuple]]) -> None:
    """On the ex-date of a split / bonus NSE's previous close is the old share's (CHOICEIN 18 Dec 2026, 1:1 bonus:
    ₹773 → ₹384 read as a 50% fall and bought; SPAL 10 Dec): scaled in place by the corporate action's factor."""
    try:
        fac = {r[0]: r[1] for r in conn.execute("SELECT code, factor FROM corp_actions WHERE exch='NSE' AND ex_date=? "
                                                "AND factor > 0 AND factor <> 1", (d,))}
    except sqlite3.OperationalError:              # no corp_actions table (a test database)
        return
    for rd in readings.values():
        for s in fac.keys() & rd.keys():
            q = rd[s]
            rd[s] = (q[0], q[1] * fac[s] if q[1] else q[1], q[2])


def load_day(conn: sqlite3.Connection, d: str) -> Day:
    ensure(conn)
    feat = features(conn, d)
    readings: dict[str, dict[str, tuple]] = {}
    kinds: dict[str, str] = {}
    src = "wide"
    for r in conn.execute("SELECT sym, hhmm, ltp, prev_close, volume, kind FROM intraday_wide WHERE d=?", (d,)):
        readings.setdefault(r[1], {})[r[0]] = (r[2], r[3], r[4])
        kinds[r[1]] = r[5] or "tick"
    if not readings:                                  # before capture_wide existed (30 Nov): the basket's own bars
        src = "basket_bars"
        sid2sym = {v["sid"]: k for k, v in feat.items() if v.get("sid")}
        for r in conn.execute("SELECT sid, hhmm, ltp, prev_close, volume FROM live_bars WHERE d=? AND source LIKE 'nse%'", (d,)):
            if r[0] in sid2sym:
                readings.setdefault(r[1], {})[sid2sym[r[0]]] = (r[2], r[3], r[4])
    ex_date_adjust(conn, d, readings)
    times = sorted(readings)
    if "grid" in kinds.values():                      # the reader's day: its readings only (the tick's are a fallback)
        times = [hh for hh in times if kinds.get(hh) != "tick"]
    market = {r[0]: r[1] for r in conn.execute("SELECT hhmm, median FROM intraday_market WHERE d=?", (d,))}
    for hh in times:                                  # days before intraday_market: from the stored readings
        if hh not in market:
            mv = [q[0] / q[1] - 1 for s, q in readings[hh].items() if q[1] and (feat.get(s) or {}).get("turn_cr", 0) >= 1]
            market[hh] = statistics.median(mv) if len(mv) >= 20 else None
    first = {}
    for hh in times:
        for s, q in readings[hh].items():
            if s not in first and q[1]:
                first[s] = q[0] / q[1] - 1
    isin2sym = {v["isin"]: k for k, v in feat.items() if v.get("isin")}
    since = _prev_session(d) + "T00:00"
    news: dict[str, list] = {}
    results: dict[str, list] = {}
    for r in conn.execute("SELECT feed, isin, subject, description, fetched_at, ts FROM feed_items WHERE isin IS NOT NULL "
                          "AND feed IN ('announcements','results') AND ts >= ? AND ts < ?", (since, d + "T23:59")):
        sym = isin2sym.get(r[1])
        if not sym:
            continue
        text = f"{r[2] or ''} {r[3] or ''}"
        if r[0] == "results" or re.search(r"financial result|outcome of board meeting", text, re.I):
            results.setdefault(sym, []).append(r[4] or r[5])
        elif r[5] >= d and MATERIAL.search(text):         # news: today's material announcements only
            news.setdefault(sym, []).append((r[4] or r[5], (r[2] or r[3] or "")[:80]))
    # the basket's own results record (XBRL filed yesterday or today)
    for r in conn.execute("SELECT s.nse_symbol, q.filed_at FROM financials_q q JOIN stocks s USING(sid) "
                          "WHERE q.filed_at >= ? AND q.filed_at < ?", (since, d + "T23:59")):
        if r[0]:
            results.setdefault(r[0], []).append(str(r[1]))
    return Day(d, times, readings, feat, market, news, results, src, first, {hh: kinds.get(hh, "tick") for hh in times})


# ── the simulation (one variant over one day) ────────────────────────────────────────────────────────────────

def _known(stamps: list, at: str) -> list:
    return [s for s in stamps if (s[0] if isinstance(s, tuple) else s) <= at]


def _filter_ok(fl: dict, fac: dict) -> bool:
    v = fac.get(fl["factor"])
    if v is None:
        return True
    x = float(fl["value"])
    return {"<": v < x, "<=": v <= x, ">": v > x, ">=": v >= x}[fl["op"]]


def simulate(day: Day, p: dict, upto: str | None = None, fine: bool = True) -> dict:
    """Trades and candidates of one variant over one day's readings (up to `upto`), in time order. Entries only on
    grid readings; exits on every reading when `fine` (the trade as played), on grid readings only when not (so that
    variants compare on the same readings — the 1-minute ones exist only while the current rule holds a trade)."""
    trades: list[dict] = []
    open_: list[dict] = []
    cands: dict[str, dict] = {}
    low: dict[str, float] = {}
    zoned: set[str] = set()
    done: set[str] = set()
    t_from, t_to, t_exit = _hm(p["entry_from"]), _hm(p["entry_to"]), _hm(p["exit_at"])
    # only stocks that ever fall past the floor matter for entries
    movers = set()
    for hh in day.times:
        for s, q in day.readings[hh].items():
            if q[1] and q[0] <= q[1] * (1 - p["floor"]):
                movers.add(s)
    last_hh = None
    for hh in day.times:
        if upto and hh > upto:
            break
        grid = day.entry_ok(hh)
        if not grid and not fine:
            continue
        last_hh = hh
        rd = day.readings[hh]
        m = _hm(hh)
        at = f"{day.d}T{hh}:59"
        for t in list(open_):                                 # exits first
            q = rd.get(t["sym"])
            if not q:
                continue
            ltp = q[0]
            t["mfe"] = max(t["mfe"], ltp / t["entry"] - 1)
            t["mae"] = min(t["mae"], ltp / t["entry"] - 1)
            why = px = None
            if p.get("stop") and ltp <= t["entry"] * (1 - p["stop"]):
                why, px = "stop", ltp * (1 - p["slip"])
            elif p.get("target") and ltp >= t["entry"] * (1 + p["target"]):
                why, px = "target", t["entry"] * (1 + p["target"])
            elif m >= t_exit:
                why, px = "time", ltp * (1 - p["slip"])
            if why:
                t.update(exit_hhmm=hh, exit=px, exit_why=why)
                open_.remove(t)
        slots = p["max_trades"] - len(trades)
        if not grid or not (t_from <= m <= t_to) or slots <= 0:
            continue
        found = []
        for s in movers:
            q = rd.get(s)
            f = day.feat.get(s)
            if not q or not f or s in done or not q[1]:
                continue
            ltp, pc = q[0], q[1]
            low[s] = min(low.get(s, ltp), ltp)
            k = p["k_basket"] if f["grp"] == "basket" else p["k_wide"]
            if not f.get("atr"):
                continue
            depth_need = max(k * f["atr"], p["floor"])
            line = pc * (1 - depth_need)
            in_zone = ltp <= line
            if p["entry"] == "zone":
                hit = in_zone
            else:                                             # the turn: was in the zone, now 0.5%+ off the low,
                hit = s in zoned and ltp >= low[s] * (1 + p["bounce"]) and ltp <= pc * (1 - depth_need / 2)
            if in_zone:
                zoned.add(s)
            if not (in_zone or hit):
                continue
            fac = {"depth_pct": round((1 - ltp / pc) * 100, 2), "depth_atr": round((1 - ltp / pc) / f["atr"], 2),
                   "atr_pct": round(f["atr"] * 100, 2),
                   "market_pct": None if day.market.get(hh) is None else round(day.market[hh] * 100, 2),
                   "vol_pace": round(q[2] / max(f.get("vol_med") or 0, 1) / max((m - 555) / 375, 0.05), 2) if q[2] else None,
                   "gap_pct": None if s not in day.first else round(day.first[s] * 100, 2),
                   "ret5_pct": None if f.get("ret5") is None else round(f["ret5"] * 100, 2),
                   "dma20_pct": None if f.get("dma20") is None else round(f["dma20"] * 100, 2),
                   "minute": m - 555, "turn_cr": round(f.get("turn_cr") or 0, 2), "line": round(line, 2),
                   **_trend_factors(f),
                   "low_so_far": round(low[s], 2), "prev_close": pc}
            c = cands.setdefault(s, {"sym": s, "hhmm": hh, "grp": f["grp"], "label": f.get("label", "wide"),
                                     "sid": f.get("sid"), "factors": fac, "status": None})
            skip = None
            if (f.get("turn_cr") or 0) < p["turn_min_cr"]:
                skip = f"thin: ₹{f.get('turn_cr') or 0:.1f} cr a day"
            elif (f.get("close") or 0) < p["min_price"]:
                skip = "price under ₹20"
            elif p["skip_results"] and _known(day.results.get(s, []), at):
                skip = "results since the previous session"
            elif p["skip_news"] and _known(day.news.get(s, []), at):
                skip = "news today: " + _known(day.news[s], at)[0][1]
            elif p.get("skip_overbought") and f.get("overbought"):
                skip = (f"overbought the day before (RSI {f.get('rsi14') or 0:.0f}, "
                        f"{(f.get('dma20') or 0) * 100:+.0f}% vs its 20-day average)")
            else:
                for fl in p.get("filters") or []:
                    if not _filter_ok(fl, fac):
                        skip = f"filter {fl['factor']} {fl['op']} {fl['value']}"
                        break
            if skip:
                if c["status"] is None:
                    c["status"] = skip
                if p["entry"] == "zone" or skip.startswith(("thin", "price", "results", "overbought")):
                    done.add(s)
                continue
            if hit:
                found.append((0 if f["grp"] == "basket" else 1, -fac["depth_atr"], s, ltp, fac, f))
        wide_cap = p["wide_max_before_13"] if m < _hm("13:00") else p["max_trades"]
        for g, _, s, ltp, fac, f in sorted(found):
            if len(trades) >= p["max_trades"]:
                cands[s]["status"] = cands[s]["status"] or "3 trades already today"
                continue
            if g == 1 and sum(t["grp"] == "wide" for t in trades) >= wide_cap:
                cands[s]["status"] = cands[s]["status"] or "wider list capped at 2 before 13:00"
                continue
            entry = ltp * (1 + p["slip"])
            qty = int(p["size"] // entry)
            if qty < 1:
                continue
            t = {"sym": s, "sid": f.get("sid"), "grp": f["grp"], "label": f.get("label", "wide"), "name": f.get("name"),
                 "entry_hhmm": hh, "entry": entry, "qty": qty, "factors": fac, "mfe": 0.0, "mae": 0.0,
                 "exit_hhmm": None, "exit": None, "exit_why": None}
            trades.append(t)
            open_.append(t)
            done.add(s)
            cands[s]["status"] = "taken"
    usable = [hh for hh in day.times if fine or day.entry_ok(hh)]
    final = upto is None or (last_hh is not None and bool(usable) and last_hh == usable[-1])
    for t in open_:                                            # still open at the last reading
        q = None
        for hh in reversed(usable):
            if (upto and hh > upto) or hh < t["entry_hhmm"]:
                continue
            q = day.readings[hh].get(t["sym"])
            if q:
                t["last_hhmm"] = hh
                break
        px = (q[0] if q else t["entry"]) * (1 - p["slip"])
        t.update(exit=px, exit_hhmm=t.get("last_hhmm"), exit_why="last reading" if final else "open",
                 provisional=True)
    for t in trades:
        ch = charges(t["entry"], t["exit"], t["qty"])
        t["gross"] = round((t["exit"] - t["entry"]) * t["qty"], 2)
        t["charges"] = ch
        t["net"] = round(t["gross"] - ch["total"], 2)
        t["reason"] = reason(t, day, p)
    return {"trades": trades, "cands": list(cands.values()), "last": last_hh}


def _trend_factors(f: dict) -> dict:
    return {"rsi14": f.get("rsi14"), "overbought": None if f.get("overbought") is None else int(f["overbought"]),
            "days_since_jump": f.get("days_since_jump"),
            "vs_dma50_pct": None if f.get("vs50") is None else round(f["vs50"] * 100, 1),
            "vs_dma200_pct": None if f.get("vs200") is None else round(f["vs200"] * 100, 1),
            "dma50_up": None if f.get("d50_up") is None else int(f["d50_up"]),
            "lower_highs": None if f.get("lower_highs") is None else int(f["lower_highs"]),
            "state": f.get("state", "other")}


def reason(t: dict, day: Day, p: dict) -> str:
    f = t["factors"]
    k = p["k_basket"] if t["grp"] == "basket" else p["k_wide"]
    bits = [f"fell {f['depth_pct']:.1f}% by {t['entry_hhmm']} — {f['depth_atr']:.1f}× its usual daily range "
            f"(ATR {f['atr_pct']:.1f}%), under the zone line ₹{f['line']:,.2f} (prev close ₹{f['prev_close']:,.2f} − "
            f"max({k}×ATR, {p['floor'] * 100:.0f}%))"]
    if p["entry"] == "turn":
        bits.append(f"bought on the turn: {(t['entry'] / f['low_so_far'] - 1) * 100:.1f}% off the low ₹{f['low_so_far']:,.2f}")
    bits.append("no results since the previous session" + (", no material announcement known" if p["skip_news"] else "")
                + (f", not overbought (RSI {f['rsi14']:.0f})" if p.get("skip_overbought") and f.get("rsi14") is not None else ""))
    bits.append(f"₹{f['turn_cr']:.1f} cr a day traded")
    if f.get("market_pct") is not None:
        mk = f["market_pct"]
        bits.append(f"market {mk:+.1f}%" + (" (a down market: such dips bounced more often in the back-test)" if mk <= -0.3 else ""))
    if f.get("vol_pace"):
        bits.append(f"volume {f['vol_pace']:.1f}× its usual pace")
    bits.append({"held": "a stock you hold", "exited": "a stock you exited", "watchlist": "on your watchlist"}
                .get(t["label"], "from the wider NSE list"))
    return "; ".join(bits)


# ── the momentum shadow book ─────────────────────────────────────────────────────────────────────────────────

def charges_delivery(buy: float, sell: float, qty: int) -> dict:
    """Zerodha equity delivery on NSE: no brokerage, STT 0.1% both sides, stamp 0.015% on the buy, DP ₹15.34 a sale."""
    tb, ts = buy * qty, sell * qty
    exc = 0.0000307 * (tb + ts)
    sebi = 10.01 / 1e7 * (tb + ts)
    out = {"stt": 0.001 * (tb + ts), "exchange": exc, "sebi": sebi, "stamp": 0.00015 * tb, "gst": 0.18 * (exc + sebi),
           "dp": 15.34}
    out = {k: round(v, 2) for k, v in out.items()}
    out["total"] = round(sum(out.values()), 2)
    return out


KINDS = {"jump": "jumps (up 3%+ on 2x volume pace)",
         "dip": "dips (−1%+) in momentum stocks that jumped in the last 5 sessions"}


def simulate_mom(day: Day, q: dict | None = None, upto: str | None = None) -> list[dict]:
    """The shadow calls, two kinds, on grid readings only (so the dip book's 1-minute readings never favour them):
      jump — up 3%+ at a reading 09:30–14:30 on 2x+ the usual volume pace (flagged: after 1–3 quiet days; overbought)
      dip  — a momentum stock with a jump day in the last 5 sessions, trading 1%+ under the previous close
    Each: liquid, no results; scored sold at 15:10, +2% target, 1.5% trail, 1% stop, and the next day's first reading."""
    q = q or MOM
    t_from, t_to, t_exit = _hm(q["entry_from"]), _hm(q["entry_to"]), _hm(q["exit_at"])
    calls: list[dict] = []
    seen: set[tuple] = set()
    grid = [hh for hh in day.times if day.entry_ok(hh) and not (upto and hh > upto)]
    dip_ok = {s for s, f in day.feat.items() if f.get("state") == "momentum" and f.get("recent_jump")}
    for hh in grid:
        m, rd = _hm(hh), day.readings[hh]
        for c in calls:
            r = rd.get(c["sym"])
            if not r or c["close_px"] is not None or hh <= c["entry_hhmm"]:
                continue
            ltp = r[0]
            c["hi"] = max(c["hi"], ltp)
            c["mfe"], c["mae"] = max(c["mfe"], ltp / c["entry"] - 1), min(c["mae"], ltp / c["entry"] - 1)
            if c["target_px"] is None and ltp >= c["entry"] * (1 + q["target"]):
                c["target_px"] = c["entry"] * (1 + q["target"])
            if c["trail_px"] is None and ltp <= c["hi"] * (1 - q["trail"]):
                c["trail_px"] = ltp * (1 - q["slip"])
            if c["stop1_px"] is None and ltp <= c["entry"] * (1 - q["stop1"]):
                c["stop1_px"] = ltp * (1 - q["slip"])
            if m >= t_exit:
                c["close_px"], c["close_hhmm"] = ltp * (1 - q["slip"]), hh
        if not (t_from <= m <= t_to):
            continue
        found = []
        for s, r in rd.items():
            f = day.feat.get(s)
            if not f or not r[1]:
                continue
            mv = r[0] / r[1] - 1
            kind = "jump" if mv >= q["up"] else ("dip" if s in dip_ok and mv <= -q["dip"] else None)
            if not kind or (s, kind) in seen:
                continue
            pace = r[2] / max(f.get("vol_med") or 0, 1) / max((m - 555) / 375, 0.05) if r[2] else 0
            if kind == "jump" and pace < q["vol_pace"]:
                continue
            seen.add((s, kind))
            if (f.get("turn_cr") or 0) < q["turn_min_cr"] or (f.get("close") or 0) < q["min_price"] \
                    or _known(day.results.get(s, []), f"{day.d}T{hh}:59"):
                continue
            found.append((0 if f["grp"] == "basket" else 1, kind, s, r, f, pace))
        for g, kind, s, r, f, pace in sorted(found):
            entry = r[0] * (1 + q["slip"])
            fac = {"move_pct": round((r[0] / r[1] - 1) * 100, 2), "vol_pace": round(pace, 1), "minute": m - 555,
                   "market_pct": None if day.market.get(hh) is None else round(day.market[hh] * 100, 2),
                   "turn_cr": round(f.get("turn_cr") or 0, 1), "jump_quiet": int(bool(f.get("jump_quiet"))),
                   **_trend_factors(f)}
            calls.append({"sym": s, "kind": kind, "sid": f.get("sid"), "grp": f["grp"], "label": f.get("label", "wide"),
                          "state": f.get("state", "other"), "entry_hhmm": hh, "entry": entry,
                          "qty": int(q["size"] // entry), "hi": r[0], "mfe": 0.0, "mae": 0.0, "target_px": None,
                          "trail_px": None, "stop1_px": None, "close_px": None, "close_hhmm": None, "factors": fac})
    last = grid[-1] if grid else None
    for c in calls:
        if c["close_px"] is None:                                  # no reading after 15:10: the last one, provisional
            r = day.readings[last].get(c["sym"]) if last else None
            c["close_px"], c["close_hhmm"], c["provisional"] = (r[0] if r else c["entry"]) * (1 - q["slip"]), last, True
        for k in ("target_px", "trail_px", "stop1_px"):
            c[k] = c[k] if c[k] is not None else c["close_px"]
        for k, px in (("close_net", c["close_px"]), ("target_net", c["target_px"]), ("trail_net", c["trail_px"]),
                      ("stop1_net", c["stop1_px"])):
            c[k] = round((px - c["entry"]) * c["qty"] - charges(c["entry"], px, c["qty"])["total"], 2)
        st = c["factors"]
        what = (f"up {st['move_pct']:.1f}% by {c['entry_hhmm']} on {st['vol_pace']:.1f}× its usual volume pace"
                if c["kind"] == "jump" else
                f"down {-st['move_pct']:.1f}% by {c['entry_hhmm']}, {st['days_since_jump']} session(s) after a jump day")
        c["reason"] = (f"{what}; {c['state']} (vs DMA50 {st['vs_dma50_pct'] if st['vs_dma50_pct'] is not None else '—'}%, "
                       f"vs DMA200 {st['vs_dma200_pct'] if st['vs_dma200_pct'] is not None else '—'}%, "
                       f"50-day {'rising' if st['dma50_up'] else 'flat/falling'}"
                       f"{', lower highs' if st['lower_highs'] else ''})"
                       f"{'; after 1–3 quiet sessions' if st['jump_quiet'] and c['kind'] == 'jump' else ''}"
                       f"{'; overbought (RSI ' + format(st['rsi14'] or 0, '.0f') + ')' if st['overbought'] else ''}")
    k = 0
    for c in calls:
        c["first3"] = int(c["kind"] == "jump" and c["state"] == "momentum" and k < q["slots"])
        k += c["kind"] == "jump" and c["state"] == "momentum"
    return calls


def _persist_mom(conn: sqlite3.Connection, d: str, calls: list[dict]) -> None:
    now = now_ist().isoformat(timespec="seconds")
    conn.execute("DELETE FROM intraday_mom WHERE d=?", (d,))
    for c in calls:
        conn.execute("INSERT INTO intraday_mom(d, sym, kind, sid, grp, label, state, entry_hhmm, entry, qty, close_px, "
                     "close_net, target_net, trail_net, stop1_net, next_open, next_open_net, mfe_pct, mae_pct, first3, "
                     "overbought, jump_quiet, reason, factors, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (d, c["sym"], c["kind"], c["sid"], c["grp"], c["label"], c["state"], c["entry_hhmm"],
                      round(c["entry"], 2), c["qty"], round(c["close_px"], 2), c["close_net"], c["target_net"],
                      c["trail_net"], c["stop1_net"], None, None, round(c["mfe"] * 100, 2), round(c["mae"] * 100, 2),
                      c["first3"], c["factors"].get("overbought") or 0, c["factors"].get("jump_quiet") or 0,
                      c["reason"], json.dumps(c["factors"]), now))


def _fill_next_open(conn: sqlite3.Connection, day: Day) -> int:
    """The previous sessions' shadow calls, sold at this day's first reading (delivery charges)."""
    n = 0
    first_px = {}
    for hh in day.times:
        for s, r in day.readings[hh].items():
            first_px.setdefault(s, r[0])
    for r in conn.execute("SELECT d, sym, kind, entry, qty FROM intraday_mom WHERE next_open IS NULL AND d < ?",
                          (day.d,)).fetchall():
        px = first_px.get(r[1])
        if px is None:
            continue
        sell = px * (1 - MOM["slip"])
        net = round((sell - r[3]) * r[4] - charges_delivery(r[3], sell, r[4])["total"], 2)
        conn.execute("UPDATE intraday_mom SET next_open=?, next_open_net=? WHERE d=? AND sym=? AND kind=?",
                     (round(sell, 2), net, r[0], r[1], r[2]))
        n += 1
    return n


def _mom_table(conn, where: str, args: tuple, by: str, order: tuple | None = None) -> list[str]:
    rows = conn.execute(
        f"SELECT {by}, COUNT(*), AVG(close_net), AVG(target_net), AVG(trail_net), AVG(stop1_net), AVG(next_open_net), "
        f"COUNT(next_open_net), SUM(close_net>0) FROM intraday_mom WHERE {where} GROUP BY {by}", args).fetchall()
    if not rows:
        return ["None yet."]
    rows = sorted(rows, key=lambda r: (order.index(r[0]) if order and r[0] in order else 99, str(r[0])))
    out = ["| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        out.append(f"| {r[0]} | {r[1]} | {round(100 * (r[8] or 0) / r[1])}% | {_money(r[2] or 0)} | {_money(r[3] or 0)} | "
                   f"{_money(r[4] or 0)} | {_money(r[5] or 0)} | {_money(r[6]) if r[7] else '—'} ({r[7]}) |")
    return out


def mom_rows(conn: sqlite3.Connection, upto: str | None = None) -> list[str]:
    """Every stored day (to `upto`): average net a call (₹1 lakh, charges in) under each exit, by group."""
    w, a = ("d<=?", (upto,)) if upto else ("1=1", ())
    if not conn.execute(f"SELECT 1 FROM intraday_mom WHERE {w} LIMIT 1", a).fetchone():
        return ["No shadow call yet."]
    out = ["**Jumps by trend state**", ""] + _mom_table(conn, f"kind='jump' AND {w}", a, "state", STATES)
    out += ["", "**Jumps: after 1–3 quiet sessions (your idea) vs not, and overbought vs not**", ""]
    out += _mom_table(conn, f"kind='jump' AND {w}", a,
                      "CASE WHEN jump_quiet=1 THEN 'after quiet sessions' ELSE 'no quiet run-up' END")
    out += [""] + _mom_table(conn, f"kind='jump' AND {w}", a, "CASE WHEN overbought=1 THEN 'overbought' ELSE 'not overbought' END")
    out += ["", "**Dips (−1%+) in momentum stocks that jumped in the last 5 sessions (your idea)**", ""]
    out += _mom_table(conn, f"kind='dip' AND {w}", a, "CASE WHEN overbought=1 THEN 'overbought' ELSE 'not overbought' END")
    f3 = conn.execute(f"SELECT COUNT(*), COALESCE(SUM(close_net),0), COALESCE(SUM(target_net),0), COALESCE(SUM(trail_net),0), "
                      f"COALESCE(SUM(stop1_net),0) FROM intraday_mom WHERE first3=1 AND {w}", a).fetchone()
    out += ["", f"If momentum jumps had had 3 slots a day (the first three each day): {f3[0]} trades, {_money(f3[1])} sold "
            f"at 15:10, {_money(f3[2])} with the +2% target, {_money(f3[3])} with the trail, {_money(f3[4])} with a 1% stop."]
    return out


# ── rules, days, the live step ───────────────────────────────────────────────────────────────────────────────

def rule_for(conn: sqlite3.Connection, d: str) -> tuple[int, dict]:
    ensure(conn)
    r = conn.execute("SELECT version, params FROM intraday_rules WHERE after_day < ? ORDER BY version DESC LIMIT 1",
                     (d,)).fetchone()
    return r[0], {**V1, **json.loads(r[1])}


def counted_before(conn: sqlite3.Connection, d: str) -> int:
    ensure(conn)
    return conn.execute("SELECT COUNT(*) FROM intraday_days WHERE counted=1 AND d>=? AND d<?", (START, d)).fetchone()[0]


def _persist(conn: sqlite3.Connection, d: str, version: int, res: dict) -> None:
    now = now_ist().isoformat(timespec="seconds")
    conn.execute("DELETE FROM intraday_trades WHERE d=?", (d,))
    for t in res["trades"]:
        conn.execute("INSERT INTO intraday_trades VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (d, version, t["sym"], t["sid"], t["grp"], t["label"], t["entry_hhmm"], round(t["entry"], 2), t["qty"],
                      t["exit_hhmm"], round(t["exit"], 2) if t["exit"] else None, t["exit_why"], t["gross"],
                      t["charges"]["total"], t["net"], round(t["mfe"] * 100, 2), round(t["mae"] * 100, 2), t["reason"],
                      json.dumps(t["factors"]), 1 if t.get("provisional") else 0, now))


def _money(x: float) -> str:
    s = f"₹{abs(x):,.0f}"
    return ("+" if x > 0 else "−" if x < 0 else "") + s


def reader_alive(conn: sqlite3.Connection, now: datetime | None = None) -> bool:
    at = kv_get(conn, "intraday_reader_at")
    now = now or now_ist()
    return bool(at) and (now - datetime.fromisoformat(at)).total_seconds() < 240


def step(conn: sqlite3.Connection, now: datetime | None = None, today: bool | None = None) -> dict | None:
    """After each reading: today's paper trades so far (re-derived — the same readings give the same trades), the
    Today line, and the day's report once the close is in. Days left unfinished (the Mac asleep) are finished later.
    `today` None = the tick's call: today is left to the reader while it is running."""
    ensure(conn)
    now = now or now_ist()
    if today is None:
        today = not reader_alive(conn, now)
    out = {}
    for (d,) in conn.execute("SELECT DISTINCT d FROM intraday_wide WHERE d < ? AND d NOT IN (SELECT d FROM intraday_days)",
                             (now.date().isoformat(),)).fetchall():
        out.setdefault("finished", []).append(finalize(conn, d))
    if not today:
        return out or None
    d = now.date().isoformat()
    last = conn.execute("SELECT MAX(hhmm) FROM intraday_wide WHERE d=?", (d,)).fetchone()[0]
    if not last or conn.execute("SELECT 1 FROM intraday_days WHERE d=?", (d,)).fetchone():
        return out or None
    if now.hour * 60 + now.minute >= _hm("15:35"):
        out["finished"] = out.get("finished", []) + [finalize(conn, d)]
        return out
    if kv_get(conn, "intraday_step_at") == f"{d}T{last}":
        return out or None
    version, p = rule_for(conn, d)
    day = load_day(conn, d)
    res = simulate(day, p, upto=last)
    _persist(conn, d, version, res)
    kv_set(conn, "intraday_open", [t["sym"] for t in res["trades"] if t["exit_why"] == "open"])
    mom = simulate_mom(day, upto=last)
    n = counted_before(conn, d) + (1 if d >= START else 0)
    tag = f"day {n} of {DAYS}" if d >= START and n <= DAYS else ("trial day" if d < START else f"day {n}")
    if res["trades"]:
        parts = [f"{t['sym']} {(t['exit'] / t['entry'] - 1) * 100:+.1f}%" + ("" if t["exit_why"] in ("open",) else f" ({t['exit_why']})")
                 for t in res["trades"]]
        line = f"Intraday paper test, {tag} (rule v{version}): {len(res['trades'])} paper trade(s) today — {', '.join(parts)}."
    else:
        line = f"Intraday paper test, {tag} (rule v{version}): no stock in the buy zone yet (last reading {last})."
    jumps = [c for c in mom if c["kind"] == "jump"]
    mc = [c for c in jumps if c["state"] == "momentum"]
    if mom:
        line += (f" Shadow book: {len(mc)} momentum jump(s), {len(jumps) - len(mc)} other jumps, "
                 f"{len(mom) - len(jumps)} dip(s) in recent jumpers.")
    prev = kv_get(conn, "intraday_card") or {}
    kv_set(conn, "intraday_card", {"d": d, "line": line + " Today's report comes around 3:40 pm.",
                                   "report": prev.get("report"), "live": True})
    kv_set(conn, "intraday_step_at", f"{d}T{last}")
    return {**out, "trades": len(res["trades"]), "at": last}


def _report_rel(name: str) -> str:
    try:
        return str((OUT_DIR / name).relative_to(TRACKER_DIR.parent.parent))
    except ValueError:                                         # a test's own folder
        return str(OUT_DIR / name)


def finalize(conn: sqlite3.Connection, d: str, force: bool = False) -> dict:
    """The day's last word: trades, the shadow variants, the report, the Today line — then a checkpoint or the final."""
    ensure(conn)
    if not force and conn.execute("SELECT 1 FROM intraday_days WHERE d=?", (d,)).fetchone():
        return {"d": d, "skipped": "done"}
    version, p = rule_for(conn, d)
    day = load_day(conn, d)
    res = simulate(day, p)
    _persist(conn, d, version, res)
    last = day.times[-1] if day.times else None
    counted = d >= START and len(day.times) >= MIN_READINGS and last is not None and last >= p["exit_at"]
    n = counted_before(conn, d) + 1 if counted else None
    _fill_next_open(conn, day)
    mom = simulate_mom(day)
    _persist_mom(conn, d, mom)
    shadow = shadow_table(conn, [d], p)
    net = round(sum(t["net"] for t in res["trades"]), 2)
    md = day_report(conn, d, n, version, p, day, res, shadow, mom)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"day-{d}.md"
    path.write_text(md)
    tot = conn.execute("SELECT COUNT(*), COALESCE(SUM(t.net),0), COALESCE(SUM(t.net>0),0) FROM intraday_trades t "
                       "JOIN intraday_days y USING(d) WHERE y.counted=1 AND y.d<>?", (d,)).fetchone()
    tn, tnet, twin = tot[0] + (len(res["trades"]) if counted else 0), tot[1] + (net if counted else 0), \
        tot[2] + (sum(t["net"] > 0 for t in res["trades"]) if counted else 0)
    tag = f"Day {n} of {DAYS}" if counted and n <= DAYS else (f"Day {n}" if counted else
                                                              ("Trial day" if d < START else "Not counted"))
    today_txt = (f"{len(res['trades'])} paper trade(s), net {_money(net)}" if res["trades"] else "no trade")
    summary = f"{tag} (rule v{version}): {today_txt}" + (
        f"; {_money(tnet)} after {counted_before(conn, d) + 1} day(s) ({tn} trades, {twin} won)." if counted else
        ("." if d < START else f" — only {len(day.times)} readings, last {last} (Mac asleep?), so the day doesn't count."))
    conn.execute("INSERT OR REPLACE INTO intraday_days VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                 (d, n, version, len(day.times), last, 1 if counted else 0, len(res["trades"]), net, summary,
                  _report_rel(path.name), json.dumps({"cands": res["cands"], "source": day.source}, default=str),
                  now_ist().isoformat(timespec="seconds")))
    extra = None
    if counted and n in CHECKPOINTS:
        extra = improve(conn, CHECKPOINTS.index(n) + 1, d)
        summary += f" Checkpoint {CHECKPOINTS.index(n) + 1}: {extra['verdict']}"
        conn.execute("UPDATE intraday_days SET summary=? WHERE d=?", (summary, d))
    if counted and n == DAYS:
        extra = final_report(conn)
        summary += f" 15-day report ready: {extra['headline']}"
        conn.execute("UPDATE intraday_days SET summary=? WHERE d=?", (summary, d))
    kv_set(conn, "intraday_card", {"d": d, "line": summary, "report": _report_rel(path.name), "live": False,
                                   "final": _report_rel("final.md") if (OUT_DIR / "final.md").exists() else None})
    return {"d": d, "n": n, "trades": len(res["trades"]), "net": net, "report": str(path), **({"checkpoint": extra} if extra else {})}


# ── variants (shadow) ────────────────────────────────────────────────────────────────────────────────────────

def variants(p: dict) -> list[dict]:
    out = []
    for dk in GRID["dk"]:
        for e in GRID["entry"]:
            for tg in GRID["target"]:
                for st in GRID["stop"]:
                    for sn in GRID["skip_news"]:
                        for so in GRID["skip_overbought"]:
                            out.append({**p, "k_basket": round(p["k_basket"] + dk, 2), "k_wide": round(p["k_wide"] + dk, 2),
                                        "entry": e, "target": tg, "stop": st, "skip_news": sn, "skip_overbought": so})
    return out


def vname(v: dict) -> str:
    s = f"k{v['k_basket']:g}/{v['k_wide']:g} {v['entry']}"
    s += f" tgt{v['target'] * 100:g}%" if v.get("target") else " to-close"
    s += f" stop{v['stop'] * 100:g}%" if v.get("stop") else " nostop"
    s += "" if v.get("skip_news", True) else " news-ok"
    s += "" if v.get("skip_overbought", True) else " overbought-ok"
    for fl in v.get("filters") or []:
        s += f" {fl['factor']}{fl['op']}{fl['value']}"
    return s


def run_variant(conn: sqlite3.Connection, days: list[str], v: dict, cache: dict | None = None) -> list[dict]:
    trades = []
    for d in days:
        day = (cache or {}).get(d) or load_day(conn, d)
        if cache is not None:
            cache[d] = day
        for t in simulate(day, v, fine=False)["trades"]:
            trades.append({**t, "d": d})
    return trades


def _stats(trades: list[dict]) -> dict:
    nets = [t["net"] for t in trades]
    return {"n": len(nets), "net": round(sum(nets)), "mean": round(statistics.mean(nets)) if nets else 0,
            "win": round(100 * sum(x > 0 for x in nets) / len(nets)) if nets else 0,
            "net_ex_best": round(sum(nets) - max(nets)) if nets else 0,
            "charges": round(sum(t["charges"]["total"] for t in trades))}


def shadow_table(conn: sqlite3.Connection, days: list[str], p: dict, cache: dict | None = None) -> list[dict]:
    cache = {} if cache is None else cache
    rows = []
    cur = vname(p)
    for v in variants(p):
        st = _stats(run_variant(conn, days, v, cache))
        rows.append({"variant": vname(v), "current": vname(v) == cur, **st, "params": v})
    if not any(r["current"] for r in rows):
        rows.append({"variant": cur, "current": True, **_stats(run_variant(conn, days, p, cache)), "params": p})
    return sorted(rows, key=lambda r: -r["net"])


# ── checkpoints ──────────────────────────────────────────────────────────────────────────────────────────────

def _proxy(v: dict) -> float | None:
    """The 2-year back-test's mean net ₹ a trade in 2026 for this depth / stop (basket and wide weighted 1:3)."""
    if not STATS_PATH.exists():
        return None
    st = json.loads(STATS_PATH.read_text())
    def get(u, k):
        key = f"{u}|k{k:g}|{'stop8' if v.get('stop') else 'nostop'}"
        return (st.get("cells", {}).get(key) or {}).get("mean_2026")
    a, b = get("ours", v["k_basket"]), get("broad", v["k_wide"])
    if a is None or b is None:
        return None
    return (a + 3 * b) / 4


def passes(c: dict, cur: dict, cur_proxy: float | None, cand: dict) -> tuple[bool, str]:
    if c["n"] < 6:
        return False, f"only {c['n']} trades"
    if c["mean"] - cur["mean"] < 250 or c["net"] <= cur["net"]:
        return False, f"₹{c['mean'] - cur['mean']:+,} a trade vs the current rule (needs +₹250 and a higher total)"
    if c["net_ex_best"] <= cur.get("net_ex_best", cur["net"]):     # both without their best trade
        return False, "the gain is one trade"
    px = _proxy(cand)
    if px is not None and cur_proxy is not None and px < cur_proxy - 200:
        return False, f"the 2-year back-test disagrees (₹{px:,.0f} vs ₹{cur_proxy:,.0f} a trade)"
    return True, "passes"


def _factor_split(trades: list[dict]) -> dict:
    out = {}
    for k in FACTORS:
        w = [t["factors"].get(k) for t in trades if t["net"] > 0 and t["factors"].get(k) is not None]
        l = [t["factors"].get(k) for t in trades if t["net"] <= 0 and t["factors"].get(k) is not None]
        out[k] = {"winners_median": round(statistics.median(w), 2) if w else None,
                  "losers_median": round(statistics.median(l), 2) if l else None, "n_win": len(w), "n_loss": len(l)}
    return out


def _llm_filters(conn: sqlite3.Connection, step_no: int, p: dict, best: dict, table: list[dict], trades: list[dict]) -> tuple[list, str]:
    from .config import load_settings
    from .extract import llm_json
    settings = load_settings()
    if not settings.get("llm", {}).get("enabled", True):
        return [], "LLM off"
    log = [{"d": t["d"], "sym": t["sym"], "grp": t["grp"], "entry": t["entry_hhmm"], "exit": t["exit_why"],
            "net_rs": round(t["net"]), "mfe_pct": round(t["mfe"] * 100, 2), "mae_pct": round(t["mae"] * 100, 2),
            **{k: t["factors"].get(k) for k in FACTORS}} for t in trades][:120]
    prompt = (
        "You review a paper intraday dip-buying rule on Indian small caps (buy a stock that fell hard intraday, sell the "
        "same day). Propose at most 2 extra entry filters that would have removed losing trades without removing most "
        "winners. Each filter tests ONE factor below with <, <=, >, >= and a number. Prefer filters with a market "
        "reason (e.g. falling on heavy volume = news). If nothing is convincing, return an empty list.\n\n"
        f"Factors: {json.dumps(FACTORS)}\n\nCurrent rule: {vname(p)}\nBest variant so far: {best['variant']}\n"
        f"Variant table (net ₹, trades, mean): {json.dumps([{k: r[k] for k in ('variant', 'net', 'n', 'mean')} for r in table[:12]])}\n"
        f"Winners vs losers by factor (best variant): {json.dumps(_factor_split(trades))}\n"
        f"Trade log (best variant): {json.dumps(log, default=str)}\n\n"
        'Answer JSON: {"filters": [{"factor": "...", "op": "<", "value": 0, "why": "one sentence"}], "notes": "two sentences on what the log shows"}')
    try:
        js = llm_json(conn, settings, prompt, purpose="intraday_review", sid=None, max_tokens=700,
                      cache_name=f"intraday-review-{step_no}-{hashlib.sha1(prompt.encode()).hexdigest()[:12]}",
                      system="You are a careful equity trading analyst. Output strict JSON only.")
    except Exception as exc:                                  # budget, network: the grid still decides
        return [], f"LLM not reached ({exc.__class__.__name__})"
    ok = []
    for fl in (js.get("filters") or [])[:2]:
        if fl.get("factor") in FACTORS and fl.get("op") in ("<", "<=", ">", ">=") and isinstance(fl.get("value"), (int, float)):
            ok.append({"factor": fl["factor"], "op": fl["op"], "value": fl["value"], "why": str(fl.get("why", ""))[:200]})
    return ok, str(js.get("notes", ""))[:600]


def improve(conn: sqlite3.Connection, step_no: int, d: str, dry_run: bool = False) -> dict:
    """Checkpoint `step_no` (1 after day 5, 2 after day 10): replay the grid and the LLM's filters over every counted
    day; a variant that passes every check becomes the rule from the next session."""
    days = [r[0] for r in conn.execute("SELECT d FROM intraday_days WHERE counted=1 AND d<=? ORDER BY d", (d,))]
    version, p = rule_for(conn, d)
    cache: dict = {}
    table = shadow_table(conn, days, p, cache)
    cur = next(r for r in table if r["current"])
    cur_px = _proxy(p)
    checks = []
    for r in table:
        if r["current"]:
            continue
        ok, why = passes(r, cur, cur_px, r["params"])
        checks.append((ok, r, why))
    passing = [(r, why) for ok, r, why in checks if ok]
    best = passing[0][0] if passing else cur
    best_trades = run_variant(conn, days, best["params"], cache)
    fl, notes = _llm_filters(conn, step_no, p, best, table, best_trades)
    llm_rows = []
    chosen = best
    for f in fl:
        v = {**best["params"], "filters": list(best["params"].get("filters") or []) + [{k: f[k] for k in ("factor", "op", "value")}]}
        st = _stats(run_variant(conn, days, v, cache))
        row = {"variant": vname(v), **st, "params": v, "why": f["why"]}
        ok, why = passes(row, chosen, _proxy(chosen["params"]), v)
        row["verdict"] = why
        llm_rows.append(row)
        if ok:
            chosen = row
    changed = chosen["variant"] != cur["variant"]
    verdict = (f"rule changed to v{version + 1} ({chosen['variant']}) from the next session" if changed else
               "no change — nothing beat the current rule by enough")
    md = review_report(step_no, d, days, version, p, table, cur, checks, best, llm_rows, notes, chosen, changed)
    path = OUT_DIR / f"review-{step_no}.md"
    if not dry_run:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(md)
        if changed:
            params = {k: v for k, v in chosen["params"].items()}
            conn.execute("INSERT INTO intraday_rules(version, params, after_day, created_at, reason, review) VALUES(?,?,?,?,?,?)",
                         (version + 1, json.dumps(params), d, now_ist().isoformat(timespec="seconds"),
                          f"checkpoint {step_no}: {chosen['variant']} — ₹{chosen['net']:,} vs ₹{cur['net']:,} on the same days",
                          _report_rel(path.name)))
    return {"verdict": verdict, "report": str(path), "changed": changed, "md": md if dry_run else None}


# ── reports ──────────────────────────────────────────────────────────────────────────────────────────────────

def _trade_rows(trades: list[dict]) -> list[str]:
    out = ["| Stock | Group | Buy | Sell | Qty | Gross | Charges | Net | Best / worst after buy |",
           "|---|---|---|---|---:|---:|---:|---:|---|"]
    for t in trades:
        ch = t["charges"]["total"] if isinstance(t["charges"], dict) else t["charges"]
        out.append(f"| {t['sym']} | {t['label']} | {t['entry_hhmm']} ₹{t['entry']:,.2f} | "
                   f"{t.get('exit_hhmm') or '—'} ₹{t['exit']:,.2f} ({t['exit_why']}) | {t['qty']} | {_money(t['gross'])} | "
                   f"₹{ch:,.0f} | **{_money(t['net'])}** | {t['mfe'] * 100:+.1f}% / {t['mae'] * 100:+.1f}% |")
    return out


def _shadow_rows(rows: list[dict], top: int = 8) -> list[str]:
    traded = [r for r in rows if r["n"] or r["current"]]
    if not any(r["n"] for r in traded):
        return ["No variant of the grid traded on these readings."]
    out = ["| Variant | Trades | Won | Net | Per trade | Net without best |", "|---|---:|---:|---:|---:|---:|"]
    groups: dict[tuple, list[dict]] = {}                       # variants that made the very same trades: one row
    for r in traded:
        groups.setdefault((r["n"], r["net"], r["win"], r["net_ex_best"]), []).append(r)
    uniq = []
    for g in groups.values():
        lead = next((r for r in g if r["current"]), g[0])
        uniq.append({**lead, "same": len(g) - 1})
    uniq.sort(key=lambda r: -r["net"])
    shown = uniq[:top] + [r for r in uniq[top:] if r["current"]]
    for r in shown:
        name = f"**{r['variant']} (current)**" if r["current"] else r["variant"]
        if r["same"]:
            name += f" (+{r['same']} variants with the same trades)"
        out.append(f"| {name} | {r['n']} | {r['win']}% | {_money(r['net'])} | {_money(r['mean'])} | {_money(r['net_ex_best'])} |")
    return out


def day_report(conn, d, n, version, p, day: Day, res: dict, shadow: list[dict], mom: list[dict] | None = None) -> str:
    trades = res["trades"]
    mk = [v for v in day.market.values() if v is not None]
    head = (f"Day {n} of {DAYS}" if n else ("Trial day (before the 15-day count)" if d < START else "Not counted"))
    L = [f"# Intraday paper test — {d}", "",
         f"**{head}** · rule v{version}: {vname(p)} · {len(day.times)} readings"
         + (f" ({day.times[0]}–{day.times[-1]})" if day.times else "")
         + (f" · market (median liquid stock) {mk[-1] * 100:+.2f}% at the last reading, weakest {min(mk) * 100:+.2f}%" if mk else ""), ""]
    if day.source != "wide":
        L += ["_Readings from the basket's own bars (the wider list was not yet captured), so only basket stocks could trade._", ""]
    if not n and d >= START:
        L += [f"_The day does not count: {len(day.times)} readings, last at {day.times[-1] if day.times else '—'} "
              f"(needs {MIN_READINGS}+ and one at or after {p['exit_at']}). Was the Mac asleep?_", ""]
    L += ["## Trades taken", ""]
    if trades:
        L += _trade_rows(trades) + [""]
        net = sum(t["net"] for t in trades)
        L += [f"Net today **{_money(net)}** on ₹{p['size'] * len(trades):,.0f} put to work "
              f"(charges ₹{sum(t['charges']['total'] for t in trades):,.0f}).", "", "### Why each was taken", ""]
        L += [f"- **{t['sym']}** — {t['reason']}." for t in trades] + [""]
    else:
        L += ["No paper trade: no eligible stock reached its zone line.", ""]
    skipped = [c for c in res["cands"] if c["status"] and c["status"] != "taken"]
    if skipped:
        L += ["## In the zone but not taken", "", "| Stock | Group | First seen | Fall | × ATR | Why not |", "|---|---|---|---:|---:|---|"]
        for c in sorted(skipped, key=lambda c: (c["grp"] != "basket", c["hhmm"]))[:15]:
            L.append(f"| {c['sym']} | {c['label']} | {c['hhmm']} | {c['factors']['depth_pct']:.1f}% | "
                     f"{c['factors']['depth_atr']:.1f} | {c['status']} |")
        L.append("")
    rows = conn.execute("SELECT 1 FROM intraday_days WHERE counted=1 AND d<>?", (d,)).fetchall()
    if rows or n:
        allt = conn.execute("SELECT t.net, t.grp FROM intraday_trades t JOIN intraday_days y USING(d) WHERE y.counted=1 "
                            "AND y.d<>?", (d,)).fetchall()
        if n:
            allt = list(allt) + [(t["net"], t["grp"]) for t in trades]
        tot = sum(r[0] for r in allt)
        L += ["## Running total (counted days)", "",
              f"{len(allt)} trades, {sum(r[0] > 0 for r in allt)} won, net **{_money(tot)}** "
              f"(basket {_money(sum(r[0] for r in allt if r[1] == 'basket'))} on {sum(r[1] == 'basket' for r in allt)}, "
              f"wider list {_money(sum(r[0] for r in allt if r[1] == 'wide'))} on {sum(r[1] == 'wide' for r in allt)}).", ""]
    L += ["## Variants on today's readings (shadow — what other rules would have done, on the 5-minute readings)", ""] \
        + _shadow_rows(shadow) + [""]
    L += ["## Momentum shadow book (no slots — recorded and scored only)", "",
          "Jumps: up 3%+ at a 5-minute reading 09:30–14:30 on 2×+ its usual volume pace. Dips: a momentum stock that had "
          "a jump day (close +5% on 2× volume) in the last 5 sessions, trading 1%+ under the previous close. Liquid, no "
          "results; each call scored five ways (₹1 lakh, charges included).", ""]
    if mom:
        L += ["| Stock | Kind | Group | Trend state | Flags | Bought | Move | Volume | Sold 15:10 | +2% target | 1.5% trail | 1% stop |",
              "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|"]
        rank = lambda c: (c["kind"] != "jump", c["grp"] != "basket", STATES.index(c["state"]) if c["state"] in STATES else 9,
                          c["entry_hhmm"])
        for c in sorted(mom, key=rank)[:30]:
            fl = " ".join(x for x, on in (("quiet→jump", c["factors"].get("jump_quiet") and c["kind"] == "jump"),
                                          ("overbought", c["factors"].get("overbought"))) if on) or "—"
            L.append(f"| {c['sym']}{' ★' if c['first3'] else ''} | {c['kind']} | {c['label']} | {c['state']} | {fl} | "
                     f"{c['entry_hhmm']} ₹{c['entry']:,.2f} | {c['factors']['move_pct']:+.1f}% | {c['factors']['vol_pace']:.1f}× | "
                     f"{_money(c['close_net'])} | {_money(c['target_net'])} | {_money(c['trail_net'])} | {_money(c['stop1_net'])} |")
        more = len(mom) - 30
        L += ["", (f"{more} more calls are in the table intraday_mom. " if more > 0 else "")
              + "★ = among the day's first three momentum jumps (what slots would have taken). The next-open score is "
              "filled in tomorrow.", "", "### So far", ""] + mom_rows(conn, d) + [""]
    else:
        L += ["No jump qualified today.", ""]
    L += ["## Notes for myself", ""] + notes(trades, shadow, p) + ["",
          "_Paper fills: the reading's price + 0.1% on a buy, − 0.1% on a sell (a target sells at the target). "
          "Charges: Zerodha equity intraday on NSE. Inputs from you go to Claude in the chat._"]
    return "\n".join(L) + "\n"


def notes(trades: list[dict], shadow: list[dict], p: dict) -> list[str]:
    out = []
    for t in trades:
        if t["mae"] < -0.02:
            out.append(f"- {t['sym']} went {t['mae'] * 100:.1f}% further down after the buy before {'recovering' if t['net'] > 0 else 'the exit'}"
                       " — the turn entry would have waited for it.")
        if t["mfe"] > 0.02 and t["net"] < t["mfe"] * t["entry"] * t["qty"] / 2:
            out.append(f"- {t['sym']} was up {t['mfe'] * 100:.1f}% at best but kept less than half of it — a target would have held more.")
    cur = next((r for r in shadow if r["current"]), None)
    if cur and shadow and shadow[0]["variant"] != cur["variant"] and shadow[0]["net"] > cur["net"]:
        out.append(f"- Today's best variant was {shadow[0]['variant']} ({_money(shadow[0]['net'])} vs {_money(cur['net'])}); "
                   "one day decides nothing — the checkpoints after day 5 and day 10 weigh every day together.")
    return out or ["- Nothing unusual."]


def review_report(step_no, d, days, version, p, table, cur, checks, best, llm_rows, notes_txt, chosen, changed) -> str:
    L = [f"# Intraday paper test — checkpoint {step_no} ({d}, after {len(days)} counted days)", "",
         f"Current rule v{version}: {vname(p)} — {cur['n']} trades, net {_money(cur['net'])}, {_money(cur['mean'])} a trade.", "",
         "A change goes live only if, on the same days, it makes ₹250+ more a trade and more in total, still beats the "
         "current rule without its single best trade, has 6+ trades, and the 2-year back-test does not disagree by "
         "more than ₹200 a trade (depth and stop are the parts it can test).", "",
         "## The grid (every variant on every counted day)", ""] + _shadow_rows(table, 12) + [""]
    near = [(r, why) for ok, r, why in checks if not ok][:6]
    if near:
        L += ["Why the top variants did not pass:", ""] + [f"- {r['variant']}: {why}" for r, why in near] + [""]
    L += ["## gpt-4.1's filter ideas, replayed", ""]
    if llm_rows:
        L += [f"- {r['variant']}: {r['n']} trades, {_money(r['net'])} — {r['verdict']}. _{r['why']}_" for r in llm_rows]
    else:
        L.append("- none")
    if notes_txt:
        L += ["", f"Its reading of the log: {notes_txt}"]
    L += ["", "## Decision", "",
          (f"**Changed** to v{version + 1}: {chosen['variant']} ({chosen['n']} trades, {_money(chosen['net'])} on these days "
           f"vs {_money(cur['net'])}), from the next session." if changed else "**No change.** The current rule stays.")]
    return "\n".join(L) + "\n"


def _boot_p(nets: list[float], draws: int = 5000) -> float | None:
    if len(nets) < 3:
        return None
    import random
    rng = random.Random(15)
    hits = sum(statistics.mean(rng.choices(nets, k=len(nets))) > 0 for _ in range(draws))
    return hits / draws


def _expected() -> str:
    try:
        c = json.loads(STATS_PATH.read_text())["cells"]
        a, b = c["ours|k2.5|stop8"], c["broad|k3|stop8"]
        return (f"The daily-bar back-test (2026) expected about ₹{b['per15_capped_rs_2026']:,} per 15 sessions from the wider "
                f"list and ₹{a['per15_capped_rs_2026']:,} from the basket at ≤3 trades a day.")
    except Exception:
        return "No back-test expectation on file."


def final_report(conn: sqlite3.Connection) -> dict:
    days = [r[0] for r in conn.execute("SELECT d FROM intraday_days WHERE counted=1 ORDER BY d LIMIT ?", (DAYS,))]
    played = [dict(r) for r in conn.execute(
        "SELECT t.* FROM intraday_trades t JOIN intraday_days y USING(d) WHERE y.counted=1 AND t.d<=? ORDER BY t.d, t.entry_hhmm",
        (days[-1],))]
    nets = [r["net"] for r in played]
    tot, ch = sum(nets), sum(r["charges"] for r in played)
    per_day = {}
    for r in played:
        per_day[r["d"]] = per_day.get(r["d"], 0) + r["net"]
    eq, peak, dd = 0.0, 0.0, 0.0
    for d in days:
        eq += per_day.get(d, 0)
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
    pb = _boot_p(nets)
    rules = [dict(r) for r in conn.execute("SELECT version, params, after_day, reason FROM intraday_rules ORDER BY version")]
    cache: dict = {}
    by_version = []
    for r in rules:
        v = {**V1, **json.loads(r["params"])}
        by_version.append((r["version"], vname(v), _stats(run_variant(conn, days, v, cache))))
    good = tot > 0 and len(nets) >= 20 and (pb or 0) >= 0.8
    verdict = ("Net profitable with enough trades to trust it: ready to deploy in January (start small, alerts first)."
               if good else
               "Net profitable, but too few trades or too uncertain to trust yet: let it run longer before deploying."
               if tot > 0 else "Not profitable after charges: don't deploy; the reports show where it lost.")
    headline = f"net {_money(tot)} on {len(nets)} trades over {len(days)} days — {verdict.split(':')[0].lower()}"
    L = [f"# Intraday paper test — the 15-day report ({days[0]} → {days[-1]})", "",
         f"**{verdict}**", "",
         f"- {len(nets)} paper trades of ₹1 lakh, {sum(x > 0 for x in nets)} won ({round(100 * sum(x > 0 for x in nets) / max(len(nets), 1))}%), "
         f"net **{_money(tot)}** after ₹{ch:,.0f} of Zerodha charges (gross {_money(tot + ch)}).",
         f"- Average {_money(statistics.mean(nets)) if nets else '—'} a trade; best {_money(max(nets)) if nets else '—'}, "
         f"worst {_money(min(nets)) if nets else '—'}; deepest fall from a running high {_money(dd)}.",
         f"- Chance the average trade is really positive (bootstrap of these trades): "
         f"{'—' if pb is None else f'{pb * 100:.0f}%'}.",
         f"- Basket {_money(sum(r['net'] for r in played if r['grp'] == 'basket'))} on {sum(r['grp'] == 'basket' for r in played)} trades; "
         f"wider list {_money(sum(r['net'] for r in played if r['grp'] == 'wide'))} on {sum(r['grp'] == 'wide' for r in played)}.",
         f"- {_expected()} The forward test is the honest number.",
         "", "## Each rule version over all 15 days", "", "| Version | Rule | Trades | Won | Net | Per trade |", "|---|---|---:|---:|---:|---:|"]
    L += [f"| v{v} | {name} | {s['n']} | {s['win']}% | {_money(s['net'])} | {_money(s['mean'])} |" for v, name, s in by_version]
    L += ["", "## Day by day", "", "| Day | Date | Rule | Trades | Net | Running |", "|---:|---|---|---:|---:|---:|"]
    run = 0.0
    for r in conn.execute("SELECT n, d, version, trades, net FROM intraday_days WHERE counted=1 ORDER BY d LIMIT ?", (DAYS,)):
        run += r[4] or 0
        L.append(f"| {r[0]} | {r[1]} | v{r[2]} | {r[3]} | {_money(r[4] or 0)} | {_money(run)} |")
    L += ["", "## Every trade and why it was taken", ""]
    for r in played:
        L.append(f"- {r['d']} **{r['sym']}** ({r['label']}) {r['entry_hhmm']} ₹{r['entry']:,.2f} → {r['exit_hhmm']} "
                 f"₹{r['exit']:,.2f} ({r['exit_why']}): {_money(r['net'])}. {r['reason']}.")
    L += ["", "## Momentum shadow book (no slots) over the same days", ""] + mom_rows(conn, days[-1])
    L += ["", "## Changes made at the checkpoints", ""] + [f"- v{r['version']} (after {r['after_day']}): {r['reason']}" for r in rules[1:]] \
        + ([] if len(rules) > 1 else ["- none"])
    L += ["", "_Next: deploy in January (Kite API orders need the static IP on the personal laptop), or let it run a few "
          "more days — it keeps running on the last rule with daily reports; no further automatic changes._"]
    path = OUT_DIR / "final.md"
    path.write_text("\n".join(L) + "\n")
    add_event(conn, sid=None, ts=now_ist().isoformat(timespec="seconds"), kind="system", type="intraday_report",
              severity="high", title=f"Intraday paper test: 15-day report — {headline}", dedupe=f"intraday-final-{days[-1]}",
              detail=verdict, url=f"#/intraday/final", source="intraday", data={"report": _report_rel("final.md")})
    return {"headline": headline, "report": str(path)}


# ── CLI ──────────────────────────────────────────────────────────────────────────────────────────────────────

def status(conn: sqlite3.Connection) -> str:
    ensure(conn)
    rows = conn.execute("SELECT d, n, version, readings, counted, trades, net, summary FROM intraday_days ORDER BY d").fetchall()
    out = [f"{r[0]} day {r[1] or '-'} v{r[2]} readings {r[3]} {'counted' if r[4] else 'not counted'}: {r[7]}" for r in rows]
    w = conn.execute("SELECT d, COUNT(DISTINCT hhmm), COUNT(DISTINCT sym) FROM intraday_wide GROUP BY d ORDER BY d DESC LIMIT 3").fetchall()
    out.append(f"wide readings: {w}")
    out.append(f"card: {kv_get(conn, 'intraday_card')}")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    from .db import session
    cmd = argv[0] if argv else "status"
    with session() as conn:
        ensure(conn)
        if cmd == "status":
            print(status(conn))
        elif cmd == "replay":
            d = argv[1]
            _, p = rule_for(conn, d)
            if "--variant" in argv:
                p = {**p, **json.loads(argv[argv.index("--variant") + 1])}
            res = simulate(load_day(conn, d), p)
            for t in res["trades"]:
                print(t["sym"], t["entry_hhmm"], round(t["entry"], 2), t["exit_hhmm"], round(t["exit"], 2), t["exit_why"], t["net"])
            print(len(res["cands"]), "candidates;", [(c["sym"], c["status"]) for c in res["cands"]][:20])
        elif cmd == "finalize":
            print(finalize(conn, argv[1], force="--force" in argv))
        elif cmd == "review":
            d = conn.execute("SELECT MAX(d) FROM intraday_days WHERE counted=1").fetchone()[0]
            r = improve(conn, int(argv[1]), d, dry_run="--dry-run" in argv)
            print(r["verdict"]) if not r.get("md") else print(r["md"])
        elif cmd == "final":
            print(final_report(conn))
        else:
            print(__doc__)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
