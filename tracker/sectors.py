"""
Sectors and strategies (#/sectors): one chart per NSE index named in tracker/sectors.yaml, what each index holds,
and how much of the portfolio sits in each.

  closes   https://nsearchives.nseindia.com/content/indices/ind_close_all_DDMMYYYY.csv
  members  https://niftyindices.com/IndexConstituent/<list file named in sectors.yaml>

One file per trading day holds the close of every NSE index (with P/E and P/B), cached gzipped under
data/tracker/raw/indices/<year>/; a day NSE has no file for (holiday) gets a `.none` marker. Constituent lists are
cached under data/tracker/raw/indices/lists/ and read again after 30 days. Where NSE has no index (CDMO, fisheries,
batteries, electronics, textiles, jewellery, cables, railways …) the yaml lists a basket: an equal-weight average of its stocks' daily moves from the NSE
bhavcopy cache (close / exchange previous close, so splits and bonuses do not show up as falls).

Allocation: every held (and watched) company is tagged once to one sector card (table sector_tags):
  1. a constituent of one or more sector lists (index or basket) → the smallest of them (Hospitals before Healthcare,
     CDMO before Pharma, Private banks before Financial services);
  2. otherwise gpt-4.1 picks a card from the company's name, its Screener industry, NSE industry and profile —
     or "Other" when none fits.
A company found later (a new holding or watchlist stock — the tick looks right after the universe sync, the page on
load) gets the same treatment, but its tag waits for your confirmation: one inbox event, and a "confirm" row at the
top of the Sectors page. Tags are never redone on their own; a card you pick by hand always wins.
A sector card's allocation = held value tagged to it, plus its sub-sectors' (`parent:` in the yaml); a broad card
(`role: broad`: Consumption, PSE, Digital …) and every strategy card counts the held value of its constituents.
Value = quantity × last price of the latest Kite holdings, all accounts together.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from .config import RAW_DIR, USER_AGENT
from .util import Http, now_ist, to_float

CONF = Path(__file__).with_name("sectors.yaml")
CACHE = RAW_DIR / "indices"
LISTS = CACHE / "lists"
BHAV = RAW_DIR / "bhavcopy" / "nse"
LIST_URL = "https://niftyindices.com/IndexConstituent/"
LIST_MAX_AGE_DAYS = 30
SESSIONS = {"w1": 5, "m1": 21, "m3": 63, "m6": 126, "y1": 250}
BENCHMARKS = ["Nifty 500", "NIFTY Midcap 100", "Nifty Smallcap 250"]
OTHER = "Other"

_lock = threading.Lock()
_tag_lock = threading.Lock()
_last_try: dict[str, float] = {}
_memo: dict[str, object] = {}

# How each kind of index is built (NSE's published rules, in short; the full document is on niftyindices.com).
METHOD = {
    "sector": "Free-float market-cap weighted. NSE picks the companies its industry classification puts in this sector "
              "from a broad universe (the Nifty 500, or the Nifty Total Market for some newer indices), after liquidity "
              "and listing-age filters. One stock's weight is capped (33% for a single stock and 62% for the top three "
              "in most sector indices). Reviewed every six months.",
    "thematic": "Free-float market-cap weighted. Companies NSE maps to the theme by their basic industry, taken from a "
                "broad universe (Nifty 500 or Nifty Total Market), with a cap on any one stock's weight. Reviewed every "
                "six months.",
    "state": "Free-float market-cap weighted. Companies in which the central government (directly or through other "
             "PSUs) holds at least 51%, with a cap on any one stock's weight. Reviewed every six months.",
    "size": "Free-float market-cap weighted. Companies ranked by full market cap: Nifty 50 = the 50 largest liquid "
            "stocks; Next 50 = ranks 51–100; Midcap 150 = ranks 101–250 (Midcap 100 = its top 100); Smallcap 250 = "
            "ranks 251–500; Microcap 250 = ranks 501–750; Total Market = the 750 together. Reviewed every six months.",
    "equal": "Equal weight: the same stocks as the parent index, each given the same weight at every rebalance "
             "(quarterly), so small members count as much as the largest.",
    "momentum": "Factor index. Stocks of the parent universe ranked by a momentum score — 6- and 12-month price "
                "returns, each divided by the stock's volatility — and the top N kept. Weight = momentum score × "
                "free-float market cap, with a per-stock cap. Rebalanced every six months.",
    "momentum_quality": "Factor index. Stocks scored on momentum (risk-adjusted 6- and 12-month returns) and quality "
                        "(return on equity, debt-to-equity, steadiness of earnings growth); the best combined scores "
                        "are kept, weighted by score × free-float market cap with a per-stock cap.",
    "quality": "Factor index. Stocks scored on quality — high return on equity, low debt-to-equity and steady earnings "
               "growth over five years; the top N kept and weighted by quality score × free-float market cap, with a "
               "per-stock cap. Rebalanced every six months.",
    "value": "Factor index. Stocks with the cheapest valuations of the parent universe — earnings yield, book-to-price "
             "and dividend yield (Nifty50 Value 20 also needs a good return on capital); weighted by value score × "
             "free-float market cap, with a per-stock cap.",
    "growth": "Factor / thematic index. Companies with the strongest growth (sales and earnings) or from the sectors "
              "growing fastest, weighted by free-float market cap or by score, with a per-stock cap.",
    "alpha": "Factor index. The stocks with the highest Jensen's alpha (return above what their beta explains) over "
             "the past year; weighted by alpha. Rebalanced quarterly.",
    "highbeta": "Factor index. The 50 stocks with the highest beta against the Nifty 50 over the past year; weighted "
                "by beta. Rebalanced quarterly.",
    "lowvol": "Factor index. The least volatile stocks of the parent universe over the past year; weighted by the "
              "inverse of volatility (calmer stocks weigh more). Rebalanced quarterly.",
    "dividend": "Factor index. The highest dividend yields among large liquid companies; weighted by dividend yield, "
                "with a per-stock cap.",
    "multifactor": "Factor index. Stocks scored together on momentum, quality, value and low volatility; the best "
                   "combined scores are kept, weighted by score × free-float market cap, with a per-stock cap.",
    "ipo": "Free-float market-cap weighted. Companies listed in the last few years (NSE's IPO window), each leaving "
           "once it ages out of the window; per-stock cap.",
    "mnc": "Free-float market-cap weighted. Companies whose foreign promoters hold more than half the shares, with a "
           "per-stock cap.",
    "sme": "Free-float market-cap weighted. Companies listed on NSE's SME platform (Emerge).",
    "basket": "Not an NSE index — NSE has none for this sector. An equal-weight basket built here: each day the "
              "average of the listed stocks' price moves (close ÷ the exchange's previous close, so splits and bonuses "
              "are not falls), chained from 100. The stocks are the ones listed in tracker/sectors.yaml.",
}


# ── daily closes ─────────────────────────────────────────────────────────────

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
    """Fetch every weekday file not yet cached in the last `days` calendar days, and stale constituent lists."""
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
        counts["lists"] = sync_lists(http, log)
    finally:
        if own:
            http.close()
    _memo.clear()
    return counts


def refresh_recent(days: int = 10, every_s: int = 1800) -> None:
    """From the page: fill in the last few days, at most once per `every_s` while today's file is still pending."""
    todo = [d for d in _weekdays(days) if not _have(d)]
    stale = [f for f in _list_files() if _list_stale(f)]
    if not todo and not stale:
        return
    key = ",".join(map(str, todo)) + "|" + ",".join(stale)
    if time.monotonic() - _last_try.get(key, -1e9) < every_s:
        return
    if not _lock.acquire(blocking=False):
        return
    try:
        _last_try[key] = time.monotonic()
        sync(days, log=lambda *_: None)
    finally:
        _lock.release()


# ── constituent lists ────────────────────────────────────────────────────────

def conf() -> dict:
    return yaml.safe_load(CONF.read_text())


def _specs(c: dict | None = None) -> list[tuple[str, dict]]:
    c = c or conf()
    return [(g, s) for g in ("sectors", "strategies") for s in c.get(g) or []]


def _list_files(c: dict | None = None) -> list[str]:
    c = c or conf()
    files = [s["list"] for _, s in _specs(c) if s.get("list")]
    files += [b["list"] for b in c.get("benchmarks") or [] if b.get("list")]
    return list(dict.fromkeys(files + [f for f in c.get("industry_lists") or []]))


def _list_stale(f: str) -> bool:
    p = LISTS / f
    return not p.exists() or (time.time() - p.stat().st_mtime) > LIST_MAX_AGE_DAYS * 86400


def sync_lists(http: Http, log=print) -> int:
    n = 0
    for f in _list_files():
        if not _list_stale(f):
            continue
        try:
            r = http.get(LIST_URL + f)
        except Exception as exc:
            log(f"  list {f}: {exc}")
            continue
        if r.status_code == 200 and r.text.lstrip().startswith("Company Name"):
            LISTS.mkdir(parents=True, exist_ok=True)
            (LISTS / f).write_text(r.text)
            n += 1
        else:
            log(f"  list {f}: HTTP {r.status_code}")
    return n


def read_list(f: str | None) -> list[dict]:
    """[{symbol, name, industry, isin}] from a cached constituent CSV."""
    if not f or not (LISTS / f).exists():
        return []
    key = f"list:{f}:{(LISTS / f).stat().st_mtime}"
    if key in _memo:
        return _memo[key]  # type: ignore[return-value]
    out = []
    for r in csv.DictReader(io.StringIO((LISTS / f).read_text())):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        if r.get("Symbol"):
            out.append({"symbol": r["Symbol"], "name": r.get("Company Name", ""), "industry": r.get("Industry", ""),
                        "isin": r.get("ISIN Code") or r.get("ISIN", "")})
    _memo[key] = out
    return out


def _latest_bhav() -> dict[str, dict]:
    """symbol → {isin, name} from the latest NSE bhavcopy (for basket members)."""
    files = sorted(BHAV.glob("*/*.csv.gz"))
    if not files:
        return {}
    key = f"bhavref:{files[-1].name}"
    if key not in _memo:
        ref = {}
        for p in csv.reader(io.StringIO(gzip.decompress(files[-1].read_bytes()).decode("utf-8", errors="replace"))):
            if len(p) >= 7:
                ref[p[3]] = {"isin": p[4], "name": p[6]}
        _memo[key] = ref
    return _memo[key]  # type: ignore[return-value]


def members(spec: dict) -> list[dict]:
    if spec.get("basket"):
        ref = _latest_bhav()
        return [{"symbol": s, "name": ref.get(s, {}).get("name", ""), "industry": "", "isin": ref.get(s, {}).get("isin", "")}
                for s in spec["basket"]]
    return read_list(spec.get("list"))


def nse_industry() -> dict[str, str]:
    """ISIN → NSE industry, from every cached constituent list (broadest coverage: Total Market, Microcap, SME)."""
    key = "ind:" + ",".join(f"{p.name}{p.stat().st_mtime}" for p in sorted(LISTS.glob("*.csv"))) if LISTS.exists() else "ind:"
    if _memo.get("ind_key") != key:
        out = {}
        for p in sorted(LISTS.glob("*.csv")) if LISTS.exists() else []:
            for m in read_list(p.name):
                if m["isin"] and m["industry"]:
                    out.setdefault(m["isin"], m["industry"])
        _memo["ind_key"], _memo["ind"] = key, out
    return _memo["ind"]  # type: ignore[return-value]


# ── prices ───────────────────────────────────────────────────────────────────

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


def _moves(files: list[Path], want: set[str] | None) -> list[tuple[str, dict[str, float], dict[str, float]]]:
    """Per bhavcopy file: (day, {symbol: move}, {isin: move}), move = close / exchange previous close − 1."""
    out = []
    for f in files:
        by_sym, by_isin = {}, {}
        for p in csv.reader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf-8", errors="replace"))):
            if len(p) < 12 or p[5] not in ("EQ", "BE", "BZ", "SM", "ST") or (want is not None and p[3] not in want
                                                                             and p[4] not in want):
                continue
            c, pc = to_float(p[10]), to_float(p[11])
            if c and pc:
                by_sym[p[3]] = by_isin[p[4]] = c / pc - 1
        out.append((datetime.strptime(f.name[:8], "%Y%m%d").date().isoformat(), by_sym, by_isin))
    return out


def _baskets(specs: list[dict], since: str) -> dict[str, dict]:
    """Every basket in one pass over the bhavcopy cache: label → {d, c, found}."""
    files = sorted(f for f in BHAV.glob("*/*.csv.gz") if f.name[:8] >= since.replace("-", ""))
    want = {s for sp in specs for s in sp["basket"]}
    key = f"bk:{hashlib.md5(','.join(sorted(want)).encode()).hexdigest()}:{len(files)}:{files[-1].name if files else ''}"
    if key in _memo:
        return _memo[key]  # type: ignore[return-value]
    days = _moves(files, want)
    out = {}
    for sp in specs:
        ds, cs, level, seen = [], [], 100.0, set()
        for d, by_sym, _ in days:
            mv = [by_sym[s] for s in sp["basket"] if s in by_sym]
            if not mv:
                continue
            seen.update(s for s in sp["basket"] if s in by_sym)
            if ds:
                level *= 1 + sum(mv) / len(mv)
            ds.append(d)
            cs.append(round(level, 3))
        out[sp["label"]] = {"d": ds, "c": cs, "found": sorted(seen)}
    _memo[key] = out
    return out


def stock_returns(isins: set[str]) -> dict[str, dict]:
    """ISIN → {m1, m3} % from the last 64 NSE bhavcopy files (adjusted for splits by the exchange's previous close)."""
    files = sorted(BHAV.glob("*/*.csv.gz"))[-64:]
    days = _moves(files, isins)
    out = {}
    for isin in isins:
        r = {}
        for k, n in (("m1", 21), ("m3", 63)):
            seq = [bi[isin] for _, _, bi in days[-n:] if isin in bi]
            if len(seq) >= n * 0.8:
                lvl = 1.0
                for m in seq:
                    lvl *= 1 + m
                r[k] = round((lvl - 1) * 100, 2)
        out[isin] = r
    return out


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


def _trim(s: dict, since: str) -> dict:
    i0 = next((i for i, d in enumerate(s["d"]) if d >= since), len(s["d"]))
    return {"d": s["d"][i0:], "c": s["c"][i0:]}


# ── portfolio and tags ───────────────────────────────────────────────────────

TAGS_DDL = ("CREATE TABLE IF NOT EXISTS sector_tags (isin TEXT PRIMARY KEY, sid TEXT, sector TEXT NOT NULL, "
            "source TEXT, detail TEXT, tagged_at TEXT, confirmed INTEGER DEFAULT 1)")
_COLS = "isin, sid, sector, source, detail, tagged_at, confirmed"


def _ddl(conn: sqlite3.Connection) -> None:
    conn.execute(TAGS_DDL)
    try:                                   # tables made before the confirm step
        conn.execute("ALTER TABLE sector_tags ADD COLUMN confirmed INTEGER DEFAULT 1")
    except sqlite3.OperationalError:
        pass


def portfolio(conn: sqlite3.Connection) -> dict:
    """Latest Kite holdings, all accounts: {total, as_of, stocks: {isin: {sid, sym, name, value, accounts: [...]}}}."""
    rows = conn.execute(
        "SELECT h.account, h.isin, h.sid, h.quantity, h.last_price, h.avg_price, h.as_of, h.kite_symbol, s.name, "
        "s.nse_symbol, s.sector FROM holdings h LEFT JOIN stocks s ON s.sid = h.sid WHERE h.quantity > 0").fetchall()
    stocks: dict[str, dict] = {}
    for r in rows:
        v = (r["quantity"] or 0) * (r["last_price"] or 0)
        s = stocks.setdefault(r["isin"], {"isin": r["isin"], "sid": r["sid"], "name": r["name"] or r["kite_symbol"],
                                          "sym": r["nse_symbol"] or r["kite_symbol"] or r["sid"], "screener": r["sector"],
                                          "value": 0.0, "accounts": []})
        s["value"] += v
        s["accounts"].append({"account": r["account"], "qty": r["quantity"], "avg": r["avg_price"],
                              "ltp": r["last_price"], "value": round(v)})
    total = sum(s["value"] for s in stocks.values())
    as_of = max((r["as_of"] for r in rows if r["as_of"]), default=None)
    return {"total": total, "as_of": as_of, "stocks": stocks}


def watchlist(conn: sqlite3.Connection, pf: dict | None = None) -> dict[str, dict]:
    """Watched (and exited) companies not held now: {isin: {isin, sid, sym, name, screener}}."""
    held = set((pf or portfolio(conn))["stocks"])
    out = {}
    for r in conn.execute("SELECT sid, isin, name, nse_symbol, bse_symbol, sector FROM stocks "
                          "WHERE in_watchlist=1 AND isin IS NOT NULL AND isin != ''"):
        if r["isin"] not in held:
            out[r["isin"]] = {"isin": r["isin"], "sid": r["sid"], "name": r["name"] or r["sid"],
                              "sym": r["nse_symbol"] or r["bse_symbol"] or r["sid"], "screener": r["sector"]}
    return out


def tags(conn: sqlite3.Connection) -> dict[str, dict]:
    _ddl(conn)
    return {r["isin"]: dict(r) for r in conn.execute("SELECT * FROM sector_tags")}


def _primary(c: dict) -> list[dict]:
    return [s for s in c.get("sectors") or [] if s.get("role") != "broad"]


def labels(c: dict | None = None) -> list[str]:
    return [s["label"] for s in _primary(c or conf())] + [OTHER]


def tag_from_lists(c: dict, isin: str) -> tuple[str, str] | None:
    """The smallest sector list (index or basket) the company is in → (label, detail)."""
    parents = set(_children(c))
    best = None
    for s in _primary(c):
        mem = members(s)
        if not any(m["isin"] == isin for m in mem):
            continue
        rank = (len(mem), s["label"] in parents)            # a sub-sector wins a tie with its parent
        if best is None or rank < best[3]:
            best = (s["label"], s.get("index") or "basket", len(mem), rank)
    return (best[0], f"member of {best[1]} ({best[2]} stocks)") if best else None


TAG_PROMPT = """Put each Indian listed company in ONE of these sector cards (exact label), the one its revenue mostly
comes from. When the industry columns are empty, go by what you know of the company (most are small caps and SME
listings: the full name usually says enough). Use "Other" only when its business fits none of the cards (for example
agriculture) — not because information is thin.

Sector cards:
{cards}

Companies (isin | name | Screener industry | NSE industry | what it does):
{rows}

Answer one JSON object: {{"tags": [{{"isin": "...", "sector": "<exact label or Other>", "why": "<six words>"}}]}}"""


def _put(conn, isin, sid, sector, source, detail, confirmed: int) -> None:
    conn.execute(f"INSERT OR REPLACE INTO sector_tags({_COLS}) VALUES(?,?,?,?,?,?,?)",
                 (isin, sid, sector, source, detail, now_ist().isoformat(timespec="seconds"), confirmed))


def _ask(conn: sqlite3.Connection, s: dict, sector: str, held: bool) -> None:
    """One inbox event per newly found company: the suggested card, to confirm or change on the Sectors page."""
    now = now_ist()
    conn.execute(
        "INSERT OR IGNORE INTO events(sid, ts, d, kind, type, severity, title, detail, url, source, dedupe, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (s["sid"], now.isoformat(timespec="seconds"), now.date().isoformat(), "note", "sector_tag", "medium",
         f"New {'holding' if held else 'watchlist stock'} {s['sym']}: sector card \u201c{sector}\u201d — confirm or change",
         f"{s['name']} was tagged {sector}. Confirm it, or pick another card, at the top of the Sectors page.",
         "/#/sectors", "sectors", f"sector_tag:{s['isin']}", now.isoformat(timespec="seconds")))


def ensure_tags(conn: sqlite3.Connection, settings: dict | None = None, ai: bool = True, ask: bool = True,
                log=print) -> dict:
    """Tag every held or watched company not tagged yet — once per company. Index/basket membership first; the rest by
    gpt-4.1 in batches of 40. `ask`: the tag waits for your confirmation and an inbox event says so (False only for the
    first bulk tagging). Existing tags — manual ones above all — are never touched."""
    if not _tag_lock.acquire(blocking=False):
        return {"busy": True}
    try:
        _ddl(conn)
        c = conf()
        have = tags(conn)
        pf = portfolio(conn)
        cand = {**{i: {**s, "held": True} for i, s in pf["stocks"].items()},
                **{i: {**s, "held": False} for i, s in watchlist(conn, pf).items()}}
        todo = [s for isin, s in cand.items() if isin not in have]
        done = {"lists": 0, "ai": 0, "left": 0, "asked": 0}
        if not todo:
            return done
        conf_flag = 0 if ask else 1

        def put(s, sector, source, why):
            _put(conn, s["isin"], s["sid"], sector, source, why, conf_flag)
            if ask:
                _ask(conn, s, sector, s["held"])
                done["asked"] += 1

        rest = []
        for s in todo:
            hit = tag_from_lists(c, s["isin"])
            if hit:
                put(s, hit[0], "index", hit[1])
                done["lists"] += 1
            else:
                rest.append(s)
        conn.commit()
        if rest and ai:
            if settings is None:
                from .config import load_settings
                settings = load_settings()
            from .extract import llm_json
            labs = [s["label"] for s in _primary(c)]
            cards = "\n".join(f"- {s['label']}" + (f" (part of {s['parent']})" if s.get("parent") else "") for s in _primary(c))
            ind = nse_industry()
            prof = {r["sid"]: r for r in conn.execute("SELECT sid, sector, description FROM company_profiles")}
            for i in range(0, len(rest), 40):
                batch = rest[i:i + 40]
                lines = []
                for s in batch:
                    p = prof.get(s["sid"])
                    what = re.sub(r"\s+", " ", ((p["sector"] or "") + " — " + (p["description"] or ""))[:220]) if p else ""
                    lines.append(f"{s['isin']} | {s['name']} | {s['screener'] or '-'} | {ind.get(s['isin'], '-')} | {what or '-'}")
                rows = "\n".join(lines)
                h = hashlib.md5((cards + rows).encode()).hexdigest()[:12]
                try:
                    js = llm_json(conn, settings, TAG_PROMPT.format(cards=cards, rows=rows), purpose="sector_tag",
                                  sid=None, cache_name=f"sector_tag_{h}", max_tokens=3000,
                                  system="You classify Indian listed companies into sectors. Output strict JSON only.")
                except Exception as exc:  # budget or network: the rest stay untagged and are tried next time
                    log(f"  sector tags: {exc}")
                    done["left"] += len(rest) - i
                    break
                got = {t.get("isin"): t for t in js.get("tags") or [] if isinstance(t, dict)}
                for s in batch:
                    t = got.get(s["isin"])
                    if not t:
                        done["left"] += 1
                        continue
                    put(s, t.get("sector") if t.get("sector") in labs else OTHER, "ai", (t.get("why") or "")[:120])
                    done["ai"] += 1
                conn.commit()
        else:
            done["left"] = len(rest)
        return done
    finally:
        _tag_lock.release()


def _find(conn: sqlite3.Connection, key: str):
    """A held or watched company by ISIN, sid, NSE / BSE / Kite symbol → (isin, sid)."""
    r = conn.execute("SELECT h.isin, h.sid FROM holdings h LEFT JOIN stocks s ON s.sid=h.sid "
                     "WHERE h.isin=? OR h.sid=? OR s.nse_symbol=? OR h.kite_symbol=? LIMIT 1", (key,) * 4).fetchone()
    return r or conn.execute("SELECT isin, sid FROM stocks WHERE (isin=? OR sid=? OR nse_symbol=? OR bse_symbol=?) "
                             "AND isin IS NOT NULL LIMIT 1", (key,) * 4).fetchone()


def set_tag(conn: sqlite3.Connection, key: str, sector: str) -> str:
    """Manual tag by ISIN or symbol; it wins over the automatic ones and counts as confirmed."""
    _ddl(conn)
    r = _find(conn, key)
    if not r:
        raise SystemExit(f"{key}: not held or watched")
    if sector not in labels():
        raise SystemExit(f"{sector!r} is not a sector card; one of: {', '.join(labels())}")
    _put(conn, r["isin"], r["sid"], sector, "manual", "set by hand", 1)
    conn.commit()
    return f"{r['sid']} → {sector}"


def confirm_tag(conn: sqlite3.Connection, isin: str) -> str:
    """Keep the suggested card for a newly found company."""
    _ddl(conn)
    n = conn.execute("UPDATE sector_tags SET confirmed=1 WHERE isin=?", (isin,)).rowcount
    conn.commit()
    if not n:
        raise SystemExit(f"{isin}: no tag to confirm")
    return isin


def pending(conn: sqlite3.Connection, tg: dict | None = None, pf: dict | None = None) -> list[dict]:
    """Tags waiting for your confirmation, held companies first."""
    tg = tg if tg is not None else tags(conn)
    pf = pf or portfolio(conn)
    wl = watchlist(conn, pf)
    out = []
    for isin, t in tg.items():
        if t.get("confirmed", 1):
            continue
        s = pf["stocks"].get(isin) or wl.get(isin)
        if not s:
            continue                       # sold and no longer watched
        out.append({"isin": isin, "sid": s["sid"], "sym": s["sym"], "name": s["name"], "held": isin in pf["stocks"],
                    "value": round(s.get("value", 0)), "sector": t["sector"], "source": t["source"], "why": t["detail"]})
    return sorted(out, key=lambda x: (not x["held"], -x["value"]))


def _tag_in_background() -> None:
    """New holdings or watchlist stocks the tick has not tagged yet: tag them without holding up the page."""
    def run():
        from .db import connect
        conn = connect()
        try:
            ensure_tags(conn, log=lambda *_: None)
        finally:
            conn.close()
    threading.Thread(target=run, daemon=True).start()


def _children(c: dict) -> dict[str, list[str]]:
    kids: dict[str, list[str]] = {}
    for s in c.get("sectors") or []:
        if s.get("parent"):
            kids.setdefault(s["parent"], []).append(s["label"])
    return kids


def held_in(spec: dict, group: str, c: dict, pf: dict, tg: dict) -> list[dict]:
    """The held companies a card counts: tagged to it (or a sub-sector) for a sector card; constituents otherwise."""
    if group == "sectors" and spec.get("role") != "broad":
        labels = {spec["label"], *_children(c).get(spec["label"], [])}
        return [{**s, "tag": tg[i]} for i, s in pf["stocks"].items() if i in tg and tg[i]["sector"] in labels]
    isins = {m["isin"] for m in members(spec)}
    return [{**s, "tag": tg.get(i)} for i, s in pf["stocks"].items() if i in isins]


def _countable(spec: dict) -> bool:
    return bool(spec.get("basket") or spec.get("list"))


# ── the page ─────────────────────────────────────────────────────────────────

def _item(spec: dict, group: str, s: dict | None, since: str, c: dict, pf: dict, tg: dict) -> dict:
    base = {"label": spec["label"], "slug": slug(spec["label"]), "theme": spec.get("theme", ""),
            "source": "basket" if spec.get("basket") else "index", "index": spec.get("index"),
            "role": spec.get("role", "sector" if group == "sectors" else "strategy"), "parent": spec.get("parent")}
    if group == "sectors" and spec.get("role") != "broad" or _countable(spec):
        held = held_in(spec, group, c, pf, tg)
        v = sum(h["value"] for h in held)
        base["alloc"] = {"value": round(v), "pct": round(v / pf["total"] * 100, 2) if pf["total"] else None,
                         "n": len(held)}
    if not s or len(s["c"]) < 2:
        return {**base, "missing": True}
    t = _trim(s, since)
    d, cl = t["d"], t["c"]
    if len(cl) < 2:
        return {**base, "missing": True}
    hi = max(cl[-250:])
    return {**base, "d": d, "c": cl, "sma50": _sma(cl, 50), "ret": {k: _ret(cl, n) for k, n in SESSIONS.items()},
            "from_high": round((cl[-1] / hi - 1) * 100, 2), "first": d[0], "pe": s.get("pe"), "pb": s.get("pb"),
            "n_members": len(members(spec)) or None}


def slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def _context(conn: sqlite3.Connection, days: int):
    c = conf()
    since = (now_ist().date() - timedelta(days=days)).isoformat()
    pf = portfolio(conn)
    tg = tags(conn)
    if any(i not in tg for i in pf["stocks"]) or any(i not in tg for i in watchlist(conn, pf)):
        _tag_in_background()
    return c, since, pf, tg


def build(conn: sqlite3.Connection, days: int = 400) -> dict:
    c, since, pf, tg = _context(conn, days)
    idx = _load_indices()
    bk = _baskets([s for _, s in _specs(c) if s.get("basket")], since)
    groups = []
    for key, title in (("sectors", "Sectors"), ("strategies", "Strategies")):
        items = []
        for spec in c.get(key) or []:
            s = bk.get(spec["label"]) if spec.get("basket") else idx.get(str(spec.get("index", "")).lower())
            items.append(_item(spec, key, s, since, c, pf, tg))
        groups.append({"key": key, "title": title, "items": items})
    benches = {b: _trim(idx[b.lower()], since) for b in BENCHMARKS if b.lower() in idx}
    tagged = [i for i in pf["stocks"] if i in tg]
    other = sum(pf["stocks"][i]["value"] for i in tagged if tg[i]["sector"] == OTHER)
    untagged = sum(s["value"] for i, s in pf["stocks"].items() if i not in tg)
    last = max((i["d"][-1] for g in groups for i in g["items"] if i.get("d")), default=None)
    return {"asof": last, "benches": benches, "groups": groups, "files": len(list(CACHE.glob("*/*.csv.gz"))),
            "pending": pending(conn, tg, pf), "labels": labels(c),
            "portfolio": {"total": round(pf["total"]), "as_of": pf["as_of"], "n": len(pf["stocks"]),
                          "other_pct": round(other / pf["total"] * 100, 2) if pf["total"] else None,
                          "untagged": sum(1 for i in pf["stocks"] if i not in tg),
                          "untagged_pct": round(untagged / pf["total"] * 100, 2) if pf["total"] else None}}


def detail(conn: sqlite3.Connection, key: str, days: int = 400) -> dict | None:
    c, since, pf, tg = _context(conn, days)
    total = pf["total"] or 1
    if key == slug(OTHER):
        held = [{**s, "tag": tg[i]} for i, s in pf["stocks"].items() if i in tg and tg[i]["sector"] == OTHER]
        held += [{**s, "tag": None} for i, s in pf["stocks"].items() if i not in tg]
        wl = watchlist(conn, pf)
        watching = [{**w, "tag": tg[i]} for i, w in wl.items() if i in tg and tg[i]["sector"] == OTHER]
        rets = stock_returns({h["isin"] for h in held} | {w["isin"] for w in watching})
        v = sum(h["value"] for h in held)
        return {"label": OTHER, "slug": key, "role": "other", "missing": True, "counts_by": "tag",
                "method": "Held companies whose business fits none of the sector cards (or not tagged yet).",
                "alloc": {"value": round(v), "pct": round(v / total * 100, 2), "n": len(held)}, "members": [],
                "industries": [], "children": [], "labels": [x["label"] for x in _primary(c)] + [OTHER],
                "watching": [{"isin": w["isin"], "sid": w["sid"], "sym": w["sym"], "name": w["name"], "sector": OTHER,
                              "source": w["tag"]["source"], "why": w["tag"]["detail"], **rets.get(w["isin"], {})}
                             for w in watching],
                "held": _held_rows(held, rets, total), "portfolio_total": round(pf["total"]), "as_of": pf["as_of"]}
    found = next(((g, s) for g, s in _specs(c) if slug(s["label"]) == key), None)
    if not found:
        return None
    group, spec = found
    idx = _load_indices()
    s = (_baskets([spec], since).get(spec["label"]) if spec.get("basket")
         else idx.get(str(spec.get("index", "")).lower()))
    item = _item(spec, group, s, since, c, pf, tg)
    mem = members(spec)
    held = held_in(spec, group, c, pf, tg)
    wl = watchlist(conn, pf)
    if group == "sectors" and spec.get("role") != "broad":
        labs = {spec["label"], *_children(c).get(spec["label"], [])}
        watching = [{**w, "tag": tg[i]} for i, w in wl.items() if i in tg and tg[i]["sector"] in labs]
    else:
        mi = {m["isin"] for m in mem}
        watching = [{**w, "tag": tg.get(i)} for i, w in wl.items() if i in mi]
    rets = stock_returns({m["isin"] for m in mem if m["isin"]} | {h["isin"] for h in held} | {w["isin"] for w in watching})
    by_isin = {isin: st for isin, st in pf["stocks"].items()}
    rows = []
    for m in mem:
        h = by_isin.get(m["isin"])
        rows.append({**m, **rets.get(m["isin"], {}), "value": round(h["value"]) if h else 0,
                     "pct": round(h["value"] / total * 100, 2) if h else 0,
                     "tag": (tg.get(m["isin"]) or {}).get("sector") if h else None})
    rows.sort(key=lambda r: (-r["value"], -(r.get("m3") if r.get("m3") is not None else -1e9)))
    industries: dict[str, int] = {}
    for m in mem:
        if m["industry"]:
            industries[m["industry"]] = industries.get(m["industry"], 0) + 1
    kids = _children(c).get(spec["label"], [])
    return {**item, "group": group, "kind": spec.get("kind") or ("basket" if spec.get("basket") else "sector"),
            "method": spec.get("method") or METHOD.get(spec.get("kind") or ("basket" if spec.get("basket") else "sector"), ""),
            "list_url": LIST_URL + spec["list"] if spec.get("list") else None,
            "members": rows, "industries": sorted(industries.items(), key=lambda x: -x[1]),
            "children": [{"label": k, "slug": slug(k)} for k in kids],
            "labels": [x["label"] for x in _primary(c)] + [OTHER],
            "watching": [{"isin": w["isin"], "sid": w["sid"], "sym": w["sym"], "name": w["name"],
                          "sector": (w["tag"] or {}).get("sector"), "source": (w["tag"] or {}).get("source"),
                          "why": (w["tag"] or {}).get("detail"), **rets.get(w["isin"], {})}
                         for w in sorted(watching, key=lambda x: x["sym"])],
            "held": _held_rows(held, rets, total), "counts_by": "tag" if group == "sectors" and spec.get("role") != "broad"
            else "constituents", "portfolio_total": round(pf["total"]), "as_of": pf["as_of"],
            "benches": {b: _trim(idx[b.lower()], since) for b in BENCHMARKS if b.lower() in idx}}


def _held_rows(held: list[dict], rets: dict, total: float) -> list[dict]:
    rows = []
    for h in sorted(held, key=lambda x: -x["value"]):
        t = h.get("tag") or {}
        rows.append({"isin": h["isin"], "sid": h["sid"], "sym": h["sym"], "name": h["name"], "value": round(h["value"]),
                     "pct": round(h["value"] / total * 100, 2), "accounts": h["accounts"],
                     "sector": t.get("sector"), "source": t.get("source"), "why": t.get("detail"),
                     **rets.get(h["isin"], {})})
    return rows
