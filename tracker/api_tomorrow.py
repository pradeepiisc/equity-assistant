"""
Tomorrow API (mounted under /api/t): the ordered list for the next session after a day's close (tomorrow.build),
and the recent trading days to replay it on. Reads only.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from . import tomorrow
from .db import connect

router = APIRouter()


@router.get("/tomorrow")
def tomorrow_list(day: str | None = None):
    conn = connect()
    try:
        if day and not conn.execute("SELECT 1 FROM prices WHERE d=? LIMIT 1", (day,)).fetchone():
            raise HTTPException(404, f"no prices for {day}")
        out = tomorrow.build(conn, day)
        out["days"] = [r[0] for r in conn.execute("SELECT DISTINCT d FROM prices WHERE exch='NSE' ORDER BY d DESC LIMIT 30")]
        return out
    finally:
        conn.close()
