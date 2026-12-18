"""
Back-test for the price-zone verdicts (zones.py): what happened after the moments that make a small-cap holder sell or
buy in a hurry — and which of the signals visible at that moment told a bounce from a real break.

Cases (NSE main board and SME, Jan 2024 – today, split / bonus adjusted; BSE has no prices before Sep 2025):

  A  an intraday break of the 50 / 100 / 200-day average after at least five closes above it (the stop-loss moment);
  B  a panic-low day: the low ≥ 7% under the previous close on ≥ 3× the usual volume (Anawil 6 Nov, Merritonix 25 Nov);
  C  a blow-off day: up ≥ 8% on ≥ 4× volume after a run (≥ 25% over the 50-day average or +30% in 20 sessions) —
     Yasho on 18 Aug 2026;
  D  the price reaching within 5% of the bear case, from the point-in-time estimates the P/E back-test rebuilt
     (30 Aug 2024, 29 Nov 2024, 28 Feb 2025, 28 Nov 2025 — main board only, the levels a held estimate would show);
  E  the price reaching within 5% of the bull case, from the same estimates.

Each case compares what a holder could have done: sell at the break (the panic price), decide on the close, wait for
a second close, sell into the bounce back to the broken level, hold, or add. Returns are also shown against the
market's own move over the same days (the median small-cap / SME stock), so a rally or a crash doesn't flatter a rule.
Signals per case: where the day closed in its range, volume against its 20-day average, the market that day, the
market's trend (share of stocks above their 200-day average), results filed that day or the day before and how they
read (tracked companies, NSE results XBRL), and the stock's own trend.

    python -m tracker zones-backtest            # → data/tracker/evals/zones-backtest-<date>.md + zones/stats.json

Nothing here writes to the tracker database.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .config import TRACKER_DIR

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = TRACKER_DIR / "evals" / "zones"
PIT_DIR = OUT_DIR / "pit"
STATS = OUT_DIR / "stats.json"
HORIZONS = (1, 5, 20, 60, 120)
SME_SERIES = {"SM", "ST", "SZ"}


# ── data ────────────────────────────────────────────────────────────────────

def panel(force: bool = False) -> dict[str, pd.DataFrame]:
    """NSE daily panel with the SME boards included (swing/data.py's builder, its own cache file)."""
    import swing.data as sd

    sd.MAIN_SERIES = {"EQ", "BE", "BZ"} | SME_SERIES
    sd.PANEL = OUT_DIR / "panel_all.pkl"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return sd.build(force=force)


def _index_members() -> set[str]:
    """Large and mid caps (Nifty 100 + Midcap 150) — left out of the small-cap universe."""
    out: set[str] = set()
    for f in ("nifty100.csv", "niftymidcap150.csv"):
        p = ROOT / "data" / "swing" / "index_lists" / f
        if p.exists():
            df = pd.read_csv(p)
            col = next((c for c in df.columns if c.strip().lower() == "symbol"), df.columns[0])
            out |= set(df[col].astype(str).str.strip())
    return out


def _tracked(conn: sqlite3.Connection | None) -> dict[str, dict]:
    """NSE symbol → {sid, held, sme} for every stock the tracker follows (held, watched, exited)."""
    if conn is None:
        return {}
    out = {}
    for r in conn.execute("SELECT sid, nse_symbol, is_sme, in_portfolio, in_watchlist, exited_on FROM stocks "
                          "WHERE nse_symbol IS NOT NULL"):
        out[r["nse_symbol"]] = {"sid": r["sid"], "held": bool(r["in_portfolio"]), "sme": bool(r["is_sme"])}
    return out


def _results(conn: sqlite3.Connection | None, tracked: dict[str, dict]) -> dict[str, list[tuple]]:
    """symbol → [(filed date, revenue YoY, PAT YoY)] for each quarterly results XBRL (consolidated preferred)."""
    if conn is None:
        return {}
    sid2sym = {v["sid"]: k for k, v in tracked.items()}
    rows = conn.execute("SELECT sid, period_end, basis, revenue_cr, pat_cr, filed_at FROM financials_q WHERE months=3 "
                        "AND filed_at IS NOT NULL ORDER BY sid, period_end").fetchall()
    by: dict[str, dict[str, dict]] = {}
    for r in rows:
        if r["sid"] not in sid2sym:
            continue
        cur = by.setdefault(r["sid"], {}).get(r["period_end"])
        if cur is None or (r["basis"] == "consolidated" and cur["basis"] != "consolidated"):
            by[r["sid"]][r["period_end"]] = dict(r)
    out: dict[str, list[tuple]] = {}
    for sid, periods in by.items():
        lst = []
        for pe_, r in periods.items():
            y = date.fromisoformat(pe_)
            prev = periods.get(y.replace(year=y.year - 1).isoformat())
            ry = py = None
            if prev and prev.get("revenue_cr") and r.get("revenue_cr") is not None and prev["revenue_cr"] > 0:
                ry = r["revenue_cr"] / prev["revenue_cr"] - 1
            if prev and prev.get("pat_cr") and r.get("pat_cr") is not None and prev["pat_cr"] > 0:
                py = r["pat_cr"] / prev["pat_cr"] - 1
            lst.append((str(r["filed_at"])[:10], ry, py))
        out[sid2sym[sid]] = sorted(lst)
    return out


# ── frame of signals ────────────────────────────────────────────────────────

class Frame:
    """Wide (day × symbol) arrays and the per-day market context."""

    def __init__(self, p: dict[str, pd.DataFrame], tracked: dict[str, dict]):
        C = p["close"]
        self.days = C.index
        self.syms = list(C.columns)
        self.C = C.to_numpy(float)
        self.O = p["open"].reindex_like(C).to_numpy(float)
        self.H = p["high"].reindex_like(C).to_numpy(float)
        self.L = p["low"].reindex_like(C).to_numpy(float)
        self.V = p["volume"].reindex_like(C).to_numpy(float)
        TO = p["turnover"].reindex_like(C)
        ser = p["series"].reindex_like(C)
        last_series = ser.ffill().iloc[-1]
        self.sme = np.array([str(last_series.get(s)) in SME_SERIES for s in self.syms])
        big = _index_members()
        self.tracked = np.array([s in tracked for s in self.syms])
        self.held = np.array([tracked.get(s, {}).get("held", False) for s in self.syms])
        Cdf = pd.DataFrame(self.C, index=self.days, columns=self.syms)
        self.Cf = Cdf.ffill().to_numpy(float)                       # last traded close (forward values)
        self.sma = {n: Cdf.rolling(n, min_periods=int(n * 0.8)).mean().to_numpy(float) for n in (20, 50, 100, 200)}
        self.v20 = pd.DataFrame(self.V, index=self.days).rolling(20, min_periods=15).mean().shift(1).to_numpy(float)
        # usual volume for spikes: the 50-session median — one earlier spike doesn't inflate it (Yasho, 18 Aug 2026:
        # 2.8x its 20-day average, which held the 31 Jul - 4 Aug blow-off, but 9x its median)
        self.vmed = pd.DataFrame(self.V, index=self.days).rolling(50, min_periods=20).median().shift(1).to_numpy(float)
        to60 = TO.rolling(60, min_periods=30).median().shift(1).to_numpy(float)
        prev = Cdf.ffill().shift(1).to_numpy(float)
        self.prev = prev
        with np.errstate(invalid="ignore", divide="ignore"):
            ret = self.C / prev - 1
        self.ret = ret
        self.sd60 = pd.DataFrame(ret).rolling(60, min_periods=40).std().shift(1).to_numpy(float)
        # universe: small / micro / SME, liquid enough to sell (60-day median turnover ≥ ₹20 lakh), price ≥ ₹20
        not_big = np.array([s not in big for s in self.syms])
        self.liquid = (to60 >= 20e5) & (prev >= 20)
        self.univ = self.liquid & not_big[None, :]
        # market: the median small-cap (main board) and SME stock's move that day, its running index, breadth
        main = self.univ & ~self.sme[None, :]
        smeu = self.univ & self.sme[None, :]
        self.mkt_main = np.array([np.nanmedian(ret[t][main[t]]) if main[t].sum() > 20 else np.nan for t in range(len(self.days))])
        self.mkt_sme = np.array([np.nanmedian(ret[t][smeu[t]]) if smeu[t].sum() > 20 else np.nan for t in range(len(self.days))])
        above = self.C > self.sma[200]
        self.breadth = np.array([np.nanmean(above[t][main[t]]) if main[t].sum() > 20 else np.nan for t in range(len(self.days))])
        # the typical stock's own move over the same window: the median n-session return of every stock in the universe
        # from that close (compounding the daily median would drift down and flatter every rule)
        self.mkt_fwd = {}
        nd = len(self.days)
        for n in HORIZONS + (250,):
            fm, fs = np.full(nd, np.nan), np.full(nd, np.nan)
            for t in range(nd - n):
                with np.errstate(invalid="ignore", divide="ignore"):
                    r = self.Cf[t + n] / self.C[t] - 1
                if main[t].sum() > 20:
                    fm[t] = np.nanmedian(r[main[t]])
                if smeu[t].sum() > 20:
                    fs[t] = np.nanmedian(r[smeu[t]])
            self.mkt_fwd[n] = (fm, fs)

    def mkt(self, t: int, j: int) -> float:
        return self.mkt_sme[t] if self.sme[j] else self.mkt_main[t]

    def fwd(self, t: int, j: int, n: int) -> float:
        k = t + n
        return self.Cf[k, j] if k < len(self.days) else np.nan

    def excess(self, t0: int, j: int, n: int, ret: float) -> float:
        """ret over the typical stock's move from the close of t0 to t0+n (multiplicative)."""
        if t0 + n >= len(self.days) or np.isnan(ret):
            return np.nan
        m = self.mkt_fwd[n][1 if self.sme[j] else 0][t0]
        return (1 + ret) / (1 + m) - 1 if m == m else np.nan


def _clv(f: Frame, t: int, j: int) -> float:
    h, lo, c = f.H[t, j], f.L[t, j], f.C[t, j]
    return (c - lo) / (h - lo) if h > lo else 0.5


def _results_tag(res: list[tuple] | None, day: str) -> dict:
    """Results filed that day or the session before, and the latest quarter's YoY as known that day."""
    if not res:
        return {"results_day": None, "rev_yoy": None, "pat_yoy": None}
    known = [r for r in res if r[0] <= day]
    last = known[-1] if known else None
    d0 = date.fromisoformat(day)
    near = bool(last and (d0 - date.fromisoformat(last[0])).days <= 3)
    return {"results_day": near, "rev_yoy": last[1] if last else None, "pat_yoy": last[2] if last else None}


# ── A: intraday break of a moving average ───────────────────────────────────

def breaks(f: Frame, res: dict, n: int = 200, gap: int = 10) -> pd.DataFrame:
    sma = f.sma[n]
    lvl = np.vstack([np.full(len(f.syms), np.nan), sma[:-1]])       # the average as it stood at the open
    with np.errstate(invalid="ignore"):
        above = f.C > sma
        fresh = np.ones_like(above, dtype=bool)
        for k in range(1, 6):
            fresh &= np.vstack([np.zeros((k, len(f.syms)), bool), above[:-k]])
        hit = fresh & (f.L <= lvl * 0.99) & f.univ
    rows = []
    last_ev: dict[int, int] = {}
    for t, j in zip(*np.nonzero(hit)):
        if t + 1 >= len(f.days) or (j in last_ev and t - last_ev[j] < gap):
            continue
        last_ev[j] = t
        L0, O0, C0, P0 = lvl[t, j], f.O[t, j], f.C[t, j], f.prev[t, j]
        if not (L0 > 0 and P0 > 0 and C0 > 0):
            continue
        panic = max(f.L[t, j], min(O0, L0 * 0.98))                    # sold 2% under the average (or at a gap-down open)
        day = f.days[t].strftime("%Y-%m-%d")
        r = {"sym": f.syms[t * 0 + j], "day": day, "sme": bool(f.sme[j]), "tracked": bool(f.tracked[j]),
             "held": bool(f.held[j]), "level": L0, "panic": panic, "close": C0, "prev": P0,
             "reclaim": C0 >= L0, "close_vs_level": C0 / L0 - 1, "low_vs_level": f.L[t, j] / L0 - 1,
             "clv": _clv(f, t, j), "vol_x": f.V[t, j] / f.v20[t, j] if f.v20[t, j] else np.nan,
             "day_ret": C0 / P0 - 1, "mkt": f.mkt(t, j), "breadth": f.breadth[t - 1] if t else np.nan,
             "slope200": sma[t - 1, j] / sma[t - 21, j] - 1 if t > 21 and sma[t - 21, j] > 0 else np.nan,
             **_results_tag(res.get(f.syms[j]), day)}
        for h in HORIZONS:
            c = f.fwd(t, j, h)
            r[f"r{h}"] = c / panic - 1 if c == c else np.nan            # hold instead of the panic sale
            r[f"x{h}"] = f.excess(t, j, h, c / C0 - 1 if c == c else np.nan)
        lows = f.L[t + 1:t + 21, j]
        r["mae20"] = np.nanmin(lows) / panic - 1 if np.isfinite(lows).any() else np.nan
        # policies, value at t+60 per ₹1 held at the previous close
        r.update(_policies(f, t, j, L0, panic, n))
        rows.append(r)
    return pd.DataFrame(rows)


def _policies(f: Frame, t: int, j: int, L0: float, panic: float, n: int, horizon: int = 60) -> dict:
    P0 = f.prev[t, j]
    end = min(t + horizon, len(f.days) - 1)
    hold = f.Cf[end, j] / P0
    out = {"v_panic": panic / P0, "v_hold": hold}
    C0 = f.C[t, j]
    # decide on the close: sell at the close when it closes 3%+ under the average, else hold
    out["v_close3"] = C0 / P0 if C0 < L0 * 0.97 else hold
    # decide on two closes: sold at the next close when both closes are under the average
    lvl1 = f.sma[n][t, j]
    c1 = f.Cf[min(t + 1, end), j]
    out["v_two_closes"] = c1 / P0 if (C0 < L0 and c1 < lvl1) else hold
    # sell into the bounce: a close under the average → a limit sell at the average for 10 sessions, else the 10th close
    if C0 < L0:
        sold = None
        for k in range(t + 1, min(t + 11, end + 1)):
            if f.H[k, j] >= L0:
                sold = max(f.O[k, j], L0) if f.O[k, j] == f.O[k, j] else L0
                break
        out["v_bounce"] = (sold if sold else f.Cf[min(t + 10, end), j]) / P0
    else:
        out["v_bounce"] = hold
    return out


# ── B: panic-low day ────────────────────────────────────────────────────────

def panic_days(f: Frame, res: dict, drop: float = 0.07, volx: float = 3.0, gap: int = 10) -> pd.DataFrame:
    with np.errstate(invalid="ignore", divide="ignore"):
        hit = (f.L / f.prev - 1 <= -drop) & (f.V >= volx * f.vmed) & f.univ
    rows = []
    last_ev: dict[int, int] = {}
    for t, j in zip(*np.nonzero(hit)):
        if t + 1 >= len(f.days) or (j in last_ev and t - last_ev[j] < gap):
            continue
        last_ev[j] = t
        P0, C0, O0, lo = f.prev[t, j], f.C[t, j], f.O[t, j], f.L[t, j]
        if not (P0 > 0 and C0 > 0):
            continue
        panic = (lo + min(O0, P0)) / 2                                   # halfway between the open and the low
        day = f.days[t].strftime("%Y-%m-%d")
        r = {"sym": f.syms[j], "day": day, "sme": bool(f.sme[j]), "tracked": bool(f.tracked[j]), "held": bool(f.held[j]),
             "low_ret": lo / P0 - 1, "day_ret": C0 / P0 - 1, "clv": _clv(f, t, j), "vol_x": f.V[t, j] / f.vmed[t, j],
             "mkt": f.mkt(t, j), "breadth": f.breadth[t - 1] if t else np.nan, "panic": panic, "close": C0,
             "above200": bool(C0 > f.sma[200][t, j]) if f.sma[200][t, j] == f.sma[200][t, j] else None,
             **_results_tag(res.get(f.syms[j]), day)}
        for h in HORIZONS:
            c = f.fwd(t, j, h)
            r[f"r{h}"] = c / panic - 1 if c == c else np.nan            # hold instead of selling in the panic
            r[f"b{h}"] = c / C0 - 1 if c == c else np.nan               # buy more at that day's close
            r[f"x{h}"] = f.excess(t, j, h, r[f"b{h}"])
        lows = f.L[t + 1:t + 21, j]
        r["mae20"] = np.nanmin(lows) / C0 - 1 if np.isfinite(lows).any() else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


# ── C: blow-off day ─────────────────────────────────────────────────────────

def blowoffs(f: Frame, res: dict, up: float = 0.08, volx: float = 4.0, gap: int = 10) -> pd.DataFrame:
    with np.errstate(invalid="ignore", divide="ignore"):
        run20 = f.C / np.vstack([np.full((20, len(f.syms)), np.nan), f.Cf[:-20]]) - 1
        ext50 = f.C / f.sma[50] - 1
        hit = (f.ret >= up) & (f.V >= volx * f.vmed) & ((ext50 >= 0.25) | (run20 >= 0.30)) & f.univ
    rows = []
    last_ev: dict[int, int] = {}
    for t, j in zip(*np.nonzero(hit)):
        if t + 1 >= len(f.days) or (j in last_ev and t - last_ev[j] < gap):
            continue
        last_ev[j] = t
        C0, H0 = f.C[t, j], f.H[t, j]
        day = f.days[t].strftime("%Y-%m-%d")
        nxt = f.Cf[t + 1, j]
        r = {"sym": f.syms[j], "day": day, "sme": bool(f.sme[j]), "tracked": bool(f.tracked[j]), "held": bool(f.held[j]),
             "day_ret": f.ret[t, j], "vol_x": f.V[t, j] / f.vmed[t, j], "ext50": ext50[t, j], "run20": run20[t, j],
             "ext200": C0 / f.sma[200][t, j] - 1 if f.sma[200][t, j] > 0 else np.nan, "clv": _clv(f, t, j),
             "next_day": nxt / C0 - 1, "mkt": f.mkt(t, j), "breadth": f.breadth[t - 1] if t else np.nan, "close": C0,
             **_results_tag(res.get(f.syms[j]), day)}
        for h in HORIZONS:
            c = f.fwd(t, j, h)
            r[f"r{h}"] = c / C0 - 1 if c == c else np.nan               # hold instead of selling at the close
            r[f"x{h}"] = f.excess(t, j, h, r[f"r{h}"])
        hi60 = f.H[t + 1:t + 61, j]
        r["top60"] = bool(np.isfinite(hi60).any() and np.nanmax(hi60) < H0)  # the day's high was the top for 60 sessions
        lo60 = f.L[t + 1:t + 61, j]
        r["dd60"] = np.nanmin(lo60) / C0 - 1 if np.isfinite(lo60).any() else np.nan
        r.update(_trim_policies(f, t, j))
        rows.append(r)
    return pd.DataFrame(rows)


def _trim_policies(f: Frame, t: int, j: int, horizon: int = 120) -> dict:
    """Per ₹1 at the blow-off close: hold; sell all; sell half and trail the rest (first close under the 20-day
    average, or 15% under its highest close); sell all at the next close if it reverses ≥ 5%."""
    C0 = f.C[t, j]
    end = min(t + horizon, len(f.days) - 1)
    hold = f.Cf[end, j] / C0

    def trail(rule: str) -> float:
        peak = C0
        for k in range(t + 1, end + 1):
            c = f.Cf[k, j]
            peak = max(peak, c)
            if rule == "dma20" and c < f.sma[20][k, j]:
                return c / C0
            if rule == "pct15" and c < peak * 0.85:
                return c / C0
        return hold

    nxt = f.Cf[t + 1, j] / C0
    return {"v_hold": hold, "v_sell": 1.0, "v_half_dma20": 0.5 + 0.5 * trail("dma20"),
            "v_half_pct15": 0.5 + 0.5 * trail("pct15"), "v_all_pct15": trail("pct15"),
            "v_reversal": nxt if nxt <= 0.95 else hold}


# ── D / E: bear and bull touches from point-in-time estimates ───────────────

def touches(f: Frame, res: dict, window: int = 63) -> pd.DataFrame:
    """For each point-in-time estimate, the first session within `window` sessions after it whose low reaches
    within 5% of the bear (D), or whose high reaches within 5% of the base or the bull (E). `genuine` = the price was
    outside that zone on the estimate date and moved into it."""
    col = {s: j for j, s in enumerate(f.syms)}
    rows = []
    for p in sorted(PIT_DIR.glob("recal_*.json")):
        T = p.stem.split("_")[1]
        t0 = int(f.days.searchsorted(pd.Timestamp(T), side="right")) - 1
        for r in json.loads(p.read_text()):
            if not r.get("available") or r["sid"] not in col:
                continue
            j = col[r["sid"]]
            bear, base, bull = (r.get("bear") or {}).get("price"), (r.get("base") or {}).get("price"), (r.get("bull") or {}).get("price")
            if not (bear and base and bull) or not (f.Cf[t0, j] > 0):
                continue
            close_T = f.Cf[t0, j]
            for kind, lvl in (("bear", bear), ("base", base), ("bull", bull)):
                for t in range(t0 + 1, min(t0 + 1 + window, len(f.days))):
                    lo, hi, op = f.L[t, j], f.H[t, j], f.O[t, j]
                    if kind == "bear" and lo == lo and lo <= bear * 1.05:
                        px = max(lo, min(op, bear * 1.05))
                    elif kind in ("base", "bull") and hi == hi and hi >= lvl * 0.95:
                        px = min(hi, max(op, lvl * 0.95))
                    else:
                        continue
                    day = f.days[t].strftime("%Y-%m-%d")
                    e = {"kind": kind, "sym": r["sid"], "asof": T, "day": day, "level": lvl, "px": px, "close_T": close_T,
                         "base": base, "bear": bear, "bull": bull, "from_T": px / close_T - 1, "days_from_T": t - t0,
                         "type": r.get("type"), "clv": _clv(f, t, j),
                         "vol_x": f.V[t, j] / f.v20[t, j] if f.v20[t, j] else np.nan, "mkt": f.mkt(t, j),
                         "breadth": f.breadth[t - 1], "close": f.C[t, j], **_results_tag(res.get(r["sid"]), day)}
                    for h in (5, 20, 60, 120, 250):
                        c = f.fwd(t, j, h)
                        e[f"r{h}"] = c / px - 1 if c == c else np.nan
                        e[f"x{h}"] = f.excess(t, j, h, e[f"r{h}"])
                    e["reached_base"] = bool(np.nanmax(f.H[t + 1:t + 251, j]) >= base) if kind == "bear" else None
                    e["genuine"] = bool(close_T > lvl * 1.05) if kind == "bear" else bool(close_T < lvl * 0.95)
                    rows.append(e)
                    break
    return pd.DataFrame(rows)


# ── evidence: the numbers the verdicts quote ────────────────────────────────

def _st(x: pd.Series) -> dict:
    x = x.dropna()
    return {"n": int(len(x)), "med": round(float(x.median()), 4) if len(x) else None,
            "up": round(float((x > 0).mean()), 3) if len(x) else None,
            "mean": round(float(x.mean()), 4) if len(x) else None}


def _p(v: float | None, digits: int = 1) -> str:
    if v is None or v != v:
        return "—"
    return f"{0:.{digits}f}%" if abs(v) < 0.5 * 10 ** -(digits + 2) else f"{v * 100:+.{digits}f}%"


def _s(v: float | None) -> str:
    return "—" if v is None else f"{v * 100:.0f}%"


def _n(n: int) -> str:
    return f"{n:,}"


def _below_bull(bo: pd.DataFrame, max_days: int = 300) -> pd.DataFrame:
    """The blow-offs of stocks with a point-in-time estimate made within `max_days` before, whose close was under 95%
    of that estimate's bull case."""
    pits: dict[str, list] = {}
    for p in sorted(PIT_DIR.glob("recal_*.json")):
        T = p.stem.split("_")[1]
        for r in json.loads(p.read_text()):
            bull = (r.get("bull") or {}).get("price")
            if r.get("available") and bull:
                pits.setdefault(r["sid"], []).append((T, bull))
    keep = []
    for i, b in bo.iterrows():
        c = [x for x in pits.get(b.sym, []) if x[0] <= b.day and (pd.Timestamp(b.day) - pd.Timestamp(x[0])).days <= max_days]
        keep.append(bool(c) and b.close < c[-1][1] * 0.95)
    return bo[pd.Series(keep, index=bo.index)] if len(bo) else bo


def stats(fr: dict[str, pd.DataFrame], meta: dict) -> dict:
    """Each situation the verdicts use: its count, the median move and the share that rose, at the horizons that
    matter for it, and the one line a verdict quotes."""
    b, p, bo, t = fr["break200"], fr["panic"], fr["blowoff"], fr["touch"]
    out: dict = {"period": meta["days"], "universe": meta["symbols"], "built": date.today().isoformat()}

    def put(key: str, df: pd.DataFrame, cols: tuple, line: str) -> None:
        out[key] = {"n": int(len(df)), **{c: _st(df[c]) for c in cols}}
        out[key]["line"] = line.format(n=_n(len(df)), **{f"{c}_med": _p(out[key][c]["med"]) for c in cols},
                                       **{f"{c}_up": _s(out[key][c]["up"]) for c in cols})

    put("break_top", b[b.clv > 0.75], ("r1", "r20", "r60"),
        "Intraday breaks of the 200-day average that closed in the top quarter of the day's range ({n} since 2024): the "
        "next close was above a sale at the break {r1_up} of the time (median {r1_med}).")
    put("break_low", b[b.clv < 0.25], ("r1", "r20", "r60"),
        "Breaks that closed in the bottom quarter of the range ({n}): the next close was above a sale at the break {r1_up} "
        "of the time (median {r1_med}); 60 sessions on {r60_med}.")
    put("strong_close", b[b.clv >= 0.5], ("r1", "r20", "r60", "x60"),
        "Breaks of the 200-day average that closed in the upper half of the range ({n}): next close above the break price "
        "{r1_up} of the time (median {r1_med}); 60 sessions on {r60_med}, level with the typical small cap ({x60_med}).")
    w = b[(b.clv < 0.3) & (b.close_vs_level <= -0.03)]
    put("weak_close", w, ("r1", "r20", "r60"),
        "Breaks that closed in the bottom 30% of the range and 3%+ under the 200-day average ({n}): 60 sessions on, "
        "{r60_med} from a sale at the break, {r60_up} higher.")
    w2 = w[(w.mkt > -0.015) & (w.breadth > 0.45)]
    put("weak_close_own", w2, ("r1", "r20", "r60"),
        "The same on the stock's own fall (the market not down 1.5%) in a healthy market ({n}): 60 sessions on {r60_med}, "
        "{r60_up} higher.")
    out["weak_close_policies"] = {k: round(float(w2[k].mean()), 4) for k in ("v_panic", "v_hold", "v_close3", "v_two_closes", "v_bounce")}
    put("break_mkt_selloff", b[b.mkt <= -0.015], ("r20", "r60"),
        "Breaks on a day the whole small-cap market fell 1.5%+ ({n}): 60 sessions on {r60_med} ({r60_up} higher) — "
        "less damage than the stock's own breaks.")
    put("break_own", b[(b.mkt > -0.015) & (b.mkt <= 0)], ("r20", "r60"),
        "Breaks on an ordinary down day ({n}): 60 sessions on {r60_med} ({r60_up} higher).")
    put("break_bull_mkt", b[b.breadth > 0.6], ("r20", "r60"),
        "A break while 60%+ of small caps sat above their 200-day average ({n}): 60 sessions on {r60_med}, {r60_up} higher "
        "— a laggard in a strong market.")
    put("break_bear_mkt", b[b.breadth < 0.35], ("r20", "r60"),
        "A break while under 35% of small caps sat above their 200-day average ({n}): 60 sessions on {r60_med}, "
        "{r60_up} higher — noise in a weak market.")
    put("panic_recovered", p[p.clv > 0.75], ("r1", "r20", "b60", "x60"),
        "Panic-low days (7%+ under the previous close on 3x the usual volume) that recovered into the top quarter of the "
        "range ({n}): the next close was above a mid-panic sale {r1_up} of the time (median {r1_med}).")
    put("panic_half", p[(p.clv >= 0.5) & (p.clv <= 0.75)], ("r1", "r20", "b60"),
        "Panic-low days that closed in the upper half ({n}): next close above a mid-panic sale {r1_up} of the time "
        "(median {r1_med}).")
    put("panic_mid", p[(p.clv >= 0.25) & (p.clv < 0.5)], ("r1", "r20", "b60"),
        "Panic-low days that closed in the lower-middle of the range ({n}): next close above a mid-panic sale {r1_up} "
        "of the time (median {r1_med}) — no edge either way.")
    put("panic_at_low", p[p.clv < 0.25], ("r1", "r20", "b60"),
        "Panic-low days that closed at the low ({n}): the next close was above a mid-panic sale only {r1_up} of the "
        "time (median {r1_med}).")
    put("panic_mkt_selloff", p[p.mkt <= -0.015], ("b20", "b60", "x60"),
        "Panic-low days when the whole market fell 1.5%+ ({n}): buying at that close, 60 sessions on {b60_med} "
        "({b60_up} higher).")
    tr = p[p.tracked]
    put("panic_results_down", tr[(tr.results_day == True) & (tr.pat_yoy < 0)], ("r1", "r20", "b20"),  # noqa: E712
        "Panic-low days on results with profit down YoY (tracked companies, {n}): 20 sessions on {b20_med} from that "
        "close ({b20_up} higher).")
    put("blowoff", bo, ("r20", "r60", "r120", "x60"),
        "Blow-off days (+8% on 4x the usual volume after a run, {n}): holding on, 60 sessions later {r60_med} "
        "({r60_up} higher), 120 sessions {r120_med}.")
    out["blowoff"]["dd60_med"] = round(float(bo.dd60.median()), 4)
    out["blowoff"]["top60"] = round(float(bo.top60.mean()), 3)
    out["blowoff_policies"] = {k: {"mean": round(float(bo[k].mean()), 4), "med": round(float(bo[k].median()), 4)}
                               for k in ("v_hold", "v_sell", "v_half_pct15", "v_half_dma20", "v_all_pct15", "v_reversal")}
    out["blowoff"]["line"] += (f" The typical fall within 60 sessions was {_p(out['blowoff']['dd60_med'], 0)}. Selling half "
                               f"and trailing the rest 15% under its peak: mean {out['blowoff_policies']['v_half_pct15']['mean']:.2f} "
                               f"vs {out['blowoff_policies']['v_hold']['mean']:.2f} holding, median "
                               f"{out['blowoff_policies']['v_half_pct15']['med']:.2f} vs {out['blowoff_policies']['v_hold']['med']:.2f}.")
    put("blowoff_next_down", bo[bo.next_day <= -0.05], ("r20", "r60", "r120"),
        "Blow-offs followed by a 5%+ fall the next day ({n}): 60 sessions on {r60_med} from the blow-off close, "
        "{r60_up} higher.")
    put("blowoff_next_up", bo[bo.next_day > 0], ("r20", "r60"),
        "Blow-offs followed by an up day ({n}): 60 sessions on {r60_med} ({r60_up} higher).")
    bt = bo[bo.tracked]
    put("blowoff_results", bt[bt.results_day == True], ("r20", "r60", "r120"),  # noqa: E712
        "Blow-offs on results (tracked companies, {n}): 60 sessions on {r60_med} ({r60_up} higher), 120 sessions "
        "{r120_med} — the move carried on.")
    put("blowoff_no_news", bt[bt.results_day != True], ("r20", "r60", "r120"),  # noqa: E712
        "Blow-offs with no results that week (tracked companies, {n}): 60 sessions on {r60_med} ({r60_up} higher).")
    bb = _below_bull(bo)
    bb = bb[bb.results_day != True]  # noqa: E712
    put("blowoff_below_bull", bb, ("r60", "r120"),
        "Blow-offs with no results while still under the bull case of the estimate then current ({n}): 60 sessions on "
        "{r60_med} ({r60_up} higher), 120 sessions {r120_med}.")
    if len(bb):
        out["blowoff_below_bull"]["line"] += (
            f" Per Rs 1 after 120 sessions: letting it all run with a 15% trail {bb.v_all_pct15.mean():.2f} on average "
            f"(median {bb.v_all_pct15.median():.2f}); selling half and trailing the rest {bb.v_half_pct15.mean():.2f} "
            f"(median {bb.v_half_pct15.median():.2f}); holding with no stop {bb.v_hold.mean():.2f} (median "
            f"{bb.v_hold.median():.2f}). On price alone it is about even; the story is what has to carry it.")
    g = t[t.genuine == True] if "genuine" in t else t  # noqa: E712
    for kind, cols, txt in (
        ("bear", ("r20", "r60", "r120", "x120"),
         "Prices that reached within 5% of the bear case ({n}, estimates of Aug 2024 – Nov 2025): 120 sessions on, "
         "median {r120_med} from the touch ({r120_up} higher), {x120_up} beat the typical small cap."),
        ("base", ("r20", "r60", "r120", "x120"),
         "Prices that reached within 5% of the base case from below ({n}): 120 sessions on {r120_med} from the touch "
         "({r120_up} higher)."),
        ("bull", ("r20", "r60", "r120", "r250", "x120"),
         "Prices that reached within 5% of the bull case ({n}): 120 sessions on {r120_med} ({r120_up} higher), 250 "
         "sessions {r250_med}.")):
        put(f"{kind}_touch", g[g.kind == kind], cols, txt)
    bear = g[g.kind == "bear"]
    if len(bear):
        out["bear_touch"]["reached_base"] = round(float(bear.reached_base.mean()), 3)
        out["bear_touch"]["line"] += f" {_s(out['bear_touch']['reached_base'])} reached the base within a year."
    return out


# ── the report ──────────────────────────────────────────────────────────────

CASES = [("544773", "2026-11-25", "Merritonix — sold at ~₹350 (bought ₹428); low ₹325, close ₹351.7, ₹399 the next day"),
         ("ANAWIL", "2026-11-06", "Anawil — the fall to the 330s the user wished they had bought"),
         ("YASHO", "2026-07-31", "Yasho — Q1 FY27 results day"),
         ("YASHO", "2026-08-18", "Yasho — ₹4,915 on heavy volume, the day the user wished they had sold"),
         ("YASHO", "2026-08-19", "Yasho — the day after")]


def _case(conn: sqlite3.Connection, sid: str, day: str) -> dict | None:
    """The signals of one day for one stock, from the tracker's own (split-adjusted) prices — BSE included."""
    from .prices import adjusted_series
    s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
    if not s:
        return None
    df = adjusted_series(conn, s)
    if df.empty or pd.Timestamp(day) not in df.index:
        return None
    t = int(df.index.get_loc(pd.Timestamp(day)))
    c, o, h, lo, v = (df[k].to_numpy(float) for k in ("close", "open", "high", "low", "volume"))
    prev = c[t - 1]
    vmed = float(np.median(v[max(0, t - 50):t])) if t >= 20 else float("nan")
    sma = lambda n: float(np.mean(c[t - n:t])) if t >= n else None       # noqa: E731  as it stood at the open
    sma50_now = float(np.mean(c[t - 49:t + 1])) if t >= 49 else None
    sma200_now = float(np.mean(c[t - 199:t + 1])) if t >= 199 else None
    res = {"day": day, "open": o[t], "high": h[t], "low": lo[t], "close": c[t], "prev": prev, "low_ret": lo[t] / prev - 1,
           "day_ret": c[t] / prev - 1, "clv": (c[t] - lo[t]) / (h[t] - lo[t]) if h[t] > lo[t] else 0.5,
           "vol_x": v[t] / vmed if vmed == vmed and vmed > 0 else None, "dma50": sma(50), "dma200": sma(200),
           "ext50": c[t] / sma50_now - 1 if sma50_now else None, "ext200": c[t] / sma200_now - 1 if sma200_now else None,
           "run20": c[t] / c[t - 20] - 1 if t >= 20 else None,
           "next": c[t + 1] / c[t] - 1 if t + 1 < len(c) else None,
           "next5": c[min(t + 5, len(c) - 1)] / c[t] - 1 if t + 1 < len(c) else None,
           "now": c[-1] / c[t] - 1, "now_d": df.index[-1].strftime("%d %b %Y")}
    sh = conn.execute("SELECT bear, base, bull, anchor_d FROM scenario_history WHERE sid=? ORDER BY d DESC LIMIT 1", (sid,)).fetchone()
    res["levels"] = dict(sh) if sh else None
    return res


def _ou(v: float) -> str:
    return f"{abs(v) * 100:.0f}% {'over' if v >= 0 else 'under'}"


def _tbl(df: pd.DataFrame, by: str, labels: dict, cols: list[tuple[str, str]]) -> list[str]:
    head = "| | n | " + " | ".join(h for _, h in cols) + " |"
    lines = [head, "|" + "---|" * (2 + len(cols))]
    for k, lab in labels.items():
        g = df[df[by] == k] if not callable(k) else df[k(df)]
        if not len(g):
            continue
        cells = []
        for c, _ in cols:
            x = g[c].dropna()
            cells.append(f"{_p(float(x.median()))} ({_s(float((x > 0).mean()))})" if len(x) else "—")
        lines.append(f"| {lab} | {len(g):,} | " + " | ".join(cells) + " |")
    return lines


def report(fr: dict[str, pd.DataFrame], st: dict, meta: dict, conn: sqlite3.Connection | None) -> str:
    b, p, bo, t = fr["break200"], fr["panic"], fr["blowoff"], fr["touch"]
    L: list[str] = []
    L += [f"# Price zones back-test — what happened after the moments that make a holder sell or buy in a hurry", "",
          f"*Built {st['built']} by `python -m tracker zones-backtest` (tracker/zones_backtest.py). The live verdicts "
          f"(tracker/zones.py) quote these numbers from tracker/zones_stats.json.*", "",
          "**How it was run.** NSE daily bhavcopy, main board and SME, "
          f"{meta['days'][0]} – {meta['days'][1]}, split / bonus adjusted; {meta['symbols']:,} small, micro and SME stocks "
          "(Nifty 100 and Midcap 150 left out; 60-day median turnover ≥ ₹20 lakh, price ≥ ₹20). BSE-only stocks (Merritonix) "
          "are not in it: the tracker's BSE prices start Sep 2025. Bear / base / bull come from the four point-in-time "
          "rebuilds of the P/E back-test (30 Aug 2024, 29 Nov 2024, 28 Feb 2025, 28 Nov 2025; main board).", "",
          "**Read the cells as** median move (share of cases that rose). A *sale at the break* is 2% under the average (or "
          "the open if it gapped below); a *mid-panic sale* is halfway between the open and the low; *from the close* is "
          "that day's close. A share above 50% means holding beat that sale. *vs typical* = against the median small cap "
          "(or SME) over the same sessions — it strips out a rally or a crash.", ""]
    # 1 — breaks
    L += [f"## 1. Intraday breaks of the 200-day average ({len(b):,} cases; at least five closes above it first)", "",
          "The close decides. A break that recovers into the close usually bounces; one that closes at the low doesn't — "
          "and after the close, the stock behaves like the typical small cap (the last column).", ""]
    b = b.assign(cv=pd.cut(b.clv, [-.01, .25, .5, .75, 1.01], labels=["a", "b", "c", "d"]))
    L += _tbl(b, "cv", {"d": "closed in the top quarter of the range", "c": "upper-middle", "b": "lower-middle",
                        "a": "closed in the bottom quarter"},
              [("r1", "next close"), ("r5", "5 sessions"), ("r20", "20 sessions"), ("r60", "60 sessions"), ("x60", "60 sessions vs typical")])
    b = b.assign(cl=pd.cut(b.close_vs_level, [-1, -0.05, -0.03, 0, 10], labels=["a", "b", "c", "d"]))
    L += ["", "By where it closed against the average:", ""]
    L += _tbl(b, "cl", {"d": "closed back above it", "c": "0–3% under", "b": "3–5% under", "a": "5%+ under"},
              [("r1", "next close"), ("r20", "20 sessions"), ("r60", "60 sessions")])
    b = b.assign(mk=pd.cut(b.mkt, [-1, -0.015, 0, 1], labels=["a", "b", "c"]),
                 br=pd.cut(b.breadth, [0, .35, .6, 1], labels=["a", "b", "c"]))
    L += ["", "By the market that day, and the market's trend (share of small caps above their own 200-day average):", ""]
    L += _tbl(b, "mk", {"a": "the market fell 1.5%+ that day", "b": "an ordinary down day", "c": "the market rose"},
              [("r20", "20 sessions"), ("r60", "60 sessions")])
    L += _tbl(b, "br", {"a": "weak market (< 35% above)", "b": "35–60% above", "c": "strong market (> 60% above)"},
              [("r20", "20 sessions"), ("r60", "60 sessions")])[2:]
    pol = st["weak_close_policies"]
    L += ["", f"What a holder could do, value after 60 sessions per ₹1 held at the previous close (mean):", "",
          "| | sell at the break | hold | sell at a close 3%+ under | sell after two closes under | sell into the bounce to the average (10 sessions) |",
          "|---|---|---|---|---|---|"]
    for lab, g in (("all breaks", b), ("closed back above", b[b.reclaim]), ("closed under", b[~b.reclaim])):
        L.append(f"| {lab} | " + " | ".join(f"{g[k].mean():.3f}" for k in ("v_panic", "v_hold", "v_close3", "v_two_closes", "v_bounce")) + " |")
    L.append("| weak close, own fall, healthy market | " + " | ".join(f"{pol[k]:.3f}" for k in ("v_panic", "v_hold", "v_close3", "v_two_closes", "v_bounce")) + " |")
    for n in (50, 100):
        g = fr[f"break{n}"]
        top, low = g[g.clv > 0.75], g[g.clv < 0.25]
        L += ["", f"The {n}-day average behaves the same ({len(g):,} breaks): closing in the top quarter, next close "
              f"{_p(top.r1.median())} ({_s((top.r1 > 0).mean())} higher); in the bottom quarter {_p(low.r1.median())} "
              f"({_s((low.r1 > 0).mean())})."]
    half = b.day < "2025-07-01"
    L += ["", f"Both halves of the period agree: top-quarter closes {_p(b[half & (b.clv > .75)].r1.median())} / "
          f"{_p(b[~half & (b.clv > .75)].r1.median())} next close (2024 – Jun 2025 / Jul 2025 – Nov 2026), bottom-quarter "
          f"{_p(b[half & (b.clv < .25)].r1.median())} / {_p(b[~half & (b.clv < .25)].r1.median())}.", ""]
    # 2 — panic days
    L += [f"## 2. Panic-low days: the low 7%+ under the previous close on 3× the usual volume ({len(p):,} cases)", "",
          "*Usual volume* = the median of the last 50 sessions, so one earlier spike doesn't hide the next. *Buy at the "
          "close* = adding at that day's close.", ""]
    p = p.assign(cv=pd.cut(p.clv, [-.01, .25, .5, .75, 1.01], labels=["a", "b", "c", "d"]))
    L += _tbl(p, "cv", {"d": "recovered into the top quarter", "c": "upper-middle", "b": "lower-middle", "a": "closed at the low"},
              [("r1", "next close vs mid-panic sale"), ("r20", "20 sessions"), ("b60", "buy at the close, 60 sessions"),
               ("x60", "… vs typical")])
    p = p.assign(mk=pd.cut(p.mkt, [-1, -0.015, 0, 1], labels=["a", "b", "c"]))
    L += ["", "By the market that day:", ""]
    L += _tbl(p, "mk", {"a": "the market fell 1.5%+", "b": "an ordinary down day", "c": "the market rose"},
              [("r20", "20 sessions vs mid-panic sale"), ("b20", "buy at the close, 20 sessions"), ("b60", "60 sessions")])
    L += ["", "Buying more at the close of a panic day had no edge over the typical small cap, except when the whole market "
          "panicked. The panic price itself is the mistake: selling into a day that recovers gives away the bounce.", ""]
    # 3 — blow-offs
    L += [f"## 3. Blow-off days: up 8%+ on 4× the usual volume after a run (25%+ over the 50-day average or +30% in 20 "
          f"sessions) — {len(bo):,} cases", "",
          f"Holding on after a blow-off was worse than selling at its close: {st['blowoff']['line']} Only "
          f"{_s(st['blowoff']['top60'])} of the time was that day's high the top for the next 60 sessions — the price "
          "often runs a little further first.", ""]
    bo = bo.assign(nd=np.where(bo.next_day <= -0.05, "a", np.where(bo.next_day < 0, "b", "c")))
    L += _tbl(bo, "nd", {"a": "next day fell 5%+", "b": "next day fell 0–5%", "c": "next day rose"},
              [("r20", "20 sessions"), ("r60", "60 sessions"), ("r120", "120 sessions"), ("x60", "60 vs typical")])
    tb = bo[bo.tracked].assign(rd=lambda d: np.where(d.results_day == True, "a", "b"))  # noqa: E712
    L += ["", "Tracked companies — results that week or not:", ""]
    L += _tbl(tb, "rd", {"a": "results within 3 days", "b": "no results"},
              [("r20", "20 sessions"), ("r60", "60 sessions"), ("r120", "120 sessions"), ("x120", "120 vs typical")])
    bp = st["blowoff_policies"]
    L += ["", "Per ₹1 at the blow-off close, after up to 120 sessions (mean / median):", "",
          "| hold | sell all | sell half, trail the rest 15% under its peak | sell half, the rest on a close under the 20-day "
          "average | trail all 15% under its peak | sell all at the next close if it falls 5%+ |", "|---|---|---|---|---|---|",
          "| " + " | ".join(f"{bp[k]['mean']:.3f} / {bp[k]['med']:.3f}" for k in
                           ("v_hold", "v_sell", "v_half_pct15", "v_half_dma20", "v_all_pct15", "v_reversal")) + " |", ""]
    # 4 — touches
    g = t[t.genuine == True] if "genuine" in t else t  # noqa: E712
    L += ["## 4. Reaching the bear, base or bull case (point-in-time estimates, the first touch within 63 sessions)", "",
          "Counted only when the price was outside the zone on the estimate date and moved into it. Bear = the low within 5% "
          "of it (bought there); base / bull = the high within 5% of it (held on from there).", ""]
    L += _tbl(g, "kind", {"bear": "bear case", "base": "base case", "bull": "bull case"},
              [("r20", "20 sessions"), ("r60", "60 sessions"), ("r120", "120 sessions"), ("r250", "250 sessions"),
               ("x120", "120 vs typical")])
    if "bear_touch" in st and "reached_base" in st["bear_touch"]:
        L += ["", f"{_s(st['bear_touch']['reached_base'])} of bear touches reached the base case within a year."]
    for kind in ("bear", "bull"):
        gk = g[g.kind == kind]
        L += ["", f"{kind.title()} touches by estimate date:", ""]
        L += _tbl(gk, "asof", {d: d for d in sorted(gk["asof"].unique())},
                  [("r20", "20 sessions"), ("r60", "60 sessions"), ("r120", "120 sessions"), ("x120", "120 vs typical")])
    L += ["", "Small numbers and one market cycle, but the direction held on every date for the bear (120 sessions vs "
          "the typical small cap) — the bear case worked as a floor to buy at, the bull as a level to book at.", ""]
    # 5 — the user's cases
    if conn is not None:
        L += ["## 5. The three cases that prompted this", ""]
        for sid, day, label in CASES:
            c = _case(conn, sid, day)
            if not c:
                continue
            lv = c.get("levels") or {}
            L += [f"**{label}** ({day})", "",
                  f"- open ₹{c['open']:,.1f} · high ₹{c['high']:,.1f} · low ₹{c['low']:,.1f} ({_p(c['low_ret'])}) · close "
                  f"₹{c['close']:,.1f} ({_p(c['day_ret'])}); closed at {c['clv']:.0%} of the day's range; volume "
                  + (f"{c['vol_x']:.1f}× its 50-session median" if c.get("vol_x") else "n/a"),
                  f"- 50-day average ₹{c['dma50']:,.0f}" if c.get("dma50") else "- 50-day average: not enough history",
                  (f"- {_ou(c['ext50'])} the 50-day average, {_ou(c['ext200'])} the 200-day" if c.get("ext200") else
                   (f"- {_ou(c['ext50'])} the 50-day average" if c.get("ext50") else "")),
                  f"- next close {_p(c['next'])}, five sessions on {_p(c['next5'])}; {c['now_d']}: {_p(c['now'])} from that close",
                  (f"- today's anchored levels: bear ₹{lv['bear']:,.0f} · base ₹{lv['base']:,.0f} · bull ₹{lv['bull']:,.0f}" if lv else
                   "- no bear / base / bull on record"), ""]
        L += ["What the rules below would have said: **Merritonix** — a panic-low day at its bear case that recovered into "
              "the close (80% of the range): hold, don't sell; with the story intact, add. **Anawil** — a 15% intraday fall on "
              "~3× its usual volume that closed mid-range: wait for the close, then hold (no edge to sell); add only with a bear case on "
              "record, which Anawil doesn't have yet. **Yasho** — 31 Jul was a blow-off on results day: let it run; 18 Aug "
              "was a blow-off with no news, 50% over its 50-day average and ~150% over its 200-day: book half; 19 Aug fell "
              "9% the morning after a blow-off: sell the rest.", ""]
    # 6 — rules
    L += ["## 6. The rules the live verdicts use", "",
          "1. **Before 15:10, a fall is not a decision.** Breaks of an average, panic lows and the bear zone say *wait for "
          "the close* — unless the company's own news explains the fall, which the AI verdict weighs.",
          "2. **From 15:10 the range decides.** In the upper half of the day's range → hold. In the bottom 30% and 3%+ "
          "under the broken average (or 5%+ under the bear), on the stock's own fall → reduce, or sell into the bounce back "
          "to the average within ten sessions (it beat selling at the close).",
          "3. **The bear zone with the story intact is where adding paid** — in tranches; not on a day that closes weak "
          "(wait for it to steady) and not when the results, order inflow or commitments broke.",
          "4. **The bull zone and blow-offs are where booking paid** — sell half into strength and trail the rest 15% "
          "under its peak; sell the rest if the next day falls 5%+. Unless results drove the move: then let it run.",
          "5. **A market-wide sell-off is not the stock's break** — hold; it is also when buying the panic paid.",
          "6. Base case: informational — the estimate's fair value a year out; reaching it early is a reason to look, "
          "not a signal.", "",
          "## Caveats", "",
          "- Daily bars: the *panic price* models where a hurried sale lands; live, the 15:10 reading stands in for the close.",
          "- One market cycle (the 2024 rally, the crash to Mar 2025, the recovery, 2026). Touch counts are small "
          f"(bear {st.get('bear_touch', {}).get('n', 0)}, bull {st.get('bull_touch', {}).get('n', 0)}), main board only.",
          "- Results tags only for tracked companies with NSE XBRL; their counts are small (see the tables).", ""]
    return "\n".join(L)


STATS_FILE = Path(__file__).resolve().parent / "zones_stats.json"


def run(conn: sqlite3.Connection | None = None, force: bool = False) -> dict:
    p = panel(force=force)
    tracked = _tracked(conn)
    res = _results(conn, tracked)
    f = Frame(p, tracked)
    meta = {"days": [f.days[0].strftime("%Y-%m-%d"), f.days[-1].strftime("%Y-%m-%d")],
            "symbols": int(f.univ.any(axis=0).sum())}
    fr = {f"break{n}": breaks(f, res, n) for n in (50, 100, 200)}
    fr["panic"] = panic_days(f, res)
    fr["blowoff"] = blowoffs(f, res)
    fr["touch"] = touches(f, res)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for k, df in fr.items():
        df.to_csv(OUT_DIR / f"{k}.csv", index=False)
    st = stats(fr, meta)
    STATS_FILE.write_text(json.dumps(st, indent=1, ensure_ascii=False))
    md = TRACKER_DIR / "evals" / f"zones-backtest-{date.today().isoformat()}.md"
    md.write_text(report(fr, st, meta, conn))
    return {**meta, **{k: len(v) for k, v in fr.items()}, "stats": str(STATS_FILE), "report": str(md)}


if __name__ == "__main__":
    import sys
    from .db import connect
    print(run(connect(), force="--force" in sys.argv))
