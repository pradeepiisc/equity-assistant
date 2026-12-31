"""
Order-book dashboard API (mounted under /api/t with the rest): order books, one stock's
history, individual orders (feed) and orders per company. Read-only; no LLM.
"""
from __future__ import annotations

import re

import json
from datetime import date, timedelta

from fastapi import APIRouter, HTTPException

from . import metrics
from .db import connect
from .documents import file_link
from .identity import canonical
from .util import now_ist

router = APIRouter()

SCOPES = {"portfolio": "s.in_portfolio=1", "watchlist": "s.in_watchlist=1", "notes": "s.in_notes=1",
          "all": "(s.in_portfolio=1 OR s.in_watchlist=1 OR s.in_notes=1)",
          # discovery.py: companies followed only for discovery (FF's companies, new order-filers)
          "discovery": "(COALESCE(s.in_discovery,0)=1 AND COALESCE(s.in_portfolio,0)=0 AND COALESCE(s.in_watchlist,0)=0 "
                       "AND COALESCE(s.in_notes,0)=0)",
          "universe": "(s.in_portfolio=1 OR s.in_watchlist=1 OR s.in_notes=1 OR COALESCE(s.in_discovery,0)=1)"}


def _scope(scope: str) -> str:
    if scope not in SCOPES:
        raise HTTPException(400, "scope must be all|portfolio|watchlist|notes|discovery|universe")
    return SCOPES[scope]


# ── FF Order Tracking next to ours: one shown figure (ff_orders.py, ff_orders_validate.py) ──

def _ff_context(conn) -> dict:
    from . import ff_orders, ff_orders_validate
    from .db import kv_get
    ff_orders_validate.ensure(conn)
    view = ff_orders.view(conn)
    checks = {}
    for r in conn.execute("SELECT * FROM ff_ot_checks"):
        checks[(r["sid"], r["ff_as_of"], round(r["ff_value"], 2))] = dict(r)
    return {"by_sid": {v["sid"]: v for v in view.values() if v["sid"]},
            "unmapped": [v for v in view.values() if not v["sid"]],
            "checks": checks, "flip": bool((kv_get(conn, "ff_orders_flip") or {}).get("flip")),
            "fund": {r["sid"]: dict(r) for r in conn.execute("SELECT * FROM ob_fundamentals")}}


def _ff_part(v: dict | None) -> dict | None:
    if not v or not v.get("latest"):
        return None
    lt = v["latest"]
    return {"value_cr": lt["value_cr"], "as_of": lt.get("shown_as_of"), "dated_by": lt.get("dated_by"),
            "verified": bool(v.get("verified")), "g3": v["g3"], "g6": v["g6"], "g12": v["g12"],
            "book_to_revenue": v["book_to_revenue"], "revenue_cr": v["revenue_cr"], "revenue_year": v["revenue_year"],
            "revenue_basis": v["revenue_basis"], "mcap_cr": v["mcap_cr"], "source_url": lt.get("source_url"),
            "quote": lt.get("quote"), "updated": (v.get("updated") or "")[:10] or None,
            "history": [{"q": p["quarter"], "v": p["value_cr"], "as_of": p["as_of"]} for p in v["series"]]}


def decide(sid: str, ours: dict | None, v: dict | None, ctx: dict) -> dict:
    """The figure the dashboard shows. Same quarter: ours when within the tolerance (we hold the quote) or when
    triage finds FF wrong (or our pipeline has reached parity and triage does not find ours wrong), else FF's.
    Different quarters: the newer one. Returns {value_cr, as_of, source: ours|both|ff, differs, diff_pct, verdict,
    ff_at}."""
    from . import ff_orders, ff_orders_validate as fv
    ffp = _ff_part(v)
    if not ffp:
        return {"value_cr": ours["value_cr"] if ours else None, "as_of": ours["as_of"] if ours else None,
                "source": "ours" if ours else None, "differs": False, "diff_pct": None, "verdict": None}
    if not ours:
        return {"value_cr": ffp["value_cr"], "as_of": ffp["as_of"], "source": "ff", "differs": False, "diff_pct": None,
                "verdict": "not checked"}
    oq = ff_orders.quarter_end(date.fromisoformat(ours["as_of"]))
    at = next((p for p in reversed(v["series"]) if p["q_end"] == oq.isoformat()), None)   # FF's figure for our quarter
    out = {"value_cr": ours["value_cr"], "as_of": ours["as_of"], "source": "ours", "differs": False, "diff_pct": None,
           "verdict": None, "ff_at": at and {"value_cr": at["value_cr"], "as_of": at["as_of"]}}
    if at:
        d = fv.pct(ours["value_cr"], at["value_cr"])
        out["diff_pct"] = round(d, 1)
        chk = ctx["checks"].get((sid, at["as_of"], round(at["value_cr"], 2)))
        if abs(d) <= fv.TOL:
            out["source"], out["verdict"] = "both", "agree"
        else:
            out["differs"] = True
            out["verdict"] = chk["verdict"] if chk else "unchecked"
            if not (out["verdict"] == "FF-wrong" or (ctx["flip"] and out["verdict"] != "ours-wrong")):
                out.update(value_cr=at["value_cr"], as_of=at["as_of"], source="ff")
    ff_q = ffp["as_of"] and ff_orders.quarter_end(date.fromisoformat(ffp["as_of"]))
    if ff_q and ff_q > oq:                       # FF has a newer quarter than ours: show it, say ours is older
        out.update(value_cr=ffp["value_cr"], as_of=ffp["as_of"], source="ff", newer="ff")
    return out


def _revenue_fy(conn, s, ctx: dict, ffp: dict | None, followed: bool) -> dict:
    """FF's revenue column, our own way: the latest full FY from the Screener page (consolidated, else standalone),
    else FF's figure (named), else our trailing 12 months."""
    f = ctx["fund"].get(s["sid"])
    if f and f["revenue_cr"]:
        return {"value": f["revenue_cr"], "label": f"FY{f['revenue_year']} · {f['revenue_basis'] or ''} · Screener",
                "source": "ours"}
    if ffp and ffp["revenue_cr"]:
        return {"value": ffp["revenue_cr"], "label": f"FY{ffp['revenue_year']} · {ffp['revenue_basis'] or ''} · FF",
                "source": "ff"}
    if followed:
        rev = metrics.revenue(conn, s)
        return {"value": rev["value"], "label": rev["label"], "source": "ours"}
    return {"value": None, "label": "—", "source": None}


def _link(p: dict) -> str | None:
    return p.get("url") or p.get("doc_url") or file_link(p.get("path"))


def _point(p: dict) -> dict:
    return {"as_of": p["as_of"], "quarter": p["quarter"], "value_cr": p["value_cr"], "quote": p["quote"],
            "page": p["page"], "verified": p["verified"], "method": p["method"], "kind": p.get("kind"),
            "doc_id": p.get("doc_id"), "link": _link(p), "filed_at": p.get("filed_at"),
            "doc_title": p.get("doc_title")}


PDF_METHODS = ("llm", "reg30")       # an order read from the filing's PDF (AI read, or SEBI's annexure table)


def _roots(conn, ids) -> dict:
    """Event id → the event it is a copy of (feeds.mark_copy): one order filing's NSE .com / .in, BSE and XBRL
    copies are one filing, so their order rows are one order."""
    ids = sorted({i for i in ids if i})
    out: dict = {}
    for k in range(0, len(ids), 500):
        part = ids[k:k + 500]
        for i, data in conn.execute(f"SELECT id, data FROM events WHERE id IN ({','.join('?' * len(part))}) "
                                    "AND data LIKE '%\"copy_of\"%'", part):
            try:
                root = json.loads(data).get("copy_of")
            except ValueError:
                root = None
            if root:
                out[i] = root
    return out


def orders_since(conn, sid: str, as_of: str) -> dict:
    """Dated orders announced after the last disclosed order book, each counted once (an order's PDF and its XBRL
    copy, or a re-filing, carry the same customer and value) — the book's running estimate between disclosures."""
    seen, total, n, last = set(), 0.0, 0, None
    pdf = [r[0] for r in conn.execute(
        f"SELECT DISTINCT event_id FROM orders WHERE sid=? AND event_id IS NOT NULL AND value_cr > 0 "
        f"AND method IN {PDF_METHODS}", (sid,))]
    rows = conn.execute("SELECT announced_on, customer, value_cr, method, event_id FROM orders WHERE sid=? AND dated=1 "
                        "AND value_cr > 0 AND announced_on > ? ORDER BY method='filing_text', announced_on",
                        (sid, as_of)).fetchall()
    roots = _roots(conn, pdf + [o["event_id"] for o in rows])
    pdf_valued = {roots.get(e, e) for e in pdf}
    for o in rows:
        key = round(o["value_cr"], 1)
        if key in seen or (o["method"] in ("reg30_xbrl", "filing_text")
                           and roots.get(o["event_id"], o["event_id"]) in pdf_valued):
            continue
        if o["method"] == "reg30_xbrl" and conn.execute(
                f"SELECT 1 FROM orders WHERE sid=? AND method IN {PDF_METHODS} AND value_cr > 0 AND customer IS NOT NULL "
                "AND abs(julianday(announced_on) - julianday(?)) <= 3 AND lower(substr(customer, 1, 10)) = lower(substr(?, 1, 10))",
                (sid, o["announced_on"], o["customer"] or "~")).fetchone():
            continue
        seen.add(key)
        total += o["value_cr"]
        n += 1
        last = max(last or "", o["announced_on"])
    return {"value_cr": round(total, 2), "n": n, "last": last}


ORDERS_ONLY_DAYS = 365      # a company with orders but no checked order book: the orders it won in the last year


def _orders_only_row(conn, s, since: str, won: dict) -> dict:
    """A row for a company whose order book is not on record (never disclosed, or its quote not found in the PDF):
    the dated orders it won since `since`, each counted once — so an order win still shows on the Order books page."""
    rev = metrics.revenue(conn, s)
    return {
        "sid": s["sid"], "name": s["name"], "nse": s["nse_symbol"], "bse": s["bse_code"], "sector": s["sector"],
        "in_portfolio": bool(s["in_portfolio"]), "in_watchlist": bool(s["in_watchlist"]),
        "order_book_cr": None, "as_of": None, "verified": None, "orders_only": True, "orders_from": since,
        "orders_since_cr": won["value_cr"], "orders_since_n": won["n"], "book_est_cr": None, "updated": won["last"],
        "revenue_cr": rev["value"], "revenue_label": rev["label"], "book_to_revenue": None,
        "mcap_cr": metrics.market_cap(conn, s, s["close"]), "points": 0, "history": [],
        "g3": None, "g6": None, "g12": None,
    }


@router.get("/orderbooks")
def orderbooks(scope: str = "all"):
    from . import ff_orders
    conn = connect()
    try:
        stocks = conn.execute(f"SELECT s.*, t.close, t.d AS price_d FROM stocks s LEFT JOIN technicals t USING(sid) "
                              f"WHERE {_scope(scope)}").fetchall()
        series = metrics.ob_points(conn, [s["sid"] for s in stocks])
        ctx = _ff_context(conn)
        year_ago = (now_ist().date() - timedelta(days=ORDERS_ONLY_DAYS)).isoformat()
        with_orders = {r[0] for r in conn.execute("SELECT DISTINCT sid FROM orders WHERE dated=1 AND value_cr > 0 "
                                                  "AND announced_on > ?", (year_ago,))}
        rows = []
        for s in stocks:
            followed = bool(s["in_portfolio"] or s["in_watchlist"] or s["in_notes"])
            pts = series.get(s["sid"])
            v = ctx["by_sid"].get(s["sid"])
            ffp = _ff_part(v)
            if not pts:
                won = orders_since(conn, s["sid"], year_ago) if s["sid"] in with_orders else {"n": 0}
                if not ffp and not won["n"]:
                    continue
                if not ffp:
                    rows.append({**_orders_only_row(conn, s, year_ago, won), "ff": None, "shown": None})
                    continue
                rows.append(_ff_only_row(conn, s, ffp, ctx, won if won["n"] else None, year_ago, followed))
                continue
            last = pts[-1]
            rev = _revenue_fy(conn, s, ctx, ffp, followed)
            mcap = metrics.market_cap(conn, s, s["close"]) if followed else \
                ((ctx["fund"].get(s["sid"]) or {}).get("mcap_cr") or (ffp or {}).get("mcap_cr"))
            bars = metrics.quarter_bars(pts)
            g = {f"g{m}": metrics.growth(pts, m) for m in (3, 6, 12)}
            since = orders_since(conn, s["sid"], last["as_of"])
            updated = max((p.get("filed_at") or p.get("created_at") or "") for p in pts)[:10] or None
            shown = decide(s["sid"], last, v, ctx)
            gg = {k: (x["pct"] if x else None) for k, x in g.items()}
            if shown["source"] == "ff" and ffp:
                gg = {f"g{m}": ffp[f"g{m}"] for m in (3, 6, 12)}
            value = shown["value_cr"]
            rows.append({
                "sid": s["sid"], "name": s["name"], "nse": s["nse_symbol"], "bse": s["bse_code"], "sector": s["sector"],
                "in_portfolio": bool(s["in_portfolio"]), "in_watchlist": bool(s["in_watchlist"]), "followed": followed,
                "order_book_cr": value, "as_of": shown["as_of"], "verified": last["verified"] if shown["source"] != "ff" else None,
                "ours": {"value_cr": last["value_cr"], "as_of": last["as_of"], "verified": last["verified"]},
                "orders_since_cr": since["value_cr"] or None, "orders_since_n": since["n"],
                "book_est_cr": round(last["value_cr"] + since["value_cr"], 2) if since["n"] and shown["source"] != "ff" else None,
                "updated": max(updated or "", since["last"] or "") or None,
                "revenue_cr": rev["value"], "revenue_label": rev["label"],
                "book_to_revenue": round(value / rev["value"], 2) if rev["value"] and value else None,
                "mcap_cr": mcap, "points": len(pts),
                "history": [{"q": b["quarter"], "v": b["value_cr"], "as_of": b["as_of"]} for b in bars],
                **gg, "ff": ffp, "shown": shown,
            })
        if scope == "universe":                    # FF companies we could not match to a listed company
            for v in ctx["unmapped"]:
                ffp = _ff_part(v)
                if ffp:
                    rows.append({"sid": None, "name": v["name"], "nse": v["nse"], "bse": v["bse"], "sector": None,
                                 "in_portfolio": False, "in_watchlist": False, "followed": False, "ff_only": True,
                                 "order_book_cr": ffp["value_cr"], "as_of": ffp["as_of"], "verified": None,
                                 "revenue_cr": ffp["revenue_cr"], "revenue_label": f"FY{ffp['revenue_year']} · FF",
                                 "book_to_revenue": ffp["book_to_revenue"], "mcap_cr": ffp["mcap_cr"], "points": 0,
                                 "history": ffp["history"], "updated": ffp["updated"],
                                 "g3": ffp["g3"], "g6": ffp["g6"], "g12": ffp["g12"], "ff": ffp,
                                 "shown": {"value_cr": ffp["value_cr"], "as_of": ffp["as_of"], "source": "ff",
                                           "differs": False, "verdict": "not checked"}})
        tracked = conn.execute(f"SELECT COUNT(*) FROM stocks s WHERE {_scope(scope)}").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM documents WHERE status IN ('queued','prepared')").fetchone()[0]
        held = conn.execute("SELECT COUNT(*) FROM documents WHERE status='held' AND backfill=?", (ff_orders.REREAD,)).fetchone()[0]
        return {"rows": rows, "tracked": tracked, "pending_docs": pending, "ff_rereads_left": held,
                "orders_only": sum(1 for r in rows if r.get("orders_only")),
                "ff_only": sum(1 for r in rows if r.get("ff_only")),
                "differs": sum(1 for r in rows if (r.get("shown") or {}).get("differs")),
                "ff_pulled": (conn.execute("SELECT MAX(fetched_at) FROM ff_ot_companies").fetchone()[0] or "")[:10] or None,
                "as_of": now_ist().isoformat(timespec="seconds")}
    finally:
        conn.close()


def _ff_only_row(conn, s, ffp: dict, ctx: dict, won: dict | None, since: str, followed: bool) -> dict:
    """A company with FF's order book and none of ours: FF's figures, marked "FF only, not checked"."""
    rev = _revenue_fy(conn, s, ctx, ffp, followed)
    mcap = (metrics.market_cap(conn, s, s["close"]) if followed else None) or \
        (ctx["fund"].get(s["sid"]) or {}).get("mcap_cr") or ffp["mcap_cr"]
    return {
        "sid": s["sid"], "name": s["name"], "nse": s["nse_symbol"], "bse": s["bse_code"], "sector": s["sector"],
        "in_portfolio": bool(s["in_portfolio"]), "in_watchlist": bool(s["in_watchlist"]), "followed": followed,
        "ff_only": True, "order_book_cr": ffp["value_cr"], "as_of": ffp["as_of"], "verified": None, "ours": None,
        "orders_since_cr": won["value_cr"] if won else None, "orders_since_n": won["n"] if won else 0,
        "orders_from": since if won else None, "book_est_cr": None, "updated": ffp["updated"],
        "revenue_cr": rev["value"], "revenue_label": rev["label"],
        "book_to_revenue": round(ffp["value_cr"] / rev["value"], 2) if rev["value"] else ffp["book_to_revenue"],
        "mcap_cr": mcap, "points": 0, "history": ffp["history"],
        "g3": ffp["g3"], "g6": ffp["g6"], "g12": ffp["g12"], "ff": ffp,
        "shown": {"value_cr": ffp["value_cr"], "as_of": ffp["as_of"], "source": "ff", "differs": False,
                  "verdict": "not checked"},
    }


@router.get("/orderbook/{sid}")
def orderbook(sid: str):
    conn = connect()
    try:
        sid = canonical(conn, sid)            # a merged duplicate's old sid (bookmarks, earlier links)
        s = conn.execute("SELECT s.*, t.close FROM stocks s LEFT JOIN technicals t USING(sid) WHERE s.sid=?",
                         (sid,)).fetchone()
        if s is None:
            raise HTTPException(404, f"{sid} is not tracked")
        pts = metrics.ob_points(conn, [sid]).get(sid, [])
        everything = [dict(r) for r in conn.execute(
            "SELECT o.*, d.kind, d.filed_at, d.title AS doc_title, d.url AS doc_url FROM order_book_history o "
            "LEFT JOIN documents d ON d.id=o.doc_id WHERE o.sid=? ORDER BY o.as_of DESC, o.verified DESC", (sid,))]
        used = {(p["as_of"], p.get("doc_id"), p["method"]) for p in pts}
        for e in everything:
            e["quarter"] = metrics.fy_quarter(date.fromisoformat(e["as_of"]))
        rev = metrics.revenue(conn, s)
        ff = _ff_stock(conn, sid, pts)
        return {
            "sid": sid, "name": s["name"], "nse": s["nse_symbol"], "bse": s["bse_code"], "ff": ff,
            "bars": [_point(p) for p in metrics.quarter_bars(pts)],
            "points": [_point(p) for p in pts],
            "all": [{**_point(e), "scope": e["scope"], "used": (e["as_of"], e.get("doc_id"), e["method"]) in used}
                    for e in everything],
            "growth": {str(m): metrics.growth(pts, m) for m in (3, 6, 12)},
            "latest": _point(pts[-1]) if pts else None,
            "revenue": rev,
            "book_to_revenue": round(pts[-1]["value_cr"] / rev["value"], 2) if pts and rev["value"] else None,
        }
    finally:
        conn.close()


def _ff_stock(conn, sid: str, pts: list[dict]) -> dict | None:
    """FF's reading of one company: its latest figure, its series by quarter next to ours (difference and the
    triage verdict), its growth and book ÷ revenue, and the shown figure."""
    ctx = _ff_context(conn)
    v = ctx["by_sid"].get(sid)
    ffp = _ff_part(v)
    if not ffp:
        return None
    ours_q = {b["quarter"]: b for b in metrics.quarter_bars(pts)}
    rows = []
    for p in v["series"]:
        o = ours_q.get(p["quarter"])
        d = None
        verdict = None
        if o:
            from . import ff_orders_validate as fv
            d = round(fv.pct(o["value_cr"], p["value_cr"]), 1)
            chk = ctx["checks"].get((sid, p["as_of"], round(p["value_cr"], 2)))
            verdict = "agree" if abs(d) <= fv.TOL else (chk["verdict"] if chk else "unchecked")
        rows.append({"quarter": p["quarter"], "q_end": p["q_end"], "ff_value_cr": p["value_cr"], "ff_as_of": p["as_of"],
                     "kind": p["kind"], "source_url": p["source_url"], "quote": p["quote"],
                     "ours_value_cr": o["value_cr"] if o else None, "diff_pct": d, "verdict": verdict})
    return {**ffp, "series": rows, "shown": decide(sid, pts[-1] if pts else None, v, ctx)}


# ── individual orders ───────────────────────────────────────────────────────

def _cust_key(c: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (c or "").lower())[:14]


def _same_order_read(r: dict, rows: list[dict]) -> bool:
    """An order's XBRL row next to a PDF read of it: the same company and customer within three days."""
    k = _cust_key(r["customer"])
    if not k:
        return False
    d = date.fromisoformat(r["announced_on"])
    return any(o["sid"] == r["sid"] and o["method"] in PDF_METHODS and o["value_cr"] and _cust_key(o["customer"]) == k
               and abs((date.fromisoformat(o["announced_on"]) - d).days) <= 3 for o in rows)


def _orders(conn, days: int, scope: str, sid: str | None = None, undated: bool = False) -> list[dict]:
    """Orders announced in the window. Undated ones (an order list inside a presentation, dated only by
    the document) are left out of period totals unless `undated`."""
    since = (now_ist().date() - timedelta(days=days)).isoformat()
    args: list = [since]
    where = [f"o.announced_on >= ?", _scope(scope)]
    if not undated:
        where.append("COALESCE(o.dated, 1) = 1")
    if sid:
        where.append("o.sid = ?")
        args.append(sid)
    rows = [dict(r) for r in conn.execute(
        f"SELECT o.*, s.name, s.nse_symbol, s.bse_code, d.kind AS doc_kind, d.title AS doc_title, d.path AS doc_path "
        f"FROM orders o JOIN stocks s ON s.sid=o.sid LEFT JOIN documents d ON d.id=o.doc_id "
        f"WHERE {' AND '.join(where)} ORDER BY o.announced_on, o.id", args)]
    roots = _roots(conn, [r["event_id"] for r in rows])
    for r in rows:
        r["root"] = roots.get(r["event_id"], r["event_id"])      # a copy's rows count as its filing's
    read_events = {r["root"] for r in rows if r["method"] != "filing_text" and r["root"]}
    pdf_events = {r["root"] for r in rows if r["method"] in PDF_METHODS and r["root"]}
    pdf_valued = {r["root"] for r in rows if r["method"] in PDF_METHODS and r["value_cr"] and r["root"]}
    text_row: dict = {}                       # one filing-text row per filing: the one with a value, else the first
    for r in rows:
        if r["method"] == "filing_text" and r["root"]:
            b = text_row.get(r["root"])
            if b is None or (r["value_cr"] and not b["value_cr"]):
                text_row[r["root"]] = r
    kept: list[dict] = []
    for r in rows:
        if r["method"] == "filing_text" and r["root"] in read_events:
            continue                          # the annexure / XBRL / AI read of the same filing replaces the bare text row
        if r["method"] == "filing_text" and r["root"] and text_row[r["root"]] is not r:
            continue                          # the same filing's text on its other copies (NSE .com / .in, BSE, XBRL)
        if r["method"] == "reg30_xbrl" and r["root"] in pdf_events and \
                (r["root"] in pdf_valued or not r["value_cr"]):
            continue                          # the PDF's own read of that order is shown (the XBRL only fills a gap)
        if r["method"] == "reg30_xbrl" and _same_order_read(r, rows):
            continue                          # the same order read from a sibling filing's PDF (an intimation + its letter)
        dup = next((k for k in kept if k["sid"] == r["sid"] and r["value_cr"] and k["value_cr"]
                    and abs(k["value_cr"] - r["value_cr"]) <= 0.01 * k["value_cr"]
                    and abs((date.fromisoformat(r["announced_on"]) - date.fromisoformat(k["announced_on"])).days) <= 120),
                   None)
        if dup:                               # the same order repeated in a later presentation / call
            dup.setdefault("also_in", []).append({"date": r["announced_on"], "link": r["url"], "kind": r["doc_kind"]})
            continue
        kept.append(r)
    return kept


def _order_out(r: dict, rev: dict) -> dict:
    v = r["value_cr"]
    return {
        "id": r["id"], "sid": r["sid"], "name": r["name"], "nse": r["nse_symbol"], "bse": r["bse_code"],
        "date": r["announced_on"], "customer": r["customer"], "order_type": r["order_type"], "value_cr": v,
        "duration_months": r["duration_months"], "annual_value_cr": r["annual_value_cr"],
        "revenue_pct": round(v / rev["value"] * 100, 2) if v and rev["value"] else None,
        "description": r["description"], "quote": r["quote"], "page": r["page"], "verified": r["verified"],
        "method": r["method"], "link": r["url"] or file_link(r.get("doc_path")), "kind": r.get("doc_kind"),
        "dated": r.get("dated", 1) != 0,
        "also_in": r.get("also_in", []),
    }


@router.get("/orders")
def orders_feed(days: int = 180, scope: str = "all", sid: str | None = None, undated: bool = False):
    conn = connect()
    try:
        rows = _orders(conn, days, scope, sid, undated)
        revs: dict[str, dict] = {}
        out = []
        for r in rows:
            if r["sid"] not in revs:
                revs[r["sid"]] = metrics.revenue(conn, conn.execute("SELECT * FROM stocks WHERE sid=?", (r["sid"],)).fetchone())
            out.append(_order_out(r, revs[r["sid"]]))
        out.reverse()                         # newest first
        return {"rows": out, "days": days}
    finally:
        conn.close()


@router.get("/orders/companies")
def orders_by_company(days: int = 180, scope: str = "all"):
    conn = connect()
    try:
        rows = _orders(conn, days, scope)
        by: dict[str, list[dict]] = {}
        for r in rows:
            by.setdefault(r["sid"], []).append(r)
        out = []
        for sid, rs in by.items():
            s = conn.execute("SELECT s.*, t.close FROM stocks s LEFT JOIN technicals t USING(sid) WHERE s.sid=?",
                             (sid,)).fetchone()
            rev = metrics.revenue(conn, s)
            items = [_order_out(r, rev) for r in rs]
            total = round(sum(i["value_cr"] or 0 for i in items), 2)
            out.append({
                "sid": sid, "name": s["name"], "nse": s["nse_symbol"], "bse": s["bse_code"],
                "orders": sorted(items, key=lambda i: i["date"], reverse=True), "count": len(items),
                "valued": sum(1 for i in items if i["value_cr"]), "total_cr": total,
                "revenue_cr": rev["value"], "revenue_label": rev["label"],
                "pct_of_revenue": round(total / rev["value"] * 100, 1) if rev["value"] and total else None,
                "mcap_cr": metrics.market_cap(conn, s, s["close"]),
                "latest": max(i["date"] for i in items),
            })
        out.sort(key=lambda r: -(r["pct_of_revenue"] or 0))
        return {"rows": out, "days": days}
    finally:
        conn.close()


@router.get("/documents")
def documents_list(sid: str | None = None, status: str | None = None, limit: int = 200):
    conn = connect()
    try:
        where, args = ["1=1"], []
        if sid:
            where.append("sid=?")
            args.append(sid)
        if status:
            where.append("status=?")
            args.append(status)
        rows = [dict(r) for r in conn.execute(
            f"SELECT id, sid, kind, origin, url, path, title, filed_at, period, pages, status, backfill, est_tokens, "
            f"tokens_in, tokens_out, error FROM documents WHERE {' AND '.join(where)} "
            f"ORDER BY filed_at DESC LIMIT ?", (*args, limit))]
        for r in rows:
            r["link"] = r["url"] or file_link(r["path"])
        return {"rows": rows}
    finally:
        conn.close()


@router.get("/doc/{doc_id}")
def doc(doc_id: int):
    conn = connect()
    try:
        d = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if d is None:
            raise HTTPException(404, "no such document")
        facts = {
            "order_book": [dict(r) for r in conn.execute("SELECT * FROM order_book_history WHERE doc_id=?", (doc_id,))],
            "orders": [dict(r) for r in conn.execute("SELECT * FROM orders WHERE doc_id=?", (doc_id,))],
            "guidance": [dict(r) for r in conn.execute("SELECT * FROM guidance WHERE doc_id=?", (doc_id,))],
            "facts": [dict(r) for r in conn.execute("SELECT * FROM doc_facts WHERE doc_id=?", (doc_id,))],
        }
        out = dict(d)
        out["hits"] = json.loads(d["hits"] or "{}")
        out["link"] = d["url"] or file_link(d["path"])
        return {"document": out, **facts}
    finally:
        conn.close()


# ── forward estimates & score ───────────────────────────────────────────────

@router.get("/scores")
def scores(scope: str = "all"):
    from . import score
    from .config import load_settings

    conn = connect()
    try:
        rows = score.compute_all(conn, load_settings(), _scope(scope).replace("s.", "s."))
        for r in rows:
            r.pop("components", None)
        return {"rows": rows, "as_of": now_ist().isoformat(timespec="seconds")}
    finally:
        conn.close()


@router.get("/score/{sid}")
def score_one(sid: str):
    from . import score
    from .config import load_settings

    conn = connect()
    try:
        sid = canonical(conn, sid)
        s = conn.execute("SELECT s.*, t.close, t.phase, t.dma200, t.dma40 FROM stocks s LEFT JOIN technicals t USING(sid) "
                         "WHERE s.sid=?", (sid,)).fetchone()
        if s is None:
            raise HTTPException(404, f"{sid} is not tracked")
        pts = metrics.ob_points(conn, [sid]).get(sid, [])
        out = score.score_stock(conn, s, load_settings(), pts)
        for g in out["guidance"]:
            g["link"] = g.get("url") or file_link(g.get("path"))
        out["weights"] = load_settings()["score"]
        return out
    finally:
        conn.close()


# ── company notes ───────────────────────────────────────────────────────────

@router.get("/notes/companies")
def notes_companies(scope: str = "all"):
    from . import company_notes

    conn = connect()
    try:
        rows = company_notes.listing(conn, _scope(scope))
        pending = conn.execute(
            f"SELECT COUNT(*) FROM stocks s WHERE {_scope(scope)} AND s.folder IS NOT NULL AND NOT EXISTS "
            f"(SELECT 1 FROM company_notes n WHERE n.sid=s.sid AND n.source='reports') AND NOT EXISTS "
            f"(SELECT 1 FROM kv WHERE k='notesbf_skip:' || s.sid)").fetchone()[0]
        return {"rows": rows, "pending_backfill": pending}
    finally:
        conn.close()


@router.get("/notes/company/{sid}")
def notes_company(sid: str):
    from . import company_notes

    conn = connect()
    try:
        sid = canonical(conn, sid)
        s = conn.execute("SELECT sid, name, sector, nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
        if s is None:
            raise HTTPException(404, f"{sid} is not tracked")
        out = company_notes.company(conn, sid)
        out.update(name=s["name"], sector=s["sector"], nse=s["nse_symbol"], bse=s["bse_code"])
        out["mentions"] = [dict(r) for r in conn.execute(
            "SELECT m.stance, m.text, n.title, n.d, n.source_url FROM note_mentions m JOIN notes n ON n.id=m.note_id "
            "WHERE m.sid=? ORDER BY n.d DESC LIMIT 10", (sid,))]
        return out
    finally:
        conn.close()
