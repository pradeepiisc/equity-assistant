"""
The story test, every trading day: after the evening prices, each held and watched company's bear / base / bull is
saved (scenario_history) and an event raised when

  • a trigger appears that was not there before — order inflow below revenue, commitments missed, margin falling
    (the back-test found these did not predict falls on their own, so they are flagged, not priced);
  • the price closes below the bear, or above the bull, set when the current estimate was made. The levels are
    anchored: because the base keeps today's valuation, today's levels move with the price, so a fall would drag the
    bear down with it — like a target you hold until the next results, the anchor changes only when the estimate does;
  • the estimate itself moves — next year's EPS 10% or more (new results, guidance, order book or a memo); the levels
    are re-anchored that day.

Held companies' bear breaks are high severity (pushed); the rest go to the inbox. No LLM: model.build per company.
"""
from __future__ import annotations

import json
import sqlite3

from .util import now_ist


def run(conn: sqlite3.Connection, settings: dict, day: str) -> dict:
    from . import model
    from .db import add_event

    rows = conn.execute("SELECT s.*, t.close, t.chg_pct, t.phase, t.dma200, t.dma40, t.d AS price_d FROM stocks s "
                        "JOIN technicals t USING(sid) WHERE (s.in_portfolio=1 OR s.in_watchlist=1) AND t.close IS NOT NULL").fetchall()
    out = {"saved": 0, "events": 0}
    ts = now_ist().isoformat(timespec="seconds")
    for s in rows:
        try:
            sc = model.build(conn, s, settings)["scenarios"]
        except Exception as exc:                 # one company's bad data must not stop the rest
            print(f"watch {s['sid']}: {exc.__class__.__name__}: {exc}")
            continue
        if not sc.get("available"):
            continue
        b = sc.get("pe_basis") or {}
        cur = {"close": s["close"], "bear": sc["bear"]["price"], "base": sc["base"]["price"], "bull": sc["bull"]["price"],
               "eps": sc["base"]["eps"], "fy": sc.get("fy")}
        kinds = list(b.get("trigger_kinds") or [])
        prev = conn.execute("SELECT * FROM scenario_history WHERE sid=? AND d < ? ORDER BY d DESC LIMIT 1", (s["sid"], day)).fetchone()
        moved = bool(prev and prev["eps"] and cur["eps"] and prev["fy"] == cur["fy"] and abs(cur["eps"] / prev["eps"] - 1) >= 0.10)
        new_anchor = prev is None or prev["fy"] != cur["fy"] or not prev["anchor_d"] or \
            (prev["eps"] and cur["eps"] and abs(cur["eps"] / prev["eps"] - 1) > 0.02)
        anchor_d = day if new_anchor else prev["anchor_d"]
        conn.execute("INSERT OR REPLACE INTO scenario_history(sid, d, close, bear, base, bull, base_pe, eps, fy, anchor_d, rule, "
                     "triggers) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (s["sid"], day, cur["close"], cur["bear"], cur["base"], cur["bull"], sc["base"]["pe"], cur["eps"], cur["fy"],
                      anchor_d, b.get("rule"), json.dumps({"kinds": kinds, "text": b.get("triggers") or []})))
        out["saved"] += 1
        if prev is None:
            continue                             # the first snapshot sets the baseline
        held = bool(s["in_portfolio"])
        name = s["name"] or s["sid"]
        found = []
        pk = set((json.loads(prev["triggers"] or "{}") or {}).get("kinds") or [])
        new = [w for k, w in zip(kinds, b.get("triggers") or []) if k not in pk]
        if new:
            found.append(("story_trigger", "medium", f"{name}: " + "; ".join(new),
                          "A trigger the story test watches has appeared. The back-test found triggers alone did not predict "
                          "falls; check the latest results and order flow."))
        if moved:
            found.append(("estimate_change", "medium" if held else "low",
                          f"{name}: {cur['fy']} EPS estimate {cur['eps'] / prev['eps'] - 1:+.0%} to ₹{cur['eps']:,.2f}",
                          f"New levels: bear ₹{cur['bear']:,.0f} · base ₹{cur['base']:,.0f} · bull ₹{cur['bull']:,.0f}. "
                          f"{b.get('rule') or ''}"))
        elif not new_anchor:
            a = conn.execute("SELECT * FROM scenario_history WHERE sid=? AND d=?", (s["sid"], anchor_d)).fetchone()
            if a and a["bear"] and cur["close"] < a["bear"] <= prev["close"]:
                found.append(("below_bear", "high" if held else "medium",
                              f"{name} closed at ₹{cur['close']:,.0f}, below its bear case ₹{a['bear']:,.0f}",
                              f"Levels set {anchor_d} with the current estimate: base ₹{a['base']:,.0f}, bull ₹{a['bull']:,.0f} "
                              f"on {cur['fy']} EPS. About 1 in 5 outcomes fell below the bear in the back-test."))
            if a and a["bull"] and cur["close"] > a["bull"] >= prev["close"]:
                found.append(("above_bull", "medium" if held else "low",
                              f"{name} closed at ₹{cur['close']:,.0f}, above its bull case ₹{a['bull']:,.0f}",
                              f"Levels set {anchor_d}: base ₹{a['base']:,.0f} on {cur['fy']} EPS — the market is pricing more "
                              "than the bull case."))
        for typ, sev, title, detail in found:
            if add_event(conn, sid=s["sid"], ts=ts, kind="valuation", type=typ, severity=sev, title=title, detail=detail,
                         source="tracker", dedupe=f"watch:{s['sid']}:{typ}:{day}", data={"day": day, **cur}):
                out["events"] += 1
    return out
