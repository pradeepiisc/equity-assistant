"""
The tracked universe: Kite holdings (both accounts) ∪ watchlist.yaml ∪ stocks named in notes.

Every stock is resolved against exchange master data to an ISIN, NSE symbol and
BSE scrip code. `sid` is the NSE symbol when the stock trades on NSE, otherwise
its BSE scrip code (the same convention watchlist.yaml already uses).
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import yaml

from . import refdata
from .config import COMPANIES_DIR, PORTFOLIO_DIR, ROOT
from .util import IST, norm_name, now_ist

SUFFIXES = ("-SM", "-ST", "-BE", "-BZ", "-SME")
SME_SERIES = {"NSE": {"SM", "ST", "SZ"}, "BSE": {"M", "MT", "MS"}}


def strip_suffix(sym) -> str:
    s = str(sym or "").strip().upper()
    for sfx in SUFFIXES:
        if s.endswith(sfx):
            return s[: -len(sfx)]
    return s


def resolve(
    conn: sqlite3.Connection,
    symbol: str = "",
    exchange: str = "",
    isin: str = "",
    bse_code: str = "",
    name: str = "",
) -> dict | None:
    """Resolve any identifier we have to {isin, nse, bse} refdata rows."""
    sym = strip_suffix(symbol)
    rows: dict[str, sqlite3.Row] = {}
    if isin:
        rows = refdata.by_isin(conn, isin)
    if not rows and sym and not sym.isdigit():
        r = refdata.lookup(conn, "NSE", sym)
        if r is None and exchange.upper() == "BSE":
            r = conn.execute("SELECT * FROM refdata WHERE exch='BSE' AND symbol=?", (sym,)).fetchone()
        if r is not None:
            rows = refdata.by_isin(conn, r["isin"]) or {r["exch"]: r}
    if not rows and (sym.isdigit() or bse_code):
        r = refdata.lookup(conn, "BSE", sym if sym.isdigit() else str(bse_code))
        if r is not None:
            rows = refdata.by_isin(conn, r["isin"]) or {"BSE": r}
    if not rows and name:
        found = refdata.by_name(conn, name)
        if found:
            rows = refdata.by_isin(conn, found[0]["isin"]) or {found[0]["exch"]: found[0]}
    if not rows:
        return None
    rows = _pair(conn, rows, sym if not sym.isdigit() else "")
    nse, bse = rows.get("NSE"), rows.get("BSE")
    any_row = nse or bse
    if isin and any(r["isin"] == isin for r in rows.values()):
        any_row = next(r for r in rows.values() if r["isin"] == isin)      # the ISIN we were given is the current one
    sme = bool(
        (nse is not None and nse["series"] in SME_SERIES["NSE"])
        or (nse is None and bse is not None and bse["series"] in SME_SERIES["BSE"])
    )
    return {
        "sid": nse["code"] if nse is not None else bse["code"],
        "isin": any_row["isin"],
        "name": (nse or bse)["name"],
        "nse_symbol": nse["code"] if nse is not None else None,
        "nse_series": nse["series"] if nse is not None else None,
        "bse_code": bse["code"] if bse is not None else None,
        "bse_symbol": bse["symbol"] if bse is not None else None,
        "price_exch": "NSE" if nse is not None else "BSE",
        "is_sme": 1 if sme else 0,
    }


def _same_company(a: sqlite3.Row, b: sqlite3.Row, amb: frozenset | set = frozenset()) -> bool:
    """One company listed on both exchanges, even when their ISINs differ (one master file not yet updated after a
    split / face-value change): the same issuer part of the ISIN, or the same ticker and a matching name."""
    from .identity import issuer

    if a["isin"] and a["isin"] == b["isin"]:
        return True
    if issuer(a["isin"]) and issuer(a["isin"]) == issuer(b["isin"]) and a["exch"] != b["exch"] and \
            issuer(a["isin"]) not in amb:
        return True                       # one company on both exchanges (a DVR is a second row on the same exchange)
    na, nb = a["norm_name"] or norm_name(a["name"] or ""), b["norm_name"] or norm_name(b["name"] or "")
    return bool(na and nb and (na.startswith(nb) or nb.startswith(na)) and
                (a["symbol"] or "").upper() == (b["symbol"] or "").upper())


def _pair(conn: sqlite3.Connection, rows: dict, sym: str = "") -> dict:
    """Complete a one-exchange match with the same company's row on the other exchange.

    The ISIN found only one exchange when the two masters disagree (KMEW: NSE's file still had the pre-split ISIN, BSE's
    the new one), which made the BSE code a second sid for a company tracked by its NSE symbol."""
    out = dict(rows)
    from .identity import ambiguous_issuers
    amb = ambiguous_issuers(conn)
    if "NSE" not in out and "BSE" in out:
        b = out["BSE"]
        cands = []
        for code in {strip_suffix(b["symbol"] or ""), sym} - {""}:
            r = refdata.lookup(conn, "NSE", code)
            if r is not None:
                cands.append(r)
        from .identity import issuer
        iss = issuer(b["isin"])
        if iss:
            cands += conn.execute("SELECT * FROM refdata WHERE exch='NSE' AND substr(isin, 1, 9)=?", (iss,)).fetchall()
        for r in cands:
            if _same_company(r, b, amb):
                out["NSE"] = r
                break
    elif "BSE" not in out and "NSE" in out:
        n = out["NSE"]
        from .identity import issuer
        iss = issuer(n["isin"])
        cands = conn.execute("SELECT * FROM refdata WHERE exch='BSE' AND (substr(isin, 1, 9)=? OR symbol=?)",
                             (iss or "-", n["code"])).fetchall()
        for r in cands:
            if _same_company(n, r, amb):
                out["BSE"] = r
                break
    return out


_RESEARCH_DIRS = ("financials", "insights", "transcripts", "ppt", "shareholding", "reports", "news")


def _richness(folder: str) -> int:
    """How much research a company folder holds (the tracker's own filings/ downloads don't count)."""
    base = COMPANIES_DIR / folder
    n = sum(sum(1 for _ in (base / d).iterdir()) for d in _RESEARCH_DIRS if (base / d).is_dir())
    return n + (20 if (base / "reports" / "master_report.json").exists() else 0)


def find_folder(*candidates: str) -> str | None:
    """The research folder of the company these identifiers name. One company often has two (TECHERA and TECHERA-SM,
    544213 and ACLD — one made by an earlier workflow, one by the BSE fallback): the one with the research wins,
    so the company page doesn't show a thin profile while the reports sit in the other folder."""
    seen = []
    for c in candidates:
        c = str(c or "").strip()
        if not c:
            continue
        base = strip_suffix(c)
        for cand in (c, base, *[base + s for s in SUFFIXES]):
            if cand and cand not in seen:
                seen.append(cand)
    found = [cand for cand in seen if (COMPANIES_DIR / cand).is_dir()]
    if not found:
        return None
    return max(found, key=lambda f: (_richness(f), -found.index(f)))


def _registry_for(registry: dict, *keys) -> dict:
    """portfolio_companies.yaml entry by its symbol (suffix or not), Screener symbol or BSE code."""
    for k in keys:
        k = strip_suffix(str(k or "").strip())
        if k and k in registry:
            return registry[k]
    return {}


def _sector_map() -> dict[str, str]:
    p = ROOT / "sector_map.yaml"
    if not p.exists():
        return {}
    return {str(k).upper(): str(v) for k, v in (yaml.safe_load(p.read_text()) or {}).items()}


def _yaml_stocks(name: str) -> list[dict]:
    p = ROOT / name
    if not p.exists():
        return []
    return (yaml.safe_load(p.read_text()) or {}).get("stocks", []) or []


def upsert_stock(conn: sqlite3.Connection, res: dict, **extra) -> str:
    """Insert or update the company's one stocks row. A retired sid maps to the one it was merged into, and a company
    already tracked under its other exchange's code (or a pre-split ISIN) is not added a second time."""
    from . import identity

    identity.ensure(conn)
    stamp = now_ist().isoformat(timespec="seconds")
    sid = identity.canonical(conn, res["sid"])
    existing = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
    twin = None
    if existing is None:
        iss = identity.issuer(res.get("isin"))
        if iss in identity.ambiguous_issuers(conn):
            iss = None                        # two securities share the prefix (a DVR): match on codes only
        twin = conn.execute(
            "SELECT * FROM stocks WHERE (? IS NOT NULL AND substr(isin, 1, 9)=?) OR (? IS NOT NULL AND bse_code=?) "
            "OR (? IS NOT NULL AND nse_symbol=?) LIMIT 1",
            (iss, iss, res.get("bse_code"), res.get("bse_code"), res.get("nse_symbol"), res.get("nse_symbol"))).fetchone()
        if twin is not None and not (res.get("nse_symbol") and str(twin["sid"]).isdigit()):
            sid, existing, twin = twin["sid"], twin, None      # already tracked under that sid
    fields = {k: res.get(k) for k in ("isin", "name", "nse_symbol", "nse_series", "bse_code",
                                      "bse_symbol", "price_exch", "is_sme")}
    fields.update({k: v for k, v in extra.items() if v is not None})
    if existing is None:
        fields.update({"sid": sid, "added_at": stamp, "updated_at": stamp})
        cols = ",".join(fields)
        conn.execute(f"INSERT INTO stocks({cols}) VALUES({','.join('?' * len(fields))})",
                     list(fields.values()))
    else:
        fields["updated_at"] = stamp
        conn.execute(f"UPDATE stocks SET {','.join(f'{k}=?' for k in fields)} WHERE sid=?",
                     [*fields.values(), sid])
    if twin is not None:          # tracked so far by its BSE code, now listed on NSE too: one row, under the NSE symbol
        if identity.merge(conn, twin["sid"], sid, "listed on NSE"):
            print(f"  merged duplicate stock {twin['sid']} → {sid} (listed on NSE)")
    return sid


def _financial_summary(folder: str | None) -> tuple[float | None, float | None]:
    """(market cap ₹Cr, trailing-4-quarter sales ₹Cr) from the latest Screener financials file."""
    if not folder:
        return None, None
    fin_dir = COMPANIES_DIR / folder / "financials"
    files = sorted(fin_dir.glob("*_financials_*.txt")) if fin_dir.is_dir() else []
    if not files:
        return None, None
    text = files[-1].read_text(errors="replace")
    mcap = None
    m = re.search(r"Market Cap\s*₹?\s*([\d,\.]+)\s*Cr", text)
    if m:
        mcap = float(m.group(1).replace(",", ""))
    sales_ttm = None
    q = text.split("## Quarterly Results", 1)
    if len(q) == 2:
        header = next((ln for ln in q[1].splitlines() if "|" in ln), "")   # the heading is followed by a blank line
        heads = re.findall(r"([A-Z][a-z]{2}) (\d{4})", header)
        mon = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
        ends = [int(y) * 12 + mon.get(m, 0) for m, y in heads]
        per_year = 2 if len(ends) >= 3 and all(b - a == 6 for a, b in zip(ends[-3:], ends[-2:])) else 4
        for line in q[1].splitlines():
            if line.strip().startswith(("Sales", "Revenue")) and "|" in line:
                vals = []
                for cell in line.split("|")[1:]:
                    cell = cell.strip().replace(",", "")
                    try:
                        vals.append(float(cell))
                    except ValueError:
                        pass
                if len(vals) >= per_year:      # a year of periods: four quarters, or two half-years for SMEs
                    sales_ttm = sum(vals[-per_year:])
                break
            if line.startswith("---"):
                break
    return mcap, sales_ttm


def sync_universe(conn: sqlite3.Connection, accounts: list[str], log=print) -> dict:
    """Rebuild membership flags from holdings, watchlist and notes; resolve identifiers."""
    stamp = now_ist().isoformat(timespec="seconds")
    from .identity import ensure
    ensure(conn)
    sectors = _sector_map()
    registry: dict[str, dict] = {}
    for r in _yaml_stocks("portfolio_companies.yaml"):
        for k in (r.get("symbol"), r.get("screener_symbol"), r.get("bse_code")):
            k = strip_suffix(str(k or "").strip())
            if k:
                registry.setdefault(k, r)
    unresolved: list[str] = []

    # ── holdings ──
    conn.execute("UPDATE stocks SET in_portfolio=0, in_watchlist=0")
    before = {(r["account"], r["sid"]): r for r in conn.execute(
        "SELECT account, sid, quantity, avg_price FROM holdings WHERE quantity > 0").fetchall()}
    refreshed: dict[str, str] = {}
    for acct in accounts:
        hf = PORTFOLIO_DIR / acct / "holdings" / "holdings.json"
        if not hf.exists():
            continue
        as_of = datetime.fromtimestamp(hf.stat().st_mtime, IST).date().isoformat()
        refreshed[acct] = as_of
        conn.execute("DELETE FROM holdings WHERE account=?", (acct,))
        for h in json.loads(hf.read_text()):
            res = resolve(conn, h.get("symbol", ""), h.get("exchange", ""), h.get("isin", ""))
            if res is None:
                unresolved.append(f"{acct}:{h.get('symbol')}")
                continue
            sym = h.get("symbol", "")
            reg = _registry_for(registry, sym, res["sid"], res.get("bse_code"), res.get("nse_symbol"))
            folder = find_folder(sym, res["sid"], res.get("bse_code"), res.get("nse_symbol"), reg.get("symbol"),
                                 reg.get("screener_symbol"))
            meta = _meta(folder)
            mcap, sales = _financial_summary(folder)
            sid = upsert_stock(
                conn, res,
                name=meta.get("name") or reg.get("name") or res["name"],
                sector=meta.get("sector") or sectors.get(strip_suffix(sym)) or reg.get("sector"),
                folder=folder, mcap_cr=mcap, sales_ttm_cr=sales,
            )
            qty = float(h.get("quantity") or 0)
            conn.execute(
                "INSERT OR REPLACE INTO holdings(account, isin, sid, kite_symbol, exchange, quantity, "
                "avg_price, invested, last_price, as_of) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (acct, res["isin"], sid, sym, h.get("exchange"), qty, h.get("avg_price"),
                 h.get("invested_value"), h.get("last_price"), as_of),
            )
    conn.execute(
        "UPDATE stocks SET in_portfolio=1 WHERE sid IN (SELECT sid FROM holdings WHERE quantity > 0)"
    )
    held_now = {r[0] for r in conn.execute("SELECT DISTINCT sid FROM holdings WHERE quantity > 0")}
    from .identity import canonical
    for (acct, sid), r in before.items():
        if acct in refreshed and sid not in held_now and canonical(conn, sid) not in held_now:     # gone from every account → an exit
            conn.execute("INSERT OR IGNORE INTO exits(sid, account, exited_on, quantity, avg_price) VALUES(?,?,?,?,?)",
                         (sid, acct, refreshed[acct], r["quantity"], r["avg_price"]))

    # ── watchlist ──
    for w in _yaml_stocks("watchlist.yaml"):
        res = resolve(conn, str(w.get("symbol", "")), w.get("exchange", ""), "",
                      str(w.get("bse_code") or ""), w.get("name", ""))
        if res is None:
            unresolved.append(f"watchlist:{w.get('symbol')}")
            continue
        reg = _registry_for(registry, w.get("symbol"), res["sid"], res.get("bse_code"), res.get("nse_symbol"))
        folder = find_folder(str(w.get("symbol", "")), res["sid"], res.get("bse_code") or "", res.get("nse_symbol"),
                             reg.get("symbol"), reg.get("screener_symbol"))
        meta = _meta(folder)
        mcap, sales = _financial_summary(folder)
        sid = upsert_stock(
            conn, res,
            name=w.get("name") or meta.get("name") or res["name"],
            sector=w.get("sector") or meta.get("sector"),
            folder=folder, watch_reason=w.get("watch_reason") or None,
            mcap_cr=mcap, sales_ttm_cr=sales,
        )
        conn.execute("UPDATE stocks SET in_watchlist=1 WHERE sid=?", (sid,))

    # ── one company, one row: merge any stock tracked under two identifiers (exchange codes, pre-split ISIN) ──
    from .identity import merge_all
    merged = merge_all(conn, log=log)

    # feed items that arrived before their company was tracked (a stock added on the 17th, its results filed on the
    # 12th — NEPHROCARE): linked now, so their results XBRL is read
    since = (now_ist() - timedelta(days=60)).isoformat(timespec="seconds")
    # only the feeds read by sid alone: announcements become events when the feed serves them again (feeds._ingest)
    conn.execute("UPDATE feed_items SET sid=(SELECT s.sid FROM stocks s WHERE s.isin=feed_items.isin) "
                 "WHERE sid IS NULL AND feed IN ('results', 'shareholding') AND ts >= ? "
                 "AND isin IN (SELECT isin FROM stocks WHERE in_portfolio=1 OR in_watchlist=1)", (since,))

    # ── exited in the last year: stays watched (results, filings, signals) unless bought back ──
    conn.execute("UPDATE stocks SET exited_on=NULL")
    cutoff = (now_ist().date().replace(year=now_ist().year - 1)).isoformat()
    for r in conn.execute("SELECT sid, MAX(exited_on) d FROM exits WHERE exited_on >= ? GROUP BY sid", (cutoff,)).fetchall():
        conn.execute("UPDATE stocks SET exited_on=?, in_watchlist=1 WHERE sid=? AND in_portfolio=0", (r["d"], r["sid"]))

    # ── notes ── (mentions are resolved by notes.index; flag is derived here)
    conn.execute("UPDATE stocks SET in_notes = CASE WHEN sid IN "
                 "(SELECT sid FROM note_mentions WHERE sid IS NOT NULL) THEN 1 ELSE 0 END")
    conn.execute("UPDATE stocks SET updated_at=? WHERE updated_at IS NULL", (stamp,))

    counts = dict(conn.execute(
        "SELECT SUM(in_portfolio), SUM(in_watchlist), SUM(in_notes), COUNT(*) FROM stocks"
    ).fetchone())
    vals = list(counts.values())
    summary = {"portfolio": vals[0] or 0, "watchlist": vals[1] or 0, "notes": vals[2] or 0,
               "total": vals[3] or 0, "unresolved": unresolved}
    merged_now = [f"{r[0]}→{r[1]}" for r in conn.execute(
        "SELECT alias, sid FROM stock_aliases WHERE kind='sid' AND created_at >= ?", (stamp,))]
    if merged or merged_now:              # merge_all's and those upsert_stock made (a BSE code now listed on NSE)
        summary["merged"] = sorted(set(merged_now) | {f"{m['dup']}→{m['canon']}" for m in merged})
    if unresolved:
        log(f"  unresolved: {', '.join(unresolved)}")
    return summary


def _meta(folder: str | None) -> dict:
    if not folder:
        return {}
    p = COMPANIES_DIR / folder / "meta.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except ValueError:
        return {}


def add_to_watchlist_yaml(stock: dict, reason: str = "") -> bool:
    """Append a stock to watchlist.yaml in its existing format. Returns False if present."""
    p = ROOT / "watchlist.yaml"
    current = {str(s.get("symbol", "")).upper() for s in _yaml_stocks("watchlist.yaml")}
    sym = stock["sid"]
    if sym.upper() in current:
        return False
    entry = {
        "symbol": sym,
        "name": stock.get("name") or sym,
        "exchange": stock.get("price_exch") or "NSE",
        "sector": stock.get("sector") or "",
        "screener_url": f"https://www.screener.in/company/{stock.get('nse_symbol') or stock.get('bse_code') or sym}/",
        "bse_code": str(stock.get("bse_code") or ""),
        "watch_reason": reason,
        "peers": [],
    }
    text = p.read_text() if p.exists() else "stocks:\n"
    if not text.endswith("\n"):
        text += "\n"
    text += yaml.safe_dump([entry], sort_keys=False, allow_unicode=True)
    p.write_text(text)
    return True


def name_index(conn: sqlite3.Connection) -> dict[str, str]:
    """norm_name → sid for the tracked universe (used to spot company names in notes)."""
    return {norm_name(r["name"]): r["sid"] for r in conn.execute("SELECT sid, name FROM stocks") if r["name"]}


def holdings_value(conn: sqlite3.Connection) -> dict[str, dict]:
    """Merged holdings per sid across accounts."""
    out: dict[str, dict] = {}
    for h in conn.execute("SELECT * FROM holdings WHERE quantity > 0"):
        o = out.setdefault(h["sid"], {"quantity": 0.0, "invested": 0.0, "accounts": [], "kite_last": h["last_price"]})
        o["quantity"] += h["quantity"] or 0
        o["invested"] += h["invested"] or 0
        o["accounts"].append(h["account"])
    for o in out.values():
        o["avg_price"] = o["invested"] / o["quantity"] if o["quantity"] else None
    return out


def stock_folder_path(folder: str | None) -> Path | None:
    return COMPANIES_DIR / folder if folder else None
