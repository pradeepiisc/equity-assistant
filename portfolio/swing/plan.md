# Swing plan — Fri 01 Jan

From the close of Thu 31 Dec · made 2026-12-31 18:00 · book ₹5,00,000 in 5 slots since Mon 30 Nov · a GTT on every candidate

A buy counts only once you record it (`bought`) — until then the book holds nothing and every slot is free.

## 1. Sell — limit orders at the target (place before the 9:15 open so they are live all session; the price is the target, not the time)

Nothing to sell — no open positions.

## 2. Buy — GTTs (trigger = limit price, quantity as shown)

Free slots: 5 · cash usable: ₹4,99,752 · one slot ≈ ₹99,950

| # | Stock | GTT | Trigger = limit | Qty | ≈ ₹ | Close | RSI-2 | Below close | Then sell ≤ |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | ATHERENERG | modify (was 2028.7 × 49) | 2023.4 | 49 | ₹99,147 | 2097.7 | 1.3 | -3.5% | 2104.4 |
| 2 | HMAAGRO | modify (was 31.71 × 3152) | 30.65 | 3261 | ₹99,950 | 33.19 | 1.6 | -7.6% | 31.88 |
| 3 | AVALON | add | 1985.7 | 50 | ₹99,285 | 2098 | 3.9 | -5.3% | 2065.2 |
| 4 | XPROINDIA | add | 1181 | 84 | ₹99,204 | 1251.2 | 6 | -5.6% | 1228.3 |
| 5 | ARIS | add | 167.72 | 595 | ₹99,793 | 180.79 | 7 | -7.2% | 174.43 |
| 6 | SAFARI | add | 1538.5 | 64 | ₹98,464 | 1602.4 | 8.6 | -4.0% | 1600.1 |

More candidates than free slots: once 5 have filled, the cash is used and later triggers are rejected — that's intended (it needs an account holding only this book).

**Next in line — NOT recommendations.** The rule buys only when RSI-2 is below 10; these have RSI-2 of 10.2 or more, so they don't qualify and no GTT is placed. They are listed only so the top 10 is complete for later evaluation.

| Stock | RSI-2 (needs < 10) | Close | Above 200 DMA | Would-be GTT if it qualified |
|---|---:|---:|---:|---:|
| DELTACORP | 10.2 | 72.7 | +6.9% | 68.98 |
| AARTIPHARM | 14.5 | 1168.7 | +43.1% | 1121.2 |
| TIPSMUSIC | 18 | 755.95 | +12.3% | 729.15 |
| APOLLO | 21.6 | 406.2 | +8.6% | 391.75 |

Delete these buy GTTs from the last plan: GHCLTEXTIL, YATHARTH, MARINE, AEROENTER, BHEL, ACUTAAS, AJMERA, AMANTA.

## 3. What happened on Thu 31 Dec (from the day's prices)

- **ATHERENERG**: the GTT (49 @ 2028.7) would have triggered, about 2028.76 — **not counted** until you run `python -m swing.live bought ATHERENERG 49 PRICE`
- **HMAAGRO**: the GTT (3152 @ 31.71) would have triggered, about 31.72 — **not counted** until you run `python -m swing.live bought HMAAGRO 3152 PRICE`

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

Market: the small-cap index is below its 20 DMA; 37% of liquid stocks are above their 50 DMA.

---

If your fills differ from the plan, record them — the next plan then follows your real positions:

    python -m swing.live bought SYM QTY PRICE [--date YYYY-MM-DD]   # the only way a buy enters the book
    python -m swing.live sold SYM PRICE [--date YYYY-MM-DD]
    python -m swing.live holding SYM     # a sale above that didn't happen
    python -m swing.live undo            # forget the last correction

Rule (back-tested Nov 2024–Nov 2026 on your 100: ₹1 lakh in 3 slots +66%, ₹5 lakh in 5 slots of ₹1 lakh +40%; worst drawdown −10% / −6%; ~84% winners; on the first 50 alone +38% / +24%): RSI-2 < 10 and above the 200 DMA → buy 1 ATR below the close; sell at the lower of +4% and the 5-DMA level, never below +0.5%; day 5 → sell at market. Tick sizes: ₹0.01 below ₹250, ₹0.05 to ₹1,000, ₹0.10 to ₹5,000.
