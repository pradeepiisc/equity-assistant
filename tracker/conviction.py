"""Conviction adds: held stocks whose business evidence is strong but whose weight in the portfolio is low — whatever
the price did lately. Zones only say "Add more" in the bear zone, so after a 20–30% rise they never propose these.

Checklist (rules only, from what the tracker already holds, as of the call's day — every table is cut at that date):
  C1 order visibility  order book up 10%+ in a year, or the last 90 days' dated order wins (deduped) ≥ 10% of the book
  C2 delivery          ≥ 70% of 3+ checked concall commitments delivered (partly = half)
  C3 results           the latest quarter's revenue +15% YoY and PAT not down YoY (NSE XBRL, filed by then)
  C4 promoter buying   a promoter-group name (latest SHP) net-buys in bulk / block deals in 60 days, or promoters up
                       in an SHP in 120 days; PIT insider filings are listed, unscored (buyer and direction unread)
  C5 business update   a medium+ filing (update, capacity, order win, guidance) in 30 days
  C6 thesis            intact ✓, weakening ✗, broken → never proposed (thesis_history at the day)
  C7 valuation         price at or under the base case (scenario_history, the anchored row; P/E basis stated)
An item without data is n/a and leaves the count. A held stock qualifies with 5+ items on, C1 or C5 among them, and a
thesis that is not broken.

Allocation gap: weight = quantity × last price (both accounts) ÷ all holdings. Target = 100% ÷ N, N = the held stocks
that qualify, capped at 5% (the PM's concentration limit), unless you set one (`target SID PCT`). Under-allocated =
weight < 70% of the target; the row says the ₹ and shares that close the gap.

Each row also states the chase risk: distance from the base case, the rise from the 60-session low, the sessions since
that low and the room to the bull case. Figures only — no rule acts on them.

A stock is written to the ledger (agent 'conviction', side 'add') when it first qualifies and is under-allocated; again
only after 20 sessions if it still is, or after it dropped out. Every line carries the row ids behind it and passes
zones.check_figures against the facts it was built from. No model. Shadow mode (`conviction.mode`): tables only —
conviction_checks, conviction_targets and the ledger rows — no events, no alerts; pm.py does not read them yet.

Your own adds (agent 'manual', side 'add', acted 1) come from Kite tradebook CSVs; each carries the checklist as it
stood on the trade day.

    python -m tracker.conviction show [SID] [--as-of YYYY-MM-DD]
    python -m tracker.conviction run [--force]
    python -m tracker.conviction target SID PCT [note…] | target SID off
    python -m tracker.conviction manual FILE… [--symbols A,B] [--dry-run]
"""
from __future__ import annotations

import csv
import json
import math
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from .db import kv_get, kv_set
from .util import now_ist

ITEMS = ("C1", "C2", "C3", "C4", "C5", "C6", "C7")
NAMES = {"C1": "order visibility", "C2": "delivery", "C3": "results", "C4": "promoter buying",
         "C5": "business update", "C6": "thesis", "C7": "valuation"}
ON, OFF, NA = "on", "off", "n/a"

DEFAULTS = {
    "enabled": True,
    "mode": "shadow",                  # shadow: tables + ledger rows only, no events or alerts
    "min_items": 5,                    # items on, of the applicable ones
    "momentum": ["C1", "C5"],          # one of these must be on
    "ob_growth_pct": 10.0, "wins_share": 0.10, "wins_days": 90, "min_verified": 0.5,   # C1
    "kept_min": 0.70, "kept_n": 3,                                                      # C2
    "rev_yoy": 0.15,                                                                    # C3
    "deal_days": 60, "shp_days": 120,                                                   # C4
    "update_days": 30, "update_types": ["update", "capacity", "order_win", "guidance"],
    "update_severity": ["medium", "high"],                                              # C5
    "cap_pct": 5.0,                    # the PM's one-stock limit
    "under_ratio": 0.70,               # weight under this share of the target = under-allocated
    "repeat_sessions": 20,
    "low_window": 60,                  # chase: the lowest close of this many sessions
}

DDL = [
    """CREATE TABLE IF NOT EXISTS conviction_checks (
        sid TEXT NOT NULL,
        d TEXT NOT NULL,               -- the session the check is for (its close)
        at TEXT,                       -- when it was made (IST)
        score INTEGER,                 -- items on
        applicable INTEGER,            -- items with data
        qualified INTEGER,             -- checklist passed (score, momentum, thesis not broken)
        eligible INTEGER,              -- qualified and under-allocated
        items TEXT,                    -- json [{k, state, line, ev}]
        weight REAL, target REAL, target_source TEXT, gap_inr REAL, gap_shares INTEGER,
        chase TEXT,                    -- json {close, base, vs_base_pct, low, low_d, rise_pct, sessions, to_bull_pct, line}
        proposal_id INTEGER,
        mode TEXT,
        PRIMARY KEY (sid, d)
    )""",
    """CREATE TABLE IF NOT EXISTS conviction_targets (
        sid TEXT PRIMARY KEY,
        target_pct REAL NOT NULL,      -- % of all holdings
        set_at TEXT,
        note TEXT
    )""",
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    _READY.add(key)


def cfg(settings: dict | None) -> dict:
    out = dict(DEFAULTS)
    out.update({k: v for k, v in ((settings or {}).get("conviction") or {}).items() if v is not None})
    return out


def _j(s, default=None):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default


def _ev(t: str, i) -> dict:
    return {"t": t, "id": i}


def _d(x) -> date:
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _end(D: date) -> str:
    """Timestamps up to the end of day D (IST strings sort as text)."""
    return f"{D.isoformat()}T23:59:59+05:30"


def _pct(x: float | None, nd: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:+.{nd}f}%"


# ── prices ──────────────────────────────────────────────────────────────────

def closes(conn, stock, D: date) -> list[tuple[str, float]]:
    """[(day, close)] up to D, split-adjusted, oldest first."""
    from .prices import adjusted_series
    try:
        df = adjusted_series(conn, stock)
    except Exception:
        return []
    if not len(df):
        return []
    df = df[df.index <= str(D)]
    return [(i.date().isoformat(), float(c)) for i, c in zip(df.index, df["close"]) if c and c == c]


def chase(cl: list[tuple[str, float]], lv: dict | None, window: int) -> dict:
    """Where the price stands against its levels and its recent low. Figures only."""
    if not cl:
        return {"line": "no prices"}
    d, close = cl[-1]
    tail = cl[-window:]
    low_i = min(range(len(tail)), key=lambda i: (tail[i][1], -i))       # a tie: the latest — where the move began
    low_d, low = tail[low_i]
    out = {"d": d, "close": round(close, 2), "low": round(low, 2), "low_d": low_d,
           "rise_pct": round((close / low - 1) * 100, 1) if low > 0 else None,
           "sessions": len(tail) - 1 - low_i, "window": len(tail)}
    parts = []
    if lv and lv.get("base"):
        out.update(base=lv["base"], bull=lv.get("bull"), bear=lv.get("bear"),
                   vs_base_pct=round((close / lv["base"] - 1) * 100, 1),
                   to_bull_pct=round((lv["bull"] / close - 1) * 100, 1) if lv.get("bull") else None)
        where = "above" if out["vs_base_pct"] >= 0 else "below"
        parts.append(f"₹{close:,.2f} is {abs(out['vs_base_pct']):.1f}% {where} the base case ₹{lv['base']:,.1f}")
        if out.get("to_bull_pct") is not None:
            parts.append(f"{out['to_bull_pct']:+.1f}% to the bull case ₹{lv['bull']:,.1f}")
    else:
        parts.append(f"₹{close:,.2f}; no base case recorded by {d}")
    if out["rise_pct"] is not None:
        parts.append(f"{out['rise_pct']:+.1f}% from the {out['window']}-session low ₹{low:,.2f} on {low_d}, "
                     f"{out['sessions']} sessions ago")
    out["line"] = "; ".join(parts)
    return out


# ── the checklist ───────────────────────────────────────────────────────────

def ob_points(conn, sid: str, D: date, min_verified: float) -> list[dict]:
    """One order-book point per as-of date known by D: the 'total' scope if there is one, else the largest scope
    (some companies report one business's book only, e.g. ARIS 'DaaS'); best-verified first."""
    rows = conn.execute("SELECT id, as_of, value_cr, scope, verified FROM order_book_history WHERE sid=? AND as_of<=? "
                        "AND COALESCE(created_at, as_of)<=? AND value_cr>0 AND COALESCE(verified,0)>=?",
                        (sid, D.isoformat(), _end(D), min_verified)).fetchall()
    best: dict[str, dict] = {}
    for r in rows:
        p = dict(r)
        rank = ((p["scope"] or "").lower() == "total", p["verified"] or 0, p["value_cr"])
        if p["as_of"] not in best or rank > best[p["as_of"]]["_rank"]:
            p["_rank"] = rank
            best[p["as_of"]] = p
    pts = sorted(best.values(), key=lambda p: p["as_of"])
    for p in pts:
        p.pop("_rank", None)
    return pts


def order_wins(conn, sid: str, D: date, days: int) -> tuple[float, list[dict]]:
    """Dated order wins announced in (D − days, D], one per (day, value) — a filing and its copies count once."""
    rows = conn.execute("SELECT id, announced_on, value_cr, customer FROM orders WHERE sid=? AND dated=1 AND value_cr>0 "
                        "AND announced_on>? AND announced_on<=? ORDER BY announced_on, id",
                        (sid, (D - timedelta(days=days)).isoformat(), D.isoformat())).fetchall()
    seen: dict[tuple, dict] = {}
    for r in rows:
        k = (r["announced_on"], round(r["value_cr"], 2))
        if k not in seen or (r["customer"] and not seen[k]["customer"]):
            seen[k] = dict(r)
    wins = list(seen.values())
    return round(sum(w["value_cr"] for w in wins), 2), wins


def c1(conn, sid, D, c) -> dict:
    from .metrics import growth
    pts = ob_points(conn, sid, D, c["min_verified"])
    total, wins = order_wins(conn, sid, D, int(c["wins_days"]))
    if not pts:
        return {"state": NA, "line": "no order book reported" + (f" (₹{total:,.2f} Cr of order wins in "
                f"{c['wins_days']} days)" if total else ""), "ev": [_ev("orders", w["id"]) for w in wins],
                "facts": {"wins": total, "orders": wins}}
    book = pts[-1]
    g = growth(pts, 12)
    share = round(total / book["value_cr"], 3) if book["value_cr"] else None
    ev = [_ev("order_book_history", book["id"])] + [_ev("orders", w["id"]) for w in wins]
    facts = {"book": book["value_cr"], "book_as_of": book["as_of"], "scope": book["scope"], "wins": total,
             "wins_share_pct": round(share * 100, 1) if share is not None else None, "growth": g, "orders": wins}
    parts = [f"order book ₹{book['value_cr']:,.0f} Cr ({book['scope']}) as of {book['as_of']}"]
    if g:
        parts.append(f"{g['pct']:+.1f}% in a year from ₹{g['from']:,.0f} Cr ({g['from_as_of']})")
        ev.append(_ev("order_book_history", next((p["id"] for p in pts if p["as_of"] == g["from_as_of"]), None)))
    parts.append(f"₹{total:,.2f} Cr of dated order wins in {c['wins_days']} days"
                 + (f" = {share * 100:.1f}% of the book" if share is not None else ""))
    on = bool(g and g["pct"] >= c["ob_growth_pct"]) or bool(share is not None and share >= c["wins_share"])
    return {"state": ON if on else OFF, "line": "; ".join(parts), "ev": ev, "facts": facts}


def c2(conn, sid, D, c) -> dict:
    from .model import GOOD_CHECKS
    rows = conn.execute("SELECT id, status FROM commitment_checks WHERE sid=? AND COALESCE(created_at,'')<=?",
                        (sid, _end(D))).fetchall()
    good = bad = 0.0
    ids = []
    for r in rows:
        st = (r["status"] or "").strip().lower()
        if st in GOOD_CHECKS:
            good += 1
        elif st in ("missed", "behind"):
            bad += 1
        elif st == "partly":
            good, bad = good + 0.5, bad + 0.5
        else:
            continue
        ids.append(r["id"])
    n = good + bad
    if n < int(c["kept_n"]):
        return {"state": NA, "line": f"{n:g} checked commitments (need {c['kept_n']})",
                "ev": [_ev("commitment_checks", i) for i in ids], "facts": {"n": n}}
    kept = good / n
    return {"state": ON if kept >= c["kept_min"] else OFF,
            "line": f"{good:g} of {n:g} checked commitments delivered ({kept * 100:.0f}%)",
            "ev": [_ev("commitment_checks", i) for i in ids], "facts": {"good": good, "n": n, "kept_pct": round(kept * 100)}}


def c3(conn, sid, D, c) -> dict:
    rows = conn.execute("SELECT period_end, basis, revenue_cr, pat_cr FROM financials_q WHERE sid=? AND months=3 "
                        "AND COALESCE(filed_at, period_end)<=? ORDER BY period_end DESC, basis='consolidated' DESC",
                        (sid, _end(D))).fetchall()
    if not rows:
        return {"state": NA, "line": "no quarterly results filed", "ev": []}
    last = rows[0]
    y = _d(last["period_end"])
    ago = next((r for r in rows if r["basis"] == last["basis"]
                and r["period_end"] == y.replace(year=y.year - 1).isoformat()), None)
    ev = [_ev("financials_q", f"{sid}/{last['period_end']}/{last['basis']}")]
    if not ago or not ago["revenue_cr"] or last["revenue_cr"] is None:
        return {"state": NA, "line": f"no year-ago quarter for {last['period_end']}", "ev": ev,
                "facts": {"period_end": last["period_end"]}}
    ev.append(_ev("financials_q", f"{sid}/{ago['period_end']}/{ago['basis']}"))
    rev = last["revenue_cr"] / ago["revenue_cr"] - 1
    pat, pat0 = last["pat_cr"], ago["pat_cr"]
    pat_yoy = (pat / pat0 - 1) if pat is not None and pat0 and pat0 > 0 else None
    pat_ok = pat is not None and pat0 is not None and (pat >= pat0)
    line = (f"quarter to {last['period_end']} ({last['basis']}): revenue ₹{last['revenue_cr']:,.2f} Cr vs "
            f"₹{ago['revenue_cr']:,.2f} Cr ({_pct(rev)}), PAT ₹{pat:,.2f} Cr vs ₹{pat0:,.2f} Cr"
            + (f" ({_pct(pat_yoy)})" if pat_yoy is not None else ""))
    return {"state": ON if rev >= c["rev_yoy"] and pat_ok else OFF, "line": line, "ev": ev,
            "facts": {"rev": last["revenue_cr"], "rev0": ago["revenue_cr"], "rev_yoy_pct": round(rev * 100, 1),
                      "pat": pat, "pat0": pat0, "pat_yoy_pct": round(pat_yoy * 100, 1) if pat_yoy is not None else None}}


def promoters(conn, sid: str, D: date) -> tuple[str | None, dict[str, str]]:
    """{nkey: name} of the promoter group in the latest SHP whose quarter ended by D."""
    q = conn.execute("SELECT MAX(qdate) FROM shareholding_holders WHERE sid=? AND grp='promoter' AND qdate<=?",
                     (sid, D.isoformat())).fetchone()[0]
    if not q:
        return None, {}
    return q, {r["nkey"]: r["name"] for r in conn.execute(
        "SELECT nkey, name FROM shareholding_holders WHERE sid=? AND grp='promoter' AND qdate=?", (sid, q))}


def c4(conn, sid, D, c) -> dict:
    from .holders import nkey
    qd, names = promoters(conn, sid, D)
    since = (D - timedelta(days=int(c["deal_days"]))).isoformat()
    net: dict[str, dict] = {}
    for r in conn.execute("SELECT rowid AS id, d, client, side, qty, price, value_cr FROM deals WHERE sid=? AND d>? "
                          "AND d<=? ORDER BY d", (sid, since, D.isoformat())):
        k = nkey(r["client"])
        if k not in names:
            continue
        o = net.setdefault(k, {"name": names[k], "qty": 0.0, "cr": 0.0, "buys": [], "ids": []})
        sgn = 1 if (r["side"] or "").upper().startswith("B") else -1
        o["qty"] += sgn * r["qty"]
        o["cr"] += sgn * (r["value_cr"] or 0)
        o["ids"].append(r["id"])
        o.setdefault("rows", []).append(dict(r))
        if sgn > 0:
            o["buys"].append(f"{r['qty']:,.0f} @ ₹{r['price']:,.2f} on {r['d']}")
    up = conn.execute("SELECT id, d, title FROM events WHERE sid=? AND type='promoters_up' AND d>? AND d<=? "
                      "ORDER BY d DESC LIMIT 1", (sid, (D - timedelta(days=int(c["shp_days"]))).isoformat(),
                                                  D.isoformat())).fetchone()
    pit = conn.execute("SELECT id, d FROM events WHERE sid=? AND kind='insider' AND type='insider_trade' AND d>? AND d<=? "
                       "ORDER BY d", (sid, since, D.isoformat())).fetchall()
    buyers = [o for o in net.values() if o["qty"] > 0]
    for o in net.values():
        o["qty"], o["cr"] = round(o["qty"]), round(o["cr"], 2)
    facts = {"qdate": qd, "net": list(net.values()), "up": dict(up) if up else None, "pit": [dict(p) for p in pit]}
    parts, ev = [], []
    for o in buyers:
        parts.append(f"promoter {o['name']} net bought {o['qty']:,.0f} shares (₹{o['cr']:,.2f} Cr) in bulk / block deals: "
                     + ", ".join(o["buys"]))
        ev += [_ev("deals", i) for i in o["ids"]]
    if up:
        parts.append(f"{up['title']} (SHP to {up['d']})")
        ev.append(_ev("events", up["id"]))
    if pit:
        parts.append(f"{len(pit)} insider (PIT) filings on {', '.join(sorted({p['d'] for p in pit}))}: buyer and "
                     "direction unread, not scored")
        ev += [_ev("events", p["id"]) for p in pit]
    if not names and not up:
        return {"state": NA, "line": "; ".join(parts) or "no promoter list (SHP) on record", "ev": ev, "facts": facts}
    if not parts:
        parts.append(f"no promoter buying in {c['deal_days']} days (promoter list from the SHP to {qd})")
    return {"state": ON if buyers or up else OFF, "line": "; ".join(parts), "ev": ev, "facts": facts}


def c5(conn, sid, D, c) -> dict:
    types, sev = list(c["update_types"]), list(c["update_severity"])
    rows = conn.execute(
        f"SELECT id, d, type, title FROM events WHERE sid=? AND kind='filing' AND d>? AND d<=? "
        f"AND type IN ({','.join('?' * len(types))}) AND severity IN ({','.join('?' * len(sev))}) ORDER BY d DESC",
        (sid, (D - timedelta(days=int(c["update_days"]))).isoformat(), D.isoformat(), *types, *sev)).fetchall()
    if not rows:
        return {"state": OFF, "line": f"no medium+ business update in {c['update_days']} days", "ev": []}
    shown = rows[:3]
    line = "; ".join(f"{r['d']} {r['title']}" for r in shown) + (f" (+{len(rows) - 3} more)" if len(rows) > 3 else "")
    return {"state": ON, "line": line, "ev": [_ev("events", r["id"]) for r in rows], "facts": [dict(r) for r in shown]}


def thesis_at(conn, sid: str, known_by: str) -> tuple[str | None, int | None, list]:
    """The thesis state as recorded by `known_by` (an IST timestamp)."""
    try:
        r = conn.execute("SELECT id, to_state, reasons FROM thesis_history WHERE sid=? AND at<=? ORDER BY at DESC, id DESC "
                         "LIMIT 1", (sid, known_by)).fetchone()
    except sqlite3.OperationalError:            # thesis.py not deployed here
        return None, None, []
    return (r["to_state"], r["id"], _j(r["reasons"], []) or []) if r else (None, None, [])


def c6(conn, sid, D, c, known_by: str | None = None) -> dict:
    st, hid, reasons = thesis_at(conn, sid, known_by or _end(D))
    if not st or st == "unknown":
        return {"state": NA, "line": f"no thesis state recorded by {D}" if not st else "thesis unknown",
                "ev": [_ev("thesis_history", hid)] if hid else [], "thesis": st, "facts": {}}
    line = f"thesis {st}" + (f": {'; '.join(reasons[:2])}" if reasons and st != "intact" else "")
    return {"state": ON if st == "intact" else OFF, "line": line, "ev": [_ev("thesis_history", hid)], "thesis": st,
            "facts": {"reasons": reasons[:2]}}


def levels_at(conn, sid: str, D: date) -> dict | None:
    """The bear / base / bull known on D: the latest scenario_history row by then and its anchor (as zones.levels)."""
    last = conn.execute("SELECT * FROM scenario_history WHERE sid=? AND d<=? ORDER BY d DESC LIMIT 1",
                        (sid, D.isoformat())).fetchone()
    if not last:
        return None
    a = conn.execute("SELECT * FROM scenario_history WHERE sid=? AND d=?",
                     (sid, last["anchor_d"] or last["d"])).fetchone() or last
    if not (a["bear"] and a["base"] and a["bull"]):
        return None
    return {"bear": a["bear"], "base": a["base"], "bull": a["bull"], "anchor_d": a["d"], "row_d": last["d"],
            "fy": last["fy"], "eps": last["eps"], "base_pe": last["base_pe"]}


def c7(conn, sid, D, c, lv: dict | None, close: float | None) -> dict:
    if not lv or close is None:
        return {"state": NA, "line": f"no base case recorded by {D}" if not lv else "no price", "ev": []}
    basis = (f" ({lv['base_pe']:g}× {lv['fy']} EPS ₹{lv['eps']:,.2f})" if lv.get("base_pe") and lv.get("eps") and lv.get("fy")
             else "")
    return {"state": ON if close <= lv["base"] else OFF,
            "line": f"₹{close:,.2f} vs base case ₹{lv['base']:,.1f}{basis}, set {lv['anchor_d']}",
            "ev": [_ev("scenario_history", f"{sid}/{lv['anchor_d']}")], "facts": {"levels": lv, "close": close}}


def checklist(conn, stock, D: date, c: dict, known_by: str | None = None) -> dict:
    """The seven items for one stock as of D, the chase line, and whether the checklist passes. `known_by`: the live
    pass reads the thesis as recorded when it runs (the analyst checks after the close it is given); a past day
    reads it as recorded by that day's end."""
    sid = stock["sid"]
    cl = closes(conn, stock, D)
    close = cl[-1][1] if cl else None
    lv = levels_at(conn, sid, D)
    items = {"C1": c1(conn, sid, D, c), "C2": c2(conn, sid, D, c), "C3": c3(conn, sid, D, c), "C4": c4(conn, sid, D, c),
             "C5": c5(conn, sid, D, c), "C6": c6(conn, sid, D, c, known_by), "C7": c7(conn, sid, D, c, lv, close)}
    ch = chase(cl, lv, int(c["low_window"]))
    from .zones import check_figures
    for k, it in items.items():
        # each line is made from row values; the check guards the templates: a figure not in the item's own rows
        # (or the day, or the settings) drops the line and the item stops counting
        facts = json.dumps({"rows": it.get("facts"), "D": D.isoformat(), "cfg": c}, default=str, ensure_ascii=False)
        if not check_figures({"reasons": [it["line"]]}, facts)["reasons"]:
            it["line"], it["state"] = f"{NAMES[k]}: a figure failed the number check — not scored", NA
            it["checked"] = False
    if not check_figures({"reasons": [ch["line"]]}, json.dumps({"chase": ch, "levels": lv}, default=str, ensure_ascii=False))["reasons"]:
        ch["line"] = "chase: a figure failed the number check"
    score = sum(it["state"] == ON for it in items.values())
    applicable = sum(it["state"] != NA for it in items.values())
    broken = items["C6"].get("thesis") == "broken"
    momentum = any(items[k]["state"] == ON for k in c["momentum"])
    qualified = score >= int(c["min_items"]) and momentum and not broken
    return {"sid": sid, "d": cl[-1][0] if cl else D.isoformat(), "close": close, "items": items, "score": score,
            "applicable": applicable, "qualified": qualified, "broken": broken, "momentum": momentum, "chase": ch,
            "levels": lv}


# ── allocation ──────────────────────────────────────────────────────────────

def positions(conn) -> tuple[dict[str, dict], float]:
    """{sid: {quantity, value, accounts}} at Kite's last price, and the total of all holdings."""
    out: dict[str, dict] = {}
    total = 0.0
    for h in conn.execute("SELECT account, sid, quantity, last_price FROM holdings WHERE quantity>0"):
        v = (h["quantity"] or 0) * (h["last_price"] or 0)
        total += v
        o = out.setdefault(h["sid"], {"quantity": 0.0, "value": 0.0, "accounts": []})
        o["quantity"] += h["quantity"] or 0
        o["value"] += v
        o["accounts"].append(h["account"])
    return out, total


def targets(conn) -> dict[str, dict]:
    ensure(conn)
    return {r["sid"]: dict(r) for r in conn.execute("SELECT * FROM conviction_targets")}


def gap(weight_pct: float, target_pct: float, total: float, close: float | None, c: dict) -> dict:
    under = weight_pct < c["under_ratio"] * target_pct
    inr = max(0.0, (target_pct - weight_pct) / 100 * total)
    return {"under": under, "gap_inr": round(inr), "gap_shares": int(inr // close) if close else None}


def alloc_line(a: dict) -> str:
    s = (f"weight {a['weight']:.2f}% of ₹{a['total'] / 1e7:,.2f} Cr holdings vs target {a['target']:.2f}% "
         f"({a['target_source']})")
    if a["under"]:
        s += f": under-allocated, ₹{a['gap_inr']:,.0f}" + (f" ≈ {a['gap_shares']:,} shares" if a.get("gap_shares") else "") \
             + " closes the gap"
    else:
        s += ": not under-allocated"
    return s


# ── the pass ────────────────────────────────────────────────────────────────

def held_stocks(conn) -> list:
    return conn.execute("SELECT s.* FROM stocks s WHERE s.in_portfolio=1 AND EXISTS (SELECT 1 FROM holdings h WHERE "
                        "h.sid=s.sid AND h.quantity>0) ORDER BY s.sid").fetchall()


def _price_day(conn) -> str | None:
    r = conn.execute("SELECT MAX(d) FROM prices").fetchone()
    return r[0] if r else None


def assess(conn, settings: dict | None = None, D: date | None = None, now: datetime | None = None) -> list[dict]:
    """Checklist + allocation for every held stock as of D (default: the latest prices, the thesis as of now). No
    writes."""
    c = cfg(settings)
    ensure(conn)
    known_by = None
    if D is None:
        D = _d(_price_day(conn) or now_ist().date())
        known_by = (now or now_ist()).isoformat(timespec="seconds")
    pos, total = positions(conn)
    tg = targets(conn)
    rows = [checklist(conn, s, D, c, known_by) for s in held_stocks(conn)]
    n = sum(r["qualified"] for r in rows)
    default = min(float(c["cap_pct"]), 100.0 / n) if n else float(c["cap_pct"])
    for r in rows:
        p = pos.get(r["sid"]) or {"value": 0.0, "quantity": 0.0}
        w = p["value"] / total * 100 if total else 0.0
        t = tg.get(r["sid"])
        tpct = float(t["target_pct"]) if t else default
        src = "yours" if t else (f"1/{n} of the {n} qualifying names, cap {c['cap_pct']:g}%" if n else f"cap {c['cap_pct']:g}%")
        a = {"weight": round(w, 2), "target": round(tpct, 2), "target_source": src, "total": total,
             "quantity": p["quantity"], **gap(w, tpct, total, r["close"], c)}
        a["line"] = alloc_line(a) + ("" if known_by else " (today's holdings)")
        r["alloc"] = a
        r["eligible"] = bool(r["qualified"] and a["under"])
    return rows


def _sessions_between(conn, stock, d0: str, d1: str) -> int:
    cl = closes(conn, stock, _d(d1))
    return sum(1 for d, _ in cl if d0 < d <= d1)


def _evidence(r: dict, mode: str) -> dict:
    return {"score": r["score"], "applicable": r["applicable"], "mode": mode,
            "items": [{"k": k, "name": NAMES[k], "state": it["state"], "line": it["line"], "ev": it["ev"]}
                      for k, it in r["items"].items()],
            "fired": [k for k, it in r["items"].items() if it["state"] == ON],
            "alloc": {k: v for k, v in r["alloc"].items() if k != "total"} | {"total": round(r["alloc"]["total"])},
            "chase": r["chase"], "levels": r["levels"]}


def run(conn: sqlite3.Connection, settings: dict | None = None, now: datetime | None = None, force: bool = False) -> dict:
    """Once a trading day, after the new close: every held stock checked, the new eligible ones written to the ledger."""
    from . import ledger
    c = cfg(settings)
    ensure(conn)
    day = _price_day(conn)
    if not day or (not force and kv_get(conn, "conviction_day") == day):
        return {"skipped": "done for " + str(day)}
    now = now or now_ist()
    at = now.isoformat(timespec="seconds")
    rows = assess(conn, settings, None, now)
    stocks = {s["sid"]: s for s in held_stocks(conn)}
    new = 0
    for r in rows:
        d = r["d"]
        prev = conn.execute("SELECT d, eligible FROM conviction_checks WHERE sid=? AND d<? ORDER BY d DESC LIMIT 1",
                            (r["sid"], d)).fetchone()
        last = conn.execute("SELECT d, proposal_id FROM conviction_checks WHERE sid=? AND proposal_id IS NOT NULL AND d<? "
                            "ORDER BY d DESC LIMIT 1", (r["sid"], d)).fetchone()
        pid = None
        if r["eligible"] and r["close"]:
            due = (last is None or (prev is not None and not prev["eligible"])
                   or _sessions_between(conn, stocks[r["sid"]], last["d"], d) >= int(c["repeat_sessions"]))
            if due and ledger.record(conn, sid=r["sid"], agent="conviction", side="add", d=d, ref_price=r["close"],
                                     setup="conviction", held=True, horizon_days=20, evidence=_evidence(r, c["mode"])):
                pid = conn.execute("SELECT id FROM proposals WHERE sid=? AND d=? AND agent='conviction' AND side='add'",
                                   (r["sid"], d)).fetchone()[0]
                new += 1
        old = conn.execute("SELECT proposal_id FROM conviction_checks WHERE sid=? AND d=?", (r["sid"], d)).fetchone()
        a = r["alloc"]
        conn.execute(
            "INSERT OR REPLACE INTO conviction_checks(sid, d, at, score, applicable, qualified, eligible, items, weight, "
            "target, target_source, gap_inr, gap_shares, chase, proposal_id, mode) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (r["sid"], d, at, r["score"], r["applicable"], int(r["qualified"]), int(r["eligible"]),
             json.dumps(_evidence(r, c["mode"])["items"], default=str), a["weight"], a["target"], a["target_source"],
             a["gap_inr"], a["gap_shares"], json.dumps(r["chase"], default=str), pid or (old["proposal_id"] if old else None),
             c["mode"]))
    kv_set(conn, "conviction_day", day)
    return {"d": day, "checked": len(rows), "qualified": sum(r["qualified"] for r in rows),
            "eligible": sum(r["eligible"] for r in rows), "new": new}


# ── your own adds ───────────────────────────────────────────────────────────

def _col(row: dict, *names):
    for n in names:
        for k, v in row.items():
            if (k or "").strip().lower().replace(" ", "_") == n:
                return v
    return None


def read_tradebook(path: Path) -> list[dict]:
    """A Kite tradebook CSV, or the holdings' open buy lots in the same columns → [{d, sym, qty, price, account}]
    for buys. Lines starting with # are comments."""
    acct = next((p for p in path.parts if p in ("ZV3899", "WN5759")), path.stem)
    out = []
    with open(path, newline="") as f:
        for row in csv.DictReader(line for line in f if not line.startswith("#")):
            side = (_col(row, "trade_type", "type", "transaction_type") or "").strip().lower()
            if side != "buy":
                continue
            sym = (_col(row, "symbol", "tradingsymbol") or "").strip().upper()
            d = (_col(row, "trade_date", "date") or "").strip()[:10]
            try:
                qty, price = float(_col(row, "quantity", "qty")), float(_col(row, "price", "trade_price"))
                d = date.fromisoformat(d).isoformat()
            except (TypeError, ValueError):
                continue
            out.append({"d": d, "sym": sym, "qty": qty, "price": price, "account": acct,
                        "trade_id": _col(row, "trade_id"), "file": str(path)})
    return out


def manual(conn, files: list[str], symbols: list[str] | None = None, dry_run: bool = False,
           settings: dict | None = None) -> list[dict]:
    """Your buys of held stocks → ledger rows (agent 'manual', side 'add', acted 1), one per stock and trade day, at
    the quantity-weighted price, each with the checklist as it stood that day. `$SYM add` lines in your notes are
    matched to a buy within 3 days; one with no buy is written as not acted. Idempotent."""
    from . import ledger
    c = cfg(settings)
    ensure(conn)
    trades = [t for f in files for t in read_tradebook(Path(f))]
    seen_ids: set = set()
    lots: dict[tuple[str, str], list[dict]] = {}
    for t in trades:
        if t["trade_id"] and (t["account"], t["trade_id"]) in seen_ids:
            continue
        seen_ids.add((t["account"], t["trade_id"]))
        s = conn.execute("SELECT * FROM stocks WHERE nse_symbol=? OR sid=? OR bse_symbol=? LIMIT 1",
                         (t["sym"], t["sym"], t["sym"])).fetchone()
        if not s or not s["in_portfolio"] or (symbols and s["sid"] not in symbols and t["sym"] not in symbols):
            continue
        lots.setdefault((s["sid"], t["d"]), []).append(t)
    pos, total = positions(conn)
    out = []
    for (sid, d), ls in sorted(lots.items(), key=lambda x: (x[0][1], x[0][0])):
        s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
        qty = sum(x["qty"] for x in ls)
        px = round(sum(x["qty"] * x["price"] for x in ls) / qty, 2)
        r = checklist(conn, s, _d(d), c)
        later = sum(x["qty"] for (s2, d2), xs in lots.items() if s2 == sid and d2 > d for x in xs)
        before = (pos.get(sid) or {}).get("quantity", 0) - later - qty
        w = before * px / total * 100 if total and before > 0 else 0.0
        ev = {"lots": [{k: x[k] for k in ("account", "qty", "price", "trade_id")} for x in ls], "qty": qty,
              "checklist": {"score": r["score"], "applicable": r["applicable"], "qualified": r["qualified"],
                            "items": [{"k": k, "name": NAMES[k], "state": it["state"], "line": it["line"], "ev": it["ev"]}
                                      for k, it in r["items"].items()]},
              "chase": r["chase"], "weight_before_pct": round(w, 2),
              "weight_note": "approximate: shares held before the buy (today's holdings less this and later buys) × "
                             "the fill price ÷ today's holdings total",
              "source": sorted({x["file"] for x in ls})}
        row = {"sid": sid, "d": d, "qty": qty, "price": px, "score": r["score"], "applicable": r["applicable"],
               "qualified": r["qualified"], "chase": r["chase"]["line"], "new": False}
        if not dry_run:
            row["new"] = ledger.record(conn, sid=sid, agent="manual", side="add", d=d, ref_price=px, setup="manual",
                                       held=True, horizon_days=20, evidence=ev)
            conn.execute("UPDATE proposals SET acted=1 WHERE sid=? AND d=? AND agent='manual' AND side='add'", (sid, d))
        out.append(row)
    for m in conn.execute("SELECT m.sid, m.text, n.d FROM note_mentions m JOIN notes n ON n.id=m.note_id "
                          "WHERE m.stance='add' AND m.sid IS NOT NULL AND n.d IS NOT NULL"):
        if symbols and m["sid"] not in symbols:
            continue
        nd = _d(m["d"])
        if any(sid == m["sid"] and abs((_d(d) - nd).days) <= 3 for sid, d in lots):
            continue
        cl = closes(conn, conn.execute("SELECT * FROM stocks WHERE sid=?", (m["sid"],)).fetchone(), nd)
        if not cl:
            continue
        row = {"sid": m["sid"], "d": nd.isoformat(), "qty": None, "price": cl[-1][1], "note": m["text"], "new": False}
        if not dry_run:
            row["new"] = ledger.record(conn, sid=m["sid"], agent="manual", side="add", d=nd.isoformat(),
                                       ref_price=cl[-1][1], setup="note", held=True, horizon_days=20,
                                       evidence={"note": m["text"], "acted": "no buy within 3 days in the tradebooks"})
        out.append(row)
    return out


# ── CLI ─────────────────────────────────────────────────────────────────────

def _print_one(r: dict) -> None:
    mark = {ON: "✓", OFF: "✗", NA: "·"}
    print(f"{r['sid']}  {r['d']}  {r['score']}/{r['applicable']} applicable — "
          + ("qualifies" if r["qualified"] else "does not qualify") + (" (thesis broken)" if r["broken"] else "")
          + ("" if r["momentum"] else " (no C1/C5)"))
    for k, it in r["items"].items():
        print(f"  {mark[it['state']]} {k} {NAMES[k]:17} {it['line']}")
    if r.get("alloc"):
        print(f"  allocation  {r['alloc']['line']}")
    print(f"  chase       {r['chase']['line']}")


def show(conn, sid: str | None = None, D: date | None = None, settings: dict | None = None) -> None:
    rows = assess(conn, settings, D)
    if sid:
        r = next((x for x in rows if x["sid"] == sid.upper()), None)
        if r is None:
            s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid.upper(),)).fetchone()
            if not s:
                print(f"{sid}: not tracked")
                return
            r = checklist(conn, s, D or _d(_price_day(conn)), cfg(settings))
            print("(not held — no allocation)")
        _print_one(r)
        return
    q = [r for r in rows if r["qualified"]]
    print(f"{len(rows)} held, {len(q)} qualify, {sum(r['eligible'] for r in rows)} under-allocated "
          f"({cfg(settings)['mode']} mode)")
    for r in sorted(q, key=lambda r: (-r["eligible"], -r["score"], r["sid"])):
        a = r["alloc"]
        print(f"  {'ADD ' if r['eligible'] else '    '}{r['sid']:12} {r['score']}/{r['applicable']} "
              f"{','.join(k for k, it in r['items'].items() if it['state'] == ON):22} w {a['weight']:.2f}% → "
              f"{a['target']:.2f}%  {r['chase']['line']}")


def main(argv: list[str] | None = None) -> int:
    from .config import load_settings
    from .db import session
    a = list(sys.argv[1:] if argv is None else argv) or ["show"]

    def opt(name: str):
        if name in a:
            i = a.index(name)
            v = a[i + 1] if i + 1 < len(a) else None
            del a[i:i + 2]
            return v
        return None

    settings = load_settings()
    if a[0] == "show":
        as_of = opt("--as-of")
        with session() as conn:
            show(conn, a[1] if len(a) > 1 else None, _d(as_of) if as_of else None, settings)
        return 0
    if a[0] == "run":
        from .jobs import tick_lock
        with tick_lock("conviction") as got, session() as conn:
            if not got:
                print("a tick is running — try again in a minute")
                return 1
            print(run(conn, settings, force="--force" in a))
            conn.commit()
        return 0
    if a[0] == "target" and len(a) >= 3:
        with session() as conn:
            ensure(conn)
            if a[2] == "off":
                conn.execute("DELETE FROM conviction_targets WHERE sid=?", (a[1].upper(),))
            else:
                conn.execute("INSERT OR REPLACE INTO conviction_targets(sid, target_pct, set_at, note) VALUES(?,?,?,?)",
                             (a[1].upper(), float(a[2]), now_ist().isoformat(timespec="seconds"), " ".join(a[3:]) or None))
            conn.commit()
        print(f"{a[1].upper()}: target {a[2]}")
        return 0
    if a[0] == "manual" and len(a) >= 2:
        syms = opt("--symbols")
        dry = "--dry-run" in a
        files = [x for x in a[1:] if x != "--dry-run"]
        with session() as conn:
            rows = manual(conn, files, [s.strip().upper() for s in syms.split(",")] if syms else None, dry, settings)
            if not dry:
                conn.commit()
        for r in rows:
            print(f"{r['d']} {r['sid']:12} {r['qty'] or '':>8} @ {r['price']:g}  "
                  + (f"{r['score']}/{r['applicable']} {'qualified' if r['qualified'] else 'not qualified'}  {r['chase']}"
                     if "score" in r else f"note: {r.get('note')}")
                  + ("  (new)" if r["new"] else ""))
        print(f"{len(rows)} rows" + (" (dry run, nothing written)" if dry else ""))
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
