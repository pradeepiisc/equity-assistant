"""
Concall guidance board (the Concall page): what management guided in each quarter's concall for Sales, Margin and
Profit, how that compares with what it said before (raised / lowered / maintained / new), and what was then reported.

Sources, best first — every figure keeps the sentence it came from:
  • the guidance table: figures read from concall transcripts, presentations and results filings (extract.py), each
    with its verbatim quote, page and PDF (credit-rating rationales are the agency's view, not management's: left out);
  • company notes (company_notes.py): each quarter's guidance lines from concalls, presentations and earlier reports;
  • the concall analyses the workflows wrote (data/companies/<folder>/reports/transcript_analysis.json): guidance
    evolution by quarter and forward estimates — also for report folders the tracker does not follow;
  • Screener concall summaries saved as data/companies/<folder>/screener-concall-summary-<Mon>-<YYYY>.md.
A note or report line becomes a figure only when one clause names the metric and its number (parse_line), and only for
a quarter the filings left empty; every line is also kept as the quarter's headline statement. Read-only; no LLM.

With FF's concall analysis (build(with_ff=...), ff_concall.py; the owner's rule): where FF has a figure for a cell, the
cell shows FF's figure and FF's own raised / lowered / maintained / new tag; where FF has none, our own reading stays.
Our reading of a cell FF also has is kept among the cell's other figures and checked against FF (ff_concall.annotate).

The quarter of a figure is the quarter the call discusses (the document's period, else the last quarter ended two
weeks before it was filed): Q2 FY27 for a call in November 2026. A ₹ Cr revenue / PAT / EBITDA target for a whole year
is shown as growth over the last reported year ("derived"; a CAGR when the gap is 2–3 years).
"""
from __future__ import annotations

import calendar
import json
import re
import sqlite3
from collections import defaultdict
from datetime import date, timedelta

from .config import COMPANIES_DIR, TRACKER_DIR
from .documents import file_link
from .results import norm_period, plausible, quarter_of

BUCKETS = ("sales", "margin", "profit")

# metric → (bucket, tag, rank, kind): rank orders the figures of a cell (lower first); kind is the unit it must carry —
# "pct" a growth or a margin in %, "cr" a ₹ Cr target turned into growth over the last reported year
METRICS = {
    "revenue_growth": ("sales", "", 0, "pct"), "sales_growth": ("sales", "", 0, "pct"), "revenue": ("sales", "", 1, "cr"),
    "revenue_cagr": ("sales", "CAGR", 2, "pct"), "volume": ("sales", "volume", 3, "pct"),
    "volume_growth": ("sales", "volume", 3, "pct"), "sales_volume_growth": ("sales", "volume", 3, "pct"),
    "aum_growth": ("sales", "AUM", 1, "pct"), "loan_growth": ("sales", "loan book", 1, "pct"),
    "loan_book_growth": ("sales", "loan book", 1, "pct"), "advances_growth": ("sales", "loan book", 1, "pct"),
    "credit_growth": ("sales", "loan book", 1, "pct"), "export_revenue_growth": ("sales", "exports", 4, "pct"),
    "ebitda_margin": ("margin", "EBITDA", 0, "pct"), "nim": ("margin", "NIM", 0, "pct"), "nims": ("margin", "NIM", 0, "pct"),
    "net_interest_margin": ("margin", "NIM", 0, "pct"), "operating_margin": ("margin", "operating", 1, "pct"),
    "pbitda_margin": ("margin", "PBITDA", 1, "pct"), "gross_margin": ("margin", "gross", 2, "pct"),
    "pat_margin": ("margin", "PAT", 2, "pct"), "margin": ("margin", "type n/a", 3, "pct"),
    "pat_growth": ("profit", "", 0, "pct"), "pat": ("profit", "", 1, "cr"), "ebitda_growth": ("profit", "EBITDA", 2, "pct"),
    "eps_growth": ("profit", "EPS", 2, "pct"), "pbt_growth": ("profit", "PBT", 2, "pct"),
    "ebitda": ("profit", "EBITDA", 3, "cr"), "ebitda_cagr": ("profit", "EBITDA CAGR", 3, "pct"),
}
DERIVE_FIELD = {"revenue": "sales", "pat": "pat", "ebitda": "ebitda"}     # history()'s annual field for a ₹ Cr target
SKIP_KINDS = ("credit_rating", "fund_raising", "litigation")

# How a figure's status is worked out against the company's earlier word. These are today's settings; ff_concall.py fits
# them on FF's concall tags and writes a proposal to data/tracker/concall/ff_rule.json, which the board uses only once
# approved there ("approved": true, `python -m tracker ff-concall --adopt`).
#   tol_pct / tol_bps / tol_cr — how far the mid may move and still be "maintained" (₹ Cr: a share of the earlier mid)
#   cmp      — "mid": compare the mids; "bounds": both ends within the tolerance → maintained, ends moving one way → that way
#   max_gap  — how many quarters back an earlier figure still counts; older than that the figure is "new"
#   roll_gap — the last quarter's main figure stands in for the same metric with another target year, this many back
#   before   — "same_key": same metric, scope and target year (else the rolled main figure); "same_tag": same metric and
#              scope, any target year; "prev_main": the main figure of the latest earlier quarter, whatever its metric
#   derive_cr — a ₹ Cr full-year target is shown and compared as growth over the last reported year
RULE = {"tol_pct": 0.5, "tol_bps": 5, "tol_cr": 0.02, "cmp": "mid", "max_gap": 4, "roll_gap": 2, "before": "same_key",
        "derive_cr": True}
RULE_FILE = TRACKER_DIR / "concall" / "ff_rule.json"


def active_rule() -> dict:
    """The approved rule from ff_rule.json, else today's settings."""
    try:
        d = json.loads(RULE_FILE.read_text())
    except (OSError, ValueError):
        return dict(RULE)
    if d.get("approved") and isinstance(d.get("rule"), dict):
        return {**RULE, **{k: v for k, v in d["rule"].items() if k in RULE}}
    return dict(RULE)


SOURCES = {   # kind → (rank, label)
    "transcript": (0, "Concall transcript"), "meet": (1, "Analyst meet"), "presentation": (1, "Investor presentation"),
    "press_release": (2, "Press release"), "results": (2, "Results filing"), "capacity": (3, "Capacity filing"),
    "order_win": (3, "Order-win filing"), "acquisition": (3, "Acquisition filing"), "other": (3, "Filing"),
    "note:concall": (4, "Company note · concall"), "note:presentation": (5, "Company note · presentation"),
    "note:reports": (6, "Company note · earlier reports"), "report": (7, "Concall analysis report"),
    "screener": (7, "Screener concall summary"),
}


# ── quarters ────────────────────────────────────────────────────────────────

def q_num(label: str | None) -> int | None:
    m = re.fullmatch(r"Q([1-4]) FY(\d{2})", label or "")
    return (2000 + int(m.group(2))) * 4 + int(m.group(1)) - 1 if m else None


def q_label(n: int) -> str:
    return f"Q{n % 4 + 1} FY{n // 4 % 100:02d}"


def _date(v) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def quarter_before(d: date, lag: int = 15) -> str:
    """The last quarter that had ended `lag` days before `d` — the quarter a call held on `d` discusses."""
    x = d - timedelta(days=lag)
    end_m = (x.month - 1) // 3 * 3 + 3
    n = q_num(quarter_of(x.isoformat()))
    return q_label(n if x == date(x.year, end_m, calendar.monthrange(x.year, end_m)[1]) else n - 1)


def concall_quarter(period: str | None, filed=None) -> str | None:
    """The quarter column a document belongs to: its stated period (a half → its last quarter, a year or nine months
    → Q4 / Q3), when that period could be reported by its filing date; else the quarter before the filing date."""
    s, p = str(period or ""), None
    n = norm_period(s)
    if n and n.startswith("Q"):
        p = n
    elif n and n.startswith("H"):
        p = ("Q2 " if n[1] == "1" else "Q4 ") + n[3:]
    elif n:
        p = ("Q3 " if re.search(r"\b9\s*M(?:onths?)?\b", s, re.I) else "Q4 ") + n
    fd = _date(filed)
    if p and fd and not plausible(p, fd.isoformat()):
        p = None
    return p or (quarter_before(fd) if fd else None)


def call_fy(q: str) -> int:
    return q_num(q) // 4


def preferred_fy(q: str) -> int:
    """The year a call usually guides for: the current one, the next once the year is over (a Q4 call)."""
    n = q_num(q)
    return n // 4 + (1 if n % 4 == 3 else 0)


# ── target periods ──────────────────────────────────────────────────────────

_RANGE = re.compile(r"FY\s*'?(\d{2,4})\s*(?:[-–—]|to)\s*(?:FY)?\s*'?(\d{2,4})(?!\d)", re.I)


def target(period: str | None) -> tuple[int | None, str, str]:
    """(fiscal year it ends in, kind FY | H | Q | range | open, key to compare it by)."""
    s = re.sub(r"[_\s]+", " ", str(period or "")).strip()
    fy = lambda y: 2000 + int(y) % 100
    r = _RANGE.search(s)
    if r:
        return fy(r.group(2)), "range", f"FY{fy(r.group(1)) % 100:02d}-FY{fy(r.group(2)) % 100:02d}"
    ys = re.findall(r"FY\s*'?(\d{4}|\d{2})(?!\d)", s, re.I)
    if ys:
        y = fy(ys[-1])
        h = re.search(r"\b([HQ])\s*([1-4])\b", s, re.I)
        if h:
            return y, h.group(1).upper(), f"{h.group(1).upper()}{h.group(2)} FY{y % 100:02d}"
        return (y, "FY", f"FY{y % 100:02d}") if len(ys) == 1 else (y, "range", s.upper())
    c = re.fullmatch(r"(?:CY\s*)?(20\d\d)", s, re.I)
    if c:
        return int(c.group(1)) + 1, "range", c.group(1)
    return None, "open", s.lower().replace("-", " ")


def period_distance(q: str, t_fy: int | None, kind: str) -> float:
    pref = preferred_fy(q)
    if kind == "open" or t_fy is None:
        return 4.0
    d = abs(t_fy - pref)
    return d + {"FY": 0, "H": 0.4, "Q": 0.6, "range": 2.5}[kind]


# ── display ─────────────────────────────────────────────────────────────────

_GE = re.compile(r"\b(?:over|above|north of|more than|at least|exceed\w*|in excess of|cross\w*|beyond|minimum(?: of)?)\s*"
                 r"(?:₹|rs\.?|inr)?\s*~?\s*\d|\d\s*%?\s*\+|\d\s*%\s*plus\b|≥|>=|>\s*\d", re.I)
_LE = re.compile(r"\b(?:up ?to|below|under|less than|within|not more than|maximum(?: of)?|at most|capped at)\s*"
                 r"(?:₹|rs\.?|inr)?\s*~?\s*\d|≤|<=|<\s*\d", re.I)
_APPROX = re.compile(r"[~≈]\s*\d|\b(?:around|about|approximately|approx\.?|nearly|close to|roughly|in the region of)\s*"
                     r"(?:₹|rs\.?|inr)?\s*\d", re.I)


def direction(text: str | None) -> str | None:
    t = text or ""
    return "ge" if _GE.search(t) else "le" if _LE.search(t) else "approx" if _APPROX.search(t) else None


def _n(v: float, kind: str) -> str:
    if kind == "cr":
        return f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}".rstrip("0").rstrip(".")
    return f"{v:.2f}".rstrip("0").rstrip(".")


def show(lo: float | None, hi: float | None, kind: str, d: str | None = None) -> str:
    unit, pre = {"pct": ("%", ""), "bps": (" bps", "+"), "cr": (" Cr", "₹")}[kind]
    if lo is not None and hi is not None and abs(hi - lo) > 1e-9:
        if kind == "bps" and lo < 0:
            pre = ""
        return f"{pre}{_n(lo, kind)}–{_n(hi, kind)}{unit}"
    v = lo if lo is not None else hi
    if kind == "bps" and v < 0:
        pre = ""
    sym = {"ge": "≥", "le": "≤", "approx": "~"}.get(d or ("le" if lo is None else ""), "")
    return f"{sym}{pre}{_n(v, kind)}{unit}"


def mid(lo: float | None, hi: float | None) -> float | None:
    if lo is None and hi is None:
        return None
    a, b = (lo if lo is not None else hi), (hi if hi is not None else lo)
    return round((a + b) / 2, 3)


# ── reading a note line ─────────────────────────────────────────────────────

_PCT = re.compile(r"(?P<lo>[-−]?\d+(?:\.\d+)?)\s*(?:%|percent)?\s*(?:(?:-|–|—|to)\s*(?P<hi>[-−]?\d+(?:\.\d+)?)\s*)?"
                  r"(?P<unit>%|percent\b|bps\b|basis points\b)", re.I)
_CR = re.compile(r"(?:₹|rs\.?\s*|inr\s*)(?P<lo>\d[\d,]*(?:\.\d+)?)\s*(?:(?:-|–|—|to)\s*(?:₹|rs\.?\s*|inr\s*)?"
                 r"(?P<hi>\d[\d,]*(?:\.\d+)?)\s*)?(?P<unit>cr\b|crores?\b|bn\b|billion\b)", re.I)
_KW = [   # (pattern, metric) — first match wins: margins before the top line, the top line before profit
    (r"\bnim\b|net interest margin", "nim"),
    (r"gross margin", "gross_margin"),
    (r"\b(?:pat|net profit|net) margins?", "pat_margin"),
    (r"\boperating (?:profit )?margins?", "operating_margin"),
    (r"\bebitda margins?|\bebitda %|\bopm\b", "ebitda_margin"),
    (r"\bmargins?\b", "margin"),
    (r"\bvolumes?\b", "volume_growth"),
    (r"\baum\b", "aum_growth"),
    (r"\b(?:loan book|loans?|advances|credit growth|book growth|disbursements?)\b", "loan_growth"),
    (r"\b(?:revenues?|sales|top[- ]?line|turnover|income from operations)\b", "revenue_growth"),
    (r"\b(?:pat|net profit|profit after tax|bottom[- ]?line|earnings|profits?)\b", "pat_growth"),
    (r"\bebitda\b", "ebitda_growth"),
    (r"\beps\b", "eps_growth"),
]
_SKIP = re.compile(r"\b(?:share|contribut\w*|mix|of (?:total|revenues?|sales|turnover)|utili[sz]ation|tax|ro[aec]e?|roic|"
                   r"g?npa|nnpa|credit costs?|cost of|costs?|capex|dividend|payout|market share|industry|market (?:size|growth)|"
                   r"attrition|working capital|debt|interest rates?|inflation|gdp|stake|holding|discount|commission|"
                   r"salience|penetration|occupancy|yield|casa|cd ratio|crar|car\b)\b", re.I)
_GROWTH = re.compile(r"grow\w*|cagr|increase|rise|expan\w*|\byoy\b|y-o-y|\bup\b|jump|double|improv\w*|uptick", re.I)
_DOWN = re.compile(r"declin\w*|contract\w*|compress\w*|lower|reduc\w*|dip|fall|drop|moderat\w*", re.I)
_SEGMENT = re.compile(r"\b(?:segment|division|vertical|business unit|exports?|domestic|international|overseas|subsidiar\w*|"
                      r"(?-i:[A-Z][\w&]+) (?:business|division|segment)|own[- ]brand\w*|branded)\b|"
                      r"\b(?:margins?|revenues?|sales)\s*\((?![\d~≥>₹]|FY)[A-Za-z][^)]*\)", re.I)
_ACTUAL = re.compile(r"\b(?:delivered|achieved|reported|posted|recorded|ytd|so far|was|were)\b", re.I)
_PERIOD = re.compile(r"\b(?:[HQ][1-4]\s*)?FY\s*'?\d{2,4}(?:\s*(?:[-–—]|to)\s*(?:FY)?\s*'?\d{2,4})?(?!\d)|"
                     r"\bnext (?:two|three|four|five|few|2|3|4|5) years\b|\bmedium[- ]term\b|\blong[- ]term\b|"
                     r"\b\d\s*[-–]\s*\d years\b|\bsteady[- ]state\b", re.I)


def _f(s: str | None) -> float | None:
    return float(s.replace(",", "").replace("−", "-")) if s else None


def parse_line(text: str) -> list[dict]:
    """Figures in one guidance line from a note or report: 'FY27 revenue growth 20–25%; EBITDA margin ~18%' →
    two figures. A clause needs the metric word and its number in it ('10–15% growth' borrows the metric of the
    clause before); shares, mixes, costs, ratios and industry figures are left out."""
    s = str(text or "").replace("**", "")
    pm = _PERIOD.search(s)
    period = pm.group(0) if pm else None
    out, last, seen = [], None, set()
    for clause in re.split(r";|,\s+(?=\D)|\.\s+|\s+(?:and|while|with)\s+(?=[A-Za-z]+\s)", s):
        metric = next((m for p, m in _KW if re.search(p, clause, re.I)), None)
        if metric is None and last and _GROWTH.search(clause):
            metric = last
        if metric is None:
            continue
        last = metric
        bucket, tag, _, kind = METRICS[metric]
        if (_SKIP.search(clause) and bucket != "margin") or _ACTUAL.search(clause):
            continue
        n = _PCT.search(clause)
        lo = hi = None
        if n:
            unit = "bps" if n.group("unit").lower().startswith(("bps", "basis")) else "pct"
            if unit == "bps" and bucket != "margin":
                continue
            if bucket != "margin" and not _GROWTH.search(clause):
                continue                 # '30% of revenue', 'PAT 12%' — not a growth figure
            lo, hi, kind = _f(n.group("lo")), _f(n.group("hi")), unit
            if unit == "bps" and _DOWN.search(clause):
                lo, hi = -abs(lo), (-abs(hi) if hi is not None else None)
        else:
            c = _CR.search(clause)
            if not c or metric not in ("revenue_growth", "pat_growth", "ebitda_growth"):
                continue
            scale = 100 if c.group("unit").lower().startswith(("bn", "billion")) else 1
            lo, hi, kind = _f(c.group("lo")) * scale, (_f(c.group("hi")) * scale if c.group("hi") else None), "cr"
            metric = {"revenue_growth": "revenue", "pat_growth": "pat", "ebitda_growth": "ebitda"}[metric]
            bucket, tag = METRICS[metric][0], METRICS[metric][1]
        if lo is None or bucket in seen or (kind == "pct" and not -60 <= lo <= 400):
            continue
        seen.add(bucket)
        d = direction(clause) if hi is None or hi == lo else None
        if bucket == "sales" and not tag and kind == "pct" and re.search(r"\bcagr\b", clause, re.I):
            tag = "CAGR"
        out.append({"metric": metric, "bucket": bucket, "tag": tag, "kind": kind, "low": lo,
                    "high": hi if hi is not None else (None if d == "ge" else lo), "dir": d, "period": period,
                    "scope": "segment" if _SEGMENT.search(clause) else "total"})
        if d == "le":
            out[-1]["low"], out[-1]["high"] = None, lo
    return out


# ── collecting ──────────────────────────────────────────────────────────────

def _figure(cid: str, q: str, m: dict, src: dict, quote: str | None, text: str | None, verified: float | None) -> dict | None:
    t_fy, t_kind, t_key = target(m.get("period"))
    if t_fy is not None and t_kind in ("FY", "H", "Q") and t_fy < call_fy(q):
        return None                    # a year already over is a result, not guidance
    bucket, tag, rank, _ = METRICS[m["metric"]]
    scope = str(m.get("scope") or "total").strip()
    seg = scope.lower() not in ("total", "company", "overall", "consolidated", "")
    return {"cid": cid, "q": q, "bucket": bucket, "metric": m["metric"], "tag": m.get("tag", tag), "rank": rank,
            "kind": m["kind"], "low": m.get("low"), "high": m.get("high"), "dir": m.get("dir"),
            "period": (m.get("period") or "").strip() or None, "t_fy": t_fy, "t_kind": t_kind, "t_key": t_key,
            "segment": scope if seg else None, "quote": quote, "text": text, "src": src,
            "verified": verified, "conf": "high" if (verified or 0) >= 1 else "medium" if (verified or 0) >= 0.5 else "low"}


def _src(kind: str, **kw) -> dict:
    rank, label = SOURCES.get(kind, SOURCES["other"])
    return {"kind": kind, "rank": rank, "label": label, **kw}


def from_guidance(conn: sqlite3.Connection) -> list[dict]:
    out = []
    rows = conn.execute(
        "SELECT g.*, d.kind AS dkind, d.period AS dperiod, d.filed_at, d.url AS durl, d.path, d.title "
        "FROM guidance g LEFT JOIN documents d ON d.id = g.doc_id "
        "WHERE (g.low IS NOT NULL OR g.high IS NOT NULL) ORDER BY g.id").fetchall()
    for g in rows:
        metric = str(g["metric"] or "").lower()
        if metric not in METRICS or (g["dkind"] or "") in SKIP_KINDS:
            continue
        kind = METRICS[metric][3]
        unit = str(g["unit"] or "").lower()
        if kind == "pct":
            if unit == "bps" and METRICS[metric][0] == "margin":
                kind = "bps"
            elif unit != "pct":
                continue
        elif unit != "cr":
            continue
        lo, hi = g["low"], g["high"]
        if kind == "pct" and not -60 <= (lo if lo is not None else hi) <= 400:
            continue
        q = concall_quarter(g["dperiod"], g["filed_at"] or g["stated_on"])
        if not q:
            continue
        txt = f"{g['text'] or ''} {g['quote'] or ''}"
        d = direction(txt) if lo is None or hi is None or lo == hi else None
        if d == "ge" and lo is not None and hi == lo:
            hi = None
        dk = g["dkind"] or "other"
        src = _src(dk if dk in SOURCES else "other", link=g["url"] or g["durl"] or file_link(g["path"]), page=g["page"],
                   on=(g["filed_at"] or g["stated_on"] or "")[:10] or None, title=g["title"])
        f = _figure(g["sid"], q, {"metric": metric, "kind": kind, "low": lo, "high": hi, "dir": d, "period": g["period"],
                                  "scope": g["scope"]}, src, g["quote"], g["text"], g["verified"])
        if f:
            out.append(f)
    return out


def _note_lines(note: dict) -> list[str]:
    return [str(x if isinstance(x, str) else " ".join(str(v) for v in x.values() if isinstance(v, (str, int, float))))
            for x in (note.get("guidance") or [])]


def from_notes(conn: sqlite3.Connection) -> tuple[list[dict], list[dict]]:
    """(figures, headlines) from company_notes."""
    figs, heads = [], []
    for r in conn.execute("SELECT sid, period, period_end, source, url, created_at, note FROM company_notes"):
        try:
            note = json.loads(r["note"] or "{}")
        except ValueError:
            continue
        q = concall_quarter(r["period"], None)
        if not q:
            continue
        kind = f"note:{r['source']}" if f"note:{r['source']}" in SOURCES else "note:concall"
        for line in _note_lines(note):
            src = _src(kind, link=r["url"], page=None, on=(r["created_at"] or "")[:10] or None)
            heads.append({"cid": r["sid"], "q": q, "text": line, "src": src})
            for m in parse_line(line):
                f = _figure(r["sid"], q, m, src, None, line, None)
                if f:
                    figs.append(f)
    return figs, heads


def _ta_lines(ta: dict) -> list[tuple[str, str]]:
    """(quarter, line) from a transcript_analysis.json: guidance evolution and forward estimates."""
    out = []
    for t in ((ta.get("guidance_evolution") or {}).get("topics") or []):
        for x in t.get("timeline") or [] if isinstance(t, dict) else []:
            if isinstance(x, dict) and x.get("what_was_said"):
                out.append((str(x.get("quarter") or ""), f"{t.get('topic')}: {x['what_was_said']}"))
    fe = ta.get("forward_estimates") or {}
    for k in ("revenue_targets", "earnings_guidance"):
        for x in fe.get(k) or []:
            if isinstance(x, dict):
                qs = re.findall(r"Q[1-4]\s*FY\s*'?\d{2,4}", str(x.get("quarter_source") or ""), re.I)
                body = " ".join(str(x.get(f) or "") for f in ("metric", "target", "timeline", "period") if x.get(f))
                if qs and body:
                    out.append((qs[-1], body))
    return out


def from_files(stocks_by_folder: dict[str, str]) -> tuple[list[dict], list[dict], dict[str, str]]:
    """(figures, headlines, extra companies {id: folder}) from the reports the workflows wrote and Screener summaries."""
    figs, heads, extra = [], [], {}
    if not COMPANIES_DIR.exists():
        return figs, heads, extra
    for base in sorted(p for p in COMPANIES_DIR.iterdir() if p.is_dir()):
        cid = stocks_by_folder.get(base.name) or base.name
        found = False
        ta_path = base / "reports" / "transcript_analysis.json"
        if ta_path.exists():
            try:
                ta = json.loads(ta_path.read_text(errors="replace"))
            except ValueError:
                ta = None
            if isinstance(ta, dict):
                link = file_link(str(ta_path.relative_to(COMPANIES_DIR.parent.parent)))
                for qraw, line in _ta_lines(ta):
                    q = concall_quarter(qraw, None)
                    if not q:
                        continue
                    found = True
                    src = _src("report", link=link, page=None, on=None)
                    heads.append({"cid": cid, "q": q, "text": line, "src": src})
                    for m in parse_line(line):
                        f = _figure(cid, q, m, src, None, line, None)
                        if f:
                            figs.append(f)
        for md in base.glob("screener-concall-summary-*.md"):
            m = re.search(r"-([A-Za-z]{3})[a-z]*-(\d{4})\.md$", md.name)
            if not m:
                continue
            mon = list(calendar.month_abbr).index(m.group(1).title()) if m.group(1).title() in calendar.month_abbr else 0
            if not mon:
                continue
            yr = int(m.group(2))
            q = quarter_before(date(yr, mon, calendar.monthrange(yr, mon)[1]))
            link = file_link(str(md.relative_to(COMPANIES_DIR.parent.parent)))
            for line in md.read_text(errors="replace").splitlines():
                line = line.strip(" -•\t")
                if not re.search(r"\d", line) or not re.search(r"guid|target|expect|outlook|aim|aspir|plan|reiterat|confident", line, re.I):
                    continue
                found = True
                src = _src("screener", link=link, page=None, on=None)
                heads.append({"cid": cid, "q": q, "text": line, "src": src})
                for p in parse_line(line):
                    f = _figure(cid, q, p, src, None, line, None)
                    if f:
                        figs.append(f)
        if found and cid == base.name and base.name not in stocks_by_folder:
            extra[cid] = base.name
    return figs, heads, extra


# ── assembling the board ────────────────────────────────────────────────────

def _key(f: dict) -> tuple:
    return (f["bucket"], f["tag"], f["class"], (f["segment"] or "total").lower(), f["t_key"])


def finish(f: dict, annual: dict[int, dict], rule: dict | None = None) -> dict:
    """Display value, the number it sorts and compares by, and a ₹ Cr target's growth over the last reported year."""
    f["derived"] = None
    lo, hi, kind = f["low"], f["high"], f["kind"]
    if kind == "cr" and not f["segment"] and f["t_kind"] == "FY" and (rule or RULE)["derive_cr"] and f["metric"] in DERIVE_FIELD:
        field = DERIVE_FIELD[f["metric"]]
        bases = [y for y, a in annual.items() if y < f["t_fy"] and (a.get(field) or 0) > 0]
        if bases and f["t_fy"] - max(bases) <= 3:
            by = max(bases)
            n, b = f["t_fy"] - by, annual[by][field]
            def g(v):
                if v is None:
                    return None
                x = ((v / b) ** (1 / n) - 1) * 100
                return round(x) if abs(x) >= 10 else round(x, 1)     # an estimate: no false precision
            glo, ghi = g(lo), g(hi)
            if all(v is None or -60 <= v <= 300 for v in (glo, ghi)):
                f["derived"] = {"from": show(lo, hi, "cr", f["dir"]), "years": n, "base_fy": f"FY{by % 100:02d}",
                                "base": round(b, 1), "field": {"sales": "revenue", "pat": "PAT", "ebitda": "EBITDA"}[field]}
                lo, hi, kind = glo, ghi, "pct"
                if n > 1:
                    f["tag"] = (f["tag"] + " CAGR").strip()
    f["class"] = kind
    f["value"] = show(lo, hi, kind, f["dir"])
    f["mid"] = mid(lo, hi)
    f["lo_v"], f["hi_v"] = lo, hi
    return f


def compare(a: dict, b: dict, rule: dict | None = None) -> str:
    r = rule or RULE
    if a["mid"] is None or b["mid"] is None:
        return "maintained" if a["value"] == b["value"] else "changed"
    tol = r["tol_bps"] if a["class"] == "bps" else r["tol_pct"] if a["class"] == "pct" else max(abs(b["mid"]) * r["tol_cr"], 0.01)
    if r["cmp"] == "bounds" and a["class"] == b["class"]:
        ends = [(x, y) for x, y in ((a.get("lo_v"), b.get("lo_v")), (a.get("hi_v"), b.get("hi_v"))) if x is not None and y is not None]
        if ends:
            up = any(x - y > tol for x, y in ends)
            down = any(x - y < -tol for x, y in ends)
            if up != down:
                return "raised" if up else "lowered"
            if not up:
                return "maintained"
    d = a["mid"] - b["mid"]
    return "raised" if d > tol else "lowered" if d < -tol else "maintained"


def _pick(fs: list[dict], q: str) -> list[dict]:
    """A cell's figures, best first: company-wide over a segment, the main metric, the year the call guides for, the
    best source, a verified quote; one copy of the same figure (a transcript's and a presentation's). A later filing
    in the quarter that states the same metric, year and scope differently — a corrected transcript, an updated
    presentation — supersedes the earlier figure, which goes to the end marked superseded."""
    fs = sorted(fs, key=lambda f: (not f.get("ff_lead"), bool(f["segment"]), f["rank"], period_distance(q, f["t_fy"], f["t_kind"]),
                                   f["src"]["rank"], -(f["verified"] or 0)))
    out, seen = [], set()
    for f in fs:
        k = (_key(f), f["value"])
        if k not in seen:
            seen.add(k)
            out.append(f)
    on = lambda f: f["src"].get("on") or ""
    mine = lambda f: f["src"].get("kind") != "ff"        # FF's figures neither supersede ours nor are superseded
    newest: dict[tuple, str] = {}
    for f in out:
        if mine(f):
            newest[_key(f)] = max(newest.get(_key(f), ""), on(f))
    for f in out:
        f["superseded"] = mine(f) and on(f) < newest[_key(f)]
    return [f for f in out if not f["superseded"]] + [f for f in out if f["superseded"]]


def _public(f: dict) -> dict:
    keep = ("value", "tag", "mid", "status", "vs", "period", "segment", "derived", "quote", "text", "conf", "delivered", "class",
            "superseded",
            "bucket", "lo_v", "hi_v")
    out = {k: f.get(k) for k in keep}
    out["volume"] = f["tag"] == "volume"
    out["src"] = {k: f["src"].get(k) for k in ("kind", "label", "link", "page", "on", "title")}
    if f["src"].get("kind") == "ff":
        out["ff"] = {"text": f.get("ff_text"), "basis_q": f.get("ff_basis_q"), "derived": f.get("ff_derived"),
                     "main": bool(f.get("ff_main"))}
    return out


def _delivered(f: dict, annual: dict[int, dict]) -> dict | None:
    """A full-year growth or EBITDA-margin target set against the year as reported."""
    if f["t_kind"] != "FY" or f["segment"] or f["class"] != "pct" or f["mid"] is None:
        return None
    a = annual.get(f["t_fy"])
    field = {("sales", ""): "sales_yoy", ("profit", ""): "pat_yoy", ("margin", "EBITDA"): "opm"}.get((f["bucket"], f["tag"]))
    if not a or not field or a.get(field) is None:
        return None
    act, floor = a[field], (f["lo_v"] if f["lo_v"] is not None else f["mid"])
    return {"fy": f"FY{f['t_fy'] % 100:02d}", "actual": act, "metric": {"sales_yoy": "revenue growth", "pat_yoy": "PAT growth",
            "opm": "EBITDA margin"}[field], "verdict": "met" if act >= floor - 0.5 else "missed"}


def _earlier(f: dict, fs0: dict, qn: int, b: str, seen_figs: list[dict], prev_primary: dict, rule: dict):
    """(the earlier figure this one is compared with, whether it is the last quarter's main figure standing in)."""
    gap, k = rule["max_gap"], _key(f)
    if rule["before"] == "prev_main":
        p = prev_primary.get(b)
        return (p, False) if p and 0 < qn - q_num(p["q"]) <= gap else (None, False)
    if rule["before"] == "same_tag":
        k = k[:4]
        prev = next((g for g in reversed(seen_figs) if _key(g)[:4] == k and 0 < qn - q_num(g["q"]) <= gap), None)
    else:
        prev = next((g for g in reversed(seen_figs) if _key(g) == k and 0 < qn - q_num(g["q"]) <= gap), None)
    if prev is None and f is fs0:
        p = prev_primary.get(b)
        if p and 0 < qn - q_num(p["q"]) <= min(rule["roll_gap"], gap) and (p["tag"], p["class"], p["segment"]) == (f["tag"], f["class"], f["segment"]):
            return p, True
    return prev, False


def assemble(figs: list[dict], heads: list[dict], annual: dict[str, dict[int, dict]], rule: dict | None = None) -> dict[str, dict]:
    """Per company: {quarter: {bucket: cell}} with each figure's status against the company's earlier word, and the
    quarter's headline statements. Note and report figures fill only a cell the filings left empty."""
    rule = {**RULE, **(rule or {})}
    by: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for f in figs:
        by[f["cid"]][f["q"]][f["bucket"]].append(finish(f, annual.get(f["cid"]) or {}, rule))
    hd: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for h in sorted(heads, key=lambda h: h["src"]["rank"]):
        lst = hd[h["cid"]][h["q"]]
        norm = re.sub(r"\W+", " ", h["text"]).strip().lower()
        if norm and all(re.sub(r"\W+", " ", x["text"]).strip().lower() != norm for x in lst):
            lst.append({"text": h["text"], "src": {k: h["src"].get(k) for k in ("kind", "label", "link")}})
    out: dict[str, dict] = {}
    for cid in set(by) | set(hd):
        quarters = sorted(by.get(cid, {}), key=q_num)
        cells: dict[str, dict] = {}
        seen_figs: list[dict] = []          # every figure of earlier quarters, latest last
        prev_primary: dict[str, dict] = {}
        main_at: dict[tuple, dict] = {}     # (quarter, bucket) → the cell's main figure
        for q in quarters:
            qn = q_num(q)
            row = {}
            for b in BUCKETS:
                fs = by[cid][q].get(b) or []
                filed = [f for f in fs if f["src"]["rank"] < 4]
                fs = _pick(filed or fs, q)
                if not fs:
                    continue
                for f in fs:
                    if f["superseded"]:
                        f["status"], f["vs"], f["delivered"] = "superseded", None, None
                        continue
                    prev, rolled = _earlier(f, fs[0], qn, b, seen_figs, prev_primary, rule)
                    if prev is not None and rule["before"] == "prev_main" and f is not fs[0]:
                        prev = None if _key(prev)[:4] != _key(f)[:4] else prev
                    f["status"] = compare(f, prev, rule) if prev else "new"
                    f["vs"] = {"q": prev["q"], "value": prev["value"], "period": prev["period"], "rolled": rolled} if prev else None
                    if f.get("ff_main") and f.get("ff_status") in ("raised", "lowered", "maintained", "new"):
                        f["status"] = f["ff_status"]          # FF's own tag for FF's figure
                        p = main_at.get((f.get("ff_basis_q"), b)) if f["status"] != "new" else None
                        f["vs"] = None if f["status"] == "new" else {
                            "q": f.get("ff_basis_q") or (prev or {}).get("q"), "value": (p or prev or {}).get("value"),
                            "period": (p or prev or {}).get("period"), "rolled": False}
                    f["delivered"] = _delivered(f, annual.get(cid) or {})
                pub = _public(fs[0])
                pub["others"] = [_public(f) for f in fs[1:8]]
                pub["n_others"] = len(fs) - 1
                row[b] = pub
                prev_primary[b] = fs[0]
                main_at[(q, b)] = fs[0]
            for b in BUCKETS:
                fq = [f for f in (by[cid][q].get(b) or []) if f.get("status") not in (None, "superseded")]
                lead = main_at.get((q, b))
                if lead is not None and lead.get("ff_main"):      # FF's figure is the cell's word: compared with first
                    fq = [f for f in fq if f is not lead] + [lead]
                seen_figs.extend(fq)
            if row:
                cells[q] = row
        out[cid] = {"cells": cells, "heads": {q: v[:8] for q, v in hd.get(cid, {}).items()}}
    return out


def _actuals(h: dict) -> tuple[dict, dict[int, dict]]:
    qa = {}
    for p in h.get("periods") or []:
        lab = p.get("label") or ""
        q = concall_quarter(lab, None) if lab else None
        if q and any(p.get(k) is not None for k in ("sales_yoy", "opm", "pat_yoy")):
            qa[q] = {"label": lab, "sales_yoy": p.get("sales_yoy"), "opm": p.get("opm"), "pat_yoy": p.get("pat_yoy")}
    annual = {a["fy"]: a for a in h.get("annual") or [] if not a.get("est")}
    return qa, annual


def build(conn: sqlite3.Connection, rule: dict | None = None, with_ff: str | None = None) -> dict:
    """The board. with_ff: None = our own reading only (what ff_concall validates); "mapped" = FF's figure first in each
    cell of the stocks we have, ours where FF has none; "all" = also the companies only FF covers."""
    from . import model

    stocks = {r["sid"]: r for r in conn.execute(
        "SELECT s.*, t.close, t.chg_pct FROM stocks s LEFT JOIN technicals t USING(sid)")}
    by_folder = {r["folder"]: sid for sid, r in stocks.items() if r["folder"]}
    figs = from_guidance(conn)
    nf, nh = from_notes(conn)
    ff, fh, extra = from_files(by_folder)
    figs += nf + ff
    heads = nh + fh
    ff_names: dict[str, tuple] = {}
    n_ff = 0
    if with_ff:
        from . import ff_concall
        ffs, ff_names = ff_concall.board_figures(conn, universe=with_ff == "all")
        n_ff = len(ffs)
        figs += ffs

    cids = {f["cid"] for f in figs} | {h["cid"] for h in heads}
    qacts, annual = {}, {}
    for cid in cids:
        s = stocks.get(cid)
        if s is None:
            continue
        try:
            qacts[cid], annual[cid] = _actuals(model.history(conn, s))
        except Exception:            # a broken Screener file must not take the board down
            qacts[cid], annual[cid] = {}, {}
    rule = rule or active_rule()
    board = assemble(figs, heads, annual, rule)

    rows, allq = [], set()
    for cid, b in board.items():
        if not b["cells"]:
            continue
        s = stocks.get(cid)
        allq |= set(b["cells"])
        rows.append({
            "id": cid, "sid": s["sid"] if s else None,
            "name": (s["name"] if s else None) or extra.get(cid) or (ff_names.get(cid) or (None,))[0] or cid,
            "nse": s["nse_symbol"] if s else (ff_names.get(cid) or (None, None))[1], "bse": s["bse_code"] if s else None,
            "sector": s["sector"] if s else None, "ff_universe": cid.startswith("ff:"),
            "held": bool(s and s["in_portfolio"]), "watch": bool(s and s["in_watchlist"]),
            "tracked": bool(s and (s["in_portfolio"] or s["in_watchlist"] or s["in_notes"])),
            "close": s["close"] if s else None, "chg_pct": s["chg_pct"] if s else None,
            "latest": max(b["cells"], key=q_num), "cells": b["cells"], "heads": b["heads"],
            "actual": qacts.get(cid) or {},
        })
    today_q = quarter_before(date.today(), 0)
    nums = [q_num(q) for q in allq if q_num(q) <= q_num(today_q)]
    quarters = [q_label(n) for n in range(min(nums), max(nums) + 1)] if nums else []
    rows = [r for r in rows if any(q in quarters for q in r["cells"])]
    rows.sort(key=lambda r: r["name"].lower())
    counts = defaultdict(int)
    for r in rows:
        for q in r["cells"]:
            counts[q] += 1
    return {"quarters": quarters, "latest": quarters[-1] if quarters else None, "rows": rows, "rule": rule,
            "per_quarter": {q: counts.get(q, 0) for q in quarters},
            "sources": {"guidance": sum(1 for f in figs if 0 <= f["src"]["rank"] < 4 and f["src"].get("kind") != "ff"),
                        "notes": len(nf), "files": len(ff), "ff": n_ff, "headlines": len(heads)}}
