"""
Back-test for the Tomorrow list's signals (tomorrow.flags — the same code the live list runs).

NSE main board (data/swing/panel.pkl: Jan 2024 – today, split / bonus adjusted), Nifty 100 + Midcap 150 left out,
liquid enough to sell (60-day median turnover ≥ ₹20 lakh, price ≥ ₹20). The entry is the NEXT session's close (the
list is read in the evening, acted on the next day); each return is set against the median small cap's return over
the same sessions. Per signal: median excess return at 20 / 60 / 120 sessions, how often it beat the market, how
often the stock fell 25%+ or rose 50%+ in 120 sessions.

    python -m tracker.tomorrow_backtest      # → tracker/tomorrow_stats.json + data/tracker/evals/tomorrow-backtest-<date>.md

SME boards are not in the panel; BSE-only stocks (Novus) are read on the main board's evidence. Nothing here writes
to the tracker database.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from .config import ROOT, TRACKER_DIR
from .tomorrow import LABEL, STATS_PATH, flags, lines

PANEL = ROOT / "data" / "swing" / "panel.pkl"
HZ = (20, 60, 120)
EXTRA = {"baseline": "Any stock, any day", "uptrend": "Any day in an uptrend (SMA50 over a rising SMA200)",
         "early_turn_above200": "Early turn, already over EMA200"}


def _big() -> set[str]:
    from .zones_backtest import _index_members
    return _index_members()


def run() -> dict:
    P = pd.read_pickle(PANEL)["panel"]
    C = P["close"]
    H, L, V, TO = (P[k].reindex_like(C) for k in ("high", "low", "volume", "turnover"))
    syms = list(C.columns)
    nd = len(C)
    ln = lines(C, H, L, V)
    fl = flags(ln)
    c, cf = ln["c"], C.ffill().to_numpy(float)
    big = _big()
    to60 = TO.rolling(60, min_periods=30).median().shift(1).to_numpy(float)
    univ = (to60 >= 20e5) & (ln["prev"] >= 20) & np.array([s not in big for s in syms])[None, :]
    mkt = {}
    for n in HZ:
        m = np.full(nd, np.nan)
        for t in range(nd - n):
            with np.errstate(invalid="ignore", divide="ignore"):
                r = cf[t + n] / c[t] - 1
            u = univ[t] & np.isfinite(r)
            if u.sum() > 50:
                m[t] = np.nanmedian(r[u])
        mkt[n] = m
    fl["baseline"] = np.ones_like(c, bool)
    out = {}
    for key, mask in fl.items():
        if key == "has200":
            continue
        tt, jj = np.nonzero(mask & univ)
        rec = {"n": int(len(tt))}
        for n in HZ:
            e = tt + 1
            ok = e + n < nd
            a, b = e[ok], jj[ok]
            with np.errstate(invalid="ignore", divide="ignore"):
                r = cf[a + n, b] / c[a, b] - 1
                x = r - mkt[n][a]
            f = np.isfinite(x)
            r, x = r[f], x[f]
            rec[f"n{n}"] = int(len(x))
            rec[f"med{n}"] = round(float(np.median(x)) * 100, 2) if len(x) else None
            rec[f"mean{n}"] = round(float(np.mean(x)) * 100, 2) if len(x) else None
            rec[f"beat{n}"] = round(float((x > 0).mean()) * 100, 1) if len(x) else None
            if n == 120 and len(x):
                rec["crash120"] = round(float((r <= -0.25).mean()) * 100, 1)
                rec["jump120"] = round(float((r >= 0.5).mean()) * 100, 1)
        out[key] = rec
    res = {"asof": date.today().isoformat(), "panel": f"{C.index[0].date()} – {C.index[-1].date()}",
           "stocks": len(syms), "signals": out}
    STATS_PATH.write_text(json.dumps(res, indent=1))
    _report(res)
    return res


def _report(res: dict) -> None:
    lab = {**LABEL, **EXTRA}
    lines_ = [f"# Tomorrow list — signal back-test ({res['asof']})", "",
              f"NSE main board {res['panel']}, {res['stocks']:,} symbols; small caps only (Nifty 100 + Midcap 150 out), "
              "entry at the next close, returns against the median small cap over the same sessions.", "",
              "| Signal | n | 20d med | 60d med | 120d med | 120d beat | fell ≥25% | rose ≥50% |", "|---|---|---|---|---|---|---|---|"]
    for k, r in sorted(res["signals"].items(), key=lambda kv: -(kv[1].get("med120") or -99)):
        lines_.append(f"| {lab.get(k, k)} | {r['n']:,} | {r.get('med20') or 0:+.1f} | {r.get('med60') or 0:+.1f} | "
                      f"{r.get('med120') or 0:+.1f} | {r.get('beat120') or 0:.0f}% | {r.get('crash120') or 0:.1f}% | "
                      f"{r.get('jump120') or 0:.1f}% |")
    p = TRACKER_DIR / "evals" / f"tomorrow-backtest-{res['asof']}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines_) + "\n")
    print("\n".join(lines_))
    print(f"\n→ {p}\n→ {STATS_PATH}")


if __name__ == "__main__":
    run()
