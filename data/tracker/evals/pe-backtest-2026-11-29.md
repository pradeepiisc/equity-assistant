# Back-test of bear / base / bull — what the tracker would have said, and what happened

**How it was run.** The tracker was rebuilt as it stood on 30 Aug 2024, 29 Nov 2024, 28 Feb 2025 and 28 Nov 2025, using only
what it knew on that day:
- filings, results (XBRL by filing date), order books, guidance and commitment checks dated by then;
- each company's Screener columns that had been published by then, with "current" ratios restated as they stood;
- prices and the chart phase on the day (NSE, split / bonus adjusted from the swing bhavcopy panel, Jan 2024 – Nov 2026).

No memos (they only exist since Nov 2026). Business-type tags are today's, a small look-ahead. Companies: today's held and
watched NSE main-board stocks (SME and BSE-only have no prices before Sep 2025). 17 stocks with a split or bonus after Aug
2024 are left out of the scoring. From the three 2024–25 dates the valued year is FY26; the outcome is the price on 30 Jun
2026 (after FY26 results) and reported FY26 EPS.

## Result (202 cases on three dates)

| | old method (live until 28 Nov) | new method (live now) | recalibrated (proposed) |
|---|---|---|---|
| actual price inside bear–bull | 51% | 57% | 55% |
| actual below the bear | 27% | 4% | 18% |
| actual above the bull | 22% | 39% | 27% |
| median actual ÷ base − 1 | −15% | +35% | +15% |
| typical miss vs base (median absolute) | 39% | 44% | 36% |
| rank correlation, predicted base upside vs actual return | +0.16 | +0.06 | +0.20 |
| actual return, top fifth vs bottom fifth by predicted upside | +31% vs −4% | +6% vs +6% | +31% vs −6% |

Recalibrated = keep today's valuation and let it drift 30% of the way toward the scorecard by the valued year; no caps at the
scorecard's bull; bear 0.70× and bull 1.60× the base. On the two 2024 dates alone: 60% inside, 6% median bias, 31% typical
miss, rank correlation +0.21, top fifth +30% vs bottom −14%. From Feb 2025 (near the small-cap low) everything rallied, so
every base was low that time.

## What the back-test says

1. **The multiple misled more than the earnings.** FY26 EPS: median 4% off (but only 31% of estimates within ±20%). The P/E
   the market paid on FY26 EPS was a median 59% above the new method's base P/E: its caps at the scorecard's bull were wrong.
2. **Valuations are sticky but drift toward fundamentals.** Over ~18 months the multiple moved about 30% of the way from
   today's valuation to the scorecard (27%, 28%, 37% on the three dates). Stocks priced far above the scorecard de-rated
   about 21%, not to the scorecard; stocks priced below it re-rated sharply (the "market discount kept" group rose +34%).
3. **"Story breaking" did not predict falls.** The 13 stocks flagged as breaking were predicted −51% and rose +9%; stocks with
   any trigger moved *less* toward the scorecard (w 0.10) than those without (0.31). One market cycle and small numbers, but
   no support for de-rating on these triggers.
4. **Trend-based EPS estimates break at the extremes.** Where the estimate implied a FY26 EPS fall, actual came 53% above it;
   above +60% growth, actual came 65% below. Mostly cyclical collapses the trend could not see (Chennai Petroleum, West Coast
   Paper, Arman Financial, Yasho, NRail) and turnarounds (BHEL FY26 EPS estimated 1.9, actual 4.6). Estimates for 0–15%
   growth were good (71% within ±20%).
5. **Theme re-ratings beat every scorecard.** The market paid ~81× FY26 EPS for Acutaas (scorecard 23–36×), 85× for Syrma
   (29–47×), 103× for Hind Rectifiers, 90× for BHEL: sectors in favour (EMS, CDMO / new chemistries, rail and power capex).

## Examples (price then → 30 Jun 2026; FY26 EPS estimate → actual; P/E the market paid)

| company | 29 Nov 2024 → 30 Jun 2026 | FY26 EPS est → actual | P/E paid on FY26 | new base P/E then |
|---|---|---|---|---|
| Acutaas | 1,071 → 3,526 | 28.1 → 43.5 | 81× | 40× (scorecard 23×) |
| Syrma SGS | 566 → 1,396 | 9.4 → 16.5 | 85× | capped (scorecard 29×) |
| Tips Music | 859 → 627 | 14.2 → 17.0 | 37× | capped (scorecard 28×) |
| J Kumar Infra | 754 → 493 | 53.1 → 51.1 | 10× | 15× (scorecard 12×) |
| BHEL (28 Feb 2025) | 179 → 414 | 1.9 → 4.6 | 90× | capped (scorecard 26×) |
