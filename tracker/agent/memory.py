"""
What the agent keeps between evenings: the briefs, your ratings and lessons, and the forward-test scorecard.

  agent_briefs     one row per evening and design (A / B): the brief, cost, time, lines kept / dropped by the number check
  agent_feedback   your rating of a brief's line for a stock: useful · not useful · wrong · missed (something it should
                   have said), with a note
  agent_memory     lessons: yours verbatim ("ignore ESOP allotments", "for SMEs look at cash flow first"), and every 5th
                   session a distilled list (gpt-4.1 over your ratings and notes, at most 15 lines). Both designs read
                   them in every prompt — that is how the agent learns from you
Scorecard (the forward test: 22, then 44 sessions; `milestone` writes data/tracker/agent/milestone-N.md and notifies):
  useful share of rated lines, wrong share, lines dropped for figures the agent wasn't given, ₹ and minutes per brief,
  and coverage — of the held / watched stocks that moved 10%+ either way over the next 5 sessions, how many the brief
  had already written about that evening.

    python -m tracker.agent.memory lesson "text" [--sid SID]
    python -m tracker.agent.memory scorecard
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date, timedelta

from ..db import kv_get, kv_set
from ..util import now_ist

DDL = [
    """CREATE TABLE IF NOT EXISTS agent_briefs (id INTEGER PRIMARY KEY AUTOINCREMENT, d TEXT NOT NULL, variant TEXT NOT NULL,
        created_at TEXT, status TEXT, data TEXT, cost_inr REAL, secs REAL, kept INTEGER, dropped INTEGER, sig TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_agent_briefs ON agent_briefs(d, variant)",
    """CREATE TABLE IF NOT EXISTS agent_feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, brief_id INTEGER,
        variant TEXT, d TEXT, sid TEXT, rating TEXT NOT NULL, note TEXT)""",
    """CREATE TABLE IF NOT EXISTS agent_memory (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, scope TEXT NOT NULL,
        text TEXT NOT NULL, source TEXT NOT NULL, active INTEGER DEFAULT 1)""",
    """CREATE TABLE IF NOT EXISTS agent_judgements (id INTEGER PRIMARY KEY AUTOINCREMENT, d TEXT, cloud_id INTEGER, local_id INTEGER,
        pair TEXT, scores TEXT, winner TEXT, reason TEXT, created_at TEXT, cost_inr REAL)""",
    """CREATE TABLE IF NOT EXISTS event_ratings (event_id INTEGER PRIMARY KEY, rating TEXT NOT NULL, kind TEXT, type TEXT,
        sid TEXT, created_at TEXT)""",
]
RATINGS = ("useful", "not_useful", "wrong", "missed")
MILESTONES = (22, 44)
MOVE = 0.10
MILESTONE_DIR = "data/tracker/agent"


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)


# ── briefs ──────────────────────────────────────────────────────────────────

def save_brief(conn, d: str, variant: str, data: dict, cost: float, secs: float, kept: int, dropped: int, sig: str,
               status: str = "published") -> int:
    """`status`: published (shown) or shadow (the local-model twins: stored, scored, judged, not shown)."""
    ensure(conn)
    conn.execute("UPDATE agent_briefs SET status='superseded' WHERE d=? AND variant=? AND status IN ('published','shadow')",
                 (d, variant))
    cur = conn.execute("INSERT INTO agent_briefs(d, variant, created_at, status, data, cost_inr, secs, kept, dropped, sig) "
                       "VALUES(?,?,?,?,?,?,?,?,?,?)", (d, variant, now_ist().isoformat(timespec="seconds"), status,
                                                       json.dumps(data, ensure_ascii=False, default=str), round(cost, 2),
                                                       round(secs, 1), kept, dropped, sig))
    conn.commit()
    return cur.lastrowid


def briefs(conn, d: str | None = None, shadow: bool = False) -> dict:
    ensure(conn)
    st = "('published','shadow')" if shadow else "('published')"
    d = d or conn.execute(f"SELECT MAX(d) FROM agent_briefs WHERE status IN {st}").fetchone()[0]
    out = {"d": d, "variants": {}, "days": [r[0] for r in conn.execute(
        f"SELECT DISTINCT d FROM agent_briefs WHERE status IN {st} ORDER BY d DESC LIMIT 60")]}
    if not d:
        return out
    for r in conn.execute(f"SELECT * FROM agent_briefs WHERE d=? AND status IN {st} ORDER BY id", (d,)):
        fb = {}
        for f in conn.execute("SELECT sid, rating, note FROM agent_feedback WHERE brief_id=? ORDER BY id", (r["id"],)):
            fb[f["sid"] or "_"] = {"rating": f["rating"], "note": f["note"]}
        out["variants"][r["variant"]] = {"id": r["id"], "created_at": r["created_at"], "cost_inr": r["cost_inr"], "secs": r["secs"],
                                         "kept": r["kept"], "dropped": r["dropped"], "brief": json.loads(r["data"]), "feedback": fb}
    return out


# ── feedback and lessons ────────────────────────────────────────────────────

def feedback(conn, brief_id: int, sid: str | None, rating: str, note: str = "") -> dict:
    ensure(conn)
    if rating not in RATINGS:
        raise ValueError(f"rating must be one of {RATINGS}")
    b = conn.execute("SELECT d, variant FROM agent_briefs WHERE id=?", (brief_id,)).fetchone()
    if not b:
        raise ValueError(f"no brief {brief_id}")
    conn.execute("DELETE FROM agent_feedback WHERE brief_id=? AND COALESCE(sid,'')=COALESCE(?,'')", (brief_id, sid))
    conn.execute("INSERT INTO agent_feedback(created_at, brief_id, variant, d, sid, rating, note) VALUES(?,?,?,?,?,?,?)",
                 (now_ist().isoformat(timespec="seconds"), brief_id, b["variant"], b["d"], sid, rating, (note or "")[:1000]))
    if note and rating in ("wrong", "missed", "not_useful"):
        lesson(conn, f"[{rating} on {sid or 'the brief'} {b['d']}] {note}", scope=sid or "general", source="feedback")
    conn.commit()
    return {"ok": True}


def lesson(conn, text: str, scope: str = "general", source: str = "user") -> int:
    ensure(conn)
    cur = conn.execute("INSERT INTO agent_memory(created_at, scope, text, source) VALUES(?,?,?,?)",
                       (now_ist().isoformat(timespec="seconds"), scope or "general", text.strip()[:1000], source))
    conn.commit()
    return cur.lastrowid


def lessons(conn, sid: str | None = None, limit: int = 25) -> list[str]:
    """The owner's lessons for a prompt: distilled ones, then the latest verbatim ones, then this stock's."""
    ensure(conn)
    rows = conn.execute("SELECT text, source FROM agent_memory WHERE active=1 AND scope='general' "
                        "ORDER BY (source='distilled') DESC, id DESC LIMIT ?", (limit,)).fetchall()
    out = [r["text"] for r in rows]
    if sid:
        out += [f"({sid}) " + r["text"] for r in conn.execute("SELECT text FROM agent_memory WHERE active=1 AND scope=? "
                                                              "ORDER BY id DESC LIMIT 8", (sid,))]
    return out


def memory_list(conn) -> list[dict]:
    ensure(conn)
    return [dict(r) for r in conn.execute("SELECT * FROM agent_memory WHERE active=1 ORDER BY id DESC LIMIT 200")]


def forget(conn, mid: int) -> None:
    ensure(conn)
    conn.execute("UPDATE agent_memory SET active=0 WHERE id=?", (mid,))
    conn.commit()


DISTILL = """You keep the working notes of an investing assistant. Below are its owner's lessons and ratings of past
evening briefs (what was useful, what was wrong, what was missed). Rewrite them as at most 15 short, concrete
instructions the assistant must follow when it writes the next brief — the owner's preferences about what to observe,
how to phrase it, what to leave out, which data to distrust. Keep the owner's own words where you can. No new ideas.
Return JSON {{"lessons": ["..."]}}.

{items}"""


def distill(conn, settings: dict) -> dict:
    from ..extract import llm_json
    ensure(conn)
    items = [f"- lesson ({r['scope']}): {r['text']}" for r in conn.execute(
        "SELECT scope, text FROM agent_memory WHERE active=1 AND source IN ('user','feedback') ORDER BY id DESC LIMIT 120")]
    items += [f"- rating {r['rating']} ({r['variant']}, {r['sid'] or 'brief'}, {r['d']}): {r['note'] or ''}" for r in conn.execute(
        "SELECT * FROM agent_feedback ORDER BY id DESC LIMIT 150")]
    if len(items) < 3:
        return {"distilled": 0}
    data = llm_json(conn, settings, DISTILL.format(items="\n".join(items)), purpose="agent_distill", sid=None, max_tokens=1200)
    new = [x for x in (data.get("lessons") or []) if isinstance(x, str) and x.strip()][:15]
    if new:
        conn.execute("UPDATE agent_memory SET active=0 WHERE source='distilled'")
        for x in new:
            lesson(conn, x, "general", "distilled")
    return {"distilled": len(new)}


# ── your ratings of events (any alert, not only the brief) ───────────────────

def rate_event(conn, event_id: int, rating: str) -> dict:
    ensure(conn)
    if rating not in ("useful", "noise", "clear"):
        raise ValueError("rating must be useful | noise | clear")
    if rating == "clear":
        conn.execute("DELETE FROM event_ratings WHERE event_id=?", (event_id,))
    else:
        e = conn.execute("SELECT kind, type, sid FROM events WHERE id=?", (event_id,)).fetchone()
        if not e:
            raise ValueError(f"no event {event_id}")
        conn.execute("INSERT OR REPLACE INTO event_ratings VALUES(?,?,?,?,?,?)",
                     (event_id, rating, e["kind"], e["type"], e["sid"], now_ist().isoformat(timespec="seconds")))
    conn.commit()
    return {"ok": True}


def source_usefulness(conn) -> dict[str, dict]:
    """{event type: {useful, noise}} from your ratings — the agent reads it, and it shows which feeds to trim."""
    ensure(conn)
    out: dict[str, dict] = {}
    for r in conn.execute("SELECT type, rating, COUNT(*) n FROM event_ratings GROUP BY type, rating"):
        out.setdefault(r["type"], {"useful": 0, "noise": 0})[r["rating"]] = r["n"]
    return dict(sorted(out.items(), key=lambda kv: -(kv[1]["useful"] + kv[1]["noise"])))


def event_ratings(conn, ids: list[int]) -> dict[int, str]:
    ensure(conn)
    if not ids:
        return {}
    return {r[0]: r[1] for r in conn.execute(f"SELECT event_id, rating FROM event_ratings WHERE event_id IN ({','.join('?' * len(ids))})", ids)}


# ── the scorecard ───────────────────────────────────────────────────────────

def _code(conn, sid: str):
    r = conn.execute("SELECT price_exch, nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
    if not r:
        return None, None
    return r["price_exch"], (r["nse_symbol"] if r["price_exch"] == "NSE" else r["bse_code"])


def movers_after(conn, d: str, sessions: int = 5) -> dict[str, float] | None:
    """Held / watched stocks whose close moved MOVE+ between `d` and `sessions` sessions later (None: not yet known)."""
    days = [r[0] for r in conn.execute("SELECT DISTINCT d FROM prices WHERE exch='NSE' AND d>=? ORDER BY d LIMIT ?",
                                       (d, sessions + 1))]
    if len(days) < sessions + 1 or days[0] != d:
        return None
    end = days[-1]
    out = {}
    for s in conn.execute("SELECT sid FROM stocks WHERE in_portfolio=1 OR in_watchlist=1"):
        ex, code = _code(conn, s["sid"])
        if not code:
            continue
        a = conn.execute("SELECT close FROM prices WHERE exch=? AND code=? AND d=?", (ex, code, d)).fetchone()
        b = conn.execute("SELECT close FROM prices WHERE exch=? AND code=? AND d=?", (ex, code, end)).fetchone()
        if a and b and a[0] and abs(b[0] / a[0] - 1) >= MOVE:
            out[s["sid"]] = round(b[0] / a[0] - 1, 3)
    return out


def scorecard(conn) -> dict:
    ensure(conn)
    out: dict = {"variants": {}, "milestones": list(MILESTONES)}
    for v in [r[0] for r in conn.execute("SELECT DISTINCT variant FROM agent_briefs ORDER BY variant")]:
        rows = conn.execute("SELECT * FROM agent_briefs WHERE variant=? AND status IN ('published','shadow') ORDER BY d", (v,)).fetchall()
        fb = conn.execute("SELECT rating, COUNT(*) n FROM agent_feedback WHERE variant=? GROUP BY rating", (v,)).fetchall()
        rated = {r["rating"]: r["n"] for r in fb}
        n_rated = sum(rated.get(k, 0) for k in ("useful", "not_useful", "wrong"))
        cov_hit = cov_all = 0
        for r in rows:
            mv = movers_after(conn, r["d"])
            if mv is None:
                continue
            mentioned = {s.get("sid") for s in (json.loads(r["data"]).get("stocks") or [])}
            cov_all += len(mv)
            cov_hit += len(set(mv) & mentioned)
        kept, dropped = sum(r["kept"] or 0 for r in rows), sum(r["dropped"] or 0 for r in rows)
        out["variants"][v] = {
            "sessions": len({r["d"] for r in rows}), "stocks_covered": sum(len(json.loads(r["data"]).get("stocks") or []) for r in rows),
            "ratings": rated, "useful_pct": round(rated.get("useful", 0) / n_rated * 100) if n_rated else None,
            "wrong_pct": round(rated.get("wrong", 0) / n_rated * 100) if n_rated else None, "missed": rated.get("missed", 0),
            "dropped_pct": round(dropped / (kept + dropped) * 100, 1) if kept + dropped else None,
            "cost_inr_avg": round(sum(r["cost_inr"] or 0 for r in rows) / len(rows), 1) if rows else None,
            "minutes_avg": round(sum(r["secs"] or 0 for r in rows) / len(rows) / 60, 1) if rows else None,
            "coverage_pct": round(cov_hit / cov_all * 100) if cov_all else None, "big_moves_seen": cov_all,
            "shadow": bool(rows and rows[-1]["status"] == "shadow"),
        }
        if v.endswith("-local"):
            js = conn.execute("SELECT scores, winner FROM agent_judgements WHERE pair=?", (f"{v.split('-')[0]} vs {v}",)).fetchall()
            if js:
                def avg(name):
                    vals = [sum((json.loads(j["scores"]).get(name) or {}).values()) / 4 for j in js
                            if (json.loads(j["scores"]).get(name) or {})]
                    return round(sum(vals) / len(vals), 2) if vals else None
                out["variants"][v].update(judge_local=avg(v), judge_cloud=avg(v.split("-")[0]), judged=len(js),
                                          local_wins=sum(1 for j in js if j["winner"] == v),
                                          ties=sum(1 for j in js if j["winner"] == "tie"))
    out["sessions"] = max((x["sessions"] for k, x in out["variants"].items() if not k.endswith("-local")), default=0)
    try:
        from .learn import signal_stats
        out["signals"] = signal_stats(conn)
    except Exception:                                        # noqa: BLE001 — no outcomes yet
        out["signals"] = None
    return out


def milestone_check(conn) -> dict | None:
    """After session 22 and 44 of the forward test: a report and a notification, once each."""
    sc = scorecard(conn)
    done = set(kv_get(conn, "agent_milestones_done") or [])
    for m in MILESTONES:
        if sc["sessions"] >= m and m not in done:
            from pathlib import Path
            from ..config import ROOT
            p = ROOT / MILESTONE_DIR / f"milestone-{m}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            lines = [f"# Evening agent — forward test, {m} sessions ({now_ist().date()})", "",
                     "| | " + " | ".join(f"Design {v}" for v in sc["variants"]) + " |",
                     "|---|" + "---|" * len(sc["variants"])]
            keys = [("useful_pct", "Useful (% of rated lines)"), ("wrong_pct", "Wrong (%)"), ("missed", "Missed (count)"),
                    ("dropped_pct", "Lines dropped by the number check (%)"), ("coverage_pct", "Big moves written about beforehand (%)"),
                    ("big_moves_seen", "Big moves (10%+ in 5 sessions)"), ("cost_inr_avg", "₹ per brief"),
                    ("minutes_avg", "Minutes per brief"), ("stocks_covered", "Stock write-ups"),
                    ("judge_local", "Judge score, local model (1–5)"), ("judge_cloud", "Judge score, its cloud twin (1–5)"),
                    ("local_wins", "Local model won (nights)")]
            for k, label in keys:
                lines.append(f"| {label} | " + " | ".join(str(x.get(k)) for x in sc["variants"].values()) + " |")
            lines += ["", "Decide with the owner which design stays (`agent.variants` in tracker.yaml); the other stops."]
            p.write_text("\n".join(lines) + "\n")
            from ..alerts import notify_macos
            notify_macos("Evening agent: forward-test milestone", f"{m} sessions done — {p.name} is ready to compare the designs")
            kv_set(conn, "agent_milestones_done", sorted(done | {m}))
            conn.commit()
            return {"milestone": m, "report": str(p)}
    return None


def _main(argv: list[str]) -> int:
    import argparse
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.memory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("lesson")
    l.add_argument("text")
    l.add_argument("--sid")
    sub.add_parser("scorecard")
    sub.add_parser("list")
    a = ap.parse_args(argv)
    conn = connect()
    if a.cmd == "lesson":
        print(lesson(conn, a.text, a.sid or "general"))
    elif a.cmd == "list":
        for m in memory_list(conn):
            print(f"{m['id']:4d} [{m['scope']}/{m['source']}] {m['text']}")
    else:
        print(json.dumps(scorecard(conn), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
