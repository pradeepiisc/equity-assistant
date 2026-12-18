"""
The ledger: every buy / add / reduce / exit call the system makes, written down once, then scored against what the
price did. It is the memory that later agents (portfolio manager, auditor, reflection) read — no model is used here.

proposals  one row per (stock, day, agent, side), written the first time the call is made that day:
             zone  — a strong price-zone verdict (zones.py: Add more, Buy, Reduce, Exit, Book profits, Sell the rest)
             swing — a GTT in the evening swing plan (swing/live.py → data/swing/live/plans/plan_<day>.json)
           `acted` is 1 for a swing call whose buy you recorded with `python -m swing.live bought` — the plan alone
           buys nothing, so a call you only watched is still scored (as "what if").
outcomes   one row per (proposal, horizon 1 / 5 / 20 sessions): return from the call's price, the best and worst
           move on the way, whether the call was right, and the return against the median of the tracked stocks.
           A swing GTT first has to fill (the day's low trades 0.1% through the trigger); one that never fills is
           scored "not filled". Swing rows also carry the plan's own exit (+4% target / 5-DMA / day 5).

    python -m tracker.ledger run          # read the swing plans, score what is due
    python -m tracker.ledger scorecard    # hit rate, mean return and vs-market per agent, setup and side
    python -m tracker.ledger list [N]     # the latest N proposals with their outcomes
        both take --source live|backtest|all (default live)

`source` is 'live' for everything the system called as it happened and 'backtest' for the replay of the back-tests
(tracker/ledger_backfill.py); a replay never touches, and is never scored with, the live rows.

Horizon h counts sessions after the call's day: +1 is the next close; for a swing call, sessions after the fill day.
"""
from __future__ import annotations

import json
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from . import versions as _versions
from .db import kv_get, kv_set
from .util import now_ist

ROOT = Path(__file__).resolve().parent.parent
SWING_LIVE = ROOT / "data" / "swing" / "live"
HORIZONS = (1, 5, 20)
THROUGH, SLIP = 0.001, 0.001                    # swing/engine.py: a limit must trade 0.1% through; market-order slippage
SWING_EXIT = {"tp": 0.04, "hold": 5, "floor": 0.005}   # the plan's exit: swing/live.py EXIT "5d tp4% trig>=0.5%"
SWING_SETUP = "dip_up200_rsi10_lim1.0"
SWING_EXPECTED = {"win_rate": 0.84, "source": "back-test Nov 2024–Nov 2026 on the 50 (swing/research.py)"}

SIDE = {"Add more": "add", "Buy": "buy", "Reduce": "reduce", "Exit": "exit", "Book profits": "book",
        "Sell the rest": "exit"}
DOWN = {"reduce", "exit", "book"}               # a call that the price should fall (or that avoids a fall)

DDL = [
    "CREATE TABLE IF NOT EXISTS proposals (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, d TEXT NOT NULL, "
    "sid TEXT NOT NULL, agent TEXT NOT NULL, setup TEXT, side TEXT NOT NULL, held INTEGER, ref_price REAL, "
    "entry REAL, target REAL, stop REAL, horizon_days INTEGER, evidence TEXT, expected TEXT, acted INTEGER DEFAULT 0, "
    "status TEXT DEFAULT 'open', UNIQUE(sid, d, agent, side))",
    "CREATE TABLE IF NOT EXISTS outcomes (proposal_id INTEGER NOT NULL, horizon INTEGER NOT NULL, scored_on TEXT, "
    "filled INTEGER, fill_price REAL, ret_pct REAL, max_fav_pct REAL, max_adv_pct REAL, hit INTEGER, "
    "vs_universe_pct REAL, trade_ret_pct REAL, trade_why TEXT, PRIMARY KEY (proposal_id, horizon))",
    "CREATE INDEX IF NOT EXISTS ix_proposals_status ON proposals(status, d)",
]
SOURCES = ("live", "backtest")
_READY: set[str] = set()


def ensure(conn: sqlite3.Connection) -> None:
    key = str(conn.execute("PRAGMA database_list").fetchone()[2])
    if key in _READY:
        return
    for q in DDL:
        conn.execute(q)
    _versions.ensure_columns(conn, "proposals")       # rule / prompt version, code sha, model
    if not any(r[1] == "source" for r in conn.execute("PRAGMA table_info(proposals)")):
        conn.execute("ALTER TABLE proposals ADD COLUMN source TEXT DEFAULT 'live'")      # old rows read 'live'
    conn.execute("CREATE INDEX IF NOT EXISTS ix_proposals_source ON proposals(source, status, d)")
    _READY.add(key)


# ── writing proposals ───────────────────────────────────────────────────────

def record(conn: sqlite3.Connection, *, sid: str, agent: str, side: str, d: str, ref_price: float | None,
           setup: str | None = None, held: bool = False, entry: float | None = None, target: float | None = None,
           stop: float | None = None, horizon_days: int | None = None, evidence: dict | None = None,
           expected: dict | None = None, update: bool = False, source: str = "live") -> bool:
    """Insert a proposal; an existing one for the same (stock, day, agent, side) is kept — the first call stands —
    unless `update` (a swing plan re-made the same evening, before anything is scored)."""
    ensure(conn)
    row = (now_ist().isoformat(timespec="seconds"), d, sid, agent, setup, side, int(held), ref_price, entry, target,
           stop, horizon_days, json.dumps(evidence, default=str) if evidence else None,
           json.dumps(expected, default=str) if expected else None, source)
    cur = conn.execute(
        "INSERT OR IGNORE INTO proposals(created_at, d, sid, agent, setup, side, held, ref_price, entry, target, stop, "
        "horizon_days, evidence, expected, source) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
    if cur.rowcount:
        _versions.stamp(conn, "proposals", cur.lastrowid, agent, evidence)
    if cur.rowcount or not update:
        return bool(cur.rowcount)
    conn.execute("UPDATE proposals SET setup=?, ref_price=?, entry=?, target=?, stop=?, horizon_days=?, evidence=?, "
                 "expected=? WHERE sid=? AND d=? AND agent=? AND side=? AND status='open' AND NOT EXISTS "
                 "(SELECT 1 FROM outcomes o JOIN proposals p ON p.id=o.proposal_id WHERE p.sid=? AND p.d=? AND "
                 "p.agent=? AND p.side=?)", (setup, ref_price, entry, target, stop, horizon_days, row[12], row[13],
                                             sid, d, agent, side, sid, d, agent, side))
    return False


def record_zone(conn: sqlite3.Connection, stock, row: dict, ai: dict | None, day: str, ts: str) -> bool:
    """Called by zones.run when a stock's verdict for the day is decided. Never raises into the caller."""
    try:
        rl, sig = row["rule"], row["signals"]
        verdict = (ai or {}).get("verdict") or rl["verdict"]
        side = SIDE.get(verdict)
        if not side or not sig.get("ltp"):
            return False
        lv = row.get("levels") or {}
        return record(
            conn, sid=stock["sid"], agent="zone", side=side, d=day, ref_price=float(sig["ltp"]),
            setup=rl.get("situation"), held=bool(stock["in_portfolio"]), horizon_days=20,
            evidence={"verdict": verdict, "rule_verdict": rl.get("verdict"), "situation": rl.get("situation"),
                      "zone": sig.get("zone"), "why": rl.get("why"), "act": rl.get("act"),
                      "ai": bool(ai), "ai_agrees": (ai or {}).get("agrees_with_rule"),
                      "ai_headline": (ai or {}).get("headline"), "levels": lv, "at": ts},
            expected={"backtest": (rl.get("evidence") or [None])[0]} if rl.get("evidence") else None)
    except Exception:
        return False


def _sid_for(conn: sqlite3.Connection, sym: str) -> str:
    r = conn.execute("SELECT sid FROM stocks WHERE nse_symbol=? OR sid=? LIMIT 1", (sym, sym)).fetchone()
    return r["sid"] if r else sym


def _book_buys() -> dict[tuple[str, str], dict]:
    f = SWING_LIVE / "book.json"
    try:
        corr = json.loads(f.read_text()).get("corrections", []) if f.exists() else []
    except ValueError:
        return {}
    return {(c["sym"], c["date"]): c for c in corr if c.get("kind") == "bought"}


def ingest_swing(conn: sqlite3.Connection) -> int:
    """One proposal per GTT in each evening swing plan (a plan with no free slot places no buys), and `acted`
    from the buys you have recorded. Read-only on swing's files."""
    ensure(conn)
    plans = sorted((SWING_LIVE / "plans").glob("plan_*.json")) if (SWING_LIVE / "plans").exists() else []
    n = 0
    for f in plans:
        try:
            plan = json.loads(f.read_text())
        except ValueError:
            continue
        if not plan.get("buys") or not plan.get("book", {}).get("free"):
            continue
        for rank, b in enumerate(plan["buys"], 1):
            n += record(conn, sid=_sid_for(conn, b["sym"]), agent="swing", side="buy", d=plan["plan_for"],
                        ref_price=b["trigger"], setup=SWING_SETUP, held=False, entry=b["trigger"],
                        target=b.get("target"), horizon_days=SWING_EXIT["hold"], update=True,
                        evidence={"sym": b["sym"], "rank": rank, "qty": b["qty"], "close": b["close"], "rsi2": b["rsi2"],
                                  "below_close": b["below"], "free_slots": plan["book"]["free"],
                                  "data_day": plan["data_day"], "made_at": plan["made_at"]},
                        expected=SWING_EXPECTED)
    buys = _book_buys()
    for p in conn.execute("SELECT id, d, evidence, acted FROM proposals WHERE agent='swing' AND source='live'").fetchall():
        sym = (json.loads(p["evidence"] or "{}")).get("sym")
        lo = date.fromisoformat(p["d"])
        got = next((buys[(sym, (lo + timedelta(days=k)).isoformat())] for k in range(0, 8)
                    if (sym, (lo + timedelta(days=k)).isoformat()) in buys), None)
        if bool(got) != bool(p["acted"]):
            conn.execute("UPDATE proposals SET acted=? WHERE id=?", (int(bool(got)), p["id"]))
    return n


# ── scoring ─────────────────────────────────────────────────────────────────

class _Prices:
    """Split-adjusted daily bars per stock, loaded once per run; the median return of the tracked stocks."""

    def __init__(self, conn):
        self.conn, self.cache, self.med, self.universe = conn, {}, {}, None

    def bars(self, sid: str) -> pd.DataFrame | None:
        if sid not in self.cache:
            from .prices import adjusted_series
            st = self.conn.execute("SELECT * FROM stocks WHERE sid=? OR nse_symbol=? LIMIT 1", (sid, sid)).fetchone()
            df = adjusted_series(self.conn, st) if st else None
            self.cache[sid] = df if df is not None and len(df) else None
        return self.cache[sid]

    def median_return(self, d0: pd.Timestamp, d1: pd.Timestamp) -> float | None:
        key = (d0, d1)
        if key not in self.med:
            if self.universe is None:
                self.universe = [r["sid"] for r in self.conn.execute(
                    "SELECT sid FROM stocks WHERE (in_portfolio=1 OR in_watchlist=1) AND is_sme=0").fetchall()]
            rets = []
            for sid in self.universe:
                df = self.bars(sid)
                if df is None:
                    continue
                c = df["close"]
                a, b = c.index.searchsorted(d0, side="right") - 1, c.index.searchsorted(d1, side="right") - 1
                if a >= 0 and b > a and c.index[a] >= d0 - pd.Timedelta(days=5):
                    rets.append(float(c.iloc[b] / c.iloc[a] - 1))
            self.med[key] = statistics.median(rets) if len(rets) >= 20 else None
        return self.med[key]


def _swing_exit(df: pd.DataFrame, f: int, entry: float) -> tuple[int, float, str] | None:
    """swing/engine.exit_trade for the plan's exit, on adjusted bars: from the day after the fill, a limit sell at
    min(+4%, average of the last 4 closes) never below +0.5%; a limit that the open is above fills at the open;
    day 5 → market sell at the close. None while the exit hasn't happened in the data."""
    o, h, c = df["open"].to_numpy(), df["high"].to_numpy(), df["close"].to_numpy()
    tgt, held = entry * (1 + SWING_EXIT["tp"]), 0
    for k in range(f + 1, len(df)):
        held += 1
        lim, why = tgt, "target"
        if k >= 4:
            tr = max(float(c[k - 4:k].mean()), entry * (1 + SWING_EXIT["floor"]))
            if tr < tgt:
                lim, why = tr, "5dma"
        if o[k] >= lim:
            return k, float(o[k]), why
        if h[k] >= lim * (1 + THROUGH):
            return k, float(lim), why
        if held >= SWING_EXIT["hold"]:
            return k, float(c[k]) * (1 - SLIP), "time"
    return None


def _score_one(conn, px: _Prices, p: sqlite3.Row, done: set[int]) -> int:
    df = px.bars(p["sid"])
    if df is None or not len(df):
        return 0
    idx, n = df.index, len(df)
    d = pd.Timestamp(p["d"])
    b = int(idx.searchsorted(d))
    if b >= n:
        return 0                                           # the call's own day has no bar yet
    down = p["side"] in DOWN
    scored_on = now_ist().isoformat(timespec="seconds")
    filled, fill_price, trade = 1, p["ref_price"], (None, None)
    if p["setup"] == SWING_SETUP:                      # a swing GTT, or the PM's decision to place it: the fill decides
        if idx[b] != d:
            return 0                                       # plan_for isn't a bar (holiday): wait for the real session
        bar = df.iloc[b]
        if bar["low"] > p["entry"] * (1 - THROUGH):
            filled = 0
        else:
            fill_price = float(min(bar["open"], p["entry"]))
            ex = _swing_exit(df, b, fill_price)
            trade = (None, None) if ex is None else (ex[1] / fill_price - 1, ex[2])
    wrote = 0
    for h in HORIZONS:
        if h in done:
            continue
        if not filled:
            conn.execute("INSERT OR IGNORE INTO outcomes(proposal_id, horizon, scored_on, filled) VALUES(?,?,?,0)",
                         (p["id"], h, scored_on))
            wrote += 1
            continue
        if b + h >= n:
            continue
        end = df.iloc[b + h]
        window = df.iloc[b + 1:b + h + 1]
        ret = float(end["close"] / fill_price - 1)
        hi, lo = float(window["high"].max() / fill_price - 1), float(window["low"].min() / fill_price - 1)
        fav, adv = (-lo, -hi) if down else (hi, lo)
        fav, adv = max(fav, 0.0), min(adv, 0.0)          # best / worst excursion; 0 when it never went that way
        hit = int(ret < 0) if down else int(ret > 0)
        mkt = px.median_return(idx[b], idx[b + h])
        conn.execute("INSERT OR IGNORE INTO outcomes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     (p["id"], h, scored_on, 1, fill_price, round(100 * ret, 3), round(100 * fav, 3),
                      round(100 * adv, 3), hit, None if mkt is None else round(100 * (ret - mkt), 3),
                      None if trade[0] is None else round(100 * trade[0], 3), trade[1]))
        wrote += 1
    if filled and p["setup"] == SWING_SETUP and trade[0] is not None:       # the plan's exit is known: keep it on all rows
        conn.execute("UPDATE outcomes SET trade_ret_pct=?, trade_why=? WHERE proposal_id=?",
                     (round(100 * trade[0], 3), trade[1], p["id"]))
    got = {r[0] for r in conn.execute("SELECT horizon FROM outcomes WHERE proposal_id=?", (p["id"],))}
    if got >= set(HORIZONS):
        conn.execute("UPDATE proposals SET status='scored' WHERE id=?", (p["id"],))
    return wrote


def score(conn: sqlite3.Connection, px: _Prices | None = None, source: str = "live") -> int:
    """Score the open proposals of one source. `px` is the bars provider (the tracker's prices by default)."""
    ensure(conn)
    px, wrote = px or _Prices(conn), 0
    for p in conn.execute("SELECT * FROM proposals WHERE status='open' AND source=? ORDER BY d", (source,)).fetchall():
        done = {r[0] for r in conn.execute("SELECT horizon FROM outcomes WHERE proposal_id=?", (p["id"],))}
        wrote += _score_one(conn, px, p, done)
    return wrote


def run(conn: sqlite3.Connection, force: bool = False) -> dict:
    """The scheduler's pass: read the swing plans (cheap, every tick), score when a new session's prices are in."""
    from . import technicals
    ensure(conn)
    out = {"swing_new": ingest_swing(conn)}
    last = technicals.latest_trading_day(conn)
    stamp = last.isoformat() if last else None
    if force or (stamp and kv_get(conn, "ledger_scored_for") != stamp):
        out["scored"] = score(conn)
        kv_set(conn, "ledger_scored_for", stamp)
    return out


# ── reading it back ─────────────────────────────────────────────────────────

def _src(source: str) -> tuple[str, tuple]:
    """A WHERE fragment on proposals.source ('all' = no filter)."""
    if source == "all":
        return "source IN ('live', 'backtest')", ()
    if source not in SOURCES:
        raise ValueError(f"source must be live, backtest or all, not {source!r}")
    return "source = ?", (source,)


def scorecard(conn: sqlite3.Connection, source: str = "live") -> list[dict]:
    ensure(conn)
    cond, args = _src(source)
    rows = conn.execute(
        "SELECT p.agent, p.setup, p.side, p.acted, p.expected, o.horizon, o.filled, o.ret_pct, o.hit, o.vs_universe_pct, "
        f"o.trade_ret_pct FROM proposals p JOIN outcomes o ON o.proposal_id = p.id WHERE p.{cond}", args).fetchall()
    groups: dict[tuple, list] = {}
    for r in rows:
        groups.setdefault((r["agent"], r["setup"] if r["setup"] == SWING_SETUP else "all", r["side"], r["horizon"]), []).append(r)
    total = {(r["agent"], r["setup"] if r["setup"] == SWING_SETUP else "all", r["side"]): 0 for r in rows}
    for r in conn.execute(f"SELECT agent, setup, side, COUNT(*) n FROM proposals WHERE status != 'withdrawn' AND {cond} "
                          "GROUP BY 1,2,3", args):
        k = (r["agent"], r["setup"] if r["setup"] == SWING_SETUP else "all", r["side"])
        total[k] = total.get(k, 0) + r["n"]                 # zone calls come in several situations: add them up
    out = []
    for (agent, setup, side, h), rs in sorted(groups.items()):
        f = [r for r in rs if r["filled"]]
        rets = [r["ret_pct"] for r in f if r["ret_pct"] is not None]
        mk = [r["vs_universe_pct"] for r in f if r["vs_universe_pct"] is not None]
        tr = [r["trade_ret_pct"] for r in f if r["trade_ret_pct"] is not None]
        exp = json.loads(rs[0]["expected"]) if rs[0]["expected"] else {}
        out.append({"agent": agent, "setup": setup, "side": side, "horizon": h, "proposed": total[(agent, setup, side)],
                    "scored": len(rs), "filled": len(f), "hit_rate": round(sum(r["hit"] for r in f) / len(f), 3) if f else None,
                    "mean_ret_pct": round(sum(rets) / len(rets), 2) if rets else None,
                    "mean_vs_market_pct": round(sum(mk) / len(mk), 2) if mk else None,
                    "plan_exit_mean_pct": round(sum(tr) / len(tr), 2) if tr else None,
                    "acted": sum(1 for r in rs if r["acted"]), "expected": exp.get("win_rate") or exp.get("backtest")})
    return out


def _print_scorecard(conn, source: str = "live") -> None:
    sc = scorecard(conn, source)
    if not sc:
        cond, args = _src(source)
        print(f"nothing scored yet in source '{source}' — proposals are scored after their first session's prices are in")
        n = conn.execute(f"SELECT agent, COUNT(*) FROM proposals WHERE {cond} GROUP BY 1", args).fetchall()
        print("proposals so far:", ", ".join(f"{a} {c}" for a, c in n) or "none")
        return
    print(f"source: {source}")
    print(f"{'agent':6} {'side':7} {'+h':>3} {'prop':>5} {'scored':>6} {'filled':>6} {'hit':>5} {'ret%':>6} {'vs mkt%':>8} "
          f"{'plan exit%':>10} {'acted':>5}  expected")
    for r in sc:
        f = lambda v, w, d=2: f"{v:>{w}.{d}f}" if v is not None else " " * (w - 1) + "–"
        print(f"{r['agent']:6} {r['side']:7} {r['horizon']:>3} {r['proposed']:>5} {r['scored']:>6} {r['filled']:>6} "
              f"{f(r['hit_rate'], 5, 2)} {f(r['mean_ret_pct'], 6)} {f(r['mean_vs_market_pct'], 8)} "
              f"{f(r['plan_exit_mean_pct'], 10)} {r['acted']:>5}  {r['expected'] if r['expected'] is not None else ''}")


def _print_list(conn, n: int, source: str = "live") -> None:
    cond, args = _src(source)
    for p in conn.execute(f"SELECT * FROM proposals WHERE {cond} ORDER BY d DESC, id DESC LIMIT ?", (*args, n)).fetchall():
        oc = conn.execute("SELECT horizon, filled, ret_pct, hit FROM outcomes WHERE proposal_id=? ORDER BY horizon",
                          (p["id"],)).fetchall()
        res = "  ".join(("+%d: %s" % (o["horizon"], "not filled" if not o["filled"] else
                                       f"{o['ret_pct']:+.1f}% {'✓' if o['hit'] else '✗'}")) for o in oc) or "not scored yet"
        print(f"{p['d']} {p['agent']:5} {p['side']:6} {p['sid']:12} @ {p['ref_price'] or 0:g}"
              f"{' (acted)' if p['acted'] else ''} · {p['setup'] or ''} · {res}")


def main(argv: list[str] | None = None) -> None:
    from .db import session
    a = list(sys.argv[1:] if argv is None else argv) or ["scorecard"]
    source = "live"
    if "--source" in a:
        i = a.index("--source")
        source = a[i + 1] if i + 1 < len(a) else sys.exit(__doc__)
        del a[i:i + 2]
    with session() as conn:
        if a[0] == "run":
            print(run(conn, force=True))
        elif a[0] == "scorecard":
            _print_scorecard(conn, source)
        elif a[0] == "list":
            _print_list(conn, int(a[1]) if len(a) > 1 else 20, source)
        else:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
