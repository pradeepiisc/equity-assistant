"""The thesis analyst: is each held or watched company's story intact, weakening or broken — by rules, from what the
tracker already holds — and a challenges channel where another agent can dispute it.

Weakening flags (each keeps the row ids behind it):
  F1 the latest results review reads `behind`           F2 the latest quarter's PAT down 10%+ YoY (positive base)
  F3 under 60% of 3+ checked commitments kept           F4 order book down 10%+ in a year, unless the last 90 days'
  F5 a company-view trigger missed                        order wins are 10%+ of the book
  F6 bad news in 90 days: resignations, pledges, high-severity litigation, the exit of a 2%+ holder, promoters down
     2+ pp, a promoter's bulk / block sale, a credit downgrade
  F7 a story-test trigger on the anchored scenario (watch.py), other than commitments (F3 counts those)
  F8 5+ of the last 10 closes under bear × 0.95         F9 10+ of the last 20 closes under the 200-DMA and a 40-session
                                                           return 10+ points under the median tracked stock
F8 / F9 count once together, and once on they stay on until 10 of 20 closes are back over the 200-DMA with a 40-session
return at or above the median. Broken: 3+ flags; the last two results behind with PAT down 25%+; a pledge and promoter
selling within 90 days. A broken thesis stays broken until a repair signal (price recovered, results ahead or PAT +15%,
90 days' order wins 10%+ of the book, guidance raised, a view trigger done) and then goes to weakening, never straight
to intact. No levels and no results in 270 days, with no flag: unknown.

The state is recomputed once a trading day (after watch.py saved the levels) and, in between, for a company with a new
event, results review, commitment check, order book, order, guidance or view. gpt-4.1 writes a short reason only when
a state changes (number-checked against the rule lines; a failed check keeps the rule lines). Shadow mode: tables
only — thesis_state (read by pm.py), thesis_history, challenges — no events, no alerts.

    python -m tracker.thesis show [SID]              # counts and one line per stock, or one stock in full
    python -m tracker.thesis run [--force] [--no-ai] # a pass now (--force: every stock)
    python -m tracker.thesis challenge SID "claim" [--from AGENT] [--proposal ID]
    python -m tracker.thesis answer ID | close ID
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta

from .db import kv_get, kv_set
from .util import now_ist

STATES = ("intact", "weakening", "broken", "unknown")
FUNDAMENTAL = ("F1", "F2", "F3", "F4", "F5", "F6", "F7")
PRICE = ("F8", "F9")
NEWS_TYPES = {"auditor_resignation", "kmp_resignation", "pledge", "pledge_reg31", "pledge_reason", "litigation",
              "investor_exit", "anchor_exit", "promoters_down"}
PLEDGE_TYPES = {"pledge", "pledge_reg31", "pledge_reason"}
BEHIND = ("behind", "miss", "missed")
VIEW_DONE = ("done", "delivered")

DEFAULTS = {
    "enabled": True,
    "mode": "shadow",                  # shadow: tables only, no events or alerts
    "llm": True,                       # a short written reason when a state changes
    "ai_per_day": 20,
    "ai_per_pass": 4,
    "news_days": 90,
    "unknown_days": 270,
    "pat_weak": -0.10,                 # F2
    "pat_broken": -0.25,               # two quarters behind + this
    "pat_repair": 0.15,
    "kept_min": 0.60, "kept_n": 3,     # F3
    "ob_fall": -10.0,                  # F4, % in 12 months
    "wins_share": 0.10,                # 90 days' order wins as a share of the book (F4 off, repair)
    "bear_band": 0.05, "bear_closes": 5,             # F8: closes under bear × (1 − band), of the last 10
    "dma_closes": 10, "rel_pts": -10.0,              # F9: of the last 20 under the 200-DMA; 40-session vs median, pts
    "broken_flags": 3,
    "exit_min_pct": 2.0,               # F6: an investor / anchor exit counts when they held at least this
    "litigation_severity": ["high"],
    "promoters_min_pp": 2.0,           # F6: a fall in promoter holding of at least this
    "view_bad": ["missed"],            # F5 (a "delayed" trigger is not enough — chosen 2026-11-30)
}

DDL = [
    """CREATE TABLE IF NOT EXISTS thesis_state (
        sid TEXT PRIMARY KEY,
        state TEXT NOT NULL,           -- intact | weakening | broken | unknown
        as_of TEXT NOT NULL,           -- when it was last evaluated (IST)
        reasons TEXT,                  -- json list of short rule lines
        evidence TEXT,                 -- json {flag: [{"t": table, "id": id}]}; keys = the flags on
        levels TEXT,                   -- json {bear, base, bull, anchor_d, valuation_id, valuation_at}
        updated_by TEXT                -- rules | rules+gpt-4.1 | challenge:<id>
    )""",
    """CREATE TABLE IF NOT EXISTS thesis_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sid TEXT NOT NULL,
        at TEXT NOT NULL,
        from_state TEXT,               -- NULL on the first evaluation
        to_state TEXT NOT NULL,
        reasons TEXT,
        written TEXT,                  -- gpt-4.1's reason, when it passed the number check
        by TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_thesis_history ON thesis_history(sid, at)",
    """CREATE TABLE IF NOT EXISTS challenges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        from_agent TEXT NOT NULL,
        to_agent TEXT NOT NULL DEFAULT 'thesis',
        sid TEXT NOT NULL,
        proposal_id INTEGER,
        claim TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',   -- open | answered | closed
        answer TEXT,
        answered_at TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_challenges_open ON challenges(to_agent, status)",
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
    out.update({k: v for k, v in ((settings or {}).get("thesis") or {}).items() if v is not None})
    return out


def _j(s, default=None):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default


def _ev(t: str, i) -> dict:
    return {"t": t, "id": i}


# ── price features, once a trading day ──────────────────────────────────────

def price_features(conn: sqlite3.Connection, stocks: list) -> dict:
    """{sid: {d, last10, below200, above200, r40, rel40}} from the split-adjusted closes; rel40 against the median
    tracked stock's 40-session return (points)."""
    from .prices import adjusted_series

    rows: dict = {}
    for s in stocks:
        try:
            df = adjusted_series(conn, s)
        except Exception as exc:                     # one bad series must not stop the pass
            print(f"thesis {s['sid']}: {exc.__class__.__name__}: {exc}")
            continue
        c = [float(x) for x in df["close"].tolist()] if len(df) else []
        if len(c) < 10:
            continue
        r = {"d": df.index[-1].date().isoformat(), "last10": [round(x, 2) for x in c[-10:]],
             "below200": None, "above200": None, "r40": c[-1] / c[-41] - 1 if len(c) > 40 and c[-41] > 0 else None}
        if len(c) >= 219:
            below = above = 0
            for j in range(len(c) - 20, len(c)):
                dma = sum(c[j - 199:j + 1]) / 200
                below += c[j] < dma
                above += c[j] > dma
            r["below200"], r["above200"] = below, above
        rows[s["sid"]] = r
    r40s = [r["r40"] for r in rows.values() if r["r40"] is not None]
    med = statistics.median(r40s) if len(r40s) >= 20 else None
    for r in rows.values():
        r["rel40"] = round((r["r40"] - med) * 100, 1) if med is not None and r["r40"] is not None else None
    return {"median_r40": med, "rows": rows}


# ── the rules ───────────────────────────────────────────────────────────────

def _broken_at(conn: sqlite3.Connection, sid: str) -> str | None:
    r = conn.execute("SELECT at FROM thesis_history WHERE sid=? AND to_state='broken' ORDER BY at DESC, id DESC LIMIT 1",
                     (sid,)).fetchone()
    return r["at"] if r else None


def _orders_90(conn, sid: str, since: str, after: str | None = None) -> tuple[float, list]:
    q = "SELECT id, value_cr FROM orders WHERE sid=? AND dated=1 AND announced_on >= ? AND value_cr > 0"
    args = [sid, since]
    if after:
        q += " AND COALESCE(created_at, announced_on) > ?"
        args.append(after)
    rows = conn.execute(q, args).fetchall()
    return sum(r["value_cr"] for r in rows), [r["id"] for r in rows]


def derive(conn: sqlite3.Connection, s, prev: dict | None, price: dict | None, c: dict,
           now: datetime | None = None) -> dict:
    """One company's state by the rules. `prev` = its thesis_state row as a dict (or None); `price` = its row from
    price_features. Returns {state, reasons, evidence, levels, flags, n, broken_by, repair, has_data}."""
    from . import metrics, model, valuation, zones

    now = now or now_ist()
    sid = s["sid"]
    today = now.date()
    since = (today - timedelta(days=int(c["news_days"]))).isoformat()
    flags: dict[str, list[str]] = {}
    ev: dict[str, list[dict]] = {}

    def flag(k: str, line: str, evidence: list[dict]):
        flags.setdefault(k, []).append(line)
        ev.setdefault(k, []).extend(evidence)

    lv = zones.levels(conn, sid)
    vm = conn.execute("SELECT id, created_at FROM valuations WHERE sid=? ORDER BY id DESC LIMIT 1", (sid,)).fetchone()
    levels = {"bear": lv["bear"], "base": lv["base"], "bull": lv["bull"], "anchor_d": lv["anchor_d"]} if lv else {}
    levels.update(valuation_id=vm["id"] if vm else None, valuation_at=vm["created_at"] if vm else None)

    # F1 — the latest results review
    rvs = conn.execute("SELECT period, period_end, review, event_id, updated_at FROM results_reviews WHERE sid=? AND "
                       "review IS NOT NULL ORDER BY period_end DESC LIMIT 2", (sid,)).fetchall()
    verdicts = [(_j(r["review"], {}) or {}).get("verdict") for r in rvs]
    if rvs and verdicts[0] in BEHIND:
        flag("F1", f"{rvs[0]['period']} results behind commitments",
             [_ev("results_reviews", f"{sid}/{rvs[0]['period']}")] + ([_ev("events", rvs[0]["event_id"])] if rvs[0]["event_id"] else []))

    # F2 — the latest quarter's PAT
    q = zones._q_yoy(conn, sid)
    pat_yoy = q.get("pat_yoy") if q else None
    if pat_yoy is not None and pat_yoy <= c["pat_weak"] and (q.get("pat_ago") or 0) > 0:
        flag("F2", f"latest quarter's PAT {pat_yoy:+.0%} YoY (to {q['period_end']})", [_ev("financials_q", f"{sid}/{q['period_end']}")])

    # F3 — commitments kept
    kept, n_checked = model.delivery_record(conn, sid)
    if kept is not None and n_checked >= int(c["kept_n"]) and kept < c["kept_min"]:
        ids = [r["id"] for r in conn.execute("SELECT id FROM commitment_checks WHERE sid=? AND lower(status) IN "
                                             "('missed','behind','partly') ORDER BY id DESC LIMIT 5", (sid,))]
        flag("F3", f"{kept:.0%} of {n_checked} checked commitments kept", [_ev("commitment_checks", i) for i in ids])

    # F4 — the order book's trend, unless recent wins make up for it
    pts = (metrics.ob_points(conn, [sid]) or {}).get(sid) or []
    g = metrics.growth(pts, 12) if pts else None
    wins, win_ids = _orders_90(conn, sid, since)
    book = pts[-1]["value_cr"] if pts else None
    if g and g.get("pct") is not None and g["pct"] <= c["ob_fall"]:
        if not (book and wins >= c["wins_share"] * book):
            flag("F4", f"order book {g['pct']:+.0f}% in a year (₹{g['to']:,.0f} Cr as of {g['to_as_of']})",
                 [_ev("order_book_history", p["id"]) for p in pts[-2:] if p.get("id")])

    # F5 — the company view's triggers
    cv = conn.execute("SELECT view, updated_at FROM company_view WHERE sid=?", (sid,)).fetchone()
    view = _j(cv["view"], {}) if cv else {}
    for t in (view or {}).get("triggers") or []:
        if isinstance(t, dict) and str(t.get("status") or "").lower() in c["view_bad"]:
            flag("F5", f"view trigger {t['status']}: {str(t.get('trigger') or '')[:90]}", [_ev("company_view", sid)])

    # F6 — bad news in the window
    rows = conn.execute("SELECT id, d, type, severity, title, data FROM events WHERE sid=? AND d >= ? AND d <= ? AND backfill=0 AND "
                        "severity IN ('medium','high') ORDER BY ts DESC", (sid, since, today.isoformat())).fetchall()
    pledge = promoter_sell = False
    n_news = 0
    for r in rows:
        d = _j(r["data"], {}) or {}
        promo_deal = r["type"].endswith("_deal_sell") and d.get("client_type") == "promoter"
        bad = r["type"] in NEWS_TYPES or promo_deal or (r["type"] == "credit_rating" and d.get("direction") == "downgrade")
        if r["type"] in ("anchor_exit", "investor_exit") and (d.get("from") or 0) < c["exit_min_pct"]:
            bad = False
        if r["type"] == "litigation" and r["severity"] not in c["litigation_severity"]:
            bad = False
        if r["type"] == "promoters_down" and (d.get("from") or 0) - (d.get("to") or 0) < c["promoters_min_pp"]:
            bad = False
        if not bad:
            continue
        pledge |= r["type"] in PLEDGE_TYPES
        promoter_sell |= promo_deal or r["type"] == "promoters_down"
        n_news += 1
        if n_news <= 3:
            flag("F6", f"news {r['d']}: {(r['title'] or r['type'])[:100]}", [_ev("events", r["id"])])
        else:
            ev["F6"].append(_ev("events", r["id"]))

    # F7 — the story test on the anchored scenario
    for kind, t in zip((lv or {}).get("trigger_kinds") or [], (lv or {}).get("triggers") or []):
        if kind == "commitments":            # the same commitment checks F3 already counts
            continue
        flag("F7", f"story test: {str(t)[:100]}", [_ev("scenario_history", f"{sid}/{lv['anchor_d']}")])

    # F8 / F9 — price, counted once; sticky until it has recovered
    recovered = False
    if price:
        pev = [_ev("prices", f"{sid}/{price['d']}")]
        bear = levels.get("bear")
        if bear:
            under = sum(1 for x in price["last10"] if x < bear * (1 - c["bear_band"]))
            if under >= int(c["bear_closes"]):
                flag("F8", f"{under} of the last 10 closes under the bear case less {c['bear_band']:.0%} (bear ₹{bear:,.0f})", pev)
        b200, rel = price.get("below200"), price.get("rel40")
        if b200 is not None and rel is not None and b200 >= int(c["dma_closes"]) and rel <= c["rel_pts"]:
            flag("F9", f"{b200} of the last 20 closes under the 200-DMA; 40-session return {rel:+.0f} points vs the "
                       "median tracked stock", pev)
        recovered = bool(price.get("above200") is not None and price["above200"] >= int(c["dma_closes"]) and
                         rel is not None and rel >= 0 and "F8" not in flags)
        was_weak = any(k in ((prev or {}).get("evidence") or {}) for k in PRICE)
        if was_weak and not recovered and not any(k in flags for k in PRICE):
            flag("F9", "price not yet recovered (needs 10 of 20 closes over the 200-DMA and a 40-session return at or "
                       "above the median)", pev)

    price_on = any(k in flags for k in PRICE)
    n = sum(1 for k in FUNDAMENTAL if k in flags) + (1 if price_on else 0)

    # broken rules
    broken_by = []
    if n >= int(c["broken_flags"]):
        broken_by.append(f"broken: {n} flags at once")
    if len(verdicts) == 2 and all(v in BEHIND for v in verdicts) and pat_yoy is not None and pat_yoy <= c["pat_broken"]:
        broken_by.append(f"broken: {rvs[1]['period']} and {rvs[0]['period']} both behind, PAT {pat_yoy:+.0%} YoY")
    if pledge and promoter_sell:
        broken_by.append(f"broken: a promoter pledge and promoter selling within {c['news_days']} days")

    # repair signals, only from what came after the break
    prev_state = (prev or {}).get("state")
    repair = []
    if prev_state == "broken":
        at = _broken_at(conn, sid) or (prev or {}).get("as_of") or ""
        memo = ((prev or {}).get("evidence") or {}).get("_memo") or {}
        if recovered and (memo.get("price_weak") or price_on):
            repair.append("repair: price recovered (10 of 20 closes over the 200-DMA, 40-session return at or above the median)")
        if rvs and (rvs[0]["updated_at"] or "") > at and verdicts[0] == "ahead":
            repair.append(f"repair: {rvs[0]['period']} results ahead of commitments")
        filed = conn.execute("SELECT MAX(filed_at) FROM financials_q WHERE sid=? AND months=3", (sid,)).fetchone()[0]
        if pat_yoy is not None and pat_yoy >= c["pat_repair"] and str(filed or "") > at[:10]:
            repair.append(f"repair: latest quarter's PAT {pat_yoy:+.0%} YoY")
        w_after, _ = _orders_90(conn, sid, since, after=at)
        if book and w_after >= c["wins_share"] * book:
            repair.append(f"repair: order wins of ₹{w_after:,.0f} Cr since the break, against a ₹{book:,.0f} Cr book")
        for gnew in conn.execute("SELECT metric, period, low, high FROM guidance WHERE sid=? AND stated_on > ? AND low IS NOT NULL "
                                 "AND (scope IS NULL OR scope='total')", (sid, at[:10])).fetchall():
            old = conn.execute("SELECT low, high FROM guidance WHERE sid=? AND metric=? AND period=? AND stated_on <= ? AND "
                               "low IS NOT NULL AND (scope IS NULL OR scope='total') ORDER BY stated_on DESC LIMIT 1",
                               (sid, gnew["metric"], gnew["period"], at[:10])).fetchone()
            mid = lambda r: (r["low"] + (r["high"] if r["high"] is not None else r["low"])) / 2   # noqa: E731
            if old and mid(gnew) > mid(old) and gnew["metric"] not in ("capex",):
                repair.append(f"repair: {gnew['period']} {gnew['metric']} guidance raised")
                break
        if cv and (cv["updated_at"] or "") > at and any(isinstance(t, dict) and str(t.get("status") or "").lower() in VIEW_DONE
                                                        for t in (view or {}).get("triggers") or []):
            repair.append("repair: a company-view trigger done")
        try:                               # good developments count too (the user, 4 Dec 2026)
            for kind, line in (("insider", "promoter / director buying since the break"),
                               ("kpi", "an operating update since the break")):
                d = conn.execute("SELECT text FROM developments WHERE sid=? AND kind=? AND material=1 AND direction>=? "
                                 "AND known_at>? ORDER BY known_at DESC LIMIT 1",
                                 (sid, kind, 1 if kind == "insider" else 0, at)).fetchone()
                if d:
                    repair.append(f"repair: {line} — {d[0][:100]}")
        except sqlite3.OperationalError:
            pass

    has_data = bool(lv) or bool(rvs and (rvs[0]["period_end"] or "") >= (today - timedelta(days=int(c["unknown_days"]))).isoformat())
    if not has_data:
        filed = conn.execute("SELECT MAX(filed_at) FROM financials_q WHERE sid=? AND months=3", (sid,)).fetchone()[0]
        has_data = bool(filed and str(filed)[:10] >= (today - timedelta(days=int(c["unknown_days"]))).isoformat())

    head: list[str] = []
    if broken_by:
        state, head = "broken", broken_by
    elif prev_state == "broken" and not repair:
        state = "broken"
        head = [f"broken since {(_broken_at(conn, sid) or prev.get('as_of') or '')[:10]}; the broken rule no longer holds — "
                "waiting for a repair signal"]
    elif prev_state == "broken" or n >= 1:
        state, head = "weakening", repair[:2]
    elif has_data:
        state = "intact"
    else:
        state = "unknown"
    reasons = head + [line for k in FUNDAMENTAL + PRICE for line in flags.get(k, [])]
    if state == "intact":
        reasons = ["no flag on: results, commitments, order book, view triggers, news, story test and price all clear"]
    elif state == "unknown":
        reasons = [f"no levels and no results in {c['unknown_days']} days"]
    evidence = {k: v for k, v in ev.items() if k in flags}
    if state == "broken":
        evidence["_memo"] = {"price_weak": price_on or bool((((prev or {}).get("evidence") or {}).get("_memo") or {}).get("price_weak"))}
    return {"state": state, "reasons": reasons, "evidence": evidence, "levels": levels, "flags": sorted(flags), "n": n,
            "broken_by": broken_by, "repair": repair, "has_data": has_data}


# ── reading and writing state ───────────────────────────────────────────────

def get(conn: sqlite3.Connection, sid: str) -> dict | None:
    ensure(conn)
    r = conn.execute("SELECT * FROM thesis_state WHERE sid=?", (sid,)).fetchone()
    if not r:
        return None
    return {"sid": r["sid"], "state": r["state"], "as_of": r["as_of"], "reasons": _j(r["reasons"], []),
            "evidence": _j(r["evidence"], {}), "levels": _j(r["levels"], {}), "updated_by": r["updated_by"]}


def since(conn: sqlite3.Connection, sid: str) -> str | None:
    r = conn.execute("SELECT at FROM thesis_history WHERE sid=? ORDER BY at DESC, id DESC LIMIT 1", (sid,)).fetchone()
    return r["at"] if r else None


def for_zone(conn: sqlite3.Connection, sid: str) -> str | None:
    """One line for the zone model's prompt (not wired in yet): the state, since when, and its first reasons."""
    try:
        st = get(conn, sid)
    except sqlite3.Error:
        return None
    if not st or st["state"] == "unknown":
        return None
    at = since(conn, sid) or st["as_of"]
    why = "; ".join(st["reasons"][:2]) if st["state"] != "intact" else ""
    return f"Thesis analyst: {st['state']} since {at[:10]}" + (f" ({why})" if why else "")


def _write(conn, sid: str, r: dict, prev: dict | None, by: str, at: str) -> bool:
    """Store the state; a transition (or the first evaluation) also goes to thesis_history. True = it changed."""
    conn.execute("INSERT INTO thesis_state(sid, state, as_of, reasons, evidence, levels, updated_by) VALUES(?,?,?,?,?,?,?) "
                 "ON CONFLICT(sid) DO UPDATE SET state=excluded.state, as_of=excluded.as_of, reasons=excluded.reasons, "
                 "evidence=excluded.evidence, levels=excluded.levels, updated_by=excluded.updated_by",
                 (sid, r["state"], at, json.dumps(r["reasons"], ensure_ascii=False), json.dumps(r["evidence"]),
                  json.dumps(r["levels"]), by))
    changed = not prev or prev["state"] != r["state"]
    if changed:
        conn.execute("INSERT INTO thesis_history(sid, at, from_state, to_state, reasons, by) VALUES(?,?,?,?,?,?)",
                     (sid, at, (prev or {}).get("state"), r["state"], json.dumps(r["reasons"], ensure_ascii=False), by))
    return changed


PROMPT = """You are a stock analyst. A company's investment thesis just changed state by fixed rules. Explain the change
in one or two plain sentences for the investor, from the rule lines only.

Company: {name} ({sid})
State: {frm} -> {to}
Rule lines:
{lines}

Rules for you:
- Use only figures that appear in the rule lines — no other prices, percentages, counts or dates; compute nothing new.
- No advice to buy or sell; say what changed and why it matters for the story.
Return JSON: {{"reason": "one or two sentences"}}"""


def write_reasons(conn, settings: dict, c: dict, changes: list[dict], ask=None) -> dict:
    """gpt-4.1 phrases a state change (at most ai_per_pass, ai_per_day); a sentence carrying a figure that is not in
    the rule lines is dropped and the rule lines stand. `ask(prompt) -> dict` replaces the model in tests."""
    from .pm import _figures_ok

    out = {"ai": 0, "ai_dropped": 0}
    if not changes:
        return out
    day = now_ist().date().isoformat()
    if ask is None and not (c.get("llm") and settings.get("llm", {}).get("enabled", True)):
        return {"ai": "off"}
    for ch in changes[:int(c["ai_per_pass"])]:
        if ask is None and (kv_get(conn, f"thesis_ai:{day}") or 0) >= int(c["ai_per_day"]):
            out["ai_cap"] = True
            break
        lines = "\n".join(f"- {x}" for x in ch["reasons"])
        prompt = PROMPT.format(name=ch["name"], sid=ch["sid"], frm=ch["from"], to=ch["to"], lines=lines)
        try:
            if ask is not None:
                js = ask(prompt)
            else:
                from .extract import llm_json
                kv_set(conn, f"thesis_ai:{day}", (kv_get(conn, f"thesis_ai:{day}") or 0) + 1)
                js = llm_json(conn, settings, prompt, purpose="thesis", sid=ch["sid"], max_tokens=300,
                              cache_name=f"thesis_{hashlib.sha256(prompt.encode()).hexdigest()[:20]}",
                              system="You explain a stock thesis change. Output strict JSON only.")
        except Exception as exc:
            out["ai_error"] = f"{exc.__class__.__name__}: {exc}"[:200]
            break
        t = (js or {}).get("reason")
        if isinstance(t, str) and t.strip() and _figures_ok(t, lines):
            conn.execute("UPDATE thesis_history SET written=? WHERE id=(SELECT MAX(id) FROM thesis_history WHERE sid=?)",
                         (t.strip(), ch["sid"]))
            conn.execute("UPDATE thesis_state SET updated_by='rules+gpt-4.1' WHERE sid=?", (ch["sid"],))
            out["ai"] += 1
        else:
            out["ai_dropped"] += 1
    return out


# ── the pass ────────────────────────────────────────────────────────────────

MARKS = {   # table: (column, sid query) — a row newer than the mark sends its company back through the rules
    "events": ("id", "SELECT DISTINCT sid FROM events WHERE id > ? AND sid IS NOT NULL AND sid != ''"),
    "results_reviews": ("updated_at", "SELECT DISTINCT sid FROM results_reviews WHERE updated_at > ?"),
    "commitment_checks": ("id", "SELECT DISTINCT sid FROM commitment_checks WHERE id > ?"),
    "order_book_history": ("id", "SELECT DISTINCT sid FROM order_book_history WHERE id > ?"),
    "orders": ("id", "SELECT DISTINCT sid FROM orders WHERE id > ?"),
    "guidance": ("id", "SELECT DISTINCT sid FROM guidance WHERE id > ?"),
    "company_view": ("updated_at", "SELECT DISTINCT sid FROM company_view WHERE updated_at > ?"),
}


def _marks_now(conn) -> dict:
    out = {}
    for t, (col, _) in MARKS.items():
        try:
            out[t] = conn.execute(f"SELECT MAX({col}) FROM {t}").fetchone()[0]
        except sqlite3.OperationalError:
            out[t] = None
    return out


def _changed_sids(conn, marks: dict) -> set[str]:
    out: set[str] = set()
    for t, (col, q) in MARKS.items():
        m = marks.get(t)
        if m is None:                                    # empty at the last pass: any row now is new
            m = 0 if col == "id" else ""
        try:
            out |= {r[0] for r in conn.execute(q, (m,))}
        except sqlite3.OperationalError:
            continue
    return out


def tracked(conn) -> list:
    return conn.execute("SELECT * FROM stocks WHERE in_portfolio=1 OR in_watchlist=1 ORDER BY in_portfolio DESC, sid").fetchall()


def _price_day(conn) -> str | None:
    d = kv_get(conn, "scenario_watch_day")
    if d:
        return d
    r = conn.execute("SELECT MAX(d) FROM technicals").fetchone()
    return r[0] if r else None


def evaluate(conn, settings: dict, c: dict, stocks: list, prices: dict, now: datetime, by: str = "rules") -> list[dict]:
    """Run the rules for these stocks and store them; returns the transitions (not first evaluations)."""
    at = now.isoformat(timespec="seconds")
    changes = []
    for s in stocks:
        prev = get(conn, s["sid"])
        r = derive(conn, s, prev, (prices.get("rows") or {}).get(s["sid"]), c, now)
        if _write(conn, s["sid"], r, prev, by, at) and prev:
            changes.append({"sid": s["sid"], "name": s["name"] or s["sid"], "from": prev["state"], "to": r["state"],
                            "reasons": r["reasons"]})
    return changes


def run(conn: sqlite3.Connection, settings: dict | None = None, now: datetime | None = None, force: bool = False,
        ai: bool | None = None, ask=None) -> dict:
    """The scheduler's pass: every stock once a trading day; in between only those with new records; then the open
    challenges. Cheap when nothing changed."""
    settings = settings or {}
    c = cfg(settings)
    ensure(conn)
    now = now or now_ist()
    out: dict = {}
    day = _price_day(conn)
    marks = kv_get(conn, "thesis_mark") or {}
    new_marks = _marks_now(conn)
    stocks = tracked(conn)
    prices = kv_get(conn, "thesis_price") or {}
    full = force or not marks or (day and kv_get(conn, "thesis_day") != day)
    if full and (force or prices.get("day") != day):
        pf = price_features(conn, stocks)
        prices = {"day": day, **pf}
        kv_set(conn, "thesis_price", prices)
    if full:
        todo = stocks
    else:
        sids = _changed_sids(conn, marks)
        todo = [s for s in stocks if s["sid"] in sids]
    changes = evaluate(conn, settings, c, todo, prices, now) if todo else []
    if full and day:
        kv_set(conn, "thesis_day", day)
    kv_set(conn, "thesis_mark", new_marks)
    out.update(full=bool(full), evaluated=len(todo), changed=len(changes))
    if changes and (ai if ai is not None else True):
        out.update(write_reasons(conn, settings, c, changes, ask=ask))
    open_ = [r["id"] for r in conn.execute("SELECT id FROM challenges WHERE to_agent='thesis' AND status='open' ORDER BY id")]
    for cid in open_:
        answer(conn, settings, cid, now=now)
    if open_:
        out["answered"] = len(open_)
    return out


# ── challenges ──────────────────────────────────────────────────────────────

def challenge(conn: sqlite3.Connection, from_agent: str, sid: str, claim: str, proposal_id: int | None = None) -> int:
    """Another agent disputes a company's thesis; the analyst answers on its next pass (or `answer` now)."""
    ensure(conn)
    if not (claim or "").strip():
        raise ValueError("a challenge needs a claim")
    cur = conn.execute("INSERT INTO challenges(created_at, from_agent, to_agent, sid, proposal_id, claim) VALUES(?,?,?,?,?,?)",
                       (now_ist().isoformat(timespec="seconds"), from_agent, "thesis", sid, proposal_id, claim.strip()))
    return int(cur.lastrowid)


def answer(conn: sqlite3.Connection, settings: dict | None, cid: int, now: datetime | None = None) -> dict:
    """Re-run the check on today's records, then either confirm the state, or re-underwrite: the state moved, the
    valuation is out of date, or the levels predate the latest results — then a new valuation memo is requested
    (kv valuation_stale:<sid>, which valuation.stale() honours and write_memo clears)."""
    from . import valuation

    ensure(conn)
    settings = settings or {}
    c = cfg(settings)
    now = now or now_ist()
    ch = conn.execute("SELECT * FROM challenges WHERE id=?", (cid,)).fetchone()
    if not ch:
        raise ValueError(f"no challenge {cid}")
    if ch["status"] != "open":
        return {"id": cid, "status": ch["status"], "answer": ch["answer"]}
    at = now.isoformat(timespec="seconds")
    s = conn.execute("SELECT * FROM stocks WHERE sid=?", (ch["sid"],)).fetchone()
    if not s:
        text = f"no such stock {ch['sid']}"
    else:
        prev = get(conn, s["sid"])
        prices = kv_get(conn, "thesis_price") or {}
        row = (prices.get("rows") or {}).get(s["sid"])
        if row is None:
            row = (price_features(conn, [s]).get("rows") or {}).get(s["sid"])
            if row and prices.get("median_r40") is not None and row.get("r40") is not None:
                row["rel40"] = round((row["r40"] - prices["median_r40"]) * 100, 1)
        r = derive(conn, s, prev, row, c, now)
        _write(conn, s["sid"], r, prev, f"challenge:{cid}", at)
        why = []
        if prev and prev["state"] != r["state"]:
            why.append(f"the state moved {prev['state']} → {r['state']} on today's records")
        stale = valuation.stale(conn, s["sid"], settings)
        if stale and not stale.startswith("requested"):
            why.append(f"the valuation is out of date ({stale})")
        lr = conn.execute("SELECT MAX(updated_at) FROM results_reviews WHERE sid=?", (s["sid"],)).fetchone()[0]
        anchor = (r["levels"] or {}).get("anchor_d")
        if anchor and lr and str(lr)[:10] > anchor:
            why.append(f"the levels were set on {anchor}, before the latest results read on {str(lr)[:10]}")
        lines = "; ".join(r["reasons"][:4])
        if why:
            kv_set(conn, f"valuation_stale:{s['sid']}", {"challenge": cid, "why": "; ".join(why), "at": at})
            text = f"re-underwriting: {'; '.join(why)} — a new valuation memo is requested. Now {r['state']}: {lines}"
        else:
            text = f"confirmed: {r['state']} — {lines}"
    conn.execute("UPDATE challenges SET status='answered', answer=?, answered_at=? WHERE id=?", (text, at, cid))
    return {"id": cid, "status": "answered", "answer": text}


def close(conn: sqlite3.Connection, cid: int) -> None:
    ensure(conn)
    conn.execute("UPDATE challenges SET status='closed' WHERE id=?", (cid,))


# ── printing ────────────────────────────────────────────────────────────────

def show(conn: sqlite3.Connection, sid: str | None = None) -> None:
    ensure(conn)
    if not sid:
        rows = conn.execute("SELECT t.*, s.in_portfolio FROM thesis_state t JOIN stocks s USING(sid) WHERE s.in_portfolio=1 OR "
                            "s.in_watchlist=1 ORDER BY CASE t.state WHEN 'broken' THEN 0 WHEN 'weakening' THEN 1 WHEN "
                            "'unknown' THEN 3 ELSE 2 END, s.in_portfolio DESC, t.sid").fetchall()
        cnt: dict = {}
        for r in rows:
            cnt[r["state"]] = cnt.get(r["state"], 0) + 1
        print("thesis: " + ", ".join(f"{cnt.get(k, 0)} {k}" for k in ("broken", "weakening", "intact", "unknown"))
              + f" ({cfg({}).get('mode')} mode)")
        for r in rows:
            reasons = _j(r["reasons"], [])
            flags = ",".join(k for k in (_j(r["evidence"], {}) or {}) if not k.startswith("_"))
            line = reasons[0] if reasons and r["state"] != "intact" else ""
            print(f"  {r['sid']:12} {'held ' if r['in_portfolio'] else 'watch'} {r['state']:9} {flags:12} {line[:110]}")
        n_open = conn.execute("SELECT COUNT(*) FROM challenges WHERE status='open'").fetchone()[0]
        if n_open:
            print(f"{n_open} open challenge{'s' if n_open != 1 else ''}")
        return
    st = get(conn, sid)
    if not st:
        print(f"no thesis state for {sid}")
        return
    print(f"{sid}: {st['state']} (evaluated {st['as_of'][:16].replace('T', ' ')}, by {st['updated_by']})")
    for x in st["reasons"]:
        print(f"  - {x}")
    lv = st["levels"] or {}
    if lv.get("bear"):
        print(f"  levels: bear ₹{lv['bear']:,.1f} · base ₹{lv['base']:,.1f} · bull ₹{lv['bull']:,.1f} (anchored {lv.get('anchor_d')})"
              + (f"; valuation memo #{lv['valuation_id']} of {str(lv.get('valuation_at'))[:10]}" if lv.get("valuation_id") else ""))
    for k, evs in (st["evidence"] or {}).items():
        if not k.startswith("_"):
            print(f"  {k}: " + ", ".join(f"{e['t']}:{e['id']}" for e in evs[:6]))
    hist = conn.execute("SELECT * FROM thesis_history WHERE sid=? ORDER BY at DESC, id DESC LIMIT 8", (sid,)).fetchall()
    if hist:
        print("  history:")
        for h in hist:
            print(f"    {h['at'][:16].replace('T', ' ')} {h['from_state'] or '—'} → {h['to_state']} ({h['by']})")
            if h["written"]:
                print(f"      {h['written']}")
    for ch in conn.execute("SELECT * FROM challenges WHERE sid=? ORDER BY id DESC LIMIT 5", (sid,)):
        print(f"  challenge #{ch['id']} from {ch['from_agent']} ({ch['status']}): {ch['claim']}")
        if ch["answer"]:
            print(f"    → {ch['answer']}")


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

    if a[0] == "show":
        with session() as conn:
            show(conn, a[1] if len(a) > 1 else None)
        return 0
    if a[0] in ("run", "answer"):
        from .jobs import tick_lock
        settings = load_settings()
        force, no_ai = "--force" in a, "--no-ai" in a
        a = [x for x in a if x not in ("--force", "--no-ai")]
        with tick_lock("thesis") as got, session() as conn:
            if not got:
                print("a tick is running — try again in a minute")
                return 1
            if a[0] == "run":
                print(run(conn, settings, force=force, ai=not no_ai))
            else:
                print(answer(conn, settings, int(a[1]))["answer"])
            conn.commit()
        return 0
    if a[0] == "challenge" and len(a) >= 3:
        frm, pid = opt("--from") or "user", opt("--proposal")
        with session() as conn:
            cid = challenge(conn, frm, a[1], a[2], int(pid) if pid else None)
            conn.commit()
        print(f"challenge #{cid} open — answered on the next pass, or `python -m tracker.thesis answer {cid}`")
        return 0
    if a[0] == "close" and len(a) > 1:
        with session() as conn:
            close(conn, int(a[1]))
            conn.commit()
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
