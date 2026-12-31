"""
Validation of tracker/quality.py against FF's Master Tracker grades (ff_mt_stocks).

Split: FF's graded stocks, per grade, ordered by a hash of the symbol; the first 75 % of each grade are the
fitting set ("train"), the rest the held-out set ("test"). Same split every run.

Part 1 — the numbers: for each figure FF quotes in its reason (ROCE 5y median, revenue 3y / 5y CAGR, PAT 5y CAGR,
cumulative CFO/PAT 5y, D/E), try each way of working it out (consolidated or standalone first; up to the latest year or
the one before; Screener's ROCE row or ROCE computed three ways). The way with the most matches on the fitting set is
kept, then scored on the held-out set.

Part 2 — the label: thresholds of quality.Rule fitted on the fitting set (coordinate search from several starts),
scored on the held-out set against FF's grade, next to the "always Moderate" baseline.

`python -m tracker quality --validate` writes data/tracker/evals/quality-validation-<date>.md and saves the fitted
rule and number definitions to data/tracker/quality/rule.json.
"""
from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, fields

from . import quality as q
from .config import TRACKER_DIR
from .util import now_ist

GRADES = ("good", "moderate", "poor")
TOL = {"roce_med5": 1.0, "rev_cagr5": 1.0, "rev_cagr3": 1.0, "pat_cagr5": 1.5, "cfo_pat5": 10.0, "de": 0.05}
FIGS = tuple(TOL)


def split(rows: list[tuple[str, str]], train_share: float = 0.75) -> tuple[set, set]:
    by = defaultdict(list)
    for sym, g in rows:
        by[g].append(sym)
    train, test = set(), set()
    for g, syms in by.items():
        syms.sort(key=lambda s: hashlib.sha1(s.encode()).hexdigest())
        k = round(len(syms) * train_share)
        train |= set(syms[:k])
        test |= set(syms[k:])
    return train, test


def _load_both(sym: str) -> dict:
    out = {}
    for kind, basis in (("c", "consolidated"), ("s", "standalone")):
        p = q._cache_path(sym, kind)
        d = q.parse(p.read_text()) if p.exists() and p.stat().st_size else None
        if d and len([v for v in d["sales"].values() if v is not None]) >= 2:
            out[basis] = d
    return out


VARIANTS = [(basis, lag, rm) for basis in ("consolidated", "standalone") for lag in (0, 1) for rm in q.ROCE_METHODS]


def _years(d: dict | None) -> int:
    return len([v for v in d["sales"].values() if v is not None]) if d else 0


def _metrics(both: dict, basis: str, lag: int, rm: str) -> dict | None:
    if basis == "consolidated":                # as quality.load: consolidated unless standalone runs longer
        c, s = both.get("consolidated"), both.get("standalone")
        d = s if _years(s) > _years(c) else (c or s)
    else:
        d = both.get("standalone") or both.get("consolidated")
    if not d:
        return None
    ly = q.latest_year(d)
    m = q.metrics(d, ly - lag if ly else None, rm)
    if lag == 0:
        m["de"] = m["de"] if m["de"] is not None else m["de_latest"]
    return m


def _hit(fig: str, ours, theirs) -> bool:
    if ours is None or theirs is None:
        return False
    if fig == "de":
        return abs(ours - theirs) <= TOL[fig] or (theirs > 0.2 and abs(ours - theirs) / theirs <= 0.1)
    return abs(ours - theirs) <= TOL[fig]


def part1(data: dict, train: set, test: set) -> tuple[dict, dict]:
    """Best way of working out each figure (on train) and its score on both sets."""
    chosen, report = {}, {}
    for fig in FIGS:
        best = None
        for v in VARIANTS:
            if fig != "roce_med5" and v[2] != "screener":      # the ROCE method only matters for ROCE
                continue
            hits = n = 0
            for sym in train:
                ff = data[sym]["ff_nums"].get(fig)
                m = data[sym]["variants"].get(v)
                if ff is None or m is None:
                    continue
                n += 1
                hits += _hit(fig, m.get(fig), ff)
            if n and (best is None or hits / n > best[1]):
                best = (v, hits / n, n)
        if not best:
            continue
        chosen[fig] = best[0]
        rep = {"variant": best[0]}
        for name, ss in (("train", train), ("test", test)):
            hits = near = n = 0
            errs = []
            for sym in ss:
                ff = data[sym]["ff_nums"].get(fig)
                m = data[sym]["variants"].get(best[0])
                if ff is None or m is None:           # FF quotes nothing, or no Screener page: not counted
                    continue
                if m.get(fig) is None:                # we could not work it out: a miss
                    n += 1
                    continue
                n += 1
                hits += _hit(fig, m[fig], ff)
                near += abs(m[fig] - ff) <= 2.5 * TOL[fig]
                errs.append(abs(m[fig] - ff))
            rep[name] = {"n": n, "hits": hits, "share": hits / n if n else None, "near": near,
                         "near_share": near / n if n else None,
                         "median_abs_err": round(statistics.median(errs), 2) if errs else None}
        report[fig] = rep
    return chosen, report


def ours(data_sym: dict, chosen: dict) -> dict | None:
    """One metrics dict per stock, each figure worked out the chosen way."""
    base = data_sym["variants"].get(chosen.get("rev_cagr5", ("consolidated", 0, "screener")))
    if base is None:
        return None
    m = dict(base)
    for fig, v in chosen.items():
        mv = data_sym["variants"].get(v)
        if mv is not None:
            m[fig] = mv.get(fig)
    return m


# ---------- part 2 ----------

GRID = {
    "roce_good": [14, 15, 16, 17, 18, 19, 20, 22, 25],
    "growth_good": [8, 10, 12, 14, 15, 16, 17, 18, 20, 22, 25],
    "cfo_good": [0, 10, 20, 30, 40, 50, 60, 80],
    "roce_poor": [6, 7, 8, 9, 10, 10.5, 11, 11.5, 12, 13, 14],
    "growth_poor": [-50, -5, 0, 3, 5, 7, 10],
    "cfo_bad": [-1000, 0, 5, 10, 15, 20, 30],
    "loss_max": [1, 2, 3, 6],
    "de_bad": [0.75, 1.0, 1.5, 2.0, 3.0, 100],
}


def _acc(rule: q.Rule, items: list[tuple[dict, str]]) -> float:
    return sum(q.grade(m, rule)[0] == g for m, g in items) / len(items) if items else 0.0


def _objective(rule: q.Rule, items: list[tuple[dict, str]]) -> float:
    """Accuracy, plus a quarter of the per-grade recall average so Good and Poor are not given up for Moderate."""
    if not items:
        return 0.0
    rec = []
    for g in GRADES:
        sub = [(m, gg) for m, gg in items if gg == g]
        if sub:
            rec.append(_acc(rule, sub))
    return _acc(rule, items) + 0.25 * sum(rec) / len(rec)


def fit(items: list[tuple[dict, str]], starts: int = 16, seed: int = 7) -> tuple[q.Rule, float]:
    """Coordinate search over GRID from the hand-set rule and random starts; returns the rule and its train accuracy."""
    rnd = random.Random(seed)
    best_rule, best_obj = q.Rule(), _objective(q.Rule(), items)
    for s in range(starts):
        rule = q.Rule() if s == 0 else q.Rule(**{k: rnd.choice(v) for k, v in GRID.items()})
        obj = _objective(rule, items)
        improved = True
        while improved:
            improved = False
            for k, vals in GRID.items():
                for v in vals:
                    cand = q.Rule(**{**{f.name: getattr(rule, f.name) for f in fields(q.Rule)}, k: v})
                    if cand.roce_poor > cand.roce_good or cand.cfo_bad > cand.cfo_good:
                        continue
                    o = _objective(cand, items)
                    if o > obj + 1e-9:
                        rule, obj, improved = cand, o, True
        if obj > best_obj:
            best_rule, best_obj = rule, obj
    return best_rule, _acc(best_rule, items)


def confusion(rule: q.Rule, items: list[tuple[dict, str]]) -> dict:
    c = Counter((g, q.grade(m, rule)[0] or "not graded") for m, g in items)
    return {g: {p: c[(g, p)] for p in (*GRADES, "not graded")} for g in GRADES}


# ---------- run ----------

def build(conn: sqlite3.Connection) -> tuple[dict, list[tuple[str, str]]]:
    rows = conn.execute("SELECT ff_symbol, quality_grade, quality_summary FROM ff_mt_stocks "     # FF's AI grades only:
                        "WHERE quality_grade IN ('good','moderate','poor') AND quality_source='ai'").fetchall()  # admin overrides left out
    data = {}
    for sym, g, summ in rows:
        both = _load_both(sym)
        data[sym] = {"grade": g, "summary": summ, "ff_nums": q.ff_numbers(summ), "bases": sorted(both),
                     "variants": {v: _metrics(both, *v) for v in VARIANTS} if both else {}}
    return data, [(r[0], r[1]) for r in rows]


def pick_roce_for_grade(data: dict, train: set, chosen: dict, folds: int = 5) -> tuple[str, dict]:
    """The ROCE way that grades best, by k-fold cross-validation inside the fitting set (the held-out set unseen)."""
    tr = sorted(train, key=lambda s: hashlib.md5(s.encode()).hexdigest())
    scores = {}
    for rm in q.ROCE_METHODS:
        ch = {**chosen, "roce_med5": ("consolidated", 0, rm)}
        items = [(m, data[s]["grade"]) for s in tr if (m := ours(data[s], ch)) is not None]
        parts = [items[i::folds] for i in range(folds)]
        accs = []
        for i in range(folds):
            rule, _ = fit([x for j, p in enumerate(parts) if j != i for x in p], starts=6)
            accs.append(_acc(rule, parts[i]))
        scores[rm] = round(sum(accs) / folds, 3)
    return max(scores, key=scores.get), scores


def run(conn: sqlite3.Connection) -> dict:
    data, rows = build(conn)
    train, test = split(rows)
    chosen, rep1 = part1(data, train, test)
    best_rm, cv = pick_roce_for_grade(data, train, chosen)
    chosen["roce_med5"] = ("consolidated", 0, best_rm)
    items = {name: [(m, data[s]["grade"]) for s in ss if (m := ours(data[s], chosen)) is not None]
             for name, ss in (("train", train), ("test", test))}
    rule, train_acc = fit(items["train"])
    res = {
        "stocks": len(rows), "train": len(train), "test": len(test),
        "with_numbers": {k: len(v) for k, v in items.items()},
        "no_screener_page": sorted(s for s in data if not data[s]["bases"]),
        "part1": rep1, "chosen": {k: list(v) for k, v in chosen.items()}, "roce_cv": cv,
        "rule": asdict(rule),
        "train_acc": train_acc, "test_acc": _acc(rule, items["test"]),
        "baseline_test_acc": sum(g == "moderate" for _, g in items["test"]) / len(items["test"]) if items["test"] else None,
        "default_rule_test_acc": _acc(q.Rule(), items["test"]),
        "confusion_test": confusion(rule, items["test"]),
        "confusion_train": confusion(rule, items["train"]),
        "test_rows": [(s, data[s]["grade"], *q.grade(ours(data[s], chosen), rule), data[s]["summary"])
                      for s in sorted(test) if ours(data[s], chosen) is not None],
    }
    return res


def save(res: dict) -> str:
    qdir = TRACKER_DIR / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / "rule.json").write_text(json.dumps({**res["rule"], "chosen": res["chosen"],
                                                "fitted_at": now_ist().isoformat(timespec="seconds"),
                                                "test_acc": res["test_acc"]}, indent=1))
    d = now_ist().date().isoformat()
    ev = TRACKER_DIR / "evals"
    ev.mkdir(parents=True, exist_ok=True)
    path = ev / f"quality-validation-{d}.md"
    path.write_text(report_md(res, d))
    return str(path)


def report_md(r: dict, d: str) -> str:
    pct = lambda x: "—" if x is None else f"{x * 100:.0f}%"
    L = [f"# Business quality: our numbers and grade vs FF's Master Tracker ({d})", "",
         f"{r['stocks']} stocks FF's AI grades Good / Moderate / Poor (the 4 grades an FF admin set by hand are left out). Split per grade by a hash of the symbol: "
         f"**{r['train']} to fit (75 %)**, **{r['test']} held out (25 %)**. Numbers from each company's Screener page "
         f"(cached in data/tracker/quality/screener/); {len(r['no_screener_page'])} have no usable page: "
         f"{', '.join(r['no_screener_page']) or 'none'}.", "",
         "## Part 1 — are our numbers the ones FF quotes?", "",
         "A figure counts as matching within: ROCE ±1 pt, revenue CAGR ±1 pt, PAT CAGR ±1.5 pt, CFO/PAT ±10 pt, "
         "D/E ±0.05 (or ±10 %). The way of working each figure out was picked on the fitting set only.", "",
         "| Figure | Picked way (basis, years back, ROCE method) | Fit: match | Held out: match | Held out: within 2.5× | Held out: median gap |",
         "|---|---|---|---|---|---|"]
    for fig, rep in r["part1"].items():
        tr, te = rep["train"], rep["test"]
        L.append(f"| {fig} | {', '.join(map(str, rep['variant']))} | {tr['hits']}/{tr['n']} ({pct(tr['share'])}) | "
                 f"{te['hits']}/{te['n']} ({pct(te['share'])}) | {te['near']}/{te['n']} ({pct(te['near_share'])}) | "
                 f"{te['median_abs_err']} |")
    L += ["", "For grading, the ROCE way is picked by 5-fold cross-validation inside the fitting set (label agreement): "
          + ", ".join(f"{k} {v * 100:.1f}%" for k, v in r["roce_cv"].items()) + f" → **{r['chosen']['roce_med5'][2]}**.",
          "", "## Part 2 — does our rule give FF's label?", "",
          f"- Rule fitted on the 75 %: **{pct(r['train_acc'])}** agree with FF.",
          f"- Held-out 25 %: **{pct(r['test_acc'])}** agree "
          f"(always saying Moderate: {pct(r['baseline_test_acc'])}; the hand-set starting rule: {pct(r['default_rule_test_acc'])}).",
          f"- Fitting set confusion and per-grade recall are below; the rule is: **Poor** on any red flag "
          f"(cumulative 5y CFO negative or CFO/PAT ≤ {r['rule']['cfo_bad']}%, {r['rule']['loss_max']}+ loss years in 5, "
          f"ROCE < {r['rule']['roce_poor']}%, revenue CAGR < {r['rule']['growth_poor']}%, D/E > {r['rule']['de_bad']}); "
          f"**Good** when ROCE ≥ {r['rule']['roce_good']}%, revenue CAGR ≥ {r['rule']['growth_good']}%, "
          f"CFO/PAT ≥ {r['rule']['cfo_good']}% and no loss year; **Moderate** otherwise.",
          "", "Fitted thresholds: " + ", ".join(f"{k} {v}" for k, v in r["rule"].items()), "",
          "Fitting-set confusion (rows FF, columns ours):", "",
          "| FF \\ ours | good | moderate | poor | not graded |", "|---|---|---|---|---|",
          *[f"| {g} | " + " | ".join(str(row[p]) for p in (*GRADES, "not graded")) + " |" for g, row in r["confusion_train"].items()],
          "",
          "Held-out confusion (rows FF, columns ours):", "",
          "| FF \\ ours | good | moderate | poor | not graded |", "|---|---|---|---|---|"]
    for g, row in r["confusion_test"].items():
        L.append(f"| {g} | " + " | ".join(str(row[p]) for p in (*GRADES, "not graded")) + " |")
    L += ["", "## Held-out stocks", "", "| Stock | FF | Ours | Our reason | FF's reason |", "|---|---|---|---|---|"]
    for sym, ffg, og, why, summ in r["test_rows"]:
        mark = "" if og == ffg else " ✗"
        L.append(f"| {sym} | {ffg} | {og or '—'}{mark} | {why} | {(summ or '').replace('|', '/')} |")
    return "\n".join(L) + "\n"
