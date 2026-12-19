"""
Tomorrow: one ordered list, after the close, of every held, watched and exited stock whose price did something worth
acting on — crossing its 40 / 50 / 100 / 200-day averages, a golden or death cross, a bounce off the 50-day line in an
uptrend, a new 52-week high, a break of a falling trendline — read together with the story (thesis.py) and the news
filed since the last close, so the next session's buys, adds and exits are on one page.

Two kinds of average, because the user reads both:
  SMA40 / SMA50 / SMA100 / SMA200   the tracker's own lines (charts.js, technicals.py)
  EMA50 / EMA200                     Screener's "DMA 50 / 200" lines — they are exponential: on 30 Nov 2026 Novus
                                     closed ₹188.85 over EMA50 ₹183.3 (Screener showed the cross) but under SMA50 ₹192.4

The signals are defined once (`lines`, `flags`) and used by both the live list and the back-test
(tomorrow_backtest.py → tracker/tomorrow_stats.json), so a signal's evidence is the evidence for exactly that rule.
What the back-test found (NSE main board, Jan 2024 – Nov 2026, vs the median small cap) decides the buckets:
  - a cross inside an uptrend (SMA50 over a rising SMA200) beat the market; the same cross under the 200-day lines
    did worse than the market, so it is an "early turn" to watch until the long line is taken back;
  - a death cross or a 200-day break came after the damage (fewer big falls afterwards than any stock); losing EMA50
    was the earlier warning, so the exit review starts from an EMA50 loss with a weak story or bad news.

    build(conn, day=None)            → {"day", "buckets": [...], "counts", ...}   (read-only)
    python -m tracker.tomorrow [--day 2026-11-27] [--sid 544735]

Decision support, not an order.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

STATS_PATH = Path(__file__).resolve().parent / "tomorrow_stats.json"
FRESH = 3                    # a signal on any of the last 3 sessions is still news tomorrow
PIVOT_W = 5                  # a pivot high is the highest high of ±5 sessions (confirmed 5 sessions later)
TL_MAX_AGE = 160             # the falling line's first pivot no older than this many sessions
MATERIAL_KINDS = ("acquisition", "order_win", "fund_raising", "results", "capacity")


# ── the lines and the signals (shared with the back-test) ────────────────────────

def falling_trendline(h: np.ndarray, w: int = PIVOT_W, max_age: int = TL_MAX_AGE) -> tuple[np.ndarray, list]:
    """The line through the last two confirmed pivot highs (a pivot: the highest high of ±w sessions, above the w before it) when the later one is lower (a lower high), extended to each
    day; NaN when the last two tops are rising or too old. Returns (line per day, [(i_a, i_b)] per day or None)."""
    nd = len(h)
    out = np.full(nd, np.nan)
    pairs: list = [None] * nd
    if nd < 2 * w + 2 or np.isnan(h).all():
        return out, pairs
    piv = [i for i in range(w, nd - w) if np.isfinite(h[i]) and h[i] == np.nanmax(h[i - w:i + w + 1])
           and h[i] > np.nanmax(h[i - w:i])]                     # a flat run of equal highs is one top
    k, pv = 0, []
    for t in range(nd):
        while k < len(piv) and piv[k] + w <= t:
            pv.append(piv[k])
            k += 1
        if len(pv) >= 2:
            a, b = pv[-2], pv[-1]
            if h[b] < h[a] and t - a <= max_age:
                out[t] = h[b] + (h[b] - h[a]) / (b - a) * (t - b)
                pairs[t] = (a, b)
    return out, pairs


def lines(C: pd.DataFrame, H: pd.DataFrame, L: pd.DataFrame, V: pd.DataFrame, trend: bool = True) -> dict:
    """Wide (day × stock) arrays of every line the signals need."""
    c = C.to_numpy(float)
    ln = {"c": c, "h": H.to_numpy(float), "l": L.to_numpy(float), "v": V.to_numpy(float)}
    ln["prev"] = C.ffill().shift(1).to_numpy(float)
    for n in (40, 50, 100, 200):
        ln[f"sma{n}"] = C.rolling(n, min_periods=n).mean().to_numpy(float)
    for n in (50, 200):
        ln[f"ema{n}"] = C.ewm(span=n, adjust=False, min_periods=n).mean().to_numpy(float)
    ln["vmed"] = V.rolling(50, min_periods=20).median().shift(1).to_numpy(float)
    ln["hi250"] = H.shift(1).rolling(250, min_periods=200).max().to_numpy(float)
    rng = ln["h"] - ln["l"]
    with np.errstate(invalid="ignore", divide="ignore"):
        ln["clv"] = np.where(rng > 0, (c - ln["l"]) / np.where(rng > 0, rng, 1), np.nan)
    if trend:
        tl = np.full_like(c, np.nan)
        for j in range(c.shape[1]):
            tl[:, j] = falling_trendline(ln["h"][:, j])[0]
        ln["tl"] = tl
    return ln


def _lag(a: np.ndarray, k: int = 1) -> np.ndarray:
    out = np.full_like(a, np.nan, dtype=float)
    out[k:] = a[:-k]
    return out


def _count(mask: np.ndarray, k: int = 20) -> np.ndarray:
    """How many of the k sessions before each day the mask held."""
    return pd.DataFrame(mask.astype(float)).rolling(k, min_periods=k).sum().shift(1).to_numpy()


def flags(ln: dict) -> dict[str, np.ndarray]:
    """Every signal as a (day × stock) boolean array. Long trend: SMA50 over a rising SMA200; a stock with fewer than
    200 sessions uses SMA50 over a rising SMA100 instead (marked in the reasons)."""
    c, prev = ln["c"], ln["prev"]
    s40, s50, s100, s200, e50, e200 = (ln[k] for k in ("sma40", "sma50", "sma100", "sma200", "ema50", "ema200"))
    with np.errstate(invalid="ignore"):
        up_up = lambda x: (c > x) & (_lag(c) <= _lag(x))          # noqa: E731
        dn_dn = lambda x: (c < x) & (_lag(c) >= _lag(x))          # noqa: E731
        below = lambda x: _count(c < x)                           # noqa: E731
        above = lambda x: _count(c > x)                           # noqa: E731
        has200 = np.isfinite(s200)
        rising200 = s200 > _lag(s200, 20)
        rising100 = s100 > _lag(s100, 20)
        uptrend = np.where(has200, (s50 > s200) & rising200, (s50 > s100) & rising100 & np.isfinite(s100))
        long_above = np.where(np.isfinite(e200), c > e200, np.where(np.isfinite(s100), c > s100, False))
        r50 = (up_up(s50) & (below(s50) >= 15)) | (up_up(e50) & (below(e50) >= 15))
        r40 = up_up(s40) & (below(s40) >= 15)
        dip = ((up_up(s50) & (below(s50) >= 2) & (below(s50) < 15)) |
               (up_up(e50) & (below(e50) >= 2) & (below(e50) < 15)))
        nh = c > ln["hi250"]
        f = {
            "uptrend_reclaim": r50 & uptrend,
            "dip_reclaim": dip & uptrend & ~r50,
            "bounce50": (ln["l"] <= s50 * 1.01) & (c > s50) & (above(s50) >= 15) & uptrend,
            "high52": nh & (_count(nh) == 0) & uptrend,
            "high52_again": nh & (_count(nh) > 0) & uptrend,
            "early_turn": (r50 | r40) & ~uptrend,
            "dip_flat": dip & ~uptrend & long_above & (c > np.where(np.isfinite(s200), s200, 0)),
            "early_turn_above200": (r50 | r40) & ~uptrend & long_above,
            "golden": ((s50 > s200) & (_lag(s50) <= _lag(s200))) | ((e50 > e200) & (_lag(e50) <= _lag(e200))),
            "tl_break": up_up(ln["tl"]) if "tl" in ln else np.zeros_like(c, bool),
            "lost_ema50": dn_dn(e50) & (above(e50) >= 15),
            "lost_200": (dn_dn(s200) & (above(s200) >= 15)) | (dn_dn(e200) & (above(e200) >= 15)),
            "death": ((s50 < s200) & (_lag(s50) >= _lag(s200))) | ((e50 < e200) & (_lag(e50) >= _lag(e200))),
            "test100": (ln["l"] <= s100 * 1.02) & (c >= s100) & (c < s50) & (above(s100) >= 15),
            "failed_rally": (c >= prev * 1.03) & (c < e50) & (c < ln["tl"]) & (e50 < _lag(e50, 10))
            if "tl" in ln else np.zeros_like(c, bool),
        }
        f["uptrend"] = uptrend
        f["has200"] = has200
    return {k: np.nan_to_num(v.astype(float), nan=0).astype(bool) for k, v in f.items()}


LABEL = {
    "uptrend_reclaim": "Back over the 50-day line in an uptrend",
    "dip_reclaim": "Short dip under the 50-day line taken back, uptrend",
    "bounce50": "Bounced off the 50-day line in an uptrend",
    "high52": "New 52-week closing high in an uptrend",
    "high52_again": "Another 52-week closing high in an uptrend",
    "early_turn": "Back over a short line, still under the long ones",
    "dip_flat": "Short dip under the 50-day line taken back, 200-day line flat",
    "golden": "Golden cross (50 over 200)",
    "tl_break": "Closed over the falling trendline",
    "lost_ema50": "Lost EMA50 (Screener's 50)",
    "lost_200": "Lost the 200-day line",
    "death": "Death cross (50 under 200)",
    "test100": "Resting on SMA100, under SMA50",
    "failed_rally": "Up-day under EMA50 and a falling trendline",
}
BUY_KEYS = ("uptrend_reclaim", "dip_reclaim", "bounce50", "high52", "high52_again")
TAG_KEYS = ("golden", "death", "lost_200", "tl_break")


def stats() -> dict:
    try:
        return json.loads(STATS_PATH.read_text())
    except (OSError, ValueError):
        return {}


def evidence(key: str, st: dict | None = None) -> str | None:
    """One line of back-test evidence for a signal: 120 sessions after it, vs the median small cap."""
    s = (st if st is not None else stats()).get("signals", {}).get(key)
    if not s or not s.get("n120"):
        return None
    return (f"back-test: {s['med120']:+.1f}% vs the median small cap over 120 sessions, beat it {s['beat120']:.0f}% of "
            f"{s['n120']:,} times; fell 25%+ in {s['crash120']:.0f}% (any stock: {st_base(st)}%)")


def st_base(st: dict | None) -> str:
    b = (st if st is not None else stats()).get("signals", {}).get("baseline") or {}
    return f"{b.get('crash120', 16):.0f}"


# ── per stock ──────────────────────────────────────────────────────────────

def _universe(conn: sqlite3.Connection) -> list:
    return conn.execute("SELECT * FROM stocks WHERE in_portfolio=1 OR in_watchlist=1 OR exited_on IS NOT NULL "
                        "ORDER BY sid").fetchall()


def _series(conn: sqlite3.Connection, s, day: str) -> pd.DataFrame | None:
    from . import prices
    df = prices.adjusted_series(conn, s)
    if df is None or df.empty:
        return None
    df = df[df.index <= pd.Timestamp(day)]
    return df if len(df) >= 45 else None


def _accounts(conn: sqlite3.Connection, sid: str) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT account, quantity, avg_price FROM holdings WHERE sid=? AND quantity > 0 "
                                          "ORDER BY account", (sid,)).fetchall()]


def _prev_close_ts(day: str) -> str:
    """15:30 IST of the trading day before `day` (weekends skipped; holidays are rare enough to ignore here)."""
    d = date.fromisoformat(day) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return f"{d.isoformat()}T15:30:00"


def _next_open_ts(day: str) -> str:
    d = date.fromisoformat(day) + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return f"{d.isoformat()}T09:15:00"


def _material(conn: sqlite3.Connection, sid: str, day: str) -> list[dict]:
    """Material filings in the 7 days up to the next open. `fresh`: filed from `day`'s open on (during the session or
    after the close), so the next session is the first full one to react; older ones already had a session."""
    ks = ",".join("?" * len(MATERIAL_KINDS))
    since = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
    rows = conn.execute(f"SELECT id, kind, title, filed_at, summary, url FROM documents WHERE sid=? AND kind IN ({ks}) "
                        "AND filed_at >= ? AND filed_at < ? AND COALESCE(status,'') NOT IN ('duplicate','irrelevant') "
                        "ORDER BY filed_at DESC LIMIT 4",
                        (sid, *MATERIAL_KINDS, since, _next_open_ts(day))).fetchall()
    out = []
    for r in rows:
        summ = r["summary"] or ""
        try:
            j = json.loads(summ)
            if isinstance(j, dict):
                summ = j.get("summary") or j.get("headline") or " ".join(str(x) for x in (j.get("lines") or [])[:3])
            elif isinstance(j, list):
                summ = " ".join(str(x.get("text", x) if isinstance(x, dict) else x) for x in j[:3])
        except (ValueError, TypeError):
            pass
        out.append({"id": r["id"], "kind": r["kind"], "title": (r["title"] or "")[:160], "filed_at": (r["filed_at"] or "")[:16],
                    "summary": (summ or "")[:420], "url": r["url"],
                    "fresh": (r["filed_at"] or "") >= f"{day}T09:15"})
    return out


def _story(conn: sqlite3.Connection, sid: str, day: str) -> dict:
    from . import thesis, zones
    st = None
    try:
        st = thesis.get(conn, sid)
    except sqlite3.Error:
        pass
    now = datetime.fromisoformat(_next_open_ts(day))
    nw = zones.news(conn, sid, now) if hasattr(zones, "news") else {"negative": [], "results_recent": False, "items": []}
    q = zones._q_yoy(conn, sid) if hasattr(zones, "_q_yoy") else None
    state = (st or {}).get("state") or "unknown"
    reasons = [] if state == "intact" else (st or {}).get("reasons", [])[:3]
    return {"state": state, "reasons": reasons, "negative": nw.get("negative") or [],
            "results_recent": bool(nw.get("results_recent")),
            "q": {k: (round(v * 100, 1) if isinstance(v, float) and k.endswith("yoy") else v) for k, v in (q or {}).items()}
            if q else None}


NAMES = {"sma40": "SMA40", "sma50": "SMA50", "ema50": "EMA50", "sma100": "SMA100", "sma200": "SMA200", "ema200": "EMA200"}


def _crossed(ln: dict, t: int) -> dict:
    """The lines the close crossed on session t: {"up": [...], "down": [...]} with each line's value."""
    out = {"up": [], "down": []}
    if t < 1:
        return out
    c0, c1 = ln["c"][t - 1, 0], ln["c"][t, 0]
    for k, name in NAMES.items():
        a, b = ln[k][t - 1, 0], ln[k][t, 0]
        if not (np.isfinite(a) and np.isfinite(b)):
            continue
        if c1 > b and c0 <= a:
            out["up"].append(f"{name} ₹{_inr(b)}")
        elif c1 < b and c0 >= a:
            out["down"].append(f"{name} ₹{_inr(b)}")
    return out


def _hit_text(h: dict) -> str:
    x = h.get("crossed") or {}
    det = []
    if h["key"] in ("uptrend_reclaim", "dip_reclaim", "early_turn", "dip_flat", "bounce50") and x.get("up"):
        det.append("over " + ", ".join(x["up"]))
    if h["key"] in ("lost_ema50", "lost_200") and x.get("down"):
        det.append("under " + ", ".join(x["down"]))
    return f"{h['label']} {_ago(h)}" + (f" ({'; '.join(det)})" if det else "")


def _r(v, d=2):
    return None if v is None or (isinstance(v, float) and not np.isfinite(v)) else round(float(v), d)


def _dist(c, x):
    return None if x is None or not np.isfinite(x) or not x else round((c / x - 1) * 100, 1)


def evaluate(conn: sqlite3.Connection, s, day: str, st: dict) -> dict | None:
    df = _series(conn, s, day)
    if df is None:
        return None
    one = lambda col: df[[col]].rename(columns={col: s["sid"]})             # noqa: E731
    ln = lines(one("close"), one("high"), one("low"), one("volume"), trend=False)
    tl, pairs = falling_trendline(ln["h"][:, 0])
    ln["tl"] = tl[:, None]
    fl = flags(ln)
    T = len(df) - 1
    if df.index[-1].date().isoformat() != day:
        return None                                                          # no trade on the day
    c = ln["c"][T, 0]
    lv = {k: _r(ln[k][T, 0]) for k in ("sma40", "sma50", "sma100", "sma200", "ema50", "ema200")}
    lv["tl"] = _r(tl[T])
    hits = []
    for k in LABEL:
        for back in range(FRESH):
            t = T - back
            if t >= 0 and fl[k][t, 0]:
                hits.append({"key": k, "label": LABEL[k], "ago": back, "d": df.index[t].date().isoformat(),
                             "crossed": _crossed(ln, t)})
                break
    held = bool(s["in_portfolio"])
    exited = bool(s["exited_on"]) and not held
    vol_x = _r(ln["v"][T, 0] / ln["vmed"][T, 0], 1) if ln["vmed"][T, 0] and np.isfinite(ln["vmed"][T, 0]) else None
    up = bool(fl["uptrend"][T, 0])
    tl_info = None
    if pairs[T]:
        a, b = pairs[T]
        tl_info = {"from": {"d": df.index[a].date().isoformat(), "high": _r(ln["h"][a, 0])},
                   "to": {"d": df.index[b].date().isoformat(), "high": _r(ln["h"][b, 0])}, "today": _r(tl[T])}
    row = {
        "sid": s["sid"], "name": s["name"], "sym": s["nse_symbol"] or s["bse_symbol"] or s["bse_code"] or s["sid"], "sme": bool(s["is_sme"]),
        "exch": s["price_exch"], "held": held, "exited_on": s["exited_on"] if exited else None,
        "watch": bool(s["in_watchlist"]) and not held and not exited, "accounts": _accounts(conn, s["sid"]) if held else [],
        "close": _r(c), "chg_pct": _r((c / ln["prev"][T, 0] - 1) * 100, 2) if ln["prev"][T, 0] else None,
        "vol_x": vol_x, "clv": _r(ln["clv"][T, 0]), "hi52": _r(np.nanmax(ln["h"][max(0, T - 249):T + 1, 0])),
        "lines": lv, "dist": {k: _dist(c, v) for k, v in lv.items()}, "uptrend": up, "has200": bool(fl["has200"][T, 0]),
        "bars": len(df), "trendline": tl_info, "signals": hits,
    }
    row["story"] = _story(conn, s["sid"], day)
    row["news"] = _material(conn, s["sid"], day)
    return place(row, st)


# ── buckets and order ────────────────────────────────────────────────────────

BUCKETS = [
    ("exit", "Exit / trim review", "Held, lost EMA50 (Screener's 50) with a weak story, bad news or under the 200-day "
     "lines — the earlier of the two warnings in the back-test."),
    ("buy", "Buy / add — uptrend", "Back over, or bounced off, the 50-day line while the long trend is up, or a new 52-week "
     "high. The story is not broken and there is no bad news in 3 days."),
    ("news", "Read before the open", "A material filing since the last close (acquisition, order, fund-raise, results, "
     "capacity). The filing summary is here; let the next close confirm or deny it."),
    ("early", "Early turn — watch", "Back over a short line but still under the long ones. This did worse than the market "
     "in the back-test until the long line was taken back, so each row says what would confirm it."),
    ("caution", "Held — watch closely", "Held and at a level that decides the next leg: lost EMA50 with the story intact, "
     "resting on SMA100, or rallying under a falling trendline."),
]
_BI = {k: i for i, (k, _, _) in enumerate(BUCKETS)}


def _med(st: dict, key: str) -> float:
    return float(((st.get("signals") or {}).get(key) or {}).get("med120") or 0.0)


def place(row: dict, st: dict) -> dict | None:
    """Bucket, action, score and the next level for one stock; None when nothing happened worth a line."""
    keys = {h["key"]: h for h in row["signals"]}
    story = row["story"]
    c, lv, d = row["close"], row["lines"], row["dist"]
    bad_story = story["state"] in ("weakening", "broken") or bool(story["negative"])
    under_long = (lv["ema200"] is not None and c < lv["ema200"]) or (lv["sma200"] is not None and c < lv["sma200"])
    still = lambda line: lv.get(line) is not None and c > lv[line]            # noqa: E731
    fresh_news = [n for n in row["news"] if n.get("fresh")]
    why, nxt = [], []
    bucket = action = lead = None

    lost = keys.get("lost_ema50")
    if row["held"] and lost and not still("ema50") and (bad_story or under_long):
        bucket, lead = "exit", "lost_ema50"
        action = "Exit" if story["state"] == "broken" or story["negative"] else "Trim"
        why.append(_hit_text(lost) + (" — story " + story["state"] if story["state"] in ("weakening", "broken") else ""))
        if story["state"] in ("weakening", "broken") and story["reasons"]:
            why.append("why: " + "; ".join(story["reasons"][:2]))
        if story["negative"]:
            why.append("bad news: " + "; ".join(story["negative"][:2]))
        if under_long:
            why.append("under the 200-day lines")
        nxt.append(f"back over EMA50 ₹{_inr(lv['ema50'])} undoes it")
    elif row["held"] and story["state"] == "broken" and not still("ema50") and under_long:
        bucket, action = "exit", "Exit"
        why.append("story broken, and the price under EMA50 and the 200-day lines")
        if story["reasons"]:
            why.append("why: " + "; ".join(story["reasons"][:2]))
        nxt.append(f"back over EMA50 ₹{_inr(lv['ema50'])} and a repaired story would change it")
    if bucket is None:
        buys = [k for k in BUY_KEYS if k in keys]
        if buys and (still("sma50") or still("ema50")) and story["state"] != "broken" and not story["negative"]:
            lead = max(buys, key=lambda k: _med(st, k))
            bucket = "buy"
            action = "Add" if row["held"] else ("Buy back" if row["exited_on"] else "Start a position")
            for k in sorted(buys, key=lambda k: -_med(st, k)):
                why.append(_hit_text(keys[k]))
            if not row["has200"]:
                why.append(f"listed {row['bars']} sessions: the long trend is read on SMA100")
            for line in ("sma50", "sma40"):
                if lv.get(line) and c < lv[line]:
                    why.append(f"still under {NAMES[line]} ₹{_inr(lv[line])} ({d[line]:+.1f}%)")
            if story["state"] == "weakening":
                why.append("story weakening: " + "; ".join(story["reasons"][:1]))
                action = "Add small" if row["held"] else "Small tranche"
            if row["chg_pct"] and row["chg_pct"] >= 8 and (row["vol_x"] or 0) >= 3:
                why.append(f"up {row['chg_pct']:.1f}% on {row['vol_x']}× volume: a blow-off day — buy on a quieter day, "
                           "not at tomorrow's open")
            stops = [v for v in (lv["sma50"], lv["ema50"]) if v and v < c]
            if stops:
                nxt.append(f"a close back under ₹{_inr(max(stops))} (the 50-day line) is the stop")
    if bucket is None and fresh_news:
        bucket, action = "news", "Read"
        n = fresh_news[0]
        why.append(f"{n['kind'].replace('_', ' ')} filed {n['filed_at'][:10]} {n['filed_at'][11:16]} — the next session "
                   "is the first to react")
        if not still("ema50"):
            nxt.append(f"a close over EMA50 ₹{_inr(lv['ema50'])} would confirm the market likes it")
        else:
            nxt.append(f"already over EMA50 ₹{_inr(lv['ema50'])}: a close back under it would say the market doesn't")
    if bucket is None:
        early = next((keys[k] for k in ("early_turn", "dip_flat") if k in keys), None)
        if early and (still("ema50") or still("sma40") or still("sma50")):
            bucket, action, lead = "early", ("Watch" if row["held"] or row["watch"] else "Watch to buy back"), early["key"]
            why.append(_hit_text(early))
            for line, name in (("sma50", "SMA50"), ("ema200", "EMA200 (Screener's 200)"), ("sma200", "SMA200")):
                if lv.get(line) and c < lv[line]:
                    nxt.append(f"confirms over {name} ₹{_inr(lv[line])} ({d[line]:+.1f}%)")
            if row["trendline"] and lv["tl"] and c < lv["tl"]:
                nxt.append(f"and over the falling trendline ₹{_inr(lv['tl'])} (lower highs since {row['trendline']['from']['d'][5:]})")
            if early["key"] == "dip_flat":
                nxt.append(f"over every line, but the 200-day line is flat: a new high over ₹{_inr(row['hi52'])} or a rising "
                           "SMA200 would make it an uptrend")
    if bucket is None and row["held"]:
        for k in ("lost_ema50", "test100", "failed_rally"):
            if k in keys:
                bucket, action, lead = "caution", "Hold", k
                why.append(_hit_text(keys[k]))
                break
        if bucket == "caution":
            if lead == "test100":
                nxt.append(f"a close under SMA100 ₹{_inr(lv['sma100'])} is the stop; add only back over SMA50 ₹{_inr(lv['sma50'])}")
            elif lead == "failed_rally" and row["trendline"]:
                tl = row["trendline"]
                nxt.append(f"lower highs ₹{_inr(tl['from']['high'])} ({tl['from']['d'][5:]}) → ₹{_inr(tl['to']['high'])} "
                           f"({tl['to']['d'][5:]}): the falling line is ₹{_inr(lv['tl'])} today; a close over it and "
                           f"EMA50 ₹{_inr(lv['ema50'])} ends the downtrend, a turn down under ₹{_inr(lv['sma200'])} (SMA200) "
                           "is the stop")
            else:
                nxt.append(f"back over EMA50 ₹{_inr(lv['ema50'])} undoes it; under the 200-day lines it becomes a trim")
    if bucket is None:
        return None
    if lead:
        ev = evidence(lead, st)
        if ev:
            why.append(ev)
    for k in TAG_KEYS:
        if k in keys and k != lead:
            why.append(_hit_text(keys[k]))
    for n in row["news"][:2]:
        if bucket != "news" or n is not fresh_news[0]:
            why.append(f"{n['kind'].replace('_', ' ')} filed {n['filed_at'][:10]}: {n['title'][:90]}")
    q = story.get("q") or {}
    if q.get("rev_yoy") is not None or q.get("pat_yoy") is not None:
        why.append(f"latest quarter ({str(q.get('period_end', ''))[:7]}): revenue {_pp(q.get('rev_yoy'))}, "
                   f"PAT {_pp(q.get('pat_yoy'))} YoY")
    h0 = keys.get(lead) if lead else None
    fresh = {0: 1.0, 1: 0.5, 2: 0.2}.get(h0["ago"], 0) if h0 else 0.0
    if bucket == "exit":
        # fresh breaks first, then the weakest story
        score = (5 if h0 else 0) + fresh + {"broken": 3, "weakening": 1}.get(story["state"], 0) + \
            2 * bool(story["negative"]) + under_long
    else:
        # the back-tested edge of the lead signal, then freshness, volume, the close, the story
        score = _med(st, lead) if lead else (2.0 if bucket == "news" else 0.0)
        score += fresh
        score += 0.5 if (row["vol_x"] or 0) >= 2 else 0
        score += 0.5 if (row["clv"] or 0) >= 0.75 else 0
        score += {"intact": 1.0, "weakening": -1.0, "broken": -3.0}.get(story["state"], 0)
    row.update(bucket=bucket, action=action, lead=lead, why=why, next=nxt, score=round(score, 2))
    return row


def _ago(h: dict) -> str:
    return "today" if h["ago"] == 0 else ("yesterday" if h["ago"] == 1 else f"on {h['d'][5:]}")


def _inr(v) -> str:
    if v is None:
        return "—"
    return f"{v:,.0f}" if v >= 100 else f"{v:,.2f}"


def _pp(v) -> str:
    return "n/a" if v is None else f"{v:+.0f}%"


# ── the list ─────────────────────────────────────────────────────────────────

_CACHE: dict = {}                    # (day, sids) → {"k": soft key, "t": built at, "v": the list}
_LOCK = threading.Lock()
_BUILDING: set = set()
KV_KEY = "tomorrow_cache"
SOFT_AGE = 600                       # a list whose filings / thesis moved on is rebuilt in the background after 10 min


def latest_day(conn: sqlite3.Connection) -> str | None:
    r = conn.execute("SELECT MAX(d) FROM prices WHERE exch='NSE'").fetchone()
    return r[0] if r else None


def _keys(conn: sqlite3.Connection, day: str, sids) -> tuple[tuple, tuple]:
    """(hard, soft): a new session's prices make the list wrong (hard); a new filing or thesis only makes it a bit
    behind (soft) — so the page shows the last list at once and a fresh one follows."""
    hard = (day, tuple(sids or ()), conn.execute("SELECT COUNT(*) FROM prices WHERE d=?", (day,)).fetchone()[0])
    soft = (conn.execute("SELECT MAX(id) FROM documents").fetchone()[0],
            conn.execute("SELECT MAX(as_of) FROM thesis_state").fetchone()[0])
    return hard, soft


def _compute(conn: sqlite3.Connection, day: str, sids: list[str] | None) -> dict:
    st = stats()
    t0 = time.time()
    stocks = [s for s in _universe(conn) if not sids or s["sid"] in sids]
    rows, seen = [], 0
    for s in stocks:
        try:
            r = evaluate(conn, s, day, st)
        except Exception as exc:                                  # one bad series must not hide the list
            r = None
            print(f"tomorrow: {s['sid']}: {exc}")
        seen += 1
        if r:
            rows.append(r)
    out = {"day": day, "for": _next_open_ts(day)[:10], "scanned": seen, "secs": round(time.time() - t0, 1),
           "stats_asof": st.get("asof"), "buckets": [], "built_at": now_iso()}
    for k, title, blurb in BUCKETS:
        rs = sorted([r for r in rows if r["bucket"] == k], key=lambda r: (-r["score"], -(r["held"]), r["sid"]))
        out["buckets"].append({"key": k, "title": title, "blurb": blurb, "rows": rs})
    rank = 1
    for b in out["buckets"]:
        for r in b["rows"]:
            r["rank"] = rank
            rank += 1
    out["counts"] = {b["key"]: len(b["rows"]) for b in out["buckets"]}
    return out


def now_iso() -> str:
    from .util import now_ist
    return now_ist().isoformat(timespec="seconds")


def _store(conn, hard, soft, out: dict, persist: bool) -> None:
    with _LOCK:
        _CACHE[hard[:2]] = {"h": hard, "k": soft, "t": time.time(), "v": out}
    if persist:
        from .db import kv_set
        try:
            kv_set(conn, KV_KEY, {"h": list(hard[:1]) + [list(hard[1]), hard[2]], "k": list(soft), "v": out})
            conn.commit()
        except sqlite3.Error:
            pass


def _refresh_bg(day: str, sids, hard, soft) -> None:
    key = hard[:2]
    with _LOCK:
        if key in _BUILDING:
            return
        _BUILDING.add(key)

    def go():
        from .db import connect
        c = connect()
        try:
            _store(c, hard, soft, _compute(c, day, list(sids) if sids else None), persist=not sids)
        except Exception as exc:                                  # noqa: BLE001
            print(f"tomorrow: background rebuild failed: {exc}")
        finally:
            c.close()
            with _LOCK:
                _BUILDING.discard(key)
    threading.Thread(target=go, name="tomorrow-rebuild", daemon=True).start()


def build(conn: sqlite3.Connection, day: str | None = None, sids: list[str] | None = None, wait: bool = False) -> dict:
    """The list for the session after `day` (default: the latest close). Served from the cache when the session's
    prices are the same; a list whose filings or thesis states moved on is rebuilt in the background (the page
    gets the fresh one on its next load). `wait` always returns a fresh list (CLI, warm-up)."""
    latest = latest_day(conn)
    day = day or latest
    if not day:
        return {"day": None, "buckets": [], "counts": {}}
    hard, soft = _keys(conn, day, sids)
    with _LOCK:
        hit = _CACHE.get(hard[:2])
    if hit is None and not sids and day == latest:
        from .db import kv_get
        kv = kv_get(conn, KV_KEY) or {}
        if kv.get("v") and kv.get("h") and kv["h"][0] == day and kv["h"][2] == hard[2]:
            hit = {"h": hard, "k": tuple(kv.get("k") or ()), "t": 0, "v": kv["v"]}
            with _LOCK:
                _CACHE[hard[:2]] = hit
    if hit and hit["h"] == hard and not wait:
        if tuple(hit["k"]) != soft and time.time() - hit["t"] > SOFT_AGE:
            _refresh_bg(day, sids, hard, soft)
        return hit["v"]
    out = _compute(conn, day, sids)
    _store(conn, hard, soft, out, persist=not sids and day == latest)
    return out


def warm(conn: sqlite3.Connection) -> dict:
    """After the evening prices (signals job): build the list once so the page opens at once."""
    out = build(conn, wait=True)
    return {"day": out.get("day"), "secs": out.get("secs"), "counts": out.get("counts")}


def _main() -> None:
    import argparse
    from .db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.tomorrow")
    ap.add_argument("--day")
    ap.add_argument("--sid", action="append")
    a = ap.parse_args()
    conn = connect()
    out = build(conn, a.day, a.sid, wait=True)
    print(f"Tomorrow after {out['day']} ({out['scanned']} stocks, {out['secs']}s)")
    for b in out["buckets"]:
        if not b["rows"]:
            continue
        print(f"\n== {b['title']} ({len(b['rows'])})")
        for r in b["rows"]:
            tag = "held" if r["held"] else (f"exited {r['exited_on']}" if r["exited_on"] else "watch")
            print(f"{r['rank']:3d}. {r['sym']:<12s} {r['action']:<16s} ₹{_inr(r['close']):>8s} {r['chg_pct'] or 0:+5.1f}%  [{tag}]")
            for w in r["why"]:
                print(f"       · {w}")
            for n in r["next"]:
                print(f"       → {n}")


if __name__ == "__main__":
    _main()
