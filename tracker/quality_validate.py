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

`python -m tracker quality --validate` writes data/tracker/evals/quality-validation-<date>.md and the refitted rule as
a proposal (data/tracker/quality/rule-proposed.json); `--adopt` makes the proposal the rule in use (rule.json) and
queues every stored grade for re-grading. Only the very first fit is adopted without asking.

Weekly re-check (`weekly()`, run by the tick after each weekly FF pull): the same validation on that week's FF grades,
plus the rule in use scored on the same held-out set, the change since the last run (kv quality_validation_history)
and the stocks whose FF grade changed (ff_mt_quality_log). It writes the report and the proposal, never the rule.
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
from .db import add_event, kv_get, kv_set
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
    items = {name: [(m, data[s]["grade"]) for s in sorted(ss) if (m := ours(data[s], chosen)) is not None]
             for name, ss in (("train", train), ("test", test))}       # sorted: same folds every run
    rule, train_acc = fit(items["train"])
    live = live_rule_score(data, train, test)
    ceiling = ff_numbers_ceiling(data, train, test, chosen)
    from . import quality_models
    models = quality_models.compare(items["train"], items["test"], rule,
                                    gates_fit=lambda it: fit(it, starts=6)[0])
    res = {
        "stocks": len(rows), "train": len(train), "test": len(test),
        "with_numbers": {k: len(v) for k, v in items.items()},
        "no_screener_page": sorted(s for s in data if not data[s]["bases"]),
        "part1": rep1, "chosen": {k: list(v) for k, v in chosen.items()}, "roce_cv": cv,
        "rule": asdict(rule),
        "train_acc": train_acc, "test_acc": _acc(rule, items["test"]),
        "baseline_test_acc": sum(g == "moderate" for _, g in items["test"]) / len(items["test"]) if items["test"] else None,
        "default_rule_test_acc": _acc(q.Rule(), items["test"]),
        "live": live,
        "models": models,
        "ceiling_test_acc": ceiling,
        "confusion_test": confusion(rule, items["test"]),
        "confusion_train": confusion(rule, items["train"]),
        "test_rows": [(s, data[s]["grade"], *q.grade(ours(data[s], chosen), rule), data[s]["summary"])
                      for s in sorted(test) if ours(data[s], chosen) is not None],
    }
    return res


QDIR = TRACKER_DIR / "quality"
RULE = QDIR / "rule.json"
PROPOSED = QDIR / "rule-proposed.json"
HISTORY = "quality_validation_history"      # kv: one summary per run, for the week-over-week change
EVERY_DAYS = 7


def ff_numbers_ceiling(data: dict, train: set, test: set, chosen: dict) -> float | None:
    """The gates rule refitted with FF's own figures wherever FF quotes them: how close the grade could get if our
    numbers matched FF's exactly. Near our own score → the numbers aren't what limits the grade, the method is."""
    def items(ss):
        out = []
        for s in sorted(ss):
            m = ours(data[s], chosen)
            if m is None:
                continue
            m = {**m, **{f: v for f, v in data[s]["ff_nums"].items() if f in FIGS and v is not None}}
            out.append((m, data[s]["grade"]))
        return out
    tst = items(test)
    if not tst:
        return None
    rule, _ = fit(items(train), starts=8)
    return _acc(rule, tst)


def live_rule_score(data: dict, train: set, test: set) -> dict | None:
    """The rule in use (rule.json) scored on this run's sets, with its own way of working out the numbers."""
    if not RULE.exists():
        return None
    rule = q.load_rule()
    chosen = {k: tuple(v) for k, v in (rule.chosen or {}).items()}
    out = {"fitted_at": json.loads(RULE.read_text()).get("fitted_at")}
    for name, ss in (("train", train), ("test", test)):
        items = [(m, data[s]["grade"]) for s in ss if (m := ours(data[s], chosen)) is not None]
        out[f"{name}_acc"] = _acc(rule, items) if items else None
    return out


def _rule_json(res: dict) -> dict:
    return {**res["rule"], "chosen": res["chosen"], "fitted_at": now_ist().isoformat(timespec="seconds"),
            "test_acc": res["test_acc"], "train_acc": res["train_acc"], "stocks": res["stocks"]}


def save(res: dict, week: dict | None = None) -> str:
    """Report + proposal. The proposal becomes the rule only by adopt(), except the first fit."""
    QDIR.mkdir(parents=True, exist_ok=True)
    PROPOSED.write_text(json.dumps(_rule_json(res), indent=1))
    if not RULE.exists():
        RULE.write_text(PROPOSED.read_text())
    d = now_ist().date().isoformat()
    ev = TRACKER_DIR / "evals"
    ev.mkdir(parents=True, exist_ok=True)
    path = ev / f"quality-validation-{d}.md"
    path.write_text((week_md(week) if week else "") + report_md(res, d))
    return str(path)


def adopt(conn: sqlite3.Connection) -> dict:
    """Make the proposal the rule in use, and queue every stored grade for re-grading (one a tick)."""
    if not PROPOSED.exists():
        raise SystemExit("no proposal: run python -m tracker quality --validate first")
    prop = json.loads(PROPOSED.read_text())
    if RULE.exists():
        (QDIR / f"rule-{now_ist().strftime('%Y%m%d-%H%M')}.json").write_text(RULE.read_text())   # keep the old one
    RULE.write_text(json.dumps({**prop, "adopted_at": now_ist().isoformat(timespec="seconds")}, indent=1))
    q.ensure(conn)
    n = conn.execute("UPDATE quality_grades SET graded_at='2000-01-01T00:00:00'").rowcount
    conn.commit()
    return {"adopted": prop.get("fitted_at"), "test_acc": prop.get("test_acc"), "regrade_queued": n}


def grade_changes(conn: sqlite3.Connection, since: str | None) -> list[dict]:
    """FF grades that changed since `since` (ISO time), from the log of every grade FF has shown."""
    rows = conn.execute("SELECT ff_symbol, assessed_at, grade, source FROM ff_mt_quality_log "
                        "ORDER BY ff_symbol, assessed_at").fetchall()
    out, prev = [], {}
    for sym, at, g, src in rows:
        p = prev.get(sym)
        if p and p[0] != g and (since is None or (at or "") > since):
            out.append({"ff_symbol": sym, "from": p[0], "to": g, "source": src, "assessed_at": at})
        prev[sym] = (g, at)
    return out


def due(conn: sqlite3.Connection) -> bool:
    hist = kv_get(conn, HISTORY) or []
    if not hist:
        return True
    from datetime import date
    return (now_ist().date() - date.fromisoformat(hist[-1]["date"])).days >= EVERY_DAYS


def weekly(conn: sqlite3.Connection) -> dict:
    """The weekly re-check: validate, compare with the last run and the rule in use, report, propose."""
    today = now_ist().date().isoformat()
    hist = [h for h in (kv_get(conn, HISTORY) or []) if h.get("date") != today]    # a re-run replaces today's entry
    prev = hist[-1] if hist else None
    res = run(conn)
    live = res.get("live") or {}
    entry = {"date": now_ist().date().isoformat(), "at": now_ist().isoformat(timespec="seconds"),
             "stocks": res["stocks"], "train": res["train"], "test": res["test"],
             "proposed_test_acc": res["test_acc"], "proposed_train_acc": res["train_acc"],
             "live_test_acc": live.get("test_acc"), "live_train_acc": live.get("train_acc"),
             "baseline_test_acc": res["baseline_test_acc"],
             "ceiling_test_acc": res.get("ceiling_test_acc"),
             "numbers_test": {f: r["test"]["share"] for f, r in res["part1"].items()},
             "models": {k: {"cv": v["cv"], "test": v["test"]} for k, v in res["models"]["models"].items()},
             "best_challenger": res["models"]["best_challenger"]}
    changes = grade_changes(conn, prev and prev.get("at"))
    week = {"entry": entry, "prev": prev, "changes": changes}
    path = save(res, week)
    kv_set(conn, HISTORY, (hist + [entry])[-104:])
    pct = lambda x: "—" if x is None else f"{x * 100:.0f}%"
    gain = (entry["proposed_test_acc"] or 0) - (entry["live_test_acc"] or 0)
    bc = entry["best_challenger"]
    bcm, gm = entry["models"].get(bc) or {}, entry["models"].get("gates") or {}
    model_note = ""
    if bcm.get("cv") is not None and gm.get("cv") is not None and bcm["cv"] - gm["cv"] >= 0.03 \
            and (bcm.get("test") or 0) - (entry["live_test_acc"] or 0) >= 0.02:
        model_note = (f" A different kind of model ({bc}) does better both in cross-validation "
                      f"({pct(bcm['cv'])} vs {pct(gm['cv'])}) and held out ({pct(bcm['test'])}): worth a session to "
                      f"look at switching the grade to it.")
    pct = lambda x: "—" if x is None else f"{x * 100:.0f}%"
    add_event(conn, sid=None, ts=entry["at"], kind="system", type="quality_recheck", severity="low",
              title=f"Business quality vs FF: rule in use {pct(entry['live_test_acc'])} held out",
              detail=(f"Weekly re-check on {res['stocks']} FF grades: rule in use {pct(entry['live_test_acc'])}, "
                      f"refitted {pct(entry['proposed_test_acc'])}, always-Moderate {pct(entry['baseline_test_acc'])}; "
                      f"{len(changes)} FF grade change(s) since the last check. Report {path}."
                      + (" The refitted rule does better: review it, then `python -m tracker quality --adopt`."
                         if gain >= 0.02 else "") + model_note),
              dedupe=f"quality_recheck:{entry['date']}", source="quality_validate")
    conn.commit()
    return {**entry, "changes": len(changes), "report": path}


def week_md(w: dict) -> str:
    e, p, ch = w["entry"], w["prev"], w["changes"]
    pct = lambda x: "—" if x is None else f"{x * 100:.0f}%"
    def delta(k, sub=None):
        a = e[k] if sub is None else e[k].get(sub)
        b = None if not p else (p.get(k) if sub is None else (p.get(k) or {}).get(sub))
        if a is None or b is None:
            return "—"
        return f"{(a - b) * 100:+.0f} pt"
    def delta_model(k):
        a = (e.get("models") or {}).get(k, {}).get("test")
        b = ((p or {}).get("models") or {}).get(k, {}).get("test")
        return "—" if a is None or b is None else f"{(a - b) * 100:+.0f} pt"
    L = [f"# Weekly re-check, {e['date']}", "",
         f"Previous check: {p['date'] if p else 'none (first run)'}. FF grades this week: {e['stocks']} "
         f"({e['train']} fit / {e['test']} held out).", "",
         "| Held-out agreement with FF | This week | Change since last check |", "|---|---|---|",
         f"| Rule in use (rule.json) | {pct(e['live_test_acc'])} | {delta('live_test_acc')} |",
         f"| Rule refitted this week (proposal) | {pct(e['proposed_test_acc'])} | {delta('proposed_test_acc')} |",
         f"| Always Moderate | {pct(e['baseline_test_acc'])} | {delta('baseline_test_acc')} |",
         f"| Rule refitted with FF's own figures (ceiling for our numbers) | {pct(e.get('ceiling_test_acc'))} | "
         f"{delta('ceiling_test_acc') if e.get('ceiling_test_acc') is not None and p and p.get('ceiling_test_acc') is not None else '—'} |", "",
         "If the ceiling is close to the rule in use, better-matching numbers won't help much: the method is the limit.", "",
         "| Our numbers matching FF's (held out) | This week | Change |", "|---|---|---|",
         *[f"| {f} | {pct(v)} | {delta('numbers_test', f)} |" for f, v in e["numbers_test"].items()], "",
         "| Kind of model | Cross-validated on the 75 % | Held out | Change (held out) |", "|---|---|---|---|",
         *[f"| {k}{' (in use)' if k == 'gates' else ''}{' ← best challenger' if k == e.get('best_challenger') else ''} | "
           f"{pct(v['cv'])} | {pct(v['test'])} | {delta_model(k)} |" for k, v in (e.get("models") or {}).items()], "",
         "The challenger is picked by its cross-validated score, never by the held-out one. With 49 held-out stocks "
         "one stock is 2 points, so gaps under ~5 points are noise.", "",
         "The proposal is in data/tracker/quality/rule-proposed.json. It is not used until you run "
         "`python -m tracker quality --adopt` (the old rule is kept as rule-<time>.json).", "",
         f"## FF grade changes since the last check ({len(ch)})", ""]
    if ch:
        L += ["| Stock | From | To | Source | Assessed |", "|---|---|---|---|---|",
              *[f"| {c['ff_symbol']} | {c['from']} | {c['to']} | {c['source']} | {c['assessed_at']} |" for c in ch]]
    else:
        L.append("None.")
    return "\n".join(L) + "\n\n---\n\n"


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
    mo = r.get("models") or {}
    if mo:
        L += ["", "## Other kinds of model on the same numbers (quality_models.py)", "",
              "Settings picked by 5-fold cross-validation inside the 75 %; the held-out 25 % only reports.", "",
              "| Model | Settings | Cross-validated | Held out |", "|---|---|---|---|",
              *[f"| {k} | {v.get('params') or ''} | {pct(v['cv'])} | {pct(v['test'])} |" for k, v in mo["models"].items()],
              "", f"Always the commonest grade: {pct(mo.get('majority_test'))} held out.", "",
              "The decision tree, as rules (counts good/moderate/poor in the fitting set):", "",
              *[f"- {x}" for x in (mo["models"].get("tree") or {}).get("rules", [])]]
    L += ["", "## Held-out stocks", "", "| Stock | FF | Ours | Our reason | FF's reason |", "|---|---|---|---|---|"]
    for sym, ffg, og, why, summ in r["test_rows"]:
        mark = "" if og == ffg else " ✗"
        L.append(f"| {sym} | {ffg} | {og or '—'}{mark} | {why} | {(summ or '').replace('|', '/')} |")
    return "\n".join(L) + "\n"
