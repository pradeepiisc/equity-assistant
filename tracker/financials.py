"""
Quarterly results from NSE's integrated-filing XBRL (no LLM).

The Integrated_Filing_Financials RSS item links to an XBRL instance with revenue, other income,
finance costs, D&A, PBT, PAT, EPS and paid-up capital for the quarter and the year to date,
standalone or consolidated (companies file both). EBITDA = PBT + finance costs + D&A − other income.
"""
from __future__ import annotations

import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import date

from .util import Http, now_ist

TAGS = {
    "RevenueFromOperations": "revenue", "OtherIncome": "other_income", "FinanceCosts": "finance",
    "DepreciationDepletionAndAmortisationExpense": "da", "ProfitBeforeTax": "pbt",
    "ProfitLossForPeriod": "pat", "ProfitOrLossAttributableToOwnersOfParent": "pat_owners",
    "BasicEarningsLossPerShareFromContinuingOperations": "eps", "BasicEarningsLossPerShare": "eps_alt",
    "PaidUpValueOfEquityShareCapital": "paid_up", "FaceValueOfEquityShareCapital": "face_value",
    # banking and non-Ind AS formats
    "InterestEarned": "interest_earned", "TotalIncome": "total_income", "Income": "income",
    "ProfitLossForThePeriod": "pat_alt", "BasicEarningsPerShareBeforeExtraordinaryItems": "eps_bank",
    "ProfitLossFromOrdinaryActivitiesBeforeTax": "pbt_bank", "ExceptionalItemsBeforeTax": "exceptional",
}


def parse_results_xbrl(content: bytes) -> dict:
    root = ET.fromstring(content)
    ctx: dict[str, tuple[str | None, str | None, bool]] = {}
    for c in root:
        if not c.tag.endswith("}context"):
            continue
        start = end = None
        for el in c.iter():
            tag = el.tag.rsplit("}", 1)[-1]
            if tag == "startDate":
                start = (el.text or "").strip()
            elif tag in ("endDate", "instant"):
                end = (el.text or "").strip()
        has_dims = any(el.tag.endswith(("explicitMember", "typedMember")) for el in c.iter())
        ctx[c.get("id")] = (start, end, has_dims)
    general: dict[str, str] = {}
    periods: dict[tuple[str, str], dict] = {}
    # the older (pre-2025) filings give every context the quarter's dates and state the real span of each —
    # quarter or year to date — in its own DateOfStart/EndOfReportingPeriod facts
    span: dict[str, dict[str, str]] = {}
    for el in root:
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("DateOfStartOfReportingPeriod", "DateOfEndOfReportingPeriod") and el.get("contextRef"):
            span.setdefault(el.get("contextRef"), {})["start" if "Start" in tag else "end"] = (el.text or "").strip()[:10]
    for el in root:
        ref = el.get("contextRef")
        if not ref or ref not in ctx:
            continue
        tag = el.tag.rsplit("}", 1)[-1]
        start, end, has_dims = ctx[ref]
        start, end = span.get(ref, {}).get("start") or start, span.get(ref, {}).get("end") or end
        val = (el.text or "").strip()
        if tag in ("Symbol", "ISIN", "NameOfTheCompany", "NatureOfReportStandaloneConsolidated", "ReportingQuarter",
                   "WhetherResultsAreAuditedOrUnaudited", "DateOfEndOfReportingPeriod"):
            general.setdefault(tag, val)
            continue
        key = TAGS.get(tag)
        if not key or has_dims or not start or not end:
            continue
        try:
            num = float(val)
        except ValueError:
            continue
        periods.setdefault((start, end), {})[key] = num
    out = []
    for (start, end), v in periods.items():
        d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
        months = round(((d1.year - d0.year) * 12 + d1.month - d0.month + 1))
        cr = lambda k: round(v[k] / 1e7, 2) if v.get(k) is not None else None  # noqa: E731  ₹ → ₹ crore
        revenue = cr("revenue") if v.get("revenue") is not None else cr("interest_earned") or cr("total_income") or cr("income")
        ebitda = None
        if v.get("pbt") is not None:              # before exceptional items (a one-off gain or charge isn't operating)
            ebitda = round((v["pbt"] - (v.get("exceptional") or 0) + (v.get("finance") or 0) + (v.get("da") or 0)
                            - (v.get("other_income") or 0)) / 1e7, 2)
        pat = v.get("pat_owners")
        if pat is None or (pat == 0 and v.get("pat")):   # some filers leave the owners' line at 0
            pat = v.get("pat")
        if pat is None:
            pat = v.get("pat_alt")
        if v.get("pbt") is None and v.get("pbt_bank") is not None:
            v["pbt"] = v["pbt_bank"]
        out.append({
            "period_end": end, "months": months, "revenue_cr": revenue, "other_income_cr": cr("other_income"),
            "ebitda_cr": ebitda if v.get("revenue") is not None else None, "finance_cr": cr("finance"), "da_cr": cr("da"),
            "pbt_cr": cr("pbt"), "pat_cr": round(pat / 1e7, 2) if pat is not None else None,
            "eps": next((v[k] for k in ("eps", "eps_alt", "eps_bank") if v.get(k) is not None), None),
            "paid_up_cr": cr("paid_up"), "face_value": v.get("face_value"),
        })
    basis = "consolidated" if "consol" in general.get("NatureOfReportStandaloneConsolidated", "").lower() else "standalone"
    return {"isin": general.get("ISIN"), "symbol": general.get("Symbol"), "company": general.get("NameOfTheCompany"),
            "basis": basis, "audited": general.get("WhetherResultsAreAuditedOrUnaudited"), "periods": out}


def _store(conn: sqlite3.Connection, sid: str, parsed: dict, url: str, ts: str) -> int:
    n = 0
    for p in parsed["periods"]:
        conn.execute(
            "INSERT OR REPLACE INTO financials_q(sid, period_end, months, basis, revenue_cr, other_income_cr, "
            "ebitda_cr, finance_cr, da_cr, pbt_cr, pat_cr, eps, paid_up_cr, face_value, url, filed_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (sid, p["period_end"], p["months"], parsed["basis"], p["revenue_cr"], p["other_income_cr"],
             p["ebitda_cr"], p["finance_cr"], p["da_cr"], p["pbt_cr"], p["pat_cr"], p["eps"],
             p["paid_up_cr"], p["face_value"], url, ts))
        n += 1
    return n


def backfill_history(conn: sqlite3.Connection, http: Http, limit: int = 3, quarters: int = 9) -> dict:
    """The last `quarters` results filings for each held / watched NSE stock (main board and SME), once per stock:
    NSE's integrated filings (2025 on) by symbol, then the older per-company results list. One reporting basis
    (consolidated when filed). Gives the exact year-ago figures YoY, the estimates and the P/E band need.
    No results events: these are old news."""
    from datetime import datetime

    from . import feeds

    def when(v):
        for fmt in ("%d-%b-%Y", "%d-%B-%Y"):
            try:
                return datetime.strptime((v or "").strip().title(), fmt).date()
            except ValueError:
                continue
        return None

    out = {"stocks": 0, "filings": 0}
    rows = conn.execute(
        "SELECT * FROM stocks WHERE nse_symbol IS NOT NULL AND (in_portfolio=1 OR in_watchlist=1) "
        f"AND NOT EXISTS (SELECT 1 FROM kv WHERE k='{HIST_KEY}' || sid AND (v NOT LIKE '%retry_after%' OR "
        "json_extract(v, '$.retry_after') > ?)) ORDER BY in_portfolio DESC, sid LIMIT ?",
        (now_ist().isoformat(timespec="seconds"), limit)).fetchall()
    for s in rows:
        stamp = now_ist().isoformat(timespec="seconds")
        index = "sme" if (s["nse_series"] or "") in ("SM", "ST", "SZ") else "equities"
        from urllib.parse import quote
        sym = quote(s["nse_symbol"], safe="")            # J&KBANK: an unencoded "&" returned nothing
        try:
            integ = feeds._api(http, f"integrated-filing-results?index={index}&symbol={sym}"
                                     "&type=Integrated%20Filing-%20Financials&size=60")
            older = feeds._api(http, f"corporates-financial-results?index={index}&symbol={sym}&period=Quarterly") \
                if index == "equities" else []
        except Exception as exc:
            out["error"] = f"{s['sid']}: {exc}"
            break                                   # NSE hiccup: the next tick tries again
        cands = []
        for x in (integ.get("data") if isinstance(integ, dict) else None) or []:
            cands.append((when(x.get("qe_Date")), "consolidated" if "consol" in (x.get("consolidated") or "").lower() else "standalone",
                          x.get("xbrl") or "", x.get("creation_Date") or x.get("broadcast_Date") or ""))
        for x in older if isinstance(older, list) else []:
            cands.append((when(x.get("toDate")), "standalone" if "non" in (x.get("consolidated") or "").lower() else "consolidated",
                          x.get("xbrl") or "", x.get("broadCastDate") or x.get("filingDate") or ""))
        cands = [c for c in cands if c[0] and c[2].lower().endswith(".xml")]
        chosen, basis = choose_filings(cands, quarters)
        out["stocks"] += 1
        failed = 0
        newest = max((c[0] for c in chosen), default=None)
        for d, _, url, filed in chosen:
            # old quarters are old news; the latest one, if it is recent, gets its results event (it may never have had
            # one — a missed feed item) or adds the exact XBRL figures to the event the PDF read made
            recent = d == newest and (now_ist().date() - d).days <= 120
            st = xbrl_state(conn, url)
            if st and (st.get("status") == "ok" or (st.get("next") or "") > stamp
                       or st.get("tries", 0) > len(RETRY_AFTER_MIN)):
                continue
            status = "ok"
            try:
                r = get_xbrl(http, url, (st or {}).get("tries", 0))
                if r.status_code != 200:
                    status = f"HTTP {r.status_code}"
                else:
                    store_filing(conn, s["sid"], r.content, url, _filed_ts(filed) or stamp, events=recent)
                    out["filings"] += 1
            except Throttled:
                out["error"] = f"{s['sid']}: NSE throttled"
                return out                      # the stock isn't marked done: the next tick tries again
            except (ET.ParseError, ValueError) as exc:
                status = f"parse error: {exc}"
            except Exception as exc:
                status = f"error: {exc.__class__.__name__}"
            failed += status != "ok"
            _mark(conn, url, status)
        rec = {"filings": len(chosen), "basis": basis, "failed": failed}
        retry = [xbrl_state(conn, c[2]) for c in chosen]
        nxt = [x.get("next") for x in retry if x and x.get("status") != "ok" and x.get("next")
               and x.get("tries", 0) <= len(RETRY_AFTER_MIN)]
        if nxt:
            rec["retry_after"] = min(nxt)       # a quarter that failed is fetched again when its retry is due
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                     (f"{HIST_KEY}{s['sid']}", json.dumps(rec), stamp))
        conn.commit()
    return out


# v2 (2026-11-28): one basis per quarter, led by the basis of the latest filing (v1 took "consolidated" whenever any
# consolidated filing existed, so a company that now files standalone only kept nothing after its last consolidated
# quarter — EIMCOELECO stopped at Mar 2024). Every tracked stock is back-filled once more under this key.
HIST_KEY = "xbrl_hist2:"


def _filed_ts(filed: str) -> str | None:
    from datetime import datetime
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M"):
        try:
            return datetime.strptime((filed or "")[:20].strip(), fmt).isoformat() + "+05:30"
        except ValueError:
            continue
    return None


def choose_filings(cands: list[tuple], quarters: int) -> tuple[list[tuple], str]:
    """(period end, basis, xbrl url, filed) candidates → one filing per period for the latest `quarters` periods.

    The basis of the latest period leads (consolidated when it was filed both ways); a period filed only on the other
    basis still comes in, so a switch (consolidated → standalone) leaves no gap. A re-filed period: the latest filing."""
    if not cands:
        return [], "standalone"
    newest = max(c[0] for c in cands)
    lead = "consolidated" if any(c[0] == newest and c[1] == "consolidated" for c in cands) else \
        next(c[1] for c in cands if c[0] == newest)
    by: dict = {}
    for c in cands:
        cur = by.get((c[0], c[1]))
        if cur is None or (_filed_ts(c[3]) or "") > (_filed_ts(cur[3]) or ""):
            by[(c[0], c[1])] = c
    chosen = []
    for d in sorted({c[0] for c in cands}, reverse=True)[:quarters]:
        c = by.get((d, lead)) or by.get((d, "standalone" if lead == "consolidated" else "consolidated"))
        if c:
            chosen.append(c)
    return chosen, lead


# NSE posts the results feed item before the XBRL file is live on its archive (a 404 for minutes to hours), and the
# .com and .in archive hosts don't always have a file at the same moment: a failed fetch is retried, alternating
# hosts, with backoff, for about two days — never written off on the first try (22 quarters were, Nov 2026).
RETRY_AFTER_MIN = (20, 60, 180, 480, 1440, 2880)


def _other_host(url: str) -> str:
    if "nsearchives.nseindia.com" in url:
        return url.replace("nsearchives.nseindia.com", "nsearchives.nseindia.in")
    return url.replace("nsearchives.nseindia.in", "nsearchives.nseindia.com")


def xbrl_state(conn: sqlite3.Connection, url: str) -> dict | None:
    """kv 'xbrl:<url>': {"status", "tries", "next"}; a legacy plain string ("ok", "HTTP 404") is read as one try."""
    row = conn.execute("SELECT v, updated_at FROM kv WHERE k=?", (f"xbrl:{url}",)).fetchone()
    if not row:
        return None
    try:
        v = json.loads(row["v"])
    except ValueError:
        v = row["v"]
    if isinstance(v, dict):
        return v
    return {"status": str(v), "tries": 1, "next": row["updated_at"]}


def xbrl_due_sql(alias: str = "f") -> str:
    """SQL condition: the feed item's XBRL has not been read and is due (never tried, or its retry time has come)."""
    return (f"NOT EXISTS (SELECT 1 FROM kv WHERE kv.k = 'xbrl:' || {alias}.url AND (kv.v = '\"ok\"' "
            f"OR (kv.v LIKE '{{%' AND (json_extract(kv.v, '$.status') = 'ok' OR json_extract(kv.v, '$.tries') >= {len(RETRY_AFTER_MIN) + 1} "
            f"OR json_extract(kv.v, '$.next') > '{now_ist().isoformat(timespec='seconds')}'))))")


def _mark(conn: sqlite3.Connection, url: str, status: str) -> None:
    now = now_ist()
    prev = xbrl_state(conn, url) if status != "ok" else None
    tries = (prev or {}).get("tries", 0) + 1 if prev and prev.get("status") != "ok" else 1
    v: dict = {"status": status, "tries": tries}
    if status != "ok" and tries <= len(RETRY_AFTER_MIN):
        from datetime import timedelta
        v["next"] = (now + timedelta(minutes=RETRY_AFTER_MIN[tries - 1])).isoformat(timespec="seconds")
    conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                 (f"xbrl:{url}", json.dumps(v), now.isoformat(timespec="seconds")))


class Throttled(Exception):
    """NSE refused (403 / 429): stop this batch; the try isn't counted against the file."""


def get_xbrl(http: Http, url: str, tries: int = 0):
    """The XBRL file, from the feed's host or (on a miss, and on alternate retries) the other archive host."""
    first = _other_host(url) if tries % 2 else url
    resp = http.get(first)
    if resp.status_code in (403, 429):
        raise Throttled(f"HTTP {resp.status_code}")
    if resp.status_code != 200:
        alt = http.get(_other_host(first))
        if alt.status_code == 200:
            return alt
    return resp


def store_filing(conn: sqlite3.Connection, sid: str, content: bytes, url: str, ts: str, events: bool = True) -> int:
    """Store one results XBRL under the company's canonical sid (by the ISIN the file states — a pre-split ISIN maps
    to the same stock) and refresh that quarter's results event."""
    from . import identity, results

    parsed = parse_results_xbrl(content)
    sid = identity.sid_for_isin(conn, parsed.get("isin")) or identity.canonical(conn, sid) or sid
    n = _store(conn, sid, parsed, url, ts)
    derived = derive_periods(conn, sid, parsed["basis"])
    if events:
        quarters = {p["period_end"] for p in parsed["periods"] if p["months"] == 3} | \
            {d["period_end"] for d in derived if d["months"] == 3}
        for pe in sorted(quarters):  # the quarter's single results event (numbers exact from XBRL)
            results.from_xbrl(conn, sid, pe, parsed["basis"], url, ts)
    return n


DERIVED = "#derived:ytd-less-prior-ytd"
_DIFF = ("revenue_cr", "other_income_cr", "ebitda_cr", "finance_cr", "da_cr", "pbt_cr", "pat_cr", "eps")


def _months_before(d: date, months: int) -> date:
    import calendar
    m = d.month - months
    y = d.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    return date(y, m, calendar.monthrange(y, m)[1])


def derive_periods(conn: sqlite3.Connection, sid: str, basis: str | None = None) -> list[dict]:
    """A period the filings give only inside a year-to-date total: the total less the prior year-to-date.

    Some Q2 filings are "Half yearly" XBRL with the six months alone (BALUFORGE, DEEPAKFERT, GUJAPOLLO, Nov 2026):
    Q2 = H1 − Q1. Likewise Q3 = 9M − H1, Q4 = FY − 9M, and for half-yearly SMEs H2 = FY − H1. Stored like a filed
    period, its url marked #derived, never over a period that was filed."""
    out = []
    bases = [basis] if basis else [r[0] for r in conn.execute("SELECT DISTINCT basis FROM financials_q WHERE sid=?", (sid,))]
    for b in bases:
        rows = {(r["period_end"], r["months"]): r for r in conn.execute(
            "SELECT * FROM financials_q WHERE sid=? AND basis=?", (sid, b)).fetchall()}
        quarterly = any(m == 3 and not (rr["url"] or "").endswith(DERIVED) for (_, m), rr in rows.items())
        for (pe, m), r in sorted(rows.items()):
            step = 3 if quarterly else 6
            end = date.fromisoformat(pe)
            # only a fiscal year-to-date total: 6 months at Sep, 9 at Dec, 12 at Mar. Some Q4 XBRLs carry the quarter
            # as a "6-month" row at 31 Mar (SYRMA, NRAIL): H2 − Q3 from it would be a wrong Q4
            if m != ((end.month - 3) % 12 or 12) or m <= step or m % step or (pe, step) in rows:
                continue
            prior = rows.get((_months_before(end, step).isoformat(), m - step))
            if prior is None or r["revenue_cr"] is None or prior["revenue_cr"] is None:
                continue
            vals = {k: (round(r[k] - prior[k], 2) if r[k] is not None and prior[k] is not None else None) for k in _DIFF}
            if (vals["revenue_cr"] or 0) <= 0:
                continue                      # a restated prior period or a different scope: not a real quarter
            same_shares = r["face_value"] == prior["face_value"] and r["paid_up_cr"] and prior["paid_up_cr"] and \
                abs(r["paid_up_cr"] / prior["paid_up_cr"] - 1) <= 0.01
            if not same_shares or (vals["eps"] is not None and vals["pat_cr"] is not None
                                   and (vals["eps"] < 0) != (vals["pat_cr"] < 0)):
                vals["eps"] = None            # a split / bonus / issue inside the period: EPS doesn't subtract
            conn.execute(
                "INSERT OR IGNORE INTO financials_q(sid, period_end, months, basis, revenue_cr, other_income_cr, ebitda_cr, "
                "finance_cr, da_cr, pbt_cr, pat_cr, eps, paid_up_cr, face_value, url, filed_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (sid, pe, step, b, *[vals[k] for k in _DIFF], r["paid_up_cr"], r["face_value"],
                 (r["url"] or "") + DERIVED, r["filed_at"]))
            rows[(pe, step)] = {**dict(r), **vals, "months": step}
            out.append({"period_end": pe, "months": step, "basis": b})
    return out


def fetch(conn: sqlite3.Connection, http: Http, limit: int = 30) -> dict:
    """Results XBRL for every tracked stock's new Integrated_Filing_Financials feed item (and the retries due)."""
    rows = conn.execute(
        "SELECT f.sid, f.url, f.ts FROM feed_items f WHERE f.feed='results' AND f.sid IS NOT NULL "
        f"AND f.url LIKE '%.xml' AND {xbrl_due_sql('f')} "
        "ORDER BY f.ts DESC LIMIT ?", (limit,)).fetchall()
    stored = failed = 0
    seen: set[str] = set()
    for r in rows:
        key = r["url"].split("/xbrl/")[-1]
        if key in seen:             # the same file listed under both archive hosts
            continue
        seen.add(key)
        status = "ok"
        try:
            resp = get_xbrl(http, r["url"], (xbrl_state(conn, r["url"]) or {}).get("tries", 0))
            if resp.status_code != 200:
                status = f"HTTP {resp.status_code}"
            else:
                stored += store_filing(conn, r["sid"], resp.content, r["url"], r["ts"])
        except Throttled:
            break
        except (ET.ParseError, ValueError) as exc:
            status = f"parse error: {exc}"
        except Exception as exc:
            status = f"error: {exc.__class__.__name__}"
        failed += status != "ok"
        _mark(conn, r["url"], status)
        if status == "ok":
            _mark(conn, _other_host(r["url"]), "ok")
    return {"filings": len(rows), "periods": stored, "failed": failed}


def latest(conn: sqlite3.Connection, sid: str) -> dict:
    """Latest quarter + trailing-12M revenue/PAT from XBRL: the basis with the latest quarter (consolidated on a tie —
    a company that stopped filing consolidated must not report a TTM that ended years ago). {} when none."""
    latest_by = dict(conn.execute("SELECT basis, MAX(period_end) FROM financials_q WHERE sid=? AND months=3 GROUP BY basis",
                                  (sid,)).fetchall())
    order = sorted(("consolidated", "standalone"), key=lambda b: (latest_by.get(b) or "", b == "consolidated"), reverse=True)
    for basis in order:
        qs = conn.execute("SELECT * FROM financials_q WHERE sid=? AND basis=? AND months=3 ORDER BY period_end DESC LIMIT 8",
                          (sid, basis)).fetchall()
        if qs:
            q = dict(qs[0])
            last4 = [r for r in qs[:4]]
            if len(last4) == 4 and all(r["revenue_cr"] is not None for r in last4):
                q["revenue_ttm_cr"] = round(sum(r["revenue_cr"] for r in last4), 2)
                q["pat_ttm_cr"] = round(sum(r["pat_cr"] or 0 for r in last4), 2)
                q["eps_ttm"] = round(sum(r["eps"] or 0 for r in last4), 2)
            q["quarters"] = [dict(r) for r in qs]
            return q
    return {}


# ── reconciliation: a due period that never arrived ──────────────────────────
# The live feed misses filings (the RSS window rolls over while the Mac sleeps; Eimco Elecon's Q2 FY27 on 13 Oct 2026
# never reached it) and the one-time back-fill never looks again. Each tracked NSE stock whose latest due period is
# missing has NSE's per-company results list re-read: daily before the filing deadline (some file weeks early), twice a
# day after it, for up to 120 days after the period end.

def period_ends(today: date, half: bool, n: int = 2) -> list[date]:
    """The latest `n` period ends a company could have reported by `today` (a week after the period at the earliest)."""
    from datetime import timedelta
    out = []
    y, m = today.year, today.month
    ends = (3, 9) if half else (3, 6, 9, 12)
    while len(out) < n:
        for mm in sorted(ends, reverse=True):
            d = date(y, mm, 30 if mm in (6, 9) else 31)
            if d + timedelta(days=7) <= today and d not in out and len(out) < n:
                out.append(d)
        y -= 1
    return sorted(out, reverse=True)[:n]


def due_date(period_end: date) -> date:
    """SEBI LODR: 45 days after a quarter / half-year, 60 days after the financial year."""
    from datetime import timedelta
    return period_end + timedelta(days=60 if period_end.month == 3 else 45)


def reports_half_yearly(conn: sqlite3.Connection, s) -> bool:
    """Half-yearly reporter? Main-board companies report quarters. An SME is half-yearly unless its two latest XBRL
    periods are both quarters (a filed or a derived Q2 = H1 − Q1) — one stray quarter (ZTECH's Mar 2025, or a Q1
    filed voluntarily) doesn't make a quarterly series. Without XBRL: None (the caller decides from Screener)."""
    since = f"{now_ist().year - 2}-01-01"
    rows = conn.execute("SELECT period_end, MIN(months) m FROM financials_q WHERE sid=? AND months IN (3, 6) "
                        f"AND period_end >= ? AND COALESCE(url, '') NOT LIKE '%{DERIVED}' "
                        "GROUP BY period_end ORDER BY period_end DESC LIMIT 2", (s["sid"], since)).fetchall()
    if not rows:
        return None
    if not s["is_sme"]:
        return not any(r["m"] == 3 for r in rows) and not conn.execute(
            "SELECT 1 FROM financials_q WHERE sid=? AND months=3 AND period_end >= ? LIMIT 1", (s["sid"], since)).fetchone()
    if len(rows) == 2:
        a, b = date.fromisoformat(rows[0]["period_end"]), date.fromisoformat(rows[1]["period_end"])
        if (a.year - b.year) * 12 + a.month - b.month > 6:
            return None                       # a stray old quarter and a recent half (ZTECH): the filings don't say
    return not (len(rows) == 2 and all(r["m"] == 3 for r in rows))


def missing_periods(conn: sqlite3.Connection, s: sqlite3.Row, today: date | None = None) -> list[date]:
    """Due periods with no XBRL on the basis the company files now (a lost consolidated file counts as missing even
    when its standalone twin arrived)."""
    from datetime import timedelta

    from .model import is_half
    today = today or now_ist().date()
    half = is_half(conn, s)
    step = 6 if half else 3
    lead = conn.execute("SELECT basis FROM financials_q WHERE sid=? AND months IN (3, 6) ORDER BY period_end DESC, "
                        "basis='consolidated' DESC LIMIT 1", (s["sid"],)).fetchone()
    out = []
    for pe in period_ends(today, half):
        if today > pe + timedelta(days=120):
            continue
        if not conn.execute("SELECT 1 FROM financials_q WHERE sid=? AND period_end=? AND months=? AND basis=?",
                            (s["sid"], pe.isoformat(), step, lead["basis"] if lead else "standalone")).fetchone() and \
                not (lead is None and conn.execute("SELECT 1 FROM financials_q WHERE sid=? AND period_end=? AND months=?",
                                                   (s["sid"], pe.isoformat(), step)).fetchone()):
            out.append(pe)
    return out


def reconcile_candidates(conn: sqlite3.Connection, today: date | None = None) -> list[tuple[sqlite3.Row, list[date]]]:
    from datetime import datetime, timedelta
    today = today or now_ist().date()
    now = now_ist()
    out = []
    for s in conn.execute("SELECT * FROM stocks WHERE nse_symbol IS NOT NULL AND (in_portfolio=1 OR in_watchlist=1) "
                          "ORDER BY in_portfolio DESC, sid").fetchall():
        miss = missing_periods(conn, s, today)
        if not miss:
            continue
        last = conn.execute("SELECT v FROM kv WHERE k=?", (f"xbrl_check:{s['sid']}",)).fetchone()
        try:
            st = json.loads(last["v"]) if last else {}
            at = datetime.fromisoformat(st.get("at")) if st.get("at") else None
        except (ValueError, TypeError, AttributeError):
            st, at = {}, None
        # before the deadline every 3 days (the live feed brings most filings; this catches the ones it missed), twice
        # a day after it; a company whose NSE list is empty twice running files with BSE only: weekly
        every_h = 12 if today > due_date(miss[0]) else 72
        if (st.get("empty") or 0) >= 2:
            every_h = 24 * 7
        if at is None or now - at >= timedelta(hours=every_h):
            out.append((s, miss))
    return out


def reconcile(conn: sqlite3.Connection, http: Http, limit: int = 3) -> dict:
    """Re-read NSE's results list for up to `limit` stocks whose due period is missing; store what NSE has."""
    from datetime import timedelta

    from . import feeds

    out: dict = {"checked": [], "filings": 0}
    today = now_ist().date()
    for s, miss in reconcile_candidates(conn, today)[:limit]:
        stamp = now_ist().isoformat(timespec="seconds")
        index = "sme" if (s["nse_series"] or "") in ("SM", "ST", "SZ") else "equities"
        from urllib.parse import quote
        try:
            integ = feeds._api(http, f"integrated-filing-results?index={index}&symbol={quote(s['nse_symbol'], safe='')}"
                                     "&type=Integrated%20Filing-%20Financials&size=20")
        except Exception as exc:
            out["error"] = f"{s['sid']}: {exc}"
            if re.search(r"HTTP 4(03|29)|not JSON", str(exc)):
                break                               # NSE refusing us: stop; the next tick tries again
            stamp = now_ist().isoformat(timespec="seconds")   # this stock's own problem: the others still get checked
            conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                         (f"xbrl_check:{s['sid']}", json.dumps({"at": stamp, "error": str(exc)[:200]}), stamp))
            continue
        cands = []
        for x in (integ.get("data") if isinstance(integ, dict) else None) or []:
            d = None
            from datetime import datetime
            for fmt in ("%d-%b-%Y", "%d-%B-%Y"):
                try:
                    d = datetime.strptime((x.get("qe_Date") or "").strip().title(), fmt).date()
                    break
                except ValueError:
                    continue
            url = x.get("xbrl") or ""
            if d and url.lower().endswith(".xml") and d >= min(miss) - timedelta(days=200):
                cands.append((d, "consolidated" if "consol" in (x.get("consolidated") or "").lower() else "standalone",
                              url, x.get("creation_Date") or x.get("broadcast_Date") or ""))
        chosen, _ = choose_filings(cands, 4)
        got = 0
        for d, _, url, filed in chosen:
            st = xbrl_state(conn, url)
            if st and st.get("status") == "ok" and conn.execute(
                    "SELECT 1 FROM financials_q WHERE sid=? AND period_end=?", (s["sid"], d.isoformat())).fetchone():
                continue
            if st and st.get("status") != "ok" and ((st.get("next") or "") > stamp or st.get("tries", 0) > len(RETRY_AFTER_MIN)):
                continue                            # its retry isn't due (or it was given up)
            status = "ok"
            try:
                r = get_xbrl(http, url, (st or {}).get("tries", 0))
                if r.status_code != 200:
                    status = f"HTTP {r.status_code}"
                else:
                    got += store_filing(conn, s["sid"], r.content, url, _filed_ts(filed) or stamp,
                                        events=d in miss)       # a quarter the dashboard never showed: its event too
            except Throttled:
                out["error"] = f"{s['sid']}: NSE throttled"
                return out
            except (ET.ParseError, ValueError) as exc:
                status = f"parse error: {exc}"
            except Exception as exc:
                status = f"error: {exc.__class__.__name__}"
            _mark(conn, url, status)
        out["filings"] += got
        still = [p.isoformat() for p in missing_periods(conn, s, today)]
        prev = conn.execute("SELECT v FROM kv WHERE k=?", (f"xbrl_check:{s['sid']}",)).fetchone()
        try:
            empty = (json.loads(prev["v"]).get("empty") or 0) if prev else 0
        except (ValueError, AttributeError):
            empty = 0
        listed = len((integ.get("data") if isinstance(integ, dict) else None) or [])
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                     (f"xbrl_check:{s['sid']}", json.dumps({"at": stamp, "missing": still, "listed": listed,
                                                            "empty": empty + 1 if listed == 0 else 0}), stamp))
        out["checked"].append(f"{s['sid']}:{'ok' if not still else 'still missing ' + ','.join(still)}")
        conn.commit()
    return out
