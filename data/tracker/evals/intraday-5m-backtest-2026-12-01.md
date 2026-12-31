# Intraday rules on history — 5-minute candles, 2026-09-02 → 2026-12-01

Data: Yahoo Finance 5-minute candles (yfinance; the last ~60 sessions, free, unofficial — the user chose it), for the
basket and every NSE EQ stock trading ₹2 cr+ a day (the paper test's list), cached in data/tracker/intraday/hist5m/.
Each session is rebuilt as the live engine sees it: a "reading" every 5 minutes at the close of each candle (09:20 …
15:30), the previous close and the features from the bhavcopy files before the day (intraday.features), the market's
median move per reading, results and material news known at the moment (feed_items by their own time — the feeds start
17 Oct 2026, so before that only the basket's results filings are known). A stock-day whose last candle disagrees with
the bhavcopy close by 1.5%+ (a split Yahoo adjusted for) is left out.

60 sessions; 1360 stocks with candles; stock-days left out for a split mismatch: 811. Results and news before 17 Oct 2026: the basket's results filings only.

## The dip rule (paper trades, at most 3 a day, ₹1 lakh, Zerodha intraday charges, 0.1% slippage a side)

Rule v1 (k2.5/3 zone to-close stop8%): **57 trades, 44% won, net +₹17,859, +₹313 a trade** (first half −₹9,460, second half +₹27,319; basket +₹10,019 on 13; charges ₹4,707).

| Variant | Trades | Won | Net | Per trade | Without best | 1st half | 2nd half | Basket |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| k2/2.5 turn to-close stop8% | 76 | 47% | +₹47,409 | +₹624 | +₹21,517 | +₹24,936 | +₹22,473 | +₹7,626 |
| k2/2.5 turn to-close stop8% overbought-ok | 81 | 44% | +₹41,312 | +₹510 | +₹15,420 | +₹21,148 | +₹20,165 | +₹6,653 |
| k2.5/3 turn to-close stop8% | 46 | 48% | +₹40,477 | +₹880 | +₹14,585 | +₹15,175 | +₹25,302 | +₹3,249 |
| k2.5/3 turn to-close stop8% overbought-ok | 49 | 47% | +₹36,736 | +₹750 | +₹10,844 | +₹11,434 | +₹25,302 | +₹3,249 |
| k2.5/3 zone to-close nostop | 57 | 44% | +₹24,130 | +₹423 | −₹748 | −₹3,189 | +₹27,319 | +₹10,019 |
| k3/3.5 turn tgt3% stop8% | 26 | 65% | +₹21,929 | +₹843 | +₹19,012 | +₹5,049 | +₹16,880 | +₹3,207 |
| k2/2.5 zone to-close nostop | 87 | 46% | +₹21,389 | +₹246 | +₹1,495 | +₹10,512 | +₹10,877 | +₹21,759 |
| k2.5/3 zone to-close nostop overbought-ok | 59 | 44% | +₹21,046 | +₹357 | −₹3,832 | −₹6,273 | +₹27,319 | +₹10,033 |
| k2/2.5 zone to-close nostop overbought-ok | 90 | 46% | +₹19,605 | +₹218 | −₹288 | +₹6,762 | +₹12,843 | +₹22,281 |
| k3/3.5 turn tgt2% stop8% | 26 | 69% | +₹18,050 | +₹694 | +₹16,133 | +₹5,158 | +₹12,892 | +₹3,644 |
| **k2.5/3 zone to-close stop8% (v1)** | 57 | 44% | +₹17,859 | +₹313 | −₹7,019 | −₹9,460 | +₹27,319 | +₹10,019 |
| k3/3.5 turn tgt3% stop8% overbought-ok | 27 | 63% | +₹16,496 | +₹611 | +₹13,579 | −₹384 | +₹16,880 | +₹3,207 |
| k3/3.5 turn to-close stop8% | 26 | 62% | +₹16,393 | +₹630 | +₹9,610 | +₹4,360 | +₹12,033 | +₹3,207 |
| k2/2.5 zone to-close stop8% | 87 | 46% | +₹15,118 | +₹174 | −₹4,775 | +₹4,241 | +₹10,877 | +₹21,759 |
| k2.5/3 zone to-close stop8% overbought-ok | 59 | 44% | +₹14,775 | +₹250 | −₹10,103 | −₹12,544 | +₹27,319 | +₹10,033 |

**Proposal:** keep v1 — no variant passes the checkpoint guard and both halves.

## The shadow book on the same sessions (₹1 lakh a call)

**Jumps by trend state**

| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |
|---|---:|---:|---:|---:|---:|---:|---:|
| momentum | 1329 | 40% | −₹417 | −₹493 | −₹331 | −₹346 | −₹281 |
| above both, lower highs | 805 | 40% | −₹300 | −₹484 | −₹269 | −₹204 | −₹244 |
| below DMA50, above DMA200 | 1150 | 37% | −₹453 | −₹533 | −₹361 | −₹355 | −₹426 |
| below both | 2194 | 35% | −₹479 | −₹567 | −₹358 | −₹331 | −₹502 |
| other | 1191 | 38% | −₹211 | −₹373 | −₹201 | −₹206 | −₹114 |

**Jumps: after 1–3 quiet sessions vs not**

| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |
|---|---:|---:|---:|---:|---:|---:|---:|
| after quiet sessions | 49 | 41% | −₹75 | −₹266 | −₹122 | −₹4 | −₹55 |
| no quiet run-up | 6620 | 37% | −₹395 | −₹504 | −₹316 | −₹303 | −₹347 |

**Jumps: overbought the day before vs not**

| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |
|---|---:|---:|---:|---:|---:|---:|---:|
| not overbought | 6102 | 37% | −₹377 | −₹487 | −₹301 | −₹286 | −₹350 |
| overbought | 567 | 36% | −₹563 | −₹664 | −₹452 | −₹453 | −₹288 |

**Momentum-state jumps: overbought vs not**

| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |
|---|---:|---:|---:|---:|---:|---:|---:|
| momentum, not overbought | 911 | 41% | −₹339 | −₹412 | −₹267 | −₹265 | −₹243 |
| momentum, overbought | 418 | 36% | −₹589 | −₹669 | −₹470 | −₹523 | −₹364 |

**Dips (−1%+) in momentum stocks that jumped in the last 5 sessions**

| Group | Calls | Won by 15:10 | Sold 15:10 | +2% target | 1.5% trail | 1% stop | Next open (delivery) |
|---|---:|---:|---:|---:|---:|---:|---:|
| not overbought | 1059 | 44% | −₹253 | −₹337 | −₹268 | −₹308 | −₹264 |
| overbought | 645 | 38% | −₹366 | −₹534 | −₹509 | −₹431 | −₹425 |

Momentum jumps with 3 slots a day (the first three each session): 177 trades, −₹165,623 sold at 15:10, −₹165,097 with the +2% target, −₹104,531 with the trail, −₹107,547 with a 1% stop.

_Survivorship: the list is today's liquid stocks and today's basket. Readings are 5-minute candle closes (the live reader's grid); no 1-minute exits here._
