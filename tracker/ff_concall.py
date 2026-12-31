"""
Financially Free's Concall Guidance tool (members' matrix at tools.financiallyfree.in/concall) → a benchmark for our own
Concall board.

The purpose is not to copy FF's table. It is to make our own pipeline (extract.py → guidance → concall.py) produce the
same Sales / Margin / Profit table with the same raised / lowered / maintained / new tags by itself, from each new or
updated concall — also for companies and quarters FF has not covered yet. FF's cells are the answer key:
  • numbers: does our cell hold FF's figure (total against total, segments apart)? Each miss gets a cause we can fix
    on our side (quarter lag, metric picked, segment, derived base year, unit, target year, value; for a cell only FF
    has: no transcript read, read but nothing extracted);
  • tags: FF gives no grade, only change tags. Our tag rule (concall.RULE: tolerance, what "new" means after a gap,
    which quarter counts as "before", ₹ Cr → %) is fitted on 75 % of the companies (split by a hash of the symbol,
    quality_validate.split) and scored on the other 25 % against always-"maintained";
  • timing: from the second pull on, whether our cell was there before FF's;
  • re-reads: a capped number of transcripts behind disagreements (training companies only, so the held-out score stays
    clean) are read again with a guidance-only prompt that knows every metric the board shows. FF's answer is never
    given to the model.
FF never fills our cells: the board shows FF beside ours only (agree / differs / FF only, FF's text on hover). FF's
figures are never alert levels. Member data: raw snapshots go to data/tracker/ff/concall/ (git-ignored).

    python -m tracker ff-concall [--fetch | --file DIR | --validate | --adopt | --reread N]
"""
from __future__ import annotations

import copy
import gzip
import json
import re
import sqlite3
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from . import concall as cc
from . import ff_client
from .config import TRACKER_DIR
from .db import kv_get, kv_set
from .ff_client import COOKIES, FF_DIR, UA, LoginNeeded  # noqa: F401  (shared FF access)
from .ff_master import _sid_map
from .util import now_ist

BASE = "https://tools.financiallyfree.in"
MATRIX = "/concall/api/concall-analyses/matrix?quarters=4&period_offset={off}&limit=5000"
SHORTLIST = "/concall/api/shortlist"
RAW_DIR = FF_DIR / "concall"
BACKFILL_OFFSETS = (0, 4, 8)          # FF keeps nine quarters (all_periods): offsets 0, 4 and 8 cover them
EVERY_DAYS = 7
RESULTS_EVERY_DAYS = 3.5              # twice a week while results come out
RESULTS_MONTHS = {1, 2, 4, 5, 7, 8, 10, 11}
RETRY_HOURS = 24
REREAD_CAP = 5                        # transcripts re-read per pull (LLM budget)
EVALS = TRACKER_DIR / "evals"
RULE_FILE = cc.RULE_FILE
PROPOSED = RULE_FILE.with_name("ff_rule-proposed.json")
HISTORY_KV = "ff_concall_validation_history"
FETCH_KV = "ff_concall_fetch"
BUCKET = {"sales_growth": "sales", "margin": "margin", "profit_growth": "profit"}
TAGS = ("raised", "lowered", "maintained", "new")
LABEL = "FF concall analysis"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ff_cc_companies (
  ff_id INTEGER PRIMARY KEY, name TEXT, slug TEXT, url TEXT, sid TEXT, map_by TEXT, market_cap_cr REAL,
  first_seen TEXT, last_seen TEXT);
CREATE TABLE IF NOT EXISTS ff_cc_cells (
  ff_id INTEGER NOT NULL, period TEXT NOT NULL, quarter TEXT, bucket TEXT NOT NULL, idx INTEGER NOT NULL,
  sid TEXT, value TEXT, low REAL, high REAL, kind TEXT, tag TEXT, dir TEXT, scope TEXT, scope_label TEXT, basis TEXT,
  period_text TEXT, derived INTEGER, direction TEXT, model_direction TEXT, basis_q TEXT, detail TEXT, quote TEXT,
  quote_match TEXT, numbers_match INTEGER, call_date TEXT, first_seen TEXT, last_seen TEXT, changed_at TEXT,
  PRIMARY KEY (ff_id, period, bucket, idx));
CREATE INDEX IF NOT EXISTS ff_cc_cells_sid ON ff_cc_cells(sid, quarter);
CREATE TABLE IF NOT EXISTS ff_cc_rereads (
  doc_id INTEGER PRIMARY KEY, sid TEXT, quarter TEXT, reason TEXT, status TEXT, queued_at TEXT, done_at TEXT,
  added INTEGER, error TEXT);
"""


def ensure(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


# ── reading FF's text ───────────────────────────────────────────────────────

_NUM = r"[-−]?\d+(?:\.\d+)?"
_VAL = re.compile(rf"(?P<pre>[^\d\-−]*?)(?P<lo>{_NUM})\s*(?P<u1>%|bps|basis points)?\s*(?:(?:-|–|—|to)\s*(?P<hi>{_NUM}))?\s*"
                  r"(?P<unit>%|bps|basis points)?(?P<rest>.*)$", re.I)
SALES_TAG = {"aum": "AUM", "loan book": "loan book", "advances": "loan book", "credit": "loan book", "loans": "loan book",
             "disbursement": "loan book", "disbursements": "loan book", "volume": "volume", "exports": "exports"}
MARGIN_TAG = {"ebitda": "EBITDA", "pat": "PAT", "pat margin": "PAT", "nim": "NIM", "gross": "gross", "operating": "operating",
              "ebit": "operating", "pbitda": "PBITDA"}
PROFIT_TAG = {"pat": "", "ebitda": "EBITDA", "eps": "EPS", "pbt": "PBT"}
METRIC_OF = {("sales", ""): "revenue_growth", ("sales", "AUM"): "aum_growth", ("sales", "loan book"): "loan_growth",
             ("sales", "volume"): "volume_growth", ("sales", "exports"): "export_revenue_growth",
             ("margin", "EBITDA"): "ebitda_margin", ("margin", "NIM"): "nim", ("margin", "gross"): "gross_margin",
             ("margin", "PAT"): "pat_margin", ("margin", "operating"): "operating_margin", ("margin", "PBITDA"): "pbitda_margin",
             ("profit", ""): "pat_growth", ("profit", "EBITDA"): "ebitda_growth", ("profit", "EPS"): "eps_growth",
             ("profit", "PBT"): "pbt_growth"}


def parse_value(text: str | None, bucket: str, basis: str | None = None) -> dict | None:
    """'16-18%' / '>=30% (EBITDA)' / '~20% (AUM)' / '+300-400 bps (EBITDA)' / '≥≈56.2% p.a.' → low, high, kind
    (pct | bps), dir (ge | le | approx), tag (our tag for the metric), metric. None for 'Not provided' or no number."""
    s = str(text or "").strip()
    if not s or s.lower().startswith("not provided"):
        return None
    s = s.split(";")[0]                               # '40-45% (end FY26); 70-80% (coming years)' → the first
    m = _VAL.search(s)
    if not m:
        return None
    pre = m.group("pre") or ""
    if "+/" in pre or "±" in pre:
        return None                                   # a band around something, not a level
    lo, hi = float(m.group("lo").replace("−", "-")), m.group("hi")
    hi = float(hi.replace("−", "-")) if hi else None
    unit = (m.group("unit") or m.group("u1") or "%").lower()
    kind = "bps" if unit.startswith(("bps", "basis")) else "pct"
    if kind == "bps" and bucket != "margin":
        return None
    p = pre.lower()
    d = ("ge" if re.search(r">|≥|over|above|more than|at least", p) else
         "le" if re.search(r"<|≤|up to|upto|below|sub|less than|under|within", p) else
         "approx" if re.search(r"~|≈|near|almost|about|around|mid", p) else None)
    if hi is not None and hi < lo:
        lo, hi = hi, lo
    rest = (m.group("rest") or "").lower()
    lab = " ".join(re.findall(r"\(([^)]*)\)", rest)) or re.sub(r"p\.?a\.?|[^a-z ]", " ", rest)
    lab = re.sub(r"\s+", " ", lab).strip()
    if bucket == "sales":
        tag = "volume" if basis == "volume" else next((v for k, v in SALES_TAG.items() if re.search(rf"\b{k}\b", lab)), "")
    elif bucket == "margin":
        tag = next((v for k, v in sorted(MARGIN_TAG.items(), key=lambda x: -len(x[0])) if re.search(rf"\b{k}\b", lab)), "type n/a")
    else:
        tag = next((v for k, v in PROFIT_TAG.items() if re.search(rf"\b{k}\b", lab)), "")
    metric = METRIC_OF.get((bucket, tag), "margin" if bucket == "margin" else METRIC_OF[(bucket, "")])
    out = {"low": lo, "high": hi if hi is not None else (None if d == "ge" else lo), "kind": kind, "dir": d if hi is None else None,
           "tag": tag, "metric": metric}
    if d == "le" and hi is None:
        out["low"], out["high"] = None, lo
    return out


def slug_of(url: str | None) -> str | None:
    m = re.search(r"/company/([^/]+)/", url or "")
    return m.group(1).upper() if m else None


def _norm_name(s: str | None) -> str:
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"\b(ltd|limited|the|co|company|corporation|corp|inc|india|industries)\b\.?", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def _name_map(conn) -> dict[str, str]:
    by: dict[str, set] = defaultdict(set)
    for sid, name in conn.execute("SELECT sid, name FROM stocks"):
        if name:
            by[_norm_name(name)].add(sid)
    return {k: next(iter(v)) for k, v in by.items() if len(v) == 1 and k}


# ── pulling and storing ─────────────────────────────────────────────────────

def fetch(offsets=(0,), cookies: Path | None = None) -> dict:
    """Pull the matrix at each offset (and the shortlist); every reply saved raw, gzipped and dated."""
    op = ff_client.opener(cookies)
    out = {"payloads": [], "shortlist": None}
    for off in offsets:
        d = ff_client.get(op, BASE, MATRIX.format(off=off), timeout=240)
        if not isinstance(d, dict) or "companies" not in d:
            raise ValueError(f"matrix offset {off}: unexpected reply")
        ff_client.save_raw("concall", f"matrix-off{off}", d)
        out["payloads"].append(d)
    try:
        s = ff_client.get(op, BASE, SHORTLIST, timeout=60)
        ff_client.save_raw("concall", "shortlist", s)
        out["shortlist"] = len(s) if isinstance(s, (list, dict)) else None
    except LoginNeeded:
        raise
    except Exception:
        pass
    return out


def load_files(folder: Path) -> dict:
    """The newest saved snapshot of each offset in `folder` (matrix-off<N>-<date>.json[.gz])."""
    newest: dict[int, Path] = {}
    for p in sorted(Path(folder).glob("matrix-off*-*.json*")):
        m = re.match(r"matrix-off(\d+)-(\d{4}-\d{2}-\d{2})\.json", p.name)
        if m and (int(m.group(1)) not in newest or p.name > newest[int(m.group(1))].name):
            newest[int(m.group(1))] = p
    pl = []
    for off in sorted(newest):
        b = newest[off].read_bytes()
        pl.append(json.loads(gzip.decompress(b) if newest[off].suffix == ".gz" else b))
    return {"payloads": pl, "shortlist": None}


def _basis_q(text: str | None) -> str | None:
    m = re.search(r"Q([1-4])\s*FY\s*(\d{2})", text or "")
    return f"Q{m.group(1)} FY{m.group(2)}" if m else None


def store(conn: sqlite3.Connection, data: dict) -> dict:
    """Companies (mapped to sids: Screener slug = NSE symbol or BSE code, then the name) and every cell."""
    ensure(conn)
    ts = now_ist().isoformat(timespec="seconds")
    sids, names = _sid_map(conn), _name_map(conn)
    qname: dict[str, str] = {}
    cos: dict[int, dict] = {}
    for d in data["payloads"]:
        for p in (d.get("all_periods") or []) + (d.get("periods") or []):
            qname[str(p["period"])] = p["quarter_name"]
        for c in d.get("companies") or []:
            cos.setdefault(int(c["company_id"]), {"c": c, "quarters": {}})["quarters"].update(c.get("quarters") or {})
    n_cells = mapped = 0
    by_map = Counter()
    for fid, x in cos.items():
        c = x["c"]
        slug = slug_of(c.get("company_url"))
        sid, how = (sids.get(slug), "symbol" if slug and not slug.isdigit() else "bse") if slug and slug in sids else (None, None)
        if sid is None and _norm_name(c.get("company_name")) in names:
            sid, how = names[_norm_name(c.get("company_name"))], "name"
        by_map[how or "unmapped"] += 1
        mapped += sid is not None
        conn.execute(
            "INSERT INTO ff_cc_companies(ff_id, name, slug, url, sid, map_by, market_cap_cr, first_seen, last_seen) "
            "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(ff_id) DO UPDATE SET name=excluded.name, slug=excluded.slug, "
            "url=excluded.url, sid=excluded.sid, map_by=excluded.map_by, market_cap_cr=excluded.market_cap_cr, "
            "last_seen=excluded.last_seen",
            (fid, c.get("company_name"), slug, c.get("company_url"), sid, how, c.get("market_cap_cr"), ts, ts))
        for period, qd in x["quarters"].items():
            q = qname.get(str(period)) or cc.concall_quarter(f"{period}", None)
            items = [(BUCKET[k], 0, qd[k]) for k in BUCKET if isinstance(qd.get(k), dict)]
            nth = Counter()
            for o in qd.get("others") or []:
                b = BUCKET.get(o.get("metric"))
                if b:
                    nth[b] += 1
                    items.append((b, nth[b], o))
            for b, idx, v in items:
                pv = parse_value(v.get("value"), b, v.get("basis"))
                row = (fid, str(period), q, b, idx, sid, v.get("value"), pv and pv["low"], pv and pv["high"],
                       pv and pv["kind"], pv and pv["tag"], pv and pv["dir"], v.get("scope"), v.get("scope_label") or None,
                       v.get("basis"), v.get("period") or None, int(bool(v.get("derived"))), v.get("direction"),
                       v.get("model_direction"), _basis_q(v.get("direction_basis")), (v.get("detail") or "")[:600] or None,
                       (v.get("source_quote") or "")[:800] or None, v.get("quote_match"),
                       None if v.get("numbers_match") is None else int(bool(v.get("numbers_match"))), qd.get("call_date"),
                       ts, ts, ts)
                conn.execute(
                    "INSERT INTO ff_cc_cells(ff_id, period, quarter, bucket, idx, sid, value, low, high, kind, tag, dir, scope, "
                    "scope_label, basis, period_text, derived, direction, model_direction, basis_q, detail, quote, quote_match, "
                    "numbers_match, call_date, first_seen, last_seen, changed_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
                    "ON CONFLICT(ff_id, period, bucket, idx) DO UPDATE SET quarter=excluded.quarter, sid=excluded.sid, "
                    "changed_at=CASE WHEN ff_cc_cells.value IS NOT excluded.value OR ff_cc_cells.direction IS NOT excluded.direction "
                    "THEN excluded.changed_at ELSE ff_cc_cells.changed_at END, "
                    "first_seen=CASE WHEN ff_cc_cells.low IS NULL AND ff_cc_cells.high IS NULL AND (excluded.low IS NOT NULL "
                    "OR excluded.high IS NOT NULL) THEN excluded.first_seen ELSE ff_cc_cells.first_seen END, "
                    "value=excluded.value, low=excluded.low, high=excluded.high, kind=excluded.kind, tag=excluded.tag, "
                    "dir=excluded.dir, scope=excluded.scope, scope_label=excluded.scope_label, basis=excluded.basis, "
                    "period_text=excluded.period_text, derived=excluded.derived, direction=excluded.direction, "
                    "model_direction=excluded.model_direction, basis_q=excluded.basis_q, detail=excluded.detail, "
                    "quote=excluded.quote, quote_match=excluded.quote_match, numbers_match=excluded.numbers_match, "
                    "call_date=excluded.call_date, last_seen=excluded.last_seen", row)
                n_cells += 1
    conn.commit()
    quarters = sorted(set(qname.values()), key=cc.q_num)
    return {"companies": len(cos), "mapped": mapped, "map_by": dict(by_map), "cells": n_cells,
            "quarters": [quarters[0], quarters[-1]] if quarters else [], "shortlist": data.get("shortlist")}


# ── FF's cells as board figures ─────────────────────────────────────────────

def _ff_src(r) -> dict:
    return {"kind": "ff", "rank": 0, "label": LABEL, "link": None, "page": None, "on": (r["first_seen"] or "")[:10] or None}


def _as_figure(r, cid: str) -> dict | None:
    """One ff_cc_cells row as a concall figure (same shape as ours), or None without a number."""
    if r["low"] is None and r["high"] is None:
        return None
    scope = (r["scope_label"] or "segment") if r["scope"] == "segment" else "total"
    metric = METRIC_OF.get((r["bucket"], r["tag"] or "")) or ("margin" if r["bucket"] == "margin" else METRIC_OF[(r["bucket"], "")])
    m = {"metric": metric, "kind": r["kind"], "low": r["low"], "high": r["high"], "dir": r["dir"], "period": r["period_text"], "scope": scope}
    f = cc._figure(cid, r["quarter"], m, _ff_src(r), r["quote"], r["detail"], 1.0)
    if f:
        f["tag"] = r["tag"] or f["tag"]
        f["ff_derived"] = bool(r["derived"])
    return f


# ── FF values we do not use ─────────────────────────────────────────────────
# Checked against our own transcript-verified reading (31 Dec 2026): FF disagrees with us in 19 % of the cells both have,
# but in 42–52 % of these. Such a value is held back: never the cell's value, shown only as "FF's figure not used".
_NOT_ANNUAL = re.compile(r"sequential|q-?o-?q|quarter[- ]on[- ]quarter|next quarter|following quarter|coming quarter", re.I)
_Q_PERIOD = re.compile(r"^\s*(?:[QH][1-4]\b|next (?:one |two |2 |few |couple of )?quarters?\b)", re.I)
DOUBT = {"not_annual": "a quarter's or sequential growth, not the year's guidance",
         "derived": "FF worked the number out itself",
         "number_not_in_quote": "the number is not in FF's own quote",
         "quote_not_found": "FF's quote was not found in the transcript"}


def _num_in_quote(r) -> bool:
    """Every number of FF's value is in FF's quote (a bps change may be quoted in %: 100 bps = 1 %)."""
    q = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", (r["quote"] or "").replace(",", ""))]
    vals = [abs(v) for v in (r["low"], r["high"]) if v is not None]
    alts = (lambda v: (v, v / 100)) if r["kind"] == "bps" else (lambda v: (v,))
    return bool(q and vals) and all(any(abs(a - x) < 1e-6 for x in q for a in alts(v)) for v in vals)


def doubts(r) -> list[str]:
    """Why FF's value for this cell should not be used (empty = use it)."""
    if r["low"] is None and r["high"] is None:
        return []
    out = []
    about = f"{r['detail'] or ''} {r['period_text'] or ''}"
    if r["bucket"] in ("sales", "profit") and (_Q_PERIOD.search(r["period_text"] or "") or _NOT_ANNUAL.search(about)):
        out.append("not_annual")
    if r["derived"]:
        out.append("derived")
    elif r["numbers_match"] == 0 and not _num_in_quote(r):
        out.append("number_not_in_quote")
    if r["quote_match"] == "not_found":
        out.append("quote_not_found")
    return out


def _ff_rows(conn) -> list[sqlite3.Row]:
    ensure(conn)
    return conn.execute("SELECT c.*, k.slug, k.name AS co_name FROM ff_cc_cells c JOIN ff_cc_companies k USING(ff_id) "
                        "WHERE c.quarter IS NOT NULL ORDER BY c.ff_id, c.period, c.bucket, c.idx").fetchall()


# ── agreement between two figures ───────────────────────────────────────────

NUM_TOL = {"pct": 1.0, "bps": 10.0}          # mids this close agree; ₹ Cr: 5 % of FF's mid
CR_TOL = 0.05


def _rng(f: dict) -> tuple[float, float] | None:
    lo, hi = f.get("lo_v", f.get("low")), f.get("hi_v", f.get("high"))
    if lo is None and hi is None:
        return None
    return (lo if lo is not None else float("-inf"), hi if hi is not None else float("inf"))


def agree(a: dict | None, b: dict | None) -> bool:
    """Same unit, and the ranges overlap or the mids differ by 1 pt or less (10 bps; 5 % for ₹ Cr)."""
    if not a or not b or a.get("class") != b.get("class"):
        return False
    ra, rb = _rng(a), _rng(b)
    if ra and rb and ra[0] <= rb[1] and rb[0] <= ra[1]:
        return True
    if a.get("mid") is None or b.get("mid") is None:
        return False
    tol = NUM_TOL.get(a["class"]) if a["class"] in NUM_TOL else abs(b["mid"]) * CR_TOL
    return abs(a["mid"] - b["mid"]) <= tol


def _seg(f: dict) -> bool:
    return bool(f.get("segment"))


# ── the comparison of FF's table with ours ──────────────────────────────────

def _ff_table(conn) -> dict:
    """{'cells': {(sid|ff:id, q, bucket): {'main': fig|None, 'others': [fig], 'row': main row}}, 'cos': {...}}"""
    cells: dict[tuple, dict] = {}
    cos: dict[str, dict] = {}
    for r in _ff_rows(conn):
        cid = r["sid"] or f"ff:{r['ff_id']}"
        cos.setdefault(cid, {"ff_id": r["ff_id"], "slug": r["slug"] or f"ID{r['ff_id']}", "name": r["co_name"], "sid": r["sid"]})
        k = (cid, r["quarter"], r["bucket"])
        x = cells.setdefault(k, {"main": None, "others": [], "row": None, "held": None, "held_fig": None})
        f = _as_figure(r, cid)
        if f:
            cc.finish(f, {}, {**cc.RULE, "derive_cr": False})
        why = doubts(r)
        if r["idx"] == 0:
            x["row"] = r
            if why and f:
                x["held"], x["held_fig"] = why, f      # not part of the answer key
            else:
                x["main"] = f
        elif f and not why:
            x["others"].append(f)
    return {"cells": cells, "cos": cos}


def _our_cells(board: dict) -> dict[tuple, dict]:
    out = {}
    for r in board["rows"]:
        if not r.get("sid"):
            continue
        for q, row in r["cells"].items():
            for b, c in row.items():
                figs = [c] + [o for o in (c.get("others") or []) if o.get("status") != "superseded"]
                out[(r["sid"], q, b)] = {"main": c, "all": figs}
    return out


def _same_scope(figs: list[dict], seg: bool) -> dict | None:
    return next((f for f in figs if _seg(f) == seg), None)


def _lagged(fm: dict, near: list[dict | None], call_date) -> bool:
    """FF's figure sits in our neighbouring quarter, from a filing made around FF's call date for this quarter: we put
    that call in another quarter. (A guidance repeated next quarter is not a lag.)"""
    try:
        cd = date.fromisoformat(str(call_date)[:10]) if call_date else None
    except ValueError:
        cd = None
    if cd is None:
        return False
    for n in near:
        for o in (n or {}).get("all") or []:
            on = (o.get("src") or {}).get("on")
            try:
                d = (date.fromisoformat(on[:10]) - cd).days if on else None
            except ValueError:
                d = None
            if d is not None and -5 <= d <= 30 and agree(fm, o):
                return True
    return False


def classify(ff: dict, ours: dict | None, near: list[dict | None]) -> tuple[str, str | None]:
    """(agree | differs, cause) for a cell both sides have. `near` = our cells one quarter before and after."""
    fm = ff["main"]
    seg = _seg(fm)
    om = _same_scope(ours["all"], seg) or ours["main"]
    if agree(fm, om):
        return "agree", None
    if any(agree(fm, o) for o in ours["all"] if _seg(o) == seg and o is not om) or any(agree(o, om) for o in ff["others"]):
        return "differs", "metric picked"
    if any(agree(fm, o) for o in ours["all"] if _seg(o) != seg):
        return "differs", "segment"
    if _lagged(fm, near, ff["row"]["call_date"]):
        return "differs", "quarter lag"
    if (fm.get("ff_derived") or om.get("derived")) and fm.get("class") in ("pct", "bps"):
        return "differs", "derived base year"
    if fm.get("class") != om.get("class"):
        return "differs", "unit"
    if fm.get("t_fy") and om.get("period") and cc.target(om.get("period"))[0] not in (None, fm.get("t_fy")):
        return "differs", "target year"
    return "differs", "value"


def _docs_by_quarter(conn) -> dict[tuple[str, str], list[sqlite3.Row]]:
    out = defaultdict(list)
    for d in conn.execute("SELECT id, sid, kind, status, period, filed_at FROM documents "
                          "WHERE kind IN ('transcript','presentation','meet') AND status IN ('extracted','prepared')"):
        q = cc.concall_quarter(d["period"], d["filed_at"])
        if q:
            out[(d["sid"], q)].append(d)
    return out


def compare_tables(conn, board: dict, ff: dict, docs: dict) -> list[dict]:
    """One record per (company, quarter, bucket) inside FF's window for every mapped company."""
    ours = _our_cells(board)
    qs = sorted({k[1] for k in ff["cells"]}, key=cc.q_num)
    ffq = {(k[0], k[1]) for k, v in ff["cells"].items() if v["row"] is not None}
    out = []
    for cid, co in ff["cos"].items():
        if not co["sid"]:
            continue
        for q in qs:
            for b in cc.BUCKETS:
                x = ff["cells"].get((cid, q, b))
                o = ours.get((cid, q, b))
                fm = x and x["main"]
                rec = {"sid": cid, "slug": co["slug"], "q": q, "b": b, "ff": bool(fm), "ours": bool(o),
                       "ff_call": (cid, q) in ffq}
                if fm and o:
                    n = cc.q_num(q)
                    near = [ours.get((cid, cc.q_label(n - 1), b)), ours.get((cid, cc.q_label(n + 1), b))]
                    rec["status"], rec["cause"] = classify(x, o, near)
                    rec["ff_tag"], rec["our_tag"] = x["row"]["direction"], o["main"].get("status")
                elif fm:
                    n = cc.q_num(q)
                    near = [ours.get((cid, cc.q_label(n - 1), b)), ours.get((cid, cc.q_label(n + 1), b))]
                    rec["status"] = "ff_only"
                    if _lagged(fm, near, x["row"]["call_date"]):
                        rec["cause"] = "quarter lag"
                    elif docs.get((cid, q)):
                        rec["cause"] = "read, no figure"
                    else:
                        rec["cause"] = "no transcript read"
                elif o:
                    rec["status"] = "ours_only"
                    rec["cause"] = ("FF: value held back" if x and x.get("held") else
                                    "FF: not provided" if (cid, q) in ffq else "FF: no call this quarter")
                else:
                    continue
                if fm:
                    rec["ff_derived"] = bool(fm.get("ff_derived"))
                    rec["ff_seen"] = (x["row"]["first_seen"] or "")[:10]
                    rec["ff_call_date"] = x["row"]["call_date"]
                if o:
                    rec["our_on"] = (o["main"].get("src") or {}).get("on")
                out.append(rec)
    return out


# ── fitting the tag rule ────────────────────────────────────────────────────

GRID = {"tol_pct": [0, 0.25, 0.5, 1, 2], "tol_bps": [0, 5, 25, 50], "cmp": ["mid", "bounds"], "max_gap": [1, 2, 4, 8],
        "before": ["same_key", "same_tag", "prev_main"], "roll_gap": [0, 1, 2, 4, 8]}


def _ff_seq(ff: dict, cids: set) -> tuple[list[dict], dict[tuple, dict]]:
    """FF's main figures of these companies, and FF's tag + 'before' quarter per cell."""
    figs, truth = [], {}
    for (cid, q, b), x in ff["cells"].items():
        if cid not in cids or not x["main"]:
            continue
        f = copy.copy(x["main"])
        figs.append(f)
        r = x["row"]
        if r["direction"] in TAGS:
            truth[(cid, q, b)] = {"tag": r["direction"], "basis_q": r["basis_q"]}
    return figs, truth


def _raw(f: dict) -> dict:
    g = dict(f)
    g["low"], g["high"] = f.get("lo_v", f["low"]), f.get("hi_v", f["high"])
    g["kind"] = f.get("class", f["kind"])
    return g


def tag_score(figs: list[dict], truth: dict, rule: dict) -> dict:
    board = cc.assemble([_raw(f) for f in figs], [], {}, rule)
    hit = n = vs_hit = vs_n = 0
    conf = Counter()
    for (cid, q, b), t in truth.items():
        c = (board.get(cid) or {}).get("cells", {}).get(q, {}).get(b)
        if not c:
            continue
        n += 1
        hit += c["status"] == t["tag"]
        conf[(t["tag"], c["status"])] += 1
        if t["basis_q"] and c.get("vs"):
            vs_n += 1
            vs_hit += c["vs"]["q"] == t["basis_q"]
    return {"n": n, "acc": round(100 * hit / n, 1) if n else None, "before_n": vs_n,
            "before_acc": round(100 * vs_hit / vs_n, 1) if vs_n else None, "confusion": {f"{a}→{b}": k for (a, b), k in conf.most_common()}}


def always_maintained(truth: dict) -> float | None:
    return round(100 * sum(t["tag"] == "maintained" for t in truth.values()) / len(truth), 1) if truth else None


def fit_rule(figs: list[dict], truth: dict, start: dict | None = None, passes: int = 2) -> tuple[dict, list[dict]]:
    """Coordinate descent over GRID from today's rule: each setting in turn, the best value kept (ties keep the current)."""
    rule = {**cc.RULE, **(start or {})}
    best = tag_score(figs, truth, rule)["acc"] or 0
    trail = []
    for _ in range(passes):
        moved = False
        for k, vals in GRID.items():
            for v in vals:
                if v == rule[k]:
                    continue
                cand = {**rule, k: v}
                a = tag_score(figs, truth, cand)["acc"] or 0
                if a > best + 1e-9:
                    best, rule, moved = a, cand, True
                    trail.append({"set": k, "to": v, "train_acc": a})
        if not moved:
            break
    return rule, trail


# ── the validation run ──────────────────────────────────────────────────────

def _split(ff: dict) -> tuple[set, set]:
    from .quality_validate import split
    rows = [(co["slug"], "all") for co in ff["cos"].values()]
    tr, te = split(rows)
    by = {co["slug"]: cid for cid, co in ff["cos"].items()}
    return {by[s] for s in tr}, {by[s] for s in te}


def _cov(recs: list[dict]) -> dict:
    c = Counter(r["status"] for r in recs)
    both = c["agree"] + c["differs"]
    return {"both": both, "agree": c["agree"], "differs": c["differs"], "ff_only": c["ff_only"], "ours_only": c["ours_only"],
            "agree_pct": round(100 * c["agree"] / both, 1) if both else None,
            "reproduced_pct": round(100 * c["agree"] / (both + c["ff_only"]), 1) if both + c["ff_only"] else None}


def _tags_on_ours(recs: list[dict]) -> dict:
    rs = [r for r in recs if r["status"] == "agree" and r.get("ff_tag") in TAGS]
    hit = sum(r["our_tag"] == r["ff_tag"] for r in rs)
    base = sum(r["ff_tag"] == "maintained" for r in rs)
    return {"n": len(rs), "acc": round(100 * hit / len(rs), 1) if rs else None,
            "always_maintained": round(100 * base / len(rs), 1) if rs else None}


def _timing(recs: list[dict], first_pull: str | None) -> dict:
    lag = []
    for r in recs:
        if r["status"] in ("agree", "differs") and r.get("our_on") and r.get("ff_call_date"):
            try:
                lag.append((date.fromisoformat(r["our_on"][:10]) - date.fromisoformat(str(r["ff_call_date"])[:10])).days)
            except ValueError:
                pass
    lead = []
    for r in recs:
        if r["status"] in ("agree", "differs") and first_pull and r.get("ff_seen", "") > first_pull and r.get("our_on"):
            lead.append((date.fromisoformat(r["ff_seen"]) - date.fromisoformat(r["our_on"][:10])).days)
    return {"our_days_after_call_median": statistics.median(lag) if lag else None, "n_lag": len(lag),
            "cells_new_at_ff_since_first_pull": len(lead),
            "we_were_first": sum(1 for x in lead if x > 0), "lead_days_median": statistics.median(lead) if lead else None}


def run_validation(conn: sqlite3.Connection, reread: bool = True) -> dict:
    ensure(conn)
    ff = _ff_table(conn)
    if not ff["cells"]:
        return {"ok": False, "error": "no FF concall cells yet (pull first)"}
    train, test = _split(ff)
    # tags: our rule on FF's own figures — fitted on the 75 %, scored on the 25 %
    f_tr, t_tr = _ff_seq(ff, train)
    f_te, t_te = _ff_seq(ff, test)
    current = cc.active_rule()
    fitted, trail = fit_rule(f_tr, t_tr, current)
    tags = {"train": {"current": tag_score(f_tr, t_tr, current), "fitted": tag_score(f_tr, t_tr, fitted),
                      "always_maintained": always_maintained(t_tr)},
            "test": {"current": tag_score(f_te, t_te, current), "fitted": tag_score(f_te, t_te, fitted),
                     "always_maintained": always_maintained(t_te)},
            "trail": trail}
    # numbers (and tags end to end): our board as it is, and with the fitted rule (₹ Cr → % tried both ways)
    docs = _docs_by_quarter(conn)
    board = cc.build(conn, rule=current)
    recs = compare_tables(conn, board, ff, docs)
    variants = {}
    for dc in (True, False):
        rr = {**fitted, "derive_cr": dc}
        b2 = cc.build(conn, rule=rr)
        r2 = compare_tables(conn, b2, ff, docs)
        variants[dc] = (_cov([r for r in r2 if r["sid"] in train])["agree_pct"] or 0, rr, b2, r2)
    dc = max(variants, key=lambda k: (variants[k][0], k == current["derive_cr"]))
    fitted = variants[dc][1]
    recs_fit = variants[dc][3]
    tr = [r for r in recs if r["sid"] in train]
    te = [r for r in recs if r["sid"] in test]
    causes = {"train": Counter(r["cause"] for r in tr if r.get("cause")), "test": Counter(r["cause"] for r in te if r.get("cause"))}
    fetch_st = kv_get(conn, FETCH_KV) or {}
    hist = kv_get(conn, HISTORY_KV) or []
    first_pull = (hist[0]["first_pull"] if hist and hist[0].get("first_pull") else (fetch_st.get("first_ok_at") or "")[:10]) or None
    followed = {r[0] for r in conn.execute("SELECT sid FROM stocks WHERE in_portfolio=1 OR in_watchlist=1")}
    to_fetch = sorted({(r["sid"], r["q"]) for r in recs if r["status"] == "ff_only" and r["cause"] == "no transcript read"
                       and r["sid"] in followed} - {(r["sid"], r["q"]) for r in recs if r["ours"]},
                      key=lambda x: (x[0], cc.q_num(x[1])))
    unmapped = conn.execute("SELECT name, slug, market_cap_cr FROM ff_cc_companies WHERE sid IS NULL "
                            "ORDER BY market_cap_cr DESC").fetchall()
    held = held_stats(ff, _our_cells(board))
    res = {
        "ok": True, "at": now_ist().isoformat(timespec="seconds"), "first_pull": first_pull, "held": held,
        "companies": len(ff["cos"]), "mapped": sum(1 for c in ff["cos"].values() if c["sid"]),
        "unmapped": len(unmapped), "unmapped_top": [dict(r) for r in unmapped[:40]],
        "split": {"train": len(train), "test": len(test),
                  "train_mapped": sum(1 for c in train if not c.startswith("ff:")), "test_mapped": sum(1 for c in test if not c.startswith("ff:"))},
        "quarters": sorted({k[1] for k in ff["cells"]}, key=cc.q_num),
        "numbers": {"all": _cov(recs), "train": _cov(tr), "test": _cov(te), "test_fitted_rule": _cov([r for r in recs_fit if r["sid"] in test]),
                    "causes": {k: dict(v.most_common()) for k, v in causes.items()},
                    "by_bucket_test": {b: _cov([r for r in te if r["b"] == b]) for b in cc.BUCKETS}},
        "tags": tags,
        "tags_on_ours": {"test_current": _tags_on_ours(te), "test_fitted": _tags_on_ours([r for r in recs_fit if r["sid"] in test]),
                         "train_current": _tags_on_ours(tr)},
        "rule_current": current, "rule_fitted": fitted, "derive_cr_train_agree": {str(k): v[0] for k, v in variants.items()},
        "timing": _timing(recs, first_pull),
        "to_fetch": [{"sid": s, "q": q} for s, q in to_fetch],
        "examples": _examples(te),
    }
    if reread:
        res["rereads_queued"] = queue_rereads(conn, recs, train, docs, followed)
    res["rereads"] = reread_status(conn)
    return res


def held_stats(ff: dict, ours: dict) -> dict:
    """FF values held back, by reason, and how often they and the values we use disagree with our own reading."""
    by = Counter()
    held_n = held_diff = used_n = used_diff = 0
    ex = []
    for (cid, q, b), x in ff["cells"].items():
        o = ours.get((cid, q, b)) if not cid.startswith("ff:") else None
        if x.get("held"):
            for w in x["held"]:
                by[w] += 1
            if o:
                held_n += 1
                om = _same_scope(o["all"], _seg(x["held_fig"])) or o["main"]
                d = not agree(x["held_fig"], om)
                held_diff += d
                if d and len(ex) < 15:
                    ex.append({"sid": cid, "q": q, "b": b, "ff": x["row"]["value"], "ours": om.get("value"),
                               "why": ", ".join(DOUBT[w] for w in x["held"])})
        elif x["main"] and o:
            used_n += 1
            om = _same_scope(o["all"], _seg(x["main"])) or o["main"]
            used_diff += not agree(x["main"], om)
    pct = lambda a, n: round(100 * a / n, 1) if n else None
    return {"cells": sum(1 for x in ff["cells"].values() if x.get("held")), "by_reason": dict(by.most_common()),
            "held_with_ours": held_n, "held_differ_pct": pct(held_diff, held_n),
            "used_with_ours": used_n, "used_differ_pct": pct(used_diff, used_n), "examples": ex}


def _examples(recs: list[dict], n: int = 12) -> list[dict]:
    out, seen = [], Counter()
    for r in recs:
        if r["status"] == "differs" and seen[r["cause"]] < 3:
            seen[r["cause"]] += 1
            out.append({k: r.get(k) for k in ("sid", "q", "b", "cause")})
        if len(out) >= n:
            break
    return out


# ── report, rule file, history ──────────────────────────────────────────────

def _summary(res: dict) -> dict:
    n, t = res["numbers"], res["tags"]
    return {"at": res["at"], "first_pull": res["first_pull"], "mapped": res["mapped"],
            "test_agree_pct": n["test"]["agree_pct"], "test_reproduced_pct": n["test"]["reproduced_pct"],
            "test_both": n["test"]["both"], "test_ff_only": n["test"]["ff_only"],
            "tag_test_current": t["test"]["current"]["acc"], "tag_test_fitted": t["test"]["fitted"]["acc"],
            "tag_test_baseline": t["test"]["always_maintained"], "tag_on_ours_test": res["tags_on_ours"]["test_current"]["acc"]}


def save(conn: sqlite3.Connection, res: dict) -> Path:
    hist = kv_get(conn, HISTORY_KV) or []
    prev = hist[-1] if hist else None
    summ = _summary(res)
    kv_set(conn, HISTORY_KV, (hist + [summ])[-60:])
    _write_rule(res)
    EVALS.mkdir(parents=True, exist_ok=True)
    p = EVALS / f"ff-concall-validation-{res['at'][:10]}.md"
    p.write_text(report(res, prev))
    conn.commit()
    return p


def _write_rule(res: dict) -> None:
    RULE_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        cur = json.loads(RULE_FILE.read_text())
    except (OSError, ValueError):
        cur = None
    body = {"approved": False, "rule": res["rule_fitted"], "fitted_at": res["at"],
            "scores": {"tag_test_fitted": res["tags"]["test"]["fitted"]["acc"], "tag_test_current": res["tags"]["test"]["current"]["acc"],
                       "tag_test_always_maintained": res["tags"]["test"]["always_maintained"],
                       "numbers_test_agree_pct": res["numbers"]["test"]["agree_pct"],
                       "numbers_test_agree_pct_fitted_rule": res["numbers"]["test_fitted_rule"]["agree_pct"]},
            "note": "Proposal fitted on 75% of FF's companies. The board uses it only once approved "
                    "(python -m tracker ff-concall --adopt)."}
    target = PROPOSED if cur and cur.get("approved") else RULE_FILE
    target.write_text(json.dumps(body, indent=1))


def adopt() -> dict:
    src = PROPOSED if PROPOSED.exists() else RULE_FILE
    body = json.loads(src.read_text())
    if RULE_FILE.exists():
        old = json.loads(RULE_FILE.read_text())
        if old.get("approved"):
            RULE_FILE.with_name(f"ff_rule-{now_ist().strftime('%Y%m%d-%H%M')}.json").write_text(json.dumps(old, indent=1))
    body["approved"], body["approved_at"] = True, now_ist().isoformat(timespec="seconds")
    RULE_FILE.write_text(json.dumps(body, indent=1))
    if src == PROPOSED:
        PROPOSED.unlink()
    return {"approved": True, "rule": body["rule"]}


def _pct(v) -> str:
    return "—" if v is None else f"{v:.1f} %"


def _delta(now, before) -> str:
    if now is None or before is None:
        return ""
    d = now - before
    return f" ({'+' if d >= 0 else ''}{d:.1f} pt)"


def report(res: dict, prev: dict | None) -> str:
    n, t, s = res["numbers"], res["tags"], res["split"]
    L = [f"# FF concall validation — {res['at'][:10]}", "",
         "FF's concall matrix is the answer key for our own Concall board. The goal is that our pipeline produces the same "
         "table by itself from each new or updated concall. FF never fills our cells.", "",
         f"- FF companies: {res['companies']} · mapped to our stocks: {res['mapped']} · unmapped: {res['unmapped']}",
         f"- Split by symbol hash: {s['train']} fit / {s['test']} held out ({s['train_mapped']} / {s['test_mapped']} of them ours)",
         f"- Quarters in FF's window: {res['quarters'][0]} … {res['quarters'][-1]}" if res["quarters"] else "", ""]
    L += ["## Change since the last report", ""]
    if prev:
        now = _summary(res)
        for k, lab in (("test_agree_pct", "held-out number agreement"), ("test_reproduced_pct", "held-out share of FF's table we reproduce"),
                       ("tag_test_current", "held-out tag accuracy, rule in use"), ("tag_test_fitted", "held-out tag accuracy, fitted rule"),
                       ("tag_on_ours_test", "held-out tag accuracy on our own figures")):
            L.append(f"- {lab}: {_pct(now[k])}{_delta(now[k], prev.get(k))} (was {_pct(prev.get(k))} on {prev['at'][:10]})")
    else:
        L.append("- First report: this is the baseline.")
    L += ["", "## Numbers: does our cell hold FF's figure?", "",
          "Total against total, segments apart. Agree = same unit and the ranges overlap, or the mids differ by ≤ 1 pt "
          "(≤ 10 bps for a bps change, ≤ 5 % for ₹ Cr).", "",
          "| set | both have it | agree | differs | FF only | ours only | agree % of both | share of FF's table reproduced |",
          "|---|---|---|---|---|---|---|---|"]
    for k, lab in (("train", "fit 75 %"), ("test", "**held out 25 %**"), ("test_fitted_rule", "held out, fitted rule"), ("all", "all")):
        c = n[k]
        L.append(f"| {lab} | {c['both']} | {c['agree']} | {c['differs']} | {c['ff_only']} | {c['ours_only']} | "
                 f"{_pct(c['agree_pct'])} | {_pct(c['reproduced_pct'])} |")
    L += ["", "Held out, by row:", "", "| row | both | agree % | FF only | reproduced |", "|---|---|---|---|---|"]
    for b, c in n["by_bucket_test"].items():
        L.append(f"| {b} | {c['both']} | {_pct(c['agree_pct'])} | {c['ff_only']} | {_pct(c['reproduced_pct'])} |")
    L += ["", "### Why the cells differ (held out; fit set in brackets)", "", "| cause | held out | fit | what to fix on our side |",
          "|---|---|---|---|"]
    fix = {"metric picked": "the board's _pick chose another figure as the cell's main one (or FF did)",
           "segment": "total vs segment scope", "quarter lag": "the figure sits one quarter earlier/later on our board",
           "derived base year": "a derived figure (bps → level, ₹ Cr → %) worked out from a different base",
           "unit": "₹ Cr against %, or bps against a level", "target year": "a different target year picked",
           "value": "the extracted number itself differs", "no transcript read": "fetch / read that quarter's transcript",
           "read, no figure": "the extractor read it but stored no figure for this row (re-read candidate)",
           "FF: not provided": "FF has none: ours only", "FF: no call this quarter": "FF has no analysis for that quarter"}
    allc = set(n["causes"]["test"]) | set(n["causes"]["train"])
    for c in sorted(allc, key=lambda c: -n["causes"]["test"].get(c, 0)):
        L.append(f"| {c} | {n['causes']['test'].get(c, 0)} | ({n['causes']['train'].get(c, 0)}) | {fix.get(c, '')} |")
    h = res.get("held") or {}
    if h:
        L += ["", "## FF values held back (never shown as a cell's value)", "",
              f"- {h['cells']} FF cells held back. Reasons: " + ", ".join(f"{DOUBT.get(k, k)} {v}" for k, v in h["by_reason"].items()),
              f"- Against our own reading: held-back FF values differ from ours in {_pct(h['held_differ_pct'])} of "
              f"{h['held_with_ours']} cells; the FF values we use differ in {_pct(h['used_differ_pct'])} of {h['used_with_ours']}."]
        if h.get("examples"):
            L += ["", "| stock | quarter | row | FF (held back) | ours | why |", "|---|---|---|---|---|---|"]
            L += [f"| {e['sid']} | {e['q']} | {e['b']} | {e['ff']} | {e['ours']} | {e['why']} |" for e in h["examples"]]
    L += ["", "## Tags: raised / lowered / maintained / new", "",
          "Our tag rule applied to FF's own figures (so only the rule is tested, not our extraction), fitted on the 75 % and "
          "scored on the 25 %. 'Before' = how often our rule compared with the same earlier quarter FF did.", "",
          "| set | always 'maintained' | rule in use | fitted rule | 'before' quarter, fitted |", "|---|---|---|---|---|"]
    for k, lab in (("train", "fit 75 %"), ("test", "**held out 25 %**")):
        x = t[k]
        L.append(f"| {lab} (n={x['fitted']['n']}) | {_pct(x['always_maintained'])} | {_pct(x['current']['acc'])} | "
                 f"{_pct(x['fitted']['acc'])} | {_pct(x['fitted']['before_acc'])} |")
    L += ["", f"Rule in use: `{json.dumps(res['rule_current'])}`", "", f"Fitted (proposal): `{json.dumps(res['rule_fitted'])}`", ""]
    if t["trail"]:
        L += ["Steps of the fit: " + "; ".join(f"{x['set']} → {x['to']} ({x['train_acc']} %)" for x in t["trail"]), ""]
    L += [f"₹ Cr → % switch, fit-set number agreement: on {res['derive_cr_train_agree'].get('True')} % · off "
          f"{res['derive_cr_train_agree'].get('False')} %.", "",
          "Held-out confusion (FF → ours, fitted rule): " + ", ".join(f"{k} {v}" for k, v in list(t["test"]["fitted"]["confusion"].items())[:10]), "",
          "End to end (our own figures, cells where the numbers agree, held out): "
          f"rule in use {_pct(res['tags_on_ours']['test_current']['acc'])}, fitted {_pct(res['tags_on_ours']['test_fitted']['acc'])}, "
          f"always 'maintained' {_pct(res['tags_on_ours']['test_current']['always_maintained'])} "
          f"(n={res['tags_on_ours']['test_current']['n']}).", "",
          "The board keeps the rule in use until the proposal is approved: `python -m tracker ff-concall --adopt`.", ""]
    tm = res["timing"]
    L += ["## Timing", "",
          f"- Our figure's filing came a median {tm['our_days_after_call_median']} days after FF's call date (n={tm['n_lag']}).",
          f"- Cells FF added since the first pull: {tm['cells_new_at_ff_since_first_pull']}; we had it first in "
          f"{tm['we_were_first']} (median lead {tm['lead_days_median']} days)." if tm["cells_new_at_ff_since_first_pull"]
          else "- Lead over FF: measured from the second pull on (baseline today).", ""]
    L += ["## Transcripts to fetch", "", "Followed stocks where FF has guidance for a quarter and we have neither a figure nor a "
          f"transcript / presentation: {len(res['to_fetch'])}.", ""]
    by = defaultdict(list)
    for x in res["to_fetch"]:
        by[x["sid"]].append(x["q"])
    L += [", ".join(f"{s} ({', '.join(q)})" for s, q in sorted(by.items()))[:3000] or "none", ""]
    rr = res.get("rereads") or {}
    L += ["## Re-reads (fit-set companies only, at most "
          f"{REREAD_CAP} per pull)", "", f"- Queued this run: {res.get('rereads_queued', 0)} · status so far: {json.dumps(rr)}", ""]
    L += ["## Unmapped FF companies", "", f"{res['unmapped']} FF companies have no row in our stocks table (they show only "
          "with the board's FF-universe toggle). Largest by market cap:", "",
          ", ".join(f"{r['name']} ({r['slug']})" for r in res["unmapped_top"][:40]), ""]
    if res.get("examples"):
        L += ["## Examples of held-out differences", "", "| stock | quarter | row | cause |", "|---|---|---|---|"]
        L += [f"| {e['sid']} | {e['q']} | {e['b']} | {e['cause']} |" for e in res["examples"]]
    return "\n".join(L) + "\n"


# ── re-reads (LLM, capped) ──────────────────────────────────────────────────

def queue_rereads(conn, recs: list[dict], train: set, docs: dict, followed: set, cap: int = REREAD_CAP) -> int:
    """Transcripts behind a disagreement or a missing figure, fit-set followed companies only, newest first."""
    ensure(conn)
    done = {r[0] for r in conn.execute("SELECT doc_id FROM ff_cc_rereads")}
    cand = []
    for r in recs:
        if r["sid"] not in train or r["sid"] not in followed:
            continue
        if not (r["status"] == "differs" and r["cause"] in ("value", "metric picked", "target year")
                or r["status"] == "ff_only" and r["cause"] == "read, no figure"):
            continue
        for d in docs.get((r["sid"], r["q"])) or []:
            if d["kind"] == "transcript" and d["status"] == "extracted" and d["id"] not in done:
                cand.append((cc.q_num(r["q"]), d["id"], r))
    cand.sort(key=lambda x: -x[0])
    n, ts = 0, now_ist().isoformat(timespec="seconds")
    for _, did, r in cand:
        if n >= cap:
            break
        if did in done:
            continue
        conn.execute("INSERT OR IGNORE INTO ff_cc_rereads(doc_id, sid, quarter, reason, status, queued_at) VALUES(?,?,?,?,?,?)",
                     (did, r["sid"], r["q"], f"{r['b']}: {r['status']} ({r['cause']})", "queued", ts))
        done.add(did)
        n += 1
    conn.commit()
    return n


def reread_status(conn) -> dict:
    ensure(conn)
    return {k: v for k, v in conn.execute("SELECT status, COUNT(*) FROM ff_cc_rereads GROUP BY status")}


REREAD_PROMPT = """You read one {kind} of {company} (NSE/BSE id {sid}), filed {filed}.
List every forward-looking GUIDANCE NUMBER management gave, for:
  1. sales: revenue / sales growth, volume growth, AUM growth, loan-book / advances / credit growth, export growth, a ₹ Cr revenue target;
  2. margins: EBITDA, gross, operating, PAT, PBITDA margin or NIM — a level (%) or a change (bps);
  3. profit: PAT / net profit growth, EBITDA growth, EPS growth, PBT growth, a ₹ Cr PAT or EBITDA target.
Company-wide figures and per-segment figures (put the segment's name in scope; "total" only for the whole company).
Only management's own forward numbers: not results already reported, not industry or market figures, not analysts' numbers.

Return JSON: {{"guidance": [{{"metric": one of {metrics},
  "period": "FY27" | "FY26-FY28" | "next 3 years" | "H2 FY27" | "",
  "low": number, "high": number (same as low for a single figure), "unit": "pct" | "bps" | "cr",
  "scope": "total" or the segment's name, "text": "one short line in plain words",
  "quote": "the sentence word for word", "page": page number}}]}}
Write ranges as low/high ("15-18%" → 15, 18). "At least 20%" → low 20, high 20 and say "at least" in text.
An empty list if there is none.

{pages}"""


def reread_one(conn: sqlite3.Connection, settings: dict | None = None) -> dict | None:
    """Re-read the oldest queued transcript with the guidance-only prompt; new figures go into `guidance` (same doc_id,
    quotes checked against the PDF text). One LLM call, on the back-fill budget."""
    from . import extract
    from .config import ROOT, load_settings
    from .documents import file_link, page_texts, relevant_pages
    ensure(conn)
    q = conn.execute("SELECT * FROM ff_cc_rereads WHERE status='queued' ORDER BY queued_at, doc_id LIMIT 1").fetchone()
    if not q:
        return None
    settings = settings or load_settings()
    doc = conn.execute("SELECT * FROM documents WHERE id=?", (q["doc_id"],)).fetchone()
    ts = now_ist().isoformat(timespec="seconds")
    if not doc or not doc["path"] or not (ROOT / doc["path"]).exists():
        conn.execute("UPDATE ff_cc_rereads SET status='skipped', done_at=?, error='no PDF' WHERE doc_id=?", (ts, q["doc_id"]))
        conn.commit()
        return {"doc_id": q["doc_id"], "skipped": "no PDF"}
    cfg = settings["llm"]
    pages = page_texts(ROOT / doc["path"], doc["sha256"])
    hits = {int(k): v for k, v in json.loads(doc["hits"] or "{}").items()}
    keep = relevant_pages(pages, hits, cfg["max_input_tokens"]) or list(range(1, min(len(pages), 12) + 1))
    body = "\n\n".join(f"=== Page {p} ===\n{pages[p - 1].strip()}" for p in keep)
    est_in = min(doc["est_tokens"] or 0, cfg["max_input_tokens"]) + 900
    if not extract.can_spend(conn, settings, est_in, 1500, "backfill"):
        return {"doc_id": q["doc_id"], "deferred": "budget"}
    s = conn.execute("SELECT name FROM stocks WHERE sid=?", (doc["sid"],)).fetchone()
    prompt = REREAD_PROMPT.format(kind=doc["kind"], company=s["name"] if s else doc["sid"], sid=doc["sid"],
                                  filed=(doc["filed_at"] or "")[:10], metrics="|".join(cc.METRICS), pages=body)
    from llm.client import get_model_name
    try:
        data = extract.llm_json(conn, settings, prompt, purpose="backfill", sid=doc["sid"], doc_id=doc["id"],
                                cache_name=f"{doc['sha256']}_{get_model_name(cfg['client'])}_ffreread1", max_tokens=3000)
    except Exception as exc:
        conn.execute("UPDATE ff_cc_rereads SET status='failed', done_at=?, error=? WHERE doc_id=?",
                     (ts, f"{exc.__class__.__name__}: {exc}"[:300], q["doc_id"]))
        conn.commit()
        return {"doc_id": q["doc_id"], "failed": str(exc)[:120]}
    usd = settings["orders"]["usd_inr"]
    have = {(g["metric"], g["period"], g["low"], g["high"], (g["scope"] or "total").lower())
            for g in conn.execute("SELECT metric, period, low, high, scope FROM guidance WHERE doc_id=?", (doc["id"],))}
    added = 0
    url = doc["url"] or file_link(doc["path"])
    for g in (data or {}).get("guidance") or []:
        metric = str(g.get("metric") or "").lower()
        if metric not in cc.METRICS:
            continue
        lo, hi = extract._f(g.get("low")), extract._f(g.get("high"))
        if lo is None and hi is None:
            continue
        quote = str(g.get("quote") or "")[:600]
        pg = extract._f(g.get("page"))
        score, page = extract.verify(quote, int(pg) if pg else None, pages)
        if score and not extract.number_in_quote(lo if lo is not None else hi, quote, usd):
            score = min(score, 0.5)
        period = str(g.get("period") or "")[:20] or None
        scope = extract.guidance_scope(g, quote)
        k = (metric[:30], period, lo, hi if hi is not None else lo, (scope or "total").lower())
        if k in have:
            continue
        have.add(k)
        conn.execute(
            "INSERT INTO guidance(sid, doc_id, stated_on, metric, period, low, high, unit, text, quote, page, verified, url, scope) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (doc["sid"], doc["id"], (doc["filed_at"] or "")[:10], metric[:30], period, lo, hi if hi is not None else lo,
             str(g.get("unit") or "")[:10] or None, str(g.get("text") or "")[:300], quote, page, score, url, scope))
        added += 1
    conn.execute("UPDATE ff_cc_rereads SET status='done', done_at=?, added=?, error=NULL WHERE doc_id=?", (ts, added, q["doc_id"]))
    conn.commit()
    return {"doc_id": q["doc_id"], "sid": doc["sid"], "added": added}


# ── the job ─────────────────────────────────────────────────────────────────

def due(conn, today: date | None = None) -> bool:
    st = kv_get(conn, FETCH_KV) or {}
    last = st.get("ok_at") if st.get("ok") else st.get("tried_at")
    if not last:
        return True
    today = today or now_ist().date()
    every = (RESULTS_EVERY_DAYS if today.month in RESULTS_MONTHS else EVERY_DAYS) * 24
    age_h = (now_ist() - datetime.fromisoformat(last)).total_seconds() / 3600
    return age_h >= (every if st.get("ok") else RETRY_HOURS)


def run(conn: sqlite3.Connection, data: dict | None = None, validate: bool = True) -> dict:
    """Pull (unless `data` is given), store, re-validate. A refused login raises one tracker event a day, nothing else."""
    ensure(conn)
    ts = now_ist().isoformat(timespec="seconds")
    st = kv_get(conn, FETCH_KV) or {}
    first = not conn.execute("SELECT 1 FROM ff_cc_cells LIMIT 1").fetchone()
    try:
        data = data or fetch(BACKFILL_OFFSETS if first else (0,))
    except LoginNeeded as exc:
        kv_set(conn, FETCH_KV, {**st, "ok": False, "tried_at": ts, "error": str(exc)})
        ff_client.login_needed_event(conn, "Concall", exc, source="ff_concall")
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        kv_set(conn, FETCH_KV, {**st, "ok": False, "tried_at": ts, "error": f"{exc.__class__.__name__}: {exc}"})
        return {"ok": False, "error": f"{exc.__class__.__name__}: {exc}"}
    res = store(conn, data)
    kv_set(conn, FETCH_KV, {"ok": True, "ok_at": ts, "tried_at": ts, "first_ok_at": st.get("first_ok_at") or ts, **res})
    conn.commit()
    out = {"ok": True, **res}
    if validate:
        v = run_validation(conn)
        if v.get("ok"):
            out["report"] = str(save(conn, v))
            out["test_agree_pct"] = v["numbers"]["test"]["agree_pct"]
            out["tag_test_fitted"] = v["tags"]["test"]["fitted"]["acc"]
    return out


# ── the board: FF's figure first, ours where FF has none, ours checked against FF ──

def board_figures(conn: sqlite3.Connection, universe: bool = False) -> tuple[list[dict], dict[str, tuple]]:
    """FF's figures as board figures: its cell's figure leads the cell (ff_main, FF's own tag kept), its other figures
    join the cell's other figures. Stocks we have only, or (universe) every FF company. Also {cid: (name, slug)}."""
    figs, names = [], {}
    for r in _ff_rows(conn):
        if not r["sid"] and not universe:
            continue
        cid = r["sid"] or f"ff:{r['ff_id']}"
        names.setdefault(cid, (r["co_name"], r["slug"]))
        f = _as_figure(r, cid)
        if not f or doubts(r):
            continue                     # held back: annotate() shows it as "FF's figure not used"
        f["src"]["rank"] = -1 if r["idx"] == 0 else 0
        f["ff_main"] = r["idx"] == 0
        # FF's figure leads the cell unless it is a segment's figure or a margin of unknown type: then a company-wide /
        # typed figure of ours comes first, and FF's leads only a cell we have nothing better for
        f["ff_lead"] = f["ff_main"] and not f["segment"] and f["tag"] != "type n/a"
        f["ff_status"] = r["direction"]
        f["ff_basis_q"] = r["basis_q"]
        f["ff_text"] = r["value"]
        f["conf"] = None                 # FF's figure: not checked against a PDF by us (the badge would say so)
        f["quote"] = (r["quote"] or "")[:280] or None        # the board shows a line; the full text stays in ff_cc_cells
        f["text"] = (r["detail"] or "")[:240] or None
        figs.append(f)
    return figs, names


def held_cells(conn, universe: bool = False) -> dict[tuple, dict]:
    """{(cid, quarter, bucket): {'ff_text', 'why'}} for FF cell values held back (doubts())."""
    out = {}
    for r in _ff_rows(conn):
        if r["idx"] != 0 or (not r["sid"] and not universe):
            continue
        why = doubts(r)
        if why:
            out[(r["sid"] or f"ff:{r['ff_id']}", r["quarter"], r["bucket"])] = {
                "ff_text": r["value"], "why": "; ".join(DOUBT[w] for w in why)}
    return out


def annotate(conn: sqlite3.Connection, board: dict, ours: dict, universe: bool = False) -> dict:
    """Each cell of the merged board gets `check`: for a cell FF leads, how our own reading of it compares (agree |
    differs | missing — we have no figure) with our figure; for a cell only we have, 'ours_only' (FF has nothing, or
    'ff_blank' when FF looked at that call and gave no figure). `board["ff"]`: counts and the latest held-out report."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='ff_cc_cells'").fetchone():
        board["ff"] = None
        return board
    mine = _our_cells(ours)
    blank = {(r["sid"], r["quarter"], r["bucket"]) for r in conn.execute(
        "SELECT sid, quarter, bucket FROM ff_cc_cells WHERE idx=0 AND sid IS NOT NULL AND low IS NULL AND high IS NULL")}
    held = held_cells(conn, universe)
    marks = Counter()
    for r in board["rows"]:
        key = r.get("sid") or r["id"]
        for (cid, q, b), h in held.items():          # a held-back FF value in a cell we have nothing for: an empty cell
            if cid == key and b not in r["cells"].get(q, {}):
                r["cells"].setdefault(q, {})[b] = {"empty": True, "bucket": b}
        for q, row in r["cells"].items():
            for b, c in row.items():
                if (key, q, b) in held:
                    c["check"] = {"mark": "ff_held", **held[(key, q, b)]}
                    marks["ff_held"] += 1
                    continue
                o = mine.get((key, q, b))
                if (c.get("ff") or {}).get("main"):
                    if o:
                        om = _same_scope(o["all"], bool(c.get("segment"))) or o["main"]
                        c["check"] = {"mark": "agree" if agree(c, om) else "differs",
                                      "ours": {k: om.get(k) for k in ("value", "tag", "period", "status", "segment")},
                                      "src": {k: (om.get("src") or {}).get(k) for k in ("label", "link", "page", "on")}}
                    else:
                        c["check"] = {"mark": "missing"}
                else:
                    ffo = next((x for x in c.get("others") or [] if (x.get("ff") or {}).get("main")), None)
                    if ffo:          # FF's figure is a segment's or a margin of unknown type: ours leads, FF's checked
                        c["check"] = {"mark": "agree" if agree(c, ffo) else "differs", "lead": "ours",
                                      "ff_text": ffo["ff"]["text"],
                                      "why": "FF's figure is a segment's" if ffo.get("segment") else "FF's margin type is unknown"}
                    else:
                        c["check"] = {"mark": "ff_blank" if (key, q, b) in blank else "ours_only"}
                marks[c["check"]["mark"]] += 1
    hist = kv_get(conn, HISTORY_KV) or []
    st = kv_get(conn, FETCH_KV) or {}
    try:
        rule = json.loads(RULE_FILE.read_text())
    except (OSError, ValueError):
        rule = None
    board["ff"] = {"pulled_at": st.get("ok_at"), "marks": dict(marks), "last_report": hist[-1] if hist else None,
                   "rule_approved": bool(rule and rule.get("approved")), "label": LABEL}
    return board


def fingerprint(conn) -> tuple:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='ff_cc_cells'").fetchone():
        return ()
    try:
        mt = RULE_FILE.stat().st_mtime
    except OSError:
        mt = 0
    return (tuple(conn.execute("SELECT MAX(last_seen), COUNT(*) FROM ff_cc_cells").fetchone()), mt)
