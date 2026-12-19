"""
Breakouts — the first days of a move in a stock you follow but hardly own (not held, or under 0.5% of the portfolio),
on Today under the intraday paper test, so a recovery or a momentum run is seen on its first day, not its fifth.

The signal (daily bars, NSE main board EQ; every input known at that day's close):
  ignition   close +5% or more, traded value 5× its 50-session median and ₹5 cr+ on the day, ₹0.5 cr+ a day before
             (20-session median), the close in the upper half of the day's range, not already up more than 15% in
             the 20 sessions before
  breakout   the close above the highest high of the previous 120 sessions (labelled with how far back the last
             higher high was: "11-month high", "52-week high", "highest in the record")
Then, day by day, the stage of the latest breakout (within 10 sessions):
  breakout   today is the day
  pullback   the first down close within 5 sessions, still at or above the breakout day's midpoint — the back-test's
             pullback entry
  holding    above the breakout day's midpoint
  extended   15%+ over the breakout close — don't chase, wait for a down day that holds the midpoint
  weak       under the midpoint, above the breakout day's low
  failed     a close under the breakout day's low — the idea is off

Why (back-test, breakouts_backtest(): NSE main board Jan 2024 – Dec 2026, 0.35% round-trip costs; numbers from the
run of 19 Dec 2026, refreshed into tracker/breakouts_stats.json):
  - in the stocks you follow (held / watched / exited / in your notes) a breakout returned +2.9% on average 20
    sessions after its close (median +1.1%, 56% won, n≈310); the recovery kind — over the 120-day high, still under
    the 52-week high — +3.8% (median +2.1%, 60% won, n≈90);
  - the same breakout in stocks nobody here follows lost money (−0.4%, 42% won, n≈1,500): the pattern alone has no
    edge — it is a timing trigger for a business you already rate;
  - plain volume spikes (no breakout) lost in every group; buying at the next open did worse than at the breakout
    close; the first-pullback entry was about the same as the close, with a higher median;
  - the day after a breakout is not a day trade: open → close averaged −0.1% (42% won) in followed stocks, and a buy
    on the next red day returned −0.1% by the following close. The money was in the 10–20 session hold.
  The followed list is today's (stocks added because they rose are in it), so the levels are flattered; 2025 was
  negative in every group — the breadth card's regime matters.

Live: the intraday reader (5-minute readings of every NSE stock) checks after each reading whether a followed stock
under 0.5% is up 5%+ on 5× its usual volume pace and over its 120-day high, adds a "Breaking out" alert (pushed as a
notification) and shows it on the card — the breakout close was a better entry than the next open.

    refresh(conn, key) / get(conn, latest)    the card (kv `breakouts`), rebuilt by the signals job
    live_alerts(conn, ts)                     the reader's call after each reading
    python -m tracker breakouts [--backtest]  the card as text / the back-test → tracker/breakouts_stats.json

Decision support, not an order.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .db import add_event, kv_get, kv_set
from .util import now_ist

KV, KV_LEVELS = "breakouts", "breakouts_levels"
VERSION = 1                        # bump when the payload changes, so the cached card is rebuilt
STATS_PATH = Path(__file__).resolve().parent / "breakouts_stats.json"
WEIGHT_CAP = 0.005                 # "hardly own": under 0.5% of the portfolio
MOVE, VOL_X, DAY_TURN, BASE_TURN, CLV, RUN_UP, WINDOW = 0.05, 5.0, 5e7, 0.5e7, 0.5, 0.15, 120
NEAR = 0.98                        # a breakout: the day's high over the 120-session high, the close within 2% of it
SHOW_FOR = 10                      # sessions a breakout stays on the card
PULLBACK_IN = 5                    # the first down close within this many sessions is the pullback entry
EXTENDED = 0.15
COST = 0.0035                      # delivery round trip with slippage
INTRADAY_COST = 0.0012
STAGE_ORDER = ("breakout", "pullback", "holding", "extended", "weak", "failed")
FIELDS = ("open", "high", "low", "close", "volume", "turnover", "series")


# ── the panel and the signal (shared with the back-test) ─────────────────────────────────────────────────────

def panel() -> dict[str, pd.DataFrame]:
    from swing import data as sd
    p = sd.build()
    return {k: p[k] for k in FIELDS}


def frames(p: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    O, H, L, C, T, S = (p[k] for k in ("open", "high", "low", "close", "turnover", "series"))
    pc = C.shift(1)
    tmed = T.rolling(50, min_periods=30).median().shift(1)
    t20 = T.rolling(20, min_periods=15).median().shift(1)
    hi = H.rolling(WINDOW, min_periods=int(WINDOW * 0.6)).max().shift(1)
    hi250 = H.rolling(250, min_periods=150).max().shift(1)
    clv = (C - L) / (H - L).replace(0, np.nan)
    tx = T / tmed
    ign = ((C / pc - 1 >= MOVE) & (tx >= VOL_X) & (T >= DAY_TURN) & (t20 >= BASE_TURN) & S.eq("EQ") & (clv >= CLV)
           & (pc / C.shift(21) - 1 <= RUN_UP))
    brk = ign & (H > hi) & (C >= NEAR * hi)
    return {"O": O, "H": H, "L": L, "C": C, "T": T, "tx": tx, "hi": hi, "hi250": hi250, "ign": ign, "brk": brk,
            "spike": ign & ~brk}


def first_pullback(C: np.ndarray, H0: float, L0: float, i0: int, t: int) -> int | None:
    """Index of the first down close in sessions i0+1 … i0+PULLBACK_IN (up to t) if it holds the breakout day's
    midpoint, else None (also None when that first down close lost the midpoint)."""
    mid = (H0 + L0) / 2
    for k in range(i0 + 1, min(i0 + PULLBACK_IN, t) + 1):
        if C[k] < C[k - 1]:
            return k if C[k] >= mid else None
    return None


def stage(C: np.ndarray, H0: float, L0: float, i0: int, t: int) -> str:
    """The latest breakout's stage at session t (C: one stock's closes, i0: the breakout session)."""
    if t == i0:
        return "breakout"
    if np.nanmin(C[i0 + 1:t + 1]) < L0:
        return "failed"
    if first_pullback(C, H0, L0, i0, t) == t:
        return "pullback"
    if C[t] >= C[i0] * (1 + EXTENDED):
        return "extended"
    return "holding" if C[t] >= (H0 + L0) / 2 else "weak"


def since_label(H: np.ndarray, idx: pd.DatetimeIndex, i0: int, px: float) -> tuple[str, str | None]:
    """How far back the last high at or above px was, before session i0: ("11-month high", "2026-01-13")."""
    j = np.where(np.nan_to_num(H[:i0], nan=-1) >= px)[0]
    if not len(j):
        return f"highest since {idx[0].strftime('%b %Y')} (all data)", None
    then, now = idx[j[-1]], idx[i0]
    months = (now.year - then.year) * 12 + now.month - then.month - (now.day < then.day)
    if months >= 12:
        return f"{months // 12}-year high" if months % 12 < 2 else f"{months}-month high", then.date().isoformat()
    return (f"{months}-month high" if months >= 2 else f"{(now - then).days}-day high"), then.date().isoformat()


# ── who you follow, and how much of it you own ─────────────────────────────────────────────────────────────────

def followed(conn: sqlite3.Connection) -> dict[str, dict]:
    """NSE symbol -> {sid, name, who, weight}: held, watched, exited, in notes, or once held in an account."""
    val: dict[str, float] = {}
    sold: set[str] = set()
    for r in conn.execute("SELECT sid, quantity, last_price FROM holdings WHERE sid IS NOT NULL"):
        if (r[1] or 0) > 0:
            val[r[0]] = val.get(r[0], 0.0) + r[1] * (r[2] or 0)
        else:
            sold.add(r[0])
    total = sum(val.values()) or 1.0
    out = {}
    for s in conn.execute("SELECT sid, nse_symbol, name, in_portfolio, in_watchlist, in_notes, exited_on, is_sme "
                          "FROM stocks WHERE nse_symbol IS NOT NULL"):
        sid = s["sid"]
        w = val.get(sid, 0.0) / total
        who = ("held" if w > 0 else "watch" if s["in_watchlist"] else "exited" if s["exited_on"] or sid in sold
               else "notes" if s["in_notes"] else None)
        if who and not s["is_sme"]:
            out[s["nse_symbol"]] = {"sid": sid, "name": s["name"], "who": who, "weight": round(w, 5),
                                    "exited_on": s["exited_on"]}
    return out


def _value(conn: sqlite3.Connection, sid: str, close: float) -> dict | None:
    """The latest valuation memo's base case (EPS × multiple) against the close."""
    from .valuation import _num
    r = conn.execute("SELECT memo FROM valuations WHERE sid=? ORDER BY created_at DESC, id DESC LIMIT 1", (sid,)).fetchone()
    if not r:
        return None
    try:
        base = (json.loads(r[0]).get("valuation") or {}).get("base") or {}
    except (TypeError, ValueError, AttributeError):
        return None
    eps, mult = _num(base.get("eps")), _num(base.get("multiple"))
    if not (eps and mult and eps > 0 and close):
        return None
    up = eps * mult / close - 1
    if not -0.5 < up < 1.5:                           # a memo whose EPS is in other units (XPROINDIA −73%)
        return None
    return {"fy": base.get("fy"), "price": round(eps * mult, 1), "upside_pct": round(up * 100, 1)}


# ── the card ─────────────────────────────────────────────────────────────────────────────────────────────────

def _plan(st: str, r: dict) -> str:
    mid, low = r["mid"], r["low0"]
    if r["kind"] == "spike" and st not in ("failed", "extended"):
        if r["hi120"] is None:
            return f"A spike in a young listing (under 72 sessions) — no edge in the back-test by itself. Off under ₹{low:,.2f}."
        return (f"A spike from lower down ({r['under_hi120_pct']:+.0f}% vs the 120-day high ₹{r['hi120']:,.2f}) — no edge "
                f"in the back-test by itself; it becomes a breakout over ₹{r['hi120']:,.2f}. Off under ₹{low:,.2f}.")
    return {
        "breakout": f"Day 1. The back-test bought at this close; or wait for the first down day that holds ₹{mid:,.2f}.",
        "pullback": f"First pullback, holding the breakout — the back-test's pullback entry (this close). Off under ₹{low:,.2f}.",
        "holding": f"Holding above the breakout day's midpoint ₹{mid:,.2f}; a down day that holds it is the entry.",
        "extended": f"{r['since_pct']:+.0f}% over the breakout close — don't chase; wait for a down day holding ₹{mid:,.2f}.",
        "weak": f"Lost half the breakout day (under ₹{mid:,.2f}); off under ₹{low:,.2f}.",
        "failed": f"Closed under the breakout day's low ₹{low:,.2f} — the idea is off.",
    }[st]


def scan(conn: sqlite3.Connection, p: dict | None = None, day: str | None = None) -> dict:
    p = p or panel()
    F = frames(p)
    C, H, L, T = F["C"], F["H"], F["L"], F["T"]
    idx = C.index
    t = len(idx) - 1 if not day else int(idx.searchsorted(pd.Timestamp(day), side="right")) - 1
    as_of = idx[t].date().isoformat()
    fol = followed(conn)
    brk, spk = F["brk"].values, F["spike"].values
    lo = max(0, t - SHOW_FOR + 1)
    rows, spikes, wide = [], [], []
    for j in np.where((brk | spk)[lo:t + 1].any(axis=0))[0]:
        sym = C.columns[j]
        f = fol.get(sym)
        if f and f["weight"] >= WEIGHT_CAP:
            continue
        kb = np.where(brk[lo:t + 1, j])[0] + lo
        if not len(kb) and not f:
            continue                                  # a spike in a stock nobody here follows: noise
        kind = "breakout" if len(kb) else "spike"
        hits = kb if len(kb) else np.where(spk[lo:t + 1, j])[0] + lo
        i0 = int(hits[-1])
        c = C.iloc[:, j].values
        h0, l0, c0 = float(H.iat[i0, j]), float(L.iat[i0, j]), float(c[i0])
        st = stage(c, h0, l0, i0, t)
        label, then = since_label(H.iloc[:, j].values, idx, i0, h0)
        hi0 = float(F["hi"].iat[i0, j])
        r = {"sym": sym, "kind": kind, "stage": st, "day_n": t - i0 + 1, "d0": idx[i0].date().isoformat(),
             "close": round(float(c[t]), 2), "chg_pct": round((c[t] / c[t - 1] - 1) * 100, 2) if t else None,
             "d0_move_pct": round((c0 / c[i0 - 1] - 1) * 100, 1), "vol_x": round(float(F["tx"].iat[i0, j]), 1),
             "turn_cr": round(float(T.iat[i0, j]) / 1e7, 1), "c0": round(c0, 2), "mid": round((h0 + l0) / 2, 2),
             "low0": round(l0, 2), "since_pct": round((c[t] / c0 - 1) * 100, 1), "level": label, "level_since": then,
             "hi120": round(hi0, 2) if hi0 == hi0 else None,
             "under_hi120_pct": round((c0 / hi0 - 1) * 100, 1) if hi0 == hi0 else None,
             "high52": bool(h0 > F["hi250"].iat[i0, j]), "ignitions_10d": int(((brk | spk)[lo:t + 1, j]).sum())}
        r["plan"] = _plan(st, r)
        if f:
            r.update(sid=f["sid"], name=f["name"], who=f["who"], weight_pct=round(f["weight"] * 100, 2),
                     exited_on=f["exited_on"], value=_value(conn, f["sid"], r["close"]))
            (rows if kind == "breakout" else spikes).append(r)
        elif st in ("breakout", "pullback"):
            r["name"] = sym
            wide.append(r)
    key = lambda r: (STAGE_ORDER.index(r["stage"]), r["day_n"], -r["vol_x"])
    rows.sort(key=key)
    spikes.sort(key=key)
    wide.sort(key=lambda r: (STAGE_ORDER.index(r["stage"]), -r["turn_cr"]))
    return {"as_of": as_of, "rows": rows, "spikes": spikes, "wide": wide[:12], "wide_n": len(wide), "record": record(F, fol, t),
            "evidence": evidence(), "rule": {"move_pct": MOVE * 100, "vol_x": VOL_X, "window": WINDOW,
                                              "weight_cap_pct": WEIGHT_CAP * 100, "show_for": SHOW_FOR},
            "made_at": now_ist().isoformat(timespec="seconds"), "v": VERSION}


def record(F: dict, fol: dict, t: int, back: int = 70, k: int = 10) -> dict:
    """The recent track record: breakouts in followed stocks 10–70 sessions ago, k sessions after their close."""
    cols = [j for j, s in enumerate(F["C"].columns) if s in fol]
    C = F["C"].values
    brk = F["brk"].values
    rets = []
    for i in range(max(0, t - back), t - k + 1):
        for j in cols:
            if brk[i, j] and C[i + k, j] == C[i + k, j]:
                rets.append(C[i + k, j] / C[i, j] - 1 - COST)
    if not rets:
        return {"n": 0, "sessions": back, "k": k}
    a = np.array(rets)
    return {"n": len(a), "sessions": back, "k": k, "mean_pct": round(a.mean() * 100, 1),
            "median_pct": round(float(np.median(a)) * 100, 1), "won_pct": round((a > 0).mean() * 100)}


def evidence() -> dict | None:
    try:
        return json.loads(STATS_PATH.read_text())
    except (OSError, ValueError):
        return None


def levels(F: dict, t: int) -> dict:
    """Per liquid EQ stock, what the live check needs as of the close at t (inclusive): the 120- / 250-session high,
    the 50-session median volume, the close and the 20-session run-up."""
    C, H, V = F["C"], F["H"], F["V"]
    hi = H.iloc[max(0, t - WINDOW + 1):t + 1].max()
    hi250 = H.iloc[max(0, t - 249):t + 1].max()
    vmed = V.iloc[max(0, t - 49):t + 1].median()
    t20 = F["T"].iloc[max(0, t - 19):t + 1].median()
    close = C.iloc[t]
    run = close / C.iloc[max(0, t - 20)] - 1
    ok = F["S"].iloc[t].eq("EQ") & (t20 >= BASE_TURN) & close.notna() & hi.notna() & vmed.notna() & run.notna()
    out = {}
    for sym in ok.index[ok.values]:
        out[sym] = [round(float(hi[sym]), 2), round(float(hi250[sym]) if np.isfinite(hi250[sym]) else 0.0, 2),
                    round(float(vmed[sym])), round(float(close[sym]), 2), round(float(run[sym]), 4)]
    return out


def refresh(conn: sqlite3.Connection, key: str | None = None, p: dict | None = None) -> dict:
    p = p or panel()
    card = {**scan(conn, p), "key": key}
    F = frames(p)
    F.update(V=p["volume"], S=p["series"])
    t = len(F["C"].index) - 1
    kv_set(conn, KV, card)
    kv_set(conn, KV_LEVELS, {"as_of": card["as_of"], "levels": levels(F, t)})
    _close_events(conn, card)
    conn.commit()
    return {"as_of": card["as_of"], "rows": len(card["rows"]),
            "stages": {s: sum(r["stage"] == s for r in card["rows"]) for s in STAGE_ORDER if any(r["stage"] == s for r in card["rows"])}}


def _close_events(conn: sqlite3.Connection, card: dict) -> None:
    """After the close: an alert for a breakout day (unless the live alert came first) and for a first pullback."""
    for r in card["rows"]:
        if r["stage"] not in ("breakout", "pullback"):
            continue
        fresh = r["d0"] == card["as_of"] if r["stage"] == "breakout" else True
        if r["stage"] == "breakout":
            live = conn.execute("SELECT 1 FROM events WHERE dedupe=?", (f"breakout_live:{r['sid']}:{r['d0']}",)).fetchone()
            sev, title = ("medium" if live else "high"), f"Breakout: +{r['d0_move_pct']:.0f}% on {r['vol_x']:.0f}× volume, {r['level']}"
            dd = f"breakout:{r['sid']}:{r['d0']}"
        else:
            sev, title = "high", f"Breakout day {r['day_n']}: first pullback holding (breakout {r['d0']}, {r['level']})"
            dd = f"breakout_pullback:{r['sid']}:{r['d0']}"
        add_event(conn, sid=r["sid"], ts=f"{card['as_of']}T15:30:00+05:30", kind="technical",
                  type="breakout" if r["stage"] == "breakout" else "breakout_pullback", severity=sev, title=title,
                  detail=r["plan"], dedupe=dd, source="breakouts", data={k: r[k] for k in ("close", "c0", "mid", "low0", "vol_x")},
                  backfill=not fresh or _stale(card["as_of"]))


def _stale(as_of: str) -> bool:
    return (now_ist().date() - date.fromisoformat(as_of)).days > 4


def get(conn: sqlite3.Connection, latest: str | None) -> dict:
    c = kv_get(conn, KV)
    if not c or c.get("key") != latest or c.get("v") != VERSION:
        refresh(conn, latest)
        c = kv_get(conn, KV) or {}
    return {**c, "live": live(conn, c)}


# ── live ─────────────────────────────────────────────────────────────────────────────────────────────────────

def _reading(conn: sqlite3.Connection, after: str) -> tuple[str, str, list] | None:
    try:
        r = conn.execute("SELECT d, MAX(hhmm) FROM intraday_wide WHERE d = (SELECT MAX(d) FROM intraday_wide) "
                         "AND COALESCE(kind,'tick') <> 'fine'").fetchone()
    except sqlite3.OperationalError:
        return None
    if not r or not r[0] or r[0] <= after:
        return None
    rows = conn.execute("SELECT sym, ltp, prev_close, volume FROM intraday_wide WHERE d=? AND hhmm=?", (r[0], r[1])).fetchall()
    return r[0], r[1], rows


def breaking(conn: sqlite3.Connection, d: str, hh: str, rows: list, lv: dict, fol: dict) -> list[dict]:
    """Stocks at this reading up MOVE+ on VOL_X× their usual volume pace and over their 120-session high."""
    ex = {r[0] for r in conn.execute("SELECT code FROM corp_actions WHERE exch='NSE' AND ex_date=? AND factor IS NOT NULL", (d,))}
    m = int(hh[:2]) * 60 + int(hh[3:5])
    frac = max((m - 555) / 375, 0.05)
    out = []
    for sym, ltp, pc, vol in rows:
        x = lv.get(sym)
        if not x or not ltp or not pc or sym in ex:
            continue
        hi, hi250, vmed, close, run = x
        mv = ltp / pc - 1
        pace = (vol or 0) / max(vmed, 1) / frac
        if mv >= MOVE and pace >= VOL_X and ltp > hi and run <= RUN_UP:
            f = fol.get(sym)
            if f and f["weight"] >= WEIGHT_CAP:
                continue
            out.append({"sym": sym, "ltp": ltp, "move_pct": round(mv * 100, 1), "pace": round(pace, 1), "hi": hi,
                        "high52": ltp > hi250, **({"sid": f["sid"], "name": f["name"], "who": f["who"],
                                                    "weight_pct": round(f["weight"] * 100, 2)} if f else {})})
    out.sort(key=lambda r: -r["pace"])
    return out


def live(conn: sqlite3.Connection, card: dict) -> dict | None:
    """During the session: stocks breaking out at the latest 5-minute reading, and the card's rows' moves today."""
    rd = _reading(conn, card.get("as_of") or "")
    if not rd:
        return None
    d, hh, rows = rd
    lv = (kv_get(conn, KV_LEVELS) or {}).get("levels") or {}
    fol = followed(conn)
    now = breaking(conn, d, hh, rows, lv, fol)
    px = {r[0]: (r[1], r[2]) for r in rows}
    moves = {r["sym"]: round((px[r["sym"]][0] / px[r["sym"]][1] - 1) * 100, 2)
             for r in card.get("rows", []) if r["sym"] in px and px[r["sym"]][1]}
    return {"d": d, "hhmm": hh, "rows": [r for r in now if r.get("sid")], "wide": [r for r in now if not r.get("sid")][:8],
            "moves": moves}


def live_alerts(conn: sqlite3.Connection, ts: str) -> int:
    """The reader's call after each reading: a pushed alert for each followed stock (under 0.5%) breaking out now."""
    lv = kv_get(conn, KV_LEVELS) or {}
    rd = _reading(conn, lv.get("as_of") or "")
    if not rd or rd[0] != ts[:10]:
        return 0
    d, hh, rows = rd
    n = 0
    for r in breaking(conn, d, hh, rows, lv.get("levels") or {}, followed(conn)):
        if not r.get("sid"):
            continue
        title = (f"Breaking out at {hh}: +{r['move_pct']:.1f}% on {r['pace']:.0f}× its volume pace, over its "
                 f"{'52-week' if r['high52'] else '120-day'} high ₹{r['hi']:,.2f}")
        detail = ("Not held or under 0.5% of the portfolio. In the back-test the breakout close was a better entry "
                  "than the next open; the day after was no day trade — the gain came over 10–20 sessions.")
        n += bool(add_event(conn, sid=r["sid"], ts=ts, kind="technical", type="breakout_live", severity="high",
                            title=title, detail=detail, dedupe=f"breakout_live:{r['sid']}:{d}", source="breakouts",
                            data={"ltp": r["ltp"], "move_pct": r["move_pct"], "pace": r["pace"], "hi": r["hi"]}))
    return n


# ── back-test ────────────────────────────────────────────────────────────────────────────────────────────────

def backtest(conn: sqlite3.Connection, p: dict | None = None) -> dict:
    """Every breakout since Jan 2024 (52-week high known), held 5 / 10 / 20 sessions from three entries, in the
    stocks you follow (today's list) and in the rest; the day after as a day trade; any liquid stock as the base."""
    p = p or panel()
    F = frames(p)
    C, O, H, L = (F[k].values for k in ("C", "O", "H", "L"))
    n = len(C)
    known = np.array([s in followed(conn) for s in F["C"].columns])
    brk = (F["brk"] & F["hi250"].notna()).values
    spike = (F["spike"] & F["hi250"].notna()).values
    above52 = (F["H"] > F["hi250"]).values
    years = F["C"].index.year.values
    groups = {"followed": brk & known, "followed_recovery": brk & known & ~above52, "followed_high52": brk & known & above52,
              "not_followed": brk & ~known, "followed_spike": spike & known, "not_followed_spike": spike & ~known}
    out: dict = {"made": now_ist().date().isoformat(), "from": F["C"].index[0].date().isoformat(),
                 "to": F["C"].index[-1].date().isoformat(), "cost_pct": COST * 100, "groups": {}}

    def summ(a) -> dict:
        a = np.asarray(a, dtype=float)
        a = a[np.isfinite(a)]
        if not len(a):
            return {"n": 0}
        return {"n": int(len(a)), "mean_pct": round(a.mean() * 100, 2), "median_pct": round(float(np.median(a)) * 100, 2),
                "won_pct": round((a > 0).mean() * 100)}

    for g, m in groups.items():
        res = {"close": {5: [], 10: [], 20: []}, "next_open": {5: [], 10: [], 20: []}, "pullback": {5: [], 10: [], 20: []}}
        yr: dict[int, list] = {}
        d1oc, d1lim = [], []
        for i, j in zip(*np.where(m)):
            pb = first_pullback(C[:, j], H[i, j], L[i, j], i, min(n - 1, i + PULLBACK_IN))
            for k in (5, 10, 20):
                if i + k < n:
                    res["close"][k].append(C[i + k, j] / C[i, j] - 1 - COST)
                if i + 1 + k < n:
                    res["next_open"][k].append(C[i + 1 + k, j] / O[i + 1, j] - 1 - COST)
                if pb is not None and pb + k < n:
                    res["pullback"][k].append(C[pb + k, j] / C[pb, j] - 1 - COST)
            if i + 20 < n:
                yr.setdefault(int(years[i]), []).append(C[i + 20, j] / C[i, j] - 1 - COST)
            if i + 1 < n:
                d1oc.append(C[i + 1, j] / O[i + 1, j] - 1 - INTRADAY_COST)
                if L[i + 1, j] <= C[i, j]:
                    d1lim.append(C[i + 1, j] / min(C[i, j], O[i + 1, j]) - 1 - INTRADAY_COST)
        out["groups"][g] = {e: {str(k): summ(v) for k, v in hz.items()} for e, hz in res.items()}
        out["groups"][g]["by_year_close_20"] = {str(y): summ(v) for y, v in sorted(yr.items())}
        out["groups"][g]["day_after"] = {"open_to_close": summ(d1oc), "limit_at_breakout_close": summ(d1lim)}
    liq = (F["T"].rolling(20, min_periods=15).median().shift(1) >= BASE_TURN).values & (p["series"].values == "EQ")
    fw = (F["C"].shift(-20) / F["C"] - 1).values
    out["base_any_liquid_20"] = summ(fw[liq & np.isfinite(fw)] - COST)
    STATS_PATH.write_text(json.dumps(out, indent=1))
    return out


def _main(argv: list[str]) -> int:
    from .db import session
    with session() as conn:
        if "--backtest" in argv:
            b = backtest(conn)
            for g, v in b["groups"].items():
                print(g, "close 20:", v["close"]["20"], "pullback 20:", v["pullback"]["20"], "next open 20:", v["next_open"]["20"])
                print("   day after:", v["day_after"], "by year:", v["by_year_close_20"])
            print("any liquid stock, 20 sessions:", b["base_any_liquid_20"])
            return 0
        from .technicals import latest_trading_day
        latest = latest_trading_day(conn)
        print(refresh(conn, latest.isoformat() if latest else None))
        c = kv_get(conn, KV)
        for r in c["rows"]:
            print(f"{r['sym']:12s} {r['who']:7s} {r['weight_pct']:5.2f}%  {r['stage']:9s} day {r['day_n']:2d}  "
                  f"₹{r['close']:>9,.2f} ({r['chg_pct']:+.1f}%)  breakout {r['d0']} +{r['d0_move_pct']}% {r['vol_x']}×  {r['level']}")
        print(f"{c['wide_n']} in stocks you don't follow:", ", ".join(f"{r['sym']} ({r['stage']})" for r in c["wide"]))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_main(sys.argv[1:]))
