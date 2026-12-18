"""
Replay the back-tests into the ledger as `source = 'backtest'`, so the scorecard has a baseline before live calls
accumulate. Nothing here touches a live row: it only inserts proposals / outcomes with source 'backtest' (through
ledger.record) and scores them with the ledger's own scorer, fed split-adjusted bars from the NSE bhavcopy panel
(the tracker's own prices start Sep 2025; the back-tests start 2024).

    python -m tracker.ledger_backfill [zones|swing|all] [--dry-run]   # idempotent: a second run writes nothing
    python -m tracker.ledger_backfill check                            # back-test vs scorecard reconciliation, no writes
    python -m tracker.ledger scorecard --source backtest

Stock set: held or watched (in_portfolio / in_watchlist), NSE, with prices in the tracker DB. BSE-only stocks have no panel
bars. The replay ends the day before the first live proposal (and never after 2026-11-26), so it can't collide with a live
row (UNIQUE sid, d, agent, side).

zone — agent 'zone', as if held, from tracker/zones_backtest.py's situations (data/tracker/evals/zones/*.csv), the way
       zones.rule decides at the close; ref_price = that day's close:
         break200 > break100 > break50 (first broken average), closed in the bottom 30% of the range and 3%+ under it,
           the market not down 1.5%   → reduce
         blow-off day, no results that week → book;  the next day down 5%+ → exit (ref = that day's close)
         bull case reached (genuine), up on the day, no results → book
         bear case reached (genuine), closed at ≥ 30% of the range → add   (the story check can't be rebuilt: assumed intact)
         a panic-low day alone has no strong verdict (as live) → nothing written
swing — agent 'swing', setup dip_up200_rsi10_lim1.0 on data/swing universe100: every evening from 2024-11-01 the top 10 signals
       by RSI-2 (the live book's slots), a limit at the zone (swing.live.down), exit as the plan's (scored by the ledger).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import ledger
from .config import TRACKER_DIR

ROOT = Path(__file__).resolve().parent.parent
ZONES_DIR = TRACKER_DIR / "evals" / "zones"
STATS = Path(__file__).resolve().parent / "zones_stats.json"
LAST_DAY = "2026-11-26"            # the back-test's last event day that has a following session in the panel
SWING_START, SWING_SLOTS, SWING_TOP = "2024-11-01", 5, 10
NO_BREAK_WEAK = {"clv": 0.3, "under": -0.03, "selloff": -0.015}     # zones.rule's weak close

EXPECT = {"reduce": "weak_close", "book": "blowoff", "exit": "blowoff_next_down", "add": "bear_touch"}


# ── the stocks, the bars ────────────────────────────────────────────────────

def tracked(conn: sqlite3.Connection) -> dict[str, str]:
    """NSE symbol → sid for every held or watched NSE stock that has prices in the tracker DB."""
    return {r["nse_symbol"]: r["sid"] for r in conn.execute(
        "SELECT sid, nse_symbol FROM stocks WHERE nse_symbol IS NOT NULL AND price_exch='NSE' AND "
        "(in_portfolio=1 OR in_watchlist=1) AND EXISTS (SELECT 1 FROM prices p WHERE p.exch='NSE' AND p.code=stocks.nse_symbol)")}


def zones_panel() -> dict[str, pd.DataFrame]:
    """The NSE daily panel with the SME boards (zones_backtest's cache); swing.data's globals put back after."""
    import swing.data as sd

    from . import zones_backtest as zb
    keep = sd.MAIN_SERIES, sd.PANEL
    try:
        return zb.panel()
    finally:
        sd.MAIN_SERIES, sd.PANEL = keep


class PanelPrices(ledger._Prices):
    """The ledger's bars provider, fed from the panel instead of the tracker's prices (which start Sep 2025)."""

    def __init__(self, conn: sqlite3.Connection, panel: dict[str, pd.DataFrame]):
        super().__init__(conn)
        self.panel = panel
        self.sym = {r["sid"]: r["nse_symbol"] for r in conn.execute("SELECT sid, nse_symbol FROM stocks")}
        self.sym.update({v: v for v in panel["close"].columns})

    def bars(self, sid: str) -> pd.DataFrame | None:
        if sid not in self.cache:
            s = self.sym.get(sid)
            df = None
            if s in self.panel["close"].columns:
                df = pd.DataFrame({k: self.panel[k][s] for k in ("open", "high", "low", "close", "volume")}).dropna(subset=["close"])
                df = df.assign(open=df["open"].fillna(df["close"]), high=df["high"].fillna(df["close"]),
                               low=df["low"].fillna(df["close"]))
            self.cache[sid] = df if df is not None and len(df) else None
        return self.cache[sid]


def cutoff(conn: sqlite3.Connection) -> str:
    """Last day the replay may write: before the first live proposal, and no later than LAST_DAY."""
    ledger.ensure(conn)
    first = conn.execute("SELECT MIN(d) FROM proposals WHERE source='live'").fetchone()[0]
    return min(LAST_DAY, (date.fromisoformat(first) - pd.Timedelta(days=1)).isoformat()) if first else LAST_DAY


# ── zone events ─────────────────────────────────────────────────────────────

def _next_close(bars: pd.DataFrame | None, day: str) -> tuple[str, float] | None:
    if bars is None:
        return None
    i = bars.index.searchsorted(pd.Timestamp(day), side="right")
    return None if i >= len(bars) else (bars.index[i].strftime("%Y-%m-%d"), float(bars["close"].iloc[i]))


def zone_events(T: dict[str, str], end: str, px: PanelPrices) -> list[dict]:
    """Calls the live zone rule would have made, in the rule's precedence; one per (stock, day) — the first stands."""
    sid_of = set(T.values())
    ev: dict[tuple[str, str], dict] = {}

    def add(sid, day, side, setup, ref, why, **evid):
        if day > end or (sid, day) in ev or not ref or ref != ref:
            return
        ev[(sid, day)] = {"sid": sid, "d": day, "side": side, "setup": setup, "ref": float(ref),
                          "evidence": {"backtest": True, "verdict": ledger_verdict(side), "situation": setup, "why": why, **evid}}

    # blow-off days: book (no results that week); the next day down 5%+ → exit the day after
    bo = pd.read_csv(ZONES_DIR / "blowoff.csv")
    bo = bo[bo.sym.isin(T)]
    for r in bo.itertuples():
        sid = T[r.sym]
        nxt = _next_close(px.bars(sid), r.day) if r.next_day <= -0.05 else None
        if nxt:
            add(sid, nxt[0], "exit", "after_blowoff", nxt[1], "a 5%+ fall the day after a blow-off", csv="blowoff.csv",
                blowoff_day=r.day, next_day=round(float(r.next_day), 4))
    for r in bo.itertuples():
        if r.results_day is True or str(r.results_day) == "True":
            continue                                   # results-led: "Let it run", no call
        add(T[r.sym], r.day, "book", "blowoff", r.close, "a blow-off with no results behind it", csv="blowoff.csv",
            day_ret=round(float(r.day_ret), 4), vol_x=round(float(r.vol_x), 1), clv=round(float(r.clv), 3))
    # touches of the bull case: book unless on results
    t = pd.read_csv(ZONES_DIR / "touch.csv")
    t = t[t.sym.isin(sid_of) & (t.genuine == True)]                                   # noqa: E712
    for r in t[t.kind == "bull"].itertuples():
        b = px.bars(r.sym)
        if str(r.results_day) == "True" or b is None or pd.Timestamp(r.day) not in b.index:
            continue
        i = b.index.get_loc(pd.Timestamp(r.day))
        up = i > 0 and b["close"].iloc[i] >= b["close"].iloc[i - 1]
        if up or r.close >= r.bull * 0.95:
            add(r.sym, r.day, "book", "bull_zone", r.close, "at the bull case: the market already pays the upside",
                csv="touch.csv", asof=r.asof, bull=round(float(r.bull), 2))
    # breaks of an average: the first broken (200, 100, 50), weak close → reduce
    first: dict[tuple[str, str], tuple[int, object]] = {}
    for n in (200, 100, 50):
        df = pd.read_csv(ZONES_DIR / f"break{n}.csv")
        for r in df[df.sym.isin(T)].itertuples():
            first.setdefault((r.sym, r.day), (n, r))
    for (sym, day), (n, r) in sorted(first.items(), key=lambda kv: kv[0][1]):
        mkt = r.mkt if r.mkt == r.mkt else 0.0
        if r.clv < NO_BREAK_WEAK["clv"] and r.close_vs_level <= NO_BREAK_WEAK["under"] and mkt > NO_BREAK_WEAK["selloff"]:
            add(T[sym], day, "reduce", f"break{n}", r.close, "closing weak, 3%+ under the broken average, on its own fall",
                csv=f"break{n}.csv", clv=round(float(r.clv), 3), close_vs_level=round(float(r.close_vs_level), 4),
                mkt=round(float(mkt), 4))
    # the bear case reached: add (the story check is assumed intact)
    for r in t[t.kind == "bear"].itertuples():
        if r.clv >= 0.3:
            add(r.sym, r.day, "add", "bear_zone", r.close, "at the bear case with the story intact — where adding paid",
                csv="touch.csv", asof=r.asof, bear=round(float(r.bear), 2), story_assumed=True)
    return list(ev.values())


def ledger_verdict(side: str) -> str:
    return {"reduce": "Reduce", "book": "Book profits", "exit": "Sell the rest", "add": "Add more"}[side]


# ── swing events ────────────────────────────────────────────────────────────

def swing_events(T: dict[str, str], end: str) -> list[dict]:
    import swing.data as sd
    import swing.engine as E
    import swing.live as L

    p = sd.build()
    U = json.loads((ROOT / "data" / "swing" / "universe100.json").read_text())
    missing = [u for u in U if u not in T]
    if missing:
        print(f"swing: {len(missing)} of the 50 are not held/watched with prices and are left out: {missing}")
    U = [u for u in U if u in T]
    ind = E.indicators(p, U)
    S = E.setups(ind, None)[ledger.SWING_SETUP]
    days, out = ind["close"].index, []
    t0 = days.searchsorted(pd.Timestamp(SWING_START))
    sig, zone, score, rsi2, close = S.sig.to_numpy(bool), S.zone.to_numpy(float), S.score.to_numpy(float), ind["rsi2"].to_numpy(float), ind["close"].to_numpy(float)
    for t in range(t0, len(days) - 1):
        plan_for = days[t + 1].strftime("%Y-%m-%d")
        if plan_for > end:
            break
        cands = sorted((j for j in np.nonzero(sig[t])[0] if not np.isnan(score[t, j]) and not np.isnan(zone[t, j])),
                       key=lambda j: -score[t, j])[:SWING_TOP]
        for rank, j in enumerate(cands, 1):
            z = L.down(float(zone[t, j]))
            sym = ind["close"].columns[j]
            out.append({"sid": T[sym], "d": plan_for, "z": z, "target": L.up(z * (1 + ledger.SWING_EXIT["tp"])),
                        "evidence": {"backtest": True, "sym": sym, "rank": rank, "close": round(float(close[t, j]), 2),
                                     "rsi2": round(float(rsi2[t, j]), 1), "below_close": round(z / float(close[t, j]) - 1, 4),
                                     "free_slots": SWING_SLOTS, "data_day": days[t].strftime("%Y-%m-%d")}})
    return out


# ── writing ─────────────────────────────────────────────────────────────────

def _put(conn: sqlite3.Connection, **kw) -> int:
    """ledger.record as source 'backtest'; a live row on the same key is an error, a backtest one is a no-op."""
    ledger.ensure(conn)
    row = conn.execute("SELECT source FROM proposals WHERE sid=? AND d=? AND agent=? AND side=?",
                       (kw["sid"], kw["d"], kw["agent"], kw["side"])).fetchone()
    if row and row[0] != "backtest":
        raise RuntimeError(f"{kw['sid']} {kw['d']} {kw['agent']} {kw['side']} already exists as a {row[0]} proposal")
    return int(ledger.record(conn, source="backtest", **kw))


def run(conn: sqlite3.Connection, what: str = "all", dry: bool = False) -> dict:
    ledger.ensure(conn)
    end = cutoff(conn)
    T = tracked(conn)
    panel = zones_panel()
    px = PanelPrices(conn, panel)
    out: dict = {"end": end, "stocks": len(T)}
    if what in ("zones", "all"):
        ev = zone_events(T, end, px)
        out["zone_events"] = {s: sum(1 for e in ev if e["side"] == s) for s in ("reduce", "book", "exit", "add")}
        if not dry:
            out["zone_new"] = sum(_put(conn, sid=e["sid"], agent="zone", side=e["side"], d=e["d"], ref_price=e["ref"],
                                       setup=e["setup"], held=True, horizon_days=20, evidence=e["evidence"],
                                       expected={"backtest": EXPECT[e["side"]] if e["setup"] != "bull_zone" else "bull_touch"})
                                  for e in ev)
    if what in ("swing", "all"):
        ev = swing_events(T, end)
        out["swing_events"] = len(ev)
        if not dry:
            out["swing_new"] = sum(_put(conn, sid=e["sid"], agent="swing", side="buy", d=e["d"], ref_price=e["z"],
                                        setup=ledger.SWING_SETUP, held=False, entry=e["z"], target=e["target"],
                                        horizon_days=ledger.SWING_EXIT["hold"], evidence=e["evidence"],
                                        expected=ledger.SWING_EXPECTED) for e in ev)
    if not dry:
        out["scored"] = ledger.score(conn, px=px, source="backtest")
    return out


# ── reconciliation ──────────────────────────────────────────────────────────

def _pct(v) -> str:
    return "  –  " if v is None or v != v else f"{100 * v:5.1f}"


def check(conn: sqlite3.Connection) -> None:
    """The scorecard against the numbers it was built from. Hit = the call was right (down calls: the price fell)."""
    ledger.ensure(conn)
    st = json.loads(STATS.read_text())
    T, sid_of = tracked(conn), set(tracked(conn).values())
    sc = {(r["agent"], r["side"], r["horizon"]): r for r in ledger.scorecard(conn, "backtest")}
    print("ZONES — share of cases the price ROSE afterwards (a reduce / book / exit call was right when it fell)")
    print(f"{'call':8} {'hz':>3} {'universe':>9} {'n':>5} | {'CSV n':>6} {'its base':>8} {'from close':>10} | "
          f"{'ledger':>7} {'n':>4}  situation / stats key")
    D = ZONES_DIR

    def ledger_up(setup: str, side: str, h: int):
        r = conn.execute("SELECT COUNT(*) n, AVG(o.ret_pct > 0) up FROM proposals p JOIN outcomes o ON o.proposal_id=p.id "
                         "WHERE p.source='backtest' AND p.agent='zone' AND p.side=? AND p.setup LIKE ? AND o.horizon=? AND "
                         "o.filled=1", (side, setup, h)).fetchone()
        return r["up"], r["n"]

    rows = []
    b = pd.concat([pd.read_csv(D / f"break{n}.csv").assign(n=n) for n in (200, 100, 50)])
    w = b[b.sym.isin(T) & (b.clv < .3) & (b.close_vs_level <= -.03) & (b.mkt.fillna(0) > -.015)].drop_duplicates(["sym", "day"])
    w = w[w.day <= cutoff(conn)]
    for h, col in ((1, "r1"), (20, "r20")):
        ok = w[w[col].notna()]
        close_ret = (1 + ok[col]) * ok["panic"] / ok["close"] - 1       # r = c/panic - 1 → the same close, from the call's close
        rows.append(("reduce", h, "break%", "weak_close", st["weak_close"][col], len(ok), (ok[col] > 0).mean(), (close_ret > 0).mean()))
    bo = pd.read_csv(D / "blowoff.csv")
    bo = bo[bo.sym.isin(T) & (bo.results_day.astype(str) != "True") & (bo.day <= cutoff(conn))]
    for h, col in ((1, "r1"), (20, "r20")):
        ok = bo[bo[col].notna()]
        rows.append(("book", h, "blowoff", "blowoff", st["blowoff"].get(col), len(ok),
                     (ok[col] > 0).mean(), (ok[col] > 0).mean()))
    t = pd.read_csv(D / "touch.csv")
    t = t[t.sym.isin(sid_of) & (t.genuine == True) & (t.day <= cutoff(conn))]       # noqa: E712
    for kind, side, setup, key in (("bull", "book", "bull_zone", "bull_touch"), ("bear", "add", "bear_zone", "bear_touch")):
        g = t[(t.kind == kind) & t.r20.notna()]
        if kind == "bear":
            g = g[g.clv >= 0.3]
        close_ret = (1 + g.r20) * g.px / g.close - 1
        rows.append((side, 20, setup, key, st[key]["r20"], len(g), (g.r20 > 0).mean(), (close_ret > 0).mean()))
    for side, h, setup, key, u, n, own, fromclose in rows:
        lu, ln = ledger_up(setup, side, h)
        u = u or {"up": None, "n": 0}
        print(f"{side:8} {h:>3} {_pct(u['up']):>9} {u['n']:>5} | {n:>6} {_pct(own):>8} {_pct(fromclose):>10} | "
              f"{_pct(lu):>7} {ln:>4}  {setup} / {key}")
    lu, ln = ledger_up("after_blowoff", "exit", 20)
    print(f"{'exit':8} {20:>3} {_pct(st['blowoff_next_down']['r20']['up']):>9} {st['blowoff_next_down']['r20']['n']:>5} | "
          f"{'':>6} {'':>8} {'':>10} | {_pct(lu):>7} {ln:>4}  after_blowoff / blowoff_next_down (stats are from the blow-off close)")
    print("  universe = zones_stats.json (all small caps, its own base); CSV = the same cases on held/watched stocks, from the\n"
          "  back-test's base and re-based to the call day's close — the ledger's base. Only 'from close' vs 'ledger' is like for like.")
    sw = {h: sc.get(("swing", "buy", h)) for h in (1, 5, 20)}
    print("\nSWING — dip_up200_rsi10_lim1.0, limit at the zone, exit 5d tp4% trig>=0.5%")
    r5 = sw[5]
    if r5:
        rows = conn.execute("SELECT o.filled, o.trade_ret_pct FROM proposals p JOIN outcomes o ON o.proposal_id=p.id "
                            "WHERE p.agent='swing' AND p.source='backtest' AND o.horizon=5").fetchall()
        f = [r["trade_ret_pct"] for r in rows if r["filled"] and r["trade_ret_pct"] is not None]
        print(f"  ledger: {len(rows)} proposals, {sum(1 for r in rows if r['filled'])} filled ({100 * sum(1 for r in rows if r['filled']) / len(rows):.0f}%), "
              f"{len(f)} with a closed plan exit: win {100 * np.mean([x > 0 for x in f]):.1f}% gross, mean {np.mean(f):+.2f}%")
    import swing.data as sd
    import swing.engine as E
    import swing.live as L
    p = sd.build()
    U = [u for u in json.loads((ROOT / "data" / "swing" / "universe100.json").read_text()) if u in T]
    ind = E.indicators(p, U)
    A, S = E.arrays(ind), E.setups(ind, None)[ledger.SWING_SETUP]
    ex = {e.name: e for e in E.EXITS}[L.EXIT]
    end = cutoff(conn)
    es = E.summarize(E.event_study(ind, A, S, ex, SWING_START, end))
    print(f"  engine.event_study (every signal, no slots, net of costs): {es}")
    for slots, cap in ((5, 500000.0), (3, 100000.0)):
        res = E.simulate(ind, A, S, ex, SWING_START, end, capital=cap, slots=slots, mode="gtt")
        pf = E.perf(res, cap)
        print(f"  simulate ₹{cap:,.0f} / {slots} slots (the live footer's book): win {pf.get('win%')}%  avg {pf.get('avg%')}%  "
              f"trades {pf.get('trades')}  ret {pf.get('ret%')}%  (footer: ~84% winners)")


def main(argv: list[str] | None = None) -> None:
    from .db import session
    a = list(sys.argv[1:] if argv is None else argv)
    dry = "--dry-run" in a
    a = [x for x in a if not x.startswith("--")] or ["all"]
    with session() as conn:
        if a[0] == "check":
            check(conn)
        elif a[0] in ("zones", "swing", "all"):
            print(run(conn, a[0], dry))
        else:
            sys.exit(__doc__)


if __name__ == "__main__":
    main()
