"""
Sectors API (mounted under /api/t): every sector and strategy index in tracker/sectors.yaml with its daily closes,
20/50-day averages, returns, strength against the benchmark and trend. Reads NSE's cached index files; fills in the
last few days from NSE first (at most once per half hour while today's file is not out yet).
"""
from __future__ import annotations

from fastapi import APIRouter

from . import sectors

router = APIRouter()


@router.get("/sectors")
def sector_trends(days: int = 400):
    sectors.refresh_recent()
    return sectors.build(min(max(days, 60), 800))
