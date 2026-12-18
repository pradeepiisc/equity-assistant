"""
The evening swing plan — the live side of the back-tested rule in swing/engine.py (chosen in swing/research.py):

  candidate : RSI(2) < 10 and close above its 200 DMA (main-board EQ, ₹3 cr+/day), stocks in data/swing/universe100.json
  buy       : the next session, a GTT with trigger = limit = close − 1×ATR(14), one slot's quantity (book ÷ slots)
  sell      : from the session after the buy, a limit sell at min(entry +4%, average of the last 4 closes), never
              below entry +0.5%; still unsold on day 5 → sell at market before the close

Each run fetches the day's NSE bhavcopy and corporate-action list once they are out, replays the book from its start
date with the same engine as the back-test (your recorded fills replace the rule's paper fills), and writes the next
session's orders to portfolio/swing/plan.md with a macOS notification. Safe to run any number of times: a run with
nothing new does nothing.

    .venv/bin/python -m swing.live evening [--force]          # what the LaunchAgent runs (scripts/swing_schedule.sh)
    .venv/bin/python -m swing.live status
    .venv/bin/python -m swing.live bought SYM QTY PRICE [--date YYYY-MM-DD]
    .venv/bin/python -m swing.live sold SYM PRICE [--date YYYY-MM-DD]
    .venv/bin/python -m swing.live drop SYM [--date YYYY-MM-DD]      # a buy the plan assumed filled that didn't
    .venv/bin/python -m swing.live holding SYM [--date YYYY-MM-DD]   # a sale the plan assumed that didn't happen
    .venv/bin/python -m swing.live undo                              # forget the last correction
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from swing import chart_target as CT, data, engine as E  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
LIVE = ROOT / "data" / "swing" / "live"
BOOK = LIVE / "book.json"
PLANS = LIVE / "plans"
LAST_RUN = LIVE / "last_run.json"
PAPER = LIVE / "paper.json"        # the rule followed exactly (paper_book) — read by tracker/review.py, not in plan.md
MD = ROOT / "portfolio" / "swing" / "plan.md"
HISTORY = ROOT / "portfolio" / "swing" / "history"
UNIVERSE = ROOT / "data" / "swing" / "universe100.json"
TOP = 10                           # candidates shown (and recorded for evaluation), best RSI-2 first
SETUP, EXIT = "dip_up200_rsi10_lim1.0", "5d tp4% trig>=0.5%"
PUBLISHED_AFTER = (18, 0)          # NSE's bhavcopy is out by ~18:00–19:00 IST
CMD = ".venv/bin/python -m swing.live"


def now() -> datetime:
    return datetime.now(IST)


# ── the book: settings + your corrections; positions are always replayed from prices ───────────────────────────

def load_book() -> dict:
    return json.loads(BOOK.read_text()) if BOOK.exists() else {}


def new_book(start: str, capital: float = 100000, slots: int = 3, execution: str = "gtt") -> dict:
    # confirm_fills: a buy exists only once you've recorded it with `bought` (until the orders are automated, Jan 2027)
    return {"capital": capital, "slots": slots, "start": start, "execution": execution, "confirm_fills": True,
            "corrections": [], "created": now().isoformat(timespec="seconds")}


def save_book(book: dict) -> None:
    LIVE.mkdir(parents=True, exist_ok=True)
    BOOK.write_text(json.dumps(book, indent=1))


def overrides(book: dict) -> dict:
    ov: dict = {"drop": set(), "buy": {}, "sell": {}, "hold": set()}
    for c in book.get("corrections", []):
        key = (c["sym"], c["date"])
        if c["kind"] == "drop":
            ov["drop"].add(key)
        elif c["kind"] == "bought":
            ov["buy"][key] = (int(c["qty"]), float(c["price"]))
        elif c["kind"] == "sold":
            ov["sell"][key] = float(c["price"])
        elif c["kind"] == "holding":
            ov["hold"].add(key)
    return ov


# ── NSE calendar ────────────────────────────────────────────────────────────

_HOLIDAYS: dict[int, set] = {}


def _from_tracker(year: int) -> list | None:
    import sqlite3
    db = ROOT / "data" / "tracker" / "tracker.db"
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        row = con.execute("SELECT v FROM kv WHERE k=?", (f"nse_holidays:{year}",)).fetchone()
        con.close()
        return json.loads(row[0]) if row and row[0] else None
    except Exception:
        return None


def _from_nse(year: int) -> list | None:
    import requests
    from swing.fetch_history import UA
    try:
        s = requests.Session()
        s.headers["User-Agent"] = UA
        s.get("https://www.nseindia.com", timeout=20)
        r = s.get(f"https://www.nseindia.com/api/holiday-master?type=trading&year={year}", timeout=20,
                  headers={"Referer": "https://www.nseindia.com/resources/exchange-communication-holidays",
                           "Accept": "application/json, text/javascript, */*; q=0.01"})
        seg = r.json().get("CM")
        return [x.get("tradingDate") for x in seg if isinstance(x, dict)] if isinstance(seg, list) else None
    except Exception:
        return None


def holidays(year: int) -> set:
    if year not in _HOLIDAYS:
        cache = LIVE / f"nse_holidays_{year}.json"
        days = _from_tracker(year)                 # the tracker keeps NSE's list fresh
        if days is None and cache.exists():
            days = json.loads(cache.read_text())
        if days is None:
            days = _from_nse(year)
            if days:
                LIVE.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(days))
        out = set()
        for s in days or []:
            try:
                out.add(datetime.strptime(s, "%d-%b-%Y").date())
            except (TypeError, ValueError):
                pass
        _HOLIDAYS[year] = out
    return _HOLIDAYS[year]


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in holidays(d.year)


def next_trading_day(d: date) -> date:
    n = d + timedelta(days=1)
    while not is_trading_day(n):
        n += timedelta(days=1)
    return n


def last_trading_day(d: date) -> date:
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


# ── data: today's NSE files, once they are out ─────────────────────────────

def _have_bhav(d: date) -> bool:
    name = f"{d.strftime('%Y%m%d')}.csv.gz"
    return any((base / str(d.year) / name).exists() for base in data.CACHES)


def ensure_data(log=print) -> dict:
    """Fetch every missing NSE session up to today into data/swing/bhav_nse (and its corporate-action list).
    Returns {'latest': last session on disk, 'waiting': today's file isn't out yet}."""
    import csv
    import gzip
    import io

    import requests
    from swing.fetch_corpactions import save_pr
    from swing.fetch_history import OUT as BHAV, UA, fetch
    from tracker.prices import FIELDS

    t = now()
    s = requests.Session()
    s.headers["User-Agent"] = UA
    waiting = False
    d = datetime.strptime(list(data._files())[-1], "%Y%m%d").date() + timedelta(days=1)
    while d <= t.date():
        if is_trading_day(d) and not _have_bhav(d):
            if d == t.date() and (t.hour, t.minute) < PUBLISHED_AFTER:
                waiting = True
                break
            try:
                rows = fetch(s, d)
            except requests.RequestException as exc:
                log(f"  NSE {d}: {exc.__class__.__name__} — will retry")
                waiting = True
                break
            if rows:
                (BHAV / str(d.year)).mkdir(parents=True, exist_ok=True)
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(rows)
                (BHAV / str(d.year) / f"{d.strftime('%Y%m%d')}.csv.gz").write_bytes(gzip.compress(buf.getvalue().encode()))
                log(f"  NSE {d}: {len(rows)} stocks")
            elif d == t.date():
                waiting = True                 # not published yet; a past weekday without a file was a holiday
        d += timedelta(days=1)
    for k in list(data._files())[-5:]:         # corporate actions listed with the latest sessions
        if not any((base / f"{k}.csv").exists() for base in data.CA_DIRS):
            try:
                save_pr(s, datetime.strptime(k, "%Y%m%d").date())
            except requests.RequestException:
                pass
    return {"latest": datetime.strptime(list(data._files())[-1], "%Y%m%d").date(), "waiting": waiting}


# ── replay + plan ───────────────────────────────────────────────────────────

def replay(book: dict) -> dict:
    p = data.build()
    U = json.loads(UNIVERSE.read_text())
    extra = sorted({c["sym"] for c in book.get("corrections", [])
                    if c["sym"] not in U and c["sym"] in p["close"].columns})
    ind = E.indicators(p, U + extra)
    A = E.arrays(ind)
    S = E.setups(ind, None)
    if extra:                                  # stocks you bought outside the list: tracked for exits, never bought
        S[SETUP].sig.loc[:, extra] = False
    ex = {e.name: e for e in E.EXITS}[EXIT]
    last = ind["close"].index[-1]
    res = E.simulate(ind, A, S[SETUP], ex, book["start"], last.strftime("%Y-%m-%d"), capital=book["capital"],
                     slots=book["slots"], mode=book["execution"], overrides=overrides(book),
                     real_only=bool(book.get("confirm_fills", True)))
    return {"ind": ind, "A": A, "S": S, "ex": ex, "res": res, "last": last, "reg": E.market_regime(p)}


def tick(px: float) -> float:
    """NSE equity tick size by price (circular NSE/CMTR/67133, from 15-Apr-2025)."""
    for limit, t in ((250, 0.01), (1000, 0.05), (5000, 0.10), (10000, 0.50), (20000, 1.00)):
        if px < limit:
            return t
    return 5.0


def down(px: float) -> float:
    t = tick(px)
    return round(math.floor(px / t + 1e-9) * t, 2)


def up(px: float) -> float:
    t = tick(px)
    return round(math.ceil(px / t - 1e-9) * t, 2)


def _prev_plan(plan_for: str) -> dict | None:
    older = sorted(p for p in PLANS.glob("plan_*.json") if p.stem[5:] < plan_for) if PLANS.exists() else []
    return json.loads(older[-1].read_text()) if older else None


def make_plan(book: dict, st: dict) -> dict:
    ind, A, S, ex, res, last, reg = (st[k] for k in ("ind", "A", "S", "ex", "res", "last", "reg"))
    syms = list(ind["close"].columns)
    col = {s: j for j, s in enumerate(syms)}
    C = A["close"]
    t = len(ind["close"].index) - 1
    last_s = last.strftime("%Y-%m-%d")
    nxt = next_trading_day(last.date()).isoformat()
    slots, equity, cash = book["slots"], float(res["equity_end"]), float(res["cash_next"])
    slot_value = equity / slots

    P = CT.prep(ind)
    sells = []
    for p in res["open"]:
        j, entry = col[p["sym"]], float(p["entry"])
        day_no = p["days_held"] + 1
        trig = float(np.nanmean(C[t - 3:t + 1, j]))
        lim = max(min(entry * (1 + ex.tp), trig), entry * (1 + ex.trig_floor))
        why = ("+4% target" if lim >= entry * (1 + ex.tp) - 1e-9 else
               "+0.5% floor" if lim <= entry * (1 + ex.trig_floor) + 1e-9 else "back above its 5 DMA")
        ct, level = CT.chart_limit(P, t, j, entry, up(lim))
        sells.append({"chart_target": ct, "chart_level": level, "sym": p["sym"], "qty": int(p["qty"]), "entry": round(entry, 2), "bought": p["buy"],
                      "src": p["src"], "day": day_no, "limit": up(lim), "why": why, "close": round(float(C[t, j]), 2),
                      "last_day": day_no >= ex.hold, "overdue": day_no > ex.hold})

    held = {p["sym"] for p in res["open"]}
    s = S[SETUP]
    sig_t, zone_t, score_t = s.sig.iloc[t], s.zone.iloc[t], s.score.iloc[t]
    cands = sorted((x for x in syms if bool(sig_t[x]) and x not in held and not np.isnan(score_t[x])),
                   key=lambda x: -score_t[x])
    free = max(0, slots - len(res["open"]))
    buys, budget = [], cash
    for rank, x in enumerate(cands if free else []):
        if len(buys) >= TOP:
            break
        z = down(float(zone_t[x]))
        if book["execution"] == "orders":
            need = min(slot_value, budget)
            if len(buys) >= free or need < z:
                break
            qty = int(need // z)
            budget -= need
        else:
            qty = int(slot_value // z)
        c = float(C[t, col[x]])
        buys.append({"sym": x, "trigger": z, "qty": qty, "value": round(qty * z), "close": round(c, 2),
                     "rsi2": round(float(ind["rsi2"].iat[t, col[x]]), 1), "below": round(z / c - 1, 4),
                     "target": up(z * (1 + ex.tp)), "first": rank < free})

    # the next in line, to fill the list up to TOP: NOT buys (no GTT, not in the ledger) — shown and saved so a later
    # evaluation can see how far from the line the stocks that did well started
    chosen = {b["sym"] for b in buys}
    ok_t, sma200_t, rsi_t = ind["ok"].iloc[t], ind["sma200"].iloc[t], ind["rsi2"].iloc[t]
    near = sorted((x for x in syms if x not in held and x not in chosen and bool(ok_t[x]) and not np.isnan(rsi_t[x])
                   and C[t, col[x]] > sma200_t[x]), key=lambda x: rsi_t[x])[:max(0, TOP - len(buys))] if free else []
    watch = [{"sym": x, "rsi2": round(float(rsi_t[x]), 1), "close": round(float(C[t, col[x]]), 2),
              "above200": round(float(C[t, col[x]] / sma200_t[x] - 1), 3),
              "would_buy": down(float(zone_t[x])) if not np.isnan(zone_t[x]) else None} for x in near]

    # yesterday's GTTs that the day's prices say would have triggered — NOT positions until you record the buy
    maybe = []
    today_plan = PLANS / f"plan_{last_s}.json"
    if book.get("confirm_fills", True) and today_plan.exists() and t >= 1:
        recorded = {k[0] for k in overrides(book)["buy"] if k[1] == last_s}
        zone_prev = s.zone.to_numpy(dtype=float)
        for b in json.loads(today_plan.read_text()).get("buys", []):
            j = col.get(b["sym"])
            if j is None or b["sym"] in recorded or b["sym"] in {p["sym"] for p in res["open"]}:
                continue
            f = E.entry_fill(A, zone_prev, t - 1, j)
            if f and f[0] == t:
                maybe.append({"sym": b["sym"], "trigger": b["trigger"], "qty": b["qty"], "fill": round(float(f[1]), 2)})

    prev = _prev_plan(nxt) or {}
    prev_buys = {b["sym"]: b for b in prev.get("buys", [])}
    bought_today = {p["sym"] for p in res["open"] if p["buy"] == last_s}
    for b in buys:
        pb = prev_buys.get(b["sym"])
        b["gtt"] = ("add" if pb is None else "keep" if (pb["trigger"], pb["qty"]) == (b["trigger"], b["qty"])
                    else f"modify (was {pb['trigger']:g} × {pb['qty']})")
    delete = [x for x in prev_buys if x not in {b["sym"] for b in buys} and x not in bought_today]

    tr = res["trades"]
    sold_today = [] if tr.empty else [
        {"sym": r["sym"], "qty": int(r["qty"]), "entry": round(float(r["entry"]), 2),
         "exit": round(float(r["exit"]), 2), "pnl": round(float(r["pnl"])), "ret": round(float(r["ret"]), 4),
         "why": r["why"], "src": r["src"]}
        for r in tr[tr["sell"] == last].to_dict("records")]
    closed = [] if tr.empty else [
        {"sym": r["sym"], "buy": r["buy"].strftime("%d %b"), "sell": r["sell"].strftime("%d %b"),
         "pnl": round(float(r["pnl"])), "ret": round(float(r["ret"]), 4), "why": r["why"]}
        for r in tr.to_dict("records")]
    # every fill since the book started, so earlier days stay on the page (not only the latest day)
    earlier: dict[str, list[str]] = {}
    for q in res["open"]:
        if q["buy"] != last_s:
            earlier.setdefault(q["buy"], []).append(f"Bought **{q['sym']}** {q['qty']} @ {float(q['entry']):.2f}")
    for r in ([] if tr.empty else tr.to_dict("records")):
        bd, sd = r["buy"].strftime("%Y-%m-%d"), r["sell"].strftime("%Y-%m-%d")
        if bd != last_s:
            earlier.setdefault(bd, []).append(f"Bought **{r['sym']}** {int(r['qty'])} @ {float(r['entry']):.2f}")
        if sd != last_s:
            earlier.setdefault(sd, []).append(f"Sold **{r['sym']}** {int(r['qty'])} @ {float(r['exit']):.2f} "
                                              f"({r['why']}): {inr(float(r['pnl']))} ({float(r['ret']):+.1%})")
    eq = res["equity"]
    return {
        "earlier": [{"day": d, "lines": earlier[d]} for d in sorted(earlier, reverse=True)],
        "plan_for": nxt, "data_day": last_s, "made_at": now().isoformat(timespec="minutes"),
        "book": {"capital": book["capital"], "slots": slots, "start": book["start"], "execution": book["execution"],
                 "equity": round(equity), "cash_next": round(cash), "free": free,
                 "max_dd": round(float((eq["equity"] / eq["equity"].cummax() - 1).min()), 4) if len(eq) else 0.0},
        "sells": sells, "buys": buys, "watch": watch, "delete_gtts": delete,
        "maybe_filled": maybe, "confirm_fills": bool(book.get("confirm_fills", True)),
        "bought_today": [{**p, "entry": round(float(p["entry"]), 2), "cost": round(float(p["cost"]), 2)}
                         for p in res["open"] if p["buy"] == last_s],
        "sold_today": sold_today, "closed": closed,
        "market": {"above_20dma": bool(reg["idx"].iloc[-1] > reg["idx_sma20"].iloc[-1]),
                   "breadth50": round(float(reg["breadth50"].iloc[-1]), 3)},
        "corrections": len(book.get("corrections", [])),
    }


# ── output ──────────────────────────────────────────────────────────────────

def inr(x: float) -> str:
    neg, s = x < 0, str(int(round(abs(x))))
    if len(s) > 3:
        head, parts = s[:-3], []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + parts) + "," + s[-3:]
    return ("−₹" if neg else "₹") + s


def _d(s: str) -> str:
    return datetime.strptime(s, "%Y-%m-%d").strftime("%a %d %b")


def render(plan: dict) -> str:
    b = plan["book"]
    L = [f"# Swing plan — {_d(plan['plan_for'])}",
         "",
         f"From the close of {_d(plan['data_day'])} · made {plan['made_at'][:16].replace('T', ' ')} · "
         f"book {inr(b['capital'])} in {b['slots']} slots since {_d(b['start'])} · "
         + ("a GTT on every candidate" if b["execution"] == "gtt" else "limit orders for the free slots"),
         "",
         "A buy counts only once you record it (`bought`) — until then the book holds nothing and every slot is free.",
         ""]
    L += ["## 1. Sell — limit orders at the target (place before the 9:15 open so they are live all session; "
         "the price is the target, not the time)", ""]
    if plan["sells"]:
        L += ["| Stock | Qty | Bought | Day | Limit sell (rule) | Why this level | Chart target (for comparison) "
              "| If still unsold |", "|---|---:|---|---|---:|---|---|---|"]
        for x in plan["sells"]:
            tail = ("**overdue — sell at market**" if x["overdue"] else
                    "**sell at market by 3:20 pm**" if x["last_day"] else "keep; new level tomorrow")
            L.append(f"| {x['sym']} | {x['qty']} | {_d(x['bought'])} @ {x['entry']:g}"
                     f"{'' if x['src'] == 'real' else ' (plan)'} | {x['day']} of 5 | {x['limit']:g} "
                     f"({x['limit'] / x['entry'] - 1:+.1%}) | {x['why']} | "
                     + (f"{x['chart_target']:g} ({x['chart_target'] / x['entry'] - 1:+.1%}) — under its {x['chart_level']}"
                        if x["chart_level"] != "rule" else "no level above — same as rule")
                     + f" | {tail} |")
    else:
        L.append("Nothing to sell — no open positions.")
    L += ["", f"## 2. Buy — GTTs (trigger = limit price, quantity as shown)", ""]
    if b["free"] == 0:
        L.append("No free slot — no new buys. Delete any open buy GTTs.")
    elif not plan["buys"]:
        L.append("No candidate today (none of the 50 is washed out above its 200 DMA). Delete any open buy GTTs.")
    else:
        L += [f"Free slots: {b['free']} · cash usable: {inr(b['cash_next'])} · one slot ≈ "
              f"{inr(b['equity'] / b['slots'])}", "",
              "| # | Stock | GTT | Trigger = limit | Qty | ≈ ₹ | Close | RSI-2 | Below close | Then sell ≤ |",
              "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        for i, x in enumerate(plan["buys"], 1):
            L.append(f"| {i} | {x['sym']} | {x['gtt']} | {x['trigger']:g} | {x['qty']} | {inr(x['value'])} | "
                     f"{x['close']:g} | {x['rsi2']:g} | {x['below']:+.1%} | {x['target']:g} |")
        if b["execution"] == "gtt" and len(plan["buys"]) > b["free"]:
            L += ["", f"More candidates than free slots: once {b['free']} have filled, the cash is used and later "
                      "triggers are rejected — that's intended (it needs an account holding only this book)."]
    if plan.get("watch"):
        L += ["", f"**Next in line — NOT recommendations.** The rule buys only when RSI-2 is below 10; these have RSI-2 of "
                  f"{min(w['rsi2'] for w in plan['watch']):g} or more, so they don't qualify and no GTT is placed. They are listed "
                  f"only so the top {TOP} is complete for later evaluation.", "",
              "| Stock | RSI-2 (needs < 10) | Close | Above 200 DMA | Would-be GTT if it qualified |", "|---|---:|---:|---:|---:|"]
        L += [f"| {w['sym']} | {w['rsi2']:g} | {w['close']:g} | {w['above200']:+.1%} | "
              f"{'–' if w['would_buy'] is None else format(w['would_buy'], 'g')} |" for w in plan["watch"]]
    if plan["delete_gtts"]:
        L += ["", "Delete these buy GTTs from the last plan: " + ", ".join(plan["delete_gtts"]) + "."]
    L += ["", f"## 3. What happened on {_d(plan['data_day'])} (from the day's prices)", ""]
    news = []
    for p in plan["bought_today"]:
        news.append(f"- Bought **{p['sym']}** {p['qty']} @ {p['entry']:.2f}"
                    + ("" if p["src"] == "real" else f" — if it filled at another price: "
                       f"`{CMD} bought {p['sym']} QTY PRICE`"))
    for m in plan.get("maybe_filled", []):
        news.append(f"- **{m['sym']}**: the GTT ({m['qty']} @ {m['trigger']:g}) would have triggered, about "
                    f"{m['fill']:g} — **not counted** until you run `{CMD} bought {m['sym']} {m['qty']} PRICE`")
    for x in plan["sold_today"]:
        news.append(f"- Sold **{x['sym']}** {x['qty']} @ {x['exit']:.2f} ({x['why']}): {inr(x['pnl'])} "
                    f"({x['ret']:+.1%})" + ("" if x["src"] == "real" else
                    f" — if your sell didn't fill: `{CMD} holding {x['sym']}`"))
    L += news or ["- No fills."]
    for e in plan.get("earlier", []):
        L += ["", f"**{_d(e['day'])}**", ""] + [f"- {x}" for x in e["lines"]]
    c = plan["closed"]
    wins = sum(1 for x in c if x["ret"] > 0)
    L += ["", f"## 4. Book since {_d(b['start'])}", "",
          f"Equity {inr(b['equity'])} ({b['equity'] / b['capital'] - 1:+.1%}) · cash usable next session "
          f"{inr(b['cash_next'])} · open {len(plan['sells'])} · closed trades {len(c)}"
          + (f" · {wins} won · realised {inr(sum(x['pnl'] for x in c))}" if c else "")
          + f" · worst drawdown {b['max_dd']:.1%}"]
    if c:
        L += ["", "| Stock | Bought | Sold | P&L | Return | Exit |", "|---|---|---|---:|---:|---|"]
        L += [f"| {x['sym']} | {x['buy']} | {x['sell']} | {inr(x['pnl'])} | {x['ret']:+.1%} | {x['why']} |"
              for x in c[-10:]]
    m = plan["market"]
    L += ["", f"Market: the small-cap index is {'above' if m['above_20dma'] else 'below'} its 20 DMA; "
              f"{m['breadth50']:.0%} of liquid stocks are above their 50 DMA.",
          "", "---", "",
          "If your fills differ from the plan, record them — the next plan then follows your real positions:",
          "",
          f"    {CMD} bought SYM QTY PRICE [--date YYYY-MM-DD]   # the only way a buy enters the book",
          f"    {CMD} sold SYM PRICE [--date YYYY-MM-DD]",
          f"    {CMD} holding SYM     # a sale above that didn't happen",
          f"    {CMD} undo            # forget the last correction",
          "",
          "Rule (back-tested Nov 2024–Nov 2026 on your 100: ₹1 lakh in 3 slots +66%, ₹5 lakh in 5 slots of ₹1 lakh "
          "+40%; worst drawdown −10% / −6%; ~84% winners; on the first 50 alone +38% / +24%): RSI-2 < 10 and "
          "above the 200 DMA → buy 1 ATR below the close; sell at the lower of +4% and the 5-DMA level, never below "
          "+0.5%; day 5 → sell at market. Tick sizes: ₹0.01 below ₹250, ₹0.05 to ₹1,000, ₹0.10 to ₹5,000."]
    return "\n".join(L) + "\n"


def notify(plan: dict) -> None:
    b = plan["book"]
    parts = []
    if plan["bought_today"] or plan["sold_today"]:
        parts.append("Filled: " + ", ".join([f"bought {p['sym']}" for p in plan["bought_today"]]
                                            + [f"sold {x['sym']}" for x in plan["sold_today"]]))
    if plan.get("maybe_filled"):
        parts.append("GTT may have filled (record it): " + ", ".join(m["sym"] for m in plan["maybe_filled"]))
    parts.append("Sell: " + (", ".join(f"{x['sym']} {x['limit']:g}" for x in plan["sells"]) or "none"))
    buys = plan["buys"] if b["free"] else []
    parts.append("Buy GTTs: " + (", ".join(f"{x['sym']} ≤{x['trigger']:g}" for x in buys) or "none"))
    script = ["-e", "on run argv", "-e",
              'display notification (item 1 of argv) with title (item 2 of argv) subtitle (item 3 of argv) '
              'sound name "Glass"', "-e", "end run"]
    try:
        subprocess.run(["osascript", *script, " · ".join(parts)[:240], f"Swing plan · {_d(plan['plan_for'])}"[:80],
                        f"Book {inr(b['equity'])} · {b['free']} free slot(s) · portfolio/swing/plan.md"[:80]],
                       capture_output=True, timeout=10)
    except (subprocess.SubprocessError, FileNotFoundError):
        pass


def write(plan: dict) -> None:
    PLANS.mkdir(parents=True, exist_ok=True)
    HISTORY.mkdir(parents=True, exist_ok=True)
    (PLANS / f"plan_{plan['plan_for']}.json").write_text(json.dumps(plan, indent=1, default=str))
    md = render(plan)
    MD.write_text(md)
    (HISTORY / f"plan_{plan['plan_for']}.md").write_text(md)


# ── the paper book: the rule followed exactly ───────────────────────────────

def paper_book(book: dict, st: dict) -> dict:
    """What the recommendations would have made since the book's start if every GTT had been placed: a GTT whose
    trigger the day's low traded 0.1% through is bought at the trigger (or the open, if it opened below), best RSI-2
    first while slots and usable cash allow; sold by the plan's rule; Zerodha delivery charges included, STCG not.
    The same engine, prices and capital as your book — but your recorded buys and sales play no part."""
    ind, A, S, ex, last, reg = (st[k] for k in ("ind", "A", "S", "ex", "last", "reg"))
    end = last.strftime("%Y-%m-%d")
    res = E.simulate(ind, A, S[SETUP], ex, book["start"], end, capital=book["capital"], slots=book["slots"],
                     mode=book["execution"], overrides=None, real_only=False)
    tr, eq = res["trades"], res["equity"]
    trades = [] if tr.empty else [
        {"sym": r["sym"], "buy": r["buy"].strftime("%Y-%m-%d"), "sell": r["sell"].strftime("%Y-%m-%d"),
         "qty": int(r["qty"]), "entry": round(float(r["entry"]), 2), "exit": round(float(r["exit"]), 2),
         "pnl": round(float(r["pnl"]), 2), "ret": round(float(r["ret"]), 5), "why": r["why"]}
        for r in tr.to_dict("records")]
    idx = reg["idx"]
    i0 = idx.index.searchsorted(pd.Timestamp(book["start"]))
    base = None
    if 0 < i0 < len(idx):                            # the equal-weight small-cap index from the session before the start
        base = round(float(idx.loc[:last].iloc[-1] / idx.iloc[i0 - 1] - 1), 5)
    return {"start": book["start"], "data_day": end, "made_at": now().isoformat(timespec="minutes"),
            "capital": book["capital"], "slots": book["slots"], "execution": book["execution"],
            "equity": round(float(res["equity_end"]), 2), "cash_next": round(float(res["cash_next"]), 2),
            "max_dd": round(float((eq["equity"] / eq["equity"].cummax() - 1).min()), 5) if len(eq) else 0.0,
            "curve": [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in eq["equity"].items()],
            "trades": trades,
            "open": [{"sym": p["sym"], "buy": p["buy"], "qty": int(p["qty"]), "entry": round(float(p["entry"]), 2),
                      "cost": round(float(p["cost"]), 2)} for p in res["open"]],
            "chart_vs_rule": CT.history_compare(ind, A, S[SETUP], ex, "2024-11-01", book["start"]),
            "target_checks": CT.check_plans(PLANS, ind),
            "index_ret": base, "costs": "Zerodha delivery charges included; STCG not"}


def write_paper(paper: dict) -> None:
    LIVE.mkdir(parents=True, exist_ok=True)
    tmp = PAPER.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(paper, indent=1, default=str))
    tmp.replace(PAPER)


# ── commands ────────────────────────────────────────────────────────────────

def evening(force: bool = False, quiet: bool = False, log=print) -> dict | None:
    st_data = ensure_data(log)
    book = load_book()
    if not book:
        book = new_book(next_trading_day(st_data["latest"]).isoformat())
        save_book(book)
        log(f"new book: {inr(book['capital'])}, {book['slots']} slots, from {book['start']}")
    stamp = {"data_day": st_data["latest"].isoformat(), "book": {k: v for k, v in book.items() if k != "created"}}
    if not force and LAST_RUN.exists() and json.loads(LAST_RUN.read_text()) == stamp:
        log(f"up to date (prices to {stamp['data_day']}{'; today not out yet' if st_data['waiting'] else ''})")
        return None
    st = replay(book)
    plan = make_plan(book, st)
    write(plan)
    try:                                       # shadow: a failure here must never stop the plan
        write_paper(paper_book(book, st))
    except Exception as exc:
        log(f"paper book not written: {exc.__class__.__name__}: {exc}")
    if not quiet:
        notify(plan)
    LAST_RUN.write_text(json.dumps(stamp))
    log(f"plan for {plan['plan_for']} from {plan['data_day']}: {len(plan['sells'])} sell(s), "
        f"{len(plan['buys']) if plan['book']['free'] else 0} buy GTT(s) → {MD.relative_to(ROOT)}")
    return plan


def _default_day() -> str:
    return last_trading_day(now().date()).isoformat()


def correct(kind: str, sym: str, day: str | None = None, qty: int | None = None, price: float | None = None) -> None:
    book = load_book()
    if not book:
        sys.exit("no book yet — run: " + CMD + " evening")
    sym = sym.upper()
    if kind == "drop" and book.get("confirm_fills", True):
        sys.exit("nothing to drop: a buy enters the book only when you record it with `bought`")
    res = replay(book)["res"]
    tr = res["trades"]
    trades = [] if tr.empty else tr[tr["sym"] == sym].to_dict("records")
    if kind == "drop" and not day:
        days = [p["buy"] for p in res["open"] if p["sym"] == sym and p["src"] == "paper"] + \
               [r["buy"].strftime("%Y-%m-%d") for r in trades if r["src"] == "paper"]
        if not days:
            sys.exit(f"no buy of {sym} in the book to drop")
        day = max(days)
    if kind == "holding" and not day:
        days = [r["sell"].strftime("%Y-%m-%d") for r in trades]
        if not days:
            sys.exit(f"no sale of {sym} in the book — nothing to undo")
        day = max(days)
    day = day or _default_day()
    if kind == "bought" and day < book["start"]:
        sys.exit(f"the book starts on {book['start']}; a buy dated {day} would be ignored")
    if kind == "sold" and not any(p["sym"] == sym for p in res["open"]):
        before = [r for r in trades if r["sell"].strftime("%Y-%m-%d") < day]
        if before:                              # the plan sold it earlier; you sold later — held until today
            r = max(before, key=lambda r: r["sell"])
            book["corrections"].append({"kind": "holding", "sym": sym, "date": r["sell"].strftime("%Y-%m-%d"),
                                        "noted": now().isoformat(timespec="minutes")})
    rec = {"kind": kind, "sym": sym, "date": day, "noted": now().isoformat(timespec="minutes")}
    if qty is not None:
        rec["qty"] = qty
    if price is not None:
        rec["price"] = price
    book["corrections"].append(rec)
    save_book(book)
    plan = evening(force=True, quiet=True, log=lambda *_: None)
    pending = " (applies once that day's prices are out, after ~6 pm)" if day > plan["data_day"] else ""
    print(f"recorded: {kind} {sym} {day}{pending}")
    status(plan)


def status(plan: dict | None = None) -> None:
    if plan is None:
        book = load_book()
        if not book:
            sys.exit("no book yet — run: " + CMD + " evening")
        plan = make_plan(book, replay(book))
    b = plan["book"]
    print(f"book {inr(b['equity'])} ({b['equity'] / b['capital'] - 1:+.1%}) · cash next session {inr(b['cash_next'])}"
          f" · {b['free']} free slot(s) · closed trades {len(plan['closed'])} · prices to {plan['data_day']}")
    for x in plan["sells"]:
        print(f"  open {x['sym']:11} {x['qty']:>5} @ {x['entry']:<9g} day {x['day']} → sell ≤ {x['limit']:g}"
              f"{'  LAST DAY' if x['last_day'] else ''}{'  OVERDUE' if x['overdue'] else ''}")
    if b["free"]:
        for x in plan["buys"]:
            print(f"  buy  {x['sym']:11} {x['qty']:>5} @ ≤ {x['trigger']:g}  ({x['gtt']})")
    print(f"plan for {plan['plan_for']}: {MD}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="swing.live", description="evening plan for the ₹ swing book")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evening", help="fetch the day's prices, replay the book, write + notify the next plan")
    e.add_argument("--force", action="store_true")
    e.add_argument("--quiet", action="store_true", help="no notification")
    sub.add_parser("status")
    for name, extra in (("bought", ("qty", "price")), ("sold", ("price",)), ("drop", ()), ("holding", ())):
        c = sub.add_parser(name)
        c.add_argument("sym")
        if "qty" in extra:
            c.add_argument("qty", type=int)
        if "price" in extra:
            c.add_argument("price", type=float)
        c.add_argument("--date", help="YYYY-MM-DD (default: today, or the last trading day)")
    sub.add_parser("undo")
    i = sub.add_parser("init", help="start (or restart) the book")
    i.add_argument("--capital", type=float, default=100000)
    i.add_argument("--slots", type=int, default=3)
    i.add_argument("--start", help="first session, YYYY-MM-DD (default: the next one)")
    i.add_argument("--execution", choices=["gtt", "orders"], default="gtt")
    a = ap.parse_args(argv)
    if a.cmd == "evening":
        evening(force=a.force, quiet=a.quiet)
    elif a.cmd == "status":
        status()
    elif a.cmd in ("bought", "sold", "drop", "holding"):
        correct(a.cmd, a.sym, a.date, getattr(a, "qty", None), getattr(a, "price", None))
    elif a.cmd == "undo":
        book = load_book()
        if not book.get("corrections"):
            sys.exit("nothing to undo")
        gone = book["corrections"].pop()
        save_book(book)
        print("forgot:", gone)
        status(evening(force=True, quiet=True, log=lambda *_: None))
    elif a.cmd == "init":
        start = a.start or next_trading_day(ensure_data()["latest"]).isoformat()
        save_book(new_book(start, a.capital, a.slots, a.execution))
        print(f"book: {inr(a.capital)}, {a.slots} slots, {a.execution}, from {start}")
        evening(force=True)


if __name__ == "__main__":
    main()
