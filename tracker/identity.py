"""
One company, one stock row.

A company can reach the tracker under more than one identifier: its NSE symbol, its BSE scrip code, and an ISIN that
changes on a split or a face-value change (Knowledge Marine: INE0CJD01029 → INE0CJD01037 in Nov 2026, so the Kite
holding with the new ISIN resolved to the BSE code 543273 while the watchlist entry stayed KMEW). Each identifier then
grew its own events, filings, results and profile.

  issuer(isin)                 the issuer + security part of an ISIN (INE0CJD01): equal for the old and the new ISIN
  find_duplicates(conn)        [(duplicate sid, canonical sid, reason)] among the stocks rows
  merge(conn, dup, canon)      re-point every table to the canonical sid; the duplicate's sid and ISIN become aliases
  canonical(conn, sid)         the sid a (possibly retired) identifier now lives under
  sid_for_isin(conn, isin)     exact ISIN → alias → same issuer; what feeds and XBRL readers use

The canonical sid is the NSE symbol when the company trades on NSE (the convention everywhere else), else the BSE code.
"""
from __future__ import annotations

import json
import sqlite3

from .util import norm_name, now_ist

ALIAS_DDL = ("CREATE TABLE IF NOT EXISTS stock_aliases (alias TEXT PRIMARY KEY, sid TEXT NOT NULL, kind TEXT, "
             "created_at TEXT)")

# table → how a duplicate's rows move: "update" (no key on sid), "keep" (the canonical row wins on a key collision)
TABLES: dict[str, str] = {
    "holdings": "update", "events": "update", "feed_items": "update", "deals": "update", "note_mentions": "update",
    "documents": "update", "doc_facts": "update", "orders": "update", "guidance": "update", "llm_calls": "update",
    "commitment_checks": "update", "valuations": "update", "shp_filings": "update",
    "technicals": "keep", "shareholding": "keep", "shareholding_holders": "keep", "holder_coverage": "keep",
    "order_book_history": "keep", "financials_q": "keep", "company_notes": "keep", "company_view": "keep",
    "company_profiles": "keep", "exits": "keep",
}


def ensure(conn: sqlite3.Connection) -> None:
    conn.execute(ALIAS_DDL)


def issuer(isin: str | None) -> str | None:
    """INE0CJD01029 → INE0CJD01 (country, issuer, security type). None for anything that isn't an Indian equity ISIN."""
    s = (isin or "").strip().upper()
    return s[:9] if len(s) == 12 and s.startswith("IN") else None


def ambiguous_issuers(conn: sqlite3.Connection) -> set[str]:
    """Issuer parts that one exchange lists for two live securities (GATECH and its DVR, INE224E01…): there the
    prefix doesn't name one security, so nothing is matched or merged by it."""
    try:
        return {r[0] for r in conn.execute(
            "SELECT substr(isin, 1, 9) FROM refdata WHERE isin LIKE 'IN%' GROUP BY exch, substr(isin, 1, 9) "
            "HAVING COUNT(DISTINCT isin) > 1")}
    except sqlite3.OperationalError:
        return set()


def _is_bse_code(sid: str) -> bool:
    return str(sid).isdigit()


def _pick(a: sqlite3.Row, b: sqlite3.Row) -> tuple[sqlite3.Row, sqlite3.Row]:
    """(canonical, duplicate): the NSE-symbol row, else the one added first."""
    a_nse, b_nse = bool(a["nse_symbol"]) and not _is_bse_code(a["sid"]), bool(b["nse_symbol"]) and not _is_bse_code(b["sid"])
    if a_nse != b_nse:
        return (a, b) if a_nse else (b, a)
    if _is_bse_code(a["sid"]) != _is_bse_code(b["sid"]):
        return (b, a) if _is_bse_code(a["sid"]) else (a, b)
    return (a, b) if (a["added_at"] or "") <= (b["added_at"] or "") else (b, a)


def find_duplicates(conn: sqlite3.Connection) -> list[tuple[str, str, str]]:
    """Pairs of stocks rows that are one company: the same ISIN issuer part, BSE code or research folder (with the same
    name), or the same NSE symbol."""
    rows = conn.execute("SELECT * FROM stocks").fetchall()
    amb = ambiguous_issuers(conn)
    out: list[tuple[str, str, str]] = []
    gone: set[str] = set()
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["sid"] in gone or b["sid"] in gone:
                continue
            why = None
            ia, ib = issuer(a["isin"]), issuer(b["isin"])
            if ia and ia == ib and ia not in amb:
                why = f"same issuer {ia} ({a['isin']} / {b['isin']})"
            elif a["bse_code"] and a["bse_code"] == b["bse_code"]:
                why = f"same BSE code {a['bse_code']}"
            elif a["nse_symbol"] and a["nse_symbol"] == b["nse_symbol"]:
                why = f"same NSE symbol {a['nse_symbol']}"
            elif a["folder"] and a["folder"] == b["folder"] and norm_name(a["name"] or "") == norm_name(b["name"] or ""):
                why = f"same research folder {a['folder']}"
            if why:
                canon, dup = _pick(a, b)
                out.append((dup["sid"], canon["sid"], why))
                gone.add(dup["sid"])
    return out


def _move(conn: sqlite3.Connection, table: str, dup: str, canon: str, how: str) -> int:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
        return 0
    if how == "update":
        return conn.execute(f"UPDATE {table} SET sid=? WHERE sid=?", (canon, dup)).rowcount
    n = conn.execute(f"UPDATE OR IGNORE {table} SET sid=? WHERE sid=?", (canon, dup)).rowcount
    conn.execute(f"DELETE FROM {table} WHERE sid=?", (dup,))      # collided: the canonical row is kept
    return n


def _drop_event(conn: sqlite3.Connection, event_id: int | None) -> None:
    if event_id:
        conn.execute("DELETE FROM alerts WHERE event_id=?", (event_id,))
        conn.execute("DELETE FROM events WHERE id=?", (event_id,))


def _merge_results(conn: sqlite3.Connection, dup: str, canon: str) -> list[str]:
    """results_reviews (one row per quarter): a quarter both sids hold is merged — each source slot (xbrl / pdf) the
    canonical row lacks comes from the duplicate, the review too — and the duplicate's event is dropped."""
    merged = []
    for r in conn.execute("SELECT * FROM results_reviews WHERE sid=?", (dup,)).fetchall():
        c = conn.execute("SELECT * FROM results_reviews WHERE sid=? AND period=?", (canon, r["period"])).fetchone()
        if c is None:
            conn.execute("UPDATE results_reviews SET sid=? WHERE sid=? AND period=?", (canon, dup, r["period"]))
            conn.execute("UPDATE events SET dedupe=? WHERE id=? AND dedupe=?",
                         (f"results:{canon}:{r['period']}", r["event_id"], f"results:{dup}:{r['period']}"))
            continue
        cn = json.loads(c["numbers"] or "{}")
        dn = json.loads(r["numbers"] or "{}")
        for slot, v in dn.items():
            if slot not in cn:
                cn[slot] = v
        review = c["review"] or r["review"]
        conn.execute("UPDATE results_reviews SET numbers=?, review=?, updated_at=? WHERE sid=? AND period=?",
                     (json.dumps(cn, default=str) if cn else None, review, now_ist().isoformat(timespec="seconds"),
                      canon, r["period"]))
        conn.execute("DELETE FROM results_reviews WHERE sid=? AND period=?", (dup, r["period"]))
        if r["event_id"] != c["event_id"]:
            _drop_event(conn, r["event_id"])
        if cn:                          # the kept event's title and detail from the merged numbers
            from . import results
            results.upsert(conn, canon, r["period"], numbers=cn.get("xbrl") or cn.get("pdf"))
        merged.append(r["period"])
    return merged


def _rewrite_json_sids(conn: sqlite3.Connection, dup: str, canon: str) -> int:
    """Multi-company cards (policy, movers, technicals: sid NULL, the companies in their data) and policy matches name
    the duplicate's sid inside JSON: point them at the canonical one, listing a company once."""
    import re

    pat = re.compile(rf'("sid":\s*"){re.escape(dup)}(")')
    n = 0
    for r in conn.execute("SELECT id, data FROM events WHERE sid IS NULL AND data LIKE ?", (f'%"{dup}"%',)).fetchall():
        data = pat.sub(rf"\g<1>{canon}\g<2>", r["data"])
        try:
            d = json.loads(data)
            if isinstance(d.get("sids"), list):
                d["sids"] = list(dict.fromkeys(canon if x == dup else x for x in d["sids"]))
            rows = (d.get("table") or {}).get("rows") if isinstance(d.get("table"), dict) else None
            if isinstance(rows, list):
                seen, keep = set(), []
                for row in rows:
                    k = row.get("sid") if isinstance(row, dict) else None
                    if k and k in seen:
                        continue
                    seen.add(k)
                    keep.append(row)
                d["table"]["rows"] = keep
            data = json.dumps(d, default=str)
        except (ValueError, AttributeError, TypeError):
            pass
        conn.execute("UPDATE events SET data=? WHERE id=?", (data, r["id"]))
        n += 1
    try:
        for r in conn.execute("SELECT prid, matches FROM policy_releases WHERE matches LIKE ?", (f'%"{dup}"%',)).fetchall():
            m = pat.sub(rf"\g<1>{canon}\g<2>", r["matches"])
            try:
                d = json.loads(m)
                comps = d.get("companies") if isinstance(d, dict) else None
                if isinstance(comps, list):
                    seen, keep = set(), []
                    for c in comps:
                        k = c.get("sid") if isinstance(c, dict) else None
                        if k and k in seen:
                            continue
                        seen.add(k)
                        keep.append(c)
                    d["companies"] = keep
                    m = json.dumps(d, default=str)
            except (ValueError, AttributeError, TypeError):
                pass
            conn.execute("UPDATE policy_releases SET matches=? WHERE prid=?", (m, r["prid"]))
            n += 1
    except sqlite3.OperationalError:
        pass
    return n


def _dedupe_events(conn: sqlite3.Connection, dup: str, canon: str) -> int:
    """The duplicate's events now under the canonical sid: their dedupe keys renamed; one that then names the same thing
    as a canonical event (the same shareholding change, technical signal, note …) is dropped with its alert. The
    duplicate's technical signals came from the other exchange's prices — the canonical's own are kept."""
    dropped = 0
    for e in conn.execute("SELECT id, dedupe, kind FROM events WHERE sid=? AND dedupe LIKE ?", (canon, f"%:{dup}:%")).fetchall():
        new = e["dedupe"].replace(f":{dup}:", f":{canon}:")
        if conn.execute("SELECT 1 FROM events WHERE dedupe=?", (new,)).fetchone():
            _drop_event(conn, e["id"])
            dropped += 1
        else:
            conn.execute("UPDATE events SET dedupe=? WHERE id=?", (new, e["id"]))
    return dropped


def _dedupe_rows(conn: sqlite3.Connection, canon: str) -> dict:
    """The same order, guidance or commitment check stored once under each identifier (its NSE and its BSE copy were
    read separately): one row is kept. Only rows from DIFFERENT filings are duplicates of each other — two equal rows
    of one filing (an order table) are two orders — and an order needs its customer named to be matched."""
    out = {}
    out["orders"] = conn.execute(
        "DELETE FROM orders WHERE sid=? AND value_cr IS NOT NULL AND customer IS NOT NULL AND EXISTS (SELECT 1 FROM orders o "
        "WHERE o.sid=orders.sid AND o.id > orders.id AND o.announced_on=orders.announced_on AND "
        "ROUND(o.value_cr, 1)=ROUND(orders.value_cr, 1) AND o.customer=orders.customer AND "
        "COALESCE(o.event_id, -o.id) != COALESCE(orders.event_id, -orders.id) AND "
        "COALESCE(o.doc_id, -o.id) != COALESCE(orders.doc_id, -orders.id))", (canon,)).rowcount
    out["guidance"] = conn.execute(
        "DELETE FROM guidance WHERE sid=? AND EXISTS (SELECT 1 FROM guidance g WHERE g.sid=guidance.sid AND g.id > guidance.id "
        "AND g.metric IS guidance.metric AND g.period IS guidance.period AND g.low IS guidance.low AND g.high IS guidance.high "
        "AND COALESCE(g.scope, '')=COALESCE(guidance.scope, '') AND g.stated_on IS guidance.stated_on "
        "AND COALESCE(g.doc_id, -g.id) != COALESCE(guidance.doc_id, -guidance.id))", (canon,)).rowcount
    out["commitment_checks"] = conn.execute(
        "DELETE FROM commitment_checks WHERE sid=? AND EXISTS (SELECT 1 FROM commitment_checks c WHERE c.sid=commitment_checks.sid "
        "AND c.id > commitment_checks.id AND c.commitment IS commitment_checks.commitment AND c.checked_in IS commitment_checks.checked_in "
        "AND COALESCE(c.doc_id, -c.id) != COALESCE(commitment_checks.doc_id, -commitment_checks.id))", (canon,)).rowcount
    return {k: v for k, v in out.items() if v}


def tidy(conn: sqlite3.Connection, dup: str, canon: str) -> dict:
    """What a merge leaves to tidy (also run on its own for merges made before it existed)."""
    out = {"events_dropped": _dedupe_events(conn, dup, canon), "json": _rewrite_json_sids(conn, dup, canon)}
    try:
        out.update(_dedupe_rows(conn, canon))
    except sqlite3.OperationalError:
        pass
    return out


def merge(conn: sqlite3.Connection, dup: str, canon: str, reason: str = "") -> dict:
    """Move everything of `dup` to `canon`, then retire `dup` as an alias. Idempotent."""
    ensure(conn)
    d = conn.execute("SELECT * FROM stocks WHERE sid=?", (dup,)).fetchone()
    c = conn.execute("SELECT * FROM stocks WHERE sid=?", (canon,)).fetchone()
    if d is None or c is None or dup == canon:
        return {}
    out: dict = {"dup": dup, "canon": canon, "reason": reason, "moved": {}}
    for table, how in TABLES.items():
        n = _move(conn, table, dup, canon, how)
        if n:
            out["moved"][table] = n
    out["results_merged"] = _merge_results(conn, dup, canon)
    out["tidy"] = tidy(conn, dup, canon)
    # an "exit" recorded only because the holding moved from one sid to the other is not an exit
    conn.execute("DELETE FROM exits WHERE sid=? AND exited_on >= ? "
                 "AND account IN (SELECT account FROM holdings WHERE sid=? AND quantity > 0)",
                 (canon, (d["added_at"] or "0000")[:10], canon))     # since the second identifier appeared
    # the canonical row keeps its identity; flags, folder, research and the current ISIN come from either
    held = conn.execute("SELECT isin FROM holdings WHERE sid=? AND quantity > 0 LIMIT 1", (canon,)).fetchone()
    isin = held["isin"] if held else (c["isin"] or d["isin"])
    conn.execute(
        "UPDATE stocks SET isin=?, bse_code=COALESCE(bse_code, ?), bse_symbol=COALESCE(bse_symbol, ?), "
        "folder=COALESCE(folder, ?), sector=COALESCE(sector, ?), watch_reason=COALESCE(watch_reason, ?), "
        "in_portfolio=MAX(in_portfolio, ?), in_watchlist=MAX(in_watchlist, ?), in_notes=MAX(in_notes, ?), "
        "mcap_cr=COALESCE(mcap_cr, ?), sales_ttm_cr=COALESCE(sales_ttm_cr, ?), updated_at=? WHERE sid=?",
        (isin, d["bse_code"], d["bse_symbol"], d["folder"], d["sector"], d["watch_reason"], d["in_portfolio"],
         d["in_watchlist"], d["in_notes"], d["mcap_cr"], d["sales_ttm_cr"], now_ist().isoformat(timespec="seconds"), canon))
    stamp = now_ist().isoformat(timespec="seconds")
    conn.execute("INSERT OR REPLACE INTO stock_aliases(alias, sid, kind, created_at) VALUES(?,?,?,?)", (dup, canon, "sid", stamp))
    for old in {d["isin"], c["isin"]} - {isin, None, ""}:
        conn.execute("INSERT OR REPLACE INTO stock_aliases(alias, sid, kind, created_at) VALUES(?,?,?,?)",
                     (old, canon, "isin", stamp))
    conn.execute("UPDATE stock_aliases SET sid=? WHERE sid=?", (canon, dup))      # aliases of the alias
    conn.execute("DELETE FROM stocks WHERE sid=?", (dup,))
    # kv keys that carry a sid (per-stock job state): the canonical's state is kept, the duplicate's dropped
    for (k,) in conn.execute("SELECT k FROM kv WHERE k LIKE ? OR k LIKE ?", (f"%:{dup}", f"%:{dup}:%")).fetchall():
        conn.execute("DELETE FROM kv WHERE k=?", (k,))
    return out


def merge_all(conn: sqlite3.Connection, log=print) -> list[dict]:
    done = []
    for dup, canon, why in find_duplicates(conn):
        res = merge(conn, dup, canon, why)
        if res:
            log(f"  merged duplicate stock {dup} → {canon} ({why})")
            done.append(res)
    return done


def canonical(conn: sqlite3.Connection, sid: str | None) -> str | None:
    """A retired sid (or ISIN) → the sid it was merged into; any other sid as it is."""
    if not sid:
        return sid
    try:
        r = conn.execute("SELECT sid FROM stock_aliases WHERE alias=?", (str(sid),)).fetchone()
    except sqlite3.OperationalError:          # table not created yet
        return sid
    return r["sid"] if r else sid


def sid_for_isin(conn: sqlite3.Connection, isin: str | None) -> str | None:
    """The tracked stock for an ISIN: exact, then a recorded alias, then the same issuer (an ISIN changed on a split)."""
    if not isin:
        return None
    r = conn.execute("SELECT sid FROM stocks WHERE isin=?", (isin,)).fetchone()
    if r:
        return r["sid"]
    try:
        r = conn.execute("SELECT sid FROM stock_aliases WHERE alias=? AND kind='isin'", (isin,)).fetchone()
    except sqlite3.OperationalError:
        r = None
    if r:
        return r["sid"]
    iss = issuer(isin)
    if iss and iss not in ambiguous_issuers(conn):
        rows = conn.execute("SELECT sid FROM stocks WHERE substr(isin, 1, 9)=?", (iss,)).fetchall()
        if len(rows) == 1:
            return rows[0]["sid"]
    return None
