# Weekly re-check, 2026-12-31

Previous check: none (first run). FF grades this week: 193 (144 fit / 49 held out).

| Held-out agreement with FF | This week | Change since last check |
|---|---|---|
| Rule in use (rule.json) | 69% | — |
| Rule refitted this week (proposal) | 69% | — |
| Always Moderate | 61% | — |
| Rule refitted with FF's own figures (ceiling for our numbers) | 71% | — |

If the ceiling is close to the rule in use, better-matching numbers won't help much: the method is the limit.

| Our numbers matching FF's (held out) | This week | Change |
|---|---|---|
| roce_med5 | 34% | — |
| rev_cagr5 | 75% | — |
| rev_cagr3 | 75% | — |
| pat_cagr5 | 100% | — |
| cfo_pat5 | 95% | — |
| de | 72% | — |

| Kind of model | Cross-validated on the 75 % | Held out | Change (held out) |
|---|---|---|---|
| gates (in use) | 73% | 69% | — |
| logistic ← best challenger | 66% | 63% | — |
| tree | 65% | 65% | — |
| knn | 64% | 74% | — |
| vote | 66% | 69% | — |

The challenger is picked by its cross-validated score, never by the held-out one. With 49 held-out stocks one stock is 2 points, so gaps under ~5 points are noise.

The proposal is in data/tracker/quality/rule-proposed.json. It is not used until you run `python -m tracker quality --adopt` (the old rule is kept as rule-<time>.json).

## FF grade changes since the last check (0)

None.

---

# Business quality: our numbers and grade vs FF's Master Tracker (2026-12-31)

193 stocks FF's AI grades Good / Moderate / Poor (the 4 grades an FF admin set by hand are left out). Split per grade by a hash of the symbol: **144 to fit (75 %)**, **49 held out (25 %)**. Numbers from each company's Screener page (cached in data/tracker/quality/screener/); 1 have no usable page: UNIHEALTHHOSP.

## Part 1 — are our numbers the ones FF quotes?

A figure counts as matching within: ROCE ±1 pt, revenue CAGR ±1 pt, PAT CAGR ±1.5 pt, CFO/PAT ±10 pt, D/E ±0.05 (or ±10 %). The way of working each figure out was picked on the fitting set only.

| Figure | Picked way (basis, years back, ROCE method) | Fit: match | Held out: match | Held out: within 2.5× | Held out: median gap |
|---|---|---|---|---|---|
| roce_med5 | consolidated, 0, end | 48/107 (45%) | 12/35 (34%) | 23/35 (66%) | 1.6 |
| rev_cagr5 | consolidated, 0, screener | 73/89 (82%) | 21/28 (75%) | 24/28 (86%) | 0.25 |
| rev_cagr3 | consolidated, 0, screener | 10/11 (91%) | 3/4 (75%) | 3/4 (75%) | 0.55 |
| pat_cagr5 | consolidated, 0, screener | 11/13 (85%) | 2/2 (100%) | 2/2 (100%) | 0.05 |
| cfo_pat5 | consolidated, 0, screener | 39/47 (83%) | 18/19 (95%) | 19/19 (100%) | 0.0 |
| de | consolidated, 0, screener | 35/48 (73%) | 13/18 (72%) | 14/18 (78%) | 0.01 |

For grading, the ROCE way is picked by 5-fold cross-validation inside the fitting set (label agreement): screener 70.7%, end 70.0%, avg 67.9%, open 67.2% → **screener**.

## Part 2 — does our rule give FF's label?

- Rule fitted on the 75 %: **78%** agree with FF.
- Held-out 25 %: **69%** agree (always saying Moderate: 61%; the hand-set starting rule: 59%).
- Fitting set confusion and per-grade recall are below; the rule is: **Poor** on any red flag (cumulative 5y CFO negative or CFO/PAT ≤ 10%, 2+ loss years in 5, ROCE < 9%, revenue CAGR < -50%, D/E > 2.0); **Good** when ROCE ≥ 18%, revenue CAGR ≥ 18%, CFO/PAT ≥ 80% and no loss year; **Moderate** otherwise.

Fitted thresholds: roce_good 18, growth_good 18, cfo_good 80, roce_poor 9, growth_poor -50, cfo_bad 10, loss_max 2, de_bad 2.0

Fitting-set confusion (rows FF, columns ours):

| FF \ ours | good | moderate | poor | not graded |
|---|---|---|---|---|
| good | 16 | 4 | 0 | 1 |
| moderate | 14 | 66 | 7 | 0 |
| poor | 0 | 5 | 30 | 0 |

Held-out confusion (rows FF, columns ours):

| FF \ ours | good | moderate | poor | not graded |
|---|---|---|---|---|
| good | 4 | 2 | 1 | 0 |
| moderate | 2 | 23 | 5 | 0 |
| poor | 0 | 5 | 7 | 0 |

## Other kinds of model on the same numbers (quality_models.py)

Settings picked by 5-fold cross-validation inside the 75 %; the held-out 25 % only reports.

| Model | Settings | Cross-validated | Held out |
|---|---|---|---|
| gates |  | 73% | 69% |
| logistic | {'l2': 1} | 66% | 63% |
| tree | {'depth': 2, 'min_leaf': 10} | 65% | 65% |
| knn | {'k': 9} | 64% | 74% |
| vote |  | 66% | 69% |

Always the commonest grade: 61% held out.

The decision tree, as rules (counts good/moderate/poor in the fitting set):

- roce_med5 ≤ 10.0 and opm_sd ≤ 3.5 → moderate (0/8/8)
- roce_med5 ≤ 10.0 and opm_sd > 3.5 → poor (0/1/15)
- roce_med5 > 10.0 and cfo_pat5 ≤ 9.0 → poor (0/4/8)
- roce_med5 > 10.0 and cfo_pat5 > 9.0 → moderate (21/74/4)

## Held-out stocks

| Stock | FF | Ours | Our reason | FF's reason |
|---|---|---|---|---|
| 507753 | moderate | moderate | ROCE 13.0% 5y median, revenue 5y CAGR 14.1%, CFO/PAT 5y 166%, D/E 0.28 | ROCE 12.6% 5y median, 5y revenue CAGR 14.1%, margins 8.6–23.1%, CFO/PAT 172% |
| 524520 | good | good | ROCE 26.0% 5y median, revenue 5y CAGR 24.3%, CFO/PAT 5y 158%, D/E 0.40 | ROCE 5y median 23.1%, revenue CAGR 5y 24.3%, D/E 0.27 TTM |
| 543931 | poor | moderate ✗ | ROCE 10.5% 5y median, revenue 5y CAGR 221.8%, CFO/PAT 5y 137%, D/E 0.17 | median ROCE 7.4% (3y) below 8% red flag; revenue 25.0→78.6→345.1cr (FY24-FY26); cumulative CFO/PAT 153% |
| AGARIND | moderate | moderate | ROCE 20.0% 5y median, revenue 5y CAGR 12.8%, CFO/PAT 5y 157%, D/E 0.49 | ROCE 21.4% 5y median, CFO/PAT 157% 5y, revenue 5y CAGR 13.0%; FY2026 rev -31.1%. |
| AXISCADES | poor | moderate ✗ | ROCE 14.0% 5y median, revenue 5y CAGR 17.2%, CFO/PAT 5y 135%, D/E 0.53, 1 loss year in 5 | ROCE median 14.3% (5y), revenue 5y CAGR 17.0%, interest cover 0.8x ttm |
| BAJAJHCARE | moderate | moderate | ROCE 11.0% 5y median, revenue 5y CAGR -1.4%, CFO/PAT 5y 176%, D/E 0.47, 1 loss year in 5 | ROCE 5y median 13.2%, cumulative CFO/PAT 175% (5y), revenue 5y CAGR -1.4%; margins steady ~16% |
| BALAMINES | moderate | moderate | ROCE 17.0% 5y median, revenue 5y CAGR 1.6%, CFO/PAT 5y 97%, D/E 0.07 | ROCE 15.4% (5y median), CFO/PAT 92% (5y), revenue 5y CAGR 2.0% with volatile margins |
| BBL | moderate | moderate | ROCE 9.0% 5y median, revenue 5y CAGR 25.5%, CFO/PAT 5y 70%, D/E 0.15 | ROCE 9.1% 5y median, 5y revenue CAGR 25.0%, cumulative CFO/PAT 5y 70% |
| BHARATRAS | moderate | moderate | ROCE 16.0% 5y median, revenue 5y CAGR 2.6%, CFO/PAT 5y 72%, D/E 0.00 | ROCE 15.1% 5y median, D/E 0.04 (net cash), 5y revenue CAGR 3.1%, 5y PAT -2.3%. |
| BIRLANU | poor | poor | 2 loss years in the last 5; low ROCE 2.0% 5y median — revenue 5y CAGR 4.1%, CFO/PAT 5y 356%, D/E 1.00 | ROCE 3.8% (5y median), 2 loss years in 5, CFO/PAT 352% (5y), D/E 0.77, interest cover -0.7x |
| BLISSGVS | moderate | moderate | ROCE 14.0% 5y median, revenue 5y CAGR 9.9%, CFO/PAT 5y 127%, D/E 0.02 | ROCE 11.8% 5y median; cumulative CFO/PAT 139%, net cash (D/E 0.00 TTM). |
| CCL | moderate | moderate | ROCE 16.0% 5y median, revenue 5y CAGR 29.1%, CFO/PAT 5y 104%, D/E 0.56 | ROCE 19.3% 5y median, revenue 5y CAGR 29.1%, cumulative CFO/PAT 5y 106% but FCF positive 1/5 years |
| DANISH | moderate | moderate | ROCE 22.0% 5y median, revenue 5y CAGR 34.6%, CFO/PAT 5y 44%, D/E 0.00 | ROCE median 25.9%, debt-free D/E 0.00, revenue +22.2% YoY, PAT +19.8%; cash conversion negative |
| DREDGECORP | poor | poor | 2 loss years in the last 5; low ROCE -0.0% 5y median — revenue 5y CAGR 9.6%, D/E 0.88 | median ROCE 2.6% 5y (red flag), cumulative 5y CFO/PAT 3,030%, revenue 5y CAGR 9.6%. |
| HINDWAREAP | poor | poor | 2 loss years in the last 5 — ROCE 10.0% 5y median, revenue 5y CAGR 7.2%, CFO/PAT 5y 629%, D/E 1.16 | 2 loss years in last 5; 5y median ROCE 12.6%; cumulative 5y CFO/PAT 633% |
| JNKINDIA | moderate | poor ✗ | cumulative 5y CFO negative (₹-23 cr) — ROCE 46.0% 5y median, revenue 5y CAGR 42.8%, CFO/PAT 5y -10%, D/E 0.16 | ROCE 17.5% (3y median), revenue Rs818.5cr in FY26, cumulative CFO -77.7cr; margins volatile. |
| JSLL | good | good | ROCE 51.0% 5y median, revenue 5y CAGR 53.5%, CFO/PAT 5y 108%, D/E 0.27 | ROCE 45.0% (3y median), revenue 3y CAGR 57.6%, D/E 0.00, margins 22.3/26.6/43.6% |
| JWL | moderate | moderate | ROCE 21.0% 5y median, revenue 5y CAGR 24.0%, CFO/PAT 5y 22%, D/E 0.33 | 5y median ROCE 20.0%, 5y revenue CAGR 51.7%, weak cash conversion CFO/PAT 5y 22% |
| JYOTICNC | moderate | poor ✗ | cumulative 5y CFO negative (₹-18 cr); 2 loss years in the last 5 — ROCE 21.0% 5y median, revenue 5y CAGR 31.5%, CFO/PAT 5y -2%, D/E 0.43 | ROCE 22.0% (3y median), revenue YoY 35.8%/15.2%, EBITDA 22.5–27.0%; cumulative CFO -99.2 cr (3y). |
| JYOTISTRUC | poor | poor | cumulative 5y CFO negative (₹-601 cr); 2 loss years in the last 5; low ROCE 1.0% 5y median; D/E 4.39 — revenue 3y CAGR 48.6%, CFO/PAT 5y -801% | median ROCE 1.0%, D/E 5.02x, cumulative 5y CFO -609.2cr; revenue 3y CAGR 49.5% and recent profitable quarters |
| KEI | good | moderate ✗ | ROCE 24.0% 5y median, revenue 5y CAGR 22.9%, CFO/PAT 5y 71%, D/E 0.04 | ROCE 25.0% 5y median, revenue 5y CAGR 23.2%, D/E 0.03 TTM; margins steady ~10% |
| KMEW | moderate | good ✗ | ROCE 25.0% 5y median, revenue 5y CAGR 50.6%, CFO/PAT 5y 99%, D/E 0.39 | ROCE 24.3% (5y median), revenue 5y CAGR 52.1% and PAT 62.8% CAGR; margins swing 30.5%-53.0%. |
| LAURUSLABS | moderate | moderate | ROCE 18.0% 5y median, revenue 5y CAGR 7.2%, CFO/PAT 5y 158%, D/E 0.48 | ROCE 19.7% 5y median, cumulative CFO/PAT 158%, 5y revenue CAGR 7.3% (PAT 5y -2.0%). |
| MAITHANALL | moderate | moderate | ROCE 26.0% 5y median, revenue 5y CAGR 6.1%, CFO/PAT 5y 30%, D/E 0.06 | ROCE 21.8% 5y median, D/E 0.06 (FY2026), 5y revenue CAGR 9.5%; margins volatile, CFO/PAT 30% (5y). |
| MASFIN | moderate | moderate | ROE 14.0% 5y median, revenue 5y CAGR 26.1% | ROE 12.5% 5y median, revenue 5y CAGR 26.1%, OPM median 76.9% and recent growth steady |
| MODINATUR | moderate | moderate | ROCE 14.0% 5y median, revenue 5y CAGR 10.2%, CFO/PAT 5y 93%, D/E 0.94, 1 loss year in 5 | ROCE 17.9% 5y median, revenue CAGR 5y 10.2%, cumulative CFO/PAT 5y 93% |
| NAMOEWASTE | moderate | moderate | ROCE 15.0% 5y median, revenue 5y CAGR 44.5%, CFO/PAT 5y 21%, D/E 0.03 | ROCE median 17.3% (2y), revenue +29.9% YoY, cumulative CFO -11.0cr and 0/2 FCF years; D/E 0.03. |
| NDL | moderate | moderate | ROCE 9.0% 5y median, revenue 5y CAGR 21.4%, CFO/PAT 5y 395%, D/E 0.18 | ROCE 5y median 11.2%, revenue 5y CAGR 21.0%, cumulative CFO/PAT 395% |
| NGLFINE | moderate | moderate | ROCE 19.0% 5y median, revenue 5y CAGR 14.2%, CFO/PAT 5y 80%, D/E 0.37 | ROCE 17.1% 5y median, revenue CAGR 5y 14.2%, cumulative CFO/PAT 5y 82% |
| ORIANA | good | good | ROCE 38.0% 5y median, revenue 5y CAGR 121.5%, CFO/PAT 5y 127%, D/E 0.67 | ROCE 32.1% (3y median), revenue up to Rs1,814cr in FY2026, CFO/PAT 136% (3y) |
| POCL | good | poor ✗ | weak cash conversion (CFO/PAT 5y 9%) — ROCE 14.0% 5y median, revenue 5y CAGR 52.6%, D/E 0.19 | ROCE 20.5% 5y median, revenue CAGR 5y 24.1%, cumulative CFO/PAT 5y 6% |
| QUESS | poor | moderate ✗ | ROCE 12.0% 5y median, revenue 5y CAGR 7.1%, CFO/PAT 5y 211%, D/E 0.11 | ROCE 11.7% 5y median, revenue -10.8% vs 3y, cumulative CFO/PAT 211% (5y) |
| RATNAVEER | poor | moderate ✗ | ROCE 12.0% 5y median, revenue 5y CAGR 24.3%, CFO/PAT 5y 24%, D/E 0.50 | Promoter holding fell 12pp to 38.7%; ROCE median 13.3% (3y); cumulative CFO/PAT -75% (3y) |
| REFEX | poor | poor | weak cash conversion (CFO/PAT 5y 2%) — ROCE 26.0% 5y median, revenue 5y CAGR 28.1%, D/E 0.15 | ROCE 22.9% 5y median, revenue 5y CAGR 29.3%, cumulative 5y CFO negative Rs-127.2cr |
| RKFORGE | moderate | moderate | ROCE 15.0% 5y median, revenue 5y CAGR 26.9%, CFO/PAT 5y 186%, D/E 0.74 | ROCE 5y median 14.5%, revenue 5y CAGR 26.9%, FY2026 FCF -85.3 cr on capex -925.1 cr |
| ROSSTECH | poor | poor | cumulative 5y CFO negative (₹-123 cr); D/E 2.64 — ROCE 10.5% 5y median, CFO/PAT 5y -300% | ROCE 26.2% (2y median), D/E 2.65 ttm, cumulative CFO -125.1cr (2y) |
| SAMBHV | moderate | good ✗ | ROCE 28.0% 5y median, revenue 5y CAGR 38.2%, D/E 0.35 | ROCE 16.1% (2y median), revenue +59.7% FY26, CFO/PAT 169% (2y) but FCF negative both years |
| SANGHVIMOV | moderate | poor ✗ | low ROCE 1.0% 5y median — revenue 5y CAGR 27.1%, CFO/PAT 5y 215%, D/E 0.51 | ROCE 16.1% 5y median, revenue 5y CAGR 36.7%, margins volatile (EBITDA 5y 37.4/42.2/61.6%). |
| SCHAND | moderate | poor ✗ | low ROCE 7.0% 5y median — revenue 5y CAGR 13.5%, CFO/PAT 5y 194%, D/E 0.13 | ROCE 10.1% (5y), revenue 5y CAGR 12.8%, cumulative CFO/PAT 193%, D/E 0.08 |
| SHARDACROP | good | moderate ✗ | ROCE 21.0% 5y median, revenue 5y CAGR 17.1%, CFO/PAT 5y 129%, D/E 0.00 | ROCE 18.3% 5y median, D/E 0.00, revenue CAGR 5y 17.1%, PAT CAGR 5y 24.3%, margins 8.9–20.4% |
| SHILCTECH | moderate | moderate | ROCE 54.0% 5y median, revenue 5y CAGR 40.8%, CFO/PAT 5y 75%, D/E 0.00 | ROCE 47.1% (5y), rev CAGR 41.3% (5y), D/E 0.00; recent PAT YoY Sep -28.2%, Jun -49.7%, Mar -48.7% |
| TARIL | moderate | moderate | ROCE 15.0% 5y median, revenue 5y CAGR 27.6%, CFO/PAT 5y 19%, D/E 0.30 | ROCE 22.0% 5y median, 5y rev CAGR 27.9%, cumulative CFO/PAT 5y 19%, D/E 0.30 |
| TATVA | poor | poor | low ROCE 7.0% 5y median — revenue 5y CAGR 11.0%, CFO/PAT 5y 92%, D/E 0.15 | ROCE 7.6% 5y median (red flag); CFO/PAT 92% 5y, D/E 0.21 ttm; recent quarters strong (Sep'26 rev +75.9%). |
| TECHERA | poor | moderate ✗ | ROCE 9.6% 5y median, revenue 5y CAGR 42.4%, CFO/PAT 5y 135%, D/E 0.61, 1 loss year in 5 | ROCE 10.2% (2y median), ttm ROCE 5.2%; interest cover 0.9x; promoter 35.2%. |
| TIPSMUSIC | good | good | ROCE 104.0% 5y median, revenue 5y CAGR 32.8%, CFO/PAT 5y 101%, D/E 0.02 | ROCE 76.0% 5y median, revenue 5y CAGR 32.8%, CFO/PAT 5y 102% |
| VENUSPIPES | moderate | moderate | ROCE 25.0% 5y median, revenue 5y CAGR 30.4%, CFO/PAT 5y 51%, D/E 0.43 | ROCE 27.8% 5y median, revenue 3y CAGR 28.5%, margins ~16%, 5y CFO/PAT 51%. |
| VINYAS | moderate | poor ✗ | cumulative 5y CFO negative (₹-29 cr) — ROCE 16.0% 5y median, revenue 5y CAGR 20.2%, CFO/PAT 5y -40%, D/E 0.56 | ROCE 22.9% (3y median), revenue YoY +29.7% in FY2026, cumulative CFO/PAT -105% (3y) |
| VOLTAMP | moderate | moderate | ROCE 25.0% 5y median, revenue 5y CAGR 25.5%, CFO/PAT 5y 64%, D/E 0.00 | ROCE 23.3% 5y median, D/E 0.00, revenue CAGR 5y 23.8%; margins median 16.7% |
| WINDLAS | moderate | moderate | ROCE 16.0% 5y median, revenue 5y CAGR 16.1%, CFO/PAT 5y 132%, D/E 0.06 | ROCE 15.7% 5y median, revenue 3y CAGR 20.8%, D/E 0.05; margins ~11-12%. |
