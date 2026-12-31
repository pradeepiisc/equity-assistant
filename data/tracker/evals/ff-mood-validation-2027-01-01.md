# FF Market Mood — how close our rebuild gets, 2027-01-01

Observations only: FF values are never alert levels, and nothing here says buy or sell.

- FF sessions stored: 375 — fit on the first 281 (2025-06-27 → 2026-08-14), held out the last 94 (2026-08-17 → 2026-12-31). Split by date (breadth is autocorrelated), not by hash.
- Universes tried: all, all_listed, all_listed_mc25, all_listed_mc50, all_mc100, all_mc50, all_mc500, eq, eq_listed, eq_listed_mc100, eq_mc100, eq_mc1000, eq_mc250, eq_mc500, eq_sme, eq_sme_listed_mc50, main, main_listed, main_mc500, n500; NSE market-cap snapshots on file: 40.

## Change since the last report (2027-01-01)

- Our mood score (% below DMA200), held out: 0.25 pt MAE (+0.00), 100.0% within 2 pt (+0.0)
- Momentum, held out: 3.70 pt MAE (+0.00), 24.5% within 2 pt (+0.0)
- FF mood labels collected: 1 (was 1)

| Metric | Held-out MAE (change) | Within 2 pt (change) |
|---|---|---|
| below20 | 0.23 (+0.00) | 100.0% (+0.0) |
| below50 | 0.20 (+0.00) | 100.0% (+0.0) |
| below200 | 0.25 (+0.00) | 100.0% (+0.0) |
| momentum | 3.70 (+0.00) | 24.5% (+0.0) |
| overbought | 29.16 (+0.00) | 83.0% (+0.0) |
| oversold | 35.14 (+0.00) | 80.9% (+0.0) |
| hi52 | 8.66 (+0.00) | 100.0% (+0.0) |
| lo52 | 5.75 (+0.00) | 100.0% (+0.0) |
| up3 | 8.17 (+0.00) | 100.0% (+0.0) |
| up5 | 6.63 (+0.00) | 100.0% (+0.0) |
| up10 | 1.67 (+0.00) | 100.0% (+0.0) |
| up20 | 0.32 (+0.00) | 100.0% (+0.0) |
| dn3 | 7.90 (+0.00) | 98.9% (+0.0) |
| dn5 | 4.62 (+0.00) | 100.0% (+0.0) |
| dn10 | 0.66 (+0.00) | 100.0% (+0.0) |
| dn20 | 0.18 (+0.00) | 100.0% (+0.0) |

## Numbers: the definition that matches FF on the fit days, scored on the held-out days

### % below DMA 20 / 50 / 200
- Definition: `{"universe": "main_mc500", "kind": "ema", "minp": 1}` (in use: `{"universe": "main_mc500", "kind": "ema", "minp": 1}`; 80 tried)

| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |
|---|---|---|---|---|
| below20 | 0.35 | **0.23** | -0.04 | 100.0% |
| below50 | 0.42 | **0.20** | -0.09 | 100.0% |
| below200 | 0.89 | **0.25** | -0.10 | 100.0% |

Number of stocks: FF's own count, read off its percentages on 198 fit days, is 116 stocks from this universe's on average. Fits within 0.05 pt of the best count as a tie, which the closer count breaks.

Next best on the fit days (mean fit MAE): `{"universe": "all_mc500", "kind": "ema", "minp": 1}` 0.538; `{"universe": "all_mc500", "kind": "ema", "minp": "w"}` 0.693; `{"universe": "eq_mc1000", "kind": "ema", "minp": "w"}` 0.78

### Momentum (% of stocks, RSI above a level)
- Definition: `{"universe": "all_mc100", "n": 13, "method": "wilder", "level": 50}` (in use: `{"universe": "all_mc100", "n": 13, "method": "wilder", "level": 50}`; 420 tried)

| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |
|---|---|---|---|---|
| momentum | 2.36 | **3.70** | 1.38 | 24.5% |

Next best on the fit days (mean fit MAE): `{"universe": "all_mc100", "n": 12, "method": "wilder", "level": 50}` 2.427; `{"universe": "all_mc100", "n": 14, "method": "wilder", "level": 50}` 2.491; `{"universe": "all_mc500", "n": 13, "method": "wilder", "level": 50}` 2.664

### Overbought / oversold (counts)
- Definition: `{"universe": "all_listed_mc50", "n": 14, "method": "wilder", "lo": 30, "hi": 70}` (in use: `{"universe": "all_listed_mc50", "n": 14, "method": "wilder", "lo": 30, "hi": 70}`; 240 tried)

| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |
|---|---|---|---|---|
| overbought | 17.22 | **29.16** | -26.22 | 83.0% |
| oversold | 14.50 | **35.14** | -31.86 | 80.9% |

Counts: MAE in stocks; within 2 pt = the miss is ≤ 2 % of the universe's size that day.

Next best on the fit days (mean fit MAE): `{"universe": "all_mc50", "n": 14, "method": "wilder", "lo": 30, "hi": 70}` 16.11; `{"universe": "all_mc100", "n": 14, "method": "wilder", "lo": 30, "hi": 70}` 16.7; `{"universe": "all_listed_mc25", "n": 14, "method": "wilder", "lo": 30, "hi": 70}` 17.31

### 52-week highs / lows (counts)
- Definition: `{"universe": "eq_listed", "window": 252, "src": "hl"}` (in use: `{"universe": "eq_listed", "window": 252, "src": "hl"}`; 160 tried)

| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |
|---|---|---|---|---|
| hi52 | 13.42 | **8.66** | -8.23 | 100.0% |
| lo52 | 6.64 | **5.75** | -0.82 | 100.0% |

Counts: MAE in stocks; within 2 pt = the miss is ≤ 2 % of the universe's size that day.

Next best on the fit days (mean fit MAE): `{"universe": "eq_listed", "window": 250, "src": "hl"}` 10.03; `{"universe": "eq_listed", "window": 245, "src": "hl"}` 10.09; `{"universe": "eq_listed", "window": 260, "src": "hl"}` 10.1

### Up / down 3-5-10-20 % on the day (counts)
- Definition: `{"universe": "eq_mc100"}` (in use: `{"universe": "eq_mc100"}`; 20 tried)

| Metric | Fit MAE | Held-out MAE | Held-out bias | Held-out within 2 pt |
|---|---|---|---|---|
| up3 | 8.35 | **8.17** | -0.89 | 100.0% |
| up5 | 6.92 | **6.63** | 6.39 | 100.0% |
| up10 | 1.88 | **1.67** | 1.58 | 100.0% |
| up20 | 0.29 | **0.32** | -0.28 | 100.0% |
| dn3 | 8.05 | **7.90** | 2.88 | 98.9% |
| dn5 | 4.13 | **4.62** | 4.36 | 100.0% |
| dn10 | 0.65 | **0.66** | 0.28 | 100.0% |
| dn20 | 0.07 | **0.18** | -0.16 | 100.0% |

Counts: MAE in stocks; within 2 pt = the miss is ≤ 2 % of the universe's size that day.

Next best on the fit days (mean fit MAE): `{"universe": "eq_listed_mc100"}` 4.06; `{"universe": "eq_mc250"}` 5.84; `{"universe": "eq_listed"}` 6.88

### Monthly trade, Nifty 500 (₹ k cr)
- Definition: `{"universe": "n500", "scale": 0.002154}` (in use: `{"universe": "n500", "scale": 0.002154}`; 4 tried)
- Months fit / held out: 26 / 8; mean abs error 4.7% fit, **6.4% held out**, 25% of held-out months within 5 %
- FF's moving average = the last 12 months (mean gap on FF's own columns 0.0133).

## Labels

**Momentum bands** are fixed in FF's page script (<25 Extreme Weak, <50 Weak, <75 Strong, else Extreme Strong): nothing to fit. Scored: does our momentum land in the band FF's own number is in?
- Held out (94 days): **85.1%** same band; always 'Weak' would score 68.1%. FF's bands on those days: {'Weak': 64, 'Extreme Weak': 21, 'Strong': 9}.

**Mood label (Bull / Dull / Bear).** FF states it for the latest day of each pull only, with no history — labels collected so far: 1 (Bull Market).
- Not enough yet to fit the rule (needs ≥ 10 labelled days and two different labels). Until then the rule is FF's gauge (cuts 35 / 65) read on the % below DMA200, the only reading that fits FF's first label ('Bull Market' at 67.5 % below).
- Agreement of each rule with the labels FF stated: below 35/65: 1; below 30/70: 0; below 40/60: 1; above 35/65: 0; above 30/70: 0; above 40/60: 0
- With the rule in use (`{"kind": "below", "lo": 35, "hi": 65}`) applied to both numbers, held out (94 days): **100.0%** same label as FF's number gives; always 'Dull Market' 87.2%. FF-rule labels on those days: {'Dull Market': 82, 'Bull Market': 12}.

## Regimes: the holdings basket's next 20 sessions (breadth.backtest)

277 sessions where all four exist (2025-11-19 → 2026-12-31); signal at a close, entry at the next close; the book holds 100 / 50 / 0 % in +1 / 0 / −1. Holdings-only uses breadth's rule (DMA50 share, 2-session confirmation); the mood regimes use the label rule with no confirmation; holdings + market = the holdings regime where it agrees with our mood, else the middle. Shadow only: the card's rule is not changed.

| Regime | Book return | Worst drawdown | Invested | Changes | Next 20 in +1 | in 0 | in −1 |
|---|---|---|---|---|---|---|---|
| Holdings only (in use) | 17.6% | -7.3% | 45% | 13 | 3.44% (74 d) | 0.98% (99 d) | 1.49% (104 d) |
| FF's mood | 13.6% | -19.4% | 67% | 11 | 2.46% (94 d) | 1.59% (183 d) | — (0 d) |
| Our mood | 12.6% | -20.1% | 67% | 11 | 2.18% (96 d) | 1.74% (181 d) | — (0 d) |
| Holdings + market | 8.7% | -12.3% | 50% | 2 | 5.40% (1 d) | 1.88% (276 d) | — (0 d) |

Fully invested over the same sessions: 15.3%, worst drawdown -23.5%. Today's holdings, equal weight: compare the rows, not the totals.

## Proposal

`{"version": 4, "dma": {"universe": "main_mc500", "kind": "ema", "minp": 1}, "rsi": {"universe": "all_mc100", "n": 13, "method": "wilder", "level": 50}, "obos": {"universe": "all_listed_mc50", "n": 14, "method": "wilder", "lo": 30, "hi": 70}, "hl52": {"universe": "eq_listed", "window": 252, "src": "hl"}, "moves": {"universe": "eq_mc100"}, "trade": {"universe": "n500", "scale": 0.002154}, "mood_rule": {"kind": "below", "lo": 35, "hi": 65}}`

Same as the definitions in use.
