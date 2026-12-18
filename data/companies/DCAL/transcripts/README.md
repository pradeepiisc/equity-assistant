# DCAL Transcripts — Dishman Carbogen Amcis Ltd

Place DCAL earnings call PDFs here.

## Auto-fetch (Recommended)

```bash
python -m workflows.data_fetch DCAL --transcripts-only
# or just transcripts:
python -m skills.concall_fetcher DCAL
```

Fetches the last 4 quarters automatically from Screener.in Documents section.

## Naming Convention

Files are auto-named from Screener anchor text + nearby date context:
```
{SYMBOL}_Transcript_{MonthYearContext}.pdf
{SYMBOL}_PPT_{MonthYearContext}.pdf
```
Example: `DCAL_Transcript_Feb2026AISummary.pdf`, `DCAL_Transcript_Nov2025AISummary.pdf`

Manually placed files keep their original names (e.g. `dcal_q3fy26.pdf`).

## Currently Present

- `dcal_q3fy26.pdf` — Q3 FY26 transcript (manually placed)
- `DCAL_Transcript_Feb2026AISummary.pdf` — Q3 FY26 AI summary (auto-fetched)
- `DCAL_PPT_Feb2026Transcript.pdf` — Q3 FY26 PPT (auto-fetched)
- `DCAL_Transcript_Nov2025AISummary.pdf` — Q2 FY26 AI summary (auto-fetched)
- `DCAL_PPT_Nov2025Transcript.pdf` — Q2 FY26 PPT (auto-fetched)

## Where to Download Manually

1. **Screener.in:** https://www.screener.in/company/DCAL/ → Documents → Concalls
2. **BSE:** https://www.bseindia.com → search BSE code 540701 → Announcements
