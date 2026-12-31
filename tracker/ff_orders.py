"""
FF Order Tracking (tools-ot.financiallyfree.in, member tool; membership to 31 Dec 2027): a second, independent
reading of order books and individual orders, pulled once a week (jobs.ff_orders_job) when the member cookie file
exists. Member data: raw pulls in data/tracker/ff/ot/ and the tables below stay git-ignored. FF figures are
observations, never alert levels.

The aim is to need FF no longer: every FF company joins our discovery universe (discovery.py), FF's own source
filings are re-read by our extractors (queue_rereads, read with `python -m tracker ff-orders --reread`), and
ff_orders_validate.py scores how close our own pipeline gets, week by week.

Feeds (GET, JSON, the member cookie): /api/order-book-timeline?verified=true (≈1.6 MB: 507 companies, each with its
order-book entries), /api/orders (every order FF lists since May 2025, ≈8 MB), /api/companies (the orders summed per
company: raw only), /api/business-updates (capacity and similar updates, not orders: raw only). /api/watchlist is
disabled on FF's side, /api/filters only lists names; neither is pulled.

Tables (created here):
  ff_ot_companies  one row per FF company: codes, our sid, FF's verified flag, revenue (FY, basis), market cap
  ff_ot_points     every order-book figure FF holds: the entry's own total (kind 'point') and the older figures it
                   carries (kind 'history'), with the as-of FF states or the retrieval date, the source PDF, the quote
  ff_ot_orders     every order FF lists (contract value, duration, annual value, % of revenue, the filing link)

FF's definitions, read from its page code (31 Dec 2026), mirrored by `series`, `growth`, `latest`:
  - one figure per quarter end: a figure dated d is filed under the latest quarter end on or before d, and a later
    entry replaces an earlier one; a figure without an as-of date is dated by its source's retrieval date;
    'history' figures (labels "Q1FY26", "31st March 2025", "FY25", "H1FY26", "9MFY25") count when not dated after
    the retrieval;
  - the latest book is the entry with the latest date; book ÷ revenue = that total ÷ FF's FY revenue (unit cr);
  - growth over 3 / 6 / 12 months: latest vs the figure nearest to (latest date − months), when within half the window.
"""
from __future__ import annotations

import gzip
import json
import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from .ff_client import COOKIES, FF_DIR, LoginNeeded  # noqa: F401  (COOKIES: the job checks it exists)
from .util import now_ist

BASE = "https://tools-ot.financiallyfree.in"
TOOL = "ot"
RAW_DIR = FF_DIR / TOOL
FEEDS = {"timeline": "/api/order-book-timeline?verified=true",
         "orders": "/api/orders?min_order_size=0&include_na=true",
         "companies": "/api/companies?months_back=24&min_percentage=0",
         "updates": "/api/business-updates?days_back=30"}
EVERY_DAYS = 7
UNIT_TO_CR = {"cr": 1.0, "crore": 1.0, "crores": 1.0, "mn": 0.1, "million": 0.1, "bn": 100.0, "billion": 100.0,
              "lakh": 0.01, "lakhs": 0.01, "lac": 0.01}


def ensure(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS ff_ot_companies (
        ff_id INTEGER PRIMARY KEY, company_id TEXT, nse TEXT, bse TEXT, name TEXT, sid TEXT, verified INTEGER,
        verified_at TEXT, created TEXT, updated TEXT, revenue_cr REAL, revenue_year INTEGER, revenue_basis TEXT,
        revenue_source TEXT, mcap_cr REAL, mcap_source TEXT, n_points INTEGER, fetched_at TEXT);
    CREATE INDEX IF NOT EXISTS ix_ff_ot_companies_sid ON ff_ot_companies(sid);
    CREATE TABLE IF NOT EXISTS ff_ot_points (
        ff_id INTEGER NOT NULL, seq INTEGER NOT NULL, sub INTEGER NOT NULL, sid TEXT, kind TEXT, label TEXT,
        as_of TEXT, dated_by TEXT, retrieved_at TEXT, value_cr REAL, unit TEXT, segments TEXT, split TEXT,
        source_url TEXT, quote TEXT, method TEXT, notes TEXT, fetched_at TEXT, PRIMARY KEY (ff_id, seq, sub));
    CREATE INDEX IF NOT EXISTS ix_ff_ot_points_sid ON ff_ot_points(sid, as_of);
    CREATE TABLE IF NOT EXISTS ff_ot_orders (
        ff_order_id INTEGER PRIMARY KEY, sid TEXT, company_name TEXT, sym TEXT, announced_on TEXT, customer TEXT,
        order_type TEXT, value_cr REAL, duration_min REAL, duration_max REAL, annual_value_cr REAL, order_pct REAL,
        revenue_cr REAL, revenue_year INTEGER, revenue_basis TEXT, mcap_cr REAL, pdf_url TEXT, disseminated_at TEXT,
        model_mismatch INTEGER, first_seen TEXT, fetched_at TEXT);
    CREATE INDEX IF NOT EXISTS ix_ff_ot_orders_sid ON ff_ot_orders(sid, announced_on);
    CREATE TABLE IF NOT EXISTS ob_fundamentals (
        sid TEXT PRIMARY KEY, revenue_cr REAL, revenue_year INTEGER, revenue_basis TEXT, mcap_cr REAL,
        page_date TEXT, updated_at TEXT);
    """)


# ── dates, the way FF's page reads them ─────────────────────────────────────

_MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_MONTH = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                           "september", "october", "november", "december"])}


def dmy(s: str | None) -> date | None:
    """'31-03-2025' → date (FF's as_of_date)."""
    m = re.fullmatch(r"\s*(\d{1,2})-(\d{1,2})-(\d{4})\s*", s or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def retrieved(s: str | None) -> date | None:
    """'27-May-2025 17:51:32' → date (a source's retrieval)."""
    m = re.search(r"(\d{1,2})-([A-Za-z]{3,})-(\d{4})", s or "")
    if not m or m.group(2)[:3].lower() not in _MON:
        return None
    try:
        return date(int(m.group(3)), _MON[m.group(2)[:3].lower()], int(m.group(1)))
    except ValueError:
        return None


def label_date(s: str | None) -> date | None:
    """A history label → its date: '31st March 2025', 'Q1FY26', 'YTD Mar 25', '9MFY25', 'H1FY26', 'FY25'."""
    t = str(s or "").strip()
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s*([A-Za-z]+)\s*(\d{4})", t)
    if m and m.group(2).lower() in _MONTH:
        try:
            return date(int(m.group(3)), _MONTH[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            return None
    m = re.search(r"Q([1-4])\s*FY\s*(\d{2,4})", t, re.I)
    if m:
        q, fy = int(m.group(1)), 2000 + int(m.group(2)) % 100
        return {1: date(fy - 1, 6, 30), 2: date(fy - 1, 9, 30), 3: date(fy - 1, 12, 31), 4: date(fy, 3, 31)}[q]
    m = re.search(r"ytd\s*mar(?:ch)?\s*['-]?\s*(\d{2,4})", t, re.I)
    if m:
        return date(2000 + int(m.group(1)) % 100, 3, 31)
    m = re.search(r"9M\s*FY\s*(\d{2,4})", t, re.I)
    if m:
        return date(2000 + int(m.group(1)) % 100 - 1, 12, 31)
    m = re.search(r"H([12])\s*FY\s*(\d{2,4})", t, re.I)
    if m:
        fy = 2000 + int(m.group(2)) % 100
        return date(fy - 1, 9, 30) if m.group(1) == "1" else date(fy, 3, 31)
    m = re.search(r"FY\s*(\d{2,4})", t, re.I)
    if m:
        return date(2000 + int(m.group(1)) % 100, 3, 31)
    return None


def quarter_end(d: date) -> date:
    """The latest quarter end on or before d (FF files a figure under it)."""
    ends = [date(y, m, dd) for y in (d.year - 1, d.year) for m, dd in ((3, 31), (6, 30), (9, 30), (12, 31))]
    ok = [e for e in ends if e <= d]
    return max(ok) if ok else ends[0]


def fy_label(d: date) -> str:
    fy = d.year + 1 if d.month >= 4 else d.year
    return f"{({6: 'Q1', 9: 'Q2', 12: 'Q3', 3: 'Q4'}).get(d.month, 'Q?')}FY{str(fy)[2:]}"


def _value(v) -> float:
    """FF's history values: 850, '850cr', {'value': 850}."""
    if v is None:
        return 0.0
    if isinstance(v, dict):
        v = v.get("value")
    if isinstance(v, (int, float)):
        return float(v)
    m = re.match(r"^\s*([\d.]+)\s*[a-zA-Z]*\s*$", str(v))
    return float(m.group(1)) if m else 0.0


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


# ── pull ────────────────────────────────────────────────────────────────────

def fetch(op=None) -> dict:
    """Every feed as JSON; each is also kept raw (gzip) in data/tracker/ff/ot/."""
    from . import ff_client
    op = op or ff_client.opener()
    out = {}
    for name, path in FEEDS.items():
        out[name] = ff_client.get(op, BASE, path, timeout=240)
        ff_client.save_raw(TOOL, name, out[name])
    return out


def load_dir(folder: str | Path) -> dict:
    """The newest raw file per feed in a folder (name-*.json[.gz] or an api_*.json from a manual save)."""
    folder = Path(folder)
    out = {}
    alias = {"timeline": ("timeline", "api_order_book_timeline"), "orders": ("orders", "api_orders"),
             "companies": ("companies", "api_companies"), "updates": ("updates", "api_business_updates")}
    for name, prefixes in alias.items():
        files = sorted(f for f in folder.iterdir() if f.name.startswith(prefixes) and f.suffix in (".json", ".gz"))
        if files:
            raw = files[-1].read_bytes()
            out[name] = json.loads(gzip.decompress(raw) if files[-1].suffix == ".gz" else raw)
    return out


def due(conn: sqlite3.Connection) -> bool:
    from .db import kv_get
    last = (kv_get(conn, "ff_orders_fetch") or {}).get("at")
    return not last or (now_ist() - datetime.fromisoformat(last)).days >= EVERY_DAYS


# ── store ───────────────────────────────────────────────────────────────────

def _screener_sym(url: str | None) -> str | None:
    m = re.search(r"/company/([^/]+)/", url or "")
    return m.group(1).upper() if m else None


def _companies(data: dict) -> list[dict]:
    tl = (data.get("timeline") or {}).get("data") or []
    items = [{"key": f"ff:{c['id']}", "nse": c.get("nse_code"), "bse": c.get("bse_code"), "name": c.get("company_name")}
             for c in tl]
    seen = set()
    for o in data.get("orders") or []:
        sym = _screener_sym(o.get("company_url"))
        if sym and sym not in seen:
            seen.add(sym)
            items.append({"key": f"sym:{sym}", **({"bse": sym} if sym.isdigit() else {"nse": sym}),
                          "name": o.get("company_name")})
    return items


def store(conn: sqlite3.Connection, data: dict) -> dict:
    """Every FF company into the discovery universe, then the FF tables replaced (orders kept and updated)."""
    from . import discovery
    ensure(conn)
    stamp = now_ist().isoformat(timespec="seconds")
    disc = discovery.add(conn, _companies(data), "ff_ot")
    sids = disc["sids"]
    tl = (data.get("timeline") or {}).get("data") or []
    out = {"companies": len(tl), "points": 0, "orders": 0, "added": disc["added"], "tagged": disc["tagged"],
           "unresolved": disc["unresolved"]}
    if tl:
        conn.execute("DELETE FROM ff_ot_points")
        conn.execute("DELETE FROM ff_ot_companies")
    for c in tl:
        sid = sids.get(f"ff:{c['id']}")
        entries = c.get("order_book_timeline") or []
        conn.execute("INSERT INTO ff_ot_companies VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (c["id"], c.get("company_id"), c.get("nse_code"), c.get("bse_code"), c.get("company_name"), sid,
                      int(bool(c.get("manually_verified"))), c.get("verified_at"), c.get("created"), c.get("updated"),
                      c.get("revenue_cr"), c.get("revenue_year"), c.get("revenue_basis"), c.get("revenue_source"),
                      c.get("market_cap_cr"), c.get("market_cap_source"), len(entries), stamp))
        for seq, p in enumerate(entries):
            src = (p.get("sources") or [{}])[0] or {}
            rdate = retrieved(src.get("retrieved_at"))
            ev = p.get("evidence") or {}
            unit = p.get("unit_scale") or "cr"
            scale = UNIT_TO_CR.get(str(unit).lower())
            hist = p.get("history_order_book")
            sub = 0
            if isinstance(hist, dict):
                h = hist.get("order_backlog") if ("order_intake" in hist or "order_backlog" in hist) else hist
                hsrc = hist.get("order_backlog_sources") or {}
                for label, v in (h or {}).items():
                    val = _value(v)
                    d = label_date(label)
                    conn.execute("INSERT OR REPLACE INTO ff_ot_points VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (c["id"], seq, sub, sid, "history", str(label), _iso(d), "label", _iso(rdate),
                                  val * scale if scale and val else None, unit, None, None,
                                  (hsrc.get(label) or {}).get("url") if isinstance(hsrc.get(label), dict) else src.get("source_url"),
                                  None, ev.get("method"), None, stamp))
                    sub += 1
                    out["points"] += 1
            ob = p.get("order_book") or {}
            total = ob.get("total")
            d = dmy(p.get("as_of_date"))
            conn.execute("INSERT OR REPLACE INTO ff_ot_points VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (c["id"], seq, 999, sid, "point", p.get("as_of_date"), _iso(d or rdate),
                          "as_of" if d else "retrieved", _iso(rdate),
                          float(total) * scale if scale and isinstance(total, (int, float)) and total > 0 else None, unit,
                          json.dumps(ob.get("by_segment")) if ob.get("by_segment") else None,
                          json.dumps(ob.get("split")) if ob.get("split") else None,
                          src.get("source_url"), (ev.get("text") or "")[:600] or None, ev.get("method"),
                          json.dumps(ev.get("notes"))[:2000] if ev.get("notes") else None, stamp))
            out["points"] += 1
    for o in data.get("orders") or []:
        sym = _screener_sym(o.get("company_url"))
        sid = sids.get(f"sym:{sym}")
        val = o.get("contract_value")
        annual = _money_cr(o.get("annual_value_formatted"))
        prev = conn.execute("SELECT first_seen FROM ff_ot_orders WHERE ff_order_id=?", (o["id"],)).fetchone()
        conn.execute("INSERT OR REPLACE INTO ff_ot_orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (o["id"], sid, o.get("company_name"), sym, o.get("announcement_date"), o.get("customer_name"),
                      o.get("order_type"), round(val / 1e7, 4) if isinstance(val, (int, float)) and val > 0 else None,
                      o.get("contract_duration_min"), o.get("contract_duration_max"), annual, o.get("order_percentage"),
                      _rev_cr(o.get("company_revenue_formatted")), o.get("revenue_year"), o.get("revenue_basis"),
                      o.get("market_cap_cr"), o.get("pdf_url"), o.get("exchange_disseminated_at"),
                      int(bool(o.get("model_mismatch"))), prev[0] if prev else stamp, stamp))
        out["orders"] += 1
    return out


def _money_cr(s: str | None) -> float | None:
    """'₹2.3 Cr' / '₹4.0 L' → crore."""
    m = re.search(r"([\d,.]+)\s*(Cr|L|K)?", s or "")
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return {"Cr": v, "L": v / 100, "K": v / 1e4}.get(m.group(2) or "Cr", v)


def _rev_cr(s: str | None) -> float | None:
    return _money_cr((s or "").split("(")[0]) if s else None


def run(conn: sqlite3.Connection, data: dict | None = None) -> dict:
    """Pull (or take `data`), store, queue our re-reads of FF's sources, validate and write the report."""
    from . import ff_client, ff_orders_validate
    from .db import kv_set
    ts = now_ist().isoformat(timespec="seconds")
    try:
        data = data or fetch()
    except LoginNeeded as exc:
        ff_client.login_needed_event(conn, "Order Tracking", exc, source="ff_orders")
        kv_set(conn, "ff_orders_fetch", {"at": ts, "ok": False, "error": str(exc)})
        return {"ok": False, "error": str(exc)}
    res = store(conn, data)
    res["queued"] = queue_rereads(conn)
    res["fundamentals"] = refresh_fundamentals(conn)
    conn.commit()
    kv_set(conn, "ff_orders_fetch", {"at": ts, "ok": True, **{k: v for k, v in res.items() if k != "unresolved"},
                                     "unresolved": len(res["unresolved"])})
    conn.commit()
    try:
        rep = ff_orders_validate.run(conn)
        res["report"] = rep.get("path")
    except Exception as exc:                     # the pull is kept even when the check fails
        res["report_error"] = f"{exc.__class__.__name__}: {exc}"
    res["ok"] = True
    return res


# ── FF's numbers, the way its page works them out ──────────────────────────

def points(conn: sqlite3.Connection, sids: list[str] | None = None, ff_ids: list[int] | None = None) -> dict:
    """{ff_id: [row…]} in FF's own order (entry, then its history before its own total)."""
    ensure(conn)
    where, args = "1=1", []
    if sids:
        where += f" AND sid IN ({','.join('?' * len(sids))})"
        args += sids
    if ff_ids:
        where += f" AND ff_id IN ({','.join('?' * len(ff_ids))})"
        args += ff_ids
    out: dict[int, list[dict]] = {}
    for r in conn.execute(f"SELECT * FROM ff_ot_points WHERE {where} ORDER BY ff_id, seq, sub", args):
        out.setdefault(r["ff_id"], []).append(dict(r))
    return out


def series(rows: list[dict], today: date | None = None) -> list[dict]:
    """FF's order-book series: one figure per quarter end, oldest first. Each: q_end, value_cr, as_of (the figure's
    own date), kind, source_url, quote."""
    today = today or now_ist().date()
    by_q: dict[date, dict] = {}
    for r in rows:
        if not r.get("value_cr") or r["value_cr"] <= 0 or not r.get("as_of"):
            continue
        d = date.fromisoformat(r["as_of"])
        if r["kind"] == "history":
            cap = min(date.fromisoformat(r["retrieved_at"]), today) if r.get("retrieved_at") else today
            if d > cap:
                continue
        elif d > today:
            continue
        q = quarter_end(d)
        by_q[q] = {"q_end": q.isoformat(), "quarter": fy_label(q), "value_cr": r["value_cr"], "as_of": r["as_of"],
                   "kind": r["kind"], "dated_by": r.get("dated_by"), "source_url": r.get("source_url"),
                   "quote": r.get("quote")}
    return [by_q[k] for k in sorted(by_q)]


def _js_months_back(d: date, months: int) -> date:
    """JavaScript's setMonth(getMonth() − n): the day is kept and overflows into the next month (31 Dec − 3 → 1 Oct)."""
    y, m = divmod(d.year * 12 + d.month - 1 - months, 12)
    first = date(y, m + 1, 1)
    return first + timedelta(days=d.day - 1)


def growth(ser: list[dict], months: int) -> float | None:
    """FF's growth: latest vs the figure nearest to (latest − months), if no further than half the window."""
    if len(ser) < 2 or not ser[-1]["value_cr"]:
        return None
    last = date.fromisoformat(ser[-1]["q_end"])
    target = _js_months_back(last, months)
    best, gap = None, None
    for p in ser[:-1]:
        g = abs((date.fromisoformat(p["q_end"]) - target).days)
        if gap is None or g < gap:
            best, gap = p, g
    if best is None or not best["value_cr"] or gap > 0.5 * months * 30.4:
        return None
    return round((ser[-1]["value_cr"] - best["value_cr"]) / best["value_cr"] * 100, 1)


def latest(rows: list[dict]) -> dict | None:
    """FF's headline entry: the entry ('point') with a total and the latest date (ties: the later entry). An entry
    with neither an as-of nor a retrieval date still counts (FF dates it 1970); its shown date is then the last
    quarter end of FF's series (FF's page does the same)."""
    best = None
    for r in rows:
        if r["kind"] != "point" or not r.get("value_cr"):
            continue
        if best is None or (r.get("as_of") or "0000") >= (best.get("as_of") or "0000"):
            best = r
    if best is not None and not best.get("as_of"):
        ser = series(rows)
        best = {**best, "shown_as_of": ser[-1]["q_end"] if ser else None}
    elif best is not None:
        best = {**best, "shown_as_of": best["as_of"]}
    return best


def view(conn: sqlite3.Connection, sids: list[str] | None = None) -> dict:
    """{ff_id: {company…, latest, series, g3, g6, g12, book_to_revenue}} — FF's Orderbook page, row by row."""
    ensure(conn)
    pts = points(conn, sids=sids)
    where, args = "1=1", []
    if sids:
        where, args = f"sid IN ({','.join('?' * len(sids))})", list(sids)
    out = {}
    for c in conn.execute(f"SELECT * FROM ff_ot_companies WHERE {where}", args):
        rows = pts.get(c["ff_id"], [])
        ser = series(rows)
        lt = latest(rows)
        out[c["ff_id"]] = {
            **dict(c), "latest": lt, "series": ser,
            **{f"g{m}": growth(ser, m) for m in (3, 6, 12)},
            "book_to_revenue": round(lt["value_cr"] / c["revenue_cr"], 2) if lt and c["revenue_cr"] and c["revenue_cr"] > 0 else None,
        }
    return out


# ── our own reading of FF's sources ─────────────────────────────────────────

def _kind_for(url: str, title: str = "") -> str:
    blob = f"{url} {title}".lower()
    if re.search(r"present|investor|ppt|earnings|corporate_?pres|analyst", blob):
        return "presentation"
    if re.search(r"result|outcome|financial", blob):
        return "results"
    if re.search(r"transcript|concall|earnings_?call", blob):
        return "transcript"
    return "press_release"


BOOK_KINDS = ("presentation", "results", "press_release", "transcript")
REREAD = 2      # documents.backfill value of a re-read: the tick's queues (backfill 0 / 1) never pick it up


def queue_rereads(conn: sqlite3.Connection) -> dict:
    """FF's source filings that our documents table has never read → documents rows (status 'held', backfill=2)
    for `reread()`: order-book sources first, then order filings, newest first."""
    from .documents import _insert, quarter_before
    ensure(conn)
    have = {r[0] for r in conn.execute("SELECT url FROM documents WHERE url IS NOT NULL")}
    have |= {r[0] for r in conn.execute("SELECT ukey FROM documents")}
    out = {"books": 0, "orders": 0}
    for r in conn.execute("SELECT p.sid, p.source_url, MAX(p.retrieved_at) retrieved_at, MAX(p.as_of) as_of FROM ff_ot_points p "
                          "WHERE p.sid IS NOT NULL AND p.kind='point' AND p.source_url LIKE 'http%' "
                          "AND lower(p.source_url) LIKE '%.pdf' GROUP BY p.sid, p.source_url ORDER BY MAX(p.as_of) DESC").fetchall():
        url = r["source_url"]
        if url in have or _alt(url) in have:
            continue
        filed = url_date(url) or r["retrieved_at"] or (r["as_of"] and (date.fromisoformat(r["as_of"]) + timedelta(days=45)).isoformat())
        if not filed:
            continue                       # no date to file it under: the read would mislabel its quarter
        if _insert(conn, ukey=url, sid=r["sid"], kind=_kind_for(url), origin="bse" if "bseindia" in url else "nse",
                   url=url, title="FF source (re-read)", filed_at=filed, period=quarter_before(date.fromisoformat(filed[:10])),
                   status="held", priority=80, backfill=REREAD):
            out["books"] += 1
            have.add(url)
    for r in conn.execute("SELECT sid, pdf_url, announced_on, customer FROM ff_ot_orders WHERE sid IS NOT NULL "
                          "AND pdf_url LIKE 'http%' AND COALESCE(order_type,'') != 'Not Order' "
                          "ORDER BY announced_on DESC").fetchall():
        url = r["pdf_url"]
        if url in have or _alt(url) in have:
            continue
        filed = r["announced_on"] or now_ist().date().isoformat()
        if _insert(conn, ukey=url, sid=r["sid"], kind="order_win", origin="bse" if "bseindia" in url else "nse",
                   url=url, title=f"FF order filing (re-read){' · ' + r['customer'] if r['customer'] else ''}"[:300],
                   filed_at=filed, period=quarter_before(date.fromisoformat(filed[:10])), status="held", priority=50,
                   backfill=REREAD):
            out["orders"] += 1
            have.add(url)
    return out


def url_date(url: str | None) -> str | None:
    """The filing date in an NSE archive name: …/AVALON_12112026225914_Q2IP.pdf → 2026-11-12."""
    m = re.search(r"_(\d{2})(\d{2})(20\d{2})\d{6}_", url or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return None


def _alt(url: str) -> str:
    """NSE serves the same archive file from .com and .in."""
    return url.replace("nsearchives.nseindia.com", "nsearchives.nseindia.in") if ".com" in url else \
        url.replace("nsearchives.nseindia.in", "nsearchives.nseindia.com")


def reread(conn: sqlite3.Connection, settings: dict, limit: int = 50, kinds: tuple[str, ...] | None = None,
           reserve_inr: float = 2000.0, deadline=lambda: True) -> dict:
    """Read held re-read documents one at a time: download → prepare (SEBI's order annexure needs no LLM) → the AI
    read on the back-fill budget, leaving `reserve_inr` of the day's cap for live filings."""
    from . import documents, extract
    from .config import USER_AGENT
    from .util import Http
    ensure(conn)
    http = Http(USER_AGENT, min_interval=1.0)
    cfg = settings["llm"]
    out = {"done": 0, "downloaded": 0, "no_llm": 0, "llm": 0, "failed": 0, "budget_stop": False}
    stale = (now_ist() - timedelta(hours=1)).isoformat(timespec="seconds")   # a re-read cut off mid-way
    conn.execute("UPDATE documents SET status='held' WHERE status='rereading' AND backfill=? AND updated_at < ?", (REREAD, stale))
    conn.commit()
    q = "SELECT * FROM documents WHERE status='held' AND backfill=?"
    args: list = [REREAD]
    if kinds:
        q += f" AND kind IN ({','.join('?' * len(kinds))})"
        args += list(kinds)
    for doc in conn.execute(q + " ORDER BY priority DESC, filed_at DESC LIMIT ?", (*args, limit)).fetchall():
        if not deadline():
            break
        stamp = now_ist().isoformat(timespec="seconds")
        conn.execute("UPDATE documents SET status='rereading', updated_at=? WHERE id=?", (stamp, doc["id"]))  # the tick's queues ignore it
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc["id"],)).fetchone()
        conn.commit()                    # never hold the write lock across the download
        try:
            res = documents.download(conn, http, doc)
        except Exception as exc:
            res = f"error: {exc.__class__.__name__}"
        if res != "ok":
            conn.execute("UPDATE documents SET status='failed', error=?, updated_at=? WHERE id=?", (res, stamp, doc["id"]))
            out["failed"] += 1
            conn.commit()
            continue
        out["downloaded"] += 1
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc["id"],)).fetchone()
        try:
            st = documents.prepare(conn, doc)
        except Exception as exc:
            conn.execute("UPDATE documents SET status='failed', error=?, updated_at=? WHERE id=?",
                         (f"{exc.__class__.__name__}: {exc}"[:300], stamp, doc["id"]))
            out["failed"] += 1
            conn.commit()
            continue
        conn.commit()
        if st != "prepared":
            out["no_llm"] += 1
            out["done"] += 1
            continue
        doc = conn.execute("SELECT * FROM documents WHERE id=?", (doc["id"],)).fetchone()
        b = extract.budget(conn, settings)
        est_in = min(doc["est_tokens"] or 0, cfg["max_input_tokens"]) + 900
        need = extract.cost_inr(est_in, cfg["max_output_tokens"] * 0.6, settings)
        if b["spent_inr"] + need > b["cap_inr"] - reserve_inr or b["backfill_inr"] + need > b["backfill_cap_inr"]:
            conn.execute("UPDATE documents SET status='held', updated_at=? WHERE id=?", (stamp, doc["id"]))
            conn.commit()
            out["budget_stop"] = True
            break
        try:
            prompt, keep, pages = extract.build_prompt(conn, doc, settings)
            data = extract.call_llm(conn, doc, prompt, settings, purpose="backfill")
            conn.commit()
            conn.execute("SAVEPOINT reread_doc")
            try:
                extract.persist(conn, doc, data if isinstance(data, dict) else {}, pages, settings)
                conn.execute("RELEASE reread_doc")
            except Exception:
                conn.execute("ROLLBACK TO reread_doc")
                conn.execute("RELEASE reread_doc")
                raise
            out["llm"] += 1
            out["done"] += 1
        except extract.BudgetExceeded:
            conn.execute("UPDATE documents SET status='prepared', updated_at=? WHERE id=?", (stamp, doc["id"]))
            out["budget_stop"] = True
            conn.commit()
            break
        except Exception as exc:
            conn.execute("UPDATE documents SET status='failed', error=?, updated_at=? WHERE id=?",
                         (f"reread: {exc.__class__.__name__}: {exc}"[:300], stamp, doc["id"]))
            out["failed"] += 1
        conn.commit()
    out["held_left"] = conn.execute("SELECT COUNT(*) FROM documents WHERE status='held' AND backfill=?", (REREAD,)).fetchone()[0]
    return out


# ── Screener pages of discovery companies (our own revenue and market cap) ──

def mcap_from_page(sym: str) -> float | None:
    """Market cap (₹ cr) in a cached Screener page's top ratios."""
    from . import quality
    for kind in ("c", "s"):
        p = quality._cache_path(sym, kind)
        if p.exists():
            m = re.search(r"Market Cap\s*</span>\s*<span[^>]*>\s*(?:₹|&#8377;)?\s*<span class=\"number\">([\d,\.]+)</span>",
                          p.read_text(errors="replace"))
            if m:
                return float(m.group(1).replace(",", ""))
    return None


def refresh_pages(conn: sqlite3.Connection, limit: int = 1) -> list[str]:
    """One stale (or missing) Screener page of an FF order-book company we don't follow, through quality.fetch
    (same throttle and 30-day cache as the quality grade)."""
    from . import quality
    ensure(conn)
    done = []
    rows = conn.execute("SELECT DISTINCT c.sid, s.nse_symbol, s.bse_code FROM ff_ot_companies c JOIN stocks s ON s.sid=c.sid "
                        "WHERE c.sid IS NOT NULL ORDER BY c.updated DESC").fetchall()
    for r in rows:
        if len(done) >= limit:
            break
        sym = r["nse_symbol"] or r["bse_code"] or r["sid"]
        p = quality._cache_path(sym, "c")
        if p.exists() and (datetime.now().timestamp() - p.stat().st_mtime) < quality.MAX_AGE_DAYS * 86400:
            continue
        try:
            quality.fetch(sym, "c")
        except Exception:
            pass
        done.append(sym)
        refresh_fundamentals(conn, [r["sid"]])
    return done


def refresh_fundamentals(conn: sqlite3.Connection, sids: list[str] | None = None) -> int:
    """Our own FY revenue (FF's revenue column) and market cap from each cached Screener page → ob_fundamentals
    (read by the Order books page; no fetching here)."""
    from . import quality
    ensure(conn)
    if sids is None:
        sids = [r[0] for r in conn.execute("SELECT sid FROM stocks WHERE in_discovery=1 OR in_portfolio=1 OR "
                                           "in_watchlist=1 OR in_notes=1")]
    stamp = now_ist().isoformat(timespec="seconds")
    n = 0
    for sid in sids:
        s = conn.execute("SELECT nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
        if not s:
            continue
        sym = s["nse_symbol"] or s["bse_code"] or sid
        pages = [quality._cache_path(sym, k) for k in ("c", "s")]
        if not any(p.exists() for p in pages):
            continue
        rev = our_revenue(conn, sid)
        page_date = datetime.fromtimestamp(max(p.stat().st_mtime for p in pages if p.exists())).date().isoformat()
        conn.execute("INSERT OR REPLACE INTO ob_fundamentals VALUES(?,?,?,?,?,?,?)",
                     (sid, rev.get("value"), rev.get("year"), rev.get("basis"), mcap_from_page(sym), page_date, stamp))
        n += 1
    return n


def our_revenue(conn: sqlite3.Connection, sid: str) -> dict:
    """Our figure for FF's revenue column: the latest full FY's sales from the Screener page (consolidated, else
    standalone), the year and the basis."""
    from . import quality
    s = conn.execute("SELECT nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
    if not s:
        return {}
    d, basis = quality.load(s["nse_symbol"] or s["bse_code"] or sid, fetch_missing=False)
    if not d:
        return {}
    years = sorted(y for y, v in (d.get("sales") or {}).items() if v is not None)
    if not years:
        return {}
    y = years[-1]
    return {"value": d["sales"][y], "year": y, "basis": basis}
