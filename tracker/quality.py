"""
Business quality, worked out by the tracker: Good / Moderate / Poor from a company's own annual numbers.

Built to reproduce Financially Free's Master Tracker grade (ff_master.py), which FF describes as "AI grade from
fundamentals: ROCE, growth, stability, debt and cash flow". Two parts, each checked against FF:
  1. the numbers — from the company's Screener page (annual P&L, balance sheet, cash flow, ratios, shareholding),
     consolidated when the company reports it, else standalone. `metrics()` works out the ones FF's reasons quote
     (5-year median ROCE, 3- and 5-year revenue CAGR, 5-year PAT CAGR, 5-year cumulative CFO/PAT, D/E, loss years,
     promoter holding and its 1-year change, years of history);
  2. the label — `grade()` turns those numbers into Good / Moderate / Poor with thresholds fitted on 75 % of FF's
     graded stocks and tested on the other 25 % (`python -m tracker quality --validate`, report in
     data/tracker/evals/quality-validation-<date>.md).

Screener pages are cached in data/tracker/quality/screener/ (re-read after QUALITY_MAX_AGE days).
"""
from __future__ import annotations

import json
import math
import random
import re
import statistics
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .config import TRACKER_DIR

CACHE = TRACKER_DIR / "quality" / "screener"
MAX_AGE_DAYS = 30
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


# ---------- 1a. fetch ----------

def _cache_path(sym: str, kind: str) -> Path:
    return CACHE / f"{re.sub(r'[^A-Za-z0-9_-]', '_', sym)}-{kind}.html"


def fetch(sym: str, kind: str = "c", max_age_days: int = MAX_AGE_DAYS, pause: float = 1.5) -> str | None:
    """Screener company page: kind 'c' = consolidated, 's' = standalone. Cached; None when Screener has no page."""
    p = _cache_path(sym, kind)
    if p.exists() and (time.time() - p.stat().st_mtime) < max_age_days * 86400:
        txt = p.read_text()
        return txt or None
    url = f"https://www.screener.in/company/{urllib.request.quote(sym)}/" + ("consolidated/" if kind == "c" else "")
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=40) as r:
                txt = r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                txt = ""
                break
            if exc.code == 429:
                time.sleep(20 * (attempt + 1))
                continue
            raise
    else:
        raise RuntimeError(f"Screener kept refusing {url}")
    CACHE.mkdir(parents=True, exist_ok=True)
    p.write_text(txt)
    time.sleep(pause)
    return txt or None


# ---------- 1b. parse ----------

def _num(s: str) -> float | None:
    s = (s or "").replace(",", "").replace("%", "").replace("₹", "").strip()
    if s in ("", "-", "--"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _table(soup, section: str) -> dict:
    """{'cols': ['Mar 2016', …], 'rows': {label: [values]}} for one Screener section."""
    sec = soup.find(id=section)
    tb = sec.find("table") if sec else None
    if not tb or not tb.find("thead"):
        return {"cols": [], "rows": {}}
    cols = [th.get_text(" ", strip=True) for th in tb.find("thead").find_all("th")][1:]
    rows = {}
    for tr in tb.find("tbody").find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        label = re.sub(r"\s*\+$", "", tds[0].get_text(" ", strip=True)).strip()
        rows.setdefault(label, [_num(td.get_text(strip=True)) for td in tds[1:]])
    return {"cols": cols, "rows": rows}


def parse(html: str) -> dict | None:
    """Annual series (Mar year-ends only, oldest first) + latest shareholding. None when the page has no P&L."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    pl = _table(soup, "profit-loss")
    if not pl["cols"] or "Sales" not in pl["rows"] and "Revenue" not in pl["rows"]:
        return None

    months = [m.group(1) for m in (re.match(r"([A-Z][a-z]{2})\s+\d{4}", c) for c in pl["cols"]) if m]
    fy_month = max(set(months), key=months.count) if months else "Mar"    # the year-end month (Mar for most)

    def annual(t: dict, label_opts: tuple[str, ...]) -> dict[int, float | None]:
        vals = next((t["rows"][l] for l in label_opts if l in t["rows"]), None)
        if vals is None:
            return {}
        out = {}
        for c, v in zip(t["cols"], vals):
            m = re.match(r"([A-Z][a-z]{2})\s+(\d{4})", c)
            if m and m.group(1) == fy_month:           # year-end columns only: TTM / half-year columns are left out
                out[int(m.group(2))] = v
        return out

    def latest_col(t: dict, label_opts: tuple[str, ...]) -> float | None:
        vals = next((t["rows"][l] for l in label_opts if l in t["rows"]), None)
        return vals[-1] if vals else None

    bs, cf, ra = _table(soup, "balance-sheet"), _table(soup, "cash-flow"), _table(soup, "ratios")
    sh = _table(soup, "shareholding")
    prom = next((sh["rows"][l] for l in sh["rows"] if l.startswith("Promoters")), None)
    ttm = None
    if pl["cols"] and pl["cols"][-1] == "TTM":
        ttm = {k: v[-1] for k, v in pl["rows"].items() if v}
    is_bank = "Revenue" in pl["rows"] and "Sales" not in pl["rows"]     # banks / NBFCs: "Revenue", no ROCE
    return {
        "sales": annual(pl, ("Sales", "Revenue")),
        "op_profit": annual(pl, ("Operating Profit", "Financing Profit")),
        "pbt": annual(pl, ("Profit before tax",)),
        "interest": annual(pl, ("Interest",)),
        "depreciation": annual(pl, ("Depreciation",)),
        "other_income": annual(pl, ("Other Income",)),
        "tax_pct": annual(pl, ("Tax %",)),
        "other_liab": annual(bs, ("Other Liabilities",)),
        "total_assets": annual(bs, ("Total Assets",)),
        "investments": annual(bs, ("Investments",)),
        "cwip": annual(bs, ("CWIP",)),
        "pat": annual(pl, ("Net Profit",)),
        "equity": annual(bs, ("Equity Capital",)),
        "reserves": annual(bs, ("Reserves",)),
        "borrowings": annual(bs, ("Borrowings", "Borrowing")),
        "cfo": annual(cf, ("Cash from Operating Activity",)),
        "fcf": annual(cf, ("Free Cash Flow",)),
        "roce": annual(ra, ("ROCE %",)),
        "roe": annual(ra, ("ROE %",)),
        "promoter": [p for p in (prom or []) if p is not None],
        "ttm": ttm, "is_bank": is_bank,
        "bs_latest": {k: latest_col(bs, opts) for k, opts in
                      (("equity", ("Equity Capital",)), ("reserves", ("Reserves",)), ("borrowings", ("Borrowings", "Borrowing")))},
    }


def load(sym: str, fetch_missing: bool = True) -> tuple[dict | None, str | None]:
    """Parsed numbers for a symbol: consolidated, unless standalone has a longer history (a company that began
    consolidating recently). Returns (data, basis)."""
    found = []
    for kind, basis in (("c", "consolidated"), ("s", "standalone")):
        p = _cache_path(sym, kind)
        if kind == "s" and found and found[0][2] >= 6 and not p.exists():
            break                                      # consolidated is long enough: no need to fetch standalone
        html = fetch(sym, kind) if fetch_missing else (p.read_text() if p.exists() else None)
        d = parse(html) if html else None
        n = len([v for v in d["sales"].values() if v is not None]) if d else 0
        if n >= 2:
            found.append((d, basis, n))
    if not found:
        return None, None
    d, basis, _ = max(found, key=lambda f: (f[2], f[1] == "consolidated"))
    return d, basis


# ---------- 1c. metrics ----------

def _cut(series: dict[int, float | None], upto: int | None) -> dict[int, float | None]:
    return series if upto is None else {y: v for y, v in series.items() if y <= upto}


def _last(series: dict[int, float | None], n: int, upto: int | None = None) -> list[float]:
    series = _cut(series, upto)
    ys = sorted(y for y, v in series.items() if v is not None)
    return [series[y] for y in ys[-n:]]


def _cagr(series: dict[int, float | None], years: int, upto: int | None = None) -> float | None:
    series = _cut(series, upto)
    ys = sorted(y for y, v in series.items() if v is not None)
    if len(ys) < years + 1:
        return None
    a, b = series[ys[-years - 1]], series[ys[-1]]
    if a is None or b is None or a <= 0 or b <= 0:
        return None
    return round((math.exp(math.log(b / a) / years) - 1) * 100, 1)


def _de(d: dict, upto: int | None = None) -> float | None:
    ys = sorted(y for y in _cut(d["borrowings"], upto) if d["borrowings"][y] is not None)
    if not ys:
        return None
    y = ys[-1]
    nw = (d["equity"].get(y) or 0) + (d["reserves"].get(y) or 0)
    return round(d["borrowings"][y] / nw, 2) if nw > 0 else None


ROCE_METHODS = ("screener", "end", "avg", "open")


def roce_series(d: dict, method: str = "screener") -> dict[int, float | None]:
    """ROCE % by year. 'screener' = Screener's ratio row (whole numbers); the others compute
    EBIT (PBT + interest) over capital employed (equity + reserves + borrowings) at the year's end ('end'), the average
    of its start and end ('avg'), or its start ('open')."""
    if method == "screener":
        return d["roce"]
    ce = {y: (d["equity"].get(y) or 0) + (d["reserves"].get(y) or 0) + (d["borrowings"].get(y) or 0)
          for y in d["equity"] if d["equity"].get(y) is not None}
    out = {}
    for y, pbt in d["pbt"].items():
        if pbt is None or y not in ce:
            continue
        ebit = pbt + (d["interest"].get(y) or 0)
        base = {"end": ce.get(y), "open": ce.get(y - 1),
                "avg": (ce[y] + ce[y - 1]) / 2 if y - 1 in ce else None}[method]
        if base and base > 0:
            out[y] = round(ebit / base * 100, 1)
    return out


def latest_year(d: dict) -> int | None:
    ys = [y for y, v in d["sales"].items() if v is not None]
    return max(ys) if ys else None


def metrics(d: dict, upto: int | None = None, roce_method: str = "screener") -> dict:
    """The numbers FF's reasons quote, worked out from the parsed annual series (years up to `upto`, default all)."""
    years = len([v for v in _cut(d["sales"], upto).values() if v is not None])
    roce5 = _last(roce_series(d, roce_method), 5, upto)
    pat5, cfo5 = _last(d["pat"], 5, upto), _last(d["cfo"], 5, upto)
    cfo_pat = round(sum(cfo5) / sum(pat5) * 100) if len(cfo5) == len(pat5) and pat5 and sum(pat5) > 0 else None
    prom = d["promoter"]
    m = {
        "years": years,
        "roce_med5": statistics.median(roce5) if roce5 else None,
        "roce_last": roce5[-1] if roce5 else None,
        "roe_med5": statistics.median(_last(d["roe"], 5, upto)) if _last(d["roe"], 5, upto) else None,
        "rev_cagr3": _cagr(d["sales"], 3, upto), "rev_cagr5": _cagr(d["sales"], 5, upto),
        "pat_cagr5": _cagr(d["pat"], 5, upto),
        "cfo_pat5": cfo_pat, "cfo_sum5": round(sum(cfo5), 1) if cfo5 else None,
        "fcf_pos5": sum(1 for v in _last(d["fcf"], 5, upto) if v > 0) if d["fcf"] else None,
        "loss_years5": sum(1 for v in pat5 if v < 0),
        "de": _de(d, upto),
        "de_latest": (round(d["bs_latest"]["borrowings"] / nw, 2)
                      if (nw := (d["bs_latest"]["equity"] or 0) + (d["bs_latest"]["reserves"] or 0)) > 0
                      and d["bs_latest"]["borrowings"] is not None else None),
        "promoter": prom[-1] if prom else None,
        "promoter_chg": round(prom[-1] - prom[-5], 1) if len(prom) >= 5 else None,
        "opm_sd": None, "is_bank": d["is_bank"],
    }
    opm_years = sorted(y for y in _cut(d["sales"], upto))[-5:]
    opm = [d["op_profit"][y] / d["sales"][y] * 100 for y in opm_years
           if d["op_profit"].get(y) is not None and d["sales"].get(y)]
    if len(opm) >= 3:
        m["opm_sd"] = round(statistics.pstdev(opm), 1)
    return m


# ---------- FF's quoted numbers ----------

_PATS = {
    # FF writes the same figure many ways: "ROCE 28.0% 5y median", "ROCE (5y median) 10.9%", "ROCE 5y median 10.9%"
    "roce_med5": r"ROCE[^%;,]{0,25}?(-?\d+(?:\.\d+)?)%[^;,]{0,20}?5y|ROCE[^;,]{0,20}?5y[^;,]{0,12}?(-?\d+(?:\.\d+)?)%"
                 r"|5y median ROCE (-?\d+(?:\.\d+)?)%",
    "rev_cagr5": r"(?:rev(?:enue)?|sales)[^;,%]{0,25}?5y[^;,%]{0,10}?(-?\d+(?:\.\d+)?)%|5y (?:rev(?:enue)?|sales) CAGR (-?\d+(?:\.\d+)?)%",
    "rev_cagr3": r"(?:rev(?:enue)?|sales)[^;,%]{0,25}?3y[^;,%]{0,10}?(-?\d+(?:\.\d+)?)%|3y (?:rev(?:enue)?|sales) CAGR (-?\d+(?:\.\d+)?)%",
    "pat_cagr5": r"(?<!/)PAT[^;,%/]{0,15}?5y[^;,%]{0,10}?(-?\d+(?:\.\d+)?)%|5y PAT CAGR (-?\d+(?:\.\d+)?)%",
    "cfo_pat5": r"CFO/PAT[^;,%]{0,15}?(-?\d+(?:\.\d+)?)%",
    "de": r"D/E[^\d;,]{0,15}?(\d+(?:\.\d+)?)",
    "promoter": r"promoter(?: holding)?[^\d;,]{0,15}?(\d+(?:\.\d+)?)%",
}


def ff_numbers(summary: str | None) -> dict:
    """The figures FF quotes in its one-line reason, keyed like metrics(). Only what is plainly there."""
    out = {}
    s = summary or ""
    for k, pat in _PATS.items():
        m = re.search(pat, s, re.I)
        if m:
            v = next(g for g in m.groups() if g is not None)
            if k == "cfo_pat5" and not re.search(r"5y|5-year|five", s[max(0, m.start() - 25):m.end() + 12], re.I):
                continue                               # a 2y / 3y CFO/PAT is not our 5-year figure
            out[k] = float(v)
    m = re.search(r"\b(one|two|three|four|five|\d) loss years?", s, re.I)
    if m:
        w = m.group(1).lower()
        out["loss_years5"] = float({"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}.get(w) or w)
    return out


# ---------- 2. the label ----------

@dataclass
class Rule:
    """FF's grade read as gates (fitted by quality_validate.fit on 75 % of FF's grades):
    Poor on any red flag — cumulative CFO over the last 5 years (3 when shorter) at or under cfo_bad % of PAT
    (negative CFO always), loss_max+ loss years, ROCE under roce_poor, revenue CAGR under growth_poor, D/E over de_bad;
    Good when ROCE ≥ roce_good and revenue CAGR ≥ growth_good and CFO/PAT ≥ cfo_good, with no loss year;
    Moderate otherwise."""
    roce_good: float = 18.0
    growth_good: float = 17.0
    cfo_good: float = 20.0
    roce_poor: float = 11.0
    growth_poor: float = 0.0
    cfo_bad: float = 0.0
    loss_max: int = 2
    de_bad: float = 1.5


def _figs(m: dict) -> tuple:
    roce = m.get("roce_med5") if m.get("roce_med5") is not None else m.get("roe_med5")
    g5 = m.get("rev_cagr5")
    growth, gwin = (g5, "5y") if g5 is not None else (m.get("rev_cagr3"), "3y")
    return roce, growth, gwin, m.get("cfo_pat5"), m.get("cfo_sum5")


def is_lender(m: dict) -> bool:
    """Banks / NBFCs: Screener shows no ROCE, only ROE; lending is operating cash out, and borrowing is the business."""
    return bool(m.get("is_bank")) or (m.get("roce_med5") is None and m.get("roe_med5") is not None)


def flags(m: dict, r: Rule) -> list[str]:
    roce, growth, gwin, cfo, cfo_sum = _figs(m)
    out = []
    if is_lender(m):
        cfo = cfo_sum = None                      # CFO and D/E say nothing about a lender's quality
    if cfo_sum is not None and cfo_sum < 0:
        out.append(f"cumulative 5y CFO negative (₹{cfo_sum:,.0f} cr)")
    elif cfo is not None and cfo <= r.cfo_bad:
        out.append(f"weak cash conversion (CFO/PAT 5y {cfo:.0f}%)")
    if (m.get("loss_years5") or 0) >= r.loss_max:
        out.append(f"{m['loss_years5']} loss years in the last 5")
    if roce is not None and roce < r.roce_poor:
        out.append(f"low ROCE {roce:.1f}% 5y median")
    if growth is not None and growth < r.growth_poor:
        out.append(f"revenue {gwin} CAGR {growth:.1f}%")
    if m.get("de") is not None and m["de"] > r.de_bad and not is_lender(m):
        out.append(f"D/E {m['de']:.2f}")
    return out


def grade(m: dict | None, r: Rule | None = None) -> tuple[str | None, str]:
    """('good' | 'moderate' | 'poor' | None, reason). None when the history is too short to judge (FF: 'Not graded')."""
    r = r or Rule()
    if not m or (m.get("years") or 0) < 3 or (m.get("roce_med5") is None and m.get("roe_med5") is None):
        return None, "too little history to grade"
    roce, growth, gwin, cfo, _ = _figs(m)
    lender = is_lender(m)
    if lender:
        cfo = None
    facts = [f"{'ROE' if m.get('roce_med5') is None else 'ROCE'} {roce:.1f}% 5y median"]
    if growth is not None:
        facts.append(f"revenue {gwin} CAGR {growth:.1f}%")
    if cfo is not None:
        facts.append(f"CFO/PAT 5y {cfo:.0f}%")
    if m.get("de") is not None and not lender:
        facts.append(f"D/E {m['de']:.2f}")
    if m.get("loss_years5"):
        facts.append(f"{m['loss_years5']} loss year{'s' if m['loss_years5'] > 1 else ''} in 5")
    red = flags(m, r)
    if red:
        return "poor", "; ".join(red) + " — " + ", ".join(f for f in facts if not any(f.split(" ")[0] in x for x in red))
    if (roce is not None and roce >= r.roce_good and growth is not None and growth >= r.growth_good
            and (cfo is None or cfo >= r.cfo_good) and not m.get("loss_years5")):
        return "good", ", ".join(facts)
    return "moderate", ", ".join(facts)


def rule_info() -> dict | None:
    """The fitted rule's thresholds and its held-out agreement with FF (for the page), or None before fitting."""
    p = TRACKER_DIR / "quality" / "rule.json"
    return json.loads(p.read_text()) if p.exists() else None


def load_rule() -> Rule:
    """The fitted rule (quality_validate.save → data/tracker/quality/rule.json), else the hand-set defaults.
    `rule.chosen` carries the fitted way of working out the numbers."""
    p = TRACKER_DIR / "quality" / "rule.json"
    if p.exists():
        d = json.loads(p.read_text())
        r = Rule(**{k: v for k, v in d.items() if k in Rule.__dataclass_fields__})
        r.chosen = d.get("chosen") or {}
        return r
    return Rule()


# ---------- stored grades for the tracker's stocks ----------

SCHEMA = """
CREATE TABLE IF NOT EXISTS quality_grades (
    sid TEXT PRIMARY KEY,
    grade TEXT,                    -- good | moderate | poor | NULL (too little history)
    reason TEXT,
    metrics TEXT,                  -- JSON: the numbers the grade used
    basis TEXT,                    -- consolidated | standalone
    latest_year INTEGER,           -- last annual report in the numbers
    graded_at TEXT,
    error TEXT
)
"""


def ensure(conn) -> None:
    conn.execute(SCHEMA)


def _symbol(conn, sid: str) -> str:
    r = conn.execute("SELECT nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
    return (r[0] or r[1] or sid) if r else sid


def grade_stock(conn, sid: str, rule: Rule | None = None, fetch_missing: bool = True) -> dict:
    """Fetch (cached), work out the numbers the chosen way, grade, store. Returns the stored row."""
    from .util import now_ist
    ensure(conn)
    rule = rule or load_rule()
    chosen = getattr(rule, "chosen", None) or {}
    sym = _symbol(conn, sid)
    row = {"sid": sid, "grade": None, "reason": "", "metrics": None, "basis": None, "latest_year": None,
           "graded_at": now_ist().isoformat(timespec="seconds"), "error": None}
    try:
        d, basis = load(sym, fetch_missing=fetch_missing)
        if d is None:
            row["error"] = "no Screener numbers"
        else:
            ly = latest_year(d)
            lag = int((chosen.get("roce_med5") or ["", 0])[1] or 0)
            m = metrics(d, ly - lag if ly else None, (chosen.get("roce_med5") or ["", 0, "screener"])[2])
            if m.get("de") is None:
                m["de"] = m.get("de_latest")
            g, why = grade(m, rule)
            row.update(grade=g, reason=why, metrics=json.dumps(m), basis=basis, latest_year=ly)
    except Exception as exc:
        row["error"] = f"{exc.__class__.__name__}: {exc}"
    conn.execute("INSERT OR REPLACE INTO quality_grades VALUES(:sid,:grade,:reason,:metrics,:basis,:latest_year,"
                 ":graded_at,:error)", row)
    return row


def refresh(conn, limit: int = 2, max_age_days: int = MAX_AGE_DAYS) -> dict:
    """Grade a few followed stocks a tick: never graded first, then the oldest past max_age_days."""
    from datetime import timedelta
    from .util import now_ist
    ensure(conn)
    cutoff = (now_ist() - timedelta(days=max_age_days)).isoformat(timespec="seconds")
    todo = [r[0] for r in conn.execute(
        "SELECT s.sid FROM stocks s LEFT JOIN quality_grades q ON q.sid=s.sid "
        "WHERE (s.in_portfolio=1 OR s.in_watchlist=1 OR s.in_notes=1) "
        "AND (q.sid IS NULL OR q.graded_at < ?) ORDER BY q.graded_at IS NOT NULL, q.graded_at LIMIT ?",
        (cutoff, limit))]
    rule = load_rule()
    done = [grade_stock(conn, sid, rule) for sid in todo]
    return {"graded": len(done), "sids": todo}


def refresh_ff_pages(conn, limit: int = 1, max_age_days: int = MAX_AGE_DAYS) -> list[str]:
    """Re-read the Screener page of FF-graded stocks the tracker does not follow, oldest first, so the weekly
    re-check against FF (quality_validate.weekly) uses this year's numbers. Followed stocks are kept fresh by refresh()."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='ff_mt_stocks'").fetchone():
        return []
    syms = [r[0] for r in conn.execute(
        "SELECT ff_symbol FROM ff_mt_stocks WHERE quality_grade IN ('good','moderate','poor') "
        "AND (sid IS NULL OR sid NOT IN (SELECT sid FROM stocks WHERE in_portfolio=1 OR in_watchlist=1 OR in_notes=1))")]
    def age(sym):
        p = _cache_path(sym, "c")
        return p.stat().st_mtime if p.exists() else 0
    stale = [s for s in sorted(syms, key=age) if time.time() - age(s) >= max_age_days * 86400][:limit]
    for sym in stale:
        load(sym)
    return stale


def get(conn, sid: str) -> dict | None:
    ensure(conn)
    r = conn.execute("SELECT grade, reason, metrics, basis, latest_year, graded_at, error FROM quality_grades "
                     "WHERE sid=?", (sid,)).fetchone()
    if not r:
        return None
    return {"grade": r[0], "reason": r[1], "metrics": json.loads(r[2]) if r[2] else None, "basis": r[3],
            "latest_year": r[4], "graded_at": r[5], "error": r[6]}
