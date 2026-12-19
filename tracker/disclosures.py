"""
Insider, SAST and pledge disclosures in plain words: who, bought or sold, how many shares, the stake before → after,
the value and how (open market, gift, inter-se transfer, pledge) — instead of "Insider / SAST disclosure".

Runs inside the tick right after the filing feeds, before the alerts, so the notification already carries the reading.
  NSE PIT XBRL (feed 'insider', an IT_*.xml)          read directly, no model (developments.parse_pit)
  SAST Reg 29 (NSE Dis3_*.zip, BSE PDFs), Reg 31 pledges, PIT Form C PDFs, other insider / SAST filings
                                                      the attachment's text → one gpt-4.1 JSON read (cached per file);
                                                      every number it returns must appear in the text, and before ±
                                                      change ≈ after must hold, else the figure is dropped
What the reading decides (the user's rule, 19 Dec 2026: "tell me if bought or sold, how many"):
  promoter / director buying in the market          high ▲      selling in the market     high ▼ (medium under ₹10 L)
  gifts, inter-se transfers, transmission, ESOPs    low (kept on the timeline, no notification)
  an outside holder crossing 5% / moving 2%         medium (high for a holding when 2%+ moves), ▲ / ▼ by direction
  a pledge created or invoked                       high ▼      released                  medium ▲
A filing that can't be read keeps its original title and severity, and is tried again on the next two ticks.

    python -m tracker.disclosures run [--days 3] [--limit 20]    # read the waiting ones now
    python -m tracker.disclosures show EVENT_ID                   # the reading of one event
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import sqlite3
import sys
import zipfile
from datetime import datetime, timedelta

from .db import kv_get
from .util import now_ist

TYPES = ("insider_disclosure", "sast_reg29", "insider_trade", "pledge", "pledge_reg31")
MAX_TRIES = 3
SMALL_INR = 10e5                       # ₹10 lakh: an insider sale under this is medium, a buy under it medium
ROUTINE = re.compile(r"gift|inter.?se|transmission|inherit|esop|esos|employee stock|bonus|split|scheme of|amalgamation|"
                     r"off.?market transfer between", re.I)
PROMOTER = re.compile(r"promoter", re.I)
INSIDER_ROLE = re.compile(r"promoter|director|\bkmp\b|key managerial|chairman|managing|\bceo\b|\bcfo\b", re.I)


# ── fetching the attachment ─────────────────────────────────────────────────

def _text_of(content: bytes, name: str) -> tuple[str, str]:
    """(kind, text): 'xml' with the raw XML, or 'pdf' with its text (first 8 pages, OCR for scanned ones)."""
    if content[:2] == b"PK":                                        # NSE zips one PDF or XML
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            names = [n for n in z.namelist() if n.lower().endswith((".pdf", ".xml"))]
            if not names:
                return "none", ""
            return _text_of(z.read(names[0]), names[0])
    if name.lower().endswith(".xml") or content.lstrip()[:5] in (b"<?xml", b"<xbrl"):
        return "xml", content.decode("utf-8", "replace")
    if content[:4] == b"%PDF":
        import tempfile
        from . import layout
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(content)
            f.flush()
            texts, _ = layout.page_texts(f.name, 8)
        return "pdf", "\n".join(texts)
    return "none", ""


def fetch(http, url: str) -> tuple[str, str]:
    r = http.get(url, headers={"Referer": "https://www.nseindia.com/" if "nse" in url else "https://www.bseindia.com/"})
    if r.status_code != 200 or not r.content:
        raise RuntimeError(f"HTTP {r.status_code}")
    return _text_of(r.content, url.rsplit("/", 1)[-1])


# ── reading ─────────────────────────────────────────────────────────────────

PROMPT = """Below is the text of an Indian stock-exchange disclosure (SEBI SAST Regulation 29 / 31, or SEBI PIT Form C /
Regulation 7). Extract what happened. Use ONLY the text; copy numbers exactly as printed (Indian commas allowed);
null when the text doesn't say. One entry per person or entity whose holding changed (a person acting in concert
whose holding did not change is left out).

Return JSON:
{{"company": "target company name",
 "entries": [{{
   "name": "person / entity", "role": "promoter | promoter group | director | KMP | designated person | employee | investor | other",
   "action": "buy | sell | gift_received | gift_given | inter_se_received | inter_se_given | pledge_created | pledge_released | pledge_invoked | allotment | other",
   "shares": "number of shares acquired / sold / pledged (as printed)",
   "change_pct": "% of share capital acquired / sold (as printed, without sign)",
   "before_pct": "% holding before (as printed) — the 'Shares carrying voting rights' row (a), not the total that adds encumbrances or warrants",
   "after_pct": "% holding after (as printed) — again row (a), shares carrying voting rights",
   "value_inr": "value in rupees (as printed, or null)", "price": "price per share (as printed, or null)",
   "mode": "open market / off-market / gift / inter-se transfer / preferential allotment / pledge … (short)",
   "counterparty": "the other side if named (the donor, the pledgee bank …), else null",
   "date": "date of the transaction as printed"}}]}}

TEXT:
{text}"""


def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(v))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _in_text(v: float | None, text_nums: set[float]) -> bool:
    if v is None:
        return True
    return any(abs(n - v) <= max(0.006, abs(v) * 0.002) for n in text_nums)


def _text_numbers(text: str) -> set[float]:
    out = set()
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
        try:
            out.add(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return out


def check(entry: dict, text: str) -> dict:
    """Keep only figures printed in the filing; drop a before / after pair that doesn't add up."""
    nums = _text_numbers(text)
    out = dict(entry)
    for k in ("shares", "change_pct", "before_pct", "after_pct", "value_inr", "price"):
        v = _num(entry.get(k))
        out[k] = v if _in_text(v, nums) else None
    b, a, c = out["before_pct"], out["after_pct"], out["change_pct"]
    if b is not None and a is not None and c is not None and abs(abs(a - b) - c) > max(0.05, c * 0.15):
        out["change_pct"] = round(abs(a - b), 4)                       # the before / after pair wins over a misprint
    for k in ("before_pct", "after_pct", "change_pct"):
        if out[k] is not None and not 0 <= out[k] <= 100:
            out[k] = None
    return out


def read_pdf(conn, settings: dict, text: str, key: str, sid: str | None) -> list[dict]:
    from .extract import llm_json
    body = re.sub(r"[ \t]+", " ", text)[:12000]
    data = llm_json(conn, settings, PROMPT.format(text=body), purpose="disclosure", sid=sid,
                    cache_name=f"disclosure_{key}", max_tokens=1500)
    return [check(e, body) for e in (data.get("entries") or []) if isinstance(e, dict) and e.get("name")]


def read_pit_xml(xml: str) -> list[dict]:
    from .developments import parse_pit
    out = []
    for r in parse_pit(xml):
        t = (r["type"] or "").lower()
        action = ("buy" if t.startswith(("buy", "acq")) else "sell" if t.startswith(("sell", "sale", "disp")) else
                  "pledge_created" if "pledge" in t and "revok" not in t else "pledge_released" if "revok" in t else "other")
        if ROUTINE.search(r["mode"] or ""):
            action = "gift_received" if action == "buy" and re.search(r"gift", r["mode"] or "", re.I) else \
                     "gift_given" if action == "sell" and re.search(r"gift", r["mode"] or "", re.I) else action
        out.append({"name": r["name"], "role": r["category"] or "insider", "action": action, "shares": r["qty"],
                    "change_pct": (abs(r["post_pct"] - r["pre_pct"]) * 100 if r["post_pct"] is not None and r["pre_pct"] is not None
                                   else None),
                    "before_pct": r["pre_pct"] * 100 if r["pre_pct"] is not None else None,
                    "after_pct": r["post_pct"] * 100 if r["post_pct"] is not None else None,
                    "value_inr": r["value"], "price": (r["value"] / r["qty"]) if r["value"] and r["qty"] else None,
                    "mode": r["mode"], "counterparty": None, "pre_qty": r.get("pre_qty"), "post_qty": r.get("post_qty"),
                    "date": r["from"] + (f" – {r['to']}" if r.get("to") and r["to"] != r["from"] else "") if r["from"] else None,
                    "instrument": r["instrument"]})
    return [e for e in out if (e.get("instrument") or "Equity").lower() in
            ("equity", "equity shares", "warrants", "convertible warrants")]


# ── the plain-words event ───────────────────────────────────────────────────

VERB = {"buy": "bought", "sell": "sold", "gift_received": "received as a gift", "gift_given": "gave away as a gift",
        "inter_se_received": "received (inter-se transfer)", "inter_se_given": "transferred (inter-se)",
        "pledge_created": "pledged", "pledge_released": "released the pledge on", "pledge_invoked": "lost to a pledge invocation",
        "allotment": "was allotted", "other": "changed holding by"}


def _qty(v: float | None) -> str:
    if v is None:
        return "?"
    if v >= 1e7:
        return f"{v / 1e7:.2f} Cr"
    if v >= 1e5:
        return f"{v / 1e5:.2f} L"
    return f"{v:,.0f}"


def _inr(v: float | None) -> str:
    if v is None:
        return ""
    return f"₹{v / 1e7:,.2f} Cr" if v >= 1e7 else f"₹{v / 1e5:,.1f} L"


def _pct(v: float) -> str:
    return "<0.01%" if 0 < v < 0.01 else f"{v:.2f}%"


def _role(e: dict) -> str:
    r = (e.get("role") or "").strip()
    return r.lower() if r else "insider"


def _value(e: dict, close: float | None) -> float | None:
    if e.get("value_inr"):
        return e["value_inr"]
    if e.get("shares") and e.get("price"):
        return e["shares"] * e["price"]
    if e.get("shares") and close:
        return e["shares"] * close
    return None


def _side(action: str) -> str:
    return ("pos" if action in ("buy", "pledge_released") else "neg" if action in ("sell", "pledge_created", "pledge_invoked")
            else "neu")


def judge(entries: list[dict], *, held: bool, tracked_investor: bool, close: float | None) -> tuple[str, str]:
    """(severity, side) for the filing as a whole: the most important entry decides."""
    best, side = "low", "neu"
    rank = {"low": 0, "medium": 1, "high": 2}
    for e in entries:
        a, role = e.get("action") or "other", _role(e)
        routine = a.startswith(("gift", "inter_se")) or ROUTINE.search(e.get("mode") or "") is not None
        val = _value(e, close) or 0
        sev = "low"
        if a.startswith("pledge"):
            sev = "high" if a in ("pledge_created", "pledge_invoked") and PROMOTER.search(role) else "medium"
        elif routine or a in ("allotment", "other"):
            sev = "low"
        elif INSIDER_ROLE.search(role):
            sev = "high" if val >= SMALL_INR else "medium"
        elif role in ("designated person", "employee"):
            sev = "medium" if val >= 50 * SMALL_INR else "low"
        else:                                                          # an outside holder (SAST)
            sev = "high" if tracked_investor or (held and (e.get("change_pct") or 0) >= 2) else "medium"
        if rank[sev] > rank[best] or (rank[sev] == rank[best] and side == "neu"):
            best, side = sev, (_side(a) if not routine else "neu")
    return best, side


def words(entries: list[dict], close: float | None) -> tuple[str, str]:
    """(title ≤ 80 chars, detail): the first entry in the title, every entry in the detail."""
    lines = []
    for e in entries:
        a = e.get("action") or "other"
        parts = [f"{e.get('name') or '?'} ({_role(e)}) {VERB.get(a, a)} {_qty(e.get('shares'))} shares"]
        if e.get("change_pct") is not None:
            parts.append(f"({_pct(e['change_pct'])} of the company)")
        v = _value(e, close) if not a.startswith(("gift", "inter_se")) else None
        if v:
            parts.append(("for " if e.get("value_inr") or e.get("price") else "worth about ") + _inr(v)
                         + (f" at ₹{e['price']:,.2f}" if e.get("price") else ""))
        if e.get("counterparty"):
            parts.append(f"from / to {e['counterparty']}")
        if e.get("mode"):
            parts.append(f"— {e['mode']}")
        if e.get("date"):
            parts.append(f"on {e['date']}")
        s = " ".join(parts)
        if e.get("before_pct") is not None and e.get("after_pct") is not None:
            s += f"; holding {_pct(e['before_pct'])} → {_pct(e['after_pct'])}"
        lines.append(s + ".")
    e0 = entries[0]
    a0 = e0.get("action") or "other"
    who = re.sub(r"^(mr|mrs|ms|dr|shri|smt)\.?\s+", "", (e0.get("name") or "?").strip(), flags=re.I)
    role = _role(e0)
    title = f"{'Promoter' if PROMOTER.search(role) else role.capitalize()} {' '.join(who.split(' ')[:2]) if len(who) > 22 else who} " \
            f"{VERB.get(a0, a0)} {_qty(e0.get('shares'))} sh"
    v0 = _value(e0, close)
    if v0 and not a0.startswith(("gift", "inter_se", "pledge")):
        title += f" {'' if e0.get('value_inr') or e0.get('price') else '≈'}{_inr(v0)}"
    if e0.get("before_pct") is not None and e0.get("after_pct") is not None:
        title += f" · {_pct(e0['before_pct'])}→{_pct(e0['after_pct'])}"
    elif e0.get("change_pct") is not None:
        title += f" ({_pct(e0['change_pct'])})"
    if len(entries) > 1:
        title += f" +{len(entries) - 1} more"
    return title[:80], " ".join(lines)


# ── the pass ────────────────────────────────────────────────────────────────

class NoChange(Exception):
    """The filing is about a trading plan, a policy or a late notice — nobody's holding changed."""


def _tracked_names(settings: dict) -> list[str]:
    from .shareholding import _tracked_investors
    return [n.lower() for n in _tracked_investors()]


def waiting(conn: sqlite3.Connection, days: int = 3, limit: int = 20, again: bool = False) -> list[sqlite3.Row]:
    since = (now_ist() - timedelta(days=days)).isoformat(timespec="seconds")
    if again:                                                        # read the window again (after a reader change)
        conn.execute(f"UPDATE events SET data=json_remove(data, '$.read', '$.read_tries') WHERE type IN ({','.join('?' * len(TYPES))}) "
                     "AND COALESCE(created_at, ts) >= ? AND data IS NOT NULL", (*TYPES, since))
    rows = conn.execute(
        f"SELECT e.*, s.in_portfolio, s.in_watchlist FROM events e LEFT JOIN stocks s ON s.sid=e.sid "
        f"WHERE e.type IN ({','.join('?' * len(TYPES))}) AND e.backfill=0 AND COALESCE(e.url,'')!='' "
        "AND COALESCE(e.created_at, e.ts) >= ? AND (e.data IS NULL OR json_extract(e.data, '$.read') IS NULL) "
        "AND COALESCE(json_extract(e.data, '$.read_tries'), 0) < ? AND (e.data IS NULL OR e.data NOT LIKE '%\"copy_of\"%') "
        "ORDER BY e.id DESC LIMIT ?", (*TYPES, since, MAX_TRIES, limit)).fetchall()
    return rows


def _close(conn, sid: str | None) -> float | None:
    if not sid:
        return None
    r = conn.execute("SELECT close FROM technicals WHERE sid=?", (sid,)).fetchone()
    return r["close"] if r else None


def read_event(conn, settings: dict, http, e: sqlite3.Row) -> dict:
    url = e["url"]
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    kind, text = fetch(http, url)
    if kind == "xml":
        entries = read_pit_xml(text)
    elif kind == "pdf" and len(text.strip()) > 200:
        entries = read_pdf(conn, settings, text, key, e["sid"])
    else:
        raise RuntimeError(f"no readable text ({kind})")
    entries = [x for x in entries if x.get("shares") or x.get("change_pct") or x.get("after_pct") is not None]
    if not entries:
        raise NoChange("no holding change found in the filing")
    return {"entries": entries, "kind": kind}


def shares_out(conn, sid: str | None) -> float | None:
    """Shares outstanding: paid-up capital ÷ face value from the latest results XBRL."""
    if not sid:
        return None
    r = conn.execute("SELECT paid_up_cr, face_value FROM financials_q WHERE sid=? AND paid_up_cr>0 AND face_value>0 "
                     "ORDER BY period_end DESC LIMIT 1", (sid,)).fetchone()
    if r:
        return r["paid_up_cr"] * 1e7 / r["face_value"]
    return None                                                     # market cap ÷ price is too stale to correct a filing


def reconcile(entries: list[dict], n_shares: float | None) -> list[dict]:
    """Filers write the PIT percentage as a fraction, a percent or something else; the share count decides."""
    if not n_shares:
        return entries
    out = []
    for e in entries:
        e = dict(e)
        if e.get("shares"):
            implied = e["shares"] / n_shares * 100
            c = e.get("change_pct")
            if c is None or (abs(c - implied) > 0.02 and not implied / 3 <= c <= implied * 3):   # a unit slip, not rounding
                e["change_pct"] = round(implied, 4)
                if e.get("pre_qty") is not None and e.get("post_qty") is not None:
                    e["before_pct"], e["after_pct"] = round(e["pre_qty"] / n_shares * 100, 4), round(e["post_qty"] / n_shares * 100, 4)
                elif e.get("before_pct") is not None and e.get("after_pct") is not None and \
                        not implied / 3 <= abs(e["after_pct"] - e["before_pct"]) <= implied * 3 + 0.02:
                    e["before_pct"] = e["after_pct"] = None
        out.append(e)
    return out


def apply(conn, e: sqlite3.Row, entries: list[dict], settings: dict, tracked: list[str] | None = None) -> dict:
    close = _close(conn, e["sid"])
    entries = reconcile(entries, shares_out(conn, e["sid"]))
    tracked = tracked if tracked is not None else _tracked_names(settings)
    is_tracked = any(t in (x.get("name") or "").lower() or (x.get("name") or "").lower() in t
                     for x in entries for t in tracked if t)
    sev, side = judge(entries, held=bool(e["in_portfolio"]), tracked_investor=is_tracked, close=close)
    title, detail = words(entries, close)
    data = json.loads(e["data"]) if e["data"] else {}
    data.update(read=now_ist().isoformat(timespec="seconds"), side=side, entries=entries,
                original={"title": e["title"], "detail": (e["detail"] or "")[:400], "severity": e["severity"]})
    conn.execute("UPDATE events SET title=?, detail=?, severity=?, data=? WHERE id=?",
                 (title, detail, sev, json.dumps(data, default=str), e["id"]))
    return {"id": e["id"], "sid": e["sid"], "title": title, "severity": sev}


def run(conn: sqlite3.Connection, settings: dict, http=None, days: int = 3, limit: int = 20, again: bool = False) -> dict:
    todo = waiting(conn, days, limit, again)
    if not todo:
        return {"read": 0}
    if http is None:
        from .config import USER_AGENT
        from .util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    tracked = _tracked_names(settings)
    done, failed, out = 0, 0, []
    for e in todo:
        try:
            res = read_event(conn, settings, http, e)
            out.append(apply(conn, e, res["entries"], settings, tracked))
            done += 1
        except NoChange:
            data = json.loads(e["data"]) if e["data"] else {}
            data.update(read=now_ist().isoformat(timespec="seconds"), side="neu", entries=[],
                        original={"title": e["title"], "detail": (e["detail"] or "")[:400], "severity": e["severity"]})
            conn.execute("UPDATE events SET title=?, severity='low', data=? WHERE id=?",
                         ("Insider / SAST filing — no shares bought, sold or pledged", json.dumps(data, default=str), e["id"]))
            done += 1
        except Exception as exc:                                      # noqa: BLE001 — try again on a later tick
            data = json.loads(e["data"]) if e["data"] else {}
            data["read_tries"] = int(data.get("read_tries") or 0) + 1
            data["read_error"] = f"{exc.__class__.__name__}: {exc}"[:200]
            conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(data, default=str), e["id"]))
            failed += 1
        conn.commit()
    return {"read": done, "failed": failed, "events": out[:10]}


def _main(argv: list[str]) -> int:
    import argparse
    from .config import load_settings
    from .db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.disclosures")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--days", type=int, default=3)
    r.add_argument("--limit", type=int, default=20)
    r.add_argument("--again", action="store_true", help="read the window's filings again")
    s = sub.add_parser("show")
    s.add_argument("event_id", type=int)
    a = ap.parse_args(argv)
    conn = connect()
    if a.cmd == "run":
        print(json.dumps(run(conn, load_settings(), days=a.days, limit=a.limit, again=a.again), indent=1, ensure_ascii=False, default=str))
    else:
        e = conn.execute("SELECT * FROM events WHERE id=?", (a.event_id,)).fetchone()
        print(e["title"], "\n", e["detail"], "\n", e["severity"], "\n", e["data"])
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
