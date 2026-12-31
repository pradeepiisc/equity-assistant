"""
FF Market Mood (tools-mmt.financiallyfree.in, member tool; membership to 31 Dec 2027) and our own rebuild of it.

The aim is to need FF no longer: FF's numbers are pulled daily after the close while the membership lasts
(ff_mood_daily keeps our own copy of FF's history, since FF serves only the last 375 sessions), our rebuild from the
NSE bhavcopy panel (mkt_breadth_daily) runs every day without the cookie, and ff_mood_validate.py scores, week by
week, how close the rebuild gets. Observations only: FF values are never alert levels, and nothing here says buy or
sell. Member data (raw pulls in data/tracker/ff/mood/, ff_mood_daily) stays git-ignored.

Feeds (GET, JSON, the member cookie; first pull 1 Jan 2027):
  /api/mood      score = today's % of stocks BELOW their 200-day average, classification "Bull Market" / … (today
                 only, no history), points = the same % for the last 375 sessions (from 27 Jun 2025)
  /api/rsi       score = % of stocks with RSI above a level ("Historical Market Momentum (%)"), classification
                 from fixed bands in FF's page script (<25 Extreme Weak, <50 Weak, <75 Strong, else Extreme Strong);
                 points = 300 sessions
  /api/breadth   per session: counts of stocks up / down 3, 5, 10, 20 % on the day (375 sessions)
  /api/widgets/  breadth-below-200dma / -50dma / -20dma (% below), breadth-52w-high-low (counts),
                 breadth-overbought-oversold (counts), monthly-trade-nifty500 (₹ thousand crore a month and its
                 moving average, since Apr 2010)

What the rebuild found FF's numbers to be (1 Jan 2027, all 375 sessions; the weekly validation refits):
  - the DMA widgets run on the NSE EQ series with market cap ≥ ₹500 cr (FF's own count of stocks, readable from its
    percentages, is ~1,435 in Jun 2025 and ~1,776 in Dec 2026; ours 1,414 / 1,768) and use an EMA over every day a
    stock has, not a simple average: EMA20 within 2 pt on 99 % of days, EMA50 99 %, EMA200 82 %;
  - the daily move counts run on EQ with market cap ≥ ₹100 cr (median ratio 1.00).
  Market caps come from NSE's own daily file (MCAPddmmyyyy.csv in the PR archive), snapshot once a month and daily
  from now on (data/tracker/raw/mcap/); between snapshots a stock's cap = its unadjusted close × its share count.

Tables (created here):
  ff_mood_daily      FF's value of each metric per session (label for 'mood' and 'rsi' on the days FF stated one)
  mkt_breadth_daily  our rebuild per session under the definitions in use (definitions(), defs.json once adopted)
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import pickle
import re
import sqlite3
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RAW_DIR, TRACKER_DIR
from .ff_client import COOKIES, FF_DIR, LoginNeeded  # noqa: F401  (COOKIES: the job checks it exists)
from .util import now_ist

BASE = "https://tools-mmt.financiallyfree.in"
TOOL = "mood"
RAW = FF_DIR / TOOL
FEEDS = {"mood": "/api/mood", "breadth": "/api/breadth", "rsi": "/api/rsi"}
WIDGETS = ["breadth-below-200dma", "breadth-below-50dma", "breadth-below-20dma", "breadth-52w-high-low",
           "breadth-overbought-oversold", "monthly-trade-nifty500"]
FEEDS.update({w: f"/api/widgets/{w}" for w in WIDGETS})
MCAP_DIR = RAW_DIR / "mcap"
DEFS_DIR = TRACKER_DIR / "mood"
DEFS = DEFS_DIR / "defs.json"
DEFS_PROPOSED = DEFS_DIR / "defs-proposed.json"
N500 = RAW_DIR / "indices" / "lists" / "ind_nifty500list.csv"
VALIDATE_EVERY_DAYS = 7
VALIDATE_FROM = (20, 0)            # the weekly validation (~2 min) runs in the evening
PULL_FROM = (19, 45)              # FF's widgets update ~19:30 IST; pull after that, retry each tick until it has today

# FF's metric names in ff_mood_daily, by feed
WIDGET_METRICS = {
    "breadth-below-200dma": {"% below 200 dma": "below200"},
    "breadth-below-50dma": {"% below 50 dma": "below50"},
    "breadth-below-20dma": {"% below 20 dma": "below20"},
    "breadth-52w-high-low": {"high": "hi52", "low": "lo52"},
    "breadth-overbought-oversold": {"overbought": "overbought", "oversold": "oversold"},
    "monthly-trade-nifty500": {"Monthly Traded Volume in K cr": "trade_month", "Moving Avg": "trade_ma"},
}
MOVE_METRICS = {"up 3%+ today": "up3", "5%+ today": "up5", "10%+ today": "up10", "20%+ today": "up20",
                "down 3%+ today": "dn3", "down 5%+ today": "dn5", "down 10%+ today": "dn10", "down 20%+ today": "dn20"}
MOVES = {"up3": 3, "up5": 5, "up10": 10, "up20": 20, "dn3": -3, "dn5": -5, "dn10": -10, "dn20": -20}
PCT_METRICS = ("mood", "rsi", "below200", "below50", "below20")       # FF gives % (0-100); the rest are counts

# FF's momentum bands, from its page script (1 Jan 2027): fixed, not fitted
BANDS = [(25, "Extreme Weak"), (50, "Weak"), (75, "Strong"), (float("inf"), "Extreme Strong")]
# FF's mood gauge (page script): zones cut at 35 and 65. FF's only label so far (31 Dec 2026, 67.5 % below DMA200)
# was "Bull Market", which fits reading the % BELOW (contrarian: most stocks below → "Bull"); the weekly validation
# re-checks this against every label collected (ff_mood_validate.mood_rules).
MOOD_RULE = {"kind": "below", "lo": 35.0, "hi": 65.0}
MOOD_LABELS = {1: "Bull Market", 0: "Dull Market", -1: "Bear Market"}

# What the 1 Jan 2027 fit found (see the module docstring); the validation proposes changes, `--adopt` takes them.
DEFAULT_DEFS = {
    "version": 1,
    "dma": {"universe": "eq_mc500", "kind": "ema", "minp": 1},
    "rsi": {"universe": "eq_mc500", "n": 14, "method": "wilder", "level": 50},
    "obos": {"universe": "main", "n": 14, "method": "wilder", "lo": 30, "hi": 70},
    "hl52": {"universe": "eq", "window": 250, "src": "hl"},
    "moves": {"universe": "eq_mc100"},
    "trade": {"universe": "n500", "scale": 1.0},
}

UNIVERSES = {                     # name → (series, minimum market cap in ₹ cr, or a named list)
    "n500": {"list": "nifty500"},
    "eq": {"series": ["EQ"]},
    "main": {"series": ["EQ", "BE", "BZ"]},
    "eq_mc100": {"series": ["EQ"], "mcap": 100},
    "eq_mc250": {"series": ["EQ"], "mcap": 250},
    "eq_mc500": {"series": ["EQ"], "mcap": 500},
    "eq_mc1000": {"series": ["EQ"], "mcap": 1000},
    "main_mc500": {"series": ["EQ", "BE", "BZ"], "mcap": 500},
    "all": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"]},
    "eq_sme": {"series": ["EQ", "SM", "ST"]},
    "all_mc100": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "mcap": 100},
    "all_mc500": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "mcap": 500},
    "all_listed": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "listed": True},
    "all_listed_mc25": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "listed": True, "mcap": 25},
    "all_listed_mc50": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "listed": True, "mcap": 50},
    "all_mc50": {"series": ["EQ", "BE", "BZ", "SM", "ST", "SZ"], "mcap": 50},
    "eq_sme_listed_mc50": {"series": ["EQ", "SM", "ST"], "listed": True, "mcap": 50},
    "eq_listed": {"series": ["EQ"], "listed": True},
    "main_listed": {"series": ["EQ", "BE", "BZ"], "listed": True},
    "eq_listed_mc100": {"series": ["EQ"], "listed": True, "mcap": 100},
}


def ensure(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS ff_mood_daily (
        d TEXT NOT NULL, metric TEXT NOT NULL, value REAL, label TEXT, first_seen TEXT, fetched_at TEXT,
        PRIMARY KEY (d, metric));
    CREATE TABLE IF NOT EXISTS mkt_breadth_daily (
        d TEXT PRIMARY KEY, n INTEGER, below20 REAL, below50 REAL, below200 REAL, momentum REAL, band TEXT,
        score REAL, label TEXT, hi52 INTEGER, lo52 INTEGER, overbought INTEGER, oversold INTEGER,
        up3 INTEGER, up5 INTEGER, up10 INTEGER, up20 INTEGER, dn3 INTEGER, dn5 INTEGER, dn10 INTEGER, dn20 INTEGER,
        n_moves INTEGER, n500_above50 REAL, n500_above200 REAL, defs INTEGER, built_at TEXT);
    """)


# ── FF's feeds ──────────────────────────────────────────────────────────────

def _day(ms) -> str:
    """FF's times are IST midnight in epoch ms."""
    return (datetime.utcfromtimestamp(int(ms) / 1000) + timedelta(hours=5, minutes=30)).date().isoformat()


def band(v) -> str | None:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    return next(lab for cut, lab in BANDS if v < cut)


def mood_label(score, rule: dict | None = None) -> str | None:
    """FF's gauge rule on the % below DMA200 (rule kind 'below') or on the % above (kind 'above')."""
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return None
    rule = rule or MOOD_RULE
    v = score if rule["kind"] == "below" else 100 - score
    return MOOD_LABELS[1 if v >= rule["hi"] else -1 if v < rule["lo"] else 0]


def parse(feeds: dict) -> tuple[list[dict], dict]:
    """[{d, metric, value, label}] from the raw feeds, plus FF's own as-of facts."""
    rows, facts = [], {}
    for name in ("mood", "rsi"):
        f = feeds.get(name) or {}
        key = "belowPct" if name == "mood" else "abovePct"
        pts = sorted(f.get("points") or [], key=lambda p: p["time"])
        for p in pts:
            if p.get(key) is not None:
                rows.append({"d": _day(p["time"]), "metric": name, "value": float(p[key]), "label": None})
        if pts and f.get("classification"):
            rows[-1]["label"] = f["classification"]          # FF states the label for its latest point only
            facts[name] = {"d": _day(pts[-1]["time"]), "score": float(f["score"]) if f.get("score") else None,
                           "label": f["classification"], "stamp": f.get("timestamp")}
    for r in (feeds.get("breadth") or {}).get("data") or []:
        for k, m in MOVE_METRICS.items():
            if r.get(k) is not None:
                rows.append({"d": _day(r["time"]), "metric": m, "value": float(r[k]), "label": None})
    for w, names in WIDGET_METRICS.items():
        for r in (feeds.get(w) or {}).get("timeSeriesData") or []:
            for k, v in (r.get("values") or {}).items():
                m = names.get(k)
                if m and v is not None:
                    rows.append({"d": _day(r["time"]), "metric": m, "value": float(v), "label": None})
    return rows, facts


def store(conn: sqlite3.Connection, rows: list[dict], fetched_at: str | None = None) -> int:
    """Upsert FF's values; a label once stated is kept (FF states it only for its latest day)."""
    ensure(conn)
    ts = fetched_at or now_ist().isoformat(timespec="seconds")
    conn.executemany(
        "INSERT INTO ff_mood_daily(d, metric, value, label, first_seen, fetched_at) VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(d, metric) DO UPDATE SET value=excluded.value, fetched_at=excluded.fetched_at, "
        "label=COALESCE(excluded.label, ff_mood_daily.label)",
        [(r["d"], r["metric"], r["value"], r["label"], ts, ts) for r in rows])
    return len(rows)


def fetch(op=None) -> dict:
    from . import ff_client
    op = op or ff_client.opener()
    out = {}
    for name, path in FEEDS.items():
        out[name] = ff_client.get(op, BASE, path)
        ff_client.save_raw(TOOL, name, out[name])
    return out


def load_dir(folder: Path) -> dict:
    """The newest raw pull of each feed in a folder (FF's *.json.gz as save_raw writes them, or plain .json)."""
    out = {}
    for name in FEEDS:
        pat = re.compile(rf"^{re.escape(name)}-\d{{4}}-\d{{2}}-\d{{2}}\.json(\.gz)?$")   # 'breadth-' ≠ 'breadth-52w…'
        files = sorted(p for p in folder.glob(f"{name}-*.json*") if pat.match(p.name))
        if files:
            raw = files[-1].read_bytes()
            out[name] = json.loads(gzip.decompress(raw) if files[-1].suffix == ".gz" else raw)
    return out


def run(conn: sqlite3.Connection, feeds: dict | None = None) -> dict:
    """Pull (or take `feeds`), store, remember the pull in kv ff_mood_fetch. LoginNeeded → one low event a day."""
    from . import ff_client
    from .db import kv_set
    ensure(conn)
    ts = now_ist().isoformat(timespec="seconds")
    try:
        feeds = feeds if feeds is not None else fetch()
    except LoginNeeded as exc:
        ff_client.login_needed_event(conn, "Market Mood", exc, source="ff_mood")
        kv_set(conn, "ff_mood_fetch", {"at": ts, "ok": False, "error": str(exc)})
        conn.commit()
        return {"ok": False, "error": str(exc)}
    rows, facts = parse(feeds)
    n = store(conn, rows, ts)
    last = max((r["d"] for r in rows if r["metric"] == "mood"), default=None)
    st = {"at": ts, "ok": True, "rows": n, "last_d": last, "facts": facts}
    kv_set(conn, "ff_mood_fetch", st)
    conn.commit()
    return st


def ff_series(conn: sqlite3.Connection, metric: str) -> pd.Series:
    ensure(conn)
    rows = conn.execute("SELECT d, value FROM ff_mood_daily WHERE metric=? ORDER BY d", (metric,)).fetchall()
    return pd.Series([r[1] for r in rows], index=pd.to_datetime([r[0] for r in rows]), dtype=float)


def ff_labels(conn: sqlite3.Connection, metric: str = "mood") -> pd.DataFrame:
    rows = conn.execute("SELECT d, value, label FROM ff_mood_daily WHERE metric=? AND label IS NOT NULL ORDER BY d",
                        (metric,)).fetchall()
    return pd.DataFrame([dict(d=r[0], value=r[1], label=r[2]) for r in rows], columns=["d", "value", "label"])


# ── NSE market caps (PR archive MCAP file) ──────────────────────────────────

def _mcap_file(d: date) -> Path:
    return MCAP_DIR / f"{d.strftime('%Y%m%d')}.csv.gz"


def _has_category(p: Path) -> bool:
    try:
        return b"category" in gzip.decompress(p.read_bytes())[:200]
    except OSError:
        return False


def mcap_fetch(http, d: date) -> bool:
    """Keep symbol, series, market cap (₹), close and NSE's category (Listed / Permitted) of one session from NSE's PR
    archive. False when NSE has none. A file from before the category was kept is fetched again."""
    from .corpactions import _pr_url
    p = _mcap_file(d)
    if p.exists() and _has_category(p):
        return True
    r = http.get(_pr_url(d))
    if r.status_code != 200 or r.content[:2] != b"PK":
        return False
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        name = next((n for n in z.namelist() if n.lower().startswith("mcap")), None)
        if name is None:
            return False
        text = z.read(name).decode("utf-8", errors="replace")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["symbol", "series", "mcap", "close", "category"])
    for row in csv.DictReader(io.StringIO(text)):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        try:
            mc, cl = float(row.get("Market Cap(Rs.)") or "nan"), float(row.get("Close Price/Paid up value(Rs.)") or "nan")
        except ValueError:
            continue
        w.writerow([row.get("Symbol"), row.get("Series"), mc, cl, (row.get("Category") or "").strip()])
    MCAP_DIR.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(out.getvalue().encode()))
    return True


def mcap_sync(http, sessions: list, every: str = "month", log=lambda *_: None) -> int:
    """A snapshot for the first session of every month in `sessions` and for the last five sessions."""
    days = sorted({pd.Timestamp(d).date() for d in sessions})
    want = []
    if every == "month":
        seen = set()
        for d in days:
            if (d.year, d.month) not in seen:
                seen.add((d.year, d.month))
                want.append(d)
    want += days[-5:]
    got = 0
    for d in sorted(set(want)):
        f = _mcap_file(d)
        if not f.exists() or not _has_category(f):
            ok = mcap_fetch(http, d)
            log(d, "mcap", "ok" if ok else "none")
            got += ok
    return got


def shares(index: pd.DatetimeIndex, columns) -> pd.DataFrame:
    """Shares in issue per day and symbol (= NSE market cap ÷ NSE close on each snapshot), carried forward between
    snapshots and back before the first. Empty (NaN) without snapshots."""
    snaps = {}
    for p in sorted(MCAP_DIR.glob("*.csv.gz")):
        df = pd.read_csv(io.BytesIO(gzip.decompress(p.read_bytes())))
        df = df[df["close"] > 0].drop_duplicates("symbol")
        snaps[pd.Timestamp(p.name[:8])] = (df.set_index("symbol")["mcap"] / df.set_index("symbol")["close"])
    if not snaps:
        return pd.DataFrame(np.nan, index=index, columns=columns)
    S = pd.DataFrame(snaps).T.sort_index().reindex(columns=columns)
    S = S.reindex(S.index.union(index)).ffill().bfill().reindex(index)
    return S


def permitted(index: pd.DatetimeIndex, columns) -> pd.DataFrame:
    """True where NSE lists the stock as 'Permitted' (listed elsewhere, permitted to trade on NSE: ~244 such by Dec
    2026, almost none before 2026) as of the latest snapshot on or before the day (before the first: the first)."""
    snaps = {}
    for p in sorted(MCAP_DIR.glob("*.csv.gz")):
        df = pd.read_csv(io.BytesIO(gzip.decompress(p.read_bytes())))
        if "category" not in df:
            continue
        df = df.drop_duplicates("symbol")
        snaps[pd.Timestamp(p.name[:8])] = df.set_index("symbol")["category"].astype(str).str.startswith("Permitted")
    if not snaps:
        return pd.DataFrame(False, index=index, columns=columns)
    P = pd.DataFrame(snaps).T.sort_index().reindex(columns=columns)
    P = P.reindex(P.index.union(index)).ffill().bfill().reindex(index)
    return P.fillna(False).astype(bool)


# ── the panel and the measures ──────────────────────────────────────────────

def nifty500() -> list[str]:
    if not N500.exists():
        return []
    with open(N500, newline="") as fh:
        return [r["Symbol"].strip() for r in csv.DictReader(fh) if r.get("Symbol")]


SME_SERIES = {"SM", "ST", "SZ"}
SME_PANEL = DEFS_DIR / "sme_panel.pkl"


def sme_panel() -> dict[str, pd.DataFrame]:
    """SME-board closes / highs / lows / turnover / series from the same bhavcopy cache swing.data reads (it leaves the
    SME boards out); unadjusted, cached in data/tracker/mood/sme_panel.pkl until a new day arrives."""
    from swing import data
    files = data._files()
    if SME_PANEL.exists():
        with open(SME_PANEL, "rb") as fh:
            cached = pickle.load(fh)
        if cached.get("days") == list(files):
            return cached["panel"]
    parts = []
    for p in files.values():
        df = pd.read_csv(io.BytesIO(gzip.decompress(p.read_bytes())),
                         usecols=["d", "symbol", "series", "high", "low", "close", "turnover"], dtype={"symbol": str})
        parts.append(df[df["series"].isin(SME_SERIES)])
    long = pd.concat(parts, ignore_index=True).drop_duplicates(["d", "symbol"], keep="last")
    long["d"] = pd.to_datetime(long["d"])
    panel = {f: long.pivot(index="d", columns="symbol", values=f).sort_index()
             for f in ("high", "low", "close", "turnover", "series")}
    DEFS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SME_PANEL.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump({"days": list(files), "panel": panel}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(SME_PANEL)
    return panel


def mats(P: dict | None = None, sme: bool = True) -> dict:
    """Wide frames for the measures: adjusted close / high / low, unadjusted close, series, turnover, market cap (₹ cr).
    With sme, SME-board stocks join (a stock that moved from SME to the main board keeps its SME history)."""
    if P is None:
        from swing import data
        P = data.build()
    C = P["close"]
    mult = P["factor"][::-1].cumprod()[::-1].shift(-1).fillna(1.0) if "factor" in P else 1.0
    M = {"C": C, "H": P["high"], "L": P["low"], "raw": C / mult, "S": P["series"], "T": P["turnover"]}
    if sme:
        Q = sme_panel()
        for k, f in (("C", "close"), ("H", "high"), ("L", "low"), ("raw", "close"), ("S", "series"), ("T", "turnover")):
            M[k] = M[k].combine_first(Q[f].reindex(index=C.index))
    sh = shares(M["C"].index, M["C"].columns)
    M["MC"] = M["raw"] * sh / 1e7
    M["PERM"] = permitted(M["C"].index, M["C"].columns)
    return M


def universe(M: dict, name: str) -> pd.DataFrame:
    spec = UNIVERSES[name]
    C = M["C"]
    if spec.get("list") == "nifty500":
        cols = set(nifty500())
        return C.notna() & pd.DataFrame(np.broadcast_to(C.columns.isin(list(cols)), C.shape), index=C.index, columns=C.columns)
    m = M["S"].isin(spec["series"]) & C.notna()
    if spec.get("listed") and "PERM" in M:
        m &= ~M["PERM"]
    if spec.get("mcap"):
        m &= M["MC"] >= spec["mcap"]
    return m


def moving(C: pd.DataFrame, w: int, kind: str = "ema", minp: int = 1) -> pd.DataFrame:
    if kind == "ema":
        e = C.ewm(span=w, adjust=False, ignore_na=True).mean()
        return e.where(C.notna().cumsum() >= minp)
    return C.rolling(w, min_periods=minp).mean()


def pct_below(C: pd.DataFrame, U: pd.DataFrame, ma: pd.DataFrame) -> pd.Series:
    ok = U & ma.notna() & C.notna()
    k = ok.sum(axis=1)
    return (((C < ma) & ok).sum(axis=1) / k.where(k >= 10) * 100)


def rsi(C: pd.DataFrame, n: int = 14, method: str = "wilder") -> pd.DataFrame:
    d = C.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    if method == "wilder":
        au, ad = up.ewm(alpha=1 / n, adjust=False).mean(), dn.ewm(alpha=1 / n, adjust=False).mean()
    elif method == "ema":
        au, ad = up.ewm(span=n, adjust=False).mean(), dn.ewm(span=n, adjust=False).mean()
    else:
        au, ad = up.rolling(n, min_periods=n).mean(), dn.rolling(n, min_periods=n).mean()
    r = 100 - 100 / (1 + au / ad.replace(0, np.nan))
    return r.where(~(ad == 0) | au.isna(), 100.0).where(C.notna().cumsum() > n)


def pct_rsi_above(R: pd.DataFrame, U: pd.DataFrame, level: float) -> pd.Series:
    ok = U & R.notna()
    k = ok.sum(axis=1)
    return ((R > level) & ok).sum(axis=1) / k.where(k >= 10) * 100


def count(mask: pd.DataFrame, U: pd.DataFrame) -> pd.Series:
    return (mask & U).sum(axis=1)


def hl52(M: dict, window: int = 250, src: str = "hl") -> tuple[pd.DataFrame, pd.DataFrame]:
    hi = M["H"] if src == "hl" else M["C"]
    lo = M["L"] if src == "hl" else M["C"]
    return hi >= hi.rolling(window, min_periods=1).max(), lo <= lo.rolling(window, min_periods=1).min()


def day_moves(C: pd.DataFrame) -> pd.DataFrame:
    R = C.pct_change(fill_method=None) * 100
    return R.where(R.abs() < 60)                     # an unadjusted split is not a move


def trade_monthly(M: dict, U: pd.DataFrame) -> pd.Series:
    """₹ thousand crore traded a month (turnover in ₹ ÷ 1e10)."""
    t = (M["T"].where(U)).sum(axis=1) / 1e10
    return t.groupby(t.index.to_period("M")).sum()


# ── definitions in use ──────────────────────────────────────────────────────

def definitions() -> dict:
    if DEFS.exists():
        try:
            return {**DEFAULT_DEFS, **json.loads(DEFS.read_text())}
        except (OSError, ValueError):
            pass
    return dict(DEFAULT_DEFS)


def adopt() -> dict:
    """Make the last proposal the definitions in use (the old file is kept as defs-<time>.json)."""
    if not DEFS_PROPOSED.exists():
        return {"ok": False, "error": "no proposal yet: run --validate"}
    DEFS_DIR.mkdir(parents=True, exist_ok=True)
    if DEFS.exists():
        DEFS.rename(DEFS_DIR / f"defs-{now_ist().strftime('%Y%m%d-%H%M%S')}.json")
    prop = json.loads(DEFS_PROPOSED.read_text())
    prop["version"] = int(prop.get("version") or 1)
    prop["adopted_at"] = now_ist().isoformat(timespec="seconds")
    DEFS.write_text(json.dumps(prop, indent=1))
    return {"ok": True, "defs": prop}


def measures(M: dict, defs: dict | None = None) -> pd.DataFrame:
    """Our rebuild of every FF metric per session, under `defs`."""
    defs = defs or definitions()
    C = M["C"]
    out = pd.DataFrame(index=C.index)
    dd = defs["dma"]
    U = universe(M, dd["universe"])
    out["n"] = (U & C.notna()).sum(axis=1)
    for w in (20, 50, 200):
        out[f"below{w}"] = pct_below(C, U, moving(C, w, dd["kind"], min(w, dd.get("minp", 1))))
    rd = defs["rsi"]
    R = rsi(C, rd["n"], rd["method"])
    out["momentum"] = pct_rsi_above(R, universe(M, rd["universe"]), rd["level"])
    od = defs["obos"]
    Ro = R if (od["n"], od["method"]) == (rd["n"], rd["method"]) else rsi(C, od["n"], od["method"])
    Uo = universe(M, od["universe"])
    out["overbought"], out["oversold"] = count(Ro > od["hi"], Uo), count(Ro < od["lo"], Uo)
    hd = defs["hl52"]
    hi, lo = hl52(M, hd["window"], hd["src"])
    Uh = universe(M, hd["universe"])
    out["hi52"], out["lo52"] = count(hi, Uh), count(lo, Uh)
    mv = day_moves(C)
    Um = universe(M, defs["moves"]["universe"])
    for k, th in MOVES.items():
        out[k] = count(mv >= th if th > 0 else mv <= th, Um)
    out["n_moves"] = (Um & mv.notna()).sum(axis=1)
    Un = universe(M, "n500")
    for w in (50, 200):
        out[f"n500_above{w}"] = 100 - pct_below(C, Un, moving(C, w, dd["kind"], min(w, dd.get("minp", 1))))
    out["score"] = out["below200"]
    return out


def rebuild(conn: sqlite3.Connection, M: dict | None = None, defs: dict | None = None) -> dict:
    """Recompute mkt_breadth_daily for every session in the panel; drop the cached Today card so it picks it up."""
    ensure(conn)
    defs = defs or definitions()
    M = M or mats()
    X = measures(M, defs)
    rule = defs.get("mood_rule") or MOOD_RULE
    ts = now_ist().isoformat(timespec="seconds")
    cols = ["d", "n", "below20", "below50", "below200", "momentum", "band", "score", "label", "hi52", "lo52", "overbought",
            "oversold", "up3", "up5", "up10", "up20", "dn3", "dn5", "dn10", "dn20", "n_moves", "n500_above50",
            "n500_above200", "defs", "built_at"]
    rows = []
    for d, r in X.iterrows():
        if pd.isna(r["below200"]) and pd.isna(r["below20"]):
            continue
        f = lambda v, nd=3: None if pd.isna(v) else round(float(v), nd)
        i = lambda v: None if pd.isna(v) else int(v)
        rows.append((d.date().isoformat(), i(r["n"]), f(r["below20"]), f(r["below50"]), f(r["below200"]),
                     f(r["momentum"]), band(r["momentum"]), f(r["score"]), mood_label(r["score"], rule),
                     i(r["hi52"]), i(r["lo52"]), i(r["overbought"]), i(r["oversold"]),
                     *[i(r[k]) for k in MOVES], i(r["n_moves"]), f(r["n500_above50"]), f(r["n500_above200"]),
                     int(defs.get("version") or 1), ts))
    conn.execute("DELETE FROM mkt_breadth_daily")
    conn.executemany(f"INSERT INTO mkt_breadth_daily({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", rows)
    conn.execute("DELETE FROM kv WHERE k='market_breadth'")          # breadth.KV: the card's rows gain the new day
    conn.commit()
    return {"days": len(rows), "last": rows[-1][0] if rows else None}


def ours(conn: sqlite3.Connection) -> pd.DataFrame:
    ensure(conn)
    df = pd.read_sql_query("SELECT * FROM mkt_breadth_daily ORDER BY d", conn)
    df.index = pd.to_datetime(df["d"])
    return df


# ── the Today card ──────────────────────────────────────────────────────────

def chart_rows(conn: sqlite3.Connection, days: list[str]) -> dict[str, dict]:
    """Per session: market % above DMA50 / DMA200 (FF-like universe, 0-1) for the chart overlay."""
    ensure(conn)
    q = conn.execute(f"SELECT d, below50, below200 FROM mkt_breadth_daily WHERE d IN ({','.join('?' * len(days))})",
                     days).fetchall() if days else []
    return {r[0]: {"m50": None if r[1] is None else round(1 - r[1] / 100, 3),
                   "m200": None if r[2] is None else round(1 - r[2] / 100, 3)} for r in q}


def strip(conn: sqlite3.Connection) -> dict | None:
    """FF's latest mood and momentum next to ours, for the 'Whole market' strip (observations only)."""
    from .db import kv_get
    ensure(conn)
    o = conn.execute("SELECT * FROM mkt_breadth_daily ORDER BY d DESC LIMIT 1").fetchone()
    if not o:
        return None
    o = dict(o)
    ff = {}
    for m in ("mood", "rsi"):
        r = conn.execute("SELECT d, value FROM ff_mood_daily WHERE metric=? ORDER BY d DESC LIMIT 1", (m,)).fetchone()
        lab = conn.execute("SELECT d, label FROM ff_mood_daily WHERE metric=? AND label IS NOT NULL ORDER BY d DESC "
                           "LIMIT 1", (m,)).fetchone()
        if r:
            ff[m] = {"d": r[0], "value": round(r[1], 2), "label": lab[1] if lab else None, "label_d": lab[0] if lab else None}
    same = conn.execute("SELECT value FROM ff_mood_daily WHERE metric='mood' AND d=?", (o["d"],)).fetchone()
    same_rsi = conn.execute("SELECT value FROM ff_mood_daily WHERE metric='rsi' AND d=?", (o["d"],)).fetchone()
    val = (kv_get(conn, "ff_mood_validation_history") or [None])[-1]
    defs = definitions()
    return {
        "d": o["d"], "n": o["n"], "universe": defs["dma"]["universe"], "rule": defs.get("mood_rule") or MOOD_RULE,
        "ours": {"score": o["score"], "label": o["label"], "momentum": o["momentum"], "band": o["band"],
                 "above50": None if o["below50"] is None else round(100 - o["below50"], 1),
                 "above200": None if o["below200"] is None else round(100 - o["below200"], 1)},
        "ff": {"score": ff.get("mood", {}).get("value"), "d": ff.get("mood", {}).get("d"),
               "label": ff.get("mood", {}).get("label"), "label_d": ff.get("mood", {}).get("label_d"),
               "momentum": ff.get("rsi", {}).get("value"), "band": band(ff.get("rsi", {}).get("value")),
               "band_label": ff.get("rsi", {}).get("label")} if ff else None,
        "gap": None if not same or o["score"] is None else round(o["score"] - same[0], 2),
        "gap_momentum": None if not same_rsi or o["momentum"] is None else round(o["momentum"] - same_rsi[0], 2),
        "check": {k: val.get(k) for k in ("date", "score_mae", "score_within2", "momentum_mae", "momentum_within2")}
        if val else None,
        "fetched": (kv_get(conn, "ff_mood_fetch") or {}).get("at"),
    }


# ── schedule ────────────────────────────────────────────────────────────────

def _after(hm: tuple[int, int]) -> bool:
    n = now_ist()
    return (n.hour, n.minute) >= hm


def pull_due(conn: sqlite3.Connection, latest_session: str | None) -> bool:
    """After 19:45 IST, until FF's mood has the latest session (one try per tick), at most every 30 minutes."""
    from .db import kv_get
    if not COOKIES.exists() or not _after(PULL_FROM):
        return False
    st = kv_get(conn, "ff_mood_fetch") or {}
    if st.get("ok") and latest_session and (st.get("last_d") or "") >= latest_session:
        return False
    if st.get("at") and (now_ist() - datetime.fromisoformat(st["at"])).total_seconds() < 1800:
        return False
    return True


def panel_last() -> str | None:
    """The newest session in the bhavcopy cache (what the next rebuild would reach)."""
    from swing import data
    f = data._files()
    if not f:
        return None
    k = max(f)
    return f"{k[:4]}-{k[4:6]}-{k[6:8]}"


def rebuild_due(conn: sqlite3.Connection, last_day: str | None) -> bool:
    """When the bhavcopy cache has a session the table lacks, or the definitions in use changed."""
    ensure(conn)
    r = conn.execute("SELECT MAX(d) FROM mkt_breadth_daily").fetchone()
    if not r or not r[0]:
        return True
    if last_day and r[0] < last_day:
        return True
    v = conn.execute("SELECT defs FROM mkt_breadth_daily ORDER BY d DESC LIMIT 1").fetchone()
    return int(definitions().get("version") or 1) != (v[0] if v else None)


def validate_due(conn: sqlite3.Connection) -> bool:
    from .db import kv_get
    if not _after(VALIDATE_FROM):
        return False
    hist = kv_get(conn, "ff_mood_validation_history") or []
    if not hist:
        return conn.execute("SELECT COUNT(*) FROM ff_mood_daily").fetchone()[0] > 0
    last = hist[-1].get("at")
    return not last or (now_ist() - datetime.fromisoformat(last)).total_seconds() >= VALIDATE_EVERY_DAYS * 86400
