"""
Back-test for the allocation agent (allocation.py): random 150-name small-cap books held from Jan 2025, buy-and-hold vs
the agent's rules — add on a new 52-week high up to the cap (half a step on a 3×+ volume spike: the panel has no
news, so every spike counts as one with no known development), trim to the floor on a quiet 52-week low, exit (thesis proxy:
under the 200-day line after a death cross), re-enter at a third of the old size on a later 52-week high.

NSE main board (data/swing/panel.pkl, split / bonus adjusted), Nifty 100 + Midcap 150 left out, ₹20 lakh+ a day,
₹20+. The signal is one session's close, the trade the NEXT session's close; 0.3% a side for charges and slippage.
Adds are paid from the cash that trims and exits free (plus `cash0` at the start) — the book never borrows. SME boards
are not in the panel, and the thesis state has no history before 30 Nov 2026, so neither the SME rules nor the
"thesis decides" split can be tested here — the live paper run collects that evidence.

    python -m tracker.allocation_backtest            # → tracker/alloc_stats.json + data/tracker/evals/alloc-backtest-<date>.md

`grid(params_list)` is what the checkpoints call: the same books, one row per parameter set.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from .config import ROOT, TRACKER_DIR

PANEL = ROOT / "data" / "swing" / "panel.pkl"
STATS_PATH = ROOT / "tracker" / "alloc_stats.json"
COST = 0.003
START = "2025-01-20"            # the first session with 250 sessions of history in the panel
N_BOOKS, BOOK_SIZE, SEED = 150, 150, 7


class Panel:
    def __init__(self, start: str = START):
        from .zones_backtest import _index_members
        P = pd.read_pickle(PANEL)["panel"]
        C = P["close"]
        H, L, V, TO = (P[k].reindex_like(C) for k in ("high", "low", "volume", "turnover"))
        self.index = C.index
        self.c = C.to_numpy(float)
        self.cf = C.ffill().to_numpy(float)
        vmed = V.rolling(50, min_periods=30).median().shift(1).to_numpy(float)
        with np.errstate(all="ignore"):
            self.vr = V.to_numpy(float) / vmed
        self.sma200 = C.rolling(200, min_periods=150).mean().to_numpy(float)
        self.sma50 = C.rolling(50, min_periods=40).mean().to_numpy(float)
        self.hi = {n: H.rolling(n, min_periods=n).max().shift(1).to_numpy(float) for n in (60, 120, 250)}
        self.lo = {n: L.rolling(n, min_periods=n).min().shift(1).to_numpy(float) for n in (60, 120, 250)}
        to60 = TO.rolling(60, min_periods=30).median().shift(1).to_numpy(float)
        self.t0 = int(np.searchsorted(C.index, pd.Timestamp(start)))
        big = _index_members()
        syms = np.array(C.columns)
        t0 = self.t0
        self.elig = np.where((to60[t0] >= 20e5) & (self.c[t0] >= 20) & np.isfinite(self.hi[250][t0])
                             & np.array([s not in big for s in syms]) & np.isfinite(self.cf[-1]))[0]
        rng = np.random.default_rng(SEED)
        self.books = [rng.choice(self.elig, BOOK_SIZE, replace=False) for _ in range(N_BOOKS)]


def sim(pn: Panel, idx: np.ndarray, p: dict) -> tuple[float, float, int]:
    """One book: (total return, worst drawdown, trades)."""
    t0, nd = pn.t0, len(pn.index)
    n = len(idx)
    px = pn.cf[t0:, idx]
    cash = float(p.get("cash0", 0.0))
    val = np.full(n, 1.0 / n) * (1 - cash)
    exited = np.zeros(n, bool)
    exit_val = np.zeros(n)
    last_add = np.full(n, -10 ** 6)
    navs, trades = [], 0
    hold = p.get("hold", False)
    cap, floor, step = p.get("cap_pct", 5.0) / 100, p.get("floor_pct", 0.5) / 100, p.get("step_pct", 1.0) / 100
    bo_hi, bd_lo = pn.hi[int(p.get("bo_window", 250))], pn.lo[int(p.get("bd_window", 250))]
    bo_vmax, bd_vmax = p.get("bo_vol_max"), p.get("bd_vol_max")
    cool, refrac = int(p.get("cooldown", 5)), float(p.get("reentry_frac", 1 / 3))
    spike_step = float(p.get("spike_step_pct", 0.0) or 0.0) / 100
    for t in range(t0, nd):
        k = t - t0
        if k > 0:
            val = val * px[k] / px[k - 1]
        nav = val.sum() + cash
        navs.append(nav)
        if hold or k == 0:
            continue
        s = t - 1                                   # yesterday's close is the signal, today's close the trade
        ci, v = pn.c[s, idx], pn.vr[s, idx]
        with np.errstate(invalid="ignore"):
            bo = ci > bo_hi[s, idx]
            spike = bo & (v >= bo_vmax) if bo_vmax else np.zeros(n, bool)     # A3: no news in the panel, so every spike
            bd = ci < bd_lo[s, idx]
            if bd_vmax:
                bd &= v < bd_vmax
        w = val / nav
        for j in np.where(bd & ~exited & (w > floor + 1e-9))[0]:
            broken = ci[j] < pn.sma200[s, idx[j]] and pn.sma50[s, idx[j]] < pn.sma200[s, idx[j]]
            sell = val[j] if broken else val[j] - floor * nav
            if broken:
                exited[j], exit_val[j] = True, val[j]
            val[j] -= sell
            cash += sell * (1 - COST)
            trades += 1
        for j in np.where(bo & (w < cap - 1e-9))[0]:
            if t - last_add[j] < cool:
                continue
            if exited[j]:
                if spike[j]:
                    continue                           # re-entry is never on a spike
                buy = min(refrac * exit_val[j], cap * nav, cash)
            else:
                buy = min(cap * nav - val[j], (spike_step if spike[j] else step) * nav, cash)
            if buy <= 0.0005 * nav:
                continue
            val[j] += buy * (1 - COST)
            cash -= buy
            trades += 1
            exited[j] = False
            last_add[j] = t
    navs = np.array(navs)
    return float(navs[-1] / navs[0] - 1), float((navs / np.maximum.accumulate(navs) - 1).min()), trades


def grid(params_list: list[dict], pn: Panel | None = None) -> list[dict]:
    """Each parameter set on the same books, against buy-and-hold: median return, median excess, share of books beaten,
    median worst drawdown, median trades."""
    pn = pn or Panel()
    bh = np.array([sim(pn, b, {"hold": True})[0] for b in pn.books])
    out = []
    for p in params_list:
        r = np.array([sim(pn, b, p) for b in pn.books])
        out.append({"params": p, "ret_med": round(float(np.median(r[:, 0])) * 100, 2),
                    "excess_med": round(float(np.median(r[:, 0] - bh)) * 100, 2),
                    "beat_pct": round(float((r[:, 0] > bh).mean()) * 100, 1),
                    "dd_med": round(float(np.median(r[:, 1])) * 100, 2), "trades_med": int(np.median(r[:, 2]))})
    out.insert(0, {"params": {"hold": True}, "ret_med": round(float(np.median(bh)) * 100, 2), "excess_med": 0.0,
                   "beat_pct": 0.0, "dd_med": round(float(np.median([sim(pn, b, {"hold": True})[1] for b in pn.books])) * 100, 2),
                   "trades_med": 0})
    return out


def run() -> dict:
    from .allocation import DEFAULTS, SIGNAL_KEYS
    base = {k: DEFAULTS[k] for k in SIGNAL_KEYS} | {"cap_pct": DEFAULTS["cap_pct"], "floor_pct": DEFAULTS["floor_pct"]}
    variants = [base,
                base | {"step_pct": 2.0}, base | {"step_pct": 0.5}, base | {"cooldown": 0}, base | {"cooldown": 20},
                base | {"bo_window": 120}, base | {"bd_window": 120}, base | {"bo_vol_max": None},
                base | {"bd_vol_max": None}, base | {"bd_vol_max": 2.0}, base | {"cap_pct": 2.0},
                base | {"step_pct": 0.0}, base | {"spike_step_pct": 0.0}, base | {"spike_step_pct": 1.0}]
    pn = Panel()
    rows = grid(variants, pn)
    res = {"asof": date.today().isoformat(), "panel": f"{pn.index[pn.t0].date()} – {pn.index[-1].date()}",
           "eligible": int(len(pn.elig)), "books": N_BOOKS, "book_size": BOOK_SIZE, "rows": rows}
    STATS_PATH.write_text(json.dumps(res, indent=1, default=str))
    L = [f"# Allocation agent back-test ({res['asof']})", "",
         f"NSE main-board small caps {res['panel']}, {res['eligible']:,} eligible, {N_BOOKS} random books of "
         f"{BOOK_SIZE} equal-weight names. Signal at one close, trade at the next, 0.3% a side. Adds paid only from "
         "cash freed by trims / exits. Thesis proxy for exits: under the 200-day line after a death cross.", "",
         "| params (changed from the live set) | return | vs buy & hold | books beaten | worst fall | trades |",
         "|---|---:|---:|---:|---:|---:|"]
    for r in rows:
        diff = {k: v for k, v in r["params"].items() if base.get(k, "∅") != v} if not r["params"].get("hold") else "buy & hold"
        label = "live set" if diff == {} else (diff if isinstance(diff, str) else ", ".join(f"{k}={v}" for k, v in diff.items()))
        L.append(f"| {label} | {r['ret_med']:+.1f}% | {r['excess_med']:+.1f} pp | {r['beat_pct']:.0f}% | "
                 f"{r['dd_med']:.1f}% | {r['trades_med']} |")
    path = TRACKER_DIR / "evals" / f"alloc-backtest-{res['asof']}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n")
    res["report"] = str(path)
    return res


if __name__ == "__main__":
    out = run()
    print(out["report"])
    print(open(out["report"]).read())
