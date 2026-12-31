# Intraday paper test — checkpoint 1 (2026-12-14, after 5 counted days)

Current rule v1: k2.5/3 turn to-close stop8% — 1 trades, net +₹14, +₹14 a trade.

A change goes live only if, on the same days, it makes ₹250+ more a trade and more in total, still beats the current rule without its single best trade, has 6+ trades, and the 2-year back-test does not disagree by more than ₹200 a trade (depth and stop are the parts it can test).

## The grid (every variant on every counted day)

| Variant | Trades | Won | Net | Per trade | Net without best |
|---|---:|---:|---:|---:|---:|
| k3/3.5 zone to-close stop8% (+7 variants with the same trades) | 2 | 100% | +₹15,782 | +₹7,891 | +₹6,321 |
| k2.5/3 zone to-close stop8% (+7 variants with the same trades) | 3 | 67% | +₹14,428 | +₹4,809 | +₹4,967 |
| k2/2.5 zone to-close stop8% (+3 variants with the same trades) | 6 | 50% | +₹13,629 | +₹2,272 | +₹4,169 |
| k2/2.5 zone to-close stop8% overbought-ok (+3 variants with the same trades) | 7 | 43% | +₹13,502 | +₹1,929 | +₹4,042 |
| k3/3.5 zone tgt3% stop8% (+7 variants with the same trades) | 2 | 100% | +₹5,827 | +₹2,913 | +₹2,912 |
| k2/2.5 turn tgt3% stop8% (+3 variants with the same trades) | 3 | 67% | +₹5,578 | +₹1,859 | +₹2,664 |
| k2.5/3 zone tgt3% stop8% (+7 variants with the same trades) | 3 | 67% | +₹5,326 | +₹1,775 | +₹2,412 |
| k2/2.5 turn tgt3% stop8% overbought-ok (+3 variants with the same trades) | 4 | 50% | +₹4,847 | +₹1,212 | +₹1,932 |
| k2/2.5 zone tgt3% stop8% (+3 variants with the same trades) | 6 | 50% | +₹4,528 | +₹755 | +₹1,614 |
| k2/2.5 zone tgt3% stop8% overbought-ok (+3 variants with the same trades) | 7 | 43% | +₹4,401 | +₹629 | +₹1,487 |
| k3/3.5 zone tgt2% stop8% (+7 variants with the same trades) | 2 | 100% | +₹3,829 | +₹1,915 | +₹1,914 |
| k2/2.5 turn tgt2% stop8% (+3 variants with the same trades) | 3 | 67% | +₹3,581 | +₹1,194 | +₹1,665 |
| **k2.5/3 turn to-close stop8% (current)** (+15 variants with the same trades) | 1 | 100% | +₹14 | +₹14 | ₹0 |

Why the top variants did not pass:

- k3/3.5 zone to-close stop8%: only 2 trades
- k3/3.5 zone to-close stop8% overbought-ok: only 2 trades
- k3/3.5 zone to-close stop8% news-ok: only 2 trades
- k3/3.5 zone to-close stop8% news-ok overbought-ok: only 2 trades
- k3/3.5 zone to-close nostop: only 2 trades
- k3/3.5 zone to-close nostop overbought-ok: only 2 trades

## gpt-4.1's filter ideas, replayed

- none

Its reading of the log: The trade log shows only one winner and no losing trades, so there is no evidence to support any filter that would have removed losers without also removing winners. With such limited data, proposing extra entry filters is not justified.

## Decision

**No change.** The current rule stays.
