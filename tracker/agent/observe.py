"""
Observation, not recommendation: every held and watched company described the same way, in four levels.

  L1  what happened      price & volume vs its own averages, results, orders and the book, capacity being built,
                         guidance, insider / investor / capital moves, filings, your notes and video notes, your trades
  L2  what it can mean   capex × the company's own fixed-asset turnover = revenue it can add; order book ÷ revenue =
                         years of cover, billed at its own pace; guidance turned into revenue; next year's estimate
  L3  by when            the quarter each capacity is due (from the filing's own timeline) and when its revenue can show
                         (from the next quarter, a full run-rate about four quarters later — an assumption, shown as one);
                         guidance years; commitments still open; the next board meeting
  L4  what is paid       trailing and forward P/E, bear / base / bull from the estimate, EPS revision between memos,
                         the price zone

Rules only, no model: every line is a figure the tracker holds, with where it came from. A section that fails is left
out and named in `gaps`, never guessed. `snapshot` keeps one card per stock per session (table `observations`) and
`diff` lists what changed since the previous session's card, each change tagged with its level — the evening brief
and the Today page read those.

    python -m tracker.agent.observe card SID          # one card as text
    python -m tracker.agent.observe snapshot          # every held / watched stock, and today's changes
    python -m tracker.agent.observe changes [--d D]   # the changes, most material first
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta

from ..db import kv_get
from ..util import now_ist

DDL = [
    """CREATE TABLE IF NOT EXISTS observations (sid TEXT NOT NULL, d TEXT NOT NULL, data TEXT, sig TEXT, made_at TEXT,
        PRIMARY KEY (sid, d))""",
    """CREATE TABLE IF NOT EXISTS obs_changes (d TEXT NOT NULL, sid TEXT NOT NULL, level TEXT NOT NULL, kind TEXT NOT NULL,
        text TEXT NOT NULL, score REAL, held INTEGER, weight REAL, made_at TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_obs_changes ON obs_changes(d, score)",
]
RAMP_Q = 4                 # quarters from start of supplies to a full run-rate (an assumption, stated on the card)
FAT_RANGE = (0.3, 8.0)     # a fixed-asset turnover outside this is a data problem, not a business
HIST_CAPEX = re.compile(r"maintenance|^\s*(h[12]|9m|q[1-4])\s*fy|cumulative|during fy ?2[0-6]|acquisitions? during|"
                        r"spent|incurred|^fy ?2[0-6] capex", re.I)
NOT_CAPACITY = re.compile(r"working capital|investment in (?:the )?subsidiar|stake|acquisition|acquire|loan|repay|"
                          r"general corporate|^fy ?\d\d capex|capex (?:for|in) fy", re.I)
PROJECT = re.compile(r"plant|facility|factory|line|capacity|expansion|greenfield|brownfield|unit|mtpa|tpa|\bmw\b|"
                     r"project|hospital|beds|store|warehouse|vessel|furnace|kiln", re.I)
DONE = re.compile(r"\b(commissioned|commenced|operational|completed|started production|in operation|inaugurat\w*)\b", re.I)


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)


def _j(s, default=None):
    if not s:
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default


def _r(v, nd=1):
    return None if v is None else round(float(v), nd)


def _pct(a, b):
    return None if a is None or not b else round((a / b - 1) * 100, 1)


# ── Indian fiscal quarters ──────────────────────────────────────────────────

def fq(d: date) -> tuple[int, int]:
    """(FY, quarter) of a date: April–June is Q1 of the FY that ends next March."""
    return (d.year + 1 if d.month >= 4 else d.year), ((d.month - 4) % 12) // 3 + 1


def qlabel(fy: int, q: int) -> str:
    return f"Q{q} FY{fy % 100:02d}"


def qadd(fy: int, q: int, n: int) -> tuple[int, int]:
    i = fy * 4 + (q - 1) + n
    return i // 4, i % 4 + 1


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def timeline_quarter(text: str | None) -> dict | None:
    """The quarter a timeline names: 'Phase 1 production expected by June 2027' → Q1 FY28; 'H2 FY27' → Q3 FY27;
    'Q4FY26' → Q4 FY26; 'FY27' → during FY27 (quarter unknown); 'commissioned' → done."""
    if not text:
        return None
    t = text.lower()
    if DONE.search(t) and not re.search(r"expected|by|target|likely|to be", t):
        return {"done": True, "text": text}
    m = re.search(r"\b(20[2-4]\d)-(\d\d)-(\d\d)\b", t)
    if m:
        fy, q = fq(date(int(m.group(1)), int(m.group(2)), 1))
        return {"fy": fy, "q": q, "text": text}
    m = re.search(r"\bq([1-4])\s*'?\s*fy\s*'?(\d{2,4})", t)
    if m:
        fy = int(m.group(2)) % 100 + 2000
        return {"fy": fy, "q": int(m.group(1)), "text": text}
    m = re.search(r"\bh([12])\s*'?\s*fy\s*'?(\d{2,4})", t)
    if m:
        fy = int(m.group(2)) % 100 + 2000
        return {"fy": fy, "q": 1 if m.group(1) == "1" else 3, "text": text, "half": True}
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s*'?(\d{2,4})\b", t)
    if m:
        y = int(m.group(2))
        y = y + 2000 if y < 100 else y
        if 2020 <= y <= 2040:
            fy, q = fq(date(y, MONTHS[m.group(1)], 15))
            return {"fy": fy, "q": q, "text": text}
    m = re.search(r"\b(?:end of |by )?fy\s*'?(\d{2,4})\b", t)
    if m:
        fy = int(m.group(1)) % 100 + 2000
        end = re.search(r"end of|by fy", t) is not None
        return {"fy": fy, "q": 4 if end else None, "text": text}
    m = re.search(r"\b(20[2-4]\d)\b", t)
    if m:
        fy, q = fq(date(int(m.group(1)), 12, 31))
        return {"fy": fy, "q": None, "text": text, "calendar": int(m.group(1))}
    return None


# ── inputs shared across the cards of one pass ──────────────────────────────

class Ctx:
    """What a pass reads once: the portfolio, the trades, the Tomorrow list, the latest zone calls."""

    def __init__(self, conn: sqlite3.Connection, settings: dict, day: str | None = None):
        from ..sectors import portfolio
        self.conn, self.settings = conn, settings
        self.day = day or (conn.execute("SELECT MAX(d) FROM technicals").fetchone()[0] or now_ist().date().isoformat())
        pf = portfolio(conn)
        self.total = pf["total"] or 0
        self.by_sid: dict[str, dict] = {}
        for s in pf["stocks"].values():
            if s.get("sid"):
                self.by_sid[s["sid"]] = s
        self._trades = None
        self._tomorrow = None

    def trades(self) -> dict[str, list]:
        if self._trades is None:
            from .. import portfolio_history as ph
            out: dict[str, list] = {}
            for acct in ("ZV3899", "WN5759", "CQN676"):
                try:
                    tb = ph.tradebook(self.conn, acct)
                except Exception:                           # noqa: BLE001 — a missing tradebook is not an error here
                    continue
                for d, isin, sym, qty, px in tb[["d", "isin", "symbol", "qty", "price"]].itertuples(index=False):
                    out.setdefault(isin, []).append((d, float(qty), float(px), acct))
            self._trades = out
        return self._trades

    def tomorrow(self) -> dict[str, dict]:
        if self._tomorrow is None:
            from .. import tomorrow
            try:
                t = tomorrow.build(self.conn)
                self._tomorrow = {r["sid"]: {"bucket": b["key"], "title": b["title"], "action": r.get("action"),
                                             "why": (r.get("why") or [])[:2], "next": (r.get("next") or [])[:1]}
                                  for b in t.get("buckets", []) for r in b["rows"]}
            except Exception:                               # noqa: BLE001
                self._tomorrow = {}
        return self._tomorrow


# ── the card ────────────────────────────────────────────────────────────────

def _stock(conn, sid: str):
    from ..api_companies import ROW_SQL
    return conn.execute(ROW_SQL.format(where="s.sid=?"), (sid,)).fetchone()


def _fixed_asset_turnover(folder: str | None) -> dict | None:
    """Sales ÷ fixed assets (incl. CWIP) for the last three March years of the Screener file; their median."""
    if not folder:
        return None
    from .. import model
    from ..config import COMPANIES_DIR
    files = sorted((COMPANIES_DIR / folder / "financials").glob("*_financials_*.txt"))
    if not files:
        return None
    text = files[-1].read_text(errors="replace")
    bc, br = model._section(text, "Balance Sheet")
    pc, pr = model._section(text, "Annual Profit & Loss")
    vals = []
    for col in [c for c in pc if c.startswith("Mar ") and c in bc][-3:]:
        i, j = pc.index(col), bc.index(col)
        sales = (pr.get("Sales") or pr.get("Revenue") or [None] * len(pc))
        fa = br.get("Fixed Assets") or []
        cw = br.get("CWIP") or []
        s = sales[i] if i < len(sales) else None
        f = (fa[j] if j < len(fa) else None) or 0
        f += (cw[j] if j < len(cw) and cw[j] else 0)
        if s and f > 0:
            vals.append((col, s / f))
    if not vals:
        return None
    med = statistics.median(v for _, v in vals)
    if not FAT_RANGE[0] <= med <= FAT_RANGE[1]:
        return None
    return {"fat": round(med, 2), "years": [c for c, _ in vals]}


def _price(conn, sid: str, ctx: Ctx) -> dict:
    t = conn.execute("SELECT * FROM technicals WHERE sid=?", (sid,)).fetchone()
    if not t:
        return {}
    c = t["close"]
    out = {"d": t["d"], "close": c, "chg_pct": _r(t["chg_pct"]), "ret_1w": _r(t["ret_1w"]), "ret_1m": _r(t["ret_1m"]),
           "ret_3m": _r(t["ret_3m"]), "phase": t["phase"], "phase_since": t["phase_since"],
           "vs_dma20": _pct(c, t["dma20"]), "vs_dma50": _pct(c, t["dma50"]), "vs_dma200": _pct(c, t["dma200"]),
           "dma50": _r(t["dma50"], 2), "dma200": _r(t["dma200"], 2), "hi52": t["hi52"], "lo52": t["lo52"],
           "from_high": _pct(c, t["hi52"]), "vol_x": _r(t["volume"] / t["vol_avg20"], 1) if t["vol_avg20"] else None}
    z = conn.execute("SELECT zone, verdict, situation FROM zone_signals WHERE sid=? ORDER BY d DESC LIMIT 1", (sid,)).fetchone()
    if z and (z["zone"] or z["verdict"]):
        out["zone"] = {"zone": z["zone"], "verdict": z["verdict"], "situation": z["situation"]}
    tm = ctx.tomorrow().get(sid)
    if tm:
        out["tomorrow"] = tm
    return out


def _position(conn, s, ctx: Ctx) -> dict | None:
    p = ctx.by_sid.get(s["sid"])
    trades = ctx.trades().get(s["isin"], []) if s["isin"] else []
    since = (date.fromisoformat(ctx.day) - timedelta(days=90)).isoformat()
    recent = [t for t in trades if t[0] >= since]
    if not p and not recent:
        return None
    out: dict = {}
    if p:
        qty = sum(a["qty"] or 0 for a in p["accounts"])
        inv = sum((a["qty"] or 0) * (a["avg"] or 0) for a in p["accounts"])
        out.update(qty=qty, avg=round(inv / qty, 2) if qty else None, value=round(p["value"]),
                   weight=round(p["value"] / ctx.total * 100, 2) if ctx.total else None,
                   pnl_pct=_pct(p["value"], inv), accounts=[a["account"] for a in p["accounts"]])
    if recent:
        buys = [t for t in recent if t[1] > 0]
        sells = [t for t in recent if t[1] < 0]
        out["trades_90d"] = {"buy_days": len({t[0] for t in buys}), "sell_days": len({t[0] for t in sells}),
                             "bought": round(sum(t[1] * t[2] for t in buys)), "sold": round(-sum(t[1] * t[2] for t in sells)),
                             "last": max(t[0] for t in recent)}
    return out


def _results(conn, sid: str, m: dict) -> dict | None:
    acts = [p for p in (m.get("periods") or []) if not p.get("est") and p.get("sales") is not None]
    if not acts:
        return None
    p = acts[-1]
    out = {"period": p["label"], "sales": p["sales"], "sales_yoy": _r(p.get("sales_yoy")), "opm": _r(p.get("opm")),
           "pat": p.get("pat"), "pat_yoy": _r(p.get("pat_yoy")), "source": p.get("source")}
    rv = conn.execute("SELECT period, review FROM results_reviews WHERE sid=? ORDER BY period_end DESC LIMIT 1", (sid,)).fetchone()
    if rv:
        r = _j(rv["review"], {}) or {}
        vc = r.get("vs_commitments") or r.get("verdict")
        if isinstance(vc, list):
            st: dict[str, int] = {}
            for x in vc:
                if isinstance(x, dict):
                    st[(x.get("status") or "?").lower()] = st.get((x.get("status") or "?").lower(), 0) + 1
            behind = [x.get("commitment", "")[:90] for x in vc if isinstance(x, dict) and (x.get("status") or "").lower() in ("behind", "missed")]
            vc = ", ".join(f"{n} {k}" for k, n in st.items()) + (f" (behind: {'; '.join(behind[:2])})" if behind else "")
        out["verdict"] = vc
        out["review_period"] = rv["period"]
    out["ttm_sales"] = round(sum(x["sales"] for x in acts[-4:]), 1) if len(acts) >= 4 and not m.get("half") else (
        round(sum(x["sales"] for x in acts[-2:]), 1) if m.get("half") and len(acts) >= 2 else None)
    return out


def _orders(conn, sid: str, ttm: float | None, day: str) -> dict | None:
    ob = conn.execute("SELECT as_of, value_cr, url FROM order_book_history WHERE sid=? AND COALESCE(scope,'total')='total' "
                      "AND COALESCE(verified,1)>0 ORDER BY as_of DESC, id DESC LIMIT 1", (sid,)).fetchone()
    since = (date.fromisoformat(day) - timedelta(days=90)).isoformat()
    won = conn.execute("SELECT COUNT(*) n, SUM(value_cr) v, MAX(announced_on) last FROM orders WHERE sid=? AND announced_on>=? "
                       "AND COALESCE(dated,1)=1", (sid, since)).fetchone()
    if not ob and not won["n"]:
        return None
    out = {}
    if ob:
        out.update(book_cr=ob["value_cr"], book_as_of=ob["as_of"], url=ob["url"])
        if ttm:
            out["book_x_revenue"] = round(ob["value_cr"] / ttm, 2)
    if won["n"]:
        out.update(won_90d_n=won["n"], won_90d_cr=_r(won["v"]), last_order=won["last"])
        if ttm and won["v"]:
            out["won_90d_pct_rev"] = round(won["v"] / ttm * 100, 1)
    return out


def _capacity(conn, sid: str) -> list[dict]:
    rows = conn.execute(
        "SELECT f.id, f.metric, f.value, f.unit, f.text, f.data, f.verified, d.filed_at, d.url FROM doc_facts f "
        "LEFT JOIN documents d ON d.id=f.doc_id WHERE f.sid=? AND f.section='capex' AND COALESCE(f.verified,1)>0 "
        "ORDER BY COALESCE(d.filed_at,'') DESC, f.id DESC", (sid,)).fetchall()
    seen, out = set(), []
    for r in rows:
        name = (r["metric"] or "").strip()
        key = re.sub(r"[^a-z]+", " ", name.lower())[:40]
        if not name or key in seen or HIST_CAPEX.search(name):
            continue
        seen.add(key)
        d = _j(r["data"], {}) or {}
        out.append({"id": r["id"], "what": name[:140], "capex_cr": r["value"] if (r["unit"] or "cr") == "cr" else None,
                    "capacity": d.get("capacity"), "timeline": d.get("timeline"), "filed": (r["filed_at"] or "")[:10],
                    "url": r["url"], "when": timeline_quarter(d.get("timeline"))})
        if len(out) >= 6:
            break
    return out


def _guidance(conn, sid: str, day: str) -> list[dict]:
    since = (date.fromisoformat(day) - timedelta(days=400)).isoformat()
    rows = conn.execute("SELECT id, metric, period, low, high, unit, text, stated_on, url, scope FROM guidance WHERE sid=? "
                        "AND COALESCE(verified,1)>0 AND COALESCE(stated_on,'')>=? ORDER BY stated_on DESC, id DESC",
                        (sid, since)).fetchall()
    seen, out = set(), []
    for r in rows:
        k = (r["metric"], r["period"], r["scope"] or "")
        if k in seen:
            continue
        seen.add(k)
        out.append({"id": r["id"], "metric": r["metric"], "period": r["period"], "low": r["low"], "high": r["high"],
                    "unit": r["unit"], "text": (r["text"] or "")[:160], "stated_on": r["stated_on"], "segment": bool(r["scope"]),
                    "url": r["url"]})
        if len(out) >= 8:
            break
    return out


def _commitments(conn, sid: str, day: str) -> dict | None:
    since = (date.fromisoformat(day) - timedelta(days=365)).isoformat()
    rows = conn.execute("SELECT id, commitment, said_in, checked_in, status FROM commitment_checks WHERE sid=? "
                        "AND COALESCE(created_at,'')>=? ORDER BY id DESC", (sid, since)).fetchall()
    if not rows:
        return None
    latest: dict[str, sqlite3.Row] = {}
    for r in rows:
        latest.setdefault(re.sub(r"\W+", " ", (r["commitment"] or "").lower())[:60], r)
    counts: dict[str, int] = {}
    for r in latest.values():
        st = (r["status"] or "pending").lower()
        counts[st] = counts.get(st, 0) + 1
    pending = [{"text": r["commitment"][:150], "said_in": r["said_in"], "when": timeline_quarter(r["commitment"])}
               for r in latest.values() if (r["status"] or "").lower() in ("pending", "changed")][:5]
    missed = [{"text": r["commitment"][:150], "said_in": r["said_in"], "checked_in": r["checked_in"]}
              for r in latest.values() if (r["status"] or "").lower() == "missed"][:3]
    return {"counts": counts, "pending": pending, "missed": missed}


def _developments(conn, sid: str, day: str) -> list[dict]:
    from .. import developments
    try:
        rows = developments.rows(conn, sid, day, days=90)
    except sqlite3.Error:
        return []
    rows.sort(key=lambda r: (-(r.get("material") or 0), r["d"]), reverse=False)
    return [{"id": r["id"], "d": r["d"], "kind": r["kind"], "direction": r["direction"], "material": bool(r["material"]),
             "text": r["text"][:220], "official": bool(r["official"])} for r in rows[:8]]


def _events(conn, sid: str, day: str) -> list[dict]:
    since = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
    rows = conn.execute("SELECT id, ts, kind, type, severity, title, url FROM events WHERE sid=? AND d>=? AND backfill=0 "
                        "AND severity IN ('medium','high') AND kind NOT IN ('price','technical','movers') "
                        "AND (data IS NULL OR data NOT LIKE '%\"copy_of\"%') ORDER BY ts DESC LIMIT 10", (sid, since)).fetchall()
    return [{"id": r["id"], "ts": r["ts"][:16], "kind": r["kind"], "type": r["type"], "severity": r["severity"],
             "title": (r["title"] or "")[:150], "url": r["url"]} for r in rows]


def _notes(conn, sid: str, day: str) -> list[dict]:
    since = (date.fromisoformat(day) - timedelta(days=90)).isoformat()
    rows = conn.execute("SELECT n.id, n.d, n.title, n.channel, n.source_url, m.stance, m.text FROM note_mentions m JOIN notes n "
                        "ON n.id=m.note_id WHERE m.sid=? AND COALESCE(n.d,'')>=? ORDER BY n.d DESC, m.line_no LIMIT 8",
                        (sid, since)).fetchall()
    return [{"note": r["id"], "d": r["d"], "title": (r["title"] or "")[:90], "channel": r["channel"], "url": r["source_url"],
             "stance": r["stance"], "text": re.sub(r"\s+", " ", r["text"] or "")[:260]} for r in rows]


def _story(conn, sid: str) -> dict | None:
    out = {}
    t = conn.execute("SELECT state, reasons, as_of FROM thesis_state WHERE sid=?", (sid,)).fetchone()
    if t:
        out.update(state=t["state"], reasons=(_j(t["reasons"], []) or [])[:4], as_of=(t["as_of"] or "")[:10])
    v = conn.execute("SELECT view, updated_at FROM company_view WHERE sid=?", (sid,)).fetchone()
    if v:
        vw = _j(v["view"], {}) or {}
        out["one_line"] = vw.get("one_line")
        trig = vw.get("triggers") or []
        out["triggers"] = [(x.get("trigger") or x.get("text") or str(x))[:140] if isinstance(x, dict) else str(x)[:140]
                           for x in trig][:4]
        out["view_at"] = (v["updated_at"] or "")[:10]
    return out or None


def _derived(m: dict, s, res: dict | None, orders: dict | None, caps: list[dict], guid: list[dict], fat: dict | None) -> list[dict]:
    """L2: what the facts can mean in revenue, each with its basis."""
    out = []
    ttm = (res or {}).get("ttm_sales") or s["sales_ttm_cr"]
    seen_proj: set[str] = set()
    for c in caps:
        proj = PROJECT.search(c["what"]) or c.get("capacity")
        key = " ".join(sorted(set(re.findall(r"[a-z]{5,}", c["what"].lower())) - {"facility", "manufacturing", "project",
                                                                                    "expansion", "capex", "greenfield"}))[:30]
        if not proj or NOT_CAPACITY.search(c["what"]) or key in seen_proj:
            continue
        seen_proj.add(key)
        if c.get("capex_cr") and fat and ttm:
            add = c["capex_cr"] * fat["fat"]
            out.append({"kind": "capacity_revenue", "about": c["what"], "value_cr": round(add),
                        "pct_of_ttm": round(add / ttm * 100), "basis": f"₹{c['capex_cr']:,.0f} Cr capex × the company's own "
                        f"fixed-asset turnover {fat['fat']}× ({', '.join(fat['years'])}) — revenue at full use; "
                        f"TTM revenue ₹{ttm:,.0f} Cr"})
    if orders and orders.get("book_cr") and ttm:
        out.append({"kind": "order_cover", "value_x": orders.get("book_x_revenue"),
                    "basis": f"order book ₹{orders['book_cr']:,.0f} Cr ({orders['book_as_of']}) ÷ TTM revenue ₹{ttm:,.0f} Cr"})
    for g in guid:
        if g["metric"] in ("revenue_growth",) and g["low"] is not None and ttm and not g["segment"]:
            hi = g["high"] if g["high"] is not None else g["low"]
            out.append({"kind": "guided_revenue", "period": g["period"], "low_cr": round(ttm * (1 + g["low"] / 100)),
                        "high_cr": round(ttm * (1 + hi / 100)),
                        "basis": f"guided {g['low']:g}–{hi:g}% growth for {g['period']} applied to TTM revenue (stated {g['stated_on']})"})
        elif g["metric"] == "revenue" and g["low"] is not None and ttm and (g["unit"] or "cr") == "cr" and not g["segment"]:
            out.append({"kind": "guided_revenue", "period": g["period"], "low_cr": g["low"], "high_cr": g["high"] or g["low"],
                        "growth_pct": round((g["low"] / ttm - 1) * 100),
                        "basis": f"guided ₹{g['low']:,.0f} Cr for {g['period']} vs TTM ₹{ttm:,.0f} Cr (stated {g['stated_on']})"})
    est = m.get("estimates") or {}
    ann = [a for a in (m.get("annual") or []) if a.get("est")]
    if est.get("available") and ann:
        a = ann[0]
        out.append({"kind": "estimate", "fy": a.get("label"), "sales": a.get("sales"), "sales_yoy": _r(a.get("sales_yoy")),
                    "eps": a.get("eps"), "pat_yoy": _r(a.get("pat_yoy")), "basis": f"the tracker's estimate (source: {est.get('source')})"})
    return out


def _timing(caps: list[dict], guid: list[dict], comm: dict | None, conn, sid: str, today: date) -> list[dict]:
    """L3: by when, as quarters."""
    now_fy, now_q = fq(today)
    out = []
    for c in caps:
        w = c.get("when")
        if not w:
            continue
        if w.get("done"):
            out.append({"kind": "capacity", "about": c["what"], "status": "done", "text": f"timeline says done: {w['text'][:90]}"})
            continue
        if not w.get("q"):
            out.append({"kind": "capacity", "about": c["what"], "due": f"FY{w['fy'] % 100:02d}", "text": w["text"][:100]})
            continue
        start = qadd(w["fy"], w["q"], 1)
        full = qadd(w["fy"], w["q"], RAMP_Q)
        late = (now_fy * 4 + now_q) - (w["fy"] * 4 + w["q"])
        overdue = 0 < late <= 3                     # longer ago: most likely done, the filing just never said so
        out.append({"kind": "capacity", "about": c["what"], "due": qlabel(w["fy"], w["q"]), "past": late > 3,
                    "revenue_from": qlabel(*start), "full_run_rate": qlabel(*full), "overdue": overdue,
                    "text": w["text"][:100], "assumption": f"revenue from the quarter after, full run-rate ~{RAMP_Q} quarters on"})
    for g in guid:
        if re.search(r"\b(fy|h[12]|q[1-4])\s*'?\d{2}", (g["period"] or "").lower()):
            out.append({"kind": "guidance", "metric": g["metric"], "period": g["period"], "text": g["text"][:100]})
    for p in (comm or {}).get("pending", []):
        w = p.get("when")
        out.append({"kind": "commitment", "text": p["text"], "said_in": p["said_in"],
                    "due": qlabel(w["fy"], w["q"]) if w and w.get("q") else (f"FY{w['fy'] % 100:02d}" if w and w.get("fy") else None)})
    bm = conn.execute("SELECT title, detail, ts, data FROM events WHERE sid=? AND type='board_meeting' AND d>=? ORDER BY ts DESC LIMIT 1",
                      (sid, (today - timedelta(days=30)).isoformat())).fetchone()
    if bm:
        d = _j(bm["data"], {}) or {}
        out.append({"kind": "board_meeting", "text": (bm["title"] or "")[:80], "when": d.get("meeting_date") or d.get("date") or bm["ts"][:10]})
    return out


def _valuation(conn, sid: str, m: dict, close: float | None, day: str) -> dict | None:
    sc = m.get("scenarios") or {}
    if not sc.get("available") and not close:
        return None
    out: dict = {"close": close}
    if sc.get("available"):
        out.update(fy=sc.get("fy"), source=sc.get("source"), trailing_eps=sc.get("trailing_eps"))
        for k in ("bear", "base", "bull"):
            c = sc.get(k) or {}
            out[k] = {"price": _r(c.get("price"), 1), "upside_pct": _r(c.get("upside_pct")), "pe": _r(c.get("pe")),
                      "eps": c.get("eps")}
        if close and sc.get("trailing_eps") and sc["trailing_eps"] > 0:
            out["pe_trailing"] = round(close / sc["trailing_eps"], 1)
    ann = [a for a in (m.get("annual") or []) if a.get("est") and a.get("eps")]
    for i, a in enumerate(ann[:2]):
        if close and a["eps"] and a["eps"] > 0:
            out[f"pe_fwd{i + 1}"] = {"fy": a.get("label"), "eps": a["eps"], "pe": round(close / a["eps"], 1)}
    try:
        from ..developments import eps_revision
        rev = eps_revision(conn, sid, day)
        if rev:
            out["eps_revision"] = rev
    except Exception:                                       # noqa: BLE001
        pass
    sh = conn.execute("SELECT d, base, anchor_d FROM scenario_history WHERE sid=? ORDER BY d DESC LIMIT 1", (sid,)).fetchone()
    if sh:
        out["anchor_d"] = sh["anchor_d"]
    memo = m.get("memo") or {}
    if memo.get("created_at"):
        out["memo_at"] = memo["created_at"][:10]
    return out


def card(conn: sqlite3.Connection, sid: str, settings: dict, ctx: Ctx | None = None) -> dict | None:
    """One company's L1–L4 observation card."""
    from .. import model
    ctx = ctx or Ctx(conn, settings)
    s = _stock(conn, sid)
    if s is None:
        return None
    gaps: list[str] = []

    def safe(name, fn, default=None):
        try:
            return fn()
        except Exception as exc:                            # noqa: BLE001 — a section, never the card
            gaps.append(f"{name}: {exc.__class__.__name__}")
            return default

    m = safe("model", lambda: model.build(conn, s, settings), {}) or {}
    res = safe("results", lambda: _results(conn, sid, m))
    ttm = (res or {}).get("ttm_sales") or s["sales_ttm_cr"]
    caps = safe("capacity", lambda: _capacity(conn, sid), []) or []
    guid = safe("guidance", lambda: _guidance(conn, sid, ctx.day), []) or []
    comm = safe("commitments", lambda: _commitments(conn, sid, ctx.day))
    orders = safe("orders", lambda: _orders(conn, sid, ttm, ctx.day))
    fat = safe("asset turnover", lambda: _fixed_asset_turnover(s["folder"]))
    out = {
        "sid": sid, "name": s["name"], "sector": s["sector"], "sme": bool(s["is_sme"]), "held": bool(s["in_portfolio"]),
        "watch": bool(s["in_watchlist"]), "group": s["watch_reason"], "d": ctx.day,
        "L1": {
            "price": safe("price", lambda: _price(conn, sid, ctx), {}),
            "position": safe("position", lambda: _position(conn, s, ctx)),
            "results": res, "orders": orders, "capacity": caps, "guidance": guid, "commitments": comm,
            "developments": safe("developments", lambda: _developments(conn, sid, ctx.day), []),
            "filings": safe("filings", lambda: _events(conn, sid, ctx.day), []),
            "notes": safe("notes", lambda: _notes(conn, sid, ctx.day), []),
        },
        "story": safe("story", lambda: _story(conn, sid)),
        "L2": safe("derived", lambda: _derived(m, s, res, orders, caps, guid, fat), []),
        "L3": safe("timing", lambda: _timing(caps, guid, comm, conn, sid, date.fromisoformat(ctx.day)), []),
        "L4": safe("valuation", lambda: _valuation(conn, sid, m, s["close"], ctx.day)),
        "fat": fat, "gaps": gaps,
    }
    if not res:
        gaps.append("results: none on record (SME / BSE-only companies often have none in XBRL)")
    return out


# ── what changed between two cards ──────────────────────────────────────────

def _ids(card: dict, key: str) -> set:
    v = card["L1"].get(key) or []
    return {x.get("id") for x in v if isinstance(x, dict) and x.get("id") is not None}


def diff(prev: dict | None, cur: dict) -> list[dict]:
    """[{level, kind, text, score}] — score 1 (note) … 3 (look at this)."""
    out: list[dict] = []
    add = lambda lvl, kind, text, score: out.append({"level": lvl, "kind": kind, "text": text, "score": score})  # noqa: E731
    p1 = cur["L1"].get("price") or {}
    if p1.get("chg_pct") is not None and abs(p1["chg_pct"]) >= (8 if cur["sme"] else 5):
        add("L1", "move", f"closed {p1['chg_pct']:+.1f}% at ₹{p1['close']:,.2f}" + (f" on {p1['vol_x']}× its 20-day volume" if p1.get("vol_x") else ""),
            3 if abs(p1["chg_pct"]) >= 8 else 2)
    elif p1.get("vol_x") and p1["vol_x"] >= 3:
        add("L1", "volume", f"traded {p1['vol_x']}× its 20-day volume ({p1.get('chg_pct') or 0:+.1f}%)", 2)
    if prev:
        q1 = prev["L1"].get("price") or {}
        for k, name in (("vs_dma50", "50-day"), ("vs_dma200", "200-day")):
            a, b = q1.get(k), p1.get(k)
            if a is not None and b is not None and (a >= 0) != (b >= 0):
                lv = p1.get(k.replace("vs_", ""))
                add("L1", f"cross_{k}", f"closed {'above' if b >= 0 else 'below'} its {name} average" + (f" ₹{lv:,.2f}" if lv else ""),
                    3 if k == "vs_dma200" else 2)
        if p1.get("from_high") is not None and p1["from_high"] >= -0.5 and (q1.get("from_high") or -99) < -0.5:
            add("L1", "high_52w", f"at a 52-week high ₹{p1['close']:,.2f}", 2)
        if (p1.get("zone") or {}).get("zone") != (q1.get("zone") or {}).get("zone") and (p1.get("zone") or {}).get("zone"):
            add("L4", "zone", f"price entered its {p1['zone']['zone'].replace('_', ' ')} zone", 2)
        if (p1.get("tomorrow") or {}).get("bucket") != (q1.get("tomorrow") or {}).get("bucket") and p1.get("tomorrow"):
            t = p1["tomorrow"]
            add("L1", "tomorrow", f"Tomorrow list: {t['title']} — {(t.get('why') or [''])[0][:120]}", 2)
    else:
        q1 = {}
    if not prev:
        return out
    r0, r1 = prev["L1"].get("results") or {}, cur["L1"].get("results") or {}
    if r1.get("period") and r1.get("period") != r0.get("period"):
        add("L1", "results", f"{r1['period']} results: revenue ₹{r1['sales']:,.0f} Cr ({r1.get('sales_yoy') if r1.get('sales_yoy') is not None else 'n/a'}% YoY), "
            f"PAT {r1.get('pat')} Cr ({r1.get('pat_yoy') if r1.get('pat_yoy') is not None else 'n/a'}% YoY)"
            + (f" — {r1['verdict']} vs commitments" if r1.get("verdict") else ""), 3)
    for key, kind, lvl, score in (("filings", "filing", "L1", 2), ("developments", "development", "L1", 2), ("capacity", "capacity", "L1", 2),
                                  ("guidance", "guidance", "L1", 2)):
        new = _ids(cur, key) - _ids(prev, key)
        for x in cur["L1"].get(key) or []:
            if x.get("id") in new:
                text = (x.get("title") or x.get("text") or x.get("what") or "")
                if kind == "guidance":
                    text = f"guidance {x['metric']} {x['period']}: {x['text']}"
                elif kind == "capacity":
                    text = f"capacity: {x['what']}" + (f" · ₹{x['capex_cr']:,.0f} Cr" if x.get("capex_cr") else "") + \
                        (f" · {x['timeline']}" if x.get("timeline") else "")
                sc = score + (1 if kind in ("filing",) and x.get("severity") == "high" else 0) + \
                    (1 if kind == "development" and x.get("material") else 0)
                add(lvl, kind, text[:200], min(sc, 3))
    new_notes = {n["note"] for n in cur["L1"].get("notes") or []} - {n["note"] for n in prev["L1"].get("notes") or []}
    for n in cur["L1"].get("notes") or []:
        if n["note"] in new_notes:
            add("L1", "note", f"{n.get('channel') or 'note'} ({n['d']}): {n['stance']} — {n['text'][:160]}", 2)
            new_notes.discard(n["note"])
    o0, o1 = prev["L1"].get("orders") or {}, cur["L1"].get("orders") or {}
    if o1.get("book_cr") and o1.get("book_as_of") != o0.get("book_as_of"):
        add("L1", "order_book", f"order book ₹{o1['book_cr']:,.0f} Cr as of {o1['book_as_of']}"
            + (f" (was ₹{o0['book_cr']:,.0f} Cr)" if o0.get("book_cr") else ""), 2)
    pos0, pos1 = prev["L1"].get("position") or {}, cur["L1"].get("position") or {}
    if (pos1.get("qty") or 0) != (pos0.get("qty") or 0):
        add("L1", "your_trade", f"your holding {pos0.get('qty') or 0:,.0f} → {pos1.get('qty') or 0:,.0f} shares", 1)
    s0, s1 = prev.get("story") or {}, cur.get("story") or {}
    if s1.get("state") and s0.get("state") and s1["state"] != s0["state"]:
        add("L1", "thesis", f"story check {s0['state']} → {s1['state']}: {'; '.join(s1.get('reasons') or [])[:160]}", 3)
    e0 = {d.get("kind"): d for d in prev.get("L2") or []}
    for d in cur.get("L2") or []:
        if d.get("kind") == "estimate" and e0.get("estimate") and d.get("eps") and e0["estimate"].get("eps"):
            ch = d["eps"] / e0["estimate"]["eps"] - 1 if e0["estimate"]["eps"] else 0
            if abs(ch) >= 0.05:
                add("L2", "estimate", f"{d['fy']} EPS estimate {e0['estimate']['eps']} → {d['eps']} ({ch * 100:+.0f}%)", 2)
    t0 = {(t.get("about"), t.get("kind")): t for t in prev.get("L3") or []}
    for t in cur.get("L3") or []:
        old = t0.get((t.get("about"), t.get("kind")))
        if t.get("kind") == "capacity" and old and old.get("due") and t.get("due") and old["due"] != t["due"]:
            add("L3", "timeline", f"{t['about'][:80]}: due {old['due']} → {t['due']}", 3)
        if t.get("overdue") and old and not old.get("overdue"):
            add("L3", "overdue", f"{t['about'][:80]}: was due {t['due']} — no completion on record", 2)
    v0, v1 = prev.get("L4") or {}, cur.get("L4") or {}
    b0, b1 = (v0.get("base") or {}).get("price"), (v1.get("base") or {}).get("price")
    if b0 and b1 and abs(b1 / b0 - 1) >= 0.10:
        add("L4", "base", f"base case ₹{b0:,.0f} → ₹{b1:,.0f} ({(b1 / b0 - 1) * 100:+.0f}%)", 2)
    c = v1.get("close")
    for k, word in (("bear", "under its bear case"), ("bull", "over its bull case")):
        lv, lv0 = (v1.get(k) or {}).get("price"), (v0.get(k) or {}).get("price")
        c0 = v0.get("close")
        if lv and c and c0 and lv0 and ((k == "bear" and c < lv <= c0 * (lv / lv0)) or (k == "bull" and c > lv >= c0 * (lv / lv0))):
            add("L4", k, f"closed {word} ₹{lv:,.0f}", 3)
    return out


def materiality(card: dict, changes: list[dict]) -> float:
    """How much a stock's changes deserve the evening: the strongest change, more for a bigger position."""
    if not changes:
        return 0.0
    w = ((card["L1"].get("position") or {}).get("weight") or 0)
    top = max(c["score"] for c in changes)
    return round(top + 0.3 * (len(changes) - 1) + min(w, 5) * 0.4 + (0.5 if card["held"] else 0), 2)


# ── the pass ────────────────────────────────────────────────────────────────

def universe(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT sid FROM stocks WHERE in_portfolio=1 OR in_watchlist=1 ORDER BY in_portfolio DESC, sid")]


def snapshot(conn: sqlite3.Connection, settings: dict, day: str | None = None, sids: list[str] | None = None) -> dict:
    """A card per held / watched stock for `day` (the latest close), and the changes since each one's previous card."""
    ensure(conn)
    ctx = Ctx(conn, settings, day)
    stamp = now_ist().isoformat(timespec="seconds")
    n = changed = 0
    for sid in sids or universe(conn):
        c = card(conn, sid, settings, ctx)
        if c is None:
            continue
        prev = conn.execute("SELECT data FROM observations WHERE sid=? AND d<? ORDER BY d DESC LIMIT 1", (sid, ctx.day)).fetchone()
        ch = diff(_j(prev["data"]) if prev else None, c)
        c["changes"] = ch
        c["materiality"] = materiality(c, ch)
        body = json.dumps(c, default=str, ensure_ascii=False)
        conn.execute("INSERT OR REPLACE INTO observations VALUES(?,?,?,?,?)",
                     (sid, ctx.day, body, hashlib.sha1(body.encode()).hexdigest()[:16], stamp))
        conn.execute("DELETE FROM obs_changes WHERE d=? AND sid=?", (ctx.day, sid))
        w = (c["L1"].get("position") or {}).get("weight")
        for x in ch:
            conn.execute("INSERT INTO obs_changes VALUES(?,?,?,?,?,?,?,?,?)",
                         (ctx.day, sid, x["level"], x["kind"], x["text"], x["score"] + c["materiality"] / 10, int(c["held"]), w, stamp))
        n += 1
        changed += bool(ch)
        if n % 25 == 0:
            conn.commit()
    conn.commit()
    return {"d": ctx.day, "cards": n, "with_changes": changed}


def latest(conn: sqlite3.Connection, sid: str) -> dict | None:
    ensure(conn)
    r = conn.execute("SELECT data FROM observations WHERE sid=? ORDER BY d DESC LIMIT 1", (sid,)).fetchone()
    return _j(r["data"]) if r else None


def changes(conn: sqlite3.Connection, d: str | None = None, limit: int = 400) -> dict:
    ensure(conn)
    d = d or (conn.execute("SELECT MAX(d) FROM obs_changes").fetchone()[0])
    rows = conn.execute("SELECT c.*, s.name FROM obs_changes c LEFT JOIN stocks s ON s.sid=c.sid WHERE c.d=? "
                        "ORDER BY c.score DESC LIMIT ?", (d, limit)).fetchall() if d else []
    by: dict[str, dict] = {}
    for r in rows:
        b = by.setdefault(r["sid"], {"sid": r["sid"], "name": r["name"], "held": bool(r["held"]), "weight": r["weight"],
                                     "score": 0.0, "changes": []})
        b["changes"].append({"level": r["level"], "kind": r["kind"], "text": r["text"], "score": round(r["score"], 2)})
        b["score"] = max(b["score"], r["score"])
    return {"d": d, "stocks": sorted(by.values(), key=lambda x: -x["score"])}


# ── text ────────────────────────────────────────────────────────────────────

def as_text(c: dict) -> str:
    L1 = c["L1"]
    out = [f"{c['sid']} — {c['name']} ({'held' if c['held'] else 'watch'}{', SME' if c['sme'] else ''}) · {c['d']}"]
    p = L1.get("price") or {}
    if p:
        out.append(f"L1 price ₹{p.get('close')} {p.get('chg_pct')}% · 1m {p.get('ret_1m')}% · vs 50d {p.get('vs_dma50')}% · "
                   f"vs 200d {p.get('vs_dma200')}% · from 52w high {p.get('from_high')}% · {p.get('phase')}")
    if L1.get("position"):
        out.append(f"L1 position {json.dumps(L1['position'])}")
    if L1.get("results"):
        out.append(f"L1 results {json.dumps(L1['results'])}")
    for k in ("orders", "capacity", "guidance", "commitments", "developments", "filings", "notes"):
        if L1.get(k):
            out.append(f"L1 {k}: {json.dumps(L1[k], ensure_ascii=False, default=str)[:700]}")
    if c.get("story"):
        out.append(f"story {json.dumps(c['story'], ensure_ascii=False)[:400]}")
    for x in c.get("L2") or []:
        out.append(f"L2 {x.get('kind')}: {json.dumps({k: v for k, v in x.items() if k != 'kind'}, ensure_ascii=False)[:300]}")
    for x in c.get("L3") or []:
        out.append(f"L3 {x.get('kind')}: {json.dumps({k: v for k, v in x.items() if k != 'kind'}, ensure_ascii=False)[:260]}")
    if c.get("L4"):
        out.append(f"L4 {json.dumps(c['L4'], ensure_ascii=False, default=str)[:600]}")
    if c.get("gaps"):
        out.append(f"gaps: {', '.join(c['gaps'])}")
    for x in c.get("changes") or []:
        out.append(f"CHANGE {x['level']} {x['kind']}: {x['text']}")
    return "\n".join(out)


def _main(argv: list[str]) -> int:
    import argparse
    from ..config import load_settings
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.observe")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("card")
    c.add_argument("sid")
    sn = sub.add_parser("snapshot")
    sn.add_argument("--sid", action="append")
    ch = sub.add_parser("changes")
    ch.add_argument("--d")
    a = ap.parse_args(argv)
    conn = connect()
    st = load_settings()
    if a.cmd == "card":
        x = card(conn, a.sid, st)
        print(as_text(x) if x else f"{a.sid}: not tracked")
    elif a.cmd == "snapshot":
        print(snapshot(conn, st, sids=a.sid))
    else:
        for s in changes(conn, a.d)["stocks"][:40]:
            print(f"{s['sid']:<12} {'held' if s['held'] else 'watch'} w={s['weight']} score={s['score']:.2f}")
            for x in s["changes"]:
                print(f"    {x['level']} {x['kind']}: {x['text']}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
