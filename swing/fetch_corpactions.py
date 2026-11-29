"""NSE corporate-action lists (PR<ddmmyy>.zip → Bc*.csv) for the sessions before the tracker's own cache, plus the
Saturday special sessions the weekday-only price back-fill skipped. Saves data/swing/corp_actions/<yyyymmdd>.csv."""
from __future__ import annotations

import io
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from swing.fetch_history import OUT as BHAV_OUT, UA, fetch as fetch_bhav  # noqa: E402

OUT = ROOT / "data" / "swing" / "corp_actions"
SPECIAL = ["2024-01-20", "2024-03-02", "2024-05-18", "2025-02-01"]   # Saturday sessions (DR drills, Budget day)


def save_pr(s: requests.Session, dd: date) -> bool:
    """Fetch one session's Bc list into OUT. True when saved (or already there)."""
    out = OUT / f"{dd.strftime('%Y%m%d')}.csv"
    if out.exists():
        return True
    r = s.get(f"https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{dd.strftime('%d%m%y')}.zip",
              timeout=30)
    if r.status_code != 200 or r.content[:2] != b"PK":
        return False
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        name = next((n for n in z.namelist() if n.lower().startswith("bc")), None)
        OUT.mkdir(parents=True, exist_ok=True)
        out.write_text(z.read(name).decode("utf-8", errors="replace") if name else "")
    return True


def main() -> None:
    s = requests.Session()
    s.headers["User-Agent"] = UA
    import csv, gzip
    from tracker.prices import FIELDS
    for d in SPECIAL:                                  # price files for the special sessions
        dd = date.fromisoformat(d)
        p = BHAV_OUT / str(dd.year) / f"{dd.strftime('%Y%m%d')}.csv.gz"
        if not p.exists():
            rows = fetch_bhav(s, dd)
            print(d, "bhavcopy rows:", len(rows) if rows else rows, flush=True)
            if rows:
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(rows)
                p.write_bytes(gzip.compress(buf.getvalue().encode()))
    sessions = sorted({p.name[:8] for p in BHAV_OUT.glob("*/*.csv.gz")})
    got = 0
    for ymd in sessions:
        dd = date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:]))
        out = OUT / f"{ymd}.csv"
        if out.exists():
            continue
        for attempt in range(3):
            try:
                r = s.get(f"https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{dd.strftime('%d%m%y')}.zip",
                          timeout=30)
                break
            except requests.RequestException as exc:
                print("  retry", ymd, exc, flush=True)
                time.sleep(5)
        else:
            continue
        if r.status_code == 200 and r.content[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                name = next((n for n in z.namelist() if n.lower().startswith("bc")), None)
                out.write_text(z.read(name).decode("utf-8", errors="replace") if name else "")
            got += 1
            if got % 50 == 0:
                print(f"  {ymd}: {got} files", flush=True)
        time.sleep(0.5)
    print("done:", got, "PR files saved", flush=True)


if __name__ == "__main__":
    main()
