"""Swing back-test engine: indicators, entry setups, exits, Zerodha delivery costs, and a ₹ portfolio simulation
that follows the broker's cash rules.

Timing model (daily bars):
  • a setup is evaluated on day t's close (the "evening analysis") and gives each stock a buy zone for day t+1;
  • "limit" entry  = a limit buy at the zone placed before the open of t+1 — fills at min(open, zone) when the
                     day's low trades at least 0.1% through the zone (a touch at the exact low is not counted);
  • "close" entry  = buy at day t's close (+slippage): the 2:30 pm analysis / buy-before-3:15 variant;
  • exits start the day after entry (buy T, sell T+1 or later): a limit sell at the target placed every morning
    (fills at the open if it opens above), an optional stop, else a market sell at the close of the last day.
  • cash from any sale is usable from the next trading day — buy T, sell T+1 (BTST), money usable T+2 — and buy
    orders can only be placed against cash that is already usable (Zerodha blocks it when the order is placed).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# ── Zerodha equity delivery (CNC) charges, NSE ──────────────────────────────
STT = 0.001            # 0.1% buy and sell
STAMP = 0.00015        # 0.015% buy
EXCH = 0.0000297       # NSE transaction charge
SEBI = 0.000001        # ₹10 / crore
GST = 0.18             # on exchange + SEBI charges (brokerage is ₹0 for delivery)
DP = 15.93             # ₹13.5 + GST per stock per sell day (also charged on BTST sells now)
SLIP = 0.001           # 0.1% on market orders (close entries, time / stop exits)
THROUGH = 0.001        # a limit must trade 0.1% through to count as filled


def buy_cost(value: float) -> float:
    return value * (STT + STAMP + (EXCH + SEBI) * (1 + GST))


def sell_cost(value: float) -> float:
    return value * (STT + (EXCH + SEBI) * (1 + GST)) + DP


# ── indicators on wide (date x symbol) frames ───────────────────────────────

def _wilder(x: pd.DataFrame, n: int) -> pd.DataFrame:
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def _rsi(c: pd.DataFrame, n: int) -> pd.DataFrame:
    d = c.diff()
    up, dn = _wilder(d.clip(lower=0), n), _wilder(-d.clip(upper=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _consecutive(mask: pd.DataFrame) -> pd.DataFrame:
    a = mask.to_numpy(dtype=bool)
    out = np.zeros(a.shape, dtype=np.int16)
    for t in range(1, a.shape[0]):
        out[t] = (out[t - 1] + 1) * a[t]
    return pd.DataFrame(out, index=mask.index, columns=mask.columns)


def indicators(panel: dict[str, pd.DataFrame], symbols: list[str]) -> dict[str, pd.DataFrame]:
    o, h, l, c, v = (panel[k][symbols] for k in ("open", "high", "low", "close", "volume"))
    to = panel["turnover"][symbols]
    ind: dict[str, pd.DataFrame] = {"open": o, "high": h, "low": l, "close": c, "volume": v,
                                    "series": panel["series"][symbols]}
    for n in (5, 10, 20, 50, 100, 200):
        ind[f"sma{n}"] = c.rolling(n, min_periods=n).mean()
    prev = c.shift(1)
    tr = pd.concat([(h - l), (h - prev).abs(), (l - prev).abs()]).groupby(level=0).max().reindex(c.index)
    ind["atr"] = _wilder(tr, 14)
    ind["atrp"] = ind["atr"] / c
    ind["rsi2"], ind["rsi14"] = _rsi(c, 2), _rsi(c, 14)
    sd = c.rolling(20, min_periods=20).std()
    ind["pctb"] = (c - (ind["sma20"] - 2 * sd)) / (4 * sd)
    rng = (h - l).replace(0, np.nan)
    ind["ibs"] = (c - l) / rng
    for n in (1, 3, 5, 20, 60):
        ind[f"ret{n}"] = c / c.shift(n) - 1
    ind["down_days"] = _consecutive(c < prev)
    ind["volx"] = v / v.rolling(20, min_periods=10).mean().shift(1)
    ind["to20"] = to.rolling(20, min_periods=10).mean() / 1e7          # ₹ crore per day
    ind["hi20"] = c.rolling(20, min_periods=20).max()
    ind["hi250"] = h.rolling(250, min_periods=120).max()
    ind["dd250"] = c / ind["hi250"] - 1
    ind["above"] = {n: _consecutive(c > ind[f"sma{n}"]) for n in (20, 50, 100, 200)}
    # tradeable: main board EQ series (BE/BZ = trade-to-trade, no BTST), liquid, not a penny stock
    ind["ok"] = (ind["series"] == "EQ") & (ind["to20"] >= 3) & (c >= 20)
    return ind


def market_regime(panel: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Equal-weighted index and breadth of every liquid main-board stock (₹5 cr+/day): the market a small-cap
    dip-buyer actually trades in."""
    c, to = panel["close"], panel["turnover"]
    liquid = (to.rolling(20, min_periods=10).mean() >= 5e7) & (panel["series"] == "EQ")
    r = (c / c.shift(1) - 1).where(liquid.shift(1, fill_value=False)).clip(-0.25, 0.25)
    idx = (1 + r.mean(axis=1).fillna(0)).cumprod()
    sma50 = c.rolling(50, min_periods=50).mean()
    breadth = (c > sma50).astype(float).where(liquid & sma50.notna()).mean(axis=1)
    out = pd.DataFrame({"idx": idx, "n": liquid.sum(axis=1), "breadth50": breadth})
    out["idx_sma20"] = out["idx"].rolling(20).mean()
    out["idx_sma50"] = out["idx"].rolling(50).mean()
    out["idx_ret5"] = out["idx"] / out["idx"].shift(5) - 1
    return out


# ── setups: (signal at t's close, buy zone for t+1 or None for a close entry, priority score) ──────────────

@dataclass
class Setup:
    name: str
    sig: pd.DataFrame
    zone: pd.DataFrame | None       # None → buy at the signal day's close
    score: pd.DataFrame             # higher = ordered first


def _limit(ind, k_atr: float) -> pd.DataFrame:
    return ind["close"] * (1 - k_atr * ind["atrp"])


def setups(ind: dict, regime: pd.DataFrame | None = None) -> dict[str, Setup]:
    c, ok = ind["close"], ind["ok"]
    S: dict[str, Setup] = {}
    up200 = c > ind["sma200"]
    warm = ok & ind["sma200"].notna()
    noise = pd.DataFrame(np.random.default_rng(7).random(c.shape), index=c.index, columns=c.columns)

    # 0. baselines — no filter at all: what a mechanical entry earns on any day (market drift + the dip itself)
    S["base_close"] = Setup("base_close", warm, None, noise)
    S["base_up200_close"] = Setup("base_up200_close", warm & up200, None, noise)
    for k in (0.5, 1.0):
        S[f"base_lim{k}"] = Setup(f"base_lim{k}", warm, _limit(ind, k), noise)

    # 1. oversold dip inside a long-term uptrend (RSI-2 washout, Connors-style)
    for thr in (5, 10):
        sig = ok & up200 & (ind["rsi2"] < thr)
        for k in (0.0, 0.5, 1.0):
            S[f"dip_up200_rsi{thr}_lim{k}"] = Setup(f"dip_up200_rsi{thr}_lim{k}", sig, _limit(ind, k), -ind["rsi2"])
        S[f"dip_up200_rsi{thr}_close"] = Setup(f"dip_up200_rsi{thr}_close", sig, None, -ind["rsi2"])

    # 2. "fell too much": 3-day fall > 2 ATR and RSI-2 < 5, no trend requirement but not in free fall vs 200 DMA
    stretch = -ind["ret3"] / ind["atrp"]
    sig = ok & (ind["rsi2"] < 5) & (stretch > 2) & (c > ind["sma200"] * 0.9)
    for k in (0.0, 0.5, 1.0):
        S[f"stretch_lim{k}"] = Setup(f"stretch_lim{k}", sig, _limit(ind, k), stretch)
    S["stretch_close"] = Setup("stretch_close", sig, None, stretch)

    # 3. first pull-back to a rising DMA from above (support touch)
    for n in (20, 50, 100, 200):
        dma = ind[f"sma{n}"]
        rising = dma > dma.shift(10)
        near = (c > dma) & (c <= dma * 1.04)
        sig = ok & rising & near & (ind["above"][n] >= 10)
        S[f"dma{n}_touch"] = Setup(f"dma{n}_touch", sig, dma * 1.002, -(c / dma - 1))

    # 4. momentum pull-back: strong trend, 1-3 red days, still above the 20 DMA
    strong = (c > ind["sma20"]) & (ind["sma20"] > ind["sma50"]) & (ind["sma50"] > ind["sma50"].shift(10)) \
        & (ind["ret20"] > 0.10)
    sig = ok & strong & (ind["rsi2"] < 25)
    for k in (0.0, 0.5):
        S[f"mom_pullback_lim{k}"] = Setup(f"mom_pullback_lim{k}", sig, _limit(ind, k), ind["ret20"])
    S["mom_pullback_close"] = Setup("mom_pullback_close", sig, None, ind["ret20"])

    # 5. breakout: close at a 20-day high on 2x volume, closing strong
    sig = ok & (c >= ind["hi20"]) & (ind["volx"] >= 2) & (ind["ibs"] >= 0.7) & (ind["ret1"] >= 0.02) \
        & (c > ind["sma50"])
    S["breakout_close"] = Setup("breakout_close", sig, None, ind["volx"])
    S["breakout_retest"] = Setup("breakout_retest", sig, _limit(ind, 0.5), ind["volx"])

    # 6. capitulation day: -2.5 ATR day on 2x volume, long-term trend not broken
    sig = ok & (ind["ret1"] < -2.5 * ind["atrp"]) & (ind["volx"] >= 2) & (c > ind["sma200"] * 0.9)
    S["capitulation_close"] = Setup("capitulation_close", sig, None, -ind["ret1"])
    S["capitulation_lim0.5"] = Setup("capitulation_lim0.5", sig, _limit(ind, 0.5), -ind["ret1"])

    if regime is not None:                     # same setups, only when the small-cap market is above its 20 DMA
        good = (regime["idx"] > regime["idx_sma20"]).reindex(c.index).fillna(False)
        for name in list(S):
            s = S[name]
            S[name + "+mkt"] = Setup(name + "+mkt", s.sig & pd.DataFrame(
                np.repeat(good.to_numpy()[:, None], c.shape[1], axis=1), index=c.index, columns=c.columns),
                s.zone, s.score)
    return S


# ── exits ───────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Exit:
    name: str
    tp: float | None = None          # target as a fraction of entry
    sl_atr: float | None = None      # stop = entry - sl_atr * ATR(at signal)
    hold: int = 1                    # last day to hold, in trading days after entry (1 = sell T+1 at the latest)
    sma5: bool = False               # also sell at a close above the 5 DMA
    at_open: bool = False            # sell at the next morning's open (market order in the pre-open)
    trig: bool = False               # set-and-forget version of the 5-DMA exit: each morning a limit sell at
                                     # min(target, average of the last 4 closes) — the price above which the
                                     # day's close would sit above its 5 DMA
    trig_floor: float | None = None  # …but never below entry × (1 + floor)


EXITS = [
    Exit("T+1 open", at_open=True),
    Exit("T+1 close", hold=1),
    Exit("T+1 tp2%", tp=0.02, hold=1),
    Exit("T+1 tp3%", tp=0.03, hold=1),
    Exit("2d close", hold=2),
    Exit("3d tp3% sma5", tp=0.03, hold=3, sma5=True),
    Exit("5d tp4% sma5", tp=0.04, hold=5, sma5=True),
    Exit("5d tp4% sma5 sl2atr", tp=0.04, sl_atr=2.0, hold=5, sma5=True),
    Exit("3d tp3%", tp=0.03, hold=3),
    Exit("5d tp4%", tp=0.04, hold=5),
    Exit("5d tp4% trig", tp=0.04, hold=5, trig=True),
    Exit("5d tp4% trig>=0.5%", tp=0.04, hold=5, trig=True, trig_floor=0.005),
]


def exit_trade(A: dict, j: int, i0: int, entry: float, atr: float, ex: Exit) -> tuple[int, float, str]:
    """Walk forward from the day after entry. Returns (exit day index, exit price before costs, reason)."""
    o, h, l, c, s5 = A["open"], A["high"], A["low"], A["close"], A["sma5"]
    T = o.shape[0]
    tgt = entry * (1 + ex.tp) if ex.tp else None
    stp = entry - ex.sl_atr * atr if ex.sl_atr else None
    k, held = i0, 0
    while k + 1 < T:
        k += 1
        if np.isnan(c[k, j]):                   # not traded that day (suspension / data gap)
            continue
        held += 1
        if ex.at_open:
            return k, o[k, j] * (1 - SLIP), "open"
        lim, why = tgt, "target"
        if ex.trig and k >= 4:
            tr = float(np.nanmean(c[k - 4:k, j]))
            if ex.trig_floor is not None:
                tr = max(tr, entry * (1 + ex.trig_floor))
            if tgt is None or tr < tgt:
                lim, why = tr, "5dma"
        if stp is not None and o[k, j] <= stp:
            return k, o[k, j] * (1 - SLIP), "stop"
        if lim is not None and o[k, j] >= lim:
            return k, o[k, j], why
        hit_s = stp is not None and l[k, j] <= stp
        hit_t = lim is not None and h[k, j] >= lim * (1 + THROUGH)
        if hit_s:                                # both inside one bar → assume the stop came first
            return k, stp * (1 - SLIP), "stop"
        if hit_t:
            return k, lim, why
        if held >= ex.hold:
            return k, c[k, j] * (1 - SLIP), "time"
        if ex.sma5 and c[k, j] > s5[k, j]:
            return k, c[k, j] * (1 - SLIP), "sma5"
    return k, c[k, j] * (1 - SLIP), "data end"  # still held when the data ends ("open" = sold at the open)


def arrays(ind: dict) -> dict[str, np.ndarray]:
    return {k: ind[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close", "sma5", "atr")}


def entry_fill(A: dict, zone: np.ndarray | None, t: int, j: int) -> tuple[int, float] | None:
    """Day index and price of the fill for a signal on day t, or None if the order never filled."""
    if zone is None:                             # buy at the signal day's close
        return t, A["close"][t, j] * (1 + SLIP)
    if t + 1 >= A["open"].shape[0]:
        return None
    z = zone[t, j]
    o, l = A["open"][t + 1, j], A["low"][t + 1, j]
    if np.isnan(z) or np.isnan(l) or l > z * (1 - THROUGH):
        return None
    return t + 1, min(o, z)


# ── trade-level event study (every signal, no capital limit) ───────────────

def event_study(ind: dict, A: dict, setup: Setup, ex: Exit, start: str, end: str,
                pos_value: float = 33000.0) -> pd.DataFrame:
    sig = setup.sig.to_numpy(dtype=bool)
    zone = None if setup.zone is None else setup.zone.to_numpy(dtype=float)
    dates = ind["close"].index
    syms = ind["close"].columns
    t0, t1 = dates.searchsorted(pd.Timestamp(start)), dates.searchsorted(pd.Timestamp(end), side="right")
    rows = []
    for t, j in zip(*np.nonzero(sig[t0:t1])):
        t += t0
        f = entry_fill(A, zone, t, j)
        if f is None:
            rows.append((dates[t], syms[j], False, np.nan, np.nan, None, np.nan, 0))
            continue
        i0, px = f
        k, xp, why = exit_trade(A, j, i0, px, A["atr"][t, j], ex)
        qty = pos_value / px
        net = (qty * xp - sell_cost(qty * xp)) - (qty * px + buy_cost(qty * px))
        rows.append((dates[t], syms[j], True, px, xp, why, net / (qty * px), k - i0))
    return pd.DataFrame(rows, columns=["d", "sym", "filled", "entry", "exit", "why", "ret", "days"])


def summarize(tr: pd.DataFrame) -> dict:
    f = tr[tr["filled"]]
    n = len(f)
    if not n:
        return {"signals": len(tr), "trades": 0}
    r = f["ret"]
    wins, losses = r[r > 0].sum(), -r[r <= 0].sum()
    return {"signals": len(tr), "trades": n, "fill%": round(100 * n / len(tr), 1),
            "win%": round(100 * (r > 0).mean(), 1), "avg%": round(100 * r.mean(), 3),
            "med%": round(100 * r.median(), 3), "pf": round(wins / losses, 2) if losses else np.inf,
            "t": round(r.mean() / (r.std(ddof=1) / np.sqrt(n)), 2) if n > 2 else np.nan,
            "tgt%": round(100 * (f["why"] == "target").mean(), 1), "days": round(f["days"].mean(), 2)}


# ── ₹ portfolio simulation ──────────────────────────────────────────────────

@dataclass
class Book:
    cash: float                                   # usable now
    pending: list = field(default_factory=list)   # (usable from day index, ₹)
    pos: list = field(default_factory=list)       # dicts
    trades: list = field(default_factory=list)


def simulate(ind: dict, A: dict, setup: Setup, ex: Exit, start: str, end: str, capital: float = 100000.0,
             slots: int = 3, mode: str = "orders", seed: int = 0, monthly_fixed: float = 0.0,
             overrides: dict | None = None, real_only: bool = False) -> dict:
    """mode 'orders': each evening place limit (or 3:15 market) buys for the top-scored candidates, as many as
    free slots and usable cash allow — works with the free Kite Personal app.
    mode 'gtt'   : a GTT (trigger = zone) on every candidate, each for one slot's quantity at the zone price. When
    more trigger than slots are free, the best-scored are taken (daily bars can't tell which triggered first);
    a trigger the usable cash can't cover is rejected, as Kite would.
    mode 'agent' : like 'gtt' but a random order among the day's touches — the unbiased back-test of watching
    every zone (GTTs, or live ticks).
    monthly_fixed: ₹ deducted at each month start (API plan, static-IP server).
    overrides    : the live book's record of what really happened, replacing the rule's paper fills —
        {"drop": {(sym, day)}               paper buy that didn't happen,
         "buy":  {(sym, day): (qty, price)} your actual buy (replaces the paper fill that day, or adds one),
         "sell": {(sym, day): price}        your actual sale of the position open that day,
         "hold": {(sym, day)}               the rule's exit that day didn't happen; held until a recorded sale}
    real_only    : the live book before automation — the rule's buys are only proposals; a position exists only
                   once you've recorded the buy ("buy" overrides). Exits of recorded positions follow the rule.
    Besides the equity curve and closed trades it returns the book at `end`: open positions, the cash usable on
    the next trading day, and equity."""
    rng = np.random.default_rng(seed)
    ov = overrides or {}
    drop, real_buy = set(ov.get("drop", ())), dict(ov.get("buy", {}))
    real_sell, hold = dict(ov.get("sell", {})), set(ov.get("hold", ()))
    sig = setup.sig.to_numpy(dtype=bool)
    score = setup.score.to_numpy(dtype=float)
    zone = None if setup.zone is None else setup.zone.to_numpy(dtype=float)
    dates = ind["close"].index
    syms = list(ind["close"].columns)
    col = {s: j for j, s in enumerate(syms)}
    C = A["close"]
    t0, t1 = dates.searchsorted(pd.Timestamp(start)), dates.searchsorted(pd.Timestamp(end), side="right")
    b = Book(cash=capital)
    curve = []
    last_close = np.full(C.shape[1], np.nan)

    def equity(i: int) -> float:
        held = 0.0
        for p in b.pos:
            px = C[i, p["j"]] if not np.isnan(C[i, p["j"]]) else last_close[p["j"]]
            held += p["qty"] * (px if not np.isnan(px) else p["entry"])
        return b.cash + sum(a for _, a in b.pending) + held

    for i in range(t0, t1):
        day = dates[i].strftime("%Y-%m-%d")
        last_close = np.where(np.isnan(C[i]), last_close, C[i])
        if monthly_fixed and (i == t0 or dates[i].month != dates[i - 1].month):
            b.cash -= monthly_fixed
        # money from earlier sales becomes usable
        b.cash += sum(a for d, a in b.pending if d <= i)
        b.pending = [(d, a) for d, a in b.pending if d > i]
        eq_open = equity(i - 1) if i > t0 else capital
        held_syms = {p["j"] for p in b.pos}
        free = slots - len(b.pos)
        bought_today: set[int] = set()

        def buy(j: int, px: float, day_i: int, t_sig: int, qty: int, strict: bool = False,
                src: str = "paper") -> None:
            """qty is the order's quantity, fixed when it was placed; strict = rejected if cash can't cover it."""
            if (syms[j], day) in drop:
                return
            if (syms[j], day) in real_buy:
                qty, px = real_buy[(syms[j], day)]
                src = "real"
            if qty < 1:
                return
            cost = qty * px + buy_cost(qty * px)
            if cost > b.cash and src == "paper":
                if strict:
                    return
                qty = int((b.cash / (1 + STT + STAMP + 0.0001)) // px)
                if qty < 1:
                    return
                cost = qty * px + buy_cost(qty * px)
            b.cash -= cost
            bought_today.add(j)
            b.pos.append({"j": j, "qty": qty, "entry": px, "i0": day_i, "t": t_sig, "cost": cost,
                          "atr": A["atr"][t_sig, j], "src": src})

        # 1. limit-zone entries for today, from yesterday's evening analysis
        if zone is not None and i - 1 >= 0 and free > 0 and not real_only:
            t = i - 1
            cand = [j for j in np.nonzero(sig[t])[0] if j not in held_syms and not np.isnan(score[t, j])]
            if mode == "orders":
                cand.sort(key=lambda j: -score[t, j])
                placed = []
                budget = b.cash
                for j in cand:
                    if len(placed) >= free:
                        break
                    need = min(eq_open / slots, budget)
                    if need < zone[t, j]:
                        break
                    placed.append((j, int(need // zone[t, j])))
                    budget -= need
                for j, q in placed:
                    f = entry_fill(A, zone, t, j)
                    if f:
                        buy(j, f[1], f[0], t, q)
            else:  # gtt / agent: every candidate's zone is live; free slots and cash decide who gets filled
                touched = [j for j in cand if entry_fill(A, zone, t, j)]
                if mode == "gtt":
                    touched.sort(key=lambda j: -score[t, j])
                else:
                    rng.shuffle(touched)
                for j in touched:
                    if len(b.pos) >= slots:
                        break
                    f = entry_fill(A, zone, t, j)
                    buy(j, f[1], f[0], t, int((eq_open / slots) // zone[t, j]), strict=(mode == "gtt"))
        # your own buys that the rule's orders didn't produce
        for (s, d), (q, px) in real_buy.items():
            if d == day and s in col and col[s] not in bought_today:
                buy(col[s], px, i, max(i - 1, 0), q, src="real")
        # 2. exits (never on the entry day)
        keep = []
        for p in b.pos:
            s = syms[p["j"]]
            if p["i0"] >= i:
                keep.append(p)
                continue
            if (s, day) in real_sell:
                k, xp, why = i, real_sell[(s, day)], "you sold"
            else:
                if p.get("exit") is None:
                    p["exit"] = exit_trade(A, p["j"], p["i0"], p["entry"], p["atr"], ex)
                k, xp, why = p["exit"]
                if why == "data end":                             # no exit yet: the data ends first
                    keep.append(p)
                    continue
                if k == i and (s, day) in hold:                   # the rule's exit didn't happen: held on
                    p["held_on"] = day
                    keep.append(p)
                    continue
            if k != i:
                keep.append(p)
                continue
            val = p["qty"] * xp
            proceeds = val - sell_cost(val)
            b.pending.append((i + 1, proceeds))          # usable from the next trading day
            b.trades.append({"sym": s, "signal": dates[p["t"]], "buy": dates[p["i0"]],
                             "sell": dates[i], "entry": p["entry"], "exit": xp, "qty": p["qty"],
                             "pnl": proceeds - p["cost"], "ret": proceeds / p["cost"] - 1, "why": why,
                             "src": p["src"]})
        b.pos = keep
        # 3. close entries (2:30 pm analysis, buy before 3:15) with cash usable today
        free = slots - len(b.pos)
        if zone is None and free > 0 and not real_only:
            held_syms = {p["j"] for p in b.pos}
            cand = [j for j in np.nonzero(sig[i])[0] if j not in held_syms and not np.isnan(score[i, j])]
            if mode == "orders":
                cand.sort(key=lambda j: -score[i, j])
            else:
                rng.shuffle(cand)
            for j in cand[:free]:
                px = C[i, j] * (1 + SLIP)
                buy(j, px, i, i, int(min(eq_open / slots, b.cash) // px))
        curve.append((dates[i], equity(i), b.cash, len(b.pos)))
    eq = pd.DataFrame(curve, columns=["d", "equity", "cash", "positions"]).set_index("d")
    tr = pd.DataFrame(b.trades)
    last = t1 - 1
    open_pos = [{"sym": syms[p["j"]], "qty": p["qty"], "entry": p["entry"], "cost": p["cost"],
                 "buy": dates[p["i0"]].strftime("%Y-%m-%d"), "src": p["src"], "held_on": p.get("held_on"),
                 "days_held": int(np.sum(~np.isnan(C[p["i0"] + 1:last + 1, p["j"]]))) if last > p["i0"] else 0}
                for p in b.pos]
    return {"equity": eq, "trades": tr, "open": open_pos,
            "cash_next": b.cash + sum(a for _, a in b.pending),
            "equity_end": equity(last) if t1 > t0 else capital}


def perf(res: dict, capital: float = 100000.0) -> dict:
    eq, tr = res["equity"]["equity"], res["trades"]
    if eq.empty:
        return {}
    dd = eq / eq.cummax() - 1
    days = len(eq)
    total = eq.iloc[-1] / capital - 1
    daily = eq.pct_change().dropna()
    out = {"final": round(eq.iloc[-1]), "ret%": round(100 * total, 2),
           "per_month%": round(100 * ((1 + total) ** (21 / days) - 1), 2),
           "maxDD%": round(100 * dd.min(), 2),
           "sharpe": round(daily.mean() / daily.std() * np.sqrt(250), 2) if daily.std() > 0 else np.nan,
           "trades": len(tr)}
    if len(tr):
        out |= {"win%": round(100 * (tr["ret"] > 0).mean(), 1), "avg%": round(100 * tr["ret"].mean(), 2),
                "best%": round(100 * tr["ret"].max(), 1), "worst%": round(100 * tr["ret"].min(), 1),
                "exposure%": round(100 * (1 - (res["equity"]["cash"] / res["equity"]["equity"]).mean()), 1)}
    return out
