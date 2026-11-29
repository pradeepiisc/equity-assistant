"""Back-fill NSE daily bhavcopy (all equities) for dates before the tracker's own cache.

Saves one gzipped CSV per trading day under data/swing/bhav_nse/<year>/<yyyymmdd>.csv.gz in the
tracker's cache format (tracker.prices.FIELDS), so the backtest can read both caches the same way.
UDiFF files exist from ~Jan 2024; older dates fall back to NSE's legacy cmDDMONYYYYbhav.csv format.
"""
from __future__ import annotations

import csv
import gzip
import io
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tracker.prices import FIELDS, NSE_SERIES, _is_equity_isin, parse_bhavcopy  # noqa: E402

OUT = ROOT / "data" / "swing" / "bhav_nse"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def _legacy(text: str) -> list[dict]:
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        if r.get("SERIES") not in NSE_SERIES or not _is_equity_isin(r.get("ISIN", "")):
            continue
        try:
            d = time.strftime("%Y-%m-%d", time.strptime(r["TIMESTAMP"], "%d-%b-%Y"))
            out.append({"d": d, "exch": "NSE", "code": r["SYMBOL"], "symbol": r["SYMBOL"], "isin": r["ISIN"],
                        "series": r["SERIES"], "name": "", "open": float(r["OPEN"]), "high": float(r["HIGH"]),
                        "low": float(r["LOW"]), "close": float(r["CLOSE"]), "prev_close": float(r["PREVCLOSE"]),
                        "volume": float(r["TOTTRDQTY"]), "turnover": float(r["TOTTRDVAL"])})
        except (KeyError, ValueError):
            continue
    return out


def fetch(s: requests.Session, d: date) -> list[dict] | None:
    ymd = d.strftime("%Y%m%d")
    r = s.get(f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip", timeout=30)
    if r.status_code == 200 and r.content[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            return parse_bhavcopy(z.read(z.namelist()[0]).decode("utf-8", errors="replace"), "NSE")
    mon = d.strftime("%b").upper()
    r = s.get(f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/{mon}/"
              f"cm{d.strftime('%d')}{mon}{d.year}bhav.csv.zip", timeout=30)
    if r.status_code == 200 and r.content[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            return _legacy(z.read(z.namelist()[0]).decode("utf-8", errors="replace"))
    return None


def main(start: str, end: str) -> None:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    d, stop = date.fromisoformat(start), date.fromisoformat(end)
    got = miss = 0
    while d <= stop:
        p = OUT / str(d.year) / f"{d.strftime('%Y%m%d')}.csv.gz"
        if d.weekday() < 5 and not p.exists():
            for attempt in range(3):
                try:
                    rows = fetch(s, d)
                    break
                except requests.RequestException as exc:
                    print(f"  retry {d}: {exc}", flush=True)
                    time.sleep(5)
            else:
                rows = None
            if rows:
                p.parent.mkdir(parents=True, exist_ok=True)
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(rows)
                p.write_bytes(gzip.compress(buf.getvalue().encode()))
                got += 1
                if got % 25 == 0:
                    print(f"  {d}: {got} days saved, {miss} holidays", flush=True)
            else:
                miss += 1
            time.sleep(0.6)
        d += timedelta(days=1)
    print(f"done: {got} days saved, {miss} non-trading/missing", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2024-01-01", sys.argv[2] if len(sys.argv) > 2 else "2025-09-05")
