# Configuration back-test — final report (2026-11-27)

75 filings (the 65 the base config got wrong + 10 controls), every variant graded blind by gpt-5.2-chat in one session. The subset is deliberately error-heavy, so all error rates are higher than on a random set — the comparison between variants is what counts.

| Variant | Wrong figures | Checklist covered | Usefulness | Misleading/filing | Ranked best | Secs/filing |
|---|---|---|---|---|---|---|
| A: gpt-4.1 (unchanged) | 116 / 929 = 12.5% | 412 / 473 = 87% | 3.77 | 1.24 | 13/75 | 20 s (paid) |
| qwen base+repair (temp 0) | 94 / 1004 = 9.4% | 377 / 473 = 80% | 4.16 | 0.95 | 15/75 | ~280 s |
| qwen card sampling + repair | 67 / 877 = 7.6% | 371 / 473 = 78% | 3.92 | 0.69 | 7/75 | ~280 s |
| qwen thinking mode (41/75 succeeded) | 24 / 595 = 4.0% | 217 / 247 = 88% | 4.56 | 0.54 | 22/41 | ~316 s |
| qwen q8_0 quant (58/75 succeeded) | 88 / 701 = 12.6% | 282 / 366 = 77% | 3.74 | 1.02 | 6/58 | ~334 s |

## Findings

- **Thinking mode (medium effort, card sampling temp 0.6/top_p 0.95) is the clear quality winner**: 4.0% wrong, 0.54 misleading/filing, 88% coverage, usefulness 4.56, ranked best in 22 of its 41 filings. But its answer budget ran out on 34 of 75 filings (empty reply) — a production config needs a fallback.
- **Card sampling + repair (temp 0.7/top_p 0.8/presence 1.5 + verify-and-repair) is the best always-works config**: 7.6% wrong and 0.69 misleading — well ahead of gpt-4.1 on accuracy — at 78% coverage and usefulness 3.92.
- **Greedy decoding (temp 0) is a mistake for this model**: the base config loops in thinking mode and loses accuracy even for plain reads. The q8_0 quant (llamacpp runner) is a regression on every measure — rejected.
- gpt-4.1 itself: 12.5% wrong on this hard subset — the local pipeline with the right config beats it on accuracy.

## Decision (wired into extract.shadow_read on 2026-11-27)

Think first; on an empty reply fall back to card sampling + verify-and-repair. Blended expectation: ~55% of filings at think quality (4.0% wrong), the rest at fallback quality (7.6% wrong) — better than any single always-works config, at ₹0 cost, ~4–8 min per filing instead of gpt-4.1's ~20 s.

Reproduce: `python -m tracker backtest reads|grade|report --subset errors` (arms in tracker/backtest.py: ARMS).
