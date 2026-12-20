"""
Learning from the price, without turning observation into prediction (the owner's design, 20 Dec 2026).

Outcomes  every company in every brief (shown and local) carries 1–4 signal tags {kind, lean}. 5, 10 and 20 sessions later
          the stock's return against the median of the held and watched stocks over the same sessions is recorded
          (`agent_outcomes`). `signal_stats` then says which kinds of observation came before moves — for these stocks,
          with these sources — and which were noise; the brief's ordering and your lessons can lean on it. Small samples
          until ~44 sessions: read the n.
Post-mortems  every 10 sessions: each held / watched stock that beat or lagged that median by 10%+ over the window gets one
          gpt-4.1 review of what the tracker knew before (the cards, the briefs' lines and tags, the filings) and what came
          out during and after (filings, news headlines):
            foreseen      the brief had it, the right way
            contradicted  the brief leaned the other way — why
            missed        the data was there, the brief didn't surface it (→ a lesson for the agent)
            unexplained   the trigger is not in the tracker's data (→ a data gap for the owner / the code)
          Lessons go to the agent's memory (source 'postmortem'); data gaps are listed on the Brief page.

    python -m tracker.agent.learn outcomes
    python -m tracker.agent.learn stats [--h 10]
    python -m tracker.agent.learn postmortems [--force]
    python -m tracker.agent.learn postmortem SID --from D --to D      # one stock, any window (a look back)
"""
from __future__ import annotations

import html
import json
import re
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

from ..db import kv_get, kv_set
from ..util import now_ist
from . import memory

HORIZONS = (5, 10, 20)
WINDOW = 10
MIN_MOVE = 0.10
DDL = [
    """CREATE TABLE IF NOT EXISTS agent_outcomes (brief_id INTEGER NOT NULL, variant TEXT, d TEXT, sid TEXT NOT NULL, kind TEXT NOT NULL,
        lean TEXT, h INTEGER NOT NULL, ret REAL, excess REAL, hit INTEGER, PRIMARY KEY (brief_id, sid, kind, h))""",
    """CREATE TABLE IF NOT EXISTS agent_postmortems (id INTEGER PRIMARY KEY AUTOINCREMENT, d_from TEXT, d_to TEXT, sid TEXT,
        move REAL, verdict TEXT, what_moved TEXT, known_before TEXT, lesson TEXT, lesson_scope TEXT, data_gap TEXT,
        created_at TEXT, UNIQUE (d_from, d_to, sid))""",
]


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)
    memory.ensure(conn)


# ── prices ──────────────────────────────────────────────────────────────────

def sessions_after(conn, d: str, n: int) -> str | None:
    rows = [r[0] for r in conn.execute("SELECT DISTINCT d FROM prices WHERE exch='NSE' AND d>? ORDER BY d LIMIT ?", (d, n))]
    return rows[-1] if len(rows) == n else None


def sessions_before(conn, d: str, n: int) -> str | None:
    rows = [r[0] for r in conn.execute("SELECT DISTINCT d FROM prices WHERE exch='NSE' AND d<? ORDER BY d DESC LIMIT ?", (d, n))]
    return rows[-1] if len(rows) == n else None


def _codes(conn) -> dict[str, tuple[str, str]]:
    out = {}
    for r in conn.execute("SELECT sid, price_exch, nse_symbol, bse_code FROM stocks WHERE in_portfolio=1 OR in_watchlist=1"):
        code = r["nse_symbol"] if r["price_exch"] == "NSE" else r["bse_code"]
        if code:
            out[r["sid"]] = (r["price_exch"], code)
    return out


def closes(conn, d: str) -> dict[tuple[str, str], float]:
    """The close on `d` (or the last one before it, for a stock that didn't trade)."""
    out = {}
    for r in conn.execute("SELECT p.exch, p.code, p.close FROM prices p JOIN (SELECT exch, code, MAX(d) md FROM prices "
                          "WHERE d<=? AND d>=? GROUP BY exch, code) m ON m.exch=p.exch AND m.code=p.code AND m.md=p.d",
                          (d, (date.fromisoformat(d) - timedelta(days=10)).isoformat())):
        if r["close"]:
            out[(r["exch"], r["code"])] = r["close"]
    return out


def returns(conn, d0: str, d1: str) -> tuple[dict[str, float], float | None]:
    """{sid: return} over d0 → d1 for held / watched stocks, and their median (the yardstick)."""
    a, b, codes = closes(conn, d0), closes(conn, d1), _codes(conn)
    out = {sid: b[k] / a[k] - 1 for sid, k in codes.items() if k in a and k in b and a[k]}
    return out, (statistics.median(out.values()) if out else None)


# ── outcomes of the signal tags ─────────────────────────────────────────────

def outcomes(conn: sqlite3.Connection) -> dict:
    ensure(conn)
    cache: dict[tuple[str, int], tuple] = {}
    n = 0
    for b in conn.execute("SELECT id, d, variant, data FROM agent_briefs WHERE status IN ('published','shadow','superseded')"):
        data = json.loads(b["data"] or "{}")
        for h in HORIZONS:
            end = sessions_after(conn, b["d"], h)
            if not end:
                continue
            if (b["d"], h) not in cache:
                cache[(b["d"], h)] = returns(conn, b["d"], end)
            rets, med = cache[(b["d"], h)]
            for s in data.get("stocks") or []:
                sid = s.get("sid")
                if sid not in rets or med is None:
                    continue
                ex = rets[sid] - med
                for sg in s.get("signals") or [{"kind": "other", "lean": "0"}]:
                    lean = sg.get("lean", "0")
                    hit = None if lean == "0" else int((ex > 0) == (lean == "+"))
                    cur = conn.execute("INSERT OR IGNORE INTO agent_outcomes VALUES(?,?,?,?,?,?,?,?,?,?)",
                                       (b["id"], b["variant"], b["d"], sid, sg.get("kind", "other"), lean, h,
                                        round(rets[sid], 4), round(ex, 4), hit))
                    n += cur.rowcount
    conn.commit()
    return {"new": n}


def signal_stats(conn, h: int = 10) -> dict:
    """By kind and lean: how many, the median excess return, and how often the lean was right; by design: the hit rate."""
    ensure(conn)
    kinds: dict[tuple, list] = {}
    designs: dict[str, list] = {}
    for r in conn.execute("SELECT o.* FROM agent_outcomes o JOIN agent_briefs b ON b.id=o.brief_id "
                          "WHERE o.h=? AND b.status IN ('published','shadow')", (h,)):
        kinds.setdefault((r["kind"], r["lean"]), []).append(r)
        if r["hit"] is not None:
            designs.setdefault(r["variant"], []).append(r["hit"])
    rows = []
    for (k, lean), rs in kinds.items():
        hits = [r["hit"] for r in rs if r["hit"] is not None]
        rows.append({"kind": k, "lean": lean, "n": len(rs), "median_excess": round(statistics.median(r["excess"] for r in rs) * 100, 1),
                     "hit_pct": round(sum(hits) / len(hits) * 100) if hits else None})
    rows.sort(key=lambda x: -x["n"])
    return {"h": h, "kinds": rows,
            "designs": {v: {"n": len(x), "hit_pct": round(sum(x) / len(x) * 100)} for v, x in designs.items() if x}}


# ── post-mortems ────────────────────────────────────────────────────────────

PM = """You review, after the fact, what an investor's tracker knew about one stock that moved a lot. Use ONLY the material
below — dates matter: something published after a leg of the move cannot have caused that leg.
First explain each big leg of the move (listed below with its date): the dated filing or headline that came just before or on
that day, or "not found". A headline that only reports the move ("surges 16%", "investor X gains ₹71 crore"), or that
repeats results already filed earlier (see LATEST RESULTS), is an effect or old news — not the cause; say "not found" then.
Then the overall verdict:
  foreseen      a brief written before the move had the reason, leaning the right way (impossible if no brief is listed)
  contradicted  a brief leaned the other way (say which line, and what it missed)
  missed        the reason was in the tracker's data before the move, but no brief surfaced it
  unexplained   the reason for the biggest leg is not in the material below
Return JSON {{"legs": [{{"d": "date", "move": "as given", "cause": "the dated item, or not found"}}],
"verdict": "...", "what_moved_it": "one or two lines", "known_before": ["what the tracker knew before the first leg that
mattered (from the card or filings dated before it)"], "lesson": "one instruction for the analyst that would have helped,
or empty", "lesson_scope": "general | stock", "data_gap": "what data the tracker should start reading, or empty"}}

STOCK: {sid} — {name}. Window {d0} → {d1}: {move:+.1f}% against the median of the investor's stocks ({ret:+.1f}% absolute).

THE PRICE, SESSION BY SESSION (close, change, volume against its 20-session median):
{path}

BIG LEGS: {legs}

LATEST RESULTS ON RECORD BEFORE THE WINDOW:
{results}

THE TRACKER'S CARD BEFORE THE MOVE ({card_d}):
{card}

WHAT THE BRIEFS SAID IN THE WINDOW:
{briefs}

CHANGES THE TRACKER RECORDED IN THE WINDOW:
{changes}

FILINGS AND EVENTS (dated):
{events}

NEWS HEADLINES (Google News, dated; searched for each leg's days and for the whole window):
{news}"""


def _news(http, name: str, d0: str, d1: str) -> list[str]:
    """Headlines dated d0 − 3 days … d1 + 1 day; Google News' after: / before: operators find older items too."""
    from ..movers import NEWS_URL
    short = re.sub(r"\s*\b(limited|ltd)\b\.?\s*$", "", name.strip(), flags=re.I).strip() or name
    qa = (date.fromisoformat(d0) - timedelta(days=3)).isoformat()
    qb = (date.fromisoformat(d1) + timedelta(days=2)).isoformat()
    try:
        r = http.get(NEWS_URL.format(q=quote_plus(f'"{short}" after:{qa} before:{qb}')))
    except Exception:                                       # noqa: BLE001
        return []
    if r.status_code != 200:
        return []
    a = datetime.fromisoformat(d0 + "T00:00:00+05:30") - timedelta(days=3)
    b = datetime.fromisoformat(d1 + "T23:59:59+05:30") + timedelta(days=1)
    out = []
    for item in re.findall(r"<item>(.*?)</item>", r.text, re.S)[:40]:
        t = re.search(r"<title>(.*?)</title>", item, re.S)
        pub = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        try:
            when = parsedate_to_datetime(pub.group(1)) if pub else None
        except (TypeError, ValueError):
            when = None
        if t and when and a <= when <= b:
            title = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1))).strip()
            out.append(f"{when.strftime('%d %b')}: {title}")
    return out[:12]


def price_path(conn, sid: str, d0: str, d1: str) -> tuple[str, list[dict]]:
    """The window's sessions as text, and its big legs: a close 5%+ either way, or 3× volume with a 3%+ move (top 4)."""
    r = conn.execute("SELECT price_exch, nse_symbol, bse_code FROM stocks WHERE sid=?", (sid,)).fetchone()
    if not r:
        return "(no prices)", []
    code = r["nse_symbol"] if r["price_exch"] == "NSE" else r["bse_code"]
    start = (date.fromisoformat(d0) - timedelta(days=45)).isoformat()
    rows = conn.execute("SELECT d, close, volume FROM prices WHERE exch=? AND code=? AND d BETWEEN ? AND ? ORDER BY d",
                        (r["price_exch"], code, start, d1)).fetchall()
    lines, legs = [], []
    for i, x in enumerate(rows):
        if x["d"] < d0 or i == 0:
            continue
        prev = rows[i - 1]["close"]
        vols = [y["volume"] for y in rows[max(0, i - 20):i] if y["volume"]]
        vx = round(x["volume"] / statistics.median(vols), 1) if vols and x["volume"] else None
        chg = (x["close"] / prev - 1) * 100 if prev else 0
        lines.append(f"{x['d']} ₹{x['close']:,.2f} {chg:+.1f}%" + (f" {vx}×" if vx else ""))
        if abs(chg) >= 5 or (vx and vx >= 3 and abs(chg) >= 3):
            legs.append({"d": x["d"], "chg": round(chg, 1), "vol_x": vx})
    legs = sorted(legs, key=lambda g: -abs(g["chg"]))[:4]
    return "\n".join(lines), sorted(legs, key=lambda g: g["d"])


def postmortem(conn, settings: dict, sid: str, d0: str, d1: str, http=None, move: tuple | None = None) -> dict:
    from ..extract import llm_json
    from . import observe
    ensure(conn)
    if http is None:
        from ..config import USER_AGENT
        from ..util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    if move is None:
        rets, med = returns(conn, d0, d1)
        move = (rets.get(sid, 0) - (med or 0), rets.get(sid, 0))
    name = (conn.execute("SELECT name FROM stocks WHERE sid=?", (sid,)).fetchone() or {"name": sid})["name"]
    path, legs = price_path(conn, sid, d0, d1)
    c = conn.execute("SELECT d, data FROM observations WHERE sid=? AND d<=? ORDER BY d DESC LIMIT 1", (sid, d0)).fetchone()
    card_txt = observe.as_text(json.loads(c["data"]))[:6000] if c else "(no card on record before the move — the cards start 18 Dec 2026)"
    bl = []
    for b in conn.execute("SELECT d, variant, data FROM agent_briefs WHERE d BETWEEN ? AND ? AND status IN ('published','shadow') "
                          "ORDER BY d", (d0, d1)):
        for s in json.loads(b["data"]).get("stocks") or []:
            if s.get("sid") == sid:
                lines = [s.get("why_now", "")] + [f"{k}: {x}" for k in ("L1", "L2", "L3", "L4", "watch") for x in s.get(k) or []]
                bl.append(f"[{b['d']} {b['variant']}] " + " | ".join(lines)[:1200] + f" | tags {s.get('signals')}")
    ch = [f"{r['d']} {r['level']} {r['text']}" for r in conn.execute(
        "SELECT d, level, text FROM obs_changes WHERE sid=? AND d BETWEEN ? AND ? ORDER BY d", (sid, d0, d1))]
    ev = []
    for tbl in ("events", "events_archive"):
        try:
            ev += [f"{r['d']} [{r['kind']}/{r['type']}] {r['title']}" for r in conn.execute(
                f"SELECT d, kind, type, title FROM {tbl} WHERE sid=? AND d BETWEEN ? AND ? AND severity IN ('medium','high') "
                "AND type NOT IN ('daily_technicals','zone_verdict','zone_base')", (sid, (date.fromisoformat(d0) - timedelta(days=5)).isoformat(), d1))]
        except sqlite3.OperationalError:
            pass
    rr = conn.execute("SELECT r.period, e.d, e.title FROM results_reviews r LEFT JOIN events e ON e.id=r.event_id WHERE r.sid=? "
                      "AND COALESCE(e.d, r.updated_at) <= ? ORDER BY r.period_end DESC LIMIT 2", (sid, d0)).fetchall()
    results = "\n".join(f"{x['period']} filed {x['d']}: {x['title']}" for x in rr) or "(none on record)"
    news = []
    for lg in legs:
        news += _news(http, name, lg["d"], lg["d"])
    news += _news(http, name, d0, d1)
    news = list(dict.fromkeys(news))[:30]
    legs_txt = "; ".join(f"{lg['d']} {lg['chg']:+.1f}% on {lg['vol_x']}× volume" for lg in legs) or "none above 5%"
    data = llm_json(conn, settings, PM.format(sid=sid, name=name, d0=d0, d1=d1, move=move[0] * 100, ret=move[1] * 100,
                                              path=path, legs=legs_txt, results=results,
                                              card_d=c["d"] if c else "-", card=card_txt, briefs="\n".join(bl) or "(no brief mentioned it)",
                                              changes="\n".join(ch[:30]) or "(none)", events="\n".join(sorted(set(ev))[:40]) or "(none)",
                                              news="\n".join(news) or "(none found)"),
                    purpose="agent_postmortem", sid=sid, max_tokens=900)
    verdict = (data.get("verdict") or "unexplained").lower()
    if verdict == "foreseen" and not bl:
        verdict = "missed"                                 # no brief existed: nothing was foreseen
    out = {"sid": sid, "move": round(move[0] * 100, 1), "verdict": verdict, "what_moved": data.get("what_moved_it"),
           "legs": data.get("legs") or [],
           "known_before": data.get("known_before") or [], "lesson": (data.get("lesson") or "").strip(),
           "scope": data.get("lesson_scope") or "stock", "data_gap": (data.get("data_gap") or "").strip(), "news": news}
    conn.execute("INSERT OR REPLACE INTO agent_postmortems(d_from, d_to, sid, move, verdict, what_moved, known_before, lesson, "
                 "lesson_scope, data_gap, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                 (d0, d1, sid, out["move"], verdict, out["what_moved"], json.dumps(out["known_before"], ensure_ascii=False),
                  out["lesson"], out["scope"], out["data_gap"], now_ist().isoformat(timespec="seconds")))
    if out["lesson"] and verdict in ("missed", "contradicted"):
        memory.lesson(conn, f"[post-mortem {sid} {d0}→{d1}, {verdict}] {out['lesson']}",
                      scope="general" if out["scope"] == "general" else sid, source="postmortem")
    conn.commit()
    return out


def postmortems(conn: sqlite3.Connection, settings: dict, force: bool = False, limit: int = 12) -> dict:
    """Every WINDOW sessions (counted from the first brief): the big movers of the window, reviewed."""
    ensure(conn)
    first = conn.execute("SELECT MIN(d) FROM agent_briefs").fetchone()[0]
    latest = conn.execute("SELECT MAX(d) FROM prices WHERE exch='NSE'").fetchone()[0]
    if not first or not latest:
        return {"skipped": "no briefs yet"}
    last = kv_get(conn, "agent_postmortem_to") or first
    d1 = sessions_after(conn, last, WINDOW)
    if not d1 and not force:
        return {"skipped": f"next after {WINDOW} sessions from {last}"}
    d1 = d1 or latest
    d0 = last
    rets, med = returns(conn, d0, d1)
    if med is None:
        return {"skipped": "no prices"}
    movers = sorted(((sid, r - med, r) for sid, r in rets.items() if abs(r - med) >= MIN_MOVE), key=lambda x: -abs(x[1]))[:limit]
    done = []
    for sid, ex, r in movers:
        try:
            done.append(postmortem(conn, settings, sid, d0, d1, move=(ex, r)))
        except Exception as exc:                            # noqa: BLE001
            done.append({"sid": sid, "error": str(exc)[:200]})
    kv_set(conn, "agent_postmortem_to", d1)
    conn.commit()
    return {"from": d0, "to": d1, "reviewed": len(done),
            "verdicts": {v: sum(1 for x in done if x.get("verdict") == v) for v in ("foreseen", "contradicted", "missed", "unexplained")}}


def recent(conn, limit: int = 30) -> list[dict]:
    ensure(conn)
    return [dict(r) for r in conn.execute("SELECT * FROM agent_postmortems ORDER BY id DESC LIMIT ?", (limit,))]


def _main(argv: list[str]) -> int:
    import argparse
    from ..config import load_settings
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.learn")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("outcomes")
    s = sub.add_parser("stats")
    s.add_argument("--h", type=int, default=10)
    p = sub.add_parser("postmortems")
    p.add_argument("--force", action="store_true")
    one = sub.add_parser("postmortem")
    one.add_argument("sid")
    one.add_argument("--from", dest="d0", required=True)
    one.add_argument("--to", dest="d1", required=True)
    a = ap.parse_args(argv)
    conn = connect()
    st = load_settings()
    if a.cmd == "outcomes":
        print(outcomes(conn))
    elif a.cmd == "stats":
        print(json.dumps(signal_stats(conn, a.h), indent=1))
    elif a.cmd == "postmortems":
        print(json.dumps(postmortems(conn, st, a.force), indent=1, ensure_ascii=False))
    else:
        print(json.dumps(postmortem(conn, st, a.sid, a.d0, a.d1), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
