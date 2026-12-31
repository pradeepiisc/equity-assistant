"""
The external-information tool: what the people you follow say and do, outside the exchange filings.

Videos (the channels in `agent.channels`, default Financially Free and Weekend Investing)
  discover()   the channels' latest uploads (yt-dlp, members-only ones too with data/ff-notes/cookies.txt); a video is
               new when no manifest, draft or earlier attempt knows it and it was uploaded since yesterday
  worker()     one detached process at a time (a lock file): captions → English → facts (videonotes.process, the local
               model) → the draft is approved on its own (`agent.auto_approve`, default on): lines naming a company the
               tracker can't resolve are held back and listed, the rest reach notes/ and the company's Notes; the
               video's TL;DR, companies and doubts go to `video_insights` for the brief. Fresh uploads often have no
               captions for an hour or two: tried again on every evening run until 23:30, then the next evening (3 days)
  add_url()    a link you paste (Brief page or `python -m tracker.agent.external add URL`) goes the same way
Investors in the news
  investor_news()  Google News for each tracked investor (investor_watchlist.yaml) over the last 3 days; one gpt-4.1
               read names {investor, company, action} only from a headline it is given (both names must be in that
               headline); the company is resolved against the NSE / BSE lists — an event on the company when you follow
               it, else a Discovery event (e.g. "Ashish Kacholia bought into Prism (OYO)" before any filing shows it)

    python -m tracker.agent.external videos [--no-worker]    # discover and start processing
    python -m tracker.agent.external add URL [URL …]
    python -m tracker.agent.external reresolve [--since D] [--dry]   # match held-back company names again
    python -m tracker.agent.external investors
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote_plus

from ..config import ROOT
from ..db import add_event, kv_get, kv_set
from ..util import now_ist

CHANNELS = [                       # track_new: a company-ideas channel — its companies may become tracked ideas
    {"name": "Financially Free", "id": "UCkGjGT2B7LoDyL2T4pHsUqw", "cookies": True, "track_new": True},
    {"name": "WeekendInvesting", "id": "UCktNrMO9OMd-BJliAaG7xWg", "cookies": False, "track_new": False},
]
IDEA_MAX = 6                       # a video naming more companies than this is a market recap, not an idea list
STATE = ROOT / "data" / "tracker" / "agent" / "videos.json"
LOCK = ROOT / "data" / "tracker" / "agent" / "videos.lock"
LOG = ROOT / "data" / "tracker" / "logs" / "agent.log"
MAX_TRIES = 18                     # 3 evenings × 6 tries
NEWS_URL = "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
DDL = ["""CREATE TABLE IF NOT EXISTS video_insights (video_id TEXT PRIMARY KEY, channel TEXT, d TEXT, title TEXT, url TEXT,
          tldr TEXT, companies TEXT, held_back TEXT, note TEXT, created_at TEXT)"""]


def ensure(conn: sqlite3.Connection) -> None:
    for s in DDL:
        conn.execute(s)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(video_insights)")}
    for c in ("method", "for_you"):
        if c not in cols:
            conn.execute(f"ALTER TABLE video_insights ADD COLUMN {c} TEXT")


def _log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{now_ist():%Y-%m-%d %H:%M:%S} external: {msg}\n")


def channels(settings: dict) -> list[dict]:
    return (settings.get("agent") or {}).get("channels") or CHANNELS


def _state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {"videos": {}}


def _save(st: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1, ensure_ascii=False))


# ── videos ──────────────────────────────────────────────────────────────────

def list_channel(ch: dict, n: int = 6) -> list[dict]:
    from ..videonotes import COOKIES, YTDLP
    cmd = [str(YTDLP), "--flat-playlist", "--playlist-end", str(n), "--extractor-args", "youtubetab:approximate_date",
           "--no-warnings", "--print", "%(id)s|%(upload_date)s|%(availability)s|%(title)s",
           f"https://www.youtube.com/channel/{ch['id']}/videos"]
    if ch.get("cookies") and COOKIES.exists():
        cmd[1:1] = ["--cookies", str(COOKIES)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("|", 3)
        if len(parts) == 4 and len(parts[0]) == 11:
            out.append({"id": parts[0], "date": parts[1] if parts[1] != "NA" else None, "availability": parts[2],
                        "title": parts[3], "channel": ch["name"]})
    return out


def discover(settings: dict, since_days: int = 1) -> dict:
    from ..videonotes import already_known
    st = _state()
    vids = st.setdefault("videos", {})
    since = (now_ist().date() - timedelta(days=since_days)).strftime("%Y%m%d")
    new = 0
    for ch in channels(settings):
        try:
            items = list_channel(ch)
        except Exception as exc:                            # noqa: BLE001
            _log(f"{ch['name']}: listing failed: {exc}")
            continue
        for it in items:
            if it["id"] in vids or (it["date"] and it["date"] < since) or already_known(it["id"]):
                continue
            vids[it["id"]] = {"channel": ch["name"], "title": it["title"], "date": it["date"], "status": "queued", "tries": 0,
                              "url": f"https://www.youtube.com/watch?v={it['id']}", "found_at": now_ist().isoformat(timespec="seconds")}
            new += 1
    _save(st)
    return {"new": new, "pending": sum(1 for v in vids.values() if v["status"] in ("queued", "waiting"))}


def add_url(urls_text: str, start: bool = True) -> dict:
    from ..videonotes import already_known, video_ids
    st = _state()
    vids = st.setdefault("videos", {})
    added = []
    for vid, url in video_ids(urls_text):
        known = already_known(vid)
        if known and vids.get(vid, {}).get("status") != "failed":
            continue
        vids[vid] = {"channel": None, "title": None, "date": None, "status": "queued", "tries": 0, "url": url, "manual": True,
                     "found_at": now_ist().isoformat(timespec="seconds")}
        added.append(vid)
    _save(st)
    if start and added:
        start_worker()
    return {"added": added}


def pending() -> list[str]:
    return [k for k, v in _state().get("videos", {}).items() if v["status"] in ("queued", "waiting")]


def worker_running() -> bool:
    if not LOCK.exists():
        return False
    try:
        os.kill(int(LOCK.read_text().strip() or 0), 0)
        return True
    except (ValueError, ProcessLookupError, PermissionError):
        return False


def start_worker() -> bool:
    if worker_running() or not pending():
        return False
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as lf:
        subprocess.Popen([sys.executable, "-m", "tracker.agent.external", "worker"], cwd=ROOT, stdout=lf, stderr=lf,
                         start_new_session=True)
    return True


def _tldr(archive: Path) -> list[str]:
    if not archive.exists():
        return []
    m = re.search(r"## TL;DR\n(.*?)\n---", archive.read_text(), re.S)
    return [l[2:].strip() for l in (m.group(1).splitlines() if m else []) if l.startswith("- ")]


def _ff_cursor(url: str) -> None:
    """Financially Free videos also go to the end of data/ff-notes/video_urls.txt, and the cursor moves to them."""
    from ..videonotes import FF_DIR
    f = FF_DIR / "video_urls.txt"
    lines = f.read_text().rstrip("\n").split("\n") if f.exists() else []
    if url not in lines:
        lines.append(url)
        f.write_text("\n".join(lines) + "\n")
    mp = FF_DIR / "_manifest.json"
    if mp.exists():
        man = json.loads(mp.read_text())
        man["last_processed_url"], man["last_processed_line"] = url, lines.index(url) + 1
        mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))


def _followed(conn, sid: str, note_name: str | None) -> bool:
    r = conn.execute("SELECT in_portfolio, in_watchlist FROM stocks WHERE sid=?", (sid,)).fetchone()
    if r and (r["in_portfolio"] or r["in_watchlist"]):
        return True
    stem = (note_name or "").removesuffix(".md")
    return conn.execute("SELECT 1 FROM note_mentions WHERE sid=? AND note_id!=? LIMIT 1", (sid, stem)).fetchone() is not None


def keep_lines(conn, lines: list[str], channel: dict | None, note_name: str | None) -> tuple[list[str], list[str]]:
    """(kept, held back). Unresolved names are held back; so is a company you don't follow, unless the channel is a
    company-ideas channel (track_new) and the video is about a handful of companies — a market recap naming 40 large
    caps must not make them all tracked."""
    sids = {m.group(1) for l in lines for m in [re.match(r"^\$(\S+)", l)] if m}
    ideas = bool((channel or {}).get("track_new")) and len(sids) <= IDEA_MAX
    keep, held = [], []
    for line in lines:
        m = re.match(r"^\$(\S+)", line)
        if "UNRESOLVED(" in line or (m and not ideas and not _followed(conn, m.group(1), note_name)):
            held.append(line[:300])
        else:
            keep.append(line)
    return keep, held


def _channel_cfg(name: str | None) -> dict | None:
    from ..config import load_settings
    for ch in channels(load_settings()):
        if name and ch["name"].lower().replace("™", "") in name.lower().replace("™", ""):
            return ch
    return None


def finish(conn, draft: Path, auto_approve: bool = True) -> dict:
    """Hold back unresolved and not-followed company lines, record the insight, approve the draft."""
    from .. import videonotes
    ensure(conn)
    meta = json.loads((draft / "meta.json").read_text())
    tr = draft / "tracker.md"
    held = []
    if tr.exists():
        keep, held = keep_lines(conn, tr.read_text().split("\n"), _channel_cfg(meta.get("channel")), meta.get("tracker_name"))
        tr.write_text("\n".join(keep))
        if not re.search(r"^\$", "\n".join(keep), re.M):
            tr.unlink()                                     # nothing left that names a tracked company
    tldr = _tldr(draft / "archive.md")
    method = [_method(draft / "knowledge" / n) for n in meta.get("knowledge_files") or []]
    for_you = [l for l in (tr.read_text().split("\n") if tr.exists() else []) if l.startswith("$")]
    conn.execute("INSERT OR REPLACE INTO video_insights(video_id, channel, d, title, url, tldr, companies, held_back, note, "
                 "created_at, method, for_you) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                 (meta["video_id"], meta["channel"], meta["date"], meta["title"], meta["url"], json.dumps(tldr, ensure_ascii=False),
                  json.dumps(meta.get("companies") or [], ensure_ascii=False), json.dumps(held, ensure_ascii=False),
                  meta.get("tracker_name") if tr.exists() else None, now_ist().isoformat(timespec="seconds"),
                  json.dumps([m for m in method if m], ensure_ascii=False), json.dumps(for_you, ensure_ascii=False)))
    conn.commit()
    if auto_approve:
        videonotes.approve(draft.name)
        if "financially free" in (meta["channel"] or "").lower():
            _ff_cursor(meta["url"])
    return {"video": meta["video_id"], "companies": meta.get("companies"), "held_back": len(held), "approved": auto_approve}


def _method(p: Path) -> dict | None:
    """A knowledge note → {title, points (first 3)}."""
    if not p.exists():
        return None
    text = p.read_text(errors="replace")
    title = (re.search(r"^#\s+(.+)$", text, re.M) or [None, p.stem])[1]
    pts = [l[2:].strip() for l in text.split("\n") if l.startswith("- ") and not l.startswith("- **")][:3]
    return {"title": title.strip(), "points": pts}


def backfill_insights(conn) -> int:
    """Method notes and the lines for your holdings for videos recorded before those columns existed."""
    from ..config import NOTES_DIR
    from ..videonotes import FF_DIR, OTHER_DIR, slugify
    ensure(conn)
    n = 0
    for r in conn.execute("SELECT * FROM video_insights WHERE method IS NULL").fetchall():
        dest = FF_DIR if "financially free" in (r["channel"] or "").lower() else OTHER_DIR / slugify(r["channel"] or "", 40)
        method = []
        for k in sorted((dest / "knowledge").glob(f"{r['d']}-*.md")) if (dest / "knowledge").exists() else []:
            if r["title"] and r["title"][:40] in k.read_text(errors="replace"):
                method.append(_method(k))
        note = NOTES_DIR / (r["note"] or "")
        for_you = [l for l in note.read_text().split("\n") if l.startswith("$")] if r["note"] and note.exists() else []
        conn.execute("UPDATE video_insights SET method=?, for_you=? WHERE video_id=?",
                     (json.dumps([m for m in method if m], ensure_ascii=False), json.dumps(for_you, ensure_ascii=False), r["video_id"]))
        n += 1
    conn.commit()
    return n


def reresolve(conn, since: str = "2026-12-21", dry: bool = False, log=print) -> dict:
    """Videos already processed, their company names matched again (videonotes.name_candidates + the model's pick):
    lines that were held back only because the name didn't match reach the company's Notes now. Works from the cached
    extraction (data/tracker/llm/video_notes_<id>.json), so nothing is fetched or translated again. Lines kept before
    stay; new ones are added to the video's tracker note (written when the video had none)."""
    from .. import config, videonotes
    from ..config import NOTES_DIR
    from ..extract import RESPONSE_DIR
    ensure(conn)
    settings = config.load_settings()
    out = {"videos": 0, "added_lines": 0, "notes_written": [], "still_unresolved": 0}
    for r in conn.execute("SELECT * FROM video_insights WHERE d >= ? ORDER BY d", (since,)).fetchall():
        held = json.loads(r["held_back"] or "[]")
        if not any("UNRESOLVED(" in h for h in held):
            continue
        cache = RESPONSE_DIR / f"video_notes_{r['video_id']}.json"
        if not cache.exists():
            log(f"{r['video_id']}: no cached extraction — skipped")
            continue
        ex = json.loads(cache.read_text())
        short = "FF" if "financially free" in (r["channel"] or "").lower() else (r["channel"] or "")
        lines, _, unresolved = videonotes.company_lines(conn, ex, short, r["d"], r["title"] or "", settings)
        name = r["note"] or f"{r['d']}-{videonotes.slugify(short, 12)}-{videonotes.slugify(r['title'] or r['video_id'])}.md"
        keep, held2 = keep_lines(conn, lines, _channel_cfg(r["channel"]), name)
        path = NOTES_DIR / name
        old = path.read_text().split("\n") if path.exists() else []
        before = set(json.loads(r["for_you"] or "[]")) | {l for l in old if l.startswith("$")}
        new = [l for l in keep if l.startswith("$") and l not in before]
        out["videos"] += 1
        out["still_unresolved"] += len(unresolved)
        if new:
            log(f"{r['d']} {r['title'][:50]}: +{len(new)} lines ({', '.join(sorted({l.split()[0] for l in new}))})")
            out["added_lines"] += len(new)
        if dry:
            continue
        if new:
            if old:
                text = "\n".join(old).rstrip("\n") + "\n" + "\n".join(new) + "\n"
            else:
                text = (f'---\ntitle: "{short} · {(r["title"] or "")[:100]}"\nsource: {r["url"]}\nchannel: {r["channel"]}\n'
                        f'date: {r["d"]}\n---\n' + "\n".join(new) + "\n")
                out["notes_written"].append(name)
            path.write_text(text)
        elif not old:
            continue
        else:
            text = "\n".join(old)
        for_you = [l for l in text.split("\n") if l.startswith("$")]
        if for_you == json.loads(r["for_you"] or "[]") and r["note"] == name:
            continue                                     # the record already matches the note
        conn.execute("UPDATE video_insights SET note=?, for_you=?, held_back=? WHERE video_id=?",
                     (name, json.dumps(for_you, ensure_ascii=False), json.dumps(held2, ensure_ascii=False), r["video_id"]))
        conn.commit()                                    # one video at a time: never hold the database across model calls
        if short == "FF":                                # the FF manifest names the video's tracker note
            mp = videonotes.FF_DIR / "_manifest.json"
            man = json.loads(mp.read_text()) if mp.exists() else {}
            if (man.get("videos") or {}).get(r["video_id"], {}).get("tracker_note") != name and r["video_id"] in man.get("videos", {}):
                man["videos"][r["video_id"]]["tracker_note"] = name
                mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    conn.commit()
    return out


def worker() -> int:
    """Process the queued videos one after another; a video without captions yet waits for the next run."""
    from .. import config, videonotes
    from ..db import connect
    from ..jobs import tick_lock
    from ..llm_eval import LOCAL_LOCK
    if worker_running():
        return 0
    with tick_lock("videos", LOCAL_LOCK) as got:            # one local model in memory at a time (the 23:00 jobs wait)
        if not got:
            _log("worker: the local model is busy with another job — the next evening run tries again")
            return 0
        return _work(config, videonotes, connect)


def _work(config, videonotes, connect) -> int:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))
    settings = config.load_settings()
    auto = (settings.get("agent") or {}).get("auto_approve", True)
    conn = connect()
    try:
        for vid in pending():
            st = _state()
            v = st["videos"][vid]
            if v.get("next_try") and v["next_try"] > now_ist().isoformat(timespec="seconds"):
                continue
            v["tries"] = v.get("tries", 0) + 1
            try:
                draft = videonotes.process(v["url"], vid, force=bool(v.get("manual")))
                if draft is None:
                    v["status"] = "known"
                else:
                    res = finish(conn, draft, auto)
                    v.update(status="done", result=res, done_at=now_ist().isoformat(timespec="seconds"))
                    _log(f"{vid}: done {res}")
            except Exception as exc:                        # noqa: BLE001
                msg = str(exc)[:200]
                wait = re.search(r"no captions|members|membership|HTTP Error 429|format is not available|timed out", msg, re.I)
                v["error"] = msg
                v["status"] = "failed" if v["tries"] >= MAX_TRIES or (not wait and v["tries"] >= 3) else "waiting"
                v["next_try"] = (now_ist() + timedelta(minutes=9)).isoformat(timespec="seconds")
                _log(f"{vid}: {v['status']} ({v['tries']}): {msg}")
            st2 = _state()                                  # another process may have queued more meanwhile
            st2["videos"][vid] = v
            _save(st2)
    finally:
        LOCK.unlink(missing_ok=True)
        conn.close()
    return 0


def recent_insights(conn, days: int = 2, since_d: str | None = None) -> list[dict]:
    """Videos processed recently: every TL;DR point, the lines about companies you follow, the method notes."""
    ensure(conn)
    since = since_d or (now_ist().date() - timedelta(days=days)).isoformat()
    return [{"video": r["video_id"], "channel": r["channel"], "d": r["d"], "title": r["title"], "url": r["url"],
             "tldr": json.loads(r["tldr"] or "[]"), "companies": json.loads(r["companies"] or "[]"),
             "for_you": json.loads(r["for_you"] or "[]"), "method": json.loads(r["method"] or "[]"),
             "held_back": len(json.loads(r["held_back"] or "[]"))}
            for r in conn.execute("SELECT * FROM video_insights WHERE COALESCE(created_at,'')>=? OR d>=? ORDER BY d DESC, created_at DESC",
                                  (since, since))]


def insights_text(conn, since_d: str | None = None) -> str:
    out = []
    for v in recent_insights(conn, since_d=since_d):
        out.append(f"VIDEO {v['channel']} {v['d']}: {v['title']}")
        out += [f"  - {t}" for t in v["tldr"]]
        if v["for_you"]:
            out.append("  about companies the owner follows:")
            out += [f"    {l}" for l in v["for_you"][:12]]
        for m in v["method"]:
            out.append(f"  method — {m['title']}: " + " / ".join(m["points"]))
    return "\n".join(out)


def video_status() -> dict:
    st = _state().get("videos", {})
    recent = sorted(st.items(), key=lambda kv: kv[1].get("found_at", ""), reverse=True)[:12]
    return {"running": worker_running(), "pending": pending(),
            "recent": [{"id": k, **{x: v.get(x) for x in ("channel", "title", "date", "status", "tries", "error", "url")}}
                       for k, v in recent]}


# ── tracked investors in the news ───────────────────────────────────────────

ACTION_WORDS = re.compile(r"\b(stake|buys?|bought|picks?|acquires?|acquired|adds?|added|invests?|invested|holding|portfolio|"
                          r"sells?|sold|exits?|offloads?|trims?|cuts?|raises?|increases?|bets?|entry|enters)\b", re.I)
PROMPT = """These are news headlines about well-known Indian stock-market investors. For each headline that says an investor
bought, increased, sold, reduced, entered or exited a specific company's shares, return an entry. Use only what the
headline says; the investor and the company must both be named in that headline. Skip headlines about portfolios in
general, lists of many stocks without a clear action, or opinions.

Return JSON: {{"entries": [{{"i": headline number, "investor": "as in the headline", "company": "as in the headline",
"action": "bought | increased | sold | reduced | entered | exited", "detail": "stake / shares / value if the headline gives it, else empty"}}]}}

Headlines:
{lines}"""


def _headlines(http, name: str, hours: int = 72) -> list[dict]:
    q = quote_plus(f'"{name}"')
    try:
        r = http.get(NEWS_URL.format(q=q))
    except Exception:                                       # noqa: BLE001
        return []
    if r.status_code != 200:
        return []
    cutoff = now_ist() - timedelta(hours=hours)
    out = []
    for item in re.findall(r"<item>(.*?)</item>", r.text, re.S)[:25]:
        t = re.search(r"<title>(.*?)</title>", item, re.S)
        link = re.search(r"<link>(.*?)</link>", item, re.S)
        pub = re.search(r"<pubDate>(.*?)</pubDate>", item, re.S)
        src = re.search(r"<source[^>]*>(.*?)</source>", item, re.S)
        try:
            when = parsedate_to_datetime(pub.group(1)) if pub else None
        except (TypeError, ValueError):
            when = None
        if not t or (when and when < cutoff):
            continue
        title = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1))).strip()
        if not ACTION_WORDS.search(title):
            continue
        out.append({"title": title, "link": html.unescape(link.group(1).strip()) if link else "", "investor_q": name,
                    "source": html.unescape(src.group(1)) if src else "news",
                    "when": when.astimezone(now_ist().tzinfo).isoformat(timespec="minutes") if when else None})
    return out


def _named(a: str, b: str) -> bool:
    toks = [t for t in re.findall(r"[a-z]{4,}", (a or "").lower()) if t not in ("limited", "india", "industries")]
    return bool(toks) and any(t in b.lower() for t in toks)


def investor_news(conn: sqlite3.Connection, settings: dict, http=None) -> dict:
    from .. import universe
    from ..extract import llm_json
    from ..shareholding import _tracked_investors
    if http is None:
        from ..config import USER_AGENT
        from ..util import Http
        http = Http(USER_AGENT, min_interval=1.0)
    names = _tracked_investors()
    heads, seen = [], set()
    for n in names:
        for h in _headlines(http, n):
            k = h["title"].lower()[:80]
            if k not in seen:
                seen.add(k)
                heads.append(h)
    done = set(kv_get(conn, "investor_news_seen") or [])
    fresh = [h for h in heads if hashlib.sha1(h["title"].encode()).hexdigest()[:12] not in done]
    if not fresh:
        return {"headlines": len(heads), "events": 0}
    lines = "\n".join(f"{i}. {h['title']}" for i, h in enumerate(fresh[:80]))
    data = llm_json(conn, settings, PROMPT.format(lines=lines), purpose="investor_news", sid=None,
                    cache_name=f"investor_news_{hashlib.sha1(lines.encode()).hexdigest()[:16]}", max_tokens=2000)
    made = 0
    for e in data.get("entries") or []:
        try:
            h = fresh[int(e.get("i"))]
        except (TypeError, ValueError, IndexError):
            continue
        if not (_named(e.get("investor"), h["title"]) and _named(e.get("company"), h["title"])):
            continue                                        # both names must be in the headline itself
        res = universe.resolve(conn, name=e.get("company") or "")
        if not res and re.search(r"\b(stocks?|shares?|company|firm|scrip|counter)\b", e.get("company") or "", re.I):
            continue                                        # "a pharma stock": the headline hides the name
        sid = None
        if res:
            row = conn.execute("SELECT sid, in_portfolio, in_watchlist, in_notes FROM stocks WHERE sid=?", (res["sid"],)).fetchone()
            sid = row["sid"] if row and (row["in_portfolio"] or row["in_watchlist"] or row["in_notes"]) else None
            held = bool(row and row["in_portfolio"])
        else:
            held = False
        sym = res["sid"] if res else None
        action = (e.get("action") or "").lower()
        title = f"{e.get('investor')} {action} {e.get('company')}" + (f" ({sym})" if sym and not sid else "") + \
            (f" — {e['detail']}" if e.get("detail") else "")
        eid = add_event(conn, sid=sid, ts=(h["when"] or now_ist().isoformat(timespec="minutes")) + (":00" if len(h["when"] or "") == 16 else ""),
                        kind="investor", type="investor_news", severity="high" if held else "medium", title=title[:150],
                        detail=f"{h['title']} ({h['source']})", url=h["link"], source="google news",
                        data={"investor": e.get("investor"), "company": e.get("company"), "symbol": sym, "action": action,
                              "followed": bool(sid), "side": "pos" if action in ("bought", "increased", "entered") else "neg"},
                        dedupe=f"invnews:{hashlib.sha1(h['title'].encode()).hexdigest()[:16]}")
        made += bool(eid)
    kv_set(conn, "investor_news_seen", list(done | {hashlib.sha1(h["title"].encode()).hexdigest()[:12] for h in fresh})[-3000:])
    conn.commit()
    return {"headlines": len(heads), "read": len(fresh), "events": made}


def _main(argv: list[str]) -> int:
    import argparse
    from ..config import load_settings
    from ..db import connect
    ap = argparse.ArgumentParser(prog="python -m tracker.agent.external")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("videos")
    v.add_argument("--no-worker", action="store_true")
    v.add_argument("--since-days", type=int, default=1)
    a = sub.add_parser("add")
    a.add_argument("urls", nargs="+")
    sub.add_parser("worker")
    rr = sub.add_parser("reresolve")
    rr.add_argument("--since", default="2026-12-21")
    rr.add_argument("--dry", action="store_true")
    sub.add_parser("investors")
    sub.add_parser("status")
    x = ap.parse_args(argv)
    st = load_settings()
    if x.cmd == "videos":
        print(discover(st, x.since_days))
        if not x.no_worker:
            print("worker started" if start_worker() else "worker not started (running or nothing to do)")
    elif x.cmd == "add":
        print(add_url(" ".join(x.urls)))
    elif x.cmd == "worker":
        return worker()
    elif x.cmd == "reresolve":
        from .. import jobs
        print(reresolve(connect(), x.since, x.dry))
        if not x.dry:
            jobs.notes_job()
    elif x.cmd == "investors":
        print(investor_news(connect(), st))
    else:
        print(json.dumps(video_status(), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
