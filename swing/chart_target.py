"""A chart-based sell target, shown beside the rule's limit in the swing plan and scored against it afterwards.

The rule's limit (swing/engine.py: lower of +4% and the 5-DMA level, never below +0.5%) never looks at overhead
resistance. The chart target takes the nearest level above BOTH the rule's limit and the close that the chart says
will stop a bounce, and puts the limit just under it:

  levels : 20 DMA, 50 DMA, and the last 60 sessions' swing highs (a day whose high is the highest of the 3 sessions
           either side — so a pivot only counts once 3 sessions have passed: no look-ahead)
  target : the lowest level that is above max(rule limit, close) by 0.2%, at most entry +8%; the limit sits 0.2% under
           it. No such level → the rule's limit stays (source "rule").

It is a SUGGESTION shown for evaluation, not what the back-test chose. Two checks keep it honest (see
`history_compare` and `check_plans`; both are written into data/swing/live/paper.json each evening and read by
tracker/review.py): the rule vs the chart target over every historical signal, and what each plan actually suggested
vs what the session did.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from swing import engine as E

BAND = 0.002           # a level must be 0.2% above the rule's limit / close; the limit sits 0.2% under it
CAP = 0.08             # never ask for more than entry +8%
PIVOT, LOOKBACK = 3, 60


def prep(ind: dict) -> dict:
    return {k: ind[k].to_numpy(dtype=float) for k in ("open", "high", "close", "sma20", "sma50")}


def levels(P: dict, t: int, j: int) -> list[tuple[str, float]]:
    out = []
    for name in ("sma20", "sma50"):
        v = P[name][t, j]
        if np.isfinite(v):
            out.append((name.replace("sma", "") + " DMA", float(v)))
    h = P["high"][:, j]
    for i in range(max(PIVOT, t - LOOKBACK), t - PIVOT + 1):          # pivot needs PIVOT sessions after it
        w = h[i - PIVOT:i + PIVOT + 1]
        if np.isfinite(h[i]) and h[i] >= np.nanmax(w):
            out.append((f"swing high", float(h[i])))
    return out


def tick_down(px: float) -> float:
    tick = 0.01 if px < 250 else 0.05 if px < 1000 else 0.10
    return round(np.floor(px / tick + 1e-9) * tick, 2)


def chart_limit(P: dict, t: int, j: int, entry: float, rule_lim: float) -> tuple[float, str]:
    """(limit price, level used) from data up to session t's close."""
    floor = max(rule_lim, float(P["close"][t, j])) * (1 + BAND)
    ok = [(v, n) for n, v in levels(P, t, j) if v >= floor and v <= entry * (1 + CAP)]
    if not ok:
        return rule_lim, "rule"
    v, n = min(ok)
    return max(tick_down(v * (1 - BAND)), rule_lim), n


def _walk(A: dict, P: dict, j: int, i0: int, entry: float, hold: int, rule: bool, tp=0.04, fl=0.005):
    """Same fills as engine.exit_trade ('5d tp4% trig>=0.5%'), with the limit from the rule or the chart target."""
    o, h, c = A["open"], A["high"], A["close"]
    T, k, held = o.shape[0], i0, 0
    while k + 1 < T:
        k += 1
        if np.isnan(c[k, j]):
            continue
        held += 1
        lim = max(min(entry * (1 + tp), float(np.nanmean(c[k - 4:k, j]))), entry * (1 + fl)) if k >= 4 else entry * (1 + tp)
        if not rule:
            lim = chart_limit(P, k - 1, j, entry, lim)[0]
        if o[k, j] >= lim:
            return k, o[k, j]
        if h[k, j] >= lim * (1 + E.THROUGH):
            return k, lim
        if held >= hold:
            return k, c[k, j] * (1 - E.SLIP)
    return k, c[k, j] * (1 - E.SLIP)


def _stats(rows: list[tuple[float, int]]) -> dict:
    if not rows:
        return {"n": 0}
    r = np.array([x[0] for x in rows])
    return {"n": len(r), "win%": round(float((r > 0).mean() * 100), 1), "avg%": round(float(r.mean() * 100), 2),
            "median%": round(float(np.median(r) * 100), 2), "days": round(float(np.mean([x[1] for x in rows])), 1),
            "worst%": round(float(r.min() * 100), 1)}


def history_compare(ind: dict, A: dict, setup, ex, start: str, since: str | None = None) -> dict:
    """Every filled signal from `start`: the rule's exit vs the chart target's, net of Zerodha charges.
    `since` (the book's start) adds the same for the trades from the live book's start."""
    P = prep(ind)
    sig = setup.sig.to_numpy(bool)
    zone = setup.zone.to_numpy(float)
    dates = ind["close"].index
    t0 = dates.searchsorted(pd.Timestamp(start))
    rows = {"rule": [], "chart": []}
    late = {"rule": [], "chart": []}
    for t, j in zip(*np.nonzero(sig[t0:])):
        t += t0
        f = E.entry_fill(A, zone, t, j)
        if f is None:
            continue
        i0, px = f
        for name in rows:
            k, xp = _walk(A, P, j, i0, px, ex.hold, name == "rule")
            q = 33000.0 / px
            net = (q * xp - E.sell_cost(q * xp)) - (q * px + E.buy_cost(q * px))
            rows[name].append((net / (q * px), k - i0))
            if since and dates[i0] >= pd.Timestamp(since):
                late[name].append((net / (q * px), k - i0))
    out = {"from": start, "rule": _stats(rows["rule"]), "chart": _stats(rows["chart"])}
    if since:
        out["since_start"] = {"from": since, "rule": _stats(late["rule"]), "chart": _stats(late["chart"])}
    return out


def check_plans(plans_dir: Path, ind: dict) -> list[dict]:
    """For every saved plan whose session has now happened: did the day trade up to the rule's limit and to the chart
    target? (high through it, or an open above it) — the forward test of what was actually suggested."""
    dates = ind["close"].index
    H, O = ind["high"], ind["open"]
    out = []
    for f in sorted(plans_dir.glob("plan_*.json")):
        plan = json.loads(f.read_text())
        d = pd.Timestamp(plan["plan_for"])
        if d not in dates:
            continue
        for s in plan.get("sells", []):
            if s.get("chart_target") is None or s["sym"] not in H.columns:
                continue
            hi, op = float(H.at[d, s["sym"]]), float(O.at[d, s["sym"]])
            hit = lambda lim: bool(op >= lim or hi >= lim * (1 + E.THROUGH))       # noqa: E731
            out.append({"plan_for": plan["plan_for"], "sym": s["sym"], "entry": s["entry"], "rule": s["limit"],
                        "chart": s["chart_target"], "level": s.get("chart_level"), "open": round(op, 2),
                        "high": round(hi, 2), "rule_hit": hit(s["limit"]), "chart_hit": hit(s["chart_target"])})
    return out
