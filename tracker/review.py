"""
The tracker's self-review (shadow mode): tests the pre-registered hypotheses (hypotheses.py) on the live calls, checks
the data, and proposes at most 3 changes that pass every check — it never edits a rule or a prompt. The default
recommendation is "no change".

Data: live rows only (proposals.source 'live'). Status uses every live row up to the as-of day (cumulative); the last
20 and 40 sessions are shown beside it. The back-test (source 'backtest') is shown as a prior and never pooled.

Statistics, per hypothesis: effect = mean and median; a 95% interval from 2,000 bootstrap draws resampled by stock
(seeded, so a re-run gives the same numbers); a placebo (random other stocks on the same days, shuffled labels, or
random sign flips — see hypotheses.py); Holm's correction across all 15 (an insufficient one counts as p = 1).
  insufficient  below the hypothesis's minimum rows, stocks or sessions
  supported     the interval is past the null in the predicted direction and the placebo is beaten after Holm
  refuted       the interval is past the null the other way
  inconclusive  otherwise
A proposal needs (rules only, no model): enough data, the interval, the placebo after Holm, the same sign with any one
stock left out, the same sign in both halves of the sessions. At most 3, each with its evidence row ids.

Data checks: open proposals past their horizon; tracked stocks with no price on the last session; an agent silent for
3+ sessions while its job ran ok; stale thesis_state; a session with no zone readings or no swing plan; a code sha that
changed while its rule / prompt version did not; outcomes whose horizon spans an ex-date (the ledger compares the raw
call price with back-adjusted bars, so these are left out of every population and listed).

Output: data/tracker/reviews/review-<as-of>.md (what happened apart from what we infer), the tables `reviews` and
`hypothesis_results`, and one low-severity event (dashboard timeline only: below the inbox, never pushed).

    python -m tracker.review                 # review as of the last session; writes the md, tables and event
    python -m tracker.review --dry-run       # read-only: prints the review, writes nothing
    python -m tracker.review --as-of 2027-01-15

The tick runs it (jobs.review_job, after the ledger and pm) every 5th trading day once that session is scored; kv
review_last holds the last scheduled review's day.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import statistics
import sys
from bisect import bisect_left, bisect_right
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import hypotheses as H
from .util import now_ist

ROOT = Path(__file__).resolve().parent.parent
DRAWS = 2000
ALPHA = 0.05
SEED = 20261130
SILENT_SESSIONS = 3
STALE_THESIS_SESSIONS = 2
REGIME_SESSIONS = 20
ONE_SIDED_MOVE, BREADTH_HI, BREADTH_LO = 5.0, 0.70, 0.30
AGENT_OUTPUT = {          # agent: (job_runs.job, SQL for the last day the agent wrote something)
    "zone": ("zones", "SELECT MAX(d) FROM zone_signals"),
    "thesis": ("thesis", "SELECT MAX(substr(as_of, 1, 10)) FROM thesis_state"),
    "conviction": ("conviction", "SELECT MAX(d) FROM conviction_checks"),
    "pm": ("pm", "SELECT MAX(d) FROM pm_days"),
}

DDL = [
    "CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY AUTOINCREMENT, as_of TEXT NOT NULL UNIQUE, run_at TEXT, "
    "code_sha TEXT, sessions_live INTEGER, regime TEXT, flags TEXT, proposals TEXT, recommendation TEXT, md_path TEXT, "
    "event_id INTEGER)",
    "CREATE TABLE IF NOT EXISTS hypothesis_results (review_id INTEGER NOT NULL, hid TEXT NOT NULL, version INTEGER, "
    "hash TEXT, win TEXT NOT NULL, horizon INTEGER NOT NULL, n INTEGER, n1 INTEGER, n0 INTEGER, n_stocks INTEGER, "
    "n_days INTEGER, mean REAL, median REAL, ci_lo REAL, ci_hi REAL, placebo_mean REAL, p_raw REAL, p_holm REAL, "
    "p_opp_holm REAL, loo_ok INTEGER, loo_worst TEXT, halves_ok INTEGER, status TEXT, baseline TEXT, evidence TEXT, "
    "detail TEXT, PRIMARY KEY (review_id, hid, win, horizon))",
]


def review_sha() -> str:
    h = hashlib.sha256()
    for f in ("tracker/review.py", "tracker/hypotheses.py"):
        h.update((ROOT / f).read_bytes())
    return h.hexdigest()[:12]


def _j(s, default=None):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default


def _has(conn, table: str, col: str | None = None) -> bool:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
    return bool(cols) and (col is None or col in cols)


# ── the context the populations read ────────────────────────────────────────

class Ctx:
    def __init__(self, conn: sqlite3.Connection, as_of: str, source: str = "live", px=None):
        from .ledger import _Prices
        self.conn, self.as_of, self.source = conn, as_of, source
        self.px = px or _Prices(conn)
        self.sessions = [r[0] for r in conn.execute(
            "SELECT d FROM trading_days WHERE exch='NSE' AND rows > 0 AND d <= ? ORDER BY d", (as_of,))]
        self.has_source = _has(conn, "proposals", "source")
        self.excluded: dict[str, dict] = {}            # outcome rows left out (ex-date inside the horizon)
        self.asides: dict[str, list] = {}
        self._th = None
        self._meet = None
        self._pool: dict = {}
        self._universe = None

    # sessions
    def session_on_or_before(self, d: str) -> str | None:
        i = bisect_right(self.sessions, d) - 1
        return self.sessions[i] if i >= 0 else None

    def session_after(self, d: str, n: int) -> str | None:
        i = bisect_right(self.sessions, d) - 1 + n
        return self.sessions[i] if 0 <= i < len(self.sessions) else None

    def sessions_between(self, a: str, b: str) -> int:
        a, b = min(a, b), max(a, b)
        return bisect_right(self.sessions, b) - bisect_right(self.sessions, a)

    def rows(self, sql: str, args=()) -> list:
        return self.conn.execute(sql, args).fetchall()

    # prices
    def _bar_span(self, sid: str, d: str, h: int):
        df = self.px.bars(sid)
        if df is None:
            return None
        idx = df.index
        b = int(idx.searchsorted(pd.Timestamp(d)))
        if b >= len(df) or idx[b] - pd.Timestamp(d) > pd.Timedelta(days=5) or b + h >= len(df):
            return None
        if idx[b + h] > pd.Timestamp(self.as_of):
            return None
        return df, b

    def fwd(self, sid: str, d: str, h: int) -> dict | None:
        """Return (%) from the close of the call's session to h sessions later, on adjusted bars at both ends, and the
        same minus the median tracked stock's."""
        got = self._bar_span(sid, d, h)
        if not got:
            return None
        df, b = got
        c = df["close"]
        ret = float(c.iloc[b + h] / c.iloc[b] - 1)
        med = self.px.median_return(df.index[b], df.index[b + h])
        return {"ret": 100 * ret, "vs": None if med is None else 100 * (ret - med)}

    def spans_exdate(self, sid: str, d: str, h: int) -> bool:
        df = self.px.bars(sid)
        if df is None or "factor" not in df:
            return False
        idx = df.index
        b = int(idx.searchsorted(pd.Timestamp(d)))
        e = min(b + max(h, 1), len(df) - 1)
        return bool((df["factor"].iloc[b + 1:e + 1] != 1.0).any()) if b < len(df) else False

    def universe(self) -> list[str]:
        if self._universe is None:
            self._universe = [r[0] for r in self.conn.execute(
                "SELECT sid FROM stocks WHERE (in_portfolio=1 OR in_watchlist=1) AND is_sme=0 ORDER BY sid")]
        return self._universe

    def pool(self, d: str, h: int, kind: str) -> dict[str, float]:
        """The placebo metric for every tracked stock on day d: {'vs': vs-median %, 'half_ret': 0.5 × return %}."""
        key = (d, h, kind)
        if key not in self._pool:
            out = {}
            for sid in self.universe():
                f = self.fwd(sid, d, h)
                if f:
                    v = f["vs"] if kind == "vs" else 0.5 * f["ret"]
                    if v is not None:
                        out[sid] = v
            self._pool[key] = out
        return self._pool[key]

    # ledger rows
    def _src(self) -> tuple[str, tuple]:
        return (" AND p.source=?", (self.source,)) if self.has_source else ("", ())

    def _ledger_rows(self, where: str, args: tuple, h: int, field: str) -> list[dict]:
        src, sargs = self._src()
        q = (f"SELECT p.id, p.sid, p.d, p.agent, p.side, p.setup, p.evidence, o.{field} AS v, o.filled, o.scored_on "
             f"FROM proposals p JOIN outcomes o ON o.proposal_id=p.id AND o.horizon=? WHERE p.status != 'withdrawn' "
             f"AND p.d <= ?{src} AND {where} ORDER BY p.d, p.id")
        out = []
        for r in self.conn.execute(q, (h, self.as_of, *sargs, *args)):
            if not r["filled"] or r["v"] is None:
                continue
            if self.source == "live" and (r["scored_on"] or "")[:10] > self.as_of:
                continue
            if self.spans_exdate(r["sid"], r["d"], h):
                self.excluded[f"proposals:{r['id']}"] = {"sid": r["sid"], "d": r["d"], "horizon": h}
                continue
            out.append({"id": f"proposals:{r['id']}", "sid": r["sid"], "d": r["d"], "value": float(r["v"]),
                        "evidence": _j(r["evidence"], {}), "agent": r["agent"]})
        return out

    def ledger(self, agent: str, sides, h: int, setups=None, setup_like: str | None = None,
               field: str = "vs_universe_pct") -> list[dict]:
        where = f"p.agent=? AND p.side IN ({','.join('?' * len(sides))})"
        args: tuple = (agent, *sides)
        if setups:
            where += f" AND p.setup IN ({','.join('?' * len(setups))})"
            args += tuple(setups)
        if setup_like:
            where += " AND p.setup LIKE ?"
            args += (setup_like,)
        return self._ledger_rows(where, args, h, field)

    def ledger_ids(self, ids, h: int, field: str = "vs_universe_pct") -> list[dict]:
        ids = [int(i) for i in ids]
        if not ids:
            return []
        return self._ledger_rows(f"p.id IN ({','.join('?' * len(ids))})", tuple(ids), h, field)

    def swing_trades(self) -> list[dict]:
        """Swing GTTs scored at +1: filled flag; value = the plan's exit return net of buy + sell costs (filled and
        exit known). Ex-date spans left out."""
        cost = swing_cost_pct()
        src, sargs = self._src()
        out = []
        for r in self.conn.execute(
                "SELECT p.id, p.sid, p.d, o.filled, o.trade_ret_pct, o.scored_on FROM proposals p JOIN outcomes o ON "
                f"o.proposal_id=p.id AND o.horizon=1 WHERE p.agent='swing' AND p.status != 'withdrawn' AND p.d <= ?{src} "
                "ORDER BY p.d, p.id", (self.as_of, *sargs)):
            if self.source == "live" and (r["scored_on"] or "")[:10] > self.as_of:
                continue
            if r["filled"] and self.spans_exdate(r["sid"], r["d"], 5):
                self.excluded[f"proposals:{r['id']}"] = {"sid": r["sid"], "d": r["d"], "horizon": 5}
                continue
            out.append({"id": f"proposals:{r['id']}", "sid": r["sid"], "d": r["d"], "filled": int(r["filled"] or 0),
                        "value": None if not r["filled"] or r["trade_ret_pct"] is None else float(r["trade_ret_pct"]) - cost})
        return out

    # other agents' tables (live only: none of them has a back-test)
    def zone_signals(self, verdict=None, situation=None, ai_disagrees=False) -> list[dict]:
        if self.source != "live" or not _has(self.conn, "zone_signals"):
            return []
        out = []
        for r in self.conn.execute("SELECT sid, d, verdict, situation, rule, ai FROM zone_signals WHERE d >= ? AND d <= ? "
                                   "ORDER BY d, sid", (H.LIVE_START, self.as_of)):
            rule, ai = _j(r["rule"], {}) or {}, _j(r["ai"], {}) or {}
            row = {"sid": r["sid"], "d": r["d"], "verdict": r["verdict"], "situation": r["situation"],
                   "rule_verdict": rule.get("verdict"), "ai_verdict": ai.get("verdict")}
            if verdict and r["verdict"] != verdict:
                continue
            if situation and r["situation"] != situation:
                continue
            if ai_disagrees and not (row["ai_verdict"] and row["rule_verdict"] and row["ai_verdict"] != row["rule_verdict"]):
                continue
            out.append(row)
        return out

    def _thesis(self) -> dict[str, list]:
        if self._th is None:
            self._th = {}
            if self.source == "live" and _has(self.conn, "thesis_history"):
                for r in self.conn.execute("SELECT sid, at, to_state, reasons FROM thesis_history ORDER BY at, id"):
                    self._th.setdefault(r["sid"], []).append((r["at"][:10], r["to_state"], _j(r["reasons"], [])))
        return self._th

    def thesis_at(self, sid: str, d: str) -> str | None:
        rows = [x for x in self._thesis().get(sid, []) if x[0] <= d]
        return rows[-1][1] if rows else None

    def thesis_reasons_before(self, sid: str, d: str) -> list | None:
        rows = [x for x in self._thesis().get(sid, []) if x[0] < d]
        return rows[-1][2] if rows else None

    def thesis_samples(self, every: int = 20):
        for sid, rows in self._thesis().items():
            first = self.session_on_or_before(rows[0][0]) or rows[0][0]
            i = bisect_left(self.sessions, first)
            while i < len(self.sessions):
                d = self.sessions[i]
                yield sid, d, self.thesis_at(sid, d)
                i += every

    def meetings(self, sid: str) -> list[str]:
        if self._meet is None:
            self._meet = {}
            for r in self.conn.execute("SELECT sid, data FROM events WHERE type='board_meeting' AND sid IS NOT NULL"):
                md = (_j(r["data"], {}) or {}).get("meeting_date")
                try:
                    md = datetime.strptime(md, "%d-%b-%Y").date().isoformat() if md else None
                except ValueError:
                    md = None
                if md:
                    self._meet.setdefault(r["sid"], set()).add(md)
        return sorted(self._meet.get(sid, ()))

    def pm_sources(self, actions) -> list[tuple[int, str]]:
        """(proposal id, 'vetoed' | 'recommended') for each proposal a pm buy / add decision came from; the latest
        decision about a proposal wins."""
        if self.source != "live" or not _has(self.conn, "decisions"):
            return []
        last: dict[int, str] = {}
        for r in self.conn.execute(
                f"SELECT id, sources, status FROM decisions WHERE action IN ({','.join('?' * len(actions))}) AND "
                "status IN ('vetoed', 'recommended') AND d <= ? ORDER BY id", (*actions, self.as_of)):
            for pid in _j(r["sources"], []) or []:
                if isinstance(pid, int):
                    last[pid] = r["status"]
        return sorted(last.items())

    def aside(self, hid: str, row: dict) -> None:
        self.asides.setdefault(hid, []).append(row)


def swing_cost_pct(slot: float = 100_000.0) -> float:
    """Buy + sell costs of a ₹1 lakh swing trade, % (swing/engine.py: STT, stamp, exchange, SEBI, GST, DP)."""
    try:
        sys.path.insert(0, str(ROOT))
        from swing import engine
        return 100 * (engine.buy_cost(slot) + engine.sell_cost(slot)) / slot
    except Exception:
        return 0.25


# ── statistics ──────────────────────────────────────────────────────────────

def _effect(kind: str, v: np.ndarray, g: np.ndarray | None) -> tuple[float, float]:
    if kind == "two":
        a, b = v[g == 1], v[g == 0]
        if not len(a) or not len(b):
            return float("nan"), float("nan")
        return float(a.mean() - b.mean()), float(np.median(a) - np.median(b))
    if not len(v):
        return float("nan"), float("nan")
    return float(v.mean()), float(np.median(v))


def _clusters(sids: list[str]) -> list[np.ndarray]:
    by: dict[str, list[int]] = {}
    for i, s in enumerate(sids):
        by.setdefault(s, []).append(i)
    return [np.array(by[s]) for s in sorted(by)]


def bootstrap(kind: str, v: np.ndarray, g, sids: list[str], rng, draws: int = DRAWS) -> np.ndarray:
    """Effect (mean) over `draws` resamples of whole stocks."""
    cl = _clusters(sids)
    out = np.empty(draws)
    for k in range(draws):
        pick = rng.integers(0, len(cl), len(cl))
        idx = np.concatenate([cl[i] for i in pick])
        out[k] = _effect(kind, v[idx], None if g is None else g[idx])[0]
    return out[~np.isnan(out)]


def holm(ps: list[float]) -> list[float]:
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj, run = [1.0] * m, 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[i]))
        adj[i] = run
    return adj


def _beyond(x: float, null: float, direction: int) -> bool:
    return (x > null) if direction > 0 else (x < null)


def placebo_p(h: H.Hypothesis, rows: list[dict], ctx: Ctx, obs: float, rng) -> tuple[float, float, float | None]:
    """One-sided p in the predicted direction, p the other way, and the placebo's mean."""
    v = np.array([r["value"] for r in rows], dtype=float)
    if h.kind == "one":
        cols = []
        for r in rows:
            pool = [x for s, x in ctx.pool(r["d"], h.horizon, h.placebo).items() if s != r["sid"]]
            if not pool:
                return 1.0, 1.0, None
            cols.append(rng.choice(np.array(pool), DRAWS))
        dist = np.vstack(cols).mean(axis=0)
        ref = obs
    elif h.kind == "two":
        g = np.array([r["group"] for r in rows])
        v2 = v - h.null * g
        ref = _effect("two", v2, g)[0]
        dist = np.array([_effect("two", v2, rng.permutation(g))[0] for _ in range(DRAWS)])
    elif h.kind == "paired":
        ref = obs
        dist = np.array([(v * rng.choice((-1.0, 1.0), len(v))).mean() for _ in range(DRAWS)])
    else:
        return 1.0, 1.0, None
    d = h.direction or 1
    p = (1 + np.sum(d * (dist - ref) >= 0)) / (DRAWS + 1)
    q = (1 + np.sum(d * (dist - ref) <= 0)) / (DRAWS + 1)
    return float(p), float(q), float(dist.mean())


def _rng(h: H.Hypothesis, tag: str):
    return np.random.default_rng([SEED, int(hashlib.sha256(f"{h.id}:{h.version}:{tag}".encode()).hexdigest()[:8], 16)])


def counts(h: H.Hypothesis, rows: list[dict]) -> dict:
    n1 = sum(1 for r in rows if r.get("group") == 1) if h.kind == "two" else len(rows)
    n0 = sum(1 for r in rows if r.get("group") == 0) if h.kind == "two" else None
    return {"n": len(rows), "n1": n1, "n0": n0, "n_stocks": len({r["sid"] for r in rows}),
            "n_days": len({r["d"] for r in rows})}


def enough(h: H.Hypothesis, c: dict) -> bool:
    groups_ok = c["n1"] >= h.min_n and (h.kind != "two" or (c["n0"] or 0) >= h.min_n)
    return groups_ok and c["n_stocks"] >= h.min_stocks and c["n_days"] >= h.min_days


def describe(h: H.Hypothesis, rows: list[dict], rng, ci: bool = True) -> dict:
    """n, effect and (optionally) its interval — no status."""
    c = counts(h, rows)
    v = np.array([r["value"] for r in rows], dtype=float)
    g = np.array([r["group"] for r in rows]) if h.kind == "two" else None
    mean, med = _effect(h.kind, v, g)
    out = {**c, "mean": None if np.isnan(mean) else mean, "median": None if np.isnan(med) else med,
           "ci_lo": None, "ci_hi": None}
    if ci and c["n_stocks"] >= 2 and not np.isnan(mean):
        bs = bootstrap(h.kind, v, g, [r["sid"] for r in rows], rng)
        if len(bs):
            out["ci_lo"], out["ci_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
    return out


def robustness(h: H.Hypothesis, rows: list[dict], claim: int, null: float) -> dict:
    """Leave-one-stock-out and the two halves of the sessions, against the claimed direction."""
    v = np.array([r["value"] for r in rows], dtype=float)
    g = np.array([r["group"] for r in rows]) if h.kind == "two" else None
    sids = np.array([r["sid"] for r in rows])
    loo, worst = True, None
    for s in sorted(set(sids)):
        keep = sids != s
        e = _effect(h.kind, v[keep], None if g is None else g[keep])[0]
        if worst is None or (not np.isnan(e) and claim * (e - null) < claim * (worst[1] - null)):
            worst = (s, e)
        if np.isnan(e) or not _beyond(e, null, claim):
            loo = False
    days = sorted({r["d"] for r in rows})
    first = set(days[:len(days) // 2])
    halves = len(days) >= 2
    for part in (True, False):
        keep = np.array([(r["d"] in first) == part for r in rows])
        e = _effect(h.kind, v[keep], None if g is None else g[keep])[0] if keep.any() else float("nan")
        if np.isnan(e) or not _beyond(e, null, claim):
            halves = False
    return {"loo_ok": loo, "loo_worst": None if worst is None else {"sid": worst[0], "effect": worst[1]},
            "halves_ok": halves}


def evaluate(h: H.Hypothesis, ctx: Ctx, prior_ctx: Ctx | None) -> dict:
    """Everything for one hypothesis except Holm and the final status (they need all 15)."""
    rows = h.population(ctx, h.horizon)
    res = {"h": h, "rows": rows, "wins": {}, "also": {}, "prior": None}
    if h.kind == "drift":
        return drift(h, rows, ctx, prior_ctx, res)
    c = counts(h, rows)
    res.update(c)
    res.update(describe(h, rows, _rng(h, "all")))
    res["enough"] = enough(h, c)
    res["p"], res["p_opp"], res["placebo_mean"] = 1.0, 1.0, None
    if res["enough"] and res["mean"] is not None:
        res["p"], res["p_opp"], res["placebo_mean"] = placebo_p(h, rows, ctx, res["mean"], _rng(h, "placebo"))
    for w in (20, 40):
        start = ctx.sessions[-w] if len(ctx.sessions) >= w else (ctx.sessions[0] if ctx.sessions else ctx.as_of)
        res["wins"][f"w{w}"] = describe(h, [r for r in rows if r["d"] >= start], None, ci=False)
    for a in h.also:
        res["also"][a] = describe(h, h.population(ctx, a), _rng(h, f"also{a}"))
    if h.prior and prior_ctx is not None:
        res["prior"] = describe(h, h.population(prior_ctx, h.horizon), _rng(h, "prior"))
    return res


def _rate_ci(vals: list[float], sids: list[str], rng) -> tuple[float | None, float | None, float | None]:
    if not vals:
        return None, None, None
    v = np.array(vals, dtype=float)
    m = float(v.mean())
    if len(set(sids)) < 2:
        return m, None, None
    bs = bootstrap("one", v, None, sids, rng)
    return m, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def _swing_parts(rows: list[dict], rng) -> dict:
    trades = [r for r in rows if r["filled"] and r["value"] is not None]
    return {"fill": _rate_ci([100.0 * r["filled"] for r in rows], [r["sid"] for r in rows], rng),
            "win": _rate_ci([100.0 * (r["value"] > 0) for r in trades], [r["sid"] for r in trades], rng),
            "net": _rate_ci([r["value"] for r in trades], [r["sid"] for r in trades], rng),
            "gtts": len(rows), "trades": len(trades)}


def drift(h: H.Hypothesis, rows: list[dict], ctx: Ctx, prior_ctx: Ctx | None, res: dict) -> dict:
    trades = [r for r in rows if r["filled"] and r["value"] is not None]
    c = counts(h, trades)
    res.update(c)
    res["rows"] = trades
    res["enough"] = enough(h, c)
    live = _swing_parts(rows, _rng(h, "live"))
    prior = _swing_parts(prior_ctx.swing_trades(), _rng(h, "prior")) if prior_ctx is not None else None
    res["parts"] = {"live": live, "prior": prior}
    res["prior"] = None if prior is None else {"n": prior["trades"], "mean": prior["net"][0], "median": None,
                                               "ci_lo": prior["net"][1], "ci_hi": prior["net"][2],
                                               "n_stocks": None, "n_days": None, "n1": prior["trades"], "n0": None}
    pn = prior["net"][0] if prior and prior["net"][0] is not None else None
    v = np.array([r["value"] for r in trades], dtype=float)
    res["mean"] = float(v.mean() - pn) if len(v) and pn is not None else None
    res["median"] = float(np.median(v) - pn) if len(v) and pn is not None else None
    res["ci_lo"] = res["ci_hi"] = None
    res["p"] = res["p_opp"] = 1.0
    res["placebo_mean"] = None
    if len(v) and pn is not None and c["n_stocks"] >= 2:
        bs = bootstrap("one", v, None, [r["sid"] for r in trades], _rng(h, "drift")) - pn
        res["ci_lo"], res["ci_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
        if res["enough"]:
            res["p"] = res["p_opp"] = float(min(1.0, 2 * min(np.mean(bs <= 0), np.mean(bs >= 0)) + 1 / DRAWS))
    for w in (20, 40):
        start = ctx.sessions[-w] if len(ctx.sessions) >= w else (ctx.sessions[0] if ctx.sessions else ctx.as_of)
        part = [r for r in trades if r["d"] >= start]
        res["wins"][f"w{w}"] = {**counts(h, part), "mean": (float(np.mean([r["value"] for r in part])) - pn)
                                if part and pn is not None else None, "median": None}
    for r in trades:
        r["value_vs_prior"] = r["value"] - (pn or 0.0)
    return res


def status_of(res: dict, p_holm: float, p_opp_holm: float) -> str:
    h: H.Hypothesis = res["h"]
    if not res["enough"] or res["mean"] is None:
        return "insufficient"
    lo, hi = res["ci_lo"], res["ci_hi"]
    if lo is None or hi is None:
        return "inconclusive"
    if h.kind == "drift":
        live, prior = res["parts"]["live"], res["parts"]["prior"]
        if not prior:
            return "inconclusive"
        drifted = any(live[k][1] is not None and prior[k][0] is not None and not (live[k][1] <= prior[k][0] <= live[k][2])
                      for k in ("fill", "win", "net"))
        if drifted:
            return "refuted"
        inside = all(prior[k][1] is not None and live[k][0] is not None and prior[k][1] <= live[k][0] <= prior[k][2]
                     for k in ("fill", "win", "net"))
        return "supported" if inside else "inconclusive"
    d, c = h.direction, h.null
    if (d > 0 and lo > c) or (d < 0 and hi < c):
        return "supported" if p_holm < ALPHA else "inconclusive"
    if (d > 0 and hi < c) or (d < 0 and lo > c):
        return "refuted"
    return "inconclusive"


# ── data checks ─────────────────────────────────────────────────────────────

def data_checks(conn: sqlite3.Connection, ctx: Ctx, prior_ctx: Ctx | None = None) -> list[dict]:
    flags: list[dict] = []
    S, as_of = ctx.sessions, ctx.as_of
    last = S[-1] if S else None
    add = lambda kind, msg, ids=None: flags.append({"check": kind, "message": msg, "ids": ids or []})

    if _has(conn, "proposals"):
        src = " AND source='live'" if ctx.has_source else ""
        late = []
        for r in conn.execute(f"SELECT id, d, agent FROM proposals WHERE status='open' AND d <= ?{src}", (as_of,)):
            got = {o[0] for o in conn.execute("SELECT horizon FROM outcomes WHERE proposal_id=?", (r["id"],))}
            due = [h for h in (1, 5, 20) if ctx.sessions_between(r["d"], as_of) >= h + 2 and h not in got]
            if due:
                late.append((r["id"], r["agent"], due))
        if late:
            add("open_past_horizon", f"{len(late)} open live proposals have a horizon 2+ sessions overdue and not scored "
                                     f"(agents: {', '.join(sorted({a for _, a, _ in late}))})", [f"proposals:{i}" for i, _, _ in late])

    if last:
        miss = []
        for s in conn.execute("SELECT sid, price_exch, nse_symbol, bse_code, isin FROM stocks WHERE (in_portfolio=1 OR "
                              "in_watchlist=1) AND exited_on IS NULL"):
            code = s["nse_symbol"] if s["price_exch"] == "NSE" else s["bse_code"]
            got = conn.execute("SELECT MAX(d) FROM prices WHERE exch=? AND (code=? OR isin=?) AND d <= ?",
                               (s["price_exch"] or "NSE", code or "", s["isin"] or "", as_of)).fetchone()[0]
            if got != last:
                miss.append(s["sid"])
        if miss:
            add("stale_prices", f"{len(miss)} tracked stocks have no price on the last session {last}: "
                                f"{', '.join(miss[:10])}{' …' if len(miss) > 10 else ''}", [f"stocks:{s}" for s in miss])

    for agent, (job, q) in AGENT_OUTPUT.items():
        try:
            out = conn.execute(q).fetchone()[0]
        except sqlite3.OperationalError:
            out = None
        ok = conn.execute("SELECT MAX(started_at) FROM job_runs WHERE job=? AND ok=1", (job,)).fetchone()[0]
        if ok and (out is None or ctx.sessions_between(out, as_of) >= SILENT_SESSIONS) and ok[:10] >= (out or ""):
            add("agent_silent", f"{agent}: last output {out or 'never'}, {ctx.sessions_between(out or S[0], as_of) if S else '?'} "
                                f"sessions before {as_of}, while its job ({job}) last ran ok at {ok}")

    if _has(conn, "thesis_state") and last:
        stale = [r["sid"] for r in conn.execute(
            "SELECT s.sid, t.as_of FROM stocks s LEFT JOIN thesis_state t ON t.sid=s.sid WHERE (s.in_portfolio=1 OR "
            "s.in_watchlist=1) AND s.exited_on IS NULL") if r["as_of"] is None
            or ctx.sessions_between(r["as_of"][:10], as_of) >= STALE_THESIS_SESSIONS]
        if stale:
            add("stale_thesis", f"{len(stale)} tracked stocks have no thesis_state or one {STALE_THESIS_SESSIONS}+ sessions "
                                f"old: {', '.join(stale[:10])}{' …' if len(stale) > 10 else ''}", [f"thesis_state:{s}" for s in stale])

    from .ledger import SWING_LIVE
    zone_days = {r[0] for r in conn.execute("SELECT DISTINCT d FROM zone_signals")} if _has(conn, "zone_signals") else set()
    plans = {p.stem.replace("plan_", "") for p in (SWING_LIVE / "plans").glob("plan_*.json")} \
        if (SWING_LIVE / "plans").exists() else set()
    for d in (x for x in S if x >= H.LIVE_START):
        if d not in zone_days:
            add("missing_zone_day", f"no zone readings for the session {d}")
        if d not in plans:
            add("missing_plan_day", f"no swing plan for the session {d} (data/swing/live/plans/plan_{d}.json)")

    from . import versions
    for table in ("proposals", "decisions"):
        if not _has(conn, table, "code_sha"):
            continue
        agent_col = "agent" if table == "proposals" else "'pm'"
        for r in conn.execute(f"SELECT {agent_col} AS a, rule_version, prompt_version, COUNT(DISTINCT code_sha) n, "
                              f"GROUP_CONCAT(DISTINCT code_sha) shas FROM {table} WHERE code_sha IS NOT NULL GROUP BY 1, 2, 3"):
            if r["n"] > 1:
                add("sha_without_bump", f"{table}: agent {r['a']} has {r['n']} code shas ({r['shas']}) under "
                                        f"{r['rule_version']} / {r['prompt_version']}")
        for agent, cur in versions.STAMPS.items():
            q = (f"SELECT rule_version, prompt_version, code_sha FROM {table} WHERE code_sha IS NOT NULL"
                 + (" AND agent=?" if table == "proposals" else "") + " ORDER BY id DESC LIMIT 1")
            if table == "decisions" and agent != "pm":
                continue
            got = conn.execute(q, (agent,) if table == "proposals" else ()).fetchone()
            if got and got["rule_version"] == cur["rule_version"] and got["prompt_version"] == cur["prompt_version"] \
                    and got["code_sha"] != cur["code_sha"]:
                add("sha_without_bump", f"{agent}: the code on disk ({cur['code_sha']}) differs from the last stamped "
                                        f"{table} row ({got['code_sha']}) with the same versions {cur['rule_version']} / "
                                        f"{cur['prompt_version']}")
    for p in H.check(conn):
        add("hypothesis_edited", p)

    if ctx.excluded:
        add("ex_date", f"{len(ctx.excluded)} outcomes span an ex-date inside their horizon and are left out (the ledger "
                       "compares the raw call price with back-adjusted bars)", sorted(ctx.excluded))
    if prior_ctx is not None and prior_ctx.excluded:
        add("ex_date_backtest", f"{len(prior_ctx.excluded)} back-test outcomes span an ex-date and are left out of the "
                                "priors", sorted(prior_ctx.excluded))
    return flags


def regime(ctx: Ctx) -> dict:
    S = ctx.sessions
    if len(S) < 2:
        return {"label": "unknown", "n": 0}
    a, b = S[-min(REGIME_SESSIONS, len(S) - 1) - 1], S[-1]
    rets = []
    for sid in ctx.universe():
        df = ctx.px.bars(sid)
        if df is None:
            continue
        c = df["close"]
        i, j = c.index.searchsorted(pd.Timestamp(a)), c.index.searchsorted(pd.Timestamp(b), side="right") - 1
        if i < len(c) and j > i and c.index[i] == pd.Timestamp(a) and c.index[j] == pd.Timestamp(b):
            rets.append(100 * float(c.iloc[j] / c.iloc[i] - 1))
    if not rets:
        return {"label": "unknown", "n": 0, "from": a, "to": b}
    med, breadth = statistics.median(rets), sum(r > 0 for r in rets) / len(rets)
    one_sided = abs(med) > ONE_SIDED_MOVE or breadth > BREADTH_HI or breadth < BREADTH_LO
    label = ("rising" if med > 0 else "falling") + (" (one-sided market)" if one_sided else "")
    return {"label": label, "one_sided": one_sided, "median_ret_pct": round(med, 2), "breadth": round(breadth, 3),
            "n": len(rets), "from": a, "to": b}


# ── the review ──────────────────────────────────────────────────────────────

def judge(results: list[dict]) -> list[dict]:
    """Holm across all the results, then each one's status and its leave-one-out / halves checks."""
    ph = holm([r["p"] for r in results])
    po = holm([r["p_opp"] for r in results])
    for r, a, b in zip(results, ph, po):
        h = r["h"]
        r["p_holm"], r["p_opp_holm"] = a, b
        r["status"] = status_of(r, a, b)
        claim = (h.direction or 1) * (-1 if r["status"] == "refuted" else 1)
        null = h.null
        rows = r["rows"]
        if h.kind == "drift":
            rows = [{**x, "value": x["value_vs_prior"]} for x in rows]
            claim = 1 if (r["mean"] or 0) > 0 else -1
        r.update(robustness(h, rows, claim, null) if r["enough"] and rows else
                 {"loo_ok": False, "loo_worst": None, "halves_ok": False})
    return results


def _swing_dir() -> Path:
    from . import ledger
    return ledger.SWING_LIVE


def _book_line(trades: list[dict], open_n: int, equity: float, capital: float, max_dd: float | None) -> dict:
    pnl = [float(t.get("pnl") or 0) for t in trades]
    return {"closed": len(trades), "won": sum(1 for x in pnl if x > 0), "pnl": round(sum(pnl), 2), "open": open_n,
            "equity": round(float(equity), 2), "ret": float(equity) / float(capital) - 1 if capital else None,
            "max_dd": max_dd}


def swing_books(as_of: str, live_dir: Path | None = None) -> dict:
    """The swing rule followed exactly (paper.json, written by swing/live.py paper_book each evening) beside your
    recorded book (the book in the latest plan made from prices up to `as_of`), both since the book's start, net of
    Zerodha charges, before STCG. Facts only — no statistics: the rule's verdict is H8's, once it has 20 trades."""
    d = live_dir or _swing_dir()
    out: dict = {"paper": None, "real": None, "weeks": [], "flags": []}
    add = lambda kind, msg: out["flags"].append({"check": kind, "message": msg, "ids": []})
    f = d / "paper.json"
    paper = _j(f.read_text()) if f.exists() else None
    plans = []
    for p in sorted((d / "plans").glob("plan_*.json")) if (d / "plans").exists() else []:
        js = _j(p.read_text())
        if js and js.get("data_day") and js["data_day"] <= as_of:
            plans.append(js)
    real = plans[-1] if plans else None
    if real:
        b = real.get("book") or {}
        start = b.get("start")
        closed = [t for t in real.get("closed") or []]
        out["real"] = {**_book_line(closed, len(real.get("sells") or []), b.get("equity") or 0, b.get("capital") or 0,
                                    b.get("max_dd")), "start": start, "data_day": real["data_day"]}
    if not paper:
        add("paper_book_missing", "no paper book yet (data/swing/live/paper.json): the swing evening run writes it from "
                                  "its next run")
        return out
    if paper.get("data_day", "") > as_of:
        add("paper_book_later", f"the paper book is from {paper['data_day']}, after this review's {as_of}: shown as of its own day")
    elif real and paper.get("data_day", "") < real["data_day"]:
        add("paper_book_stale", f"the paper book is from {paper['data_day']}, your book from {real['data_day']}")
    out["chart"] = {"vs_rule": paper.get("chart_vs_rule"), "checks": paper.get("target_checks") or []}
    out["paper"] = {**_book_line(paper.get("trades") or [], len(paper.get("open") or []), paper["equity"], paper["capital"],
                                 paper.get("max_dd")),
                    "start": paper["start"], "data_day": paper["data_day"], "index_ret": paper.get("index_ret"),
                    "slots": paper.get("slots"), "capital": paper["capital"]}
    real_eq = {p["data_day"]: (p.get("book") or {}).get("equity") for p in plans}
    last_of_week: dict[tuple, tuple] = {}
    for day, eq in paper.get("curve") or []:
        if day > as_of:
            continue
        last_of_week[date.fromisoformat(day).isocalendar()[:2]] = (day, eq)
    for _, (day, eq) in sorted(last_of_week.items()):
        out["weeks"].append({"week_to": day, "paper": eq, "real": real_eq.get(day)})
    return out


def _books_md(sb: dict) -> list[str]:
    p, r = sb.get("paper"), sb.get("real")
    if not p and not r:
        return []
    ref = p or r
    rs = lambda x: "–" if x is None else f"₹{x:,.0f}"                         # noqa: E731
    pc = lambda x: "–" if x is None else f"{100 * x:+.2f}%"                   # noqa: E731
    L = ["", f"Swing books since {ref['start']} (Zerodha delivery charges included, STCG not):", "",
         "| book | as of | closed trades | won | P&L on closed | open | equity | return | worst drawdown |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, b in (("the rule followed exactly (paper)", p), ("yours, as recorded", r)):
        if b:
            L.append(f"| {name} | {b['data_day']} | {b['closed']} | {b['won']} | {rs(b['pnl'])} | {b['open']} | "
                     f"{rs(b['equity'])} | {pc(b['ret'])} | {pc(b['max_dd'])} |")
    if p:
        L += ["", f"Baseline: the equal-weight small-cap index over the same dates, {pc(p.get('index_ret'))}. Paper = every "
                  "GTT in the evening plan placed, filled when the day's low traded 0.1% through its trigger, best RSI-2 first "
                  f"while {p.get('slots')} slots and the usable cash allowed, sold by the plan's rule; your recorded buys play "
                  "no part. The gap between the two rows is what manual entry, missed alerts and cash cost."]
        if p["closed"] < 20:
            L.append(f"n = {p['closed']} closed paper trades: too few to judge the rule (H8 waits for 20); these are facts, "
                     "not a verdict.")
    ch = sb.get("chart") or {}
    cv, chk = ch.get("vs_rule"), ch.get("checks") or []
    if cv and cv["rule"].get("n"):
        f = lambda x: f"{x['n']} trades · {x['win%']:g}% won · avg {x['avg%']:+.2f}% · {x['days']:g} days"   # noqa: E731
        L += ["", "Chart-based sell target (swing/chart_target.py; shown beside the rule's limit, NOT what the plan uses), "
                  f"exit of every signal since {cv['from']}, net of charges:",
              f"- rule's limit: {f(cv['rule'])}", f"- chart target: {f(cv['chart'])}"]
        ss = cv.get("since_start")
        if ss and ss["rule"].get("n"):
            L.append(f"- since the book began ({ss['from']}): rule {f(ss['rule'])}; chart {f(ss['chart'])}")
    if chk:
        L += ["", "What each plan suggested vs the session (did the day trade up to it):", "",
              "| session | stock | rule limit | hit | chart target | hit | day's high |", "|---|---|---|---|---|---|---|"]
        L += [f"| {c['plan_for']} | {c['sym']} | {c['rule']:g} | {'yes' if c['rule_hit'] else 'no'} | {c['chart']:g} | "
              f"{'yes' if c['chart_hit'] else 'no'} | {c['high']:g} |" for c in chk[-20:]]
        L.append(f"Chart target reached {sum(c['chart_hit'] for c in chk)} of {len(chk)} times, the rule's limit "
                 f"{sum(c['rule_hit'] for c in chk)} of {len(chk)}.")
    if len(sb.get("weeks") or []) > 1:
        L += ["", "| week to | paper equity | your equity |", "|---|---|---|"]
        L += [f"| {w['week_to']} | {rs(w['paper'])} | {rs(w['real'])} |" for w in sb["weeks"]]
    return L


def run_review(conn: sqlite3.Connection, as_of: str) -> dict:
    ctx = Ctx(conn, as_of, "live")
    prior_ctx = Ctx(conn, as_of, "backtest", px=ctx.px) if ctx.has_source else None
    results = judge([evaluate(h, ctx, prior_ctx) for h in H.HYPOTHESES])
    flags = data_checks(conn, ctx, prior_ctx)
    try:
        books = swing_books(as_of)
    except Exception as exc:                                   # the swing files must never stop the review
        books = {"paper": None, "real": None, "weeks": [], "flags": []}
        flags.append({"check": "paper_book_error", "message": f"{exc.__class__.__name__}: {exc}", "ids": []})
    flags += books["flags"]
    reg = regime(ctx)
    props = refute(results)
    return {"as_of": as_of, "ctx": ctx, "results": results, "flags": flags, "regime": reg, "proposals": props,
            "swing_books": books, "sessions_live": sum(1 for d in ctx.sessions if d >= H.LIVE_START)}


def refute(results: list[dict]) -> list[dict]:
    """Rules only: a proposal must have enough data, an interval past the null, a placebo beaten after Holm, the same
    sign with any one stock left out and in both halves of the sessions. At most 3, strongest first."""
    out = []
    for r in results:
        h = r["h"]
        if r["status"] not in ("supported", "refuted"):
            continue
        p = r["p_holm"] if r["status"] == "supported" else r["p_opp_holm"]
        checks = {"min_n": r["enough"], "interval": True, "placebo_holm": p < ALPHA, "leave_one_out": r["loo_ok"],
                  "both_halves": r["halves_ok"]}
        if not all(checks.values()):
            continue
        text = h.if_supported if r["status"] == "supported" else h.if_refuted
        out.append({"hid": h.id, "version": h.version, "status": r["status"], "p_holm": p, "text": text,
                    "checks": checks, "evidence": [x["id"] for x in r["rows"]]})
    out.sort(key=lambda x: x["p_holm"])
    return out[:3]


# ── writing it up ───────────────────────────────────────────────────────────

def _f(x, d=2, sign=True) -> str:
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else (f"{x:+.{d}f}" if sign else f"{x:.{d}f}")


def _n(c: dict, h: H.Hypothesis) -> str:
    if h.kind == "two":
        return f"{c.get('n1', 0)} / {c.get('n0', 0)}"
    return str(c.get("n", 0))


def recommendation(out: dict) -> str:
    return "No change." if not out["proposals"] else \
        f"{len(out['proposals'])} proposal(s) passed every check — for you to decide; nothing is applied."


def markdown(out: dict) -> str:
    ctx, res = out["ctx"], out["results"]
    reg = out["regime"]
    src = " AND source='live'" if ctx.has_source else ""
    calls = ctx.rows(f"SELECT agent, COUNT(*) n, MIN(d) a, MAX(d) b FROM proposals WHERE d <= ?{src} AND status != "
                     "'withdrawn' GROUP BY agent ORDER BY agent", (ctx.as_of,)) if _has(ctx.conn, "proposals") else []
    scored = ctx.rows(f"SELECT p.agent, o.horizon, COUNT(*) n, SUM(o.filled) f FROM outcomes o JOIN proposals p ON "
                      f"p.id=o.proposal_id WHERE p.d <= ?{src.replace('source', 'p.source')} GROUP BY 1, 2 ORDER BY 1, 2",
                      (ctx.as_of,)) if _has(ctx.conn, "outcomes") else []
    by_status: dict[str, int] = {}
    for r in res:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    L = [f"# Tracker review — as of {out['as_of']}", "",
         f"**Recommendation: {recommendation(out)}**", "",
         f"Status of the 15 hypotheses: " + ", ".join(f"{v} {k}" for k, v in sorted(by_status.items())) + ". "
         f"Live sessions since {H.LIVE_START}: {out['sessions_live']}. Review code {review_sha()}.", "",
         "## What happened (facts, live rows only)", "",
         "Calls written to the ledger (not withdrawn):", ""]
    L += [f"- {r['agent']}: {r['n']} calls, {r['a']} → {r['b']}" for r in calls] or ["- none"]
    L += ["", "Outcomes scored so far (rows per horizon; filled = the call had a price to score from):", ""]
    L += [f"- {r['agent']} +{r['horizon']}: {r['n']} scored, {r['f'] or 0} filled" for r in scored] or ["- none yet"]
    L += _books_md(out.get("swing_books") or {})
    L += ["", f"Market over the last {REGIME_SESSIONS} sessions ({reg.get('from', '?')} → {reg.get('to', '?')}): "
              f"median tracked stock {_f(reg.get('median_ret_pct'))}%, breadth {_f(100 * reg['breadth'] if reg.get('breadth') is not None else None, 0, False)}% "
              f"up (n = {reg.get('n', 0)} stocks; baseline 0% and 50%). Label: {reg.get('label')}."
              + (" **Warning: one-sided market — effects measured against the median can mislead.**" if reg.get("one_sided") else ""),
          "", "Data checks:", ""]
    L += [f"- **{f['check']}**: {f['message']}" for f in out["flags"]] or ["- all clear"]
    L += ["", "## What we infer (hypotheses)", "",
          "Effects in % points unless noted; n is rows (group 1 / group 0 for a comparison); the interval is 95% from "
          f"{DRAWS:,} draws resampled by stock; p is the placebo's one-sided p after Holm across all 15. Status needs "
          "30 rows (H8: 20 trades), 10 stocks and 10 sessions first.", "",
          "| id | claim | n | stocks | sessions | mean | median | 95% interval | baseline | placebo mean | p (Holm) | status |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res:
        h = r["h"]
        L.append(f"| {h.id} v{h.version} | {h.claim} | {_n(r, h)} | {r['n_stocks']} | {r['n_days']} | {_f(r['mean'])} | "
                 f"{_f(r['median'])} | [{_f(r['ci_lo'])}, {_f(r['ci_hi'])}] | {h.baseline} | {_f(r['placebo_mean'])} | "
                 f"{_f(r['p_holm'], 3, False)} | **{r['status']}** |")
    L += ["", "Recent windows and the back-test prior (shown, never pooled with live):", "",
          "| id | last 20 sessions: n, mean | last 40 sessions: n, mean | other horizons | back-test prior: n, mean [95%] |",
          "|---|---|---|---|---|"]
    for r in res:
        h = r["h"]
        w20, w40 = r["wins"].get("w20", {}), r["wins"].get("w40", {})
        also = "; ".join(f"+{a}: n {_n(x, h)}, {_f(x['mean'])} [{_f(x['ci_lo'])}, {_f(x['ci_hi'])}]"
                         for a, x in r["also"].items()) or "–"
        pr = r["prior"]
        prs = f"{pr['n']}, {_f(pr['mean'])} [{_f(pr['ci_lo'])}, {_f(pr['ci_hi'])}]" if pr else "–"
        L.append(f"| {h.id} | {_n(w20, h)}, {_f(w20.get('mean'))} | {_n(w40, h)}, {_f(w40.get('mean'))} | {also} | {prs} |")
    h8 = next(r for r in res if r["h"].id == "H8")
    if h8.get("parts"):
        lv, pr = h8["parts"]["live"], h8["parts"]["prior"]
        cell = lambda x: f"{_f(x[0], 1, False)}% [{_f(x[1], 1, False)}, {_f(x[2], 1, False)}]"
        L += ["", f"H8 detail — swing, net of {swing_cost_pct():.2f}% round-trip costs, gross of STCG:", "",
              "| | GTTs | trades | fill rate | win rate | net mean trade |", "|---|---|---|---|---|---|",
              f"| live | {lv['gtts']} | {lv['trades']} | {cell(lv['fill'])} | {cell(lv['win'])} | {cell(lv['net'])} |"]
        if pr:
            L.append(f"| back-test | {pr['gtts']} | {pr['trades']} | {cell(pr['fill'])} | {cell(pr['win'])} | {cell(pr['net'])} |")
    for hid, rows in sorted(ctx.asides.items()):
        vals = [x["value"] for x in rows]
        L += ["", f"{hid} set aside (shared evidence, not tested): n {len(vals)}, mean "
                  f"{_f(float(np.mean(vals)) if vals else None)}, {len({x['sid'] for x in rows})} stocks."]
    L += ["", "## Proposals", ""]
    if not out["proposals"]:
        L += ["None — no hypothesis passed every check (enough data, interval, placebo after Holm, leave-one-stock-out, "
              "both halves). No change.", ""]
    for i, p in enumerate(out["proposals"], 1):
        L += [f"{i}. **{p['hid']} {p['status']}** (p after Holm {p['p_holm']:.3f}): {p['text']}",
              f"   Evidence ({len(p['evidence'])} rows): {', '.join(p['evidence'])}", ""]
    L += ["## Not trusted yet", "",
          "- AI overrides (H6): zone_signals keeps the latest reading per stock and day, so intraday verdict changes are "
          "not in the data.",
          "- The back-test zone 'add' assumed the story intact; the swing back-test's win rate is a hit rate.",
          "- The median baseline is today's held / watched non-SME set (survivorship).",
          "- Outcomes whose horizon spans an ex-date are left out until the ledger scales the call price by the split "
          "factor.", ""]
    return "\n".join(L)


def persist(conn: sqlite3.Connection, out: dict, md: str, md_path: Path) -> int:
    for q in DDL:
        conn.execute(q)
    H.register(conn)
    reg, props = out["regime"], out["proposals"]
    conn.execute("INSERT INTO reviews(as_of, run_at, code_sha, sessions_live, regime, flags, proposals, recommendation, "
                 "md_path) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(as_of) DO UPDATE SET run_at=excluded.run_at, "
                 "code_sha=excluded.code_sha, sessions_live=excluded.sessions_live, regime=excluded.regime, "
                 "flags=excluded.flags, proposals=excluded.proposals, recommendation=excluded.recommendation, "
                 "md_path=excluded.md_path",
                 (out["as_of"], now_ist().isoformat(timespec="seconds"), review_sha(), out["sessions_live"],
                  json.dumps(reg, default=str), json.dumps(out["flags"], default=str), json.dumps(props, default=str),
                  recommendation(out), str(md_path.relative_to(ROOT)) if md_path.is_relative_to(ROOT) else str(md_path)))
    rid = conn.execute("SELECT id FROM reviews WHERE as_of=?", (out["as_of"],)).fetchone()[0]
    conn.execute("DELETE FROM hypothesis_results WHERE review_id=?", (rid,))
    for r in out["results"]:
        h = r["h"]
        base = (rid, h.id, h.version, h.content_hash())
        conn.execute("INSERT INTO hypothesis_results VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (*base, "all", h.horizon, r["n"], r["n1"], r["n0"], r["n_stocks"], r["n_days"], r["mean"],
                      r["median"], r["ci_lo"], r["ci_hi"], r["placebo_mean"], r["p"], r["p_holm"], r["p_opp_holm"],
                      int(r["loo_ok"]), json.dumps(r["loo_worst"], default=str), int(r["halves_ok"]), r["status"],
                      h.baseline, json.dumps([x["id"] for x in r["rows"]]),
                      json.dumps(r.get("parts"), default=str) if r.get("parts") else None))
        extra = [(w, h.horizon, x) for w, x in r["wins"].items()] + [("all", a, x) for a, x in r["also"].items()]
        if r["prior"]:
            extra.append(("prior", h.horizon, r["prior"]))
        for w, hz, x in extra:
            conn.execute("INSERT INTO hypothesis_results(review_id, hid, version, hash, win, horizon, n, n1, n0, n_stocks, "
                         "n_days, mean, median, ci_lo, ci_hi, status, baseline) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (*base, w, hz, x.get("n"), x.get("n1"), x.get("n0"), x.get("n_stocks"), x.get("n_days"),
                          x.get("mean"), x.get("median"), x.get("ci_lo"), x.get("ci_hi"), "descriptive", h.baseline))
    by: dict[str, int] = {}
    for r in out["results"]:
        by[r["status"]] = by.get(r["status"], 0) + 1
    title = f"Review {out['as_of']}: {recommendation(out).rstrip('.')}"
    detail = (", ".join(f"{v} {k}" for k, v in sorted(by.items())) + f"; {len(out['flags'])} data flags; "
              f"{len(props)} proposals. {md_path.name}")
    from .db import add_event
    dedupe = f"review:{out['as_of']}"
    eid = add_event(conn, sid=None, ts=now_ist().isoformat(timespec="seconds"), kind="system", type="review",
                    severity="low", title=title, detail=detail, dedupe=dedupe, source="review",
                    data={"review_id": rid, "statuses": by, "flags": len(out["flags"]), "proposals": len(props)})
    if eid is None:                                         # a re-run: the one event is brought up to date
        conn.execute("UPDATE events SET title=?, detail=?, data=? WHERE dedupe=?",
                     (title, detail, json.dumps({"review_id": rid, "statuses": by, "flags": len(out["flags"]),
                                                 "proposals": len(props)}), dedupe))
        eid = conn.execute("SELECT id FROM events WHERE dedupe=?", (dedupe,)).fetchone()[0]
    conn.execute("UPDATE reviews SET event_id=? WHERE id=?", (eid, rid))
    return rid


def default_as_of(conn: sqlite3.Connection) -> str:
    r = conn.execute("SELECT MAX(d) FROM trading_days WHERE exch='NSE' AND rows > 0 AND d <= ?",
                     (now_ist().date().isoformat(),)).fetchone()[0]
    return r or now_ist().date().isoformat()


def run(conn: sqlite3.Connection, as_of: str | None = None, dry_run: bool = False,
        reviews_dir: Path | None = None) -> dict:
    as_of = as_of or default_as_of(conn)
    out = run_review(conn, as_of)
    md = markdown(out)
    out["md"] = md
    if dry_run:
        return out
    d = reviews_dir or H.REVIEWS_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"review-{as_of}.md"
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text(md)
    tmp.replace(path)
    H.write_md(d / "hypotheses.md")
    out["review_id"] = persist(conn, out, md, path)
    out["md_path"] = path
    return out


EVERY = 5                  # sessions between scheduled reviews


def due(conn: sqlite3.Connection) -> str | None:
    """The session to review, when one is due: its prices are in and the ledger has scored it (after the close), and
    5+ sessions have passed since the last scheduled review (kv review_last)."""
    from .db import kv_get
    last = default_as_of(conn)
    if kv_get(conn, "ledger_scored_for") != last:
        return None
    prev = kv_get(conn, "review_last")
    if prev and conn.execute("SELECT COUNT(*) FROM trading_days WHERE exch='NSE' AND rows > 0 AND d > ? AND d <= ?",
                             (prev, last)).fetchone()[0] < EVERY:
        return None
    return last


def scheduled(conn: sqlite3.Connection, force: bool = False) -> dict:
    """The tick's pass (jobs.review_job): a review when one is due, else nothing."""
    from .db import kv_set
    as_of = default_as_of(conn) if force else due(conn)
    if not as_of:
        return {}
    out = run(conn, as_of)
    kv_set(conn, "review_last", as_of)
    by: dict[str, int] = {}
    for r in out["results"]:
        by[r["status"]] = by.get(r["status"], 0) + 1
    return {"as_of": as_of, "statuses": by, "flags": len(out["flags"]), "proposals": len(out["proposals"]),
            "md": out["md_path"].name}


def main(argv: list[str] | None = None) -> None:
    a = list(sys.argv[1:] if argv is None else argv)
    dry = "--dry-run" in a
    as_of = None
    if "--as-of" in a:
        i = a.index("--as-of")
        as_of = a[i + 1] if i + 1 < len(a) else sys.exit(__doc__)
        date.fromisoformat(as_of)
    if any(x.startswith("-") and x not in ("--dry-run", "--as-of") for x in a):
        sys.exit(__doc__)
    if dry:
        from .config import DB_PATH
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=60)
        conn.row_factory = sqlite3.Row
        try:
            out = run(conn, as_of, dry_run=True)
        finally:
            conn.close()
        print(out["md"])
        return
    from .db import session
    with session() as conn:
        out = run(conn, as_of)
    print(f"review {out['as_of']} → {out['md_path']} (review id {out['review_id']})")


if __name__ == "__main__":
    main()
