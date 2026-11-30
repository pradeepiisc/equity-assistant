"""
Sector and strategy trends (#/sectors): one chart per NSE index named in tracker/sectors.yaml, so a sector turning
up shows next to the ones still falling.

  NSE  https://nsearchives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv

One file per trading day holds the close of every NSE index (sector, thematic, size and strategy indices, with
P/E and P/B). Files are cached gzipped under data/tracker/raw/indices/<year>/; a day NSE has no file for (holiday)
gets a `.none` marker so it is not asked for again. Where NSE has no index (CDMO, fisheries, batteries, electronics),
the yaml lists a basket: an equal-weight average of its stocks' daily moves from the NSE bhavcopy cache
(close / exchange previous close, so splits and bonuses do not show up as falls).

Nothing here writes to the tracker database. `sync` runs from `python -m tracker sectors` (back-fill) and from the
page itself for the last few days.
"""
from __future__ import annotations

import csv
import gzip
import io
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from .config import RAW_DIR, USER_AGENT
from .util import Http, now_ist, to_float

CONF = Path(__file__).with_name("sectors.yaml")
CACHE = RAW_DIR / "indices"
BHAV = RAW_DIR / "bhavcopy" / "nse"
SESSIONS = {"w1": 5, "m1": 21, "m3": 63, "m6": 126, "y1": 250}

_lock = threading.Lock()
_last_try: dict[str, float] = {}
_memo: dict[str, object] = {}


def _url(d: date) -> str:
    return f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{d.strftime('%d%m%Y')}.csv"


def _path(d: date, ext: str = ".csv.gz") -> Path:
    return CACHE / str(d.year) / f"{d.strftime('%Y%m%d')}{ext}"


def _have(d: date) -> bool:
    return _path(d).exists() or _path(d, ".none").exists()


def fetch_day(http: Http, d: date) -> str:
    """loaded | cached | none (holiday) | pending (today, not yet published)."""
    if _path(d).exists():
        return "cached"
    if _path(d, ".none").exists():
        return "none"
    r = http.get(_url(d))
    ok = r.status_code == 200 and r.text.lstrip().startswith("Index Name")
    if not ok:
        if r.status_code not in (200, 404):
            raise RuntimeError(f"indices {d}: HTTP {r.status_code}")
        if d >= now_ist().date() - timedelta(days=1):
            return "pending"           # the last two days may still be published; older misses are holidays
        _path(d, ".none").parent.mkdir(parents=True, exist_ok=True)
        _path(d, ".none").write_text("")
        return "none"
    p = _path(d)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(r.content))
    return "loaded"


def _weekdays(days: int, until: date | None = None) -> list[date]:
    end = until or now_ist().date()
    return [end - timedelta(days=i) for i in range(days, -1, -1) if (end - timedelta(days=i)).weekday() < 5]


def sync(days: int = 400, log=print, http: Http | None = None) -> dict:
    """Fetch every weekday file not yet cached in the last `days` calendar days."""
    own = http is None
    http = http or Http(USER_AGENT, min_interval=0.6)
    counts: dict[str, int] = {}
    try:
        for d in _weekdays(days):
            if _have(d):
                continue
            try:
                st = fetch_day(http, d)
            except Exception as exc:  # network trouble: try again next time
                log(f"  {d}: {exc}")
                st = "error"
            counts[st] = counts.get(st, 0) + 1
            if st == "loaded":
                log(f"  {d}: loaded")
    finally:
        if own:
            http.close()
    _memo.clear()
    return counts


def refresh_recent(days: int = 10, every_s: int = 1800) -> None:
    """From the page: fill in the last few days, at most once per `every_s` while today's file is still pending."""
    todo = [d for d in _weekdays(days) if not _have(d)]
    if not todo:
        return
    key = ",".join(map(str, todo))
    if time.monotonic() - _last_try.get(key, -1e9) < every_s:
        return
    if not _lock.acquire(blocking=False):
        return
    try:
        _last_try[key] = time.monotonic()
        sync(days, log=lambda *_: None)
    finally:
        _lock.release()


# ── reading ────────────────────────────────────────────────────────────────

def _load_indices() -> dict[str, dict]:
    """{index name: {"d": [...], "c": [...], "pe": last P/E, "pb": last P/B}} from every cached file, oldest first."""
    files = sorted(CACHE.glob("*/*.csv.gz"))
    key = f"idx:{len(files)}:{files[-1].stat().st_mtime if files else 0}"
    if _memo.get("idx_key") == key:
        return _memo["idx"]  # type: ignore[return-value]
    out: dict[str, dict] = {}
    for f in files:
        d = datetime.strptime(f.name[:8], "%Y%m%d").date().isoformat()
        for r in csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf-8", errors="replace"))):
            name = (r.get("Index Name") or "").strip()
            c = to_float(r.get("Closing Index Value"))
            if not name or not c:
                continue
            s = out.setdefault(name.lower(), {"name": name, "d": [], "c": []})
            s["d"].append(d)
            s["c"].append(c)
            s["pe"], s["pb"] = to_float(r.get("P/E")), to_float(r.get("P/B"))
    _memo["idx_key"], _memo["idx"] = key, out
    return out


_moves: dict[str, dict[str, float]] = {}     # bhavcopy file name → {symbol: close / previous close − 1}, every stock


def _day_moves(f: Path) -> dict[str, float]:
    if f.name not in _moves:
        out = {}
        rows = csv.reader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf-8", errors="replace")))
        next(rows, None)
        for p in rows:
            if len(p) >= 12 and p[5] in ("EQ", "BE", "BZ", "SM", "ST"):
                c, pc = to_float(p[10]), to_float(p[11])
                if c and pc:
                    out[p[3]] = c / pc - 1
        _moves[f.name] = out
    return _moves[f.name]


def _basket(symbols: list[str], since: str) -> dict:
    """Equal-weight basket from the bhavcopy cache: each day the average of its members' close / previous close."""
    want = set(symbols)
    files = sorted(f for f in BHAV.glob("*/*.csv.gz") if f.name[:8] >= since.replace("-", ""))
    ds, cs, level, seen = [], [], 100.0, set()
    for f in files:
        dm = _day_moves(f)
        moves = [dm[s] for s in want if s in dm]
        seen.update(s for s in want if s in dm)
        if not moves:
            continue
        if ds:   # first day is the base (100)
            level *= 1 + sum(moves) / len(moves)
        ds.append(datetime.strptime(f.name[:8], "%Y%m%d").date().isoformat())
        cs.append(round(level, 3))
    return {"d": ds, "c": cs, "found": sorted(seen)}


def _sma(c: list[float], n: int) -> list[float | None]:
    out, s = [], 0.0
    for i, v in enumerate(c):
        s += v
        if i >= n:
            s -= c[i - n]
        out.append(round(s / n, 2) if i >= n - 1 else None)
    return out


def _ret(c: list[float], n: int) -> float | None:
    return round((c[-1] / c[-1 - n] - 1) * 100, 2) if len(c) > n and c[-1 - n] else None


def trend(c: list[float], s20: list, s50: list) -> str:
    """Uptrend: over a rising 50-day line with the 20-day above it. Turning up: back over the 50-day line before it
    rises (or before the 20-day crosses). Turning down / Downtrend: the mirror image."""
    if len(c) < 60 or s50[-1] is None or s50[-11] is None:
        return "Too new"
    over, rising, fast = c[-1] > s50[-1], s50[-1] > s50[-11], (s20[-1] or 0) > s50[-1]
    if over:
        return "Uptrend" if rising and fast else "Turning up"
    return "Downtrend" if not rising and not fast else "Turning down"


def _item(spec: dict, s: dict | None, bench: dict | None, since: str) -> dict:
    base = {"label": spec["label"], "theme": spec.get("theme", ""), "source": "basket" if spec.get("basket") else "index",
            "index": spec.get("index"), "members": spec.get("basket")}
    if not s or len(s["c"]) < 2:
        return {**base, "missing": True}
    i0 = next((i for i, d in enumerate(s["d"]) if d >= since), len(s["d"]))
    d, c = s["d"][i0:], s["c"][i0:]
    if len(c) < 2:
        return {**base, "missing": True}
    s20, s50 = _sma(c, 20), _sma(c, 50)
    ret = {k: _ret(c, n) for k, n in SESSIONS.items()}
    rs = {}
    if bench:
        bmap = dict(zip(bench["d"], bench["c"]))
        for k in ("m1", "m3"):
            n = SESSIONS[k]
            if len(d) > n and d[-1] in bmap and d[-1 - n] in bmap and ret[k] is not None:
                rs[k] = round(ret[k] - (bmap[d[-1]] / bmap[d[-1 - n]] - 1) * 100, 2)
    hi = max(c[-250:])
    return {**base, "d": d, "c": c, "sma20": s20, "sma50": s50, "ret": ret, "rs": rs,
            "trend": trend(c, s20, s50), "from_high": round((c[-1] / hi - 1) * 100, 2), "first": d[0],
            "pe": s.get("pe"), "pb": s.get("pb"), "found": s.get("found")}


def build(days: int = 400) -> dict:
    conf = yaml.safe_load(CONF.read_text())
    since = (now_ist().date() - timedelta(days=days)).isoformat()
    idx = _load_indices()
    bench = idx.get(conf.get("benchmark", "Nifty 500").lower())
    groups = []
    for key, title in (("sectors", "Sectors"), ("strategies", "Strategies")):
        items = []
        for spec in conf.get(key) or []:
            s = _basket(spec["basket"], since) if spec.get("basket") else idx.get(str(spec.get("index", "")).lower())
            items.append(_item(spec, s, bench, since))
        groups.append({"key": key, "title": title, "items": items})
    last = max((i["d"][-1] for g in groups for i in g["items"] if i.get("d")), default=None)
    bser = None
    if bench:
        i0 = next((i for i, d in enumerate(bench["d"]) if d >= since), len(bench["d"]))
        bser = {"d": bench["d"][i0:], "c": bench["c"][i0:]}
    return {"asof": last, "benchmark": bench["name"] if bench else None, "bench": bser, "groups": groups,
            "files": len(list(CACHE.glob("*/*.csv.gz")))}
