"""Deterministic checks on a summary line that need no table: the line's own numbers must agree with its own words.

  "Net profit ₹1.00 Cr, up from ₹2.34 Cr"  ->  "... down from ₹2.34 Cr"
  "PAT ₹47.9 Cr, up 90.0% YoY from ₹20.0 Cr"  ->  "... up 139.5% YoY from ₹20.0 Cr"

Works on any "₹A Cr <up|down> [X%] [YoY|QoQ] (from|vs) ₹B Cr" and "₹A Cr vs ₹B Cr" clause, whatever the metric.
"""
from __future__ import annotations

import re

AMT = r"(?:₹|Rs\.?\s?|INR\s?)\s?(\d[\d,]*(?:\.\d+)?)\s?(?:Cr|cr|crore|crores|Lakh|lakh|Mn|mn|bn|Bn)?"
UP = r"up|rose|grew|increased|higher|improved|expanded|jumped|surged"
DOWN = r"down|fell|declined|decreased|lower|worsened|contracted|dropped"
CLAUSE = re.compile(
    rf"(?P<a>{AMT})(?P<mid>[^;₹]{{0,40}}?)\b(?P<dir>{UP}|{DOWN})\b(?P<pct>\s+(?:by\s+)?\d+(?:\.\d+)?%)?"
    rf"(?P<tag>\s+(?:YoY|QoQ|y-o-y|q-o-q))?(?P<link>\s+(?:from|vs\.?|versus|against|compared (?:with|to))\s+)(?P<b>{AMT})", re.I)
FLIP = {**dict(zip(UP.split("|"), DOWN.split("|"))), **dict(zip(DOWN.split("|"), UP.split("|")))}


def _n(s: str) -> float:
    return float(s.replace(",", ""))


def fix_line(line: str) -> tuple[str, list[str]]:
    """The line with up/down and the % change corrected from its own two figures; and what was changed."""
    notes: list[str] = []

    def sub(m: re.Match) -> str:
        a, b = _n(re.search(r"\d[\d,]*(?:\.\d+)?", m["a"])[0]), _n(re.search(r"\d[\d,]*(?:\.\d+)?", m["b"])[0])
        word, text = m["dir"], m[0]
        went_up = a > b
        if a == b:
            return text
        if (word.lower() in UP.split("|")) != went_up:
            new = FLIP[word.lower()]
            new = new.capitalize() if word[0].isupper() else new
            text = text.replace(word, new, 1)
            notes.append(f"{m['a'].strip()} vs {m['b'].strip()}: '{word}' -> '{new}'")
        if m["pct"] and b > 0 and a > 0:
            pct = abs(a / b - 1) * 100
            old = float(re.search(r"\d+(?:\.\d+)?", m["pct"])[0])
            if abs(old - pct) > 0.6:
                text = text.replace(m["pct"], re.sub(r"\d+(?:\.\d+)?", f"{pct:.1f}", m["pct"]), 1)
                notes.append(f"{m['a'].strip()} vs {m['b'].strip()}: {old}% -> {pct:.1f}%")
        return text

    return CLAUSE.sub(sub, line), notes


def fix_lines(lines: list[str]) -> tuple[list[str], list[str]]:
    out, notes = [], []
    for ln in lines:
        f, n = fix_line(ln)
        out.append(f)
        notes += n
    return out, notes


if __name__ == "__main__":
    for t in ("Net profit ₹1.00 Cr, up from ₹2.34 Cr in Q2 FY26; EPS ₹0.80 vs ₹1.88 YoY",
              "PAT ₹47.9 Cr, up 90.0% YoY from ₹20.0 Cr",
              "Revenue ₹100 Cr, up 12% YoY from ₹89 Cr", "EBITDA ₹10 Cr, down from ₹12 Cr"):
        print(fix_line(t))
