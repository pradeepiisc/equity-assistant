"""
The evening run: 21:00 to 23:30, every 10 minutes, until the night's work is done (the owner's schedule, 19 Dec 2026 —
the channels' daily videos land in the evening). Each run does only what is still due:

  1 inputs     the session's prices and signals are in (the tick loads them after 18:15)
  2 videos     the followed channels' new uploads are found and processed in a detached worker (captions may come late:
               every run tries again)
  3 investors  tracked investors in the news (once a night)
  4 macro      dollar, crude, rupee, yields, gold, VIX, FII / DII (once a night); new knowledge notes → principles
  5 observe    a card per held / watched company and what changed since the last session (observe.snapshot; again when a
               video note named a company after the first snapshot)
  6 briefs     designs A and B (brain.py) once the inputs are in and the videos are done — or from 22:00 whatever is
               still processing; written again once, when videos finished after the first brief. One notification.
  6b local     the same two designs on the local model (A-local, B-local; stored, not shown) in a detached worker once
               the videos are done, then a blind judge (gpt-5.2) scores each against its cloud twin
  7 learning   the signal tags' outcomes (learn.outcomes), post-mortems of big movers every 10 sessions (learn.postmortems),
               every 5th brief day your ratings and notes distilled into lessons; milestones after 22 and 44 sessions
On a day without a session (weekend, holiday) only 2–4 run; the videos reach the notes and Monday's brief reads them.

    python -m tracker.agent.evening run [--force]    # what the LaunchAgent runs (scripts/evening_agent_schedule.sh)
    python -m tracker.agent.evening status
"""
from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, time as dtime

from ..config import ROOT, load_settings
from ..db import connect, kv_get, kv_set
from ..util import now_ist
from . import brain, external, knowledge, learn, macro, memory, observe

LOCK = ROOT / "data" / "tracker" / "agent" / "evening.lock"
OUT_DIR = ROOT / "data" / "tracker" / "agent"
WAIT_VIDEOS_UNTIL = dtime(22, 0)
LAST_RUN = dtime(23, 25)


def _log(msg: str) -> None:
    p = ROOT / "data" / "tracker" / "logs" / "agent.log"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(f"{now_ist():%Y-%m-%d %H:%M:%S} evening: {msg}\n")
    print(msg, flush=True)


def _session(conn) -> tuple[str | None, bool, bool]:
    """(latest session with signals, tonight is a session night, its prices and signals are in)."""
    from ..jobs import _expected_session
    sch = load_settings()["schedule"]
    now = now_ist()
    expected = _expected_session(now, sch["eod_after"]).isoformat()
    tech = conn.execute("SELECT MAX(d) FROM technicals").fetchone()[0]
    session_night = expected == now.date().isoformat() and not conn.execute(
        "SELECT 1 FROM trading_days WHERE d=? AND rows=0 GROUP BY d HAVING COUNT(*)=2", (expected,)).fetchone()
    return tech, session_night, session_night and tech == expected


def _notes_since(conn, stamp: str | None) -> int:
    if not stamp:
        return 0
    from . import external as ex
    ex.ensure(conn)
    return conn.execute("SELECT COUNT(*) FROM video_insights WHERE created_at>?", (stamp,)).fetchone()[0]


def run(force: bool = False) -> dict:
    from ..jobs import tick_lock
    settings = load_settings()
    now = now_ist()
    key = f"agent_evening:{now.date().isoformat()}"
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with tick_lock("evening", LOCK) as got:
        if not got:
            return {"skipped": "another evening run is going"}
        conn = connect()
        try:
            st = kv_get(conn, key) or {"steps": {}}
            if st.get("done") and not force:
                return {"skipped": "done for tonight"}
            out: dict = {}
            day, session_night, session_ready = _session(conn)
            out["session"] = day
            # 2 videos
            try:
                out["videos"] = external.discover(settings)
                out["videos"]["worker"] = external.start_worker()
            except Exception as exc:                        # noqa: BLE001
                out["videos"] = {"error": str(exc)[:200]}
            pending_videos = external.pending()
            # 3 investors, 4 macro: once a night
            for name, fn in (("investors", lambda: external.investor_news(conn, settings)),
                             ("macro", lambda: macro.fetch(conn)),
                             ("knowledge", lambda: knowledge.refresh(conn, settings))):
                if not st["steps"].get(name) or force:
                    try:
                        out[name] = fn()
                        st["steps"][name] = now.isoformat(timespec="seconds")
                    except Exception as exc:                # noqa: BLE001
                        out[name] = {"error": f"{exc.__class__.__name__}: {exc}"[:200]}
            # 5 observe, 6 briefs — only on a session night with the session's prices in
            if session_ready or force:
                obs_at = st["steps"].get("observe")
                if not obs_at or _notes_since(conn, obs_at) or force:
                    out["observe"] = observe.snapshot(conn, settings, day)
                    st["steps"]["observe"] = now_ist().isoformat(timespec="seconds")
                built = st.get("brief_at")
                waited = not pending_videos or now.time() >= WAIT_VIDEOS_UNTIL or force
                rebuild = built and st.get("rebuilds", 0) < 1 and _notes_since(conn, built) and not pending_videos
                if (not built and waited) or rebuild:
                    memory.ensure(conn)
                    res = []
                    for v in brain.variants(settings):
                        try:
                            r = brain.write(conn, settings, v, day)
                            res.append(r)
                            b = memory.briefs(conn, day)["variants"].get(v)
                            if b:
                                OUT_DIR.mkdir(parents=True, exist_ok=True)
                                (OUT_DIR / f"brief-{day}-{v}.md").write_text(brain.as_markdown(b["brief"]))
                        except Exception as exc:            # noqa: BLE001
                            res.append({"variant": v, "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                            traceback.print_exc()
                    out["briefs"] = res
                    ok = [r for r in res if "error" not in r]
                    if ok:
                        if rebuild:
                            st["rebuilds"] = st.get("rebuilds", 0) + 1
                        st["brief_at"] = now_ist().isoformat(timespec="seconds")
                        _notify(conn, day, ok, rebuild=bool(rebuild))
                # 6b the local-model twins, once the cloud briefs are out and the videos are done (one local model at a time)
                if st.get("brief_at") and not st.get("local_started") and not external.pending() and not external.worker_running() \
                        and brain.local_variants(settings) and (settings.get("agent") or {}).get("local", True):
                    out["local"] = brain.start_local(day)
                    st["local_started"] = now_ist().isoformat(timespec="seconds") if out["local"] else None
                # 7 learning: outcomes of past signal tags, post-mortems every 10 sessions, lessons
                for name, fn in (("outcomes", lambda: learn.outcomes(conn)), ("postmortems", lambda: learn.postmortems(conn, settings))):
                    if not st["steps"].get(name) or force:
                        try:
                            out[name] = fn()
                            st["steps"][name] = now_ist().isoformat(timespec="seconds")
                        except Exception as exc:            # noqa: BLE001
                            out[name] = {"error": f"{exc.__class__.__name__}: {exc}"[:200]}
                try:
                    days = conn.execute("SELECT COUNT(DISTINCT d) FROM agent_briefs WHERE status='published'").fetchone()[0]
                    if days and days % 5 == 0 and kv_get(conn, "agent_distilled_at_days") != days:
                        out["distill"] = memory.distill(conn, settings)
                        kv_set(conn, "agent_distilled_at_days", days)
                    out["milestone"] = memory.milestone_check(conn)
                except Exception as exc:                    # noqa: BLE001
                    out["learning"] = {"error": str(exc)[:200]}
            finished_videos = not external.pending()
            st["done"] = bool((finished_videos and (st.get("brief_at") or not session_night)) or now.time() >= LAST_RUN)
            st["last_run"] = now_ist().isoformat(timespec="seconds")
            kv_set(conn, key, st)
            conn.commit()
            out["done"] = st["done"]
            _log(json.dumps(out, default=str)[:1500])
            return out
        finally:
            conn.close()


def _notify(conn, day: str, results: list[dict], rebuild: bool) -> None:
    from ..alerts import notify_macos
    b = memory.briefs(conn, day)["variants"]
    first = b.get("A") or next(iter(b.values()), None)
    if not first:
        return
    br = first["brief"]
    names = ", ".join(s["sid"] for s in (br.get("stocks") or [])[:5])
    title = "Evening brief updated (new video notes)" if rebuild else "Evening brief ready"
    notify_macos(title, f"{br.get('headline', '')[:150]}\n{names}",
                 subtitle=f"{sum(r.get('stocks', 0) for r in results)} write-ups · Brief page")


def status() -> dict:
    conn = connect()
    try:
        key = f"agent_evening:{now_ist().date().isoformat()}"
        return {"tonight": kv_get(conn, key), "videos": external.video_status(), "macro_at": kv_get(conn, "macro_fetched_at")}
    finally:
        conn.close()


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.evening")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--force", action="store_true")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    print(json.dumps(run(a.force) if a.cmd == "run" else status(), indent=1, default=str, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
