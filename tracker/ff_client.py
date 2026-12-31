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
cookies. Each tool's own module keeps its tables, its schedule and its parsing; this file only fetches.
"""
from __future__ import annotations

import gzip
import http.cookiejar
import json
import urllib.error
import urllib.request
from pathlib import Path

from .config import TRACKER_DIR
from .util import now_ist

FF_DIR = TRACKER_DIR / "ff"
COOKIES = FF_DIR / "cookies.txt"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")


class LoginNeeded(Exception):
    """The cookie is missing or FF no longer accepts it: export cookies.txt again."""


def opener(cookies: Path | None = None):
    """A urllib opener carrying the member cookie."""
    cookies = cookies or COOKIES
    if not cookies.exists():
        raise LoginNeeded(f"no cookie file at {cookies}")
    jar = http.cookiejar.MozillaCookieJar(str(cookies))
    jar.load(ignore_discard=True, ignore_expires=True)
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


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
