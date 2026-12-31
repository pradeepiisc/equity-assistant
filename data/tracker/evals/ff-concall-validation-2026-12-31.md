# FF concall validation — 2026-12-31

FF's concall matrix is the answer key for our own Concall board. The goal is that our pipeline produces the same table by itself from each new or updated concall. FF never fills our cells.

- FF companies: 1634 · mapped to our stocks: 292 · unmapped: 1342
- Split by symbol hash: 1225 fit / 408 held out (208 / 84 of them ours)
- Quarters in FF's window: Q2 FY25 … Q2 FY27

## Change since the last report

- held-out number agreement: 86.6 % (+3.0 pt) (was 83.6 % on 2026-12-31)
- held-out share of FF's table we reproduce: 29.2 % (+2.1 pt) (was 27.1 % on 2026-12-31)
- held-out tag accuracy, rule in use: 86.8 % (+6.6 pt) (was 80.2 % on 2026-12-31)
- held-out tag accuracy, fitted rule: 86.8 % (-2.4 pt) (was 89.2 % on 2026-12-31)
- held-out tag accuracy on our own figures: 54.9 % (+4.3 pt) (was 50.6 % on 2026-12-31)

## Numbers: does our cell hold FF's figure?

Total against total, segments apart. Agree = same unit and the ranges overlap, or the mids differ by ≤ 1 pt (≤ 10 bps for a bps change, ≤ 5 % for ₹ Cr).

| set | both have it | agree | differs | FF only | ours only | agree % of both | share of FF's table reproduced |
|---|---|---|---|---|---|---|---|
| fit 75 % | 462 | 393 | 69 | 843 | 338 | 85.1 % | 30.1 % |
| **held out 25 %** | 187 | 162 | 25 | 368 | 122 | 86.6 % | 29.2 % |
| held out, fitted rule | 187 | 162 | 25 | 368 | 122 | 86.6 % | 29.2 % |
| all | 649 | 555 | 94 | 1211 | 460 | 85.5 % | 29.8 % |

Held out, by row:

| row | both | agree % | FF only | reproduced |
|---|---|---|---|---|
| sales | 82 | 91.5 % | 169 | 29.9 % |
| margin | 99 | 82.8 % | 174 | 30.0 % |
| profit | 6 | 83.3 % | 25 | 16.1 % |

### Why the cells differ (held out; fit set in brackets)

| cause | held out | fit | what to fix on our side |
|---|---|---|---|
| no transcript read | 327 | (763) | fetch / read that quarter's transcript |
| FF: no call this quarter | 61 | (108) | FF has no analysis for that quarter |
| read, no figure | 41 | (80) | the extractor read it but stored no figure for this row (re-read candidate) |
| FF: not provided | 35 | (122) | FF has none: ours only |
| FF: value held back | 26 | (108) |  |
| unit | 9 | (14) | ₹ Cr against %, or bps against a level |
| metric picked | 5 | (29) | the board's _pick chose another figure as the cell's main one (or FF did) |
| value | 5 | (14) | the extracted number itself differs |
| target year | 3 | (3) | a different target year picked |
| segment | 2 | (2) | total vs segment scope |
| derived base year | 1 | (7) | a derived figure (bps → level, ₹ Cr → %) worked out from a different base |

## FF values held back (never shown as a cell's value)

- 2914 FF cells held back. Reasons: FF worked the number out itself 1445, the number is not in FF's own quote 1275, a quarter's or sequential growth, not the year's guidance 279, FF's quote was not found in the transcript 38
- Against our own reading: held-back FF values differ from ours in 40.3 % of 134 cells; the FF values we use differ in 14.5 % of 649.

| stock | quarter | row | FF (held back) | ours | why |
|---|---|---|---|---|---|
| SAMHI | Q2 FY27 | sales | >=17% | 6–7% | the number is not in FF's own quote |
| DEEDEV | Q2 FY27 | sales | ≈31.4% | ₹47.7 Cr | FF worked the number out itself |
| HFCL | Q2 FY25 | sales | ≥≈30.8% p.a. | 25–30% | FF worked the number out itself |
| HFCL | Q3 FY26 | sales | 10-15% | ~20% | a quarter's or sequential growth, not the year's guidance |
| TANFACIND | Q4 FY26 | sales | 33.5-37.6% | 50–68% | FF worked the number out itself |
| MPSLTD | Q2 FY26 | sales | ≥≈43.6% p.a. | 40% | FF worked the number out itself |
| TAC | Q2 FY27 | sales | 10% | 75% | a quarter's or sequential growth, not the year's guidance |
| 543619 | Q2 FY26 | sales | 71.0-123.6% | 40–50% | FF worked the number out itself |
| ZENTEC | Q1 FY26 | sales | ≥≈83.3% p.a. | ₹6,000 Cr | FF worked the number out itself |
| ZENTEC | Q4 FY26 | sales | 45.5% | ₹4,000 Cr | FF worked the number out itself |
| ZTECH | Q3 FY26 | profit | ≈98% | ~100% | FF worked the number out itself |
| ZTECH | Q4 FY26 | margin | 13-14% (type n/a) | 50–60% | FF worked the number out itself |
| ZTECH | Q2 FY27 | sales | 400% | 60% | FF worked the number out itself |
| TARIL | Q3 FY25 | sales | ≈54.4% | 74% | FF worked the number out itself |
| ADVAIT | Q4 FY26 | margin | 12.73-13.23% (type n/a) | ~20% | FF worked the number out itself |

## Tags: raised / lowered / maintained / new

Our tag rule applied to FF's own figures (so only the rule is tested, not our extraction), fitted on the 75 % and scored on the 25 %. 'Before' = how often our rule compared with the same earlier quarter FF did.

| set | always 'maintained' | rule in use | fitted rule | 'before' quarter, fitted |
|---|---|---|---|---|
| fit 75 % (n=6512) | 24.1 % | 85.4 % | 85.5 % | 86.2 % |
| **held out 25 %** (n=2202) | 26.7 % | 86.8 % | 86.8 % | 86.0 % |

Rule in use: `{"tol_pct": 0, "tol_bps": 5, "tol_cr": 0.02, "cmp": "bounds", "max_gap": 8, "roll_gap": 2, "before": "same_tag", "derive_cr": true}`

Fitted (proposal): `{"tol_pct": 0, "tol_bps": 50, "tol_cr": 0.02, "cmp": "bounds", "max_gap": 8, "roll_gap": 2, "before": "same_tag", "derive_cr": true}`

Steps of the fit: tol_bps → 50 (85.5 %)

₹ Cr → % switch, fit-set number agreement: on 85.1 % · off 83.8 %.

Held-out confusion (FF → ours, fitted rule): new→new 892, maintained→maintained 459, raised→raised 284, lowered→lowered 277, lowered→new 68, raised→new 59, maintained→new 48, maintained→lowered 47, maintained→raised 35, raised→lowered 13

End to end (our own figures, cells where the numbers agree, held out): rule in use 54.9 %, fitted 54.9 %, always 'maintained' 30.2 % (n=162).

The board keeps the rule in use until the proposal is approved: `python -m tracker ff-concall --adopt`.

## Timing

- Our figure's filing came a median 5.0 days after FF's call date (n=492).
- Lead over FF: measured from the second pull on (baseline today).

## Transcripts to fetch

Followed stocks where FF has guidance for a quarter and we have neither a figure nor a transcript / presentation: 435.

513472 (Q2 FY26, Q3 FY26, Q4 FY26), 531569 (Q2 FY25, Q3 FY25), 543928 (Q1 FY27), 544224 (Q2 FY25), 544310 (Q4 FY25, Q2 FY26, Q4 FY26), 544354 (Q4 FY25, Q2 FY26, Q4 FY26), 544458 (Q1 FY27), 544460 (Q1 FY27), 544681 (Q1 FY27), 544746 (Q1 FY27), 544755 (Q4 FY26, Q1 FY27), AARTIPHARM (Q2 FY25, Q3 FY25, Q4 FY25, Q1 FY26, Q2 FY26, Q4 FY26, Q1 FY27), ACUTAAS (Q3 FY25, Q1 FY26, Q1 FY27), AEQUS (Q1 FY27), AEROFLEX (Q2 FY25, Q1 FY27), AJAXENGG (Q3 FY25, Q4 FY26, Q1 FY27), AJMERA (Q2 FY25, Q3 FY25), AKUMS (Q3 FY25, Q1 FY27), ALIVUS (Q4 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), ALLCARGO (Q2 FY26, Q3 FY26, Q1 FY27), AMANTA (Q4 FY26, Q1 FY27), ANAWIL (Q1 FY27), ANGELONE (Q3 FY25, Q4 FY25, Q2 FY26, Q3 FY26, Q4 FY26, Q2 FY27), APOLLO (Q3 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q1 FY27), APOLLOPIPE (Q2 FY25, Q3 FY25, Q1 FY27), ARDEE (Q1 FY27), ARIS (Q4 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), ASIANENE (Q4 FY26), AURIONPRO (Q2 FY25, Q3 FY25, Q1 FY26, Q1 FY27), AVALON (Q1 FY27), AVIENCE (Q1 FY27), AWHCL (Q2 FY25, Q3 FY25, Q4 FY26, Q2 FY27), BAJAJHCARE (Q1 FY27, Q2 FY27), BCONCEPTS (Q2 FY25, Q3 FY25), BLS (Q3 FY25, Q1 FY27), BLUESTONE (Q4 FY26, Q1 FY27), BLUSPRING (Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), BOSCHLTD (Q3 FY25, Q1 FY27), C2C (Q1 FY27), CAPACITE (Q3 FY25, Q4 FY25, Q1 FY27), CARYSIL (Q3 FY25, Q1 FY27), CONNPLEX (Q2 FY26, Q4 FY26), CPPLUS (Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), CUB (Q2 FY25, Q3 FY25, Q4 FY25, Q1 FY26, Q2 FY26, Q1 FY27), CYIENT (Q2 FY25, Q3 FY25, Q4 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q1 FY27), CYIENTDLM (Q3 FY25, Q1 FY27), DANISH (Q2 FY26, Q4 FY26), DCAL (Q3 FY25, Q4 FY25, Q1 FY27), DCBBANK (Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), DEEPAKFERT (Q2 FY25), DEEPINDS (Q3 FY25, Q4 FY25, Q1 FY27), DENTALKART (Q1 FY27), DIACABS (Q1 FY27, Q2 FY27), E2E (Q1 FY26, Q2 FY26, Q3 FY26), EXIDEIND (Q2 FY25, Q2 FY26, Q3 FY26, Q2 FY27), FCL (Q2 FY25), FINBUD (Q4 FY26), FRACTAL (Q4 FY26), GANESHCP (Q1 FY27), GAUDIUMIVF (Q1 FY27), GHCLTEXTIL (Q2 FY25, Q3 FY25, Q4 FY25, Q2 FY26, Q1 FY27), GLAND (Q4 FY25, Q3 FY26, Q4 FY26, Q1 FY27), GRAVITA (Q2 FY25, Q3 FY25, Q4 FY25, Q1 FY27), GREAVESCOT (Q2 FY25, Q1 FY27), HARIOMPIPE (Q3 FY25, Q4 FY25, Q1 FY27), HCC (Q1 FY27), HFCL (Q4 FY25, Q1 FY27), HONASA (Q4 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q1 FY27, Q2 FY27), HPL (Q3 FY25, Q4 FY25, Q2 FY27), ICIL (Q1 FY27), IEX (Q3 FY25, Q2 FY26, Q4 FY26, Q1 FY27), IFBIND (Q3 FY25, Q4 FY25), IIFL (Q2 FY25, Q4 FY25, Q1 FY26, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27), IMAGICAA (Q1 FY27), INDSWFTLAB (Q1 FY27), INOXINDIA (Q2 FY25, Q3 FY25, Q4 FY25, Q1 FY26, Q3 FY26, Q4 FY26, Q1 FY27), IRMENERGY (Q1 FY27), IVALUE (Q1 FY27), J&KBANK (Q3 FY25, Q1 FY27), JAINREC (Q1 FY27), JKIL (Q4 FY26, Q1 FY27), JSFB (Q2 FY25, Q4 FY25, Q1 FY27), JYOTHYLAB (Q2 FY25, Q3 FY25, Q1 FY26, Q2 FY26, Q3 FY26), KHADIM (Q2 FY25, Q4 FY26), KRN (Q1 FY27), KTKBANK (Q2 FY25, Q3 FY25, Q4 FY25, Q2 FY26, Q3 FY26, Q4 FY26, Q1 FY27, Q2 FY27), LAXMIINDIA (Q1 FY27), LEAPIND (Q1 FY27), LOTUSDEV (Q1 FY27), MACPOWE

## Re-reads (fit-set companies only, at most 5 per pull)

- Queued this run: 5 · status so far: {"done": 10, "queued": 5}

## Unmapped FF companies

1342 FF companies have no row in our stocks table (they show only with the board's FF-universe toggle). Largest by market cap:

Reliance Industr (RELIANCE), HDFC Bank Ltd. (HDFCBANK), Tata Consultancy Services Ltd. (TCS), Bajaj Finance (BAJFINANCE), Larsen & Toubro Ltd. (LT), Kotak Mah. Bank (KOTAKBANK), Hindustan Unilever Ltd. (HINDUNILVR), Life Insurance Corporation of India (LICI), Infosys Ltd. (INFY), Mahindra & Mahindra Ltd. (M&M), Adani Ports and Special Economic Zone Ltd. (ADANIPORTS), Titan Company Ltd. (TITAN), Maruti Suzuki India Ltd. (MARUTI), Eternal Ltd (ETERNAL), HCL Technologies Ltd. (HCLTECH), Hindustan Aeronautics Ltd. (HAL), Adani Power Ltd. (ADANIPOWER), Divis Laboratories Ltd (DIVISLAB), Ultratech Cement Ltd. (ULTRACEMCO), JSW Steel Ltd. (JSWSTEEL), NTPC (NTPC), Adani Enterprises Ltd. (ADANIENT), Bajaj Auto Ltd. (BAJAJ-AUTO), Bharat Electronics Ltd. (BEL), Oil & Natural Gas Corpn Ltd (ONGC), Asian Paints Ltd (ASIANPAINT), Avenue Super. (DMART), Hindustan Zinc Ltd. (HINDZINC), Grasim Industries Ltd. (GRASIM), Interglobe Aviation Ltd (INDIGO), Hindalco Industries Ltd (HINDALCO), Torrent Pharmaceuticals Ltd. (TORNTPHARM), Tata Steel Ltd. (TATASTEEL), DLF Ltd. (DLF), Wipro Ltd. (WIPRO), Tech Mahindra Ltd. (TECHM), Adani Green Energy Ltd. (ADANIGREEN), SBI Life Insurance Company Ltd. (SBILIFE), Pidilite Industries Ltd. (PIDILITIND), ABB India Ltd. (ABB)

## Examples of held-out differences

| stock | quarter | row | cause |
|---|---|---|---|
| STOVEKRAFT | Q4 FY25 | margin | unit |
| STOVEKRAFT | Q1 FY26 | margin | unit |
| STOVEKRAFT | Q2 FY27 | sales | value |
| TARIL | Q4 FY26 | sales | derived base year |
| TARIL | Q2 FY27 | margin | unit |
| KRN | Q4 FY25 | margin | value |
| SIYSIL | Q2 FY25 | sales | target year |
| GODREJAGRO | Q1 FY26 | margin | metric picked |
| YATHARTH | Q3 FY26 | margin | metric picked |
| ICIL | Q2 FY27 | sales | segment |
| UJJIVANSFB | Q1 FY26 | margin | target year |
| UJJIVANSFB | Q2 FY26 | sales | value |
