"""
Price zones API (mounted under /api/t) for the Zones page: every held and watched stock's latest reading today —
zone, signals, the back-test's rule and the AI verdict — the market's move, today's intraday path of one stock, the
back-test's evidence, and a run-now button. Reads only; the run is zones_job (jobs.py).
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException

from . import jobs, zones
from .config import load_settings
from .db import connect, kv_get
from .util import now_ist

router = APIRouter()
_run_lock = threading.Lock()

FLAGS = (("panic", "Panic low"), ("blowoff", "Blow-off"), ("after_blowoff", "Day after a blow-off"),
         ("after_bull", "Falling from the bull zone"), ("market_selloff", "Market sell-off"))


def _row(r) -> dict:
    data = json.loads(r["data"] or "{}")
    sig = data.get("signals") or {}
    lv = data.get("levels") or {}
    rl = json.loads(r["rule"]) if r["rule"] else None
    ai = json.loads(r["ai"]) if r["ai"] else None
    nw = data.get("news") or {}
    th = data.get("thesis") or {}
    flags = [lab for k, lab in FLAGS if sig.get(k)]
    breaks = {int(k): v for k, v in (sig.get("breaks") or {}).items()}
    flags += [f"{k}-day average broken" for k in (200, 100, 50) if (breaks.get(k) or {}).get("broke")]
    pct = lambda v: round(v * 100, 2) if v is not None else None              # noqa: E731
    return {
        "sid": r["sid"], "name": r["name"], "sym": r["nse_symbol"] or r["bse_code"] or r["sid"], "held": bool(r["in_portfolio"]),
        "sme": bool(r["is_sme"]), "ts": r["ts"], "price": r["price"], "day_pct": pct(sig.get("day")), "prev": sig.get("prev"),
        "low": sig.get("low"), "high": sig.get("high"), "low_pct": pct(sig.get("low_chg")), "clv": sig.get("clv"),
        "vol_pace": sig.get("vol_pace"), "readings": sig.get("readings"), "market_pct": sig.get("market_pct"),
        "zone": r["zone"], "nearest": sig.get("nearest"), "dist": {k: pct(v) for k, v in (sig.get("dist") or {}).items()},
        "levels": {k: lv.get(k) for k in ("bear", "base", "bull", "anchor_d", "fy", "eps")} if lv else None,
        "breaks": {k: {"level": v.get("level"), "dist": pct(v.get("dist")), "broke": v.get("broke")} for k, v in breaks.items()},
        "ext50": pct(sig.get("ext50")), "run20": pct(sig.get("run20")), "flags": flags,
        "situation": (rl or {}).get("situation"), "situation_text": zones.SITUATION.get((rl or {}).get("situation") or "", ""),
        "side": (rl or {}).get("side"),
        "rule": {"verdict": rl["verdict"], "why": rl["why"], "act": rl.get("act"), "evidence": zones.evidence(rl.get("evidence") or [])}
        if rl else None,
        "ai": {k: ai.get(k) for k in ("verdict", "headline", "reasons", "risks", "plan", "recheck", "confidence", "agrees_with_rule",
                                      "override", "dropped", "ts", "model")} if ai else None,
        "verdict": r["verdict"],
        "news_today": [i["title"] for i in nw.get("items") or [] if i.get("today")][:4],
        "results_recent": nw.get("results_recent"),
        "thesis": {"intact": th.get("intact"), "flags": th.get("flags") or [], "positives": th.get("positives") or []} if th else None,
    }


@router.get("/zones")
def zones_list(scope: str = "active"):
    conn = connect()
    try:
        settings = load_settings()
        c = zones.cfg(settings)
        day = conn.execute("SELECT MAX(d) FROM zone_signals").fetchone()[0]
        rows = []
        if day:
            for r in conn.execute("SELECT z.*, s.name, s.nse_symbol, s.bse_code, s.is_sme, s.in_portfolio, s.in_watchlist FROM "
                                  "zone_signals z JOIN stocks s USING(sid) WHERE z.d=? AND (s.in_portfolio=1 OR s.in_watchlist=1)",
                                  (day,)):
                try:
                    rows.append(_row(r))
                except (ValueError, TypeError, KeyError) as exc:
                    rows.append({"sid": r["sid"], "name": r["name"], "error": str(exc)})
        counts = {"active": sum(1 for x in rows if x.get("side") in ("up", "down") or x.get("zone")),
                  "held": sum(1 for x in rows if x.get("held")), "watch": sum(1 for x in rows if not x.get("held")), "all": len(rows)}
        if scope == "active":
            rows = [x for x in rows if x.get("side") in ("up", "down") or x.get("zone")]
        elif scope == "held":
            rows = [x for x in rows if x.get("held")]
        elif scope == "watch":
            rows = [x for x in rows if not x.get("held")]
        now = now_ist()
        fetched = kv_get(conn, "live_fetched_at")
        nxt = None
        if fetched:
            f = datetime.fromisoformat(fetched)
            nxt = (f + timedelta(minutes=int(c.get("every_min", 15)))).isoformat(timespec="minutes")
        return {"day": day, "today": now.date().isoformat(), "rows": rows, "counts": counts,
                "market": kv_get(conn, "live_market") or {}, "fetched_at": fetched, "next_at": nxt,
                "open": _market_open(now, settings), "phase": zones.phase(now, settings), "closing_call": c.get("closing_call", "15:10"),
                "band_pct": c.get("band_pct", 5), "every_min": c.get("every_min", 15), "breadth": zones.breadth(conn),
                "ai_today": kv_get(conn, f"zones_ai:{now.date().isoformat()}") or 0, "ai_cap": c.get("llm_per_day", 80),
                "ai_waiting": kv_get(conn, "zones_ai_waiting") or 0, "running": _run_lock.locked()}
    finally:
        conn.close()


def _market_open(now, settings) -> bool:
    from .live import market_open
    try:
        return market_open(now, settings)
    except Exception:
        return False


@router.get("/zones/{sid}/path")
def zone_path(sid: str):
    conn = connect()
    try:
        day = conn.execute("SELECT MAX(d) FROM live_quotes WHERE sid=?", (sid,)).fetchone()[0]
        if not day:
            raise HTTPException(404, "no readings")
        pts = [{"t": r["ts"][11:16], "p": r["ltp"]} for r in conn.execute("SELECT ts, ltp FROM live_quotes WHERE sid=? AND d=? "
                                                                          "ORDER BY ts", (sid, day))]
        return {"sid": sid, "day": day, "points": pts}
    finally:
        conn.close()


@router.get("/zones/evidence")
def zone_evidence():
    st = zones.stats()
    keys = ["break_top", "break_low", "weak_close", "weak_close_own", "break_mkt_selloff", "panic_recovered", "panic_at_low",
            "panic_mkt_selloff", "bear_touch", "base_touch", "bull_touch", "blowoff", "blowoff_next_down", "blowoff_results"]
    return {"built": st.get("built"), "period": st.get("period"), "universe": st.get("universe"),
            "lines": [{"key": k, "line": st[k]["line"], "n": st[k]["n"]} for k in keys if isinstance(st.get(k), dict)],
            "report": f"data/tracker/evals/zones-backtest-{st.get('built')}.md" if st.get("built") else None}


@router.get("/zones/report")
def zone_report():
    """The latest back-test report (data/tracker/evals/zones-backtest-<date>.md)."""
    from .config import TRACKER_DIR
    files = sorted((TRACKER_DIR / "evals").glob("zones-backtest-*.md"))
    if not files:
        raise HTTPException(404, "no back-test report yet — run python -m tracker zones-backtest")
    return {"name": files[-1].name, "content": files[-1].read_text(errors="replace")}


@router.post("/zones/run")
def zone_run():
    """Re-evaluate now (and read prices when the market is open), in the background."""
    holder = jobs.lock_holder()
    if holder:
        return {"started": False, "running": f"a tick ({holder.get('source', '?')})"}
    if not _run_lock.acquire(blocking=False):
        return {"started": False, "running": "zones"}

    def go():
        try:
            with jobs.tick_lock("zones") as got:        # never beside a tick: one reading, one set of AI calls
                if got:
                    jobs.zones_job(force=True)
        finally:
            _run_lock.release()
    threading.Thread(target=go, daemon=True).start()
    return {"started": True}
