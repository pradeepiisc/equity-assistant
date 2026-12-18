"""
Do company developments predict returns? A back-test over the history in data/tracker/dev_history.db
(tracker/dev_history.py) against data/swing/panel.pkl (NSE main board, split / bonus adjusted).

Same frame as tracker/tomorrow_backtest.py: small caps only (Nifty 100 + Midcap 150 out), liquid enough to sell
(60-day median turnover ≥ ₹20 lakh, price ≥ ₹20). Each return is set against the median small cap's return over the
same sessions; per row: median excess return at 20 / 60 / 120 sessions, how often it beat that median, and how often
the stock itself was down 25%+ after 120 sessions (end point, as in tomorrow_backtest).

Timing. A development's "known" session is the session it was disclosed in when disclosed by 15:30, else the next
session (bulk / block deals count as disclosed at 18:00 on the deal day). Entry is the NEXT session's close after the
known session — no same-day reaction is assumed. Repeats of the same type for the same stock within 20 sessions are
dropped (a preferential issue files an intimation, an outcome, approvals and an allotment).

Combinations, each against its price-only counterpart (price signals take one per stock per 20 sessions):
  a) close > SMA50 and > the prior 20-session high, with vs without a development in the last 10 sessions
  b) new 52-week high on ≥ 3× its 50-session median volume, with vs without a development in the 5 sessions before
     or on the day (the "unknown news spike" question)
  c) a quiet 52-week low (volume < 1.2× median) with vs without a fund raise in the prior 90 days
  d) promoter buying under SMA200 (downtrend) vs over it (uptrend), next to all small-cap days under / over SMA200

    python -m tracker.dev_backtest   # → tracker/dev_stats.json + data/tracker/evals/dev-backtest-<date>.md

SMEs are not in the panel, so SME developments are counted but not tested. Nothing here writes to the tracker db.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

import numpy as np
import pandas as pd

from .config import ROOT, TRACKER_DIR
from .dev_history import DB

PANEL = ROOT / "data" / "swing" / "panel.pkl"
STATS_PATH = ROOT / "tracker" / "dev_stats.json"
HZ = (20, 60, 120)
COOL = 20
MIN_N = 30
FUND_TYPES = {"pref_promoter", "pref_others", "pref_unspecified", "qip", "rights", "fund_raise_other"}
LABEL = {
    "promoter_buy": "Promoter buy (market, ≥ ₹25 L)", "promoter_sell": "Promoter sell (market, ≥ ₹25 L)",
    "pref_promoter": "Preferential / warrants to promoters", "pref_others": "Preferential / warrants to others",
    "pref_unspecified": "Preferential / warrants (allottee not stated)", "qip": "QIP", "rights": "Rights issue",
    "fund_raise_other": "Other fund raise", "order_win": "Order win", "investor_bulk_buy": "Notable-investor bulk buy",
    "business_update": "Business update (sales / production)", "acquisition": "Acquisition",
    "baseline": "Any small-cap day (baseline)",
}


def _big() -> set[str]:
    from .zones_backtest import _index_members
    return _index_members()


def _cool(mask: np.ndarray, gap: int = COOL) -> np.ndarray:
    """Keep the first signal per stock, then the next one at least `gap` sessions later."""
    out = np.zeros_like(mask)
    for j in range(mask.shape[1]):
        last = -10 ** 9
        for t in np.flatnonzero(mask[:, j]):
            if t - last >= gap:
                out[t, j] = True
                last = t
    return out


class Frame:
    def __init__(self):
        P = pd.read_pickle(PANEL)["panel"]
        C = P["close"]
        H, L, V, TO = (P[k].reindex_like(C) for k in ("high", "low", "volume", "turnover"))
        self.days = C.index.values.astype("datetime64[D]")
        self.syms = list(C.columns)
        self.col = {s: j for j, s in enumerate(self.syms)}
        self.nd = len(C)
        self.c = C.to_numpy(float)
        self.cf = C.ffill().to_numpy(float)
        big = _big()
        to60 = TO.rolling(60, min_periods=30).median().shift(1).to_numpy(float)
        prev = np.vstack([np.full((1, C.shape[1]), np.nan), self.cf[:-1]])
        with np.errstate(invalid="ignore"):
            self.univ = (to60 >= 20e5) & (prev >= 20) & np.isfinite(self.c) & \
                np.array([s not in big for s in self.syms])[None, :]
        self.sma50 = C.rolling(50, min_periods=50).mean().to_numpy(float)
        self.sma200 = C.rolling(200, min_periods=200).mean().to_numpy(float)
        self.hi20 = H.rolling(20, min_periods=20).max().shift(1).to_numpy(float)
        self.hi250 = H.rolling(250, min_periods=240).max().shift(1).to_numpy(float)
        self.lo250 = L.rolling(250, min_periods=240).min().shift(1).to_numpy(float)
        self.vmed50 = V.rolling(50, min_periods=40).median().shift(1).to_numpy(float)
        self.h, self.l, self.v = H.to_numpy(float), L.to_numpy(float), V.to_numpy(float)
        self.mkt = {}
        for n in HZ:
            m = np.full(self.nd, np.nan)
            for t in range(self.nd - n):
                with np.errstate(invalid="ignore", divide="ignore"):
                    r = self.cf[t + n] / self.c[t] - 1
                u = self.univ[t] & np.isfinite(r)
                if u.sum() > 50:
                    m[t] = np.nanmedian(r[u])
            self.mkt[n] = m
        self.panel = f"{C.index[0].date()} – {C.index[-1].date()}"

    def known(self, ts: str) -> int | None:
        """Session index on which a disclosure at `ts` is known (≤ 15:30 → that session, else the next one)."""
        d = np.datetime64(ts[:10], "D")
        pos = int(np.searchsorted(self.days, d, "left"))
        if pos < self.nd and self.days[pos] == d and ts[11:16] > "15:30":
            pos += 1
        return pos if pos < self.nd else None

    def stats(self, a: np.ndarray, b: np.ndarray) -> dict:
        """Entry sessions `a`, stock columns `b` → excess-return summary."""
        rec = {"n": int(len(a))}
        for n in HZ:
            ok = a + n < self.nd
            aa, bb = a[ok], b[ok]
            with np.errstate(invalid="ignore", divide="ignore"):
                r = self.cf[aa + n, bb] / self.c[aa, bb] - 1
                x = r - self.mkt[n][aa]
            f = np.isfinite(x)
            r, x = r[f], x[f]
            rec[f"n{n}"] = int(len(x))
            rec[f"med{n}"] = round(float(np.median(x)) * 100, 2) if len(x) else None
            rec[f"mean{n}"] = round(float(np.mean(x)) * 100, 2) if len(x) else None
            rec[f"beat{n}"] = round(float((x > 0).mean()) * 100, 1) if len(x) else None
            if n == 120:
                rec["fell25_120"] = round(float((r <= -0.25).mean()) * 100, 1) if len(x) else None
        return rec

    def signal_stats(self, mask: np.ndarray) -> dict:
        """Signal days (already in the universe) → entry at the next close."""
        tt, jj = np.nonzero(mask)
        e = tt + 1
        ok = (e < self.nd)
        e, jj = e[ok], jj[ok]
        fin = np.isfinite(self.c[e, jj])
        return self.stats(e[fin], jj[fin])


def _load_events(fr: Frame) -> tuple[dict, dict]:
    """type → list of (known session, column), deduped; plus counts of what could and could not be placed."""
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = conn.execute("SELECT type, symbol, ts FROM events WHERE ts IS NOT NULL ORDER BY type, symbol, ts").fetchall()
    conn.close()
    by: dict[str, dict[str, list[int]]] = {}
    counts: dict[str, dict] = {}
    for typ, sym, ts in rows:
        c = counts.setdefault(typ, {"all": 0, "not_in_panel": 0, "placed": 0})
        c["all"] += 1
        j = fr.col.get(sym)
        s = fr.known(ts) if ts >= "2024-01-01" else None
        if j is None or s is None:
            c["not_in_panel"] += 1
            continue
        c["placed"] += 1
        by.setdefault(typ, {}).setdefault(sym, []).append(s)
    out: dict[str, list[tuple[int, int]]] = {}
    for typ, d in by.items():
        lst = []
        for sym, ss in d.items():
            last = -10 ** 9
            for s in sorted(ss):
                if s - last >= COOL:
                    lst.append((s, fr.col[sym]))
                    last = s
        out[typ] = lst
    return out, counts


def _event_stats(fr: Frame, ev: list[tuple[int, int]], cond=None) -> dict:
    keep = [(s, j) for s, j in ev if fr.univ[s, j] and (cond is None or cond(s, j))]
    if not keep:
        return {"n": 0}
    s = np.array([k[0] for k in keep])
    j = np.array([k[1] for k in keep])
    e = s + 1
    ok = (e < fr.nd)
    s, j, e = s[ok], j[ok], e[ok]
    fin = np.isfinite(fr.c[e, j])
    return fr.stats(e[fin], j[fin])


def _window_any(m: np.ndarray, back: int) -> np.ndarray:
    """any(m[t-back .. t]) per cell."""
    cs = np.cumsum(m.astype(np.int32), axis=0)
    lag = np.vstack([np.zeros((back + 1, m.shape[1]), np.int32), cs[:-(back + 1)]])
    return (cs - lag) > 0


def run() -> dict:
    fr = Frame()
    events, counts = _load_events(fr)
    res: dict = {"asof": date.today().isoformat(), "panel": fr.panel, "stocks": len(fr.syms), "counts": counts,
                 "types": {}, "combos": {}}

    # per development type
    for typ in sorted(events):
        res["types"][typ] = _event_stats(fr, events[typ])
    res["types"]["baseline"] = fr.signal_stats(fr.univ & (np.arange(fr.nd) < fr.nd - 1)[:, None])

    # development matrices (known session); any type, and fund raises
    dev = np.zeros((fr.nd, len(fr.syms)), bool)
    fund = np.zeros_like(dev)
    for typ, ev in events.items():
        for s, j in ev:
            dev[s, j] = True
            if typ in FUND_TYPES:
                fund[s, j] = True
    with np.errstate(invalid="ignore"):
        # a) price confirms
        price_a = _cool(fr.univ & (fr.c > fr.sma50) & (fr.c > fr.hi20))
        d10 = _window_any(dev, 9)
        # b) 52-week high on 3× volume
        spike = _cool(fr.univ & (fr.h > fr.hi250) & (fr.v >= 3 * fr.vmed50))
        d5 = _window_any(dev, 5)
        # c) quiet 52-week low; fund raise known in the prior 90 calendar days
        qlow = _cool(fr.univ & (fr.l < fr.lo250) & (fr.v < 1.2 * fr.vmed50))
    t0 = np.searchsorted(fr.days, fr.days - np.timedelta64(90, "D"), "left")
    cs = np.vstack([np.zeros((1, dev.shape[1]), np.int32), np.cumsum(fund.astype(np.int32), axis=0)])
    f90 = (cs[1:] - cs[t0]) > 0
    C = res["combos"]
    C["a"] = {"label": "Close > SMA50 and > prior 20-session high",
              "price_only_all": fr.signal_stats(price_a),
              "with_dev_10": fr.signal_stats(price_a & d10),
              "without_dev_10": fr.signal_stats(price_a & ~d10)}
    C["b"] = {"label": "New 52-week high on ≥ 3× 50-session median volume",
              "price_only_all": fr.signal_stats(spike),
              "with_dev_5": fr.signal_stats(spike & d5),
              "without_dev_5": fr.signal_stats(spike & ~d5)}
    C["c"] = {"label": "Quiet 52-week low (volume < 1.2× median)",
              "price_only_all": fr.signal_stats(qlow),
              "with_fund_raise_90d": fr.signal_stats(qlow & f90),
              "without_fund_raise_90d": fr.signal_stats(qlow & ~f90)}
    pb = events.get("promoter_buy", [])
    with np.errstate(invalid="ignore"):
        down = fr.c < fr.sma200
        up = fr.c >= fr.sma200
        C["d"] = {"label": "Promoter buying by trend (SMA200 at the known session)",
                  "promoter_buy_downtrend": _event_stats(fr, pb, lambda s, j: down[s, j]),
                  "promoter_buy_uptrend": _event_stats(fr, pb, lambda s, j: up[s, j]),
                  "promoter_buy_no_sma200_yet": _event_stats(fr, pb, lambda s, j: not np.isfinite(fr.sma200[s, j])),
                  "any_day_downtrend": fr.signal_stats(fr.univ & down & (np.arange(fr.nd) < fr.nd - 1)[:, None]),
                  "any_day_uptrend": fr.signal_stats(fr.univ & up & (np.arange(fr.nd) < fr.nd - 1)[:, None])}
    res["sources"] = _sources()
    STATS_PATH.write_text(json.dumps(res, indent=1))
    _report(res)
    return res


def _sources() -> dict:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    out = {}
    for name, q in (("ann", "SELECT idx, COUNT(*), MIN(diss_ts), MAX(diss_ts) FROM ann GROUP BY idx"),
                    ("pit", "SELECT 'all', COUNT(*), MIN(diss_ts), MAX(diss_ts) FROM pit"),
                    ("sast", "SELECT 'equities', COUNT(*), MIN(ts), MAX(ts) FROM sast"),
                    ("deals", "SELECT kind, COUNT(*), MIN(d), MAX(d) FROM deals GROUP BY kind")):
        for r in conn.execute(q):
            out[f"{name}/{r[0]}"] = {"rows": r[1], "from": r[2], "to": r[3]}
    fails = conn.execute("SELECT source||'/'||idx, COUNT(*) FROM fetch_log WHERE status != 'ok' GROUP BY 1").fetchall()
    out["failed_ranges"] = dict(fails)
    conn.close()
    return out


def _cell(r: dict, k: str, n: int, pct: bool = False) -> str:
    nn = r.get(f"n{n}", 0)
    v = r.get(f"{k}{n}")
    if v is None:
        return f"– (n={nn})"
    s = f"{v:.0f}%" if pct else f"{v:+.1f}"
    return f"{s} (n={nn}){' too few' if nn < MIN_N else ''}"


def _row(label: str, r: dict) -> str:
    if not r or not r.get("n"):
        return f"| {label} | 0 | – | – | – | – | – | – |"
    fell = r.get("fell25_120")
    n120 = r.get("n120", 0)
    return (f"| {label} | {r['n']:,} | {_cell(r, 'med', 20)} | {_cell(r, 'med', 60)} | {_cell(r, 'med', 120)} | "
            f"{_cell(r, 'beat', 60, True)} | {_cell(r, 'beat', 120, True)} | "
            f"{'–' if fell is None else f'{fell:.1f}%'}{' too few' if n120 < MIN_N else ''} |")


HEAD = ["| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |",
        "|---|---|---|---|---|---|---|---|"]


def _report(res: dict) -> None:
    src = res["sources"]
    L = [f"# Company developments — back-test ({res['asof']})", "",
         f"Prices: NSE main board {res['panel']} ({res['stocks']:,} symbols), small caps only (Nifty 100 + Midcap 150 "
         "out), 60-day median turnover ≥ ₹20 lakh, price ≥ ₹20. Excess = the stock's return minus the median small "
         "cap's over the same sessions, in % points. Entry at the next session's close after the development was "
         "known (after-15:30 disclosures count from the next session). One event per type per stock per 20 sessions; "
         "price signals one per stock per 20 sessions. Cells with n < 30 are marked *too few*. Rows overlap in time "
         "(the same months feed many events), so n overstates independent evidence.", "",
         "## Data fetched (data/tracker/dev_history.db)", "", "| Source | rows | from | to |", "|---|---|---|---|"]
    for k, v in src.items():
        if k != "failed_ranges":
            L.append(f"| {k} | {v['rows']:,} | {v['from']} | {v['to']} |")
    L += ["", f"Failed fetch ranges: {src['failed_ranges'] or 'none'}. Historical JSON for bulk/block deals stops at 70 "
          "rows per reply, so the CSV form of the same endpoint was used; api/historical/bulk-deals returned 503. "
          "The PIT endpoint ignores index= (main board and SME come back together) and returns nothing after "
          f"{(src.get('pit/all') or {}).get('to', '?')[:10]} — so promoter buys / sells (and d) stop there; SAST Reg 29 "
          "continues but only covers ≥ 2% moves and is used here just for share counts.", "",
          "Events by type (all = classified; not in panel = SME, renamed or delisted symbols, untested):", "",
          "| Type | all | not in panel | placed |", "|---|---|---|---|"]
    for k, v in sorted(res["counts"].items(), key=lambda kv: -kv[1]["all"]):
        L.append(f"| {LABEL.get(k, k)} | {v['all']:,} | {v['not_in_panel']:,} | {v['placed']:,} |")
    L += ["", "## Per development type", "", *HEAD]
    for k, r in sorted(res["types"].items(), key=lambda kv: (kv[0] == "baseline", -(kv[1].get("med60") or -99))):
        L.append(_row(LABEL.get(k, k), r))
    names = {"price_only_all": "price signal, all", "with_dev_10": "… with a development in the last 10 sessions",
             "without_dev_10": "… without one", "with_dev_5": "… with a development in the 5 sessions before / on the day",
             "without_dev_5": "… without one (unknown-news spike)", "with_fund_raise_90d": "… with a fund raise in the prior 90 days",
             "without_fund_raise_90d": "… without one", "promoter_buy_downtrend": "promoter buy, under SMA200",
             "promoter_buy_uptrend": "promoter buy, over SMA200",
             "promoter_buy_no_sma200_yet": "promoter buy, before 200 sessions of history",
             "any_day_downtrend": "any small-cap day under SMA200 (price only)",
             "any_day_uptrend": "any small-cap day over SMA200 (price only)"}
    for key, block in res["combos"].items():
        L += ["", f"## {key}) {block['label']}", "", *HEAD]
        for k, r in block.items():
            if k != "label":
                L.append(_row(names.get(k, k), r))
    L += ["", "Notes: 52-week highs / lows need 240 sessions of history, so b) and c) start around Jan 2025; SMA200 "
          "rows start around Oct 2024. 120-session returns need entries before ~mid-2026. Classification is keyword "
          "rules on the NSE subject and its one-line summary (attachments are not read), so some events are mis-typed."]
    p = TRACKER_DIR / "evals" / f"dev-backtest-{res['asof']}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\n→ {p}\n→ {STATS_PATH}")


if __name__ == "__main__":
    run()
