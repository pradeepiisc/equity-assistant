# FF Order Tracking vs our order books — 2026-12-31

FF gives no label or score for order books: its figures are another reading of the same filings. Below is agreement, and every disagreement is triaged against the filing's text. FF figures are observations, never alert levels.

## Headline

- FF companies: 507 (505 matched to a listed company, 2 not matched); split by symbol hash: 378 fit / 126 held out.
- **Held out (25 %)**: of 82 FF order-book figures, we have a figure for the same date on 74 (90.2%); within 2 %: 81.1%, within 5 %: 81.1%.
- **Same filing** (our read of the very PDF FF cites): 415 of 476 read gave a total; within 2 %: 389, within 5 %: 389 (held out: 102 of 118).
- **Parity** (our own pipeline reproduces FF's latest book within 5 %): 110 of 493 companies (22.3%); FF's orders of the last 90 days reproduced: 139 of 1073 (13%).
- Triage of every figure that differs by more than 5 %: FF-wrong 21, different-definition 47, ours-wrong 18, unresolved 53.
- Default shown value: FF where triage cannot clear ours.
- Re-reads of FF's sources (documents, backfill=2): duplicate 48, extracted 452, failed 1, held 7280, irrelevant 5, prepared 3.

## Part 1 — FF's definitions (fit set, 75 %)

Matching rules for FF's as-of tag against ours (FF figure → our figure dated within 10 days, the nearest in value):

| rule | FF figures | matched | within 2 % | within 5 % |
|---|---|---|---|---|
| stated | 2257 | 355 | 82% | 83.4% |
| quarter (chosen) | 2257 | 420 | 82.9% | 85.5% |
| mixed | 2257 | 385 | 83.4% | 84.7% |

- `stated`: FF's stated as-of vs ours; `quarter`: both filed under the same quarter end (FF's series key); `mixed`: FF's stated date when it has one, else its source's retrieval date vs our filing date.
- Disagreements in the fit set: 61. FF's figure is one of our segment rows: 1; ours is one of FF's segments: 0, or FF's domestic/export split: 0; a unit slip (×10 / ×100): 3.
- Revenue: FF uses the latest full FY (consolidated preferred). Agreement within 5 % on the fit set — our TTM: 27.8% (n 36), our latest FY from Screener: 80.2% (n 91) → basis used: **fy_screener**.
- Growth: FF's rule (read from its page code) is latest vs the figure nearest to (latest − 3/6/12 months), within half the window, on one figure per quarter end. Within 5 pt of FF on the fit set:
  - 3M: our own rule 83.3% (n 36), FF's rule on our figures 85% (n 40) → ff_rule
  - 6M: our own rule 86.8% (n 53), FF's rule on our figures 80.6% (n 67) → own_rule
  - 12M: our own rule 62.1% (n 58), FF's rule on our figures 57.3% (n 75) → own_rule

## Part 2 — held out (25 %)

- Order-book figures (FF's own entries): 82, matched 74, within 2 % 81.1%, within 5 % 81.1%.
- All FF figures incl. the history it carries: 781, matched 190, within 5 % 72.6%.
- Book ÷ revenue within 5 %: 9 of 21 (42.9%).
- Revenue within 5 % — TTM 29.4% (n 17), FY Screener 90.9% (n 33).
- Growth 3M within 5 pt: our rule 86.7% (n 15), FF's rule on our figures 82.4% (n 17).
- Growth 6M within 5 pt: our rule 65% (n 20), FF's rule on our figures 66.7% (n 27).
- Growth 12M within 5 pt: our rule 70.6% (n 17), FF's rule on our figures 63.3% (n 30).

## Orders

- FF lists 7347 orders of companies we can match (FF's 'Not Order' rows left out).
- Same filing: 63 FF orders whose PDF we also read; value within 2 %: 47, within 5 %: 49 (held out 12 of 15).
- Our own feed (followed companies, since 2026-11-16): found 44 of 90 FF orders (held out 5 of 18); where both have a value (44), within 5 %: 34.
- Orders we have that FF does not list: 190.

## Notes

- Disagreement verdicts: `ours-wrong` FF's figure is in the filing's text and ours is not; `FF-wrong` the reverse; `different-definition` both are in the text (another date, a segment, inflow vs backlog); `unresolved` no cached text or neither found. Rows in table `ff_ot_checks`.
- The dashboard shows ours where we agree within 5 % or triage finds FF wrong, FF's where triage finds ours wrong or cannot tell, until held-out agreement reaches the flip level.
- Coverage grows as the re-reads of FF's sources are read (`python -m tracker ff-orders --reread`).
