"""
Prompt / configuration back-test for the local filing reads.

Re-reads the filings the comparison week graded, under one or more configuration "arms" (prompt rules,
sampling, thinking mode, quantization, verify-and-repair), grades all variants blind with the same judge
prompt as the comparison week, and writes a table against gpt-4.1 on the same filings. Nothing it stores
touches eval_reads / eval_judgements — the comparison week's data stays exactly as it is.

  python -m tracker backtest reads  [--arms s1,s1r,think,q8] [--models …] [--limit N] [--subset errors]
  python -m tracker backtest grade  [--arms …]
  python -m tracker backtest report [--arms …]

State (resumable — every finished filing is on disk before the next one starts):
  data/tracker/evals/backtest/reads.json             one record per filing with each variant's lines
  data/tracker/evals/backtest/grades.json            the prompt back-test's blind judgements (v7 / v7r)
  data/tracker/evals/backtest/grades-config.json     the configuration arms' blind judgements
  data/tracker/evals/backtest/backtest-report.md
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from datetime import date

from .config import TRACKER_DIR, load_settings
from .db import session
from .util import now_ist

DIR = TRACKER_DIR / "evals" / "backtest"
READS = DIR / "reads.json"
GRADES = DIR / "grades.json"
GRADES_CFG = DIR / "grades-config.json"
REPORT = DIR / "backtest-report.md"
GPT = "gpt-4.1"

CARD_SAMPLING = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 1.5}

# the configuration arms. `model` defaults to llm.local_model; `repair` adds the verify-and-repair pass.
ARMS: dict[str, dict] = {
    "s1": {"label": "card sampling (temp 0.7, top_p 0.8, top_k 20, presence 1.5)",
           "sampling": CARD_SAMPLING, "repair": False},
    "s1r": {"label": "card sampling + repair", "sampling": CARD_SAMPLING, "repair": True},
    "think": {"label": "thinking mode, medium effort (card sampling: temp 0.6, top_p 0.95)",
              "think": "medium", "max_tokens": 10000, "timeout": 1800,
              "sampling": {"temperature": 0.6, "top_p": 0.95, "top_k": 20}, "repair": False},
    "q8": {"label": "q8_0 quant, num_ctx 16384", "model": "qwen3.8:27b-q8_0", "num_ctx": 16384, "repair": False},
}

REPAIR_PROMPT = """You wrote the summary lines below from this filing. Verify every figure and claim in each line
against the pages, then output the corrected lines.

Fix, using the pages:
- a wrong figure, unit (₹ Cr vs ₹ Mn / Lakhs), period label (Q2 / H1 / 9M / FY) or basis (consolidated / standalone)
- a % change or margin the pages do not support: recompute it from two figures printed for like periods
  (quarter vs quarter, H1 vs H1, FY vs FY), or delete that clause and keep the figures
- a claim the pages do not contain: delete the clause
- an earlier-quarter figure (from CONTEXT) presented as this filing's: label it with its own period or delete it
Keep every line's topic and order; do not add new facts; keep each line at most 25 words.

Reply with ONE JSON object only: {{"lines": ["…", "…"]}}

PAGES
{pages}

LINES
{lines}"""


def _load(path, default):
    if path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError:
            pass
    return default


def _save(path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(path)


def _docs(conn):
    """The filings the comparison week graded, oldest first."""
    return conn.execute("SELECT d.* FROM documents d JOIN eval_judgements j ON j.doc_id=d.id "
                        "ORDER BY d.filed_at").fetchall()


def _subset_docs(conn, controls: int = 10) -> list:
    """The filings where the base config (qwen v7r) made mistakes, plus a few clean controls."""
    grades = _load(GRADES, {})
    bad = {did for did, j in grades.items()
           if (j["grades"].get("qwen3.8:27b|v7r") or {}).get("wrong_figures")}
    docs = _docs(conn)
    err = [d for d in docs if str(d["id"]) in bad]
    clean = [d for d in docs if str(d["id"]) not in bad]
    rng = random.Random(7)
    rng.shuffle(clean)
    return sorted(err + clean[:controls], key=lambda d: d["filed_at"])


def _body(conn, doc, settings) -> tuple[str, list[int], list[str]]:
    from .company_notes import context_block
    from . import extract

    _, keep, pages = extract.build_prompt(conn, doc, settings)
    body = "\n\n".join(f"=== Page {p} ===\n{pages[p - 1].strip()}" for p in keep)[:90000]
    if any(extract._wants(doc)):
        ctx = context_block(conn, doc["sid"])
        if ctx:
            body += ("\n\nCONTEXT FROM EARLIER QUARTERS (given to every summary writer too; a figure taken from here "
                     "is correct only if the summary makes clear it is not this filing's)\n" + ctx)
    return body, keep, pages


def _checked(conn, doc, settings, lines, res, pages):
    """numcheck over summary lines, the same way shadow_read stores them."""
    from .company_notes import context_block
    from . import extract, numcheck

    stock = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
    chk = numcheck.check(lines, res, pages, period=str(doc["period"] or (res or {}).get("period") or ""),
                         conn=conn, sid=doc["sid"], usd_inr=settings["orders"]["usd_inr"],
                         context=context_block(conn, doc["sid"]) if doc["kind"] == "transcript" else "",
                         company=stock["name"] if stock else "")
    return list(chk.summary) + ([extract.DROPPED_NOTE] if chk.dropped else []), \
        {"fixes": chk.fixes, "dropped": chk.dropped}


# ── phase 1: reads ──────────────────────────────────────────────────────────

def reads(models: list[str], arms: list[str] | None = None, limit: int | None = None,
          subset: str | None = None, controls: int = 10) -> dict:
    from . import extract, localllm
    from .jobs import tick_lock
    from .llm_eval import LOCAL_LOCK

    settings = load_settings()
    arm_names = arms or ["s1", "s1r", "think", "q8"]
    store = _load(READS, {"docs": {}})
    out: dict = {"arms": {}}
    with session() as conn:
        docs = _subset_docs(conn, controls) if subset == "errors" else _docs(conn)
        if limit:
            docs = docs[:limit]
        for arm_name in arm_names:
            arm = ARMS[arm_name]
            arm_model = arm.get("model") or settings["llm"]["local_model"]
            if not localllm.available(settings, arm_model):
                out["arms"][arm_name] = f"{arm_model} not installed — skipped"
                continue
            done = failed = skipped0 = 0
            todo = [(d, 0) for d in docs]
            while todo:
                doc, tries = todo.pop(0)
                rec = store["docs"].setdefault(str(doc["id"]), {"sid": doc["sid"], "kind": doc["kind"],
                                                                "period": doc["period"], "variants": {}})
                cur = rec["variants"].get(f"{arm_model}|{arm_name}")
                if cur and (cur.get("lines") or (cur.get("error") and tries >= 3)):
                    skipped0 += 1
                    continue
                try:
                    with tick_lock("backtest", LOCAL_LOCK) as got:
                        if not got:                      # a tick's local task is running: retry this doc later
                            todo.append((doc, tries))
                            time.sleep(20)
                            continue
                        t0 = time.monotonic()
                        prompt0, keep, pages = extract.build_prompt(conn, doc, settings)
                        prompt = prompt0.replace("\nDOCUMENT\n", "\n" + extract.LOCAL_RULES + "\nDOCUMENT\n", 1)
                        tag = f"bt-{arm_model.replace(':', '-')}-{arm_name}"
                        name = f"{doc['sha256']}_{tag}_{hashlib.sha256(prompt.encode()).hexdigest()[:10]}"
                        data = localllm.chat_json(conn, settings, prompt, purpose="backtest", sid=doc["sid"],
                                                  doc_id=doc["id"], cache_name=name,
                                                  examples=extract.FEW_SHOT_EXAMPLES_V2, model=arm_model,
                                                  sampling=arm.get("sampling"), think=arm.get("think", False),
                                                  num_ctx=arm.get("num_ctx", 32768),
                                                  max_tokens=arm.get("max_tokens", 4000),
                                                  timeout=arm.get("timeout"))
                        if not extract._summary(data):
                            raise RuntimeError(f"empty reply (think={arm.get('think')}, "
                                               f"num_predict={arm.get('max_tokens', 4000)})")
                        res = data.get("results") if doc["kind"] in ("results", "press_release", "presentation") \
                            and isinstance(data.get("results"), dict) else None
                        lines, meta = _checked(conn, doc, settings, extract._summary(data), res, pages)
                        rec["variants"][f"{arm_model}|{arm_name}"] = {"lines": lines,
                                                                      "secs": round(time.monotonic() - t0, 1), **meta}
                        print(f"  {arm_name} {doc['sid']} {doc['kind']} "
                              f"{rec['variants'][f'{arm_model}|{arm_name}']['secs']}s", flush=True)
                        if arm.get("repair"):
                            t0 = time.monotonic()
                            body, _, _ = _body(conn, doc, settings)
                            rname = (f"{doc['sha256']}_{tag}-rep_"
                                     f"{hashlib.sha256((prompt + json.dumps(lines)).encode()).hexdigest()[:10]}")
                            rprompt = REPAIR_PROMPT.format(pages=body, lines="\n".join(f"- {x}" for x in lines))
                            rdata = localllm.chat_json(conn, settings, rprompt, purpose="backtest_repair",
                                                       sid=doc["sid"], doc_id=doc["id"], cache_name=rname,
                                                       model=arm_model, max_tokens=2000,
                                                       sampling=arm.get("sampling"), think=arm.get("think", False),
                                                       num_ctx=arm.get("num_ctx", 32768))
                            rlines = [str(x).strip()[:240] for x in (rdata.get("lines") or []) if str(x).strip()]
                            if rlines:
                                lines_r, meta_r = _checked(conn, doc, settings, rlines, res, pages)
                            else:                # the repair came back empty: keep the read's lines
                                lines_r, meta_r = lines, {"fixes": ["repair returned nothing"], "dropped": []}
                            rec["variants"][f"{arm_model}|{arm_name}r"] = {"lines": lines_r,
                                                                           "secs": round(time.monotonic() - t0, 1),
                                                                           **meta_r}
                            print(f"  {arm_name}r {doc['sid']} {doc['kind']} "
                                  f"{rec['variants'][f'{arm_model}|{arm_name}r']['secs']}s", flush=True)
                    done += 1
                except Exception as exc:
                    msg = f"{exc.__class__.__name__}: {exc}"[:300]
                    if "locked" in msg and tries < 3:     # a live job holds the database: try this doc again later
                        todo.append((doc, tries + 1))
                        time.sleep(60)
                        continue
                    failed += 1
                    print(f"  {arm_name} {doc['sid']} failed: {msg}", flush=True)
                    rec["variants"][f"{arm_model}|{arm_name}"] = {"lines": [], "error": msg}
                _save(READS, store)
            localllm.unload(settings, arm_model)
            out["arms"][arm_name] = {"model": arm_model, "read": done, "failed": failed, "already": skipped0}
    return out


# ── phase 2: blind grading ──────────────────────────────────────────────────

def grade(models: list[str], arms: list[str] | None = None, config: bool = False) -> dict:
    from . import extract
    from .llm_eval import CHECKLIST, JUDGE_PROMPT, _cfg
    from llm.client import get_model_name

    settings = load_settings()
    arm_names = arms or ["s1", "s1r", "think", "q8"]
    arm_set = set(arm_names) | {a + "r" for a in arm_names if a in ARMS and ARMS[a].get("repair")}
    store = _load(READS, {"docs": {}})
    path = GRADES_CFG if config else GRADES
    grades = _load(path, {})
    done = failed = 0
    with session() as conn:
        for doc in _docs(conn):
            rec = store["docs"].get(str(doc["id"]))
            if not rec or str(doc["id"]) in grades:
                continue
            variants = {GPT: json.loads(doc["summary"] or "[]")}
            for key, v in rec["variants"].items():
                if not v.get("lines"):
                    continue
                _, _, arm = key.partition("|")
                if config:
                    if arm in arm_set or arm == "v7r":   # v7r = the base config's best, graded in the same session
                        variants[key] = v["lines"]
                elif arm in ("", "v7", "v7r"):
                    variants[key] = v["lines"]
            if len(variants) < 2:
                continue
            try:
                body, _, _ = _body(conn, doc, settings)
                stock = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
                keys = sorted(variants)
                random.Random(doc["id"]).shuffle(keys)
                labels = {f"S{i + 1}": k for i, k in enumerate(keys)}
                prompt = JUDGE_PROMPT.format(
                    company=stock["name"] if stock else doc["sid"], sid=doc["sid"], kind=doc["kind"],
                    filed=doc["filed_at"][:10], period=doc["period"] or "?",
                    checklist="\n".join(f"{i}. {c}" for i, c in enumerate(CHECKLIST, 1)), pages=body,
                    summaries="\n\n".join(f"{s}:\n" + ("\n".join(f"- {x}" for x in variants[k]) or "(empty)")
                                          for s, k in labels.items()))
                js = {**settings, "llm": {**settings["llm"], "client": _cfg(settings)["judge_client"]}}
                data = extract.llm_json(conn, js, prompt, purpose="eval", sid=doc["sid"], max_tokens=8000,
                                        cache_name=f"bt_{doc['sha256']}_"
                                                   f"{hashlib.sha256(prompt.encode()).hexdigest()[:10]}",
                                        system="You are a strict, fair grader of financial summaries. Output strict JSON only.")
                grades[str(doc["id"])] = {"judge": get_model_name(_cfg(settings)["judge_client"]),
                                          "applicable": data.get("applicable") or [],
                                          "grades": {labels[s]: g for s, g in (data.get("grades") or {}).items()
                                                     if s in labels},
                                          "ranking": [labels[s] for s in data.get("ranking") or [] if s in labels],
                                          "note": data.get("note") or "", "summaries": variants}
                _save(path, grades)
                done += 1
                print(f"  graded {doc['sid']} {doc['kind']}", flush=True)
            except extract.BudgetExceeded as exc:
                print(f"  grading stopped: {exc} — resume tomorrow with `python -m tracker backtest grade`")
                break
            except Exception as exc:
                failed += 1
                print(f"  grading {doc['sid']} failed: {exc.__class__.__name__}: {exc}", flush=True)
    return {"graded": done, "failed": failed, "total": len(grades)}


# ── phase 3: report ─────────────────────────────────────────────────────────

def _aggregate(grades: dict, store: dict) -> dict:
    agg: dict[str, dict] = {}
    for doc_id, j in grades.items():
        applicable = len(j["applicable"])
        best = j["ranking"][0] if j["ranking"] else None
        for v, g in j["grades"].items():
            a = agg.setdefault(v, {"docs": 0, "figures": 0, "wrong": 0, "covered": 0, "applicable": 0,
                                   "use": 0.0, "read": 0.0, "clar": 0.0, "misleading": 0, "best": 0, "secs": []})
            a["docs"] += 1
            a["figures"] += int(g.get("figures") or 0)
            a["wrong"] += int(g.get("wrong_figures") or 0)
            a["covered"] += len(set(g.get("checklist_covered") or []) & set(j["applicable"]))
            a["applicable"] += applicable
            a["use"] += float(g.get("usefulness") or 0)
            a["read"] += float(g.get("readability") or 0)
            a["clar"] += float(g.get("clarity") or 0)
            a["misleading"] += int(g.get("misleading") or 0)
            a["best"] += v == best
            s = ((store.get("docs", {}).get(doc_id) or {}).get("variants", {}).get(v) or {}).get("secs")
            if s is not None:
                a["secs"].append(s)
    return agg


def _row(name: str, a: dict) -> str:
    n = a["docs"] or 1
    secs = f"{sum(a['secs']) / len(a['secs']):.0f}" if a["secs"] else "–"
    return (f"| {name} | {a['wrong']} / {a['figures']} | {a['covered']} / {a['applicable']} | "
            f"{a['use'] / n:.1f} | {a['read'] / n:.1f} | {a['clar'] / n:.1f} | {a['misleading']} | "
            f"{a['best']} | {secs} |")


def _verdict(agg: dict, variant: str) -> str:
    if GPT not in agg or variant not in agg:
        return "not graded"
    def m(v):
        a = agg[v]
        n = a["docs"] or 1
        return {"wrong": a["wrong"] / (a["figures"] or 1), "mis": a["misleading"] / n,
                "cov": a["covered"] / (a["applicable"] or 1), "use": a["use"] / n}
    x, g = m(variant), m(GPT)
    fails = [f for f, bad in (("wrong figures", x["wrong"] > g["wrong"] + 0.01),
                              ("misleading", x["mis"] > g["mis"] + 0.1),
                              ("coverage", x["cov"] < g["cov"] - 0.03),
                              ("usefulness", x["use"] < g["use"] - 0.1)) if bad]
    return "matches gpt-4.1 on every measure" if not fails else f"falls short on {', '.join(fails)}"


def _variant_name(key: str) -> str:
    if key == GPT:
        return "A: gpt-4.1 (unchanged)"
    model, _, arm = key.partition("|")
    labels = {"v7": "new prompt, base config (temp 0)", "v7r": "new prompt + repair, base config (temp 0)"}
    label = labels.get(arm) or ARMS.get(arm, {}).get("label")
    extra = " + repair" if arm.endswith("r") and arm.rstrip("r") in ARMS and arm != "v7r" else ""
    base = f"local {model} [{arm}]"
    return f"{base} — {label}{extra}" if label else base


def report(models: list[str], config: bool = False) -> str:
    grades = _load(GRADES_CFG if config else GRADES, {})
    store = _load(READS, {"docs": {}})
    if not grades:
        return "nothing graded yet"
    agg = _aggregate(grades, store)
    order = [GPT] + sorted((v for v in agg if v != GPT), key=lambda v: (v.split("|")[-1], v))
    lines = ["# Configuration back-test: sampling / thinking / quantization vs gpt-4.1" if config
             else "# Prompt back-test: new local-model prompt vs gpt-4.1", "",
             f"{len(grades)} filings, graded blind by {next(iter(grades.values()))['judge']}.", "",
             "| Variant | Wrong figures | Checklist covered | Usefulness | Readability | Clarity | Misleading | "
             "Ranked best | Secs/filing |", "|---|---|---|---|---|---|---|---|---|"]
    lines += [_row(_variant_name(v), agg[v]) for v in order if v in agg]
    lines += ["", "## Decision rule (same thresholds as the comparison week)", ""]
    lines += [f"- **{_variant_name(v)}**: {_verdict(agg, v)}" for v in order if v != GPT and v in agg]
    path = DIR / ("config-report.md" if config else "backtest-report.md")
    path.write_text("\n".join(lines) + "\n")
    return str(path)
