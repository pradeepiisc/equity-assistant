"""Repairs to the page text (tracker/layout.py output) that the lab tries before the prompt sees it. Pure functions of the
text - no filing- or company-specific rules. Nothing here is imported by the tracker.

  split_side_by_side(page)   a results statement printed as  [standalone figures] | label | [consolidated figures]
                             becomes two sections, one per basis, each with its own header and rows
  clean_ocr_numbers(page)    OCR slips inside table cells: "$1,671.58" -> "51,671.58", "5,167.05," -> "5,167.05", ...
  fix_rupee_sign(page)       "%7,198.5 million" / "2%4,171.1 million" -> "₹7,198.5 million" (the ₹ glyph read as % / 2%)
  fix_pages(pages)           all three
"""
from __future__ import annotations

import re
from collections import Counter

SPLIT = re.compile(r"\s*\|\s*")
NUM = re.compile(r"^[(\[‘'’\"$§]?[-–−]?[\d,]*\d(?:\.\d+)?[)\],;]?%?$")
DATE = re.compile(r"^\d{1,2}[-/ .][A-Za-z0-9]{2,9}[-/ .,]+\d{2,4}$")
NIL = re.compile(r"^(?:|[-–—=~_.#:']{1,3})$")


def _figure(c: str) -> bool:
    return bool(NUM.match(c) or DATE.match(c) or NIL.match(c))


def _has_text(c: str) -> bool:
    return bool(re.search(r"[A-Za-z]{3,}", c)) and not _figure(c) and not re.match(r"^\(?(un)?audited\)?\W*$", c, re.I)


def _middle(line: str) -> tuple[list[str], str, list[str]] | None:
    """(left figures, label, right figures) when a text cell sits between two runs of figure cells."""
    cells = SPLIT.split(line.strip().strip("|"))
    for i in range(3, len(cells) - 3):
        if _has_text(cells[i]) and all(_figure(c) for c in cells[:i]) and all(_figure(c) for c in cells[i + 1:]):
            if any(c for c in cells[:i]) or any(c for c in cells[i + 1:]):
                return cells[:i], cells[i], cells[i + 1:]
    return None


def _side(label: str, cells: list[str], n: int) -> str:
    """One basis's row. A row that lost a figure (OCR) keeps only its first figure - the current period, always leftmost."""
    cells = [c for c in cells]
    while cells and not cells[-1].strip():
        cells.pop()
    while cells and not cells[0].strip() and len(cells) > n:
        cells.pop(0)
    if len(cells) == n or not any(c.strip() for c in cells):
        return " | ".join([label] + cells)
    first = next((c for c in cells if c.strip()), "")
    return f"{label} | {first} | [row incomplete in the scan: only the first figure, the current period, is reliable]"


def split_side_by_side(page: str) -> str:
    lines = page.split("\n")
    mids = [(k, _middle(ln)) for k, ln in enumerate(lines)]
    mids = [(k, m) for k, m in mids if m]
    if len(mids) < 6:
        return page
    n_left = Counter(len(m[0]) for _, m in mids).most_common(1)[0][0]
    n_right = Counter(len(m[2]) for _, m in mids).most_common(1)[0][0]
    first, last = mids[0][0], mids[-1][0]
    head = "\n".join(lines[:first])
    stand_first = True
    for txt in (head, page[:1500]):
        s, c = re.search(r"stand", txt, re.I), re.search(r"consol|lidated", txt, re.I)
        if s and c:
            stand_first = s.start() < c.start()
            break
        if s or c:
            stand_first = bool(s) if True else stand_first
            break
    names = ("STANDALONE", "CONSOLIDATED") if stand_first else ("CONSOLIDATED", "STANDALONE")
    left, right = [], []
    for k in range(first, last + 1):
        ln, m = lines[k], dict(mids).get(k)
        if m:
            l, label, r = m
            left.append(_side(label, l, n_left))
            right.append(_side(label, r, n_right))
        else:
            cells = SPLIT.split(ln.strip().strip("|"))
            half = len(cells) // 2
            if cells and all(re.match(r"^\(?(un)?audited\)?\W*$", c.strip(), re.I) or not c.strip() for c in cells):
                continue
            if len(cells) == n_left + n_right and all(_figure(c) for c in cells):
                left.append(" | ".join(cells[:n_left]) + "   [row label on the line above]")
                right.append(" | ".join(cells[n_left:]) + "   [row label on the line above]")
            elif len(cells) % 2 == 0 and half >= 3 and [c.lower() for c in cells[:half]] == [c.lower() for c in cells[half:]]:
                left.append(" | ".join(cells[:half])); right.append(" | ".join(cells[half:]))
            elif re.match(r"^\W*standal\w*\W+c+\W+lidated\W*$", ln.strip(), re.I) or re.search(r"\bstandal\b", ln, re.I):
                continue
            else:
                left.append(ln); right.append(ln)
    tail = "\n".join(lines[last + 1:])
    sections = {names[0]: left, names[1]: right}
    out = [head, "[This table was printed with standalone and consolidated side by side; it is split below, one section per basis.]"]
    for nm in ("STANDALONE", "CONSOLIDATED"):
        out += [f"--- {nm} ---"] + sections[nm]
    out.append(tail)
    return "\n".join(x for x in out if x != "")


GLYPH = re.compile(r"^([(\[‘'’\"]*)([$§S])(\d{1,3}(?:,\d{2,3})*(?:\.\d+)?|\d+(?:\.\d+)?)([)\],;]*)$")


def clean_ocr_numbers(page: str) -> str:
    out = []
    for ln in page.split("\n"):
        if " | " in ln:
            cells = ln.split(" | ")
            for i, c in enumerate(cells):
                t = c.strip()
                m = GLYPH.match(t)
                if m:
                    t = "5" + m.group(3)                      # tesseract reads a leading 5 as $ / § / S
                t = re.sub(r"^[‘’']+(?=\d)", "", t)           # stray opening quote
                if re.match(r"^[\d,]*\d(?:\.\d+)?[,;]$", t):
                    t = t[:-1]                                 # trailing comma
                if re.match(r"^[\d,]*\d(?:\.\d+)?\)$", t) and "(" not in t:
                    t = t[:-1]                                 # closing bracket with no opening one
                cells[i] = c.replace(c.strip(), t) if c.strip() else c
            ln = " | ".join(cells)
        out.append(ln)
    return "\n".join(out)


RUPEE = re.compile(r"(?<![\w₹])(?:2%|%|\?)(?=\d[\d,]*(?:\.\d+)?\s*(?:million|mn|billion|bn|crore|cr|lakh)s?\b)", re.I)


def fix_rupee_sign(page: str) -> str:
    return RUPEE.sub("₹", page)


def fix_pages(pages: list[str], *, side_by_side: bool = True, ocr: bool = True, rupee: bool = True) -> list[str]:
    out = []
    for p in pages:
        if ocr:
            p = clean_ocr_numbers(p)
        if rupee:
            p = fix_rupee_sign(p)
        if side_by_side:
            p = split_side_by_side(p)
        out.append(p)
    return out
