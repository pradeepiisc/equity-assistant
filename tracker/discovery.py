"""
Discovery universe (since 31 Dec 2026): companies outside the portfolio / watchlist / notes, followed for discovery
and screening only. They live in `stocks` like every other company, tagged `in_discovery=1`. A row the discovery
added (`added_by='discovery'`) that is not followed (no holding, not watched, not in notes, not recently exited) is
*discovery-only*, and the tracker keeps it light:

  - feeds do not match its filings, so it raises no events and no alerts (`feeds.Matcher`); this module reads its
    order filings itself (`orders_from_feed`): the PDF goes to the documents pipeline as an order-win read (SEBI's
    annexure first, the AI only when the annexure has no value), the XBRL is read here (no LLM);
  - a results filing or investor presentation is queued only for an order-book company, for its order book;
  - no technicals and no price history (`technicals.update_all`, `prices.tracked_keys`, the price back-fill skip it).

Following the company (watchlist, a note, a buy) lifts every limit at once: the sql below stops matching it.

Sources: FF Order Tracking's companies (ff_orders.py) and, our own way, any company whose order-win filing arrives
in the market-wide announcement feed — so a new company joins without FF.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, timedelta

from .util import now_ist

# a stocks row that is in the tracker only for discovery (alias "s." where a query names the table so)
ONLY_SQL = ("({p}added_by IS 'discovery' AND COALESCE({p}in_portfolio,0)=0 AND COALESCE({p}in_watchlist,0)=0 "
            "AND COALESCE({p}in_notes,0)=0 AND {p}exited_on IS NULL)")


def only_sql(alias: str = "") -> str:
    return ONLY_SQL.format(p=f"{alias}." if alias else "")


def not_only_sql(alias: str = "") -> str:
    return f"NOT {only_sql(alias)}"


def ensure(conn: sqlite3.Connection) -> None:
    for stmt in ("ALTER TABLE stocks ADD COLUMN in_discovery INTEGER DEFAULT 0",
                 "ALTER TABLE stocks ADD COLUMN added_by TEXT"):
        try:
            conn.execute(stmt)
        except sqlite3.OperationalError:
            pass
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS discovery_sources (
        sid TEXT NOT NULL, source TEXT NOT NULL, first_seen TEXT, last_seen TEXT, PRIMARY KEY (sid, source));
    """)


def only_sids(conn: sqlite3.Connection) -> set[str]:
    ensure(conn)
    return {r[0] for r in conn.execute(f"SELECT sid FROM stocks WHERE {only_sql()}")}


def add(conn: sqlite3.Connection, items: list[dict], source: str) -> dict:
    """Companies → stocks rows tagged in_discovery (new rows get added_by='discovery'). Each item has any of
    nse, bse, isin, name. Returns {added, tagged, sids: {key: sid}, unresolved: [names]}."""
    from . import universe

    ensure(conn)
    stamp = now_ist().isoformat(timespec="seconds")
    out = {"added": 0, "tagged": 0, "sids": {}, "unresolved": []}
    for it in items:
        key = it.get("key") or it.get("nse") or it.get("bse") or it.get("isin") or it.get("name")
        res = None
        for kw in ({"isin": it.get("isin")}, {"symbol": it.get("nse")}, {"bse_code": it.get("bse")},
                   {"name": it.get("name")}):
            if any(kw.values()):
                try:
                    res = universe.resolve(conn, **{k: str(v) for k, v in kw.items()})
                except Exception:
                    res = None
                if res:
                    break
        if not res:
            out["unresolved"].append(it.get("name") or key)
            continue
        sid = _existing(conn, res)
        if sid is None:
            sid = universe.upsert_stock(conn, res, added_by="discovery", in_discovery=1)
            out["added"] += 1
        elif not conn.execute("SELECT in_discovery FROM stocks WHERE sid=?", (sid,)).fetchone()[0]:
            conn.execute("UPDATE stocks SET in_discovery=1 WHERE sid=?", (sid,))
            out["tagged"] += 1
        conn.execute("INSERT INTO discovery_sources(sid, source, first_seen, last_seen) VALUES(?,?,?,?) "
                     "ON CONFLICT(sid, source) DO UPDATE SET last_seen=excluded.last_seen", (sid, source, stamp, stamp))
        out["sids"][key] = sid
    return out


def _existing(conn: sqlite3.Connection, res: dict) -> str | None:
    """The stocks row this company already has (by sid, ISIN issuer, NSE symbol or BSE code), else None."""
    from .identity import canonical, issuer
    sid = canonical(conn, res["sid"])
    r = conn.execute("SELECT sid FROM stocks WHERE sid=?", (sid,)).fetchone()
    if r:
        return r[0]
    iss = issuer(res.get("isin"))
    r = conn.execute("SELECT sid FROM stocks WHERE (? IS NOT NULL AND substr(isin,1,9)=?) OR (? IS NOT NULL AND bse_code=?) "
                     "OR (? IS NOT NULL AND nse_symbol=?) LIMIT 1",
                     (iss, iss, res.get("bse_code"), res.get("bse_code"), res.get("nse_symbol"), res.get("nse_symbol"))).fetchone()
    return r[0] if r else None


def order_book_sids(conn: sqlite3.Connection) -> set[str]:
    """Discovery-only companies that run on an order book (FF lists one, or we read one): their results and
    presentations are worth a read for the book."""
    ensure(conn)
    only = only_sids(conn)
    ob = {r[0] for r in conn.execute("SELECT DISTINCT sid FROM order_book_history WHERE sid IS NOT NULL")}
    try:
        ob |= {r[0] for r in conn.execute("SELECT DISTINCT sid FROM ff_ot_points WHERE sid IS NOT NULL")}
    except sqlite3.OperationalError:
        pass
    return only & ob


# ── our own reading of the market-wide feed ─────────────────────────────────

ORDER_SUBJECT = re.compile(r"bagging/receiving of orders|receipt of (?:an? )?order|order (?:win|received|inflow)|"
                           r"(?:bags?|bagged|secures?|secured|receives?|received|wins?|won)\b[^|]{0,80}\b(?:orders?|contracts?|"
                           r"lo[ai]s?|letters? of (?:award|intent)|work orders?|purchase orders?)", re.I)
BOOK_KIND = (("presentation", re.compile(r"investor presentation|analysts?/institutional investor meet.*presentation|"
                                         r"earnings presentation|presentation", re.I)),
             ("results", re.compile(r"financial results|outcome of board meeting.*results|integrated filing", re.I)))


def _is_order(subject: str, description: str) -> bool:
    return bool(ORDER_SUBJECT.search(f"{subject or ''} {description or ''}"))


def _book_kind(subject: str, description: str) -> str | None:
    blob = f"{subject or ''} {description or ''}"
    if re.search(r"transcript|audio|recording|newspaper|intimation of|schedule of", blob, re.I):
        return None
    for kind, rx in BOOK_KIND:
        if rx.search(blob):
            return kind
    return None


def orders_from_feed(conn: sqlite3.Connection, settings: dict, http=None, since_days: int = 7, add_new: bool = True,
                     xbrl_limit: int = 20, deadline=lambda: True) -> dict:
    """Market-wide announcements the feeds did not match (feed_items.sid IS NULL) → for discovery-only companies,
    and (add_new) for any listed company filing an order win: the company joins the discovery universe, its order
    PDF is queued for the documents pipeline, its REG30 XBRL is read here. Results / presentations of order-book
    discovery companies are queued for their order book."""
    from . import documents, refdata

    ensure(conn)
    since = (now_ist() - timedelta(days=since_days)).isoformat(timespec="seconds")
    rows = conn.execute(
        "SELECT * FROM feed_items WHERE sid IS NULL AND feed IN ('announcements','bse_announcements') AND ts >= ? "
        "AND isin IS NOT NULL AND isin != '' AND url IS NOT NULL ORDER BY ts", (since,)).fetchall()
    only = {r["isin"]: r["sid"] for r in conn.execute(f"SELECT sid, isin FROM stocks WHERE {only_sql()} AND isin IS NOT NULL")}
    followed_isins = {r[0] for r in conn.execute(f"SELECT isin FROM stocks WHERE {not_only_sql()} AND isin IS NOT NULL")}
    ob = order_book_sids(conn)
    out = {"seen": len(rows), "new_companies": 0, "queued_orders": 0, "queued_books": 0, "xbrl": 0}
    for f in rows:
        isin = f["isin"]
        if isin in followed_isins:
            continue                         # a followed company's filing: the feeds' own job
        is_order = _is_order(f["subject"], f["description"])
        sid = only.get(isin)
        if sid is None and is_order and add_new and refdata.by_isin(conn, isin):
            res = add(conn, [{"isin": isin, "name": f["company"]}], "order_filing")
            sid = res["sids"].get(isin)
            if sid:
                only[isin] = sid
                out["new_companies"] += res["added"]
        if sid is None:
            continue
        url = f["url"]
        if is_order and url.lower().endswith(".pdf"):
            out["queued_orders"] += 1 if documents._insert(
                conn, ukey=url, sid=sid, kind="order_win", origin="bse" if f["feed"] == "bse_announcements" else "nse",
                url=url, title=(f["description"] or "").split("|SUBJECT")[0][:300], filed_at=f["ts"],
                period=documents.quarter_before(date.fromisoformat(f["ts"][:10])), priority=95, backfill=0) else 0
        elif is_order and "/xbrl/REG30_PARA_B" in url and xbrl_limit > 0 and http is not None and deadline():
            xbrl_limit -= 1
            out["xbrl"] += _xbrl_order(conn, http, settings, sid, f)
        elif sid in ob:
            kind = _book_kind(f["subject"], f["description"])
            if kind and url.lower().endswith(".pdf"):
                out["queued_books"] += 1 if documents._insert(
                    conn, ukey=url, sid=sid, kind=kind, origin="bse" if f["feed"] == "bse_announcements" else "nse",
                    url=url, title=(f["description"] or "").split("|SUBJECT")[0][:300], filed_at=f["ts"],
                    period=documents.quarter_before(date.fromisoformat(f["ts"][:10])), priority=60, backfill=0) else 0
    return out


def _xbrl_order(conn: sqlite3.Connection, http, settings: dict, sid: str, f: sqlite3.Row) -> int:
    """One REG30_PARA_B XBRL → an orders row (method reg30_xbrl), once per URL."""
    from . import reg30
    key = f"disc_x:{f['url']}"
    if conn.execute("SELECT 1 FROM kv WHERE k=?", (key,)).fetchone():
        return 0
    conn.commit()                        # never hold the write lock across a network call
    try:
        r = http.get(f["url"])
        facts = reg30.xbrl_order(r.content, settings["orders"]["usd_inr"]) if r.status_code == 200 else None
    except Exception:
        return 0
    stamp = now_ist().isoformat(timespec="seconds")
    conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)", (key, json.dumps({"ok": bool(facts)}), stamp))
    if not facts or facts.get("value_cr") is None:
        return 0
    from .documents import store_order_facts
    store_order_facts(conn, sid, None, facts, doc_id=None, url=f["url"], announced_on=facts.get("date") or f["ts"][:10],
                      method="reg30_xbrl", settle=False)
    return 1
