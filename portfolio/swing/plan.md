# Swing plan — Mon 21 Dec

From the close of Fri 18 Dec · made 2026-12-18 18:15 · book ₹5,00,000 in 5 slots since Mon 30 Nov · a GTT on every candidate

A buy counts only once you record it (`bought`) — until then the book holds nothing and every slot is free.

## 1. Sell — limit orders at the target (place before the 9:15 open so they are live all session; the price is the target, not the time)

Nothing to sell — no open positions.

## 2. Buy — GTTs (trigger = limit price, quantity as shown)

Free slots: 5 · cash usable: ₹4,99,752 · one slot ≈ ₹99,950

| # | Stock | GTT | Trigger = limit | Qty | ≈ ₹ | Close | RSI-2 | Below close | Then sell ≤ |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | DELTACORP | modify (was 70.55 × 1416) | 69.87 | 1430 | ₹99,914 | 74.35 | 1.7 | -6.0% | 72.67 |
| 2 | SAGILITY | modify (was 42.26 × 2365) | 41.79 | 2391 | ₹99,920 | 43.05 | 3.7 | -2.9% | 43.47 |

**Next in line — NOT recommendations.** The rule buys only when RSI-2 is below 10; these have RSI-2 of 12.7 or more, so they don't qualify and no GTT is placed. They are listed only so the top 10 is complete for later evaluation.

| Stock | RSI-2 (needs < 10) | Close | Above 200 DMA | Would-be GTT if it qualified |
|---|---:|---:|---:|---:|
| GHCLTEXTIL | 12.7 | 142.45 | +28.4% | 135.29 |
| BALUFORGE | 15.4 | 509.15 | +4.4% | 490.25 |
| EIMCOELECO | 20 | 2736.9 | +38.3% | 2611.7 |
| LOTUSDEV | 20.3 | 229.46 | +29.9% | 220.27 |
| TIPSMUSIC | 24.2 | 751.5 | +13.2% | 721 |
| MARINE | 26.4 | 423.9 | +34.0% | 399.05 |
| DEEPINDS | 26.9 | 621.85 | +9.6% | 597.2 |
| QUADFUTURE | 30.5 | 440.35 | +14.6% | 417.95 |

Delete these buy GTTs from the last plan: KMEW, CYIENTDLM, MARINE.

## 3. What happened on Fri 18 Dec (from the day's prices)

- No fills.

**Fri 11 Dec**

- Sold **AJMERA** 300 @ 145.22 (5dma): ₹104 (+0.2%)

**Thu 10 Dec**

- Sold **IIFL** 62 @ 527.60 (you sold): −₹2,534 (-7.2%)
- Bought **AJMERA** 300 @ 144.50

**Fri 04 Dec**

- Sold **SAGILITY** 2000 @ 44.35 (you sold): ₹628 (+0.7%)

**Wed 02 Dec**

- Sold **KTKBANK** 270 @ 328.50 (you sold): ₹371 (+0.4%)
- Sold **LOTUSDEV** 100 @ 233.50 (you sold): ₹1,184 (+5.3%)
- Bought **SAGILITY** 2000 @ 43.93
- Bought **IIFL** 62 @ 567.00

**Mon 30 Nov**

- Bought **KTKBANK** 270 @ 326.34
- Bought **LOTUSDEV** 100 @ 221.00

## 4. Book since Mon 30 Nov

Equity ₹4,99,752 (-0.0%) · cash usable next session ₹4,99,752 · open 0 · closed trades 5 · 4 won · realised −₹247 · worst drawdown -0.6%

| Stock | Bought | Sold | P&L | Return | Exit |
|---|---|---|---:|---:|---|
| KTKBANK | 30 Nov | 02 Dec | ₹371 | +0.4% | you sold |
| LOTUSDEV | 30 Nov | 02 Dec | ₹1,184 | +5.3% | you sold |
| SAGILITY | 02 Dec | 04 Dec | ₹628 | +0.7% | you sold |
| IIFL | 02 Dec | 10 Dec | −₹2,534 | -7.2% | you sold |
| AJMERA | 10 Dec | 11 Dec | ₹104 | +0.2% | 5dma |

Market: the small-cap index is below its 20 DMA; 50% of liquid stocks are above their 50 DMA.

---

If your fills differ from the plan, record them — the next plan then follows your real positions:

    .venv/bin/python -m swing.live bought SYM QTY PRICE [--date YYYY-MM-DD]   # the only way a buy enters the book
    .venv/bin/python -m swing.live sold SYM PRICE [--date YYYY-MM-DD]
    .venv/bin/python -m swing.live holding SYM     # a sale above that didn't happen
    .venv/bin/python -m swing.live undo            # forget the last correction

Rule (back-tested Nov 2024–Nov 2026 on your 100: ₹1 lakh in 3 slots +66%, ₹5 lakh in 5 slots of ₹1 lakh +40%; worst drawdown −10% / −6%; ~84% winners; on the first 50 alone +38% / +24%): RSI-2 < 10 and above the 200 DMA → buy 1 ATR below the close; sell at the lower of +4% and the 5-DMA level, never below +0.5%; day 5 → sell at market. Tick sizes: ₹0.01 below ₹250, ₹0.05 to ₹1,000, ₹0.10 to ₹5,000.
