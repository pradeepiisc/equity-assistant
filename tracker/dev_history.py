"""
Two-year history of NSE company developments, for the development back-test (tracker/dev_backtest.py).

Fetched from NSE (Jan 2024 → today), main board and SME, into its own SQLite file data/tracker/dev_history.db —
the tracker database is never touched:

  ann    corporate announcements      api/corporate-announcements?index=equities|sme   (1-day / 3-day ranges)
  pit    insider trading (PIT)        api/corporates-pit?index=equities|sme            (7-day ranges; index= is
                                      ignored, and as of Dec 2026 the endpoint returns nothing after late Apr 2026)
  sast   SAST Reg 29 disclosures      api/corporate-sast-reg29?index=equities          (7-day ranges)
  deals  bulk + block deals           api/historicalOR/bulk-block-short-deals?…&csv=true (monthly; the JSON reply
                                      stops at 70 rows, the CSV is complete)

Every range fetched is logged in fetch_log, so a run can be stopped and resumed; ranges ending in the last few days
are fetched again. Then classify() rebuilds the `events` table with plain rules (no LLM):

  promoter_buy / promoter_sell    PIT, Promoter / Promoter Group, market purchase / sale, value ≥ ₹25 lakh
  pref_promoter / pref_others / pref_unspecified   preferential issue or warrants, split by who gets them
  qip / rights / fund_raise_other
  order_win                        "Bagging/Receiving of orders/contracts" / "Awarding of order(s)", or an
                                   Updates / Press Release saying an order or contract was bagged / received
                                   (tax, court and regulator orders left out)
  investor_bulk_buy                non-prop, non-promoter client's net bulk/block buy ≥ 0.5% of equity
                                   (share count from PIT / SAST holdings), else ≥ ₹5 Cr when no share count;
                                   broking desks / SME market makers and clients who sold the stock in the
                                   prior 10 days are left out
  business_update                  monthly business updates; Updates / Press Release on sales, production, volume …
  acquisition                      the company acquiring (SAST / takeover filings left out)

    python -m tracker.dev_history fetch        # resumable; ~1 request a second
    python -m tracker.dev_history classify
    python -m tracker.dev_history status
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

from .config import TRACKER_DIR, USER_AGENT
from .deals import PROP
from .util import Http, norm_name, to_float

DB = TRACKER_DIR / "dev_history.db"
START = date(2024, 1, 1)
NSE_HOME = "https://www.nseindia.com/"
NSE_API = "https://www.nseindia.com/api/"
REFETCH_DAYS = 4          # ranges ending this close to today are fetched again
PROMOTER_BUY_MIN = 25e5   # ₹25 lakh
BULK_MIN_PCT = 0.5        # % of equity
BULK_MIN_VALUE = 5e7      # ₹5 Cr when the share count is not known

SCHEMA = """
CREATE TABLE IF NOT EXISTS fetch_log(source TEXT, idx TEXT, from_d TEXT, to_d TEXT, n INTEGER, status TEXT, at TEXT,
  PRIMARY KEY(source, idx, from_d, to_d));
CREATE TABLE IF NOT EXISTS ann(seq_id TEXT, idx TEXT, symbol TEXT, company TEXT, isin TEXT, industry TEXT,
  subject TEXT, text TEXT, att_url TEXT, an_dt TEXT, diss_ts TEXT, PRIMARY KEY(idx, seq_id));
CREATE INDEX IF NOT EXISTS ann_sym ON ann(symbol, diss_ts);
CREATE TABLE IF NOT EXISTS pit(id TEXT PRIMARY KEY, idx TEXT, symbol TEXT, company TEXT, person TEXT, category TEXT,
  txn TEXT, mode TEXT, sec_type TEXT, qty REAL, value REAL, bef_no REAL, bef_pct REAL, aft_no REAL, aft_pct REAL,
  from_dt TEXT, to_dt TEXT, intim_dt TEXT, diss_ts TEXT, raw TEXT);
CREATE INDEX IF NOT EXISTS pit_sym ON pit(symbol, diss_ts);
CREATE TABLE IF NOT EXISTS sast(id TEXT PRIMARY KEY, symbol TEXT, company TEXT, acquirer TEXT, promoter_type TEXT,
  acq_sale TEXT, mode TEXT, reg TEXT, shares_acq REAL, shares_sale REAL, shares_after REAL, pct_after REAL,
  period TEXT, ts TEXT, raw TEXT);
CREATE TABLE IF NOT EXISTS deals(id TEXT PRIMARY KEY, kind TEXT, d TEXT, symbol TEXT, name TEXT, client TEXT,
  side TEXT, qty REAL, price REAL, remarks TEXT);
CREATE INDEX IF NOT EXISTS deals_sym ON deals(symbol, d);
CREATE TABLE IF NOT EXISTS events(type TEXT, symbol TEXT, ts TEXT, source TEXT, ref TEXT, value REAL, pct REAL,
  detail TEXT);
CREATE INDEX IF NOT EXISTS events_t ON events(type, symbol, ts);
"""


def connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


# ── NSE session ─────────────────────────────────────────────────────────────

class Nse:
    """Cookie session as in tracker/live.py `_nse`: the home page first, then the API with a Referer."""

    def __init__(self):
        self.http = Http(USER_AGENT, min_interval=1.1, timeout=60)
        self.live = False

    def _warm(self) -> None:
        self.http.get(NSE_HOME)
        self.live = True

    def get(self, path: str, referer: str = NSE_HOME, tries: int = 4):
        err = "no reply"
        for k in range(tries):
            if not self.live:
                try:
                    self._warm()
                except Exception:
                    time.sleep(5 * (k + 1))
                    continue
            try:
                r = self.http.get(NSE_API + path, headers={"Referer": referer,
                                                          "Accept": "application/json, text/plain, */*"})
            except Exception as e:  # network
                err = str(e)
                time.sleep(5 * (k + 1))
                continue
            if r.status_code == 200:
                return r
            err = f"HTTP {r.status_code}"
            if r.status_code in (401, 403):
                self.live = False          # cookies gone stale: warm the session again
            time.sleep(4 * (k + 1) ** 2)
        raise RuntimeError(f"{path.split('?')[0]}: {err}")

    def json(self, path: str):
        r = self.get(path)
        try:
            j = r.json()
        except ValueError:
            raise RuntimeError(f"{path.split('?')[0]}: not JSON")
        return j.get("data", []) if isinstance(j, dict) else (j or [])


# ── parsing ─────────────────────────────────────────────────────────────────

def _ts(s: str | None) -> str | None:
    """'03-Jan-2024 23:45:43' / '05-Jan-2024 18:38' / '05-Jan-2024' → ISO."""
    if not s:
        return None
    s = s.strip()
    for f in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d-%b-%Y"):
        try:
            return datetime.strptime(s.title(), f).isoformat(sep=" ")
        except ValueError:
            pass
    return None


def _hid(row) -> str:
    return hashlib.sha1(json.dumps(row, sort_keys=True, default=str).encode()).hexdigest()[:20]


def _store_ann(conn, idx: str, rows: list[dict]) -> int:
    n = 0
    for r in rows:
        if not r.get("seq_id"):
            continue
        conn.execute("INSERT OR REPLACE INTO ann VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     (str(r["seq_id"]), idx, (r.get("symbol") or "").upper(), r.get("sm_name"), r.get("sm_isin"),
                      r.get("smIndustry"), r.get("desc"), r.get("attchmntText"), r.get("attchmntFile"),
                      _ts(r.get("an_dt")), _ts(r.get("exchdisstime")) or _ts(r.get("an_dt"))))
        n += 1
    return n


def _store_pit(conn, idx: str, rows: list[dict]) -> int:
    for r in rows:
        conn.execute("INSERT OR REPLACE INTO pit VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (_hid(r), idx, (r.get("symbol") or "").upper(), r.get("company"), r.get("acqName"),
                      r.get("personCategory"), r.get("tdpTransactionType"), r.get("acqMode"), r.get("secType"),
                      to_float(r.get("secAcq")), to_float(r.get("secVal")), to_float(r.get("befAcqSharesNo")),
                      to_float(r.get("befAcqSharesPer")), to_float(r.get("afterAcqSharesNo")),
                      to_float(r.get("afterAcqSharesPer")), r.get("acqfromDt"), r.get("acqtoDt"), r.get("intimDt"),
                      _ts(r.get("date")), json.dumps(r)))
    return len(rows)


def _store_sast(conn, rows: list[dict]) -> int:
    for r in rows:
        conn.execute("INSERT OR REPLACE INTO sast VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (_hid(r), (r.get("symbol") or "").upper(), r.get("company"), r.get("acquirerName"),
                      r.get("promoterType"), r.get("acqSaleType"), r.get("acquisitionMode"), r.get("regType"),
                      to_float(r.get("noOfShareAcq")), to_float(r.get("noOfShareSale")),
                      to_float(r.get("noOfShareAft")), to_float(r.get("totAftShare")), r.get("acquirerDate"),
                      _ts(r.get("timestamp")) or _ts((r.get("sysTime") or "")), json.dumps(r)))
    return len(rows)


def _store_deals(conn, kind: str, text: str) -> int:
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿"))))
    if not rows:
        return 0
    head = [h.strip().lower() for h in rows[0]]
    if not head or not head[0].startswith("date"):
        raise RuntimeError("deals CSV: unexpected header")
    n = 0
    for r in rows[1:]:
        if len(r) < 7:
            continue
        try:
            d = datetime.strptime(r[0].strip().title(), "%d-%b-%Y").date().isoformat()
        except ValueError:
            continue
        rec = (kind, d, r[1].strip().upper(), r[2].strip(), r[3].strip().upper(), r[4].strip().upper(),
               to_float(r[5]), to_float(r[6]), r[7].strip() if len(r) > 7 else "")
        conn.execute("INSERT OR REPLACE INTO deals VALUES(?,?,?,?,?,?,?,?,?,?)", (_hid(list(rec)), *rec))
        n += 1
    return n


# ── fetching ────────────────────────────────────────────────────────────────

def _ranges(step_days: int, end: date):
    a = START
    while a <= end:
        b = min(a + timedelta(days=step_days - 1), end)
        yield a, b
        a = b + timedelta(days=1)


def _months(end: date):
    a = START
    while a <= end:
        nxt = (a.replace(day=28) + timedelta(days=4)).replace(day=1)
        yield a, min(nxt - timedelta(days=1), end)
        a = nxt


def _dmy(d: date) -> str:
    return d.strftime("%d-%m-%Y")


def _done(conn, source, idx, a, b, today) -> bool:
    if (today - b).days < REFETCH_DAYS:
        return False
    r = conn.execute("SELECT status FROM fetch_log WHERE source=? AND idx=? AND from_d=? AND to_d=?",
                     (source, idx, a.isoformat(), b.isoformat())).fetchone()
    return bool(r and r["status"] == "ok")


def _log(conn, source, idx, a, b, n, status) -> None:
    conn.execute("INSERT OR REPLACE INTO fetch_log VALUES(?,?,?,?,?,?,?)",
                 (source, idx, a.isoformat(), b.isoformat(), n, status, datetime.now().isoformat(timespec="seconds")))
    conn.commit()


def fetch(sources: list[str] | None = None, end: date | None = None) -> dict:
    end = end or date.today()
    conn = connect()
    nse = Nse()
    jobs = []
    for idx, step in (("equities", 1), ("sme", 3)):
        jobs.append(("ann", idx, list(_ranges(step, end))))
    for idx in ("equities", "sme"):
        jobs.append(("pit", idx, list(_ranges(7, end))))
    jobs.append(("sast", "equities", list(_ranges(7, end))))
    for kind in ("bulk", "block"):
        jobs.append(("deals", kind, list(_months(end))))
    summary = {}
    for source, idx, rngs in jobs:
        if sources and source not in sources:
            continue
        got = fails = streak = 0
        for i, (a, b) in enumerate(rngs):
            if _done(conn, source, idx, a, b, end):
                continue
            try:
                if source == "ann":
                    n = _store_ann(conn, idx, nse.json(
                        f"corporate-announcements?index={idx}&from_date={_dmy(a)}&to_date={_dmy(b)}"))
                elif source == "pit":
                    n = _store_pit(conn, idx, nse.json(
                        f"corporates-pit?index={idx}&from_date={_dmy(a)}&to_date={_dmy(b)}"))
                elif source == "sast":
                    n = _store_sast(conn, nse.json(
                        f"corporate-sast-reg29?index={idx}&from_date={_dmy(a)}&to_date={_dmy(b)}"))
                else:
                    r = nse.get(f"historicalOR/bulk-block-short-deals?optionType={idx}_deals&from={_dmy(a)}"
                                f"&to={_dmy(b)}&csv=true",
                                referer="https://www.nseindia.com/report-detail/display-bulk-and-block-deals")
                    n = _store_deals(conn, idx, r.text)
                _log(conn, source, idx, a, b, n, "ok")
                got += n
                streak = 0
            except Exception as e:  # noqa: BLE001 — note it and carry on
                _log(conn, source, idx, a, b, 0, f"err: {str(e)[:120]}")
                fails += 1
                streak += 1
                print(f"  {source}/{idx} {a}–{b}: {e}", flush=True)
                if streak >= 8:
                    print(f"  {source}/{idx}: 8 failures in a row — skipping the rest", flush=True)
                    break
            if i % 60 == 0:
                print(f"{source}/{idx} through {b}: {got:,} rows", flush=True)
        summary[f"{source}/{idx}"] = {"rows": got, "failed_ranges": fails}
        print(f"done {source}/{idx}: {got:,} rows, {fails} failed ranges", flush=True)
    conn.close()
    return summary


# ── classification ──────────────────────────────────────────────────────────

PREF = re.compile(r"preferential|warrant", re.I)
PREF_PROM = re.compile(r"\bpromoter", re.I)
PREF_OTHERS = re.compile(r"non\s*-?\s*promoter|public category|strategic investor|investors? other than", re.I)
QIP = re.compile(r"\bQIP\b|qualified institution", re.I)
RIGHTS = re.compile(r"rights issue|rights entitlement|issue on (a )?rights basis", re.I)
FUND = re.compile(r"fund[- ]?rais|raising of funds|raise funds|issue of securities|further issue", re.I)
DEBT = re.compile(r"debenture|\bNCDs?\b|commercial paper|bonds?\b", re.I)
ORDER = re.compile(r"bagging/receiving of orders|awarding of order", re.I)
ORDER_TEXT = re.compile(r"\b(bag|bags|bagged|bagging|receiv\w*|secur\w*|win|wins|won|award\w*)\b.{0,60}"
                        r"\b(orders?|contracts?|LoA|letter of award|letter of intent|work order|purchase order)\b|"
                        r"\b(new |fresh )?orders? (worth|valued|of rs|of inr|received|win)", re.I)
ORDER_EXCL = re.compile(r"tax|demand|assessment|penalt|GST|court|tribunal|NCLT|SEBI|regulator|show cause|"
                        r"arbitra|adjudicat|appellate|commissioner|notice", re.I)
FOLLOWUP = re.compile(r"monitoring agency|utili[sz]ation|deviation|variation|conversion of (convertible )?warrants|"
                      r"on conversion|ESOP|ESOS|employee stock|listing approval|trading approval", re.I)
RESULTS = re.compile(r"financial results|EBITDA|\bPAT\b|net profit|profit after tax|results for", re.I)
BIZ_SUBJ = re.compile(r"^(updates|general updates|press release)$", re.I)
BIZ_TEXT = re.compile(r"\bsales\b|production|volumes?\b|market share|business update|operational update|"
                      r"dispatch|despatch|deliveries", re.I)
ACQ_SUBJ = re.compile(r"^acquisition", re.I)
ACQ_EXCL = re.compile(r"SAST|takeover|regulation 29|reg\.? ?29|regulation 31|open offer", re.I)
PROMOTER_CAT = re.compile(r"^promoter", re.I)
MKT_BUY = re.compile(r"market purchase", re.I)
MKT_SELL = re.compile(r"market sale", re.I)
BROKER = re.compile(r"SECURITIES|STOCK ?BROK|SHARE AND STOCK|SHARES AND STOCK|BROKING|COMMODIT|CAPITAL MARKETS? "
                    r"SERVICES|FINSTOCK|STOCK ADVISORS|MARKET MAKER", re.I)   # SME market makers, broking desks
BOILER = re.compile(r"spurt in volume|price movement|clarification|trading window|newspaper", re.I)


def _ann_type(subject: str, text: str) -> str | None:
    s, t = subject or "", text or ""
    st = f"{s} {t}"
    if BOILER.search(s):
        return None
    if ORDER.search(s) or (BIZ_SUBJ.match(s.strip()) and ORDER_TEXT.search(t) and not ORDER_EXCL.search(t)):
        return "order_win"
    if FOLLOWUP.search(st):
        return None             # follow-ups of a raise already announced, or employee options
    if s.strip().lower() == "rights issue" or RIGHTS.search(st):
        return "rights"
    if QIP.search(st):
        return "qip"
    if PREF.search(st) and not DEBT.search(t):
        if PREF_OTHERS.search(st) and not re.search(r"promoter(s)? and non[- ]?promoter", st, re.I):
            return "pref_others"
        if PREF_PROM.search(st):
            return "pref_promoter"
        return "pref_unspecified"
    if FUND.search(st) and not DEBT.search(st):
        return "fund_raise_other"
    if s.strip().lower() == "monthly business updates":
        return "business_update"
    if BIZ_SUBJ.match(s.strip()) and BIZ_TEXT.search(t) and not RESULTS.search(t):
        return "business_update"
    if ACQ_SUBJ.match(s.strip()) and not ACQ_EXCL.search(st):
        return "acquisition"
    return None


def _share_counts(conn) -> dict[str, list[tuple[str, float]]]:
    """symbol → [(date, shares outstanding)] derived from PIT and SAST holdings (shares ÷ % held)."""
    out: dict[str, list] = {}
    for r in conn.execute("SELECT symbol, substr(diss_ts,1,10) d, aft_no, aft_pct, bef_no, bef_pct FROM pit "
                          "WHERE sec_type LIKE 'Equity%'"):
        for no, pct in ((r["aft_no"], r["aft_pct"]), (r["bef_no"], r["bef_pct"])):
            if no and pct and pct >= 0.05 and no >= 1000:
                out.setdefault(r["symbol"], []).append((r["d"], no / pct * 100))
                break
    for r in conn.execute("SELECT symbol, substr(ts,1,10) d, shares_after, pct_after FROM sast"):
        if r["shares_after"] and r["pct_after"] and r["pct_after"] >= 0.05:
            out.setdefault(r["symbol"], []).append((r["d"], r["shares_after"] / r["pct_after"] * 100))
    for v in out.values():
        v.sort()
    return out


def _nearest(lst: list[tuple[str, float]], d: str) -> float | None:
    """The median of the five estimates nearest in time (a single filing can carry a typo)."""
    if not lst:
        return None
    dd = date.fromisoformat(d)
    near = sorted(lst, key=lambda x: abs((date.fromisoformat(x[0]) - dd).days))[:5]
    vals = sorted(v for _, v in near)
    return vals[len(vals) // 2]


def classify() -> dict:
    conn = connect()
    conn.execute("DELETE FROM events")
    ev: list[tuple] = []

    # announcements
    for r in conn.execute("SELECT seq_id, symbol, subject, text, diss_ts FROM ann WHERE diss_ts IS NOT NULL"):
        t = _ann_type(r["subject"], r["text"])
        if t:
            ev.append((t, r["symbol"], r["diss_ts"], "ann", r["seq_id"], None, None,
                       f"{r['subject']}: {(r['text'] or '')[:160]}"))

    # promoter trades (PIT): summed per symbol, side and disclosure day
    agg: dict[tuple, dict] = {}
    for r in conn.execute("SELECT * FROM pit WHERE diss_ts IS NOT NULL AND sec_type LIKE 'Equity%'"):
        if not PROMOTER_CAT.search(r["category"] or ""):
            continue
        mode, txn = r["mode"] or "", (r["txn"] or "").lower()
        if MKT_BUY.search(mode) and txn.startswith("buy"):
            side = "promoter_buy"
        elif MKT_SELL.search(mode) and txn.startswith("sell"):
            side = "promoter_sell"
        else:
            continue
        k = (side, r["symbol"], r["diss_ts"][:10])
        a = agg.setdefault(k, {"value": 0.0, "ts": r["diss_ts"], "who": set(), "id": r["id"]})
        a["value"] += r["value"] or 0
        a["ts"] = min(a["ts"], r["diss_ts"])
        a["who"].add(r["person"])
    for (side, sym, _), a in agg.items():
        if a["value"] >= PROMOTER_BUY_MIN:
            ev.append((side, sym, a["ts"], "pit", a["id"], a["value"], None, ", ".join(sorted(a["who"]))[:160]))

    # notable-investor bulk / block buys
    promoters: dict[str, set[str]] = {}
    for r in conn.execute("SELECT symbol, person FROM pit WHERE category LIKE 'Promoter%'"):
        promoters.setdefault(r["symbol"], set()).add(norm_name(r["person"] or ""))
    for r in conn.execute("SELECT symbol, acquirer FROM sast WHERE promoter_type='Y'"):
        promoters.setdefault(r["symbol"], set()).add(norm_name(r["acquirer"] or ""))
    shares = _share_counts(conn)
    net: dict[tuple, dict] = {}
    for r in conn.execute("SELECT * FROM deals"):
        if not r["qty"] or not r["price"] or PROP.search(r["client"] or "") or BROKER.search(r["client"] or ""):
            continue
        k = (r["symbol"], r["d"], r["client"])
        a = net.setdefault(k, {"qty": 0.0, "value": 0.0, "id": r["id"], "kinds": set()})
        sgn = 1 if r["side"].startswith("B") else -1
        a["qty"] += sgn * r["qty"]
        a["value"] += sgn * r["qty"] * r["price"]
        a["kinds"].add(r["kind"])
    sells: dict[tuple, list[str]] = {}
    for (sym, d, client), a in net.items():
        if a["qty"] < 0:
            sells.setdefault((sym, client), []).append(d)
    for (sym, d, client), a in net.items():
        if a["qty"] <= 0:
            continue
        d0 = (date.fromisoformat(d) - timedelta(days=10)).isoformat()
        if any(d0 <= x < d for x in sells.get((sym, client), ())):
            continue            # sold the same stock in the 10 days before: a trader churning, not an investor
        cn = norm_name(client)
        if cn and any(cn == p or (len(cn) > 8 and (cn in p or p in cn)) for p in promoters.get(sym, ()) if p):
            continue
        so = _nearest(shares.get(sym, []), d)
        pct = a["qty"] / so * 100 if so else None
        if (pct is not None and pct >= BULK_MIN_PCT) or (pct is None and a["value"] >= BULK_MIN_VALUE):
            ev.append(("investor_bulk_buy", sym, f"{d} 18:00:00", "deals", a["id"], a["value"],
                       round(pct, 3) if pct is not None else None, f"{client} ({'/'.join(sorted(a['kinds']))})"))

    conn.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?,?)", ev)
    conn.commit()
    counts = dict(conn.execute("SELECT type, COUNT(*) FROM events GROUP BY type ORDER BY 2 DESC").fetchall())
    conn.close()
    print(json.dumps(counts, indent=1))
    return counts


def status() -> dict:
    conn = connect()
    out = {}
    for t, q in (("ann", "SELECT idx, COUNT(*), MIN(diss_ts), MAX(diss_ts) FROM ann GROUP BY idx"),
                 ("pit", "SELECT idx, COUNT(*), MIN(diss_ts), MAX(diss_ts) FROM pit GROUP BY idx"),
                 ("sast", "SELECT 'equities', COUNT(*), MIN(ts), MAX(ts) FROM sast"),
                 ("deals", "SELECT kind, COUNT(*), MIN(d), MAX(d) FROM deals GROUP BY kind")):
        for r in conn.execute(q):
            out[f"{t}/{r[0]}"] = {"rows": r[1], "from": r[2], "to": r[3]}
    out["failed_ranges"] = [dict(r) for r in conn.execute(
        "SELECT source, idx, from_d, to_d, status FROM fetch_log WHERE status != 'ok'")]
    out["events"] = dict(conn.execute("SELECT type, COUNT(*) FROM events GROUP BY type").fetchall())
    conn.close()
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "fetch":
        print(json.dumps(fetch(sys.argv[2:] or None), indent=1))
    elif cmd == "classify":
        classify()
    else:
        print(json.dumps(status(), indent=1, default=str))
