"""
Financially Free Master Tracker (members' tool at mastertracker.financiallyfree.in) → the tracker.

What FF keeps there for ~220 stocks, copied as FF wrote it (their labels, not ours):
  • tracking status (active / passive), key triggers, thesis doc;
  • each quarter's guidance vs actual, coloured green = beat the earlier guidance, white = neutral (met it, or no
    guidance to judge), red = missed it;
  • business quality: good / moderate / poor with its one-line reason — an AI grade from ROCE, growth, stability,
    debt and cash flow (an FF admin's grade overrides the AI's);
  • base / bull / bear (and management) target prices with the year they are for.
What the tracker works out itself: the CAGR from today's close to each target, to 31 March of the target year
(the same sum as FF's "Base CAGR" column, within ~0.1 pt), and FF's V-score = that base CAGR in 5-point bands
(below 0 → V0, 0–5 % → V1, 5–10 % → V2, 10–15 % → V3 …).

FF's prices stay valuation information: they are never written as alert `target` levels.

Access: the feeds need the member login cookie. Export cookies for financiallyfree.in only (Netscape cookies.txt)
to data/tracker/ff/cookies.txt (git-ignored, like all of data/tracker/). Each pull also saves the raw JSON in
data/tracker/ff/ (member data: never commit it). The tick pulls once a week; `python -m tracker ff-master --fetch`
pulls now, `--file DIR` loads saved snapshots instead.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from datetime import date
from pathlib import Path

from . import ff_client
from .db import kv_get, kv_set
from .ff_client import COOKIES, FF_DIR, UA, LoginNeeded  # noqa: F401  (shared by FF tools; kept importable here)
from .util import now_ist

BASE = "https://mastertracker.financiallyfree.in"
FEEDS = {"tracked": "/api/stocks/tracked", "targets": "/api/valuation/fy-targets"}
EVERY_DAYS = 7                # FF updates a stock after its concall; once a week is enough
RETRY_HOURS = 24              # after a failed pull

COLOR = {"green": "beat", "white": "neutral", "yellow": "neutral", "red": "missed"}
CASES = ("base", "bull", "bear", "management")

SCHEMA = """
CREATE TABLE IF NOT EXISTS ff_mt_stocks (
    ff_symbol TEXT PRIMARY KEY,    -- FF's symbol: NSE symbol, or BSE code for BSE-only stocks
    sid TEXT,                      -- the tracker's stock, when it follows it
    company TEXT, sector TEXT, industry TEXT,
    status TEXT,                   -- active | passive
    priority INTEGER,              -- FF's stars
    key_triggers TEXT, thesis_doc TEXT, thesis_video TEXT, valuation_sheet TEXT,
    supports TEXT,                 -- JSON list of FF's support levels, when set
    quality_grade TEXT, quality_source TEXT, quality_summary TEXT, quality_at TEXT,
    ff_created_at TEXT, ff_updated_at TEXT,
    fetched_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_ff_mt_stocks_sid ON ff_mt_stocks(sid);
CREATE TABLE IF NOT EXISTS ff_mt_quarters (
    ff_symbol TEXT NOT NULL,
    quarter TEXT NOT NULL,         -- Q2FY27
    qkey INTEGER,                  -- 20272 = FY27 Q2, for ordering
    color TEXT,                    -- green | white | red as FF set it
    verdict TEXT,                  -- beat | neutral | missed
    guidance TEXT, actual TEXT,
    rev_growth_guidance REAL, pat_growth_guidance REAL, ebitda_margin REAL,
    fetched_at TEXT,
    PRIMARY KEY (ff_symbol, quarter)
);
CREATE TABLE IF NOT EXISTS ff_mt_targets (
    ff_symbol TEXT PRIMARY KEY,
    cases TEXT,                    -- JSON {case: {price, year, method, probability}}
    per_year TEXT,                 -- JSON {FY2027: price, …} of the base case
    updated_at TEXT, fetched_at TEXT
);
CREATE TABLE IF NOT EXISTS ff_mt_quality_log (
    ff_symbol TEXT NOT NULL, assessed_at TEXT NOT NULL,
    grade TEXT, source TEXT, summary TEXT,
    PRIMARY KEY (ff_symbol, assessed_at)
);
"""


def ensure(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='ff_mt_quality_log'").fetchone():
        return
    for stmt in filter(str.strip, SCHEMA.split(";")):      # execute(), not executescript(): it waits on a busy DB
        conn.execute(stmt)


# ---------- fetch ----------

def _get(opener, path: str) -> object:
    return ff_client.get(opener, BASE, path)


def fetch(cookies: Path | None = None) -> dict:
    """Pull both feeds with the member cookie; save the raw JSON; return {name: data}."""
    opener = ff_client.opener(cookies)                # renews first: fresh ff_session, login token pushed 30 days on
    out = {name: _get(opener, path) for name, path in FEEDS.items()}
    FF_DIR.mkdir(parents=True, exist_ok=True)
    stamp = now_ist().strftime("%Y-%m-%d")
    for name, data in out.items():
        (FF_DIR / f"master-{name}-{stamp}.json").write_text(json.dumps(data, ensure_ascii=False))
    return out


def load_files(folder: Path) -> dict:
    """The newest saved snapshot of each feed in `folder`."""
    out = {}
    for name in FEEDS:
        files = sorted(folder.glob(f"master-{name}-*.json"))
        if not files:
            raise FileNotFoundError(f"no master-{name}-*.json in {folder}")
        out[name] = json.loads(files[-1].read_text())
    return out


# ---------- store ----------

def qkey(quarter: str) -> int | None:
    m = re.fullmatch(r"Q([1-4])\s*FY\s*(\d{2})", (quarter or "").upper().replace(" ", ""))
    return (2000 + int(m.group(2))) * 10 + int(m.group(1)) if m else None


def _sid_map(conn) -> dict[str, str]:
    m: dict[str, str] = {}
    for sid, nse, bse in conn.execute("SELECT sid, nse_symbol, bse_code FROM stocks"):
        for k in (bse, nse, sid):           # sid / NSE symbol win over a BSE code that looks the same
            if k:
                m[str(k).upper()] = sid
    return m


def store(conn: sqlite3.Connection, data: dict) -> dict:
    """Replace the FF tables with this pull. Returns counts."""
    ensure(conn)
    ts = now_ist().isoformat(timespec="seconds")
    sids = _sid_map(conn)
    tracked = data["tracked"]
    targets = (data.get("targets") or {}).get("targets") or {}

    conn.execute("DELETE FROM ff_mt_stocks")
    conn.execute("DELETE FROM ff_mt_quarters")
    conn.execute("DELETE FROM ff_mt_targets")
    n_q = matched = 0
    for row in tracked:
        st = row.get("stock") or {}
        sym = str(st.get("symbol") or "").upper()
        if not sym:
            continue
        sid = sids.get(sym)
        matched += sid is not None
        bq = row.get("business_quality") or {}
        supports = [row.get(f"support_{i}") for i in (1, 2, 3) if row.get(f"support_{i}") is not None]
        conn.execute(
            "INSERT OR REPLACE INTO ff_mt_stocks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sym, sid, st.get("company_name"), st.get("sector"), st.get("industry"), row.get("tracking_status"),
             row.get("priority"), row.get("key_triggers"), row.get("thesis_doc_link"), row.get("thesis_video"),
             row.get("valuation_sheet_link"), json.dumps(supports) if supports else None,
             bq.get("grade"), bq.get("source"), bq.get("summary"), bq.get("assessed_at"),
             row.get("created_at"), row.get("updated_at"), ts))
        if bq.get("assessed_at"):
            conn.execute("INSERT OR IGNORE INTO ff_mt_quality_log VALUES(?,?,?,?,?)",
                         (sym, bq["assessed_at"], bq.get("grade"), bq.get("source"), bq.get("summary")))
        for q in row.get("quarterly_performances") or []:
            if not q.get("quarter"):
                continue
            color = (q.get("color") or "").lower() or None
            conn.execute(
                "INSERT OR REPLACE INTO ff_mt_quarters VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (sym, q["quarter"], qkey(q["quarter"]), color, COLOR.get(color or ""), q.get("guidance"),
                 q.get("actual"), q.get("revenue_growth_guidance"), q.get("pat_growth_guidance"),
                 q.get("ebitda_margin"), ts))
            n_q += 1

    for sym, t in targets.items():
        cases = {}
        for c in CASES:
            cv = (t.get("cases") or {}).get(c) or {}
            if cv.get("targetPrice") is not None:
                cases[c] = {"price": cv["targetPrice"], "year": cv.get("targetYear") or t.get("targetYear"),
                            "method": cv.get("valuationMethod"), "probability": cv.get("probability")}
        if "base" not in cases and t.get("targetPrice") is not None:
            cases["base"] = {"price": t["targetPrice"], "year": t.get("targetYear"), "method": None, "probability": None}
        conn.execute("INSERT OR REPLACE INTO ff_mt_targets VALUES(?,?,?,?,?)",
                     (str(sym).upper(), json.dumps(cases), json.dumps(t.get("perYear") or {}), t.get("updatedAt"), ts))
    return {"stocks": len(tracked), "followed": matched, "quarters": n_q, "targets": len(targets)}


# ---------- valuation ----------

def fy_end(year: str | None) -> date | None:
    """'FY2028' → 31 Mar 2028."""
    m = re.fullmatch(r"FY\s*(\d{2}|\d{4})", (year or "").upper())
    if not m:
        return None
    y = int(m.group(1))
    return date(y if y > 100 else 2000 + y, 3, 31)


def cagr(price: float | None, target: float | None, year: str | None, today: date) -> float | None:
    """% a year from `price` to `target` by 31 March of `year` (FF's Base / Bull / Bear CAGR)."""
    end = fy_end(year)
    if not price or not target or price <= 0 or target <= 0 or not end:
        return None
    yrs = (end - today).days / 365
    if yrs <= 0.05:                         # target year (nearly) over: plain return, not an annual rate
        return round((target / price - 1) * 100, 1)
    return round((math.exp(math.log(target / price) / yrs) - 1) * 100, 1)


def vscore(base_cagr: float | None) -> int | None:
    """FF's V-score: base CAGR in 5-point bands (<0 → V0, 0–5 → V1, 10–15 → V3 …)."""
    if base_cagr is None:
        return None
    return 0 if base_cagr < 0 else int(base_cagr // 5) + 1


# ---------- read ----------

def _close(conn, sid: str | None) -> tuple[float | None, str | None]:
    if not sid:
        return None, None
    r = conn.execute("SELECT close, d FROM technicals WHERE sid=?", (sid,)).fetchone()
    return (r[0], r[1]) if r else (None, None)


def _valuation(conn, ff_symbol: str, price: float | None, today: date) -> dict | None:
    r = conn.execute("SELECT cases, per_year, updated_at FROM ff_mt_targets WHERE ff_symbol=?", (ff_symbol,)).fetchone()
    if not r:
        return None
    cases = json.loads(r[0] or "{}")
    for c in cases.values():
        c["cagr"] = cagr(price, c.get("price"), c.get("year"), today)
    base = (cases.get("base") or {}).get("cagr")
    return {"cases": cases, "per_year": json.loads(r[1] or "{}"), "updated_at": r[2],
            "base_cagr": base, "vscore": vscore(base)}


def get(conn: sqlite3.Connection, sid: str) -> dict | None:
    """Everything FF's Master Tracker holds for one of the tracker's stocks, or None when FF doesn't track it."""
    ensure(conn)
    r = conn.execute("SELECT * FROM ff_mt_stocks WHERE sid=?", (sid,)).fetchone()
    if not r:
        return None
    row = dict(r)
    sym = row["ff_symbol"]
    price, d = _close(conn, sid)
    today = date.fromisoformat(d) if d else now_ist().date()
    row["supports"] = json.loads(row["supports"]) if row.get("supports") else []
    row["quarters"] = [dict(q) for q in conn.execute(
        "SELECT quarter, color, verdict, guidance, actual, rev_growth_guidance, pat_growth_guidance, ebitda_margin "
        "FROM ff_mt_quarters WHERE ff_symbol=? ORDER BY qkey DESC", (sym,))]
    row["quality_log"] = [dict(q) for q in conn.execute(
        "SELECT assessed_at, grade, source FROM ff_mt_quality_log WHERE ff_symbol=? ORDER BY assessed_at DESC", (sym,))]
    row["price"], row["price_d"] = price, d
    row["valuation"] = _valuation(conn, sym, price, today)
    row["fetch"] = kv_get(conn, "ff_master_fetch") or {}
    return row


def summary(conn: sqlite3.Connection) -> list[dict]:
    """One line per FF stock: grade, latest verdict, base CAGR / V-score (for lists and the evening agent)."""
    ensure(conn)
    out = []
    for sym, sid, company, status, grade, qsum in conn.execute(
            "SELECT ff_symbol, sid, company, status, quality_grade, quality_summary FROM ff_mt_stocks"):
        q = conn.execute("SELECT quarter, verdict FROM ff_mt_quarters WHERE ff_symbol=? AND verdict IS NOT NULL "
                         "ORDER BY qkey DESC LIMIT 1", (sym,)).fetchone()
        price, d = _close(conn, sid)
        v = _valuation(conn, sym, price, date.fromisoformat(d) if d else now_ist().date())
        out.append({"ff_symbol": sym, "sid": sid, "company": company, "status": status, "quality": grade,
                    "quality_summary": qsum, "last_quarter": q[0] if q else None, "last_verdict": q[1] if q else None,
                    "base_cagr": v and v["base_cagr"], "vscore": v and v["vscore"]})
    return out


_BHAV: dict = {}


def _bhav_closes(conn) -> dict[str, tuple[float, str]]:
    """Latest exchange close by NSE symbol and by BSE code, from the cached bhavcopy (for stocks the tracker
    doesn't follow, so they have no technicals row)."""
    from . import prices
    out: dict[str, tuple[float, str]] = {}
    for exch, key in (("BSE", "code"), ("NSE", "symbol")):          # NSE last: it wins for a symbol on both
        try:
            d = prices.latest_day(conn, exch)
        except Exception:
            d = None
        if not d:
            continue
        ck = (exch, d.isoformat())
        if ck not in _BHAV:
            _BHAV.clear() if len(_BHAV) > 4 else None
            _BHAV[ck] = {r[key]: (r["close"], r["d"]) for r in (prices.read_cache(exch, d) or []) if r.get("close")}
        out.update(_BHAV[ck])
    return out


def table(conn: sqlite3.Connection) -> dict:
    """Every stock in FF's Master Tracker, one row each, for the #/ff page: FF's Tracker view (status, last four
    quarter calls, key triggers) and Valuation view (targets, CAGRs, V-score, quality), plus our own quality grade.
    Prices are the tracker's latest close, else the latest cached exchange close (bhavcopy)."""
    ensure(conn)
    ours = {}
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='quality_grades'").fetchone():
        ours = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT sid, grade, reason FROM quality_grades")}
    flags = {r[0]: (r[1], r[2] or r[3] or r[4]) for r in conn.execute(
        "SELECT sid, in_portfolio, in_watchlist, in_notes, 0 FROM stocks")}
    quarters: dict[str, list] = {}
    for sym, qt, verdict in conn.execute(
            "SELECT ff_symbol, quarter, verdict FROM ff_mt_quarters ORDER BY ff_symbol, qkey DESC"):
        lst = quarters.setdefault(sym, [])
        if len(lst) < 4:
            lst.append([qt, verdict])
    bhav = _bhav_closes(conn)
    rows = []
    for r in conn.execute("SELECT ff_symbol, sid, company, sector, industry, status, priority, key_triggers, "
                          "thesis_doc, quality_grade, quality_source, quality_summary, quality_at FROM ff_mt_stocks"):
        r = dict(r) if hasattr(r, "keys") else dict(zip(
            ("ff_symbol", "sid", "company", "sector", "industry", "status", "priority", "key_triggers", "thesis_doc",
             "quality_grade", "quality_source", "quality_summary", "quality_at"), r))
        sym, sid = r["ff_symbol"], r["sid"]
        price, d = _close(conn, sid)
        if price is None and sym in bhav:
            price, d = bhav[sym]
        v = _valuation(conn, sym, price, date.fromisoformat(d) if d else now_ist().date())
        cases = (v or {}).get("cases") or {}
        og = ours.get(sid) if sid else None
        held, followed = flags.get(sid, (0, 0)) if sid else (0, 0)
        qs = quarters.get(sym, [])
        rows.append({
            **r, "key_triggers": (r["key_triggers"] or "").strip().split("\n")[0][:160] or None,
            "held": bool(held), "followed": bool(held or followed),
            "price": price, "price_d": d, "quarters": qs,
            "last_verdict": qs[0][1] if qs else None, "beats4": sum(q[1] == "beat" for q in qs),
            "misses4": sum(q[1] == "missed" for q in qs),
            **{f"{c}_price": (cases.get(c) or {}).get("price") for c in ("base", "bull", "bear")},
            **{f"{c}_cagr": (cases.get(c) or {}).get("cagr") for c in ("base", "bull", "bear")},
            "target_year": (cases.get("base") or {}).get("year"),
            "vscore": (v or {}).get("vscore"),
            "our_grade": og[0] if og else None, "our_reason": og[1] if og else None,
        })
    return {"rows": rows, "fetch": kv_get(conn, "ff_master_fetch") or {}}


# ---------- job ----------

def due(conn) -> bool:
    st = kv_get(conn, "ff_master_fetch") or {}
    last = st.get("ok_at") if st.get("ok") else st.get("tried_at")
    if not last:
        return True
    from datetime import datetime
    age_h = (now_ist() - datetime.fromisoformat(last)).total_seconds() / 3600
    return age_h >= (EVERY_DAYS * 24 if st.get("ok") else RETRY_HOURS)


def run(conn: sqlite3.Connection, data: dict | None = None) -> dict:
    """Pull (unless `data` is given) and store. A refused login raises one tracker event a day, nothing else."""
    ts = now_ist().isoformat(timespec="seconds")
    st = kv_get(conn, "ff_master_fetch") or {}
    try:
        data = data or fetch()
    except LoginNeeded as exc:
        kv_set(conn, "ff_master_fetch", {**st, "ok": False, "tried_at": ts, "error": str(exc)})
        ff_client.login_needed_event(conn, "Master Tracker", exc, source="ff_master")
        return {"ok": False, "error": str(exc)}
    except Exception as exc:                        # network / format: retry tomorrow
        kv_set(conn, "ff_master_fetch", {**st, "ok": False, "tried_at": ts, "error": f"{exc.__class__.__name__}: {exc}"})
        return {"ok": False, "error": f"{exc.__class__.__name__}: {exc}"}
    res = store(conn, data)
    kv_set(conn, "ff_master_fetch", {"ok": True, "ok_at": ts, "tried_at": ts, **res})
    return {"ok": True, **res}
