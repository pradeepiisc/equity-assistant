"""
The agent's tools. Each one returns a compact JSON-able dict from what the tracker already holds (no model inside a
tool, except the philosophy consultant, cached per company); `call(name, args)` runs one and keeps its output, so the brain can check that every figure it writes came from
a tool. Design B is handed these as functions; design A calls them in a fixed order.

  observation_card(sid)   the L1–L4 card (observe.py) and today's changes
  price_action(sid)       the last 60 sessions: returns, distance from the 20 / 50 / 200-day averages, 52-week range,
                          volume against its 20-day average, the price zone and the Tomorrow list's call
  fundamentals(sid)       last 6 quarters, guidance vs delivery (commitments kept / missed / open), the story check
                          (thesis: intact / weakening / broken and why), the company view's triggers and risks
  valuation(sid)          trailing / forward P/E, bear / base / bull, EPS revision, the valuation memo's one line
  external_info(sid)      your notes and video notes (90 days), news headlines (last 3 days, fetched now), insider and
                          investor moves, policy cards naming it
  market_context()        dollar index, crude, rupee, US yields, gold, VIX, FII / DII, breadth, sectors, policy
  portfolio()             your biggest positions, sector weights, and today's biggest changes across the book
  philosophy(sid)         the philosophy consultant (knowledge.py): which of the owner's own principles the company meets,
                          breaks or can't be judged on, by lens, with the note each comes from
  owner_feedback(sid?)    your lessons, recent ratings and which alert sources you found useful
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta

from . import memory, observe

MAX_CHARS = 6000


def compact(x) -> str:
    """A tool answer as short text for the model: no empty fields, no links, rounded numbers (each turn resends it)."""
    empty = (None, "", [], {})

    def clean(v):
        if isinstance(v, dict):
            out = {k: clean(w) for k, w in v.items() if k not in ("url", "path", "source_url")}
            return {k: w for k, w in out.items() if w not in empty}
        if isinstance(v, list):
            return [w for w in (clean(x) for x in v) if w not in empty]
        if isinstance(v, float):
            return round(v, 2)
        return v
    if isinstance(x, str):
        return x
    if isinstance(x, dict) and set(x) == {"text"}:
        return x["text"]
    return json.dumps(clean(x), ensure_ascii=False, default=str, separators=(",", ":"))


def _trim(x, n: int = MAX_CHARS):
    s = json.dumps(x, ensure_ascii=False, default=str)
    if len(s) <= n:
        return x
    return {"truncated": True, "json": s[:n]}


class Toolbox:
    def __init__(self, conn: sqlite3.Connection, settings: dict, day: str | None = None, backend=None):
        self.conn, self.settings, self.backend = conn, settings, backend    # backend: the local model's, for the consultant
        self.ctx = observe.Ctx(conn, settings, day)
        self.day = self.ctx.day
        self.log: list[dict] = []                 # every call and its output (the number check reads them)
        self._cards: dict[str, dict] = {}

    # ── helpers ──
    def _card(self, sid: str) -> dict | None:
        if sid not in self._cards:
            c = self.conn.execute("SELECT data FROM observations WHERE sid=? AND d=?", (sid, self.day)).fetchone()
            self._cards[sid] = json.loads(c["data"]) if c else observe.card(self.conn, sid, self.settings, self.ctx)
        return self._cards[sid]

    def _sid(self, sid: str) -> str | None:
        from ..identity import canonical
        sid = (sid or "").strip().upper().lstrip("$")
        try:
            sid = canonical(self.conn, sid)
        except Exception:                                   # noqa: BLE001
            pass
        r = self.conn.execute("SELECT sid FROM stocks WHERE sid=? OR nse_symbol=? OR bse_code=?", (sid, sid, sid)).fetchone()
        return r["sid"] if r else None

    # ── tools ──
    def observation_card(self, sid: str) -> dict:
        s = self._sid(sid)
        c = self._card(s) if s else None
        if not c:
            return {"error": f"{sid} is not tracked"}
        return {"text": observe.as_text(c)}

    def philosophy(self, sid: str) -> dict:
        from . import knowledge
        s = self._sid(sid)
        c = self._card(s) if s else None
        if not c:
            return {"error": f"{sid} is not tracked"}
        return {"text": knowledge.as_text(knowledge.consult(self.conn, self.settings, s, c, backend=self.backend))}

    def price_action(self, sid: str) -> dict:
        s = self._sid(sid)
        if not s:
            return {"error": f"{sid} is not tracked"}
        c = self._card(s) or {}
        p = dict((c.get("L1") or {}).get("price") or {})
        r = self.conn.execute("SELECT price_exch, nse_symbol, bse_code FROM stocks WHERE sid=?", (s,)).fetchone()
        code = r["nse_symbol"] if r["price_exch"] == "NSE" else r["bse_code"]
        rows = self.conn.execute("SELECT d, close, high, low, volume FROM prices WHERE exch=? AND code=? ORDER BY d DESC LIMIT 60",
                                 (r["price_exch"], code)).fetchall()[::-1] if code else []
        if rows:
            closes = [x["close"] for x in rows]
            p["last_20_closes"] = [round(x, 2) for x in closes[-20:]]
            p["high_60"], p["low_60"] = max(x["high"] or x["close"] for x in rows), min(x["low"] or x["close"] for x in rows)
            p["ret_60"] = round((closes[-1] / closes[0] - 1) * 100, 1)
            up = sum(1 for a, b in zip(closes[-21:-1], closes[-20:]) if b > a)
            p["up_days_of_20"] = up
        return p

    def fundamentals(self, sid: str) -> dict:
        s = self._sid(sid)
        if not s:
            return {"error": f"{sid} is not tracked"}
        from .. import model
        from ..api_companies import ROW_SQL
        row = self.conn.execute(ROW_SQL.format(where="s.sid=?"), (s,)).fetchone()
        m = model.build(self.conn, row, self.settings)
        qs = [{k: p.get(k) for k in ("label", "sales", "sales_yoy", "opm", "pat", "pat_yoy", "eps", "source")}
              for p in m.get("periods") or [] if not p.get("est") and p.get("sales") is not None][-6:]
        c = self._card(s) or {}
        L1 = c.get("L1") or {}
        return _trim({"quarters": qs, "results": L1.get("results"), "guidance": L1.get("guidance"),
                      "commitments": L1.get("commitments"), "orders": L1.get("orders"), "capacity": L1.get("capacity"),
                      "story": c.get("story"), "derived_L2": c.get("L2"), "timing_L3": c.get("L3"), "gaps": c.get("gaps")})

    def valuation(self, sid: str) -> dict:
        s = self._sid(sid)
        if not s:
            return {"error": f"{sid} is not tracked"}
        c = self._card(s) or {}
        out = dict(c.get("L4") or {})
        v = self.conn.execute("SELECT memo, created_at FROM valuations WHERE sid=? ORDER BY id DESC LIMIT 1", (s,)).fetchone()
        if v:
            memo = json.loads(v["memo"] or "{}")
            out["memo_one_line"] = memo.get("one_line")
            out["memo_risks"] = (memo.get("risk_dashboard") or memo.get("risks") or [])[:4] if isinstance(
                memo.get("risk_dashboard") or memo.get("risks"), list) else None
        return _trim(out)

    def external_info(self, sid: str) -> dict:
        s = self._sid(sid)
        if not s:
            return {"error": f"{sid} is not tracked"}
        c = self._card(s) or {}
        L1 = c.get("L1") or {}
        out = {"notes_and_videos": L1.get("notes"), "insider_investor_capital": L1.get("developments"), "news": []}
        try:
            from .. import movers
            from ..jobs import _http
            name = self.conn.execute("SELECT name FROM stocks WHERE sid=?", (s,)).fetchone()["name"]
            out["news"] = movers.news(_http(), name, self.day)[:6]
        except Exception as exc:                            # noqa: BLE001
            out["news_error"] = exc.__class__.__name__
        since = (date.fromisoformat(self.day) - timedelta(days=14)).isoformat()
        out["policy"] = [r["title"][:140] for r in self.conn.execute(
            "SELECT title FROM events WHERE type='policy_release' AND d>=? AND data LIKE ? ORDER BY ts DESC LIMIT 3",
            (since, f'%"{s}"%'))]
        out["investor_news"] = [r["title"] for r in self.conn.execute(
            "SELECT title FROM events WHERE type='investor_news' AND sid=? AND d>=? ORDER BY ts DESC LIMIT 4", (s, since))]
        return _trim(out)

    def market_context(self) -> dict:
        from . import external, macro
        out = macro.summary(self.conn, self.settings)
        out["videos_today"] = external.recent_insights(self.conn, 2)
        since = (date.fromisoformat(self.day) - timedelta(days=3)).isoformat()
        out["investor_news"] = [{"title": r["title"], "followed": r["sid"] is not None} for r in self.conn.execute(
            "SELECT sid, title FROM events WHERE type='investor_news' AND d>=? ORDER BY ts DESC LIMIT 10", (since,))]
        return _trim(out, 9000)

    def portfolio(self) -> dict:
        rows = sorted(self.ctx.by_sid.values(), key=lambda x: -x["value"])
        top = [{"sid": r["sid"], "weight": round(r["value"] / self.ctx.total * 100, 2) if self.ctx.total else None} for r in rows[:30]]
        ch = observe.changes(self.conn, self.day, limit=200)
        return _trim({"positions": len(rows), "value_cr": round(self.ctx.total / 1e7, 2), "top30": top,
                      "changes_today": [{"sid": s["sid"], "held": s["held"], "weight": s["weight"],
                                         "changes": [f"{x['level']} {x['text']}" for x in s["changes"][:3]]}
                                        for s in ch["stocks"][:40]]}, 9000)

    def owner_feedback(self, sid: str | None = None) -> dict:
        s = self._sid(sid) if sid else None
        recent = [dict(r) for r in self.conn.execute(
            "SELECT d, variant, sid, rating, note FROM agent_feedback " + ("WHERE sid=? " if s else "") + "ORDER BY id DESC LIMIT 10",
            ((s,) if s else ()))]
        return {"lessons": memory.lessons(self.conn, s), "recent_ratings": recent,
                "sources_rated_useful_noise": memory.source_usefulness(self.conn)}

    # ── dispatch ──
    def call(self, name: str, args: dict | None = None) -> dict:
        fn = getattr(self, name, None)
        if name.startswith("_") or name in ("call", "specs") or not callable(fn):
            out = {"error": f"no tool {name}"}
        else:
            try:
                out = fn(**(args or {}))
            except TypeError as exc:
                out = {"error": f"bad arguments for {name}: {exc}"}
            except Exception as exc:                        # noqa: BLE001
                out = {"error": f"{name} failed: {exc.__class__.__name__}: {exc}"[:200]}
        self.log.append({"tool": name, "args": args or {}, "out": out})
        return out


SID = {"type": "object", "properties": {"sid": {"type": "string", "description": "the stock's NSE symbol or BSE code"}},
       "required": ["sid"]}
NONE = {"type": "object", "properties": {}}
SPECS = [
    ("observation_card", "The company's full L1–L4 observation card (facts, derived revenue, timing, valuation) and today's changes.", SID),
    ("price_action", "Last 60 sessions: returns, distance from 20/50/200-day averages, 52-week range, volume, zone, Tomorrow call.", SID),
    ("fundamentals", "Last 6 quarters, guidance and commitments kept/missed/open, order book, capacity, the story check (thesis).", SID),
    ("valuation", "Trailing and forward P/E, bear/base/bull prices and upside, EPS revision, the valuation memo's view.", SID),
    ("external_info", "Your notes and video notes, news headlines of the last 3 days, insider/investor moves, policy cards.", SID),
    ("market_context", "Dollar index, crude, rupee, US yields, gold, VIX, FII/DII flows, breadth, sectors, policy, today's videos.", NONE),
    ("portfolio", "Your positions by weight and today's biggest changes across the held and watched stocks.", NONE),
    ("philosophy", "The owner's philosophy consultant: which of his own investing principles the company meets, breaks or "
                   "can't be judged on, by lens (momentum / value / quality …), citing the note each comes from.", SID),
    ("owner_feedback", "The owner's lessons and recent ratings of your briefs (optionally for one stock).",
     {"type": "object", "properties": {"sid": {"type": "string"}}}),
]


def specs() -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": d, "parameters": p}} for n, d, p in SPECS]
