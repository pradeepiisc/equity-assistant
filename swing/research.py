"""Run the swing research: data checks, market context, trade-level grid (in-sample vs hold-out), ₹1 lakh portfolio
simulations. Writes data/swing/results/*.csv and prints the tables.

    python -m swing.research [grid|sims|all]    # conda env equity-assistant
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from swing import data, engine as E

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "swing" / "results"
IS = ("2024-11-01", "2026-05-29")        # design period: includes the Oct-24..Mar-25 small-cap fall
OOS = ("2026-06-01", "2026-11-27")       # hold-out: never used to pick rules
LAST_MONTH = ("2026-10-28", "2026-11-27")
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def universe() -> list[str]:
    return json.loads((ROOT / "data" / "swing" / "universe100.json").read_text())


def broad_universe(p) -> list[str]:
    """Every main-board stock outside the Nifty 100 and outside your 50 that ever traded ₹5 cr+/day — an
    independent sample to check the rules aren't just fitted to stocks you picked."""
    import csv as _csv
    large = {r["Symbol"].strip() for r in _csv.DictReader(open(ROOT / "data" / "swing" / "index_lists" / "nifty100.csv"))}
    mine = set(universe())
    to = p["turnover"].rolling(20, min_periods=10).mean()
    liquid = to.max() >= 5e7
    return [s for s in p["close"].columns if liquid.get(s, False) and s not in large and s not in mine]


def load(symbols: list[str] | None = None):
    p = data.build()
    reg = E.market_regime(p)
    U = symbols or universe()
    ind = E.indicators(p, U)
    return p, reg, ind, E.arrays(ind), E.setups(ind, reg)


def context(p, reg, ind) -> pd.DataFrame:
    m = reg["idx"].resample("ME").last()
    u = (1 + ind["ret1"].clip(-0.25, 0.25).mean(axis=1).fillna(0)).cumprod().resample("ME").last()
    return pd.DataFrame({"smallcap_EW_%": (m.pct_change() * 100).round(1),
                         "your50_EW_%": (u.pct_change() * 100).round(1),
                         "breadth50_%": (reg["breadth50"].resample("ME").mean() * 100).round(0)})


def grid(ind, A, S) -> pd.DataFrame:
    rows = []
    for name, s in S.items():
        for ex in E.EXITS:
            r = {"setup": name, "exit": ex.name}
            for tag, (a, b) in (("is", IS), ("oos", OOS)):
                st = E.summarize(E.event_study(ind, A, s, ex, a, b))
                r |= {f"{tag}_{k}": v for k, v in st.items() if k in ("trades", "win%", "avg%", "pf", "t", "fill%")}
            rows.append(r)
    return pd.DataFrame(rows)


def sims(ind, A, S, picks: list[tuple[str, str]], slots_list=(2, 3), seeds: int = 20,
         periods=None) -> pd.DataFrame:
    periods = periods or {"in-sample": IS, "hold-out": OOS, "last month": LAST_MONTH, "full": (IS[0], OOS[1])}
    exits = {e.name: e for e in E.EXITS}
    rows = []
    for setup, exit_name in picks:
        for slots in slots_list:
            for per, (a, b) in periods.items():
                r = E.perf(E.simulate(ind, A, S[setup], exits[exit_name], a, b, slots=slots, mode="orders"))
                rows.append({"setup": setup, "exit": exit_name, "slots": slots, "period": per, "mode": "orders"} | r)
                ag = [E.perf(E.simulate(ind, A, S[setup], exits[exit_name], a, b, slots=slots, mode="agent", seed=k))
                      for k in range(seeds)]
                ag = pd.DataFrame(ag).median(numeric_only=True).round(2).to_dict()
                rows.append({"setup": setup, "exit": exit_name, "slots": slots, "period": per, "mode": "agent"} | ag)
    return pd.DataFrame(rows)


def monthly(res: dict) -> pd.Series:
    eq = res["equity"]["equity"]
    return (eq.resample("ME").last().pct_change().fillna(eq.resample("ME").last().iloc[0] / 100000 - 1) * 100).round(2)


def case(p, reg, syms: list[str], a: str, b: str) -> pd.DataFrame:
    ind = E.indicators(p, syms)
    S = E.setups(ind, reg)
    rows = []
    for d in ind["close"].loc[a:b].index:
        for s in syms:
            fired = [n for n, st in S.items() if not n.endswith("+mkt") and not n.startswith("base")
                     and bool(st.sig.at[d, s])]
            rows.append({"d": d.date(), "sym": s, "close": round(ind["close"].at[d, s], 1),
                         "chg%": round(100 * ind["ret1"].at[d, s], 1), "rsi2": round(ind["rsi2"].at[d, s]),
                         "red_days": int(ind["down_days"].at[d, s]),
                         "vs200%": round(100 * (ind["close"].at[d, s] / ind["sma200"].at[d, s] - 1), 1),
                         "vs50%": round(100 * (ind["close"].at[d, s] / ind["sma50"].at[d, s] - 1), 1),
                         "atr%": round(100 * ind["atrp"].at[d, s], 1), "volx": round(ind["volx"].at[d, s], 1),
                         "mkt>20dma": bool(reg["idx"].at[d] > reg["idx_sma20"].at[d]),
                         "setups": ",".join(sorted({f.split("_lim")[0].split("_close")[0] for f in fired}))})
    return pd.DataFrame(rows)


def features(ind, reg) -> dict[str, pd.DataFrame]:
    c = ind["close"]
    good = pd.DataFrame(np.repeat((reg["idx"] > reg["idx_sma20"]).reindex(c.index).fillna(False).to_numpy()[:, None],
                                  c.shape[1], axis=1), index=c.index, columns=c.columns)
    sma50 = ind["sma50"]
    return {
        "RSI2<10": ind["rsi2"] < 10,
        "below lower Bollinger": ind["pctb"] < 0,
        "3+ red days": ind["down_days"] >= 3,
        "closed near low (IBS<0.2)": ind["ibs"] < 0.2,
        "3-day fall > 2 ATR": ind["ret3"] < -2 * ind["atrp"],
        "above 200 DMA": c > ind["sma200"],
        "0-3% above rising 50 DMA": (c > sma50) & (c < sma50 * 1.03) & (sma50 > sma50.shift(10)),
        "down day on 2x volume": (ind["volx"] >= 2) & (ind["ret1"] < 0),
        ">25% below 52w high": ind["dd250"] < -0.25,
        "20d momentum > +10%": ind["ret20"] > 0.10,
        "small-cap market > its 20 DMA": good,
    }


def feature_study(ind, A, reg, a: str, b: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Buy at day t's close (3:15 proxy), sell T+1 close: net return and the chance T+1's high is ≥ +2%."""
    c = ind["close"]
    t0, t1 = c.index.searchsorted(pd.Timestamp(a)), c.index.searchsorted(pd.Timestamp(b), side="right")
    base = (ind["ok"] & ind["sma200"].notna()).to_numpy()[t0:t1]
    cn, hn = A["close"], A["high"]
    entry = cn[t0:t1] * (1 + E.SLIP)
    nxt_c = np.vstack([cn[t0 + 1:t1 + 1], np.full((max(0, t1 + 1 - cn.shape[0]), cn.shape[1]), np.nan)])[: t1 - t0]
    nxt_h = np.vstack([hn[t0 + 1:t1 + 1], np.full((max(0, t1 + 1 - hn.shape[0]), hn.shape[1]), np.nan)])[: t1 - t0]
    cost = E.STT * 2 + E.STAMP + 2 * (E.EXCH + E.SEBI) * (1 + E.GST) + E.DP / 33000
    ret = nxt_c * (1 - E.SLIP) / entry - 1 - cost
    hit2 = nxt_h >= entry * 1.02
    valid = base & ~np.isnan(ret)
    F = {k: v.to_numpy(dtype=bool)[t0:t1] for k, v in features(ind, reg).items()}
    rows = [{"signal": "every stock-day (baseline)", "days": int(valid.sum()),
             "avg_T+1%": round(100 * np.nanmean(ret[valid]), 3), "hit+2%_T+1": round(100 * hit2[valid].mean(), 1)}]
    for k, m in F.items():
        v = valid & m
        rows.append({"signal": k, "days": int(v.sum()), "avg_T+1%": round(100 * np.nanmean(ret[v]), 3),
                     "hit+2%_T+1": round(100 * hit2[v].mean(), 1)})
    oversold = ["RSI2<10", "below lower Bollinger", "3+ red days", "closed near low (IBS<0.2)", "3-day fall > 2 ATR"]
    count = sum(F[k].astype(int) for k in oversold)
    conf = []
    for n in range(0, 6):
        for ctx, m in (("any", np.ones_like(valid)), ("above 200 DMA", F["above 200 DMA"]),
                       ("above 200 DMA + market up", F["above 200 DMA"] & F["small-cap market > its 20 DMA"])):
            v = valid & (count == n) & m
            if v.sum() >= 20:
                conf.append({"oversold signals": n, "context": ctx, "days": int(v.sum()),
                             "avg_T+1%": round(100 * np.nanmean(ret[v]), 3),
                             "win%": round(100 * (ret[v] > 0).mean(), 1),
                             "hit+2%_T+1": round(100 * hit2[v].mean(), 1)})
    return pd.DataFrame(rows), pd.DataFrame(conf)


def main(what: str = "all") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    p, reg, ind, A, S = load()
    if what in ("all", "grid"):
        print(context(p, reg, ind).to_string())
        g = grid(ind, A, S)
        g.to_csv(OUT / "grid_u50.csv", index=False)
        print(g.sort_values("is_t", ascending=False).head(40).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
