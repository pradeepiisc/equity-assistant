"""Template-fill variant ("fill"): the model only maps the statement - which columns exist (with their period end dates)
and which numbers sit in each metric's row. Code does everything else: it verifies every number against the page
text, decides which column is the current period / the year-ago / the previous quarter from the dates, computes every
% change, up / down, margin and bps, names the period (Q2 FY27, H1 FY27, FY26) and writes the financial lines.
The model's remaining job is the prose: orders, capex, guidance, tailwinds, headwinds, one-offs.

Works for quarterly, half-year, nine-month and annual statements: every column kind present gets its own line.
"""
from __future__ import annotations

import json
import re
from datetime import date

from .render import business_lines, to_cr_factor, _fmt, _num, NUMS, _line_numbers

KINDS = ("quarter", "half_year", "nine_months", "year")

SCHEMA = """{
  "basis": "consolidated | standalone | not stated",
  "unit": "unit printed above the statement, e.g. INR Mn, Rs. in Lakhs, Rs. in Crore",
  "columns": [{"label": "heading exactly as printed",
               "role": "cur_quarter | prev_quarter | yoy_quarter | cur_ytd | prev_ytd | cur_year | prev_year | other"}],
  "ytd_kind": "half_year | nine_months | none - what the year-to-date columns cover",
  "rows": {
    "revenue": [one number per column, null if blank],
    "expenses": [total expenses, one number per column],
    "ebitda": [only if the filing prints EBITDA, else null],
    "pat": [net profit for the period],
    "eps": [basic EPS]
  },
  "cash_flow": {"cfo": {"cur": number|null, "prev": number|null, "period": "e.g. H1 FY27"}} | null,
  "business": {
    "orders": "order book / inflow / new orders with numbers and date, or null",
    "capacity_capex": "capacity, expansion or capex plans with numbers and timing, or null",
    "guidance": "management's numeric targets with period, or null",
    "tailwind": "the main demand / pricing / policy / new-market tailwind, or null",
    "headwind": "the main cost / competition / delay / regulation headwind, or null",
    "one_offs": "exceptional items, a jump in other income or tax, dilution, pledge, auditor remark, litigation, or null"
  },
  "no_statement_summary": ["1-3 lines with the key facts, numbers and counterparty - only when the filing carries no financial statement, else []"],
  "other_points": ["0-3 further highlights from segment tables, management comments or the notes - each with its numbers and period"]
}"""

RULES = """RULES
1. Read the statement table (use the consolidated one when the filing has both). List EVERY column left to right with
   its printed heading and its role:
   cur_quarter = the quarter this filing reports (the latest quarter); prev_quarter = the quarter just before it;
   yoy_quarter = the same quarter a year earlier; cur_ytd / prev_ytd = the half-year or nine-month figures for the
   current year / a year earlier (ytd_kind says which); cur_year / prev_year = a full financial year and the one
   before; other = anything else. Decide by the dates in the headings - the order of the columns may vary
   (usually latest first, but some tables run oldest first).
2. Each row of "rows" is an array with one number per column, in the same order, copied exactly as printed (a blank
   or unreadable cell is null; a loss is negative). Take each row from its own line. Use the printed unit; do not
   convert anything. A row marked "incomplete" or "columns uncertain": give its first figure and null for the rest.
3. Do not compute anything - no growth, no margin, no EBITDA (null unless printed). Do not name the period.
4. For half-year and annual filings that include a cash flow statement, give net cash from operating activities for
   the current and the previous period in "cash_flow"; otherwise null.
5. business and other_points: facts from the pages only, each with its numbers and period; no profit-and-loss growth
   figures, no opinion, never write that something is missing. Read the pages again for guidance, tailwinds,
   headwinds and one-offs before answering null."""

NOTES = {
    "gemma4:26b-a4b": "MODEL NOTES\n- Check the column list against the table header before filling any row. Never pad a row with numbers from another row.",
    "qwen3.8:27b": "MODEL NOTES\n- Be complete on business and other_points; one sentence of facts each.",
}

EX_PAGES = """(example) Company: Harbor Fasteners Limited. Document: results.
=== Page 1 ===
Statement of Audited Consolidated Financial Results for the quarter and year ended 31 March 2026 (Rs. in Lakhs)
Particulars | Quarter ended 31.03.2026 | Quarter ended 31.12.2025 | Quarter ended 31.03.2025 | Year ended 31.03.2026 | Year ended 31.03.2025
Revenue from operations | 9,480.5 | 8,902.3 | 10,115.8 | 38,640.2 | 36,210.0
Total expenses | 8,420.0 | 8,010.6 | 8,801.4 | 34,120.5 | 31,990.2
Net profit after tax | 240.4 | 212.8 | -385.2 | 1,402.9 | 1,120.4
Basic EPS (Rs) | 1.20 | 1.06 | -1.93 | 7.02 | 5.61
Net cash from operating activities for FY26 was Rs 1,650 lakhs against Rs 1,210 lakhs in FY25.
Order book stood at Rs 412 crore on 31 March 2026. A second plant at Pune will add 30% capacity by Q3 FY27. Steel prices stayed high and weighed on margins."""

EX_ANSWER = json.dumps({
    "basis": "consolidated", "unit": "Rs. in Lakhs",
    "columns": [{"label": "Quarter ended 31.03.2026", "role": "cur_quarter"},
                {"label": "Quarter ended 31.12.2025", "role": "prev_quarter"},
                {"label": "Quarter ended 31.03.2025", "role": "yoy_quarter"},
                {"label": "Year ended 31.03.2026", "role": "cur_year"},
                {"label": "Year ended 31.03.2025", "role": "prev_year"}],
    "ytd_kind": "none",
    "rows": {"revenue": [9480.5, 8902.3, 10115.8, 38640.2, 36210.0],
             "expenses": [8420.0, 8010.6, 8801.4, 34120.5, 31990.2],
             "ebitda": [None, None, None, None, None],
             "pat": [240.4, 212.8, -385.2, 1402.9, 1120.4],
             "eps": [1.20, 1.06, -1.93, 7.02, 5.61]},
    "cash_flow": {"cfo": {"cur": 1650, "prev": 1210, "period": "FY26"}},
    "business": {"orders": "Order book Rs 412 Cr at 31 Mar 2026", "capacity_capex": "Pune plant to add 30% capacity by Q3 FY27",
                 "guidance": None, "tailwind": None, "headwind": "Steel prices stayed high, weighing on margins", "one_offs": None},
    "no_statement_summary": [], "other_points": []}, ensure_ascii=False)


def build(company: str, sid: str, kind: str, filed: str, body: str, model: str):
    system = ("You are a careful financial-document extraction engine. Output one JSON object only - no prose, no code fences.")
    head = (f"Return ONE JSON object with exactly these keys, in this order:\n{SCHEMA}\n\n{RULES}\n")
    user = (f"Company: {company} ({sid}). Document: {kind}, filed {filed}. Pages are marked \"=== Page N ===\"; tables are one row "
            f"per line, cells separated by \" | \".\n\n{head}{NOTES.get(model, '')}\n\nDOCUMENT\n{body}")
    ex_user = f"Company: Harbor Fasteners Limited. Document: results.\n\n{head}\nDOCUMENT\n{EX_PAGES}"
    return system, user, [(ex_user, EX_ANSWER)]


# ── code side ───────────────────────────────────────────────────────────────

def _date(s) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _fy_end_month(cols: list[dict]) -> int:
    ye = [c["end"] for c in cols if c["kind"] == "year" and c["end"]]
    return max(ye).month if ye else 3


def period_name(kind: str, end: date, fy_m: int) -> str:
    fy = end.year + (1 if end.month > fy_m else 0)
    q = ((end.month - fy_m - 1) % 12) // 3 + 1
    return {"quarter": f"Q{q} FY{fy % 100}", "half_year": f"H{(q - 1) // 2 + 1} FY{fy % 100}",
            "nine_months": f"9M FY{fy % 100}", "year": f"FY{fy % 100}"}.get(kind, "")


def _months_apart(a: date, b: date) -> int:
    return (a.year - b.year) * 12 + a.month - b.month


def clean_columns(d: dict) -> list[dict]:
    out = []
    for c in d.get("columns") if isinstance(d.get("columns"), list) else []:
        if not isinstance(c, dict):
            out.append({"kind": None, "end": None, "label": ""}); continue
        k = str(c.get("kind") or "").lower().replace("-", "_").replace(" ", "_")
        k = {"half": "half_year", "halfyear": "half_year", "nine_month": "nine_months", "9m": "nine_months", "annual": "year",
             "fy": "year", "qtr": "quarter"}.get(k, k)
        out.append({"label": str(c.get("label") or ""), "kind": k if k in KINDS else None, "end": _date(c.get("end"))})
    return out


def verify_rows(rows: dict, pages: list[str]) -> tuple[dict, list[str]]:
    """Per row: the line of the filing that holds the most of the row's numbers; a number not on that line is dropped."""
    lines = [_line_numbers(ln) for p in pages for ln in p.split("\n")]
    has = lambda v, ns: any(abs(n - abs(v)) <= max(0.006, 0.0005 * abs(v)) for n in ns)
    out, notes = {}, []
    for k, vals in (rows or {}).items():
        if not isinstance(vals, list):
            continue
        nums = [_num(v) for v in vals]
        best = max(lines, key=lambda ns: sum(1 for v in nums if v is not None and has(v, ns)), default=[])
        kept = [v if v is not None and has(v, best) else None for v in nums]
        dropped = [v for v, kp in zip(nums, kept) if v is not None and kp is None]
        if dropped:
            notes.append(f"{k}: {dropped} not on the filing's row - dropped")
        out[k] = kept
    return out, notes


def _chg(cur, base, tag):
    if cur is None or base is None:
        return None
    if cur > 0 and base > 0:
        p = (cur / base - 1) * 100
        return f"{'up' if p >= 0 else 'down'} {abs(p):.1f}% {tag}"
    return None


def _pat_chg(cur, base, tag):
    if cur is None or base is None:
        return None
    r = _chg(cur, base, tag)
    if r:
        return r
    if cur > 0 > base:
        return f"turned profit from a ₹{_fmt(base)} Cr loss {tag}"
    if cur < 0 < base:
        return f"turned to a loss from a profit of ₹{_fmt(base)} Cr {tag}"
    if cur < 0 and base < 0:
        return f"{'narrower' if abs(cur) < abs(base) else 'wider'} loss than ₹{_fmt(base)} Cr {tag}"
    return None


ROLES = ("cur_quarter", "prev_quarter", "yoy_quarter", "cur_ytd", "prev_ytd", "cur_year", "prev_year")


def names(period: str | None, ytd_kind: str | None) -> dict:
    """Display names from the tracker's own period for the filing ('Q2 FY27', 'H1 FY27', 'FY26'): the quarter, its
    half-year / nine-month / full-year companion."""
    p = (period or "").replace(" ", "").upper()
    m = re.match(r"(Q[1-4])FY(\d{2,4})", p)
    out = {}
    if m:
        q, fy = m.group(1), m.group(2)[-2:]
        out["cur_quarter"] = f"{q} FY{fy}"
        if q == "Q4":
            out["cur_year"] = f"FY{fy}"
        out["cur_ytd"] = {"half_year": f"H{1 if q == 'Q2' else 2} FY{fy}", "nine_months": f"9M FY{fy}"}.get(ytd_kind or "", f"YTD FY{fy}")
        out.setdefault("cur_year", f"FY{fy}")
        return out
    m = re.match(r"(H[12]|9M)FY(\d{2,4})", p)
    if m:
        out["cur_ytd"] = f"{m.group(1)} FY{m.group(2)[-2:]}"
    m = re.match(r"FY(\d{2,4})$", p)
    if m:
        out["cur_year"] = f"FY{m.group(1)[-2:]}"
    return out


def financial_lines(d: dict, rows: dict, period: str | None = None) -> list[str]:
    f = to_cr_factor(d.get("unit"))
    cols = d.get("columns") if isinstance(d.get("columns"), list) else []
    role_at = {}
    for i, c in enumerate(cols):
        r = str(c.get("role") if isinstance(c, dict) else "").lower()
        if r in ROLES and r not in role_at:
            role_at[r] = i
    if f is None or not rows.get("revenue"):
        return []
    nm = names(period, d.get("ytd_kind"))
    get = lambda k, r: (rows.get(k) or [])[role_at[r]] if r in role_at and role_at[r] < len(rows.get(k) or []) else None
    money = lambda k, r: None if get(k, r) is None else get(k, r) * f
    basis = d.get("basis") if d.get("basis") in ("consolidated", "standalone") else ""
    blocks = [("cur_quarter", "yoy_quarter", "prev_quarter"), ("cur_ytd", "prev_ytd", None), ("cur_year", "prev_year", None)]
    out, first = [], True
    for cur, yoy, qoq in blocks:
        if money("revenue", cur) is None:
            continue
        if cur == "cur_year" and "cur_quarter" in role_at and "cur_ytd" in role_at and nm.get("cur_year") == nm.get("cur_ytd"):
            continue
        name = nm.get(cur) or {"cur_quarter": "Quarter", "cur_ytd": "Year to date", "cur_year": "Full year"}[cur]
        head = f"{name} {basis}".strip() if first else name

        def ln(label, k, fn=_chg):
            c = money(k, cur)
            if c is None:
                return None
            parts = [x for x in (fn(c, money(k, yoy), "YoY"), fn(c, money(k, qoq), "QoQ") if qoq else None) if x]
            return f"{label} ₹{_fmt(c)} Cr" + (", " + " and ".join(parts) if parts else "")

        eps, eps_y = get("eps", cur), get("eps", yoy)
        m_ = lambda v: f"{'-' if v < 0 else ''}₹{abs(v):.2f}"
        pl = ln("net profit" if (money("pat", cur) or 0) >= 0 else "net loss", "pat", _pat_chg)
        if pl and eps is not None:
            pl += f"; EPS {m_(eps)}" + (f" vs {m_(eps_y)} YoY" if eps_y is not None else "")
        if first:
            out.append(f"{head} {ln('revenue', 'revenue')}")
            e_line = ln("EBITDA", "ebitda")
            if e_line:
                if money("revenue", cur):
                    mg = money("ebitda", cur) / money("revenue", cur) * 100
                    e_line += f"; margin {mg:.1f}%"
                    if money("ebitda", yoy) is not None and money("revenue", yoy):
                        bp = (mg - money("ebitda", yoy) / money("revenue", yoy) * 100) * 100
                        e_line += f", {'up' if bp >= 0 else 'down'} {abs(bp):.0f} bps YoY"
                out.append(e_line)
            elif money("expenses", cur) is not None:
                out.append(ln("Total expenses", "expenses"))
            if pl:
                out.append(pl[0].upper() + pl[1:])
        else:
            out.append(f"{head}: {ln('revenue', 'revenue')}" + (f"; {pl}" if pl else ""))
        first = False
    cf = d.get("cash_flow")
    cfo = cf.get("cfo") if isinstance(cf, dict) else None
    if isinstance(cfo, dict) and _num(cfo.get("cur")) is not None:
        c, p = _num(cfo["cur"]) * f, None if _num(cfo.get("prev")) is None else _num(cfo["prev"]) * f
        s_ = f"{cfo.get('period') or 'Period'} cash flow from operations ₹{_fmt(c)} Cr"
        if p is not None:
            s_ += f" vs ₹{_fmt(p)} Cr" + (f", {_chg(c, p, 'YoY')}" if c > 0 and p > 0 else "")
        out.append(s_)
    return out


def other_lines(d: dict) -> list[str]:
    pts = d.get("other_points")
    extra = [str(x).strip() for x in pts if str(x).strip()] if isinstance(pts, list) else []
    return business_lines(d) + extra
