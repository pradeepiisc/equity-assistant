"""Financial lines computed by code from the figures the model copied from the statement (prompts.py `figures`)."""
from __future__ import annotations

import re

UNIT = [(re.compile(r"lakh\s+crore|lac\s+crore", re.I), 1e5), (re.compile(r"crore|\bcr\b", re.I), 1.0),
        (re.compile(r"lakh|lac", re.I), 0.01), (re.compile(r"\bmn\b|million|\bm\b", re.I), 0.1),
        (re.compile(r"\bbn\b|billion", re.I), 100.0), (re.compile(r"thousand|'000|\bk\b", re.I), 1e-4)]


def to_cr_factor(unit: str | None) -> float | None:
    for rx, f in UNIT:
        if rx.search(unit or ""):
            return f
    return None


def _num(v):
    try:
        return None if v is None or isinstance(v, bool) else float(str(v).replace(",", ""))
    except ValueError:
        return None


def _fmt(v: float) -> str:
    return f"{abs(v):,.2f}" if abs(v) < 1000 else f"{abs(v):,.1f}"


def _change(cur, base, tag: str) -> str | None:
    if cur is None or base is None:
        return None
    if cur > 0 and base > 0:
        p = (cur / base - 1) * 100
        return f"{'up' if p >= 0 else 'down'} {abs(p):.1f}% {tag}"
    return None


def _profit(cur, base, tag: str, unit: str = "Cr") -> str:
    if cur is None or base is None:
        return ""
    if cur > 0 and base > 0:
        return _change(cur, base, tag) or ""
    if cur > 0 > base:
        return f"turned profit from a ₹{_fmt(base)} {unit} loss {tag}"
    if cur < 0 < base:
        return f"turned to loss from a profit of ₹{_fmt(base)} {unit} {tag}"
    if cur < 0 and base < 0:
        return f"{'narrower' if abs(cur) < abs(base) else 'wider'} loss than ₹{_fmt(base)} {unit} {tag}"
    return ""


def financial_lines(d: dict) -> list[str]:
    """Up to three lines (revenue; EBITDA and margin; net profit and EPS). [] when the unit or the revenue is unknown."""
    f = to_cr_factor(d.get("unit"))
    fig = d.get("figures") if isinstance(d.get("figures"), dict) else {}
    def g(k, c):
        v = _num((fig.get(k) or {}).get(c)) if isinstance(fig.get(k), dict) else None
        return v if v is None or k == "eps" else v * f
    rev = g("revenue", "cur")
    if f is None or rev is None:
        return []
    cr = lambda v: v
    per = str(d.get("period") or "").strip()
    basis = d.get("basis") if d.get("basis") in ("consolidated", "standalone") else ""
    head = " ".join(x for x in (per, basis) if x)
    out = []
    parts = [x for x in (_change(rev, g("revenue", "yoy_base"), "YoY"), _change(rev, g("revenue", "qoq_base"), "QoQ")) if x]
    out.append(f"{head} revenue ₹{_fmt(cr(rev))} Cr" + (", " + " and ".join(parts) if parts else ""))
    x = g("expenses", "cur")
    e = g("ebitda", "cur")
    if x is not None and e is None:
        parts = [y for y in (_change(x, g("expenses", "yoy_base"), "YoY"), _change(x, g("expenses", "qoq_base"), "QoQ")) if y]
        out.append(f"Total expenses ₹{_fmt(x)} Cr" + (", " + " and ".join(parts) if parts else ""))
    if e is not None:
        parts = [x for x in (_change(e, g("ebitda", "yoy_base"), "YoY"), _change(e, g("ebitda", "qoq_base"), "QoQ")) if x]
        line = f"EBITDA ₹{_fmt(cr(e))} Cr" + (", " + " and ".join(parts) if parts else "")
        if rev > 0:
            m = e / rev * 100
            line += f"; margin {m:.1f}%"
            ry, ey = g("revenue", "yoy_base"), g("ebitda", "yoy_base")
            if ry and ey is not None and ry > 0:
                bp = (m - ey / ry * 100) * 100
                line += f", {'up' if bp >= 0 else 'down'} {abs(bp):.0f} bps YoY"
        out.append(line)
    p = g("pat", "cur")
    if p is not None:
        tail = ", ".join(x for x in (_profit(p, g("pat", "yoy_base"), "YoY"), _profit(p, g("pat", "qoq_base"), "QoQ")) if x)
        label = "Net profit" if p >= 0 else "Net loss"
        line = f"{label} ₹{_fmt(cr(p))} Cr" + (", " + tail if tail else "")
        eps, eps_y = g("eps", "cur"), g("eps", "yoy_base")
        if eps is not None:
            line += f"; EPS ₹{eps:.2f}" + (f" vs ₹{eps_y:.2f} YoY" if eps_y is not None else "")
        out.append(line)
    return out


def business_lines(d: dict) -> list[str]:
    b = d.get("business")
    if isinstance(b, list):
        return [str(x).strip() for x in b if str(x).strip()]
    if not isinstance(b, dict):
        return []
    out = []
    for k in ("orders", "capacity_capex", "guidance", "tailwind", "headwind", "one_offs"):
        v = b.get(k)
        if isinstance(v, str) and v.strip() and v.strip().lower() not in ("null", "none", "n/a", "not stated"):
            out.append(v.strip().rstrip("."))
    return out


NUMS = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?")


def _line_numbers(line: str) -> list[float]:
    out = []
    for m in NUMS.finditer(line):
        try:
            out.append(abs(float(m.group(0).strip("()-").replace(",", ""))))
        except ValueError:
            pass
    return out


def verify_figures(d: dict, pages: list[str]) -> tuple[dict, list[str]]:
    """Keep only figures the pages print: `cur` must be in a line of the filing and each base in the SAME line (the
    same table row, or the same sentence). A metric whose `cur` is not printed is dropped; a base that is not on
    cur's row becomes null. Returns the cleaned dict and what was removed."""
    lines = [ln for p in pages for ln in p.split("\n")]
    nums = [(ln, _line_numbers(ln)) for ln in lines]
    fig = d.get("figures") if isinstance(d.get("figures"), dict) else {}
    out, notes = {}, []
    for k, f in fig.items():
        if not isinstance(f, dict):
            continue
        cur = _num(f.get("cur"))
        if cur is None:
            continue
        has = lambda v, ns: any(abs(n - abs(v)) <= max(0.006, 0.0005 * abs(v)) for n in ns)
        rows = [ns for ln, ns in nums if has(cur, ns)]
        if not rows:
            notes.append(f"{k}: {cur} not printed - dropped")
            continue
        clean = {"cur": cur}
        for b in ("qoq_base", "yoy_base"):
            v = _num(f.get(b))
            if v is not None and any(has(v, ns) for ns in rows):
                clean[b] = v
            elif v is not None:
                notes.append(f"{k}.{b}: {v} not on the same row as {cur} - dropped")
        out[k] = clean
    return {**d, "figures": out}, notes
