"""
Shared access to Financially Free's member tools (financiallyfree.in and its tool hosts).

One cookie file opens them all: data/tracker/ff/cookies.txt, a Netscape cookies.txt exported for financiallyfree.in
only (its login cookie is set on .financiallyfree.in, so it also reaches mastertracker., tools., tools-mmt.,
tools-auto. and tools-ot.). The file is git-ignored with the rest of data/tracker/; never print or commit it.

  op = opener()                                   # LoginNeeded when the cookie file is missing
  data = get(op, "https://tools-mmt.financiallyfree.in", "/api/mood")
  save_raw("mood", "mood", data)                  # data/tracker/ff/mood/mood-<date>.json.gz (member data)
  login_needed_event(conn, "Market Mood", exc)    # one low tracker event a day per tool

A refused login (HTTP 401 / 403, or an HTML sign-in page where JSON was expected) raises LoginNeeded: re-export the
cookies.

Staying logged in (renew(): inside every opener(), and once a day from the tick): FF's tool cookie `ff_session` lasts
about 12 hours, but the site's login token (`__Secure-next-auth.session-token`) lasts 30 days and is pushed 30 days further on
every visit. renew() asks www.financiallyfree.in for the session (which renews the token), drops an `ff_session` that
is about to expire, opens a tools page (which issues a fresh one) and writes the cookies back to the file. So one
export keeps working as long as the tracker runs at least once a month and nobody signs this browser session out.

Each tool's own module keeps its tables, its schedule and its parsing; this file only fetches.
"""
from __future__ import annotations

import gzip
import http.cookiejar
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import TRACKER_DIR
from .util import now_ist

FF_DIR = TRACKER_DIR / "ff"
COOKIES = FF_DIR / "cookies.txt"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


WWW = "https://www.financiallyfree.in"
RENEW_PAGE = "/tools/master-tracker"     # any tools page: it issues ff_session when the browser has none
TOKEN = "__Secure-next-auth.session-token"
TOOL_COOKIE = "ff_session"


class LoginNeeded(Exception):
    """The cookie is missing or FF no longer accepts it: export cookies.txt again."""


def opener(cookies: Path | None = None, fresh: bool = True):
    """A urllib opener carrying the member cookie. fresh=True renews the login first (renew()): the tool cookie lasts
    only ~12 hours, so every pull starts with a fresh one."""
    cookies = cookies or COOKIES
    if not cookies.exists():
        raise LoginNeeded(f"no cookie file at {cookies}")
    if fresh:
        renew(cookies)
    jar = http.cookiejar.MozillaCookieJar(str(cookies))
    jar.load(ignore_discard=True, ignore_expires=True)
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def renew(cookies: Path | None = None, min_left_hours: float = 12) -> dict:
    """Keep the member login alive and the tool cookie fresh; save the cookies back. Raises LoginNeeded when FF no
    longer knows this login (signed out, or the 30-day token ran out): then export cookies.txt again."""
    cookies = cookies or COOKIES
    if not cookies.exists():
        raise LoginNeeded(f"no cookie file at {cookies}")
    jar = http.cookiejar.MozillaCookieJar(str(cookies))
    jar.load(ignore_discard=True, ignore_expires=True)
    for c in list(jar):                                   # an ff_session about to run out: let the site issue a new one
        if c.name == TOOL_COOKIE and c.expires and c.expires - time.time() < min_left_hours * 3600:
            jar.clear(c.domain, c.path, c.name)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    sess = get(op, WWW, "/api/auth/session")
    if not (isinstance(sess, dict) and sess.get("user")):
        raise LoginNeeded("FF no longer knows this login (signed out, or not used for 30 days)")
    with op.open(urllib.request.Request(WWW + RENEW_PAGE, headers={"User-Agent": UA}), timeout=60) as r:
        r.read()
    tmp = cookies.with_suffix(".tmp")
    jar.save(str(tmp), ignore_discard=True, ignore_expires=True)
    os.chmod(tmp, 0o600)
    os.replace(tmp, cookies)
    until = {c.name: c.expires for c in jar if c.name in (TOKEN, TOOL_COOKIE)}
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) if t else None
    return {"login_until": iso(until.get(TOKEN)), "tool_cookie_until": iso(until.get(TOOL_COOKIE)),
            "has_tool_cookie": TOOL_COOKIE in until}


def keep_alive(conn, every_hours: float = 20) -> dict | None:
    """The tick's daily renew(): None when not due or no cookie file; a refused login raises one event a day."""
    from datetime import datetime
    from .db import kv_get, kv_set
    if not COOKIES.exists():
        return None
    st = kv_get(conn, "ff_login") or {}
    if st.get("at") and (now_ist() - datetime.fromisoformat(st["at"])).total_seconds() < every_hours * 3600:
        return None
    ts = now_ist().isoformat(timespec="seconds")
    try:
        res = {"ok": True, **renew()}
    except LoginNeeded as exc:
        res = {"ok": False, "error": str(exc)}
        login_needed_event(conn, "login", exc, source="ff_login")
    except Exception as exc:                       # network: try again next tick-day
        res = {"ok": False, "error": f"{exc.__class__.__name__}: {exc}"}
    kv_set(conn, "ff_login", {"at": ts, **res})
    return res


def get(op, base: str, path: str, timeout: int = 60, as_json: bool = True):
    """GET base + path as JSON (or bytes with as_json=False). The Referer is the tool's own host."""
    base = base.rstrip("/")
    req = urllib.request.Request(base + path, headers={
        "User-Agent": UA, "Accept": "application/json" if as_json else "*/*", "Accept-Encoding": "gzip",
        "Referer": base + "/"})
    try:
        with op.open(req, timeout=timeout) as r:
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise LoginNeeded(f"{path}: HTTP {exc.code}") from None
        raise
    if not as_json:
        return body
    try:
        return json.loads(body)
    except ValueError:
        if body[:200].lstrip().lower().startswith((b"<!doctype", b"<html")):
            raise LoginNeeded(f"{path}: got a web page, not data (signed out, or this tool logs in another way)") from None
        raise


def save_raw(tool: str, name: str, data, stamp: str | None = None) -> Path:
    """Keep the raw pull: data/tracker/ff/<tool>/<name>-<date>.json.gz (member data, git-ignored)."""
    folder = FF_DIR / tool
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"{name}-{stamp or now_ist().strftime('%Y-%m-%d')}.json.gz"
    p.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode()))
    return p


def login_needed_event(conn, tool: str, exc: Exception, source: str | None = None) -> None:
    """One low-severity tracker event a day per tool when FF refuses the cookie."""
    from .db import add_event
    ts = now_ist().isoformat(timespec="seconds")
    key = (source or tool).lower().replace(" ", "_")
    add_event(conn, sid=None, ts=ts, kind="system", type="ff_login", severity="low",
              title=f"FF {tool}: login needed",
              detail=f"{exc}. Export cookies for financiallyfree.in to {COOKIES} (Netscape format).",
              dedupe=f"ff_login:{key}:{ts[:10]}", source=source or key)
