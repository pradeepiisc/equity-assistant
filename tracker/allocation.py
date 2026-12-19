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

Run 2 (the user's ask, 19 Dec 2026: "price action AND the company's latest updates", 30 sessions, a milestone check
with the user every 10). Added from data/tracker/evals/rotation-backtest-2026-12-18.md (every liquid NSE small cap,
Jan 2024 – Nov 2026, and the user's own 5,559 decisions); "support" = a promoter's market purchase in 90 days
(developments) or the latest quarter's PAT +25% and revenue +15% YoY (results XBRL):
  X2 exit      held, 30%+ under its 52-week high, no support → sell all (two a session at most, the deepest first);
               bouncing 20%+ off its 20-day low is the better price, not a reason to stay: such bounces beat the
               median small cap 40% of the time over 60 sessions — with promoter buying 54%, growing results 59%.
  H2 hold      the same, or a T1 breakdown, with support → kept (scored as a hold).
  T2 trim      held, ran 25%+ in a month and now reversing (10%+ off its 10-day high, under its 10-day line), no
               support → sell a third. Runs still going are never trimmed (with growing results 71% kept beating it).
  A5 add       held, within 15% of its 52-week high, 0–25% over its 50-day line, not up 25%+ in a month unless
               supported → a half step (three a session at most, supported first): the user's adds near highs beat
               his other names by +6.8% over 60 sessions.
  E1 enter     a watchlist / notes name with the A5 profile and ₹10 lakh+ median turnover → one step (two a session at
               most), not while the breadth card says Hold cash (the user's entries there: −0.2% at 20 sessions).
Then the company review: each order goes to gpt-4.1 with the company's latest updates (results, guidance, orders,
promoter / insider trades, filings and news of the last 60–90 days), the last 15 sessions' prices, the rule and its
base rates, and the user's feedback; it answers follow / reduce / skip with a reason (figures checked against the
prompt). Three books: "agent" follows the review, "rules" the rules alone, "frozen" never trades — so the run shows
what the company reading adds. Milestones after sessions 10, 20 and 30 (milestone-N.md, a macOS notification): the
books, each rule's and the review's record, the agent's own feedback, and the user's (`feedback`), which every later
review reads. Parameters change only after a milestone discussion (auto_adopt off).

    python -m tracker.allocation show [--d YYYY-MM-DD]      # today's calls, the paper book vs frozen
    python -m tracker.allocation run [--force]
    python -m tracker.allocation checkpoint N [--dry-run]   # N = 10, 20 (or 30 = the final report)
    python -m tracker.allocation lot SID N                  # an SME's lot size, when the guess is wrong
    python -m tracker.allocation feedback "text"            # your feedback (read by every later review)
    python -m tracker.allocation milestone N                # write milestone N's report now
    python -m tracker.allocation restart LABEL              # archive the run (tables *_LABEL, reports alloc/LABEL/)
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
AGENT_RULES = "alloc_rules"           # the rules-only book's calls, scored beside the reviewed ones
BOOKS = ("agent", "rules", "frozen")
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
    "checkpoints": [10, 20], "final": 30, "milestones": [10, 20, 30],
    "auto_adopt": False,               # run 2: parameters change only after a milestone discussion
    # run 2 (rotation back-test, 19 Dec 2026)
    "deep_pct": 0.30, "max_x2": 2, "run_pct": 0.25, "rev10_pct": 0.10, "trim_frac": 1 / 3,
    "a5_hi": 0.15, "a5_x50_max": 0.25, "a5_step_pct": 0.5, "max_a5": 3,
    "e1_step_pct": 1.0, "max_e1": 2, "e1_min_turnover": 10e5,
    "review": True, "review_per_day": 30, "promoter_days": 90,
    "adopt_min_pp": 1.0,               # the back-test must gain this much over the live set …
    "adopt_beat_slack": 2.0,           # … without beating fewer books by more than this …
}
WINDOWS = (20, 60, 120, 250)
SIDE = {"A1": "add", "A2": "add", "A3": "add", "A4": "add", "A5": "add", "T1": "reduce", "T2": "reduce", "X1": "exit",
        "X2": "exit", "W1": "hold", "H2": "hold", "R1": "buy", "R2": "buy", "E1": "buy"}
RULES = ("A1", "A2", "A3", "A4", "A5", "T1", "T2", "X1", "X2", "W1", "H2", "R1", "R2", "E1")
BASE_RATES = {     # what the back-tests say about each situation (60 sessions unless said; vs the median small cap)
    "A1": "a 52-week high on ordinary volume beat the median small cap by +7.0% over 120 sessions, 60% of the time",
    "A2": "a 52-week high on a volume spike with news: the add is a full step",
    "A3": "a volume-spike 52-week high with no known development: a half step (tested)",
    "A4": "an estimate upgrade with the price confirming: a half step",
    "A5": "the owner's own adds to names within 15% of their 52-week high beat his other names by +6.8% (54% of the time)",
    "T1": "quiet 52-week lows: −4.5% over 120 sessions, 41% beat the market",
    "T2": "after a 25%+ month, a run that reverses (10%+ off its 10-day high, under its 10-day line) beat the median 44% of the time "
          "(median −4.7%); runs still going with growing results beat it 71% of the time",
    "X1": "the thesis analyst reads the story as broken",
    "X2": "30%+ under the 52-week high and bouncing: beat the median 40% of the time (median −4.7%); with promoter buying 54%, with "
          "growing results 59%; generic announcements (orders, monthly updates) made no difference",
    "R1": "a re-entry on a new 52-week high", "R2": "60-session highs in an uptrend on 1.5–3× volume: +6.2% at 120 sessions",
    "E1": "the owner's new entries within 15% of the high: +5.2%; after a 25%+ month −2.8% (31% beat); opened while breadth said Hold "
          "cash −0.2% at 20 sessions",
}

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
        inr REAL,                      -- a buy's amount; a sale's amount is set at the fill (to the floor, all, or frac)
        fill_d TEXT, fill_price REAL, filled_inr REAL, status TEXT DEFAULT 'pending', note TEXT,
        book TEXT NOT NULL DEFAULT 'agent', frac REAL,
        UNIQUE (decided_d, sid, book))""",
    """CREATE TABLE IF NOT EXISTS alloc_nav (
        d TEXT NOT NULL, book TEXT NOT NULL, nav REAL, cash_in REAL, cash_out REAL, names INTEGER, sme_pct REAL,
        PRIMARY KEY (d, book))""",
    """CREATE TABLE IF NOT EXISTS alloc_real (
        d TEXT NOT NULL, sid TEXT NOT NULL, quantity REAL, value REAL, PRIMARY KEY (d, sid))""",
    """CREATE TABLE IF NOT EXISTS alloc_params (
        version INTEGER PRIMARY KEY, from_d TEXT, params TEXT, reason TEXT, made_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS alloc_lots (sid TEXT PRIMARY KEY, lot INTEGER, source TEXT, set_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS alloc_feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, session INTEGER,
        who TEXT, text TEXT)""",
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key and key in _READY:                     # an in-memory database ('') is never cached
        return
    for q in DDL:
        conn.execute(q)
    have = {r[1] for r in conn.execute("PRAGMA table_info(alloc_daily)")}
    for col, typ in (("hi20", "REAL"), ("lo20", "REAL"), ("devs", "TEXT"), ("eps_rev", "REAL"), ("hi10", "REAL"),
                     ("sma10", "REAL"), ("r20", "REAL"), ("run", "REAL"), ("up20", "REAL"), ("support", "TEXT"),
                     ("rules_rule", "TEXT"), ("rules_action", "TEXT"), ("rules_inr", "REAL"), ("review", "TEXT")):
        if col not in have:
            conn.execute(f"ALTER TABLE alloc_daily ADD COLUMN {col} {typ}")
    have = {r[1] for r in conn.execute("PRAGMA table_info(alloc_orders)")}
    for col, typ in (("book", "TEXT NOT NULL DEFAULT 'agent'"), ("frac", "REAL")):
        if col not in have:                       # run 1's table: restart() rebuilds it with the (day, stock, book) key
            conn.execute(f"ALTER TABLE alloc_orders ADD COLUMN {col} {typ}")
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
    out["hi10"] = float(np.nanmax(c[-10:])) if n >= 10 else None            # closes, today included (run 2)
    out["sma10"] = float(np.nanmean(c[-10:])) if n >= 10 else None
    out["r20"] = float(close / c[-21] - 1) if n >= 21 and c[-21] else None
    out["run"] = float(np.nanmax(c[-10:]) / c[-31] - 1) if n >= 31 and c[-31] else None   # a month's run to the recent top
    out["up20"] = float(close / np.nanmin(c[-20:]) - 1) if n >= 20 else None
    if "turnover" in df:
        t = df["turnover"].astype(float).to_numpy()[-20:]
        t = t[np.isfinite(t)]
        out["to20"] = float(np.median(t)) if len(t) >= 10 else None
    return out


def support(conn, sid: str, D: str, days: int = 90) -> dict:
    """What stands behind a stock at D's close: a promoter's market purchase in `days`, or the latest quarter's PAT +25%
    and revenue +15% YoY. {'promoter': text|None, 'results': text|None, 'any': bool}."""
    from .zones import _q_yoy
    lo = (date.fromisoformat(D) - timedelta(days=days)).isoformat()
    pr = None
    try:
        r = conn.execute("SELECT d, text FROM developments WHERE sid=? AND kind='insider' AND direction>0 AND d>? AND d<=? "
                         "AND (text LIKE 'Promoter%' OR text LIKE '%romoter group%') ORDER BY d DESC LIMIT 1",
                         (sid, lo, D)).fetchone()
        pr = f"{r['d']} {r['text'][:150]}" if r else None
    except sqlite3.OperationalError:
        pass
    q = _q_yoy(conn, sid)
    rs = None
    if q and q.get("pat_yoy") is not None and q.get("rev_yoy") is not None and q["pat_yoy"] > 0.25 and q["rev_yoy"] > 0.15:
        rs = f"quarter to {q['period_end']}: PAT {q['pat_yoy']:+.0%}, revenue {q['rev_yoy']:+.0%} YoY"
    return {"promoter": pr, "results": rs, "any": bool(pr or rs)}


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
    sup = pos.get("support")             # None = not known (replays of stored sessions): the run-2 rules stay off
    sup_txt = "; ".join(x for x in ((sup or {}).get("promoter"), (sup or {}).get("results")) if x)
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
            if sup and sup.get("any"):
                return {"rule": "H2", "action": "hold", "inr": 0, "reason": why + f" — kept: {sup_txt}"}
            if w <= c["floor_pct"] + 1e-9:
                return {"rule": "T1", "action": "skip", "inr": 0, "reason": why + f" — already {w:.2f}%"}
            inr = pos["value"] - c["floor_pct"] / 100 * ctx["nav"]
            return {"rule": "T1", "action": "trim", "inr": round(inr), "reason": why + f" — {w:.2f}% → {c['floor_pct']:g}%"}
        if sup is None or f.get("r20") is None:
            return None
        hi = f.get("hi250") or (f.get("hi_all") if f.get("young") else None)
        depth = f["close"] / max(hi, f["close"]) - 1 if hi else None
        if depth is not None and depth <= -float(c["deep_pct"]):
            why = f"close ₹{f['close']:,.2f} is {depth:.0%} under its 52-week high ₹{hi:,.2f}"
            if sup.get("any"):
                return {"rule": "H2", "action": "hold", "inr": 0, "reason": why + f" — kept: {sup_txt}"}
            bounce = f.get("up20") is not None and f["up20"] >= 0.20
            return {"rule": "X2", "action": "exit", "inr": round(pos["value"]), "depth": depth,
                    "reason": why + ", no promoter buying and no results growth"
                    + (f" — up {f['up20']:.0%} from its 20-day low: sell into the bounce" if bounce else " — exit in full")}
        run_, hi10, sma10 = f.get("run"), f.get("hi10"), f.get("sma10")
        if (run_ is not None and run_ >= float(c["run_pct"]) and hi10 and sma10
                and f["close"] <= hi10 * (1 - float(c["rev10_pct"])) and f["close"] < sma10):
            why = (f"ran {run_:+.0%} in a month to ₹{hi10:,.2f}, now ₹{f['close']:,.2f} ({f['close'] / hi10 - 1:.0%}) and under "
                   f"its 10-day line ₹{sma10:,.2f}")
            if sup.get("any"):
                return {"rule": "H2", "action": "hold", "inr": 0, "reason": why + f" — kept: {sup_txt}"}
            return {"rule": "T2", "action": "trim", "inr": round(pos["value"] * float(c["trim_frac"])),
                    "frac": float(c["trim_frac"]), "reason": why + " — the run is reversing: sell a third"}
        if sig != "bd" and _strong(f, depth, sup, c):
            why = (f"{depth:.0%} from its 52-week high, {f['close'] / f['sma50'] - 1:+.0%} over its 50-day line, "
                   f"{f['r20']:+.0%} in a month" + (f"; {sup_txt}" if sup_txt else ""))
            x = _add_call("A5", why, float(c["a5_step_pct"]), pos, ctx, p, c)
            x["depth"], x["supported"] = depth, bool(sup.get("any"))
            return x
        return None
    # not held, never exited: a new name from the watchlist / notes
    if pos.get("candidate"):
        if sup is None or f.get("r20") is None or broken:
            return None
        hi = f.get("hi250") or (f.get("hi_all") if f.get("young") else None)
        depth = f["close"] / max(hi, f["close"]) - 1 if hi else None
        if depth is None or not _strong(f, depth, sup, c):
            return None
        if (f.get("to20") or 0) < float(c["e1_min_turnover"]):
            return None
        why = (f"{depth:.0%} from its 52-week high, {f['close'] / f['sma50'] - 1:+.0%} over its 50-day line, {f['r20']:+.0%} "
               "in a month" + (f"; {sup_txt}" if sup_txt else ""))
        if pos.get("regime") == -1:
            return {"rule": "E1", "action": "skip", "inr": 0, "reason": why + " — breadth says Hold cash: no new names"}
        if dv_neg := (pos.get("devs") or {}).get("n_neg"):
            return {"rule": "E1", "action": "skip", "inr": 0, "reason": why + f" — recent selling ({dv_neg})"}
        if pos["sme"]:
            lot = pos.get("lot_inr") or c["sme_lot_inr"]
            if ctx["sme_pct"] + lot / ctx["nav"] * 100 > c["sme_total_pct"]:
                return {"rule": "E1", "action": "skip", "inr": 0,
                        "reason": why + f" — SMEs are {ctx['sme_pct']:.1f}% of the book, limit {c['sme_total_pct']:g}%"}
            return {"rule": "E1", "action": "buy", "inr": round(lot), "reason": why + " — one lot", "depth": depth,
                    "supported": bool(sup.get("any"))}
        return {"rule": "E1", "action": "buy", "inr": round(float(c["e1_step_pct"]) / 100 * ctx["nav"]), "depth": depth,
                "supported": bool(sup.get("any")), "reason": why + f" — a {c['e1_step_pct']:g}% step"}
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


def _strong(f: dict, depth: float | None, sup: dict, c: dict) -> bool:
    """The A5 / E1 profile: within a5_hi of the 52-week high, 0–25% over the 50-day line, not up run_pct+ in a month
    unless something stands behind it (a run on growing results isn't chasing)."""
    if depth is None or depth <= -float(c["a5_hi"]) or not f.get("sma50"):
        return False
    x50 = f["close"] / f["sma50"] - 1
    return 0 < x50 < float(c["a5_x50_max"]) and (f["r20"] < float(c["run_pct"]) or bool(sup.get("any")))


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


def _cash(conn, D: str | None = None, book: str = "agent") -> tuple[float, float]:
    r = conn.execute("SELECT COALESCE(SUM(CASE WHEN side IN ('add','buy') THEN filled_inr END),0), "
                     "COALESCE(SUM(CASE WHEN side IN ('reduce','exit') THEN filled_inr END),0) FROM alloc_orders "
                     "WHERE status='filled' AND book=?" + (" AND fill_d<=?" if D else ""), ((book, D) if D else (book,))).fetchone()
    return float(r[0]), float(r[1])


def mark(conn, bars: Bars, D: str) -> None:
    """Both books to D's close; your new real names join both at their value."""
    real = real_positions(conn)
    for book in BOOKS:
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
    """Orders decided before D fill at D's close, each book its own."""
    return sum(_fill_book(conn, bars, D, c, bk) for bk in ("agent", "rules"))


def _fill_book(conn, bars: Bars, D: str, c: dict, name: str) -> int:
    n = 0
    book = _book(conn, name)
    nav = sum(b["value"] for b in book.values() if b["state"] == "held")
    for o in conn.execute("SELECT * FROM alloc_orders WHERE status='pending' AND decided_d<? AND book=? ORDER BY id",
                          (D, name)).fetchall():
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
                             "last_d=?, last_close=?, last_add_d=? WHERE book=? AND sid=?",
                             (inr * (1 - cost), D, px, D, name, o["sid"]))
            else:
                conn.execute("INSERT INTO alloc_book(book, sid, value, last_d, last_close, state, last_add_d, joined_d) "
                             "VALUES(?,?,?,?,?,'held',?,?)", (name, o["sid"], inr * (1 - cost), D, px, D, D))
            nav += inr * (1 - cost)
        else:
            if not b or b["state"] != "held":
                conn.execute("UPDATE alloc_orders SET status='cancelled', note='not held' WHERE id=?", (o["id"],))
                continue
            sell = (b["value"] if o["side"] == "exit" else b["value"] * float(o["frac"]) if o["frac"]
                    else b["value"] - c["floor_pct"] / 100 * nav)
            if sell <= 0:
                conn.execute("UPDATE alloc_orders SET status='cancelled', note='already at the floor' WHERE id=?", (o["id"],))
                continue
            inr = sell * (1 - cost)
            if o["side"] == "exit":
                conn.execute("UPDATE alloc_book SET value=0, state='exited', exit_value=?, exited_on=? WHERE book=? "
                             "AND sid=?", (b["value"], D, name, o["sid"]))
            else:
                conn.execute("UPDATE alloc_book SET value=value-? WHERE book=? AND sid=?", (sell, name, o["sid"]))
            nav -= sell
        conn.execute("UPDATE alloc_orders SET status='filled', fill_d=?, fill_price=?, filled_inr=? WHERE id=?",
                     (D, px, round(inr, 2), o["id"]))
        n += 1
        book = _book(conn, name)
    return n


def nav_row(conn, D: str, sme: dict[str, bool]) -> dict:
    out = {}
    for book in BOOKS:
        cin, cout = _cash(conn, D, book) if book != "frozen" else (0.0, 0.0)
        held = [b for b in _book(conn, book).values() if b["state"] == "held" and b["value"] > 0]
        nav = sum(b["value"] for b in held)
        smev = sum(b["value"] for b in held if sme.get(b["sid"]))
        row = {"nav": nav, "cash_in": cin, "cash_out": cout,
               "names": len(held), "sme_pct": round(smev / nav * 100, 2) if nav else 0.0}
        conn.execute("INSERT OR REPLACE INTO alloc_nav VALUES(?,?,?,?,?,?,?)",
                     (D, book, round(nav, 2), round(row["cash_in"], 2), round(row["cash_out"], 2), row["names"], row["sme_pct"]))
        out[book] = row
    f = out["frozen"]
    for book in ("agent", "rules"):
        a = out[book]
        out["edge" if book == "agent" else "edge_rules"] = round(a["nav"] + a["cash_out"] - a["cash_in"] - f["nav"], 2)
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


def _universe_candidates(conn) -> list[str]:
    """Watchlist / notes names: where run 2's new entries (E1) come from."""
    return [r[0] for r in conn.execute("SELECT sid FROM stocks WHERE (in_watchlist=1 OR in_notes=1) AND in_portfolio=0")]


def _regime(conn) -> int | None:
    m = kv_get(conn, "market_breadth") or {}
    return m.get("regime")


def decide(conn, bars: Bars, D: str, c: dict, version: int, p: dict, at: str, settings: dict | None = None) -> list[dict]:
    """The rules for every name (held, exited, watchlist / notes), the per-session caps, the company review of each
    order, then the orders of both books (rules: the rule; agent: the review's answer), the ledger and alloc_daily."""
    from . import developments as _dev, ledger
    _dev.ensure(conn)
    book = _book(conn, "agent")
    held = {s: b for s, b in book.items() if b["state"] == "held" and b["value"] > 0}
    nav = sum(b["value"] for b in held.values()) or 1.0
    sids = set(_universe(conn, c, D)) | set(_universe_candidates(conn))
    stocks = {s: _stock(conn, s) for s in sorted(sids)}
    stocks = {s: st for s, st in stocks.items() if st}
    sme = {s: bool(st["is_sme"]) for s, st in stocks.items()}
    sme_pct = sum(b["value"] for s, b in held.items() if sme.get(s)) / nav * 100
    th = thesis_now(conn)
    pending = {r[0] for r in conn.execute("SELECT sid FROM alloc_orders WHERE status='pending' AND book='agent'")}
    regime = _regime(conn)
    ctx = {"nav": nav, "sme_pct": sme_pct}
    rows = []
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
               "exit_value": (b or {}).get("exit_value") or (None if is_held else _real_exit_value(conn, sid)),
               "candidate": not is_held and b is None and not _real_exit_value(conn, sid), "regime": regime}
        if sme[sid]:
            lot, _src = lot_size(conn, st, f["close"], c)
            pos["lot_inr"] = lot * f["close"] if lot else None
        pos["devs"] = _dev.summary(conn, sid, D)
        er = _dev.eps_revision(conn, sid, D)
        pos["eps_rev"] = er["rev"] if er and er["memo_now"] >= (date.fromisoformat(D) - timedelta(days=28)).isoformat() else None
        pos["support"] = support(conn, sid, D, int(c["promoter_days"]))
        r = rule(f, pos, ctx, p, c)
        rows.append({"sid": sid, "st": st, "f": f, "pos": pos, "r": r})
    _caps(rows, c)
    reviews_left = _reviews_left(conn, c)
    out = []
    for x in rows:
        sid, st, f, pos, r = x["sid"], x["st"], x["f"], x["pos"], x["r"]
        fin = r
        if r and r["action"] in ("buy", "trim", "exit") and c.get("review") and settings is not None:
            if reviews_left > 0:
                fin = review(conn, settings, c, st, f, pos, r, D, bars)
                reviews_left -= 1
            else:
                fin = {**r, "review": {"decision": "follow", "reason": "no review: today's review allowance is used up"}}
        pid = None
        for agent, call in ((AGENT_RULES, r), (AGENT, fin)):
            if not call or call["action"] == "skip":
                continue
            side = SIDE[call["rule"]]
            if call["action"] == "hold" and side != "hold":
                side = "hold"                              # a sale the review skipped is scored as a hold
            ev = {"rule": call["rule"], "reason": call["reason"], "mode": c["mode"], "params_version": version,
                  "weight": round(pos["weight"], 3), "inr": call["inr"], "thesis": pos["thesis"], "sme": sme[sid],
                  "devs": pos["devs"], "eps_rev": pos["eps_rev"], "support": pos["support"], "review": call.get("review"),
                  "features": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()}}
            if ledger.record(conn, sid=sid, agent=agent, side=side, d=D, ref_price=f["close"], setup=f"alloc_{call['rule']}",
                             held=pos["held"], horizon_days=int(c["horizon"]), evidence=ev) and agent == AGENT:
                pid = conn.execute("SELECT id FROM proposals WHERE sid=? AND d=? AND agent=? AND side=?",
                                   (sid, D, AGENT, side)).fetchone()[0]
        for bk, call in (("rules", r), ("agent", fin)):
            if call and call["action"] in ("buy", "trim", "exit"):
                conn.execute("INSERT OR IGNORE INTO alloc_orders(decided_d, sid, rule, side, inr, book, frac) VALUES(?,?,?,?,?,?,?)",
                             (D, sid, call["rule"], SIDE[call["rule"]], call["inr"], bk, call.get("frac")))
        if fin and fin["action"] == "buy" and sme[sid]:
            ctx["sme_pct"] += fin["inr"] / nav * 100
        sig = signal(f, p, c)[0]
        conn.execute(
            "INSERT OR REPLACE INTO alloc_daily(sid, d, at, held, sme, sessions, close, vol_ratio, cloc, sma50, sma200, "
            "hi60, hi120, hi250, lo60, lo120, lo250, hi_all, lo_all, px_1510, thesis, weight, value, signal, rule, action, "
            "inr, reason, proposal_id, params_version) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, D, at, int(pos["held"]), int(sme[sid]), f["sessions"], f["close"], f["vol_ratio"], f["cloc"], f["sma50"],
             f["sma200"], f["hi60"], f["hi120"], f["hi250"], f["lo60"], f["lo120"], f["lo250"], f["hi_all"], f["lo_all"],
             _px1510(conn, sid, D), pos["thesis"], round(pos["weight"], 4), round(pos["value"], 2), sig,
             fin["rule"] if fin else None, fin["action"] if fin else None, fin["inr"] if fin else None,
             fin["reason"] if fin else None, pid, version))
        conn.execute("UPDATE alloc_daily SET hi20=?, lo20=?, devs=?, eps_rev=?, hi10=?, sma10=?, r20=?, run=?, up20=?, support=?, "
                     "rules_rule=?, rules_action=?, rules_inr=?, review=? WHERE sid=? AND d=?",
                     (f["hi20"], f["lo20"], json.dumps(pos["devs"], ensure_ascii=False), pos["eps_rev"], f.get("hi10"),
                      f.get("sma10"), f.get("r20"), f.get("run"), f.get("up20"), json.dumps(pos["support"], ensure_ascii=False),
                      r["rule"] if r else None, r["action"] if r else None, r["inr"] if r else None,
                      json.dumps(fin.get("review"), ensure_ascii=False) if fin and fin.get("review") else None, sid, D))
        if r or fin:
            out.append({"sid": sid, "name": st["name"], **(fin or r), "rules": r, "weight": pos["weight"], "sme": sme[sid],
                        "thesis": pos["thesis"]})
    return out


def _caps(rows: list[dict], c: dict) -> None:
    """Per session: two X2 exits (the deepest first), three A5 adds and two E1 entries (supported first, then the
    nearest to its high); the rest are skips, scored later."""
    for rl, n, key in (("X2", int(c["max_x2"]), lambda r: r.get("depth", 0)),
                       ("A5", int(c["max_a5"]), lambda r: (not r.get("supported"), -(r.get("depth") or -1))),
                       ("E1", int(c["max_e1"]), lambda r: (not r.get("supported"), -(r.get("depth") or -1)))):
        live = sorted([x for x in rows if x["r"] and x["r"]["rule"] == rl and x["r"]["action"] in ("buy", "exit")],
                      key=lambda x: key(x["r"]))
        for x in live[n:]:
            x["r"] = {**x["r"], "action": "skip", "inr": 0, "reason": x["r"]["reason"] + f" — {n} {rl} a session at most"}


def _reviews_left(conn, c: dict) -> int:
    day = now_ist().date().isoformat()
    try:
        used = conn.execute("SELECT COUNT(*) FROM llm_calls WHERE day=? AND purpose='alloc_review'", (day,)).fetchone()[0]
    except sqlite3.OperationalError:
        used = 0
    return int(c["review_per_day"]) - used


# ── the company review (run 2) ──────────────────────────────────────────────

REVIEW_PROMPT = """{role}

Today is the close of {D}. The paper book's rules propose an order for {name} ({sid}{board}){held}. Decide whether the
owner would follow it, given what the company has reported and how the price has moved.

THE PROPOSAL
- Rule {rule}: {action_text}
- Why: {why}
- What the back-tests say about this situation: {base}

PRICE ACTION (adjusted closes; volume vs its 50-session median)
{price}

THE COMPANY
{company}

LATEST UPDATES (filings, insider / promoter trades, holder changes, news — newest first)
{updates}

WHAT STANDS BEHIND IT (the back-test's tested supports)
- Promoter market purchase in 90 days: {promoter}
- Latest quarter PAT +25% and revenue +15% YoY: {results}

THE OWNER'S WAY OF WORKING
- He acts on fundamentals, not price alone: promoter buying, management guidance with the quarter's numbers, sector
  tailwinds, business updates (monthly sales, new high-margin segments), restructuring (share swaps, mergers into a
  bigger story) and sustained heavy volume.
- In the back-test, promoter money and reported profit growth changed outcomes; generic announcements (order wins,
  monthly updates, acquisitions) did not on average. Weigh specific, numbered, recent facts over headlines.
- He does not want winners trimmed while momentum continues on real news, nor recovering names sold when the
  recovery has a reason. He also accepts that a bounce with no reason usually fades.
{feedback}
ANSWER — strict JSON:
{{"decision": "follow" | "reduce" | "skip",
  "confidence": 1-5,
  "reason": "two or three sentences; cite the dated facts above that decide it; no figures that are not above",
  "watch": "one line: what would change this call"}}
"follow" = do as proposed. "reduce" = a smaller version ({reduce_text}). "skip" = no order today."""

ROLE = ("You review a paper portfolio's proposed orders for an Indian small-cap investor who holds ~150 stocks. You are "
        "careful, specific and unsentimental; you never invent facts.")


def review(conn, settings: dict, c: dict, st, f: dict, pos: dict, r: dict, D: str, bars: Bars) -> dict:
    """gpt-4.1 weighs the rule's order against the company's latest updates and the last 15 sessions. Returns the order
    the agent book takes (the same, smaller, or none) with the review attached; a failure follows the rule."""
    import hashlib
    from . import zones
    from .extract import llm_json
    sid = st["sid"]
    df = bars.get(st)
    df = df[df.index <= D].tail(16) if df is not None else None
    price = []
    if df is not None and len(df) > 1:
        vol = bars.get(st)["volume"].astype(float)
        med = vol[vol.index <= D].tail(51).iloc[:-1].median()
        prev = None
        for d, row in df.iterrows():
            if prev is not None:
                price.append(f"- {d.date().isoformat()}: ₹{row['close']:,.2f} ({row['close'] / prev - 1:+.1%}), volume "
                             + (f"{row['volume'] / med:.1f}×" if med and med > 0 else "n/a"))
            prev = row["close"]
    hi = f.get("hi250") or f.get("hi_all")
    summ = [f"{f['close'] / max(hi, f['close']) - 1:.0%} from the 52-week high ₹{hi:,.2f}" if hi else None,
            f"{f['close'] / f['sma50'] - 1:+.0%} vs the 50-day line" if f.get("sma50") else None,
            f"{f['close'] / f['sma200'] - 1:+.0%} vs the 200-day line" if f.get("sma200") else None,
            f"{f['r20']:+.0%} in 20 sessions" if f.get("r20") is not None else None,
            f"{f['up20']:+.0%} above its 20-day low" if f.get("up20") is not None else None]
    price.append("- So: " + ", ".join(x for x in summ if x))
    try:
        now = now_ist()
        lv = zones.levels(conn, sid)
        th = zones.thesis(conn, sid, lv, zones.news(conn, sid, now))
        company = zones.company_block(conn, st, lv, th, zones.position(conn, sid) if pos["held"] else None, f["close"])
    except Exception as exc:
        company = f"- (company block unavailable: {exc.__class__.__name__})"
    company += f"\n- Thesis state: {pos.get('thesis') or 'unknown'}" + (f"; weight in the paper book {pos['weight']:.2f}%" if pos["held"] else "")
    lo = (date.fromisoformat(D) - timedelta(days=60)).isoformat()
    ups = [f"- {r_['ts'][:10]} {r_['type']}: {(r_['title'] or '')[:170]}" for r_ in conn.execute(
        "SELECT ts, type, title FROM events WHERE sid=? AND ts>=? AND ts<=? AND kind NOT IN ('technical','price','note') "
        "AND type NOT IN ('routine','board_meeting','shp_filed') ORDER BY ts DESC LIMIT 14", (sid, lo, D + "T23:59"))]
    try:
        ups += [f"- {r_['d']} {r_['kind']}: {r_['text'][:170]}" for r_ in conn.execute(
            "SELECT d, kind, text FROM developments WHERE sid=? AND material=1 AND d>=? AND d<=? ORDER BY d DESC LIMIT 8",
            (sid, (date.fromisoformat(D) - timedelta(days=90)).isoformat(), D))]
    except sqlite3.OperationalError:
        pass
    fb = [r_["text"] for r_ in conn.execute("SELECT text FROM alloc_feedback ORDER BY id DESC LIMIT 6")]
    sup = pos.get("support") or {}
    act = {"exit": f"sell all (₹{r['inr']:,.0f})", "trim": (f"sell {r['frac']:.0%} (₹{r['inr']:,.0f})" if r.get("frac") else
                                                            f"sell down to {c['floor_pct']:g}% of the book (₹{r['inr']:,.0f})"),
           "buy": f"buy ₹{r['inr']:,.0f}"}[r["action"]]
    reduce_text = {"exit": "sell a third instead of all", "trim": "sell half as much", "buy": "buy half as much"}[r["action"]]
    prompt = REVIEW_PROMPT.format(
        role=ROLE, D=D, name=st["name"] or sid, sid=sid, board=", SME" if pos["sme"] else "",
        held=" — held in the paper book" if pos["held"] else " — not held", rule=r["rule"], action_text=act, why=r["reason"],
        base=BASE_RATES.get(r["rule"], "n/a"), price="\n".join(price) or "- n/a", company=company,
        updates="\n".join(ups) or "- (nothing filed in 60 days)", promoter=sup.get("promoter") or "none found",
        results=sup.get("results") or "no (or not in the results data)",
        feedback=("- The owner's feedback so far: " + " | ".join(fb) + "\n") if fb else "", reduce_text=reduce_text)
    sha = hashlib.sha256(prompt.encode()).hexdigest()[:16]
    try:
        ai = llm_json(conn, settings, prompt, purpose="alloc_review", sid=sid, cache_name=f"alloc_{sid}_{D}_{sha}",
                      max_tokens=500, system="You are a disciplined Indian small-cap investor. Output strict JSON only.")
        ai = zones.check_figures(ai, prompt)
    except Exception as exc:
        return {**r, "review": {"decision": "follow", "reason": f"review failed ({exc.__class__.__name__}): the rule stands"}}
    dec = ai.get("decision") if ai.get("decision") in ("follow", "reduce", "skip") else "follow"
    rv = {"decision": dec, "confidence": ai.get("confidence"), "reason": (ai.get("reason") or "")[:600],
          "watch": (ai.get("watch") or "")[:200], "model": settings["llm"].get("client")}
    if dec == "follow":
        return {**r, "review": rv}
    if dec == "skip":
        return {**r, "action": "hold" if r["action"] in ("exit", "trim") else "skip", "inr": 0, "frac": None,
                "reason": r["reason"] + " — review: skip", "review": rv}
    if r["action"] == "exit":
        return {**r, "action": "trim", "inr": round(r["inr"] / 3), "frac": 1 / 3, "reason": r["reason"] + " — review: a third only",
                "review": rv}
    if r["action"] == "trim":
        frac = (r.get("frac") or 1.0) / 2 if r.get("frac") else 1 / 3
        return {**r, "inr": round(pos["value"] * frac), "frac": frac, "reason": r["reason"] + " — review: half as much", "review": rv}
    if pos["sme"]:                                       # a lot can't be halved: one lot or nothing
        return {**r, "review": {**rv, "note": "an SME lot can't be halved: one lot"}}
    return {**r, "inr": round(r["inr"] / 2), "reason": r["reason"] + " — review: half as much", "review": rv}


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
    calls = decide(conn, bars, D, c, version, p, at, settings)
    snapshot_real(conn, bars, D)
    sme = {r["sid"]: bool(r["is_sme"]) for r in conn.execute("SELECT sid, is_sme FROM stocks")}
    nav = nav_row(conn, D, sme)
    kv_set(conn, "alloc_day", D)
    n = len(counted(conn))
    path = write_day(conn, D, calls, nav, n, version, c)
    out = {"d": D, "session": n, "calls": sum(1 for x in calls if x["action"] not in ("skip",)),
           "skips": sum(1 for x in calls if x["action"] == "skip"), "filled": filled, "edge": nav["edge"],
           "edge_rules": nav.get("edge_rules"), "report": str(path)}
    if n in [int(x) for x in c["checkpoints"]] and kv_get(conn, f"alloc_checkpoint_{n}") is None:
        out["checkpoint"] = checkpoint(conn, n, settings, dry_run=not c.get("auto_adopt", True))
        if not c.get("auto_adopt", True):
            kv_set(conn, f"alloc_checkpoint_{n}", {"at": at, "adopted": None, "note": "suggestions only (auto_adopt off)"})
    if n in [int(x) for x in c.get("milestones") or []] and kv_get(conn, f"alloc_milestone_{n}") is None:
        out["milestone"] = milestone(conn, n, settings)
    if n == int(c["final"]) and kv_get(conn, "alloc_final") is None:
        out["final"] = final(conn, settings)
    return out


# ── reports ─────────────────────────────────────────────────────────────────

def _inr(x: float) -> str:
    return f"₹{x / 1e5:,.2f} L" if abs(x) < 1e7 else f"₹{x / 1e7:,.2f} Cr"


def write_day(conn, D: str, calls: list[dict], nav: dict, n: int, version: int, c: dict) -> Path:
    a, f = nav["agent"], nav["frozen"]
    ru = nav.get("rules")
    L = [f"# Allocation agent — {D} (paper session {n} of {c['final']}, rules v{version}, {c['mode']})", "",
         f"Paper book (rules + company review) {_inr(a['nav'])} ({a['names']} names, SMEs {a['sme_pct']:.1f}%), frozen book "
         f"{_inr(f['nav'])}. New money in {_inr(a['cash_in'])}, taken out {_inr(a['cash_out'])}. Edge vs frozen: {_inr(nav['edge'])}"
         + (f"; the rules alone: {_inr(nav['edge_rules'])}." if ru else "."), "",
         "Orders fill at the next session's close. Nothing is placed for real.", ""]
    acts = [x for x in calls if x["action"] not in ("skip",) or (x.get("rules") or {}).get("action") not in (None, "skip")]
    skips = [x for x in calls if x["action"] == "skip" and (x.get("rules") or {}).get("action") in (None, "skip")]
    order = {"X1": 0, "X2": 1, "T1": 2, "T2": 3, "A2": 4, "A1": 5, "A4": 6, "A5": 7, "A3": 8, "E1": 9, "R1": 10, "R2": 11,
             "H2": 12, "W1": 13}

    def line(x):
        rv = x.get("review") or {}
        rl = x.get("rules") or {}
        head = f"- **{x['rule']} {x['action']}** {x['name']} ({x['sid']})" + (f" {_inr(x['inr'])}" if x["inr"] else "")
        if rv and rv.get("decision") != "follow":
            head += f" (the rules said {rl.get('action')} {_inr(rl.get('inr') or 0)})"
        out = head + f": {x['reason']}"
        if rv.get("reason"):
            out += f"\n  - review ({rv.get('decision')}, confidence {rv.get('confidence') or '–'}): {rv['reason']}" \
                   + (f" Watch: {rv['watch']}" if rv.get("watch") else "")
        return out
    L += ["## Calls", ""] + ([line(x) for x in sorted(acts, key=lambda x: (order.get(x['rule'], 99), x['sid']))] or ["- none"])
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


# ── milestones (run 2): every 10 sessions, a check with the owner ───────────

def _book_line(conn, d0: str, d1: str) -> dict:
    """Each book's edge over frozen between d0 and d1, in ₹ and as % of d0's frozen book."""
    rows = {(r["d"], r["book"]): r for r in conn.execute("SELECT * FROM alloc_nav WHERE d IN (?,?)", (d0, d1))}
    base = rows.get((d0, "frozen"))
    out = {}
    for bk in ("agent", "rules"):
        a1, f1 = rows.get((d1, bk)), rows.get((d1, "frozen"))
        a0, f0 = rows.get((d0, bk)), base
        if not (a1 and f1 and a0 and f0):
            continue
        e1 = a1["nav"] + a1["cash_out"] - a1["cash_in"] - f1["nav"]
        e0 = a0["nav"] + a0["cash_out"] - a0["cash_in"] - f0["nav"]
        out[bk] = {"edge": e1 - e0, "pct": (e1 - e0) / f0["nav"] * 100 if f0["nav"] else None}
    if base and rows.get((d1, "frozen")):
        out["frozen_ret"] = None                      # the frozen book takes in your new names, so its ₹ change isn't a return
    return out


def _review_record(conn, days: list[str]) -> dict:
    """Where the review changed the rules' order: was it right, by the latest close? A skipped / reduced sale is right
    when the stock then lagged the median name; a skipped / reduced buy when it lagged too."""
    if len(days) < 2:
        return {"n": 0, "rows": []}
    last = days[-1]
    closes = {r["sid"]: r["close"] for r in conn.execute("SELECT sid, close FROM alloc_daily WHERE d=?", (last,))}
    rows = []
    for r in conn.execute("SELECT sid, d, close, rules_rule, rules_action, action, review FROM alloc_daily WHERE d>=? AND d<? "
                          "AND review IS NOT NULL", (days[0], last)):
        rv = json.loads(r["review"] or "{}") or {}
        if rv.get("decision") not in ("reduce", "skip") or not closes.get(r["sid"]) or not r["close"]:
            continue
        mv = conn.execute("SELECT close FROM alloc_daily WHERE d=? AND held=1", (r["d"],)).fetchall()
        mv_last = conn.execute("SELECT a.close c1, b.close c0 FROM alloc_daily a JOIN alloc_daily b ON a.sid=b.sid AND b.d=? "
                               "WHERE a.d=? AND a.held=1", (r["d"], last)).fetchall()
        med = sorted(x["c1"] / x["c0"] - 1 for x in mv_last if x["c0"]) if mv_last else []
        mkt = med[len(med) // 2] if med else 0.0
        chg = closes[r["sid"]] / r["close"] - 1
        sell = r["rules_action"] in ("exit", "trim")
        right = (chg > mkt) if sell else (chg < mkt)
        rows.append({"sid": r["sid"], "d": r["d"], "rule": r["rules_rule"], "rules": r["rules_action"], "review": rv["decision"],
                     "since": chg, "market": mkt, "right": right, "reason": rv.get("reason", "")[:160]})
    return {"n": len(rows), "right": sum(x["right"] for x in rows), "rows": rows}


def _rule_record(conn, days: list[str]) -> list[dict]:
    """Each rule's orders (rules book) since the start: count, the median move to the latest close, vs the median name."""
    if len(days) < 2:
        return []
    last = days[-1]
    closes = {r["sid"]: r["close"] for r in conn.execute("SELECT sid, close FROM alloc_daily WHERE d=?", (last,))}
    out = []
    for rl in RULES:
        xs = []
        for r in conn.execute("SELECT sid, d, close FROM alloc_daily WHERE rules_rule=? AND d>=? AND d<? AND rules_action != 'skip'",
                              (rl, days[0], last)):
            if closes.get(r["sid"]) and r["close"]:
                xs.append(closes[r["sid"]] / r["close"] - 1)
        if xs:
            xs.sort()
            out.append({"rule": rl, "n": len(xs), "median": xs[len(xs) // 2], "up": sum(x > 0 for x in xs)})
    return out


def milestone(conn, n: int, settings: dict | None = None, notify: bool = True) -> dict:
    """Milestone n (10, 20, 30): the books, each rule's record, the review's record, the agent's own feedback and the
    owner's; a macOS notification asks for the check-in."""
    c = cfg(settings)
    days = counted(conn)[:n]
    if not days:
        return {"skipped": "no sessions"}
    prev = max([m for m in (c.get("milestones") or []) if m < n], default=0)
    d0 = days[prev - 1] if prev else days[0]
    books = _book_line(conn, days[0], days[-1])
    part = _book_line(conn, d0, days[-1]) if prev else books
    rr = _review_record(conn, days)
    rules = _rule_record(conn, days)
    fb = conn.execute("SELECT at, session, who, text FROM alloc_feedback ORDER BY id").fetchall()
    real = _real_return(conn, days[0], days[-1])
    L = [f"# Paper test — milestone {n} of {c['final']} ({days[0]} – {days[-1]}, {len(days)} sessions)", "",
         "Three books started as your real holdings: **agent** (rules + the company review), **rules** (the rules alone) and "
         "**frozen** (never trades). Your new real names join all three, so the edges isolate the calls.", "",
         "| | since the start | since the last milestone |", "|---|---:|---:|"]
    for bk, lab in (("agent", "Agent (rules + review) vs frozen"), ("rules", "Rules alone vs frozen")):
        a, b = books.get(bk), part.get(bk)
        L.append(f"| {lab} | {_inr(a['edge'])} ({a['pct']:+.2f}%) |" if a else f"| {lab} | – |")
        L[-1] += f" {_inr(b['edge'])} ({b['pct']:+.2f}%) |" if b else " – |"
    if real is not None:
        L.append(f"| Your real portfolio (all accounts, daily return chained) | {real:+.2f}% | |")
    L += ["", "## Each rule's orders (rules book), move to the latest close", ""]
    L += ([f"- {x['rule']}: {x['n']} orders, median {x['median']:+.1%}, {x['up']} up" for x in rules] or ["- none yet"])
    L += ["", "## The company review", ""]
    if rr["n"]:
        L.append(f"It changed {rr['n']} orders; right on {rr['right']} by the latest close (a skipped sale is right when the "
                 "stock beat the median held name, a skipped buy when it lagged).")
        L += [f"- {x['d']} {x['sid']} {x['rule']} {x['rules']} → {x['review']}: {x['since']:+.1%} vs median {x['market']:+.1%} — "
              f"{'right' if x['right'] else 'wrong'}. {x['reason']}" for x in rr["rows"][:20]]
    else:
        L.append("- It followed the rules on every order so far.")
    L += ["", "## The agent's own feedback", ""] + _self_feedback(books, part, rules, rr)
    L += ["", "## Your feedback", ""]
    L += ([f"- {r['at'][:10]} (after session {r['session']}): {r['text']}" for r in fb] or ["- none yet"])
    L += ["", "Add yours: `python -m tracker.allocation feedback \"…\"` — every later review reads it. Then bring this report to "
          "the milestone check-in; parameter changes are adopted only from that conversation (auto_adopt is off).", ""]
    L += calls_summary(conn, days)
    path = OUT_DIR / f"milestone-{n}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n")
    kv_set(conn, f"alloc_milestone_{n}", {"at": now_ist().isoformat(timespec="seconds"), "report": str(path)})
    if notify:
        try:
            from .alerts import notify_macos
            a = books.get("agent")
            notify_macos(f"Paper test milestone {n}/{c['final']}",
                         (f"Agent vs frozen {a['pct']:+.2f}%. " if a else "") + "Report: data/tracker/alloc/" + path.name)
        except Exception:
            pass
    return {"n": n, "report": str(path)}


def _self_feedback(books: dict, part: dict, rules: list[dict], rr: dict) -> list[str]:
    """Plain observations from the numbers; the check-in decides what changes."""
    L = []
    a, r = books.get("agent"), books.get("rules")
    if a and r:
        d = a["pct"] - r["pct"]
        L.append(f"- The company review {'added' if d > 0 else 'cost'} {abs(d):.2f} pp against the rules alone"
                 + (" — too early to read much into it." if abs(d) < 0.25 else "."))
    if a:
        L.append(f"- Against doing nothing the agent is {'ahead' if a['pct'] > 0 else 'behind'} by {abs(a['pct']):.2f}% of the book.")
    for x in rules:
        if x["n"] >= 3 and x["rule"] in ("X2", "T1", "T2", "X1") and x["median"] > 0.03:
            L.append(f"- {x['rule']} sold names that then rose (median {x['median']:+.1%} over {x['n']}): its sales look early.")
        if x["n"] >= 3 and x["rule"] in ("A1", "A5", "E1", "R1", "R2") and x["median"] < -0.03:
            L.append(f"- {x['rule']} bought names that then fell (median {x['median']:+.1%} over {x['n']}): its buys look late.")
    if rr["n"] >= 3:
        L.append(f"- The review was right on {rr['right']} of the {rr['n']} orders it changed.")
    return L or ["- Not enough orders yet to say anything."]


def _real_return(conn, d0: str, d1: str) -> float | None:
    try:
        rs = [r[0] for r in conn.execute("SELECT ret FROM pf_daily WHERE account='ALL' AND d>? AND d<=?", (d0, d1))]
    except sqlite3.OperationalError:
        return None
    if not rs:
        return None
    x = 1.0
    for v in rs:
        x *= 1 + (v or 0)
    return (x - 1) * 100


def add_feedback(conn, text: str, who: str = "owner") -> int:
    ensure(conn)
    n = len(counted(conn))
    conn.execute("INSERT INTO alloc_feedback(at, session, who, text) VALUES(?,?,?,?)",
                 (now_ist().isoformat(timespec="seconds"), n, who, text.strip()))
    return n


def restart(conn, label: str) -> dict:
    """Archive the run (tables copied to *_<label>, reports moved to alloc/<label>/) and start empty: the next pass is
    session 1, from your real holdings. Lots and feedback are kept."""
    import re
    import shutil
    if not re.fullmatch(r"[a-z0-9_]+", label):
        raise ValueError("label: lowercase letters, digits, _")
    out = {}
    for t in ("alloc_daily", "alloc_book", "alloc_orders", "alloc_nav", "alloc_real", "alloc_params"):
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (f"{t}_{label}",)).fetchone():
                raise ValueError(f"{t}_{label} exists already")
            conn.execute(f"CREATE TABLE {t}_{label} AS SELECT * FROM {t}")
            out[t] = conn.execute(f"SELECT COUNT(*) FROM {t}_{label}").fetchone()[0]
            conn.execute(f"DROP TABLE {t}")
    for k in [r[0] for r in conn.execute("SELECT k FROM kv WHERE k='alloc_day' OR k='alloc_final' OR k LIKE 'alloc_checkpoint_%' "
                                         "OR k LIKE 'alloc_milestone_%'")]:
        conn.execute("DELETE FROM kv WHERE k=?", (k,))
    arch = OUT_DIR / label
    arch.mkdir(parents=True, exist_ok=True)
    for fp in list(OUT_DIR.glob("*.md")):
        shutil.move(str(fp), arch / fp.name)
    _READY.clear()
    ensure(conn)
    kv_set(conn, "alloc_run", {"archived": label, "restarted_at": now_ist().isoformat(timespec="seconds")})
    return {"archived": out, "reports": str(arch)}


# ── CLI ─────────────────────────────────────────────────────────────────────

def show(conn, D: str | None = None) -> None:
    ensure(conn)
    D = D or kv_get(conn, "alloc_day")
    if not D:
        print("no run yet")
        return
    for r in conn.execute("SELECT * FROM alloc_daily WHERE d=? AND rule IS NOT NULL AND action != 'skip' ORDER BY action, sid", (D,)):
        rv = json.loads(r["review"] or "{}") or {}
        print(f"{r['rule']} {r['action']:5s} {r['sid']:12s} w={r['weight']:.2f}% {r['reason']}"
              + (f"\n      review {rv.get('decision')}: {rv.get('reason', '')}" if rv else ""))
    for r in conn.execute("SELECT * FROM alloc_nav WHERE d=?", (D,)):
        print(f"{r['book']:6s} nav {_inr(r['nav'])} in {_inr(r['cash_in'])} out {_inr(r['cash_out'])} "
              f"names {r['names']} SME {r['sme_pct']:.1f}%")
    n = len(counted(conn))
    nxt = min([m for m in cfg(None).get("milestones") or [] if m > n] or [None], key=lambda m: m or 0)
    print(f"session {n}" + (f" · next milestone after session {nxt}" if nxt else ""))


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
        elif cmd == "feedback":
            if len(argv) < 2:
                for r in conn.execute("SELECT at, session, who, text FROM alloc_feedback ORDER BY id"):
                    print(f"{r['at'][:16]} s{r['session']} {r['who']}: {r['text']}")
            else:
                n = add_feedback(conn, " ".join(argv[1:]))
                print(f"noted after session {n}; every later review reads it")
        elif cmd == "milestone":
            print(milestone(conn, int(argv[1]), settings, notify=False))
        elif cmd == "restart":
            from .jobs import tick_lock
            with tick_lock("alloc-restart") as got:
                if not got:
                    print("a tick is running — try again in a minute")
                    return 1
                print(restart(conn, argv[1]))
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
