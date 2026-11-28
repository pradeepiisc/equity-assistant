"""Offline prompt experiments for the local models. Reads a COPY of tracker.db; writes only under data/tracker/lab/.
The tracker's pipeline, prompts and tables are not touched.

  python -m scripts.prompt_lab.lab split                       the tune / holdout split (by filing hash, fixed)
  python -m scripts.prompt_lab.lab run  --model M --split tune [--limit N] [--kinds results,presentation]
  python -m scripts.prompt_lab.lab judge --split tune --models M1,M2      blind grading with the tracker's judge
  python -m scripts.prompt_lab.lab report --split tune
  python -m scripts.prompt_lab.lab audit                       is the page text / table parse the cause?
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tracker import extract, llm_eval, localllm, numcheck           # noqa: E402
from tracker.config import DB_PATH, TRACKER_DIR, load_settings      # noqa: E402

from . import fill, pagefix, prompts, render, selfcheck                            # noqa: E402

LAB = TRACKER_DIR / "lab"
SNAP = LAB / "snapshot.db"
HOLDOUT_PCT = 40


def snapshot(refresh: bool = False) -> sqlite3.Connection:
    LAB.mkdir(parents=True, exist_ok=True)
    if refresh or not SNAP.exists():
        shutil.copy(DB_PATH, SNAP)
    conn = sqlite3.connect(SNAP)
    conn.row_factory = sqlite3.Row
    return conn


def is_holdout(sha: str) -> bool:
    return int(hashlib.sha256(("lab-split:" + sha).encode()).hexdigest(), 16) % 100 < HOLDOUT_PCT


def eval_docs(conn, split: str, kinds: list[str] | None = None) -> list[sqlite3.Row]:
    """Filings with a gpt-4.1 summary and both local reads (so the judge has the three existing variants)."""
    rows = conn.execute("SELECT * FROM documents WHERE id IN (SELECT doc_id FROM eval_judgements) ORDER BY id").fetchall()
    rows = [d for d in rows if (kinds is None or d["kind"] in kinds)]
    return [d for d in rows if split == "all" or (split == "holdout") == is_holdout(d["sha256"])]


def body_for(conn, doc, settings, fix: bool = False) -> tuple[str, list[str]]:
    _, keep, pages = extract.build_prompt(conn, doc, settings)
    if fix:
        pages = pagefix.fix_pages(pages)
    return "\n\n".join(f"=== Page {p} ===\n{pages[p - 1].strip()}" for p in keep), pages


def variant_name(model: str, tag: str) -> str:
    return f"lab:{model}:{tag}"


def run_doc(conn, doc, settings, model: str, tag: str, force: bool = False) -> dict:
    out_dir = LAB / "runs" / tag / model.replace(":", "-")
    out_dir.mkdir(parents=True, exist_ok=True)
    f = out_dir / f"{doc['id']}.json"
    body, pages = body_for(conn, doc, settings, fix=tag.endswith("fix"))
    stock = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
    builder = fill.build if tag.startswith("fill") else prompts.build
    system, user, examples = builder(stock["name"] if stock else doc["sid"], doc["sid"], doc["kind"],
                                           doc["filed_at"][:10], body, model)
    ph = hashlib.sha256((system + user + json.dumps(examples)).encode()).hexdigest()[:10]
    if f.exists() and not force:
        old = json.loads(f.read_text())
        if old.get("prompt_hash") == ph:
            return old
    t0 = time.monotonic()
    data = localllm.chat_json(None, settings, user, purpose="lab", sid=doc["sid"], doc_id=doc["id"], max_tokens=2500,
                              system=system, examples=examples, model=model)
    secs = round(time.monotonic() - t0, 1)
    rec = {"doc_id": doc["id"], "model": model, "prompt_hash": ph, "secs": secs, "raw": data}
    rec.update(post(conn, doc, settings, data, pages))
    f.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
    return rec


def _lines(v) -> list[str]:
    return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) else []


def post(conn, doc, settings, data: dict, pages: list[str]) -> dict:
    """The two lab variants from one read: the model's own summary (+ self-consistency + numcheck), and the
    code-rendered financial lines + the model's business lines (+ numcheck)."""
    period = str(data.get("period") or doc["period"] or "")
    stock = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
    kw = dict(period=period, conn=conn, sid=doc["sid"], usd_inr=settings["orders"]["usd_inr"],
              company=stock["name"] if stock else "")

    def finish(lines: list[str]) -> dict:
        lines = [y for y in (extract.drop_filler(x) for x in lines) if y]
        lines, notes = selfcheck.fix_lines(lines)
        chk = numcheck.check(lines, None, pages, **kw)
        out = list(chk.summary) + ([extract.DROPPED_NOTE] if chk.dropped else [])
        return {"lines": out, "selfcheck": notes, "numcheck": chk.fixes, "dropped": chk.dropped}

    if "rows" in data or "columns" in data:
        rows, vnotes = fill.verify_rows(data.get("rows"), pages)
        cf = data.get("cash_flow")
        if isinstance(cf, dict) and isinstance(cf.get("cfo"), dict):
            allnums = [n for p in pages for ln in p.split("\n") for n in render._line_numbers(ln)]
            c = render._num(cf["cfo"].get("cur"))
            if c is None or not any(abs(n - abs(c)) <= max(0.006, 0.0005 * abs(c)) for n in allnums):
                data = {**data, "cash_flow": None}
        fin = fill.financial_lines(data, rows, str(doc["period"] or ""))
        lines = fin + (fill.other_lines(data) if fin else _lines(data.get("no_statement_summary")) + fill.other_lines(data))
        res = finish(lines)
        res["figure_checks"] = vnotes
        return {"summary": res, "rendered": res, "rendered_ok": bool(fin)}
    summary = finish(_lines(data.get("summary")))
    vdata, vnotes = render.verify_figures(data, pages)
    fin = render.financial_lines(vdata)
    rendered = finish(fin + render.business_lines(data)) if fin else {**summary, "lines": list(summary["lines"])}
    rendered["figure_checks"] = vnotes
    return {"summary": summary, "rendered": rendered, "rendered_ok": bool(fin)}


# ── commands ────────────────────────────────────────────────────────────────

def cmd_repost(a, conn, settings):
    """Recompute the lab variants from stored model replies - no model call."""
    for tag in a.tags.split(","):
        for m in a.models.split(","):
            for d in eval_docs(conn, "all"):
                r = load_run(m, d["id"], tag)
                if not r:
                    continue
                _, pages = body_for(conn, d, settings, fix=tag.endswith("fix"))
                r.update(post(conn, d, settings, r["raw"], pages))
                (LAB / "runs" / tag / m.replace(":", "-") / f"{d['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print("reposted")


def cmd_split(a, conn, settings):
    for sp in ("tune", "holdout"):
        docs = eval_docs(conn, sp)
        kinds: dict[str, int] = {}
        for d in docs:
            kinds[d["kind"]] = kinds.get(d["kind"], 0) + 1
        print(sp, len(docs), kinds)


def cmd_run(a, conn, settings):
    from tracker.jobs import tick_lock
    kinds = a.kinds.split(",") if a.kinds else None
    docs = eval_docs(conn, a.split, kinds)
    if a.limit:
        docs = random.Random(7).sample(docs, min(a.limit, len(docs)))
    for model in a.model.split(","):
        done = 0
        for d in docs:
            with tick_lock("prompt_lab", llm_eval.LOCAL_LOCK) as got:
                if not got:
                    print("local model busy (tick / nightly eval); waiting"); time.sleep(30); continue
                try:
                    r = run_doc(conn, d, settings, model, a.tag, a.force)
                    done += 1
                    print(f"  {model} {d['sid']} {d['kind']} {r['secs']}s lines={len(r['summary']['lines'])} "
                          f"render={'y' if r['rendered_ok'] else 'n'} selfcheck={len(r['summary']['selfcheck'])}")
                except Exception as exc:
                    print(f"  {model} {d['sid']} failed: {exc.__class__.__name__}: {str(exc)[:160]}")
        localllm.unload(settings, model)
        print(model, "read", done, "of", len(docs))


def load_run(model: str, doc_id: int, tag: str) -> dict | None:
    f = LAB / "runs" / tag / model.replace(":", "-") / f"{doc_id}.json"
    return json.loads(f.read_text()) if f.exists() else None


def lab_variants(models: list[str], tags: list[str]):
    return [(m, t) for m in models for t in tags]


def judge_doc(conn, settings, doc, pairs, tag_name: str) -> dict | None:
    variants = llm_eval._variants(conn, doc)
    for m, t, kind in pairs:
        r = load_run(m, doc["id"], t)
        if r:
            variants[variant_name(m, t) + ":" + kind] = r["summary" if kind == "own" else "rendered"]["lines"]
    keys = sorted(variants)
    random.Random(doc["id"]).shuffle(keys)
    labels = {f"S{i + 1}": k for i, k in enumerate(keys)}
    _, keep, pages = extract.build_prompt(conn, doc, settings)
    body = "\n\n".join(f"=== Page {p} ===\n{pages[p - 1].strip()}" for p in keep)[:90000]
    stock = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
    prompt = llm_eval.JUDGE_PROMPT.format(
        company=stock["name"] if stock else doc["sid"], sid=doc["sid"], kind=doc["kind"], filed=doc["filed_at"][:10],
        period=doc["period"] or "?", checklist="\n".join(f"{i}. {c}" for i, c in enumerate(llm_eval.CHECKLIST, 1)),
        pages=body, summaries="\n\n".join(f"{s}:\n" + ("\n".join(f"- {x}" for x in variants[k]) or "(empty)")
                                          for s, k in labels.items()))
    js = {**settings, "llm": {**settings["llm"], "client": settings["llm_eval"]["judge_client"]}}
    name = f"lab_{doc['sha256']}_{hashlib.sha256(prompt.encode()).hexdigest()[:10]}"
    data = extract.llm_json(conn, js, prompt, purpose="eval", sid=doc["sid"], max_tokens=8000, cache_name=name,
                            system="You are a strict, fair grader of financial summaries. Output strict JSON only.")
    out = {"applicable": data.get("applicable") or [],
           "grades": {labels[s]: g for s, g in (data.get("grades") or {}).items() if s in labels},
           "ranking": [labels[s] for s in data.get("ranking") or [] if s in labels], "note": data.get("note") or "",
           "summaries": variants}
    d = LAB / "judged" / tag_name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{doc['id']}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    return out


def cmd_judge(a, conn, settings):
    models = a.models.split(",")
    tags = a.tags.split(",")
    pairs = [(m, t, k) for m in models for t in tags for k in (("render",) if t.startswith("fill") else ("own", "render"))]
    docs = [d for d in eval_docs(conn, a.split) if all(load_run(m, d["id"], t) for m in models for t in tags)]
    print(f"judging {len(docs)} filings ({a.split}) with {a.name}")
    for d in docs:
        try:
            judge_doc(conn, settings, d, pairs, a.name)
        except Exception as exc:
            print(f"  {d['sid']} judge failed: {exc.__class__.__name__}: {str(exc)[:160]}")
    conn.commit()
    cmd_report(a, conn, settings)


def cmd_report(a, conn, settings):
    d = LAB / "judged" / a.name
    rows = [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))]
    agg: dict[str, dict] = {}
    for j in rows:
        app = set(j["applicable"])
        best = j["ranking"][0] if j["ranking"] else None
        for v, g in j["grades"].items():
            s = agg.setdefault(v, dict(n=0, fig=0, wrong=0, cov=0, app=0, use=0.0, clar=0.0, mis=0, best=0))
            s["n"] += 1
            s["fig"] += int(g.get("figures") or 0)
            s["wrong"] += int(g.get("wrong_figures") or 0)
            s["cov"] += len(set(g.get("checklist_covered") or []) & app)
            s["app"] += len(app)
            s["use"] += float(g.get("usefulness") or 0)
            s["clar"] += float(g.get("clarity") or 0)
            s["mis"] += int(g.get("misleading") or 0)
            s["best"] += v == best
    print(f"\n{len(rows)} filings graded\n")
    print(f"{'variant':44} {'n':>3} {'wrong%':>7} {'mislead/doc':>11} {'cover%':>7} {'useful':>6} {'clarity':>7} {'best':>4}")
    for v, s in sorted(agg.items(), key=lambda kv: kv[1]["wrong"] / max(kv[1]["fig"], 1)):
        print(f"{v:44} {s['n']:>3} {100 * s['wrong'] / max(s['fig'], 1):>7.1f} {s['mis'] / s['n']:>11.2f} "
              f"{100 * s['cov'] / max(s['app'], 1):>7.1f} {s['use'] / s['n']:>6.2f} {s['clar'] / s['n']:>7.2f} {s['best']:>4}")


def cmd_audit(a, conn, settings):
    """Is the page text the cause? For each results / presentation filing: do the statement's key rows parse
    (revenue, PAT, EPS, a unit, a quarter column), and does revenue + other income add up to total income?"""
    docs = eval_docs(conn, "all", ["results", "presentation", "press_release"])
    bad = []
    for d in docs:
        pages = extract.page_texts(ROOT / d["path"], d["sha256"])
        rows = numcheck.parse(pages, d["period"])
        rev = numcheck.metric_row(rows, "revenue", None)
        pat = numcheck.metric_row(rows, "pat", None)
        eps = numcheck.metric_row(rows, "eps", None)
        problems = []
        if not rows:
            problems.append("no table rows parsed")
        else:
            if not rev: problems.append("no revenue row")
            if not pat: problems.append("no PAT row")
            if not eps: problems.append("no EPS row")
            if rev and rev.unit is None: problems.append("unit unknown")
            if rev and "PQ" not in rev.cols and "YQ" not in rev.cols: problems.append("no comparison columns")
        text = "".join(pages)
        if len(text.strip()) < 200:
            problems.append("almost no text")
        if problems:
            bad.append((d["id"], d["sid"], d["kind"], d["period"], problems))
    print(f"{len(bad)} of {len(docs)} filings have a parse gap")
    for b in bad:
        print(" ", b)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["split", "run", "judge", "report", "audit", "refresh", "repost"])
    p.add_argument("--model", default="")
    p.add_argument("--models", default="")
    p.add_argument("--split", default="tune", choices=["tune", "holdout", "all"])
    p.add_argument("--kinds", default="")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--tag", default="lean", help="run tag; a tag ending in 'fix' also repairs the page text (pagefix.py)")
    p.add_argument("--tags", default="lean", help="tags to judge together")
    p.add_argument("--name", default="tune-v1", help="judging round name (a folder under lab/judged)")
    p.add_argument("--force", action="store_true")
    a = p.parse_args()
    conn = snapshot(a.cmd == "refresh")
    settings = load_settings()
    {"split": cmd_split, "run": cmd_run, "judge": cmd_judge, "report": cmd_report, "audit": cmd_audit, "repost": cmd_repost,
     "refresh": lambda *x: print("snapshot refreshed")}[a.cmd](a, conn, settings)


if __name__ == "__main__":
    main()
