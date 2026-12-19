"""
The market tool: global and Indian conditions a small-cap investor reads before the stock — as observations.

  global   ICE dollar index, Brent crude, USD/INR, US 10-year yield, gold, S&P 500 (Yahoo Finance daily chart API, the
           same series any chart site shows; one request per series a day)
  India    Nifty 50, India VIX (Yahoo), FII / DII cash-market net flows (NSE's daily FII/DII report), the holdings'
           breadth regime (breadth.py), sector cards' 1-month moves against your allocation (sectors.py), and the
           policy cards of the last 7 days (policy.py)
Each series is kept in `macro_series` (series, d, value) so the history grows; `summary()` turns it into lines with the
1-week / 1-month / 3-month change and where the level sits in its 1-year range. No model, no view — the brief's agent
reads these and says what they mean for the companies it covers.

    python -m tracker.agent.macro fetch      # the day's values
    python -m tracker.agent.macro show       # the summary
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone

from ..db import kv_get, kv_set
from ..util import now_ist

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d"
SERIES = {                       # name → (Yahoo symbol, unit, what a rise usually means for Indian small caps)
    "DXY": ("DX-Y.NYB", "", "a stronger dollar has meant foreign money leaving emerging markets"),
    "Brent": ("BZ=F", "$", "costlier crude: input costs for chemicals, paints, plastics, airlines, OMC margins; a wider deficit"),
    "USDINR": ("INR=X", "₹", "a weaker rupee: helps exporters (IT, pharma, chemicals), hurts importers of raw material"),
    "US10Y": ("^TNX", "%", "higher US yields have pulled money out of richly valued growth stocks"),
    "Gold": ("GC=F", "$", "risk-off demand; jewellers' inventory gains"),
    "SP500": ("^GSPC", "", "global risk appetite"),
    "Nifty50": ("^NSEI", "", "the large-cap market"),
    "IndiaVIX": ("^INDIAVIX", "", "expected volatility; spikes came with small-cap sell-offs"),
}
DDL = ["CREATE TABLE IF NOT EXISTS macro_series (series TEXT NOT NULL, d TEXT NOT NULL, value REAL, PRIMARY KEY (series, d))"]


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)


def _yahoo(http, sym: str) -> list[tuple[str, float]]:
    from urllib.parse import quote
    r = http.get(YAHOO.format(sym=quote(sym)), headers={"Accept": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"{sym}: HTTP {r.status_code}")
    res = (r.json().get("chart") or {}).get("result") or []
    if not res:
        raise RuntimeError(f"{sym}: no data")
    ts = res[0].get("timestamp") or []
    cl = ((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    off = (res[0].get("meta") or {}).get("gmtoffset") or 0
    out = []
    for t, c in zip(ts, cl):
        if c is not None:
            out.append((datetime.fromtimestamp(t + off, timezone.utc).date().isoformat(), float(c)))
    return out


def _fii_dii(http) -> list[tuple[str, str, float]]:
    """NSE's provisional cash-market FII / DII net (₹ Cr) for the latest day."""
    from ..live import _nse
    data = _nse(http, "fiidiiTradeReact")
    out = []
    for row in data or []:
        cat = (row.get("category") or "").upper()
        try:
            d = datetime.strptime(row.get("date"), "%d-%b-%Y").date().isoformat()
            v = float(str(row.get("netValue")).replace(",", ""))
        except (TypeError, ValueError):
            continue
        out.append(("FII_net" if "FII" in cat or "FPI" in cat else "DII_net", d, v))
    return out


def fetch(conn: sqlite3.Connection, http=None) -> dict:
    ensure(conn)
    if http is None:
        from ..config import USER_AGENT
        from ..util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    got, errors = 0, []
    for name, (sym, _, _) in SERIES.items():
        try:
            for d, v in _yahoo(http, sym):
                conn.execute("INSERT OR REPLACE INTO macro_series VALUES(?,?,?)", (name, d, v))
            got += 1
        except Exception as exc:                            # noqa: BLE001
            errors.append(f"{name}: {exc}"[:120])
    try:
        for name, d, v in _fii_dii(http):
            conn.execute("INSERT OR REPLACE INTO macro_series VALUES(?,?,?)", (name, d, v))
        got += 1
    except Exception as exc:                                # noqa: BLE001
        errors.append(f"FII/DII: {exc}"[:120])
    kv_set(conn, "macro_fetched_at", now_ist().isoformat(timespec="seconds"))
    conn.commit()
    return {"series": got, "errors": errors}


def _series(conn, name: str) -> list[tuple[str, float]]:
    return [(r[0], r[1]) for r in conn.execute("SELECT d, value FROM macro_series WHERE series=? ORDER BY d", (name,))]


def _chg(vals: list[tuple[str, float]], days: int) -> float | None:
    if not vals:
        return None
    last_d = date.fromisoformat(vals[-1][0])
    past = [v for d, v in vals if date.fromisoformat(d) <= last_d - timedelta(days=days)]
    return round((vals[-1][1] / past[-1] - 1) * 100, 2) if past and past[-1] else None


def summary(conn: sqlite3.Connection, settings: dict | None = None) -> dict:
    ensure(conn)
    out: dict = {"global": [], "flows": None, "breadth": None, "sectors": None, "policy": [],
                 "fetched_at": kv_get(conn, "macro_fetched_at")}
    for name, (_, unit, meaning) in SERIES.items():
        v = _series(conn, name)
        if not v:
            continue
        yr = [x for _, x in v[-252:]]
        lo, hi = min(yr), max(yr)
        out["global"].append({"name": name, "d": v[-1][0], "value": round(v[-1][1], 2), "unit": unit,
                              "w1": _chg(v, 7), "m1": _chg(v, 30), "m3": _chg(v, 91),
                              "range_pos": round((v[-1][1] - lo) / (hi - lo) * 100) if hi > lo else None,
                              "rise_means": meaning})
    flows = {}
    for name in ("FII_net", "DII_net"):
        v = _series(conn, name)
        if v:
            last20 = v[-20:]
            flows[name] = {"d": v[-1][0], "day": round(v[-1][1]), "sum_known": round(sum(x for _, x in last20)),
                           "days_known": len(last20)}
    out["flows"] = flows or None
    try:
        b = kv_get(conn, "market_breadth") or {}
        if b:
            rows = b.get("rows") or []
            last = rows[-1] if rows else {}
            out["breadth"] = {"regime": b.get("label"), "since": b.get("since"), "sessions": b.get("sessions"),
                              "green": last.get("g"), "red": last.get("r"), "above_dma50_pct": round((last.get("a50") or 0) * 100)}
    except Exception:                                       # noqa: BLE001
        pass
    try:
        from .. import sectors
        sb = sectors.build(conn)
        items = [it for g in sb.get("groups", []) if g.get("key") == "sectors" for it in g["items"] if it.get("ret")]
        bench = (sb.get("benches") or {}).get("Nifty Smallcap 250") or {}
        def row(it):
            return {"sector": it["label"], "m1": it["ret"].get("m1"), "m3": it["ret"].get("m3"),
                    "your_pct": (it.get("alloc") or {}).get("pct"), "your_n": (it.get("alloc") or {}).get("n"),
                    "from_high": it.get("from_high")}
        rs = sorted(items, key=lambda it: -(it["ret"].get("m1") or -99))
        out["sectors"] = {"leaders": [row(i) for i in rs[:5]], "laggards": [row(i) for i in rs[-5:]],
                          "smallcap250_m1": (bench.get("ret") or {}).get("m1") if isinstance(bench, dict) else None,
                          "your_biggest": [row(i) for i in sorted(items, key=lambda it: -((it.get("alloc") or {}).get("pct") or 0))[:5]]}
    except Exception as exc:                                # noqa: BLE001
        out["sectors"] = {"error": f"{exc.__class__.__name__}"}
    since = (now_ist() - timedelta(days=7)).isoformat()
    for r in conn.execute("SELECT e.ts, e.title, e.detail, e.data FROM events e WHERE e.type='policy_release' AND e.ts>=? "
                          "ORDER BY e.ts DESC LIMIT 8", (since,)):
        d = json.loads(r["data"]) if r["data"] else {}
        out["policy"].append({"d": r["ts"][:10], "title": (r["title"] or "")[:140],
                              "companies": [f"{x.get('sid')} {x.get('impact', '')}".strip() for x in
                                            ((d.get("table") or {}).get("rows") or []) if isinstance(x, dict)][:8]})
    return out


def as_lines(s: dict) -> list[str]:
    out = []
    for g in s.get("global") or []:
        out.append(f"{g['name']} {g['unit']}{g['value']} ({g['d']}): 1w {g['w1']}%, 1m {g['m1']}%, 3m {g['m3']}%, "
                   f"{g['range_pos']}% of its 1-year range — a rise: {g['rise_means']}")
    for k, f in (s.get("flows") or {}).items():
        out.append(f"{k}: ₹{f['day']:,} Cr on {f['d']}; ₹{f['sum_known']:,} Cr over the {f['days_known']} days on record")
    b = s.get("breadth")
    if b:
        out.append(f"Holdings' breadth: {b['regime']} since {b['since']} — {b['above_dma50_pct']}% above their 50-day line, "
                   f"{b['green']} green / {b['red']} red last session")
    sec = s.get("sectors") or {}
    if sec.get("leaders"):
        out.append("Sectors leading 1m: " + ", ".join(f"{x['sector']} {x['m1']}% (you {x['your_pct'] or 0}%)" for x in sec["leaders"]))
        out.append("Sectors lagging 1m: " + ", ".join(f"{x['sector']} {x['m1']}% (you {x['your_pct'] or 0}%)" for x in sec["laggards"]))
        out.append("Your biggest sectors: " + ", ".join(f"{x['sector']} {x['your_pct']}% ({x['m1']}% 1m)" for x in sec["your_biggest"]))
    for p in s.get("policy") or []:
        out.append(f"Policy {p['d']}: {p['title']}" + (f" → {', '.join(c for c in p['companies'] if c)}" if p["companies"] else ""))
    return out


def _main(argv: list[str]) -> int:
    from ..db import connect
    conn = connect()
    if argv and argv[0] == "fetch":
        print(fetch(conn))
    print("\n".join(as_lines(summary(conn))))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
