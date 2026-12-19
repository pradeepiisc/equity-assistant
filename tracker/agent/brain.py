"""
The main agent: an expert Indian small / micro-cap investor writing the owner's evening brief — observations in four
levels, never orders. Two designs run side by side every evening and are scored for 22, then 44 sessions (memory.py):

  A  pipeline   the day's changes pick the stocks (held first, by size and how much changed — at most 18 held, 7 watched,
                and those a new video named); each gets one gpt-4.1 write-up from its observation card; one more call writes
                the market part from the market tool, the videos and investors in the news. Predictable cost and coverage.
  B  tool agent  gpt-4.1 with the tools (tools.py) as functions: it gets the day's change list, your portfolio and your
                lessons, decides which companies to look into and which tools to call (at most `max_tool_calls`), then
                submits the brief. Can follow a thread (a video names a stock → its fundamentals → its valuation); costs vary.

Both: the same persona, the same output, your lessons in the prompt, and two checks on every line — a figure that no
tool returned drops the line (counted: the scorecard's "dropped" share is the hallucination measure), and a line that
tells you to buy / sell / add / trim / exit is dropped (observation, not recommendation — the owner's rule).

    python -m tracker.agent.brain run [--variant A|B] [--d D]     # write tonight's brief(s) now
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from . import external, memory, observe, tools
from ..util import now_ist

PERSONA = """You are the owner's research partner: an Indian equity investor with 20 years in micro, small and SME
companies, who reads filings, concalls and charts every day. You write the owner's evening OBSERVATION brief. The owner
decides; you observe. For each company you cover, say:
  L1 what happened (facts: price and volume against its own averages, results, orders, capacity, guidance, insider and
     investor moves, filings, notes and videos),
  L2 what it can mean in numbers (revenue a capacity or order book can add, guided growth turned into revenue, the estimate),
  L3 by when (which quarter it can show in the results; what is overdue),
  L4 what the price already pays (P/E on trailing and forward EPS, where the price sits against bear / base / bull).
Rules:
- Never tell the owner to buy, sell, add, trim, book or exit, and never say "recommend". You may say what to watch and
  what would change the picture.
- Every figure you write must be in the data you were given (copy it; a difference you compute must show both inputs).
  No figure from memory or general knowledge. If something is missing, say it is missing.
- Short, plain lines; ₹ Cr for money; the company's own quarters (Q3 FY27). Most important first.
- Connect the levels: a fact matters when it changes L2, L3 or L4 — say how, or say it doesn't.
- Follow the owner's lessons below; they override these defaults."""

ITEM_SCHEMA = {"type": "object", "properties": {
    "sid": {"type": "string"}, "why_now": {"type": "string", "description": "one line: why this company tonight"},
    "L1": {"type": "array", "items": {"type": "string"}}, "L2": {"type": "array", "items": {"type": "string"}},
    "L3": {"type": "array", "items": {"type": "string"}}, "L4": {"type": "array", "items": {"type": "string"}},
    "watch": {"type": "array", "items": {"type": "string"}, "description": "what would change the picture"}},
    "required": ["sid", "why_now", "L1"]}
BRIEF_SCHEMA = {"type": "object", "properties": {
    "headline": {"type": "string", "description": "one line for tonight"},
    "market": {"type": "array", "items": {"type": "string"}, "description": "market and macro observations that matter for these holdings"},
    "stocks": {"type": "array", "items": ITEM_SCHEMA},
    "external": {"type": "array", "items": {"type": "string"}, "description": "what the videos and investors in the news said, tied to companies"},
    "questions": {"type": "array", "items": {"type": "string"}, "description": "questions for the owner, where the data can't decide"}},
    "required": ["headline", "stocks"]}

RECO = re.compile(r"\b(you should|we recommend|i recommend|recommend(?:ed|s)?|consider (?:buying|selling|adding|exiting|trimming|booking)|"
                  r"(?:^|\. )(?:buy|sell|exit|add|trim|accumulate|book profits?)\b(?! (?:days?|side|volume|rating|call|zone|signal)))", re.I)
NUM = re.compile(r"(?<![A-Za-z])-?\d[\d,]*(?:\.\d+)?")
LABELS = re.compile(r"\b(?:FY|CY|Q[1-4]\s?FY|H[12]\s?FY|Q[1-4]|H[12])\s?'?\d{2,4}\b|\b20[2-4]\d-\d\d-\d\d\b|"
                    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+'?\d{2,4}\b|\b20[2-4]\d\b|"
                    r"\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\bDMA\s?\d+|\b\d+-day\b|"
                    r"\b\d+\s?(?:sessions?|quarters?|days?|weeks?|months?|years?)\b|\bL[1-4]\b|\bnifty\s?\d+|smallcap\s?\d+|microcap\s?\d+", re.I)


# ── checks ──────────────────────────────────────────────────────────────────

def evidence_numbers(text: str) -> list[float]:
    out = []
    for m in NUM.finditer(text):
        try:
            out.append(abs(float(m.group(0).replace(",", ""))))
        except ValueError:
            pass
    return out


def _known(n: float, ev: list[float]) -> bool:
    if n <= 10 and float(n).is_integer():
        return True                                   # counts: "3 of 4", "2 flags"
    for e in ev:
        if abs(n - e) <= max(0.051, abs(e) * 0.006):
            return True
        if e >= 1e5 and (abs(n - e / 1e7) <= max(0.051, e / 1e7 * 0.01) or abs(n - e / 1e5) <= max(0.051, e / 1e5 * 0.01)):
            return True                               # rupees written as ₹ Cr or lakh
        if abs(n - round(e)) < 0.5 and abs(n - e) <= 0.5:
            return True
    return False


def check_line(line: str, ev: list[float]) -> str | None:
    """The line, or None: it tells the owner what to trade, or carries a figure no tool returned."""
    if not isinstance(line, str) or not line.strip():
        return None
    if RECO.search(line):
        return None
    for m in NUM.finditer(LABELS.sub(" ", line)):
        try:
            n = abs(float(m.group(0).replace(",", "")))
        except ValueError:
            continue
        if not _known(n, ev):
            return None
    return line.strip()


def verify(brief: dict, evidence: str) -> tuple[dict, int, int]:
    ev = evidence_numbers(evidence)
    kept = dropped = 0

    def fix(lines):
        nonlocal kept, dropped
        out = []
        for l in lines or []:
            c = check_line(l, ev)
            if c:
                out.append(c)
                kept += 1
            else:
                dropped += 1
        return out

    out = {"headline": (fix([brief.get("headline", "")]) or [""])[0], "market": fix(brief.get("market")),
           "external": fix(brief.get("external")), "questions": fix(brief.get("questions")), "stocks": []}
    for s in brief.get("stocks") or []:
        if not isinstance(s, dict) or not s.get("sid"):
            continue
        item = {"sid": str(s["sid"]).upper().lstrip("$"), "why_now": (fix([s.get("why_now", "")]) or [""])[0]}
        for k in ("L1", "L2", "L3", "L4", "watch"):
            item[k] = fix(s.get(k))
        if any(item[k] for k in ("L1", "L2", "L3", "L4")):
            out["stocks"].append(item)
    return out, kept, dropped


# ── the model ───────────────────────────────────────────────────────────────

class Spend:
    def __init__(self, settings: dict):
        self.settings, self.pin, self.pout, self.calls = settings, 0, 0, 0

    @property
    def inr(self) -> float:
        from ..extract import cost_inr
        return cost_inr(self.pin, self.pout, self.settings)


def chat(conn, settings: dict, messages: list[dict], spend: Spend, *, purpose: str, tools_: list | None = None,
         tool_choice=None, max_tokens: int = 3000, json_mode: bool = False):
    """One chat call with usage logged like every other tracker call (llm_calls), within the daily budget."""
    from llm.client import get_client, get_model_name
    from ..extract import BudgetExceeded, _day, can_spend
    name = settings["llm"]["client"]
    model = get_model_name(name)
    est_in = sum(len(json.dumps(m, default=str)) for m in messages) / 4
    if not can_spend(conn, settings, est_in, max_tokens * 0.5, purpose):
        raise BudgetExceeded(f"daily LLM budget reached ({purpose})")
    client = get_client(name).with_options(timeout=float(settings["llm"].get("request_timeout_s", 120)) * 1.5, max_retries=1)
    kw = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.2}
    if tools_:
        kw["tools"] = tools_
        if tool_choice:
            kw["tool_choice"] = tool_choice
    if json_mode:
        kw["response_format"] = {"type": "json_object"}
    t0 = time.monotonic()
    stamp = now_ist().isoformat(timespec="seconds")
    try:
        resp = client.chat.completions.create(**kw)
    except Exception as exc:
        conn.execute("INSERT INTO llm_calls(ts, day, doc_id, sid, model, purpose, prompt_tokens, completion_tokens, ms, ok, error) "
                     "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (stamp, _day(), None, None, model, purpose, int(est_in), 0,
                                                       int((time.monotonic() - t0) * 1000), 0, f"{exc.__class__.__name__}: {exc}"[:300]))
        conn.commit()
        raise
    u = resp.usage
    spend.pin += u.prompt_tokens
    spend.pout += u.completion_tokens
    spend.calls += 1
    conn.execute("INSERT INTO llm_calls(ts, day, doc_id, sid, model, purpose, prompt_tokens, completion_tokens, ms, ok, error) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (stamp, _day(), None, None, model, purpose, u.prompt_tokens, u.completion_tokens,
                                                   int((time.monotonic() - t0) * 1000), 1, None))
    conn.commit()
    return resp.choices[0].message


def _json(text: str) -> dict:
    from ..extract import json_repair
    try:
        return json.loads(text or "{}")
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text or "", re.S)
        try:
            return json_repair(m.group(0)) if m else {}
        except Exception:                                   # noqa: BLE001
            return {}


def lessons_block(conn, sid: str | None = None) -> str:
    ls = memory.lessons(conn, sid)
    return ("OWNER'S LESSONS (follow them):\n" + "\n".join(f"- {x}" for x in ls)) if ls else "OWNER'S LESSONS: none yet."


# ── focus: which companies tonight ──────────────────────────────────────────

def video_sids(conn, day: str) -> list[str]:
    """Companies named in notes written since the last session (video notes approved tonight)."""
    since = day
    return [r[0] for r in conn.execute("SELECT DISTINCT m.sid FROM note_mentions m JOIN notes n ON n.id=m.note_id "
                                       "WHERE m.sid IS NOT NULL AND COALESCE(n.d,'')>=? AND (n.channel IS NOT NULL OR n.source_url LIKE '%youtu%')",
                                       (since,))]


def focus(conn, day: str, held_n: int = 18, watch_n: int = 7, video_n: int = 5) -> list[str]:
    ch = observe.changes(conn, day)["stocks"]
    held = [s["sid"] for s in ch if s["held"]][:held_n]
    watch = [s["sid"] for s in ch if not s["held"]][:watch_n]
    vids = [s for s in video_sids(conn, day) if s not in held and s not in watch][:video_n]
    return held + watch + vids


# ── design A ────────────────────────────────────────────────────────────────

ITEM_PROMPT = """{persona}

{lessons}

Tonight's data for one company (the observation card; CHANGE lines are what changed since the last session):
{card}

Write this company's part of the brief. Return JSON:
{{"sid": "{sid}", "why_now": "one line", "L1": ["..."], "L2": ["..."], "L3": ["..."], "L4": ["..."], "watch": ["..."]}}
At most 4 lines per level; leave a level empty when the data says nothing new for it."""

MARKET_PROMPT = """{persona}

{lessons}

MARKET AND MACRO (tools: market_context):
{macro}

VIDEOS PROCESSED TONIGHT (your channels):
{videos}

TRACKED INVESTORS IN THE NEWS (last 3 days):
{investors}

COMPANIES IN TONIGHT'S BRIEF (why each one):
{items}

Write the top of the brief. Return JSON:
{{"headline": "one line for tonight", "market": ["at most 6 lines: what in the market matters for these holdings and why"],
"external": ["at most 6 lines: what the videos and investors said, tied to companies"],
"questions": ["at most 3 questions for the owner where the data can't decide"]}}"""


def run_a(conn, settings: dict, day: str) -> dict:
    from ..db import connect
    t0 = time.time()
    spend = Spend(settings)
    box = tools.Toolbox(conn, settings, day)              # the market tool only; cards are read per thread
    sids = focus(conn, day)
    evidence: list[str] = []

    def one(sid: str):
        c2 = connect()
        try:
            row = c2.execute("SELECT data FROM observations WHERE sid=? AND d=?", (sid, day)).fetchone()
            card = json.loads(row["data"]) if row else observe.card(c2, sid, settings)
            if not card:
                return None, ""
            text = observe.as_text(card)
            sp = Spend(settings)
            msg = chat(c2, settings, [{"role": "user", "content": ITEM_PROMPT.format(persona=PERSONA, lessons=lessons_block(c2, sid),
                                                                                    card=text, sid=sid)}],
                       sp, purpose="agent_A", max_tokens=1200, json_mode=True)
            return (_json(msg.content), sp), text
        finally:
            c2.close()

    items = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res, text in ex.map(one, sids):
            if res:
                item, sp = res
                spend.pin += sp.pin
                spend.pout += sp.pout
                spend.calls += sp.calls
                item["sid"] = item.get("sid") or ""
                items.append(item)
                evidence.append(text)
    mc = box.market_context()
    from . import macro
    macro_lines = "\n".join(macro.as_lines(mc)) if "global" in mc else json.dumps(mc, ensure_ascii=False)[:6000]
    vids = json.dumps(mc.get("videos_today") or [], ensure_ascii=False)[:5000]
    inv = "\n".join(f"- {x['title']}{'' if x['followed'] else ' (not followed)'}" for x in mc.get("investor_news") or [])
    summary = "\n".join(f"- {i.get('sid')}: {i.get('why_now')}" for i in items)
    msg = chat(conn, settings, [{"role": "user", "content": MARKET_PROMPT.format(
        persona=PERSONA, lessons=lessons_block(conn), macro=macro_lines, videos=vids, investors=inv or "none", items=summary)}],
        spend, purpose="agent_A", max_tokens=1500, json_mode=True)
    top = _json(msg.content)
    evidence += [macro_lines, vids, inv]
    brief = {**top, "stocks": items}
    return {"brief": brief, "evidence": "\n".join(evidence), "spend": spend, "secs": time.time() - t0,
            "focus": sids, "tool_calls": len(box.log)}


# ── design B ────────────────────────────────────────────────────────────────

B_TASK = """{lessons}

TONIGHT ({day}, the session's close). What changed across the held and watched companies, most material first
(level · change):
{changes}

YOUR PORTFOLIO: {positions} positions, ₹{value} Cr. Biggest: {top}

Investigate before you write, in steps: first market_context; then, a few at a time (at most {per_round} tool calls per
turn), the companies that matter tonight — the biggest changes, the biggest positions with any change, companies a video
or a tracked investor named. Read each answer before choosing the next calls: follow a thread when one appears (a video
names a stock → its fundamentals → its valuation). You have at most {max_calls} tool calls in all. Then call
submit_brief once with the brief (8–15 companies; for each at most 3 lines per level and what to watch)."""


PER_ROUND = 8
TOOL_CHARS = 7000


def run_b(conn, settings: dict, day: str, max_calls: int | None = None, max_rounds: int = 14) -> dict:
    t0 = time.time()
    cfg = settings.get("agent") or {}
    max_calls = max_calls or int(cfg.get("max_tool_calls", 40))
    spend = Spend(settings)
    box = tools.Toolbox(conn, settings, day)
    pf = box.portfolio()
    ch = observe.changes(conn, day)["stocks"][:45]
    changes = "\n".join(f"{s['sid']} ({'held ' + str(s['weight']) + '%' if s['held'] else 'watch'}): "
                        + " | ".join(f"{x['level']} {x['text']}" for x in s["changes"][:3]) for s in ch)
    vids = video_sids(conn, day)
    if vids:
        changes += "\nNamed in tonight's videos / notes: " + ", ".join(vids)
    top = ", ".join(f"{p['sid']} {p['weight']}%" for p in (pf.get("top30") or [])[:15])
    task = B_TASK.format(lessons=lessons_block(conn), day=day, changes=changes or "(no changes recorded)",
                         positions=pf.get("positions"), value=pf.get("value_cr"), top=top, max_calls=max_calls,
                         per_round=PER_ROUND)
    submit = {"type": "function", "function": {"name": "submit_brief", "description": "Submit tonight's brief (final).",
                                               "parameters": BRIEF_SCHEMA}}
    messages = [{"role": "system", "content": PERSONA}, {"role": "user", "content": task}]
    brief, calls = None, 0
    for rnd in range(max_rounds):
        force = calls >= max_calls or rnd == max_rounds - 1
        msg = chat(conn, settings, messages, spend, purpose="agent_B", tools_=([submit] if force else tools.specs() + [submit]),
                   tool_choice={"type": "function", "function": {"name": "submit_brief"}} if force else "auto",
                   max_tokens=12000 if force else 6000)
        tc = msg.tool_calls or []
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [{"id": t.id, "type": "function", "function": {"name": t.function.name,
                                                                                      "arguments": t.function.arguments}} for t in tc]}
                        if tc else {"role": "assistant", "content": msg.content or ""})
        if not tc:
            messages.append({"role": "user", "content": "Call submit_brief now with the brief."})
            continue
        ran_now = 0
        for t in tc:
            args = _json(t.function.arguments)
            if t.function.name == "submit_brief":
                if args.get("stocks"):
                    brief = args
                    out = {"ok": True}
                else:                                       # cut off mid-way: ask for a shorter one
                    out = {"error": "the brief arrived incomplete (too long?) — submit again with at most 10 companies, "
                                    "3 lines per level"}
            elif ran_now >= PER_ROUND or calls >= max_calls:
                out = {"error": f"not run: at most {PER_ROUND} tool calls per turn and {max_calls} in all — ask again next turn "
                                "if you still need it"}
            else:
                calls += 1
                ran_now += 1
                out = box.call(t.function.name, args)
            messages.append({"role": "tool", "tool_call_id": t.id,
                             "content": json.dumps(out, ensure_ascii=False, default=str)[:TOOL_CHARS]})
        if brief is not None:
            break
    evidence = task + "\n" + "\n".join(json.dumps(x["out"], ensure_ascii=False, default=str) for x in box.log)
    return {"brief": brief or {"headline": "", "stocks": []}, "evidence": evidence, "spend": spend, "secs": time.time() - t0,
            "focus": sorted({(x["args"] or {}).get("sid") for x in box.log if (x["args"] or {}).get("sid")}), "tool_calls": calls}


# ── one evening ─────────────────────────────────────────────────────────────

RUNNERS = {"A": run_a, "B": run_b}


def enrich(conn, brief: dict) -> dict:
    """Names, held / weight, and the stock's change lines next to each write-up (for the page)."""
    for s in brief.get("stocks") or []:
        r = conn.execute("SELECT name, in_portfolio FROM stocks WHERE sid=?", (s["sid"],)).fetchone()
        o = conn.execute("SELECT data FROM observations WHERE sid=? ORDER BY d DESC LIMIT 1", (s["sid"],)).fetchone()
        c = json.loads(o["data"]) if o else {}
        s["name"] = r["name"] if r else None
        s["held"] = bool(r and r["in_portfolio"])
        s["weight"] = ((c.get("L1") or {}).get("position") or {}).get("weight")
        s["changes"] = [f"{x['level']} {x['text']}" for x in c.get("changes") or []][:6]
    return brief


def write(conn, settings: dict, variant: str, day: str | None = None) -> dict:
    day = day or conn.execute("SELECT MAX(d) FROM observations").fetchone()[0]
    res = RUNNERS[variant](conn, settings, day)
    brief, kept, dropped = verify(res["brief"], res["evidence"])
    brief = enrich(conn, brief)
    brief.update(variant=variant, d=day, focus=res["focus"], tool_calls=res["tool_calls"])
    sig = hashlib.sha1(json.dumps(brief, sort_keys=True, default=str).encode()).hexdigest()[:16]
    bid = memory.save_brief(conn, day, variant, brief, res["spend"].inr, res["secs"], kept, dropped, sig)
    return {"id": bid, "variant": variant, "d": day, "stocks": len(brief["stocks"]), "kept": kept, "dropped": dropped,
            "cost_inr": round(res["spend"].inr, 1), "secs": round(res["secs"]), "calls": res["spend"].calls}


def variants(settings: dict) -> list[str]:
    return [v for v in ((settings.get("agent") or {}).get("variants") or ["A", "B"]) if v in RUNNERS]


def as_markdown(brief: dict) -> str:
    out = [f"# Evening brief {brief.get('d')} · design {brief.get('variant')}", "", f"**{brief.get('headline', '')}**", ""]
    if brief.get("market"):
        out += ["## Market"] + [f"- {x}" for x in brief["market"]] + [""]
    for s in brief.get("stocks") or []:
        out.append(f"## {s['sid']} — {s.get('name') or ''} ({'held ' + str(s.get('weight')) + '%' if s.get('held') else 'watch'})")
        out.append(f"_{s.get('why_now', '')}_")
        for k in ("L1", "L2", "L3", "L4", "watch"):
            for x in s.get(k) or []:
                out.append(f"- **{k}** {x}")
        out.append("")
    if brief.get("external"):
        out += ["## Videos and investors"] + [f"- {x}" for x in brief["external"]] + [""]
    if brief.get("questions"):
        out += ["## Questions for you"] + [f"- {x}" for x in brief["questions"]]
    return "\n".join(out) + "\n"


def _main(argv: list[str]) -> int:
    import argparse
    from ..config import load_settings
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.brain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--variant", action="append")
    r.add_argument("--d")
    a = ap.parse_args(argv)
    conn = connect()
    st = load_settings()
    memory.ensure(conn)
    for v in a.variant or variants(st):
        print(write(conn, st, v, a.d))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
