"""
Evening agent API (mounted under /api/t): the briefs (both designs), your ratings and lessons, a video link to process,
the observation card of one company, today's changes, the market tool and the forward-test scorecard.
"""
from __future__ import annotations

import threading

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .config import load_settings
from .db import connect

router = APIRouter()


class Feedback(BaseModel):
    brief_id: int
    sid: str | None = None
    rating: str
    note: str = ""


class Lesson(BaseModel):
    text: str
    sid: str | None = None


class Video(BaseModel):
    url: str


class Rate(BaseModel):
    rating: str


@router.get("/agent/brief")
def brief(d: str | None = None, shadow: bool = False):
    """The briefs of a day; `shadow` adds the local-model twins (A-local, B-local)."""
    from .agent import memory
    conn = connect()
    try:
        out = memory.briefs(conn, d, shadow=shadow)
        out["scorecard"] = memory.scorecard(conn)
        return out
    finally:
        conn.close()


@router.post("/events/{event_id}/rate")
def rate_event(event_id: int, r: Rate):
    from .agent import memory
    conn = connect()
    try:
        return memory.rate_event(conn, event_id, r.rating)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        conn.close()


@router.get("/agent/learning")
def learning(h: int = 10):
    """What the agent is learning: signal tags vs the price, post-mortems and data gaps, your source ratings, the
    local-model judge."""
    from .agent import learn, memory
    conn = connect()
    try:
        pms = learn.recent(conn, 40)
        return {"signals": learn.signal_stats(conn, h), "postmortems": pms,
                "data_gaps": [{"sid": p["sid"], "d_to": p["d_to"], "gap": p["data_gap"]} for p in pms if p.get("data_gap")],
                "sources": memory.source_usefulness(conn),
                "judgements": [dict(r) for r in conn.execute("SELECT d, pair, scores, winner, reason FROM agent_judgements "
                                                             "ORDER BY id DESC LIMIT 20")]}
    finally:
        conn.close()


@router.get("/agent/philosophy/{sid}")
def philosophy(sid: str):
    from .agent import knowledge, observe
    from .identity import canonical
    conn = connect()
    try:
        sid = canonical(conn, sid)
        c = observe.latest(conn, sid) or observe.card(conn, sid, load_settings())
        if c is None:
            raise HTTPException(404, f"{sid} is not tracked")
        return {**knowledge.consult(conn, load_settings(), sid, c), "core": knowledge.core(conn),
                "n_principles": knowledge.count(conn)}
    finally:
        conn.close()


@router.post("/agent/feedback")
def feedback(f: Feedback):
    from .agent import memory
    conn = connect()
    try:
        return memory.feedback(conn, f.brief_id, f.sid, f.rating, f.note)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    finally:
        conn.close()


@router.get("/agent/memory")
def memory_list():
    from .agent import memory
    conn = connect()
    try:
        return {"rows": memory.memory_list(conn)}
    finally:
        conn.close()


@router.post("/agent/memory")
def add_lesson(l: Lesson):
    from .agent import memory
    if not l.text.strip():
        raise HTTPException(400, "empty lesson")
    conn = connect()
    try:
        return {"id": memory.lesson(conn, l.text, l.sid or "general", "user")}
    finally:
        conn.close()


@router.post("/agent/memory/{mid}/forget")
def forget(mid: int):
    from .agent import memory
    conn = connect()
    try:
        memory.forget(conn, mid)
        return {"ok": True}
    finally:
        conn.close()


@router.post("/agent/video")
def video(v: Video):
    from .agent import external
    res = external.add_url(v.url)
    if not res["added"]:
        raise HTTPException(400, "no new YouTube link found (already processed, or not a video link)")
    return res


@router.get("/agent/videos")
def videos():
    from .agent import external
    conn = connect()
    try:
        return {**external.video_status(), "insights": external.recent_insights(conn, 7)}
    finally:
        conn.close()


@router.get("/agent/observe/{sid}")
def observe_card(sid: str, fresh: bool = False):
    from .agent import observe
    from .identity import canonical
    conn = connect()
    try:
        sid = canonical(conn, sid)
        c = None if fresh else observe.latest(conn, sid)
        if c is None:
            c = observe.card(conn, sid, load_settings())
        if c is None:
            raise HTTPException(404, f"{sid} is not tracked")
        hist = [{"d": r["d"], "level": r["level"], "kind": r["kind"], "text": r["text"]} for r in conn.execute(
            "SELECT d, level, kind, text FROM obs_changes WHERE sid=? ORDER BY d DESC, score DESC LIMIT 60", (sid,))]
        c["history"] = hist
        return c
    finally:
        conn.close()


@router.get("/agent/changes")
def changes(d: str | None = None):
    from .agent import observe
    conn = connect()
    try:
        return observe.changes(conn, d)
    finally:
        conn.close()


@router.get("/agent/market")
def market():
    from .agent import external, macro
    conn = connect()
    try:
        s = macro.summary(conn)
        s["videos"] = external.recent_insights(conn, 3)
        s["investor_news"] = [dict(r) for r in conn.execute(
            "SELECT sid, d, title, detail, url FROM events WHERE type='investor_news' ORDER BY ts DESC LIMIT 15")]
        return s
    finally:
        conn.close()


_running = {"on": False}


@router.post("/agent/run")
def run_now():
    """The evening run now (forced), in the background: videos, investors, macro, observations, both briefs."""
    from .agent import evening
    if _running["on"]:
        return {"started": False, "running": True}

    def go():
        _running["on"] = True
        try:
            evening.run(force=True)
        finally:
            _running["on"] = False
    threading.Thread(target=go, name="agent-evening", daemon=True).start()
    return {"started": True}


@router.get("/agent/status")
def status():
    from .agent import evening
    return {**evening.status(), "running": _running["on"]}
