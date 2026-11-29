"""
live_bars — the permanent record of live.py's 15-minute readings. live_quotes keeps 30 days; this keeps every reading
of every held and watched stock for good (about 25 a stock a day, a few MB a year), so an intraday agent can be
back-tested. Filled from each reading (live.fetch calls `capture` before the purge); `ensure` also copies whatever
live_quotes already holds. Nothing here changes what zones.py reads.
"""
from __future__ import annotations

import sqlite3

DDL = [
    "CREATE TABLE IF NOT EXISTS live_bars (sid TEXT NOT NULL, d TEXT NOT NULL, hhmm TEXT NOT NULL, ltp REAL, open REAL, "
    "high REAL, low REAL, prev_close REAL, volume REAL, source TEXT, PRIMARY KEY (sid, d, hhmm))",
]
_COLS = "sid, d, substr(ts,12,5), ltp, open, high, low, prev_close, volume, source"
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    """Create the table and, once per process, copy every live_quotes reading not yet in it (the backfill)."""
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    conn.execute(f"INSERT OR IGNORE INTO live_bars SELECT {_COLS} FROM live_quotes")
    _READY.add(key)


def capture(conn: sqlite3.Connection, ts: str) -> int:
    """Copy the reading made at `ts` (as finished, with the BSE high/low range); a repeat replaces, never duplicates."""
    ensure(conn)
    return conn.execute(f"INSERT OR REPLACE INTO live_bars SELECT {_COLS} FROM live_quotes WHERE ts=?", (ts,)).rowcount


def summary(conn: sqlite3.Connection) -> str:
    """One line for `status`: rows, days, stocks, the span, the latest day's readings and the size."""
    ensure(conn)
    n, days, stocks, lo, hi = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT d), COUNT(DISTINCT sid), MIN(d), MAX(d) FROM live_bars").fetchone()
    if not n:
        return "none yet"
    last = conn.execute("SELECT COUNT(*), COUNT(DISTINCT hhmm) FROM live_bars WHERE d=?", (hi,)).fetchone()
    try:
        kb = conn.execute("SELECT SUM(pgsize) FROM dbstat WHERE name IN ('live_bars','sqlite_autoindex_live_bars_1')").fetchone()[0]
    except sqlite3.Error:
        kb = None
    size = f"{kb / 1024:.0f} KB" if kb else f"~{n * 75 / 1024:.0f} KB"
    return (f"{n} rows | {days} days {lo} → {hi} | {stocks} stocks | {hi}: {last[0]} rows, {last[1]} readings | {size}")
