"""
The portfolio manager and its risk officer: one decision per stock and book for the session you act in, made from the
calls the rule engines wrote to the ledger (`proposals`), the swing book, your holdings and the risk rules. Rules
decide; at most one model call per pass phrases the reasons, and a phrasing whose figures aren't in the rule's own text
is thrown away. Shadow mode (the default): it writes its tables and nothing else — no events, no alerts.

The decision day D is today while the market is open, else the next session. Its inputs:
  swing   the GTTs of the evening plan for D (agent 'swing', d = D) and the plan's book: free slots, usable cash (T+2),
          the positions you recorded with `python -m swing.live bought`
  zone    each stock's call at the last session's close and during D; within a day the later verdict wins, and D's
          replaces the last close's only once it is strong or final (from 15:10). A strong call the close took back
          becomes `hold`.
Books: `swing` (the ₹5 lakh book) and `long` (your long-term holdings and watchlist) — each call stands in its own book.
  · a swing GTT is skipped only on bad news: a zone Exit, or a broken thesis (thesis_state)
  · a swing GTT whose stock zones also says Add more / Buy goes first for a slot (higher still with an intact thesis)
  · at most `free` GTTs and no more than the usable cash; the rest are skipped
  · long-term sizes: Add more a quarter of the shares held, Reduce a third, Book profits half, Exit / Sell the rest all,
    a zone Buy on a watched stock ₹50k
Risk vetoes block a buy or an add, never a sale: results due within 2 sessions, a pledge (30 days) or an auditor's
resignation (90 days), ASM / GSM, a price band of 5% or less or trade-to-trade, a circuit hit in the last 5 sessions,
an SME in the swing book, thin turnover, more than 5% of the portfolio in one stock, a broken thesis.
Recommended buys, adds, reductions and exits are also written to the ledger as agent 'pm' and scored like the rest.

    python -m tracker.pm today [--no-ai]     # decide now (if anything changed) and print the day's decisions
    python -m tracker.pm day YYYY-MM-DD      # print what was decided for that day
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from . import ledger
from . import versions as _versions
from .db import kv_get, kv_set
from .util import now_ist

ROOT = Path(__file__).resolve().parent.parent
SWING_LIVE = ROOT / "data" / "swing" / "live"
BANDS_URL = "https://nsearchives.nseindia.com/content/equities/sec_list.csv"

DEFAULTS = {
    "enabled": True,
    "mode": "shadow",                  # shadow: tables only, no events or alerts
    "llm": True,                       # one call per pass that changed a decision, to phrase the reasons
    "llm_per_day": 8,
    "results_sessions": 2,             # a results board meeting from D to the 2nd session after it blocks a buy
    "pledge_days": 30,
    "auditor_days": 90,
    "band_max_pct": 5.0,               # a price band this tight (or trade-to-trade) blocks a buy
    "circuit_sessions": 5,
    "circuit_tol_pp": 0.25,            # a close at the day's high / low within this of the band = a circuit hit
    "turnover_sessions": 20,
    "turnover_share": 0.02,            # the buy at most 2% of the median daily turnover ...
    "turnover_floor_inr": 5_000_000,   # ... and that median at least ₹50 lakh
    "concentration": 0.05,             # one stock (long-term + swing + today's buys) at most 5% of the portfolio
    "watch_buy_inr": 50_000,           # a zone Buy on a watched stock
    "sizes": {"Add more": 0.25, "Reduce": 1 / 3, "Book profits": 0.5, "Exit": 1.0, "Sell the rest": 1.0},
    "reference_after": "08:30",        # the day's price-band file and ASM / GSM lists are read after this
}
ZONE_ACTION = {"Add more": "add", "Buy": "buy", "Reduce": "reduce", "Book profits": "reduce", "Exit": "exit",
               "Sell the rest": "exit"}
BUYS, SELLS = {"buy", "add"}, {"reduce", "exit"}
FINAL_PHASES = {"closing", "closed"}
FRACTION = {0.25: "a quarter", 1 / 3: "a third", 0.5: "half", 1.0: "all"}

DDL = [
    "CREATE TABLE IF NOT EXISTS decisions (id INTEGER PRIMARY KEY AUTOINCREMENT, d TEXT NOT NULL, sid TEXT NOT NULL, "
    "book TEXT NOT NULL, action TEXT NOT NULL, sources TEXT, reason TEXT, reason_rule TEXT, rules TEXT, size TEXT, "
    "rank INTEGER, status TEXT NOT NULL, vetoed_by TEXT, made_at TEXT, ledger_id INTEGER)",
    "CREATE INDEX IF NOT EXISTS ix_decisions_d ON decisions(d, status)",
    "CREATE TABLE IF NOT EXISTS pm_days (d TEXT PRIMARY KEY, made_at TEXT, sig TEXT, summary TEXT, counts TEXT)",
    "CREATE TABLE IF NOT EXISTS pm_bands (symbol TEXT NOT NULL, series TEXT, band TEXT, remarks TEXT, as_of TEXT, "
    "PRIMARY KEY (symbol, series))",
    "CREATE TABLE IF NOT EXISTS pm_surveillance (symbol TEXT NOT NULL, list TEXT NOT NULL, stage TEXT, as_of TEXT, "
    "PRIMARY KEY (symbol, list))",
]
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    _versions.ensure_columns(conn, "decisions")       # rule / prompt version, code sha, model
    _READY.add(key)


def cfg(settings: dict | None) -> dict:
    out = json.loads(json.dumps(DEFAULTS))
    out["sizes"] = dict(DEFAULTS["sizes"])
    for k, v in ((settings or {}).get("pm") or {}).items():
        if v is not None:
            out[k] = {**out[k], **v} if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


# ── sessions ────────────────────────────────────────────────────────────────

class Sessions:
    """NSE trading days: weekdays that aren't in kv `nse_holidays:<year>` (kept fresh by the tracker)."""

    def __init__(self, conn: sqlite3.Connection | None = None, holidays: set[date] | None = None):
        self.conn, self.fixed, self.cache = conn, holidays, {}

    def _hol(self, year: int) -> set[date]:
        if self.fixed is not None:
            return self.fixed
        if year not in self.cache:
            days = (kv_get(self.conn, f"nse_holidays:{year}") if self.conn is not None else None) or []
            out = set()
            for s in days:
                try:
                    out.add(datetime.strptime(s, "%d-%b-%Y").date())
                except (TypeError, ValueError):
                    pass
            self.cache[year] = out
        return self.cache[year]

    def is_trading(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self._hol(d.year)

    def next(self, d: date) -> date:
        d += timedelta(days=1)
        while not self.is_trading(d):
            d += timedelta(days=1)
        return d

    def prev(self, d: date) -> date:
        d -= timedelta(days=1)
        while not self.is_trading(d):
            d -= timedelta(days=1)
        return d

    def ahead(self, d: date, n: int) -> date:
        for _ in range(n):
            d = self.next(d)
        return d


def decision_day(now: datetime, cal: Sessions) -> date:
    t = now.date()
    if cal.is_trading(t) and (now.hour, now.minute) < (15, 30):
        return t
    return cal.next(t)


# ── reference data: NSE price bands, ASM / GSM ──────────────────────────────

def fetch_reference(conn: sqlite3.Connection, now: datetime, c: dict, http=None) -> dict:
    """Once a day after 08:30: NSE's price-band file and its ASM / GSM lists. A failure is noted, never raised."""
    ensure(conn)
    today = now.date().isoformat()
    hh, mm = (int(x) for x in c["reference_after"].split(":"))
    if (now.hour, now.minute) < (hh, mm) or kv_get(conn, "pm_reference_for") == today:
        return {}
    last = kv_get(conn, "pm_reference_tried_at")
    if last and (now - datetime.fromisoformat(last)).total_seconds() < 3600:
        return {}                                       # a failed try waits an hour
    kv_set(conn, "pm_reference_tried_at", now.isoformat(timespec="seconds"))
    if http is None:
        from .config import USER_AGENT
        from .util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    out = {}
    try:
        r = http.get(BANDS_URL)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        rows = [x for x in csv.DictReader(io.StringIO(r.text)) if (x.get("Symbol") or "").strip()]
        if len(rows) < 500:
            raise RuntimeError(f"only {len(rows)} rows")
        conn.execute("DELETE FROM pm_bands")
        conn.executemany("INSERT OR REPLACE INTO pm_bands VALUES(?,?,?,?,?)",
                         [(x["Symbol"].strip(), (x.get("Series") or "").strip(), (x.get("Band") or "").strip(),
                           (x.get("Remarks") or "").strip(), today) for x in rows])
        out["bands"] = len(rows)
    except Exception as exc:
        out["bands_error"] = f"{exc.__class__.__name__}: {exc}"[:200]
    try:
        from .live import _nse
        got = []
        for lst, path in (("ASM", "reportASM"), ("GSM", "reportGSM")):
            got += [(sym, f"{lst} {sub}".strip(), stage) for sym, sub, stage in _surveillance_rows(_nse(http, path))]
        if not got:
            raise RuntimeError("no symbols in the ASM / GSM replies")
        conn.execute("DELETE FROM pm_surveillance")
        conn.executemany("INSERT OR REPLACE INTO pm_surveillance VALUES(?,?,?,?)", [(*g, today) for g in got])
        kv_set(conn, "pm_surveillance_status", {"as_of": today, "ok": True, "n": len(got)})
        out["surveillance"] = len(got)
    except Exception as exc:
        kv_set(conn, "pm_surveillance_status", {"as_of": today, "ok": False,
                                                "error": f"{exc.__class__.__name__}: {exc}"[:200]})
        out["surveillance_error"] = f"{exc.__class__.__name__}: {exc}"[:200]
    if "bands" in out:
        kv_set(conn, "pm_reference_for", today)
    return out


def _surveillance_rows(js, sub: str = "") -> list[tuple[str, str, str]]:
    """Every {symbol: …} in NSE's reply, with the list it sits under and its stage (the reply's shape isn't fixed)."""
    out = []
    if isinstance(js, dict):
        if isinstance(js.get("symbol"), str):
            # ASM: asmSurvIndicator "Stage I"; GSM: gsmStage is a code ("LXII"), survDesc says what it is
            stage = js.get("asmSurvIndicator") or (js.get("survDesc") or "")[:90] or js.get("gsmStage") or ""
            return [(js["symbol"].strip(), sub, str(stage).strip())]
        for k, v in js.items():
            out += _surveillance_rows(v, sub if k.lower() in ("data", "rows") else (k if not sub else sub))
    elif isinstance(js, list):
        for v in js:
            out += _surveillance_rows(v, sub)
    return out


# ── gathering the inputs ────────────────────────────────────────────────────

def _j(s, default=None):
    try:
        return json.loads(s) if s else default
    except ValueError:
        return default


def _has_table(conn, name: str) -> bool:
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


def _swing(conn, D: str) -> dict:
    f = SWING_LIVE / "plans" / f"plan_{D}.json"
    plan = _j(f.read_text()) if f.exists() else None
    if not plan:
        return {"plan": False, "free": 0, "cash": 0.0, "equity": 0.0, "buys": [], "positions": {}}
    pids = {(_j(r["evidence"], {}) or {}).get("sym"): r["id"] for r in conn.execute(
        "SELECT id, evidence FROM proposals WHERE agent='swing' AND d=?", (D,))}
    book = plan.get("book") or {}
    buys = []
    for rank, b in enumerate(plan.get("buys") or [], 1):
        if b.get("sym") not in pids:
            continue                                   # the ledger skips a plan with no free slot
        buys.append({"pid": pids[b["sym"]], "sid": ledger._sid_for(conn, b["sym"]), "sym": b["sym"], "rank": rank,
                     "qty": int(b["qty"]), "trigger": float(b["trigger"]), "value": round(int(b["qty"]) * float(b["trigger"]), 2),
                     "target": b.get("target"), "close": b.get("close"), "rsi2": b.get("rsi2"), "below": b.get("below")})
    pos = {}
    for p in plan.get("sells") or []:
        sid = ledger._sid_for(conn, p["sym"])
        v = pos.setdefault(sid, {"qty": 0, "value": 0.0})
        v["qty"] += int(p.get("qty") or 0)
        v["value"] += int(p.get("qty") or 0) * float(p.get("close") or p.get("entry") or 0)
    return {"plan": True, "made_at": plan.get("made_at"), "free": int(book.get("free") or 0),
            "cash": float(book.get("cash_next") or 0), "equity": float(book.get("equity") or 0), "buys": buys,
            "positions": pos}


def _zone(conn, D: str, P: str) -> dict:
    props: dict[str, list] = {}
    for r in conn.execute("SELECT id, d, sid, side, ref_price, setup, evidence, created_at FROM proposals WHERE agent='zone' "
                          "AND d IN (?, ?) ORDER BY d, created_at, id", (P, D)):
        ev = _j(r["evidence"], {}) or {}
        props.setdefault(r["sid"], []).append({"pid": r["id"], "day": r["d"], "side": r["side"], "ref_price": r["ref_price"],
                                               "verdict": ev.get("verdict"), "situation": r["setup"], "why": ev.get("why"),
                                               "act": ev.get("act"), "at": (ev.get("at") or r["created_at"] or "")[11:16]})
    out = {}
    for sid, ps in props.items():
        zs = {r["d"]: r for r in conn.execute("SELECT d, ts, verdict, situation, data, rule FROM zone_signals WHERE sid=? "
                                              "AND d IN (?, ?)", (sid, P, D))}
        cur = None
        zd = zs.get(D)
        if zd is not None:
            phase = (_j(zd["data"], {}) or {}).get("phase")
            if zd["verdict"] in ZONE_ACTION or phase in FINAL_PHASES or any(p["day"] == D for p in ps):
                cur = (D, zd, phase)
        if cur is None and zs.get(P) is not None:
            cur = (P, zs[P], (_j(zs[P]["data"], {}) or {}).get("phase"))
        if cur:
            day, z, phase = cur
            rl = _j(z["rule"], {}) or {}
            verdict = z["verdict"]
            info = {"day": day, "verdict": verdict, "situation": z["situation"], "why": rl.get("why"), "act": rl.get("act"),
                    "phase": phase, "at": (z["ts"] or "")[11:16], "ref_price": None, "pid": None}
        else:                                           # no reading on record: the latest call
            p = ps[-1]
            info = {**p, "phase": None}
            day, verdict = p["day"], p["verdict"]
        side = ledger.SIDE.get(verdict)
        match = next((p for p in reversed(ps) if p["day"] == day and p["side"] == side), None) if side else None
        if match:
            info.update(pid=match["pid"], ref_price=match["ref_price"], situation=match["situation"] or info["situation"],
                        why=info.get("why") or match["why"], act=info.get("act") or match["act"])
        info["earlier"] = [{"pid": p["pid"], "day": p["day"], "verdict": p["verdict"], "at": p["at"]}
                           for p in ps if not match or p["pid"] != match["pid"]]
        out[sid] = info
    return out


def _facts(conn, sid: str, D: str, c: dict, swing_pos: dict, bands_ok: bool, surv_ok: bool) -> dict:
    st = conn.execute("SELECT * FROM stocks WHERE sid=? OR nse_symbol=? LIMIT 1", (sid, sid)).fetchone()
    st = dict(st) if st else {"sid": sid}
    h = conn.execute("SELECT SUM(quantity) q, SUM(quantity * COALESCE(last_price, avg_price)) v, MAX(last_price) lp "
                     "FROM holdings WHERE sid=? AND quantity > 0", (sid,)).fetchone()
    t = conn.execute("SELECT close FROM technicals WHERE sid=?", (sid,)).fetchone()
    price = (t["close"] if t and t["close"] else None) or (h["lp"] if h else None)
    held_qty = int(h["q"] or 0) if h else 0
    ex = conn.execute("SELECT MAX(exited_on) FROM exits WHERE sid=?", (sid,)).fetchone()[0]
    f = {"name": st.get("name") or sid, "is_sme": bool(st.get("is_sme")), "in_portfolio": bool(st.get("in_portfolio")),
         "held_qty": held_qty, "held_value": held_qty * price if price and held_qty else float((h["v"] or 0) if h else 0),
         "price": price, "swing_qty": (swing_pos.get(sid) or {}).get("qty", 0),
         "swing_value": (swing_pos.get(sid) or {}).get("value", 0.0),
         "exited_on": st.get("exited_on") or ex}
    d0 = date.fromisoformat(D)
    f["meetings"] = []
    for r in conn.execute("SELECT title, data FROM events WHERE sid=? AND type='board_meeting' AND d >= ?",
                          (sid, (d0 - timedelta(days=60)).isoformat())):
        md = (_j(r["data"], {}) or {}).get("meeting_date")
        try:
            md = datetime.strptime(md, "%d-%b-%Y").date().isoformat() if md else None
        except ValueError:
            md = None
        if md and md >= D and not any(m["date"] == md and m["title"] == r["title"] for m in f["meetings"]):
            f["meetings"].append({"date": md, "title": (r["title"] or "").replace(" (XBRL copy)", "")})
    since = (d0 - timedelta(days=max(c["pledge_days"], c["auditor_days"]))).isoformat()
    ev = conn.execute("SELECT d, type, title FROM events WHERE sid=? AND type IN ('pledge','pledge_reg31','auditor_resignation') "
                      "AND d >= ? AND d <= ? ORDER BY d DESC", (sid, since, D)).fetchall()
    f["pledges"] = [{"d": r["d"], "title": r["title"]} for r in ev if r["type"] != "auditor_resignation"]
    f["auditor"] = [{"d": r["d"], "title": r["title"]} for r in ev if r["type"] == "auditor_resignation"]
    exch = st.get("price_exch") or "NSE"
    code = st.get("bse_code") if exch == "BSE" else (st.get("nse_symbol") or sid)
    tv = [r[0] for r in conn.execute("SELECT turnover FROM prices WHERE exch=? AND code=? AND d < ? AND turnover > 0 "
                                     "ORDER BY d DESC LIMIT ?", (exch, code, D, c["turnover_sessions"]))]
    f["turnover_med"] = statistics.median(tv) if len(tv) >= 5 else None
    sym = st.get("nse_symbol")
    f["band"] = f["series"] = f["surveillance"] = f["circuit_hits"] = None
    if sym and bands_ok:
        b = conn.execute("SELECT series, band FROM pm_bands WHERE symbol=? ORDER BY series='EQ' DESC LIMIT 1", (sym,)).fetchone()
        if b:
            f["series"] = b["series"]
            try:
                f["band"] = float(b["band"])
            except (TypeError, ValueError):
                f["band"] = 0.0 if (b["band"] or "").lower().startswith("no band") else None
    if sym and f["series"] is None and st.get("nse_series"):
        f["series"] = st["nse_series"]
    if sym and surv_ok:
        f["surveillance"] = [f"{r['list']}{' ' + r['stage'] if r['stage'] else ''}" for r in conn.execute(
            "SELECT list, stage FROM pm_surveillance WHERE symbol=?", (sym,))]
    if sym and f["band"] == 0.0:
        f["circuit_hits"] = []                         # no band (F&O stocks): no circuit to hit
    elif sym and f["band"]:
        hits = []
        for r in conn.execute("SELECT d, high, low, close, prev_close FROM prices WHERE exch='NSE' AND code=? AND d < ? "
                              "ORDER BY d DESC LIMIT ?", (sym, D, c["circuit_sessions"])):
            if not (r["prev_close"] and r["close"] and r["high"] and r["low"]):
                continue
            chg = 100 * (r["close"] / r["prev_close"] - 1)
            lim = f["band"] - c["circuit_tol_pp"]
            if (r["close"] >= r["high"] * 0.9999 and chg >= lim) or (r["close"] <= r["low"] * 1.0001 and chg <= -lim):
                hits.append({"d": r["d"], "chg_pct": round(chg, 2)})
        f["circuit_hits"] = hits
    return f


def gather(conn: sqlite3.Connection, D: date, cal: Sessions, c: dict) -> dict:
    ensure(conn)
    Ds, P = D.isoformat(), cal.prev(D).isoformat()
    swing = _swing(conn, Ds)
    zone = _zone(conn, Ds, P)
    b_as_of = conn.execute("SELECT MAX(as_of) FROM pm_bands").fetchone()[0]
    bands_ok = bool(b_as_of and b_as_of >= (D - timedelta(days=7)).isoformat())
    sv = kv_get(conn, "pm_surveillance_status") or {}
    surv_ok = bool(sv.get("ok") and sv.get("as_of", "") >= (D - timedelta(days=3)).isoformat())
    sids = sorted({b["sid"] for b in swing["buys"]} | set(zone))
    thesis = None
    if _has_table(conn, "thesis_state"):
        thesis = {}
        try:
            for sid in sids:
                r = conn.execute("SELECT state, as_of, reasons FROM thesis_state WHERE sid=? AND substr(as_of,1,10) <= ? "
                                 "ORDER BY as_of DESC LIMIT 1", (sid, Ds)).fetchone()
                if r and r["state"] in ("intact", "weakening", "broken"):
                    thesis[sid] = {"state": r["state"], "as_of": r["as_of"], "reasons": r["reasons"]}
        except sqlite3.Error:
            thesis = None                              # another shape than agreed: no opinion
    facts = {sid: _facts(conn, sid, Ds, c, swing["positions"], bands_ok, surv_ok) for sid in sids}
    for sid in sids:
        facts[sid]["thesis"] = (thesis or {}).get(sid)
    total = conn.execute("SELECT SUM(quantity * COALESCE(last_price, avg_price)) FROM holdings WHERE quantity > 0").fetchone()[0]
    return {"d": Ds, "prev": P, "results_until": cal.ahead(D, c["results_sessions"]).isoformat(),
            "swing": swing, "zone": zone, "facts": facts, "portfolio_value": float(total or 0) + swing["equity"],
            "data": {"bands": b_as_of if bands_ok else None, "surveillance": sv.get("as_of") if surv_ok else None,
                     "surveillance_error": None if surv_ok else sv.get("error"), "thesis_state": thesis is not None}}


# ── deciding (pure: no database) ────────────────────────────────────────────

def _rs(v) -> str:
    """An amount: whole rupees (₹99,975)."""
    return "–" if v is None else f"₹{v:,.0f}" if abs(v) >= 100 else f"₹{v:,.2f}"


def _px(v) -> str:
    """A price, exact to the paisa (₹323.70, ₹645)."""
    return "–" if v is None else f"₹{v:,.0f}" if float(v).is_integer() else f"₹{v:,.2f}"


def _risk(f: dict, value: float, inp: dict, c: dict, book: str, planned: float) -> tuple[list[str], list[str], list[str]]:
    """The risk officer on one buy / add: (rules that block it, why, checks without data)."""
    D = inp["d"]
    d0 = date.fromisoformat(D)
    names, why, nodata = [], [], []

    def veto(n, w):
        names.append(n)
        why.append(w)

    for m in f.get("meetings") or []:
        t = m["title"].lower()
        if "fund raising" in t or "bonus" in t or "buyback" in t:
            continue
        if D <= m["date"] <= inp["results_until"]:
            veto("results_due", f"{'results' if 'results' in t else 'board'} meeting on {m['date']} (within "
                                f"{c['results_sessions']} sessions)")
            break
    p = [x for x in f.get("pledges") or [] if x["d"] >= (d0 - timedelta(days=c["pledge_days"])).isoformat()]
    if p:
        veto("pledge", f"promoter pledge / encumbrance filed on {p[0]['d']}")
    a = [x for x in f.get("auditor") or [] if x["d"] >= (d0 - timedelta(days=c["auditor_days"])).isoformat()]
    if a:
        veto("auditor", f"auditor resignation filed on {a[0]['d']}")
    if f.get("surveillance") is None:
        nodata.append("ASM/GSM")
    elif f["surveillance"]:
        veto("surveillance", f"on NSE's {', '.join(f['surveillance'])} list")
    if f.get("series") in ("BE", "BZ"):
        veto("band", f"trade-to-trade series {f['series']}")
    elif f.get("band") is None:
        nodata.append("price band")
    elif 0 < f["band"] <= c["band_max_pct"]:
        veto("band", f"price band {f['band']:g}%")
    if f.get("circuit_hits") is None:
        nodata.append("circuit")
    elif f["circuit_hits"]:
        h = f["circuit_hits"][0]
        veto("circuit", f"closed at its {f['band']:g}% band on {h['d']} ({h['chg_pct']:+.2f}%)")
    if book == "swing" and f.get("is_sme"):
        veto("sme", "an SME — the swing book buys no SMEs")
    med = f.get("turnover_med")
    if med is None:
        nodata.append("turnover")
    elif med < c["turnover_floor_inr"]:
        veto("turnover", f"median daily turnover {_rs(med)} is under {_rs(c['turnover_floor_inr'])}")
    elif value > c["turnover_share"] * med:
        veto("turnover", f"{_rs(value)} is {value / med:.1%} of the median daily turnover {_rs(med)} "
                         f"(limit {c['turnover_share']:.0%})")
    pv = inp.get("portfolio_value") or 0
    if pv > 0:
        after = (f.get("held_value") or 0) + (f.get("swing_value") or 0) + planned + value
        if after / pv > c["concentration"]:
            veto("concentration", f"{after / pv:.1%} of the portfolio after this buy ({_rs(after)} of {_rs(pv)}; "
                                  f"cap {c['concentration']:.0%})")
    th = f.get("thesis")
    if th and th["state"] == "broken":
        veto("thesis_broken", "thesis broken" + (f" ({th['reasons']})" if th.get("reasons") else ""))
    return names, why, nodata


def _dec(d, sid, book, action, sources, status="recommended", reason="", size=None, rank=None, vetoed_by=None, **rules):
    return {"d": d, "sid": sid, "book": book, "action": action, "sources": sorted(set(x for x in sources if x)),
            "status": status, "vetoed_by": vetoed_by or [], "reason_rule": reason, "size": size or {}, "rank": rank,
            "rules": rules}


def decide(inp: dict, c: dict) -> list[dict]:
    D, out = inp["d"], []
    facts, zone, sw = inp["facts"], inp["zone"], inp["swing"]
    planned: dict[str, float] = {}

    # the swing book: conflicts, priority, risk, then slots and cash in rank order
    cands = []
    for b in sw["buys"]:
        f, z = facts.get(b["sid"]) or {}, zone.get(b["sid"]) or {}
        th = (f.get("thesis") or {}).get("state")
        size = {"qty": b["qty"], "trigger": b["trigger"], "value": b["value"], "target": b.get("target")}
        base = (f"swing GTT: buy {b['qty']} at {_px(b['trigger'])} ({_rs(b['value'])}), "
                + (f"{-b['below']:.1%} under the last close {_px(b['close'])}, " if b.get("below") is not None else "")
                + (f"RSI-2 {b['rsi2']:g}" if b.get("rsi2") is not None else "oversold"))
        if z.get("verdict") == "Exit":
            out.append(_dec(D, b["sid"], "swing", "skip", [b["pid"], z.get("pid")], reason=
                            f"Skipped {base}: zones says Exit for the long-term shares ({z.get('why') or 'the story or news is against it'}) "
                            "— bad news the oversold rule can't see.", size=size, rank=None, conflict="zone_exit"))
            continue
        conf = ZONE_ACTION.get(z.get("verdict")) in BUYS
        prio = (2 if th == "intact" else 0 if th == "weakening" else 1) if conf else 0
        cands.append((b, f, z, size, base, conf, prio))
    cands.sort(key=lambda x: (-x[6], x[0]["rank"]))
    taken, cash = 0, sw["cash"]
    for rank, (b, f, z, size, base, conf, prio) in enumerate(cands, 1):
        srcs = [b["pid"]] + ([z.get("pid")] if conf else [])
        both = (f" Zones also says {z['verdict']} ({z.get('why') or z.get('situation')}) — both rules agree, so it goes "
                f"first for a slot" + (" (thesis intact)" if prio == 2 else "") + ".") if conf else ""
        if conf and prio == 0:
            both = f" Zones also says {z['verdict']}, but the thesis is weakening, so no priority."
        names, why, nodata = _risk(f, b["value"], inp, c, "swing", planned.get(b["sid"], 0.0))
        if names:
            out.append(_dec(D, b["sid"], "swing", "buy", srcs, "vetoed", f"Blocked {base}: " + "; ".join(why) + ".",
                            size, rank, names, priority=prio, no_data=nodata))
            continue
        if taken >= sw["free"]:
            out.append(_dec(D, b["sid"], "swing", "skip", srcs, reason=f"Skipped {base}: no free slot — all {sw['free']} "
                            "go to higher-ranked GTTs.", size=size, rank=rank, priority=prio, slots="full", no_data=nodata))
            continue
        if b["value"] > cash + 0.5:
            out.append(_dec(D, b["sid"], "swing", "skip", srcs, reason=f"Skipped {base}: {_rs(cash)} of usable cash left.",
                            size=size, rank=rank, priority=prio, cash="short", no_data=nodata))
            continue
        taken += 1
        cash -= b["value"]
        planned[b["sid"]] = planned.get(b["sid"], 0.0) + b["value"]
        out.append(_dec(D, b["sid"], "swing", "buy", srcs, reason=f"Place the {base}; slot {taken} of {sw['free']}." + both,
                        size=size, rank=rank, priority=prio, no_data=nodata))

    # the long-term book: each stock's current zone call
    for sid in sorted(zone):
        z, f = zone[sid], facts.get(sid) or {}
        act, earlier = ZONE_ACTION.get(z.get("verdict")), [e["pid"] for e in z.get("earlier") or []]
        if not act:
            if earlier:
                was = ", ".join(f"{e['verdict']} ({e['day']} {e['at']})" for e in z["earlier"])
                out.append(_dec(D, sid, "long", "hold", earlier, reason=f"Hold: zones now says {z.get('verdict')} "
                                f"({z['day']} {z.get('at') or ''}".rstrip() + f"), replacing {was}.", changed=True))
            continue
        srcs = [z.get("pid")] + earlier
        price = z.get("ref_price") or f.get("price")
        head = f"Zones ({z['day']}): {z['verdict']} — {z.get('why') or z.get('situation') or ''}".rstrip(" —")
        held = f.get("held_qty") or 0
        if act in SELLS:
            if held <= 0:
                out.append(_dec(D, sid, "long", "skip", srcs, reason=f"{head}. No shares are held now"
                                + (f" (sold on {f['exited_on']})." if f.get("exited_on") else "."), not_held=True))
                continue
            frac = c["sizes"].get(z["verdict"], 1.0)
            qty = held if frac >= 1 else max(1, min(held, round(held * frac)))
            size = {"qty": qty, "of": held, "fraction": round(frac, 4), "price": price,
                    "value": round(qty * price, 2) if price else None}
            word = FRACTION.get(frac, f"{frac:.0%}")
            out.append(_dec(D, sid, "long", act, srcs, reason=f"{head}. Sell {qty} of {held} shares ({word})"
                            + (f" at about {_px(price)}" if price else "") + ".", size=size, situation=z.get("situation")))
            continue
        if act == "add":
            if held <= 0:
                out.append(_dec(D, sid, "long", "skip", srcs, reason=f"{head}. No shares are held now"
                                + (f" (sold on {f['exited_on']})." if f.get("exited_on") else "."), not_held=True))
                continue
            frac = c["sizes"]["Add more"]
            qty = max(1, math.floor(held * frac))
            basis = f"{FRACTION.get(frac, f'{frac:.0%}')} of the {held} held"
        else:
            qty = max(1, math.floor(c["watch_buy_inr"] / price)) if price else 0
            basis = f"{_rs(c['watch_buy_inr'])} on a watched stock"
        value = round(qty * price, 2) if price else 0.0
        size = {"qty": qty, "of": held, "price": price, "value": value}
        what = f"{'Add' if act == 'add' else 'Buy'} {qty} shares ({basis}) at about {_px(price)} ({_rs(value)})"
        names, why, nodata = _risk(f, value, inp, c, "long", planned.get(sid, 0.0))
        if names:
            out.append(_dec(D, sid, "long", act, srcs, "vetoed", f"{head}. Blocked: {what} — " + "; ".join(why) + ".",
                            size, None, names, situation=z.get("situation"), no_data=nodata))
            continue
        planned[sid] = planned.get(sid, 0.0) + value
        out.append(_dec(D, sid, "long", act, srcs, reason=f"{head}. {what}.", size=size, situation=z.get("situation"),
                        no_data=nodata))
    return out


# ── storing, phrasing, the ledger ───────────────────────────────────────────

def _content(d: dict) -> str:
    return json.dumps([d["action"], d["status"], sorted(d["vetoed_by"]), d["sources"], d["size"].get("qty"),
                       d["size"].get("value"), d["rank"]], default=str)


def persist(conn: sqlite3.Connection, D: str, decs: list[dict], made_at: str) -> tuple[list[int], list[sqlite3.Row]]:
    """New or changed decisions are inserted; the rows they replace (or that no longer apply) become superseded."""
    cur = {(r["sid"], r["book"]): r for r in conn.execute("SELECT * FROM decisions WHERE d=? AND status != 'superseded'", (D,))}
    new_ids, gone = [], []
    seen = set()
    for x in decs:
        k = (x["sid"], x["book"])
        seen.add(k)
        old = cur.get(k)
        if old is not None and _content({"action": old["action"], "status": old["status"],
                                         "vetoed_by": [v for v in (old["vetoed_by"] or "").split(",") if v],
                                         "sources": _j(old["sources"], []), "size": _j(old["size"], {}) or {},
                                         "rank": old["rank"]}) == _content(x):
            if old["reason_rule"] != x["reason_rule"]:          # same decision, its text re-worded: refresh in place
                conn.execute("UPDATE decisions SET reason_rule=?, reason=CASE WHEN reason=reason_rule THEN ? ELSE reason END, "
                             "rules=? WHERE id=?", (x["reason_rule"], x["reason_rule"], json.dumps(x["rules"], default=str),
                                                    old["id"]))
            continue
        if old is not None:
            conn.execute("UPDATE decisions SET status='superseded' WHERE id=?", (old["id"],))
            gone.append(old)
        c = conn.execute("INSERT INTO decisions(d, sid, book, action, sources, reason, reason_rule, rules, size, rank, status, "
                         "vetoed_by, made_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (D, x["sid"], x["book"], x["action"], json.dumps(x["sources"]), x["reason_rule"], x["reason_rule"],
                          json.dumps(x["rules"], default=str), json.dumps(x["size"], default=str), x["rank"], x["status"],
                          ",".join(x["vetoed_by"]) or None, made_at))
        _versions.stamp(conn, "decisions", c.lastrowid, "pm")
        new_ids.append(c.lastrowid)
    for k, old in cur.items():
        if k not in seen:
            conn.execute("UPDATE decisions SET status='superseded' WHERE id=?", (old["id"],))
            gone.append(old)
    return new_ids, gone


def record_ledger(conn: sqlite3.Connection, D: str, inp: dict, new_ids: list[int], gone: list) -> int:
    """Recommended buys / adds / reductions / exits → ledger proposals (agent 'pm'), scored like the raw calls: a swing
    buy at its GTT (with the fill check), a zone call on its own day and price. A recommendation the PM takes back
    before anything is scored is withdrawn."""
    ledger.ensure(conn)
    n = 0
    for did in new_ids:
        r = conn.execute("SELECT * FROM decisions WHERE id=?", (did,)).fetchone()
        if r["status"] != "recommended" or r["action"] not in BUYS | SELLS:
            continue
        size, rules = _j(r["size"], {}) or {}, _j(r["rules"], {}) or {}
        ev = {"decision_id": did, "decision_day": D, "book": r["book"], "sources": _j(r["sources"], [])}
        if r["book"] == "swing":
            kw = dict(d=D, ref_price=size.get("trigger"), entry=size.get("trigger"), target=size.get("target"),
                      setup=ledger.SWING_SETUP, held=False, horizon_days=ledger.SWING_EXIT["hold"])
        else:
            z = inp["zone"].get(r["sid"]) or {}
            if not (z.get("ref_price") or size.get("price")):
                continue
            kw = dict(d=z.get("day") or D, ref_price=z.get("ref_price") or size.get("price"),
                      setup=f"zone:{rules.get('situation') or z.get('situation') or ''}",
                      held=bool((inp["facts"].get(r["sid"]) or {}).get("held_qty")), horizon_days=20)
        p = conn.execute("SELECT id, status FROM proposals WHERE sid=? AND d=? AND agent='pm' AND side=?",
                         (r["sid"], kw["d"], r["action"])).fetchone()
        if p and p["status"] == "withdrawn":
            conn.execute("UPDATE proposals SET status='open' WHERE id=? AND NOT EXISTS (SELECT 1 FROM outcomes WHERE "
                         "proposal_id=?)", (p["id"], p["id"]))
        ledger.record(conn, sid=r["sid"], agent="pm", side=r["action"], evidence=ev, update=True, **kw)
        pid = conn.execute("SELECT id FROM proposals WHERE sid=? AND d=? AND agent='pm' AND side=?",
                           (r["sid"], kw["d"], r["action"])).fetchone()
        if pid:
            conn.execute("UPDATE decisions SET ledger_id=? WHERE id=?", (pid["id"], did))
            n += 1
    live = {r[0] for r in conn.execute("SELECT ledger_id FROM decisions WHERE d=? AND status='recommended' AND ledger_id "
                                       "IS NOT NULL", (D,))}
    for old in gone:
        if old["ledger_id"] and old["ledger_id"] not in live:
            conn.execute("UPDATE proposals SET status='withdrawn' WHERE id=? AND status='open' AND NOT EXISTS (SELECT 1 FROM "
                         "outcomes WHERE proposal_id=?)", (old["ledger_id"], old["ledger_id"]))
    return n


PHRASE = """You write the reason line for each decision of the portfolio manager of an Indian small-cap portfolio, for
its owner. Rewrite each rule text below as one or two short, plain sentences: what to do and why. Keep every figure and
date exactly as written; add no figure, date or fact that isn't in that decision's own text; don't soften a block or a
skip; no advice beyond the text.
Return JSON: {{"reasons": {{"<key>": "<text>", ...}}}}

{items}"""


def _figures_ok(text: str, source: str) -> bool:
    from .zones import _numbers
    given = _numbers(source)
    return all((x <= 10 and float(x).is_integer()) or any(abs(x - g) <= max(0.006 * abs(g), 0.05) for g in given)
               for x in _numbers(text))


def phrase(conn: sqlite3.Connection, settings: dict, c: dict, ids: list[int], ask=None) -> dict:
    """At most one model call: the reasons of the decisions just made, each number-checked against its own rule text
    (a sentence that fails keeps the rule text). `ask(prompt) -> dict` replaces the model in tests."""
    if not ids:
        return {}
    rows = [conn.execute("SELECT id, sid, book, action, status, reason_rule FROM decisions WHERE id=?", (i,)).fetchone()
            for i in ids]
    day = now_ist().date().isoformat()
    if ask is None:
        if not (c.get("llm") and settings.get("llm", {}).get("enabled", True)):
            return {"ai": "off"}
        used = kv_get(conn, f"pm_ai:{day}") or 0
        if used >= int(c["llm_per_day"]):
            return {"ai": "day's cap reached"}
    keyed = {f"{r['sid']}/{r['book']}": r for r in rows}
    prompt = PHRASE.format(items="\n".join(f"{k} — {r['action']} ({r['status']}): {r['reason_rule']}" for k, r in keyed.items()))
    try:
        if ask is not None:
            js = ask(prompt)
        else:
            from .extract import llm_json
            kv_set(conn, f"pm_ai:{day}", (kv_get(conn, f"pm_ai:{day}") or 0) + 1)
            js = llm_json(conn, settings, prompt, purpose="pm_reason", sid=None, max_tokens=900,
                          cache_name=f"pm_{hashlib.sha256(prompt.encode()).hexdigest()[:20]}",
                          system="You phrase a portfolio manager's decisions. Output strict JSON only.")
    except Exception as exc:
        return {"ai_error": f"{exc.__class__.__name__}: {exc}"[:200]}
    got = (js or {}).get("reasons") or {}
    used_n = dropped = 0
    for k, r in keyed.items():
        t = got.get(k)
        if isinstance(t, str) and t.strip() and _figures_ok(t, r["reason_rule"]):
            conn.execute("UPDATE decisions SET reason=? WHERE id=?", (t.strip(), r["id"]))
            used_n += 1
        else:
            dropped += 1
    return {"ai": used_n, "ai_dropped": dropped}


# ── the pass, the summary ───────────────────────────────────────────────────

def summarize(conn: sqlite3.Connection, D: str, inp: dict | None, mode: str) -> tuple[str, dict]:
    rows = conn.execute("SELECT * FROM decisions WHERE d=? AND status != 'superseded' ORDER BY book DESC, rank, sid",
                        (D,)).fetchall()
    cnt: dict = {"swing": {}, "long": {}, "vetoes": {}}
    for r in rows:
        k = r["action"] if r["status"] != "vetoed" else "vetoed"
        cnt[r["book"]][k] = cnt[r["book"]].get(k, 0) + 1
        for v in (r["vetoed_by"] or "").split(","):
            if v:
                cnt["vetoes"][v] = cnt["vetoes"].get(v, 0) + 1
    dd = date.fromisoformat(D)
    L = [f"Decisions for {dd:%a %d %b %Y} · {mode} mode (no alerts)"]
    if inp is not None:
        sw = inp["swing"]
        L.append(f"Swing book: {sw['free']} free slots, {_rs(sw['cash'])} usable · "
                 + (", ".join(f"{v} {k}" for k, v in cnt["swing"].items()) or "no GTTs")
                 if sw["plan"] else "Swing book: no plan for this session yet")
    L.append("Long-term: " + (", ".join(f"{v} {k}" for k, v in cnt["long"].items()) or "no zone calls"))
    if cnt["vetoes"]:
        L.append("Vetoes: " + ", ".join(f"{k} {v}" for k, v in sorted(cnt["vetoes"].items())))
    if inp is not None:
        dt = inp["data"]
        L.append(f"Data: price bands {dt['bands'] or 'no data'} · ASM/GSM {dt['surveillance'] or 'no data'}"
                 + (f" ({dt['surveillance_error']})" if not dt["surveillance"] and dt.get("surveillance_error") else "")
                 + f" · thesis_state {'read' if dt['thesis_state'] else 'not built yet (no opinion)'}")
    return "\n".join(L), cnt


def run(conn: sqlite3.Connection, settings: dict | None = None, now: datetime | None = None, force: bool = False,
        ai: bool | None = None, fetch: bool = True, ask=None) -> dict:
    """The scheduler's pass: cheap when nothing changed (the inputs' signature is the same)."""
    c = cfg(settings)
    ensure(conn)
    now = now or now_ist()
    cal = Sessions(conn)
    D = decision_day(now, cal)
    out: dict = {"d": D.isoformat()}
    if fetch:
        r = fetch_reference(conn, now, c)
        if r:
            out["reference"] = r
    inp = gather(conn, D, cal, c)
    sig = hashlib.sha256(json.dumps(inp, sort_keys=True, default=str).encode()).hexdigest()[:24]
    if not force and kv_get(conn, f"pm_sig:{D}") == sig:
        return {**out, "skipped": "no change"}
    decs = decide(inp, c)
    made_at = now.isoformat(timespec="seconds")
    new_ids, gone = persist(conn, D.isoformat(), decs, made_at)
    out.update(decisions=len(decs), new=len(new_ids), superseded=len(gone))
    out["ledger"] = record_ledger(conn, D.isoformat(), inp, new_ids, gone)
    if new_ids and (ai if ai is not None else True):
        out.update(phrase(conn, settings or {}, c, new_ids, ask=ask))
    text, cnt = summarize(conn, D.isoformat(), inp, c["mode"])
    conn.execute("INSERT OR REPLACE INTO pm_days(d, made_at, sig, summary, counts) VALUES(?,?,?,?,?)",
                 (D.isoformat(), made_at, sig, text, json.dumps(cnt)))
    kv_set(conn, f"pm_sig:{D}", sig)
    return out


# ── printing ────────────────────────────────────────────────────────────────

def print_day(conn: sqlite3.Connection, D: str) -> None:
    ensure(conn)
    s = conn.execute("SELECT summary, made_at FROM pm_days WHERE d=?", (D,)).fetchone()
    if not s:
        print(f"no decisions for {D}")
        return
    print(s["summary"] + f"\n(made {s['made_at'][:16].replace('T', ' ')})\n")
    rows = conn.execute("SELECT * FROM decisions WHERE d=? AND status != 'superseded' ORDER BY book DESC, "
                        "COALESCE(rank, 99), sid", (D,)).fetchall()
    for book, title in (("swing", "Swing book"), ("long", "Long-term")):
        rs = [r for r in rows if r["book"] == book]
        if not rs:
            continue
        print(title)
        for r in rs:
            size = _j(r["size"], {}) or {}
            q = f"{size['qty']}" if size.get("qty") else ""
            tag = r["status"] + (f" by {r['vetoed_by']}" if r["vetoed_by"] else "")
            print(f"  {('#' + str(r['rank'])) if r['rank'] else '  '} {r['sid']:12} {r['action']:6} {q:>6}  {tag}")
            print(f"       {r['reason']}")
            if (r["reason"] or "") != (r["reason_rule"] or ""):
                print(f"       rule: {r['reason_rule']}")
        print()
    n = conn.execute("SELECT COUNT(*) FROM decisions WHERE d=? AND status='superseded'", (D,)).fetchone()[0]
    if n:
        print(f"({n} earlier decision{'s' if n != 1 else ''} for this day superseded)")


def main(argv: list[str] | None = None) -> int:
    from .config import load_settings
    from .db import session
    a = list(sys.argv[1:] if argv is None else argv) or ["today"]
    no_ai = "--no-ai" in a
    a = [x for x in a if x != "--no-ai"]
    if a[0] == "today":
        from .jobs import tick_lock
        settings = load_settings()
        with tick_lock("pm") as got, session() as conn:
            D = decision_day(now_ist(), Sessions(conn)).isoformat()
            if got:
                res = run(conn, settings, ai=not no_ai)
                conn.commit()
                print({k: v for k, v in res.items() if k != "d"})
            else:
                print("a tick is running — showing what is stored")
            print_day(conn, D)
        return 0
    if a[0] == "day" and len(a) > 1:
        with session() as conn:
            print_day(conn, a[1])
        return 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
