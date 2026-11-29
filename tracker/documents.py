"""
Document pipeline — the only place the tracker spends LLM tokens.

  1. discover  NSE announcement items of tracked stocks (presentations, transcripts, results,
               order wins, capacity, acquisitions, press releases) → `documents` (queued);
               and, once, the PDFs already under data/companies/<folder>/{ppt,transcripts}/
               (back-fill, newest first).
  2. download  the attachment → data/companies/<folder>/filings/ (or data/tracker/filings/<sid>/),
               deduplicated by URL and SHA-256.
  3. prepare   text per page (pdfplumber, cached by hash) + keyword hits per page. No relevant
               pages → `irrelevant`, never sent to the LLM. Same hash as a document already
               extracted → `duplicate` (the cache: a PDF is never extracted twice).
  4. extract   relevant pages only, trimmed to llm.max_input_tokens, within the daily budget
               (extract.py). Every figure keeps its verbatim quote, page and source link.

Order-win filings also produce an order row straight from the NSE announcement text (no LLM),
so the Orders views fill even when the budget is spent.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import COMPANIES_DIR, ROOT, TRACKER_DIR
from .util import Http, money_to_crore, now_ist

TEXT_DIR = TRACKER_DIR / "text"
FILINGS_DIR = TRACKER_DIR / "filings"
MAX_SCAN_PAGES = 120

KIND_FOR_TYPE = {"results": "results", "concall_transcript": "transcript", "concall": "presentation",
                 "order_win": "order_win", "capacity": "capacity", "acquisition": "acquisition", "update": "press_release",
                 "fund_raising": "fund_raising", "credit_rating": "credit_rating", "litigation": "litigation",
                 "kmp_resignation": "management", "auditor_resignation": "management", "management_change": "management"}
KIND_WEIGHT = {"order_win": 30, "presentation": 25, "transcript": 20, "results": 15, "capacity": 12,
               "acquisition": 10, "fund_raising": 10, "credit_rating": 9, "litigation": 9, "press_release": 8,
               "management": 6}
# short filings of these kinds are never dropped by the keyword gate: what they announce is the point
ALWAYS_READ = {"order_win", "capacity", "acquisition", "fund_raising", "credit_rating", "litigation", "management",
               "press_release", "meet"}
FULL_READ = {"order_win", "capacity"}      # the full extraction (orders, capex facts) when short
BRIEF_MAX_PAGES = 8                        # longer, keyword-poor filings are annual reports, notices …: not briefed

# keyword groups → hits per page. "strong" groups decide whether a document is worth an LLM call.
KEYWORDS = {
    "order_book": re.compile(r"order\s*book|order\s*backlog|un-?executed order|outstanding orders?|order\s*position|"
                             r"orders? in hand|pending orders?|executable orders?", re.I),
    "order_inflow": re.compile(r"order\s*(inflow|intake)|new orders?|orders? (won|received|secured|bagged|worth)|"
                               r"book[- ]to[- ]bill|letter of (award|intent)|\bL-?1\b|work orders?|purchase orders?|"
                               r"\b(secur(e|es|ed|ing)|bag(s|ged|ging)?|receiv(e|es|ed|ing)|award(s|ed)?|won|wins?)\b[^.\n]{0,60}"
                               r"\b(orders?|contracts?|LoAs?|LoIs?|mandates?)\b|orders?\s*/\s*contracts?|bagging\s*/\s*receiving", re.I),
    # SEBI's standard Reg 30 annexures (orders, acquisitions, capacity): the figures are in the table
    "reg30_annex": re.compile(r"name of the entity awarding|broad (commercial )?consideration or size|time period by which|"
                              r"name of the target entity|cost of acquisition|existing capacity|proposed capacity addition|"
                              r"investment required", re.I),
    "guidance": re.compile(r"guidance|we (expect|target|aim|anticipate|are confident|plan)|outlook|going forward|"
                           r"visibility|targeting|aspir|CAGR|next (year|fiscal|two years)", re.I),
    "capex": re.compile(r"\bcapex\b|capital expenditure|capacity (addition|expansion|utili[sz]ation)|greenfield|"
                        r"brownfield|commission(ed|ing)|new (plant|facility|unit|line)", re.I),
    "macro": re.compile(r"tailwind|headwind|government|policy|\bPLI\b|union budget|tariff|interest rates?|repo rate|"
                        r"demand environment|slowdown|geopolitic", re.I),
    "financials": re.compile(r"revenue|ebitda|margin|profit after tax|\bPAT\b|\bEPS\b", re.I),
}
STRONG = ("order_book", "order_inflow", "guidance", "capex", "macro", "reg30_annex")


def _rel(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def file_link(path: str | None) -> str | None:
    return f"/api/t/file?path={path}" if path else None


def quarter_before(d: date) -> str:
    """Quarter that a document filed on `d` reports on (the last completed quarter), e.g. Q2 FY27."""
    m, y = d.month, d.year
    if m <= 3:
        end_m, end_y = 12, y - 1
    elif m <= 6:
        end_m, end_y = 3, y
    elif m <= 9:
        end_m, end_y = 6, y
    else:
        end_m, end_y = 9, y
    return quarter_label(end_y, end_m)


def quarter_label(year: int, month: int) -> str:
    fy = year + 1 if month >= 4 else year
    q = {3: 4, 6: 1, 9: 2, 12: 3}.get(month) or ((month - 4) % 12) // 3 + 1
    return f"Q{q}FY{str(fy)[2:]}"


def settle_event(conn: sqlite3.Connection, event_id: int | None, *, severity: str | None = None, title: str | None = None,
                 detail: str | None = None) -> None:
    """Finish a filing event that waited for the AI read: restore its severity (or set one) and attach the summary.

    Filings that go to the LLM are created at low severity so the inbox gets one informative alert after
    the read instead of a bare "Results filed" first."""
    if not event_id:
        return
    row = conn.execute("SELECT severity, title, detail, data FROM events WHERE id=?", (event_id,)).fetchone()
    if not row:
        return
    data = json.loads(row["data"] or "{}") if row["data"] else {}
    sev0 = data.pop("sev0", None)
    data.pop("pending_ai", None)
    sev = "info" if data.get("copy_of") else (severity or sev0 or row["severity"])   # a copy never alerts
    conn.execute("UPDATE events SET severity=?, title=?, detail=?, data=? WHERE id=?",
                 (sev, title or row["title"], detail or row["detail"], json.dumps(data, default=str), event_id))


# ── 1. discover ─────────────────────────────────────────────────────────────

def _insert(conn: sqlite3.Connection, **f) -> int | None:
    stamp = now_ist().isoformat(timespec="seconds")
    cols = ["ukey", "sid", "kind", "origin", "url", "path", "title", "filed_at", "period", "status", "priority",
            "backfill", "event_id", "created_at", "updated_at"]
    f.setdefault("status", "queued")
    f.setdefault("created_at", stamp)
    f.setdefault("updated_at", stamp)
    cur = conn.execute(f"INSERT OR IGNORE INTO documents({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                       [f.get(c) for c in cols])
    return cur.lastrowid if cur.rowcount else None


def discover_nse(conn: sqlite3.Connection, settings: dict, since: str | None = None, backfill: bool = False) -> int:
    """Announcement PDFs of tracked stocks → documents. NSE's always; a BSE filing once it has stood 15 minutes without an
    NSE twin (BSE-only companies, companies that file only with BSE, the odd BSE-only filing) — a filing with copies
    on both exchanges is read once (feeds.primary_for)."""
    kinds = set(settings["documents"]["kinds"])
    bse_after = (now_ist() - timedelta(minutes=15)).isoformat(timespec="seconds")
    rows = conn.execute(
        "SELECT f.*, e.id AS event_id, e.type AS etype, e.title AS etitle FROM feed_items f "
        "JOIN events e ON e.dedupe = 'feed:' || f.feed || ':' || f.guid "
        "WHERE (f.feed = 'announcements' OR (f.feed = 'bse_announcements' AND f.ts <= ?)) "
        "AND f.sid IS NOT NULL AND lower(f.url) LIKE '%.pdf' AND f.ts >= ? "
        "AND (e.data IS NULL OR e.data NOT LIKE '%\"copy_of\"%') "
        "AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.ukey = f.url)",
        (bse_after, since or "2000-01-01")).fetchall()
    n = 0
    for r in rows:
        if r["etype"] not in kinds:
            continue
        if r["feed"] == "bse_announcements" and _nse_twin(conn, r):
            continue
        kind = KIND_FOR_TYPE.get(r["etype"], "other")
        subj = f"{r['subject'] or ''} {r['description'] or ''}"
        if kind == "presentation" and not re.search(r"presentation", subj, re.I):
            kind = "meet"            # analyst-meet intimations: kept, but usually irrelevant
        if kind == "press_release" and re.search(r"presentation", subj, re.I):
            kind = "presentation"
        filed = r["ts"][:10]
        n += 1 if _insert(conn, ukey=r["url"], sid=r["sid"], kind=kind,
                          origin="bse" if r["feed"] == "bse_announcements" else "nse", url=r["url"],
                          title=(r["description"] or "").split("|SUBJECT")[0][:300], filed_at=r["ts"],
                          period=quarter_before(date.fromisoformat(filed)),
                          priority=(40 if backfill else 100) + KIND_WEIGHT.get(kind, 0), backfill=0,
                          event_id=r["event_id"]) else 0
    return n


def _nse_twin(conn: sqlite3.Connection, r: sqlite3.Row) -> bool:
    """A BSE filing of a company that also files on NSE, with an NSE filing of a compatible type within two hours
    (results included — feeds.primary_for doesn't pair those): read once, from NSE."""
    st = conn.execute("SELECT nse_symbol FROM stocks WHERE sid=?", (r["sid"],)).fetchone()
    if st is None or not st["nse_symbol"]:
        return False
    t = datetime.fromisoformat(r["ts"])
    for x in conn.execute("SELECT category FROM feed_items WHERE feed='announcements' AND sid=? AND ts BETWEEN ? AND ? "
                          "AND lower(url) LIKE '%.pdf'", (r["sid"], (t - timedelta(hours=2)).isoformat(),
                                                           (t + timedelta(hours=2)).isoformat())).fetchall():
        c = x["category"] or ""
        if c == r["etype"] or "update" in (c, r["etype"]):
            return True
    return r["etype"] == "results" and bool(conn.execute(
        "SELECT 1 FROM financials_q WHERE sid=? LIMIT 1", (r["sid"],)).fetchone())   # files its results on NSE


_DISK_NAME = re.compile(r"_(PPT|Transcript)_([A-Za-z]{3})(\d{4})", re.I)
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def discover_disk(conn: sqlite3.Connection, settings: dict) -> int:
    since = settings["documents"].get("backfill_since") or "2000-01-01"
    n = 0
    for s in conn.execute("SELECT sid, folder FROM stocks WHERE folder IS NOT NULL").fetchall():
        base = COMPANIES_DIR / s["folder"]
        for sub, kind in (("ppt", "presentation"), ("transcripts", "transcript")):
            for f in (base / sub).glob("*.pdf"):
                m = _DISK_NAME.search(f.name)
                if m and m.group(2).lower() in _MONTHS:
                    filed = date(int(m.group(3)), _MONTHS[m.group(2).lower()], 15)
                else:
                    filed = datetime.fromtimestamp(f.stat().st_mtime).date()
                if filed.isoformat() < since:
                    continue
                rel = _rel(f)
                n += 1 if _insert(conn, ukey=f"file:{rel}", sid=s["sid"], kind=kind, origin="disk", path=rel,
                                  title=f.name, filed_at=f"{filed.isoformat()}T00:00:00+05:30",
                                  period=quarter_before(filed), priority=0, backfill=1) else 0
    return n


# ── 2. download ─────────────────────────────────────────────────────────────

def _target_dir(conn: sqlite3.Connection, sid: str) -> Path:
    row = conn.execute("SELECT folder FROM stocks WHERE sid=?", (sid,)).fetchone()
    if row and row["folder"]:
        return COMPANIES_DIR / row["folder"] / "filings"
    return FILINGS_DIR / re.sub(r"[^A-Za-z0-9&_-]", "_", sid)


def download(conn: sqlite3.Connection, http: Http, doc: sqlite3.Row) -> str:
    r = http.get(doc["url"])
    if r.status_code != 200:
        return f"HTTP {r.status_code}"
    if not r.content.startswith(b"%PDF"):
        return "not a PDF"
    sha = hashlib.sha256(r.content).hexdigest()
    folder = _target_dir(conn, doc["sid"])
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{doc['filed_at'][:10].replace('-', '')}_{doc['kind']}_{doc['url'].rsplit('/', 1)[-1]}"[:180]
    path = folder / name
    path.write_bytes(r.content)
    conn.execute("UPDATE documents SET path=?, sha256=?, updated_at=? WHERE id=?",
                 (_rel(path), sha, now_ist().isoformat(timespec="seconds"), doc["id"]))
    return "ok"


# ── 3. prepare ──────────────────────────────────────────────────────────────

def page_texts(path: Path, sha: str) -> list[str]:
    """Text of each page (cached by content hash under data/tracker/text/).

    layout.py: scanned pages OCR'd again locally, tables one row per line (`label | Q | PQ | YQ …`), the rest in
    reading order. If that fails, PDFium's plain text (pypdfium2) as before."""
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    cache = TEXT_DIR / f"{sha}.l2.json"
    if cache.exists():
        return json.loads(cache.read_text())["pages"]
    try:
        from . import layout
        pages, how = layout.page_texts(path, MAX_SCAN_PAGES)
        cache.write_text(json.dumps({"pages": pages, "how": how}))
        return pages
    except Exception:
        pass
    return plain_page_texts(path, sha)


def page_modes(sha: str) -> list[str]:
    """How each page was read: 'ocr' | 'rows' | 'text' (empty before the layout read)."""
    cache = TEXT_DIR / f"{sha}.l2.json"
    return json.loads(cache.read_text()).get("how", []) if cache.exists() else []


def plain_page_texts(path: Path, sha: str) -> list[str]:
    """The PDF's own text layer per page, as the tracker read it before layout.py (cached as data/tracker/text/<sha>.json).

    PDFium (pypdfium2, already installed with pdfplumber) — ~30× faster than pdfplumber, same text."""
    cache = TEXT_DIR / f"{sha}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    import pypdfium2 as pdfium

    pages: list[str] = []
    try:
        pdf = pdfium.PdfDocument(str(path))
    except Exception:            # PDFium rejects some malformed files that pdfminer still reads
        import logging

        import pdfplumber
        logging.getLogger("pdfminer").setLevel(logging.ERROR)
        with pdfplumber.open(path) as doc:
            pages = [(pg.extract_text() or "") for pg in doc.pages[:MAX_SCAN_PAGES]]
        cache.write_text(json.dumps(pages))
        return pages
    try:
        for i in range(min(len(pdf), MAX_SCAN_PAGES)):
            page = pdf[i]
            try:
                tp = page.get_textpage()
                pages.append(tp.get_text_range().replace("\r\n", "\n").replace("\r", "\n"))
                tp.close()
            except Exception:
                pages.append("")
            finally:
                page.close()
    finally:
        pdf.close()
    cache.write_text(json.dumps(pages))
    return pages


def score_pages(pages: list[str]) -> dict[int, dict[str, int]]:
    hits: dict[int, dict[str, int]] = {}
    for i, text in enumerate(pages, 1):
        h = {k: len(rx.findall(text)) for k, rx in KEYWORDS.items()}
        h = {k: v for k, v in h.items() if v}
        if h:
            hits[i] = h
    return hits


TWIN_FACTS = ("orders", "order_book_history", "guidance", "doc_facts", "commitment_checks", "company_notes")


_GENERIC_PARTY = {"ltd", "limited", "pvt", "private", "the", "of", "and", "india", "indian", "company", "co", "corporation",
                  "customer", "client", "unnamed", "leading", "large", "a", "an", "from", "inc", "llc", "plc", "group"}


def _same_fact(t: str, a: sqlite3.Row, b: sqlite3.Row) -> bool:
    """Two reads of one file stored the same thing (the second read words it differently, or a misdated copy dates it
    by its own filing): the same order value, order-book figure and scope, guidance range for the same period and
    scope, fact value in the same section, commitment, or note period."""
    from .company_notes import _same, ckey

    def r1(x):
        try:
            return None if x is None else round(float(x), 1)
        except (TypeError, ValueError):
            return x

    def low(x) -> str:
        return str(x or "").strip().lower()

    if t == "orders":
        if a["value_cr"] or b["value_cr"]:     # same value, unless both name customers with no word in common
            wa, wb = (set(ckey(x["customer"]).split()) - _GENERIC_PARTY for x in (a, b))
            return r1(a["value_cr"]) == r1(b["value_cr"]) and not (wa and wb and not wa & wb)
        return _same(ckey(a["customer"]), ckey(b["customer"]))
    if t == "order_book_history":
        return low(a["scope"] or "total") == low(b["scope"] or "total") and r1(a["value_cr"]) == r1(b["value_cr"])
    if t == "guidance":
        if low(a["period"]) != low(b["period"]) or low(a["scope"] or "total") != low(b["scope"] or "total") \
                or (r1(a["low"]), r1(a["high"])) != (r1(b["low"]), r1(b["high"])):
            return False
        if a["metric"] and b["metric"] and a["metric"] != b["metric"]:
            return False                  # NII growth 35–40% is not PAT growth 35–40%
        return (a["metric"] == b["metric"] and (a["low"] is not None or a["high"] is not None)) \
            or _same(ckey(a["text"]), ckey(b["text"]))
    if t == "doc_facts":
        if a["section"] != b["section"] or (a["period"] and b["period"] and low(a["period"]) != low(b["period"])):
            return False
        if a["metric"] and b["metric"] and low(a["metric"]) != low(b["metric"]) \
                and not _same(ckey(a["metric"]), ckey(b["metric"])):
            return False                  # two capex projects of ₹1,600 Cr each
        if a["value"] is not None or b["value"] is not None:
            return r1(a["value"]) == r1(b["value"])
        return _same(ckey(a["text"]), ckey(b["text"]))
    if t == "commitment_checks":
        return _same(ckey(a["commitment"]), ckey(b["commitment"]))
    return low(a["period"]) == low(b["period"])          # company_notes: one note per period


def fold_twin(conn: sqlite3.Connection, dup_id: int, keep_id: int) -> dict:
    """Document `dup_id` is the same file as `keep_id` (one company, the same bytes): it becomes a duplicate of it.
    What a read of it stored is not counted twice and not lost: a row the kept read also stored is dropped, any other
    moves to the kept document; the events made from it become copies of the kept read's (or point at the kept
    document)."""
    from .feeds import mark_copy

    d = conn.execute("SELECT * FROM documents WHERE id=?", (dup_id,)).fetchone()
    k = conn.execute("SELECT * FROM documents WHERE id=?", (keep_id,)).fetchone()
    out = {"moved": 0, "dropped": 0}
    if d is None or k is None or dup_id == keep_id or d["sid"] != k["sid"]:
        return out
    for t in TWIN_FACTS:
        kept = list(conn.execute(f"SELECT * FROM {t} WHERE doc_id=?", (keep_id,)).fetchall())
        for r in conn.execute(f"SELECT * FROM {t} WHERE doc_id=?", (dup_id,)).fetchall():
            same = [x for x in kept if _same_fact(t, r, x)]
            # the better-checked row of one fact replaces the kept read's — only a one-to-one match (a row that matches
            # two kept facts never replaces both)
            better = len(same) == 1 and "verified" in r.keys() and (r["verified"] or 0) > (same[0]["verified"] or 0)
            if same and not better:
                continue                  # the kept read has it, as well checked: dropped below
            if t == "order_book_history":    # UNIQUE(sid, as_of, doc_id, scope): only the row it replaces may hold the slot
                clash = conn.execute("SELECT id FROM order_book_history WHERE doc_id=? AND as_of=? AND scope IS ?",
                                     (keep_id, r["as_of"], r["scope"])).fetchone()
                if clash is not None and clash["id"] not in {x["id"] for x in same}:
                    continue
            for x in same:
                out["dropped"] += conn.execute(f"DELETE FROM {t} WHERE id=?", (x["id"],)).rowcount
            kept = [x for x in kept if x["id"] not in {y["id"] for y in same}] + [r]
            out["moved"] += conn.execute(f"UPDATE {t} SET doc_id=? WHERE id=?", (keep_id, r["id"])).rowcount
        out["dropped"] += conn.execute(f"DELETE FROM {t} WHERE doc_id=?", (dup_id,)).rowcount   # the same facts
    for e in conn.execute("SELECT id, dedupe, data FROM events WHERE data LIKE ?", (f'%"doc_id": {dup_id}%',)).fetchall():
        data = json.loads(e["data"] or "{}")
        if data.get("doc_id") != dup_id:
            continue                          # doc 1234's pattern also matches doc 12345
        twin = None
        if (e["dedupe"] or "").startswith(f"doc:{dup_id}:"):      # doc:<id>:ob / doc:<id>:guidance
            twin = conn.execute("SELECT id FROM events WHERE dedupe=?",
                                (f"doc:{keep_id}:{e['dedupe'].split(':', 2)[2]}",)).fetchone()
        if twin is not None:
            mark_copy(conn, e["id"], twin["id"])
        else:
            data["doc_id"] = keep_id
            conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(data, default=str), e["id"]))
    conn.execute("UPDATE results_reviews SET doc_id=? WHERE doc_id=?", (keep_id, dup_id))   # a re-read replaces it
    conn.execute("UPDATE documents SET status='duplicate', dup_of=?, updated_at=? WHERE id=?",
                 (keep_id, now_ist().isoformat(timespec="seconds"), dup_id))
    if d["event_id"] and k["event_id"] and d["event_id"] != k["event_id"]:
        mark_copy(conn, d["event_id"], k["event_id"])
    return out


def _make_root(conn: sqlite3.Connection, ev_id: int | None) -> None:
    """Event `ev_id`, a copy, becomes its filing's root: shown with the old root's importance, the old root (and its
    other copies) a copy of it, the old root's alert and filing-text order row moved over."""
    from .feeds import mark_copy, root_event

    old = root_event(conn, ev_id) if ev_id else None
    if old is None or old == ev_id:
        return
    e = conn.execute("SELECT data FROM events WHERE id=?", (ev_id,)).fetchone()
    o = conn.execute("SELECT severity, data FROM events WHERE id=?", (old,)).fetchone()
    ed = json.loads(e["data"] or "{}") if e["data"] else {}
    ed.pop("copy_of", None)
    conn.execute("UPDATE events SET severity=?, data=? WHERE id=?", (o["severity"], json.dumps(ed, default=str), ev_id))
    od = json.loads(o["data"] or "{}") if o["data"] else {}
    od["copies"] = [x for x in od.get("copies") or [] if x.get("id") != ev_id]
    conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(od, default=str), old))
    if not conn.execute("SELECT 1 FROM alerts WHERE event_id=?", (ev_id,)).fetchone():
        conn.execute("UPDATE alerts SET event_id=? WHERE event_id=?", (ev_id, old))
    conn.execute("UPDATE OR IGNORE orders SET event_id=? WHERE event_id=? AND method='filing_text'", (ev_id, old))
    mark_copy(conn, old, ev_id)


_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_MONTH = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?")
_STATED = re.compile(rf"\b(\d{{1,2}})\s*(?:st|nd|rd|th)?[\s,.-]*{_MONTH}[\s,.-]*(20\d\d)\b"
                     rf"|\b{_MONTH}\s+(\d{{1,2}})\s*(?:st|nd|rd|th)?,?\s+(20\d\d)\b"
                     r"|\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b", re.I)      # 31.10.2026 (Indian order: day first)


def stated_date(sha: str | None) -> date | None:
    """The first date the document prints (a cover letter's "Date: 31.10.2026", a call's), from its cached page text
    only."""
    for name in (f"{sha}.l2.json", f"{sha}.json") if sha else ():
        f = TEXT_DIR / name
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text())
        except ValueError:
            continue
        pages = d.get("pages", []) if isinstance(d, dict) else d
        for m in _STATED.finditer(" ".join(pages[:2])):
            try:
                if m.group(1):
                    return date(int(m.group(3)), _MON[m.group(2)[:3].lower()], int(m.group(1)))
                if m.group(4):
                    return date(int(m.group(6)), _MON[m.group(4)[:3].lower()], int(m.group(5)))
                return date(int(m.group(9)), int(m.group(8)), int(m.group(7)))
            except ValueError:
                continue                  # 31.02.2026, 13/25/2026 …
    return None


def fold_twins(conn: sqlite3.Connection) -> dict:
    """One company's documents that are the same file but were each read (a transcript saved under ppt/ and transcripts/,
    or under two months' names, read before the twin check existed), and duplicates still holding their own read's rows:
    one document, one read. Any read copy can be the one kept — also a duplicate an earlier rule set aside that still
    holds its read: where the copies are dated differently, the one dated nearest the date the PDF prints (a re-saved
    or misdated copy loses), then the earlier; then the presentation over a transcript-labelled copy of it; then the
    read that stored most."""
    from .metrics import KIND_RANK

    out = {"groups": 0, "folded": 0, "moved": 0, "dropped": 0, "revived": 0}
    groups = conn.execute("SELECT sid, sha256 FROM documents WHERE sha256 IS NOT NULL GROUP BY sid, sha256 "
                          "HAVING COUNT(*) > 1").fetchall()
    for g in groups:
        docs = conn.execute("SELECT * FROM documents WHERE sid=? AND sha256=? ORDER BY id", (g["sid"], g["sha256"])).fetchall()
        facts = {d["id"]: sum(conn.execute(f"SELECT COUNT(*) FROM {t} WHERE doc_id=?", (d["id"],)).fetchone()[0]
                              for t in TWIN_FACTS) for d in docs}
        loose = [d for d in docs if d["status"] != "duplicate" or facts[d["id"]]]
        if len(loose) < 2:
            continue
        stated = stated_date(g["sha256"]) if len({(d["filed_at"] or "")[:10] for d in loose}) > 1 else None

        def off(d) -> int:                # days between the copy's date and the PDF's own
            if not stated or not d["filed_at"]:
                return 0
            return abs((date.fromisoformat(d["filed_at"][:10]) - stated).days)

        def read(d) -> bool:
            return d["status"] == "extracted" or (d["status"] == "duplicate" and facts[d["id"]] > 0)

        keep = min(loose, key=lambda d: (not read(d), off(d), d["filed_at"] or "9", -KIND_RANK.get(d["kind"] or "other", 1),
                                         -facts[d["id"]], d["id"]))
        if keep["status"] == "duplicate":     # a read the earlier rule set aside is the copy to keep: it becomes the
            # document (its own date kept — nothing new was read, so no valuation memo is due) and its event the root
            conn.execute("UPDATE documents SET status='extracted', dup_of=NULL WHERE id=?", (keep["id"],))
            _make_root(conn, keep["event_id"])
            out["revived"] += 1
        out["groups"] += 1
        for d in loose:
            if d["id"] == keep["id"]:
                continue
            r = fold_twin(conn, d["id"], keep["id"])
            out["folded"] += 1
            out["moved"] += r["moved"]
            out["dropped"] += r["dropped"]
        conn.execute("UPDATE documents SET dup_of=? WHERE sid=? AND sha256=? AND status='duplicate' AND id != ? "
                     "AND dup_of IS NOT ?", (keep["id"], g["sid"], g["sha256"], keep["id"], keep["id"]))   # no chains
    return out


def prepare(conn: sqlite3.Connection, doc: sqlite3.Row) -> str:
    path = ROOT / doc["path"]
    if not path.exists():
        return "missing file"
    sha = doc["sha256"]
    if not sha:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
    # the same file under another link (NSE .com / .in, an NSE and a BSE copy): read once, whatever stage the other is at.
    # Only the same company's: two companies filing the same bytes (a joint scheme, a group press release) each read it
    twin = conn.execute("SELECT id, event_id, status FROM documents WHERE sha256=? AND sid=? AND id != ? AND status IN "
                        "('extracted', 'prepared', 'brief', 'irrelevant', 'no_text') ORDER BY status='extracted' DESC, id LIMIT 1",
                        (sha, doc["sid"], doc["id"])).fetchone()
    stamp = now_ist().isoformat(timespec="seconds")
    from .feeds import mark_copy, root_event
    if twin and doc["event_id"] and twin["event_id"] and root_event(conn, twin["event_id"]) == doc["event_id"]:
        twin = None                 # the other copy's event already belongs to this one: read it here, as the primary
    if twin:
        conn.execute("UPDATE documents SET sha256=?, status='duplicate', dup_of=?, updated_at=? WHERE id=?",
                     (sha, twin["id"], stamp, doc["id"]))
        if doc["event_id"] and twin["event_id"] and doc["event_id"] != twin["event_id"]:
            mark_copy(conn, doc["event_id"], twin["event_id"])
        else:
            settle_event(conn, doc["event_id"], severity="low",
                         detail="Same document as one already read — see the earlier filing.")
        return "duplicate"
    pages = page_texts(path, sha)
    chars = sum(len(p) for p in pages)
    hits = score_pages(pages)
    strong = sum(v for h in hits.values() for k, v in h.items() if k in STRONG)
    fin = sum(h.get("financials", 0) for h in hits.values())
    kind = doc["kind"]
    if chars < 40 * max(1, len(pages)):
        status = "no_text"          # scanned images that OCR couldn't read either (or tesseract is missing)
    elif not doc["backfill"] and apply_order_annexure(conn, doc, pages):
        status = "extracted"        # SEBI's order annexure gave value, customer and period: no LLM needed
    elif strong >= 2 or (not doc["backfill"] and (kind == "results" or (reads_financials(kind) and fin >= 3))):
        status = "prepared"         # a plain results statement has only financial tables — still worth the read
    elif not doc["backfill"] and kind in FULL_READ and len(pages) <= 12:
        status = "prepared"         # "Secures USD 14.63 Million Order" has no keyword hit — but it is the order
    elif not doc["backfill"] and kind in ALWAYS_READ and len(pages) <= BRIEF_MAX_PAGES:
        status = "brief"            # a short update: one line of what it says (extract.brief)
    else:
        status = "irrelevant"
    keep = relevant_pages(pages, hits, 10 ** 9, include_financials=reads_financials(doc["kind"]) and not doc["backfill"])
    if not keep and status == "prepared":
        keep = list(range(1, len(pages) + 1))
    est = sum(len(pages[i - 1]) for i in keep) // 4
    priority = doc["priority"]
    if doc["backfill"] and any("order_book" in h for h in hits.values()):
        priority += 20              # back-fill: documents that state an order book go first
    conn.execute("UPDATE documents SET sha256=?, pages=?, chars=?, hits=?, est_tokens=?, status=?, priority=?, "
                 "updated_at=? WHERE id=?", (sha, len(pages), chars, json.dumps(hits), est, status, priority, stamp,
                                             doc["id"]))
    if status in ("irrelevant", "no_text"):
        settle_unread(conn, doc)                     # nothing for the AI to read: show the filing as it came
    if status == "extracted":
        conn.execute("UPDATE documents SET model='reg30' WHERE id=?", (doc["id"],))
    return status


# ── order filings: SEBI's annexure, read without the LLM (reg30.py) ─────────

def _order_severity(conn: sqlite3.Connection, sid: str, value: float | None, settings: dict | None = None) -> str:
    """classify.py's rule, now that the value is known: ≥ 5% of trailing revenue or ≥ ₹100 Cr is high."""
    from .config import load_settings
    pct = (settings or load_settings())["orders"]["high_pct_of_revenue"]
    if value is None:
        return "medium"
    st = conn.execute("SELECT sales_ttm_cr FROM stocks WHERE sid=?", (sid,)).fetchone()
    big = value >= 100 or bool(st and st["sales_ttm_cr"] and value >= pct / 100 * st["sales_ttm_cr"])
    return "high" if big else "medium"


def store_order_facts(conn: sqlite3.Connection, sid: str, event_id: int | None, facts: dict, *, doc_id: int | None,
                      url: str | None, announced_on: str, method: str = "reg30", settle: bool = True) -> int | None:
    """One order row from parsed facts (annexure or XBRL), and the event's title / one line / value / importance."""
    from . import reg30
    from .config import load_settings

    v = facts.get("value_cr")
    dur = facts.get("duration_months")
    annual = round(v / (dur / 12), 2) if v and dur and dur > 12 else v
    from .feeds import root_event
    target = root_event(conn, event_id) if event_id else None      # a copy's facts belong to its primary event
    have = conn.execute("SELECT id, value_cr FROM orders WHERE event_id=? AND method != 'filing_text' AND value_cr IS NOT NULL",
                        (target,)).fetchone() if target else None
    oid = None
    if have is None or (v is not None and have["value_cr"] is None):
        cur = conn.execute(
            "INSERT INTO orders(sid, doc_id, event_id, announced_on, customer, order_type, value_cr, duration_months, "
            "annual_value_cr, description, quote, page, verified, url, method, dated, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, doc_id, target, announced_on, facts.get("customer"), facts.get("domestic"), v, dur, annual,
             (facts.get("nature") or facts.get("terms") or "")[:400], (facts.get("quote") or "")[:400], facts.get("page"),
             1.0 if v is not None else 0.5, url, method, 1, now_ist().isoformat(timespec="seconds")))
        oid = cur.lastrowid
    if settle and target:
        line = reg30.order_line(facts)
        ev = conn.execute("SELECT * FROM events WHERE id=?", (target,)).fetchone()
        if ev is not None and line:
            who = re.sub(r"\s*\(.*?\)\s*$", "", facts.get("customer") or "").strip()
            rng = facts.get("range")
            shown = f"₹{rng[0]:,.0f}–{rng[1]:,.0f} Cr" if rng else reg30.fmt_cr(v)
            title = (f"Order win {shown}" + (f" · {who[:40]}" if who else "")) if v is not None else ev["title"]
            data = json.loads(ev["data"] or "{}") if ev["data"] else {}
            data["insight"] = line
            data["order"] = {k: facts.get(k) for k in ("value_cr", "duration_months", "customer", "domestic", "nature")}
            conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(data, default=str), target))
            settle_event(conn, target, severity=_order_severity(conn, sid, v, load_settings()), title=title, detail=line)
            if v is not None:
                conn.execute("UPDATE events SET value_cr=? WHERE id=?", (round(v, 2), target))
    return oid


def apply_order_annexure(conn: sqlite3.Connection, doc: sqlite3.Row, pages: list[str]) -> bool:
    """An order filing (or a press release carrying the order annexure): its value, customer and period from the SEBI
    table. True when that is enough to skip the LLM (a value and who / what it is for)."""
    from . import reg30
    from .config import load_settings

    if doc["kind"] not in ("order_win", "press_release") or not reg30.has_annexure(pages):
        return False
    try:
        facts = reg30.order_facts(pages, load_settings()["orders"]["usd_inr"], date.fromisoformat(doc["filed_at"][:10]))
    except Exception:
        return False
    if not facts:
        return False
    complete = facts.get("value_cr") is not None and facts.get("value_source") == "annexure" and \
        not facts.get("ambiguous") and bool(facts.get("customer") or facts.get("nature"))
    if complete:
        store_order_facts(conn, doc["sid"], doc["event_id"], facts, doc_id=doc["id"], url=doc["url"] or file_link(doc["path"]),
                          announced_on=doc["filed_at"][:10])
        conn.execute("UPDATE documents SET summary=? WHERE id=?",
                     (json.dumps([reg30.order_line(facts)], ensure_ascii=False), doc["id"]))
    return complete


def settle_unread(conn: sqlite3.Connection, doc: sqlite3.Row) -> None:
    """A filing the AI will not read. Show it as it came — except a results filing whose quarter already has
    its own results event (XBRL numbers), which stays low so the inbox doesn't get a bare duplicate."""
    from .results import norm_period, period_end

    if doc["kind"] == "results" and doc["sid"]:
        per = norm_period(doc["period"])
        has = conn.execute("SELECT 1 FROM results_reviews WHERE sid=? AND period=?", (doc["sid"], per)).fetchone() or \
            conn.execute("SELECT 1 FROM financials_q WHERE sid=? AND period_end=? AND months=3",
                         (doc["sid"], period_end(per))).fetchone()
        if has:
            settle_event(conn, doc["event_id"], severity="low",
                         detail="Not read by the AI; the quarter's numbers are in its results event.")
            return
    settle_event(conn, doc["event_id"])


FINANCIAL_KINDS = ("results", "press_release", "presentation")


def reads_financials(kind: str | None) -> bool:
    """Documents whose results tables matter even without order-book / guidance words."""
    return kind in FINANCIAL_KINDS


def relevant_pages(pages: list[str], hits: dict, max_tokens: int, include_financials: bool = False) -> list[int]:
    """Pages worth sending, best first until the token cap, returned in page order."""
    def weight(h: dict) -> float:
        return (4 * h.get("order_book", 0) + 3 * h.get("order_inflow", 0) + 2 * h.get("guidance", 0)
                + 1.5 * h.get("capex", 0) + h.get("macro", 0) + (1.0 if include_financials else 0.3) * h.get("financials", 0))
    ranked = sorted(((weight(h), p) for p, h in hits.items()
                     if any(k in STRONG for k in h) or (include_financials and h.get("financials"))), reverse=True)
    out, used = [], 0
    for _, p in ranked:
        cost = len(pages[p - 1]) // 4 + 10
        if used + cost > max_tokens and out:
            continue
        out.append(p)
        used += cost
    return sorted(out)


# ── retries ─────────────────────────────────────────────────────────────────

def retry_failed(conn: sqlite3.Connection, max_tries: int = 3) -> int:
    """A download or parse that failed (connection error, a truncated PDF, an HTTP error) is tried again after 30
    minutes, up to three times in its first three days — a failure was final before. The count is kept apart from the
    error text (every failure rewrites that). An AI read that failed is not re-queued here (run_queue retries it once)."""
    now = now_ist()
    n = 0
    for d in conn.execute("SELECT * FROM documents WHERE status='failed' AND url IS NOT NULL AND created_at >= ? "
                          "AND updated_at <= ?", ((now - timedelta(days=3)).isoformat(timespec="seconds"),
                                                  (now - timedelta(minutes=30)).isoformat(timespec="seconds"))).fetchall():
        err = d["error"] or ""
        if err.startswith(("retry:", "brief retry")):
            continue
        key = f"docretry:{d['id']}"
        row = conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        tries = int(json.loads(row["v"])) if row else 0
        if tries >= max_tries:
            continue
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                     (key, json.dumps(tries + 1), now.isoformat(timespec="seconds")))
        have_file = bool(d["path"]) and (ROOT / d["path"]).exists()
        if have_file:                 # the file is here: parse it again (a page OCR'd differently, a fixed parser)
            conn.execute("UPDATE documents SET status='queued', updated_at=? WHERE id=?",
                         (now.isoformat(timespec="seconds"), d["id"]))
        else:
            conn.execute("UPDATE documents SET status='queued', path=NULL, sha256=NULL, updated_at=? WHERE id=?",
                         (now.isoformat(timespec="seconds"), d["id"]))
        n += 1
    return n


# ── XBRL twins of order / capacity filings (no LLM) ─────────────────────────

def xbrl_order_facts(conn: sqlite3.Connection, http: Http, settings: dict, deadline=lambda: True, limit: int = 8,
                     since_days: int = 30) -> dict:
    """NSE's REG30_PARA_B XBRL of an order filing: counterparty, amount, period and nature as fields. Its facts go on the
    filing's event (the PDF's, when the XBRL is its copy) unless the annexure or the AI read already gave the value —
    and only when it is that order (an AI read that named a different customer keeps its own)."""
    from . import reg30
    from .financials import _other_host
    from .feeds import root_event

    since = (now_ist() - timedelta(days=since_days)).isoformat(timespec="seconds")
    now_s = now_ist().isoformat(timespec="seconds")
    out = {"read": 0, "orders": 0}
    rows = conn.execute(
        "SELECT e.* FROM events e WHERE e.type='order_win' AND e.sid IS NOT NULL AND e.ts >= ? "
        "AND e.url LIKE '%/xbrl/REG30_PARA_B%.xml' AND NOT EXISTS (SELECT 1 FROM kv WHERE k = 'reg30x:' || e.id AND "
        "(v NOT LIKE '{%' OR json_extract(v, '$.done') = 1 OR json_extract(v, '$.next') > ?)) "
        "ORDER BY e.ts DESC LIMIT ?", (since, now_s, limit)).fetchall()
    for e in rows:
        if not deadline():
            break
        key = f"reg30x:{e['id']}"
        prev = conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        try:
            tries = int((json.loads(prev["v"]) or {}).get("tries", 0)) if prev else 0
        except (ValueError, AttributeError):
            tries = 0
        status = "ok"
        try:
            r = http.get(e["url"])
            if r.status_code in (403, 429):
                break                         # NSE throttling: stop, nothing counted
            if r.status_code != 200:
                r = http.get(_other_host(e["url"]))
            if r.status_code != 200:
                status = f"HTTP {r.status_code}"
            else:
                facts = reg30.xbrl_order(r.content, settings["orders"]["usd_inr"])
                out["read"] += 1
                if facts and (facts.get("value_cr") is not None or facts.get("customer")):
                    target = root_event(conn, e["id"])
                    if facts.get("date"):     # the XBRL's date only when it is this filing's (±7 days)
                        try:
                            if abs((date.fromisoformat(facts["date"]) - date.fromisoformat(e["d"])).days) > 7:
                                facts["date"] = None
                        except ValueError:
                            facts["date"] = None
                    have = conn.execute("SELECT method, value_cr, customer FROM orders WHERE event_id=? AND method != "
                                        "'filing_text'", (target,)).fetchall()
                    valued = any(h["value_cr"] is not None for h in have)
                    other_customer = [h["customer"] for h in have if h["method"] in ("llm", "reg30") and h["customer"]]
                    ck = re.sub(r"[^a-z0-9]", "", (facts.get("customer") or "").lower())[:10]
                    same = not other_customer or not ck or any(
                        re.sub(r"[^a-z0-9]", "", c.lower())[:10] == ck for c in other_customer)
                    if not valued and same and not any(h["method"] == "reg30_xbrl" for h in have):
                        store_order_facts(conn, e["sid"], target, facts, doc_id=None, url=e["url"],
                                          announced_on=facts.get("date") or e["d"], method="reg30_xbrl")
                        out["orders"] += 1
        except Exception as exc:
            status = f"error: {exc.__class__.__name__}"
        v = {"status": status, "tries": tries + 1, "done": int(status == "ok" or tries + 1 >= 4)}
        if not v["done"]:
            v["next"] = (now_ist() + timedelta(minutes=(30, 120, 480)[min(tries, 2)])).isoformat(timespec="seconds")
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)", (key, json.dumps(v), now_s))
        conn.commit()
    return out


# ── siblings: the numbers sit in the filing next to this one ─────────────────

_HAS_FIGURE = re.compile(r"(₹|rs\.?|inr|usd|\$)\s*\d|\d[\d,.]*\s*(cr|crore|lakh|mn|million|bn|mw|gw|mtpa|tonnes?|%)", re.I)
_BOILERPLATE = re.compile(r"informed the exchange|intimated the exchange|has informed", re.I)
_NO_LEND = ("results", "results_review", "concall", "concall_transcript", "board_meeting", "routine")


def link_siblings(conn: sqlite3.Connection, sid: str, ts: str, window_min: int = 30) -> int:
    """An intimation that says nothing but the exchange's line ("… has informed the Exchange about …") next to a filing
    OF THE SAME TYPE that states the figures — an order letter and its revised copy minutes later (ROSSTECH: the value
    came 15 minutes on): the bare event gets a second line pointing to that filing. Never over an event's own read or
    brief, never a line that was itself borrowed, never a value."""
    t = datetime.fromisoformat(ts)
    evs = conn.execute(
        "SELECT * FROM events WHERE sid=? AND kind='filing' AND ts BETWEEN ? AND ? AND dedupe LIKE 'feed:%' "
        "AND (data IS NULL OR data NOT LIKE '%\"copy_of\"%') ORDER BY ts",
        (sid, (t - timedelta(minutes=window_min)).isoformat(), (t + timedelta(minutes=window_min)).isoformat())).fetchall()
    if len(evs) < 2:
        return 0

    def data(e) -> dict:
        return json.loads(e["data"] or "{}") if e["data"] else {}

    def own_line(e) -> str | None:
        """A line the event's own filing gave it (its read, brief or annexure) with a figure — lendable."""
        d = data(e)
        if d.get("sibling"):
            return None
        line = d.get("insight") or ((e["detail"] or "").split("\n")[0] if not _BOILERPLATE.search(e["detail"] or "") else "")
        return line if line and _HAS_FIGURE.search(line) else None

    n = 0
    for e in evs:
        d = data(e)
        if e["type"] in _NO_LEND or d.get("insight") or d.get("sibling") or d.get("pending_ai"):
            continue
        if (e["detail"] or "").strip() and not _BOILERPLATE.search(e["detail"] or ""):
            continue                          # it says something of its own
        if _HAS_FIGURE.search(e["detail"] or "") or e["value_cr"] is not None:
            continue
        doc = conn.execute("SELECT status FROM documents WHERE event_id=? ORDER BY id LIMIT 1", (e["id"],)).fetchone()
        if doc is not None and doc["status"] in ("queued", "prepared", "brief"):
            continue                          # its own read hasn't happened yet
        best = None
        for o in evs:
            if o["id"] == e["id"] or o["type"] != e["type"] or not own_line(o):
                continue
            if best is None or abs(datetime.fromisoformat(o["ts"]) - t) < abs(datetime.fromisoformat(best["ts"]) - t):
                best = o
        if best is None:
            continue
        line = own_line(best)
        when = datetime.fromisoformat(best["ts"]).strftime("%H:%M")
        d["sibling"] = {"id": best["id"], "ts": best["ts"], "url": best["url"], "line": line}
        detail = ((e["detail"] or "").strip() + "\n" if (e["detail"] or "").strip() else "") + \
            f"The filing at {when} gives the figures: {line}"
        conn.execute("UPDATE events SET detail=?, data=? WHERE id=?", (detail, json.dumps(d, default=str), e["id"]))
        n += 1
    return n


# ── order rows straight from the announcement text (no LLM) ─────────────────

def orders_from_filings(conn: sqlite3.Connection, usd_inr: float) -> int:
    rows = conn.execute(
        "SELECT e.* FROM events e WHERE e.type='order_win' AND e.sid IS NOT NULL "
        "AND (e.data IS NULL OR e.data NOT LIKE '%\"copy_of\"%') AND NOT EXISTS "
        "(SELECT 1 FROM orders o WHERE o.event_id = e.id)").fetchall()
    n = 0
    for e in rows:
        text = e["detail"] or e["title"] or ""
        value = e["value_cr"] if e["value_cr"] is not None else money_to_crore(text, usd_inr)
        sentence = _sentence_with_value(text)
        conn.execute(
            "INSERT OR IGNORE INTO orders(sid, event_id, announced_on, customer, order_type, value_cr, duration_months, "
            "annual_value_cr, description, quote, page, verified, url, method, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (e["sid"], e["id"], e["d"], None, None, value, None, None, text[:400], sentence, None,
             1.0 if value is not None else 0.5, e["url"], "filing_text", now_ist().isoformat(timespec="seconds")))
        n += 1
    return n


def _sentence_with_value(text: str) -> str:
    parts = re.split(r"(?<=[.;])\s+", text or "")
    for p in parts:
        if re.search(r"(rs\.?|inr|₹|usd|\$|crore|cr\b|lakh|million|mn\b|billion)", p, re.I):
            return p.strip()[:400]
    return (text or "").strip()[:400]


# ── queue runner ────────────────────────────────────────────────────────────

def run(conn: sqlite3.Connection, http: Http, settings: dict, max_seconds: float | None = None) -> dict:
    """Discover → download → prepare → extract, bounded by time and the LLM budget."""
    from . import company_notes, extract

    cfg = settings["documents"]
    t0 = time.monotonic()
    budget_s = max_seconds if max_seconds is not None else cfg["max_seconds_per_tick"]
    out = {"discovered": discover_nse(conn, settings), "orders_text": orders_from_filings(conn, settings["orders"]["usd_inr"])}
    out["retried"] = retry_failed(conn)
    if cfg.get("backfill") and not conn.execute("SELECT 1 FROM kv WHERE k='docs_disk_scanned_on' AND v=?",
                                                (json.dumps(now_ist().date().isoformat()),)).fetchone():
        out["discovered_disk"] = discover_disk(conn, settings)
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES('docs_disk_scanned_on', ?, ?)",
                     (json.dumps(now_ist().date().isoformat()), now_ist().isoformat(timespec="seconds")))
    conn.commit()

    def left() -> float:
        return budget_s - (time.monotonic() - t0)

    # download (live filings only — disk documents are already local)
    dl = 0
    dl_old_cut = (now_ist() - timedelta(days=3)).isoformat(timespec="seconds")
    for doc in conn.execute("SELECT * FROM documents WHERE status='queued' AND path IS NULL AND url IS NOT NULL "
                            "ORDER BY filed_at < ?, priority DESC, filed_at DESC LIMIT 20", (dl_old_cut,)).fetchall():
        # older filings (the insights back-fill) download in the first half of the tick only: the rest is for live work
        if left() <= (budget_s * 0.5 if doc["filed_at"] < dl_old_cut else 0):
            break
        try:
            res = download(conn, http, doc)
        except Exception as exc:
            res = f"error: {exc.__class__.__name__}"
        if res != "ok":
            conn.execute("UPDATE documents SET status='failed', error=?, updated_at=? WHERE id=?",
                         (res, now_ist().isoformat(timespec="seconds"), doc["id"]))
            settle_unread(conn, doc)
        dl += res == "ok"
        conn.commit()
    out["downloaded"] = dl

    # order books the earlier workflows already found (no LLM)
    if cfg.get("backfill") and left() > 0:
        out["insights"] = backfill_insights(conn, settings, deadline=lambda: left() > budget_s * 0.5)

    # prepare (text + keywords), live first; back-fill gets at most half of what is left
    prep: dict[str, int] = {}
    reserve = left() * 0.5
    old_cut = (now_ist() - timedelta(days=3)).isoformat(timespec="seconds")
    for doc in conn.execute("SELECT * FROM documents WHERE status='queued' AND path IS NOT NULL "
                            "ORDER BY backfill, filed_at < ?, priority DESC, filed_at DESC LIMIT 400", (old_cut,)).fetchall():
        if left() <= (reserve if doc["backfill"] or doc["filed_at"] < old_cut else 0):
            break
        try:
            res = prepare(conn, doc)
        except Exception as exc:
            res = "failed"
            conn.execute("UPDATE documents SET status='failed', error=?, updated_at=? WHERE id=?",
                         (f"{exc.__class__.__name__}: {exc}"[:300], now_ist().isoformat(timespec="seconds"), doc["id"]))
            settle_unread(conn, doc)
        prep[res] = prep.get(res, 0) + 1
        conn.commit()
    out["prepared"] = prep

    # extract within the budget: new filings first, then a couple of companies' notes from earlier reports,
    # then old PDFs with whatever time is left (so the notes back-fill is never starved by old PDFs)
    llm_on = settings["llm"].get("enabled", True)
    if llm_on:
        out["extracted"] = extract.run_queue(conn, settings, deadline=lambda: left() > 0, which="live")
    # one-line briefs (live ones first: run_briefs goes by priority), then what XBRL filings state (no LLM)
    if llm_on and left() > 0:
        out["briefs"] = extract.run_briefs(conn, settings, deadline=lambda: left() > 0)
    if left() > 0:
        out["xbrl_orders"] = xbrl_order_facts(conn, http, settings, deadline=lambda: left() > 0)
    if left() > 0:                    # XBRL-only filings (management change, allotment, acquisition …): a line each
        from . import xbrl_notes
        out["xbrl_notes"] = xbrl_notes.run(conn, http, settings, deadline=lambda: left() > 0)
    # older filings the insights back-fill re-queued: after every live read, on the back-fill budget
    if llm_on and left() > 0:
        out["extracted_old"] = extract.run_queue(conn, settings, deadline=lambda: left() > 0, which="old")
    if llm_on and settings.get("notes", {}).get("backfill", True) and left() > 0:
        # notes first: while companies still wait for theirs, old PDFs are not read (both share the back-fill cap)
        try:        # never let the notes back-fill stop the old-PDF back-fill and the pending-event settle below
            out["notes_backfill"] = company_notes.backfill(conn, settings, deadline=lambda: left() > 0, limit=2)
            out["notes_backfill"]["views"] = company_notes.views_missing(conn, settings, deadline=lambda: left() > 0)
        except Exception as exc:
            conn.rollback()
            out["notes_backfill"] = {"error": f"{exc.__class__.__name__}: {exc}"}
    notes_waiting = (llm_on and settings.get("notes", {}).get("backfill", True) and company_notes.pending(conn) > 0
                     and not out.get("notes_backfill", {}).get("deferred_budget"))
    if llm_on and left() > 0 and not notes_waiting:
        out["extracted_backfill"] = extract.run_queue(conn, settings, deadline=lambda: left() > 0, which="backfill")

    # any filing event still waiting for the AI read after 45 minutes — whatever happened to its document
    # (budget spent, LLM down, read by an older server, never became a document) — is shown as it came
    cutoff = (now_ist() - timedelta(minutes=45)).isoformat(timespec="seconds")
    for ev in conn.execute("SELECT id FROM events WHERE backfill=0 AND data LIKE '%\"pending_ai\"%' AND created_at < ?",
                           (cutoff,)).fetchall():
        doc = conn.execute("SELECT * FROM documents WHERE event_id=?", (ev["id"],)).fetchone()
        if doc is not None:
            settle_unread(conn, doc)
        else:
            settle_event(conn, ev["id"])
    conn.commit()

    # a filing that only intimates, next to one that states the figures: it carries the sibling's line
    recent = (now_ist() - timedelta(days=2)).isoformat(timespec="seconds")
    out["siblings"] = sum(link_siblings(conn, r["sid"], r["ts"]) for r in conn.execute(
        "SELECT DISTINCT sid, ts FROM events WHERE kind='filing' AND ts >= ? AND dedupe LIKE 'feed:%' "
        "AND (data IS NULL OR (data NOT LIKE '%\"copy_of\"%' AND data NOT LIKE '%\"sibling\"%' "
        "AND data NOT LIKE '%\"insight\"%'))", (recent,)).fetchall())
    conn.commit()

    out["secs"] = round(time.monotonic() - t0, 1)
    return out


def queue_counts(conn: sqlite3.Connection) -> dict:
    out: dict = {}
    for r in conn.execute("SELECT status, backfill, COUNT(*) n, SUM(est_tokens) t FROM documents GROUP BY status, backfill"):
        key = ("backfill" if r["backfill"] else "live")
        out.setdefault(key, {})[r["status"]] = {"n": r["n"], "tokens": r["t"] or 0}
    return out


# ── back-fill: order books the earlier workflows already found (no LLM) ─────

ORDER_BOOK_METRIC = re.compile(r"order\s*book|order\s*backlog|un-?executed|outstanding orders?|orders? in hand", re.I)
_QLABEL = re.compile(r"Q([1-4])\s*FY\s*'?(\d{2})", re.I)


def _q_end(label: str) -> str | None:
    m = _QLABEL.search(label or "")
    if not m:
        return None
    q, fy = int(m.group(1)), 2000 + int(m.group(2))
    return {1: f"{fy - 1}-06-30", 2: f"{fy - 1}-09-30", 3: f"{fy - 1}-12-31", 4: f"{fy}-03-31"}[q]


def _value_cr(raw, metric: str, usd_inr: float) -> float | None:
    if raw is None:
        return None
    text = str(raw)
    v = money_to_crore(text, usd_inr)
    if v is None:
        m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
        if not m:
            return None
        v = float(m.group(0).replace(",", ""))
        unit = f"{metric} {text}".lower()
        if re.search(r"\bmn\b|million", unit):
            v /= 10
        elif re.search(r"\bbn\b|billion", unit):
            v *= 100
        elif re.search(r"lakh", unit) and "crore" not in unit:
            v /= 100
    return round(v, 2) if v and v > 0 else None


def backfill_insights(conn: sqlite3.Connection, settings: dict, deadline=lambda: True) -> dict:
    """insights_values.json order-book series → order_book_history, each excerpt re-located in its PDF."""
    from .extract import ORDER_BOOK_TERM, anchored, number_in_quote, stated_date, verify

    usd = settings["orders"]["usd_inr"]
    out = {"stocks": 0, "points": 0}
    for s in conn.execute("SELECT sid, folder FROM stocks WHERE folder IS NOT NULL").fetchall():
        if not deadline():
            break
        f = COMPANIES_DIR / s["folder"] / "insights" / "insights_values.json"
        if not f.exists():
            continue
        sig = f"{int(f.stat().st_mtime)}"
        key = f"insights_ob:{s['sid']}"
        if conn.execute("SELECT 1 FROM kv WHERE k=? AND v=?", (key, json.dumps(sig))).fetchone():
            continue
        try:
            data = json.loads(f.read_text(errors="replace"))
        except ValueError:
            data = {}
        sources = data.get("sources") or {}
        for metric, series in (data.get("metrics") or {}).items():
            if not ORDER_BOOK_METRIC.search(metric or "") or not isinstance(series, dict):
                continue
            if re.search(r"inflow|intake|pipeline|bid", metric, re.I):
                continue
            seg = re.search(r"order\s*(?:book|backlog)\s*[-–:(]\s*([A-Za-z][^()]*?)\)?\s*(?:INR|₹|Rs|$)", metric, re.I)
            scope = seg.group(1).strip()[:60] if seg else "total"
            for q, raw in series.items():
                v, as_of = _value_cr(raw, metric, usd), _q_end(q)
                src = sources.get(f"{metric}|{q}") or {}
                if not v or not as_of or not src.get("file"):
                    continue
                pdfs = list((COMPANIES_DIR / s["folder"]).glob(f"*/{src['file']}"))
                quote, page, score, rel, doc_id = str(src.get("excerpt") or "")[:600], None, 0.0, None, None
                if pdfs:
                    rel = _rel(pdfs[0])
                    row = conn.execute("SELECT id, sha256 FROM documents WHERE ukey=?", (f"file:{rel}",)).fetchone()
                    doc_id = row["id"] if row else None
                    sha = (row["sha256"] if row and row["sha256"] else None) or hashlib.sha256(pdfs[0].read_bytes()).hexdigest()
                    try:
                        pages = page_texts(pdfs[0], sha)
                        score, page = verify(quote, None, pages)
                        if score and not number_in_quote(v, quote, usd):
                            score = min(score, 0.5)
                        if score == 0:
                            p2 = anchored(v, pages, None, usd)
                            if p2:
                                score, page = 0.5, p2
                    except Exception:
                        pass
                if not ORDER_BOOK_TERM.search(quote):
                    score = 0.0          # e.g. "bids of ₹700 Cr" filed under order book by the earlier run
                filed = None
                if doc_id:
                    filed = conn.execute("SELECT substr(filed_at,1,10) f FROM documents WHERE id=?", (doc_id,)).fetchone()["f"]
                if stated_date(quote):
                    as_of = stated_date(quote)
                elif filed and re.search(r"as on date|as of date|as of today|currently|current order book|right now",
                                         quote, re.I):
                    as_of = filed        # "as on date" = the day of the call / filing
                cur = conn.execute(
                    "INSERT OR IGNORE INTO order_book_history(sid, as_of, value_cr, scope, doc_id, method, quote, page, "
                    "verified, url, path, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (s["sid"], as_of, v, scope, doc_id, "insights", quote, page, score, file_link(rel), rel,
                     now_ist().isoformat(timespec="seconds")))
                out["points"] += cur.rowcount
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                     (key, json.dumps(sig), now_ist().isoformat(timespec="seconds")))
        conn.commit()
        out["stocks"] += 1
    return out
