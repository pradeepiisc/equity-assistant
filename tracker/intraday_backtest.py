"""
The daily-bar back-test behind intraday.py's rule v1 (there are no stored intraday prices before 30 Nov 2026).

Proxy of the intraday dip-buy: a limit at previous close × (1 − max(k × ATR14%, 3%)); filled when the day's low reaches
it (at the open when the stock opens below it); out at the close, or at an 8% stop (counted whenever the low touches it —
pessimistic, the low may come before the bounce). Every filter uses data to the previous session. Results days (filed that
day or the session before, tracked stocks) are left out. Costs: Zerodha intraday on NSE + 0.1% slippage a side, ₹1 lakh
a trade. Universes: 'ours' = the tracker's NSE EQ basket (held / exited / watchlist — chosen today, so survivorship
flatters it), 'broad' = every NSE EQ stock trading ₹2 cr+ a day (20-day median).

python -m tracker.intraday_backtest   → tracker/intraday_stats.json + data/tracker/evals/intraday-backtest-<date>.md
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from .config import DB_PATH, TRACKER_DIR
from .intraday import STATS_PATH
from .util import now_ist

KS = (2.0, 2.5, 3.0, 3.5)


def _charges(buy: np.ndarray, sell: np.ndarray, qty: np.ndarray) -> np.ndarray:
    tb, ts = buy * qty, sell * qty
    brk = np.minimum(20, 0.0003 * tb) + np.minimum(20, 0.0003 * ts)
    exc = 0.0000307 * (tb + ts)
    sebi = 10.01 / 1e7 * (tb + ts)
    return brk + 0.00025 * ts + exc + sebi + 0.00003 * tb + 0.18 * (brk + exc + sebi)


def load(conn: sqlite3.Connection):
    from swing import data as sd
    p = sd.build()
    ours = [r[0] for r in conn.execute("SELECT nse_symbol FROM stocks WHERE (in_portfolio=1 OR in_watchlist=1) AND is_sme=0 "
                                       "AND price_exch='NSE' AND nse_series='EQ' AND nse_symbol IS NOT NULL")]
    res = set()
    sid2sym = {r[0]: r[1] for r in conn.execute("SELECT sid, nse_symbol FROM stocks WHERE nse_symbol IS NOT NULL")}
    for sid, fa in conn.execute("SELECT sid, filed_at FROM financials_q WHERE filed_at IS NOT NULL"):
        if sid in sid2sym:
            res.add((sid2sym[sid], str(fa)[:10]))
    return p, ours, res


def frame(p: dict, cols: list[str], res: set):
    O, H, L, C, T, S = (p[k][cols] for k in ("open", "high", "low", "close", "turnover", "series"))
    pc = C.shift(1)
    tr = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
    atr = (tr.rolling(14).mean() / C).shift(1)
    turn = T.rolling(20).median().shift(1)
    rm = pd.DataFrame(False, index=C.index, columns=cols)
    for sym, d in res:
        if sym in rm.columns:
            i = C.index.searchsorted(pd.Timestamp(d))
            for k in (i, i + 1):
                if k < len(C.index):
                    rm.iat[k, rm.columns.get_loc(sym)] = True
    return dict(O=O, H=H, L=L, C=C, pc=pc, atr=atr, turn=turn, eq=(S == "EQ"), res=rm)


def run(f: dict, k: float, stop: float | None, floor: float = 0.03, slip: float = 0.001, turn_min: float = 2e7) -> pd.Series:
    lvl = f["pc"] * (1 - np.maximum(k * f["atr"], floor))
    ok = f["eq"] & (f["turn"] >= turn_min) & f["atr"].notna() & (f["L"] <= lvl) & ~f["res"] & (f["pc"] >= 20)
    fill = np.minimum(f["O"], lvl) * (1 + slip)
    px = f["C"] * (1 - slip)
    if stop:
        stp = fill * (1 - stop)
        px = px.where(~(f["L"] <= stp), stp * (1 - slip))
    fl = fill.where(ok.astype(bool)).stack().dropna()
    out = px.stack().loc[fl.index]
    qty = np.floor(100000 / fl.values)
    net = (out.values - fl.values) * qty - _charges(fl.values, out.values, qty)
    return pd.Series(net, index=fl.index)


def main() -> int:
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    p, ours, res = load(conn)
    broad = [s for s in p["close"].columns if (p["series"][s].iloc[-60:] == "EQ").mean() > 0.9]
    cells, lines = {}, []
    for uname, cols in (("ours", [c for c in ours if c in p["close"].columns]), ("broad", broad)):
        f = frame(p, cols, res)
        days26 = int((f["C"].index.year == 2026).sum())
        for k in KS:
            for stop in (None, 0.08):
                net = run(f, k, stop)
                y = net.index.get_level_values(0).year
                n26 = net[y == 2026]
                capped = n26.groupby(level=0).apply(lambda x: x.sample(min(3, len(x)), random_state=1).sum())
                key = f"{uname}|k{k:g}|{'stop8' if stop else 'nostop'}"
                cells[key] = {"n": int(len(net)), "mean": round(float(net.mean()), 1) if len(net) else None,
                              "win": round(float((net > 0).mean() * 100), 1) if len(net) else None,
                              "n_2026": int(len(n26)), "mean_2026": round(float(n26.mean()), 1) if len(n26) else None,
                              "per15_capped_rs_2026": round(float(capped.sum()) / days26 * 15) if days26 else None,
                              "by_year": {int(yr): round(float(net[y == yr].mean()), 1) for yr in sorted(set(y))}}
                c = cells[key]
                lines.append(f"| {uname} | {k:g} | {'8%' if stop else 'none'} | {c['n']} | {c['win']}% | ₹{c['mean']:,.0f} | "
                             f"{c['n_2026']} | ₹{c['mean_2026']:,.0f} | ₹{c['per15_capped_rs_2026']:,} |")
    STATS_PATH.write_text(json.dumps({"built": now_ist().isoformat(timespec="seconds"), "cells": cells}, indent=1))
    md = ["# Intraday dip-buy — daily-bar back-test", "", __doc__.strip(), "",
          "| Universe | k × ATR | Stop | Trades | Won | Net a trade | 2026 trades | 2026 net a trade | 2026 ₹ per 15 sessions (≤3/day) |",
          "|---|---:|---|---:|---:|---:|---:|---:|---:|"] + lines
    out = TRACKER_DIR / "evals" / f"intraday-backtest-{now_ist().date().isoformat()}.md"
    out.write_text("\n".join(md) + "\n")
    print(out)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
