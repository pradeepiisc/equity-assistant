# What a year of your trades teaches — and whether a rule can do it for you

ZV3899 + WN5759, 19 Dec 2025 – 18 Dec 2026, from the Zerodha tradebooks and the reconstructed daily positions
(`tracker/portfolio_history.py`). Scripts: `data/tracker/lab/rotation/` (panel → decisions → analyze / features /
train_check → sim / grid / ablate → test / today).

Training data: everything up to the 19 Nov 2026 close. Test: the last 20 sessions, 20 Nov – 18 Dec, used once.

## 1. Your decisions, graded

5,559 decisions (one per account, stock and day): 828 new entries, 2,921 adds, 1,047 trims, 761 full exits, about
₹25 Cr traded on a ~₹4.5 Cr book. "Edge" = the stock's return after the decision minus the median of your ~430 names
over the same sessions; for a sale the sign is flipped, so + always means the decision was right.

| Decision | n | edge, 20 sessions | edge, 60 sessions | hit rate, 60 |
|---|---|---|---|---|
| Add to a holding | 2,921 | **+2.0%** | **+3.6%** | 48% |
| New entry | 828 | +1.0% | +2.9% | 47% |
| Trim | 1,047 | +0.3% | +0.6% | 57% |
| Full exit | 761 | −0.3% | −0.1% | 58% |

Your adds are the skill. Your exits, on average, did nothing: what you sold did as well afterwards as what you kept.

What separated the good decisions from the bad (training window only; edge at 60 sessions):

| | Right | Wrong |
|---|---|---|
| Buying / adding | within 15% of the 1-year high: entries +5.2%, adds +6.8% | >30% below the high: entries −1.7%, adds −3.6% (hit 34%); entries after a >25% month: −2.8% (hit 31%) |
| Selling | stocks >30% below the high: exits +4.3% (hit 74%), trims +6.6%; losers down >15%: exits +8.1% (hit 79%) | stocks within 15% of the high: exits −3.3%, trims −3.9%; winners up >15%: exits −5.9% |
| Regime | new entries in Deploy: +2.6% at 20 sessions | new entries in Hold cash: −0.2% at 20 (hit 45%); trims in Deploy: −0.7% |

In one line: **add to strong names, cut broken ones, leave winners and consolidating names alone, don't chase a
month's spike, and don't open new names while breadth says Hold cash.**

The time series agrees with the card: decisions were worth +1–2% (20 sessions, ₹-weighted) a month in Jan–Jun; from
September your monthly turnover doubled (₹1.7 Cr → ₹3.5 Cr) while the edge fell to about zero.

## 2. The rule set

Weekly, at the close (acted on at the next close; 0.25% round-trip charges):
- **Exit** a holding >30% below its 1-year high, or down >15% from your entry and under its DMA50 — at most two a week,
  most broken first.
- **Trim a third** of a holding up >25% in a month.
- **Add** (to 1.5× an equal weight) to holdings within 15% of their high, 0–25% over DMA50, not up >25% in a month —
  the strongest first, with the cash the sales raise.
- **Enter** up to three new names a day with the same profile, ranked by 3-month and 1-month momentum, from stocks you
  traded before or follow (watchlist / notes), median turnover ≥ ₹10 lakh — not while breadth says Hold cash.

Tuned on eleven 20-session blocks per account (48 combinations of exit depth, exit cap, weekly vs daily, trim level,
regime gate). Weekly rebalancing with an exit cap won clearly; exit depth and the gate mattered little.

| On the training blocks (per 20 sessions, mean of 22) | Rule set | You | No trading |
|---|---|---|---|
| Return | +1.66 to +1.75% | +1.39% | +1.28% |
| Beat no trading in | 77–86% of blocks | | |
| Turnover | ~32% | ~45–70% | 0 |

Removing the trims, or the exits, roughly halved the edge; removing both left nothing.
(The range is from re-runs: the order in which cash goes to equally-ranked adds moves the result by ±0.05 pts.)

## 3. The test — the last 20 sessions (20 Nov – 18 Dec 2026), out of sample

| | Rule set | You actually | No trading |
|---|---|---|---|
| ZV3899 | +1.89% | **+2.46%** | +2.01% |
| WN5759 | −0.29% | +0.65% | **+0.98%** |
| Turnover | 20% / 39% | 48% / 68% | 0 |

**The rule set lost to both** — your own trading in ZV3899 beat it and beat holding. What went wrong, honestly:
- The broken stocks it sold bounced (TECHERA +11%, SWIGGY +20%, NEWJAISA +18%, VMARCIND +15% after the sale): the
  October washout was followed by a rebound — the "cut broken names" rule's worst kind of month.
- It trimmed running winners every week (GREAVESCOT four times; it rose another 41% after the first trim). The trim
  rule rested on 25 training cases — too few to trust; the test is a warning about it.

One month is one sample: it doesn't disprove the rules, and it certainly doesn't prove them. What it does say is
that a mechanical version of your style is not yet better than you, and the evidence for automating it isn't there.

## 4. What does hold up

These are the robust findings — large samples, the same in both accounts, consistent at 20 and 60 sessions:
1. Adding to names near their highs is your edge — keep doing it.
2. Selling winners and names within 15% of their high cost you 3–6% on those positions over the next 3 months.
3. Cutting names >30% off their high, or losers down >15%, was right 3 times in 4.
4. New names opened while breadth says Hold cash lose; in Deploy they win.
5. Churn since September roughly doubled without adding value — the simplest gain is less of it.

## 5. If you want to go further

- Test the robust part only (rules 1–4, no trims) as a paper book for 30 sessions alongside your own trading — the
  tracker already has the ledger for scoring calls.
- More history: a second year of tradebook (Console allows earlier years) would double the training blocks.
- Conviction and thesis state (`conviction.py`, `thesis.py`) exist only from November 2026, so they couldn't be
  back-tested; they could gate the entries in the paper book.

---

# Revision (same day): both sides of the price, and the company behind it

Your critique: the rules sold bouncing names (C2C 125 → 200, SWIGGY, NEWJAISA) and trimmed names still running on
real news (GREAVESCOT's November sales, ARIS's promoter buying and new segment, ICIL's guidance and numbers,
SHALPAINTS' share swap with Hella Infra). Tested on every liquid NSE small cap, Jan 2024 – 19 Nov 2026 (117k
stock-days, before the test month), and on your own book. Scripts: `both_sides.py`, `fundamentals.py`, `sim2.py`,
`ablate2.py`, `ablate3.py`, `test2.py`, `today2.py`.

## 6. What the wider market says (excess return vs the median small cap, 60 sessions)

| Situation | n | Mean | Median | Beat the median |
|---|---|---|---|---|
| Any liquid small-cap day | 116,894 | +3.1% | 0.0% | 50% |
| **≥30% below the 1-year high, bouncing** (≥20% off the 20-day low, over DMA20) | 3,214 | −0.8% | −4.7% | **40%** |
| … bouncing on ≥1.5× volume | 2,093 | −1.6% | −5.5% | 38% |
| … bouncing + an order win / business update / big-investor buy (60d) | 922 | −0.7% | −4.3% | 41% |
| … bouncing + **promoter buying** (90d) | 240 | +4.8% | +2.0% | **54%** |
| … bouncing + **results growing** (PAT >25%, revenue >15% YoY) | 45 | +2.6% | +4.5% | **59%** |
| **Ran ≥25% in a month, still running** (near its 10-day high) | 3,019 | +5.3% | −1.1% | 48% |
| … still running + **results growing** | 140 | +16.2% | +16.6% | **71%** |
| … reversing (≥10% off its 10-day high, under DMA10) | 159 | +1.4% | −4.7% | 44% |

So you're half right, in a precise way:
- **A bounce alone doesn't rescue a broken stock** — 6 in 10 fade, volume or not, announcement or not. The bounce is
  a better price to sell at. **A bounce backed by promoter buying or growing results is different**: those beat the
  market more often than not. That is the part of your judgment the data confirms.
- **Don't trim a run that growing results stand behind** (71% kept beating the market, median +17% in 3 months).
  Runs without that support usually give some back (median −1%), though the few that keep going pay for the rest.
- Generic news — order wins, monthly updates, acquisitions — made no difference on average (also in
  `dev-backtest`, 2,716 stocks). What matters is promoter money and reported profit growth.

## 7. Rule set v2 and how it did

v2 = v1, but: a broken name or a run is kept when promoter buying (90 days) or growing results back it; a run is
trimmed only when it reverses; new names with that support rank higher; "sell into the bounce" when a broken name
without support bounces.

| | Training blocks, vs no trading (per 20 sessions) | Test month ZV3899 | Test month WN5759 |
|---|---|---|---|
| You | — | +2.46% | +0.65% |
| No trading | — | +2.01% | **+0.98%** |
| v1, price only | +0.33 pts (73% of blocks) | +2.08% | +0.73% |
| v2, both sides + support | +0.14 pts (68%) | **+2.55%** | +0.07% |
| v3, v1 + support guard only | +0.25 pts (73%) | +2.13% | +0.63% |

Not a clear improvement: v2 beat you and holding in ZV3899 and lost in WN5759; on the training months it was a
little worse. Piece by piece (training): the support guard on exits and entries is neutral; **trimming only on a
reversal is what costs** (+0.33 → +0.07 pts) — in your book, trimming runs is what paid for the adds to strong names,
which is where your edge is. With fresh money doing that job (you added ₹2.3 Cr this year), the trims matter less.

The test month is no longer a clean test either — your critique came from it — so treat these numbers as a check, not
proof.

## 8. Why the company side didn't help more: data gaps

For the names you raised, at the 19 Nov and 18 Dec closes the data held:

| Stock | Promoter buying found | Latest results in the XBRL set |
|---|---|---|
| C2C, SWIGGY, NEWJAISA, SHALPAINTS, BPLPHARMA | none | not covered |
| GREAVESCOT | none | Sep quarter PAT −81%, revenue +44% (the November sales jump isn't a structured number) |
| ARIS | **none — your recent promoter buying isn't in the feeds** | PAT +46%, revenue +28% |
| ICIL | none | PAT +238%, revenue +57% → v2 keeps it |

1. **Promoter buying after April 2026 is mostly missing**: NSE's insider-trading API stopped returning data in late
   April; SAST disclosures matched to known promoters recover 377 open-market buys (May–Dec) but miss small ones like
   ARIS's. The tracker's own `insider_trade` events since November carry no buyer / quantity yet.
2. **Results cover 252 companies**; SME and many small holdings (C2C, SHALPAINTS …) have none.
3. **Monthly business numbers, guidance and share swaps aren't structured historically** — the tracker reads them
   live only since Oct 2026 (concall guidance, results reviews), too short to back-test.
4. **10–15-year charts**: the local price history goes back to Jan 2024 (Screener's 10-year financials are snapshots,
   not point in time), so the long-term view couldn't be tested. In the 3 years there is, a bounce in a broken stock
   with its long-term trend intact (over a rising DMA200) did *worse* (29% beat, n=96) — too few to lean on.

## 9. Making it actionable

Not an autonomous trader — the evidence doesn't support that yet. A **15-minute evening list** instead of the 9-to-4
session, in four parts, each line with its reason and the company's recent developments beside it:

1. **Exit** — ≥30% off the high (or down >15% and under DMA50) with no promoter buying and no growing results; when it
   is bouncing, the bounce is the exit. Today (ZV3899): C2C, RADIOWALLA.
2. **Hold — don't sell** — broken but backed: 15 today, e.g. YASHO (PAT +593%), HFCL (+435%), TARIL, ASIANENE, KRN.
3. **Trim** — runs that are reversing, without support: AURIONPRO, VMARCIND, SUBAHOTELS, HMAAGRO. Runs with growing
   results are never on it (ICIL, ARIS).
4. **Add / enter** — within 15% of the high, over DMA50, results-backed first: AEROFLEX, SYRMA, AVALON, EIMCOELECO,
   KMEW, PVRINOX …; new names BOSCHLTD, WELSPUNLIV, AKUMS — none while breadth says Hold cash.

Your judgment stays in the loop: where you know something the data doesn't (ARIS's promoter buying, Greaves' sales),
you override, and the override is recorded. The tracker's ledger then scores both the list and your overrides after
5 / 20 sessions — within a couple of months that answers, with your own numbers, how much your company reading adds
on top of the rules.

To make the company side count, three data fixes, in order of value:
1. Promoter buying after April 2026: read the PIT disclosures' XBRL / PDF (who, how many, market or not).
2. Results for every holding, SME included (BSE / NSE SME XBRL).
3. Monthly business-update numbers (auto sales, volumes) into a time series — the Greaves case.
