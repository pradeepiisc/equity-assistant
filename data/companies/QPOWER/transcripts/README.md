# QPower Transcripts

Place QPower earnings call PDFs here.

## Naming Convention

```
QPOWER_Q1FY25.pdf
QPOWER_Q2FY25.pdf
QPOWER_Q3FY25.pdf
QPOWER_Q4FY25.pdf
```

## Where to Download

1. **Screener.in:** https://www.screener.in/company/QPOWER/concalls/
2. **BSE:** https://www.bseindia.com → search BSE code 544235 → Announcements → Board Meetings
3. **Auto-fetch:** Run `python -m skills.concall_fetcher QPOWER` (uses Screener URL from watchlist)

## Notes

- PDFs are parsed using `pdfplumber` automatically when you run analysis.
- The system uses the last `max_transcripts_per_company` PDFs (set to 5 in config.yaml).
- Files are sorted alphabetically, so the naming convention above ensures correct quarter order.
