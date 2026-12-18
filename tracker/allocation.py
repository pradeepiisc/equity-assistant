"""
Allocation agent (the user's ask, 4 Dec 2026): after each close, decide per stock whether to put more money into a
breakout, cut a breakdown down to a small weight, exit it, or re-enter a stock exited earlier — and learn from its own
paper results over 30 trading days. Shadow mode: a paper book, the ledger and reports only. No orders, no alerts.

The user's rules (cards, 4 Dec 2026):
  cap        5% of all profiles together (the PM's concentration limit) for any one stock; stocks already over it get
             no adds, and are never trimmed just for being over it
  SMEs       a new SME position or an add is one lot, and only while the stock stays ≤ 0.5% and SMEs stay ≤ 10% of the
             book; SMEs over those limits are not trimmed for it, they just get no adds
  breakdown  the thesis state decides: intact / weakening / unknown → trim to 0.5%; broken → exit in full
  re-entry   a third of the old position (an SME: one lot) — the user's Cosmic CRF: one lot back instead of three
  learning   checkpoints after counted sessions 10 and 20 may change the signal parameters below, in the paper book only,
             when the replay beats the live set (see `checkpoint`); cap, floor and the SME limits never change by
             themselves

Rules (back-test: allocation_backtest.py — NSE small caps Jan 2025 – Dec 2026, 150 random books; signals:
data/tracker/evals/alloc-backtest-<date>.md):
  A1 add       held, close above the highest high of the last `bo_window` sessions (52 weeks; a young listing: since
               listing, 60+ sessions), volume under `bo_vol_max`× its 50-session median (a spike is a blow-off — the
               zones agent's job), thesis not broken, weight under the cap, no add in the last `cooldown` sessions →
               buy `step_pct`% of the book (to the cap at most). A 52-week high beat the median small cap by +7.0% over
               120 sessions (60% of the time); 20- and 60-day highs had no edge.
  T1 trim      held, close under the lowest low of `bd_window` sessions on quiet volume (under `bd_vol_max`×), thesis
               not broken, weight over the floor → sell down to `floor_pct`%. Quiet 52-week lows: −4.5% vs the market
               over 120 sessions, 41% beat.
  X1 exit      the same breakdown with the thesis broken → sell all.
  W1 wait      a breakdown on 2×+ volume → no sale (a panic low: +1.4% over 20 sessions, 57% beat); scored as a hold.
  R1 re-enter  exited (by you or the paper book, in the last 2 years), a new 52-week high on ordinary volume, thesis
               not broken → buy a third of the old position (SME: one lot).
  R2 re-enter  exited, close above the 60-session high on 1.5–3× volume while above the 200-day line with the 50-day
               over it ("a bit of volume and higher highs") → the same size. 60-session highs in an uptrend: +6.2% at
               120 sessions on 1.5–3× volume, +1.1% on 5×+ (a spike is a blow-off here too).
Portfolio back-test of the set (cap 5%, 1% steps, cooldown 5): +4.4 pp over buy-and-hold in 23 months, 81% of books,
worst fall −25.4% vs −27.5%. Trims alone lost (−2.7 pp): the gain is from adding to winners.

The paper book ("agent") starts as your real holdings on the first run, every position as a value; it changes only by
its own fills (the next session's close, 0.3% a side) and prices. New money pays for adds (cash_in); sales take money
out (cash_out). A "frozen" book starts the same and never trades. Names you buy for real join both books at their
value, so the comparison isolates the agent's calls. The edge = agent (value + cash out − cash in) − frozen.

Data kept for later back-tests (alloc_daily, one row per stock per session): close, the 60/120/250-session highs and
lows, the volume ratio, SMA50/200, where the close sat in the day's range, the 15:10 reading, the thesis state at the
time, the weight, the rule that fired or why nothing did. alloc_real keeps your real holdings each session, so your
own adds and sales can be set against the agent's calls.

    python -m tracker.allocation show [--d YYYY-MM-DD]      # today's calls, the paper book vs frozen
    python -m tracker.allocation run [--force]
    python -m tracker.allocation checkpoint N [--dry-run]   # N = 10, 20 (or 30 = the final report)
    python -m tracker.allocation lot SID N                  # an SME's lot size, when the guess is wrong
"""
from __future__ import annotations

import json
import math
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

from .config import TRACKER_DIR
from .db import kv_get, kv_set
from .util import now_ist

AGENT = "alloc"
OUT_DIR = TRACKER_DIR / "alloc"
SIGNAL_KEYS = ("bo_window", "bd_window", "bo_vol_max", "bd_vol_max", "step_pct", "cooldown", "reentry_frac",
               "spike_step_pct", "rev_step_pct", "rev_min")
DEFAULTS = {
    "enabled": True,
    "mode": "shadow",
    # the user's limits — never changed by a checkpoint
    "cap_pct": 5.0, "floor_pct": 0.5, "sme_cap_pct": 0.5, "sme_total_pct": 10.0, "sme_lots": 1,
    # signal parameters — a checkpoint may change these in the paper book
    "bo_window": 250, "bd_window": 250, "bo_vol_max": 3.0, "bd_vol_max": 1.2, "step_pct": 1.0, "cooldown": 5,
    "reentry_frac": 1 / 3,
    "spike_step_pct": 0.5,             # A3: a volume-spike breakout with no known development (the user's "insiders know")
    "rev_step_pct": 0.5,               # A4: an add led by an estimate upgrade, price confirming
    "rev_min": 0.10,                   # A4 / the block: next-FY EPS revised 10%+ between memos ~4 weeks apart
    # fixed
    "min_history": 60, "wait_vol": 2.0, "r2_window": 60, "r2_vol": 1.5, "reentry_days": 730,
    "cost": 0.003, "sme_lot_inr": 200000, "horizon": 20,
    "checkpoints": [10, 20], "final": 30,
    "adopt_min_pp": 1.0,               # the back-test must gain this much over the live set …
    "adopt_beat_slack": 2.0,           # … without beating fewer books by more than this …
}
WINDOWS = (20, 60, 120, 250)
SIDE = {"A1": "add", "A2": "add", "A3": "add", "A4": "add", "T1": "reduce", "X1": "exit", "W1": "hold", "R1": "buy", "R2": "buy"}
RULES = ("A1", "A2", "A3", "A4", "T1", "X1", "W1", "R1", "R2")

DDL = [
    """CREATE TABLE IF NOT EXISTS alloc_daily (
        sid TEXT NOT NULL, d TEXT NOT NULL, at TEXT,
        held INTEGER, sme INTEGER, sessions INTEGER,
        close REAL, vol_ratio REAL, cloc REAL, sma50 REAL, sma200 REAL,
        hi60 REAL, hi120 REAL, hi250 REAL, lo60 REAL, lo120 REAL, lo250 REAL, hi_all REAL, lo_all REAL,
        px_1510 REAL, thesis TEXT, weight REAL, value REAL,
        signal TEXT,                   -- bo | bd | NULL
        rule TEXT,                     -- A1 T1 X1 W1 R1 R2, or NULL
        action TEXT,                   -- the paper order, or 'skip' (a signal that a limit stopped)
        inr REAL, reason TEXT, proposal_id INTEGER, params_version INTEGER,
        PRIMARY KEY (sid, d))""",
    """CREATE TABLE IF NOT EXISTS alloc_book (
        book TEXT NOT NULL,            -- agent | frozen
        sid TEXT NOT NULL, value REAL, last_d TEXT, last_close REAL,
        state TEXT,                    -- held | exited
        exit_value REAL, exited_on TEXT, last_add_d TEXT, joined_d TEXT,
        PRIMARY KEY (book, sid))""",
    """CREATE TABLE IF NOT EXISTS alloc_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT, decided_d TEXT NOT NULL, sid TEXT NOT NULL, rule TEXT, side TEXT,
        inr REAL,                      -- a buy's amount; a sale's amount is set at the fill (to the floor, or all)
        fill_d TEXT, fill_price REAL, filled_inr REAL, status TEXT DEFAULT 'pending', note TEXT,
        UNIQUE (decided_d, sid))""",
    """CREATE TABLE IF NOT EXISTS alloc_nav (
        d TEXT NOT NULL, book TEXT NOT NULL, nav REAL, cash_in REAL, cash_out REAL, names INTEGER, sme_pct REAL,
        PRIMARY KEY (d, book))""",
    """CREATE TABLE IF NOT EXISTS alloc_real (
        d TEXT NOT NULL, sid TEXT NOT NULL, quantity REAL, value REAL, PRIMARY KEY (d, sid))""",
    """CREATE TABLE IF NOT EXISTS alloc_params (
        version INTEGER PRIMARY KEY, from_d TEXT, params TEXT, reason TEXT, made_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS alloc_lots (sid TEXT PRIMARY KEY, lot INTEGER, source TEXT, set_at TEXT)""",
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    have = {r[1] for r in conn.execute("PRAGMA table_info(alloc_daily)")}
    for col, typ in (("hi20", "REAL"), ("lo20", "REAL"), ("devs", "TEXT"), ("eps_rev", "REAL")):
        if col not in have:
            conn.execute(f"ALTER TABLE alloc_daily ADD COLUMN {col} {typ}")
    _READY.add(key)


def cfg(settings: dict | None) -> dict:
    out = dict(DEFAULTS)
    out.update({k: v for k, v in ((settings or {}).get("allocation") or {}).items() if v is not None})
    return out


def params(conn, c: dict) -> tuple[int, dict]:
    """(version, signal parameters in force): the latest alloc_params row, else the defaults (version 1)."""
    ensure(conn)
    r = conn.execute("SELECT version, params FROM alloc_params ORDER BY version DESC LIMIT 1").fetchone()
    base = {k: c[k] for k in SIGNAL_KEYS}
    if not r:
        return 1, base
    return int(r["version"]), base | (json.loads(r["params"]) or {})


# ── features ────────────────────────────────────────────────────────────────

def features(df, D: str) -> dict | None:
    """Everything a rule reads, from the adjusted daily bars up to D (the session's close). None without a bar on D."""
    import numpy as np
    if df is None or not len(df):
        return None
    df = df[df.index <= D]
    if not len(df) or df.index[-1].date().isoformat() != D:
        return None
    n = len(df)
    c = df["close"].astype(float).to_numpy()
    h = df["high"].astype(float).fillna(df["close"]).to_numpy()
    lo = df["low"].astype(float).fillna(df["close"]).to_numpy()
    v = df["volume"].astype(float).to_numpy()
    close = float(c[-1])
    prior = slice(0, n - 1)
    out = {"close": close, "sessions": n}
    for w in WINDOWS:
        ok = n - 1 >= w
        out[f"hi{w}"] = float(np.nanmax(h[n - 1 - w:n - 1])) if ok else None
        out[f"lo{w}"] = float(np.nanmin(lo[n - 1 - w:n - 1])) if ok else None
    out["hi_all"] = float(np.nanmax(h[prior])) if n > 1 else None
    out["lo_all"] = float(np.nanmin(lo[prior])) if n > 1 else None
    vm = v[max(0, n - 51):n - 1]
    vm = vm[np.isfinite(vm)]
    med = float(np.median(vm)) if len(vm) >= 20 else None
    out["vol_ratio"] = round(float(v[-1]) / med, 3) if med and med > 0 and math.isfinite(v[-1]) else None
    rng = h[-1] - lo[-1]
    out["cloc"] = round(float((close - lo[-1]) / rng), 3) if rng > 0 else None
    out["sma50"] = float(np.nanmean(c[-50:])) if n >= 40 else None
    out["sma200"] = float(np.nanmean(c[-200:])) if n >= 150 else None
    return out


def ref_level(f: dict, kind: str, window: int, min_history: int) -> tuple[float | None, str]:
    """The breakout (hi) or breakdown (lo) level and its label: the window's, or since listing for a young stock."""
    k = f"{kind}{window}" if window in WINDOWS else None
    if k and f.get(k) is not None:
        return f[k], f"{window}-session {'high' if kind == 'hi' else 'low'}"
    if f.get("young", True) and f["sessions"] - 1 >= min_history and f.get(f"{kind}_all") is not None:
        return f[f"{kind}_all"], f"{'high' if kind == 'hi' else 'low'} since listing ({f['sessions'] - 1} sessions)"
    return None, ""


def signal(f: dict, p: dict, c: dict) -> tuple[str | None, float | None, str]:
    hi, hl = ref_level(f, "hi", int(p["bo_window"]), int(c["min_history"]))
    lo, ll = ref_level(f, "lo", int(p["bd_window"]), int(c["min_history"]))
    if hi is not None and f["close"] > hi:
        return "bo", hi, hl
    if lo is not None and f["close"] < lo:
        return "bd", lo, ll
    return None, None, ""


# ── the rule (pure: the live run and the replays share it) ──────────────────

def rule(f: dict, pos: dict, ctx: dict, p: dict, c: dict) -> dict | None:
    """One stock, one session. pos = {held, value, weight (%), sme, thesis, exit_value, sessions_since_add, pending,
    lot_inr}; ctx = {nav, sme_pct}. → {rule, action ('buy' | 'trim' | 'exit' | 'hold' | 'skip'), inr, reason} or None."""
    sig, level, label = signal(f, p, c)
    vr = f.get("vol_ratio")
    vtxt = f"volume {vr:.1f}× its 50-session median" if vr is not None else "volume n/a"
    th = pos.get("thesis") or "unknown"
    broken = th == "broken"
    if pos.get("pending"):
        return None
    if pos["held"]:
        w = pos["weight"]
        dv = pos.get("devs") or {}
        rev = pos.get("eps_rev")
        if sig == "bo":
            why = f"close ₹{f['close']:,.2f} above its {label} ₹{level:,.2f}, {vtxt}"
            spike = bool(p.get("bo_vol_max") and vr is not None and vr >= float(p["bo_vol_max"]))
            if spike and dv.get("n_pos"):
                return _add_call("A2", why + " on news: " + dv["pos"][0], float(p["step_pct"]), pos, ctx, p, c)
            if spike:
                return _add_call("A3", why + " with no known development — a half step (tested)", float(p["spike_step_pct"]),
                                 pos, ctx, p, c)
            return _add_call("A1", why + (f"; recent: {dv['pos'][0]}" if dv.get("n_pos") else ""), float(p["step_pct"]),
                             pos, ctx, p, c)
        hi20 = f.get("hi20")
        if (rev is not None and rev >= float(p["rev_min"]) and hi20 is not None and f["close"] > hi20
                and f.get("sma50") and f["close"] > f["sma50"]):
            why = (f"next-FY EPS revised {rev:+.0%} between memos, close ₹{f['close']:,.2f} over its 20-session high "
                   f"₹{hi20:,.2f} and its 50-day line")
            return _add_call("A4", why, float(p["rev_step_pct"]), pos, ctx, p, c)
        if sig == "bd":
            why = f"close ₹{f['close']:,.2f} under its {label} ₹{level:,.2f}, {vtxt}, thesis {th}"
            if vr is not None and vr >= float(c["wait_vol"]):
                return {"rule": "W1", "action": "hold", "inr": 0, "reason": why + " — a panic low, no sale on it"}
            if p.get("bd_vol_max") and (vr is None or vr >= float(p["bd_vol_max"])):
                return None                                   # between quiet and panic: no call
            if broken and (pos.get("devs") or {}).get("capital_90d"):
                why += " — but money was raised in the last 90 days (temporary, the user's rule): trim, not exit"
            elif broken:
                return {"rule": "X1", "action": "exit", "inr": round(pos["value"]), "reason": why + " — exit in full"}
            if w <= c["floor_pct"] + 1e-9:
                return {"rule": "T1", "action": "skip", "inr": 0, "reason": why + f" — already {w:.2f}%"}
            inr = pos["value"] - c["floor_pct"] / 100 * ctx["nav"]
            return {"rule": "T1", "action": "trim", "inr": round(inr), "reason": why + f" — {w:.2f}% → {c['floor_pct']:g}%"}
        return None
    # exited: re-entry
    if broken or not pos.get("exit_value"):
        return None
    vr_ok = vr is not None and vr < float(p["bo_vol_max"] or 1e9)
    r = None
    if sig == "bo" and vr_ok:
        r = ("R1", f"close ₹{f['close']:,.2f} above its {label} ₹{level:,.2f}, {vtxt}")
    else:
        hi = f.get(f"hi{c['r2_window']}")
        up = f.get("sma200") and f.get("sma50") and f["close"] > f["sma200"] and f["sma50"] > f["sma200"]
        vmax = float(p["bo_vol_max"] or 1e9)
        if hi is not None and f["close"] > hi and vr is not None and float(c["r2_vol"]) <= vr < vmax and up:
            r = ("R2", f"close ₹{f['close']:,.2f} above its {c['r2_window']}-session high ₹{hi:,.2f} on {vtxt}, "
                       f"over a rising 200-day line")
    if not r:
        return None
    if pos["sme"]:
        lot = pos.get("lot_inr") or c["sme_lot_inr"]
        if ctx["sme_pct"] + lot / ctx["nav"] * 100 > c["sme_total_pct"]:
            return {"rule": r[0], "action": "skip", "inr": 0,
                    "reason": r[1] + f" — SMEs are {ctx['sme_pct']:.1f}% of the book, limit {c['sme_total_pct']:g}%"}
        return {"rule": r[0], "action": "buy", "inr": round(lot), "reason": r[1] + " — back with one lot"}
    inr = min(float(p["reentry_frac"]) * pos["exit_value"], c["cap_pct"] / 100 * ctx["nav"])
    return {"rule": r[0], "action": "buy", "inr": round(inr),
            "reason": r[1] + f" — back with a third of the old ₹{pos['exit_value']:,.0f}"}


def _add_call(rl: str, why: str, step_pct: float, pos: dict, ctx: dict, p: dict, c: dict) -> dict:
    """The checks every add passes (thesis, insider selling, an estimate cut, cooldown, SME limits, the cap) and its size."""
    w = pos["weight"]
    dv = pos.get("devs") or {}
    rev = pos.get("eps_rev")
    skip = lambda r: {"rule": rl, "action": "skip", "inr": 0, "reason": why + " — " + r}      # noqa: E731
    if (pos.get("thesis") or "unknown") == "broken":
        return skip("thesis broken")
    if dv.get("n_neg"):
        return skip("recent selling: " + dv["neg"][0])
    if rev is not None and rev <= -float(p["rev_min"]):
        return skip(f"next-FY EPS cut {rev:+.0%} between memos")
    ssa = pos.get("sessions_since_add")
    if ssa is not None and ssa < int(p["cooldown"]):
        return skip(f"added {ssa} sessions ago")
    if pos["sme"]:
        lot = pos.get("lot_inr") or c["sme_lot_inr"]
        if w + lot / ctx["nav"] * 100 > c["sme_cap_pct"]:
            return skip(f"SME at {w:.2f}%, a lot would pass the {c['sme_cap_pct']:g}% SME cap")
        if ctx["sme_pct"] + lot / ctx["nav"] * 100 > c["sme_total_pct"]:
            return skip(f"SMEs are {ctx['sme_pct']:.1f}% of the book, limit {c['sme_total_pct']:g}%")
        return {"rule": rl, "action": "buy", "inr": round(lot), "reason": why + " — one lot"}
    room = (c["cap_pct"] - w) / 100 * ctx["nav"]
    if room <= 0.0005 * ctx["nav"]:
        return skip(f"at {w:.2f}%, cap {c['cap_pct']:g}%")
    inr = min(room, step_pct / 100 * ctx["nav"])
    return {"rule": rl, "action": "buy", "inr": round(inr),
            "reason": why + f" — {w:.2f}% → {w + inr / ctx['nav'] * 100:.2f}% of the book"}


# ── data ────────────────────────────────────────────────────────────────────

class Bars:
    def __init__(self, conn):
        self.conn, self.cache = conn, {}

    def get(self, stock):
        sid = stock["sid"]
        if sid not in self.cache:
            from .prices import adjusted_series
            try:
                self.cache[sid] = adjusted_series(self.conn, stock)
            except Exception:
                self.cache[sid] = None
        return self.cache[sid]

    def close_on(self, stock, D: str) -> float | None:
        df = self.get(stock)
        if df is None or not len(df):
            return None
        df = df[df.index <= D]
        return float(df["close"].iloc[-1]) if len(df) else None


def young(stock) -> bool:
    """A short price history means a young listing only when the company is new to the market: no BSE code, or a BSE
    code from the 544xxx series (listed from late 2025). An old BSE company that moved to NSE (FREDUN, DHABRIYA, WPIL …)
    has a short NSE history but a long past the tracker does not hold, so its "high since listing" is not a 52-week high."""
    code = str(stock["bse_code"] or "")
    return not code.isdigit() or int(code) >= 544000


def _stock(conn, sid: str):
    return conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()


def real_positions(conn) -> dict[str, float]:
    out: dict[str, float] = {}
    for h in conn.execute("SELECT sid, quantity FROM holdings WHERE quantity>0 AND sid IS NOT NULL"):
        out[h["sid"]] = out.get(h["sid"], 0.0) + float(h["quantity"] or 0)
    return out


def thesis_now(conn) -> dict[str, str]:
    try:
        return {r["sid"]: r["state"] for r in conn.execute("SELECT sid, state FROM thesis_state")}
    except sqlite3.OperationalError:
        return {}


def lot_size(conn, stock, close: float | None, c: dict) -> tuple[int | None, str]:
    """An SME's lot: yours if set; else the largest lot that divides every quantity seen (holdings, buy lots, exits)
    when it is worth ₹1 lakh+; else None (₹ sme_lot_inr is used)."""
    r = conn.execute("SELECT lot, source FROM alloc_lots WHERE sid=?", (stock["sid"],)).fetchone()
    if r:
        return int(r["lot"]), r["source"]
    qs = [int(round(q[0])) for q in conn.execute("SELECT quantity FROM holdings WHERE sid=? AND quantity>0", (stock["sid"],))]
    qs += [int(round(q[0])) for q in conn.execute("SELECT quantity FROM exits WHERE sid=? AND quantity>0", (stock["sid"],))]
    qs += _buy_lot_qty(stock)
    qs = [q for q in qs if q > 0]
    if qs and close:
        g = 0
        for q in qs:
            g = math.gcd(g, q)
        if g * close >= 100000:
            return g, "quantities held"
    return None, "unknown"


def _buy_lot_qty(stock) -> list[int]:
    import csv
    from .config import ROOT
    sym = stock["nse_symbol"] or stock["bse_symbol"] or ""
    out = []
    for f in (ROOT / "portfolio").glob("*/holdings/buy_lots_*.csv"):
        try:
            rows = [ln for ln in f.read_text().splitlines() if ln and not ln.startswith("#")]
            for r in csv.DictReader(rows):
                if (r.get("symbol") or "").strip() == sym and (r.get("trade_type") or "buy") == "buy":
                    out.append(int(float(r["quantity"])))
        except Exception:
            continue
    return out


def _sessions(conn, d0: str, d1: str) -> int:
    """Price days after d0 up to d1."""
    return conn.execute("SELECT COUNT(DISTINCT d) FROM prices WHERE d>? AND d<=?", (d0, d1)).fetchone()[0]


def _price_day(conn) -> str | None:
    r = conn.execute("SELECT MAX(d) FROM prices").fetchone()
    return r[0] if r else None


def _px1510(conn, sid: str, D: str) -> float | None:
    try:
        r = conn.execute("SELECT ltp FROM live_bars WHERE sid=? AND d=? AND hhmm<='15:10' ORDER BY hhmm DESC LIMIT 1",
                         (sid, D)).fetchone()
    except sqlite3.OperationalError:
        return None
    return float(r[0]) if r and r[0] else None


# ── the paper book ──────────────────────────────────────────────────────────

def _book(conn, book: str) -> dict[str, dict]:
    return {r["sid"]: dict(r) for r in conn.execute("SELECT * FROM alloc_book WHERE book=?", (book,))}


def _cash(conn, D: str | None = None) -> tuple[float, float]:
    r = conn.execute("SELECT COALESCE(SUM(CASE WHEN side IN ('add','buy') THEN filled_inr END),0), "
                     "COALESCE(SUM(CASE WHEN side IN ('reduce','exit') THEN filled_inr END),0) FROM alloc_orders "
                     "WHERE status='filled'" + (" AND fill_d<=?" if D else ""), ((D,) if D else ())).fetchone()
    return float(r[0]), float(r[1])


def mark(conn, bars: Bars, D: str) -> None:
    """Both books to D's close; your new real names join both at their value."""
    real = real_positions(conn)
    for book in ("agent", "frozen"):
        cur = _book(conn, book)
        for sid, b in cur.items():
            if b["state"] != "held" or b["last_d"] == D:
                continue
            st = _stock(conn, sid)
            px = bars.close_on(st, D) if st else None
            prev = bars.close_on(st, b["last_d"]) if st else None
            if px and prev:
                conn.execute("UPDATE alloc_book SET value=value*?, last_d=?, last_close=? WHERE book=? AND sid=?",
                             (px / prev, D, px, book, sid))
        for sid, q in real.items():
            if sid in cur:
                continue
            st = _stock(conn, sid)
            px = bars.close_on(st, D) if st else None
            if px:
                conn.execute("INSERT INTO alloc_book(book, sid, value, last_d, last_close, state, joined_d) "
                             "VALUES(?,?,?,?,?,'held',?)", (book, sid, q * px, D, px, D))


def fill(conn, bars: Bars, D: str, c: dict) -> int:
    """Orders decided before D fill at D's close."""
    n = 0
    book = _book(conn, "agent")
    nav = sum(b["value"] for b in book.values() if b["state"] == "held")
    for o in conn.execute("SELECT * FROM alloc_orders WHERE status='pending' AND decided_d<? ORDER BY id", (D,)).fetchall():
        st = _stock(conn, o["sid"])
        px = bars.close_on(st, D) if st else None
        if not px:
            continue
        b = book.get(o["sid"])
        cost = float(c["cost"])
        if o["side"] in ("add", "buy"):
            inr = float(o["inr"])
            if b:
                conn.execute("UPDATE alloc_book SET value=COALESCE(CASE WHEN state='held' THEN value END,0)+?, state='held', "
                             "last_d=?, last_close=?, last_add_d=? WHERE book='agent' AND sid=?",
                             (inr * (1 - cost), D, px, D, o["sid"]))
            else:
                conn.execute("INSERT INTO alloc_book(book, sid, value, last_d, last_close, state, last_add_d) "
                             "VALUES('agent',?,?,?,?,'held',?)", (o["sid"], inr * (1 - cost), D, px, D))
            nav += inr * (1 - cost)
        else:
            if not b or b["state"] != "held":
                conn.execute("UPDATE alloc_orders SET status='cancelled', note='not held' WHERE id=?", (o["id"],))
                continue
            sell = b["value"] if o["side"] == "exit" else b["value"] - c["floor_pct"] / 100 * nav
            if sell <= 0:
                conn.execute("UPDATE alloc_orders SET status='cancelled', note='already at the floor' WHERE id=?", (o["id"],))
                continue
            inr = sell * (1 - cost)
            if o["side"] == "exit":
                conn.execute("UPDATE alloc_book SET value=0, state='exited', exit_value=?, exited_on=? WHERE book='agent' "
                             "AND sid=?", (b["value"], D, o["sid"]))
            else:
                conn.execute("UPDATE alloc_book SET value=value-? WHERE book='agent' AND sid=?", (sell, o["sid"]))
            nav -= sell
        conn.execute("UPDATE alloc_orders SET status='filled', fill_d=?, fill_price=?, filled_inr=? WHERE id=?",
                     (D, px, round(inr, 2), o["id"]))
        n += 1
        book = _book(conn, "agent")
    return n


def nav_row(conn, D: str, sme: dict[str, bool]) -> dict:
    out = {}
    cin, cout = _cash(conn, D)
    for book in ("agent", "frozen"):
        held = [b for b in _book(conn, book).values() if b["state"] == "held" and b["value"] > 0]
        nav = sum(b["value"] for b in held)
        smev = sum(b["value"] for b in held if sme.get(b["sid"]))
        row = {"nav": nav, "cash_in": cin if book == "agent" else 0.0, "cash_out": cout if book == "agent" else 0.0,
               "names": len(held), "sme_pct": round(smev / nav * 100, 2) if nav else 0.0}
        conn.execute("INSERT OR REPLACE INTO alloc_nav VALUES(?,?,?,?,?,?,?)",
                     (D, book, round(nav, 2), round(row["cash_in"], 2), round(row["cash_out"], 2), row["names"], row["sme_pct"]))
        out[book] = row
    a, f = out["agent"], out["frozen"]
    out["edge"] = round(a["nav"] + a["cash_out"] - a["cash_in"] - f["nav"], 2)
    return out


# ── the pass ────────────────────────────────────────────────────────────────

def _universe(conn, c: dict, D: str) -> list[str]:
    """The agent book's names (held or exited) and your real exits of the last two years."""
    sids = set(_book(conn, "agent"))
    cut = (date.fromisoformat(D) - timedelta(days=int(c["reentry_days"]))).isoformat()
    sids |= {r[0] for r in conn.execute("SELECT DISTINCT sid FROM exits WHERE exited_on>=?", (cut,))}
    return sorted(sids)


def _real_exit_value(conn, sid: str) -> float | None:
    r = conn.execute("SELECT quantity, avg_price FROM exits WHERE sid=? ORDER BY exited_on DESC LIMIT 1", (sid,)).fetchone()
    return float(r["quantity"] * r["avg_price"]) if r and r["quantity"] and r["avg_price"] else None


def decide(conn, bars: Bars, D: str, c: dict, version: int, p: dict, at: str) -> list[dict]:
    from . import developments as _dev, ledger
    _dev.ensure(conn)
    book = _book(conn, "agent")
    held = {s: b for s, b in book.items() if b["state"] == "held" and b["value"] > 0}
    nav = sum(b["value"] for b in held.values()) or 1.0
    stocks = {s: _stock(conn, s) for s in _universe(conn, c, D)}
    stocks = {s: st for s, st in stocks.items() if st}
    sme = {s: bool(st["is_sme"]) for s, st in stocks.items()}
    sme_pct = sum(b["value"] for s, b in held.items() if sme.get(s)) / nav * 100
    th = thesis_now(conn)
    pending = {r[0] for r in conn.execute("SELECT sid FROM alloc_orders WHERE status='pending'")}
    ctx = {"nav": nav, "sme_pct": sme_pct}
    out = []
    for sid, st in stocks.items():
        f = features(bars.get(st), D)
        if f is None:
            continue
        f["young"] = young(st)
        b = book.get(sid)
        is_held = sid in held
        pos = {"held": is_held, "value": b["value"] if is_held else 0.0, "weight": (b["value"] / nav * 100) if is_held else 0.0,
               "sme": sme[sid], "thesis": th.get(sid), "pending": sid in pending,
               "sessions_since_add": _sessions(conn, b["last_add_d"], D) if b and b.get("last_add_d") else None,
               "exit_value": (b or {}).get("exit_value") or (None if is_held else _real_exit_value(conn, sid))}
        if sme[sid]:
            lot, _src = lot_size(conn, st, f["close"], c)
            pos["lot_inr"] = lot * f["close"] if lot else None
        pos["devs"] = _dev.summary(conn, sid, D)
        er = _dev.eps_revision(conn, sid, D)
        pos["eps_rev"] = er["rev"] if er and er["memo_now"] >= (date.fromisoformat(D) - timedelta(days=28)).isoformat() else None
        r = rule(f, pos, ctx, p, c)
        sig = signal(f, p, c)[0]
        pid = None
        if r and r["action"] != "skip":
            side = SIDE[r["rule"]]
            ev = {"rule": r["rule"], "reason": r["reason"], "mode": c["mode"], "params_version": version,
                  "weight": round(pos["weight"], 3), "inr": r["inr"], "thesis": pos["thesis"], "sme": sme[sid],
                  "devs": pos["devs"], "eps_rev": pos["eps_rev"],
                  "features": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()}}
            if ledger.record(conn, sid=sid, agent=AGENT, side=side, d=D, ref_price=f["close"], setup=f"alloc_{r['rule']}",
                             held=is_held, horizon_days=int(c["horizon"]), evidence=ev):
                pid = conn.execute("SELECT id FROM proposals WHERE sid=? AND d=? AND agent=? AND side=?",
                                   (sid, D, AGENT, side)).fetchone()[0]
            if r["action"] in ("buy", "trim", "exit"):
                conn.execute("INSERT OR IGNORE INTO alloc_orders(decided_d, sid, rule, side, inr) VALUES(?,?,?,?,?)",
                             (D, sid, r["rule"], side, r["inr"]))
                if r["action"] == "buy":                    # the SME / cap room is used by this order
                    ctx["sme_pct"] += (r["inr"] / nav * 100) if sme[sid] else 0.0
        conn.execute(
            "INSERT OR REPLACE INTO alloc_daily(sid, d, at, held, sme, sessions, close, vol_ratio, cloc, sma50, sma200, "
            "hi60, hi120, hi250, lo60, lo120, lo250, hi_all, lo_all, px_1510, thesis, weight, value, signal, rule, action, "
            "inr, reason, proposal_id, params_version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, D, at, int(is_held), int(sme[sid]), f["sessions"], f["close"], f["vol_ratio"], f["cloc"], f["sma50"],
             f["sma200"], f["hi60"], f["hi120"], f["hi250"], f["lo60"], f["lo120"], f["lo250"], f["hi_all"], f["lo_all"],
             _px1510(conn, sid, D), pos["thesis"], round(pos["weight"], 4), round(pos["value"], 2), sig,
             r["rule"] if r else None, r["action"] if r else None, r["inr"] if r else None, r["reason"] if r else None,
             pid, version))
        conn.execute("UPDATE alloc_daily SET hi20=?, lo20=?, devs=?, eps_rev=? WHERE sid=? AND d=?",
                     (f["hi20"], f["lo20"], json.dumps(pos["devs"], ensure_ascii=False), pos["eps_rev"], sid, D))
        if r:
            out.append({"sid": sid, "name": st["name"], **r, "weight": pos["weight"], "sme": sme[sid], "thesis": pos["thesis"]})
    return out


def snapshot_real(conn, bars: Bars, D: str) -> None:
    for sid, q in real_positions(conn).items():
        st = _stock(conn, sid)
        px = bars.close_on(st, D) if st else None
        conn.execute("INSERT OR REPLACE INTO alloc_real VALUES(?,?,?,?)", (D, sid, q, round(q * px, 2) if px else None))


def counted(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT d FROM alloc_nav WHERE book='agent' ORDER BY d")]


def run(conn: sqlite3.Connection, settings: dict | None = None, force: bool = False) -> dict:
    """Once a session, after its close: mark the books, fill yesterday's orders, decide today's, report."""
    c = cfg(settings)
    ensure(conn)
    D = _price_day(conn)
    if not D or (not force and kv_get(conn, "alloc_day") == D):
        return {"skipped": f"done for {D}"}
    at = now_ist().isoformat(timespec="seconds")
    bars = Bars(conn)
    version, p = params(conn, c)
    if not conn.execute("SELECT 1 FROM alloc_params").fetchone():
        conn.execute("INSERT INTO alloc_params VALUES(1,?,?,?,?)", (D, json.dumps(p), "the back-tested start", at))
    mark(conn, bars, D)
    filled = fill(conn, bars, D, c)
    calls = decide(conn, bars, D, c, version, p, at)
    snapshot_real(conn, bars, D)
    sme = {r["sid"]: bool(r["is_sme"]) for r in conn.execute("SELECT sid, is_sme FROM stocks")}
    nav = nav_row(conn, D, sme)
    kv_set(conn, "alloc_day", D)
    n = len(counted(conn))
    path = write_day(conn, D, calls, nav, n, version, c)
    out = {"d": D, "session": n, "calls": sum(1 for x in calls if x["action"] != "skip"),
           "skips": sum(1 for x in calls if x["action"] == "skip"), "filled": filled, "edge": nav["edge"], "report": str(path)}
    if n in [int(x) for x in c["checkpoints"]] and kv_get(conn, f"alloc_checkpoint_{n}") is None:
        out["checkpoint"] = checkpoint(conn, n, settings)
    if n == int(c["final"]) and kv_get(conn, "alloc_final") is None:
        out["final"] = final(conn, settings)
    return out


# ── reports ─────────────────────────────────────────────────────────────────

def _inr(x: float) -> str:
    return f"₹{x / 1e5:,.2f} L" if abs(x) < 1e7 else f"₹{x / 1e7:,.2f} Cr"


def write_day(conn, D: str, calls: list[dict], nav: dict, n: int, version: int, c: dict) -> Path:
    a, f = nav["agent"], nav["frozen"]
    L = [f"# Allocation agent — {D} (paper session {n} of {c['final']}, rules v{version}, {c['mode']})", "",
         f"Paper book {_inr(a['nav'])} ({a['names']} names, SMEs {a['sme_pct']:.1f}%), frozen book {_inr(f['nav'])}. "
         f"New money in {_inr(a['cash_in'])}, taken out {_inr(a['cash_out'])}. Edge vs frozen: {_inr(nav['edge'])}.", "",
         "Orders fill at the next session's close. Nothing is placed for real.", ""]
    acts = [x for x in calls if x["action"] not in ("skip",)]
    skips = [x for x in calls if x["action"] == "skip"]
    order = {"X1": 0, "T1": 1, "A2": 2, "A1": 3, "A4": 4, "A3": 5, "R1": 6, "R2": 7, "W1": 8}
    L += ["## Calls", ""] + ([f"- **{x['rule']} {x['action']}** {x['name']} ({x['sid']})"
                              + (f" {_inr(x['inr'])}" if x["inr"] else "") + f": {x['reason']}"
                              for x in sorted(acts, key=lambda x: (order.get(x['rule'], 9), x['sid']))] or ["- none"])
    if skips:
        L += ["", "## Signals a limit stopped (scored later, to test the limits)", ""]
        L += [f"- {x['rule']} {x['name']} ({x['sid']}): {x['reason']}" for x in sorted(skips, key=lambda x: x["sid"])]
    path = OUT_DIR / f"day-{D}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n")
    return path


# ── learning ────────────────────────────────────────────────────────────────

def replay(conn, p: dict, c: dict, days: list[str]) -> dict:
    """The paper book over the stored sessions under parameter set p: day-0 names at their day-0 value, the stored
    features and thesis states, fills at the next stored close. Returns the edge vs frozen and the edge without its
    best stock."""
    if not days:
        return {"edge": 0.0, "edge_ex_best": 0.0, "trades": 0}
    rows: dict[str, dict[str, dict]] = {}
    for r in conn.execute("SELECT * FROM alloc_daily WHERE d>=? AND d<=?", (days[0], days[-1])):
        rows.setdefault(r["d"], {})[r["sid"]] = dict(r)
    d0 = rows.get(days[0], {})
    val = {s: r["value"] for s, r in d0.items() if r["held"] and r["value"]}
    frozen = dict(val)
    exit_v = {s: _real_exit_value(conn, s) for s, r in d0.items() if not r["held"]}
    last_add: dict[str, int] = {}
    pnl: dict[str, float] = {}
    pending: dict[str, dict] = {}
    trades = 0
    cost = float(c["cost"])
    for i, D in enumerate(days):
        today = rows.get(D, {})
        if i > 0:
            prev = rows.get(days[i - 1], {})
            for book in (val, frozen):
                for s in list(book):
                    if s in today and s in prev and prev[s]["close"]:
                        book[s] *= today[s]["close"] / prev[s]["close"]
            nav = sum(val.values()) or 1.0
            for s, o in list(pending.items()):
                if s not in today:
                    continue
                if o["action"] == "buy":
                    val[s] = val.get(s, 0.0) + o["inr"] * (1 - cost)
                    pnl[s] = pnl.get(s, 0.0) - o["inr"]
                    last_add[s] = i
                else:
                    sell = val.get(s, 0.0) if o["action"] == "exit" else val.get(s, 0.0) - c["floor_pct"] / 100 * nav
                    if sell > 0:
                        val[s] -= sell
                        pnl[s] = pnl.get(s, 0.0) + sell * (1 - cost)
                        if o["action"] == "exit":
                            exit_v[s] = sell
                            del val[s]
                trades += 1
                del pending[s]
        nav = sum(val.values()) or 1.0
        sme_pct = sum(v for s, v in val.items() if today.get(s, {}).get("sme")) / nav * 100
        ctx = {"nav": nav, "sme_pct": sme_pct}
        for s, r in today.items():
            f = {k: r[k] for k in ("close", "sessions", "vol_ratio", "cloc", "sma50", "sma200", "hi20", "hi60", "hi120",
                                   "hi250", "lo20", "lo60", "lo120", "lo250", "hi_all", "lo_all")}
            held = s in val and val[s] > 0
            pos = {"held": held, "value": val.get(s, 0.0), "weight": val.get(s, 0.0) / nav * 100, "sme": bool(r["sme"]),
                   "thesis": r["thesis"], "pending": s in pending,
                   "sessions_since_add": (i - last_add[s]) if s in last_add else None,
                   "exit_value": exit_v.get(s), "lot_inr": None, "devs": json.loads(r["devs"]) if r["devs"] else {},
                   "eps_rev": r["eps_rev"]}
            x = rule(f, pos, ctx, p, c)
            if x and x["action"] in ("buy", "trim", "exit"):
                pending[s] = x
                if x["action"] == "buy" and r["sme"]:
                    ctx["sme_pct"] += x["inr"] / nav * 100
    # per-stock edge: agent value + cash − frozen value
    names = set(val) | set(frozen) | set(pnl)
    per = {s: val.get(s, 0.0) + pnl.get(s, 0.0) - frozen.get(s, 0.0) for s in names}
    edge = sum(per.values())
    best = max(per.values(), default=0.0)
    return {"edge": round(edge, 2), "edge_ex_best": round(edge - max(best, 0.0), 2), "trades": trades}


def candidates(p: dict) -> list[tuple[str, dict]]:
    """One change at a time from the live set."""
    out = []
    for k, vals in (("step_pct", (0.5, 2.0)), ("cooldown", (0, 20)), ("bo_window", (120,)), ("bd_window", (120,)),
                    ("bo_vol_max", (2.0, 5.0)), ("bd_vol_max", (2.0, None)), ("spike_step_pct", (0.0, 1.0)),
                    ("rev_step_pct", (0.0, 1.0)), ("rev_min", (0.2,))):
        for v in vals:
            if p.get(k) != v:
                out.append((f"{k}={v}", p | {k: v}))
    return out


def checkpoint(conn, n: int, settings: dict | None = None, dry_run: bool = False) -> dict:
    """After counted session n: each one-step change of the signal parameters is run on the 23-month back-test and on
    the stored paper sessions. A change is adopted (paper book only, from the next session) when the back-test gains
    adopt_min_pp over the live set without beating adopt_beat_slack fewer books, AND the paper replay is at least as
    good as the live set's with and without its best stock. At most one change per checkpoint."""
    from . import allocation_backtest as bt
    c = cfg(settings)
    ensure(conn)
    version, p = params(conn, c)
    days = counted(conn)[:n]
    fixed = {"cap_pct": c["cap_pct"], "floor_pct": c["floor_pct"]}
    cands = candidates(p)
    try:
        rows = bt.grid([p | fixed] + [q | fixed for _, q in cands])
        bt_err = None
    except Exception as exc:                      # no panel on this machine: the back-test leg cannot pass
        rows, bt_err = None, f"{exc.__class__.__name__}: {exc}"[:200]
    live_fw = replay(conn, p, c, days)
    table = []
    for i, (label, q) in enumerate(cands):
        fw = replay(conn, q, c, days)
        b = rows[i + 2] if rows else None          # rows[0] = buy & hold, rows[1] = the live set
        cur = rows[1] if rows else None
        ok_bt = bool(b and b["excess_med"] >= cur["excess_med"] + c["adopt_min_pp"]
                     and b["beat_pct"] >= cur["beat_pct"] - c["adopt_beat_slack"])
        ok_fw = fw["edge"] >= live_fw["edge"] and fw["edge_ex_best"] >= live_fw["edge_ex_best"]
        table.append({"change": label, "params": q, "bt": b, "fw": fw, "passes": ok_bt and ok_fw})
    passing = sorted([t for t in table if t["passes"]], key=lambda t: -t["bt"]["excess_med"])
    chosen = passing[0] if passing else None
    at = now_ist().isoformat(timespec="seconds")
    if chosen and not dry_run:
        conn.execute("INSERT INTO alloc_params VALUES(?,?,?,?,?)",
                     (version + 1, at[:10], json.dumps(chosen["params"]),
                      f"checkpoint {n}: {chosen['change']} — back-test {chosen['bt']['excess_med']:+.1f} pp vs "
                      f"{rows[1]['excess_med']:+.1f}; paper replay {_inr(chosen['fw']['edge'])} vs {_inr(live_fw['edge'])}", at))
    L = [f"# Allocation agent — checkpoint {n} ({at[:10]}, after {len(days)} paper sessions)", "",
         f"Live set v{version}: {json.dumps(p)}", ""]
    if rows:
        L += [f"Back-test: buy & hold {rows[0]['ret_med']:+.1f}%, live set {rows[1]['ret_med']:+.1f}% "
              f"({rows[1]['excess_med']:+.1f} pp, {rows[1]['beat_pct']:.0f}% of books).",
              f"Paper replay of the live set over {len(days)} sessions: edge {_inr(live_fw['edge'])}, "
              f"without its best stock {_inr(live_fw['edge_ex_best'])}, {live_fw['trades']} fills.", ""]
    else:
        L += [f"Back-test unavailable ({bt_err}) — nothing can be adopted.", ""]
    L += ["| change | back-test vs B&H | books beaten | paper edge | ex best | passes |", "|---|---:|---:|---:|---:|---|"]
    for t in table:
        b = t["bt"]
        L.append(f"| {t['change']} | {b['excess_med']:+.1f} pp | {b['beat_pct']:.0f}% | {_inr(t['fw']['edge'])} | "
                 f"{_inr(t['fw']['edge_ex_best'])} | {'yes' if t['passes'] else 'no'} |" if b else
                 f"| {t['change']} | n/a | n/a | {_inr(t['fw']['edge'])} | {_inr(t['fw']['edge_ex_best'])} | no |")
    L += ["", f"**Decision:** {'adopted ' + chosen['change'] + ' from the next session (paper book only)' if chosen else 'no change'}"
          + (" (dry run)" if dry_run else ""), ""]
    L += calls_summary(conn, days)
    path = OUT_DIR / f"checkpoint-{n}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n")
    if not dry_run:
        kv_set(conn, f"alloc_checkpoint_{n}", {"at": at, "adopted": chosen["change"] if chosen else None})
    return {"n": n, "adopted": chosen["change"] if chosen else None, "report": str(path)}


def calls_summary(conn, days: list[str]) -> list[str]:
    """Each rule's calls and skips with their scored outcomes, the thesis split on breakdowns, and your own trades."""
    if not days:
        return []
    L = ["## Calls by rule (ledger outcomes: vs the median tracked stock)", "",
         "| rule | calls | scored at 5 | median vs market +5 | scored at 20 | median vs market +20 | right at 20 |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    import statistics as stt
    for rl in RULES:
        ps = conn.execute("SELECT id, side FROM proposals WHERE agent=? AND setup=? AND d>=? AND d<=?",
                          (AGENT, f"alloc_{rl}", days[0], days[-1])).fetchall()
        o5 = [r[0] for r in conn.execute(
            f"SELECT vs_universe_pct FROM outcomes WHERE horizon=5 AND vs_universe_pct IS NOT NULL AND proposal_id IN "
            f"({','.join(str(p['id']) for p in ps) or 0})")]
        o20 = conn.execute(
            f"SELECT vs_universe_pct, hit FROM outcomes WHERE horizon=20 AND vs_universe_pct IS NOT NULL AND proposal_id IN "
            f"({','.join(str(p['id']) for p in ps) or 0})").fetchall()
        L.append(f"| {rl} | {len(ps)} | {len(o5)} | {stt.median(o5):+.1f}% |" if o5 else f"| {rl} | {len(ps)} | 0 | – |")
        L[-1] += (f" {len(o20)} | {stt.median([r[0] for r in o20]):+.1f}% | {sum(r[1] for r in o20)}/{len(o20)} |"
                  if o20 else " 0 | – | – |")
    # breakdowns by thesis — the split the back-test could not test
    L += ["", "## Breakdowns by thesis state (close-to-latest-close, every breakdown session, acted or not)", ""]
    last = days[-1]
    for th in ("intact", "weakening", "broken", "unknown"):
        xs = []
        for r in conn.execute("SELECT a.sid, a.close FROM alloc_daily a WHERE a.signal='bd' AND a.held=1 AND a.d>=? AND a.d<? "
                              "AND COALESCE(a.thesis,'unknown')=?", (days[0], last, th)):
            e = conn.execute("SELECT close FROM alloc_daily WHERE sid=? AND d=?", (r["sid"], last)).fetchone()
            if e and r["close"]:
                xs.append(e["close"] / r["close"] - 1)
        L.append(f"- {th}: {len(xs)} sessions, median {stt.median(xs) * 100:+.1f}% since" if xs else f"- {th}: none")
    # your trades vs the agent's calls
    L += ["", "## Your real trades vs the agent", ""]
    moves = []
    for i in range(1, len(days)):
        a = {r["sid"]: r["quantity"] for r in conn.execute("SELECT sid, quantity FROM alloc_real WHERE d=?", (days[i - 1],))}
        b = {r["sid"]: r["quantity"] for r in conn.execute("SELECT sid, quantity FROM alloc_real WHERE d=?", (days[i],))}
        for s in set(a) | set(b):
            dq = b.get(s, 0) - a.get(s, 0)
            if abs(dq) > 0:
                call = conn.execute("SELECT rule, action FROM alloc_daily WHERE sid=? AND d>=? AND d<=? AND rule IS NOT NULL "
                                    "ORDER BY d DESC LIMIT 1", (s, days[max(0, i - 3)], days[i])).fetchone()
                moves.append(f"- {days[i]} {s}: you {'bought' if dq > 0 else 'sold'} {abs(dq):,.0f}; agent "
                             + (f"{call['rule']} {call['action']}" if call else "no call in the 3 sessions before"))
    L += moves or ["- no changes in your holdings"]
    return L


def final(conn, settings: dict | None = None) -> dict:
    c = cfg(settings)
    days = counted(conn)
    nav = conn.execute("SELECT * FROM alloc_nav WHERE d=? ORDER BY book", (days[-1],)).fetchall()
    nv = {r["book"]: r for r in nav}
    a, f = nv["agent"], nv["frozen"]
    edge = a["nav"] + a["cash_out"] - a["cash_in"] - f["nav"]
    hist = conn.execute("SELECT version, from_d, reason FROM alloc_params ORDER BY version").fetchall()
    L = [f"# Allocation agent — {len(days)}-session paper run ({days[0]} – {days[-1]})", "",
         f"Paper book {_inr(a['nav'])}, frozen {_inr(f['nav'])}; new money {_inr(a['cash_in'])}, out {_inr(a['cash_out'])}; "
         f"edge {_inr(edge)} ({edge / max(a['cash_in'], 1) * 100:+.1f}% on the new money).", "",
         "## Rule versions", ""] + [f"- v{h['version']} from {h['from_d']}: {h['reason']}" for h in hist] + [""]
    L += calls_summary(conn, days)
    L += ["", "Switching anything on for real is your call; this report decides nothing by itself."]
    path = OUT_DIR / "final.md"
    path.write_text("\n".join(L) + "\n")
    kv_set(conn, "alloc_final", {"at": now_ist().isoformat(timespec="seconds"), "edge": round(edge)})
    return {"report": str(path), "edge": round(edge)}


# ── CLI ─────────────────────────────────────────────────────────────────────

def show(conn, D: str | None = None) -> None:
    ensure(conn)
    D = D or kv_get(conn, "alloc_day")
    if not D:
        print("no run yet")
        return
    for r in conn.execute("SELECT * FROM alloc_daily WHERE d=? AND rule IS NOT NULL ORDER BY action, sid", (D,)):
        print(f"{r['rule']} {r['action']:5s} {r['sid']:12s} w={r['weight']:.2f}% {r['reason']}")
    for r in conn.execute("SELECT * FROM alloc_nav WHERE d=?", (D,)):
        print(f"{r['book']:6s} nav {_inr(r['nav'])} in {_inr(r['cash_in'])} out {_inr(r['cash_out'])} "
              f"names {r['names']} SME {r['sme_pct']:.1f}%")


def main(argv: list[str] | None = None) -> int:
    from .config import load_settings
    from .db import session
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "show"
    settings = load_settings()
    with session() as conn:
        if cmd == "show":
            show(conn, argv[argv.index("--d") + 1] if "--d" in argv else None)
        elif cmd == "run":
            print(run(conn, settings, force="--force" in argv))
        elif cmd == "checkpoint":
            print(checkpoint(conn, int(argv[1]), settings, dry_run="--dry-run" in argv))
        elif cmd == "final":
            print(final(conn, settings))
        elif cmd == "lot":
            ensure(conn)
            conn.execute("INSERT OR REPLACE INTO alloc_lots VALUES(?,?,?,?)",
                         (argv[1], int(argv[2]), "yours", now_ist().isoformat(timespec="seconds")))
            print(f"{argv[1]}: lot {argv[2]}")
        else:
            print(__doc__)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
