"""
Price zones and what to do in them — every 15 minutes in market hours (live.py's readings), for every held and
watched company. Decision support, not an order.

1. **Zone.** The price within ±5% (`zones.band_pct`) of the bear, base or bull case, under the bear or over the
   bull. The levels are the estimate's own — watch.py's anchored row, set when the estimate was made — so they don't
   follow the price down. One alert a day per zone; a held stock at its bear or bull is pushed.
2. **Situation.** What the price is doing, in the terms the back-test measured (zones_backtest.py: NSE main board and
   SME, Jan 2024 – Nov 2026; the numbers in zones_stats.json): an intraday break of the 50 / 100 / 200-day average,
   a panic-low day (7%+ under the previous close on 3× the usual volume), where the price sits in today's range,
   a blow-off (+8% on 4× volume after a run), the day after one, and whether the whole market is selling off.
3. **Verdict.** The back-test's rule first:
     • before 15:10 a fall is "wait for the close", unless the company's own news explains it;
     • from 15:10 the range decides — upper half: hold; bottom 30% and 3%+ under the broken average on the stock's
       own fall: reduce, or sell into the bounce back to the average;
     • the bear zone with the story intact is where adding paid (in tranches, not on a day closing weak);
     • the bull zone and blow-offs are where booking paid — half into strength, the rest on a 5%+ fall the next day —
       unless results drove the move.
   Then gpt-4.1 (`llm.client`) weighs the rule against the company's own story — results, order book and inflow,
   commitments kept, filings and deals of the last days, the position — and writes the verdict, reasons and the
   prices to act at. Every figure it writes must be one it was given; a line with any other figure is dropped
   (tracker numbers drive real trades). The model is asked again only when the situation or the rule's verdict
   changes, at most `llm_per_tick` a pass and `llm_per_day` a day.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import re
import sqlite3
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

from .db import add_event, kv_get, kv_set
from .util import now_ist

STATS_FILE = Path(__file__).resolve().parent / "zones_stats.json"
HELD_VERDICTS = ["Add more", "Hold", "Wait for the close", "Reduce", "Exit", "Book profits", "Sell the rest", "Let it run"]
WATCH_VERDICTS = ["Buy", "Watch", "Wait for the close", "Avoid"]
STRONG = {"Add more", "Reduce", "Exit", "Book profits", "Sell the rest", "Buy"}
# share of a session's volume traded by each time (NSE cash market, U-shaped): pace = volume so far ÷ (usual × share)
VOL_CURVE = [(555, 0.0), (570, .12), (600, .22), (630, .30), (660, .37), (690, .43), (720, .48), (750, .53),
             (780, .58), (810, .63), (840, .69), (870, .77), (900, .87), (930, 1.0)]
NEG_TYPES = {"auditor_resignation", "kmp_resignation", "pledge_reg31", "pledge", "pledge_reason", "litigation",
             "story_trigger", "investor_exit", "promoters_down", "below_bear"}
NEWS_KINDS = ("filing", "sast", "pledge", "insider", "deal", "shareholding", "policy", "valuation", "movers")


# ── settings, evidence ──────────────────────────────────────────────────────

def cfg(settings: dict) -> dict:
    return settings.get("zones") or {}


_STATS: dict = {}


def stats() -> dict:
    if not _STATS and STATS_FILE.exists():
        _STATS.update(json.loads(STATS_FILE.read_text()))
    return _STATS


def evidence(keys: list[str]) -> list[str]:
    st = stats()
    return [st[k]["line"] for k in keys if isinstance(st.get(k), dict) and st[k].get("line")]


def vol_fraction(now: datetime) -> float:
    m = now.hour * 60 + now.minute
    if m >= VOL_CURVE[-1][0]:
        return 1.0
    for (m0, f0), (m1, f1) in zip(VOL_CURVE, VOL_CURVE[1:]):
        if m0 <= m <= m1:
            return f0 + (f1 - f0) * (m - m0) / (m1 - m0)
    return 0.0


def phase(now: datetime, settings: dict) -> str:
    """intraday | closing (from zones.closing_call, 15:10) | closed (after 15:30)."""
    h, m = (int(x) for x in cfg(settings).get("closing_call", "15:10").split(":"))
    if (now.hour, now.minute) >= (15, 30):
        return "closed"
    return "closing" if (now.hour, now.minute) >= (h, m) else "intraday"


# ── per-company inputs ──────────────────────────────────────────────────────

def levels(conn: sqlite3.Connection, sid: str) -> dict | None:
    """The bear / base / bull an alert uses: the row of the day the current estimate was set (watch.py)."""
    last = conn.execute("SELECT * FROM scenario_history WHERE sid=? ORDER BY d DESC LIMIT 1", (sid,)).fetchone()
    if not last:
        return None
    a = conn.execute("SELECT * FROM scenario_history WHERE sid=? AND d=?", (sid, last["anchor_d"] or last["d"])).fetchone() or last
    if not (a["bear"] and a["base"] and a["bull"]):
        return None
    trig = json.loads(last["triggers"] or "{}") or {}
    return {"bear": a["bear"], "base": a["base"], "bull": a["bull"], "anchor_d": a["d"], "fy": last["fy"],
            "eps": last["eps"], "base_pe": last["base_pe"], "rule": last["rule"],
            "trigger_kinds": trig.get("kinds") or [], "triggers": trig.get("text") or []}


def daily_features(conn: sqlite3.Connection, s, asof: str | None = None) -> dict | None:
    """From the split-adjusted daily closes up to the last session (before `asof`, for a replay): the averages as they
    stand at today's open, the usual volume (50-session median), the close 20 sessions back, whether each average had
    five closes above it, and whether the last session was a blow-off."""
    import pandas as pd

    from .prices import adjusted_series

    df = adjusted_series(conn, s)
    if asof:
        df = df[df.index < pd.Timestamp(asof)]
    if len(df) < 6:
        return None
    c = [float(x) for x in df["close"].tolist()]
    v = [float(x or 0) for x in df["volume"].tolist()]
    n = len(c)

    def sma(k: int, end: int) -> float | None:          # mean of the k closes ending at index `end` (inclusive)
        return sum(c[end - k + 1:end + 1]) / k if end - k + 1 >= 0 else None

    out = {"d": df.index[-1].date().isoformat(), "close": c[-1], "prev": c[-2],
           "vmed50": statistics.median(v[-50:]) if n >= 20 else None, "close20": c[-21] if n > 20 else None,
           "sma": {}, "fresh": {}}
    for k in (20, 50, 100, 200):
        out["sma"][k] = sma(k, n - 1)
        out["fresh"][k] = bool(out["sma"][k]) and all(sma(k, n - j) and c[n - j] > sma(k, n - j) for j in range(1, 6))
    # the last session: a blow-off? (+8% on 4× the median volume before it, 25%+ over the 50-day average or +30% in 20)
    vm = statistics.median(v[-51:-1]) if n >= 21 else None
    s50 = out["sma"][50]
    ret = c[-1] / c[-2] - 1
    out["yday_ret"] = ret
    out["yday_blowoff"] = bool(vm and ret >= 0.08 and v[-1] >= 4 * vm and
                               ((s50 and c[-1] / s50 - 1 >= 0.25) or (n > 21 and c[-1] / c[-22] - 1 >= 0.30)))
    return out


def _features_today(conn: sqlite3.Connection, stocks: list, day_key: str) -> dict:
    """daily_features for every stock, computed once per trading day (kv zones_daily)."""
    cache = kv_get(conn, "zones_daily") or {}
    if cache.get("key") == day_key and cache.get("rows"):
        return cache["rows"]
    rows = {}
    for s in stocks:
        try:
            f = daily_features(conn, s)
        except Exception as exc:                     # one bad series must not stop the pass
            print(f"zones {s['sid']}: {exc.__class__.__name__}: {exc}")
            f = None
        if f:
            rows[s["sid"]] = f
    kv_set(conn, "zones_daily", {"key": day_key, "rows": rows})
    return rows


def breadth(conn: sqlite3.Connection) -> float | None:
    """Share of held and watched stocks above their 200-day average at the last close — the market's trend."""
    r = conn.execute("SELECT AVG(CASE WHEN t.close > t.dma200 THEN 1.0 ELSE 0.0 END), COUNT(*) FROM technicals t JOIN stocks s "
                     "USING(sid) WHERE (s.in_portfolio=1 OR s.in_watchlist=1) AND t.dma200 IS NOT NULL").fetchone()
    return round(r[0], 3) if r and r[1] and r[1] >= 30 else None


def position(conn: sqlite3.Connection, sid: str) -> dict | None:
    rows = conn.execute("SELECT quantity, avg_price, invested FROM holdings WHERE sid=? AND quantity > 0", (sid,)).fetchall()
    if not rows:
        return None
    qty = sum(r["quantity"] for r in rows)
    cost = sum(r["quantity"] * (r["avg_price"] or 0) for r in rows)
    total = conn.execute("SELECT SUM(quantity * COALESCE(last_price, avg_price)) FROM holdings WHERE quantity > 0").fetchone()[0]
    return {"qty": qty, "avg": cost / qty if qty else None, "invested": cost, "portfolio": total}


def news(conn: sqlite3.Connection, sid: str, now: datetime) -> dict:
    """The company's events since the last close (from 15:30 the previous weekday) and in the last 10 days; results
    filed in the last 3 days; whether any of it is the kind of news that breaks a story."""
    prev = now - timedelta(days=1)
    while prev.weekday() >= 5:
        prev -= timedelta(days=1)
    since = prev.replace(hour=15, minute=30, second=0, microsecond=0).isoformat(timespec="seconds")
    ten = (now - timedelta(days=10)).isoformat(timespec="seconds")
    upto = now.isoformat(timespec="seconds")
    ks = ",".join("?" * len(NEWS_KINDS))
    rows = conn.execute(f"SELECT ts, kind, type, severity, title, data FROM events WHERE sid=? AND ts >= ? AND ts <= ? AND kind "
                        f"IN ({ks}) AND severity IN ('medium','high') AND backfill=0 AND type NOT LIKE 'zone_%' ORDER BY ts DESC "
                        "LIMIT 14", (sid, ten, upto, *NEWS_KINDS)).fetchall()
    items, negative = [], []
    for r in rows:
        d = json.loads(r["data"] or "{}") if r["data"] else {}
        neg = r["type"] in NEG_TYPES or (r["type"] == "credit_rating" and d.get("direction") == "downgrade") or \
            (r["type"] == "results_review" and d.get("tone") == "weak") or (r["type"].endswith("_deal_sell") and
                                                                           d.get("client_type") == "promoter")
        it = {"ts": r["ts"][:16], "type": r["type"], "title": (r["title"] or "")[:180], "today": r["ts"] >= since, "negative": neg}
        items.append(it)
        if neg and r["ts"] >= (now - timedelta(days=3)).isoformat():
            negative.append(it["title"])
    filed = conn.execute("SELECT MAX(filed_at) FROM financials_q WHERE sid=? AND months=3 AND filed_at <= ?", (sid, upto)).fetchone()[0]
    recent = bool(filed and str(filed)[:10] >= (now - timedelta(days=3)).date().isoformat()) or \
        any(i["type"] in ("results", "results_review") and i["ts"] >= (now - timedelta(days=3)).isoformat()[:16] for i in items)
    return {"items": items, "negative": negative, "results_recent": recent}


def _q_yoy(conn: sqlite3.Connection, sid: str) -> dict | None:
    """The latest quarter's revenue and PAT against the same quarter a year before (NSE results XBRL)."""
    rows = conn.execute("SELECT period_end, basis, revenue_cr, pat_cr FROM financials_q WHERE sid=? AND months=3 "
                        "ORDER BY period_end DESC, basis='consolidated' DESC", (sid,)).fetchall()
    if not rows:
        return None
    last = rows[0]
    y = date.fromisoformat(last["period_end"])
    ago = next((r for r in rows if r["basis"] == last["basis"] and r["period_end"] == y.replace(year=y.year - 1).isoformat()), None)
    if not ago:
        return {"period_end": last["period_end"]}
    g = lambda a, b: (a / b - 1) if a is not None and b and b > 0 else None   # noqa: E731
    return {"period_end": last["period_end"], "rev_yoy": g(last["revenue_cr"], ago["revenue_cr"]),
            "pat_yoy": g(last["pat_cr"], ago["pat_cr"]), "pat": last["pat_cr"], "pat_ago": ago["pat_cr"]}


def thesis(conn: sqlite3.Connection, sid: str, lv: dict | None, nw: dict) -> dict:
    """Is the story intact enough to add? Flags: the story test's triggers, the latest quarter's profit falling 10%+,
    fewer than 60% of checked commitments kept, the latest results read as behind, bad news in the last 3 days."""
    from .model import delivery_record

    flags, plus = [], []
    for t in (lv or {}).get("triggers") or []:
        flags.append(t)
    q = _q_yoy(conn, sid)
    if q and q.get("pat_yoy") is not None:
        if q["pat_yoy"] <= -0.10 and not (q["pat_ago"] or 0) <= 0:
            flags.append(f"latest quarter's PAT {q['pat_yoy']:+.0%} YoY")
        elif q["pat_yoy"] >= 0.15:
            plus.append(f"latest quarter's PAT {q['pat_yoy']:+.0%} YoY")
    rv = conn.execute("SELECT period, review FROM results_reviews WHERE sid=? AND review IS NOT NULL ORDER BY period_end DESC "
                      "LIMIT 1", (sid,)).fetchone()
    if rv:
        verdict = (json.loads(rv["review"] or "{}") or {}).get("verdict")
        if verdict in ("behind", "miss", "missed"):
            flags.append(f"{rv['period']} results behind commitments")
        elif verdict == "ahead":
            plus.append(f"{rv['period']} results ahead of commitments")
    kept, n = delivery_record(conn, sid)
    if kept is not None and n >= 3:
        (flags if kept < 0.6 else plus).append(f"{kept:.0%} of {n} checked commitments kept")
    flags += [f"news: {t}" for t in nw.get("negative") or []]
    return {"intact": not flags, "flags": flags[:5], "positives": plus[:4]}


def analyst_state(conn: sqlite3.Connection, sid: str) -> dict | None:
    """The thesis analyst's state (thesis.py: intact | weakening | broken) with its line for the prompt; None when it
    has no opinion."""
    from . import thesis as ta
    try:
        st = ta.get(conn, sid)
    except sqlite3.Error:
        return None
    if not st or st["state"] == "unknown":
        return None
    return {"state": st["state"], "line": ta.for_zone(conn, sid)}


# ── signals and the rule ────────────────────────────────────────────────────

def zone_of(price: float, lv: dict, band: float) -> dict:
    d = {k: price / lv[k] - 1 for k in ("bear", "base", "bull")}
    nearest = min(d, key=lambda k: abs(d[k]))
    if price < lv["bear"] * (1 - band):
        z = "below_bear"
    elif price > lv["bull"] * (1 + band):
        z = "above_bull"
    else:
        z = next((k for k in ("bear", "bull", "base") if abs(d[k]) <= band), None)
    return {"zone": z, "nearest": nearest, "dist": d}


def signals(q: dict, f: dict | None, lv: dict | None, sme: bool, market: dict, now: datetime, band: float,
            carry: dict | None = None) -> dict:
    """`carry`: the day's earlier reading — a panic flagged at 11:00 stays a panic day at the close."""
    ltp, prev = q["ltp"], q.get("prev_close") or (f or {}).get("close")
    hi, lo = q.get("high") or ltp, q.get("low") or ltp
    s: dict = {"ltp": ltp, "prev": prev, "high": hi, "low": lo, "open": q.get("open"), "volume": q.get("volume"), "ts": q.get("ts"),
               "readings": q.get("n"), "day": ltp / prev - 1 if prev else None, "low_chg": lo / prev - 1 if prev else None,
               # where the price sits in the day's range; unknown until the range is wider than 0.2% (one reading)
               "clv": (ltp - lo) / (hi - lo) if hi - lo > 0.002 * ltp else None}
    vm = (f or {}).get("vmed50")
    s["vol_pace"] = round(q["volume"] / (vm * max(vol_fraction(now), 0.08)), 1) if q.get("volume") and vm else None
    s["breaks"] = {}
    for k in (50, 100, 200):
        lvl = ((f or {}).get("sma") or {}).get(k) or ((f or {}).get("sma") or {}).get(str(k))
        fresh = ((f or {}).get("fresh") or {}).get(k, ((f or {}).get("fresh") or {}).get(str(k)))
        if lvl:
            s["breaks"][k] = {"level": lvl, "dist": ltp / lvl - 1, "broke": bool(fresh and lo <= lvl * 0.99), "fresh": bool(fresh)}
    s50 = s["breaks"].get(50, {}).get("level")
    c20 = (f or {}).get("close20")
    s["ext50"] = ltp / s50 - 1 if s50 else None
    s["run20"] = ltp / c20 - 1 if c20 else None
    pace = s["vol_pace"] or 0
    s["panic"] = bool(s["low_chg"] is not None and s["low_chg"] <= -0.07 and (pace >= 3 or (carry or {}).get("panic")))
    s["blowoff"] = bool(s["day"] is not None and s["day"] >= 0.08 and pace >= 4 and
                        ((s["ext50"] or 0) >= 0.25 or (s["run20"] or 0) >= 0.30))
    s["after_blowoff"] = bool((f or {}).get("yday_blowoff") and (s["day"] or 0) <= -0.05)
    s["after_bull"] = bool(lv and f and f["close"] >= lv["bull"] * (1 - band) and (s["day"] or 0) <= -0.05)
    m = market.get("sme_median_pct" if sme else "main_median_pct")
    s["market_pct"] = m
    s["market_selloff"] = m is not None and m <= -1.5
    s.update(zone_of(ltp, lv, band) if lv else {"zone": None, "nearest": None, "dist": {}})
    # the day's low reached the bear zone / its high the bull zone, even if the price has moved off it since
    s["touched_bear"] = bool(lv and lo <= lv["bear"] * (1 + band))
    s["touched_bull"] = bool(lv and hi >= lv["bull"] * (1 - band))
    return s


def _R(side: str, situation: str, verdict: str, why: str, ev: list[str], act: str = "") -> dict:
    return {"side": side, "situation": situation, "verdict": verdict, "why": why, "evidence": ev, "act": act}


SITUATION = {"after_blowoff": "the day after a blow-off, falling 5%+", "after_bull": "falling 5%+ from its bull zone",
             "blowoff_results": "a blow-off on results", "blowoff": "a blow-off (+8% on 4× volume after a run)",
             "blowoff_below_bull": "a blow-off below its bull case, story not broken",
             "bull_results": "at its bull case on results", "bull_zone": "at its bull case", "panic": "a panic-low day",
             "break200": "an intraday break of the 200-day average", "break100": "an intraday break of the 100-day average",
             "break50": "an intraday break of the 50-day average", "bear_zone": "at its bear case", "base_zone": "at its base case"}


def rule(s: dict, lv: dict | None, th: dict | None, nw: dict, held: bool, ph: str) -> dict | None:
    """The back-test's verdict for this reading (None = nothing to decide)."""
    z = s.get("zone")
    V = (lambda h, w: h if held else w)                                   # noqa: E731
    clv = s["clv"]
    known = clv is not None
    clv = clv if known else 0.4                       # unknown range: neither recovering nor at the low
    # ── the upside: book, or let it run ──
    if s["after_blowoff"]:
        return _R("up", "after_blowoff", V("Sell the rest", "Avoid"), "a 5%+ fall the day after a blow-off is where the run "
                  "usually ended", ["blowoff_next_down"], V("sell what is left today", "don't buy the first dip after a blow-off"))
    if s["after_bull"]:                    # not back-tested on its own: the bull touch's numbers are the evidence
        return _R("up", "after_bull", V("Book profits", "Avoid"), "falling 5%+ from the bull zone — booking at the bull paid",
                  ["bull_touch"], V("book part into any bounce today; trail the rest 15% under its peak",
                                    "no margin of safety here; start nearer the base case"))
    if s["blowoff"]:
        if nw["results_recent"]:
            return _R("up", "blowoff_results", V("Let it run", "Watch"), "the jump came on results — such moves carried on",
                      ["blowoff_results"], V("hold; trail it 15% under its peak", "results-led: a pullback toward the 20-day "
                                             "average is the place to start, not today's spike"))
        # below the bull case with the story not broken: momentum on a sound story is let run, the trail and the
        # next-day 5% fall (after_blowoff) guard the give-back (back-test: blowoff_below_bull)
        state = ((th or {}).get("analyst") or {}).get("state")
        if lv and z not in ("bull", "above_bull") and not s.get("touched_bull") and state != "broken" and not nw["negative"]:
            weak = "; the thesis is weakening — weigh its reasons" if state == "weakening" else ""
            return _R("up", "blowoff_below_bull", V("Let it run", "Avoid"), "a blow-off still below the bull case with the "
                      f"story not broken — momentum on a sound story is let run, not booked{weak}",
                      ["blowoff_below_bull", "blowoff_next_down"],
                      V(f"hold; trail it 15% under its peak; sell it all if tomorrow falls 5%+; book half at the bull case "
                        f"{_rs(lv['bull'])}", "don't chase a blow-off"))
        ev = ["blowoff", "blowoff_next_down"] + (["bull_touch"] if z in ("bull", "above_bull") else [])
        why = "a blow-off with no results behind it" + (" and the thesis broken" if state == "broken" else
                                                        " and bad news in the last days" if nw["negative"] else "")
        return _R("up", "blowoff", V("Book profits", "Avoid"), why,
                  ev, V("sell half into today's strength; trail the rest 15% under its peak; sell it if tomorrow falls 5%+",
                        "don't chase a blow-off"))
    if z in ("bull", "above_bull") or (s.get("touched_bull") and (s["day"] or 0) >= 0):
        if nw["results_recent"]:
            return _R("up", "bull_results", V("Let it run", "Watch"), "at the bull case right after results — let the estimate "
                      "catch up before booking", ["blowoff_results", "bull_touch"],
                      V("hold; trail it 15% under its peak", "wait for the estimate to update before starting"))
        return _R("up", "bull_zone", V("Book profits", "Avoid"), "at the bull case: the market already pays the upside",
                  ["bull_touch"], V("book part (a half) into strength; trail the rest 15% under its peak",
                                    "no margin of safety here; start nearer the base case"))
    # ── the downside: wait, hold, add or reduce ──
    broken = [k for k in (200, 100, 50) if (s["breaks"].get(k) or {}).get("broke")]
    in_bear = z in ("bear", "below_bear") or bool(s.get("touched_bear"))
    if not (s["panic"] or broken or in_bear):
        if z == "base":
            return _R("zone", "base_zone", V("Hold", "Watch"), "at the base case — the estimate's value a year out; reaching it "
                      "early is a reason to look, not a signal", ["base_touch"])
        return None
    key = "panic" if s["panic"] else (f"break{broken[0]}" if broken else "bear_zone")
    intact = bool(th and th["intact"])
    bad = bool(nw["negative"])
    lvl = (s["breaks"].get(broken[0]) or {}).get("level") if broken else None
    sell_at = f"or sell into a bounce back to ₹{lvl:,.0f} within ten sessions" if lvl else "or sell into the next bounce"
    if s["panic"]:
        close_ev = "panic_recovered" if clv > 0.75 else "panic_half" if clv >= 0.5 else "panic_mid" if clv >= 0.25 else "panic_at_low"
    else:
        close_ev = "break_top" if clv > 0.75 else "strong_close" if clv >= 0.5 else "break_low"
    ev = [close_ev] + (["bear_touch"] if in_bear else []) + (["break_mkt_selloff"] if s["market_selloff"] else [])
    if ph == "intraday":
        # the close is still to come: show both ways it can go
        ev = (["panic_recovered", "panic_at_low"] if s["panic"] else ["break_top", "break_low"]) + ev[1:]
        if in_bear and intact and not bad and clv >= 0.5:
            return _R("down", key, V("Add more", "Buy"), "in the bear zone, recovering off the low, story intact",
                      ["bear_touch", close_ev], "add a first third now; the rest on a close in the upper half of the range")
        why = "the company's own news may explain this fall — read it, then decide on the close" if bad else \
            "an intraday fall is not a decision: the day's close tells a break from a shake-out"
        return _R("down", key, "Wait for the close", why, ev + (["panic_results_down"] if bad and s["panic"] else []),
                  "look again at 15:15")
    # closing (15:10 on) or closed
    if not known:
        return _R("down", key, V("Hold", "Watch"), "the day's range isn't known from the readings — judge it on the evening "
                  "prices", ev, "check after the evening prices")
    dist = (s["breaks"].get(broken[0]) or {}).get("dist") if broken else None
    weak = clv < 0.3 and ((dist is not None and dist <= -0.03) or z == "below_bear") and not s["market_selloff"]
    if weak:
        if in_bear and intact and not bad:
            return _R("down", key, V("Hold", "Watch"), "in the bear zone but closing weak — hold, and add once it steadies",
                      ["weak_close", "bear_touch"], "add on a close in the upper half of the range")
        if bad or (th and not intact):
            return _R("down", key, V("Exit", "Avoid"), "closing weak with the story or the news against it",
                      ["weak_close_own", "panic_results_down"] if s["panic"] else ["weak_close_own"], f"sell at the close {sell_at}")
        return _R("down", key, V("Reduce", "Avoid"), "closing weak, 3%+ under the broken average, on its own fall",
                  ["weak_close", "weak_close_own"], f"reduce at the close {sell_at}")
    if in_bear and intact and not bad and clv >= 0.3:
        return _R("down", key, V("Add more", "Buy"), "at the bear case with the story intact — where adding paid",
                  ["bear_touch", close_ev], "add a third now, a third on the next higher close, a third after the next results")
    if clv >= 0.5:
        return _R("down", key, V("Hold", "Watch"), "recovering into the close — selling here gave away the bounce", ev)
    if s["panic"] and clv < 0.25:
        return _R("down", key, V("Hold", "Watch"), "closing at the low — no edge in selling at the close; don't add today",
                  ev, "reassess tomorrow; add only after a close in the upper half of the range")
    return _R("down", key, V("Hold", "Watch"), "no edge to sell at this close", ev)


# ── the AI verdict ──────────────────────────────────────────────────────────

ROLE = """You are an experienced Indian small-cap and SME investor (15+ years) advising the owner of this portfolio during
market hours. You know thin order books, stop-loss sweeps just under obvious averages, operator-driven SME moves, and
that the day's close — not the intraday low — tells a real break from a shake-out. You never panic-sell into a
recovering day; you add only where the business story is intact and the price is near its bear-case value; you book
profits at or above the bull case, or into a blow-off when the story is broken or the news is bad — but a sharp rise
below the bull case on a story that management is delivering (guidance, triggers on track, commitments kept, good
results expected) is momentum, not a top: you let it run with a trailing stop; a market-wide sell-off is not the
stock's own break."""

PROMPT = """{role}

It is {now} IST — {phase_text}. Decide what the owner should do with {name} ({sid}{board}){held_text}.

THE RULE (a back-test of {universe} Indian small, micro and SME stocks, {period})
Situation: {situation}
Rule verdict: {rule_verdict} — {rule_why}{rule_act}
Evidence:
{evidence}

TODAY
{today}

LEVELS
{levels}

THE COMPANY
{company}

NEWS AND FILINGS (newest first; "today" = since the last close)
{news}

Reply with one JSON object only:
{{"verdict": one of {allowed},
  "agrees_with_rule": true or false,
  "override": "only when you differ from the rule: the company-specific reason (news, results, orders, governance)",
  "confidence": "high" | "medium" | "low",
  "headline": "at most 14 words: the verdict and its main reason",
  "reasons": ["2-4 short lines, each resting on a figure given above"],
  "risks": ["0-2 short lines: what would prove this wrong"],
  "plan": "one or two sentences: what to do, at which of the prices given above",
  "recheck": "when to look again, e.g. at 15:15, tomorrow's close, the next results"}}

Rules:
- Follow the rule's verdict unless the company's own news or numbers above contradict it; then set agrees_with_rule to
  false and give the reason in "override". Price action alone is never a reason to override.
- Before 15:10 never advise selling a falling stock on price alone ("Wait for the close"); a fall explained by the
  company's own bad news (results miss, order loss, governance, pledge, auditor) may be "Reduce" or "Exit" with that
  reason. Booking profits at the bull case or after a blow-off is the rule's own and may happen any time.
- On the upside, judge the story going forward, not only the move: the thesis analyst's state, the story triggers and
  their status, guidance, commitments kept, the order book and the latest results above. Below the bull case, with
  the story intact and the outlook given above supporting it, prefer "Let it run" (trail it) over "Book profits"; at
  or above the bull case, or with the thesis broken, a trigger at risk or missed, or bad news, prefer booking. A
  weakening thesis is a reason to weigh, not by itself a reason to sell. The size of the rise is not a reason either
  way.
- Use only figures given above — no other prices, levels, percentages, counts or dates. Do not compute new ones.
- Advise ("consider"), don't order: this is decision support; the owner places every trade."""


def _pct(v, d: int = 1) -> str:
    return "n/a" if v is None else f"{v * 100:+.{d}f}%"


def _rs(v) -> str:
    return "n/a" if v is None else f"₹{v:,.2f}" if v < 100 else f"₹{v:,.1f}"


def company_block(conn: sqlite3.Connection, s, lv: dict | None, th: dict | None, pos: dict | None, ltp: float) -> str:
    """The company's own story in a few lines: position, last quarters, order book, guidance, commitments, view."""
    from . import metrics, model

    L = []
    if pos:
        pnl = ltp / pos["avg"] - 1 if pos.get("avg") else None
        w = pos["qty"] * ltp / pos["portfolio"] if pos.get("portfolio") else None
        L.append(f"Position: {pos['qty']:,.0f} shares at an average cost of {_rs(pos['avg'])} ({_pct(pnl)} at {_rs(ltp)}); "
                 f"{_pct(w).lstrip('+')} of the portfolio" if w is not None else f"Position: {pos['qty']:,.0f} shares at {_rs(pos['avg'])}")
    try:
        h = model.history(conn, s)
        qs = [p for p in h["periods"] if not p.get("est") and p.get("sales") is not None][-4:]
        if qs:
            L.append("Quarters (revenue ₹ Cr, EBITDA margin, PAT ₹ Cr, YoY): " + "; ".join(
                f"{p['label']} {p['sales']:,.0f}" + (f" ({_pct(p['sales_yoy'] / 100, 0)})" if p.get("sales_yoy") is not None else "")
                + (f", {p['opm']:.1f}%" if p.get("opm") is not None else "")
                + (f", PAT {p['pat']:,.1f}" if p.get("pat") is not None else "")
                + (f" ({_pct(p['pat_yoy'] / 100, 0)})" if p.get("pat_yoy") is not None else "") for p in qs))
    except Exception:
        pass
    q = _q_yoy(conn, s["sid"])
    if q and q.get("pat_yoy") is not None:
        L.append(f"Latest quarter (to {q['period_end']}, NSE XBRL): revenue {_pct(q.get('rev_yoy'), 0)} YoY, PAT {_pct(q['pat_yoy'], 0)} YoY")
    rv = conn.execute("SELECT period, review FROM results_reviews WHERE sid=? AND review IS NOT NULL ORDER BY period_end DESC LIMIT 1",
                      (s["sid"],)).fetchone()
    if rv:
        r = json.loads(rv["review"] or "{}") or {}
        if r.get("summary"):
            L.append(f"{rv['period']} results read: " + " · ".join(str(x) for x in (r.get("summary") or [])[:3])
                     + (f" (verdict vs commitments: {r['verdict']})" if r.get("verdict") else ""))
    try:
        pts = (metrics.ob_points(conn, [s["sid"]]) or {}).get(s["sid"]) or []
        if pts:
            last = pts[-1]
            g = metrics.growth(pts, 12)
            rev = metrics.revenue(conn, s)
            ratio = last["value_cr"] / rev["value"] if rev and rev.get("value") else None
            L.append(f"Order book ₹{last['value_cr']:,.0f} Cr as of {str(last['as_of'])[:10]}"
                     + (f" ({_pct(g['pct'] / 100, 0)} in a year)" if g and g.get("pct") is not None else "")
                     + (f", {ratio:.1f}× TTM revenue" if ratio else ""))
    except Exception:
        pass
    o = conn.execute("SELECT COUNT(*) n, SUM(value_cr) v, MAX(value_cr) mx FROM orders WHERE sid=? AND dated=1 AND announced_on >= ?",
                     (s["sid"], (date.today() - timedelta(days=90)).isoformat())).fetchone()
    if o and o["n"]:
        L.append(f"Orders won in the last 90 days: {o['n']}, ₹{(o['v'] or 0):,.0f} Cr in all (largest ₹{(o['mx'] or 0):,.0f} Cr)")
    gd = conn.execute("SELECT metric, period, low, high, unit FROM guidance WHERE sid=? AND (scope IS NULL OR scope='total') "
                      "ORDER BY stated_on DESC LIMIT 3", (s["sid"],)).fetchall()
    if gd:
        L.append("Guidance: " + "; ".join(f"{g['period']} {g['metric']} {g['low']:g}" + (f"–{g['high']:g}" if g["high"] not in (None, g["low"]) else "")
                                           + (f" {g['unit']}" if g["unit"] else "") for g in gd if g["low"] is not None))
    cc = conn.execute("SELECT status, commitment FROM commitment_checks WHERE sid=? ORDER BY id DESC LIMIT 3", (s["sid"],)).fetchall()
    if cc:
        L.append("Recent commitment checks: " + "; ".join(f"{c['status']}: {(c['commitment'] or '')[:90]}" for c in cc))
    if th:
        if th["positives"]:
            L.append("For the story: " + "; ".join(th["positives"]))
        if th["flags"]:
            L.append("Against the story: " + "; ".join(th["flags"]))
    v = conn.execute("SELECT view FROM company_view WHERE sid=?", (s["sid"],)).fetchone()
    if v:
        vw = json.loads(v["view"] or "{}") or {}
        if vw.get("one_line") or vw.get("story"):
            L.append(f"Company view: {vw.get('one_line') or vw.get('story')}")
        trig = [t for t in vw.get("triggers") or [] if isinstance(t, dict) and t.get("trigger")]
        if trig:
            L.append("Story triggers (management's own, with status): " + "; ".join(
                f"{t['trigger'][:90]}" + (f" by {t['expected_by']}" if t.get("expected_by") else "")
                + f" — {(t.get('status') or 'unclear').replace('_', ' ')}" for t in trig[:5]))
        if vw.get("delivery"):
            L.append(f"Delivery record: {str(vw['delivery'])[:200]}")
    an = (th or {}).get("analyst")
    if an and an.get("line"):
        L.append(an["line"])
    return "\n".join(f"- {x}" for x in L) or "- (no company data on record)"


def _numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"(?<![A-Za-z])\d[\d,]*\.?\d*", text or "")]


def check_figures(ai: dict, prompt: str) -> dict:
    """Drop any reason or risk line carrying a figure that isn't in the prompt; blank a plan that does."""
    given = _numbers(prompt)

    def ok(x: float) -> bool:
        if x <= 10 and float(x).is_integer():
            return True                                        # counts and fractions ("a third", "2 tranches")
        return any(abs(x - g) <= max(0.006 * abs(g), 0.05) for g in given)

    def clean(line: str) -> bool:
        return all(ok(x) for x in _numbers(line))

    dropped = 0
    for k in ("reasons", "risks"):
        keep = [x for x in ai.get(k) or [] if isinstance(x, str) and clean(x)]
        dropped += len(ai.get(k) or []) - len(keep)
        ai[k] = keep
    for k in ("plan", "headline"):
        if ai.get(k) and not clean(ai[k]):
            ai[k] = ""
            dropped += 1
    ai["dropped"] = dropped
    return ai


def ask_ai(conn: sqlite3.Connection, settings: dict, s, row: dict, now: datetime) -> dict:
    from .extract import llm_json

    sig, lv, rl, th, nw = row["signals"], row["levels"], row["rule"], row.get("thesis"), row["news"]
    held = bool(s["in_portfolio"])
    st = stats()
    ph = row["phase"]
    rng = (f"it sits at {sig['clv']:.0%} of the day's range (0% = at the low, 100% = at the high)" if sig.get("clv") is not None
           else "the day's range is not known yet (too few readings)")
    today = [f"Price {_rs(sig['ltp'])} ({_pct(sig['day'])} vs the previous close {_rs(sig['prev'])}); day's low {_rs(sig['low'])} "
             f"({_pct(sig['low_chg'])}), high {_rs(sig['high'])}; {rng}",
             f"Volume so far: {sig['vol_pace']:.1f}× a usual day's pace" if sig.get("vol_pace") else "Volume: not available",
             f"The market today: median {'SME' if s['is_sme'] else 'small-cap'} stock {sig['market_pct']:+.1f}%"
             if sig.get("market_pct") is not None else "The market today: n/a"]
    mk = row.get("market") or {}
    idx = [f"{lab} {mk[k]:+.1f}%" for k, lab in (("smallcap250", "Smallcap 250"), ("microcap250", "Microcap 250"),
                                                  ("sme_emerge", "SME Emerge"), ("nifty50", "Nifty 50")) if mk.get(k) is not None]
    if idx:
        today.append("Indices: " + ", ".join(idx))
    if row.get("breadth") is not None:
        today.append(f"{row['breadth']:.0%} of the tracked stocks closed above their 200-day average last session")
    lvl = []
    if lv:
        lvl.append(f"Bear {_rs(lv['bear'])} ({_pct(sig['dist'].get('bear'))} away) · base {_rs(lv['base'])} ({_pct(sig['dist'].get('base'))}) · "
                   f"bull {_rs(lv['bull'])} ({_pct(sig['dist'].get('bull'))}) — on {lv['fy']} EPS ₹{lv['eps']:,.2f}, set {lv['anchor_d']}")
    for k, b in sorted(sig["breaks"].items(), key=lambda kv: -int(kv[0])):
        lvl.append(f"{k}-day average {_rs(b['level'])} ({_pct(b['dist'])} away)" + (" — broken intraday today" if b["broke"] else ""))
    nws = [f"{'TODAY ' if i['today'] else ''}{i['ts']} {i['type']}: {i['title']}" for i in nw["items"][:10]]
    allowed = HELD_VERDICTS if held else WATCH_VERDICTS
    prompt = PROMPT.format(
        role=ROLE, now=now.strftime("%d %b %Y %H:%M"),
        phase_text={"intraday": "during the session; the close is at 15:30",
                    "closing": "the last minutes of the session (the closing call)",
                    "closed": "after the close"}[ph],
        name=s["name"] or s["sid"], sid=s["sid"], board=", SME" if s["is_sme"] else "",
        held_text=" — the owner holds it" if held else " — on the watchlist, not held",
        universe=f"{st.get('universe', 2483):,}", period=" – ".join(st.get("period") or ["2024", "2026"]),
        situation=SITUATION.get(rl["situation"], rl["situation"]), rule_verdict=rl["verdict"], rule_why=rl["why"],
        rule_act=f" (act: {rl['act']})" if rl.get("act") else "",
        evidence="\n".join(f"- {x}" for x in evidence(rl["evidence"])) or "- (none)",
        today="\n".join(f"- {x}" for x in today), levels="\n".join(f"- {x}" for x in lvl) or "- (no estimate on record)",
        company=company_block(conn, s, lv, th, position(conn, s["sid"]) if held else None, sig["ltp"]),
        news="\n".join(f"- {x}" for x in nws) or "- (nothing in the last 10 days)", allowed=json.dumps(allowed))
    sha = hashlib.sha256(prompt.encode()).hexdigest()[:20]
    ai = llm_json(conn, settings, prompt, purpose="zones", sid=s["sid"], cache_name=f"zones_{s['sid']}_{sha}", max_tokens=900,
                  system="You are a disciplined Indian small-cap investor. Output strict JSON only.")
    if ai.get("verdict") not in allowed:
        ai["verdict_raw"], ai["verdict"] = ai.get("verdict"), rl["verdict"] if rl["verdict"] in allowed else allowed[1]
    ai = check_figures(ai, prompt)
    ai["model"] = settings["llm"].get("client")
    ai["ts"] = now.isoformat(timespec="seconds")
    return ai


# ── the pass ────────────────────────────────────────────────────────────────

def _signature(row: dict) -> str:
    r = row.get("rule") or {}
    return f"{r.get('situation')}|{r.get('verdict')}|{row['phase'] != 'intraday'}"


PUSH_SITUATIONS = {"panic", "break200", "bear_zone", "blowoff", "blowoff_results", "blowoff_below_bull", "bull_zone", "bull_results",
                   "after_blowoff", "after_bull"}


def _severity(held: bool, rl: dict, verdict: str) -> str:
    """Held: a strong verdict, or any verdict on a panic day, a 200-day break, the bear / bull zone or a blow-off, is
    pushed — the moment a hurried sale happens is when the "wait" matters. A 50 / 100-day break's wait is inbox only."""
    if held and (verdict in STRONG or rl["situation"] in PUSH_SITUATIONS):
        return "high"
    if verdict in STRONG or rl["side"] in ("up", "down"):
        return "medium"
    return "low"


def need_ai(row: dict) -> bool:
    """Ask the model when there is something to weigh: a strong rule verdict, a move to let run, news since the last
    close, or the closing call. An intraday "wait for the close" on price alone is the rule's to give."""
    rl = row["rule"] or {}
    if rl.get("side") not in ("up", "down"):
        return False
    return rl["verdict"] in STRONG or rl["verdict"] == "Let it run" or row["phase"] != "intraday" or \
        any(i["today"] for i in row["news"]["items"])


def evaluate(conn: sqlite3.Connection, s, q: dict, f: dict | None, market: dict, br: float | None, now: datetime,
             ph: str, band: float, carry: dict | None = None) -> dict:
    """One stock, one reading: its levels, signals, news, the story check and the rule's verdict."""
    lv = levels(conn, s["sid"])
    sig = signals(q, f, lv, bool(s["is_sme"]), market, now, band, carry)
    nw = news(conn, s["sid"], now)
    held = bool(s["in_portfolio"])
    rl = rule(sig, lv, None, nw, held, ph)
    th = None
    if rl and rl["side"] in ("down", "up"):
        th = thesis(conn, s["sid"], lv, nw)
        th["analyst"] = analyst_state(conn, s["sid"])
        rl = rule(sig, lv, th, nw, held, ph)
    return {"signals": sig, "levels": lv, "rule": rl, "thesis": th, "news": nw, "phase": ph, "market": market, "breadth": br}


def replay(conn: sqlite3.Connection, settings: dict, sid: str, day: str, ai: bool = False, held: bool | None = None) -> list[dict]:
    """What the zones would have said on a past day, from its daily bar: once at the day's low (11:30, 55% of the
    volume done, the high so far = the open) and once at the closing call (15:20, the close, 97% of the volume). The
    bear / base / bull are today's anchored levels and the story check uses today's records — a replay, not a
    point-in-time back-test (zones_backtest.py is that)."""
    import pandas as pd

    from .prices import adjusted_series

    s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
    if not s:
        raise ValueError(f"unknown stock {sid}")
    s = dict(s)
    if held is not None:
        s["in_portfolio"] = 1 if held else 0          # as it was that day (Merritonix was held on 25 Nov)
    df = adjusted_series(conn, s)
    t = pd.Timestamp(day)
    if t not in df.index:
        raise ValueError(f"no price for {sid} on {day}")
    bar = df.loc[t]
    prev = float(df[df.index < t]["close"].iloc[-1])
    f = daily_features(conn, s, asof=day)
    band = float(cfg(settings).get("band_pct", 5)) / 100
    exch = s["price_exch"]
    series = ("SM", "ST", "SZ") if s["is_sme"] else ("EQ", "BE", "A", "B", "X", "T", "M", "XT", "Z")
    moves = [r[0] / r[1] - 1 for r in conn.execute(
        f"SELECT close, prev_close FROM prices WHERE d=? AND exch=? AND prev_close > 0 AND series IN ({','.join('?' * len(series))})",
        (day, exch, *series))]
    market = {("sme_median_pct" if s["is_sme"] else "main_median_pct"): round(statistics.median(moves) * 100, 2)} if len(moves) > 20 else {}
    base = datetime.fromisoformat(f"{day}T00:00:00+05:30")
    o, h, lo, c, v = (float(bar[k]) for k in ("open", "high", "low", "close", "volume"))
    snaps = [("11:30", {"ltp": lo, "open": o, "high": max(o, lo), "low": lo, "prev_close": prev, "volume": v * 0.55, "n": 9}),
             ("15:20", {"ltp": c, "open": o, "high": h, "low": lo, "prev_close": prev, "volume": v * 0.97, "n": 25})]
    out, carry = [], None
    for hm, q in snaps:
        now = base.replace(hour=int(hm[:2]), minute=int(hm[3:]))
        ph = phase(now, settings)
        row = evaluate(conn, s, q, f, market, None, now, ph, band, carry)
        carry = row["signals"]
        rl = row["rule"]
        r = {"time": hm, "phase": ph, "price": q["ltp"], "day_pct": q["ltp"] / prev - 1, "clv": row["signals"]["clv"],
             "vol_pace": row["signals"]["vol_pace"], "zone": row["signals"]["zone"],
             "flags": [k for k in ("panic", "blowoff", "after_blowoff", "after_bull", "market_selloff", "touched_bear", "touched_bull")
                       if row["signals"].get(k)]
             + [f"break{k}" for k, b in row["signals"]["breaks"].items() if b["broke"]],
             "rule": rl, "evidence": evidence((rl or {}).get("evidence") or []),
             "story": row["thesis"]}
        if ai and rl and rl["side"] in ("up", "down"):
            try:
                r["ai"] = ask_ai(conn, settings, s, row, now)
            except Exception as exc:
                r["ai"] = {"error": f"{exc.__class__.__name__}: {exc}"}
        out.append(r)
    return out


def run(conn: sqlite3.Connection, settings: dict, now: datetime | None = None, ai: bool | None = None,
        only: list[str] | None = None) -> dict:
    """Evaluate every held and watched stock with a reading today: zone, signals, rule, AI verdict, events."""
    from .live import day_quotes

    c = cfg(settings)
    now = now or now_ist()
    day = now.date().isoformat()
    band = float(c.get("band_pct", 5)) / 100
    ph = phase(now, settings)
    quotes = day_quotes(conn, day)
    stocks = conn.execute("SELECT * FROM stocks WHERE in_portfolio=1 OR in_watchlist=1").fetchall()
    if only:
        stocks = [s for s in stocks if s["sid"] in only]
    last_session = conn.execute("SELECT MAX(d) FROM trading_days WHERE rows > 0").fetchone()[0] or day
    feats = _features_today(conn, stocks, f"{last_session}")
    market = kv_get(conn, "live_market") or {}
    br = breadth(conn)
    ts = now.isoformat(timespec="seconds")
    use_ai = bool((c.get("llm", True) if ai is None else ai) and settings["llm"].get("enabled", True))
    out = {"stocks": 0, "zones": 0, "situations": 0, "events": 0, "ai": 0, "phase": ph}
    want_vol, todo, ready = [], [], []
    for s in stocks:
        q = quotes.get(s["sid"])
        if not q or not q.get("ltp"):
            continue
        out["stocks"] += 1
        prev = conn.execute("SELECT * FROM zone_signals WHERE sid=? AND d=?", (s["sid"], day)).fetchone()
        carry = (json.loads(prev["data"] or "{}").get("signals") or {}) if prev else None
        before = conn.execute("SELECT zone, situation, verdict, rule, ai FROM zone_signals WHERE sid=? AND d<? ORDER BY d DESC "
                              "LIMIT 1", (s["sid"], day)).fetchone()
        row = evaluate(conn, s, q, feats.get(s["sid"]), market, br, now, ph, band, carry)
        sig, lv, rl, held = row["signals"], row["levels"], row["rule"], bool(s["in_portfolio"])
        if sig["zone"] or (lv and min(abs(x) for x in sig["dist"].values()) <= band * 2) or \
                any(abs(b["dist"]) <= 0.02 for b in sig["breaks"].values()) or (sig["day"] or 0) <= -0.03:
            want_vol.append(s["sid"])
        key = _signature(row) if rl else None
        same = bool(prev and key and prev["sig"] == key)
        ai_prev = json.loads(prev["ai"]) if same and prev["ai"] else None
        conn.execute("INSERT OR REPLACE INTO zone_signals(sid, d, ts, price, zone, situation, verdict, data, rule, ai, ai_ts, sig) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (s["sid"], day, ts, sig["ltp"], sig["zone"], (rl or {}).get("situation"),
                      (ai_prev or {}).get("verdict") or (rl or {}).get("verdict"),
                      json.dumps({k: v for k, v in row.items() if k not in ("rule", "market")}, default=str),
                      json.dumps(rl) if rl else None, prev["ai"] if same else None, prev["ai_ts"] if same else None,
                      prev["sig"] if prev else None))
        row["before"] = {k: before[k] for k in ("zone", "situation", "verdict")} if before else None
        if sig["zone"]:
            out["zones"] += 1
            # alerted on entry: not when it sat in the same zone at the last session's close; the first day sets the
            # baseline for the watchlist (held stocks alert). A zone with a verdict to make is said by the verdict's
            # event, so this one is for the rest (the base case reached early, a watched stock's bear zone)
            entered = (before and before["zone"] != sig["zone"]) or (not before and held)
            if entered and not (rl and rl["side"] in ("up", "down") and (held or rl["side"] == "down")):
                out["events"] += _zone_event(conn, s, sig, lv, day, ts, held)
        if not rl or rl["side"] not in ("up", "down"):
            continue
        out["situations"] += 1
        if same:
            continue                                       # nothing new: its verdict and event are already out
        # the same situation and rule verdict as at the last session, nothing new since: yesterday's AI verdict stands
        # (a stock that sits above its bull case for weeks isn't asked about every day)
        b_rule = json.loads(before["rule"]) if before and before["rule"] else {}
        if before and before["ai"] and b_rule.get("situation") == rl["situation"] and b_rule.get("verdict") == rl["verdict"] \
                and not any(i["today"] for i in row["news"]["items"]):
            ready.append((s, row, key, {**json.loads(before["ai"]), "carried": True}))
            continue
        if use_ai and need_ai(row):
            todo.append((s, row, key))
        else:
            ready.append((s, row, key, None))
    kv_set(conn, "live_bse_volume_for", want_vol)
    conn.commit()
    # the AI verdicts: held first, strongest rule verdicts first, the downside first; a few a pass, a cap a day
    spent = kv_get(conn, f"zones_ai:{day}") or 0
    cap = max(0, min(int(c.get("llm_per_tick", 6)), int(c.get("llm_per_day", 80)) - spent))
    todo.sort(key=lambda x: (not x[0]["in_portfolio"], x[1]["rule"]["verdict"] not in STRONG, x[1]["rule"]["side"] != "down"))
    asked, waiting = todo[:cap], todo[cap:]
    if asked:
        from .db import connect

        def one(item):
            s, row, _ = item
            c2 = connect()
            try:
                return ask_ai(c2, settings, s, row, now)
            except Exception as exc:
                return {"error": f"{exc.__class__.__name__}: {exc}"[:200]}
            finally:
                c2.close()
        with cf.ThreadPoolExecutor(max_workers=min(4, len(asked))) as ex:
            answers = list(ex.map(one, asked))
        kv_set(conn, f"zones_ai:{day}", spent + len(asked))
        for (s, row, key), a in zip(asked, answers):
            if "error" in a:
                out.setdefault("ai_errors", []).append(f"{s['sid']}: {a['error']}")
                ready.append((s, row, key, None))           # the rule's verdict goes out; not asked again this situation
            else:
                out["ai"] += 1
                ready.append((s, row, key, a))
    if not cap:                                             # the day's cap is spent: the rule speaks alone
        ready += [(s, row, key, None) for s, row, key in waiting]
        waiting = []
    for s, row, key, a in ready:
        conn.execute("UPDATE zone_signals SET sig=?, ai=?, ai_ts=?, verdict=? WHERE sid=? AND d=?",
                     (key, json.dumps(a) if a else None, ts if a else None, (a or {}).get("verdict") or row["rule"]["verdict"],
                      s["sid"], day))
        out["events"] += _verdict_event(conn, s, row, a, day, ts)
        from . import ledger
        ledger.record_zone(conn, s, row, a, day, ts)            # the call is written down once, scored later
    out["ai_waiting"] = len(waiting)
    kv_set(conn, "zones_ai_waiting", len(waiting))
    kv_set(conn, "zones_at", ts)
    return out


def _zone_event(conn, s, sig: dict, lv: dict, day: str, ts: str, held: bool) -> int:
    z = sig["zone"]
    name = s["name"] or s["sid"]
    label = {"bear": "its bear-case zone", "base": "its base-case zone", "bull": "its bull-case zone",
             "below_bear": "below its bear case", "above_bull": "above its bull case"}[z]
    lvl = lv["bear"] if z in ("bear", "below_bear") else lv["bull"] if z in ("bull", "above_bull") else lv["base"]
    k = "bear" if z in ("bear", "below_bear") else "bull" if z in ("bull", "above_bull") else "base"
    sev = ("high" if z != "base" else "medium") if held else ("medium" if k == "bear" else "low")
    title = f"{name} {_rs(sig['ltp'])} ({_pct(sig['day'])}) — {label}: {k} {_rs(lvl)} ({_pct(sig['dist'][k])})"
    detail = (f"Levels set {lv['anchor_d']} on {lv['fy']} EPS ₹{lv['eps']:,.2f}: bear {_rs(lv['bear'])} · base {_rs(lv['base'])} · "
              f"bull {_rs(lv['bull'])}. Day's range {_rs(sig['low'])}–{_rs(sig['high'])}; the verdict is on the Zones page.")
    return 1 if add_event(conn, sid=s["sid"], ts=ts, kind="price", type=f"zone_{z}", severity=sev, title=title, detail=detail,
                          source="tracker · zones", dedupe=f"zone:{s['sid']}:{z}:{day}",
                          data={"zone": z, "price": sig["ltp"], "level": lvl, "day_pct": sig["day"],
                                "side": "neg" if k == "bear" else "pos" if k == "bull" else "neu"}) else 0


def _verdict_event(conn, s, row: dict, ai: dict | None, day: str, ts: str) -> int:
    """One event per new verdict a day — not one the stock already had at the last session's close, and not the
    watchlist's "don't chase" at the bull case (on the page, never alerted)."""
    rl, sig = row["rule"], row["signals"]
    if rl["situation"] == "base_zone":
        return 0
    held = bool(s["in_portfolio"])
    verdict = (ai or {}).get("verdict") or rl["verdict"]
    before = row.get("before")
    if before and before.get("situation") == rl["situation"] and before.get("verdict") == verdict:
        return 0
    if not held and (rl["side"] == "up" or not before):
        return 0
    name = s["name"] or s["sid"]
    head = (ai or {}).get("headline") or rl["why"]
    title = f"{name}: {verdict} — {head}"[:200]
    rng = f"at {sig['clv']:.0%} of the day's range" if sig.get("clv") is not None else "the day's range not known yet"
    lines = [f"{SITUATION.get(rl['situation'], rl['situation']).capitalize()} · {_rs(sig['ltp'])} ({_pct(sig['day'])}), {rng}"
             + (f", volume {sig['vol_pace']:.1f}× usual pace" if sig.get("vol_pace") else "")]
    if ai:
        lines += [f"• {x}" for x in ai.get("reasons") or []]
        if ai.get("plan") or rl.get("act"):
            lines.append(f"Plan: {ai.get('plan') or rl['act']}")
        if not ai.get("agrees_with_rule", True) and ai.get("override"):
            lines.append(f"Differs from the rule ({rl['verdict']}): {ai['override']}")
    else:
        lines.append(f"Rule: {rl['why']}" + (f" — {rl['act']}" if rl.get("act") else ""))
    ev = evidence(rl["evidence"][:1])
    if ev:
        lines.append(f"Back-test: {ev[0]}")
    side = "pos" if verdict in ("Add more", "Buy", "Let it run") else "neg" if verdict in ("Reduce", "Exit", "Sell the rest", "Avoid") else "neu"
    return 1 if add_event(conn, sid=s["sid"], ts=ts, kind="price", type="zone_verdict", severity=_severity(held, rl, verdict),
                          title=title, detail="\n".join(lines), source="tracker · zones" + (" · gpt-4.1" if ai else ""),
                          dedupe=f"verdict:{s['sid']}:{day}:{verdict}",
                          data={"verdict": verdict, "rule": rl["verdict"], "situation": rl["situation"], "price": sig["ltp"],
                                "side": side, "ai": bool(ai)}) else 0
