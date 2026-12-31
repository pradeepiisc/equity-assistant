# Intraday paper test — checkpoint 2 (2026-12-21, after 10 counted days)

Current rule v1: k2.5/3 turn to-close stop8% — 6 trades, net −₹4,594, −₹766 a trade.

A change goes live only if, on the same days, it makes ₹250+ more a trade and more in total, still beats the current rule without its single best trade, has 6+ trades, and the 2-year back-test does not disagree by more than ₹200 a trade (depth and stop are the parts it can test).

## The grid (every variant on every counted day)

| Variant | Trades | Won | Net | Per trade | Net without best |
|---|---:|---:|---:|---:|---:|
| k2.5/3 zone to-close stop8% (+7 variants with the same trades) | 9 | 44% | +₹5,650 | +₹628 | +₹182 |
| k3/3.5 zone to-close stop8% (+7 variants with the same trades) | 6 | 50% | +₹4,459 | +₹743 | −₹1,863 |
| k2.5/3 zone tgt2% stop8% (+7 variants with the same trades) | 9 | 56% | +₹3,779 | +₹420 | +₹1,863 |
| k2/2.5 zone to-close stop8% (+3 variants with the same trades) | 15 | 40% | +₹2,266 | +₹151 | −₹3,202 |
| k2.5/3 zone tgt3% stop8% (+7 variants with the same trades) | 9 | 44% | +₹2,050 | +₹228 | −₹865 |
| k3/3.5 zone tgt3% stop8% (+7 variants with the same trades) | 6 | 50% | +₹1,049 | +₹175 | −₹1,863 |
| k2/2.5 zone to-close stop8% overbought-ok (+3 variants with the same trades) | 17 | 41% | +₹315 | +₹19 | −₹5,153 |
| k2/2.5 turn to-close stop8% overbought-ok (+3 variants with the same trades) | 10 | 30% | +₹276 | +₹28 | −₹3,005 |
| k2/2.5 turn tgt3% stop8% overbought-ok (+3 variants with the same trades) | 10 | 30% | −₹92 | −₹9 | −₹3,005 |
| k3/3.5 zone tgt2% stop8% (+7 variants with the same trades) | 6 | 50% | −₹131 | −₹22 | −₹2,045 |
| k2/2.5 zone tgt3% stop8% (+3 variants with the same trades) | 15 | 40% | −₹289 | −₹19 | −₹3,202 |
| k2/2.5 turn tgt2% stop8% overbought-ok (+3 variants with the same trades) | 10 | 30% | −₹1,091 | −₹109 | −₹3,005 |
| **k2.5/3 turn to-close stop8% (current)** (+7 variants with the same trades) | 6 | 33% | −₹4,594 | −₹766 | −₹7,741 |

Why the top variants did not pass:

- k2/2.5 zone to-close stop8%: the 2-year back-test disagrees (₹423 vs ₹820 a trade)
- k2/2.5 zone to-close stop8% news-ok: the 2-year back-test disagrees (₹423 vs ₹820 a trade)
- k2/2.5 zone to-close nostop: the 2-year back-test disagrees (₹568 vs ₹820 a trade)
- k2/2.5 zone to-close nostop news-ok: the 2-year back-test disagrees (₹568 vs ₹820 a trade)
- k2/2.5 zone to-close stop8% overbought-ok: the 2-year back-test disagrees (₹423 vs ₹820 a trade)
- k2/2.5 zone to-close stop8% news-ok overbought-ok: the 2-year back-test disagrees (₹423 vs ₹820 a trade)

## gpt-4.1's filter ideas, replayed

- k2.5/3 zone to-close stop8% lower_highs<1: 4 trades, +₹12,086 — only 4 trades. _Most losing trades had 'lower_highs' = 1, indicating a persistent downtrend, while winners had 0; avoiding stocks in a clear downtrend reduces risk of catching falling knives._
- k2.5/3 zone to-close stop8% minute<=220: 7 trades, +₹9,528 — passes. _Losers tended to be entered later in the session (median 220 vs 110 for winners); restricting entry to earlier in the day avoids trades where price action has already deteriorated._

Its reading of the log: The trade log shows losers often had persistent downtrends and were entered late in the session, while winners were more likely to be in stocks not making lower highs and entered earlier. Applying these filters would have removed most losing trades without excluding many winners, improving the rule's robustness.

## Decision

**Changed** to v2: k2.5/3 zone to-close stop8% minute<=220 (7 trades, +₹9,528 on these days vs −₹4,594), from the next session.
