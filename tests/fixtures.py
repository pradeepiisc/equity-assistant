"""
Shared builders for the audit test suite (data/tracker/reviews/audit-2026-11-30.md): a scratch tracker database on a
temp path with stocks, daily prices, anchored levels, 15-minute readings, events and thesis states, and a synthetic
NSE panel for the swing engine. No network, no model, never the live database.

    python -m unittest discover tests -v
"""
from __future__ import annotations

import copy
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from tracker import config, conviction, db, ledger, pm, thesis
from tracker.util import IST

D, P = "2026-11-30", "2026-11-27"            # Monday's session; Friday was the session before


def known(finding: str):
    """expectedFailure for a known audit finding (audit-2026-11-30.md). AUDIT_STRICT=1 runs the test plainly, to check
    that it fails on its assertion (F) and not on a broken setup (E)."""
    def wrap(fn):
        fn.audit_finding = finding
        return fn if os.environ.get("AUDIT_STRICT") else unittest.expectedFailure(fn)
    return wrap


def sessions(end: date, n: int) -> list[date]:
    """n weekdays ending at `end` (inclusive) — the scratch calendar has no holidays unless a test adds one."""
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out[::-1]


class Scratch:
    """A temp-file tracker database with the live schema, the agents' own tables and an empty holiday list."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "tracker.db"
        self.conn = sqlite3.connect(self.path, timeout=1)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(db.SCHEMA)
        for stmt in db.MIGRATIONS:
            try:
                self.conn.execute(stmt)
            except sqlite3.OperationalError:
                pass
        for mod in (ledger, pm, thesis, conviction):
            mod.ensure(self.conn)
        self.conn.execute("INSERT OR REPLACE INTO kv(k, v) VALUES('nse_holidays:2026', '[]')")
        self.conn.commit()

    def close(self):
        self.conn.close()
        self.tmp.cleanup()

    # ── rows ────────────────────────────────────────────────────────────────
    def stock(self, sid: str, held: bool = True, sme: bool = False, qty: float = 1000, avg: float = 500.0,
              last: float | None = None, watch: bool = False, account: str = "ZV") -> None:
        self.conn.execute("INSERT OR REPLACE INTO stocks(sid, isin, name, nse_symbol, nse_series, price_exch, in_portfolio, "
                          "in_watchlist, is_sme) VALUES(?,?,?,?,?,?,?,?,?)",
                          (sid, f"IN{sid}", f"{sid} Ltd", sid, "SM" if sme else "EQ", "NSE", int(held), int(watch), int(sme)))
        if held:
            self.conn.execute("INSERT OR REPLACE INTO holdings(account, isin, sid, kite_symbol, exchange, quantity, avg_price, "
                              "invested, last_price, as_of) VALUES(?,?,?,?,?,?,?,?,?,?)",
                              (account, f"IN{sid}", sid, sid, "NSE", qty, avg, qty * avg, last or avg, D))

    def prices(self, sid: str, closes: list[float], end: date, vol: float = 1e5, turnover: float = 5e8,
               spread: float = 0.01, bars: dict | None = None) -> list[date]:
        """One bar per session ending at `end`; `bars` overrides {date_iso: {open, high, low, close}}."""
        days = sessions(end, len(closes))
        prev = None
        for d, c in zip(days, closes):
            b = {"open": prev or c, "high": c * (1 + spread), "low": c * (1 - spread), "close": c}
            b.update((bars or {}).get(d.isoformat(), {}))
            self.conn.execute("INSERT OR REPLACE INTO prices(exch, code, d, isin, series, open, high, low, close, prev_close, "
                              "volume, turnover) VALUES('NSE',?,?,?,?,?,?,?,?,?,?,?)",
                              (sid, d.isoformat(), f"IN{sid}", "EQ", b["open"], b["high"], b["low"], b["close"], prev or c,
                               vol, turnover))
            for ex in ("NSE", "BSE"):
                self.conn.execute("INSERT OR IGNORE INTO trading_days(exch, d, rows, loaded_at) VALUES(?,?,1,?)",
                                  (ex, d.isoformat(), d.isoformat()))
            prev = b["close"]
        return days

    def levels(self, sid: str, d: str, bear: float, base: float, bull: float, close: float | None = None) -> None:
        self.conn.execute("INSERT OR REPLACE INTO scenario_history(sid, d, close, bear, base, bull, base_pe, eps, fy, anchor_d, "
                          "rule, triggers) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                          (sid, d, close or base, bear, base, bull, 20.0, base / 20.0, "FY28", d, "test", "{}"))

    def quote(self, sid: str, at: datetime, ltp: float, prev_close: float, high: float | None = None,
              low: float | None = None, open_: float | None = None, volume: float | None = 1e5) -> None:
        self.conn.execute("INSERT OR REPLACE INTO live_quotes(sid, ts, d, ltp, open, high, low, prev_close, volume, source) "
                          "VALUES(?,?,?,?,?,?,?,?,?,'test')",
                          (sid, at.isoformat(timespec="seconds"), at.date().isoformat(), ltp, open_ or prev_close,
                           high or ltp, low or ltp, prev_close, volume))

    def event(self, sid: str | None, at: datetime, type_: str, severity: str = "medium", title: str = "t",
              kind: str = "filing", data: dict | None = None) -> int | None:
        return db.add_event(self.conn, sid=sid, ts=at.isoformat(timespec="seconds"), kind=kind, type=type_,
                            severity=severity, title=title, dedupe=f"test:{sid}:{type_}:{at.isoformat()}", data=data)

    def thesis_state(self, sid: str, state: str, as_of: str = f"{D}T18:20:00+05:30", reasons: list | None = None) -> None:
        self.conn.execute("INSERT OR REPLACE INTO thesis_state(sid, state, as_of, reasons, evidence, levels, updated_by) "
                          "VALUES(?,?,?,?,?,?,?)", (sid, state, as_of, json.dumps(reasons or []), "{}", "{}", "rules"))


def settings(**zones) -> dict:
    """The tracker's settings with every model call off (the tests never reach Azure or ollama)."""
    s = copy.deepcopy(config.load_settings())
    s.setdefault("llm", {})["enabled"] = False
    s.setdefault("zones", {}).update({"llm": False, **zones})
    return s


def at(day: str, hm: str) -> datetime:
    h, m = (int(x) for x in hm.split(":"))
    return datetime.fromisoformat(day).replace(hour=h, minute=m, tzinfo=IST)


def uptrend(n: int = 260, start: float = 100.0, step: float = 0.002, tail: list[float] | None = None) -> list[float]:
    """n closes rising `step` a day, then the `tail` day-on-day moves (e.g. [-0.03, -0.03] → RSI-2 washout)."""
    c = [start * (1 + step) ** i for i in range(n)]
    for r in tail or []:
        c.append(c[-1] * (1 + r))
    return c


# ── the swing engine on a synthetic panel ──────────────────────────────────

def swing_panel(closes: dict[str, list[float]], end: date, lows: dict[str, dict[int, float]] | None = None,
                turnover: float = 5e8) -> dict[str, pd.DataFrame]:
    """The shape swing.data.build() returns: wide date × symbol frames. `lows[sym][i]` sets bar i's low."""
    n = max(len(v) for v in closes.values())
    idx = pd.DatetimeIndex([pd.Timestamp(d) for d in sessions(end, n)])
    c = pd.DataFrame({s: v for s, v in closes.items()}, index=idx)
    o = c.shift(1).fillna(c)
    h, l = c * 1.005, c * 0.995
    for s, m in (lows or {}).items():
        for i, v in m.items():
            l.iloc[i, l.columns.get_loc(s)] = v
    return {"open": o, "high": h, "low": l, "close": c, "volume": c * 0 + 1e5, "turnover": c * 0 + turnover,
            "series": pd.DataFrame("EQ", index=idx, columns=c.columns)}


class SwingWorld:
    """swing.live against a temp book / plans folder, a synthetic panel and no holidays. Restores everything on close."""

    def __init__(self, panel: dict, symbols: list[str], book: dict):
        from swing import live
        self.live = live
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.saved = {k: getattr(live, k) for k in ("LIVE", "BOOK", "PLANS", "MD", "HISTORY", "UNIVERSE", "holidays", "now",
                                                   "LAST_RUN", "PAPER", "notify") if hasattr(live, k)}
        self.saved_build = live.data.build
        live.LIVE, live.PLANS = root / "live", root / "live" / "plans"
        live.BOOK, live.MD, live.HISTORY = root / "live" / "book.json", root / "plan.md", root / "history"
        live.UNIVERSE = root / "universe.json"
        live.LAST_RUN = root / "live" / "last_run.json"
        if hasattr(live, "PAPER"):
            live.PAPER = root / "live" / "paper.json"
        live.notify = lambda plan: None                 # never a macOS notification from a test
        live.PLANS.mkdir(parents=True)
        live.UNIVERSE.write_text(json.dumps(symbols))
        live.holidays = lambda year: set()
        live.now = lambda: datetime(2026, 11, 30, 19, 0, tzinfo=IST)
        self.panel = panel
        live.data.build = lambda *a, **k: self.panel
        self.book = book

    def plan(self, panel: dict | None = None) -> dict:
        if panel is not None:
            self.panel = panel
        st = self.live.replay(self.book)
        return self.live.make_plan(self.book, st)

    def save_plan(self, plan: dict) -> None:
        (self.live.PLANS / f"plan_{plan['plan_for']}.json").write_text(json.dumps(plan, default=str))

    def close(self):
        for k, v in self.saved.items():
            setattr(self.live, k, v)
        self.live.data.build = self.saved_build
        self.tmp.cleanup()


def truncate(panel: dict, n: int) -> dict:
    """The panel as it stood after its first n sessions."""
    return {k: v.iloc[:n] for k, v in panel.items()}


def np_seed() -> np.random.Generator:
    return np.random.default_rng(20261130)
