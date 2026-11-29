"""
One-off back-fill of filing insights (2026-11-28): the filings since `since` get what new filings now get.

  1. copies     the NSE .com / .in, BSE and XBRL copies of one filing → one event (feeds.mark_copy); a document whose
                file another document already has → duplicate, its event a copy
  2. orders     order filings already read: the order this filing announces in the title and value (reads made
                before the title rule), a 10× / 100× lakh-crore slip corrected from SEBI's annexure; XBRL twins'
                value / counterparty / period
  3. requeue    short filings the keyword gate dropped as "irrelevant" → prepared again (annexure parse, full read or
                the one-line brief); BSE-only filings and the newly read kinds (fund raising, ratings, litigation,
                management) → documents
  4. siblings   figure-less intimations next to the filing that states the figures
  5. XBRL-only  filings NSE has only as XBRL (management change, allotment, acquisition, analyst meet …): one line
                from the fields, the XBRL a copy of the PDF that names the same people / numbers (xbrl_notes)

The deterministic steps run here (no LLM, a minute or two); the LLM reads and briefs go through the scheduler's
document queue after the live filings (documents.run, the daily budget). Old events never alert (alerts.process).

  python -m tracker insights-backfill --since 2026-10-01
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date

from .util import Http, now_ist


def copies(conn: sqlite3.Connection, since: str) -> dict:
    from .feeds import _XBRL, fix_link, mark_copy, primary_for, root_event

    out = {"host_twins": 0, "bse": 0, "xbrl": 0, "doc_twins": 0}
    evs = conn.execute("SELECT * FROM events WHERE kind='filing' AND ts >= ? AND dedupe LIKE 'feed:%' ORDER BY ts, id",
                       (since,)).fetchall()
    by_url: dict[tuple, int] = {}
    for e in evs:
        if e["url"]:
            by_url.setdefault((e["sid"], fix_link(e["url"])), e["id"])
    for e in evs:
        cur = conn.execute("SELECT * FROM events WHERE id=?", (e["id"],)).fetchone()
        if cur is None or (cur["data"] and '"copy_of"' in cur["data"]):
            continue
        first = by_url.get((e["sid"], fix_link(e["url"] or ""))) if e["url"] else None
        if first and first != e["id"]:       # the same file on the archive's other host
            mark_copy(conn, e["id"], first)
            out["host_twins"] += 1
            continue
        feed = e["dedupe"].split(":")[1]
        if feed == "bse_announcements" or _XBRL.search(e["url"] or ""):
            p = primary_for(conn, e["sid"], feed, e["type"], e["ts"], e["url"] or "")
            if p is not None and p["id"] != e["id"]:
                mark_copy(conn, e["id"], p["id"])
                out["xbrl" if _XBRL.search(e["url"] or "") else "bse"] += 1
    # documents of one file under several links
    for d in conn.execute("SELECT d.*, t.event_id AS twin_event FROM documents d JOIN documents t ON t.id = d.dup_of "
                          "WHERE d.status='duplicate' AND d.filed_at >= ?", (since,)).fetchall():
        if d["event_id"] and d["twin_event"] and d["event_id"] != d["twin_event"]:
            mark_copy(conn, d["event_id"], d["twin_event"])
            out["doc_twins"] += 1
    # copies of copies (made before mark_copy followed copy_of to the root): flattened onto the root
    for e in conn.execute("SELECT id, data FROM events WHERE ts >= ? AND data LIKE '%\"copy_of\"%'", (since,)).fetchall():
        d = json.loads(e["data"] or "{}")
        root = root_event(conn, e["id"])
        if d.get("copy_of") != root and root not in (None, e["id"]):
            mark_copy(conn, e["id"], root)
            out["flattened"] = out.get("flattened", 0) + 1
        elif root == e["id"]:                 # a cycle: break it here
            d.pop("copy_of", None)
            conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(d, default=str), e["id"]))
    for e in conn.execute("SELECT id FROM events WHERE ts >= ? AND severity != 'info' AND data LIKE '%\"copy_of\"%'",
                          (since,)).fetchall():
        conn.execute("UPDATE events SET severity='info' WHERE id=?", (e["id"],))   # a copy never alerts
    groups = conn.execute("SELECT sha256 FROM documents WHERE filed_at >= ? AND sha256 IS NOT NULL AND backfill=0 "
                          "GROUP BY sha256 HAVING COUNT(*) > 1", (since,)).fetchall()
    for (sha,) in groups:
        docs = conn.execute("SELECT * FROM documents WHERE sha256=? ORDER BY status='extracted' DESC, id", (sha,)).fetchall()
        keep = docs[0]
        for d in docs[1:]:
            if d["status"] == "duplicate":
                continue
            conn.execute("UPDATE documents SET status='duplicate', dup_of=?, updated_at=? WHERE id=?",
                         (keep["id"], now_ist().isoformat(timespec="seconds"), d["id"]))
            if d["event_id"] and keep["event_id"] and d["event_id"] != keep["event_id"]:
                mark_copy(conn, d["event_id"], keep["event_id"])
            out["doc_twins"] += 1
    conn.commit()
    return out


def orders(conn: sqlite3.Connection, since: str, settings: dict) -> dict:
    from . import reg30
    from .documents import _order_severity, file_link, page_texts, settle_event, store_order_facts
    from .config import ROOT

    usd = settings["orders"]["usd_inr"]
    out = {"titled": 0, "rescaled": 0, "annexure": 0}
    for d in conn.execute("SELECT * FROM documents WHERE kind IN ('order_win', 'press_release') AND status='extracted' "
                          "AND filed_at >= ? AND path IS NOT NULL", (since,)).fetchall():
        ev = conn.execute("SELECT * FROM events WHERE id=?", (d["event_id"],)).fetchone() if d["event_id"] else None
        facts = None
        try:
            pages = page_texts(ROOT / d["path"], d["sha256"])
            if reg30.has_annexure(pages):
                facts = reg30.order_facts(pages, usd, date.fromisoformat(d["filed_at"][:10]))
        except Exception:
            pages = []
        if facts and facts.get("value_cr"):
            # an AI read in the wrong unit ("Rs. 3171.22 Lacs" as ₹317 Cr): the annexure's figure is the filing's own
            for o in conn.execute("SELECT * FROM orders WHERE doc_id=? AND method='llm' AND value_cr > 0", (d["id"],)).fetchall():
                r = o["value_cr"] / facts["value_cr"]
                if any(abs(r / f - 1) <= 0.03 for f in (10, 100, 0.1, 0.01)):
                    dur = o["duration_months"]
                    v = facts["value_cr"]
                    conn.execute("UPDATE orders SET value_cr=?, annual_value_cr=? WHERE id=?",
                                 (v, round(v / (dur / 12), 2) if dur and dur > 12 else v, o["id"]))
                    out["rescaled"] += 1
        if ev is None or d["kind"] != "order_win":
            continue
        from .extract import own_order
        # the value the announcement states (classify's figure from the exchange text), when the event still has it
        stated = None
        fi = conn.execute("SELECT description FROM feed_items WHERE 'feed:' || feed || ':' || guid = ?", (ev["dedupe"],)).fetchone()
        if fi is not None:
            from .util import money_to_crore
            stated = money_to_crore(fi["description"] or "", usd)
        top = own_order(conn, d["id"], stated or ev["value_cr"])
        shown = re.search(r"₹([\d,]+(?:\.\d+)?)(?:–[\d,]+)? Cr", ev["title"] or "")
        if ev["value_cr"] is not None and not (top and shown and abs(float(shown.group(1).replace(",", "")) / top["value_cr"] - 1) > 0.02):
            continue                  # titled, and with this filing's own order (JYOTISTRUC's was an October one)
        if top:                       # read before the title rule: the order's value and customer in the title
            who = re.sub(r"\s*\(.*?\)\s*$", "", top["customer"] or "").strip()
            title = f"Order win ₹{top['value_cr']:,.1f} Cr" + (f" · {who[:40]}" if who else "")
            conn.execute("UPDATE events SET value_cr=? WHERE id=?", (round(top["value_cr"], 2), ev["id"]))
            if ev["data"] and '"copy_of"' in ev["data"]:
                continue              # a copy keeps its value for reference, not a title or an alert
            settle_event(conn, ev["id"], severity=_order_severity(conn, d["sid"], top["value_cr"], settings), title=title)
            out["titled"] += 1
        elif facts and facts.get("value_cr") and (not facts.get("ambiguous") or facts.get("range")):
            store_order_facts(conn, d["sid"], ev["id"], facts, doc_id=d["id"], url=d["url"] or file_link(d["path"]),
                              announced_on=d["filed_at"][:10])
            out["annexure"] += 1
    conn.commit()
    return out


def requeue(conn: sqlite3.Connection, since: str, settings: dict) -> dict:
    from .documents import ALWAYS_READ, BRIEF_MAX_PAGES, FULL_READ, discover_nse

    out = {"requeued": 0}
    for d in conn.execute("SELECT * FROM documents WHERE status='irrelevant' AND backfill=0 AND filed_at >= ? "
                          "AND path IS NOT NULL", (since,)).fetchall():
        if d["kind"] not in ALWAYS_READ | FULL_READ or (d["pages"] or 0) > max(BRIEF_MAX_PAGES, 12):
            continue
        conn.execute("UPDATE documents SET status='queued', priority=MIN(priority, 60), updated_at=? WHERE id=?",
                     (now_ist().isoformat(timespec="seconds"), d["id"]))
        out["requeued"] += 1
    out["discovered"] = discover_nse(conn, settings, since=since, backfill=True)
    conn.commit()
    return out


def siblings(conn: sqlite3.Connection, since: str) -> int:
    from .documents import link_siblings

    n = 0
    for r in conn.execute("SELECT DISTINCT sid, ts FROM events WHERE kind='filing' AND ts >= ? AND dedupe LIKE 'feed:%' "
                          "AND (data IS NULL OR (data NOT LIKE '%\"copy_of\"%' AND data NOT LIKE '%\"insight\"%'))",
                          (since,)).fetchall():
        n += link_siblings(conn, r["sid"], r["ts"])
    conn.commit()
    return n


def run(conn: sqlite3.Connection, settings: dict, since: str, http: Http | None = None) -> dict:
    from .documents import xbrl_order_facts

    out: dict = {"since": since}
    out["copies"] = copies(conn, since)
    out["orders"] = orders(conn, since, settings)
    if http is not None:
        days = (now_ist().date() - date.fromisoformat(since[:10])).days + 1
        out["xbrl_orders"] = xbrl_order_facts(conn, http, settings, limit=200, since_days=days)
        from . import xbrl_notes
        out["xbrl_notes"] = xbrl_notes.run(conn, http, settings, limit=2000, since_days=days)
    out["requeue"] = requeue(conn, since, settings)
    out["siblings"] = siblings(conn, since)
    out["queue"] = dict(conn.execute("SELECT status, COUNT(*) FROM documents WHERE filed_at >= ? GROUP BY status",
                                     (since,)).fetchall())
    return out
