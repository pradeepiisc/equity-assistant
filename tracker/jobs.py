"""
Job orchestration used by the CLI, the scheduler tick and the dashboard's sync buttons.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
import traceback
from contextlib import contextmanager
from datetime import datetime, timedelta

from . import corpactions, prices, refdata, technicals, universe
from .config import PORTFOLIO_DIR, TICK_LOCK, TRACKER_DIR, USER_AGENT, load_settings
from .db import kv_get, kv_set, record_job, session
from .util import Http, now_ist


def _http() -> Http:
    return Http(USER_AGENT, min_interval=1.0)


def _run(name: str, fn, *args, record=None, **kwargs):
    """Run fn(conn) in a session and log it to job_runs (`record(result)` False → don't log a no-op)."""
    started = now_ist().isoformat(timespec="seconds")
    t0 = time.monotonic()
    print(f"▶ {name}")
    try:
        with session() as conn:
            result = fn(conn, *args, **kwargs)
            if record is None or record(result):
                record_job(conn, name, started, True, str(result)[:2000])
        print(f"✓ {name} ({time.monotonic() - t0:.1f}s) {result if result is not None else ''}")
        return result
    except Exception as exc:
        msg = f"{exc.__class__.__name__}: {exc}"
        print(f"✗ {name}: {msg}")
        traceback.print_exc()
        try:
            with session() as conn:
                record_job(conn, name, started, False, msg)
        except Exception:
            pass
        return False


# ── individual jobs ─────────────────────────────────────────────────────────

def _ensure_bse_refdata(conn, http: Http) -> int:
    if conn.execute("SELECT 1 FROM refdata WHERE exch='BSE' LIMIT 1").fetchone():
        return 0
    d = now_ist().date()
    for _ in range(10):
        if d.weekday() < 5:
            status, rows = prices.fetch_day(http, "BSE", d)
            if rows:
                return refdata.refresh_bse_from_rows(conn, rows)
        d -= timedelta(days=1)
    return 0


def _universe(conn, http: Http | None = None) -> dict:
    settings = load_settings()
    if not conn.execute("SELECT 1 FROM refdata WHERE exch='NSE' LIMIT 1").fetchone():
        http = http or _http()
        refdata.refresh_nse(conn, http)
        kv_set(conn, "nse_refdata_on", now_ist().date().isoformat())
    if http is not None:
        _ensure_bse_refdata(conn, http)
    from . import notes
    notes.index(conn)
    summary = universe.sync_universe(conn, settings["accounts"])
    from .discovery import not_only_sql
    # back-fill any stock without price history from the cached bhavcopy files
    # (new holdings, watchlist entries or note mentions — however they were added)
    missing = [r["sid"] for r in conn.execute(
        f"SELECT s.sid FROM stocks s WHERE {not_only_sql('s')} AND NOT EXISTS (SELECT 1 FROM prices p WHERE p.exch = s.price_exch "
        "AND (p.code = COALESCE(CASE WHEN s.price_exch='NSE' THEN s.nse_symbol ELSE s.bse_code END, '') "
        "OR p.isin = s.isin))")]
    if missing and conn.execute("SELECT 1 FROM trading_days WHERE rows > 0 LIMIT 1").fetchone():
        summary["backfilled"] = missing
        summary["replayed_rows"] = prices.replay(conn, missing)
    kv_set(conn, "universe_synced_at", now_ist().isoformat(timespec="seconds"))
    kv_set(conn, "holdings_mtime", _holdings_mtime())
    return summary


def _holdings_mtime() -> float:
    settings = load_settings()
    m = 0.0
    for acct in settings["accounts"]:
        hf = PORTFOLIO_DIR / acct / "holdings" / "holdings.json"
        if hf.exists():
            m = max(m, hf.stat().st_mtime)
    from .config import ROOT
    wl = ROOT / "watchlist.yaml"                 # an edited watchlist re-syncs the universe too
    return max(m, wl.stat().st_mtime if wl.exists() else 0.0)


def init():
    def _init(conn):
        http = _http()
        n = refdata.refresh_nse(conn, http)
        b = _ensure_bse_refdata(conn, http)
        s = _universe(conn, http)
        return {"nse_refdata": n, "bse_refdata": b, **{k: v for k, v in s.items() if k != "unresolved"},
                "unresolved": len(s.get("unresolved", []))}
    return _run("init", _init)


def prices_job(days: int | None = None, until=None):
    def _prices(conn):
        settings = load_settings()
        http = _http()
        summary = prices.sync(conn, http, days or settings["technicals"]["history_days"], until=until)
        summary["corp_actions"] = corpactions.sync(conn, http)
        return summary
    return _run("prices", _prices)


def prune_events(conn, days: int = 7) -> dict:
    """Move accounted-for events older than `days` into events_archive and drop them from the live feed.

    Accounted for = the data already lives in its own table: technical/price/note/movers/system snapshots,
    deals and shareholding (their tables hold the rows), and filings whose document was extracted
    (documents / results_reviews / orders). Insider, SAST, pledge and never-extracted filings stay.
    """
    cutoff = (now_ist() - timedelta(days=days)).date().isoformat()
    absorbed = (
        "events.kind IN ('technical','price','note','movers','system','deal','shareholding','valuation','policy') "
        "OR EXISTS(SELECT 1 FROM documents d WHERE d.event_id=events.id AND d.status IN ('extracted','duplicate','irrelevant')) "
        "OR (events.type='results' AND EXISTS(SELECT 1 FROM results_reviews r WHERE r.event_id=events.id)) "
        "OR (events.type='order_win' AND EXISTS(SELECT 1 FROM orders o WHERE o.event_id=events.id))"
    )
    moved = conn.execute(
        f"INSERT OR IGNORE INTO events_archive SELECT * FROM events WHERE d < ? AND ({absorbed})",
        (cutoff,)).rowcount
    dropped = conn.execute(
        f"DELETE FROM events WHERE d < ? AND ({absorbed})", (cutoff,)).rowcount
    return {"archived": moved, "deleted": dropped}


def signals_job():
    def _signals(conn):
        cfg = load_settings()["technicals"]
        live_since = kv_get(conn, "live_since")
        latest = technicals.latest_trading_day(conn)
        first_run = live_since is None
        if first_run and latest:
            # first run: only the latest session's events go to the inbox; older ones are history
            live_since = latest.isoformat()
            kv_set(conn, "live_since", live_since)
            kv_set(conn, "initial_run_until", now_ist().isoformat(timespec="seconds"))
        res = technicals.update_all(conn, cfg, live_since)
        from . import notes
        res["note_levels_hit"] = notes.check_levels(conn, live_since)
        from . import breadth, portfolio_history
        res["portfolio_history"] = portfolio_history.refresh(conn, log=lambda *_: None)
        res["breadth"] = breadth.refresh(conn, latest.isoformat() if latest else None)
        from . import breakouts
        try:
            res["breakouts"] = breakouts.refresh(conn, latest.isoformat() if latest else None)
        except Exception as exc:                       # the card must never hold the signals job back
            res["breakouts"] = f"failed: {exc.__class__.__name__}: {exc}"
        try:
            res["events_pruned"] = prune_events(conn)
        except Exception as exc:                       # pruning must never hold the signals job back
            res["events_pruned"] = f"failed: {exc.__class__.__name__}: {exc}"
        kv_set(conn, "signals_at", now_ist().isoformat(timespec="seconds"))
        return res
    return _run("signals", _signals)


def feeds_job(only: list[str] | None = None):
    from . import feeds

    def _feeds(conn):
        return feeds.poll(conn, _http(), load_settings(), only=only)
    return _run("feeds", _feeds)


def catch_up_job(force: bool = False):
    from . import feeds

    def _cu(conn):
        return feeds.catch_up(conn, _http(), load_settings(), force=force)
    return _run("catch_up", _cu, record=lambda r: "skipped" not in r)


def disclosures_job():
    """Insider, SAST and pledge filings read into who / bought or sold / how many / stake before → after (disclosures.py)."""
    from . import disclosures

    def _d(conn):
        return disclosures.run(conn, load_settings(), http=_http())
    return _run("disclosures", _d, record=lambda r: bool(r) and bool(r.get("read") or r.get("failed")))


def deals_job():
    from . import deals

    def _deals(conn):
        return deals.sync(conn, _http(), load_settings())
    return _run("deals", _deals)


def shareholding_job():
    from . import holders, shareholding

    def _sh(conn):
        res = shareholding.sync(conn, load_settings())
        res["holders"] = holders.sync_screener(conn)
        kv_set(conn, "shareholding_files_sig", shareholding.files_signature())
        return res
    return _run("shareholding", _sh)


def holders_nse_job():
    """Named holders from NSE shareholding-pattern XBRL filings of tracked stocks."""
    from . import holders

    def _h(conn):
        return holders.fetch_nse(conn, _http())
    return _run("holders", _h)


def results_job():
    """Quarterly numbers from NSE results XBRL of tracked stocks (no LLM)."""
    from . import financials

    def _r(conn):
        return financials.fetch(conn, _http())
    return _run("results", _r)


def history_job(limit: int = 3):
    from . import financials

    def _h(conn):
        return financials.backfill_history(conn, _http(), limit=limit)
    return _run("history", _h, record=lambda r: bool(r.get("stocks")))


def reconcile_job(limit: int = 3):
    """Tracked NSE stocks whose latest due quarter / half-year is missing: NSE's per-company results list again."""
    from . import financials

    def _rc(conn):
        return financials.reconcile(conn, _http(), limit=limit)
    return _run("reconcile", _rc, record=lambda r: bool(r.get("checked")))


def documents_job(max_seconds: float | None = None, llm: bool | None = None):
    """Filings → PDFs → relevant pages → LLM extraction within the daily budget."""
    from . import documents

    def _d(conn):
        settings = load_settings()
        if llm is not None:
            settings["llm"]["enabled"] = llm
        # its own lock: a CLI `docs` run and the scheduler must never extract the same PDF twice
        with tick_lock("documents", TRACKER_DIR / "docs.lock") as got:
            if not got:
                return {"skipped": "documents already running"}
            return documents.run(conn, _http(), settings, max_seconds=max_seconds)

    def worth_logging(r):
        return bool(r) and any(r.get(k) for k in ("discovered", "discovered_disk", "downloaded", "prepared", "orders_text")) or \
            bool(r and ((r.get("extracted") or {}).get("done") or (r.get("extracted_backfill") or {}).get("done"))) or \
            bool(r and (r.get("insights") or {}).get("points")) or \
            bool(r and (r.get("notes_backfill") or {}).get("companies"))
    return _run("documents", _d, record=worth_logging)


def bse_job():
    """BSE-only stocks: one due company via the Screener page in Chrome (gentle; see bse_fallback.py)."""
    from . import bse_fallback

    def _b(conn):
        return bse_fallback.run(conn, load_settings())
    return _run("bse_fallback", _b, record=lambda r: bool(r) and "skipped" not in r)


def _pending_results(conn) -> int:
    from .financials import xbrl_due_sql
    return conn.execute(
        "SELECT COUNT(*) FROM feed_items f WHERE f.feed='results' AND f.sid IS NOT NULL AND f.url LIKE '%.xml' "
        f"AND {xbrl_due_sql('f')}").fetchone()[0]


def _pending_shp(conn) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM feed_items f LEFT JOIN shp_filings p ON p.url=f.url WHERE f.feed='shareholding' "
        "AND f.sid IS NOT NULL AND f.url LIKE '%.xml' AND p.url IS NULL").fetchone()[0]


def notes_job():
    def _notes(conn):
        return _universe(conn)
    return _run("notes", _notes)


def alerts_job(push: bool = True):
    from . import alerts

    def _alerts(conn):
        return alerts.process(conn, load_settings(), push=push)
    return _run("alerts", _alerts, record=lambda r: bool(r and (r.get("created") or r.get("pushed") or r.get("held"))))


def universe_job():
    return _run("universe", lambda conn: _universe(conn, _http()))


def sectors_job():
    """A sector card for each held or watched company not tagged yet (sectors.py, once per company): the tag waits for
    your confirmation on the Sectors page, with one inbox event. Nothing to do (the usual case) costs one query."""
    from . import sectors
    return _run("sectors", lambda conn: sectors.ensure_tags(conn, ask=True),
                record=lambda r: bool(r and (r.get("lists") or r.get("ai"))))


def refdata_job():
    """NSE's equity master (symbols, ISINs, series) once a day. ISINs change on splits and face-value changes and new
    listings arrive; a stale master makes the NSE and BSE rows of one company disagree (KMEW, Nov 2026). The universe
    is re-synced right after, which merges any company that became two stock rows."""
    def _ref(conn):
        kv_set(conn, "nse_refdata_tried_at", now_ist().isoformat(timespec="seconds"))
        conn.commit()                 # a failed download retries an hour later, not on every tick
        n = refdata.refresh_nse(conn, _http())
        kv_set(conn, "nse_refdata_on", now_ist().date().isoformat())
        conn.commit()                 # the master is its own transaction; the universe sync below is another
        s = _universe(conn)
        return {"nse_refdata": n, **{k: v for k, v in s.items() if k in ("merged", "total")}}
    return _run("refdata", _ref)


# ── single-instance lock ────────────────────────────────────────────────────
# The dashboard's poll loop, the LaunchAgent and a manual "Refresh now" may all try to tick;
# an OS file lock (released automatically if the process dies) lets exactly one run.

@contextmanager
def tick_lock(source: str, path=None):
    TRACKER_DIR.mkdir(parents=True, exist_ok=True)
    fh = open(path or TICK_LOCK, "a+")
    try:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        fh.seek(0)
        fh.truncate()
        fh.write(json.dumps({"pid": os.getpid(), "source": source,
                             "started": now_ist().isoformat(timespec="seconds")}))
        fh.flush()
        try:
            yield True
        finally:
            fh.seek(0)
            fh.truncate()
            fcntl.flock(fh, fcntl.LOCK_UN)
    finally:
        fh.close()


def lock_holder() -> dict | None:
    """Who is running a tick right now (None when nobody is). Reads the holder's note; never locks."""
    try:
        info = json.loads(TICK_LOCK.read_text() or "{}")
    except (OSError, ValueError):
        return None
    pid = info.get("pid")
    if not pid:
        return None
    try:
        os.kill(pid, 0)          # still alive? (a crashed holder leaves its note behind)
    except ProcessLookupError:
        return None
    except PermissionError:
        pass
    return info


# ── scheduler tick ──────────────────────────────────────────────────────────

def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def _after(now: datetime, hm: str) -> bool:
    h, m = _hm(hm)
    return (now.hour, now.minute) >= (h, m)


def _expected_session(now: datetime, eod_after: str):
    """Latest weekday whose bhavcopy should already be published."""
    d = now.date()
    if not (d.weekday() < 5 and _after(now, eod_after)):
        d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def feed_cadence(now: datetime, feed: str, sch: dict) -> int | None:
    """Minutes between polls of `feed` right now (None = outside the polling window)."""
    if not (_after(now, sch["feeds_from"]) and not _after(now, sch["feeds_to"])):
        return None
    market = now.weekday() <= 5 and _after(now, sch["market_from"]) and not _after(now, sch["market_to"])
    if feed in ("announcements", "bse_announcements") and market:
        return int(sch["announcements_every_min"])
    return int(sch["feeds_every_min"])


def due_feeds(conn, now: datetime, sch: dict) -> list[str]:
    from .feeds import FEEDS

    due = []
    for feed in FEEDS:
        every = feed_cadence(now, feed, sch)
        if every is None:
            continue
        last = kv_get(conn, f"feed_polled:{feed}")
        # 15% slack so a tick that lands a few seconds early still polls on schedule
        if not last or (now - datetime.fromisoformat(last)).total_seconds() >= every * 60 * 0.85:
            due.append(feed)
    return due


def tick(push: bool = True, source: str = "cli", force: bool = False):
    """One scheduler pass. Safe to call every minute: each job runs only when it is due.

    `force` polls every feed regardless of cadence (the dashboard's "Refresh now").
    Returns "skipped" when another process is already ticking.
    """
    with tick_lock(source) as got:
        if not got:
            holder = lock_holder() or {}
            print(f"tick skipped — already running ({holder.get('source', '?')} since {holder.get('started', '?')})")
            return "skipped"
        started = now_ist()
        ran: list[str] = []
        ok = True
        try:
            ran = _tick(push, force)
        except Exception as exc:  # keep the history even when a pass dies
            ok = False
            ran.append(f"error: {exc.__class__.__name__}: {exc}")
            traceback.print_exc()
        finally:
            entry = {"source": source, "started": started.isoformat(timespec="seconds"),
                     "finished": now_ist().isoformat(timespec="seconds"), "ok": ok, "ran": ran,
                     "secs": round((now_ist() - started).total_seconds(), 1)}
            try:
                with session() as conn:
                    kv_set(conn, "tick_last", entry)
                    hist = (kv_get(conn, "tick_history") or [])[-79:]
                    kv_set(conn, "tick_history", hist + [entry])
            except Exception:
                pass
        return ok


def _sh_signature() -> str:
    from .shareholding import files_signature
    return files_signature()


def _tick(push: bool, force: bool) -> list[str]:
    from . import notes

    settings = load_settings()
    sch = settings["schedule"]
    now = now_ist()
    weekday = now.weekday() < 5
    ran: list[str] = []

    with session() as conn:
        holdings_changed = _holdings_mtime() != (kv_get(conn, "holdings_mtime") or 0)
        notes_changed = notes.changed(conn)
        last_eod = technicals.latest_trading_day(conn)
        deals_done = kv_get(conn, "deals_done_for")
        sh_done = kv_get(conn, "shareholding_synced_on")
        sh_sig_changed = kv_get(conn, "shareholding_files_sig") != _sh_signature()
        exp = _expected_session(now, sch["eod_after"]).isoformat()
        holiday_checked = conn.execute(
            "SELECT 1 FROM trading_days WHERE d=? AND rows=0 GROUP BY d HAVING COUNT(*)=2", (exp,)).fetchone() is not None
        feeds_due = due_feeds(conn, now, sch)
        tried = kv_get(conn, "nse_refdata_tried_at")
        refdata_due = kv_get(conn, "nse_refdata_on") != now.date().isoformat() and \
            (not tried or (now - datetime.fromisoformat(tried)).total_seconds() >= 3600)

    if holdings_changed or notes_changed:
        universe_job()
        signals_job()
        ran += ["universe", "signals"]
        res = sectors_job()                 # new holdings / watchlist stocks: suggest a sector card, ask once
        if res and (res.get("lists") or res.get("ai")):
            ran.append(f"sectors:{res['lists'] + res['ai']} to confirm")
    if refdata_due and (_after(now, sch["feeds_from"]) or force):
        res = refdata_job()
        ran.append("refdata" + (f":merged {','.join(res['merged'])}" if res and res.get("merged") else ""))

    if force:
        from .feeds import FEEDS
        feeds_due = list(FEEDS)
    if feeds_due:
        feeds_job(only=feeds_due)
        ran.append("feeds:" + ",".join(feeds_due))
    if _after(now, sch["feeds_from"]) or force:     # also the first tick after the laptop wakes
        res = catch_up_job(force=force)
        if res and "skipped" not in res:
            got = sum((res.get(i) or {}).get("tracked", 0) + (res.get(i) or {}).get("results_tracked", 0)
                      for i in ("equities", "sme"))
            ran.append(f"catch-up:{got}" if "error" not in res else "catch-up:error")

    res = disclosures_job()             # insider / SAST / pledge filings in plain words, before the alerts go out
    if res and res.get("read"):
        ran.append(f"disclosures:{res['read']}")

    if weekday and _after(now, sch["deals_after"]) and deals_done != now.date().isoformat():
        deals_job()
        ran.append("deals")

    expected = _expected_session(now, sch["eod_after"])
    if last_eod is None or (last_eod < expected and not holiday_checked):
        res = prices_job(until=expected)
        ran.append("prices")
        if res and (res.get("NSE") or res.get("BSE")):
            signals_job()
            ran.append("signals")

    if sh_done != now.date().isoformat() or sh_sig_changed:
        shareholding_job()
        ran.append("shareholding")

    with session() as conn:
        shp_pending = _pending_shp(conn)
        res_pending = _pending_results(conn)
    if shp_pending:
        holders_nse_job()
        ran.append(f"holders:{shp_pending}")
    if res_pending:
        results_job()
        ran.append(f"results:{res_pending}")
    with session() as conn:
        from .financials import HIST_KEY
        hist_pending = conn.execute(
            "SELECT COUNT(*) FROM stocks WHERE nse_symbol IS NOT NULL AND (in_portfolio=1 OR in_watchlist=1) "
            f"AND NOT EXISTS (SELECT 1 FROM kv WHERE k='{HIST_KEY}' || sid AND (v NOT LIKE '%retry_after%' OR "
            "json_extract(v, '$.retry_after') > ?))", (now.isoformat(timespec="seconds"),)).fetchone()[0]
    if hist_pending:
        res = history_job()
        ran.append(f"history:{(res or {}).get('stocks', 0)}")
    elif _after(now, sch["feeds_from"]) and not _after(now, sch["feeds_to"]):
        with session() as conn:
            from .financials import reconcile_candidates
            rc_due = bool(reconcile_candidates(conn))
        if rc_due:
            res = reconcile_job()
            if res and res.get("filings"):
                ran.append(f"reconcile:{res['filings']}")

    if settings.get("zones", {}).get("enabled", True):
        res = zones_job()
        if res and "skipped" not in res:
            ran.append(f"zones:{res.get('stocks', 0)}" + (f", {res['situations']} to decide" if res.get("situations") else "")
                       + (f", {res['ai']} AI" if res.get("ai") else ""))

    if settings.get("intraday", {}).get("enabled", True):    # intraday paper test (intraday.py): paper trades, no orders
        res = intraday_job()
        if res:
            ran.append("intraday:" + (f"{res['trades']} trades at {res['at']}" if "at" in res else "")
                       + (f" finished {','.join(str(x.get('d')) for x in res.get('finished', []))}" if res.get("finished") else ""))

    if settings.get("thesis", {}).get("enabled", True):      # thesis analyst, shadow mode: tables only, read by pm
        res = thesis_job()
        if res and res.get("evaluated"):
            ran.append(f"thesis:{res['evaluated']} checked, {res.get('changed', 0)} changed")

    if settings.get("conviction", {}).get("enabled", True):  # conviction adds, shadow mode: tables + ledger rows only
        res = conviction_job()
        if res and res.get("new"):
            ran.append(f"conviction:{res['new']} new")

    if settings.get("developments", {}).get("enabled", True):   # promoter / investor / capital / KPI developments
        res = developments_job()
        if res and any(res.get(k) for k in ("pit_rows", "deals", "holders", "events")):
            ran.append("developments:" + ",".join(f"{k} {res[k]}" for k in ("pit_rows", "deals", "holders", "events") if res.get(k)))

    if settings.get("allocation", {}).get("enabled", True):  # allocation agent, shadow: paper book + ledger rows only
        res = alloc_job()
        if res and "skipped" not in res:
            ran.append(f"alloc:{res.get('calls', 0)} calls, session {res.get('session')}")

    res = ledger_job()
    if res and (res.get("swing_new") or res.get("scored")):
        ran.append(f"ledger:{res.get('swing_new', 0)} new, {res.get('scored', 0)} scored")

    if settings.get("pm", {}).get("enabled", True):          # portfolio manager, shadow mode: tables only, no alerts
        res = pm_job()
        if res and res.get("new"):
            ran.append(f"pm:{res['new']} new for {res.get('d')}")

    res = tomorrow_warm_job()            # the Tomorrow page's list for the new session, built once so the page opens at once
    if res and res.get("built"):
        ran.append(f"tomorrow:{res.get('secs')}s")

    if settings.get("review", {}).get("enabled", True):      # self-review, shadow: md + tables + one low event, every 5th session
        res = review_job()
        if res:
            ran.append(f"review:{res['as_of']}")

    alerts_job(push=push)

    # BSE-only fallback and documents last, so neither delays the alerts above; their events alert right after
    if settings["screener_fallback"].get("enabled", True):
        res = bse_job()
        if res and "skipped" not in res:
            ran.append(f"bse:{res.get('sid', '')}")
    if settings["documents"].get("enabled", True):
        res = documents_job()
        if res:
            done = (res.get("extracted") or {}).get("done", 0) + (res.get("extracted_backfill") or {}).get("done", 0)
            nb = (res.get("notes_backfill") or {}).get("companies", 0)
            ran.append("documents" + (f":{done} extracted" if done else "") + (f":{nb} notes" if nb else ""))
    if settings["llm"].get("enabled", True) and settings.get("valuation", {}).get("auto", True):
        res = valuations_job()
        if res and res.get("written"):
            ran.append(f"valuations:{res['written']}")
    if settings["llm"].get("enabled", True) and settings.get("pe", {}).get("auto_tag", True):
        res = pe_types_job()
        if res and res.get("tagged"):
            ran.append(f"pe_types:{res['tagged']}")
    if settings.get("pe", {}).get("watch", True):
        with session() as conn:
            day = technicals.latest_trading_day(conn)
            watched = kv_get(conn, "scenario_watch_day")
        if day and watched != day.isoformat():
            res = scenario_watch_job(day.isoformat())
            if res:
                ran.append(f"watch:{res.get('events', 0)} events")
    # without the model, whenever due: the PIB list every 3 hours in the feed window, the movers scan after prices
    with session() as conn:
        last_pib = kv_get(conn, "policy_polled_at")
    if (force or (_after(now, sch["feeds_from"]) and not _after(now, sch["feeds_to"]))) and \
            (not last_pib or (now - datetime.fromisoformat(last_pib)).total_seconds() >= 60 * policy_every(settings)):
        res = policy_job(fetch=True, match=False)
        if res and res.get("new"):
            ran.append(f"policy:{res['new']} new")
    res = movers_job(explain=False)
    if res and res.get("movers") and res.get("pending") == res.get("movers"):
        ran.append(f"movers:{res['movers']}")
    # the local model (free, a few minutes a call): one task a tick, so it never holds the 3-minute polls for long
    res = local_model_job()
    if res:
        ran.append(res)
    res = ff_login_job()
    if res:
        ran.append(res)
    res = ff_master_job()
    if res:
        ran.append(res)
    res = quality_job()
    if res:
        ran.append(res)
    res = quality_recheck_job()
    if res:
        ran.append(res)
    res = ff_concall_job()
    if res:
        ran.append(res)
    res = ff_orders_job()
    if res:
        ran.append(res)
    res = ff_mood_job()
    if res:
        ran.append(res)
    transcripts_ready_check()
    alerts_job(push=push)       # cheap: picks up new events and filings the AI read just settled to medium/high
    return ran


def zones_job(force: bool = False, ai: bool | None = None, only: list[str] | None = None):
    """Every 15 minutes in market hours: a reading of every held and watched stock (live.py), then each one's price
    zone and hold / add / exit verdict (zones.py). Between readings a tick only finishes AI verdicts still waiting.
    `force` re-evaluates now (and reads prices when the market is open)."""
    from . import live, zones

    def _z(conn):
        settings = load_settings()
        now = now_ist()
        is_due = live.due(conn, now, settings)
        waiting = kv_get(conn, "zones_ai_waiting") or 0
        if not (is_due or waiting or force):
            return {"skipped": "not due"}
        res = {}
        if is_due or (force and live.market_open(now, settings)):
            res["fetch"] = live.fetch(conn, _http(), settings)
            conn.commit()
        res.update(zones.run(conn, settings, now=now, ai=ai, only=only))
        return res
    return _run("zones", _z, record=lambda r: bool(r) and "skipped" not in r)


def intraday_job():
    """The intraday paper test (intraday.py) after each reading: today's paper trades, the Today line; after the close
    the day's report, the checkpoints after counted days 5 and 10 and the 15-day report (a high event). No orders."""
    from . import intraday
    return _run("intraday", lambda conn: intraday.step(conn), record=lambda r: bool(r) and bool(r.get("finished")))


def tomorrow_warm_job():
    """Build the Tomorrow list when the latest session has none cached yet (a fresh one takes ~15 s)."""
    from . import tomorrow

    def _t(conn):
        day = tomorrow.latest_day(conn)
        kv = kv_get(conn, tomorrow.KV_KEY) or {}
        n = conn.execute("SELECT COUNT(*) FROM prices WHERE d=?", (day,)).fetchone()[0] if day else 0
        if not day or (kv.get("h") and kv["h"][0] == day and kv["h"][2] == n):
            return {"built": False}
        return {"built": True, **tomorrow.warm(conn)}
    return _run("tomorrow", _t, record=lambda r: bool(r) and bool(r.get("built")))


def ledger_job(force: bool = False):
    """Proposals and outcomes (ledger.py): the swing plans' GTTs are written down, and each call is scored once the
    sessions after it are in. No model; cheap unless a new session's prices arrived."""
    from . import ledger
    return _run("ledger", lambda conn: ledger.run(conn, force=force),
                record=lambda r: bool(r) and bool(r.get("swing_new") or r.get("scored")))


def thesis_job(force: bool = False):
    """The thesis analyst (thesis.py): every stock once a trading day, else only those with new records; open
    challenges answered. Rules; gpt-4.1 only to phrase a state change."""
    from . import thesis
    return _run("thesis", lambda conn: thesis.run(conn, load_settings(), force=force),
                record=lambda r: bool(r) and bool(r.get("changed") or r.get("answered")))


def conviction_job(force: bool = False):
    """Conviction adds (conviction.py): held stocks with strong business evidence and a low weight, once a trading
    day after the close, written to the ledger as agent 'conviction'. Rules only, no model."""
    from . import conviction
    return _run("conviction", lambda conn: conviction.run(conn, load_settings(), force=force),
                record=lambda r: bool(r) and "skipped" not in r)


def developments_job(force: bool = False):
    """Developments (developments.py) every 30 minutes: new PIT XMLs read (30 a pass), promoter / investor deals,
    holder changes between quarters, capital raised, operating updates — for the valuation memo, the thesis repairs
    and the allocation agent. Rules only, no model."""
    from . import developments
    def _d(conn):
        last = kv_get(conn, "developments_last")
        if not force and last and datetime.fromisoformat(last) > now_ist() - timedelta(minutes=30):
            return {"skipped": "ran " + last}
        out = developments.build(conn, load_settings())
        kv_set(conn, "developments_last", now_ist().isoformat(timespec="seconds"))
        return out
    return _run("developments", _d, record=lambda r: bool(r) and "skipped" not in r)


def alloc_job(force: bool = False):
    """The allocation agent (allocation.py), shadow: once a session after the close — adds on 52-week highs up to 5%,
    trims to 0.5% or exits on quiet 52-week lows by thesis state, re-entries; run 2 (from 18 Dec 2026) adds the rotation
    back-test's rules (X2 / H2 / T2 / A5 / E1) and a gpt-4.1 company review of every order; three books (agent, rules,
    frozen), the ledger (agents 'alloc', 'alloc_rules') and data/tracker/alloc/ reports; milestones after paper sessions
    10, 20 and 30 (milestone-N.md + a macOS notification). No orders."""
    from . import allocation
    return _run("alloc", lambda conn: allocation.run(conn, load_settings(), force=force),
                record=lambda r: bool(r) and "skipped" not in r)


def pm_job(force: bool = False):
    """The portfolio manager (pm.py): one decision per stock and book for the session you act in, from the ledger's
    proposals, the swing book and the risk vetoes. Rules only, unless a decision changed (then one phrasing call)."""
    from . import pm
    return _run("pm", lambda conn: pm.run(conn, load_settings(), force=force),
                record=lambda r: bool(r) and bool(r.get("new")))


def review_job(force: bool = False):
    """The self-review (review.py), shadow: every 5th trading day once that session is scored — the hypotheses tested,
    data checked, review-<date>.md, tables and one low-severity event. It never changes a rule or a prompt."""
    from . import review
    return _run("review", lambda conn: review.scheduled(conn, force=force), record=lambda r: bool(r))


def policy_every(settings: dict) -> int:
    from .policy import EVERY_MIN
    return int(settings.get("policy", {}).get("every_min", EVERY_MIN))


def policy_job(fetch: bool = True, match: bool = True):
    """PIB releases → policy events for the tracked companies they can move (policy.py, local model)."""
    from . import policy

    def _p(conn):
        res = policy.run(conn, _http(), load_settings(), fetch=fetch, max_match=1 if match else 0)
        if fetch and "error" not in res:
            kv_set(conn, "policy_polled_at", now_ist().isoformat(timespec="seconds"))
        return res
    return _run("policy", _p, record=lambda r: bool(r.get("new") or r.get("matched") or r.get("error") or r.get("failed")))


def movers_job(explain: bool = True):
    """The session's unusual price moves among held and watched stocks, with the trigger (movers.py)."""
    from . import movers

    def _m(conn):
        return movers.run(conn, _http(), load_settings(), explain=explain)
    return _run("movers", _m, record=lambda r: bool(r.get("explained") or r.get("error")))


def local_model_job() -> str | None:
    """One local-model task in the evening window (17:00-21:00): movers' reasons, PIB policy matching,
    or company profiles. Outside the evening window, local LLMs do not run to prevent background fan noise."""
    from . import localllm, movers, policy
    from .llm_eval import LOCAL_LOCK, in_window

    settings = load_settings()
    if not settings["llm"].get("enabled", True) or not in_window(settings) or not localllm.available(settings):
        return None
    with tick_lock("tick", LOCAL_LOCK) as got:   # one model in memory at a time
        if not got:
            return None
        with session() as conn:
            movers_left = movers.pending_reasons(conn)
            policy_left = policy.pending(conn)
        res_str = None
        if movers_left:
            res = movers_job(explain=True)
            res_str = f"movers:{(res or {}).get('explained', 0)} explained"
        elif policy_left:
            res = policy_job(fetch=False, match=True)
            res_str = f"policy:{(res or {}).get('events', 0)} cards" if res else None
        else:
            res = profiles_job()
            if res and res.get("profiles"):
                res_str = f"profiles:{sum(1 for p in res['profiles'] if p.get('written'))}"
        localllm.unload(settings)
        return res_str


def ff_login_job() -> str | None:
    """Keeps the FF member login alive once a day (ff_client.keep_alive): a fresh tool cookie, the 30-day login token
    pushed on, cookies.txt written back. Only once the cookie file exists."""
    from . import ff_client
    if not ff_client.COOKIES.exists():
        return None
    try:
        with session() as conn:
            res = ff_client.keep_alive(conn)
    except Exception as exc:
        return f"ff_login:failed {exc.__class__.__name__}"
    if res is None:
        return None
    return "ff_login:renewed" if res.get("ok") else f"ff_login:{res.get('error', 'failed')[:60]}"


def ff_master_job() -> str | None:
    """FF Master Tracker pull (ff_master.py): weekly, only once the member cookie file exists; never holds the tick."""
    from . import ff_master
    if not ff_master.COOKIES.exists():
        return None
    try:
        with session() as conn:
            if not ff_master.due(conn):
                return None
            res = ff_master.run(conn)
    except Exception as exc:
        return f"ff_master:failed {exc.__class__.__name__}"
    return f"ff_master:{res.get('stocks', 0)} stocks" if res.get("ok") else f"ff_master:{res.get('error', 'failed')[:60]}"


def quality_job() -> str | None:
    """Our business-quality grade (quality.py): one followed stock a tick, new ones first, then any older than 30 days.
    Waits for the rule fitted on FF's grades (data/tracker/quality/rule.json, `python -m tracker quality --validate`)."""
    from . import quality
    if not (TRACKER_DIR / "quality" / "rule.json").exists():
        return None
    try:
        with session() as conn:
            res = quality.refresh(conn, limit=1)
    except Exception as exc:
        return f"quality:failed {exc.__class__.__name__}"
    if res["sids"]:
        return f"quality:{','.join(res['sids'])}"
    try:                                     # nothing to grade: keep the Screener pages of FF's other stocks fresh
        with session() as conn:
            done = quality.refresh_ff_pages(conn, limit=1)
    except Exception as exc:
        return f"quality_pages:failed {exc.__class__.__name__}"
    return f"quality_pages:{','.join(done)}" if done else None


def quality_recheck_job() -> str | None:
    """Weekly re-check of our quality rule against FF's grades (quality_validate.weekly, ~30 s): report + proposal;
    the rule in use changes only with `python -m tracker quality --adopt`."""
    from . import quality_validate
    if not quality_validate.RULE.exists():
        return None
    try:
        with session() as conn:
            if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='ff_mt_stocks'").fetchone() \
                    or not quality_validate.due(conn):
                return None
            res = quality_validate.weekly(conn)
    except Exception as exc:
        return f"quality_recheck:failed {exc.__class__.__name__}"
    return f"quality_recheck:{res['live_test_acc']}"


def ff_concall_job() -> str | None:
    """FF's concall matrix as the benchmark for our Concall board (ff_concall.py): weekly, twice a week in results
    months, only once the member cookie file exists; every pull is re-validated. Between pulls, one queued transcript
    re-read a tick (capped per pull, back-fill LLM budget)."""
    from . import ff_concall
    if not ff_concall.COOKIES.exists():
        return None
    try:
        with session() as conn:
            if ff_concall.due(conn):
                res = ff_concall.run(conn)
                if not res.get("ok"):
                    return f"ff_concall:{res.get('error', 'failed')[:60]}"
                return f"ff_concall:{res['cells']} cells, held-out agree {res.get('test_agree_pct')}%"
            r = ff_concall.reread_one(conn)
    except Exception as exc:
        return f"ff_concall:failed {exc.__class__.__name__}"
    if r and r.get("added") is not None:
        return f"ff_concall_reread:{r['sid']}+{r['added']}"
    return None


def ff_orders_job() -> str | None:
    """FF Order Tracking (ff_orders.py) and the discovery universe (discovery.py). Weekly, once the member cookie file
    exists: the pull, FF's companies into the discovery universe, the re-read queue and the validation report. Every
    tick (our own pipeline, no cookie needed): discovery companies' order filings (and order-book companies' results
    and presentations) from the market-wide feed, up to three of FF's source filings re-read (≤ 25 s, back-fill LLM
    budget), and every 10 minutes one Screener page of an FF company (our own revenue and market cap)."""
    import time as _time
    from . import discovery, ff_orders
    out = []
    try:
        with session() as conn:
            if ff_orders.COOKIES.exists() and ff_orders.due(conn):
                res = ff_orders.run(conn)
                out.append(f"ff_orders:{res.get('companies')} cos, {res.get('orders')} orders" if res.get("ok")
                           else f"ff_orders:{str(res.get('error', 'failed'))[:60]}")
            settings = load_settings()
            r = discovery.orders_from_feed(conn, settings, http=_http(), since_days=3, xbrl_limit=5)
            conn.commit()
            if r["new_companies"] or r["queued_orders"] or r["xbrl"] or r["queued_books"]:
                out.append(f"discovery:+{r['new_companies']} cos {r['queued_orders']} order pdfs {r['xbrl']} xbrl "
                           f"{r['queued_books']} books")
            t0 = _time.monotonic()
            rr = ff_orders.reread(conn, settings, limit=3, deadline=lambda: _time.monotonic() - t0 < 25)
            if rr["done"] or rr["failed"]:
                out.append(f"ff_reread:{rr['done']} read {rr['held_left']} left")
            last = (kv_get(conn, "ff_orders_page_at") or {}).get("at")
            if not last or (now_ist() - datetime.fromisoformat(last)).total_seconds() > 600:
                kv_set(conn, "ff_orders_page_at", {"at": now_ist().isoformat(timespec="seconds")})
                conn.commit()
                ff_orders.refresh_pages(conn, limit=1)
    except Exception as exc:
        out.append(f"ff_orders:failed {exc.__class__.__name__}")
    return " ".join(out) or None


def ff_mood_job() -> str | None:
    """FF Market Mood (ff_mood.py): our own whole-market breadth rebuilt whenever the bhavcopy cache has a new session
    (no cookie needed; NSE's market-cap file for the day is fetched first), FF's numbers pulled after 19:45 IST while
    the member cookie exists (login-needed event when FF refuses it), and the weekly validation in the evening."""
    from . import ff_mood, ff_mood_validate
    out = []
    try:
        with session() as conn:
            last = ff_mood.panel_last()
            M = None
            if ff_mood.rebuild_due(conn, last):
                M = ff_mood.mats()
                ff_mood.mcap_sync(_http(), list(M["C"].index))
                M = ff_mood.mats()
                r = ff_mood.rebuild(conn, M)
                out.append(f"mkt_breadth:{r['last']}")
            if ff_mood.pull_due(conn, last):
                r = ff_mood.run(conn)
                out.append(f"ff_mood:{r.get('last_d')}" if r.get("ok") else f"ff_mood:{str(r.get('error'))[:50]}")
            if ff_mood.validate_due(conn):
                v = ff_mood_validate.run(conn, M)
                out.append(f"ff_mood_check:{v.get('score_mae')}" if v.get("score_mae") is not None
                           else f"ff_mood_check:{str(v.get('error', 'skipped'))[:50]}")
    except Exception as exc:
        out.append(f"ff_mood:failed {exc.__class__.__name__}")
    return " ".join(out) or None


def profiles_job():
    """One company profile (what it does, end-markets, exposures) per tick, five a day (profiles.py, local model)."""
    from . import profiles

    def _pr(conn):
        return profiles.run(conn, load_settings(), _http(), limit=1)
    return _run("profiles", _pr, record=lambda r: bool(r.get("profiles")))


def valuations_job(limit: int = 2):
    """Rewrite the valuation memo of companies whose results, notes, order book or guidance changed."""
    from . import valuation

    def _v(conn):
        return valuation.refresh(conn, load_settings(), limit=limit)
    return _run("valuations", _v, record=lambda r: bool(r.get("written") or r.get("failed")))


def scenario_watch_job(day: str):
    """Once a trading day, after the evening prices: save bear / base / bull and alert on new triggers and breaks (watch.py)."""
    from . import watch

    def _w(conn):
        res = watch.run(conn, load_settings(), day)
        kv_set(conn, "scenario_watch_day", day)
        return res
    return _run("scenario_watch", _w)


def pe_types_job(limit: int = 2):
    """Tag newly tracked companies with their kind of business, for the P/E scorecard (pe.py)."""
    from . import pe

    def _p(conn):
        return pe.refresh(conn, load_settings(), limit=limit)
    return _run("pe_types", _p, record=lambda r: bool(r.get("tagged") or r.get("failed")))


def transcripts_ready_check():
    """Once a week at most: when no transcript is waiting for its read, say how many could go to the Trash."""
    from . import transcripts
    from .db import add_event

    with session() as conn:
        last = kv_get(conn, "transcripts_ready_at")
        if last and (now_ist() - datetime.fromisoformat(last)).days < 7:
            return
        waiting = conn.execute("SELECT COUNT(*) FROM documents WHERE path LIKE '%/transcripts/%' AND status IN "
                               "('queued','prepared')").fetchone()[0]
        if waiting:
            return
        inv = transcripts.inventory()
        if not inv["read"]:
            return
        stamp = now_ist().isoformat(timespec="seconds")
        add_event(conn, sid=None, ts=stamp, kind="system", type="transcripts_ready", severity="medium",
                  title=f"{len(inv['read'])} old transcripts are read ({inv['read_mb']:.0f} MB) — ready for the Trash",
                  detail="Their figures and quarterly notes are stored. Nothing moves until you run "
                         "`python -m tracker transcripts --trash`, which asks first. Unread ones stay.",
                  source="tracker", dedupe=f"transcripts_ready:{stamp[:10]}")
        kv_set(conn, "transcripts_ready_at", stamp)
        conn.commit()


def status():
    with session() as conn:
        def one(q, *a):
            r = conn.execute(q, a).fetchone()
            return r[0] if r else None
        print("Stocks       :", one("SELECT COUNT(*) FROM stocks"),
              "| portfolio", one("SELECT SUM(in_portfolio) FROM stocks"),
              "| watchlist", one("SELECT SUM(in_watchlist) FROM stocks"),
              "| notes", one("SELECT SUM(in_notes) FROM stocks"))
        print("Price days   : NSE", one("SELECT COUNT(*) FROM trading_days WHERE exch='NSE' AND rows>0"),
              "| BSE", one("SELECT COUNT(*) FROM trading_days WHERE exch='BSE' AND rows>0"),
              "| latest", one("SELECT MAX(d) FROM trading_days WHERE rows>0"))
        print("Price rows   :", one("SELECT COUNT(*) FROM prices"))
        from . import bars
        print("Live bars    :", bars.summary(conn))
        print("Live since   :", kv_get(conn, "live_since"))
        for r in conn.execute("SELECT kind, COUNT(*) n, SUM(backfill=0) live FROM events GROUP BY kind"):
            print(f"Events       : {r['kind']:<13} {r['n']:>6}  (live {r['live']})")
        print("Alerts unread:", one("SELECT COUNT(*) FROM alerts WHERE read_at IS NULL"))
        last = kv_get(conn, "tick_last") or {}
        print("Last tick    :", last.get("finished", "never"), f"({last.get('source', '')})" if last else "",
              " ".join(last.get("ran", [])))
        holder = lock_holder()
        print("Tick running :", f"{holder['source']} since {holder['started']}" if holder else "no")
        from .scheduler import launchd_status
        ld = launchd_status()
        print("LaunchAgent  :", ("loaded" if ld["loaded"] else "installed, not loaded") if ld["installed"] else
              "not installed", f"every {ld['interval_min']} min" if ld.get("interval_min") else "")
        print("Recent jobs  :")
        for r in conn.execute("SELECT job, started_at, ok, substr(message,1,90) m FROM job_runs ORDER BY id DESC LIMIT 8"):
            print(f"  {'✓' if r['ok'] else '✗'} {r['started_at']} {r['job']:<12} {r['m']}")
    return True
