"""
Your real portfolio, day by day — what you held, what it was worth, and how the money grew.

Sources: the Zerodha tradebooks (data/tracker/tradebook/tradebook-<ACCOUNT>-EQ.csv, Console → Reports → Tradebook)
and the Kite save of the same accounts (portfolio/<ACCOUNT>/holdings/holdings.json + positions.json, the 16:00 job).

Positions per account, end of each session:
  · an account with a Kite save is walked BACK from it. Kite's `quantity` at the 16:00 save leaves out the previous
    session's buys (still T1) and already takes off the day's sells, so the end of the previous session is
    quantity + that session's buys + the day's sells (checked against the 31 May 2026 snapshot: 4 of ~130 differ,
    each explained — a late-credited bonus, an ISIN change). The save's own day is added from positions.json.
  · an account without one (CQN676, no Kite keys) is walked FORWARD from nothing at its first trade.
  · splits / bonuses change the share count on the ex-date (NSE's file, else a gap no circuit band allows); an ISIN
    that changed with a split is one holding under the symbol's latest ISIN. Shares that appear with no trade before
    the stock ever traded are an IPO allotment — money in at the issue price (the listing day's previous close).
Prices: the cached NSE / BSE bhavcopies (NSE first), so a stock sold long ago is priced too.

Each session, per account and for all accounts together ('ALL'):
  value     Σ shares × close
  flow      buys − sells at the traded prices (+ allotments): money put in or taken out, not growth
  charges   estimated delivery charges: STT 0.1% both sides, stamp 0.015% on buys, exchange + SEBI + GST ≈ 0.0035%,
            DP ₹15.93 per stock sold per day (brokerage on delivery is nil)
  ret       (value − previous value − flow − charges) / (previous value + flow / 2) — the day's return on the money at
            work, so adding money is not growth and selling is not a loss (Modified Dietz, one day)
  ew_ret    the average day's return of the stocks held at the previous close: the same stocks, equal weight
Computed once and stored (pf_daily, pf_positions, pf_quotes); `refresh` adds the sessions not stored yet, a new
tradebook rebuilds. Dividends are not in it yet (they'd add a little to `ret`).

    python -m tracker portfolio-history [--rebuild]      # import / update, then the reconciliation
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd

from . import corpactions, prices
from .config import PORTFOLIO_DIR, TRACKER_DIR, load_settings
from .db import kv_get, kv_set
from .util import now_ist

TB_DIR = TRACKER_DIR / "tradebook"
DDL = [
    "CREATE TABLE IF NOT EXISTS pf_daily (account TEXT NOT NULL, d TEXT NOT NULL, value REAL, flow REAL, charges REAL, "
    "pnl REAL, ret REAL, ew_ret REAL, held INTEGER, PRIMARY KEY (account, d))",
    "CREATE TABLE IF NOT EXISTS pf_positions (account TEXT NOT NULL, d TEXT NOT NULL, isin TEXT NOT NULL, qty REAL, "
    "PRIMARY KEY (account, d, isin))",
    "CREATE TABLE IF NOT EXISTS pf_quotes (isin TEXT NOT NULL, d TEXT NOT NULL, symbol TEXT, close REAL, ret REAL, "
    "PRIMARY KEY (isin, d))",
]
STT, STAMP, TXN, DP = 0.001, 0.00015, 0.000035, 15.93


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)


# ── inputs ──────────────────────────────────────────────────────────────────

def tradebook(conn: sqlite3.Connection, account: str) -> pd.DataFrame:
    """Console tradebooks, then the Kite job's daily trade files for the days after them (ISIN filled from the symbol)."""
    files = sorted(TB_DIR.glob(f"tradebook-{account}-*.csv"))
    rd = dict(dtype={"trade_id": str, "order_id": str, "isin": str})
    t = pd.concat([pd.read_csv(f, **rd) for f in files], ignore_index=True) if files else pd.DataFrame()
    covered = t["trade_date"].max() if len(t) else ""
    daily = [f for f in sorted((PORTFOLIO_DIR / account / "holdings" / "trades").glob("20*.csv")) if f.stem > covered]
    if daily:
        k = pd.concat([pd.read_csv(f, **rd) for f in daily])
        sym2isin = dict(zip(t["symbol"], t["isin"])) if len(t) else {}
        for r in conn.execute("SELECT symbol, isin FROM refdata WHERE exch='NSE' AND isin IS NOT NULL"):
            sym2isin.setdefault(r["symbol"], r["isin"])
        k["isin"] = [i if isinstance(i, str) and i else sym2isin.get(sym) for i, sym in zip(k["isin"], k["symbol"])]
        t = pd.concat([t, k[k["isin"].notna()]], ignore_index=True)
    if not len(t):
        return pd.DataFrame(columns=["d", "isin", "symbol", "qty", "price"])
    t = t.drop_duplicates(["trade_id", "exchange", "trade_date", "isin"])
    sign = np.where(t["trade_type"].str.lower() == "buy", 1.0, -1.0)
    return pd.DataFrame({"d": t["trade_date"].astype(str), "isin": t["isin"], "symbol": t["symbol"],
                         "qty": t["quantity"].astype(float) * sign, "price": t["price"].astype(float)})


def kite_save(conn: sqlite3.Connection, account: str) -> dict | None:
    """The 16:00 save: holdings (Kite quantity), the day's net CNC trades, and the day it was taken."""
    base = PORTFOLIO_DIR / account / "holdings"
    if not (base / "holdings.json").exists():
        return None
    st = kv_get(conn, f"kite_daily:{account}") or {}
    day = st.get("day") if st.get("status") == "saved" else None
    if not day:
        day = date.fromtimestamp((base / "holdings.json").stat().st_mtime).isoformat()
    hold = json.loads((base / "holdings.json").read_text())
    pos = json.loads((base / "positions.json").read_text()) if (base / "positions.json").exists() else {}
    return {"day": day, "holdings": hold, "day_trades": [p for p in pos.get("day", []) if p.get("product") == "CNC"]}


def _quotes(isins: set[str], symbols: set[str], start: date, end: date) -> dict[str, pd.DataFrame]:
    """Raw daily close / open per ISIN from the cached bhavcopies, NSE first — also any ISIN trading under one of
    `symbols` (the ISIN a stock had before a split changed it)."""
    rows: dict[str, dict[str, tuple]] = defaultdict(dict)
    d = start
    while d <= end:
        for exch in ("BSE", "NSE"):                      # NSE last, so it wins a day both have
            for r in prices.read_cache(exch, d) or []:
                if (r["isin"] in isins or (r.get("symbol") or r.get("code")) in symbols) and r["close"]:
                    rows[r["isin"]][d.isoformat()] = (r.get("symbol") or r.get("code"), r["open"], r["close"],
                                                      r["prev_close"])
        d += timedelta(days=1)
    return {i: pd.DataFrame.from_dict(v, orient="index", columns=["symbol", "open", "close", "prev_close"]).sort_index()
            for i, v in rows.items()}


def _canonical(frames: list[pd.DataFrame], quotes: dict[str, pd.DataFrame]) -> dict[str, str]:
    """ISIN → the ISIN its symbol trades under now (a split that changed the ISIN stays one holding)."""
    last_seen: dict[str, str] = {}
    by_sym: dict[str, set[str]] = defaultdict(set)
    for f in frames:
        for sym, isin, d in zip(f["symbol"], f["isin"], f["d"]):
            by_sym[sym].add(isin)
            last_seen[isin] = max(last_seen.get(isin, ""), d)
    for isin, q in quotes.items():
        if len(q):
            last_seen[isin] = max(last_seen.get(isin, ""), q.index[-1])
            by_sym[q["symbol"].iloc[-1]].add(isin)
    out = {}
    for isins in by_sym.values():
        top = max(isins, key=lambda i: last_seen.get(i, ""))
        out.update({i: top for i in isins})
    return out


def _series(conn: sqlite3.Connection, isins: list[str], quotes: dict[str, pd.DataFrame], days: list[str]) -> dict:
    """Per holding (canonical ISIN): close, day return and the share multiplier on each session."""
    q = pd.concat([quotes[i] for i in isins if i in quotes]).sort_index()
    q = q[~q.index.duplicated(keep="last")]
    sym = q["symbol"].iloc[-1] if len(q) else None
    ca = {ex: f for ex, f, _ in corpactions.factors_for(conn, sym)} if sym else {}
    close = q["close"].reindex(days)
    listed = issue = None
    if len(q) and q.index[0] > days[0]:                 # first traded inside the window: a listing
        listed = q.index[0]
        r0 = q.loc[listed]
        issue = r0["prev_close"] or r0["open"] or r0["close"]
    mult = pd.Series(1.0, index=days)
    ret = pd.Series(0.0, index=days)
    prev_c = None
    for d in days:
        c = close.get(d)
        if pd.isna(c):
            continue
        if prev_c:
            s = ca.get(d) or corpactions.infer(prev_c, q.at[d, "open"] if d in q.index else None, c) or 1.0
            mult[d] = 1 / s
            ret[d] = c / (prev_c * s) - 1
        prev_c = c
    return {"symbol": sym, "close": close.ffill(), "ret": ret, "mult": mult, "listed": listed, "issue": issue}


# ── positions ───────────────────────────────────────────────────────────────

def _anchor(save: dict, canon: dict[str, str], tb: pd.DataFrame, prev_session: str) -> tuple[dict[str, float], dict]:
    """End-of-session positions the day before the save, and the save day's own net trades (used when no trade
    file has that day)."""
    q: dict[str, float] = defaultdict(float)
    sym2isin = {h["symbol"]: h["isin"] for h in save["holdings"]}
    sym2isin.update(dict(zip(tb["symbol"], tb["isin"])))
    for h in save["holdings"]:
        if h.get("isin"):
            q[canon.get(h["isin"], h["isin"])] += float(h["quantity"] or 0)
    day_net: dict[str, tuple[float, float]] = {}
    for p in save["day_trades"]:
        isin = sym2isin.get(p["symbol"])
        if not isin:
            continue
        k, n = canon.get(isin, isin), float(p["quantity"] or 0)
        day_net[k] = (n, float(p["buy_price"] if n > 0 else p["sell_price"]) or 0.0)
    today = tb[tb["d"] == save["day"]]
    if len(today):
        for k, n in today[today["qty"] < 0].groupby("key")["qty"].sum().items():
            q[k] += -n                                      # Kite already took the day's sells off
    else:
        for k, (n, _) in day_net.items():
            if n < 0:
                q[k] += -n
    for k, n in tb[(tb["d"] == prev_session) & (tb["qty"] > 0)].groupby("key")["qty"].sum().items():
        q[k] += n                                           # the previous session's buys are still T1
    return dict(q), day_net


def build(conn: sqlite3.Connection, accounts: list[str] | None = None, log=print) -> dict:
    accounts = accounts or [a for a in load_settings()["accounts"] if list(TB_DIR.glob(f"tradebook-{a}-*.csv"))]
    tbs = {a: tradebook(conn, a) for a in accounts}
    saves = {a: kite_save(conn, a) for a in accounts}
    start = min(date.fromisoformat(t["d"].min()) for t in tbs.values() if len(t))
    end = max([date.fromisoformat(t["d"].max()) for t in tbs.values() if len(t)]
              + [date.fromisoformat(s["day"]) for s in saves.values() if s])
    isins = set().union(*(set(t["isin"]) for t in tbs.values()))
    for s in saves.values():
        if s:
            isins |= {h["isin"] for h in s["holdings"] if h.get("isin")}
    log(f"reading bhavcopies {start - timedelta(days=7)} → {end} for {len(isins)} ISINs …")
    symbols = set().union(*(set(t["symbol"]) for t in tbs.values()))
    quotes = _quotes(isins, symbols, start - timedelta(days=7), end)
    hold_frames = [pd.DataFrame({"symbol": [h["symbol"] for h in s["holdings"]], "isin": [h["isin"] for h in s["holdings"]],
                                 "d": s["day"]}) for s in saves.values() if s]
    canon = _canonical(list(tbs.values()) + hold_frames, quotes)
    days = sorted(d for d in set().union(*(set(q.index) for q in quotes.values()))
                  if start.isoformat() <= d <= end.isoformat())
    keys = sorted(set(canon.get(i, i) for i in isins))
    members = defaultdict(list)
    for i in isins | {i for i in quotes if canon.get(i, i) in set(keys)}:
        members[canon.get(i, i)].append(i)
    unpriced = sorted(k for k in keys if not any(i in quotes for i in members[k]))
    S = {k: _series(conn, members[k], quotes, days) for k in keys if k not in unpriced}
    report: dict = {"days": [days[0], days[-1]], "accounts": {}}
    pos_rows, daily = [], {}
    for a in accounts:
        tb = tbs[a].copy()
        tb["key"] = [canon.get(i, i) for i in tb["isin"]]
        skipped = tb[~tb["key"].isin(list(S))]            # ETFs, bonds, anything the equity bhavcopy doesn't price
        tb = tb[tb["key"].isin(list(S))]
        tb = tb.assign(aq=tb["qty"].abs(), v=tb["qty"].abs() * tb["price"]).reset_index(drop=True)
        B = tb[tb.qty > 0].groupby(["d", "key"]).agg(q=("aq", "sum"), v=("v", "sum"))
        Sl = tb[tb.qty < 0].groupby(["d", "key"]).agg(q=("aq", "sum"), v=("v", "sum"))
        buys = defaultdict(dict); sells = defaultdict(dict)
        for (d, k), r in B.iterrows():
            buys[d][k] = (r.q, r.v)
        for (d, k), r in Sl.iterrows():
            sells[d][k] = (r.q, r.v)
        save = saves[a]
        first = tb["d"].min()
        acc_days = [d for d in days if d >= first]
        eod: dict[str, dict[str, float]] = {}
        neg, arrivals = defaultdict(float), {}
        if save:
            anchor_day = max(d for d in acc_days if d < save["day"])
            q, day_net = _anchor(save, canon, tb, anchor_day)
            q = {k: v for k, v in q.items() if k in S}
            day_net = {k: v for k, v in day_net.items() if k in S}
            if save["day"] in acc_days and save["day"] not in buys and save["day"] not in sells:
                for k, (n, p) in day_net.items():
                    (buys if n > 0 else sells)[save["day"]][k] = (abs(n), abs(n) * p)
            eod[anchor_day] = q
            cur = dict(q)
            for d in reversed([x for x in acc_days if x <= anchor_day]):
                eod[d] = {k: v for k, v in cur.items() if abs(v) > 1e-9}
                prev = {}
                for k in set(cur) | set(buys.get(d, {})) | set(sells.get(d, {})):
                    v = cur.get(k, 0) - buys.get(d, {}).get(k, (0, 0))[0] + sells.get(d, {}).get(k, (0, 0))[0]
                    v /= S[k]["mult"].get(d, 1.0) if k in S else 1.0
                    if k in S and S[k]["listed"] is not None and d <= S[k]["listed"] and v > 1e-9:
                        arrivals[(d, k)] = v                 # allotted before listing: arrives on the listing day
                        v = 0.0
                    if v < -1e-9:
                        neg[k] = min(neg[k], v)
                        v = 0.0
                    prev[k] = v
                cur = prev
            fwd_from = anchor_day
        else:
            fwd_from = None
        # forward: from nothing (no Kite save) or from the anchor to the last day
        cur = dict(eod.get(fwd_from, {})) if fwd_from else {}
        for d in acc_days:
            if fwd_from and d <= fwd_from:
                continue
            nxt = {}
            for k in set(cur) | set(buys.get(d, {})) | set(sells.get(d, {})):
                v = cur.get(k, 0) * (S[k]["mult"].get(d, 1.0) if k in S else 1.0)
                v += buys.get(d, {}).get(k, (0, 0))[0] - sells.get(d, {}).get(k, (0, 0))[0]
                if v < -1e-9:
                    neg[k] = min(neg[k], v)
                    v = 0.0
                if v > 1e-9:
                    nxt[k] = v
            eod[d] = nxt
            cur = nxt
        # daily figures
        prev_q, rows = None, {}
        for d in acc_days:
            q = eod.get(d, {})
            val = sum(v * S[k]["close"].get(d, np.nan) for k, v in q.items() if k in S and not pd.isna(S[k]["close"].get(d)))
            if prev_q is None:
                rows[d] = dict(value=val, flow=0.0, charges=0.0, pnl=0.0, ret=0.0, ew_ret=0.0, held=len(q))
                prev_q, prev_val = q, val
                continue
            bv = sum(v for _, v in buys.get(d, {}).values())
            sv = sum(v for _, v in sells.get(d, {}).values())
            arr = sum(n * (S[k]["issue"] or 0) for (dd, k), n in arrivals.items() if dd == d)
            flow = bv - sv + arr
            ch = STT * (bv + sv) + STAMP * bv + TXN * 1.18 * (bv + sv) + DP * len(sells.get(d, {}))
            pnl = val - prev_val - flow - ch
            den = prev_val + flow / 2
            held = [k for k, v in prev_q.items() if v > 0 and k in S]
            rows[d] = dict(value=val, flow=flow, charges=ch, pnl=pnl, ret=pnl / den if den > 0 else 0.0,
                           ew_ret=float(np.mean([S[k]["ret"][d] for k in held])) if held else 0.0, held=len(q))
            prev_q, prev_val = q, val
        daily[a] = rows
        for d, q in eod.items():
            pos_rows += [(a, d, k, v) for k, v in q.items() if v > 1e-9]
        report["accounts"][a] = {
            "from": acc_days[0] if acc_days else None, "anchor": save["day"] if save else "none (built forward from 0)",
            "trades": int(len(tb)), "unpriced": skipped.groupby("symbol").size().to_dict(), "negative": {S[k]["symbol"] if k in S else k: round(v, 1) for k, v in neg.items()},
            "allotments": {f"{S[k]['symbol']} {d}": round(n, 1) for (d, k), n in arrivals.items()},
            "end_value": round(rows[acc_days[-1]]["value"]) if acc_days else None,
        }
    # all accounts together
    all_days = sorted(set().union(*(set(r) for r in daily.values())))
    allrows, prev_val = {}, None
    held_by_day = defaultdict(set)
    for a, q_by_d in _group(pos_rows).items():
        for d, ks in q_by_d.items():
            held_by_day[d] |= ks
    prev_d = None
    for d in all_days:
        parts = [daily[a][d] for a in daily if d in daily[a]]
        val = sum(p["value"] for p in parts)
        flow = sum(p["flow"] for p in parts)
        ch = sum(p["charges"] for p in parts)
        pnl = sum(p["pnl"] for p in parts)
        den = (prev_val or 0) + flow / 2
        held = [k for k in held_by_day.get(prev_d, set()) if k in S]
        allrows[d] = dict(value=val, flow=flow, charges=ch, pnl=pnl,
                          ret=pnl / den if prev_val and den > 0 else 0.0,
                          ew_ret=float(np.mean([S[k]["ret"][d] for k in held])) if held else 0.0,
                          held=len(held_by_day.get(d, ())))
        prev_val, prev_d = val, d
    daily["ALL"] = allrows
    ensure(conn)
    conn.execute("DELETE FROM pf_daily")
    conn.execute("DELETE FROM pf_positions")
    conn.execute("DELETE FROM pf_quotes")
    conn.executemany("INSERT INTO pf_daily VALUES (?,?,?,?,?,?,?,?,?)",
                     [(a, d, r["value"], r["flow"], r["charges"], r["pnl"], r["ret"], r["ew_ret"], r["held"])
                      for a, rows in daily.items() for d, r in rows.items()])
    conn.executemany("INSERT INTO pf_positions VALUES (?,?,?,?)", pos_rows)
    conn.executemany("INSERT INTO pf_quotes VALUES (?,?,?,?,?)",
                     [(k, d, s["symbol"], None if pd.isna(s["close"][d]) else float(s["close"][d]), float(s["ret"][d]))
                      for k, s in S.items() for d in days])
    report["built_at"] = now_ist().isoformat(timespec="seconds")
    kv_set(conn, "pf_history", report)
    conn.commit()
    return report


def _group(pos_rows) -> dict:
    out: dict = defaultdict(lambda: defaultdict(set))
    for a, d, k, _ in pos_rows:
        out[a][d].add(k)
    return out


def positions_on(conn: sqlite3.Connection, account: str, d: str) -> dict[str, float]:
    r = conn.execute("SELECT MAX(d) d FROM pf_positions WHERE account=? AND d<=?", (account, d)).fetchone()
    if not r or not r["d"]:
        return {}
    return {x["isin"]: x["qty"] for x in conn.execute("SELECT isin, qty FROM pf_positions WHERE account=? AND d=?",
                                                       (account, r["d"]))}


# ── for the Today card ──────────────────────────────────────────────────────

def index_closes(name: str, days: list[str]) -> dict[str, float]:
    """An NSE index's closes from the cached ind_close_all files (sectors.py downloads them)."""
    import gzip
    import io
    want, out = set(days), {}
    for f in sorted((prices.RAW_DIR / "indices").glob("20*/*.csv.gz")):
        d = f"{f.stem[:4]}-{f.stem[4:6]}-{f.stem[6:8]}"
        if d not in want:
            continue
        t = pd.read_csv(io.BytesIO(gzip.decompress(f.read_bytes())))
        r = t[t["Index Name"].str.lower() == name.lower()]
        if len(r):
            out[d] = float(r["Closing Index Value"].iloc[0])
    return out


def lines(conn: sqlite3.Connection, days: list[str], spans=(63, 126, 250)) -> dict:
    """Per account and 'ALL': your money (chained daily return), the same stocks equal-weight, 'stopped trading' from
    the start of each span and the day's charges; plus Smallcap 250."""
    ensure(conn)
    D = pd.read_sql("SELECT account, d, ret, ew_ret, charges FROM pf_daily ORDER BY d", conn)
    if D.empty:
        return {}
    Q = pd.read_sql("SELECT isin, d, close, ret FROM pf_quotes", conn)
    R = Q.pivot(index="d", columns="isin", values="ret").fillna(0)
    CL = Q.pivot(index="d", columns="isin", values="close").ffill()
    P = pd.read_sql("SELECT account, d, isin, qty FROM pf_positions", conn)
    out = {}
    for acct, g in D.groupby("account"):
        g = g.set_index("d")
        pa = P if acct == "ALL" else P[P["account"] == acct]
        frozen = {}
        for n in spans:
            win = [d for d in days[-n:] if d in g.index]
            if len(win) < 2:
                continue
            pos = pa[pa["d"] == win[0]].groupby("isin")["qty"].sum()
            w = (pos * CL.loc[win[0]].reindex(pos.index)).dropna()
            if w.sum() <= 0:
                continue
            w = w / w.sum()
            grow = (1 + R.loc[win[1:], w.index]).cumprod()
            frozen[str(n)] = dict(zip(win, [1.0] + list((grow * w).sum(axis=1))))
        out[acct] = {"p": (1 + g["ret"]).cumprod().to_dict(), "e": (1 + g["ew_ret"]).cumprod().to_dict(),
                     "ch": g["charges"].to_dict(), "frozen": frozen}
    return {"accounts": out, "sc": index_closes("Nifty Smallcap 250", days),
            "built": (kv_get(conn, "pf_history") or {}).get("built_at")}


def _signature(conn: sqlite3.Connection, accounts: list[str]) -> str:
    files = sorted(TB_DIR.glob("tradebook-*.csv"))
    for a in accounts:
        files += sorted((PORTFOLIO_DIR / a / "holdings" / "trades").glob("20*.csv"))
    parts = [f"{f.name}:{f.stat().st_size}:{int(f.stat().st_mtime)}" for f in files]
    parts += [str((kite_save(conn, a) or {}).get("day")) for a in accounts]
    parts.append(str(prices.latest_day(conn, "NSE")))
    return "|".join(parts)


def refresh(conn: sqlite3.Connection, force: bool = False, log=print) -> dict:
    """Rebuild only when a tradebook, a day's trades, a Kite save or a day's prices is new; else keep what's stored."""
    accounts = [a for a in load_settings()["accounts"] if list(TB_DIR.glob(f"tradebook-{a}-*.csv"))]
    if not accounts:
        return {"skipped": "no tradebook in data/tracker/tradebook/"}
    sig = _signature(conn, accounts)
    if not force and kv_get(conn, "pf_sig") == sig:
        return {"skipped": "inputs unchanged"}
    rep = build(conn, accounts, log=log)
    kv_set(conn, "pf_sig", sig)
    conn.commit()
    return {a: {"value": r["end_value"], "negative": len(r["negative"])} for a, r in rep["accounts"].items()}
