"""
The philosophy consultant: the owner's investing knowledge (notes distilled from the videos and webinars he follows) as an
independent adviser the agent consults — it says which of the owner's principles a company meets, breaks or can't be
judged on, citing the note each one comes from. Observations, never orders.

Sources (any new note is picked up on the next run):
  data/ff-notes/knowledge/**/*.md          Financially Free method notes, the Shubham webinar's strategies and insights
  data/video-notes/*/knowledge/**/*.md     other channels' method notes (Weekend Investing …)
Three steps, each cached:
  principles   each note → 3–10 principles {lens, principle, check: what data decides it} (one gpt-4.1 read per note,
               again only when the note changes; table `knowledge_principles`)
  core         every principle → the owner's core philosophy in ≤ 12 lines (regenerated when the principles change) —
               put in every brief prompt so the agent frames things the owner's way
  consult      a company's observation card + the principles → the applicable ones (≤ 10), each met / broken / unknown
               with the evidence from the card, a count per lens (momentum vs value: the sources disagree, so they are
               kept apart), and one line. Cached per company until its facts or the knowledge change
               (table `knowledge_consults`).

    python -m tracker.agent.knowledge refresh        # read new / changed notes, rebuild the core
    python -m tracker.agent.knowledge consult SID    # one company now
    python -m tracker.agent.knowledge core
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

from ..config import ROOT
from ..db import kv_get, kv_set
from ..util import now_ist

GLOBS = ["data/ff-notes/knowledge/**/*.md", "data/video-notes/*/knowledge/**/*.md"]
DDL = [
    """CREATE TABLE IF NOT EXISTS knowledge_principles (id INTEGER PRIMARY KEY AUTOINCREMENT, file TEXT NOT NULL, sha TEXT NOT NULL,
        lens TEXT, principle TEXT NOT NULL, check_with TEXT, title TEXT, created_at TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_kp_file ON knowledge_principles(file)",
    """CREATE TABLE IF NOT EXISTS knowledge_consults (sid TEXT NOT NULL, sig TEXT NOT NULL, version TEXT NOT NULL, data TEXT,
        made_at TEXT, model TEXT, PRIMARY KEY (sid, sig, version))""",
]
LENSES = ("momentum", "value", "quality", "special_situation", "risk", "process")


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)


def files() -> list[Path]:
    out: list[Path] = []
    for g in GLOBS:
        out += [p for p in ROOT.glob(g) if p.is_file() and p.name.lower() != "index.md"]
    return sorted(set(out))


def _sha(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()[:16]


EXTRACT = """Below is one of an Indian small-cap investor's method notes (from a video or webinar he follows). Turn it into
the principles he would want an analyst to check a company against: 3 to 10, each one sentence, general (not about the one
company the video used as an example), with numbers kept as stated. For each, the lens (one of: momentum, value, quality,
special_situation, risk, process) and what data decides it ("check": e.g. "PAT growth YoY, price vs 52-week high").
Skip sales pitches and anything not about investing. Return JSON:
{{"principles": [{{"lens": "...", "principle": "...", "check": "..."}}]}}

NOTE ({title}):
{text}"""

CORE = """These are the investing principles an owner has collected from the people he learns from. Write his core
philosophy in at most 12 short lines an analyst should keep in mind for every company — what he looks for, what he
avoids, how he treats price and valuation, what he does after big rises and falls. Where his sources disagree (momentum vs
value), say both and when each applies. Only what the principles say. Return JSON {{"core": ["..."]}}.

PRINCIPLES:
{items}"""

CONSULT = """You are the owner's philosophy consultant. Judge ONE company against the owner's own principles — not your
views. Pick the principles that apply to this company tonight (at most 10, most relevant first). For each: "met",
"broken" or "unknown" (the card lacks the data), with the evidence copied from the card (figures as on the card). No
buy / sell / add / exit words. Return JSON:
{{"principles": [{{"id": principle id, "verdict": "met|broken|unknown", "evidence": "..."}}],
 "summary": "one line: how the company fits the owner's way of investing, by lens"}}

OWNER'S PRINCIPLES (id · lens · principle · decided by):
{principles}

THE COMPANY'S OBSERVATION CARD:
{card}"""


def refresh(conn: sqlite3.Connection, settings: dict, backend=None) -> dict:
    """Read new or changed notes into principles; rebuild the core when anything changed."""
    from ..extract import llm_json
    ensure(conn)
    known = {r["file"]: r["sha"] for r in conn.execute("SELECT DISTINCT file, sha FROM knowledge_principles")}
    current = {str(p.relative_to(ROOT)): p for p in files()}
    read = 0
    for rel, p in current.items():
        sha = _sha(p)
        if known.get(rel) == sha:
            continue
        text = p.read_text(errors="replace")[:14000]
        title = (re.search(r"^#\s+(.+)$", text, re.M) or [None, p.stem])[1]
        try:
            data = llm_json(conn, settings, EXTRACT.format(title=title, text=text), purpose="knowledge", sid=None,
                            cache_name=f"knowledge_{sha}", max_tokens=1500)
        except Exception as exc:                            # noqa: BLE001 — try again next time
            print(f"knowledge: {rel}: {exc}")
            continue
        conn.execute("DELETE FROM knowledge_principles WHERE file=?", (rel,))
        for x in data.get("principles") or []:
            if isinstance(x, dict) and x.get("principle"):
                lens = (x.get("lens") or "process").lower().replace(" ", "_")
                conn.execute("INSERT INTO knowledge_principles(file, sha, lens, principle, check_with, title, created_at) "
                             "VALUES(?,?,?,?,?,?,?)", (rel, sha, lens if lens in LENSES else "process", x["principle"][:400],
                                                       (x.get("check") or "")[:200], title[:120], now_ist().isoformat(timespec="seconds")))
        read += 1
    gone = set(known) - set(current)
    for rel in gone:
        conn.execute("DELETE FROM knowledge_principles WHERE file=?", (rel,))
    conn.commit()
    v = version(conn)
    if read or gone or kv_get(conn, "knowledge_core_version") != v:
        items = "\n".join(f"- [{r['lens']}] {r['principle']}" for r in conn.execute(
            "SELECT lens, principle FROM knowledge_principles ORDER BY id"))
        if items:
            data = llm_json(conn, settings, CORE.format(items=items), purpose="knowledge", sid=None,
                            cache_name=f"knowledge_core_{v}", max_tokens=1200)
            kv_set(conn, "knowledge_core", [x for x in data.get("core") or [] if isinstance(x, str)][:12])
            kv_set(conn, "knowledge_core_version", v)
            conn.commit()
    return {"notes": len(current), "read": read, "removed": len(gone), "principles": count(conn), "version": v}


def count(conn) -> int:
    ensure(conn)
    return conn.execute("SELECT COUNT(*) FROM knowledge_principles").fetchone()[0]


def version(conn) -> str:
    ensure(conn)
    rows = conn.execute("SELECT file, sha FROM knowledge_principles GROUP BY file ORDER BY file").fetchall()
    return hashlib.sha1("|".join(f"{r['file']}:{r['sha']}" for r in rows).encode()).hexdigest()[:12]


def core(conn) -> list[str]:
    return kv_get(conn, "knowledge_core") or []


def principles(conn) -> list[dict]:
    ensure(conn)
    return [dict(r) for r in conn.execute("SELECT id, file, lens, principle, check_with, title FROM knowledge_principles ORDER BY id")]


def card_sig(card: dict) -> str:
    """What the consultant's answer depends on: the company's facts and a coarse picture of the price — not the day's tick."""
    L1 = card.get("L1") or {}
    p = L1.get("price") or {}
    facts = {k: [x.get("id") for x in L1.get(k) or [] if isinstance(x, dict)] for k in ("capacity", "guidance", "developments", "filings")}
    facts.update(results=(L1.get("results") or {}).get("period"), orders=(L1.get("orders") or {}).get("book_as_of"),
                 story=(card.get("story") or {}).get("state"), phase=p.get("phase"),
                 high=round((p.get("from_high") or 0) / 10), dma200=(p.get("vs_dma200") or 0) >= 0,
                 base=round(((card.get("L4") or {}).get("base") or {}).get("upside_pct") or 0, -1))
    return hashlib.sha1(json.dumps(facts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def consult(conn: sqlite3.Connection, settings: dict, sid: str, card: dict, backend=None) -> dict:
    """The consultant's view of one company (cached). `backend`: a brain.Backend for the call (the brief's own model);
    None → gpt-4.1 through the usual JSON call."""
    from . import observe
    ensure(conn)
    ps = principles(conn)
    if not ps:
        return {"error": "no knowledge notes read yet"}
    v, sig = version(conn), card_sig(card)
    hit = conn.execute("SELECT data FROM knowledge_consults WHERE sid=? AND sig=? AND version=?", (sid, sig, v)).fetchone()
    if hit:
        return json.loads(hit["data"])
    plist = "\n".join(f"{p['id']} · {p['lens']} · {p['principle']} · {p['check_with']}" for p in ps)
    prompt = CONSULT.format(principles=plist, card=observe.as_text(card)[:9000])
    if backend is None:
        from ..extract import llm_json
        data = llm_json(conn, settings, prompt, purpose="knowledge_consult", sid=sid, max_tokens=1500)
        model = "gpt-4.1"
    else:
        from .brain import _json
        msg = backend.call([{"role": "user", "content": prompt}], purpose="knowledge_consult", max_tokens=1500, json_mode=True)
        data, model = _json(msg.content), backend.name
    by = {p["id"]: p for p in ps}
    out = {"sid": sid, "principles": [], "fit": {}, "summary": (data.get("summary") or "")[:300]}
    for x in data.get("principles") or []:
        try:
            p = by[int(x.get("id"))]
        except (TypeError, ValueError, KeyError):
            continue
        verdict = (x.get("verdict") or "unknown").lower()
        verdict = verdict if verdict in ("met", "broken", "unknown") else "unknown"
        out["principles"].append({"id": p["id"], "lens": p["lens"], "principle": p["principle"], "verdict": verdict,
                                  "evidence": (x.get("evidence") or "")[:240], "source": p["title"] or Path(p["file"]).stem})
        f = out["fit"].setdefault(p["lens"], {"met": 0, "broken": 0, "unknown": 0})
        f[verdict] += 1
    conn.execute("INSERT OR REPLACE INTO knowledge_consults VALUES(?,?,?,?,?,?)",
                 (sid, sig, v, json.dumps(out, ensure_ascii=False), now_ist().isoformat(timespec="seconds"), model))
    conn.commit()
    return out


def as_text(c: dict) -> str:
    if not c or c.get("error"):
        return f"PHILOSOPHY CONSULTANT: {c.get('error') if c else 'n/a'}"
    lines = ["PHILOSOPHY CONSULTANT (the owner's principles): " + c.get("summary", "")]
    lines.append("fit by lens: " + "; ".join(f"{k} {v['met']} met / {v['broken']} broken / {v['unknown']} unknown"
                                            for k, v in c.get("fit", {}).items()))
    for p in c.get("principles", []):
        lines.append(f"- [{p['lens']}] {p['verdict'].upper()}: {p['principle']} — {p['evidence']} (from: {p['source']})")
    return "\n".join(lines)


def _main(argv: list[str]) -> int:
    from ..config import load_settings
    from ..db import connect
    from . import observe
    conn = connect()
    st = load_settings()
    cmd = argv[0] if argv else "refresh"
    if cmd == "refresh":
        print(refresh(conn, st))
    elif cmd == "core":
        print("\n".join(core(conn)))
    elif cmd == "consult":
        c = observe.latest(conn, argv[1]) or observe.card(conn, argv[1], st)
        print(as_text(consult(conn, st, argv[1], c)))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
