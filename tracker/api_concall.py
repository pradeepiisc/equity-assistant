"""
Concall guidance API (mounted under /api/t): the board of what each company guided per quarter for Sales, Margin and
Profit (concall.build). Read-only; no LLM. Rebuilt when guidance, company notes, results or the report files change.
"""
from __future__ import annotations

from fastapi import APIRouter

from . import concall
from .config import COMPANIES_DIR
from .db import connect

router = APIRouter()
_cache: dict = {"key": None, "data": None}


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
            tuple(conn.execute("SELECT COUNT(*), SUM(in_portfolio), SUM(in_watchlist) FROM stocks").fetchone()), round(files, 3))


@router.get("/concall")
def concall_board():
    conn = connect()
    try:
        key = _fingerprint(conn)
        if _cache["key"] != key:
            _cache["data"], _cache["key"] = concall.build(conn), key
        return _cache["data"]
    finally:
        conn.close()
