# Intraday dip-buy — daily-bar back-test

The daily-bar back-test behind intraday.py's rule v1 (there are no stored intraday prices before 30 Nov 2026).

Proxy of the intraday dip-buy: a limit at previous close × (1 − max(k × ATR14%, 3%)); filled when the day's low reaches
it (at the open when the stock opens below it); out at the close, or at an 8% stop (counted whenever the low touches it —
pessimistic, the low may come before the bounce). Every filter uses data to the previous session. Results days (filed that
day or the session before, tracked stocks) are left out. Costs: Zerodha intraday on NSE + 0.1% slippage a side, ₹1 lakh
a trade. Universes: 'ours' = the tracker's NSE EQ basket (held / exited / watchlist — chosen today, so survivorship
flatters it), 'broad' = every NSE EQ stock trading ₹2 cr+ a day (20-day median).

python -m tracker.intraday_backtest   → tracker/intraday_stats.json + data/tracker/evals/intraday-backtest-<date>.md

| Universe | k × ATR | Stop | Trades | Won | Net a trade | 2026 trades | 2026 net a trade | 2026 ₹ per 15 sessions (≤3/day) |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| ours | 2 | none | 587 | 62.9% | ₹1,203 | 153 | ₹270 | ₹2,403 |
| ours | 2 | 8% | 587 | 61.2% | ₹908 | 153 | ₹194 | ₹1,626 |
| ours | 2.5 | none | 271 | 62.4% | ₹2,382 | 62 | ₹724 | ₹2,682 |
| ours | 2.5 | 8% | 271 | 59.4% | ₹1,753 | 62 | ₹554 | ₹1,979 |
| ours | 3 | none | 165 | 67.9% | ₹3,196 | 32 | ₹891 | ₹1,900 |
| ours | 3 | 8% | 165 | 64.2% | ₹2,432 | 32 | ₹727 | ₹1,550 |
| ours | 3.5 | none | 94 | 71.3% | ₹3,230 | 14 | ₹933 | ₹871 |
| ours | 3.5 | 8% | 94 | 69.1% | ₹2,866 | 14 | ₹440 | ₹411 |
| broad | 2 | none | 8056 | 58.5% | ₹907 | 2498 | ₹405 | ₹12,516 |
| broad | 2 | 8% | 8056 | 57.6% | ₹716 | 2498 | ₹278 | ₹8,387 |
| broad | 2.5 | none | 3667 | 61.8% | ₹1,611 | 1023 | ₹667 | ₹18,375 |
| broad | 2.5 | 8% | 3667 | 60.3% | ₹1,312 | 1023 | ₹499 | ₹13,032 |
| broad | 3 | none | 1998 | 64.5% | ₹2,230 | 534 | ₹1,072 | ₹19,857 |
| broad | 3 | 8% | 1998 | 62.8% | ₹1,858 | 534 | ₹909 | ₹17,442 |
| broad | 3.5 | none | 1137 | 63.2% | ₹2,485 | 267 | ₹1,274 | ₹20,394 |
| broad | 3.5 | 8% | 1137 | 61.6% | ₹2,106 | 267 | ₹1,060 | ₹17,403 |
