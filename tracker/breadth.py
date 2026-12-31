"""
Market breadth of the held stocks — is the market, as your holdings see it, worth adding to, or is it time to hold cash?

Per session, over the held stocks' adjusted closes:
  green / red        stocks that closed up / down on the day (the simplest read of how the day went)
  net                (green − red) / stocks traded, −1 … +1
  above20 / above50  share of the stocks over their own DMA20 / DMA50
  basket             equal-weight index of the holdings (the day's mean return, compounded) — "your average stock"

Regime — the shaded regions on the Today card:
  above50 ≥ 60%  Deploy     most holdings in uptrends: put fresh money to work
  above50 ≤ 40%  Hold cash  most holdings below their DMA50: keep fresh money in cash
  between        Hold       mixed: add only to the strongest
A regime changes only after the new reading holds for CONFIRM sessions in a row, so a region lasts weeks, not days.

Washout: a session with ≥ 80% of the holdings red. The sharpest selling days came before the best 20-session
returns in the back-test, in the uptrend and the downtrend alike — the time to add a tranche even while holding cash.

Why this rule (back-test 16 Dec 2025 – 18 Dec 2026, 250 sessions, the 168 holdings; signal at a close, acted on at the next close):
% above DMA50 gave the longest-lasting regions (18 sessions on average) and the best return per unit of exposure
among net A/D (EMA 5/10), the McClellan oscillator, % above DMA10/20, the A/D line and the basket vs its DMA20/50.
Holding 100 / 50 / 0% of the basket in Deploy / Hold / Hold cash made +21% with a −7% worst drawdown at 48% average
exposure, against +30% and −21% fully invested (a constant 50% made +14%, −11%). Neighbouring thresholds (30–40 /
55–65%, 1–3 sessions) gave +15–22%, all with a −7% drawdown. Washout days (19) were followed by +7.9% over 20
sessions against +2.4% on any day. Short-term breadth (DMA20, net A/D) mean-reverts over 20 sessions, which is
why it marks washouts rather than regimes. The holdings are today's — bought because they rose — so absolute returns
are flattered; compare the regimes, not the levels. backtest() re-runs this on the latest 12 months every evening,
also on your real portfolio (portfolio_history.py: what you actually held each day).

The card's top panel is your real money, not this basket: portfolio_history.lines() — your chained daily return, the
same stocks equal-weight, "if you'd stopped trading" from the start of the range, and Smallcap 250.

    python -m tracker breadth [--grid]     # the back-test (and the threshold grid) on the current holdings
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from . import prices
from .db import kv_get, kv_set
from .util import now_ist

KV = "market_breadth"
VERSION = 5                       # bump when the payload changes, so the cached card is rebuilt
LO, HI, CONFIRM = 0.40, 0.60, 2
WASHOUT_RED = 0.80
WINDOW = 250                      # sessions shown and back-tested (~12 months)
LABEL = {1: "Deploy", 0: "Hold", -1: "Hold cash"}


def closes(conn: sqlite3.Connection) -> pd.DataFrame:
    """Adjusted closes of the held stocks, one column per sid."""
    cols = {}
    for s in conn.execute("SELECT * FROM stocks WHERE in_portfolio=1"):
        df = prices.adjusted_series(conn, s)
        if len(df):
            cols[s["sid"]] = df["close"]
    return pd.DataFrame(cols).sort_index()


def regimes(s: pd.Series, lo: float = LO, hi: float = HI, confirm: int = CONFIRM) -> pd.Series:
    """+1 / 0 / −1 per session; a change needs `confirm` sessions in a row. NaN until the reading exists."""
    out, cur, pend, cnt = [], None, None, 0
    for v in s:
        if pd.isna(v):
            out.append(np.nan if cur is None else cur)
            continue
        want = 1 if v >= hi else -1 if v <= lo else 0
        if cur is None:
            cur = want
        elif want == cur:
            pend, cnt = None, 0
        else:
            cnt = cnt + 1 if want == pend else 1
            pend = want
            if cnt >= confirm:
                cur, pend, cnt = want, None, 0
        out.append(cur)
    return pd.Series(out, index=s.index, dtype=float)


def frame(C: pd.DataFrame) -> pd.DataFrame:
    R = C.pct_change(fill_method=None)
    R = R.where(R.abs() < 0.5)                    # a bad print or an unadjusted split is not a market move
    n = R.notna().sum(axis=1)
    F = pd.DataFrame({"green": (R > 0).sum(axis=1), "red": (R < 0).sum(axis=1), "n": n})
    F["net"] = (F["green"] - F["red"]) / n.replace(0, np.nan)
    for w in (20, 50):
        dma = C.rolling(w, min_periods=w).mean()
        ok = dma.notna() & C.notna()
        k = ok.sum(axis=1)
        F[f"above{w}"] = ((C > dma) & ok).sum(axis=1) / k.where(k >= 10)
    F["basket"] = (1 + R.mean(axis=1).fillna(0)).cumprod()
    F = F[n >= max(10, n.median() / 2)]          # a half-loaded day is not a breadth reading
    F["regime"] = regimes(F["above50"])
    F["washout"] = F["red"] / F["n"] >= WASHOUT_RED
    return F


def backtest(F: pd.DataFrame, lo: float = LO, hi: float = HI, confirm: int = CONFIRM, window: int = WINDOW,
             col: str = "basket", z: pd.Series | None = None) -> dict:
    """Signal at close t, entry at close t+1: the next 5 / 20 sessions of `col` by regime, and the 100/50/0 book.
    `z` (+1 / 0 / −1 per session) replaces the holdings DMA50 regime, e.g. a market regime (ff_mood_validate)."""
    z = (regimes(F["above50"], lo, hi, confirm) if z is None else z.reindex(F.index)).dropna().iloc[-window:]
    b = F[col]
    fw = {h: (b.shift(-h - 1) / b.shift(-1) - 1).loc[z.index] for h in (5, 20)}
    day = (b.shift(-2) / b.shift(-1) - 1).loc[z.index].fillna(0)

    def stats(mask) -> dict:
        out = {"days": int(mask.sum())}
        for h, f in fw.items():
            f = f[mask].dropna()
            out[f"fw{h}"] = round(f.mean() * 100, 2) if len(f) else None
            out[f"hit{h}"] = round((f > 0).mean() * 100) if len(f) else None
        return out

    expo = z.map({1: 1.0, 0: 0.5, -1: 0.0})
    book, full = (1 + expo * day).cumprod(), (1 + day).cumprod()
    runs = z.groupby((z.diff() != 0).cumsum()).size()
    return {
        "from": z.index[0].date().isoformat() if len(z) else None, "to": z.index[-1].date().isoformat() if len(z) else None,
        "regimes": {LABEL[k]: stats(z == k) for k in (1, 0, -1)},
        "washout": stats(F["washout"].loc[z.index]), "any": stats(pd.Series(True, index=z.index)),
        "book": {"ret": round((book.iloc[-1] - 1) * 100, 1), "mdd": round((book / book.cummax() - 1).min() * 100, 1),
                 "exposure": round(expo.mean() * 100)},
        "invested": {"ret": round((full.iloc[-1] - 1) * 100, 1), "mdd": round((full / full.cummax() - 1).min() * 100, 1)},
        "avg_run": round(runs.mean(), 1), "changes": int(len(runs) - 1),
    } if len(z) > 25 else {}


def grid(F: pd.DataFrame) -> list[dict]:
    rows = []
    for lo, hi in ((0.30, 0.60), (0.35, 0.55), (0.35, 0.60), (0.40, 0.60), (0.40, 0.65)):
        for cf in (1, 2, 3):
            r = backtest(F, lo, hi, cf)
            if r:
                rows.append({"lo": lo, "hi": hi, "confirm": cf, "book": r["book"]["ret"], "mdd": r["book"]["mdd"],
                             "exposure": r["book"]["exposure"], "invested": r["invested"]["ret"],
                             "avg_run": r["avg_run"], **{f"{k}_fw5": v["fw5"] for k, v in r["regimes"].items()}})
    return rows


def card(conn: sqlite3.Connection, C: pd.DataFrame | None = None) -> dict:
    from . import portfolio_history
    C = closes(conn) if C is None else C
    if C.empty:
        return {}
    F = frame(C)
    days = [d.date().isoformat() for d in F.index]
    pf = portfolio_history.lines(conn, days[-WINDOW:])
    shown = F.iloc[-WINDOW:]
    z = F["regime"].dropna()
    cur = int(z.iloc[-1]) if len(z) else None
    since = None
    if cur is not None:
        other = z[z != cur]
        since = (z[z.index > other.index.max()] if len(other) else z).index[0]
    r3 = lambda v: None if pd.isna(v) else round(float(v), 3)
    shown_days = [d.date().isoformat() for d in shown.index]
    try:                                          # whole market % above DMA50 / DMA200 (ff_mood), for the chart toggle
        from . import ff_mood
        mk = ff_mood.chart_rows(conn, shown_days)
    except Exception:
        mk = {}
    col = lambda m, nd=5: [None if m.get(d) is None else round(float(m[d]), nd) for d in shown_days]
    accounts = {}
    for acct, a in ((pf or {}).get("accounts") or {}).items():
        F["real"] = pd.Series(a["p"]).reindex(days).to_numpy()
        accounts[acct] = {"p": col(a["p"]), "e": col(a["e"]), "ch": col(a["ch"], 0), "backtest": backtest(F, col="real"),
                          "frozen": {n: col(v)[-int(n):] for n, v in a["frozen"].items()}}
    sc = (pf or {}).get("sc") or {}
    return {
        "as_of": F.index[-1].date().isoformat(), "stocks": int(C.shape[1]),
        "rule": {"lo": LO, "hi": HI, "confirm": CONFIRM, "washout_red": WASHOUT_RED},
        "regime": cur, "label": LABEL.get(cur), "since": since.date().isoformat() if since is not None else None,
        "sessions": int((z.index >= since).sum()) if since is not None else 0,
        "rows": [{"d": d.date().isoformat(), "g": int(r.green), "r": int(r.red), "n": int(r.n), "net": r3(r.net),
                  "a20": r3(r.above20), "a50": r3(r.above50), "b": round(float(r.basket), 4),
                  "z": None if pd.isna(r.regime) else int(r.regime), "w": bool(r.washout),
                  "sc": None if sc.get(dd) is None else round(sc[dd], 2),
                  "m50": (mk.get(dd) or {}).get("m50"), "m200": (mk.get(dd) or {}).get("m200")}
                 for dd, (d, r) in zip(shown_days, shown.iterrows())],
        "accounts": accounts, "pf_built": pf.get("built") if pf else None,
        "backtest": backtest(F),
        "computed_at": now_ist().isoformat(timespec="seconds"),
    }


def refresh(conn: sqlite3.Connection, key: str | None = None) -> dict:
    c = {**card(conn), "key": key, "v": VERSION}
    kv_set(conn, KV, c)
    conn.commit()
    return {"as_of": c.get("as_of"), "regime": c.get("label"), "since": c.get("since")}


def live(conn: sqlite3.Connection, after: str | None) -> dict | None:
    """Green / red among the holdings at the latest 15-minute reading, when it is newer than the last close."""
    r = conn.execute("SELECT MAX(d) d FROM live_quotes").fetchone()
    if not r or not r["d"] or (after and r["d"] <= after):
        return None
    rows = conn.execute(
        "SELECT q.ltp, q.prev_close, q.ts FROM live_quotes q JOIN stocks s USING(sid) "
        "JOIN (SELECT sid, MAX(ts) ts FROM live_quotes WHERE d=? GROUP BY sid) m ON m.sid=q.sid AND m.ts=q.ts "
        "WHERE s.in_portfolio=1 AND q.ltp > 0 AND q.prev_close > 0", (r["d"],)).fetchall()
    if not rows:
        return None
    g = sum(x["ltp"] > x["prev_close"] for x in rows)
    red = sum(x["ltp"] < x["prev_close"] for x in rows)
    return {"d": r["d"], "ts": max(x["ts"] for x in rows), "g": g, "r": red, "n": len(rows),
            "washout": red / len(rows) >= WASHOUT_RED}


def get(conn: sqlite3.Connection, latest: str | None) -> dict:
    c = kv_get(conn, KV)
    if not c or c.get("key") != latest or c.get("v") != VERSION:
        refresh(conn, latest)
        c = kv_get(conn, KV) or {}
    return {**c, "live": live(conn, c.get("as_of"))}
