"""
Intraday dip-and-bounce paper test (forward test, 15 counted trading days from 1 Dec 2026). Nothing here places an order.

The idea (the user's, 2026-11-30): a sound stock that falls hard during the day and bounces back can be bought in the
fall and sold the same day. At most 3 paper trades a day of ₹1 lakh each; buy and sell the same day (intraday charges,
never touches long-term lots), out by the first reading at or after 15:10, an 8% disaster stop.

Rule v1 (from intraday_backtest.py — daily bars, 2024–Nov 2026, Zerodha intraday charges + 0.1% slippage a side):
  zone line = previous close × (1 − max(k × ATR14%, 3%)), k = 2.5 for the basket (held, exited, watchlist), 3.0 for
  the wider list (every NSE EQ stock trading ₹2 cr+ a day); a paper buy at the first 15-minute reading at or under the
  line, 09:15–14:30, if the stock has no results filed since the previous session and no material announcement known at
  that moment, trades ₹2 cr+ a day (20-day median) and costs ₹20+. Basket stocks go first in a reading; the wider list
  takes at most 2 of the 3 slots before 13:00. One trade per stock per day.
Readings: live.py's 15-minute fetch; `capture_wide` stores every NSE EQ stock's reading in intraday_wide (the basket's
come from the same list). Fills are paper fills at the reading's price + 0.1% (sells − 0.1%); a target sells at the
target. Every decision is reproducible: features come from the bhavcopy files before the day, news counts only once the
tracker had fetched it (feed_items.fetched_at ≤ the reading).

Checkpoints: after counted day 5 and day 10 the code replays a grid of variants (depth, entry on the turn, target, stop,
news filter) over every stored reading, gpt-4.1 reads the trade log and proposes up to two filters, and a change goes live
from the next session only if the replay beats the current rule by ₹250+ a trade, without its single best trade, on 6+
trades, and does not contradict the 2-year back-test (intraday_stats.json). After day 15 the final report is written and
a high-severity event pushes it. Reports: data/tracker/intraday/ (day-<d>.md, review-<n>.md, final.md); Today shows kv
`intraday_card`.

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
    "k_basket": 2.5, "k_wide": 3.0, "floor": 0.03, "entry": "zone", "bounce": 0.005, "target": None, "stop": 0.08,
    "entry_from": "09:15", "entry_to": "14:30", "exit_at": "15:10", "max_trades": 3, "wide_max_before_13": 2,
    "turn_min_cr": 2.0, "min_price": 20.0, "skip_results": True, "skip_news": True, "size": 100000.0, "slip": 0.001,
    "filters": [],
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
}
GRID = {"dk": (-0.5, 0.0, 0.5), "entry": ("zone", "turn"), "target": (None, 0.02, 0.03), "stop": (0.08, None),
        "skip_news": (True, False)}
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
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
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

def capture_wide(conn: sqlite3.Connection, ts: str, traded: list[dict]) -> int:
    """live.fetch calls this with NSE's stocksTraded list: every EQ stock's reading, for the paper test."""
    from .util import to_float
    ensure(conn)
    d, hh = ts[:10], ts[11:16]
    rows, seen = [], set()
    for x in traded:
        sym = x.get("symbol")
        if x.get("series") != "EQ" or not sym or sym in seen:
            continue
        ltp = to_float(x.get("lastPrice"))
        if not ltp:
            continue
        seen.add(sym)
        rows.append((sym, d, hh, ltp, to_float(x.get("previousClose")), to_float(x.get("totalTradedVolumecsv")),
                     to_float(x.get("totalTradedValuecsv")), x.get("isin") or None))
    conn.executemany("INSERT OR REPLACE INTO intraday_wide VALUES(?,?,?,?,?,?,?,?)", rows)
    conn.execute("DELETE FROM intraday_wide WHERE d < ?", ((date.fromisoformat(d) - timedelta(days=120)).isoformat(),))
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


def _bhav_files(before: str, n: int = 22) -> list[Path]:
    files = sorted(p for p in BHAV_DIR.glob("*/*.csv.gz") if p.name[:8] < before.replace("-", ""))
    return files[-n:]


def features(conn: sqlite3.Connection, d: str) -> dict[str, dict]:
    """sym -> what is known before the day opens: ATR14%, 20-day median value and volume, last close, 5-day return,
    distance from the 20-day average, series, ISIN, and basket membership (sid, held / exited / watchlist)."""
    cache = OUT_DIR / "feat" / f"{d}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    hist: dict[str, list[dict]] = {}
    for p in _bhav_files(d):
        for r in csv.DictReader(io.StringIO(gzip.decompress(p.read_bytes()).decode(errors="replace"))):
            if r.get("series") != "EQ":
                continue
            try:
                hist.setdefault(r["symbol"], []).append({k: float(r[k] or 0) for k in
                                                         ("open", "high", "low", "close", "prev_close", "volume", "turnover")}
                                                        | {"isin": r.get("isin"), "name": r.get("name")})
            except (ValueError, KeyError):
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
        last = rows[-1]
        trs = [max(r["high"] - r["low"], abs(r["high"] - r["prev_close"]), abs(r["low"] - r["prev_close"])) / r["close"]
               for r in rows[-14:] if r["close"] > 0 and r["prev_close"] > 0]
        ca = any(abs(rows[i]["prev_close"] / rows[i - 1]["close"] - 1) > 0.02 for i in range(1, len(rows))
                 if rows[i - 1]["close"] > 0 and rows[i]["prev_close"] > 0)
        closes = [r["close"] for r in rows]
        f = {"close": last["close"], "atr": statistics.mean(trs) if trs else None,
             "turn_cr": statistics.median(r["turnover"] for r in rows[-20:]) / 1e7,
             "vol_med": statistics.median(r["volume"] for r in rows[-20:]),
             "ret5": None if ca or len(closes) < 6 else closes[-1] / closes[-6] - 1,
             "dma20": None if ca else closes[-1] / statistics.mean(closes[-20:]) - 1,
             "isin": last["isin"], "name": last["name"]}
        if sym in basket:
            f.update(grp="basket", **basket[sym])
        else:
            f["grp"] = "wide"
        out[sym] = f
    for sym, b in basket.items():                 # basket stocks without 15 sessions of EQ bars: known, not eligible
        out.setdefault(sym, {"grp": "basket", "close": None, "atr": None, "turn_cr": 0, **b})
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return out


def _prev_session(d: str) -> str:
    files = _bhav_files(d, 1)
    if files:
        s = files[-1].name[:8]
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return (date.fromisoformat(d) - timedelta(days=1)).isoformat()


def load_day(conn: sqlite3.Connection, d: str) -> Day:
    ensure(conn)
    feat = features(conn, d)
    readings: dict[str, dict[str, tuple]] = {}
    src = "wide"
    for r in conn.execute("SELECT sym, hhmm, ltp, prev_close, volume FROM intraday_wide WHERE d=?", (d,)):
        readings.setdefault(r[1], {})[r[0]] = (r[2], r[3], r[4])
    if not readings:                                  # before capture_wide existed (30 Nov): the basket's own bars
        src = "basket_bars"
        sid2sym = {v["sid"]: k for k, v in feat.items() if v.get("sid")}
        for r in conn.execute("SELECT sid, hhmm, ltp, prev_close, volume FROM live_bars WHERE d=? AND source LIKE 'nse%'", (d,)):
            if r[0] in sid2sym:
                readings.setdefault(r[1], {})[sid2sym[r[0]]] = (r[2], r[3], r[4])
    times = sorted(readings)
    market = {}
    for hh in times:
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
    return Day(d, times, readings, feat, market, news, results, src, first)


# ── the simulation (one variant over one day) ────────────────────────────────────────────────────────────────

def _known(stamps: list, at: str) -> list:
    return [s for s in stamps if (s[0] if isinstance(s, tuple) else s) <= at]


def _filter_ok(fl: dict, fac: dict) -> bool:
    v = fac.get(fl["factor"])
    if v is None:
        return True
    x = float(fl["value"])
    return {"<": v < x, "<=": v <= x, ">": v > x, ">=": v >= x}[fl["op"]]


def simulate(day: Day, p: dict, upto: str | None = None) -> dict:
    """Trades and candidates of one variant over one day's readings (up to `upto`), in time order."""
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
        if not (t_from <= m <= t_to) or slots <= 0:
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
            else:
                for fl in p.get("filters") or []:
                    if not _filter_ok(fl, fac):
                        skip = f"filter {fl['factor']} {fl['op']} {fl['value']}"
                        break
            if skip:
                if c["status"] is None:
                    c["status"] = skip
                if p["entry"] == "zone" or skip.startswith(("thin", "price", "results")):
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
    final = upto is None or (last_hh is not None and last_hh == day.times[-1])
    for t in open_:                                            # still open at the last reading
        q = None
        for hh in reversed(day.times):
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


def reason(t: dict, day: Day, p: dict) -> str:
    f = t["factors"]
    k = p["k_basket"] if t["grp"] == "basket" else p["k_wide"]
    bits = [f"fell {f['depth_pct']:.1f}% by {t['entry_hhmm']} — {f['depth_atr']:.1f}× its usual daily range "
            f"(ATR {f['atr_pct']:.1f}%), under the zone line ₹{f['line']:,.2f} (prev close ₹{f['prev_close']:,.2f} − "
            f"max({k}×ATR, {p['floor'] * 100:.0f}%))"]
    if p["entry"] == "turn":
        bits.append(f"bought on the turn: {(t['entry'] / f['low_so_far'] - 1) * 100:.1f}% off the low ₹{f['low_so_far']:,.2f}")
    bits.append("no results since the previous session" + (", no material announcement known" if p["skip_news"] else ""))
    bits.append(f"₹{f['turn_cr']:.1f} cr a day traded")
    if f.get("market_pct") is not None:
        mk = f["market_pct"]
        bits.append(f"market {mk:+.1f}%" + (" (a down market: such dips bounced more often in the back-test)" if mk <= -0.3 else ""))
    if f.get("vol_pace"):
        bits.append(f"volume {f['vol_pace']:.1f}× its usual pace")
    bits.append({"held": "a stock you hold", "exited": "a stock you exited", "watchlist": "on your watchlist"}
                .get(t["label"], "from the wider NSE list"))
    return "; ".join(bits)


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


def step(conn: sqlite3.Connection, now: datetime | None = None) -> dict | None:
    """After each reading: today's paper trades so far (re-derived — the same readings give the same trades), the
    Today line, and the day's report once the close is in. Days left unfinished (the Mac asleep) are finished later."""
    ensure(conn)
    now = now or now_ist()
    out = {}
    for (d,) in conn.execute("SELECT DISTINCT d FROM intraday_wide WHERE d < ? AND d NOT IN (SELECT d FROM intraday_days)",
                             (now.date().isoformat(),)).fetchall():
        out.setdefault("finished", []).append(finalize(conn, d))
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
    n = counted_before(conn, d) + (1 if d >= START else 0)
    tag = f"day {n} of {DAYS}" if d >= START and n <= DAYS else ("trial day" if d < START else f"day {n}")
    if res["trades"]:
        parts = [f"{t['sym']} {(t['exit'] / t['entry'] - 1) * 100:+.1f}%" + ("" if t["exit_why"] in ("open",) else f" ({t['exit_why']})")
                 for t in res["trades"]]
        line = f"Intraday paper test, {tag} (rule v{version}): {len(res['trades'])} paper trade(s) today — {', '.join(parts)}."
    else:
        line = f"Intraday paper test, {tag} (rule v{version}): no stock in the buy zone yet (last reading {last})."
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
    shadow = shadow_table(conn, [d], p)
    net = round(sum(t["net"] for t in res["trades"]), 2)
    md = day_report(conn, d, n, version, p, day, res, shadow)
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
                        out.append({**p, "k_basket": round(p["k_basket"] + dk, 2), "k_wide": round(p["k_wide"] + dk, 2),
                                    "entry": e, "target": tg, "stop": st, "skip_news": sn})
    return out


def vname(v: dict) -> str:
    s = f"k{v['k_basket']:g}/{v['k_wide']:g} {v['entry']}"
    s += f" tgt{v['target'] * 100:g}%" if v.get("target") else " to-close"
    s += f" stop{v['stop'] * 100:g}%" if v.get("stop") else " nostop"
    s += "" if v.get("skip_news", True) else " news-ok"
    for fl in v.get("filters") or []:
        s += f" {fl['factor']}{fl['op']}{fl['value']}"
    return s


def run_variant(conn: sqlite3.Connection, days: list[str], v: dict, cache: dict | None = None) -> list[dict]:
    trades = []
    for d in days:
        day = (cache or {}).get(d) or load_day(conn, d)
        if cache is not None:
            cache[d] = day
        for t in simulate(day, v)["trades"]:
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
    if c["net_ex_best"] <= cur["net"]:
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


def day_report(conn, d, n, version, p, day: Day, res: dict, shadow: list[dict]) -> str:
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
    L += ["## Variants on today's readings (shadow — what other rules would have done)", ""] + _shadow_rows(shadow) + [""]
    L += ["## Notes for myself", ""] + notes(trades, shadow, p) + ["",
          "_Paper fills: the 15-minute reading's price + 0.1% on a buy, − 0.1% on a sell (a target sells at the target). "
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
