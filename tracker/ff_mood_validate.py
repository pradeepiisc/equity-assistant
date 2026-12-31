"""
How close our rebuild of FF's Market Mood gets (`python -m tracker ff-mood --validate`; weekly from the tick).

Split by date, never by hash: daily breadth is autocorrelated, so the first 75 % of FF's sessions fit and the last 25 %
are held out. For each widget the definition (universe, average type, RSI period / method / level, 52-week window …)
that matches FF best on the fit days is picked and scored on the held-out days: mean absolute error and the share of
days within 2 pt (counts: within 2 pt of the universe's size). Labels: FF's momentum bands are fixed in its page
script, so only whether our number lands in FF's band is scored (against always-the-majority band); FF states its
mood label for one day per pull, so the label check grows with the days collected. Then breadth.backtest() compares
the holdings basket's next 20 sessions under four regimes: holdings only, FF's mood, our mood, holdings + market.

Writes data/tracker/evals/ff-mood-validation-<date>.md (with the change since the last report), kv
ff_mood_validation_history, and a proposal data/tracker/mood/defs-proposed.json (`--adopt` makes it the one in use).
The combined regime is reported only (owner's choice, 1 Jan 2027: shadow): it never replaces the card's rule here.
"""
from __future__ import annotations

import itertools
import json
import sqlite3

import numpy as np
import pandas as pd

from . import ff_mood as fm
from .config import TRACKER_DIR
from .util import now_ist

EVALS = TRACKER_DIR / "evals"
FIT_SHARE = 0.75
WITHIN = 2.0
MIN_LABEL_DAYS = 10
WIDGET_NAMES = {"dma": "% below DMA 20 / 50 / 200", "rsi": "Momentum (% of stocks, RSI above a level)",
                "obos": "Overbought / oversold (counts)", "hl52": "52-week highs / lows (counts)",
                "moves": "Up / down 3-5-10-20 % on the day (counts)", "trade": "Monthly trade, Nifty 500 (₹ k cr)"}


def split(idx: pd.DatetimeIndex) -> tuple[pd.DatetimeIndex, pd.DatetimeIndex]:
    idx = pd.DatetimeIndex(sorted(idx))
    k = int(round(len(idx) * FIT_SHARE))
    return idx[:k], idx[k:]


def err(ours: pd.Series, ff: pd.Series, days: pd.DatetimeIndex, denom: pd.Series | None = None) -> dict:
    """MAE, bias and the share within 2 pt (counts: |error| as % of `denom`, the universe size) on `days`."""
    e = (ours.reindex(days) - ff.reindex(days)).dropna()
    if e.empty:
        return {"n": 0, "mae": None, "bias": None, "within2": None}
    pts = e if denom is None else e / denom.reindex(e.index).replace(0, np.nan) * 100
    return {"n": int(len(e)), "mae": round(float(e.abs().mean()), 3), "bias": round(float(e.mean()), 3),
            "within2": round(float((pts.abs() <= WITHIN).mean() * 100), 1)}


def implied_count(FF: dict, lo: int = 300, hi: int = 4000) -> pd.Series:
    """FF's number of stocks per session, read off its three DMA percentages (4 decimals): the one count that turns
    all three into whole numbers of stocks; NaN where none or several fit."""
    ws = [FF[f"below{w}"] for w in (20, 50, 200) if len(FF.get(f"below{w}", []))]
    if not ws:
        return pd.Series(dtype=float)
    ys = np.arange(lo, hi)
    out = {}
    for d in ws[0].index:
        ok = np.ones(len(ys), bool)
        for s in ws:
            v = s.get(d)
            if v is None or np.isnan(v):
                continue
            k = v * ys / 100
            ok &= np.abs(k - np.round(k)) < ys * 0.0000501 / 100 + 1e-9
        c = ys[ok]                                 # 2n, 3n … fit whenever n does: take n when the rest are its multiples
        out[d] = float(c[0]) if len(c) and all(abs(x / c[0] - round(x / c[0])) < 0.002 for x in c) else np.nan
    return pd.Series(out)


TIE = 0.05                        # pt: DMA fits this close count as a tie, broken by FF's implied number of stocks


def _best(cands: list[dict]) -> dict | None:
    ok = [c for c in cands if c.get("fit") is not None and not np.isnan(c["fit"])]
    return min(ok, key=lambda c: c["fit"]) if ok else None


# ── per widget ──────────────────────────────────────────────────────────────

def fit_dma(M, FF, fit, held, U) -> dict:
    C = M["C"]
    cands = []
    for kind, minp in itertools.product(("ema", "sma"), ("1", "w")):
        mas = {w: fm.moving(C, w, kind, 1 if minp == "1" else w) for w in (20, 50, 200)}
        for un, Um in U.items():
            per = {w: fm.pct_below(C, Um, mas[w]) for w in (20, 50, 200)}
            f = [err(per[w], FF[f"below{w}"], fit)["mae"] for w in (20, 50, 200)]
            if any(v is None for v in f):
                continue
            cands.append({"def": {"universe": un, "kind": kind, "minp": 1 if minp == "1" else "w"},
                          "fit": float(np.mean(f)), "series": per})
    b = _best(cands)
    if not b:
        return {}
    implied = implied_count(FF).reindex(fit).dropna()
    for c in cands:
        n = U[c["def"]["universe"]].sum(axis=1).reindex(implied.index)
        c["count_gap"] = float((n - implied).abs().mean()) if len(implied) else None
    ties = [c for c in cands if c["fit"] <= b["fit"] + TIE and c.get("count_gap") is not None]
    if len(ties) > 1:
        b = min(ties, key=lambda c: c["count_gap"])
    d = dict(b["def"])
    if d["minp"] == "w":
        d["minp"] = 200                       # stored as a number: full window (the 20 / 50 widths use min(w, minp))
    return {"def": d, "metrics": {f"below{w}": {"fit": err(b["series"][w], FF[f"below{w}"], fit),
                                                "held": err(b["series"][w], FF[f"below{w}"], held)} for w in (20, 50, 200)},
            "tried": len(cands), "series": b["series"], "count_gap": b.get("count_gap"),
            "implied_days": int(len(implied)),
            "runners": sorted(({"def": c["def"], "fit": round(c["fit"], 3), "count_gap": None if c.get("count_gap") is None
                                else round(c["count_gap"], 1)} for c in cands), key=lambda c: c["fit"])[:5]}


def fit_rsi(M, FF, fit, held, U, R) -> dict:
    cands = []
    for (n, method), Rm in R.items():
        for level in (40, 50, 60):
            for un, Um in U.items():
                s = fm.pct_rsi_above(Rm, Um, level)
                f = err(s, FF["rsi"], fit)["mae"]
                if f is not None:
                    cands.append({"def": {"universe": un, "n": n, "method": method, "level": level}, "fit": f, "s": s})
    b = _best(cands)
    if not b:
        return {}
    return {"def": b["def"], "metrics": {"momentum": {"fit": err(b["s"], FF["rsi"], fit), "held": err(b["s"], FF["rsi"], held)}},
            "tried": len(cands), "series": b["s"],
            "runners": sorted(({"def": c["def"], "fit": round(c["fit"], 3)} for c in cands), key=lambda c: c["fit"])[:5]}


def fit_obos(M, FF, fit, held, U, R) -> dict:
    cands = []
    for (n, method), Rm in R.items():
        if n != 14:
            continue
        for lo, hi in ((30, 70), (20, 80), (25, 75), (40, 60)):
            for un, Um in U.items():
                ob, os_ = fm.count(Rm > hi, Um), fm.count(Rm < lo, Um)
                f = [err(ob, FF["overbought"], fit)["mae"], err(os_, FF["oversold"], fit)["mae"]]
                if None not in f:
                    cands.append({"def": {"universe": un, "n": n, "method": method, "lo": lo, "hi": hi},
                                  "fit": float(np.mean(f)), "ob": ob, "os": os_, "den": Um.sum(axis=1)})
    b = _best(cands)
    if not b:
        return {}
    return {"def": b["def"], "tried": len(cands),
            "metrics": {"overbought": {"fit": err(b["ob"], FF["overbought"], fit, b["den"]),
                                       "held": err(b["ob"], FF["overbought"], held, b["den"])},
                        "oversold": {"fit": err(b["os"], FF["oversold"], fit, b["den"]),
                                     "held": err(b["os"], FF["oversold"], held, b["den"])}},
            "runners": sorted(({"def": c["def"], "fit": round(c["fit"], 2)} for c in cands), key=lambda c: c["fit"])[:5]}


def fit_hl52(M, FF, fit, held, U) -> dict:
    cands = []
    for window, src in itertools.product((245, 250, 252, 260), ("hl", "close")):
        hi, lo = fm.hl52(M, window, src)
        for un, Um in U.items():
            h, l_ = fm.count(hi, Um), fm.count(lo, Um)
            f = [err(h, FF["hi52"], fit)["mae"], err(l_, FF["lo52"], fit)["mae"]]
            if None not in f:
                cands.append({"def": {"universe": un, "window": window, "src": src}, "fit": float(np.mean(f)),
                              "h": h, "l": l_, "den": Um.sum(axis=1)})
    b = _best(cands)
    if not b:
        return {}
    return {"def": b["def"], "tried": len(cands),
            "metrics": {"hi52": {"fit": err(b["h"], FF["hi52"], fit, b["den"]), "held": err(b["h"], FF["hi52"], held, b["den"])},
                        "lo52": {"fit": err(b["l"], FF["lo52"], fit, b["den"]), "held": err(b["l"], FF["lo52"], held, b["den"])}},
            "runners": sorted(({"def": c["def"], "fit": round(c["fit"], 2)} for c in cands), key=lambda c: c["fit"])[:5]}


def fit_moves(M, FF, fit, held, U) -> dict:
    mv = fm.day_moves(M["C"])
    masks = {k: (mv >= th if th > 0 else mv <= th) for k, th in fm.MOVES.items()}
    cands = []
    for un, Um in U.items():
        s = {k: fm.count(m, Um) for k, m in masks.items()}
        f = [err(s[k], FF[k], fit)["mae"] for k in fm.MOVES]
        if None not in f:
            cands.append({"def": {"universe": un}, "fit": float(np.mean(f)), "s": s, "den": (Um & mv.notna()).sum(axis=1)})
    b = _best(cands)
    if not b:
        return {}
    return {"def": b["def"], "tried": len(cands),
            "metrics": {k: {"fit": err(b["s"][k], FF[k], fit, b["den"]), "held": err(b["s"][k], FF[k], held, b["den"])}
                        for k in fm.MOVES},
            "runners": sorted(({"def": c["def"], "fit": round(c["fit"], 2)} for c in cands), key=lambda c: c["fit"])[:5]}


def fit_trade(M, conn, U) -> dict:
    """Monthly: the universe and a scale fitted on the first 75 % of the months both have; FF's moving-average window
    read off FF's own two columns (all months FF gives)."""
    ffm, ffa = fm.ff_series(conn, "trade_month"), fm.ff_series(conn, "trade_ma")
    if ffm.empty:
        return {}
    ffm.index = ffm.index.to_period("M")
    ffa.index = ffa.index.to_period("M")
    win = None
    if not ffa.empty:
        best = min(((float((ffm.rolling(k).mean() - ffa).abs().mean()), k) for k in range(2, 25)), default=None)
        win = {"months": best[1], "mae": round(best[0], 4)} if best else None
    cands = []
    for un in ("n500", "eq", "main", "eq_mc500"):
        if un not in U:
            continue
        ours = fm.trade_monthly(M, U[un])
        ours = ours.iloc[1:-1] if len(ours) > 2 else ours        # the panel's first / current month are partial
        both = ffm.index.intersection(ours.index)
        if len(both) < 6:
            continue
        k = int(round(len(both) * FIT_SHARE))
        fit, held = both[:k], both[k:]
        scale = float((ffm[fit] / ours[fit]).median())
        e = lambda idx: (ours[idx] * scale / ffm[idx] - 1).abs() * 100
        cands.append({"def": {"universe": un, "scale": round(scale, 6)}, "fit": float(e(fit).mean()),
                      "held": round(float(e(held).mean()), 2) if len(held) else None,
                      "held_within5": round(float((e(held) <= 5).mean() * 100), 1) if len(held) else None,
                      "months": [len(fit), len(held)]})
    b = _best(cands)
    if not b:
        return {"ma_window": win}
    return {"def": b["def"], "fit_mape": round(b["fit"], 2), "held_mape": b["held"], "held_within5": b["held_within5"],
            "months": b["months"], "ma_window": win, "tried": len(cands),
            "runners": [{"def": c["def"], "fit": round(c["fit"], 2)} for c in sorted(cands, key=lambda c: c["fit"])]}


# ── labels ──────────────────────────────────────────────────────────────────

def mood_rules(conn: sqlite3.Connection) -> dict:
    """FF's stated mood labels (one a pull) against the gauge rule read both ways; the rule that agrees best."""
    L = fm.ff_labels(conn, "mood")
    out = {"labelled_days": int(len(L)), "labels": sorted(L["label"].unique().tolist()) if len(L) else []}
    rules = [{"kind": k, "lo": lo, "hi": hi} for k in ("below", "above") for lo, hi in ((35, 65), (30, 70), (40, 60))]
    scored = []
    for r in rules:
        agree = int(sum(fm.mood_label(v, r) == lab for v, lab in zip(L["value"], L["label"]))) if len(L) else 0
        scored.append({**r, "agree": agree})
    best = max(scored, key=lambda r: (r["agree"], {k: r[k] for k in ("kind", "lo", "hi")} == fm.MOOD_RULE))
    out["rules"] = scored
    out["rule"] = {k: best[k] for k in ("kind", "lo", "hi")} if len(L) else dict(fm.MOOD_RULE)
    out["enough"] = len(L) >= MIN_LABEL_DAYS and len(out["labels"]) >= 2
    return out


def label_scores(FF, ours_score, ours_mom, fit, held, rule) -> dict:
    """Band / label of our number vs FF's, on the held-out days, against always-the-fit-majority."""
    def acc(ours_lab, ff_lab):
        both = pd.DataFrame({"o": ours_lab, "f": ff_lab}).dropna()
        b_fit, b_held = both.loc[both.index.intersection(fit)], both.loc[both.index.intersection(held)]
        if b_held.empty or b_fit.empty:
            return None
        maj = b_fit["f"].mode().iloc[0]
        return {"held_days": int(len(b_held)), "accuracy": round(float((b_held["o"] == b_held["f"]).mean() * 100), 1),
                "majority": maj, "majority_accuracy": round(float((b_held["f"] == maj).mean() * 100), 1),
                "held_mix": b_held["f"].value_counts().to_dict()}
    mom = acc(ours_mom.map(fm.band), FF["rsi"].map(fm.band))
    mood = acc(ours_score.map(lambda v: fm.mood_label(v, rule)), FF["mood"].map(lambda v: fm.mood_label(v, rule)))
    return {"momentum_band": mom, "mood_label_by_rule": mood}


# ── the four regimes ────────────────────────────────────────────────────────

def regimes(conn: sqlite3.Connection, ours_score: pd.Series, rule: dict) -> dict:
    """Next 5 / 20 sessions of the holdings basket and the 100/50/0 book under each regime, on the sessions where
    all four exist. Mood regimes have no confirmation (FF's label is a daily reading); holdings use breadth's 2."""
    from . import breadth
    C = breadth.closes(conn)
    if C.empty:
        return {}
    F = breadth.frame(C)
    zh = F["regime"]
    to = lambda s: (s / 100) if rule["kind"] == "below" else (1 - s / 100)
    zf = breadth.regimes(to(fm.ff_series(conn, "mood")).reindex(F.index), rule["lo"] / 100, rule["hi"] / 100, 1)
    zo = breadth.regimes(to(ours_score).reindex(F.index), rule["lo"] / 100, rule["hi"] / 100, 1)
    zc = zh.where(zh == zo, 0).where(zh.notna() & zo.notna())
    common = zh.dropna().index.intersection(zf.dropna().index).intersection(zo.dropna().index)
    if len(common) < 30:
        return {"sessions": int(len(common))}
    out = {"sessions": int(len(common)), "from": common[0].date().isoformat(), "to": common[-1].date().isoformat()}
    for name, z in (("holdings", zh), ("ff_mood", zf), ("our_mood", zo), ("holdings_market", zc)):
        r = breadth.backtest(F, z=z.loc[common], window=len(common))
        out[name] = {"book": r.get("book"), "invested": r.get("invested"), "changes": r.get("changes"),
                     "states": {k: {kk: v.get(kk) for kk in ("days", "fw20", "hit20")} for k, v in (r.get("regimes") or {}).items()},
                     "any_fw20": (r.get("any") or {}).get("fw20")}
    return out


# ── run ─────────────────────────────────────────────────────────────────────

def run(conn: sqlite3.Connection, M: dict | None = None, write: bool = True) -> dict:
    from .db import add_event, kv_get, kv_set
    fm.ensure(conn)
    names = ["mood", "rsi", "below20", "below50", "below200", "hi52", "lo52", "overbought", "oversold", *fm.MOVES]
    FF = {m: fm.ff_series(conn, m) for m in names}
    FF["below200"] = FF["below200"] if len(FF["below200"]) else FF["mood"]
    days = FF["below200"].index
    if len(days) < 40:
        return {"ok": False, "error": f"only {len(days)} FF sessions stored"}
    M = M or fm.mats()
    days = days.intersection(M["C"].index)
    fit, held = split(days)
    U = {k: fm.universe(M, k) for k in fm.UNIVERSES}
    U = {k: v for k, v in U.items() if v.sum(axis=1).max() >= 10}
    C = M["C"]
    R = {(n, m): fm.rsi(C, n, m) for n, m in [(9, "wilder"), (12, "wilder"), (13, "wilder"), (14, "wilder"), (21, "wilder"),
                                              (14, "ema"), (14, "sma")]}
    res = {"at": now_ist().isoformat(timespec="seconds"), "date": now_ist().date().isoformat(),
           "fit_days": len(fit), "held_days": len(held),
           "fit_range": [fit[0].date().isoformat(), fit[-1].date().isoformat()],
           "held_range": [held[0].date().isoformat(), held[-1].date().isoformat()],
           "universes": sorted(U), "mcap_snapshots": len(list(fm.MCAP_DIR.glob("*.csv.gz")))}
    W = {"dma": fit_dma(M, FF, fit, held, U), "rsi": fit_rsi(M, FF, fit, held, U, R),
         "obos": fit_obos(M, FF, fit, held, U, R), "hl52": fit_hl52(M, FF, fit, held, U),
         "moves": fit_moves(M, FF, fit, held, U), "trade": fit_trade(M, conn, U)}
    mr = mood_rules(conn)
    score = W["dma"].get("series", {}).get(200, pd.Series(dtype=float))
    mom = W["rsi"].get("series", pd.Series(dtype=float))
    labels = label_scores(FF, score, mom, fit, held, mr["rule"])
    reg = regimes(conn, score, mr["rule"]) if len(score) else {}
    cur = fm.definitions()
    prop = {"version": int(cur.get("version") or 1)}
    for k in ("dma", "rsi", "obos", "hl52", "moves", "trade"):
        prop[k] = W[k].get("def") or cur.get(k)
    prop["mood_rule"] = mr["rule"]
    changed = any(prop[k] != cur.get(k) for k in ("dma", "rsi", "obos", "hl52", "moves", "mood_rule")) or \
        (prop["trade"] or {}).get("universe") != (cur.get("trade") or {}).get("universe")
    if changed:
        prop["version"] += 1
    m200 = (W["dma"].get("metrics") or {}).get("below200", {}).get("held", {})
    mm = (W["rsi"].get("metrics") or {}).get("momentum", {}).get("held", {})
    res.update({"widgets": {k: {kk: vv for kk, vv in v.items() if kk not in ("series",)} for k, v in W.items()},
                "mood": mr, "labels": labels, "regimes": reg, "proposal": prop, "proposal_changed": changed,
                "score_mae": m200.get("mae"), "score_within2": m200.get("within2"),
                "momentum_mae": mm.get("mae"), "momentum_within2": mm.get("within2")})
    if not write:
        return res
    hist = kv_get(conn, "ff_mood_validation_history") or []
    prev = hist[-1] if hist else None
    fm.DEFS_DIR.mkdir(parents=True, exist_ok=True)
    fm.DEFS_PROPOSED.write_text(json.dumps(prop, indent=1))
    EVALS.mkdir(parents=True, exist_ok=True)
    path = EVALS / f"ff-mood-validation-{res['date']}.md"
    path.write_text(report(res, prev, cur))
    res["report"] = str(path)
    hist.append(summary(res))
    kv_set(conn, "ff_mood_validation_history", hist[-60:])
    add_event(conn, sid=None, ts=res["at"], kind="system", type="ff_mood_check", severity="low",
              title=f"FF Market Mood check: our score {res['score_mae']} pt off FF on held-out days "
                    f"({res['score_within2']}% within 2 pt)",
              detail=f"Report {path.name}." + (" New definitions proposed: python -m tracker ff-mood --adopt."
                                                if changed else ""),
              dedupe=f"ff_mood_check:{res['date']}", source="ff_mood")
    conn.commit()
    return res


def summary(res: dict) -> dict:
    w = res.get("widgets") or {}
    held = {m: (v.get("held") or {}) for k in w for m, v in ((w[k].get("metrics") or {}).items())}
    return {"at": res["at"], "date": res["date"], "fit_days": res["fit_days"], "held_days": res["held_days"],
            "score_mae": res.get("score_mae"), "score_within2": res.get("score_within2"),
            "momentum_mae": res.get("momentum_mae"), "momentum_within2": res.get("momentum_within2"),
            "held": {m: {"mae": v.get("mae"), "within2": v.get("within2")} for m, v in held.items()},
            "trade_held_mape": (w.get("trade") or {}).get("held_mape"),
            "labelled_days": (res.get("mood") or {}).get("labelled_days"),
            "momentum_band_acc": ((res.get("labels") or {}).get("momentum_band") or {}).get("accuracy"),
            "mood_label_acc": ((res.get("labels") or {}).get("mood_label_by_rule") or {}).get("accuracy"),
            "books": {k: (v.get("book") or {}).get("ret") for k, v in (res.get("regimes") or {}).items() if isinstance(v, dict)},
            "proposal_changed": res.get("proposal_changed")}


# ── report ──────────────────────────────────────────────────────────────────

def _f(v, nd=2, suf=""):
    return "—" if v is None else f"{v:.{nd}f}{suf}" if isinstance(v, (int, float)) else str(v)


def _delta(now, before, nd=2):
    if now is None or before is None:
        return ""
    d = now - before
    return f" ({'+' if d >= 0 else '−'}{abs(d):.{nd}f})"


def report(res: dict, prev: dict | None, cur: dict) -> str:
    L = [f"# FF Market Mood — how close our rebuild gets, {res['date']}", "",
         "Observations only: FF values are never alert levels, and nothing here says buy or sell.", "",
         f"- FF sessions stored: {res['fit_days'] + res['held_days']} — fit on the first {res['fit_days']} "
         f"({res['fit_range'][0]} → {res['fit_range'][1]}), held out the last {res['held_days']} "
         f"({res['held_range'][0]} → {res['held_range'][1]}). Split by date (breadth is autocorrelated), not by hash.",
         f"- Universes tried: {', '.join(res['universes'])}; NSE market-cap snapshots on file: {res['mcap_snapshots']}.",
         ""]
    if prev:
        L += [f"## Change since the last report ({prev['date']})", "",
              f"- Our mood score (% below DMA200), held out: {_f(res.get('score_mae'))} pt MAE{_delta(res.get('score_mae'), prev.get('score_mae'))}, "
              f"{_f(res.get('score_within2'), 1, '%')} within 2 pt{_delta(res.get('score_within2'), prev.get('score_within2'), 1)}",
              f"- Momentum, held out: {_f(res.get('momentum_mae'))} pt MAE{_delta(res.get('momentum_mae'), prev.get('momentum_mae'))}, "
              f"{_f(res.get('momentum_within2'), 1, '%')} within 2 pt{_delta(res.get('momentum_within2'), prev.get('momentum_within2'), 1)}",
              f"- FF mood labels collected: {(res.get('mood') or {}).get('labelled_days')} (was {prev.get('labelled_days')})", ""]
        ph = prev.get("held") or {}
        rows = []
        for k, w in (res.get("widgets") or {}).items():
            for m, v in (w.get("metrics") or {}).items():
                h, p = v.get("held") or {}, ph.get(m) or {}
                rows.append(f"| {m} | {_f(h.get('mae'))}{_delta(h.get('mae'), p.get('mae'))} | "
                            f"{_f(h.get('within2'), 1, '%')}{_delta(h.get('within2'), p.get('within2'), 1)} |")
        if rows:
            L += ["| Metric | Held-out MAE (change) | Within 2 pt (change) |", "|---|---|---|", *rows, ""]
    else:
        L += ["First report: no earlier one to compare with.", ""]
    L += ["## Numbers: the definition that matches FF on the fit days, scored on the held-out days", ""]
    for k, w in (res.get("widgets") or {}).items():
        L.append(f"### {WIDGET_NAMES.get(k, k)}")
        if not w or not w.get("def"):
            L += ["No fit (FF has no data, or no candidate had enough stocks).", ""]
            continue
        L.append(f"- Definition: `{json.dumps(w['def'])}` (in use: `{json.dumps(cur.get(k))}`; {w.get('tried')} tried)")
        if k == "trade":
            L.append(f"- Months fit / held out: {w['months'][0]} / {w['months'][1]}; mean abs error {_f(w.get('fit_mape'), 1, '%')} "
                     f"fit, **{_f(w.get('held_mape'), 1, '%')} held out**, {_f(w.get('held_within5'), 0, '%')} of held-out months within 5 %")
            if w.get("ma_window"):
                L.append(f"- FF's moving average = the last {w['ma_window']['months']} months (mean gap on FF's own "
                         f"columns {w['ma_window']['mae']}).")
            L.append("")
            continue
        L += ["", "| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |", "|---|---|---|---|---|"]
        for m, v in (w.get("metrics") or {}).items():
            L.append(f"| {m} | {_f(v['fit']['mae'])} | **{_f(v['held']['mae'])}** | {_f(v['held']['bias'], 2)} | "
                     f"{_f(v['held']['within2'], 1, '%')} |")
        if k == "dma" and w.get("count_gap") is not None:
            L += ["", f"Number of stocks: FF's own count, read off its percentages on {w.get('implied_days')} fit days, is "
                      f"{_f(w['count_gap'], 0)} stocks from this universe's on average. Fits within {TIE} pt of the best "
                      "count as a tie, which the closer count breaks."]
        if k in ("obos", "hl52", "moves"):
            L.append("")
            L.append("Counts: MAE in stocks; within 2 pt = the miss is ≤ 2 % of the universe's size that day.")
        if w.get("runners"):
            others = [r for r in w["runners"] if r["def"] != w["def"]][:3]
            L += ["", "Next best on the fit days (mean fit MAE): " + "; ".join(f"`{json.dumps(r['def'])}` {r['fit']}" for r in others)]
        L.append("")
    mr, lab = res.get("mood") or {}, res.get("labels") or {}
    L += ["## Labels", "",
          "**Momentum bands** are fixed in FF's page script (<25 Extreme Weak, <50 Weak, <75 Strong, else Extreme Strong): "
          "nothing to fit. Scored: does our momentum land in the band FF's own number is in?"]
    mb = lab.get("momentum_band")
    L.append(f"- Held out ({mb['held_days']} days): **{mb['accuracy']}%** same band; always '{mb['majority']}' "
             f"would score {mb['majority_accuracy']}%. FF's bands on those days: {mb['held_mix']}." if mb else "- No data.")
    L += ["", "**Mood label (Bull / Dull / Bear).** FF states it for the latest day of each pull only, with no history — "
          f"labels collected so far: {mr.get('labelled_days', 0)} ({', '.join(mr.get('labels') or []) or 'none'})."]
    if not mr.get("enough"):
        L.append(f"- Not enough yet to fit the rule (needs ≥ {MIN_LABEL_DAYS} labelled days and two different labels). "
                 f"Until then the rule is FF's gauge (cuts 35 / 65) read on the % below DMA200, the only reading that fits "
                 f"FF's first label ('Bull Market' at 67.5 % below).")
    L.append("- Agreement of each rule with the labels FF stated: " +
             "; ".join(f"{r['kind']} {r['lo']}/{r['hi']}: {r['agree']}" for r in mr.get("rules") or []))
    ml = lab.get("mood_label_by_rule")
    if ml:
        L.append(f"- With the rule in use (`{json.dumps(mr.get('rule'))}`) applied to both numbers, held out "
                 f"({ml['held_days']} days): **{ml['accuracy']}%** same label as FF's number gives; always '{ml['majority']}' "
                 f"{ml['majority_accuracy']}%. FF-rule labels on those days: {ml['held_mix']}.")
    reg = res.get("regimes") or {}
    L += ["", "## Regimes: the holdings basket's next 20 sessions (breadth.backtest)", ""]
    if not reg.get("holdings"):
        L.append(f"Not enough common sessions ({reg.get('sessions', 0)}).")
    else:
        L += [f"{reg['sessions']} sessions where all four exist ({reg['from']} → {reg['to']}); signal at a close, entry at the "
              "next close; the book holds 100 / 50 / 0 % in +1 / 0 / −1. Holdings-only uses breadth's rule (DMA50 share, "
              "2-session confirmation); the mood regimes use the label rule with no confirmation; holdings + market = "
              "the holdings regime where it agrees with our mood, else the middle. Shadow only: the card's rule is not changed.", "",
              "| Regime | Book return | Worst drawdown | Invested | Changes | Next 20 in +1 | in 0 | in −1 |",
              "|---|---|---|---|---|---|---|---|"]
        for name, lab_ in (("holdings", "Holdings only (in use)"), ("ff_mood", "FF's mood"), ("our_mood", "Our mood"),
                           ("holdings_market", "Holdings + market")):
            r = reg.get(name) or {}
            b, st = r.get("book") or {}, r.get("states") or {}
            cell = lambda k: f"{_f((st.get(k) or {}).get('fw20'), 2, '%')} ({(st.get(k) or {}).get('days', 0)} d)"
            L.append(f"| {lab_} | {_f(b.get('ret'), 1, '%')} | {_f(b.get('mdd'), 1, '%')} | {_f(b.get('exposure'), 0, '%')} | "
                     f"{r.get('changes')} | {cell('Deploy')} | {cell('Hold')} | {cell('Hold cash')} |")
        inv = (reg.get("holdings") or {}).get("invested") or {}
        L += ["", f"Fully invested over the same sessions: {_f(inv.get('ret'), 1, '%')}, worst drawdown {_f(inv.get('mdd'), 1, '%')}. "
              "Today's holdings, equal weight: compare the rows, not the totals."]
    L += ["", "## Proposal", "",
          f"`{json.dumps(res.get('proposal'))}`", "",
          ("Differs from the definitions in use: `python -m tracker ff-mood --adopt` makes it the one in use "
           "(the old file is kept)." if res.get("proposal_changed") else "Same as the definitions in use."), ""]
    return "\n".join(L)
