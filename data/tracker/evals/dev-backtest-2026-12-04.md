# Company developments — back-test (2026-12-04)

Prices: NSE main board 2024-01-01 – 2026-12-03 (2,716 symbols), small caps only (Nifty 100 + Midcap 150 out), 60-day median turnover ≥ ₹20 lakh, price ≥ ₹20. Excess = the stock's return minus the median small cap's over the same sessions, in % points. Entry at the next session's close after the development was known (after-15:30 disclosures count from the next session). One event per type per stock per 20 sessions; price signals one per stock per 20 sessions. Cells with n < 30 are marked *too few*. Rows overlap in time (the same months feed many events), so n overstates independent evidence.

## Data fetched (data/tracker/dev_history.db)

| Source | rows | from | to |
|---|---|---|---|
| ann/equities | 534,097 | 2024-01-01 01:38:14 | 2026-12-04 06:06:07 |
| ann/sme | 50,614 | 2024-01-01 07:35:29 | 2026-12-03 23:51:34 |
| pit/all | 34,688 | 2024-01-01 09:04:00 | 2026-05-02 16:46:00 |
| sast/equities | 13,910 | 2024-01-01 15:42:00 | 2026-12-03 17:37:00 |
| deals/block | 5,299 | 2024-01-05 | 2026-12-03 |
| deals/bulk | 73,681 | 2024-01-01 | 2026-12-03 |

Failed fetch ranges: none. Historical JSON for bulk/block deals stops at 70 rows per reply, so the CSV form of the same endpoint was used; api/historical/bulk-deals returned 503. The PIT endpoint ignores index= (main board and SME come back together) and returns nothing after 2026-05-02 — so promoter buys / sells (and d) stop there; SAST Reg 29 continues but only covers ≥ 2% moves and is used here just for share counts.

Events by type (all = classified; not in panel = SME, renamed or delisted symbols, untested):

| Type | all | not in panel | placed |
|---|---|---|---|
| Order win | 6,166 | 1,586 | 4,580 |
| Notable-investor bulk buy | 5,863 | 1,799 | 4,064 |
| Acquisition | 3,772 | 145 | 3,627 |
| Business update (sales / production) | 3,602 | 429 | 3,173 |
| Preferential / warrants (allottee not stated) | 1,970 | 299 | 1,671 |
| Promoter buy (market, ≥ ₹25 L) | 1,806 | 158 | 1,648 |
| Promoter sell (market, ≥ ₹25 L) | 1,444 | 178 | 1,266 |
| Rights issue | 1,046 | 87 | 959 |
| Other fund raise | 899 | 72 | 827 |
| QIP | 538 | 7 | 531 |
| Preferential / warrants to promoters | 96 | 12 | 84 |
| Preferential / warrants to others | 57 | 15 | 42 |

## Per development type

| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |
|---|---|---|---|---|---|---|---|
| Preferential / warrants to others | 24 | +0.1 (n=24) too few | +2.2 (n=20) too few | -20.0 (n=18) too few | 55% (n=20) too few | 28% (n=18) too few | 50.0% too few |
| Other fund raise | 369 | +0.0 (n=359) | +1.7 (n=333) | +1.2 (n=294) | 54% (n=333) | 54% (n=294) | 13.6% |
| Preferential / warrants (allottee not stated) | 713 | -0.1 (n=693) | +0.8 (n=640) | +1.4 (n=572) | 53% (n=640) | 52% (n=572) | 19.9% |
| Promoter buy (market, ≥ ₹25 L) | 631 | +0.1 (n=631) | +0.6 (n=631) | +0.7 (n=631) | 53% (n=631) | 51% (n=631) | 9.4% |
| Promoter sell (market, ≥ ₹25 L) | 431 | +0.2 (n=431) | +0.6 (n=431) | +2.2 (n=431) | 52% (n=431) | 53% (n=431) | 18.3% |
| Acquisition | 1,431 | +0.4 (n=1375) | +0.2 (n=1276) | +0.6 (n=1121) | 51% (n=1276) | 52% (n=1121) | 14.5% |
| Business update (sales / production) | 1,555 | +0.1 (n=1513) | -0.1 (n=1379) | +1.1 (n=1138) | 50% (n=1379) | 52% (n=1138) | 15.5% |
| Preferential / warrants to promoters | 46 | +0.1 (n=46) | -0.7 (n=38) | -5.0 (n=29) too few | 47% (n=38) | 45% (n=29) too few | 31.0% too few |
| Notable-investor bulk buy | 1,241 | -0.3 (n=1195) | -1.2 (n=1098) | -1.1 (n=967) | 48% (n=1098) | 48% (n=967) | 24.1% |
| Order win | 1,709 | -0.6 (n=1641) | -1.2 (n=1501) | -0.9 (n=1299) | 47% (n=1501) | 48% (n=1299) | 19.9% |
| QIP | 145 | +0.7 (n=139) | -1.3 (n=132) | -1.5 (n=110) | 48% (n=132) | 47% (n=110) | 21.8% |
| Rights issue | 246 | -2.8 (n=241) | -1.3 (n=223) | -1.9 (n=204) | 44% (n=223) | 45% (n=204) | 24.5% |
| Any small-cap day (baseline) | 976,149 | +0.0 (n=945416) | +0.0 (n=884992) | +0.0 (n=796567) | 50% (n=884992) | 50% (n=796567) | 16.4% |

## a) Close > SMA50 and > prior 20-session high

| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |
|---|---|---|---|---|---|---|---|
| price signal, all | 14,549 | -0.3 (n=14051) | -0.4 (n=13426) | -0.0 (n=11824) | 49% (n=13426) | 50% (n=11824) | 17.8% |
| … with a development in the last 10 sessions | 1,342 | +0.0 (n=1289) | +0.6 (n=1216) | +1.6 (n=1073) | 52% (n=1216) | 52% (n=1073) | 16.8% |
| … without one | 13,207 | -0.4 (n=12762) | -0.5 (n=12210) | -0.1 (n=10751) | 49% (n=12210) | 50% (n=10751) | 17.9% |

## b) New 52-week high on ≥ 3× 50-session median volume

| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |
|---|---|---|---|---|---|---|---|
| price signal, all | 2,134 | +0.7 (n=2027) | +2.7 (n=1767) | +3.7 (n=1239) | 56% (n=1767) | 57% (n=1239) | 18.6% |
| … with a development in the 5 sessions before / on the day | 180 | +1.8 (n=173) | +7.6 (n=147) | +8.9 (n=104) | 63% (n=147) | 64% (n=104) | 17.3% |
| … without one (unknown-news spike) | 1,954 | +0.7 (n=1854) | +2.5 (n=1620) | +3.5 (n=1135) | 55% (n=1620) | 56% (n=1135) | 18.7% |

## c) Quiet 52-week low (volume < 1.2× median)

| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |
|---|---|---|---|---|---|---|---|
| price signal, all | 2,498 | -0.2 (n=2458) | -1.3 (n=2131) | -2.9 (n=2061) | 46% (n=2131) | 45% (n=2061) | 10.8% |
| … with a fund raise in the prior 90 days | 123 | +1.7 (n=119) | +0.4 (n=98) | +0.5 (n=91) | 51% (n=98) | 50% (n=91) | 15.4% |
| … without one | 2,375 | -0.3 (n=2339) | -1.3 (n=2033) | -2.9 (n=1970) | 46% (n=2033) | 44% (n=1970) | 10.6% |

## d) Promoter buying by trend (SMA200 at the known session)

| Row | n | 20d excess (med) | 60d excess (med) | 120d excess (med) | beat 60d | beat 120d | down ≥25% at 120d |
|---|---|---|---|---|---|---|---|
| promoter buy, under SMA200 | 338 | -0.0 (n=338) | +0.6 (n=338) | +0.1 (n=338) | 54% (n=338) | 50% (n=338) | 5.0% |
| promoter buy, over SMA200 | 123 | -1.1 (n=123) | -0.5 (n=123) | +1.2 (n=123) | 47% (n=123) | 54% (n=123) | 17.1% |
| promoter buy, before 200 sessions of history | 170 | +1.4 (n=170) | +2.3 (n=170) | +1.4 (n=170) | 53% (n=170) | 51% (n=170) | 12.4% |
| any small-cap day under SMA200 (price only) | 410,250 | -0.1 (n=396061) | -0.5 (n=369899) | -0.8 (n=335278) | 48% (n=369899) | 48% (n=335278) | 12.8% |
| any small-cap day over SMA200 (price only) | 273,870 | +0.2 (n=261160) | +0.9 (n=233101) | +1.6 (n=187707) | 52% (n=233101) | 53% (n=187707) | 18.1% |

Notes: 52-week highs / lows need 240 sessions of history, so b) and c) start around Jan 2025; SMA200 rows start around Oct 2024. 120-session returns need entries before ~mid-2026. Classification is keyword rules on the NSE subject and its one-line summary (attachments are not read), so some events are mis-typed.
