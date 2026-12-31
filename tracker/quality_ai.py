"""
An AI grader for business quality, the way FF says it grades ("AI grade from fundamentals: ROCE, growth, stability,
debt and cash flow"): gpt-4.1 (llm.client) gets the same figures our rule uses plus a six-year table, and 30 of FF's
graded examples from the fitting 75 % (10 per grade, with FF's one-line reason). Scored on the held-out 25 % — the same
stocks quality_validate scores our rule on — and on 30 fitting stocks not used as examples (a consistency check).

An experiment, not a live grade: `python -m tracker.quality_ai` writes data/tracker/evals/quality-ai-<date>.md.
Each answer is cached (data/tracker/llm/quality_ai_*), so a re-run costs nothing; calls count in llm_calls / the budget.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import Counter

from . import quality as q
from . import quality_validate as v
from .config import TRACKER_DIR
from .util import now_ist

GRADES = ("good", "moderate", "poor")
PROMPT_VERSION = "v1"
N_EXAMPLES = 10            # per grade
N_CHECK = 30               # fitting stocks not shown as examples

SYSTEM = ("You grade the business quality of Indian listed companies from their fundamentals, matching a particular "
          "research desk's grades. Output strict JSON only.")

INSTRUCTIONS = """Grade this company's business quality as "good", "moderate" or "poor".

The research desk grades from fundamentals: ROCE, growth, stability, debt and cash flow. Learn its standards from its
graded examples below (each with the desk's own one-line reason) and grade the new company the way the desk would.
Use only the figures given; do not use outside knowledge of the company.

Return JSON: {"grade": "good" | "moderate" | "poor", "reason": "one line in the desk's style, quoting the deciding figures"}

Figures: ROCE % (5y median and latest), revenue CAGR % (3y, 5y), PAT CAGR % 5y, cumulative CFO/PAT % over 5y, cumulative
5y CFO (Rs cr), years of positive free cash flow in the last 5, loss years in the last 5, debt/equity, promoter holding %
(and its change over the period), standard deviation of operating margin (pts, lower = steadier), lender (bank/NBFC) or not.
"""


def _fmt(x, nd=1):
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def card(sym: str, m: dict, company: str | None, industry: str | None) -> str:
    d, basis = q.load(sym, fetch_missing=False)
    lines = [f"Company: {company or sym} ({industry or 'industry n/a'}), {basis or 'n/a'} accounts, "
             f"{m.get('years')} years of history",
             "Figures: " + ", ".join(f"{k} {_fmt(m.get(k), 2 if k == 'de' else 1)}" for k in (
                 "roce_med5", "roce_last", "rev_cagr3", "rev_cagr5", "pat_cagr5", "cfo_pat5", "cfo_sum5", "fcf_pos5",
                 "loss_years5", "de", "promoter", "promoter_chg", "opm_sd", "is_bank"))]
    if d:
        ly = q.latest_year(d)
        roce = q.roce_series(d, "end")
        ys = [y for y in range(ly - 5, ly + 1)] if ly else []
        row = lambda name, ser, nd=0: f"{name}: " + " | ".join(_fmt(ser.get(y), nd) for y in ys)
        opm = {y: (d["op_profit"].get(y) / d["sales"][y] * 100) if d["sales"].get(y) and d["op_profit"].get(y) is not None
               else None for y in ys}
        lines += [f"Years: " + " | ".join(f"FY{y % 100:02d}" for y in ys),
                  row("Sales cr", d["sales"]), row("OPM %", opm, 1), row("PAT cr", d["pat"]),
                  row("ROCE %", roce, 1), row("CFO cr", d["cfo"])]
    return "\n".join(lines)


def _hash(s: str) -> str:
    return hashlib.sha1(s.encode()).hexdigest()


def sets(conn):
    data, rows = v.build(conn)
    train, test = v.split(rows)
    ch = {k: tuple(x) for k, x in q.load_rule().chosen.items()}
    meta = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT ff_symbol, company, industry FROM ff_mt_stocks")}
    m = {s: v.ours(data[s], ch) for s in data}
    ok = lambda s: m.get(s) is not None
    tr = sorted((s for s in train if ok(s)), key=_hash)
    examples = [s for g in GRADES for s in [x for x in tr if data[x]["grade"] == g][:N_EXAMPLES]]
    check = [s for s in tr if s not in examples][:N_CHECK]
    test_syms = sorted((s for s in test if ok(s)), key=_hash)
    return data, m, meta, examples, check, test_syms


def prompt_for(sym, data, m, meta, examples) -> str:
    ex = "\n\n".join(f"Example {i + 1}\n{card(s, m[s], *meta.get(s, (None, None)))}\n"
                     f"Desk's grade: {data[s]['grade']} — {data[s]['summary']}" for i, s in enumerate(examples))
    return (f"{INSTRUCTIONS}\nGRADED EXAMPLES\n\n{ex}\n\nCOMPANY TO GRADE\n{card(sym, m[sym], *meta.get(sym, (None, None)))}\n")


def grade_one(conn, settings, sym, data, m, meta, examples) -> dict:
    from .extract import llm_json
    p = prompt_for(sym, data, m, meta, examples)
    name = f"quality_ai_{PROMPT_VERSION}_{sym}_{_hash(p)[:10]}"
    out = llm_json(conn, settings, p, purpose="quality_ai", sid=None, cache_name=name, system=SYSTEM, max_tokens=200)
    g = str(out.get("grade", "")).strip().lower()
    return {"grade": g if g in GRADES else None, "reason": out.get("reason")}


def run(conn) -> dict:
    from .config import load_settings
    settings = load_settings()
    data, m, meta, examples, check, test_syms = sets(conn)
    rule = q.load_rule()
    res = {}
    for name, syms in (("held_out", test_syms), ("check", check)):
        rows = []
        for s in syms:
            ai = grade_one(conn, settings, s, data, m, meta, examples)
            rows.append({"sym": s, "ff": data[s]["grade"], "ai": ai["grade"], "ai_reason": ai["reason"],
                         "rule": q.grade(m[s], rule)[0], "ff_reason": data[s]["summary"]})
            conn.commit()
        n = len(rows)
        res[name] = {"n": n, "rows": rows,
                     "ai_acc": sum(r["ai"] == r["ff"] for r in rows) / n if n else None,
                     "rule_acc": sum(r["rule"] == r["ff"] for r in rows) / n if n else None,
                     "agree_ai_rule": sum(r["ai"] == r["rule"] for r in rows) / n if n else None,
                     "confusion_ai": {g: {p: sum(r["ff"] == g and r["ai"] == p for r in rows) for p in (*GRADES, None)}
                                      for g in GRADES}}
    res["examples"] = len(examples)
    return res


def report(res: dict) -> str:
    pct = lambda x: "—" if x is None else f"{x * 100:.0f}%"
    d = now_ist().date().isoformat()
    L = [f"# AI grader vs FF's business-quality grade ({d})", "",
         f"gpt-4.1 with FF's own description of its grade and {res['examples']} of FF's graded examples from the fitting "
         "75 % (10 per grade, each with FF's reason). Same numbers and held-out stocks as the rule "
         "(quality_validate). Prompt version " + PROMPT_VERSION + ".", "",
         "| Set | Stocks | AI grader | Our gates rule | AI and rule agree |", "|---|---|---|---|---|"]
    for name, label in (("held_out", "Held-out 25 %"), ("check", "Fitting stocks not shown as examples")):
        r = res[name]
        L.append(f"| {label} | {r['n']} | {pct(r['ai_acc'])} | {pct(r['rule_acc'])} | {pct(r['agree_ai_rule'])} |")
    L += ["", "Held-out confusion, AI (rows FF, columns AI):", "", "| FF \\ AI | good | moderate | poor | no answer |",
          "|---|---|---|---|---|"]
    for g, row in res["held_out"]["confusion_ai"].items():
        L.append(f"| {g} | " + " | ".join(str(row[p]) for p in (*GRADES, None)) + " |")
    L += ["", "## Held-out stocks", "", "| Stock | FF | AI | Rule | AI's reason | FF's reason |", "|---|---|---|---|---|---|"]
    for r in res["held_out"]["rows"]:
        L.append(f"| {r['sym']} | {r['ff']} | {r['ai'] or '—'}{'' if r['ai'] == r['ff'] else ' ✗'} | {r['rule']} | "
                 f"{(r['ai_reason'] or '').replace('|', '/')} | {(r['ff_reason'] or '').replace('|', '/')} |")
    return "\n".join(L) + "\n"


def main() -> int:
    from .db import session
    with session() as conn:
        res = run(conn)
    ev = TRACKER_DIR / "evals"
    ev.mkdir(parents=True, exist_ok=True)
    path = ev / f"quality-ai-{now_ist().date().isoformat()}.md"
    path.write_text(report(res))
    (TRACKER_DIR / "quality" / "ai-experiment.json").write_text(json.dumps(
        {k: {kk: vv for kk, vv in val.items() if kk != "rows"} if isinstance(val, dict) else val for k, val in res.items()},
        indent=1, default=str))
    for name in ("held_out", "check"):
        r = res[name]
        print(f"{name}: n={r['n']} AI {r['ai_acc']:.3f} rule {r['rule_acc']:.3f} agree {r['agree_ai_rule']:.3f}")
    print("report:", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
