"""
How close is our own order-book and order pipeline to FF's Order Tracking? (`python -m tracker ff-orders --validate`,
and after every weekly pull.) FF gives no label or score here: its figures are another reading of the same filings,
so this is agreement, not accuracy against a truth — every disagreement is triaged against the filing's text.

  split     FF's companies 75 / 25 by a hash of the symbol (quality_validate.split, stratified by FF's verified flag)
  part 1    on the 75 %: FF's definitions — how its as-of tag lines up with ours (stated date / quarter end / our
            filing date), total vs segment, which revenue its book ÷ revenue uses, its growth windows — and the
            matching rule we use for scoring
  part 2    on the 25 %: share of FF figures we match within 2 % and 5 %, growth and book ÷ revenue agreement
  same doc  FF's figure vs our read of the very filing FF cites (the re-reads, ff_orders.reread)
  triage    every figure that differs by more than the tolerance: FF's value and ours searched in our cached text of
            that filing → ours-wrong / FF-wrong / different-definition / unresolved (table ff_ot_checks)
  orders    FF's orders vs ours: the same filing read twice, and how many FF orders our own feed found
  parity    how much of FF's dashboard our own pipeline reproduces (the road to dropping the membership)

Report: data/tracker/evals/ff-orders-validation-<date>.md (with the change since the last one; kv
ff_orders_validation_history).
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from . import ff_orders
from .config import TRACKER_DIR
from .util import now_ist

TOL = 5.0                 # % — 'differs' (the user's choice, 31 Dec 2026); the report scores 2 % and 5 %
DATE_TOL = 10             # days between FF's as-of and ours
ORDER_DAYS = 3            # days between FF's announcement date and ours
PARITY_FLIP = 90.0        # % of held-out FF figures matched within TOL → our figure becomes the default
EVALS = TRACKER_DIR / "evals"
OB_WORDS = re.compile(r"order\s*book|order\s*backlog|unexecuted|order\s*position|orders?\s*in\s*hand|outstanding\s*orders?|"
                      r"order\s*pipeline|backlog", re.I)


def ensure(conn: sqlite3.Connection) -> None:
    ff_orders.ensure(conn)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS ff_ot_checks (
        sid TEXT NOT NULL, ff_as_of TEXT NOT NULL, ff_value REAL NOT NULL, ff_kind TEXT, ff_source TEXT,
        our_as_of TEXT, our_value REAL, our_doc_id INTEGER, part TEXT, same_doc INTEGER, diff_pct REAL,
        verdict TEXT, detail TEXT, checked_at TEXT, PRIMARY KEY (sid, ff_as_of, ff_value));
    """)


def pct(a: float | None, b: float | None) -> float | None:
    """a vs b in % of b."""
    if a is None or b is None or not b:
        return None
    return (a - b) / abs(b) * 100


def within(a, b, tol: float) -> bool:
    p = pct(a, b)
    return p is not None and abs(p) <= tol


def _days(a: str | None, b: str | None) -> int | None:
    if not a or not b:
        return None
    return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)


# ── data ────────────────────────────────────────────────────────────────────

def build(conn: sqlite3.Connection) -> dict:
    from . import metrics
    ensure(conn)
    comp = {c["ff_id"]: dict(c) for c in conn.execute("SELECT * FROM ff_ot_companies WHERE sid IS NOT NULL")}
    sids = sorted({c["sid"] for c in comp.values()})
    ff_pts = ff_orders.points(conn, sids=sids)
    ours = metrics.ob_points(conn, sids)
    all_rows: dict[str, list[dict]] = {}
    for r in conn.execute(f"SELECT o.*, d.filed_at, d.url AS doc_url, d.sha256, d.path AS doc_path FROM order_book_history o "
                          f"LEFT JOIN documents d ON d.id=o.doc_id WHERE o.sid IN ({','.join('?' * len(sids))})", sids):
        all_rows.setdefault(r["sid"], []).append(dict(r))
    return {"comp": comp, "ff": ff_pts, "ours": ours, "all": all_rows, "sids": sids}


def split(conn: sqlite3.Connection, comp: dict) -> tuple[set, set]:
    from .quality_validate import split as qsplit
    by_sid = {}
    for c in comp.values():
        by_sid[c["sid"]] = "v" if c["verified"] else "u"
    return qsplit(sorted(by_sid.items()))


def ff_figures(data: dict, kinds=("point", "history")) -> list[dict]:
    """FF's figures with a value in ₹ cr and a date, one per (sid, date, value)."""
    out, seen = [], set()
    for ff_id, rows in data["ff"].items():
        sid = data["comp"].get(ff_id, {}).get("sid")
        for r in rows:
            if r["kind"] not in kinds or not r.get("value_cr") or not r.get("as_of") or r["value_cr"] <= 0:
                continue
            k = (sid, r["as_of"], round(r["value_cr"], 2))
            if k in seen:
                continue
            seen.add(k)
            out.append({**r, "sid": sid, "verified_co": data["comp"][ff_id]["verified"]})
    return out


# ── matching rules (picked on the 75 %) ─────────────────────────────────────

def _cands(f: dict, ours: list[dict], rule: str) -> list[dict]:
    out = []
    for p in ours:
        if rule == "stated":                 # FF's date vs our as-of, ±DATE_TOL
            d = _days(f["as_of"], p["as_of"])
        elif rule == "quarter":              # both filed under the same quarter end (FF's own series key)
            d = 0 if ff_orders.quarter_end(date.fromisoformat(f["as_of"])) == ff_orders.quarter_end(
                date.fromisoformat(p["as_of"])) else None
        else:                                # 'mixed': FF's stated date when it has one; else FF's date is its source's
            if f.get("dated_by") == "as_of" or f["kind"] == "history":      # retrieval: our filing date ±DATE_TOL
                d = _days(f["as_of"], p["as_of"])
            else:
                d = _days(f["as_of"], p.get("filed_at"))
        if d is not None and d <= DATE_TOL:
            out.append({**p, "_gap": d})
    return out


def match(f: dict, ours: list[dict], rule: str) -> dict | None:
    """Our point for an FF figure: among the date candidates, the nearest in value (a filing can give two dates)."""
    c = _cands(f, ours, rule)
    if not c:
        return None
    return min(c, key=lambda p: (abs(pct(p["value_cr"], f["value_cr"]) or 0), p["_gap"]))


RULES = ("stated", "quarter", "mixed")


def score_pairs(figs: list[dict], ours: dict, rule: str) -> dict:
    n = m = w2 = w5 = 0
    pairs = []
    for f in figs:
        n += 1
        p = match(f, ours.get(f["sid"], []), rule)
        if not p:
            continue
        m += 1
        d = pct(p["value_cr"], f["value_cr"])
        w2 += abs(d) <= 2
        w5 += abs(d) <= 5
        pairs.append((f, p, d))
    return {"n": n, "matched": m, "w2": w2, "w5": w5, "pairs": pairs,
            "w2_pct": round(w2 / m * 100, 1) if m else None, "w5_pct": round(w5 / m * 100, 1) if m else None,
            "cover_pct": round(m / n * 100, 1) if n else None}


# ── definitions (part 1, on the 75 %) ───────────────────────────────────────

def definitions(data: dict, pairs: list, train: set) -> dict:
    """Total vs segment and unit slips among the fit set's disagreements."""
    out = {"disagree": 0, "ff_is_our_segment": 0, "ours_is_ff_segment": 0, "unit_x10": 0, "ours_is_ff_split": 0}
    for f, p, d in pairs:
        if f["sid"] not in train or abs(d) <= TOL:
            continue
        out["disagree"] += 1
        segs = [r for r in data["all"].get(f["sid"], []) if r["scope"] != "total" and (_days(r["as_of"], p["as_of"]) or 0) <= DATE_TOL]
        if any(within(r["value_cr"], f["value_cr"], 2) for r in segs):
            out["ff_is_our_segment"] += 1
        ff_seg = json.loads(f.get("segments") or "null") or []
        ff_split = json.loads(f.get("split") or "null") or {}
        if any(isinstance(s, dict) and within(p["value_cr"], s.get("value"), 2) for s in ff_seg):
            out["ours_is_ff_segment"] += 1
        if any(isinstance(v, dict) and within(p["value_cr"], v.get("value"), 2) for v in ff_split.values()):
            out["ours_is_ff_split"] += 1
        r = p["value_cr"] / f["value_cr"] if f["value_cr"] else 0
        if any(abs(r / k - 1) < 0.03 for k in (10, 0.1, 100, 0.01)):
            out["unit_x10"] += 1
    return out


def our_series(pts: list[dict]) -> list[dict]:
    """Our points run through FF's own series rule (one per quarter end)."""
    rows = [{"kind": "point", "value_cr": p["value_cr"], "as_of": p["as_of"], "retrieved_at": None,
             "dated_by": "as_of", "source_url": None, "quote": p.get("quote")} for p in pts]
    return ff_orders.series(rows)


def growth_check(conn, data: dict, sids: set) -> dict:
    """FF's growth (its rule on its figures) vs ours two ways: our own rule (metrics.growth) and FF's rule on our points."""
    from . import metrics
    view = {v["sid"]: v for v in ff_orders.view(conn, sids=sorted(sids)).values() if v["sid"]}
    out = {}
    for m in (3, 6, 12):
        res = {"own_rule": [0, 0], "ff_rule": [0, 0]}
        for sid in sids:
            v = view.get(sid)
            ours = data["ours"].get(sid)
            if not v or not ours or v[f"g{m}"] is None:
                continue
            g_own = metrics.growth(ours, m)
            g_ff = ff_orders.growth(our_series(ours), m)
            for k, g in (("own_rule", g_own["pct"] if g_own else None), ("ff_rule", g_ff)):
                if g is None:
                    continue
                res[k][0] += 1
                res[k][1] += abs(g - v[f"g{m}"]) <= 5
        out[m] = {k: {"n": a, "within_5pt": b, "pct": round(b / a * 100, 1) if a else None} for k, (a, b) in res.items()}
    return out


def revenue_check(conn, data: dict, sids: set) -> dict:
    """FF's revenue (latest FY) vs ours: TTM (metrics.revenue) and the latest FY from the Screener page."""
    from . import metrics
    res = {"ttm": [0, 0, 0], "fy_screener": [0, 0, 0]}
    rows = []
    for c in data["comp"].values():
        if c["sid"] not in sids or not c["revenue_cr"]:
            continue
        s = conn.execute("SELECT * FROM stocks WHERE sid=?", (c["sid"],)).fetchone()
        if not s:
            continue
        ttm = metrics.revenue(conn, s)["value"]
        fy = ff_orders.our_revenue(conn, c["sid"]).get("value")
        for k, v in (("ttm", ttm), ("fy_screener", fy)):
            if v:
                res[k][0] += 1
                res[k][1] += within(v, c["revenue_cr"], 2)
                res[k][2] += within(v, c["revenue_cr"], 5)
        rows.append((c, ttm, fy))
    return {"by": {k: {"n": a, "w2": b, "w5": d, "w5_pct": round(d / a * 100, 1) if a else None}
                   for k, (a, b, d) in res.items()}, "rows": rows}


def book_rev_check(conn, data: dict, sids: set, basis: str) -> dict:
    """FF's book ÷ revenue vs ours (our latest book ÷ the revenue basis picked on the 75 %)."""
    from . import metrics
    view = {v["sid"]: v for v in ff_orders.view(conn, sids=sorted(sids)).values() if v["sid"]}
    n = w = 0
    for sid in sids:
        v, ours = view.get(sid), data["ours"].get(sid)
        if not v or not ours or v["book_to_revenue"] is None:
            continue
        s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
        rev = (ff_orders.our_revenue(conn, sid).get("value") if basis == "fy_screener" else metrics.revenue(conn, s)["value"])
        if not rev:
            continue
        n += 1
        w += within(ours[-1]["value_cr"] / rev, v["book_to_revenue"], 5)
    return {"n": n, "w5": w, "pct": round(w / n * 100, 1) if n else None}


# ── same document ──────────────────────────────────────────────────────────

def same_doc(conn, data: dict) -> list[tuple]:
    """(FF figure, our row from the very filing FF cites, diff %) — and FF figures whose filing we read but found
    no order book in (ours None)."""
    by_url: dict[str, int] = {}
    for r in conn.execute("SELECT id, url, ukey, status FROM documents WHERE status IN ('extracted','brief','irrelevant','no_text','duplicate') "
                          "AND url IS NOT NULL"):
        by_url[r["url"]] = r["id"]
        by_url.setdefault(r["ukey"], r["id"])
    out = []
    for f in ff_figures(data, kinds=("point",)):
        u = f.get("source_url")
        doc_id = by_url.get(u) or by_url.get(ff_orders._alt(u or ""))
        if not doc_id:
            continue
        dup = conn.execute("SELECT dup_of FROM documents WHERE id=?", (doc_id,)).fetchone()
        ids = [doc_id] + ([dup[0]] if dup and dup[0] else [])
        rows = [r for r in data["all"].get(f["sid"], []) if r["doc_id"] in ids and r["scope"] == "total"]
        if not rows:
            out.append((f, None, None, doc_id))
            continue
        p = min(rows, key=lambda r: (abs(pct(r["value_cr"], f["value_cr"]) or 0)))
        out.append((f, p, pct(p["value_cr"], f["value_cr"]), doc_id))
    return out


# ── triage ──────────────────────────────────────────────────────────────────

_NUM = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d])")
SCALES = (1.0, 0.1, 100.0, 0.01, 1e-7, 1e-5)      # cr, Mn, bn, lakh, ₹, thousand


def found_in(texts: list[str], value: float) -> int | None:
    """Page (1-based) where `value` (₹ cr) is written in any common unit on a page about the order book."""
    if not value:
        return None
    for i, t in enumerate(texts):
        if not t or not OB_WORDS.search(t):
            continue
        for m in _NUM.finditer(t):
            try:
                x = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if x <= 0:
                continue
            for s in SCALES:
                if abs(x * s / value - 1) <= 0.01:
                    return i + 1
    return None


def doc_texts(conn, doc_id: int | None) -> list[str]:
    from . import documents
    if not doc_id:
        return []
    d = conn.execute("SELECT path, sha256, dup_of FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not d:
        return []
    if not d["sha256"] and d["dup_of"]:
        return doc_texts(conn, d["dup_of"])
    if not d["sha256"]:
        return []
    if not (documents.TEXT_DIR / f"{d['sha256']}.l2.json").exists() and not (documents.TEXT_DIR / f"{d['sha256']}.json").exists():
        return []
    try:
        return documents.page_texts(Path(d["path"]) if d["path"] else Path("/nonexistent"), d["sha256"])
    except Exception:
        try:
            return documents.plain_page_texts(Path(d["path"]) if d["path"] else Path("/nonexistent"), d["sha256"])
        except Exception:
            return []


def date_slip(f: dict, p: dict, ff_q: dict, our_q: dict) -> str | None:
    """One side's figure is the other side's figure for another quarter (a column of last year's slide read as this
    year's): 'ours' when our figure is FF's for another quarter and FF's for this one is not ours, 'FF' the reverse."""
    q = ff_orders.quarter_end(date.fromisoformat(f["as_of"])).isoformat()
    ours_elsewhere = any(k != q and within(p["value_cr"], v, 1) for k, v in ff_q.items())
    ff_elsewhere = any(k != q and within(f["value_cr"], v, 1) for k, v in our_q.items())
    if ours_elsewhere and not ff_elsewhere:
        return "ours"
    if ff_elsewhere and not ours_elsewhere:
        return "FF"
    return None


def triage_one(conn, f: dict, p: dict | None, ff_doc: int | None, slip: str | None = None) -> tuple[str, str]:
    """Search both figures in the cached text of FF's filing (when we have read it) and of ours. FF is called wrong
    only on the text of the filing FF itself cites; without it, a figure missing from our filing proves nothing.
    A date slip (`slip`) decides when both figures are in the text."""
    ff_texts = doc_texts(conn, ff_doc) if ff_doc else []
    our_doc = p.get("doc_id") if p else None
    our_texts = doc_texts(conn, our_doc) if our_doc and our_doc != ff_doc else ([] if our_doc != ff_doc else ff_texts)
    texts = ff_texts + (our_texts if our_doc != ff_doc else [])
    if not texts:
        return "unresolved", "no cached text of FF's filing or ours"
    ff_page = found_in(texts, f["value_cr"])
    our_page = found_in(texts, p["value_cr"]) if p else None
    if p and p.get("verified") == 1 and our_page is None:
        our_page = p.get("page")                      # our quote is verbatim on that page
    r = (p["value_cr"] / f["value_cr"]) if p and f["value_cr"] else None
    if r and any(abs(r / k - 1) < 0.03 for k in (10, 0.1, 100, 0.01)):
        if ff_page and not our_page:
            return "ours-wrong", f"unit slip (×{r:.2g}): FF's figure is on p.{ff_page}"
        return "unresolved", f"unit slip (×{r:.2g}): the same digits, the unit decides"
    if ff_page and not our_page:
        return "ours-wrong", f"FF's figure is on p.{ff_page}; ours is not in the text"
    if our_page and not ff_page:
        if ff_texts:
            return "FF-wrong", f"our figure is on p.{our_page} of the filing FF cites; FF's is not in it"
        return "unresolved", f"our figure is on p.{our_page}; FF's filing is not read yet (re-read queued)"
    if ff_page and our_page:
        if slip == "ours":
            return "ours-wrong", f"date slip: our figure is FF's for another quarter (both in the text, FF p.{ff_page})"
        if slip == "FF":
            return "FF-wrong", f"date slip: FF's figure is ours for another quarter (both in the text, ours p.{our_page})"
        return "different-definition", f"both in the text (FF p.{ff_page}, ours p.{our_page}): another date, segment or measure"
    return "unresolved", "neither figure found in the cached text"


def triage(conn, data: dict, pairs: list, sd: list, train: set, test: set) -> dict:
    ensure(conn)
    stamp = now_ist().isoformat(timespec="seconds")
    counts: dict[str, int] = {}
    seen = set()
    ff_doc_of = {(f["sid"], f["as_of"], round(f["value_cr"], 2)): doc for f, _, _, doc in sd}
    rows = [(f, p, d, False) for f, p, d in pairs] + [(f, p, d, True) for f, p, d, _ in sd if p is not None]
    conn.execute("DELETE FROM ff_ot_checks")
    ff_q: dict[str, dict] = {}
    for ff_id, prow in data["ff"].items():
        sid = data["comp"].get(ff_id, {}).get("sid")
        if sid:
            ff_q[sid] = {x["q_end"]: x["value_cr"] for x in ff_orders.series(prow)}
    our_q = {sid: {ff_orders.quarter_end(date.fromisoformat(x["as_of"])).isoformat(): x["value_cr"] for x in pts}
             for sid, pts in data["ours"].items()}
    for f, p, d, same in rows:
        key = (f["sid"], f["as_of"], round(f["value_cr"], 2))
        if key in seen and not same:
            continue
        part = "fit" if f["sid"] in train else "held" if f["sid"] in test else "-"
        if abs(d) <= TOL:
            verdict, detail = "agree", f"within {TOL:g}%"
        else:
            slip = date_slip(f, p, ff_q.get(f["sid"], {}), our_q.get(f["sid"], {}))
            verdict, detail = triage_one(conn, f, p, ff_doc_of.get(key), slip)
            counts[verdict] = counts.get(verdict, 0) + 1
        seen.add(key)
        conn.execute("INSERT OR REPLACE INTO ff_ot_checks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (f["sid"], f["as_of"], f["value_cr"], f["kind"], f.get("source_url"), p["as_of"], p["value_cr"],
                      p.get("doc_id"), part, int(same), round(d, 2), verdict, detail, stamp))
    return counts


# ── orders ─────────────────────────────────────────────────────────────────

def orders_check(conn, train: set, test: set) -> dict:
    """FF's orders vs ours. Same filing: our row from the PDF FF cites. Own feed: FF's orders of followed companies
    since our order feed began, found by our pipeline (same company, ±3 days, value within 5 %)."""
    from .discovery import only_sql
    ff = [dict(r) for r in conn.execute("SELECT * FROM ff_ot_orders WHERE sid IS NOT NULL "
                                        "AND COALESCE(order_type,'') != 'Not Order'")]
    ours: dict[str, list[dict]] = {}
    for r in conn.execute("SELECT o.*, d.url AS doc_url FROM orders o LEFT JOIN documents d ON d.id=o.doc_id "
                          "WHERE o.dated=1"):
        ours.setdefault(r["sid"], []).append(dict(r))
    # our order feed: since the announcement feed's first stored item (older orders came from one-off back-fills)
    start = (conn.execute("SELECT MIN(ts) FROM feed_items WHERE feed='announcements'").fetchone()[0] or "")[:10] or None
    followed = {r[0] for r in conn.execute(f"SELECT sid FROM stocks WHERE NOT {only_sql()}")}
    res = {"ff_orders": len(ff), "start": start}
    # same filing
    sf = {"n": 0, "w2": 0, "w5": 0, "held_n": 0, "held_w5": 0, "read_no_value": 0}
    for o in ff:
        if not o["value_cr"]:
            continue
        mine = [r for r in ours.get(o["sid"], []) if r["value_cr"] and r.get("doc_url") and r["doc_url"] in (o["pdf_url"], ff_orders._alt(o["pdf_url"] or ""))]
        if not mine:
            continue
        r = min(mine, key=lambda x: abs(pct(x["value_cr"], o["value_cr"]) or 0))
        d = abs(pct(r["value_cr"], o["value_cr"]))
        sf["n"] += 1
        sf["w2"] += d <= 2
        sf["w5"] += d <= 5
        if o["sid"] in test:
            sf["held_n"] += 1
            sf["held_w5"] += d <= 5
    res["same_filing"] = sf
    # own feed recall (followed companies, since our feed began)
    rc = {"n": 0, "found": 0, "w5": 0, "valued": 0, "held_n": 0, "held_found": 0}
    for o in ff:
        if o["sid"] not in followed or not start or (o["announced_on"] or "") < start:
            continue
        rc["n"] += 1
        held = o["sid"] in test
        rc["held_n"] += held
        cands = [r for r in ours.get(o["sid"], []) if _near(r["announced_on"], o["announced_on"])]
        if not cands:
            continue
        r = min(cands, key=lambda x: abs(pct(x["value_cr"], o["value_cr"]) or 999))
        if same_order(r, o):
            rc["found"] += 1
            rc["held_found"] += held
            rc["w5"] += within(r["value_cr"], o["value_cr"], 5)
            rc["valued"] += bool(r["value_cr"] and o["value_cr"])
    res["recall"] = rc
    # ours that FF lacks (companies FF covers, since FF's list begins)
    ff_start = min((o["announced_on"] for o in ff if o["announced_on"]), default=None)
    ff_by = {}
    for o in ff:
        ff_by.setdefault(o["sid"], []).append(o)
    extra = 0
    for sid, rows in ours.items():
        if sid not in ff_by:
            continue
        for r in rows:
            if ff_start and (r["announced_on"] or "") >= ff_start and not any(
                    _near(r["announced_on"], o["announced_on"]) for o in ff_by[sid]):
                extra += 1
    res["ours_not_in_ff"] = extra
    # 90-day parity: FF's recent orders our own rows reproduce (any company)
    since = (now_ist().date() - timedelta(days=90)).isoformat()
    recent = [o for o in ff if (o["announced_on"] or "") >= since]
    rep = sum(1 for o in recent if any(_near(r["announced_on"], o["announced_on"])
                                       and same_order(r, o) for r in ours.get(o["sid"], [])))
    res["parity_90d"] = {"n": len(recent), "reproduced": rep, "pct": round(rep / len(recent) * 100, 1) if recent else None}
    return res


def _near(a: str | None, b: str | None, days: int = ORDER_DAYS) -> bool:
    d = _days(a, b)
    return d is not None and d <= days


def _ck(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())[:8]


def same_order(r: dict, o: dict) -> bool:
    """Our order row and FF's order are one order: (dates already within ±ORDER_DAYS) value within 25 %, or the same
    customer, or neither has a value nor a customer."""
    if r.get("value_cr") and o.get("value_cr") and within(r["value_cr"], o["value_cr"], 25):
        return True
    if _ck(r.get("customer")) and _ck(r.get("customer")) == _ck(o.get("customer")):
        return True
    return not r.get("value_cr") and not o.get("value_cr") and not _ck(o.get("customer"))


# ── run ─────────────────────────────────────────────────────────────────────

def run(conn: sqlite3.Connection, write: bool = True) -> dict:
    from .db import kv_get, kv_set
    ensure(conn)
    data = build(conn)
    train, test = split(conn, data["comp"])
    figs = ff_figures(data)
    fit_figs = [f for f in figs if f["sid"] in train]
    held_figs = [f for f in figs if f["sid"] in test]
    by_rule = {r: score_pairs(fit_figs, data["ours"], r) for r in RULES}
    rule = max(RULES, key=lambda r: (by_rule[r]["w5"], by_rule[r]["matched"]))
    held = score_pairs(held_figs, data["ours"], rule)
    held_points = score_pairs([f for f in held_figs if f["kind"] == "point"], data["ours"], rule)
    all_pairs = score_pairs(figs, data["ours"], rule)
    defs = definitions(data, all_pairs["pairs"], train)
    grow_fit = growth_check(conn, data, train)
    grow_held = growth_check(conn, data, test)
    growth_rule = {m: max(("own_rule", "ff_rule"), key=lambda k: (grow_fit[m][k]["pct"] or -1)) for m in (3, 6, 12)}
    rev_fit = revenue_check(conn, data, train)
    rev_basis = max(("ttm", "fy_screener"), key=lambda k: (rev_fit["by"][k]["w5_pct"] or -1, rev_fit["by"][k]["n"]))
    rev_held = revenue_check(conn, data, test)
    br_held = book_rev_check(conn, data, test, rev_basis)
    sd = same_doc(conn, data)
    sd_pairs = [x for x in sd if x[1] is not None]
    tri = triage(conn, data, all_pairs["pairs"], sd, train, test)
    orders = orders_check(conn, train, test)
    conn.commit()
    latest_parity = _book_parity(data, rule)
    queued = dict(conn.execute("SELECT status, COUNT(*) FROM documents WHERE backfill=? GROUP BY status",
                               (ff_orders.REREAD,)).fetchall())
    res = {
        "date": now_ist().date().isoformat(), "companies": len(data["comp"]), "fit_companies": len(train),
        "held_companies": len(test), "figures": len(figs), "rule": rule,
        "by_rule": {r: {k: v for k, v in by_rule[r].items() if k != "pairs"} for r in RULES},
        "held": {k: v for k, v in held.items() if k != "pairs"},
        "held_points": {k: v for k, v in held_points.items() if k != "pairs"},
        "definitions": defs, "growth_fit": grow_fit, "growth_held": grow_held, "growth_rule": growth_rule,
        "revenue_fit": rev_fit["by"], "revenue_held": rev_held["by"], "revenue_basis": rev_basis,
        "book_rev_held": br_held,
        "same_doc": {"read": len(sd), "with_book": len(sd_pairs),
                     "w2": sum(1 for x in sd_pairs if abs(x[2]) <= 2), "w5": sum(1 for x in sd_pairs if abs(x[2]) <= 5),
                     "held_with_book": sum(1 for x in sd_pairs if x[0]["sid"] in test),
                     "held_w5": sum(1 for x in sd_pairs if x[0]["sid"] in test and abs(x[2]) <= 5)},
        "triage": tri, "orders": orders, "parity_books": latest_parity, "rereads": queued,
        "flip": bool(held_points["w5_pct"] is not None and held_points["w5_pct"] >= PARITY_FLIP and held_points["matched"] >= 20),
        "all_companies": conn.execute("SELECT COUNT(*) FROM ff_ot_companies").fetchone()[0],
        "unmapped": conn.execute("SELECT COUNT(*) FROM ff_ot_companies WHERE sid IS NULL").fetchone()[0],
    }
    hist = kv_get(conn, "ff_orders_validation_history") or []
    prev = next((h for h in reversed(hist) if h.get("date") != now_ist().date().isoformat()), None)
    if write:
        res["path"] = save(res, prev)
        hist = [h for h in hist if h.get("date") != res["date"]] + [_summary(res)]
        kv_set(conn, "ff_orders_validation_history", hist[-60:])
        kv_set(conn, "ff_orders_flip", {"flip": res["flip"], "at": now_ist().isoformat(timespec="seconds"),
                                        "held_w5_pct": held_points["w5_pct"]})
        conn.commit()
    return res


def _book_parity(data: dict, rule: str) -> dict:
    """FF companies whose latest FF figure our own points reproduce within TOL."""
    n = rep = 0
    for ff_id, rows in data["ff"].items():
        sid = data["comp"].get(ff_id, {}).get("sid")
        lt = ff_orders.latest(rows)
        if lt and not lt.get("as_of"):
            lt = {**lt, "as_of": lt.get("shown_as_of")}
        if not sid or not lt or not lt.get("as_of"):
            continue
        n += 1
        p = match({**lt, "sid": sid}, data["ours"].get(sid, []), rule)
        rep += bool(p and within(p["value_cr"], lt["value_cr"], TOL))
    return {"n": n, "reproduced": rep, "pct": round(rep / n * 100, 1) if n else None}


def _summary(r: dict) -> dict:
    return {"date": r["date"], "held_w2": r["held_points"]["w2_pct"], "held_w5": r["held_points"]["w5_pct"],
            "held_matched": r["held_points"]["matched"], "parity_books": r["parity_books"]["pct"],
            "parity_orders": r["orders"]["parity_90d"]["pct"], "same_doc_w5": r["same_doc"]["w5"],
            "same_doc_n": r["same_doc"]["with_book"], "triage": r["triage"]}


def _f(v, suffix="%") -> str:
    return "—" if v is None else f"{v:g}{suffix}"


def _chg(cur, prev, key) -> str:
    if not prev or prev.get(key) is None or cur is None:
        return ""
    return f" ({cur - prev[key]:+.1f} pt since {prev['date']})"


def save(r: dict, prev: dict | None) -> str:
    EVALS.mkdir(parents=True, exist_ok=True)
    p = EVALS / f"ff-orders-validation-{r['date']}.md"
    p.write_text(report_md(r, prev))
    return str(p)


def report_md(r: dict, prev: dict | None) -> str:
    hp, s = r["held_points"], _summary(r)
    sd, o = r["same_doc"], r["orders"]
    L = [f"# FF Order Tracking vs our order books — {r['date']}", "",
         "FF gives no label or score for order books: its figures are another reading of the same filings. Below is "
         "agreement, and every disagreement is triaged against the filing's text. FF figures are observations, "
         "never alert levels.", "",
         "## Headline", "",
         f"- FF companies: {r['all_companies']} ({r['companies']} matched to a listed company, {r['unmapped']} not matched); "
         f"split by symbol hash: {r['fit_companies']} fit / {r['held_companies']} held out.",
         f"- **Held out (25 %)**: of {hp['n']} FF order-book figures, we have a figure for the same date on {hp['matched']} "
         f"({_f(hp['cover_pct'])}); within 2 %: {_f(hp['w2_pct'])}{_chg(s['held_w2'], prev, 'held_w2')}, "
         f"within 5 %: {_f(hp['w5_pct'])}{_chg(s['held_w5'], prev, 'held_w5')}.",
         f"- **Same filing** (our read of the very PDF FF cites): {sd['with_book']} of {sd['read']} read gave a total; "
         f"within 2 %: {sd['w2']}, within 5 %: {sd['w5']} (held out: {sd['held_w5']} of {sd['held_with_book']}).",
         f"- **Parity** (our own pipeline reproduces FF's latest book within 5 %): {r['parity_books']['reproduced']} of "
         f"{r['parity_books']['n']} companies ({_f(r['parity_books']['pct'])}){_chg(s['parity_books'], prev, 'parity_books')}; "
         f"FF's orders of the last 90 days reproduced: {o['parity_90d']['reproduced']} of {o['parity_90d']['n']} "
         f"({_f(o['parity_90d']['pct'])}){_chg(s['parity_orders'], prev, 'parity_orders')}.",
         f"- Triage of every figure that differs by more than {TOL:g} %: " +
         (", ".join(f"{k} {v}" for k, v in sorted(r["triage"].items())) or "none") + ".",
         f"- Default shown value: {'**ours** (held-out agreement ≥ ' + str(PARITY_FLIP) + ' %)' if r['flip'] else 'FF where triage cannot clear ours'}.",
         f"- Re-reads of FF's sources (documents, backfill=2): " + (", ".join(f"{k} {v}" for k, v in sorted(r["rereads"].items())) or "none queued") + ".",
         "", "## Part 1 — FF's definitions (fit set, 75 %)", "",
         "Matching rules for FF's as-of tag against ours (FF figure → our figure dated within "
         f"{DATE_TOL} days, the nearest in value):", "",
         "| rule | FF figures | matched | within 2 % | within 5 % |", "|---|---|---|---|---|"]
    for k, v in r["by_rule"].items():
        L.append(f"| {k}{' (chosen)' if k == r['rule'] else ''} | {v['n']} | {v['matched']} | {_f(v['w2_pct'])} | {_f(v['w5_pct'])} |")
    d = r["definitions"]
    L += ["", "- `stated`: FF's stated as-of vs ours; `quarter`: both filed under the same quarter end (FF's series key); "
          "`mixed`: FF's stated date when it has one, else its source's retrieval date vs our filing date.",
          f"- Disagreements in the fit set: {d['disagree']}. FF's figure is one of our segment rows: {d['ff_is_our_segment']}; "
          f"ours is one of FF's segments: {d['ours_is_ff_segment']}, or FF's domestic/export split: {d['ours_is_ff_split']}; "
          f"a unit slip (×10 / ×100): {d['unit_x10']}.",
          f"- Revenue: FF uses the latest full FY ({'consolidated' } preferred). Agreement within 5 % on the fit set — our TTM: "
          f"{_f(r['revenue_fit']['ttm']['w5_pct'])} (n {r['revenue_fit']['ttm']['n']}), our latest FY from Screener: "
          f"{_f(r['revenue_fit']['fy_screener']['w5_pct'])} (n {r['revenue_fit']['fy_screener']['n']}) → basis used: **{r['revenue_basis']}**.",
          "- Growth: FF's rule (read from its page code) is latest vs the figure nearest to (latest − 3/6/12 months), "
          "within half the window, on one figure per quarter end. Within 5 pt of FF on the fit set:"]
    for m in (3, 6, 12):
        g = r["growth_fit"][m]
        L.append(f"  - {m}M: our own rule {_f(g['own_rule']['pct'])} (n {g['own_rule']['n']}), FF's rule on our figures "
                 f"{_f(g['ff_rule']['pct'])} (n {g['ff_rule']['n']}) → {r['growth_rule'][m]}")
    L += ["", "## Part 2 — held out (25 %)", "",
          f"- Order-book figures (FF's own entries): {hp['n']}, matched {hp['matched']}, within 2 % {_f(hp['w2_pct'])}, "
          f"within 5 % {_f(hp['w5_pct'])}.",
          f"- All FF figures incl. the history it carries: {r['held']['n']}, matched {r['held']['matched']}, within 5 % "
          f"{_f(r['held']['w5_pct'])}.",
          f"- Book ÷ revenue within 5 %: {r['book_rev_held']['w5']} of {r['book_rev_held']['n']} ({_f(r['book_rev_held']['pct'])}).",
          f"- Revenue within 5 % — TTM {_f(r['revenue_held']['ttm']['w5_pct'])} (n {r['revenue_held']['ttm']['n']}), "
          f"FY Screener {_f(r['revenue_held']['fy_screener']['w5_pct'])} (n {r['revenue_held']['fy_screener']['n']})."]
    for m in (3, 6, 12):
        g = r["growth_held"][m]
        L.append(f"- Growth {m}M within 5 pt: our rule {_f(g['own_rule']['pct'])} (n {g['own_rule']['n']}), FF's rule on our "
                 f"figures {_f(g['ff_rule']['pct'])} (n {g['ff_rule']['n']}).")
    rc, sf = o["recall"], o["same_filing"]
    L += ["", "## Orders", "",
          f"- FF lists {o['ff_orders']} orders of companies we can match (FF's 'Not Order' rows left out).",
          f"- Same filing: {sf['n']} FF orders whose PDF we also read; value within 2 %: {sf['w2']}, within 5 %: {sf['w5']} "
          f"(held out {sf['held_w5']} of {sf['held_n']}).",
          f"- Our own feed (followed companies, since {o['start']}): found {rc['found']} of {rc['n']} FF orders "
          f"(held out {rc['held_found']} of {rc['held_n']}); where both have a value ({rc['valued']}), within 5 %: {rc['w5']}.",
          f"- Orders we have that FF does not list: {o['ours_not_in_ff']}.",
          "", "## Notes", "",
          "- Disagreement verdicts: `ours-wrong` FF's figure is in the filing's text and ours is not; `FF-wrong` the reverse; "
          "`different-definition` both are in the text (another date, a segment, inflow vs backlog); `unresolved` no "
          "cached text or neither found. Rows in table `ff_ot_checks`.",
          "- The dashboard shows ours where we agree within 5 % or triage finds FF wrong, FF's where triage finds ours "
          "wrong or cannot tell, until held-out agreement reaches the flip level.",
          "- Coverage grows as the re-reads of FF's sources are read (`python -m tracker ff-orders --reread`)."]
    return "\n".join(L) + "\n"
