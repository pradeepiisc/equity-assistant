"""
Intraday prices every 15 minutes in market hours, for every held and watched stock — the input of the price zones
(zones.py). Public exchange pages, the tracker's own honest user agent, one request a second per host:

  NSE  live-analysis-stocksTraded   every NSE stock that traded today: last price, previous close, volume (one call)
       live-analysis-emerge         the SME board, with the day's open, high and low (one call)
       allIndices                   Nifty 50, Smallcap 250, Microcap 250, SME Emerge: the market's move today
  BSE  getScripHeaderData           one call per BSE-priced stock: open, high, low, last price
       StockTrading                 its volume — only for a stock that moved 3%+ or sits near one of its levels

Main-board stocks come without the day's high and low, so the tracker keeps the lowest and highest price it has
seen today (its own 15-minute readings): their range is a little narrower than the exchange's. The evening
bhavcopy (prices.py) stays the official record; nothing here touches the prices table. Readings older than 30 days
are dropped from live_quotes; bars.py has copied each one into live_bars, which is kept for good.
"""
from __future__ import annotations

import sqlite3
import statistics
from datetime import datetime, timedelta

from .db import kv_get, kv_set
from .util import Http, now_ist, to_float

NSE_PAGE = "https://www.nseindia.com/market-data/stocks-traded"        # sets the session cookies
NSE_API = "https://www.nseindia.com/api/"
BSE_API = "https://api.bseindia.com/BseIndiaAPI/api/"
SERIES = {"EQ", "BE", "BZ", "SM", "ST", "SZ"}
SME_SERIES = {"SM", "ST", "SZ"}
INDICES = {"NIFTY 50": "nifty50", "NIFTY SMALLCAP 250": "smallcap250", "NIFTY MICROCAP 250": "microcap250",
           "NIFTY SME EMERGE": "sme_emerge"}
SMALL_CAP_CR = 30000          # market cap under which a main-board stock counts toward the small-cap market median


def _cfg(settings: dict) -> dict:
    return settings.get("zones") or {}


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def market_open(now: datetime, settings: dict) -> bool:
    """A weekday inside the fetch window that NSE's holiday calendar doesn't close."""
    c = _cfg(settings)
    if now.weekday() >= 5:
        return False
    hm = (now.hour, now.minute)
    if not (_hm(c.get("market_from", "09:15")) <= hm <= _hm(c.get("market_to", "15:35"))):
        return False
    from .kite_daily import _is_market_holiday
    return _is_market_holiday(now.date()) is not True


def due(conn: sqlite3.Connection, now: datetime, settings: dict) -> bool:
    """Every `zones.every_min` minutes in the window (15% slack, like the feeds), plus once right after the close."""
    if not market_open(now, settings):
        return False
    last = kv_get(conn, "live_fetched_at")
    if not last:
        return True
    prev = datetime.fromisoformat(last)
    every = int(_cfg(settings).get("every_min", 15))
    if prev.date() != now.date():
        return True
    if (now - prev).total_seconds() >= every * 60 * 0.85:
        return True
    # the closing call: a reading soon after zones.closing_call (15:10), whatever the cadence, so the verdict on the
    # close comes with time to act before 15:30
    cc = _hm(_cfg(settings).get("closing_call", "15:10"))
    if (now.hour, now.minute) >= (cc[0], cc[1] + 2) and (prev.hour, prev.minute) < cc and (now.hour, now.minute) < (15, 30):
        return True
    # the closing price: one reading after 15:30 even when the last one was minutes before
    return (now.hour, now.minute) >= (15, 31) and (prev.hour, prev.minute) < (15, 30)


def _nse(http: Http, path: str):
    if not getattr(http, "_nse_live", False):
        http.get(NSE_PAGE)
        http._nse_live = True
    r = http.get(NSE_API + path, headers={"Referer": NSE_PAGE, "Accept": "application/json, text/plain, */*"})
    if r.status_code != 200:
        raise RuntimeError(f"NSE {path.split('?')[0]}: HTTP {r.status_code}")
    return r.json()


def _bse(http: Http, path: str) -> dict:
    r = http.get(BSE_API + path, headers={"Referer": "https://www.bseindia.com/", "Accept": "application/json"})
    if r.status_code != 200:
        raise RuntimeError(f"BSE {path.split('/')[0]}: HTTP {r.status_code}")
    return r.json() or {}


def _stocks(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT sid, name, nse_symbol, bse_code, price_exch, is_sme, in_portfolio, in_watchlist FROM stocks "
                        "WHERE in_portfolio=1 OR in_watchlist=1").fetchall()


def _store(conn, sid: str, ts: str, q: dict, source: str) -> None:
    conn.execute("INSERT OR REPLACE INTO live_quotes(sid, ts, d, ltp, open, high, low, prev_close, volume, source) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?)",
                 (sid, ts, ts[:10], q["ltp"], q.get("open"), q.get("high"), q.get("low"), q.get("prev_close"),
                  q.get("volume"), source))


def fetch(conn: sqlite3.Connection, http: Http, settings: dict) -> dict:
    """One reading of every held and watched stock, and the market's move; stored in live_quotes and kv live_market."""
    now = now_ist()
    ts = now.isoformat(timespec="seconds")
    stocks = _stocks(conn)
    nse = {s["nse_symbol"]: s for s in stocks if s["price_exch"] == "NSE" and s["nse_symbol"]}
    bse = [s for s in stocks if s["price_exch"] == "BSE" and s["bse_code"]]
    out = {"nse": 0, "sme": 0, "bse": 0, "errors": []}
    market: dict = {"ts": ts}

    # SME board first: it carries the day's open / high / low, which the all-stocks list lacks
    sme_rows: dict[str, dict] = {}
    try:
        em = _nse(http, "live-analysis-emerge")
        for x in em.get("data") or []:
            if x.get("series") in SME_SERIES and x.get("symbol"):
                sme_rows[x["symbol"]] = x
        market["nse_status"] = em.get("marketStatus")
        market["nse_ts"] = em.get("timestamp")
    except Exception as exc:
        out["errors"].append(f"emerge: {exc}")

    traded: list[dict] = []
    try:
        st = _nse(http, "live-analysis-stocksTraded")
        traded = ((st.get("total") or {}).get("data") or []) if isinstance(st, dict) else []
        market["traded_ts"] = st.get("timestamp") if isinstance(st, dict) else None
    except Exception as exc:
        out["errors"].append(f"stocksTraded: {exc}")

    seen: set[str] = set()
    for x in traded:
        sym, ser = x.get("symbol"), x.get("series")
        if sym not in nse or ser not in SERIES or sym in seen:
            continue
        seen.add(sym)
        q = {"ltp": to_float(x.get("lastPrice")), "prev_close": to_float(x.get("previousClose")),
             "volume": to_float(x.get("totalTradedVolumecsv"))}
        e = sme_rows.get(sym)
        if e:
            q.update(open=to_float(e.get("open")), high=to_float(e.get("dayHigh")), low=to_float(e.get("dayLow")))
        if q["ltp"]:
            _store(conn, nse[sym]["sid"], ts, q, "nse_sme" if e else "nse")
            out["sme" if e else "nse"] += 1
    for sym, e in sme_rows.items():           # an SME stock missing from the traded list (rare): its own row
        if sym in nse and sym not in seen and to_float(e.get("lastPrice")):
            _store(conn, nse[sym]["sid"], ts, {"ltp": to_float(e.get("lastPrice")), "prev_close": to_float(e.get("previousClose")),
                                               "open": to_float(e.get("open")), "high": to_float(e.get("dayHigh")),
                                               "low": to_float(e.get("dayLow")), "volume": to_float(e.get("totalTradedVolume"))},
                   "nse_sme")
            out["sme"] += 1

    # the market: the median small-cap (main board, under ₹30,000 Cr) and SME stock's move today
    main_moves = [to_float(x.get("pchange")) for x in traded if x.get("series") in ("EQ", "BE")
                  and (to_float(x.get("totalMarketCapcsv")) or 0) < SMALL_CAP_CR and (to_float(x.get("totalTradedValuecsv")) or 0) >= 1e6]
    sme_moves = [to_float(x.get("pchange")) for x in traded if x.get("series") in SME_SERIES]
    main_moves = [m for m in main_moves if m is not None]
    sme_moves = [m for m in sme_moves if m is not None]
    if len(main_moves) > 50:
        market["main_median_pct"] = round(statistics.median(main_moves), 2)
        market["main_adv_pct"] = round(100 * sum(m > 0 for m in main_moves) / len(main_moves))
    if len(sme_moves) > 30:
        market["sme_median_pct"] = round(statistics.median(sme_moves), 2)
        market["sme_adv_pct"] = round(100 * sum(m > 0 for m in sme_moves) / len(sme_moves))
    try:                                       # the intraday paper test's readings: every NSE EQ stock (intraday.py)
        from . import intraday
        out["wide"] = intraday.capture_wide(conn, ts, traded)
    except Exception as exc:
        out["errors"].append(f"intraday: {exc.__class__.__name__}: {exc}")
    # commit before every web call below: an open write transaction locks the whole database for every other
    # process (the intraday reader lost its 31 Dec 2026 day to this), and BSE calls can take minutes
    conn.commit()
    try:
        idx = _nse(http, "allIndices")
        for x in idx.get("data") or []:
            k = INDICES.get((x.get("index") or "").upper())
            if k:
                market[k] = to_float(x.get("percentChange"))
    except Exception as exc:
        out["errors"].append(f"allIndices: {exc}")

    # NSE main-board stocks come without the day's high and low: for those that matter — the biggest movers (3%+)
    # first, then those near a level or an average (zones.py's list) — BSE's quote of the same company gives the range
    want_vol = set(kv_get(conn, "live_bse_volume_for") or [])
    cands = []
    for x in traded:
        sym = x.get("symbol")
        st_ = nse.get(sym)
        if not st_ or sym in sme_rows or not st_["bse_code"] or x.get("series") not in SERIES:
            continue
        pc = abs(to_float(x.get("pchange")) or 0)
        if pc >= 3 or st_["sid"] in want_vol:
            cands.append((pc < 3, -pc, sym, x, st_))
    ranged = 0
    for _, _, sym, x, st_ in sorted(cands, key=lambda c: c[:3])[:int(_cfg(settings).get("bse_range_max", 12))]:
        try:
            h = (_bse(http, f"getScripHeaderData/w?Debtflag=&scripcode={st_['bse_code']}&seriesid=").get("Header") or {})
            hi, lo, op = to_float(h.get("High")), to_float(h.get("Low")), to_float(h.get("Open"))
            if hi and lo:
                conn.execute("UPDATE live_quotes SET high=?, low=?, open=COALESCE(open, ?), source='nse+bse_range' WHERE sid=? AND ts=?",
                             (max(hi, to_float(x.get("lastPrice")) or hi), min(lo, to_float(x.get("lastPrice")) or lo), op,
                              st_["sid"], ts))
                conn.commit()
                ranged += 1
        except Exception as exc:
            out.setdefault("errors", []).append(f"BSE range {sym}: {exc.__class__.__name__}")
    out["ranged"] = ranged

    # BSE-priced stocks: one call each; volume only where it matters (moved 3%+, or near a level — zones.py asks)
    for s in bse:
        try:
            j = _bse(http, f"getScripHeaderData/w?Debtflag=&scripcode={s['bse_code']}&seriesid=")
            h = j.get("Header") or {}
            q = {"ltp": to_float(h.get("LTP")) or to_float((j.get("CurrRate") or {}).get("LTP")),
                 "prev_close": to_float(h.get("PrevClose")), "open": to_float(h.get("Open")),
                 "high": to_float(h.get("High")), "low": to_float(h.get("Low"))}
            if not q["ltp"]:
                continue
            moved = q["prev_close"] and abs(q["ltp"] / q["prev_close"] - 1) >= 0.03
            if moved or s["sid"] in want_vol:
                t = _bse(http, f"StockTrading/w?flag=&quotetype=EQ&scripcode={s['bse_code']}")
                ttq = to_float(t.get("TTQ"))
                if ttq is not None:
                    q["volume"] = ttq * 1e5 if "lakh" in (t.get("TTQin") or "").lower() else ttq
            _store(conn, s["sid"], ts, q, "bse")
            conn.commit()
            out["bse"] += 1
        except Exception as exc:
            out["errors"].append(f"BSE {s['sid']}: {exc.__class__.__name__}")
            if len(out["errors"]) > 8:
                break

    kv_set(conn, "live_market", market)
    if out["nse"] + out["sme"] + out["bse"]:
        kv_set(conn, "live_fetched_at", ts)
    from . import bars          # the permanent copy, before the purge
    bars.capture(conn, ts)
    conn.execute("DELETE FROM live_quotes WHERE d < ?", ((now - timedelta(days=30)).date().isoformat(),))
    out["market"] = {k: v for k, v in market.items() if k.endswith("_pct") or k in INDICES.values()}
    if not out["errors"]:
        out.pop("errors")
    return out


def day_quotes(conn: sqlite3.Connection, day: str) -> dict[str, dict]:
    """sid → today's picture from every reading: last price, open, the lowest and highest seen, previous close,
    volume so far, the time of the last reading and how many readings."""
    out: dict[str, dict] = {}
    for r in conn.execute("SELECT * FROM live_quotes WHERE d=? ORDER BY sid, ts", (day,)):
        q = out.setdefault(r["sid"], {"open": r["open"], "high": None, "low": None, "n": 0, "path": []})
        q["n"] += 1
        q["ltp"], q["ts"], q["source"] = r["ltp"], r["ts"], r["source"]
        q["prev_close"] = r["prev_close"] or q.get("prev_close")
        q["volume"] = max(r["volume"] or 0, q.get("volume") or 0) or None
        q["open"] = q["open"] or r["open"]
        hi = max(x for x in (r["high"], r["ltp"]) if x is not None)
        lo = min(x for x in (r["low"], r["ltp"]) if x is not None)
        q["high"] = hi if q["high"] is None else max(q["high"], hi)
        q["low"] = lo if q["low"] is None else min(q["low"], lo)
        q["path"].append((r["ts"][11:16], r["ltp"]))
    return out
