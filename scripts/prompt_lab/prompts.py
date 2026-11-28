"""Prompt variants for the local models. Nothing here is imported by the tracker.

`lean` asks for a short JSON (period, basis, unit, the statement's columns, the key figures exactly as printed, then
the summary) instead of the tracker's 15-key schema. The figures come before the summary so the model has read each
row and column before it writes a sentence about it; code (render.py) can then compute every YoY / QoQ and every
up / down itself.

MODEL_NOTES holds the model-specific lines. Rules are about reading and arithmetic, never about a company or a filing.
"""
from __future__ import annotations

import json

SCHEMA = """{
  "period": "the period the statement's own header names, e.g. Q2 FY27 or H1 FY27 (not the filing date)",
  "basis": "consolidated | standalone | not stated",
  "unit": "the unit printed above the statement, e.g. INR Mn, Rs. in Lakhs, Rs. in Crore",
  "columns": ["the statement's column headings, left to right, as printed"],
  "figures": {
    "revenue": {"cur": number, "qoq_base": number|null, "yoy_base": number|null},
    "expenses": {"cur": number|null, "qoq_base": number|null, "yoy_base": number|null},
    "ebitda": {"cur": number|null, "qoq_base": number|null, "yoy_base": number|null},
    "pat": {"cur": number|null, "qoq_base": number|null, "yoy_base": number|null},
    "eps": {"cur": number|null, "qoq_base": number|null, "yoy_base": number|null}
  },
  "summary": ["3-5 lines"],
  "business": {
    "orders": "order book / inflow / new orders with numbers and date, or null",
    "capacity_capex": "capacity, expansion or capex plans with numbers and timing, or null",
    "guidance": "management's numeric targets with period, or null",
    "tailwind": "the main demand / pricing / policy / new-market tailwind, or null",
    "headwind": "the main cost / competition / delay / regulation headwind, or null",
    "one_offs": "exceptional items, a jump in other income or tax, dilution, pledge, auditor remark, litigation, or null"
  }
}"""

RULES = """RULES
1. Read the statement table first. Each figure comes from ONE row and the column named in "columns": cur = the
   column of the period above, yoy_base = the same period a year earlier, qoq_base = the quarter just before (only
   for a quarterly period; null for a half-year or a full year). Copy numbers exactly as printed, in the printed
   unit; a missing or blank cell is null. Use the consolidated statement when the filing has both. EBITDA only if
   the filing prints it (never add it up yourself; use null). A row marked "incomplete" or "columns uncertain"
   gives only its first figure (cur); its other columns are null. "expenses" = total expenses.
2. In the summary, write money in Rs crore: 1 crore = 10 million = 100 lakh; Rs X million = X/10 Cr; Rs X lakh =
   X/100 Cr. Name the period and consolidated / standalone on the first line.
3. Direction and growth come only from the two numbers. Growth % = (cur - base) / base * 100. Compare the numbers
   before choosing "up" or "down": a figure that is smaller than its base is DOWN, never "up from".
   If either number is a loss or zero, do not give a %; say "profit of X vs loss of Y" or "loss of X vs profit of Y".
4. Never mix periods: a year-to-date or half-year figure is labelled as such and is never compared with a quarter.
5. Only facts the pages state. If an item is not in the filing, leave it out - never write that it is missing.
   Every number in the summary must be in the pages or computed from two numbers that are.
6. The summary lines, in this order, each at most 28 words: (1) revenue with YoY and QoQ; (2) expenses / EBITDA /
   operating margin with the change (margin change in bps); (3) net profit and EPS with YoY; (4) order book or
   inflow, capacity / capex; (5) guidance with its numbers, the main tailwind and headwind, any one-off, exceptional
   item, dilution or pledge. Skip a line when the filing has nothing for it. Fill every "business" field the pages
   support - read them again for guidance, tailwinds, headwinds and one-offs before you answer null. If the filing carries no financial
   statement (an order win, a notice), write 1-3 lines with the key numbers and the counterparty."""

MODEL_NOTES = {
    "gemma4:26b-a4b": """MODEL NOTES
- Before writing any "up" or "down", say to yourself which number is larger. Growth uses the SAME row for both numbers.
- The column order of a results table is usually: this quarter, previous quarter, same quarter last year, then
  year-to-date columns. Do not take a half-year column for a quarter. Check "columns" again before each figure.
- Report the period the statement header names. A filing for the quarter ended 30 Sep is Q2 of an April-March year.
- Leave a figure out rather than guess it.""",
    "qwen3.8:27b": """MODEL NOTES
- Be complete: every summary line in rule 6 whose facts are in the pages must appear, with its numbers and its change.
- Keep each line to one sentence of facts; no commentary, no hedging, no repeated figures across lines.""",
}

EXAMPLE_PAGES = """(example) Company: Harbor Fasteners Limited. Document: results.
=== Page 1 ===
Statement of Unaudited Consolidated Financial Results for the quarter ended 30 June 2026 (Rs. in Lakhs)
Particulars | Q1 FY27 | Q4 FY26 | Q1 FY26 | FY26
Revenue from operations | 9,480.5 | 8,902.3 | 10,115.8 | 38,640.2
Total expenses | 8,420.0 | 8,010.6 | 8,801.4 | 34,120.5
EBITDA | 1,170.2 | 1,040.0 | 1,512.6 | 5,310.4
Net profit after tax | 240.4 | 212.8 | 385.2 | 1,402.9
Basic EPS (Rs) | 1.20 | 1.06 | 1.93 | 7.02
Order book stood at Rs 412 crore on 30 June 2026. A second plant at Pune will add 30% capacity by Q3 FY27. Steel prices stayed high and weighed on margins."""

_EX_FIG = {"revenue": {"cur": 9480.5, "qoq_base": 8902.3, "yoy_base": 10115.8},
           "ebitda": {"cur": 1170.2, "qoq_base": 1040.0, "yoy_base": 1512.6},
           "pat": {"cur": 240.4, "qoq_base": 212.8, "yoy_base": 385.2},
           "eps": {"cur": 1.20, "qoq_base": 1.06, "yoy_base": 1.93}}
_EX_BUSINESS = {"orders": "Order book Rs 412 Cr at 30 Jun 2026", "capacity_capex": "Pune plant to add 30% capacity by Q3 FY27",
                "guidance": None, "tailwind": None, "headwind": "Steel prices stayed high, weighing on margins", "one_offs": None}
_EX_SUMMARY = [
    "Q1 FY27 consolidated revenue Rs 94.81 Cr, down 6.3% YoY and up 6.5% QoQ; expenses Rs 84.20 Cr",
    "EBITDA Rs 11.70 Cr, down 22.6% YoY and up 12.5% QoQ; margin 12.3% vs 15.0% a year ago, down 261 bps",
    "Net profit Rs 2.40 Cr, down 37.6% YoY and up 13.0% QoQ; EPS Rs 1.20 vs Rs 1.93 a year ago"] + [v for v in _EX_BUSINESS.values() if v]

EXAMPLE_ANSWER = json.dumps({
    "period": "Q1 FY27", "basis": "consolidated", "unit": "Rs. in Lakhs",
    "columns": ["Q1 FY27", "Q4 FY26", "Q1 FY26", "FY26"], "figures": _EX_FIG,
    "summary": _EX_SUMMARY, "business": _EX_BUSINESS}, ensure_ascii=False)


def build(company: str, sid: str, kind: str, filed: str, body: str, model: str) -> tuple[str, str, list[tuple[str, str]]]:
    """(system, user prompt, one-shot examples) for the lean variant."""
    system = ("You are a careful financial analyst. You write short, exact summaries of stock-exchange filings for a "
              "small-cap investor. Output one JSON object only - no prose, no code fences.")
    user = (f"Company: {company} ({sid}). Document: {kind}, filed {filed}. Pages are marked \"=== Page N ===\"; tables are "
            f"one row per line, cells separated by \" | \".\n\nReturn ONE JSON object with exactly these keys, in this order:\n"
            f"{SCHEMA}\n\n{RULES}\n{MODEL_NOTES.get(model, '')}\n\nDOCUMENT\n{body}")
    ex_user = (f"Company: Harbor Fasteners Limited. Document: results.\n\nReturn ONE JSON object with exactly these keys, in "
               f"this order:\n{SCHEMA}\n\n{RULES}\n\nDOCUMENT\n{EXAMPLE_PAGES}")
    return system, user, [(ex_user, EXAMPLE_ANSWER)]
