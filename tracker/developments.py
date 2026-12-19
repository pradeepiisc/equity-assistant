"""
Company developments that used to stop at the event list — kept per company so they reach the long-term outlook.

The audit (4 Dec 2026): orders reach the order book, results the financials, guidance and capex the guidance table and
doc_facts — all read by the valuation memo. Four kinds did not:
  insider    promoter / director buying and selling: NSE PIT XBRL (feed 'insider', the XML was never read) and bulk /
             block deals by a promoter-group name in the latest shareholding pattern (a deal the PIT filing already
             covers is not counted twice). ESOP and gifts are kept, never material.
  investor   a named outside holder (anchor / FII / DII) up or down 0.25 pp+ between the last two quarters, a new 1%+
             holder, an exit; a tracked investor's bulk / block deal. Other non-prop deals of ₹5 Cr+ are kept and
             shown to the memo but not counted (someone is on the other side of every one).
  capital    preferential issues, warrants, QIP, rights (events fund_raising / allotment, ESOPs left out): instrument,
             price, counterparty — dilution and the money's use reach the estimates through the memo.
  kpi        monthly sales, volumes, registrations, market share (exchange 'update' filings whose summary carries such a
             figure); and, unofficial (official=0), the same from the Google News headlines the movers card fetched,
             read by the local model (5 stocks a pass; a line is kept only when the model copies a real headline).
A PIT trade filed twice (a revised XML) and a client's same-day round trip in the deals are not counted.
Each row is dated when the tracker could first have known it (filing / fetch time), so the allocation agent and the
back-tests read them point in time.

Where they go:
  valuation.context  a "RECENT DEVELOPMENTS" block (180 days) in the analyst prompt, so the estimates and the
                     bear / base / bull prices weigh them;
  valuation.stale    a material development after the memo asks for a rewrite — at most once a week per stock
                     and 10 a day across the book (the user's choice, 4 Dec 2026);
  thesis             promoter net buying or a KPI update after a break count as repair signals;
  allocation         the agent reads the outcome: EPS revisions between memos, the thesis, and these rows as reasons.

    python -m tracker.developments build [--fetch N]     # read new PIT XMLs (N a pass), deals, holders, capital, KPIs
    python -m tracker.developments show SID [--days 180]
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta

from .db import kv_get, kv_set
from .util import now_ist, to_float

PIT_BASE = "https://nsearchives.nseindia.com/corporate/xbrl/"
MATERIAL_INSIDER_INR = 25e5          # ₹25 lakh+ by a promoter / director, market or preferential
MATERIAL_DEAL_INR = 5e7              # ₹5 Cr+ outside-investor deal
HOLDER_PP = 0.25
NEW_HOLDER_PCT = 1.0
REWRITE_DAYS = 7
REWRITE_PER_DAY = 10
KPI_RX = re.compile(r"market share|\bregistrations\b|units sold|sales volumes?|despatch|dispatch|sales (?:grew|rose|up)|"
                    r"production (?:of|grew|rose|up|at)|monthly sales|wholesales|retail sales|bookings|footfall|occupancy|"
                    r"\b(?-i:ARR|AUM)\b|disbursements?", re.I)
CAPITAL_RX = re.compile(r"warrants?|preferential|\bQIP\b|rights issue|private placement|fund.?rais", re.I)

NOT_KPI = re.compile(r"spurt in volume|market.driven|clarif|no (?:pending|impending|information)|price sensitive", re.I)

DDL = [
    """CREATE TABLE IF NOT EXISTS developments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sid TEXT NOT NULL,
        d TEXT NOT NULL,               -- the session it became known (IST date)
        known_at TEXT,                 -- when the tracker could first have read it
        kind TEXT NOT NULL,            -- insider | investor | capital | kpi
        direction INTEGER,             -- +1 good for the holder, -1 bad, 0 neutral / unclear
        material INTEGER DEFAULT 0,
        who TEXT, metric TEXT, value REAL, unit TEXT,
        text TEXT NOT NULL,
        source TEXT,                   -- pit:<xml> | deal | holders:<q0>-<q1> | event:<id> | news
        official INTEGER DEFAULT 1,
        dedupe TEXT UNIQUE,
        created_at TEXT)""",
    "CREATE INDEX IF NOT EXISTS ix_dev_sid ON developments(sid, d)",
    """CREATE TABLE IF NOT EXISTS dev_pit_files (xml TEXT PRIMARY KEY, sid TEXT, status TEXT, at TEXT)""",
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    _READY.add(key)


def _j(s, default=None):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default


def _nkey(name: str | None) -> str:
    s = re.sub(r"\b(mr|mrs|ms|dr|shri|smt)\b\.?", " ", (name or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _add(conn, *, sid, d, known_at, kind, direction, material, text, source, dedupe, who=None, metric=None, value=None,
         unit=None, official=1) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO developments(sid, d, known_at, kind, direction, material, who, metric, value, unit, text, "
        "source, official, dedupe, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (sid, d, known_at, kind, direction, int(bool(material)), who, metric, value, unit, text, source, official, dedupe,
         now_ist().isoformat(timespec="seconds")))
    return bool(cur.rowcount)


def _inr(x: float | None) -> str:
    if x is None:
        return "₹?"
    return f"₹{x / 1e7:,.2f} Cr" if abs(x) >= 1e7 else f"₹{x / 1e5:,.1f} lakh"


# ── insider: PIT XBRL ───────────────────────────────────────────────────────

def parse_pit(xml: str) -> list[dict]:
    """One dict per disclosure context in an NSE PIT (SEBI PIT Reg 7) XBRL file."""
    by: dict[str, dict] = {}
    for m in re.finditer(r'<in-bse-co:(\w+) contextRef="(Disclosure\d+)"[^>]*>([^<]*)<', xml):
        by.setdefault(m.group(2), {})[m.group(1)] = m.group(3).strip()
    sym = re.search(r'<in-bse-co:Symbol contextRef="MainI">([^<]*)<', xml)
    filed = re.search(r'<in-bse-co:DateOfFiling contextRef="MainI">([^<]*)<', xml)
    out = []
    for ctx, f in by.items():
        def num(k):
            try:
                return float(f.get(k) or "")
            except ValueError:
                return None
        out.append({"ctx": ctx, "symbol": sym.group(1) if sym else None, "filed": filed.group(1) if filed else None,
                    "category": f.get("CategoryOfPerson"), "name": f.get("NameOfThePerson"),
                    "instrument": f.get("TypeOfInstrument"), "type": f.get("SecuritiesAcquiredOrDisposedTransactionType"),
                    "qty": num("SecuritiesAcquiredOrDisposedNumberOfSecurity"),
                    "pre_qty": num("SecuritiesHeldPriorToAcquisitionOrDisposalNumberOfSecurity"),
                    "post_qty": num("SecuritiesHeldPostAcquistionOrDisposalNumberOfSecurity"),
                    "value": num("SecuritiesAcquiredOrDisposedValueOfSecurity"),
                    "pre_pct": num("SecuritiesHeldPriorToAcquisitionOrDisposalPercentageOfShareholding"),
                    "post_pct": num("SecuritiesHeldPostAcquistionOrDisposalPercentageOfShareholding"),
                    "mode": f.get("ModeOfAcquisitionOrDisposal"),
                    "from": f.get("DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyFromDate"),
                    "to": f.get("DateOfAllotmentAdviceOrAcquisitionOfSharesOrSaleOfSharesSpecifyToDate")})
    return out


def pit_rows(conn, sid: str, xml_name: str, known_at: str, recs: list[dict]) -> int:
    n = 0
    for r in recs:
        if (r["instrument"] or "Equity").lower() not in ("equity", "equity shares", "warrants", "convertible warrants"):
            continue
        t = (r["type"] or "").lower()
        direction = 1 if t.startswith(("buy", "acq", "pledge revoke")) else -1 if t.startswith(("sell", "sale", "disp")) else 0
        mode = r["mode"] or ""
        insider = (r["category"] or "").lower()
        routine = re.search(r"esop|esos|gift|inherit|transmission|inter.?se", mode, re.I)
        material = (not routine and direction != 0 and (r["value"] or 0) >= MATERIAL_INSIDER_INR
                    and re.search(r"promoter|director", insider) is not None)
        pp = (r["post_pct"] - r["pre_pct"]) * 100 if r["post_pct"] is not None and r["pre_pct"] is not None else None
        text = (f"{r['category'] or 'Insider'} {r['name'] or '?'} {'bought' if direction > 0 else 'sold' if direction < 0 else t} "
                f"{(r['qty'] or 0):,.0f} shares for {_inr(r['value'])} ({mode or 'mode n/a'}, {r['from'] or '?'}"
                + (f" – {r['to']}" if r.get("to") and r["to"] != r["from"] else "") + ")"
                + (f"; holding {r['pre_pct'] * 100:.2f}% → {r['post_pct'] * 100:.2f}%" if pp is not None else ""))
        n += _add(conn, sid=sid, d=known_at[:10], known_at=known_at, kind="insider", direction=direction, material=material,
                  who=r["name"], metric="shares", value=r["qty"], unit="shares", text=text, source=f"pit:{xml_name}",
                  dedupe=f"pit:{sid}:{_nkey(r['name'])}:{r['from']}:{r['to']}:{t}:{r['qty']}")   # a re-filed XML counts once
    return n


def fetch_pit(conn, http=None, limit: int = 30) -> dict:
    """Read the PIT XMLs of tracked stocks the insider feed listed and nobody parsed yet."""
    ensure(conn)
    todo = []
    for r in conn.execute("SELECT sid, description, fetched_at, ts FROM feed_items WHERE feed='insider' AND sid IS NOT NULL "
                          "ORDER BY ts DESC"):
        m = re.search(r"(IT_[\w]+?\.xml)", r["description"] or "")
        if not m:
            continue
        done = conn.execute("SELECT status FROM dev_pit_files WHERE xml=?", (m.group(1),)).fetchone()
        if done and done["status"] == "ok":
            continue
        todo.append((r["sid"], m.group(1), r["fetched_at"] or r["ts"]))
    if not todo:
        return {"pit": 0}
    if http is None:
        from .config import USER_AGENT
        from .util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    got = rows = 0
    for sid, name, known_at in todo[:limit]:
        try:
            resp = http.get(PIT_BASE + name)
            ok = resp.status_code == 200 and "<xbrli:xbrl" in resp.text
        except Exception:
            ok = False
        if ok:
            rows += pit_rows(conn, sid, name, known_at, parse_pit(resp.text))
            got += 1
        conn.execute("INSERT OR REPLACE INTO dev_pit_files VALUES(?,?,?,?)",
                     (name, sid, "ok" if ok else "failed", now_ist().isoformat(timespec="seconds")))
    return {"pit": got, "pit_rows": rows, "pit_left": max(0, len(todo) - limit)}


# ── deals, holders, capital, KPIs (from tables the tracker already fills) ───

def _promoter_keys(conn, sid: str) -> set[str]:
    q = conn.execute("SELECT MAX(qdate) FROM shareholding_holders WHERE sid=? AND grp='promoter'", (sid,)).fetchone()[0]
    if not q:
        return set()
    return {_nkey(r[0]) for r in conn.execute("SELECT name FROM shareholding_holders WHERE sid=? AND qdate=? AND grp='promoter'",
                                              (sid, q))}


def from_deals(conn) -> int:
    n = 0
    gross: dict[tuple, list[float]] = {}
    for r in conn.execute("SELECT d, symbol, client, side, qty FROM deals"):
        g = gross.setdefault((r["d"], r["symbol"], r["client"]), [0.0, 0.0])
        g[0 if r["side"].upper().startswith("B") else 1] += r["qty"] or 0
    for r in conn.execute("SELECT * FROM deals WHERE sid IS NOT NULL AND COALESCE(client_type,'') NOT IN ('prop')"):
        b, s_ = gross.get((r["d"], r["symbol"], r["client"]), [0.0, 0.0])
        if b and s_ and abs(b - s_) < 0.1 * (b + s_):        # bought and sold the same day: a trader, not an investor
            continue
        side = 1 if r["side"].upper().startswith("B") else -1
        val = (r["value_cr"] or (r["qty"] * r["price"] / 1e7)) * 1e7
        prom = _nkey(r["client"]) in _promoter_keys(conn, r["sid"]) or r["client_type"] == "promoter"
        known = f"{r['d']}T17:00:00+05:30"
        if prom:
            # the same trade in a PIT filing within 3 days is already counted
            twin = conn.execute("SELECT 1 FROM developments WHERE sid=? AND kind='insider' AND source LIKE 'pit:%' AND "
                                "ABS(julianday(d)-julianday(?))<=3 AND ABS(COALESCE(value,0)-?)<1", (r["sid"], r["d"], r["qty"])).fetchone()
            if twin:
                continue
            n += _add(conn, sid=r["sid"], d=r["d"], known_at=known, kind="insider", direction=side,
                      material=val >= MATERIAL_INSIDER_INR, who=r["client"], metric="shares", value=r["qty"], unit="shares",
                      text=f"Promoter group {r['client'].title()} {'bought' if side > 0 else 'sold'} {r['qty']:,.0f} shares at "
                           f"₹{r['price']:,.2f} ({_inr(val)}, {r['kind']} deal)", source="deal",
                      dedupe=f"deal:{r['d']}:{r['symbol']}:{r['client']}:{r['side']}:{r['qty']}:{r['price']}")
        elif r["client_type"] == "ace" or val >= MATERIAL_DEAL_INR:
            # a big deal by an unknown client has a counterparty on the other side: shown, not counted; a tracked
            # investor's is counted
            n += _add(conn, sid=r["sid"], d=r["d"], known_at=known, kind="investor", direction=side,
                      material=r["client_type"] == "ace" or bool(r["investor"]),
                      who=r["investor"] or r["client"], metric="shares", value=r["qty"], unit="shares",
                      text=f"{(r['investor'] or r['client']).title()} ({r['client_type'] or 'investor'}) "
                           f"{'bought' if side > 0 else 'sold'} {r['qty']:,.0f} shares at ₹{r['price']:,.2f} ({_inr(val)}, "
                           f"{r['kind']} deal)", source="deal",
                      dedupe=f"deal:{r['d']}:{r['symbol']}:{r['client']}:{r['side']}:{r['qty']}:{r['price']}")
    return n


def _shp_known(conn, sid: str, qdate: str) -> str:
    r = conn.execute("SELECT MIN(ts) FROM events WHERE sid=? AND type='shp_filed' AND d>?", (sid, qdate)).fetchone()[0]
    return r or (date.fromisoformat(qdate) + timedelta(days=21)).isoformat() + "T18:00:00+05:30"


def from_holders(conn) -> int:
    n = 0
    for (sid,) in conn.execute("SELECT DISTINCT sid FROM shareholding_holders").fetchall():
        qs = [r[0] for r in conn.execute("SELECT DISTINCT qdate FROM shareholding_holders WHERE sid=? AND grp!='promoter' "
                                         "ORDER BY qdate DESC LIMIT 2", (sid,))]
        if len(qs) < 2:
            continue
        q1, q0 = qs
        if (date.fromisoformat(q1) - date.fromisoformat(q0)).days > 200:          # not consecutive enough to compare
            continue
        a = {r["nkey"]: r for r in conn.execute("SELECT * FROM shareholding_holders WHERE sid=? AND qdate=? AND grp!='promoter'", (sid, q0))}
        b = {r["nkey"]: r for r in conn.execute("SELECT * FROM shareholding_holders WHERE sid=? AND qdate=? AND grp!='promoter'", (sid, q1))}
        known = _shp_known(conn, sid, q1)
        for k in set(a) | set(b):
            p0 = (a[k]["pct"] if k in a else 0.0) or 0.0
            p1 = (b[k]["pct"] if k in b else 0.0) or 0.0
            name = (b.get(k) or a.get(k))["name"]
            grp = (b.get(k) or a.get(k))["grp"]
            dp = p1 - p0
            if k not in a and p1 >= NEW_HOLDER_PCT:
                what = f"new holder at {p1:.2f}%"
            elif k not in b and p0 >= NEW_HOLDER_PCT:
                what = f"left the list (was {p0:.2f}%; under 1% or out)"
            elif k in a and k in b and abs(dp) >= HOLDER_PP:
                what = f"{p0:.2f}% → {p1:.2f}% ({dp:+.2f} pp)"
            else:
                continue
            n += _add(conn, sid=sid, d=known[:10], known_at=known, kind="investor", direction=1 if dp > 0 else -1,
                      material=grp == "anchor" or abs(dp) >= 0.5, who=name, metric="pct", value=round(p1, 3), unit="%",
                      text=f"{name} ({grp}): {what} between the {q0} and {q1} shareholding patterns",
                      source=f"holders:{q0}-{q1}", dedupe=f"holders:{sid}:{q1}:{k}")
    return n


def from_events(conn, since: str = "2026-01-01") -> int:
    n = 0
    for e in conn.execute("SELECT id, sid, ts, d, type, severity, title, data FROM events WHERE sid IS NOT NULL AND d>=? AND "
                          "type IN ('fund_raising','allotment','update') AND COALESCE(json_extract(data,'$.copy_of'),0)=0",
                          (since,)).fetchall():
        data = _j(e["data"], {}) or {}
        text = data.get("insight") or e["title"] or ""
        if e["type"] in ("fund_raising", "allotment"):
            inst = (data.get("instrument") or "").lower()
            if re.search(r"esop|esos|esps", text + " " + (data.get("subject") or "") + " " + inst, re.I):
                continue
            n += _add(conn, sid=e["sid"], d=e["d"], known_at=e["ts"], kind="capital", direction=0, material=True,
                      who=data.get("counterparty"), metric=inst or "fund_raise", text=text[:400], source=f"event:{e['id']}",
                      dedupe=f"event:{e['id']}")
        elif CAPITAL_RX.search(text):
            n += _add(conn, sid=e["sid"], d=e["d"], known_at=e["ts"], kind="capital", direction=0, material=True,
                      metric="fund_raise", text=text[:400], source=f"event:{e['id']}", dedupe=f"event:{e['id']}")
        elif KPI_RX.search(text) and not NOT_KPI.search(text + " " + (e["title"] or "")):
            pct = re.search(r"(-?\d+(?:\.\d+)?)\s*%", text)
            n += _add(conn, sid=e["sid"], d=e["d"], known_at=e["ts"], kind="kpi", direction=0,
                      material=e["severity"] in ("medium", "high"), metric="kpi",
                      value=float(pct.group(1)) if pct else None, unit="%" if pct else None, text=text[:400],
                      source=f"event:{e['id']}", dedupe=f"event:{e['id']}")
    return n


NEWS_PROMPT = """Headlines about {name} ({sid}) from the last ~36 hours:
{lines}

Which headlines report a concrete company development — monthly sales / volumes / registrations / market share, an
order, capacity, a fund raise, promoter or big-investor buying or selling? Ignore price-move stories, target prices,
"stocks to watch" lists and anything about another company. Return JSON:
{{"items": [{{"headline": "<copied exactly>", "kind": "kpi|order|capital|insider|investor", "direction": 1 or -1 or 0,
"figure": "<the number in the headline, or empty>"}}]}} — an empty list when none qualify."""


def from_news(conn, settings: dict, sids: list[str], day: str, limit: int = 15) -> int:
    """Google News headlines for the given stocks (the allocation agent's signal days), tagged by the local model.
    Unofficial (official=0); a headline is kept only when the model copies it exactly."""
    from . import localllm
    from .movers import news
    from .config import USER_AGENT
    from .util import Http
    if not sids or not localllm.available(settings):
        return 0
    http = Http(USER_AGENT, min_interval=1.0)
    n = 0
    for sid in sids[:limit]:
        st = conn.execute("SELECT name FROM stocks WHERE sid=?", (sid,)).fetchone()
        if not st or kv_get(conn, f"dev_news:{sid}:{day}"):
            continue
        heads = news(http, st["name"] or sid, day)
        kv_set(conn, f"dev_news:{sid}:{day}", len(heads))
        if not heads:
            continue
        try:
            out = localllm.chat_json(conn, settings, NEWS_PROMPT.format(name=st["name"], sid=sid,
                                     lines="\n".join(f"- {h}" for h in heads)), purpose="developments_news", sid=sid,
                                     max_tokens=800, num_ctx=4096)
        except Exception:
            continue
        n += _news_rows(conn, sid, day, heads, out)
    return n


def from_movers(conn, settings: dict, limit: int = 5) -> int:
    """The latest movers card's headlines (movers.py fetched them for each unusual move — the volume-spike days the
    allocation agent cares about), tagged by the local model: limit stocks a pass, each (stock, day) once."""
    from . import localllm
    row = conn.execute("SELECT d, data FROM events WHERE dedupe LIKE 'movers:%' ORDER BY d DESC LIMIT 1").fetchone()
    if not row or not localllm.available(settings):
        return 0
    day = row["d"]
    todo = [m for m in (_j(row["data"], {}) or {}).get("movers") or []
            if m.get("news") and m.get("sid") and not kv_get(conn, f"dev_news:{m['sid']}:{day}")][:limit]
    n = 0
    for m in todo:
        kv_set(conn, f"dev_news:{m['sid']}:{day}", len(m["news"]))
        heads = [h for h in m["news"] if isinstance(h, str)]
        try:
            out = localllm.chat_json(conn, settings, NEWS_PROMPT.format(name=m.get("name") or m["sid"], sid=m["sid"],
                                     lines="\n".join(f"- {h}" for h in heads)), purpose="developments_news", sid=m["sid"],
                                     max_tokens=800, num_ctx=4096)
        except Exception:
            continue
        n += _news_rows(conn, m["sid"], day, heads, out)
    return n


def _news_rows(conn, sid: str, day: str, heads: list[str], out: dict) -> int:
    n = 0
    for it in (out or {}).get("items") or []:
        h = (it.get("headline") or "").strip() if isinstance(it, dict) else ""
        if not h or not any(h in x for x in heads):          # kept only when copied exactly from a real headline
            continue
        kind = it.get("kind") if it.get("kind") in ("kpi", "capital", "insider", "investor") else "kpi"
        try:
            direction = max(-1, min(1, int(it.get("direction") or 0)))
        except (TypeError, ValueError):
            direction = 0
        n += _add(conn, sid=sid, d=day, known_at=now_ist().isoformat(timespec="seconds"), kind=kind, direction=direction,
                  material=True, text=f"News: {h}", source="news", official=0, dedupe=f"news:{sid}:{h[:120]}")
    return n


def build(conn, settings: dict | None = None, fetch: int = 30, http=None, news: bool = True) -> dict:
    ensure(conn)
    out = fetch_pit(conn, http, limit=fetch) if fetch else {}
    out["deals"] = from_deals(conn)
    out["holders"] = from_holders(conn)
    out["events"] = from_events(conn)
    if news:
        try:
            out["news"] = from_movers(conn, settings or {})
        except Exception as exc:                # the local model is optional; never fail the pass for it
            out["news_error"] = f"{exc.__class__.__name__}: {exc}"[:120]
    return out


# ── readers ─────────────────────────────────────────────────────────────────

def rows(conn, sid: str, upto: str | None = None, days: int = 180) -> list[dict]:
    ensure(conn)
    upto = upto or now_ist().date().isoformat()
    since = (date.fromisoformat(upto[:10]) - timedelta(days=days)).isoformat()
    return [dict(r) for r in conn.execute("SELECT * FROM developments WHERE sid=? AND d>=? AND d<=? ORDER BY d DESC, id DESC",
                                          (sid, since, upto[:10]))]


def for_valuation(conn, sid: str, days: int = 180, limit: int = 25) -> str:
    """The analyst prompt's block: insider net buying, investor moves, capital raised, operating updates."""
    rs = rows(conn, sid, days=days)
    if not rs:
        return ""
    net = sum((r["direction"] or 0) * (_val_inr(r) or 0) for r in rs if r["kind"] == "insider" and r["material"])
    head = (f"RECENT DEVELOPMENTS (last {days} days; insider = promoters / directors, investor = named outside holders, "
            f"capital = money raised or to be raised, kpi = operating figures; 'news' lines are unofficial)")
    lines = [f"- promoter / director net buying (material trades): {_inr(net)}"] if any(r["kind"] == "insider" for r in rs) else []
    lines += [f"- {r['d']} [{r['kind']}{'' if r['official'] else ', news'}] {r['text']}" for r in rs[:limit]]
    return head + "\n" + "\n".join(lines)


def _val_inr(r: dict) -> float | None:
    m = re.search(r"₹([\d,.]+) (Cr|lakh)", r["text"] or "")
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return v * (1e7 if m.group(2) == "Cr" else 1e5)


def material_after(conn, sid: str, at: str) -> dict | None:
    """The first material development the tracker learned of after `at` (a memo's time)."""
    try:
        r = conn.execute("SELECT * FROM developments WHERE sid=? AND material=1 AND created_at>? AND known_at>? "
                         "ORDER BY known_at LIMIT 1", (sid, at, at)).fetchone()
    except sqlite3.OperationalError:
        return None
    return dict(r) if r else None


def rewrite_due(conn, sid: str, memo_at: str) -> str | None:
    """valuation.stale's development reason, within the user's limits: a week since the memo, 10 memos a day."""
    dev = material_after(conn, sid, memo_at)
    if not dev:
        return None
    if datetime.fromisoformat(memo_at) > now_ist() - timedelta(days=REWRITE_DAYS):
        return None
    today = now_ist().date().isoformat()
    if conn.execute("SELECT COUNT(*) FROM valuations WHERE substr(created_at,1,10)=?", (today,)).fetchone()[0] >= REWRITE_PER_DAY:
        return None
    return f"new development: {dev['text'][:120]}"


def summary(conn, sid: str, D: str, days: int = 30) -> dict:
    """What the allocation agent reads for day D: material developments known by D's close, split by sign."""
    rs = [r for r in rows(conn, sid, upto=D, days=days) if r["material"]]
    pos = [r for r in rs if (r["direction"] or 0) > 0 or (r["kind"] in ("capital", "kpi") and (r["direction"] or 0) >= 0)]
    neg = [r for r in rs if (r["direction"] or 0) < 0 and r["kind"] in ("insider", "investor")]
    cap90 = [r for r in rows(conn, sid, upto=D, days=90) if r["kind"] == "capital"]
    return {"pos": [f"{r['d']} {r['text'][:140]}" for r in pos[:4]], "neg": [f"{r['d']} {r['text'][:140]}" for r in neg[:4]],
            "n_pos": len(pos), "n_neg": len(neg), "capital_90d": bool(cap90)}


def eps_revision(conn, sid: str, D: str, sessions_days: int = 28) -> dict | None:
    """The next fiscal year's EPS in the last memo by D's close vs the last memo before D − 28 days (same FY label).
    Several memos on one day: the day's last one counts."""
    def eps_at(upto: str) -> tuple[str, float, str] | None:
        try:
            return _eps_at(upto)
        except sqlite3.OperationalError:          # no valuations table here
            return None

    def _eps_at(upto: str):
        r = conn.execute("SELECT created_at, memo FROM valuations WHERE sid=? AND created_at<=? ORDER BY created_at DESC, id DESC "
                         "LIMIT 1", (sid, upto)).fetchone()
        if not r:
            return None
        ys = ((_j(r["memo"], {}) or {}).get("projections") or {}).get("years") or []
        return r["created_at"], ys, None
    now = eps_at(f"{D}T23:59:59+05:30")
    then = eps_at(f"{(date.fromisoformat(D) - timedelta(days=sessions_days)).isoformat()}T23:59:59+05:30")
    if not now or not then:
        return None
    def eps(y: dict) -> float | None:                # memos written by a model: 48.19, "48.19", "~10", ""
        v = y.get("eps")
        return to_float(v.lstrip("~≈ ")) if isinstance(v, str) else to_float(v)

    a = {(y.get("label") or y.get("fy")): eps(y) for y in then[1] if isinstance(y, dict)}
    for y in [x for x in now[1][1:2] + now[1][:1] if isinstance(x, dict)]:   # the next FY first, else the current one
        lab = y.get("label") or y.get("fy")
        e1, e0 = eps(y), a.get(lab)
        if e1 and e0 and e0 > 0:
            return {"fy": lab, "eps_now": e1, "eps_then": e0, "rev": round(e1 / e0 - 1, 4),
                    "memo_now": now[0][:10], "memo_then": then[0][:10]}
    return None


def main(argv: list[str] | None = None) -> int:
    from .config import load_settings
    from .db import session
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "build"
    with session() as conn:
        ensure(conn)
        if cmd == "build":
            n = int(argv[argv.index("--fetch") + 1]) if "--fetch" in argv else 30
            print(build(conn, load_settings(), fetch=n))
        elif cmd == "show":
            days = int(argv[argv.index("--days") + 1]) if "--days" in argv else 180
            print(for_valuation(conn, argv[1], days=days) or "none")
            print("EPS revision:", eps_revision(conn, argv[1], now_ist().date().isoformat()))
        else:
            print(__doc__)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
