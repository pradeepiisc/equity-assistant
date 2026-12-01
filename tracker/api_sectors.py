"""
Sectors API (mounted under /api/t): every sector and strategy index in tracker/sectors.yaml with its daily closes,
returns and the share of the portfolio in it; one card's detail (how the index is built, its constituents, the held
companies it counts). Fills in the last few days from NSE first (at most once per half hour while today's file is
not out yet); held companies not tagged to a sector yet are tagged in the background.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import sectors
from .db import connect

router = APIRouter()


@router.get("/sectors")
def sector_trends(days: int = 400):
    sectors.refresh_recent()
    conn = connect()
    try:
        return sectors.build(conn, min(max(days, 60), 800))
    finally:
        conn.close()


@router.get("/sectors/{key}")
def sector_detail(key: str, days: int = 400):
    conn = connect()
    try:
        out = sectors.detail(conn, key, min(max(days, 60), 800))
    finally:
        conn.close()
    if out is None:
        raise HTTPException(404, f"no sector card {key!r}")
    return out


class Tag(BaseModel):
    isin: str
    sector: str


@router.post("/sectors/tag")
def sector_tag(t: Tag):
    """Move a held company to another sector card by hand (kept over the automatic tag)."""
    conn = connect()
    try:
        return {"ok": sectors.set_tag(conn, t.isin, t.sector)}
    except SystemExit as exc:
        raise HTTPException(400, str(exc))
    finally:
        conn.close()


class Confirm(BaseModel):
    isin: str


@router.post("/sectors/confirm")
def sector_confirm(c: Confirm):
    """Keep the suggested card for a newly found company."""
    conn = connect()
    try:
        return {"ok": sectors.confirm_tag(conn, c.isin)}
    except SystemExit as exc:
        raise HTTPException(400, str(exc))
    finally:
        conn.close()
