# AI grader vs FF's business-quality grade (2026-12-31)

gpt-4.1 with FF's own description of its grade and 30 of FF's graded examples from the fitting 75 % (10 per grade, each with FF's reason). Same numbers and held-out stocks as the rule (quality_validate). Prompt version v1.

| Set | Stocks | AI grader | Our gates rule | AI and rule agree |
|---|---|---|---|---|
| Held-out 25 % | 49 | 65% | 69% | 67% |
| Fitting stocks not shown as examples | 30 | 80% | 83% | 83% |

Held-out confusion, AI (rows FF, columns AI):

| FF \ AI | good | moderate | poor | no answer |
|---|---|---|---|---|
| good | 6 | 0 | 1 | 0 |
| moderate | 4 | 16 | 10 | 0 |
| poor | 0 | 2 | 10 | 0 |

## Held-out stocks

| Stock | FF | AI | Rule | AI's reason | FF's reason |
|---|---|---|---|---|---|
| ORIANA | good | good | good | ROCE 5y median 38.0%, revenue CAGR 3y/5y 137.7%/121.5%, PAT CAGR 5y 202.2%, CFO/PAT 127%, D/E 0.67 | ROCE 32.1% (3y median), revenue up to Rs1,814cr in FY2026, CFO/PAT 136% (3y) |
| 524520 | good | good | good | ROCE 5y median 26.0%, revenue CAGR 5y 24.3%, PAT CAGR 5y 29.3%, CFO/PAT 158%, promoter holding 75.0% (stable) | ROCE 5y median 23.1%, revenue CAGR 5y 24.3%, D/E 0.27 TTM |
| SHARDACROP | good | good | moderate | ROCE 5y median 21.0%, latest 30.0%; revenue CAGR 5y 17.1%, PAT CAGR 5y 24.4%, CFO/PAT 129%, D/E 0.00, 5/5 years positive FCF | ROCE 18.3% 5y median, D/E 0.00, revenue CAGR 5y 17.1%, PAT CAGR 5y 24.3%, margins 8.9–20.4% |
| BIRLANU | poor | poor | poor | ROCE 5y median 2.0%, 2 loss years in last 5, D/E 1.00, revenue CAGR 5y 4.1% | ROCE 3.8% (5y median), 2 loss years in 5, CFO/PAT 352% (5y), D/E 0.77, interest cover -0.7x |
| TECHERA | poor | poor | moderate | ROCE 5y median 9.6%, 1 loss year, D/E 0.61, promoter down 7.0%, OPM SD 27.6pts; despite 5y revenue CAGR 42.4% and CFO/PAT 135%. | ROCE 10.2% (2y median), ttm ROCE 5.2%; interest cover 0.9x; promoter 35.2%. |
| RATNAVEER | poor | poor | moderate | ROCE 5y median 12.0% and latest 12.0%, cumulative CFO/PAT 24% (Rs43cr/5y), 0 years positive FCF, promoter holding down 12% | Promoter holding fell 12pp to 38.7%; ROCE median 13.3% (3y); cumulative CFO/PAT -75% (3y) |
| POCL | good | poor ✗ | poor | ROCE 5y median 14.0% and cumulative CFO/PAT 9% (Rs27cr), despite strong 5y revenue CAGR 52.6% and PAT CAGR 113.2% | ROCE 20.5% 5y median, revenue CAGR 5y 24.1%, cumulative CFO/PAT 5y 6% |
| TIPSMUSIC | good | good | good | ROCE 5y median 104%, revenue CAGR 5y 32.8%, PAT CAGR 5y 38.2%, CFO/PAT 101%, D/E 0.02, 5/5 years positive FCF | ROCE 76.0% 5y median, revenue 5y CAGR 32.8%, CFO/PAT 5y 102% |
| DREDGECORP | poor | poor | poor | ROCE 5y median -0.0%, 2 loss years in last 5, D/E 0.88, OPM SD 8.3pts; weak profitability and stability. | median ROCE 2.6% 5y (red flag), cumulative 5y CFO/PAT 3,030%, revenue 5y CAGR 9.6%. |
| MASFIN | moderate | poor ✗ | moderate | Cumulative CFO/PAT 5y -501% (CFO -Rs6,569cr), D/E 3.47, 0 years positive FCF; despite rev CAGR 5y 26.1% and PAT CAGR 5y 20.8% | ROE 12.5% 5y median, revenue 5y CAGR 26.1%, OPM median 76.9% and recent growth steady |
| AGARIND | moderate | moderate | moderate | ROCE 5y median 20.0% (latest 8.0%), revenue 3y CAGR -6.4%, PAT 5y CAGR 1.4%, CFO/PAT 157%—weak recent growth and declining returns. | ROCE 21.4% 5y median, CFO/PAT 157% 5y, revenue 5y CAGR 13.0%; FY2026 rev -31.1%. |
| TATVA | poor | poor | poor | ROCE 5y median 7.0%, PAT CAGR 5y -4.2%, 0 years of positive FCF in last 5 despite promoter holding 72.0% | ROCE 7.6% 5y median (red flag); CFO/PAT 92% 5y, D/E 0.21 ttm; recent quarters strong (Sep'26 rev +75.9%). |
| NGLFINE | moderate | moderate | moderate | ROCE 5y median 19.0%, revenue CAGR 5y 14.2%, PAT CAGR 5y -3.4%, CFO/PAT 80% — weak profit growth despite decent returns. | ROCE 17.1% 5y median, revenue CAGR 5y 14.2%, cumulative CFO/PAT 5y 82% |
| DANISH | moderate | moderate | moderate | ROCE 5y median 22.0%, revenue CAGR 5y 34.6%, PAT CAGR 5y 103.0%, but weak cash conversion with CFO/PAT 44% (5y) and only 2/5 years positive FCF. | ROCE median 25.9%, debt-free D/E 0.00, revenue +22.2% YoY, PAT +19.8%; cash conversion negative |
| CCL | moderate | moderate | moderate | ROCE 5y median 16.0%, revenue CAGR 5y 29.1%, PAT CAGR 5y 16.3%, CFO/PAT 104%, D/E 0.56; strong growth but only moderate returns and high leverage. | ROCE 19.3% 5y median, revenue 5y CAGR 29.1%, cumulative CFO/PAT 5y 106% but FCF positive 1/5 years |
| REFEX | poor | moderate ✗ | poor | ROCE 5y median 26%, revenue CAGR 5y 28.1%, PAT CAGR 5y 44%, but weak cash conversion with CFO/PAT 5y 2% and cumulative CFO Rs13cr. | ROCE 22.9% 5y median, revenue 5y CAGR 29.3%, cumulative 5y CFO negative Rs-127.2cr |
| KEI | good | good | moderate | ROCE 5y median 24.0%, revenue CAGR 5y 22.9%, PAT CAGR 5y 27.4%, D/E 0.04, OPM SD 0.1, all years positive FCF and no loss years | ROCE 25.0% 5y median, revenue 5y CAGR 23.2%, D/E 0.03 TTM; margins steady ~10% |
| NDL | moderate | poor ✗ | moderate | ROCE 5y median 9.0% and latest 7.0% are low despite 5y revenue CAGR 21.4%; margins thin (OPM 3.1–7.5%), cumulative CFO/PAT 395%. | ROCE 5y median 11.2%, revenue 5y CAGR 21.0%, cumulative CFO/PAT 395% |
| JNKINDIA | moderate | poor ✗ | poor | Despite strong ROCE (5y median 46.0%) and revenue CAGR 5y 42.8%, cumulative CFO -Rs23cr (5y) and negative CFO/PAT -10% indicate poor cash conversion. | ROCE 17.5% (3y median), revenue Rs818.5cr in FY26, cumulative CFO -77.7cr; margins volatile. |
| 543931 | poor | poor | moderate | ROCE 5y median 10.5%, no positive free cash flow years, promoter holding 34.7% and high OPM volatility (sd 10.4) despite very high revenue growth. | median ROCE 7.4% (3y) below 8% red flag; revenue 25.0→78.6→345.1cr (FY24-FY26); cumulative CFO/PAT 153% |
| KMEW | moderate | good ✗ | good | ROCE 5y median 25.0%, revenue CAGR 5y 50.6%, PAT CAGR 5y 62.4%, CFO/PAT 99%, D/E 0.39 | ROCE 24.3% (5y median), revenue 5y CAGR 52.1% and PAT 62.8% CAGR; margins swing 30.5%-53.0%. |
| 507753 | moderate | moderate | moderate | ROCE 5y median 13.0%, 5y revenue CAGR 14.1%, PAT CAGR 35.4%, CFO/PAT 166%, but OPM volatility (SD 5.1) and recent sales/ROCE drop. | ROCE 12.6% 5y median, 5y revenue CAGR 14.1%, margins 8.6–23.1%, CFO/PAT 172% |
| JSLL | good | good | good | ROCE 5y median 51.0%, revenue CAGR 5y 53.5%, PAT CAGR 5y 105.9%, CFO/PAT 108%, no loss years, promoter holding 63.7%. | ROCE 45.0% (3y median), revenue 3y CAGR 57.6%, D/E 0.00, margins 22.3/26.6/43.6% |
| BALAMINES | moderate | moderate | moderate | ROCE 5y median 17.0%, revenue 5y CAGR 1.6%, PAT 5y CAGR -7.0%, CFO/PAT 97%; weak growth and declining profits despite strong cash flow and low debt. | ROCE 15.4% (5y median), CFO/PAT 92% (5y), revenue 5y CAGR 2.0% with volatile margins |
| MAITHANALL | moderate | moderate | moderate | ROCE 5y median 26%, latest 8%, revenue 3y CAGR -9.0%, CFO/PAT 30% — strong historic returns but recent growth and cash conversion weak. | ROCE 21.8% 5y median, D/E 0.06 (FY2026), 5y revenue CAGR 9.5%; margins volatile, CFO/PAT 30% (5y). |
| AXISCADES | poor | poor | moderate | ROCE 5y median 14.0%, 1 loss year in last 5, D/E 0.53, promoter holding down 13.3 pts; growth moderate (rev CAGR 5y 17.2%) | ROCE median 14.3% (5y), revenue 5y CAGR 17.0%, interest cover 0.8x ttm |
| SAMBHV | moderate | moderate | good | ROCE 5y median 28.0%, revenue CAGR 5y 38.2%, PAT CAGR 5y 33.9%, but 0/5 years of positive free cash flow. | ROCE 16.1% (2y median), revenue +59.7% FY26, CFO/PAT 169% (2y) but FCF negative both years |
| VENUSPIPES | moderate | good ✗ | moderate | ROCE 5y median 25.0%, revenue CAGR 5y 30.4%, PAT CAGR 5y 33.6%, D/E 0.43, cumulative CFO/PAT 51% | ROCE 27.8% 5y median, revenue 3y CAGR 28.5%, margins ~16%, 5y CFO/PAT 51%. |
| MODINATUR | moderate | poor ✗ | moderate | ROCE 5y median 14.0%, 1 loss year in last 5, high D/E 0.94, only 1 year positive FCF, and cumulative CFO/PAT 93% | ROCE 17.9% 5y median, revenue CAGR 5y 10.2%, cumulative CFO/PAT 5y 93% |
| VOLTAMP | moderate | good ✗ | moderate | ROCE 25.0% 5y median, revenue CAGR 5y 25.5%, PAT CAGR 5y 22.2%, D/E 0.00, 5/5 years positive FCF, no loss years | ROCE 23.3% 5y median, D/E 0.00, revenue CAGR 5y 23.8%; margins median 16.7% |
| JYOTICNC | moderate | poor ✗ | poor | 2 loss years in last 5, cumulative CFO -Rs18cr (5y), despite ROCE 21% 5y median and revenue CAGR 5y 31.5% | ROCE 22.0% (3y median), revenue YoY 35.8%/15.2%, EBITDA 22.5–27.0%; cumulative CFO -99.2 cr (3y). |
| SANGHVIMOV | moderate | poor ✗ | poor | ROCE 5y median 1.0% with 1 loss year, despite strong revenue CAGR 5y 27.1% and CFO/PAT 215% | ROCE 16.1% 5y median, revenue 5y CAGR 36.7%, margins volatile (EBITDA 5y 37.4/42.2/61.6%). |
| WINDLAS | moderate | moderate | moderate | ROCE 5y median 16.0%, revenue CAGR 5y 16.1%, PAT CAGR 5y 32.8%, CFO/PAT 132%, D/E 0.06; solid growth and cash flow but ROCE below 'good' threshold. | ROCE 15.7% 5y median, revenue 3y CAGR 20.8%, D/E 0.05; margins ~11-12%. |
| QUESS | poor | moderate ✗ | moderate | ROCE 5y median 12.0%, revenue 5y CAGR 7.1%, strong cash conversion CFO/PAT 211%, all 5 years positive FCF | ROCE 11.7% 5y median, revenue -10.8% vs 3y, cumulative CFO/PAT 211% (5y) |
| NAMOEWASTE | moderate | moderate | moderate | ROCE 15.0% 5y median, revenue CAGR 5y 44.5%, PAT CAGR 5y 47.6%, but weak cash conversion (CFO/PAT 21%, cumulative CFO Rs7cr/5y, only 2/5 years positive FCF). | ROCE median 17.3% (2y), revenue +29.9% YoY, cumulative CFO -11.0cr and 0/2 FCF years; D/E 0.03. |
| BHARATRAS | moderate | moderate | moderate | ROCE 5y median 16.0%, revenue CAGR 5y 2.6%, PAT CAGR 5y -2.3%, CFO/PAT 72% — moderate due to weak growth and declining profits despite strong balance sheet. | ROCE 15.1% 5y median, D/E 0.04 (net cash), 5y revenue CAGR 3.1%, 5y PAT -2.3%. |
| SCHAND | moderate | poor ✗ | poor | ROCE 5y median 7.0% and latest 10.0%, revenue CAGR 5y 13.5%, but weak returns despite strong cash conversion (CFO/PAT 194%) and 5/5 positive FCF years. | ROCE 10.1% (5y), revenue 5y CAGR 12.8%, cumulative CFO/PAT 193%, D/E 0.08 |
| BAJAJHCARE | moderate | poor ✗ | moderate | ROCE 5y median 11.0%, 5y revenue CAGR -1.4%, PAT CAGR -28.1%, 1 loss year in last 5 | ROCE 5y median 13.2%, cumulative CFO/PAT 175% (5y), revenue 5y CAGR -1.4%; margins steady ~16% |
| LAURUSLABS | moderate | moderate | moderate | ROCE 18.0% 5y median, revenue CAGR 5y 7.2%, PAT CAGR 5y -2.0%, strong CFO/PAT 158% but weak growth and flat profits. | ROCE 19.7% 5y median, cumulative CFO/PAT 158%, 5y revenue CAGR 7.3% (PAT 5y -2.0%). |
| RKFORGE | moderate | moderate | moderate | ROCE 5y median 15.0% (latest 6.0%), revenue CAGR 5y 26.9%, PAT CAGR 5y 27.9%, CFO/PAT 186%, D/E 0.74; moderate due to middling ROCE and high leverage. | ROCE 5y median 14.5%, revenue 5y CAGR 26.9%, FY2026 FCF -85.3 cr on capex -925.1 cr |
| SHILCTECH | moderate | good ✗ | moderate | ROCE 54.0% 5y median, revenue CAGR 5y 40.8%, PAT CAGR 5y 92.4%, D/E 0.00, cumulative CFO/PAT 75% (5y) | ROCE 47.1% (5y), rev CAGR 41.3% (5y), D/E 0.00; recent PAT YoY Sep -28.2%, Jun -49.7%, Mar -48.7% |
| HINDWAREAP | poor | poor | poor | ROCE 5y median 10.0%, 2 loss years in last 5, D/E 1.16, revenue 3y CAGR -4.4% | 2 loss years in last 5; 5y median ROCE 12.6%; cumulative 5y CFO/PAT 633% |
| JWL | moderate | moderate | moderate | ROCE 5y median 21.0%, latest 9.0%, revenue CAGR 5y 24.0%, PAT CAGR 5y 25.7%, CFO/PAT 22% (5y); weak cash conversion and recent ROCE drop. | 5y median ROCE 20.0%, 5y revenue CAGR 51.7%, weak cash conversion CFO/PAT 5y 22% |
| JYOTISTRUC | poor | poor | poor | ROCE 5y median 1.0%, 2 loss years in last 5, D/E 4.39, cumulative CFO -Rs601cr (5y), OPM SD 361.8 | median ROCE 1.0%, D/E 5.02x, cumulative 5y CFO -609.2cr; revenue 3y CAGR 49.5% and recent profitable quarters |
| BLISSGVS | moderate | moderate | moderate | ROCE 5y median 14.0%, revenue CAGR 5y 9.9%, PAT CAGR 5y 12.8%, CFO/PAT 127%—solid cash conversion and no loss years, but moderate growth and only mid-teens ROCE. | ROCE 11.8% 5y median; cumulative CFO/PAT 139%, net cash (D/E 0.00 TTM). |
| BBL | moderate | poor ✗ | moderate | ROCE 5y median 9.0% and latest 8.0% are low despite strong revenue CAGR 5y 25.5% and PAT CAGR 5y 35.8%; cumulative CFO/PAT 70%. | ROCE 9.1% 5y median, 5y revenue CAGR 25.0%, cumulative CFO/PAT 5y 70% |
| VINYAS | moderate | poor ✗ | poor | ROCE 5y median 16.0%, cumulative CFO -Rs29cr (5y), D/E 0.56; despite strong 3y revenue CAGR 29.8% and PAT CAGR 98.7% | ROCE 22.9% (3y median), revenue YoY +29.7% in FY2026, cumulative CFO/PAT -105% (3y) |
| TARIL | moderate | moderate | moderate | ROCE 5y median 15.0%, revenue CAGR 5y 27.6%, PAT CAGR 5y 102.4%, but weak cash conversion with CFO/PAT 19% (Rs111cr cumulative CFO in 5y), 2/5 years positive FCF. | ROCE 22.0% 5y median, 5y rev CAGR 27.9%, cumulative CFO/PAT 5y 19%, D/E 0.30 |
| ROSSTECH | poor | poor | poor | ROCE 5y median 10.5%, D/E 2.64, cumulative CFO -Rs123cr (4y), 0 years positive FCF; weak returns and high leverage. | ROCE 26.2% (2y median), D/E 2.65 ttm, cumulative CFO -125.1cr (2y) |
