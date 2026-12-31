"""
The intraday paper test's own reader (intraday.py), outside the 3-minute tick so that a slow job — the zones' AI calls,
a filing read, a BSE back-fill — never holds a reading back (on 1 Dec 2026 they held the tick for up to 100 minutes).

On a trading day, 09:15–15:36: one call to NSE's stocksTraded list (every NSE stock, one request) on each 5-minute mark
("grid" readings: entries and exits), and every minute while a paper trade is open ("fine" readings: exits only); after
each reading the day's paper trades and the Today line are brought up to date, and after 15:35 the day's report is
written. It holds a macOS "no idle sleep" assertion (caffeinate -i) only while it runs. A closed lid still sleeps the Mac.

Two things that used to cost whole days (fixed 1 Jan 2027): a reading fetched while another process held the database
locked was thrown away — now it waits in memory (`_pending`, oldest first) and is written, with its own time, at the
next try; and a stuck network call (a DNS lookup ignores httpx's timeout) froze the reader for 30–60 minutes — now the
NSE call has a hard `FETCH_DEADLINE`. The day's closing write retries for up to `CLOSE_RETRY_MIN` minutes on a lock.

Started by the LaunchAgent com.equity-assistant.intraday (scripts/intraday_schedule.sh) at 09:10 on weekdays — a start
missed while the Mac slept runs on wake — and restarted by launchd if it crashes. Exits at once on a holiday or weekend.

    python -m tracker.intraday_reader            # the loop (what the LaunchAgent runs)
    python -m tracker.intraday_reader --once     # one reading now (market hours), then exit
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime, timedelta

from . import intraday, live
from .config import USER_AGENT, load_settings
from .db import kv_set, session
from .util import Http, now_ist

OPEN, CLOSE, LAST = (9, 15), (15, 36), (15, 30)
GRID_MIN = 5
FETCH_DEADLINE = 90          # seconds for NSE's answer, wall clock, whatever the network does
PENDING_MAX = 60             # readings held while the database is locked (an hour of grid readings and more)
CLOSE_RETRY_MIN = 20         # the closing write retries this long on a lock
KEEP = ("symbol", "series", "lastPrice", "previousClose", "totalTradedValuecsv", "totalTradedVolumecsv", "isin")
_pending: list[tuple[str, str, list[dict]]] = []      # (ts, kind, rows) fetched, not yet written


def _log(msg: str) -> None:
    print(f"{now_ist().strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


def trading_day(now: datetime) -> bool:
    if now.weekday() >= 5:
        return False
    from .kite_daily import _is_market_holiday
    return _is_market_holiday(now.date()) is not True


def next_due(now: datetime, open_trades: bool) -> datetime:
    """The next 5-minute mark, or the next minute while a paper trade is open; never before 09:15."""
    base = now.replace(second=2, microsecond=0)
    if open_trades:
        nxt = base + timedelta(minutes=1)
    else:
        nxt = base + timedelta(minutes=GRID_MIN - now.minute % GRID_MIN)
    start = now.replace(hour=OPEN[0], minute=OPEN[1], second=2, microsecond=0)
    return max(nxt, start)


def kind_of(now: datetime) -> str:
    return "grid" if now.minute % GRID_MIN == 0 and now.second < 50 else "fine"


def in_session(now: datetime) -> bool:
    return (9, 14) <= (now.hour, now.minute) <= (15, 40)


def read_once(http: Http, now: datetime | None = None) -> dict:
    now = now or now_ist()
    if not in_session(now):                   # an after-hours reading would read as a 3:10 pm exit
        return {"kind": None, "stored": 0, "listed": 0, "open": [], "trades": None, "finished": [],
                "skipped": "outside 09:14–15:40"}
    ts = now.isoformat(timespec="seconds")
    kind = kind_of(now)
    traded = fetch_traded(http)
    _pending.append((ts, kind, [{k: x.get(k) for k in KEEP} for x in traded if x.get("series") == "EQ"]))
    del _pending[:-PENDING_MAX]
    with session() as conn:
        n, late = flush(conn)                     # a lock raises here; the reading stays in _pending for the next try
        res = intraday.step(conn, now, today=True) or {}
        if kind == "grid":
            try:                                   # followed stocks under 0.5% breaking out now → a pushed alert
                from . import breakouts
                breakouts.live_alerts(conn, ts)
                conn.commit()
            except Exception as exc:               # never holds a reading back
                _log(f"breakouts live check failed: {exc.__class__.__name__}: {exc}")
        from .db import kv_get
        open_ = kv_get(conn, "intraday_open") or []
    return {"kind": kind, "stored": n, "listed": len(traded), "open": open_, "trades": res.get("trades"),
            "finished": [x.get("d") for x in res.get("finished", [])], "late": late}


def fetch_traded(http: Http) -> list[dict]:
    """NSE's stocksTraded list, given at most FETCH_DEADLINE seconds of wall clock. The call runs in a daemon thread:
    a lookup that hangs is left behind (the caller then starts a fresh Http) instead of freezing the reader."""
    box: dict = {}

    def work():
        try:
            box["st"] = live._nse(http, "live-analysis-stocksTraded")
        except BaseException as exc:          # handed to the caller
            box["exc"] = exc
    t = threading.Thread(target=work, name="nse-fetch", daemon=True)
    t.start()
    t.join(FETCH_DEADLINE)
    if t.is_alive():
        raise TimeoutError(f"NSE stocksTraded: no answer in {FETCH_DEADLINE}s")
    if "exc" in box:
        raise box["exc"]
    st = box.get("st")
    return ((st.get("total") or {}).get("data") or []) if isinstance(st, dict) else []


def flush(conn: sqlite3.Connection) -> tuple[int, int]:
    """Write every held reading, oldest first, each with its own time and kind, one commit each. Returns (rows stored
    by the newest one, readings that were written late). A lock raises and leaves the rest held."""
    n, late = 0, len(_pending) - 1
    while _pending:
        ts, kind, rows = _pending[0]
        n = intraday.capture_wide(conn, ts, rows, kind=kind)
        kv_set(conn, "intraday_reader_at", ts)
        conn.commit()
        _pending.pop(0)
    return n, max(late, 0)


def finish(now: datetime | None = None) -> dict:
    """The day's closing write (held readings, then the report), retried on a lock for CLOSE_RETRY_MIN minutes."""
    end = time.monotonic() + CLOSE_RETRY_MIN * 60
    while True:
        try:
            with session() as conn:
                flush(conn)
                return intraday.step(conn, now or now_ist(), today=True) or {}
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc) or time.monotonic() > end:
                raise
            _log(f"closing write waits (database locked), {len(_pending)} reading(s) held")
            time.sleep(30)


def loop() -> int:
    now = now_ist()
    if not trading_day(now):
        _log("not a trading day — exit")
        return 0
    if (now.hour, now.minute) >= CLOSE:
        _log("after the close — finishing the day and exiting")
        finish(now)
        return 0
    caff = None
    try:
        caff = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    except OSError:
        pass
    http = Http(USER_AGENT, min_interval=1.0)
    open_trades = False
    fails = 0
    _log("reader started")
    while True:
        now = now_ist()
        if (now.hour, now.minute) >= CLOSE:
            break
        due = next_due(now, open_trades)
        if due > now:
            time.sleep(min((due - now).total_seconds(), 60))
            if now_ist() < due:          # woken early (the 60-second cap, or the Mac slept): look again
                continue
        try:
            r = read_once(http)
            open_trades = bool(r["open"])
            fails = 0
            _log(f"{r['kind']} reading: {r['stored']}/{r['listed']} stored, open {r['open']}, trades {r['trades']}"
                 + (f", finished {r['finished']}" if r["finished"] else "")
                 + (f", {r['late']} held reading(s) written late" if r.get("late") else ""))
        except Exception as exc:
            fails += 1
            _log(f"reading failed ({fails}): {exc.__class__.__name__}: {exc}"
                 + (f" — {len(_pending)} reading(s) held, written at the next try" if _pending else ""))
            if fails in (1, 10):
                traceback.print_exc()
            if isinstance(exc, TimeoutError) or fails % 3 == 0:     # the stuck client is left behind; a fresh session
                http = Http(USER_AGENT, min_interval=1.0)
            time.sleep(30)
    # the closing reading is in (15:35); write the day
    res = finish()
    _log(f"day finished: {res}")
    if caff:
        caff.terminate()
    return 0


def main(argv: list[str]) -> int:
    if "--once" in argv:
        print(read_once(Http(USER_AGENT, min_interval=1.0)))
        return 0
    return loop()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
