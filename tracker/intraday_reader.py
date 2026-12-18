"""
The intraday paper test's own reader (intraday.py), outside the 3-minute tick so that a slow job — the zones' AI calls,
a filing read, a BSE back-fill — never holds a reading back (on 1 Dec 2026 they held the tick for up to 100 minutes).

On a trading day, 09:15–15:36: one call to NSE's stocksTraded list (every NSE stock, one request) on each 5-minute mark
("grid" readings: entries and exits), and every minute while a paper trade is open ("fine" readings: exits only); after
each reading the day's paper trades and the Today line are brought up to date, and after 15:35 the day's report is
written. It holds a macOS "no idle sleep" assertion (caffeinate -i) only while it runs. A closed lid still sleeps the Mac.

Started by the LaunchAgent com.equity-assistant.intraday (scripts/intraday_schedule.sh) at 09:10 on weekdays — a start
missed while the Mac slept runs on wake — and restarted by launchd if it crashes. Exits at once on a holiday or weekend.

    python -m tracker.intraday_reader            # the loop (what the LaunchAgent runs)
    python -m tracker.intraday_reader --once     # one reading now (market hours), then exit
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta

from . import intraday, live
from .config import USER_AGENT, load_settings
from .db import kv_set, session
from .util import Http, now_ist

OPEN, CLOSE, LAST = (9, 15), (15, 36), (15, 30)
GRID_MIN = 5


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
    st = live._nse(http, "live-analysis-stocksTraded")
    traded = ((st.get("total") or {}).get("data") or []) if isinstance(st, dict) else []
    kind = kind_of(now)
    with session() as conn:
        n = intraday.capture_wide(conn, ts, traded, kind=kind)
        kv_set(conn, "intraday_reader_at", ts)
        conn.commit()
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
            "finished": [x.get("d") for x in res.get("finished", [])]}


def loop() -> int:
    now = now_ist()
    if not trading_day(now):
        _log("not a trading day — exit")
        return 0
    if (now.hour, now.minute) >= CLOSE:
        _log("after the close — finishing the day and exiting")
        with session() as conn:
            intraday.step(conn, now, today=True)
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
                 + (f", finished {r['finished']}" if r["finished"] else ""))
        except Exception as exc:
            fails += 1
            _log(f"reading failed ({fails}): {exc.__class__.__name__}: {exc}")
            if fails in (1, 10):
                traceback.print_exc()
            http = Http(USER_AGENT, min_interval=1.0) if fails % 3 == 0 else http     # a fresh NSE session now and then
            time.sleep(30)
    # the closing reading is in (15:35); write the day
    with session() as conn:
        res = intraday.step(conn, now_ist(), today=True)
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
