"""Daily NSE price panel for the swing back-test.

Reads every cached NSE bhavcopy day — the tracker's own cache (data/tracker/raw/bhavcopy/nse, ~400 days) plus the
older back-fill (data/swing/bhav_nse, from fetch_history.py) — into wide date x symbol frames, adjusted for
splits / bonuses. Bhavcopy closes and previous closes are both unadjusted, so factors come from NSE's own
corporate-action lists (PR archive Bc files: the tracker's cache plus data/swing/corp_actions from
fetch_corpactions.py), parsed with the tracker's parse_purpose; a gap no circuit band allows that no record explains
is matched to a standard split / bonus ratio (tracker.corpactions.infer). Symbols that were renamed (same ISIN)
or re-ISINed on a split (same symbol) are joined into one series named by the latest symbol.

Nothing here touches the tracker database.
"""
from __future__ import annotations

import csv
import gzip
import io
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
CACHES = [ROOT / "data" / "swing" / "bhav_nse", ROOT / "data" / "tracker" / "raw" / "bhavcopy" / "nse"]
CA_DIRS = [ROOT / "data" / "swing" / "corp_actions", ROOT / "data" / "tracker" / "raw" / "corp_actions"]
PANEL = ROOT / "data" / "swing" / "panel.pkl"
MAIN_SERIES = {"EQ", "BE", "BZ"}          # SME boards (SM/ST/SZ) are left out entirely
FIELDS = ["open", "high", "low", "close", "prev_close", "volume", "turnover"]


def _files() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for base in CACHES:                    # later caches win for the same day
        for p in sorted(base.glob("*/*.csv.gz")):
            out[p.name[:8]] = p
    return dict(sorted(out.items()))


def _read(p: Path) -> pd.DataFrame:
    df = pd.read_csv(io.BytesIO(gzip.decompress(p.read_bytes())),
                     usecols=["d", "symbol", "isin", "series"] + FIELDS, dtype={"symbol": str, "isin": str})
    return df[df["series"].isin(MAIN_SERIES)]


def _canonical(long: pd.DataFrame) -> dict[str, str]:
    """symbol -> latest symbol of the company, linking symbols that shared an ISIN and ISINs that shared a symbol."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for sym, isin in long[["symbol", "isin"]].drop_duplicates().itertuples(index=False):
        a, b = find("S:" + sym), find("I:" + isin)
        if a != b:
            parent[a] = b
    last = long.sort_values("d").groupby("symbol")["d"].max()
    best: dict[str, tuple[str, str]] = {}            # root -> (last date, symbol)
    for sym, d in last.items():
        r = find("S:" + sym)
        if r not in best or d > best[r][0]:
            best[r] = (d, sym)
    return {sym: best[find("S:" + sym)][1] for sym in last.index}


def _ca_records() -> set[tuple[str, str, float]]:
    """{(NSE symbol, ex-date, price factor)} from every cached NSE Bc file."""
    from tracker.corpactions import _date, parse_purpose

    out: set[tuple[str, str, float]] = set()
    for base in CA_DIRS:
        for f in sorted(base.glob("*.csv")):
            for r in csv.DictReader(io.StringIO(f.read_text(errors="replace"))):
                r = {(k or "").strip(): v.strip() for k, v in r.items() if isinstance(v, str)}
                ex, fac = _date(r.get("EX_DT", "")), parse_purpose(r.get("PURPOSE", ""))
                if ex and fac and r.get("SYMBOL"):
                    out.add((r["SYMBOL"], ex, fac))
    return out


def _factors(raw: dict[str, pd.DataFrame], canon: dict[str, str]) -> tuple[pd.DataFrame, list]:
    from tracker.corpactions import infer

    close, open_ = raw["close"], raw["open"]
    idx, cols = close.index, {s: i for i, s in enumerate(close.columns)}
    fac = np.ones(close.shape)
    notes = []
    recorded: dict[int, list[int]] = {}
    for sym, ex, f in sorted(_ca_records()):
        s = canon.get(sym, sym)
        if s not in cols:
            continue
        pos = int(idx.searchsorted(pd.Timestamp(ex)))
        if 0 < pos < len(idx) and pos not in recorded.get(cols[s], []):
            fac[pos, cols[s]] *= f
            recorded.setdefault(cols[s], []).append(pos)
            notes.append((s, idx[pos].strftime("%Y-%m-%d"), f, "NSE record"))
    # gaps no circuit band allows and no record explains → nearest standard split / bonus ratio
    c, o = close.to_numpy(), open_.to_numpy()
    last = close.ffill().shift(1).to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        big = (np.abs(c / last - 1) > 0.25) | (np.abs(o / last - 1) > 0.25)
    for t, j in zip(*np.nonzero(big)):
        if any(abs(t - p) <= 4 for p in recorded.get(j, [])):
            continue
        f = infer(last[t, j], o[t, j], c[t, j])
        if f:
            fac[t, j] *= f
            notes.append((close.columns[j], idx[t].strftime("%Y-%m-%d"), f, "inferred"))
    return pd.DataFrame(fac, index=idx, columns=close.columns), notes


def build(force: bool = False) -> dict[str, pd.DataFrame]:
    files = _files()
    ca_key = sorted(p.name for base in CA_DIRS for p in base.glob("*.csv"))
    if PANEL.exists() and not force:
        with open(PANEL, "rb") as fh:
            cached = pickle.load(fh)
        if cached.get("days") == list(files) and cached.get("ca") == ca_key:
            return cached["panel"]
    long = pd.concat([_read(p) for p in files.values()], ignore_index=True)
    canon = _canonical(long)
    long["sym"] = long["symbol"].map(canon)
    # one row per company per day: the main series row wins over BE/BZ on the rare double-listing day
    long["rank"] = long["series"].map({"EQ": 0, "BE": 1, "BZ": 2})
    long = long.sort_values(["d", "sym", "rank"]).drop_duplicates(["d", "sym"], keep="first")
    long["d"] = pd.to_datetime(long["d"])
    raw = {f: long.pivot(index="d", columns="sym", values=f).sort_index() for f in FIELDS}
    raw["series"] = long.pivot(index="d", columns="sym", values="series").sort_index()
    factor, notes = _factors(raw, canon)
    # multiplier for each bar = product of factors of all LATER bars
    mult = factor[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    adj = {f: raw[f] * mult for f in ("open", "high", "low", "close")}
    adj["volume"] = raw["volume"] / mult
    adj["turnover"] = raw["turnover"]
    adj["series"] = raw["series"]
    adj["factor"] = factor
    adj["ca_notes"] = notes
    PANEL.parent.mkdir(parents=True, exist_ok=True)
    tmp = PANEL.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump({"days": list(files), "ca": ca_key, "panel": adj}, fh, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(PANEL)                     # atomic: a concurrent reader never sees half a file
    return adj


def ca_events(panel: dict[str, pd.DataFrame], symbols: list[str]) -> list[tuple[str, str, float]]:
    f = panel["factor"][symbols]
    out = []
    for sym in symbols:
        s = f[sym]
        for d, v in s[s != 1.0].items():
            out.append((sym, d.strftime("%Y-%m-%d"), round(float(v), 4)))
    return out


if __name__ == "__main__":
    p = build(force=True)
    c = p["close"]
    print(f"{c.shape[0]} days {c.index[0].date()} .. {c.index[-1].date()}, {c.shape[1]} symbols")
