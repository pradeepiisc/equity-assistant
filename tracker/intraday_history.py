"""
The intraday paper test's rules replayed on history (the user's ask, 1 Dec 2026: "the same back-test training can be
done today to have a good start, then refine on the 15 live days").

Data: Yahoo Finance 5-minute candles (yfinance; the last ~60 sessions, free, unofficial — the user chose it), for the
basket and every NSE EQ stock trading ₹2 cr+ a day (the paper test's list), cached in data/tracker/intraday/hist5m/.
Each session is rebuilt as the live engine sees it: a "reading" every 5 minutes at the close of each candle (09:20 …
15:30), the previous close and the features from the bhavcopy files before the day (intraday.features), the market's
median move per reading, results and material news known at the moment (feed_items by their own time — the feeds start
17 Oct 2026, so before that only the basket's results filings are known). A stock-day whose last candle disagrees with
the bhavcopy close by 1.5%+ (a split Yahoo adjusted for) is left out.

Then: rule v1 and every grid variant (intraday.simulate, the same code that trades live), the shadow book
(intraday.simulate_mom; the next-open score from the next session's first candle), and the checkpoint guard applied to
the history — plus a split-half check (both halves of the period must agree) before anything is proposed.

    python -m tracker.intraday_history fetch          # download (cached; re-run fills gaps)
    python -m tracker.intraday_history run            # replay → data/tracker/evals/intraday-5m-backtest-<date>.md
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sqlite3
import statistics
import sys
import time
from datetime import timedelta
from pathlib import Path

import pandas as pd

from . import intraday as I
from .config import DB_PATH, TRACKER_DIR
from .util import now_ist

HIST = TRACKER_DIR / "intraday" / "hist5m"
EVALS = TRACKER_DIR / "evals"
BATCH = 40


def _ro() -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=60)
    c.row_factory = sqlite3.Row
    return c


def universe(conn) -> list[str]:
    f = I.features(conn, now_ist().date().isoformat())
    return sorted(s for s, v in f.items() if (v.get("turn_cr") or 0) >= 2 or v.get("grp") == "basket")


def _yahoo(sym: str) -> str:
    return sym + ".NS"


def fetch(conn, period: str = "60d", interval: str = "5m") -> dict:
    """Download (and cache) the candles; one batch of 40 tickers a call, a pause between calls."""
    import yfinance as yf
    HIST.mkdir(parents=True, exist_ok=True)
    syms = [s for s in universe(conn) if not (HIST / f"{s}.pkl.gz").exists()]
    got = miss = 0
    for i in range(0, len(syms), BATCH):
        batch = syms[i:i + BATCH]
        try:
            df = yf.download(" ".join(_yahoo(s) for s in batch), period=period, interval=interval, group_by="ticker",
                             auto_adjust=False, threads=True, progress=False, timeout=30)
        except Exception as exc:
            print("batch failed", i, exc.__class__.__name__, exc)
            time.sleep(10)
            continue
        for s in batch:
            try:
                x = df[_yahoo(s)] if len(batch) > 1 else df
                x = x[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
            except KeyError:
                x = pd.DataFrame()
            if len(x):
                x.astype("float32").to_pickle(HIST / f"{s}.pkl.gz", compression="gzip")
                got += 1
            else:
                miss += 1
        print(f"{min(i + BATCH, len(syms))}/{len(syms)} fetched, {miss} empty", flush=True)
        time.sleep(2)
    return {"fetched": got, "empty": miss, "cached": len(list(HIST.glob("*.pkl.gz")))}


def _bhav_day(d: str) -> dict[str, tuple[float, float]]:
    p = next(iter(sorted(I.BHAV_DIR.glob(f"*/{d.replace('-', '')}.csv.gz"))), None)
    if not p:
        return {}
    out = {}
    for r in csv.DictReader(io.StringIO(gzip.decompress(p.read_bytes()).decode(errors="replace"))):
        if r.get("series") == "EQ":
            try:
                out[r["symbol"]] = (float(r["prev_close"]), float(r["close"]))
            except (ValueError, KeyError):
                pass
    return out


def _events(conn, d: str, feat: dict) -> tuple[dict, dict]:
    """Results and material news as known at their own time (the live engine uses fetched_at; history has no such
    moment for items back-filled when the feeds started)."""
    isin2sym = {v["isin"]: k for k, v in feat.items() if v.get("isin")}
    since = I._prev_session(d) + "T00:00"
    news: dict = {}
    results: dict = {}
    for r in conn.execute("SELECT feed, isin, subject, description, ts FROM feed_items WHERE isin IS NOT NULL "
                          "AND feed IN ('announcements','results') AND ts >= ? AND ts < ?", (since, d + "T23:59")):
        sym = isin2sym.get(r[1])
        if not sym:
            continue
        text = f"{r[2] or ''} {r[3] or ''}"
        if r[0] == "results" or re.search(r"financial result|outcome of board meeting", text, re.I):
            results.setdefault(sym, []).append(r[4])
        elif r[4] >= d and I.MATERIAL.search(text):
            news.setdefault(sym, []).append((r[4], (r[2] or r[3] or "")[:80]))
    for r in conn.execute("SELECT s.nse_symbol, q.filed_at FROM financials_q q JOIN stocks s USING(sid) "
                          "WHERE q.filed_at >= ? AND q.filed_at < ?", (since, d + "T23:59")):
        if r[0]:
            results.setdefault(r[0], []).append(str(r[1]))
    return news, results


def load_candles() -> dict[str, pd.DataFrame]:
    out = {}
    for p in sorted(HIST.glob("*.pkl.gz")):
        x = pd.read_pickle(p, compression="gzip")
        idx = x.index.tz_convert("Asia/Kolkata") if x.index.tz is not None else x.index.tz_localize("Asia/Kolkata")
        x.index = idx
        out[p.name[:-7]] = x
    return out


def build_days(conn, candles: dict[str, pd.DataFrame]):
    """Yield (Day, next-session first prices, notes) for every session in the candles, oldest first."""
    by_day: dict[str, dict[str, pd.DataFrame]] = {}
    for s, x in candles.items():
        for d, g in x.groupby(x.index.date):
            by_day.setdefault(d.isoformat(), {})[s] = g
    days = sorted(by_day)
    for n, d in enumerate(days):
        feat = I.features(conn, d)
        bh = _bhav_day(d)
        readings: dict[str, dict] = {}
        skipped = 0
        for s, g in by_day[d].items():
            if s not in bh or s not in feat:
                continue
            pc, close = bh[s]
            if not pc or not close or abs(float(g["Close"].iloc[-1]) / close - 1) > 0.015:
                skipped += 1                       # Yahoo's prices disagree with the exchange (a split): out
                continue
            cum = 0.0
            for ts, row in g.iterrows():
                cum += float(row["Volume"] or 0)
                hh = (ts + timedelta(minutes=5)).strftime("%H:%M")
                if hh > "15:30":
                    continue
                readings.setdefault(hh, {})[s] = (float(row["Close"]), pc, cum)
        times = sorted(readings)
        market = {}
        for hh in times:
            mv = [q[0] / q[1] - 1 for q in readings[hh].values() if q[1]]
            market[hh] = statistics.median(mv) if len(mv) >= 20 else None
        first = {}
        for hh in times:
            for s, q in readings[hh].items():
                first.setdefault(s, q[0] / q[1] - 1)
        news, results = _events(conn, d, feat)
        day = I.Day(d, times, readings, feat, market, news, results, "yahoo5m", first, {hh: "grid" for hh in times})
        nxt = {}
        if n + 1 < len(days):
            for s, g in by_day[days[n + 1]].items():
                nxt[s] = float(g["Open"].iloc[0])
        yield day, nxt, {"stocks": len(by_day[d]), "split_skipped": skipped}


def run(conn) -> Path:
    from .intraday import STATES, _money, _stats, passes, _proxy, variants, vname
    candles = load_candles()
    _, p = I.rule_for(conn, "2026-12-02")
    vs = variants(p)
    names = [vname(v) for v in vs]
    cur = vname(p)
    if cur not in names:
        vs.append(p)
        names.append(cur)
    trades: dict[str, list] = {n: [] for n in names}
    mom: list[dict] = []
    days, notes = [], []
    t0 = time.time()
    for day, nxt, note in build_days(conn, candles):
        days.append(day.d)
        notes.append(note)
        for v, nm in zip(vs, names):
            for t in I.simulate(day, v, fine=False)["trades"]:
                trades[nm].append({**t, "d": day.d})
        for c in I.simulate_mom(day):
            px = nxt.get(c["sym"])
            if px:
                sell = px * (1 - I.MOM["slip"])
                c["next_open_net"] = round((sell - c["entry"]) * c["qty"] - I.charges_delivery(c["entry"], sell, c["qty"])["total"], 2)
            mom.append({**c, "d": day.d})
        print(f"{day.d}: {len(day.times)} readings, {note['stocks']} stocks ({time.time() - t0:.0f}s)", flush=True)
    half = days[len(days) // 2] if days else ""
    rows = []
    for nm in names:
        tr = trades[nm]
        st = _stats(tr)
        st["h1"] = round(sum(t["net"] for t in tr if t["d"] < half))
        st["h2"] = round(sum(t["net"] for t in tr if t["d"] >= half))
        st["basket"] = round(sum(t["net"] for t in tr if t["grp"] == "basket"))
        st["n_basket"] = sum(t["grp"] == "basket" for t in tr)
        rows.append({"variant": nm, "current": nm == cur, **st, "params": vs[names.index(nm)]})
    rows.sort(key=lambda r: -r["net"])
    curr = next(r for r in rows if r["current"])
    cur_px = _proxy(p)
    passing = []
    for r in rows:
        if r["current"]:
            continue
        ok, why = passes(r, curr, cur_px, r["params"])
        if ok and r["h1"] > curr["h1"] and r["h2"] > curr["h2"]:
            passing.append(r)
    best = passing[0] if passing else None

    def grp(rows_, key):
        out: dict = {}
        for c in rows_:
            out.setdefault(key(c), []).append(c)
        return out

    def momtab(groups: dict, order=None) -> list[str]:
        L = ["| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
        ks = sorted(groups, key=lambda k: (order.index(k) if order and k in order else 99, str(k)))
        for k in ks:
            g = groups[k]
            mean = lambda f: statistics.mean([c[f] for c in g if c.get(f) is not None]) if any(c.get(f) is not None for c in g) else 0
            L.append(f"| {k} | {len(g)} | {round(100 * sum(c['close_net'] > 0 for c in g) / len(g))}% | {_money(mean('close_net'))} | "
                     f"{_money(mean('target_net'))} | {_money(mean('trail_net'))} | {_money(mean('stop1_net'))} | "
                     f"{_money(mean('next_open_net'))} |")
        return L

    jumps = [c for c in mom if c["kind"] == "jump"]
    dips = [c for c in mom if c["kind"] == "dip"]
    L = [f"# Intraday rules on history — 5-minute candles, {days[0] if days else '—'} → {days[-1] if days else '—'}", "",
         __doc__.strip().split("\n\n")[1], "",
         f"{len(days)} sessions; {len(candles)} stocks with candles; stock-days left out for a split mismatch: "
         f"{sum(n['split_skipped'] for n in notes)}. Results and news before 17 Oct 2026: the basket's results filings only.", "",
         "## The dip rule (paper trades, at most 3 a day, ₹1 lakh, Zerodha intraday charges, 0.1% slippage a side)", "",
         f"Rule v1 ({cur}): **{curr['n']} trades, {curr['win']}% won, net {_money(curr['net'])}, {_money(curr['mean'])} a trade** "
         f"(first half {_money(curr['h1'])}, second half {_money(curr['h2'])}; basket {_money(curr['basket'])} on {curr['n_basket']}; "
         f"charges ₹{curr['charges']:,}).", "",
         "| Variant | Trades | Won | Net | Per trade | Without best | 1st half | 2nd half | Basket |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    seen = set()
    for r in rows:
        sig = (r["n"], r["net"])
        if (sig in seen or len(seen) >= 15) and not r["current"]:
            continue
        seen.add(sig)
        nm = f"**{r['variant']} (v1)**" if r["current"] else r["variant"]
        L.append(f"| {nm} | {r['n']} | {r['win']}% | {_money(r['net'])} | {_money(r['mean'])} | {_money(r['net_ex_best'])} | "
                 f"{_money(r['h1'])} | {_money(r['h2'])} | {_money(r['basket'])} |")
    L += ["", "**Proposal:** " + (
        f"start from {best['variant']} — it passes the checkpoint guard on this history (₹250+ a trade more, more in total, "
        f"still ahead without its best trade, 6+ trades, the 2-year daily test not against it) and is ahead in both halves."
        if best else "keep v1 — no variant passes the checkpoint guard and both halves.")]
    L += ["", "## The shadow book on the same sessions (₹1 lakh a call)", "", "**Jumps by trend state**", ""]
    L += momtab(grp(jumps, lambda c: c["state"]), list(STATES))
    L += ["", "**Jumps: after 1–3 quiet sessions vs not**", ""]
    L += momtab(grp(jumps, lambda c: "after quiet sessions" if c["factors"].get("jump_quiet") else "no quiet run-up"))
    L += ["", "**Jumps: overbought the day before vs not**", ""]
    L += momtab(grp(jumps, lambda c: "overbought" if c["factors"].get("overbought") else "not overbought"))
    L += ["", "**Momentum-state jumps: overbought vs not**", ""]
    L += momtab(grp([c for c in jumps if c["state"] == "momentum"],
                    lambda c: "momentum, overbought" if c["factors"].get("overbought") else "momentum, not overbought"))
    L += ["", "**Dips (−1%+) in momentum stocks that jumped in the last 5 sessions**", ""]
    L += momtab(grp(dips, lambda c: "overbought" if c["factors"].get("overbought") else "not overbought"))
    f3 = [c for c in jumps if c["first3"]]
    L += ["", f"Momentum jumps with 3 slots a day (the first three each session): {len(f3)} trades, "
          f"{_money(sum(c['close_net'] for c in f3))} sold at 15:10, {_money(sum(c['target_net'] for c in f3))} with the +2% "
          f"target, {_money(sum(c['trail_net'] for c in f3))} with the trail, {_money(sum(c['stop1_net'] for c in f3))} with a 1% stop."]
    L += ["", "_Survivorship: the list is today's liquid stocks and today's basket. Readings are 5-minute candle closes "
          "(the live reader's grid); no 1-minute exits here._"]
    EVALS.mkdir(parents=True, exist_ok=True)
    out = EVALS / f"intraday-5m-backtest-{now_ist().date().isoformat()}.md"
    out.write_text("\n".join(L) + "\n")
    (EVALS / f"intraday-5m-backtest-{now_ist().date().isoformat()}.json").write_text(json.dumps(
        {"days": days, "v1": {k: curr[k] for k in ("n", "net", "mean", "win", "h1", "h2")},
         "best": None if not best else {"variant": best["variant"], "params": best["params"],
                                        **{k: best[k] for k in ("n", "net", "mean", "win", "h1", "h2")}},
         "top": [{k: r[k] for k in ("variant", "n", "net", "mean", "win", "h1", "h2")} for r in rows[:20]]}, default=str))
    return out


def main(argv: list[str]) -> int:
    conn = _ro()
    cmd = argv[0] if argv else "run"
    if cmd == "fetch":
        print(fetch(conn))
    elif cmd == "run":
        print(run(conn))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
