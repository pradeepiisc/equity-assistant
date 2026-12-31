"""
NSE corporate-filing RSS feeds (https://www.nseindia.com/rss-feed) → events.

The feeds are rolling windows (20–60 latest items), so they are polled every few
minutes; every item is stored once (feed_items) and items for tracked stocks become
events. BSE-only stocks are not covered by these feeds.

A rolling window loses whatever was filed while the laptop slept or the server was off,
and can overflow in a results-season burst. `catch_up` therefore reads NSE's own
date-range APIs (announcements and integrated results filings, main board and SME) from
the last sync to now — every `catch_up_every_min`, and on the first tick after a gap.
An item is stored once whichever path sees it first (matched by its attachment URL).
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from . import classify
from .db import add_event, kv_get, kv_set
from .util import IST, Http, norm_name, now_ist, to_float

BASE = "https://nsearchives.nseindia.com/content/RSS/"
FEEDS = {
    "announcements": "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
    "bse_announcements": "https://www.bseindia.com/data/xml/announcements.aspx",
    "bse_corp_action": "https://www.bseindia.com/data/XML/CorpActionFeed.aspx",
    "sast29": "https://nsearchives.nseindia.com/content/RSS/Sast_Regulation29.xml",
    "sast31": "https://nsearchives.nseindia.com/content/RSS/Sast_Regulation31.xml",
    "encumbrance": "https://nsearchives.nseindia.com/content/RSS/Sast_ReasonForEncumbrance.xml",
    "insider": "https://nsearchives.nseindia.com/content/RSS/InsiderTrading.xml",
    "shareholding": "https://nsearchives.nseindia.com/content/RSS/Shareholding_Pattern.xml",
    "board": "https://nsearchives.nseindia.com/content/RSS/Board_Meetings.xml",
    "results": "https://nsearchives.nseindia.com/content/RSS/Integrated_Filing_Financials.xml",
    "corp_action": "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml",
}
_DATE_FORMATS = ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%d-%b-%Y")   # also NSE/BSE stamps


def parse_ts(s: str) -> str:
    s = (s or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s.title() if "%b" in fmt else s, fmt).replace(tzinfo=IST).isoformat()
        except ValueError:
            continue
    return now_ist().isoformat(timespec="seconds")


def fix_link(link: str) -> str:
    """NSE's RSS sometimes drops the '/corporate/' path ('…nseindia.comSYMBOL_…pdf'): put it back. The archive's .in host
    (the date-range APIs) is the same file as .com (the RSS): one spelling, so one filing is one feed item."""
    link = re.sub(r"^https://nsearchives\.nseindia\.in/", "https://nsearchives.nseindia.com/", (link or "").strip())
    return re.sub(r"^(https://nsearchives\.nseindia\.com)(?=[^/])", r"\1/corporate/", link)


def parse_rss(content: bytes) -> list[dict]:
    root = ET.fromstring(content)
    items = []
    for it in root.iter("item"):
        items.append({
            "title": (it.findtext("title") or "").strip(),
            "link": fix_link((it.findtext("link") or "").strip()),
            "description": (it.findtext("description") or "").strip(),
            "pubDate": (it.findtext("pubDate") or "").strip(),
            "scripcode": (it.findtext("scripcode") or "").strip(),
        })
    return items


class Matcher:
    """Maps a filing's company name / link / text / scripcode to a tracked stock."""

    def __init__(self, conn: sqlite3.Connection):
        self.by_norm: dict[str, sqlite3.Row] = {}
        self.by_code: dict[str, sqlite3.Row] = {}
        for r in conn.execute("SELECT * FROM refdata WHERE exch='NSE'"):
            self.by_norm.setdefault(r["norm_name"], r)
            self.by_code[r["code"]] = r
        for r in conn.execute("SELECT * FROM refdata WHERE exch='BSE'"):
            self.by_norm.setdefault(r["norm_name"], r)
            self.by_code[r["code"]] = r
        # members last (in_portfolio / in_watchlist): the last row wins a shared key, so a stray row never does
        # discovery-only companies are left out: no events for them (discovery.orders_from_feed reads their orders)
        from .discovery import not_only_sql
        rows = conn.execute(f"SELECT * FROM stocks WHERE {not_only_sql()} "
                            "ORDER BY (in_portfolio OR in_watchlist OR in_notes), added_at").fetchall()
        self.tracked = {r["isin"]: r for r in rows if r["isin"]}
        self.tracked_bse = {r["bse_code"]: r for r in rows if r["bse_code"]}
        self.tracked_norm = {norm_name(r["name"]): r for r in self.tracked.values() if r["name"]}
        # the same issuer under an older / newer ISIN (a split or face-value change), and retired identifiers
        from .identity import issuer
        from .identity import ambiguous_issuers
        amb = ambiguous_issuers(conn)
        self.tracked_issuer = {issuer(r["isin"]): r for r in rows if issuer(r["isin"]) and issuer(r["isin"]) not in amb}
        by_sid = {r["sid"]: r for r in rows}
        try:
            for a in conn.execute("SELECT alias, sid, kind FROM stock_aliases"):
                st = by_sid.get(a["sid"])
                if st is None:
                    continue
                if a["kind"] == "isin":
                    self.tracked.setdefault(a["alias"], st)
                elif str(a["alias"]).isdigit():
                    self.tracked_bse.setdefault(a["alias"], st)
        except sqlite3.OperationalError:
            pass

    def _by_isin(self, isin: str | None):
        from .identity import issuer
        return self.tracked.get(isin) or (self.tracked_issuer.get(issuer(isin)) if issuer(isin) else None)

    def match(self, title: str, link: str, description: str, scripcode: str = "") -> tuple[sqlite3.Row | None, sqlite3.Row | None]:
        """(refdata row, tracked stock row) — either may be None."""
        if scripcode:
            ref = self.by_code.get(scripcode)
            stock = self.tracked_bse.get(scripcode) or (self._by_isin(ref["isin"]) if ref is not None else None)
            if stock is not None:
                return ref, stock
        bm = re.search(r"\((\d{6})\)", title)
        if bm:
            code = bm.group(1)
            ref = self.by_code.get(code)
            stock = self.tracked_bse.get(code) or (self._by_isin(ref["isin"]) if ref is not None else None)
            if stock is not None:
                return ref, stock
        company = re.split(r"\s+-\s+Ex-Date", title)[0].strip()
        ref = self.by_norm.get(norm_name(company))
        if ref is None:
            m = re.search(r"\((?:NSE|NSE Emerge|NSE SME)\s*:\s*([A-Z0-9&\-]+)\)", description)
            if m:
                ref = self.by_code.get(m.group(1))
        if ref is None and link:
            token = link.rsplit("/", 1)[-1].split("_", 1)[0].upper()
            ref = self.by_code.get(token)
        stock = self._by_isin(ref["isin"]) if ref is not None else None
        if stock is None and ref is None:
            # by name only when the exchange master doesn't know the company
            stock = self.tracked_norm.get(norm_name(company))
        return ref, stock


def _guid(feed: str, it: dict) -> str:
    raw = "|".join((feed, it["title"], it["link"], it["description"], it["pubDate"]))
    return hashlib.sha1(raw.encode()).hexdigest()


def _event_for(feed: str, it: dict, stock: sqlite3.Row, settings: dict) -> dict:
    """Event fields for one feed item of a tracked stock."""
    desc = it["description"]
    orders = settings["orders"]
    if feed in ("announcements", "bse_announcements"):
        c = classify.classify_announcement(desc, sales_ttm_cr=stock["sales_ttm_cr"],
                                           high_pct=orders["high_pct_of_revenue"], usd_inr=orders["usd_inr"])
        text, subject = classify.split_subject(desc)
        return {"kind": "filing", "type": c.type, "severity": c.severity, "title": c.label,
                "detail": text or subject, "value_cr": c.value_cr, "data": c.data}
    if feed == "sast29":
        who = desc.split(":", 1)[-1].strip()
        return {"kind": "sast", "type": "sast_reg29", "severity": "high",
                "title": f"Substantial stake change (SAST Reg 29): {who}",
                "detail": "Acquirer/seller crossed a 5% threshold or moved ≥2% — see filing for direction.",
                "data": {"party": who}}
    if feed == "sast31":
        who = desc.split(":", 1)[-1].strip()
        return {"kind": "pledge", "type": "pledge_reg31", "severity": "high",
                "title": f"Promoter encumbrance disclosure (Reg 31): {who}",
                "detail": "Creation, invocation or release of pledge/encumbrance — see filing.",
                "data": {"party": who}}
    if feed == "encumbrance":
        who = desc.split(":", 1)[-1].strip()
        return {"kind": "pledge", "type": "pledge_reason", "severity": "medium",
                "title": f"Reason for encumbrance disclosed: {who}", "detail": desc, "data": {"party": who}}
    if feed == "insider":
        return {"kind": "insider", "type": "insider_trade", "severity": "high",
                "title": "Insider trading disclosure (PIT)", "detail": desc, "data": {}}
    if feed == "shareholding":
        return {"kind": "shareholding", "type": "shp_filed", "severity": "low",
                "title": "Shareholding pattern filed", "detail": desc, "data": _shp_fields(desc)}
    if feed == "board":
        c = classify.classify_announcement(desc + " |SUBJECT: Board Meeting Intimation", sales_ttm_cr=None,
                                           high_pct=orders["high_pct_of_revenue"], usd_inr=orders["usd_inr"])
        return {"kind": "filing", "type": "board_meeting", "severity": c.severity, "title": c.label,
                "detail": desc.split("|")[0].strip(), "data": c.data}
    if feed == "results":
        return {"kind": "filing", "type": "results", "severity": "medium", "title": "Results filed",
                "detail": desc.replace("|", " · "), "data": {}}
    if feed in ("corp_action", "bse_corp_action"):
        purpose = re.search(r"PURPOSE:([^|]+)", desc)
        p = purpose.group(1).strip() if purpose else desc
        big = bool(re.search(r"bonus|split|sub-?division|buy\s*-?back|rights", p, re.I))
        ex = re.search(r"Ex-Date:\s*([0-9A-Za-z\-]+)", it["title"])
        return {"kind": "filing", "type": "corporate_action", "severity": "medium" if big else "low",
                "title": f"{p.title()}{' · ex ' + ex.group(1) if ex else ''}", "detail": desc.replace("|", " · "),
                "data": {"ex_date": ex.group(1) if ex else None, "purpose": p}}
    return {"kind": "filing", "type": feed, "severity": "low", "title": feed, "detail": desc, "data": {}}


def _goes_to_ai(feed: str, ev: dict, it: dict, settings: dict) -> bool:
    docs = settings.get("documents", {})
    return (feed in ("announcements", "bse_announcements") and docs.get("enabled", True) and settings.get("llm", {}).get("enabled", True)
            and ev["type"] in set(docs.get("kinds") or []) and (it.get("link") or "").lower().endswith(".pdf"))


def _shp_fields(desc: str) -> dict:
    out = {}
    for key, name in (("AS ON DATE", "as_on"), ("PR_AND_PRGRP", "promoters"), ("PUBLIC_VAL", "public")):
        m = re.search(re.escape(key) + r"\s*:\s*([^|]+)", desc)
        if m:
            v = m.group(1).strip()
            out[name] = v if name == "as_on" else to_float(v)
    return out


def _record_shareholding(conn: sqlite3.Connection, sid: str, fields: dict) -> None:
    if fields.get("promoters") is None or not fields.get("as_on"):
        return
    try:
        qdate = datetime.strptime(fields["as_on"].title(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return
    conn.execute(
        "INSERT INTO shareholding(sid, qdate, quarter, promoters, public, source) VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(sid, qdate) DO UPDATE SET promoters=COALESCE(shareholding.promoters, excluded.promoters), "
        "public=COALESCE(shareholding.public, excluded.public)",
        (sid, qdate, None, fields["promoters"], fields.get("public"), "nse_rss"),
    )


# ── one filing, one event ────────────────────────────────────────────────────
# A company files the same announcement on NSE (PDF), on BSE (PDF) and as NSE's machine-readable XBRL twin; each
# arrives as its own feed item. E2E's ₹136 Cr order (28 Nov 2026) became four events, three inbox alerts and four
# value-less order rows. The first copy to arrive is the event; the others are attached to it as copies — no alert,
# no order row, no second AI read — and their links are kept on the event.

_GENERIC = {"update"}
_XBRL = re.compile(r"/xbrl/.*\.xml$", re.I)


def _compatible(a: str, b: str) -> bool:
    return a == b or a in _GENERIC or b in _GENERIC


def root_event(conn: sqlite3.Connection, event_id: int | None) -> int | None:
    """The primary a copy belongs to (following copy_of to the end; a cycle stops at the first repeat)."""
    seen: set[int] = set()
    cur = event_id
    while cur is not None and cur not in seen:
        seen.add(cur)
        r = conn.execute("SELECT data FROM events WHERE id=?", (cur,)).fetchone()
        nxt = (json.loads(r["data"] or "{}") or {}).get("copy_of") if r is not None and r["data"] else None
        if nxt is None:
            return cur
        cur = nxt
    return cur


def primary_for(conn: sqlite3.Connection, sid: str, feed: str, etype: str, ts: str, link: str) -> sqlite3.Row | None:
    """The event this feed item is a copy of: the NSE PDF of the same filing on BSE (±15 minutes, a compatible type —
    BSE's own items often carry no subject, so its 'update' pairs with NSE's order win), or — for an NSE XBRL twin —
    the latest NSE PDF of the same type filed before it on the same day (an XBRL follows its PDF; never yesterday's
    filing, never a BSE copy)."""
    from datetime import timedelta
    if etype in ("results", "board_meeting", "corporate_action", "shp_filed", "insider_trade"):
        return None                       # handled by their own pipelines (results.py, holders.py …)
    t = datetime.fromisoformat(ts)
    xbrl = bool(_XBRL.search(link or ""))
    if xbrl:
        lo, hi = t.replace(hour=0, minute=0, second=0), t + timedelta(minutes=10)
    elif feed == "bse_announcements":
        lo, hi = t - timedelta(minutes=15), t + timedelta(minutes=15)
    else:
        return None                       # an NSE PDF is a primary (its BSE / XBRL copies attach to it)
    rows = conn.execute(
        "SELECT * FROM events WHERE sid=? AND kind='filing' AND ts BETWEEN ? AND ? AND dedupe LIKE 'feed:announcements:%' "
        "AND (data IS NULL OR data NOT LIKE '%\"copy_of\"%') ORDER BY ts",
        (sid, lo.isoformat(), hi.isoformat())).fetchall()
    best = None
    for r in rows:
        if _XBRL.search(r["url"] or ""):
            continue
        if xbrl:
            if r["type"] != etype:
                continue
            # the latest PDF before the XBRL, one that has no XBRL copy yet first
            has_x = bool(r["data"] and '"copies"' in r["data"] and "/xbrl/" in r["data"])
            key = (not has_x, r["ts"])
            if best is None or key > best[0]:
                best = (key, r)
        else:
            if not _compatible(r["type"], etype):
                continue
            d = abs(datetime.fromisoformat(r["ts"]) - t)
            if best is None or d < best[0]:
                best = (d, r)
    best = best[1] if best else None
    if best is not None and feed == "bse_announcements" and \
            conn.execute("SELECT 1 FROM events WHERE data LIKE ? AND dedupe LIKE 'feed:bse_announcements:%' LIMIT 1",
                         (f'%"copy_of": {best["id"]}%',)).fetchone():
        return None                       # that NSE filing already has its BSE copy: this is another filing
    return best


def mark_copy(conn: sqlite3.Connection, copy_id: int, primary_id: int) -> None:
    """Attach event `copy_id` to the root of `primary_id`: no alert of its own (an unread one is dropped), its link on
    the primary. Copies of the copy move to the root too, so there is never a chain or a cycle."""
    root = root_event(conn, primary_id)
    if root is None or root == copy_id or root_event(conn, copy_id) != copy_id and root_event(conn, copy_id) == root:
        return
    c = conn.execute("SELECT * FROM events WHERE id=?", (copy_id,)).fetchone()
    p = conn.execute("SELECT * FROM events WHERE id=?", (root,)).fetchone()
    if c is None or p is None or c["sid"] != p["sid"]:
        return                            # never one company's filing as a copy of another's
    cd = json.loads(c["data"] or "{}") if c["data"] else {}
    cd.pop("pending_ai", None)
    cd.pop("sev0", None)
    cd["copy_of"] = root
    moved = cd.pop("copies", None) or []
    conn.execute("UPDATE events SET severity='info', data=? WHERE id=?", (json.dumps(cd, default=str), copy_id))
    conn.execute("DELETE FROM alerts WHERE event_id=? AND read_at IS NULL AND pushed_at IS NULL", (copy_id,))
    pd = json.loads(p["data"] or "{}") if p["data"] else {}
    copies = [x for x in pd.get("copies") or [] if x.get("id") != copy_id]
    copies.append({"id": copy_id, "url": c["url"], "source": c["source"], "ts": c["ts"]})
    for m in moved:                       # the copy's own copies now point at the root
        if m.get("id") in (root, copy_id):
            continue
        r = conn.execute("SELECT data FROM events WHERE id=?", (m["id"],)).fetchone()
        if r is not None:
            md = json.loads(r["data"] or "{}") if r["data"] else {}
            md["copy_of"] = root
            conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(md, default=str), m["id"]))
            copies = [x for x in copies if x.get("id") != m["id"]] + [m]
    pd["copies"] = copies
    conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(pd, default=str), root))
    if c["value_cr"] is not None and p["value_cr"] is None and c["type"] == p["type"]:
        conn.execute("UPDATE events SET value_cr=? WHERE id=?", (c["value_cr"], root))
    # an order row made from the copy's text belongs to the primary (one order, not one per copy)
    conn.execute("DELETE FROM orders WHERE event_id=? AND method='filing_text'", (copy_id,))


def _attach_copies(conn: sqlite3.Connection, sid: str, feed: str, ev_id: int, etype: str, ts: str, link: str) -> None:
    """A new event and the copies around it: it may be a copy itself, or the NSE PDF an earlier copy belongs to (a BSE
    filing seconds ahead of NSE's, an XBRL twin ingested before its PDF in the same poll)."""
    from datetime import timedelta
    p = primary_for(conn, sid, feed, etype, ts, link)
    if p is not None and p["id"] != ev_id:
        mark_copy(conn, ev_id, p["id"])
        return
    if feed != "announcements" or _XBRL.search(link or ""):
        return
    if etype in ("results", "board_meeting", "corporate_action"):
        return
    t = datetime.fromisoformat(ts)
    day_end = t.replace(hour=23, minute=59, second=59)
    for r in conn.execute(
            "SELECT * FROM events WHERE sid=? AND kind='filing' AND id != ? AND ts BETWEEN ? AND ? "
            "AND (data IS NULL OR data NOT LIKE '%\"copy_of\"%')",
            (sid, ev_id, (t - timedelta(minutes=15)).isoformat(), day_end.isoformat())).fetchall():
        r_feed = r["dedupe"].split(":")[1] if (r["dedupe"] or "").startswith("feed:") else ""
        near = abs(datetime.fromisoformat(r["ts"]) - t) <= timedelta(minutes=15)
        if r_feed == "bse_announcements" and near and _compatible(r["type"], etype):
            mark_copy(conn, r["id"], ev_id)
        elif r_feed == "announcements" and _XBRL.search(r["url"] or "") and r["type"] == etype and \
                datetime.fromisoformat(r["ts"]) >= t - timedelta(minutes=10):
            mark_copy(conn, r["id"], ev_id)   # its XBRL twin, ingested first


def _ingest(conn: sqlite3.Connection, feed: str, it: dict, matcher: Matcher, settings: dict, stamp: str,
            source: str) -> tuple[bool, bool]:
    """Store one feed item (once) and turn it into an event when it belongs to a tracked stock → (new, tracked)."""
    raw_link = it["link"]
    it = {**it, "link": fix_link(it["link"])}
    guid = _guid(feed, it)
    scrip = it.get("scripcode", "")
    seen = conn.execute("SELECT guid, sid FROM feed_items WHERE feed=? AND guid=?", (feed, guid)).fetchone() or \
        (conn.execute("SELECT guid, sid FROM feed_items WHERE feed=? AND url IN (?, ?)", (feed, it["link"], raw_link)).fetchone()
         if it["link"] else None)   # the same filing, already seen by the other path (RSS ↔ API, .com ↔ .in)
    if seen is not None:
        if seen["sid"] is not None and (feed not in ("announcements", "bse_announcements") or conn.execute(
                "SELECT 1 FROM events WHERE dedupe=?", (f"feed:{feed}:{seen['guid']}",)).fetchone()):
            return False, False
        # stored while the company wasn't tracked: if it is now (added to the watchlist), it becomes an event
        ref, stock = matcher.match(it["title"], it["link"], it["description"], scripcode=scrip)
        if stock is None:
            return False, False
        conn.execute("UPDATE feed_items SET sid=? WHERE feed=? AND guid=?", (stock["sid"], feed, seen["guid"]))
        guid = seen["guid"]
        ts = parse_ts(it["pubDate"])
        ev = _event_for(feed, it, stock, settings)
        if _goes_to_ai(feed, ev, it, settings):
            ev["data"] = {**(ev.get("data") or {}), "sev0": ev["severity"], "pending_ai": True}
            ev["severity"] = "low"
        elif feed == "results":
            ev["severity"] = "low"
        eid = add_event(conn, sid=stock["sid"], ts=ts, kind=ev["kind"], type=ev["type"], severity=ev["severity"],
                        title=ev["title"], detail=ev.get("detail", ""), value_cr=ev.get("value_cr"),
                        url=it["link"], source=source, data=ev.get("data"), dedupe=f"feed:{feed}:{guid}")
        if eid and ev["kind"] == "filing":
            _attach_copies(conn, stock["sid"], feed, eid, ev["type"], ts, it["link"])
        return False, True
    ref, stock = matcher.match(it["title"], it["link"], it["description"], scripcode=scrip)
    ts = parse_ts(it["pubDate"])
    text, subject = classify.split_subject(it["description"])
    conn.execute(
        "INSERT INTO feed_items(feed, guid, ts, company, isin, sid, subject, description, url, "
        "category, fetched_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (feed, guid, ts, it["title"], ref["isin"] if ref is not None else None,
         stock["sid"] if stock is not None else None, subject, it["description"], it["link"],
         None, stamp),
    )
    if stock is None:
        return True, False
    ev = _event_for(feed, it, stock, settings)
    if feed == "shareholding":
        _record_shareholding(conn, stock["sid"], ev["data"])
    if _goes_to_ai(feed, ev, it, settings):
        # the AI read (documents.py → extract.py) finishes this event with a summary and its real
        # severity, so the inbox gets one informative alert instead of a bare "Results filed" first
        ev["data"] = {**(ev.get("data") or {}), "sev0": ev["severity"], "pending_ai": True}
        ev["severity"] = "low"
    elif feed == "results":
        ev["severity"] = "low"          # the quarter's results event (results.py) carries the numbers
    elif feed == "announcements" and re.search(r"/xbrl/.*\.xml$", it.get("link") or "", re.I):
        # the machine-readable twin of a PDF announcement filed minutes earlier — never a second alert
        ev["severity"] = "low"
        ev["title"] = f"{ev['title']} (XBRL copy)"
    conn.execute("UPDATE feed_items SET category=? WHERE feed=? AND guid=?", (ev["type"], feed, guid))
    eid = add_event(conn, sid=stock["sid"], ts=ts, kind=ev["kind"], type=ev["type"], severity=ev["severity"],
                    title=ev["title"], detail=ev.get("detail", ""), value_cr=ev.get("value_cr"),
                    url=it["link"], source=source, data=ev.get("data"), dedupe=f"feed:{feed}:{guid}")
    if eid and ev["kind"] == "filing" and feed in ("announcements", "bse_announcements"):
        _attach_copies(conn, stock["sid"], feed, eid, ev["type"], ts, it["link"])
    return True, True


def poll(conn: sqlite3.Connection, http: Http, settings: dict, only: list[str] | None = None) -> dict:
    """Poll the NSE and BSE feeds (all, or just the ones in `only`); returns per-feed counts."""
    matcher = Matcher(conn)
    stamp = now_ist().isoformat(timespec="seconds")
    out: dict[str, object] = {}
    for feed, url in FEEDS.items():
        if only is not None and feed not in only:
            continue
        kv_set(conn, f"feed_polled:{feed}", stamp)   # stamped even on failure: no retry storm
        try:
            r = http.get(url)
        except Exception as exc:
            out[feed] = f"error: {exc}"
            continue
        if r.status_code != 200:
            out[feed] = f"HTTP {r.status_code}"
            continue
        try:
            items = parse_rss(r.content)
        except ET.ParseError as exc:
            out[feed] = f"parse error: {exc}"
            continue
        new = tracked = 0
        src = f"BSE · {feed.removeprefix('bse_')}" if feed.startswith("bse_") else f"NSE · {feed}"
        for it in items:
            n, t = _ingest(conn, feed, it, matcher, settings, stamp, src)
            new, tracked = new + n, tracked + t
        out[feed] = {"items": len(items), "new": new, "tracked": tracked}
        if new or items:
            kv_set(conn, f"feed_ok:{feed}", stamp)
    cutoff = (now_ist() - timedelta(days=45)).isoformat()
    conn.execute("DELETE FROM feed_items WHERE ts < ?", (cutoff,))
    return out


# ── catch-up: NSE's date-range APIs ─────────────────────────────────────────

API = "https://www.nseindia.com/api/"
API_PAGE = "https://www.nseindia.com/companies-listing/corporate-filings-announcements"   # sets the session cookies


class ApiError(Exception):
    pass


def _api(http: Http, path: str):
    if not getattr(http, "_nse_session", False):
        http.get(API_PAGE)
        http._nse_session = True
    r = http.get(API + path, headers={"Referer": API_PAGE, "Accept": "application/json, text/plain, */*"})
    if r.status_code != 200:
        raise ApiError(f"HTTP {r.status_code} for {path.split('?')[0]}")
    try:
        return r.json()
    except ValueError as exc:
        raise ApiError(f"not JSON for {path.split('?')[0]}") from exc


def _ann_item(x: dict) -> dict:
    text, subj = (x.get("attchmntText") or "").strip(), (x.get("desc") or "").strip()
    return {"title": (x.get("sm_name") or x.get("symbol") or "").strip(), "link": (x.get("attchmntFile") or "").strip(),
            "description": f"{text} |SUBJECT: {subj}" if subj else text, "pubDate": x.get("an_dt") or ""}


def _res_item(x: dict) -> dict:
    return {"title": (x.get("smName") or x.get("cmName") or x.get("symbol") or "").strip(),
            "link": (x.get("xbrl") or "").strip(),
            "description": f"{x.get('type') or 'Integrated Filing- Financials'}|{x.get('type_Sub') or ''}|",
            "pubDate": x.get("creation_Date") or ""}


def catch_up(conn: sqlite3.Connection, http: Http, settings: dict, force: bool = False) -> dict:
    """Everything NSE published since the last sync (both boards), through the date-range APIs."""
    sch = settings["schedule"]
    now = now_ist()
    last_s = kv_get(conn, "nse_api_synced_to")
    if last_s and not force and (now - datetime.fromisoformat(last_s)) < timedelta(minutes=int(sch["catch_up_every_min"])):
        return {"skipped": "synced recently"}
    # the first run reaches the full window back: gaps before it are unknown (the RSS may have resumed since)
    since = datetime.fromisoformat(last_s) - timedelta(hours=2) if last_s else now     # overlap: filings lag
    since = max(since if last_s else now - timedelta(days=int(sch["catch_up_max_days"])),
                now - timedelta(days=int(sch["catch_up_max_days"])))
    cut = since.isoformat(timespec="seconds")
    fd, td = since.strftime("%d-%m-%Y"), now.strftime("%d-%m-%Y")
    matcher = Matcher(conn)
    stamp = now.isoformat(timespec="seconds")
    out: dict = {"from": since.isoformat(timespec="minutes")}
    try:
        for index in ("equities", "sme"):
            board = "SME" if index == "sme" else "main board"
            ann = _api(http, f"corporate-announcements?index={index}&from_date={fd}&to_date={td}")
            new = tracked = 0
            for x in ann if isinstance(ann, list) else []:
                it = _ann_item(x)
                if not it["link"] or parse_ts(it["pubDate"]) < cut:
                    continue
                n, t = _ingest(conn, "announcements", it, matcher, settings, stamp, f"NSE · announcements ({board}, catch-up)")
                new, tracked = new + n, tracked + t
            res = _api(http, f"integrated-filing-results?index={index}&from_date={fd}&to_date={td}"
                             "&type=Integrated%20Filing-%20Financials&size=1000")
            rn = rt = 0
            for x in (res.get("data") if isinstance(res, dict) else None) or []:
                it = _res_item(x)
                if not it["link"].lower().endswith(".xml") or parse_ts(it["pubDate"]) < cut:
                    continue
                n, t = _ingest(conn, "results", it, matcher, settings, stamp, f"NSE · results filings ({board}, catch-up)")
                rn, rt = rn + n, rt + t
            out[index] = {"announcements": len(ann) if isinstance(ann, list) else 0, "new": new, "tracked": tracked,
                          "results_new": rn, "results_tracked": rt}
        # substantial stake changes (SAST Reg 29) — high importance, so they are not lost to a sleep gap either
        sast = _api(http, f"corporate-sast-reg29?index=equities&from_date={fd}&to_date={td}")
        sn = st_ = 0
        for x in (sast.get("data") if isinstance(sast, dict) else None) or []:
            it = {"title": (x.get("company") or x.get("symbol") or "").strip(), "link": (x.get("attachement") or "").strip(),
                  "description": f"{x.get('acqSaleType') or 'Change'} by {x.get('regType') or 'Reg 29'}: {(x.get('acquirerName') or '').strip()}",
                  "pubDate": x.get("timestamp") or x.get("sysTime") or ""}
            if not it["link"] or parse_ts(it["pubDate"]) < cut:
                continue
            n, t = _ingest(conn, "sast29", it, matcher, settings, stamp, "NSE · SAST Reg 29 (catch-up)")
            sn, st_ = sn + n, st_ + t
        out["sast29"] = {"new": sn, "tracked": st_}
    except Exception as exc:                  # network / NSE hiccup: the next tick tries again from the same point
        out["error"] = f"{exc.__class__.__name__}: {exc}"
        return out
    kv_set(conn, "nse_api_synced_to", stamp)
    return out
