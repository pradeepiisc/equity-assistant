"""
Concall guidance API (mounted under /api/t): the board of what each company guided per quarter for Sales, Margin and
Profit (concall.build). Read-only; no LLM. Rebuilt when guidance, company notes, results, the report files or FF's
concall matrix change. Where FF has a figure the cell shows FF's (with FF's tag); where it has none, ours stays; every
cell carries `check` — how our own reading compares with FF's (ff_concall.annotate). `?ff=all` adds the companies only
FF covers (FF universe).
"""
from __future__ import annotations

from fastapi import APIRouter

from . import concall, ff_concall
from .config import COMPANIES_DIR
from .db import connect

router = APIRouter()
_cache: dict = {}


def _fingerprint(conn) -> tuple:
    files = 0.0
    if COMPANIES_DIR.exists():
        for p in COMPANIES_DIR.glob("*/reports/transcript_analysis.json"):
            files += p.stat().st_mtime
        for p in COMPANIES_DIR.glob("*/screener-concall-summary-*.md"):
            files += p.stat().st_mtime
    return (tuple(conn.execute("SELECT MAX(id), COUNT(*) FROM guidance").fetchone()),
            tuple(conn.execute("SELECT MAX(id), COUNT(*), MAX(created_at) FROM company_notes").fetchone()),
            conn.execute("SELECT MAX(filed_at) FROM financials_q").fetchone()[0],
            conn.execute("SELECT MAX(updated_at) FROM results_reviews").fetchone()[0],
            tuple(conn.execute("SELECT COUNT(*), SUM(in_portfolio), SUM(in_watchlist) FROM stocks").fetchone()), round(files, 3),
            ff_concall.fingerprint(conn))


@router.get("/concall")
def concall_board(ff: str | None = None):
    conn = connect()
    try:
        key = _fingerprint(conn)
        everyone = ff == "all"
        c = _cache.get(everyone)
        if not c or c["key"] != key:
            ours = concall.build(conn)
            board = concall.build(conn, with_ff="all" if everyone else "mapped")
            c = _cache[everyone] = {"key": key, "data": ff_concall.annotate(conn, board, ours, universe=everyone)}
        return c["data"]
    finally:
        conn.close()
