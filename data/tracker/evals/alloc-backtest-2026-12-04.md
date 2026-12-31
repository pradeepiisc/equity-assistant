# Allocation agent back-test (2026-12-04)

NSE main-board small caps 2025-01-20 – 2026-12-03, 1,283 eligible, 150 random books of 150 equal-weight names. Signal at one close, trade at the next, 0.3% a side. Adds paid only from cash freed by trims / exits. Thesis proxy for exits: under the 200-day line after a death cross.

| params (changed from the live set) | return | vs buy & hold | books beaten | worst fall | trades |
|---|---:|---:|---:|---:|---:|
| buy & hold | -3.7% | +0.0 pp | 0% | -27.5% | 0 |
| live set | -0.5% | +3.4 pp | 72% | -26.3% | 153 |
| step_pct=2.0 | +0.3% | +4.3 pp | 73% | -25.9% | 135 |
| step_pct=0.5 | -1.3% | +2.4 pp | 69% | -26.4% | 173 |
| cooldown=0 | +1.2% | +4.6 pp | 75% | -25.7% | 153 |
| cooldown=20 | -0.4% | +3.1 pp | 73% | -25.8% | 153 |
| bo_window=120 | -1.1% | +1.7 pp | 69% | -26.1% | 158 |
| bd_window=120 | -1.5% | +2.3 pp | 66% | -23.6% | 284 |
| bo_vol_max=None | -0.4% | +2.9 pp | 70% | -25.8% | 134 |
| bd_vol_max=None | -0.2% | +3.9 pp | 69% | -23.8% | 243 |
| bd_vol_max=2.0 | +0.3% | +4.8 pp | 72% | -25.0% | 216 |
| cap_pct=2.0 | -2.2% | +2.1 pp | 71% | -25.7% | 165 |
| step_pct=0.0 | -2.2% | +1.7 pp | 63% | -26.7% | 170 |
| spike_step_pct=0.0 | +0.2% | +4.4 pp | 81% | -25.1% | 124 |
| spike_step_pct=1.0 | -0.2% | +3.4 pp | 71% | -25.8% | 129 |
