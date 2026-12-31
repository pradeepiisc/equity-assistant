# Price zones back-test — what happened after the moments that make a holder sell or buy in a hurry

*Built 2026-11-29 by `python -m tracker zones-backtest` (tracker/zones_backtest.py). The live verdicts (tracker/zones.py) quote these numbers from tracker/zones_stats.json.*

**How it was run.** NSE daily bhavcopy, main board and SME, 2024-01-01 – 2026-11-27, split / bonus adjusted; 2,483 small, micro and SME stocks (Nifty 100 and Midcap 150 left out; 60-day median turnover ≥ ₹20 lakh, price ≥ ₹20). BSE-only stocks (Merritonix) are not in it: the tracker's BSE prices start Sep 2025. Bear / base / bull come from the four point-in-time rebuilds of the P/E back-test (30 Aug 2024, 29 Nov 2024, 28 Feb 2025, 28 Nov 2025; main board).

**Read the cells as** median move (share of cases that rose). A *sale at the break* is 2% under the average (or the open if it gapped below); a *mid-panic sale* is halfway between the open and the low; *from the close* is that day's close. A share above 50% means holding beat that sale. *vs typical* = against the median small cap (or SME) over the same sessions — it strips out a rally or a crash.

## 1. Intraday breaks of the 200-day average (6,301 cases; at least five closes above it first)

The close decides. A break that recovers into the close usually bounces; one that closes at the low doesn't — and after the close, the stock behaves like the typical small cap (the last column).

| | n | next close | 5 sessions | 20 sessions | 60 sessions | 60 sessions vs typical |
|---|---|---|---|---|---|---|
| closed in the top quarter of the range | 601 | +4.6% (94%) | +4.5% (77%) | +3.4% (63%) | +3.6% (58%) | +0.7% (52%) |
| upper-middle | 943 | +2.4% (84%) | +2.3% (69%) | +0.6% (53%) | -1.1% (48%) | +0.6% (52%) |
| lower-middle | 1,635 | +1.2% (65%) | +0.8% (56%) | -0.4% (48%) | -3.8% (41%) | -0.3% (49%) |
| closed in the bottom quarter | 3,122 | 0.0% (49%) | -0.1% (49%) | -2.0% (42%) | -5.4% (37%) | 0.0% (50%) |

By where it closed against the average:

| | n | next close | 20 sessions | 60 sessions |
|---|---|---|---|---|
| closed back above it | 1,848 | +3.1% (87%) | +1.5% (57%) | -0.6% (49%) |
| 0–3% under | 3,671 | +0.6% (59%) | -1.0% (45%) | -4.4% (40%) |
| 3–5% under | 568 | -1.7% (30%) | -3.6% (37%) | -5.9% (36%) |
| 5%+ under | 214 | -4.3% (15%) | -6.8% (28%) | -7.6% (30%) |

By the market that day, and the market's trend (share of small caps above their own 200-day average):

| | n | 20 sessions | 60 sessions |
|---|---|---|---|
| the market fell 1.5%+ that day | 2,558 | 0.0% (50%) | -1.9% (45%) |
| an ordinary down day | 2,735 | -1.4% (44%) | -5.2% (38%) |
| the market rose | 1,008 | +0.2% (50%) | -4.2% (42%) |
| weak market (< 35% above) | 1,758 | -1.0% (46%) | +2.2% (55%) |
| 35–60% above | 4,028 | +0.1% (50%) | -5.5% (36%) |
| strong market (> 60% above) | 515 | -4.0% (30%) | -6.7% (32%) |

What a holder could do, value after 60 sessions per ₹1 held at the previous close (mean):

| | sell at the break | hold | sell at a close 3%+ under | sell after two closes under | sell into the bounce to the average (10 sessions) |
|---|---|---|---|---|---|
| all breaks | 0.958 | 0.956 | 0.958 | 0.965 | 0.970 |
| closed back above | 0.955 | 0.982 | 0.982 | 0.982 | 0.982 |
| closed under | 0.960 | 0.946 | 0.948 | 0.958 | 0.965 |
| weak close, own fall, healthy market | 0.946 | 0.851 | 0.922 | 0.913 | 0.916 |

The 50-day average behaves the same (15,104 breaks): closing in the top quarter, next close +4.7% (93% higher); in the bottom quarter 0.0% (49%).

The 100-day average behaves the same (9,983 breaks): closing in the top quarter, next close +4.6% (94% higher); in the bottom quarter 0.0% (51%).

Both halves of the period agree: top-quarter closes +5.5% / +4.2% next close (2024 – Jun 2025 / Jul 2025 – Nov 2026), bottom-quarter -0.2% / +0.1%.

## 2. Panic-low days: the low 7%+ under the previous close on 3× the usual volume (6,921 cases)

*Usual volume* = the median of the last 50 sessions, so one earlier spike doesn't hide the next. *Buy at the close* = adding at that day's close.

| | n | next close vs mid-panic sale | 20 sessions | buy at the close, 60 sessions | … vs typical |
|---|---|---|---|---|---|
| recovered into the top quarter | 520 | +6.2% (94%) | +6.1% (66%) | -1.4% (49%) | -1.0% (47%) |
| upper-middle | 918 | +2.7% (76%) | +2.5% (59%) | +1.9% (53%) | +1.1% (53%) |
| lower-middle | 1,738 | -0.6% (44%) | -0.8% (47%) | +0.4% (51%) | -0.7% (48%) |
| closed at the low | 3,745 | -3.2% (20%) | -3.6% (38%) | -1.9% (46%) | -1.4% (46%) |

By the market that day:

| | n | 20 sessions vs mid-panic sale | buy at the close, 20 sessions | 60 sessions |
|---|---|---|---|---|
| the market fell 1.5%+ | 2,353 | +1.8% (54%) | +3.1% (58%) | +5.7% (61%) |
| an ordinary down day | 3,016 | -3.0% (40%) | -2.3% (42%) | -3.5% (42%) |
| the market rose | 1,552 | -2.1% (43%) | -1.8% (44%) | -4.3% (42%) |

Buying more at the close of a panic day had no edge over the typical small cap, except when the whole market panicked. The panic price itself is the mistake: selling into a day that recovers gives away the bounce.

## 3. Blow-off days: up 8%+ on 4× the usual volume after a run (25%+ over the 50-day average or +30% in 20 sessions) — 2,363 cases

Holding on after a blow-off was worse than selling at its close: Blow-off days (+8% on 4x the usual volume after a run, 2,363): holding on, 60 sessions later -4.6% (43% higher), 120 sessions -8.4%. The typical fall within 60 sessions was -17%. Selling half and trailing the rest 15% under its peak: mean 1.00 vs 0.99 holding, median 0.96 vs 0.91. Only 9% of the time was that day's high the top for the next 60 sessions — the price often runs a little further first.

| | n | 20 sessions | 60 sessions | 120 sessions | 60 vs typical |
|---|---|---|---|---|---|
| next day fell 5%+ | 270 | -10.3% (21%) | -15.1% (23%) | -18.9% (29%) | -13.3% (27%) |
| next day fell 0–5% | 952 | -4.8% (35%) | -6.3% (40%) | -11.7% (37%) | -4.4% (41%) |
| next day rose | 1,141 | +1.8% (55%) | 0.0% (50%) | -3.6% (44%) | +0.6% (51%) |

Tracked companies — results that week or not:

| | n | 20 sessions | 60 sessions | 120 sessions | 120 vs typical |
|---|---|---|---|---|---|
| results within 3 days | 33 | +12.0% (69%) | +13.2% (55%) | +20.9% (70%) | +28.4% (70%) |
| no results | 279 | -1.6% (44%) | -3.2% (47%) | -3.2% (43%) | -0.9% (49%) |

Per ₹1 at the blow-off close, after up to 120 sessions (mean / median):

| hold | sell all | sell half, trail the rest 15% under its peak | sell half, the rest on a close under the 20-day average | trail all 15% under its peak | sell all at the next close if it falls 5%+ |
|---|---|---|---|---|---|
| 0.988 / 0.911 | 1.000 / 1.000 | 1.002 / 0.963 | 1.001 / 0.976 | 1.004 / 0.926 | 0.990 / 0.932 |

## 4. Reaching the bear, base or bull case (point-in-time estimates, the first touch within 63 sessions)

Counted only when the price was outside the zone on the estimate date and moved into it. Bear = the low within 5% of it (bought there); base / bull = the high within 5% of it (held on from there).

| | n | 20 sessions | 60 sessions | 120 sessions | 250 sessions | 120 vs typical |
|---|---|---|---|---|---|---|
| bear case | 80 | +3.3% (62%) | +3.8% (61%) | +20.6% (72%) | +0.5% (54%) | +19.3% (70%) |
| base case | 76 | -2.8% (36%) | +1.5% (53%) | +3.7% (57%) | -3.4% (49%) | +8.5% (59%) |
| bull case | 48 | -2.8% (40%) | -3.5% (48%) | -12.0% (44%) | -21.6% (36%) | -4.0% (44%) |

50% of bear touches reached the base case within a year.

Bear touches by estimate date:

| | n | 20 sessions | 60 sessions | 120 sessions | 120 vs typical |
|---|---|---|---|---|---|
| 2024-08-30 | 12 | +3.8% (75%) | -3.6% (42%) | +1.4% (50%) | +11.2% (67%) |
| 2024-11-29 | 18 | -1.9% (39%) | +9.1% (78%) | +8.6% (67%) | +14.3% (67%) |
| 2025-02-28 | 9 | +18.3% (89%) | +35.9% (89%) | +26.6% (100%) | +10.4% (67%) |
| 2025-11-28 | 41 | +2.9% (63%) | +1.9% (54%) | +29.9% (76%) | +26.0% (73%) |

Bull touches by estimate date:

| | n | 20 sessions | 60 sessions | 120 sessions | 120 vs typical |
|---|---|---|---|---|---|
| 2024-08-30 | 10 | -0.4% (50%) | -9.2% (40%) | -15.2% (30%) | +6.9% (60%) |
| 2024-11-29 | 12 | -6.0% (25%) | -31.7% (8%) | -20.0% (8%) | -8.5% (8%) |
| 2025-02-28 | 20 | -0.9% (50%) | +8.2% (70%) | +8.3% (70%) | +1.0% (55%) |
| 2025-11-28 | 6 | -13.5% (17%) | +9.2% (67%) | +31.5% (50%) | +23.5% (50%) |

Small numbers and one market cycle, but the direction held on every date for the bear (120 sessions vs the typical small cap) — the bear case worked as a floor to buy at, the bull as a level to book at.

## 5. The three cases that prompted this

**Merritonix — sold at ~₹350 (bought ₹428); low ₹325, close ₹351.7, ₹399 the next day** (2026-11-25)

- open ₹358.4 · high ₹358.4 · low ₹325.0 (-10.8%) · close ₹351.7 (-3.5%); closed at 80% of the day's range; volume 4.4× its 50-session median
- 50-day average ₹408
- 14% under the 50-day average
- next close +13.4%, five sessions on +10.6%; 27 Nov 2026: +10.6% from that close
- today's anchored levels: bear ₹330 · base ₹496 · bull ₹794

**Anawil — the fall to the 330s the user wished they had bought** (2026-11-06)

- open ₹395.0 · high ₹405.0 · low ₹334.1 (-14.8%) · close ₹367.5 (-6.3%); closed at 47% of the day's range; volume 2.9× its 50-session median
- 50-day average ₹422
- 13% under the 50-day average
- next close +4.8%, five sessions on +7.0%; 27 Nov 2026: +6.1% from that close
- no bear / base / bull on record

**Yasho — Q1 FY27 results day** (2026-07-31)

- open ₹3,258.9 · high ₹3,858.7 · low ₹3,225.0 (+0.3%) · close ₹3,858.7 (+20.0%); closed at 100% of the day's range; volume 10.8× its 50-session median
- 50-day average ₹2,748
- 39% over the 50-day average, 113% over the 200-day
- next close +0.7%, five sessions on +7.6%; 27 Nov 2026: -12.2% from that close
- today's anchored levels: bear ₹1,751 · base ₹2,501 · bull ₹4,002

**Yasho — ₹4,915 on heavy volume, the day the user wished they had sold** (2026-08-18)

- open ₹4,400.0 · high ₹4,994.0 · low ₹4,399.9 (+0.9%) · close ₹4,915.8 (+12.7%); closed at 87% of the day's range; volume 9.0× its 50-session median
- 50-day average ₹3,227
- 50% over the 50-day average, 149% over the 200-day
- next close -9.1%, five sessions on -14.5%; 27 Nov 2026: -31.1% from that close
- today's anchored levels: bear ₹1,751 · base ₹2,501 · bull ₹4,002

**Yasho — the day after** (2026-08-19)

- open ₹4,910.0 · high ₹4,911.2 · low ₹4,411.6 (-10.3%) · close ₹4,470.8 (-9.1%); closed at 12% of the day's range; volume 6.0× its 50-session median
- 50-day average ₹3,276
- 35% over the 50-day average, 125% over the 200-day
- next close -4.2%, five sessions on -2.3%; 27 Nov 2026: -24.2% from that close
- today's anchored levels: bear ₹1,751 · base ₹2,501 · bull ₹4,002

What the rules below would have said: **Merritonix** — a panic-low day at its bear case that recovered into the close (80% of the range): hold, don't sell; with the story intact, add. **Anawil** — a 15% intraday fall on ~3× its usual volume that closed mid-range: wait for the close, then hold (no edge to sell); add only with a bear case on record, which Anawil doesn't have yet. **Yasho** — 31 Jul was a blow-off on results day: let it run; 18 Aug was a blow-off with no news, 50% over its 50-day average and ~150% over its 200-day: book half; 19 Aug fell 9% the morning after a blow-off: sell the rest.

## 6. The rules the live verdicts use

1. **Before 15:10, a fall is not a decision.** Breaks of an average, panic lows and the bear zone say *wait for the close* — unless the company's own news explains the fall, which the AI verdict weighs.
2. **From 15:10 the range decides.** In the upper half of the day's range → hold. In the bottom 30% and 3%+ under the broken average (or 5%+ under the bear), on the stock's own fall → reduce, or sell into the bounce back to the average within ten sessions (it beat selling at the close).
3. **The bear zone with the story intact is where adding paid** — in tranches; not on a day that closes weak (wait for it to steady) and not when the results, order inflow or commitments broke.
4. **The bull zone and blow-offs are where booking paid** — sell half into strength and trail the rest 15% under its peak; sell the rest if the next day falls 5%+. Unless results drove the move: then let it run.
5. **A market-wide sell-off is not the stock's break** — hold; it is also when buying the panic paid.
6. Base case: informational — the estimate's fair value a year out; reaching it early is a reason to look, not a signal.

## Caveats

- Daily bars: the *panic price* models where a hurried sale lands; live, the 15:10 reading stands in for the close.
- One market cycle (the 2024 rally, the crash to Mar 2025, the recovery, 2026). Touch counts are small (bear 80, bull 48), main board only.
- Results tags only for tracked companies with NSE XBRL; their counts are small (see the tables).
