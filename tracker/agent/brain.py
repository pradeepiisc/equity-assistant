"""
The main agent: an expert Indian small / micro-cap investor writing the owner's evening brief — observations in four
levels, never orders. Designs run side by side every evening and are scored for 22, then 44 sessions (memory.py, learn.py):

  A  pipeline    the day's changes pick the stocks (held first, by size and how much changed — at most 18 held, 7 watched,
                 and those a new video named); each gets one write-up from its observation card and the philosophy
                 consultant's view; one more call writes the market part. Predictable cost and coverage.
  B  tool agent  the model gets the day's change list, your portfolio, your lessons and design A's picks, decides which
                 companies to look into and which tools to call, then submits the brief — with a short critique: for each
                 company A wrote about and B left out, why it doesn't matter tonight.
Each design runs twice: on gpt-4.1 (shown, "A" / "B") and on the local model (stored, not shown, "A-local" / "B-local";
qwen3.8:27b under ollama, ₹0). A blind judge (gpt-5.2) compares each local brief with its cloud twin every night, so after
22 / 44 sessions we know whether the free model is good enough.

Shared: the persona, the owner's core philosophy (knowledge.py), the house evidence (the owner's back-tests), the owner's
lessons, one output shape, and two checks on every line — a figure no tool returned drops the line (the scorecard's
"dropped" share is the hallucination measure), and a line that tells the owner to trade is dropped. Every company also gets
1–4 signal tags with a lean (+ / − / 0), scored later against the price (learn.py) — measurement, not advice.

    python -m tracker.agent.brain run [--variant A|B|A-local|B-local] [--d D]
    python -m tracker.agent.brain judge [--d D]
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sqlite3
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import knowledge, memory, observe, tools
from ..util import now_ist

HOUSE = Path(__file__).with_name("house_evidence.md")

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
- When facts point in opposite directions (guidance raised but the estimate cut; price up while the story weakens; a
  principle met and another broken), say so in one line and say which data explains the gap. Never list both silently.
- Weigh each observation with the house evidence (what the owner's back-tests found) and the philosophy consultant (the
  owner's own principles) where they apply, and say so briefly ("a generic order win — no edge in the back-test").
- Short, plain lines; ₹ Cr for money; the company's own quarters (Q3 FY27). Most important first.
- Follow the owner's lessons; they override these defaults."""

SIGNAL_KINDS = ["results_strong", "results_weak", "estimate_up", "estimate_down", "guidance_up", "guidance_down",
                "order_win", "order_book_up", "order_book_down", "capacity_coming", "plan_overdue", "commitments_kept",
                "commitments_missed", "promoter_buy", "promoter_sell", "investor_entry", "investor_exit", "fund_raise",
                "dilution", "pledge", "governance", "valuation_cheap", "valuation_rich", "price_breakout", "price_breakdown",
                "volume_spike", "sector_tailwind", "sector_headwind", "macro_tailwind", "macro_headwind", "video_idea",
                "philosophy_fit", "philosophy_misfit", "other"]
SIGNALS_RULE = ("signals: 1–4 tags for the observations that matter most, each {kind, lean}; kind from: "
                + ", ".join(SIGNAL_KINDS) + "; lean '+' (good for the stock), '-' (bad) or '0' (unclear). They are scored later "
                "against the price, not shown as advice — be honest, use '0' when unsure.")

SIGNAL_ITEM = {"type": "array", "items": {"type": "object", "properties": {
    "kind": {"type": "string", "enum": SIGNAL_KINDS}, "lean": {"type": "string", "enum": ["+", "-", "0"]}}, "required": ["kind", "lean"]}}
ITEM_SCHEMA = {"type": "object", "properties": {
    "sid": {"type": "string"}, "why_now": {"type": "string", "description": "one line: why this company tonight"},
    "L1": {"type": "array", "items": {"type": "string"}}, "L2": {"type": "array", "items": {"type": "string"}},
    "L3": {"type": "array", "items": {"type": "string"}}, "L4": {"type": "array", "items": {"type": "string"}},
    "watch": {"type": "array", "items": {"type": "string"}, "description": "what would change the picture"},
    "signals": SIGNAL_ITEM},
    "required": ["sid", "why_now", "L1", "signals"]}
BRIEF_SCHEMA = {"type": "object", "properties": {
    "headline": {"type": "string", "description": "one line for tonight"},
    "market": {"type": "array", "items": {"type": "string"}, "description": "market and macro observations that matter for these holdings"},
    "stocks": {"type": "array", "items": ITEM_SCHEMA},
    "left_out": {"type": "array", "items": {"type": "object", "properties": {"sid": {"type": "string"}, "why": {"type": "string"}},
                                            "required": ["sid", "why"]},
                 "description": "each company the other design wrote about that you left out: why it doesn't matter tonight"},
    "external": {"type": "array", "items": {"type": "string"}, "description": "what the videos and investors said, tied to companies"},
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




def clean_signals(sig) -> list[dict]:
    out = []
    for x in sig or []:
        if not isinstance(x, dict):
            continue
        k = str(x.get("kind") or "other").strip().lower()
        lean = str(x.get("lean") or "0").strip()
        lean = "+" if lean.startswith("+") or lean.lower() in ("pos", "positive", "up") else \
            "-" if lean.startswith(("-", "−")) or lean.lower() in ("neg", "negative", "down") else "0"
        out.append({"kind": k if k in SIGNAL_KINDS else "other", "lean": lean})
    return out[:4]


def verify_all(brief: dict, evidence: str) -> tuple[dict, int, int]:
    """verify() plus the parts it doesn't check: signal tags (cleaned) and the critique of the other design."""
    out, kept, dropped = verify(brief, evidence)
    by = {str(s.get("sid", "")).upper().lstrip("$"): s for s in brief.get("stocks") or [] if isinstance(s, dict)}
    for s in out["stocks"]:
        s["signals"] = clean_signals((by.get(s["sid"]) or {}).get("signals"))
    ev = evidence_numbers(evidence)
    lo = []
    for x in brief.get("left_out") or []:
        if isinstance(x, dict) and x.get("sid"):
            why = check_line(str(x.get("why") or ""), ev)
            if why:
                lo.append({"sid": str(x["sid"]).upper().lstrip("$"), "why": why})
                kept += 1
            else:
                dropped += 1
    out["left_out"] = lo
    return out, kept, dropped


# ── the models ──────────────────────────────────────────────────────────────

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass
class Msg:
    content: str
    tool_calls: list = field(default_factory=list)


class Backend:
    """One way to call a model: 'cloud' (gpt-4.1 / gpt-5.2 through llm/client.py, within the daily ₹ budget) or 'local'
    (ollama, ₹0). Usage is logged in llm_calls like every other call; `inr`, `calls`, tokens add up per brief."""

    def __init__(self, conn, settings: dict, kind: str = "cloud", client: str | None = None, model: str | None = None):
        self.conn, self.settings, self.kind = conn, settings, kind
        self.client = client or settings["llm"]["client"]
        self.model = model or (settings.get("agent") or {}).get("local_model") or settings["llm"].get("local_model") or "qwen3.8:27b"
        self.pin = self.pout = self.calls = 0

    @property
    def name(self) -> str:
        if self.kind == "local":
            return "local:" + self.model
        from llm.client import get_model_name
        return get_model_name(self.client)

    @property
    def inr(self) -> float:
        if self.kind == "local":
            return 0.0
        from ..extract import cost_inr
        return cost_inr(self.pin, self.pout, self.settings)

    def fork(self, conn) -> "Backend":
        return Backend(conn, self.settings, self.kind, self.client, self.model)

    def absorb(self, other: "Backend") -> None:
        self.pin += other.pin
        self.pout += other.pout
        self.calls += other.calls

    def _log(self, purpose: str, pin: int, pout: int, ms: int, ok: int, err: str | None) -> None:
        from ..extract import _day
        self.conn.execute("INSERT INTO llm_calls(ts, day, doc_id, sid, model, purpose, prompt_tokens, completion_tokens, ms, ok, error) "
                          "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (now_ist().isoformat(timespec="seconds"), _day(), None, None, self.name,
                                                            purpose, pin, pout, ms, ok, err))
        self.conn.commit()

    def call(self, messages: list[dict], *, purpose: str, tools_: list | None = None, force_tool: str | None = None,
             max_tokens: int = 3000, json_mode: bool = False) -> Msg:
        return (self._local if self.kind == "local" else self._cloud)(messages, purpose, tools_, force_tool, max_tokens, json_mode)

    def _cloud(self, messages, purpose, tools_, force_tool, max_tokens, json_mode) -> Msg:
        from llm.client import get_client, is_gpt52
        from ..extract import BudgetExceeded, can_spend
        est_in = sum(len(json.dumps(m, default=str)) for m in messages) / 4
        if not can_spend(self.conn, self.settings, est_in, max_tokens * 0.5, purpose):
            raise BudgetExceeded(f"daily LLM budget reached ({purpose})")
        client = get_client(self.client).with_options(timeout=float(self.settings["llm"].get("request_timeout_s", 120)) * 1.5,
                                                      max_retries=1)
        msgs = [{k: v for k, v in m.items() if not k.startswith("_")} for m in messages]
        kw = {"model": self.name, "messages": msgs}
        if is_gpt52(self.client):
            kw["max_completion_tokens"] = max_tokens
        else:
            kw.update(max_tokens=max_tokens, temperature=0.2)
        if tools_:
            kw["tools"] = tools_
            if force_tool:
                kw["tool_choice"] = {"type": "function", "function": {"name": force_tool}}
        if json_mode:
            kw["response_format"] = {"type": "json_object"}
        t0 = time.monotonic()
        try:
            resp = client.chat.completions.create(**kw)
        except Exception as exc:
            self._log(purpose, int(est_in), 0, int((time.monotonic() - t0) * 1000), 0, f"{exc.__class__.__name__}: {exc}"[:300])
            raise
        u = resp.usage
        self.pin += u.prompt_tokens
        self.pout += u.completion_tokens
        self.calls += 1
        self._log(purpose, u.prompt_tokens, u.completion_tokens, int((time.monotonic() - t0) * 1000), 1, None)
        m = resp.choices[0].message
        return Msg(m.content or "", [ToolCall(t.id, t.function.name, t.function.arguments) for t in (m.tool_calls or [])])

    def _local(self, messages, purpose, tools_, force_tool, max_tokens, json_mode) -> Msg:
        import requests
        url = (self.settings["llm"].get("local_url") or "http://127.0.0.1:11434").rstrip("/")
        msgs = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                msgs.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": [
                    {"function": {"name": t["function"]["name"], "arguments": _json(t["function"]["arguments"])}} for t in m["tool_calls"]]})
            elif m["role"] == "tool":
                msgs.append({"role": "tool", "content": m["content"], "tool_name": m.get("_name", "")})
            else:
                msgs.append({"role": m["role"], "content": m.get("content") or ""})
        if force_tool:
            msgs.append({"role": "user", "content": f"Call {force_tool} now, with everything you have."})
        if json_mode:
            msgs[-1] = {**msgs[-1], "content": msgs[-1]["content"] + "\n\nAnswer with one JSON object only."}
        body = {"model": self.model, "messages": msgs, "stream": False, "think": False, "keep_alive": "5m",
                "options": {"temperature": 0.2, "num_ctx": 32768, "num_predict": max_tokens}}
        if tools_:
            body["tools"] = tools_
        t0 = time.monotonic()
        try:
            r = requests.post(f"{url}/api/chat", json=body, timeout=1800)
            r.raise_for_status()
            out = r.json()
        except Exception as exc:
            self._log(purpose, sum(len(m.get("content") or "") for m in msgs) // 4, 0, int((time.monotonic() - t0) * 1000), 0,
                      f"{exc.__class__.__name__}: {exc}"[:300])
            raise
        pin, pout = out.get("prompt_eval_count") or 0, out.get("eval_count") or 0
        self.pin += pin
        self.pout += pout
        self.calls += 1
        self._log(purpose, pin, pout, int((time.monotonic() - t0) * 1000), 1, None)
        m = out.get("message") or {}
        content = re.sub(r"^\s*<think>.*?</think>", "", m.get("content") or "", flags=re.S)
        content = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip())
        calls = [ToolCall("call_" + uuid.uuid4().hex[:10], t["function"]["name"],
                          json.dumps(t["function"].get("arguments") or {}, ensure_ascii=False))
                 for t in m.get("tool_calls") or [] if (t.get("function") or {}).get("name")]
        return Msg(content, calls)


def _json(text) -> dict:
    from ..extract import json_repair
    if isinstance(text, dict):
        return text
    try:
        return json.loads(text or "{}")
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text or "", re.S)
        try:
            return json_repair(m.group(0)) if m else {}
        except Exception:                                   # noqa: BLE001
            return {}


def context_block(conn, sid: str | None = None) -> str:
    """What every prompt carries besides the data: the owner's lessons, his core philosophy, the house evidence."""
    ls = memory.lessons(conn, sid)
    core = knowledge.core(conn)
    out = [("OWNER'S LESSONS (follow them):\n" + "\n".join(f"- {x}" for x in ls)) if ls else "OWNER'S LESSONS: none yet."]
    if core:
        out.append("OWNER'S CORE PHILOSOPHY (from the people he learns from):\n" + "\n".join(f"- {x}" for x in core))
    use = memory.source_usefulness(conn)
    if use:
        out.append("SOURCES THE OWNER RATED (useful / noise): " + "; ".join(f"{k} {v['useful']}/{v['noise']}" for k, v in use.items()))
    if HOUSE.exists():
        out.append(HOUSE.read_text().strip())
    return "\n\n".join(out)


# ── focus: which companies tonight ──────────────────────────────────────────

def video_sids(conn, day: str) -> list[str]:
    """Companies named in notes written since the last session (video notes approved tonight)."""
    return [r[0] for r in conn.execute("SELECT DISTINCT m.sid FROM note_mentions m JOIN notes n ON n.id=m.note_id "
                                       "WHERE m.sid IS NOT NULL AND COALESCE(n.d,'')>=? AND (n.channel IS NOT NULL OR n.source_url LIKE '%youtu%')",
                                       (day,))]


def focus(conn, day: str, held_n: int = 18, watch_n: int = 7, video_n: int = 5) -> list[str]:
    ch = observe.changes(conn, day)["stocks"]
    held = [s["sid"] for s in ch if s["held"]][:held_n]
    watch = [s["sid"] for s in ch if not s["held"]][:watch_n]
    vids = [s for s in video_sids(conn, day) if s not in held and s not in watch][:video_n]
    return held + watch + vids


def _card(conn, sid: str, day: str, settings: dict) -> dict | None:
    row = conn.execute("SELECT data FROM observations WHERE sid=? AND d=?", (sid, day)).fetchone()
    return json.loads(row["data"]) if row else observe.card(conn, sid, settings)


# ── design A ────────────────────────────────────────────────────────────────

ITEM_PROMPT = """{persona}

{context}

TONIGHT'S DATA for one company (the observation card; CHANGE lines are what changed since the last session):
{card}

{consult}

Write this company's part of the brief. Return JSON:
{{"sid": "{sid}", "why_now": "one line", "L1": ["..."], "L2": ["..."], "L3": ["..."], "L4": ["..."], "watch": ["..."],
"signals": [{{"kind": "...", "lean": "+|-|0"}}]}}
At most 4 lines per level; leave a level empty when the data says nothing new for it.
{signals}"""

MARKET_PROMPT = """{persona}

{context}

MARKET AND MACRO (the market tool):
{macro}

VIDEOS PROCESSED SINCE THE LAST BRIEF (the owner's channels: TL;DR, what touches his holdings, method):
{videos}

TRACKED INVESTORS IN THE NEWS (last 3 days):
{investors}

COMPANIES IN TONIGHT'S BRIEF (why each one):
{items}

Write the top of the brief. Return JSON:
{{"headline": "one line for tonight", "market": ["at most 6 lines: what in the market matters for these holdings and why"],
"external": ["up to 10 lines: every point from the videos and investor news that touches the owner's holdings, his sectors
or the market regime — tie each to the company or sector; leave out the rest"],
"questions": ["at most 3 questions for the owner where the data can't decide"]}}"""


def run_a(conn, settings: dict, day: str, backend: Backend) -> dict:
    from ..db import connect
    t0 = time.time()
    box = tools.Toolbox(conn, settings, day)
    sids = focus(conn, day)
    evidence: list[str] = [context_block(conn)]

    def one(sid: str):
        c2 = connect()
        b2 = backend.fork(c2)
        try:
            card = _card(c2, sid, day, settings)
            if not card:
                return None
            text = observe.as_text(card)
            try:
                cons = knowledge.as_text(knowledge.consult(c2, settings, sid, card,
                                                           backend=b2 if backend.kind == "local" else None))
            except Exception as exc:                        # noqa: BLE001 — the consultant is one voice, not a gate
                cons = f"PHILOSOPHY CONSULTANT: unavailable ({exc.__class__.__name__})"
            msg = b2.call([{"role": "user", "content": ITEM_PROMPT.format(
                persona=PERSONA, context=context_block(c2, sid), card=text, consult=cons, sid=sid, signals=SIGNALS_RULE)}],
                purpose=f"agent_A{'_local' if backend.kind == 'local' else ''}", max_tokens=1400, json_mode=True)
            return _json(msg.content), b2, text + "\n" + cons
        finally:
            c2.close()

    items = []
    if backend.kind == "local":
        results = [one(s) for s in sids]                   # one model on this Mac: one call at a time
    else:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as ex:
            results = list(ex.map(one, sids))
    for res in results:
        if res:
            item, b2, text = res
            backend.absorb(b2)
            items.append(item)
            evidence.append(text)
    mc = box.market_context()
    from . import external, macro
    macro_lines = "\n".join(macro.as_lines(mc)) if "global" in mc else json.dumps(mc, ensure_ascii=False)[:6000]
    vids = external.insights_text(conn, since_d=_prev_session(conn, day))
    inv = "\n".join(f"- {x['title']}{'' if x['followed'] else ' (not followed)'}" for x in mc.get("investor_news") or [])
    summary = "\n".join(f"- {i.get('sid')}: {i.get('why_now')}" for i in items)
    msg = backend.call([{"role": "user", "content": MARKET_PROMPT.format(
        persona=PERSONA, context=context_block(conn), macro=macro_lines, videos=vids or "none", investors=inv or "none",
        items=summary)}], purpose=f"agent_A{'_local' if backend.kind == 'local' else ''}", max_tokens=2000, json_mode=True)
    top = _json(msg.content)
    evidence += [macro_lines, vids, inv]
    return {"brief": {**top, "stocks": items}, "evidence": "\n".join(evidence), "secs": time.time() - t0,
            "focus": sids, "tool_calls": len(box.log)}


def _prev_session(conn, day: str) -> str:
    r = conn.execute("SELECT MAX(d) FROM prices WHERE exch='NSE' AND d<?", (day,)).fetchone()
    return r[0] or day


# ── design B ────────────────────────────────────────────────────────────────

B_TASK = """{context}

TONIGHT ({day}, the session's close). What changed across the held and watched companies, most material first
(level · change):
{changes}

YOUR PORTFOLIO: {positions} positions, ₹{value} Cr. Biggest: {top}

THE OTHER ANALYST (design A) wrote about these tonight:
{other}

Investigate before you write, in steps: first market_context; then the companies that matter tonight, several at a time
(up to {per_round} tool calls in one turn — ask for them together) — the biggest changes, the biggest positions with any
change, companies a video or a tracked investor named. Read the answers before choosing the next calls; follow a thread when
one appears (a video names a stock → its fundamentals → its valuation; a contradiction → the philosophy consultant). Use
valuation for every company you write about. At most {max_calls} tool calls in all. Then call submit_brief once: 8–15
companies, at most 3 lines per level, what to watch, the signal tags — and left_out: for each company the other analyst
wrote about that you leave out, one line why it doesn't matter tonight (or include it after all).
{signals}"""


def _trim_context(messages: list[dict], limit_chars: int) -> None:
    """Older tool answers shrink to a stub when the conversation outgrows `limit_chars` (each turn resends it all)."""
    total = sum(len(m.get("content") or "") for m in messages)
    for m in messages:
        if total <= limit_chars:
            break
        if m["role"] == "tool" and len(m.get("content") or "") > 400 and not m.get("_trimmed"):
            total -= len(m["content"]) - 400
            m["content"] = m["content"][:400] + " …[trimmed: you read this earlier]"
            m["_trimmed"] = True


def run_b(conn, settings: dict, day: str, backend: Backend, max_calls: int | None = None, max_rounds: int = 10) -> dict:
    t0 = time.time()
    cfg = settings.get("agent") or {}
    local = backend.kind == "local"
    max_calls = max_calls or int(cfg.get("max_tool_calls_local" if local else "max_tool_calls", 14 if local else 30))
    tool_chars = 2500 if local else 5000
    limit_chars = 60000 if local else 120000
    box = tools.Toolbox(conn, settings, day, backend=backend if local else None)
    pf = box.portfolio()
    ch = observe.changes(conn, day)["stocks"][:45]
    changes = "\n".join(f"{s['sid']} ({'held ' + str(s['weight']) + '%' if s['held'] else 'watch'}): "
                        + " | ".join(f"{x['level']} {x['text']}" for x in s["changes"][:3]) for s in ch)
    vids = video_sids(conn, day)
    if vids:
        changes += "\nNamed in tonight's videos / notes: " + ", ".join(vids)
    twin = memory.briefs(conn, day, shadow=True)["variants"].get("A-local" if local else "A")
    other = "\n".join(f"- {s['sid']}: {s.get('why_now', '')}" for s in (twin or {}).get("brief", {}).get("stocks", [])) or "(none)"
    top = ", ".join(f"{p['sid']} {p['weight']}%" for p in (pf.get("top30") or [])[:15])
    task = B_TASK.format(context=context_block(conn), day=day, changes=changes or "(no changes recorded)",
                         positions=pf.get("positions"), value=pf.get("value_cr"), top=top, max_calls=max_calls,
                         per_round=PER_ROUND, other=other, signals=SIGNALS_RULE)
    submit = {"type": "function", "function": {"name": "submit_brief", "description": "Submit tonight's brief (final).",
                                               "parameters": BRIEF_SCHEMA}}
    messages = [{"role": "system", "content": PERSONA}, {"role": "user", "content": task}]
    brief, calls = None, 0
    purpose = "agent_B_local" if local else "agent_B"
    for rnd in range(max_rounds):
        force = calls >= max_calls or rnd == max_rounds - 1
        _trim_context(messages, limit_chars)
        msg = backend.call(messages, purpose=purpose, tools_=([submit] if force else tools.specs() + [submit]),
                           force_tool="submit_brief" if force else None, max_tokens=12000 if force else 4000)
        tc = msg.tool_calls or []
        if not tc:
            j = _json(msg.content)
            if j.get("stocks"):                              # a local model may answer with the brief as plain JSON
                brief = j
                break
            messages.append({"role": "assistant", "content": msg.content or ""})
            messages.append({"role": "user", "content": "Call submit_brief now with the brief."})
            continue
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [{"id": t.id, "type": "function", "function": {"name": t.name, "arguments": t.arguments}}
                                        for t in tc]})
        ran_now = 0
        for t in tc:
            args = _json(t.arguments)
            if t.name == "submit_brief":
                if args.get("stocks"):
                    brief = args
                    out = {"ok": True}
                else:
                    out = {"error": "the brief arrived incomplete (too long?) — submit again with at most 10 companies, "
                                    "3 lines per level"}
            elif ran_now >= PER_ROUND or calls >= max_calls:
                out = {"error": f"not run: at most {PER_ROUND} tool calls per turn and {max_calls} in all"}
            else:
                calls += 1
                ran_now += 1
                out = box.call(t.name, args)
            messages.append({"role": "tool", "tool_call_id": t.id, "_name": t.name,
                             "content": tools.compact(out)[:tool_chars]})
        if brief is not None:
            break
    evidence = task + "\n" + "\n".join(tools.compact(x["out"]) for x in box.log)
    return {"brief": brief or {"headline": "", "stocks": []}, "evidence": evidence, "secs": time.time() - t0,
            "focus": sorted({(x["args"] or {}).get("sid") for x in box.log if (x["args"] or {}).get("sid")}), "tool_calls": calls}


PER_ROUND = 8
RUNNERS = {"A": run_a, "B": run_b}
LOCAL = ("A-local", "B-local")


# ── one evening ─────────────────────────────────────────────────────────────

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
    base = variant.split("-")[0]
    backend = Backend(conn, settings, "local" if variant.endswith("-local") else "cloud")
    res = RUNNERS[base](conn, settings, day, backend)
    brief, kept, dropped = verify_all(res["brief"], res["evidence"])
    brief = enrich(conn, brief)
    brief.update(variant=variant, d=day, focus=res["focus"], tool_calls=res["tool_calls"], model=backend.name)
    sig = hashlib.sha1(json.dumps(brief, sort_keys=True, default=str).encode()).hexdigest()[:16]
    bid = memory.save_brief(conn, day, variant, brief, backend.inr, res["secs"], kept, dropped, sig,
                            status="shadow" if variant in LOCAL else "published")
    return {"id": bid, "variant": variant, "d": day, "stocks": len(brief["stocks"]), "kept": kept, "dropped": dropped,
            "cost_inr": round(backend.inr, 1), "secs": round(res["secs"]), "calls": backend.calls}


def variants(settings: dict) -> list[str]:
    return [v for v in ((settings.get("agent") or {}).get("variants") or ["A", "B"]) if v in RUNNERS]


def local_variants(settings: dict) -> list[str]:
    cfg = settings.get("agent") or {}
    return [f"{v}-local" for v in (cfg.get("local_variants") or ["A", "B"]) if v in RUNNERS]


# ── the blind judge: each local brief against its cloud twin ─────────────────

JUDGE_SAMPLE = 8
JUDGE = """Two analysts wrote tonight's observation brief for the same investor from the same data. Judge them blind, on the
sample of companies shown (a company missing from one brief counts against its coverage).
Score each 1–5 on: accuracy (claims consistent with the cards below; a figure not on any card counts against it), coverage (the material changes
below are covered), insight (facts connected to what they mean, by when and what the price pays; contradictions explained),
clarity (short, plain, ordered by importance). Then the overall winner.
Return JSON {{"X": {{"accuracy": n, "coverage": n, "insight": n, "clarity": n}}, "Y": {{...}}, "winner": "X|Y|tie",
"reason": "one line"}}

TONIGHT'S MATERIAL CHANGES:
{changes}

THE DATA BOTH ANALYSTS HAD (each company's observation card, shortened):
{cards}

BRIEF X:
{x}

BRIEF Y:
{y}"""


def judge(conn, settings: dict, day: str | None = None) -> list[dict]:
    memory.ensure(conn)
    day = day or conn.execute("SELECT MAX(d) FROM agent_briefs").fetchone()[0]
    out = []
    rows = {r["variant"]: r for r in conn.execute(
        "SELECT * FROM agent_briefs WHERE d=? AND status IN ('published','shadow') ORDER BY id", (day,))}
    ch = observe.changes(conn, day)["stocks"][:40]
    changes = "\n".join(f"{s['sid']}: " + " | ".join(x["text"] for x in s["changes"][:3]) for s in ch)
    jb = Backend(conn, settings, "cloud", client=(settings.get("agent") or {}).get("judge_client", "client_gpt52_azure"))
    for loc in LOCAL:
        cloud = loc.split("-")[0]
        if loc not in rows or cloud not in rows:
            continue
        if conn.execute("SELECT 1 FROM agent_judgements WHERE d=? AND local_id=? AND cloud_id=?",
                        (day, rows[loc]["id"], rows[cloud]["id"])).fetchone():
            continue
        pair = [(cloud, rows[cloud]), (loc, rows[loc])]
        random.shuffle(pair)
        a = [s["sid"] for s in json.loads(rows[cloud]["data"]).get("stocks") or []]
        b = [s["sid"] for s in json.loads(rows[loc]["data"]).get("stocks") or []]
        sids = ([x for x in a if x in b] + [x for x in a + b if x not in a or x not in b])
        sids = list(dict.fromkeys(sids))[:JUDGE_SAMPLE]       # a sample keeps the judge at a few rupees a night
        cards = []
        for sid in sids:
            c = conn.execute("SELECT data FROM observations WHERE sid=? AND d=?", (sid, day)).fetchone()
            if c:
                lines = observe.as_text(json.loads(c["data"])).split("\n")
                first = [l for l in lines[:2]] + [l for l in lines[2:] if l.startswith(("L4", "L2", "L3", "L1 results", "L1 price", "story"))]
                rest = [l for l in lines[2:] if l not in first]
                cards.append("\n".join(first + rest)[:4000])
        cards_txt = "\n\n".join(cards)[:140000] + ("\n\nBOTH ALSO HAD THE OWNER'S HOUSE EVIDENCE:\n" + HOUSE.read_text()
                                                    if HOUSE.exists() else "")
        md = []
        for _, r in pair:
            d = json.loads(r["data"])
            d["stocks"] = [x for x in d.get("stocks") or [] if x["sid"] in sids]
            d.pop("left_out", None)
            md.append(as_markdown(d, anon=True))
        msg = jb.call([{"role": "user", "content": JUDGE.format(changes=changes, cards=cards_txt, x=md[0][:30000], y=md[1][:30000])}],
                      purpose="agent_judge", max_tokens=1500, json_mode=True)
        j = _json(msg.content)
        names = {"X": pair[0][0], "Y": pair[1][0]}
        scores = {names[k]: j.get(k) for k in ("X", "Y")}
        winner = names.get(j.get("winner"), "tie")
        conn.execute("INSERT INTO agent_judgements(d, cloud_id, local_id, pair, scores, winner, reason, created_at, cost_inr) "
                     "VALUES(?,?,?,?,?,?,?,?,?)", (day, rows[cloud]["id"], rows[loc]["id"], f"{cloud} vs {loc}",
                                                    json.dumps(scores), winner, (j.get("reason") or "")[:300],
                                                    now_ist().isoformat(timespec="seconds"), round(jb.inr, 2)))
        conn.commit()
        out.append({"pair": f"{cloud} vs {loc}", "winner": winner, "scores": scores})
    return out


def as_markdown(brief: dict, anon: bool = False) -> str:
    out = ([] if anon else [f"# Evening brief {brief.get('d')} · design {brief.get('variant')}", ""]) + \
        [f"**{brief.get('headline', '')}**", ""]
    if brief.get("market"):
        out += ["## Market"] + [f"- {x}" for x in brief["market"]] + [""]
    for s in brief.get("stocks") or []:
        out.append(f"## {s['sid']} — {s.get('name') or ''} ({'held ' + str(s.get('weight')) + '%' if s.get('held') else 'watch'})")
        out.append(f"_{s.get('why_now', '')}_")
        for k in ("L1", "L2", "L3", "L4", "watch"):
            for x in s.get(k) or []:
                out.append(f"- **{k}** {x}")
        out.append("")
    if brief.get("left_out"):
        out += ["## Left out (critique of the other design)"] + [f"- {x['sid']}: {x['why']}" for x in brief["left_out"]] + [""]
    if brief.get("external"):
        out += ["## Videos and investors"] + [f"- {x}" for x in brief["external"]] + [""]
    if brief.get("questions"):
        out += ["## Questions for you"] + [f"- {x}" for x in brief["questions"]]
    return "\n".join(out) + "\n"


# ── the local-model twins: a detached worker after the cloud briefs ──────────

LOCAL_PID = Path(__file__).resolve().parents[2] / "data" / "tracker" / "agent" / "local_briefs.lock"


def local_running() -> bool:
    import os
    if not LOCAL_PID.exists():
        return False
    try:
        os.kill(int(LOCAL_PID.read_text().strip() or 0), 0)
        return True
    except (ValueError, ProcessLookupError, PermissionError):
        return False


def start_local(day: str) -> bool:
    import subprocess
    if local_running():
        return False
    log = Path(__file__).resolve().parents[2] / "data" / "tracker" / "logs" / "agent.log"
    with log.open("a") as lf:
        subprocess.Popen([sys.executable, "-m", "tracker.agent.brain", "local", "--d", day], cwd=str(log.parents[3]),
                         stdout=lf, stderr=lf, start_new_session=True)
    return True


def local_worker(day: str) -> dict:
    """A-local and B-local for `day` (stored as shadow), then the blind judge — one local model at a time (the lock the
    video worker and the 23:00 local jobs share)."""
    import os
    from ..config import load_settings
    from ..db import connect
    from ..jobs import tick_lock
    from ..llm_eval import LOCAL_LOCK
    settings = load_settings()
    if not (settings.get("agent") or {}).get("local", True):
        return {"skipped": "agent.local is off"}
    with tick_lock("local_briefs", LOCAL_LOCK) as got:
        if not got:
            return {"skipped": "the local model is busy — the next evening run tries again"}
        LOCAL_PID.parent.mkdir(parents=True, exist_ok=True)
        LOCAL_PID.write_text(str(os.getpid()))
        conn = connect()
        out = {"d": day, "briefs": []}
        try:
            memory.ensure(conn)
            for v in local_variants(settings):
                if conn.execute("SELECT 1 FROM agent_briefs WHERE d=? AND variant=? AND status='shadow'", (day, v)).fetchone():
                    continue
                try:
                    out["briefs"].append(write(conn, settings, v, day))
                except Exception as exc:                    # noqa: BLE001
                    out["briefs"].append({"variant": v, "error": f"{exc.__class__.__name__}: {exc}"[:300]})
            try:
                from ..localllm import unload
                unload(settings)
            except Exception:                               # noqa: BLE001
                pass
            try:
                out["judge"] = judge(conn, settings, day)
            except Exception as exc:                        # noqa: BLE001
                out["judge"] = {"error": str(exc)[:200]}
        finally:
            LOCAL_PID.unlink(missing_ok=True)
            conn.close()
        print(json.dumps(out, default=str)[:1500], flush=True)
        return out


def _main(argv: list[str]) -> int:
    import argparse
    from ..config import load_settings
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.brain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--variant", action="append")
    r.add_argument("--d")
    j = sub.add_parser("judge")
    j.add_argument("--d")
    lw = sub.add_parser("local")
    lw.add_argument("--d", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "local":
        local_worker(a.d)
        return 0
    conn = connect()
    st = load_settings()
    memory.ensure(conn)
    if a.cmd == "judge":
        print(judge(conn, st, a.d))
        return 0
    for v in a.variant or variants(st):
        print(write(conn, st, v, a.d))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
