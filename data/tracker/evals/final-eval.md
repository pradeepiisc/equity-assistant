# Summary comparison: cumulative (2026-11-05 to 2026-11-12)

**Status: Completed (7 evenings graded)**  
179 filings over 7 evenings, graded blind by gpt-5.2-chat. Daily files: `nov-5-eval.md`, `nov-6-eval.md`, `nov-7-eval.md`, `nov-9-eval.md`, `nov-10-eval.md`, `nov-11-eval.md`, `nov-12-eval.md`

| Model used | Wrong figures | Checklist covered | Usefulness | Readability | Clarity | Misleading statements | Ranked best |
|---|---|---|---|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 131 / 2391 | 1040 / 1231 | 4.4 | 4.3 | 4.4 | 130 | 94 |
| C1: local gemma4:26b-a4b, one-shot | 215 / 1865 | 867 / 1207 | 3.4 | 4.5 | 4.1 | 172 | 19 |
| D: local qwen3.8:27b, one-shot | 162 / 2258 | 956 / 1231 | 4.1 | 4.3 | 4.2 | 138 | 63 |

| Model used | Filings | Avg seconds per filing | Slowest |
|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 179 | 20 | 138 |
| C1: local gemma4:26b-a4b, one-shot | 175 | 39 | 173 |
| D: local qwen3.8:27b, one-shot | 179 | 186 | 486 |

## By evening

| Evening | Model used | Filings | Wrong figures | Checklist covered | Usefulness | Misleading | Ranked best |
|---|---|---|---|---|---|---|---|
| 2026-11-05 | A | 52 | 47 / 701 | 307 / 358 | 4.2 | 49 | 25 |
| 2026-11-05 | C1 | 52 | 77 / 576 | 259 / 358 | 3.3 | 61 | 7 |
| 2026-11-05 | D | 52 | 63 / 659 | 283 / 358 | 4.0 | 49 | 19 |
| 2026-11-06 | A | 49 | 43 / 635 | 285 / 348 | 4.2 | 47 | 22 |
| 2026-11-06 | C1 | 49 | 80 / 519 | 244 / 348 | 3.3 | 57 | 6 |
| 2026-11-06 | D | 49 | 51 / 630 | 271 / 348 | 4.0 | 41 | 21 |
| 2026-11-07 | A | 11 | 1 / 124 | 60 / 69 | 4.5 | 1 | 8 |
| 2026-11-07 | C1 | 11 | 2 / 84 | 47 / 69 | 3.0 | 3 | 0 |
| 2026-11-07 | D | 11 | 2 / 98 | 44 / 69 | 4.0 | 1 | 3 |
| 2026-11-09 | A | 8 | 2 / 109 | 48 / 54 | 5.0 | 2 | 7 |
| 2026-11-09 | C1 | 8 | 3 / 83 | 37 / 54 | 3.8 | 4 | 0 |
| 2026-11-09 | D | 8 | 2 / 93 | 41 / 54 | 4.4 | 2 | 1 |
| 2026-11-10 | A | 16 | 12 / 230 | 93 / 113 | 4.5 | 11 | 9 |
| 2026-11-10 | C1 | 16 | 16 / 188 | 79 / 113 | 3.6 | 16 | 2 |
| 2026-11-10 | D | 16 | 16 / 248 | 92 / 113 | 4.3 | 15 | 5 |
| 2026-11-11 | A | 23 | 11 / 309 | 128 / 152 | 4.4 | 11 | 11 |
| 2026-11-11 | C1 | 23 | 33 / 250 | 113 / 152 | 3.2 | 27 | 1 |
| 2026-11-11 | D | 23 | 9 / 271 | 112 / 152 | 4.0 | 11 | 11 |
| 2026-11-12 | A | 19 | 14 / 267 | 110 / 127 | 4.6 | 9 | 12 |
| 2026-11-12 | C1 | 15 | 4 / 152 | 80 / 103 | 4.0 | 4 | 3 |
| 2026-11-12 | D | 19 | 19 / 243 | 105 / 127 | 4.2 | 19 | 3 |

## Current Standing & Decision

**A: gpt-4.1, as the dashboard shows now**

- gemma4:26b-a4b: wrong 11.5% vs 5.5%, misleading/filing 0.98 vs 0.73, coverage 72% vs 84%, usefulness 3.37 vs 4.37, 39s vs 20s a filing; falls short on wrong figures, misleading statements, checklist coverage, usefulness
- qwen3.8:27b: wrong 7.2% vs 5.5%, misleading/filing 0.77 vs 0.73, coverage 78% vs 84%, usefulness 4.07 vs 4.37, 186s vs 20s a filing; falls short on wrong figures, checklist coverage, usefulness

No local model matches gpt-4.1 on every measure; gpt-4.1 stays.

Rule: a local model is chosen only if, against gpt-4.1, its wrong-figure rate is at most 1 point higher, its misleading statements per filing at most 0.1 higher, its checklist coverage at most 3 points lower and its usefulness at most 0.1 lower. Among the local models that pass, the fastest wins (less heat). Otherwise gpt-4.1 stays.

## Wrong Figures Analysis by Date

Specific examples of filings where each model reported incorrect numbers, wrong periods, inverted YoY/QoQ directions, or unsupported figures as identified by blind evaluation against the source PDFs.

### Thu 12 Nov 2026 (12 of 19 filings with errors)

#### MBEL: Transcript (Q2 FY27)
**PDF:** `data/companies/MBEL/filings/20261112_transcript_MBENG_12112026095934_trasncript_intimation.pdf`  
**Judge Evaluation:** S2 is the most complete and decision-useful with order mix, capex and expansion details, while S1 is hurt by an incorrect EBITDA margin figure.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (24 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (16 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/17 wrong figures** — *Issue: Wrong EBITDA margin (11.2% instead of 10.6%)*
  - `Q2 FY27 consolidated revenue ₹385 Cr, up 25.4% YoY; H1 FY27 revenue ₹676 Cr, up 24.1% YoY`
  - `Q2 FY27 EBITDA ₹43 Cr (11.2% margin), up 17.6% YoY; PAT ₹29 Cr, up 32.8% YoY`
  - `Order book ₹1,109 Cr as of 30 Sep 2026, up 19% YoY; Q2 order inflow ₹441 Cr, up 12% YoY`
  - `Sanand PEB capacity expanded to 92,000 tons; structural steel expansion to 22,000 tons targeted for Q1 FY28`
  - `Management guides FY27 revenue growth >25% and progressive margin improvement in H2 FY27 and FY28`

#### TEGA: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/TEGA/20261112_transcript_TEGA_12112026115602_Intimation_of_Transcript_of_Earnings_Call_sd.pdf`  
**Judge Evaluation:** S2 was the most complete and accurate on guidance, order book and operational details, while S3 introduced a materially incorrect growth figure.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/12 wrong figures** — *Issue: incorrect 795.6% YoY revenue growth figure*
  - `Q2 FY27 consolidated revenue ₹4,254.0 Cr, up 795.6% YoY; EBITDA before one-time expenses ₹608.1 Cr at 14.2% margin`
  - `Consolidated PAT loss of ₹167.0 Cr for H1 FY27; adjusted PAT was positive at ₹45.2 Cr`
  - `Molycop business contributed ₹3,771.6 Cr revenue and ₹514.4 Cr EBITDA (14% margin) in Q2 FY27`
  - `Equipment business revenue ₹61.5 Cr, up 72% sequentially; consumables revenue ₹420.9 Cr, up 26% YoY`
  - `Management expects one-time acquisition costs to taper off from Q3 FY27; target 17-18% consolidated EBITDA margin in 2-5 years`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (11 figures verified)

#### VINYAS: Presentation (H1 FY27)
**PDF:** `data/tracker/filings/VINYAS/20261112_presentation_VINYAS_12112026123347_Investor_Presentation.pdf`  
**Judge Evaluation:** S2 stays accurate and concise, while S1 and S3 misuse FY26 full-year consolidated numbers as YoY comparisons for H1 FY27.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/13 wrong figures** — *Issue: Treats FY26 full-year consolidated data as YoY comparison for H1 FY27*
  - `H1 FY27 consolidated revenue ₹290.3 Cr, down 43.6% YoY; H1 FY27 PAT ₹14.0 Cr vs ₹30.9 Cr in FY26 (note: comparative FY26 data provided in table)`
  - `H1 FY27 consolidated EBITDA ₹35.5 Cr, margin 12.2%; standalone EBITDA ₹35.0 Cr, margin 12.0%`
  - `Order book stands at ₹1,430.4 Cr as of 30 Sep 2026; H1 FY27 order inflow was ₹411.0 Cr`
  - `Management targets system integration to contribute ~10% of revenue by FY27 and global programmes to reach 15% of revenue by FY29`
  - `Expansion focus on US manufacturing presence and increasing participation in higher-value defence and aerospace programmes`
- **D: local qwen3.8:27b, one-shot**: **2/17 wrong figures** — *Issue: Invents YoY declines for consolidated revenue and PAT using FY26 full-year data*
  - `H1 FY27 consolidated revenue ₹290.3 Cr, down 44% YoY; standalone revenue ₹290.4 Cr, up 37% YoY`
  - `Consolidated EBITDA ₹35.5 Cr (12.2% margin) vs FY26 ₹64.8 Cr; standalone EBITDA ₹35.0 Cr (12.0% margin), up 46% YoY`
  - `Consolidated PAT ₹14.0 Cr, down 55% YoY; standalone PAT ₹13.8 Cr, up 48% YoY; EPS ₹10.95 vs ₹7.42`
  - `Order inflow ₹411 Cr in H1 FY27; order book ₹1,430.4 Cr as of 30 Sep 2026`
  - `Signed 5-year HAL Korwa agreement and Israel JV; US manufacturing presence established for global OEM access`

#### MANINDS: Results (Q2 FY27)
**PDF:** `data/companies/MANINDS/filings/20261112_results_MANINDS_12112026135740_MIIL_Outcome_of_the_Board_Meeting_12112026.pdf`  
**Judge Evaluation:** S2 stayed closest to the filing with useful operational additions, while S1 and especially S3 introduced unsupported or incorrect profitability figures.  
- **A: gpt-4.1, as the dashboard shows now**: **4/20 wrong figures** — *Issue: Incorrect EBITDA margin and bps expansion figures not supported by filing*
  - `Q2 FY27 consolidated revenue ₹1,210.4 Cr, up 45% YoY and 15% QoQ; standalone revenue ₹721.5 Cr, down 8% YoY`
  - `Q2 FY27 consolidated PAT ₹82.0 Cr, up 122% YoY; standalone PAT ₹40.0 Cr, up 19% YoY; EPS ₹5.34`
  - `EBITDA margin Q2 FY27 consolidated 15.6%, up 202 bps YoY; exceptional gain ₹24.7 Cr from customer advance write-back`
  - `Net cash flow from operating activities H1 FY27 ₹491.4 Cr, up from ₹472.2 Cr in H1 FY26; investing outflow ₹1,284.4 Cr for US plant acquisition`
  - `Order book ₹3,500 Cr as of 2026-11-12, to be executed in 6–12 months; US plant acquisition announced, estimated cost USD 110 mn (~₹968 Cr)`
- **C1: local gemma4:26b-a4b, one-shot**: **1/13 wrong figures** — *Issue: YoY CFO growth misstated at 3.1%*
  - `Q2 FY27 consolidated revenue ₹1,210.35 Cr, up 44.8% YoY and 14.9% QoQ`
  - `Consolidated EBITDA not explicitly stated; Q2 FY27 PAT ₹82.02 Cr, up 121.8% YoY and 33.7% QoQ; EPS ₹10.93 vs ₹4.13 YoY`
  - `H1 FY27 CFO was ₹491.42 Cr, up 3.1% YoY from ₹472.21 Cr`
  - `Order book stands at ₹3,500 Cr to be executed in 6 to 12 months`
  - `Company announced plan to establish USA manufacturing facility for HSAW Pipes with ~$110 million project cost`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **2/14 wrong figures** — *Issue: Exceptional gain wrongly stated as ₹122.43 Cr instead of ₹24.69 Cr*
  - `Q2 FY27 consolidated revenue ₹1,210.35 Cr, up 45.1% YoY and 14.9% QoQ; H1 FY27 revenue ₹2,263.48 Cr, up 43.6% YoY`
  - `Q2 FY27 PBT ₹122.43 Cr including ₹122.43 Cr exceptional gain; PAT ₹82.02 Cr, up 121.8% YoY; EPS ₹10.93 vs ₹4.13`
  - `H1 FY27 net cash flow from operating activities ₹491.42 Cr vs ₹472.21 Cr in H1 FY26, up 4.1% YoY`
  - `Consolidated order book approx ₹3,500 Cr as of 30 Sep 2026, to be executed in 6 to 12 months`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### MANINDS: Results (Q2 FY27)
**PDF:** `data/companies/MANINDS/filings/20261112_results_MANINDS_12112026142327_MIIL_Press_Release_12112026.pdf`  
**Judge Evaluation:** S1 is the cleanest and most accurate, S2 adds useful NPC detail but includes unsupported EPS commentary, while S3 mixes up revenue and total income figures and adds unsupported interpretation.  
- **A: gpt-4.1, as the dashboard shows now**: **5/17 wrong figures** — *Issue: Mislabels total income figures as revenue and adds unsupported target commentary*
  - `Q2 FY27 consolidated revenue ₹1,216 Cr, up 49.3% YoY and 14.2% QoQ; standalone revenue ₹744 Cr, down 3.3% YoY`
  - `Consolidated EBITDA ₹190 Cr, up 86.6% YoY; margin 15.6%, up 310 bps YoY; PAT ₹82 Cr, up 121.7% YoY`
  - `Shipping disruption deferred ₹320 Cr revenue beyond Q2 FY27; order book at ₹3,500 Cr, majority executable in 6–9 months`
  - `NPC acquisition contributed ₹532 Cr revenue and ₹79 Cr PAT since 21 May 2026; Jammu plant on track for April 2027 production`
  - `Quarter ahead of management's earlier targets for revenue growth and margin; tailwind from NPC integration, headwind from West Asia shipping delays`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (15 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (18 figures verified)

#### ICELCO: Press Release (H1 FY27)
**PDF:** `data/tracker/filings/ICELCO/20261112_press_release_ICEL_12112026153007_ICELCO_Investor_Presentation_121126.pdf`  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (15 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/8 wrong figures** — *Issue: EBITDA margin expansion overstated*
  - `H1 FY27 consolidated revenue ₹75.47 Cr, up 36.1% YoY; H1 FY27 PAT ₹8.03 Cr, up 124.7% YoY`
  - `H1 FY27 consolidated EBITDA ₹16.28 Cr, up 102.3% YoY; EBITDA margin 21.57%, up 7.35 percentage points YoY`
  - `Order book stands at ₹231.06 Cr as of 30 Sep 2026; management guides for FY27 consolidated turnover of ₹200 Cr+`
  - `Tailwinds include Indian Railways modernization and government budget allocations for rolling stock and electrification`
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: EBITDA margin incorrectly stated as 102.3%*
  - `H1 FY27 consolidated revenue ₹75.47 Cr, up 36.1% YoY; EBITDA ₹16.28 Cr, up 102.3% YoY with margin expanding 706 bps to 102.3%`
  - `H1 FY27 consolidated PAT ₹8.03 Cr, up 124.7% YoY; standalone PAT ₹7.56 Cr, up 114.2% YoY`
  - `Order book stands at ₹231.06 Cr as of 30 Sep 2026, supporting revenue visibility`
  - `Management guides FY27 consolidated revenue to ₹200 Cr+ (40% growth), with H1 delivering 38% of target`
  - `Tailwinds include ₹54,113 Cr rolling stock budget and 100% electrification focus; headwinds include high finance costs`

#### STOVEKRAFT: Transcript (Q2 FY27)
**PDF:** `data/companies/STOVEKRAFT/filings/20261112_transcript_STOVEKRAFT_12112026153454_Transcript_of_Earnings_Call_05_November_2026.pdf`  
**Judge Evaluation:** S2 is the most balanced and accurate blend of financials, guidance and strategic expansion, while S3 is slightly more detailed but introduces unsupported or unclear statements.  
- **A: gpt-4.1, as the dashboard shows now**: **1/24 wrong figures** — *Issue: Adds unsupported claim that Q2 performance was ahead of management targets and misstates e-commerce growth basis*
  - `Q2 FY27 consolidated revenue ₹585 Cr, up 23.2% YoY; highest ever Q2 revenue; EBITDA ₹75.3 Cr, up 32.7% YoY; margin 12.9% (+96 bps)`
  - `PAT ₹29 Cr, up 35.7% YoY; PAT margin 5% (+50 bps); Gross margin 39.6% (+120 bps YoY); Induction cooktop grew 108% YoY, pressure cookers 46.8%`
  - `16 new Pigeon stores added; Gilma relaunched with 17 stores; Retail network to reach 500 stores by FY28; E-commerce grew 16% YoY; general trade up 52.2%`
  - `Capex for FY27 guided at ₹100 Cr (₹50 Cr manufacturing, rest land/China); China subsidiary investment capped at ₹29–30 Cr; Facility expansions at Baddi and China for backward integration`
  - `Management reiterates 11–12% EBITDA margin for FY27, aiming for 12–15% in 3–4 years; Guidance for 30% near-term growth; Q2 performance ahead of management's earlier targets`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (12 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (20 figures verified)

#### JAINREC: Transcript (Q2 FY27)
**PDF:** `data/companies/JAINREC/filings/20261112_transcript_JAINMETAL_12112026155628_NSEBSEEarningsCallTranscript.pdf`  
**Judge Evaluation:** S3 is the most balanced and accurate on both financials and operational drivers, while S2 includes more project detail but contains a margin calculation error and S1 is comparatively sparse.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (14 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/18 wrong figures** — *Issue: EBITDA margin improvement wrongly stated as 20 bps instead of ~14 bps*
  - `Q2 FY27 consolidated revenue ₹3,337 Cr, up 58% YoY and 22% QoQ; H1 FY27 revenue ₹6,061 Cr, up 55% YoY`
  - `Q2 EBITDA ₹138 Cr, up 27% QoQ; margin 4.2% vs 4.0% Q1 FY27 (+20 bps); H1 EBITDA margin 4.1% vs 6.8% YoY`
  - `Q2 PAT ₹90 Cr, up 30% QoQ; H1 PAT ₹160 Cr, up 3% YoY; H1 CFO ₹129 Cr`
  - `Copper anode capacity 1,600 MT/month commissioned; cathode Phase I (750 MT/month) commissioning imminent; wire rod/busbar targeted Q3 FY27`
  - `Management guides FY27 revenue growth >30%; domestic sourcing ~38-39%; working capital cycle 49 days`

#### MVELECTRO: Results (Q2 FY27)
**PDF:** `data/tracker/filings/MVELECTRO/20261112_results_MVELECTROSYSTEMS_12112026164446_Covering_with_financial.pdf`  
**Judge Evaluation:** S1 is cleaner and more focused on the filing, while S2 adds an unsupported editorial comment and omits expense-line discussion.  
- **A: gpt-4.1, as the dashboard shows now**: **4/12 wrong figures** — *Issue: Uses ₹ Cr even though filing figures are in INR millions*
  - `Q2 FY27 revenue ₹189.67 Cr, up 52.4% YoY and 48.5% QoQ; standalone basis`
  - `PAT loss ₹51.90 Cr vs profit ₹27.91 Cr YoY; EPS -2.28 vs 1.51 YoY`
  - `finance cost ₹45.50 Cr, depreciation ₹14.31 Cr`
  - `Net CFO for H1 FY27: -₹637.14 Cr vs -₹575.45 Cr YoY; cash at period end ₹1,975.89 Cr`
  - `Company incurred cash losses; management asserts adequate resources and going concern basis`
- **D: local qwen3.8:27b, one-shot**: **4/13 wrong figures** — *Issue: Uses ₹ Cr instead of INR millions and includes editorial note unsupported by filing*
  - `Q2 FY27 standalone revenue ₹189.67 Cr, up 52.3% YoY and 48.5% QoQ`
  - `Q2 FY27 net loss ₹51.90 Cr vs profit ₹27.91 Cr YoY; H1 FY27 net loss ₹120.76 Cr vs loss ₹29.42 Cr YoY`
  - `H1 FY27 net cash outflow from operations ₹637.14 Cr vs ₹575.45 Cr in H1 FY26, widening by 10.7%`
  - `Auditor emphasized cash losses of ₹61.76 Cr in Q2 FY27 and ₹66.68 Cr in Q1 FY27, citing going concern assessment`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### ARDEE: Results (Q2 FY27)
**PDF:** `data/tracker/filings/ARDEE/20261112_results_ARDEE321_12112026171458_obm.pdf`  
**Judge Evaluation:** S1 stays accurate while S2 materially misstates IPO proceeds and utilization amounts by a factor of ten.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/14 wrong figures** — *Issue: IPO proceeds overstated by 10x*
  - `Q2 FY27 standalone revenue ₹324.79 Cr, up 33.5% YoY but down 4.1% QoQ; H1 FY27 revenue ₹663.60 Cr, up 34.4% YoY`
  - `Q2 FY27 PAT ₹18.06 Cr, down 37.8% YoY and 9.3% QoQ; EPS ₹0.57 vs ₹1.10 YoY`
  - `H1 FY27 net cash flow from operating activities was negative ₹167.11 Cr vs negative ₹120.87 Cr in H1 FY26`
  - `IPO completed in Q2 FY27 with net proceeds ₹2,286.27 Cr; ₹1,994.74 Cr utilized for incremental funding`

#### ARDEE: Presentation (Q2 FY27)
**PDF:** `data/tracker/filings/ARDEE/20261112_presentation_ARDEE321_12112026172221_IP12112026.pdf`  
**Judge Evaluation:** S1 stays close to the filing and reports the disclosed metrics accurately, while S2 introduces unsupported growth and export numbers that could mislead investors.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: **4/14 wrong figures** — *Issue: adds unsupported YoY and export figures not present in the filing*
  - `Q2 FY27 consolidated revenue ₹324.8 Cr, down 4.1% QoQ; H1 FY27 revenue ₹663.6 Cr, up 1.4% YoY`
  - `Q2 FY27 EBITDA ₹29.0 Cr (8.9% margin); H1 FY27 EBITDA ₹62.8 Cr (9.5% margin)`
  - `Q2 FY27 PAT ₹18.1 Cr, down 8.9% QoQ; H1 FY27 PAT ₹38.0 Cr, down 1.3% YoY`
  - `H1 FY27 export revenue ₹465.1 Cr, up 69.1% YoY; sales volume 33,300 MT`
  - `Regulatory tailwinds from BWMR 2022 EPR and RCM on scrap drive formalisation and demand`

#### APEX: Results (Q2 FY27)
**PDF:** `data/companies/APEX/filings/20261112_results_APEX_12112026172616_outcomeq2.pdf`  
**Judge Evaluation:** S1 stays accurate and balanced on profitability and cash flow deterioration, while S2 contains materially wrong H1 revenue figures and growth direction.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (15 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/17 wrong figures** — *Issue: incorrect H1 revenue and YoY change*
  - `Q2 FY27 standalone revenue ₹273.71 Cr, up 14.8% YoY and 6.6% QoQ; H1 FY27 revenue ₹330.24 Cr, down 33.5% YoY`
  - `Q2 FY27 PAT ₹2.12 Cr, down 82.1% YoY and 90.2% QoQ; EPS ₹0.68 vs ₹3.80 YoY, driven by ₹9.36 Cr exceptional ADD provision`
  - `H1 FY27 net cash flow from operating activities was negative ₹12.29 Cr vs positive ₹46.35 Cr in H1 FY26`
  - `single reportable segment is shrimp processing`
  - `Headwind: Anti-Dumping Duty (ADD) rate revision from 1.35% to 3.76%/5.53% triggered ₹10.10 Cr provision for earlier years`

### Wed 11 Nov 2026 (13 of 23 filings with errors)

#### APOLLOPIPE: Transcript (Q2 FY27)
**PDF:** `data/companies/APOLLOPIPE/filings/20261111_transcript_APOLLOPIPE_11112026092133_Upload11112026.pdf`  
**Judge Evaluation:** The best summaries balanced quarterly performance with margin recovery, ceramics expansion strategy, and Kisan turnaround risks, while weaker ones omitted key guidance or added less-supported figures.  
- **A: gpt-4.1, as the dashboard shows now**: **1/17 wrong figures** — *Issue: states PAT/EPS as if from transcript filing though not discussed there*
  - `Q2 FY27 consolidated revenue rose 31% YoY to ₹309.6 crore; sales volume grew 13% YoY to 24,501 tons`
  - `Consolidated EBITDA was ₹11.5 crore (3.7% margin), up from ₹3 crore in Q1; standalone EBITDA margin at 5.7%`
  - `PAT for Q2 FY27 was ₹2.1 crore, EPS ₹0.14; Kisan EBITDA loss reduced to ₹3,700/ton from ₹9,000/ton in Q1`
  - `Management guides for H2 margin recovery, targets 288,000 tons capacity by FY28, and expects FY27 Q4 volumes to rise 10% QoQ`
  - `Ceramic business targets ₹1,000 crore revenue, ₹225 crore EBITDA by 2030; capex for ceramics ₹400–500 crore, funded internally and via equity`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (13 figures verified)

#### HARIOMPIPE: Transcript (Q2 & H1 FY27)
**PDF:** `data/companies/HARIOMPIPE/filings/20261111_transcript_hariompipes_11112026121753_Transcript_Conference_Call_05112026.pdf`  
**Judge Evaluation:** S3 best balances operating metrics, growth guidance and expansion details with clean attribution, while S1 mixes standalone Q2 figures with consolidated wording.  
- **A: gpt-4.1, as the dashboard shows now**: **1/15 wrong figures** — *Issue: labels standalone Q2 revenue as consolidated*
  - `Q2 FY27 consolidated revenue ₹554.6 crore, up 29% QoQ; H1 FY27 revenue ₹984 crore, up 24% YoY`
  - `Q2 sales volume 83,117 tonnes, up 32% QoQ; H1 sales volume 1.46 lakh tonnes, up 6% YoY`
  - `Q2 EBITDA margin 12.3%, up 70 bps QoQ; Q2 PAT ₹25.4 crore, up 53% QoQ; H1 PAT ₹42 crore, up 23% YoY`
  - `Solar business: 15 MW commissioned, targeting 52 MW completion by Jan 2027; Metal Mart subsidiary preparing for full operations in Q3`
  - `Management guides 10–15% revenue growth for H2 FY27 and FY28, EBITDA margin to remain above 12%; long-term vision ₹10,000 crore revenue in 5–6 years`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (13 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

#### THEJO: Results (Q2 FY27)
**PDF:** `data/companies/THEJO/filings/20261111_results_THEJO_11112026142330_NSE_Outcome_BM_20261111.pdf`  
**Judge Evaluation:** S2 is the most complete and numerically accurate, while S1 materially mixes standalone and consolidated metrics and misstates growth figures.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (8 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **5/12 wrong figures** — *Issue: mixes standalone and consolidated figures with incorrect growth rates*
  - `Q2 FY27 consolidated revenue ₹198.34 Cr, up 25.4% YoY; H1 FY27 revenue ₹375.95 Cr, up 58.7% YoY`
  - `Q2 FY27 consolidated EBITDA ₹25.30 Cr (not explicitly listed, derived from PBT/Expenses); H1 FY27 EBITDA ₹54.44 Cr, up 31.0% YoY`
  - `Q2 FY27 consolidated PAT ₹17.88 Cr, up 26.7% YoY; H1 FY27 PAT ₹35.61 Cr, up 33.6% YoY`
  - `Order book at ₹347.00 Cr as of 30 Sep 2026; Manufacturing facility expansion at Ponneri expected completion by Q4 FY27`
  - `Headwinds: Middle East geopolitical situation causing supply chain disruptions and order execution deferrals`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

#### AEQUS: Results (Q2 FY27)
**PDF:** `data/companies/AEQUS/filings/20261111_results_AEQUSLIMITED_11112026151827_Intimation_Update.pdf`  
**Judge Evaluation:** S2 is the most balanced and mostly accurate, while S3 has broader coverage but repeated unit errors and S1 mixes standalone and consolidated data with incorrect growth metrics.  
- **A: gpt-4.1, as the dashboard shows now**: **6/14 wrong figures** — *Issue: used ₹ crore labels for figures that are actually in millions*
  - `Q2 FY27 consolidated revenue ₹4,090.8 Cr, up 45% YoY and 3% QoQ`
  - `EBITDA for Q2 FY27 ₹244.7 Cr, margin 6.0% vs 15.7% YoY and 5.4% QoQ; margin down 970 bps YoY`
  - `Net loss Q2 FY27 ₹523.9 Cr vs loss ₹206.0 Cr YoY and ₹532.3 Cr QoQ; EPS -0.80 vs -0.35 YoY`
  - `H1 FY27 net cash flow from operations -₹808.3 Cr vs ₹479.0 Cr H1 FY26; cash burn increased sharply`
  - `main headwinds are Consumer segment losses and working capital outflow`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **5/10 wrong figures** — *Issue: mixed standalone and consolidated figures with wrong growth rates*
  - `Q2 FY27 consolidated revenue ₹409.08 Cr, up 28.3% YoY; H1 FY27 revenue ₹804.62 Cr, up 28.3% YoY`
  - `EBITDA margin 5.9%, down 111 bps YoY`
  - `Consolidated PAT loss ₹52.20 Cr, vs PAT ₹1.68 Cr in Q2 FY26; H1 FY27 PAT loss ₹105.62 Cr`
  - `Aerospace segment remains profitable with ₹78.32 Cr result; Consumer segment loss widened to ₹40.14 Cr in Q2 FY27`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **2/9 wrong figures** — *Issue: incorrect segment profit/loss figures*
  - `Q2 FY27 consolidated revenue ₹409.08 Cr, up 45.3% YoY and 3.4% QoQ; H1 FY27 revenue ₹804.62 Cr, up 49.8% YoY`
  - `H1 FY27 loss ₹105.62 Cr vs ₹16.98 Cr loss YoY`
  - `Consumer segment loss widened to ₹91.67 Cr in Q2 FY27 vs ₹37.51 Cr YoY; Aerospace profit ₹53.06 Cr`
  - `amalgamation scheme rejected by MCA on Oct 12, 2026`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### VINYAS: Results (H1 FY27)
**PDF:** `data/tracker/filings/VINYAS/20261111_results_VINYAS_11112026153119_Outcome_of_BM.pdf`  
**Judge Evaluation:** S3 is the most complete and decision-useful despite a small growth-rate error, while S2 introduces more misleading accounting terminology and calculation issues.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (7 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **3/12 wrong figures** — *Issue: Incorrectly labels EBIT-level profit as EBITDA*
  - `H1 FY27 consolidated revenue ₹290.25 Cr, up 36.1% YoY; expenses ₹262.18 Cr`
  - `Consolidated EBITDA ₹29.81 Cr; PAT ₹14.03 Cr, up 49.9% YoY; EPS ₹11.13 vs ₹7.42 YoY`
  - `H1 FY27 consolidated net cash from operating activities ₹3.54 Cr vs ₹(20.87) Cr in H1 FY26`
  - `Company raised ₹150.04 Cr via share warrants; ₹66.25 Cr unutilised as of 30 Sep 2026`
  - `Management issued 1,364,000 convertible share warrants for working capital and capex`
- **D: local qwen3.8:27b, one-shot**: **1/13 wrong figures** — *Issue: Minor YoY growth-rate inaccuracies*
  - `H1 FY27 consolidated revenue ₹290.25 Cr, up 37.2% YoY; standalone revenue ₹290.44 Cr, up 37.0% YoY`
  - `Consolidated PAT ₹14.03 Cr, up 50.0% YoY; EPS ₹11.13 vs ₹7.42 in H1 FY26`
  - `H1 FY27 consolidated CFO ₹3.54 Cr vs negative ₹20.87 Cr in H1 FY26; standalone CFO negative ₹10.47 Cr`
  - `Company raised ₹150.04 Cr via convertible warrants; ₹66.25 Cr received, ₹83.78 Cr pending on conversion`

#### ALLCARGO: Transcript (Q2 FY27)
**PDF:** `data/companies/ALLCARGO/filings/20261111_transcript_ALLCARGO_11112026153754_SE_Upload.pdf`  
**Judge Evaluation:** S2 is the most complete and decision-useful despite one margin error, while S1 has the most confusing and inaccurate treatment of margin figures.  
- **A: gpt-4.1, as the dashboard shows now**: **1/14 wrong figures** — *Issue: Incorrect YoY margin expansion figure*
  - `Q2 FY27 consolidated revenue ₹555 Cr, up 1.7% QoQ and 1.7% YoY; EBITDA margin 14.1%, up 100 bps YoY`
  - `EBITDA grew 24% YoY in Q2 FY27, driven by price correction and cost efficiency; H1 EBITDA up 31% YoY on 7% revenue growth`
  - `Annual capex guided at ₹15–20 Cr for Express, ₹20 Cr for Contract Logistics in FY27, including hub and expansion`
  - `Management reiterates 10% 3-year revenue CAGR, 12% 5-year CAGR, and 15% EBITDA margin by FY28; pre-Ind AS EBITDA margin for FY28 guided at 5%`
  - `Margin improvement and operating leverage are key tailwinds; competitive intensity and pricing pressure are headwinds`
- **C1: local gemma4:26b-a4b, one-shot**: **2/8 wrong figures** — *Issue: Confuses 8.5% QoQ EBITDA growth with Q1 EBITDA margin*
  - `Q2 FY27 EBITDA margin reached 13.9%, up from 8.5% in Q1 FY27 and 24% YoY growth`
  - `H1 FY27 EBITDA grew 31% YoY vs 7% revenue growth, driven by operating leverage`
  - `Management is targeting 15% EBITDA margin by FY28, up from previous 13% guidance`
  - `Annual capex for Express segment expected at ₹15-20 Cr this year`
  - `Revenue growth guidance of 10-12% CAGR remains intact despite strong H1 performance`
- **D: local qwen3.8:27b, one-shot**: **1/9 wrong figures** — *Issue: Mixes EBITDA growth and margin movement in the same statement*
  - `Q2 FY27 EBITDA margin 13.9%, up 8.5% QoQ and 24% YoY, driven by price corrections and cost efficiency`
  - `H1 FY27 EBITDA growth 31% vs 7% revenue growth, with 18% delta attributed to operating leverage`
  - `Management reaffirmed FY28 targets: 15% EBITDA margin and 10% revenue CAGR over 3 years`
  - `Annual capex guided at ₹15-20 Cr for Express segment; Consultative Logistics capex linked to new business`
  - `Pre-Ind AS EBITDA margin for FY28 estimated at 5% after rent expenses`

#### MPSLTD: Results (Q2 FY27)
**PDF:** `data/companies/MPSLTD/filings/20261111_results_MPSLIMITED_11112026162033_TranscriptEarningsCall.pdf`  
**Judge Evaluation:** S3 is the cleanest and most accurate on profitability and guidance, while S2 contains a materially incorrect margin trend and an unsupported filler statement.  
- **A: gpt-4.1, as the dashboard shows now**: **1/11 wrong figures** — *Issue: claims EBITDA margin rose 660 bps YoY when it actually declined YoY*
  - `H1 FY27 revenue ₹448.5 cr, up 17.8% YoY`
  - `EBITDA margin 34.3% in Q2 FY27, up 660 bps YoY; EBITDA ₹77 cr in Q2, ₹154 cr in H1, up 39% YoY`
  - `Net cash from operations: DSO down to 38 days; zero debt, ₹163 cr cash as of 2026-09-30; H1 FY27 most profitable half in MPS history`
  - `FY27 EBITDA guidance raised to at least ₹310 cr; new mandates in Research and Education to bill fully in H2; tailwinds from US policy stability and AI adoption`
  - `4 lines was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: states EBITDA per employee rose 15% QoQ though filing gives no QoQ basis*
  - `H1 FY27 revenue ₹448.5 Cr (+17.8% YoY); EBITDA ₹154 Cr (+39% YoY) at 34.3% margin, highest in recent history`
  - `Q2 FY27 EBITDA margin 34.3%, second consecutive quarter above 34%; EBITDA per employee rose ~15% QoQ`
  - `FY27 EBITDA guidance raised to floor of ₹310 Cr from ₹300 Cr; H2 weighted to Q4 with new mandates billing fully`
  - `Unbound Medicine margin at ~18% (up from 12-13% at acquisition), on track to reach 30%+ via revenue growth`
  - `Zero debt, ₹163 Cr cash; DSO reduced to 38 days from 45; 839 clients billed vs 422 YoY; top 5 clients 46% of revenue`

#### NPST: Results (Q2 FY27)
**PDF:** `data/tracker/filings/NPST/20261111_results_NPST_11112026175821_BM_Outcome_11112026_signed.pdf`  
**Judge Evaluation:** S1 is the most accurate and balanced, while S2 and especially S3 contain incorrect growth comparisons that materially distort performance trends.  
- **A: gpt-4.1, as the dashboard shows now**: **1/16 wrong figures** — *Issue: Incorrect QoQ revenue direction and percentage*
  - `Q2 FY27 consolidated revenue ₹67.74 Cr, up 45% YoY from ₹46.68 Cr, down 15% QoQ from ₹56.48 Cr`
  - `Total expenses ₹56.01 Cr, up 60% YoY; PAT ₹13.22 Cr, up 34% YoY from ₹9.84 Cr`
  - `EPS ₹6.34 vs ₹5.00 YoY`
  - `H1 FY27 consolidated revenue ₹124.22 Cr, up 55% YoY; PAT ₹24.27 Cr, up 42% YoY`
- **C1: local gemma4:26b-a4b, one-shot**: **3/15 wrong figures** — *Issue: Incorrect YoY revenue growth for consolidated results*
  - `Q2 FY27 consolidated revenue ₹67.74 Cr, up 19.1% YoY and 19.8% QoQ`
  - `Consolidated EBITDA not explicitly stated; total expenses ₹56.01 Cr`
  - `Consolidated PAT ₹13.22 Cr, up 34.2% YoY and 20.0% QoQ; EPS ₹6.34 vs ₹5.26 YoY`
  - `Standalone Q2 FY27 revenue ₹45.90 Cr, up 0.0% YoY and -8.2% QoQ`
  - `Standalone Q2 FY27 PAT ₹10.03 Cr, up 1.0% YoY and -4.9% QoQ`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

#### NAMOEWASTE: Results (H1 FY27)
**PDF:** `data/companies/NAMOEWASTE/filings/20261111_results_NAMOEWASTE_11112026182509_Outcome_of_Board_Meeting.pdf`  
**Judge Evaluation:** S3 stayed accurate and clearly separated consolidated versus standalone numbers, while S1 added unsupported interpretation and S2 contained a calculation error.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (10 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/6 wrong figures** — *Issue: incorrect YoY revenue growth percentage*
  - `H1 FY27 consolidated revenue ₹122.47 Cr, up 40.7% YoY; H1 FY26 revenue was ₹87.32 Cr`
  - `H1 FY27 total expenses ₹111.28 Cr vs ₹77.54 Cr in H1 FY26`
  - `H1 FY27 consolidated basic EPS ₹3.94 vs ₹3.06 in H1 FY26`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (8 figures verified)

#### TSFINV: Results (Q2 FY27)
**PDF:** `data/companies/TSFINV/filings/20261111_results_SUNDARMHLD_11112026190251_SDTSFILQ2RESULTS.pdf`  
**Judge Evaluation:** S3 adds the key post-quarter TVS Holdings stake sale and segment trends, while S1 is cleaner and fully accurate; S2 contains several incorrect growth calculations.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **5/12 wrong figures** — *Issue: multiple growth rates are incorrectly calculated*
  - `Q2 FY27 consolidated revenue ₹319.92 Cr, up 25.1% YoY; H1 FY27 revenue ₹626.19 Cr, up 41.1% YoY`
  - `Consolidated PBT ₹61.13 Cr, up 36.7% YoY; PAT ₹153.14 Cr, up 48.1% YoY`
  - `Manufacturing segment revenue ₹275.60 Cr, up 36.0% YoY; Manufacturing PBT ₹37.48 Cr, up 66.1% YoY`
  - `Acquired 12,83,241 shares of Wheels India Limited for ₹188.96 Cr during the quarter`
  - `NCLT order received for merger of Forge 2000 P Ltd. with Axles India Ltd. effective 1 April 2025`
- **D: local qwen3.8:27b, one-shot**: **1/14 wrong figures** — *Issue: PAT figure mixes revenue-from-operations basis with attributable profit*
  - `Q2 FY27 consolidated revenue ₹317.04 Cr, up 26.8% YoY and 3.8% QoQ; H1 FY27 revenue ₹622.61 Cr, up 45.2% YoY`
  - `Consolidated PAT ₹150.0 Cr, up 48.2% YoY and 22.5% QoQ; EPS ₹6.75 vs ₹4.52 YoY`
  - `Manufacturing segment revenue ₹275.60 Cr, up 29.5% YoY; Investments segment revenue ₹23.13 Cr, up 8.0% YoY`
  - `Sold TVS Holdings stake for ₹822.51 Cr in Oct 2026, booking ₹731.22 Cr net gain in Q3 FY27`
  - `Acquired 12.83 Mn Wheels India shares for ₹188.96 Cr; NCLT approved Forge 2000 merger with Axles India`

#### ICELCO: Results (H1 FY27)
**PDF:** `data/tracker/filings/ICELCO/20261111_results_ICEL_11112026192657_Half_Yearly_Results_with_Fund_Utilisation.pdf`  
**Judge Evaluation:** S1 is accurate and concise, while S2 contains major unit/value errors and S3 reverses or misstates several core financial trends.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (10 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **6/9 wrong figures** — *Issue: multiple key metrics have wrong direction or magnitude*
  - `H1 FY27 consolidated revenue ₹75.47 Cr, down 13.1% YoY; H1 FY27 PAT ₹8.03 Cr, up 125.3% YoY`
  - `H1 FY27 consolidated EBITDA not reported; H1 FY27 consolidated PBT ₹41.40 Cr, down 13.1% YoY`
  - `H1 FY27 consolidated EPS ₹4.61 vs ₹2.62 in H1 FY26`
  - `Standalone H1 FY27 results show a net loss of ₹7.56 Cr vs profit of ₹40.61 Cr in H1 FY26`
- **D: local qwen3.8:27b, one-shot**: **2/8 wrong figures** — *Issue: PAT and finance cost figures overstated by 10x*
  - `H1 FY27 consolidated revenue ₹75.47 Cr, up 36.1% YoY from ₹55.46 Cr; standalone revenue ₹88.45 Cr, up 59.4% YoY`
  - `standalone PAT ₹75.57 Cr, up 114.3% YoY`
  - `Consolidated EBITDA not explicitly stated; finance costs ₹48.85 Cr`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### NPST: Presentation (Q2 FY27)
**PDF:** `data/tracker/filings/NPST/20261111_presentation_NPST_11112026194010_SE_Intimation_Investor_Presentation_30092026.pdf`  
**Judge Evaluation:** S2 best balances accurate financials with forward-looking business targets, while S1 is slightly weaker due to the incorrect margin-change figure and less strategic context.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (24 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/21 wrong figures** — *Issue: EBITDA margin decline misstated as 560 bps instead of about 562 bps*
  - `Q2 FY27 consolidated revenue ₹67.74 Cr, up 45.0% YoY and 20.0% QoQ; H1 FY27 revenue ₹124.22 Cr, up 55.0% YoY`
  - `EBITDA ₹15.99 Cr, up 17.0% YoY; EBITDA margin 23.6%, down 560 bps YoY`
  - `Net profit ₹13.21 Cr, up 34.0% YoY and 20.0% QoQ; EPS ₹6.34 vs ₹5.00 YoY`
  - `H1 FY27 net profit ₹24.26 Cr, up 42.0% YoY from ₹17.06 Cr`
  - `New growth drivers include a confirmed SuperApp deal, a bulk HSM unit order, and a Bank-in-a-Box LOI for 300+ banks`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (23 figures verified)

#### RAIN: Results (Q3 FY27)
**PDF:** `data/companies/RAIN/filings/20261111_results_RAIN_11112026212552_RAINMgtComQ32026.pdf`  
**Judge Evaluation:** S2 is the most accurate and balanced on margin normalisation, working capital and risks, while S1 and especially S3 introduce incorrect free-cash-flow claims.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/13 wrong figures** — *Issue: Misstates capex guidance as free cash flow and uses wrong currency for working-capital release*
  - `Q3 FY27 Carbon segment revenue ₹3,980.0 Cr, up 22.0% YoY; Carbon Adjusted EBITDA ₹740.0 Cr, up 38.0% YoY`
  - `Carbon Adjusted EBITDA margin 18.6%, down from 22.0% in Q2 FY27; Cement volumes 670k tonnes, up 11.0% YoY`
  - `Net debt to Adjusted EBITDA improved to 2.6x from 3.6x in Dec 2025; Interest coverage at 3.4x vs 2.6x in Dec 2025`
  - `Working capital released ₹35.0 million in Q3; expected free cash flow of $60-65 million for FY27`
  - `Headwinds include high European natural gas costs and geopolitical uncertainty in the Middle East`
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: Mistakes 2026 capex guidance for free cash flow guidance*
  - `Q3 FY27 Carbon segment revenue ₹3,980 Cr, up 22% YoY, driven by higher realisations despite lower volumes`
  - `Carbon Adjusted EBITDA ₹740 Cr (19% margin), down from ₹810 Cr (22%) in Q2 FY27 but up 38% YoY`
  - `Cement segment posted ₹11.3 Cr Adjusted EBITDA loss due to high fuel/coal costs and new brand launch`
  - `Net debt to Adjusted EBITDA improved to 2.6x from 3.6x; liquidity at $345 Mn with no maturities until Oct 2028`
  - `Management deferred South India cement expansion; expects free cash flow of $60-65 Mn in 2026`

### Tue 10 Nov 2026 (10 of 16 filings with errors)

#### SUNLITE: Transcript (H1 FY27)
**PDF:** `data/companies/SUNLITE/filings/20261110_transcript_SUNLITE_10112026114806_Transcript_of_Investor_Meet.pdf`  
**Judge Evaluation:** S3 correctly labels the comparison periods and margins, while S1 misstates the growth basis as QoQ.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (21 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (0 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/19 wrong figures** — *Issue: Calls 24%/26%/29% growth QoQ instead of versus H2 FY26*
  - `H1 FY27 consolidated revenue ₹2,075.5 Cr, up 24% QoQ; EBITDA ₹49.2 Cr, up 26% QoQ; PAT ₹34.3 Cr, up 29% QoQ`
  - `Standalone revenue ₹1,962.3 Cr, up 75% YoY; EBITDA ₹46.8 Cr, up 114% YoY; PAT ₹33.2 Cr, up 132% YoY`
  - `EBITDA margin 2.37% consolidated, 2.38% standalone; inventory gains contributed 10-11% to EBITDA per tonne growth`
  - `Approved ₹37 Cr capex to expand copper rod capacity to 45,000 MT and value-added products to 3,540 MT by Q1 FY28`
  - `Guidance: FY27 volume growth 10-11%; FY28 volume growth ~50%; sustainable EBITDA per tonne ₹25,000-30,000`

#### HIRECT: Results (Q2 FY27)
**PDF:** `data/companies/HIRECT/filings/20261110_results_HIRECT_10112026132215_Outcome_of_BM.pdf`  
**Judge Evaluation:** S2 stays closest to the filing despite some unsupported interpretation, while S1 has multiple unit errors and S3 mixes reporting bases and contains incorrect growth figures.  
- **A: gpt-4.1, as the dashboard shows now**: **2/7 wrong figures** — *Issue: adds unsupported commentary about missed management commitments*
  - `Q2 FY27 consolidated revenue ₹315.7 Cr, up 39% YoY and 22% QoQ; H1 FY27 revenue ₹574.1 Cr`
  - `Q2 FY27 consolidated PAT ₹2.87 Cr, down 80% YoY; H1 FY27 PAT ₹9.37 Cr`
  - `Q2 FY27 EBITDA not disclosed; exceptional items of ₹2.68 Cr in Q2 FY27`
  - `EMS segment loss widened; CTC/EPICC segment now reported separately from Nov 2025`
  - `EBITDA margin improvement and propulsion trial targets from management's earlier guidance not achieved; quarter behind commitments`
- **C1: local gemma4:26b-a4b, one-shot**: **2/9 wrong figures** — *Issue: mixes standalone and consolidated profit figures without clear labeling*
  - `Consolidated PAT ₹2.87 Cr, down 60.5% YoY and 55.7% QoQ; EPS ₹1.92 vs ₹4.28 YoY`
  - `PAT ₹14.52 Cr, down 2.4% YoY`
  - `Consolidated segment results show Engineering Products contributing ₹25.40 Cr and EMS segment reporting loss of ₹10.99 Cr in Q2 FY27`
  - `CTC/PICC/EPICC segment newly identified as separate reportable segment effective November 3, 2025`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **4/11 wrong figures** — *Issue: uses crore units incorrectly for several million-denominated figures*
  - `Q2 FY27 consolidated revenue ₹315.69 Cr, up 39.0% YoY and 22.1% QoQ; H1 FY27 revenue ₹574.13 Cr, up 29.9% YoY`
  - `Consolidated PAT ₹28.70 Cr, down 80.5% YoY and 55.9% QoQ; EPS ₹1.94 vs ₹4.29 YoY, driven by EMS segment losses`
  - `EMS segment posted a loss of ₹109.90 Cr in Q2 FY27 and ₹194.73 Cr in H1 FY27, dragging down group profitability`
  - `CTC/PICC/EPICC segment contributed ₹19.35 Cr profit in Q2 FY27, with no comparable prior-year figures available`
  - `no cash flow statement provided for H1 FY27`

#### MATRIMONY: Results (Q2 FY27)
**PDF:** `data/tracker/filings/MATRIMONY/20261110_results_MATRIMONY_10112026154656_NSEQuickresults10Nov26final.pdf`  
**Judge Evaluation:** S2 is the most decision-useful because it covers revenue, profitability and expenses despite one calculation error, while S3 contains several materially incorrect growth comparisons.  
- **A: gpt-4.1, as the dashboard shows now**: **1/12 wrong figures** — *Issue: Expense QoQ growth is miscalculated*
  - `Q2 FY27 consolidated revenue ₹134.76 Cr, up 17.7% YoY and 3.3% QoQ; standalone revenue ₹132.66 Cr`
  - `PAT ₹20.73 Cr, up 167% YoY and 8.7% QoQ; EPS ₹10.03 vs ₹3.60 YoY and ₹9.23 QoQ`
  - `Expenses ₹113.12 Cr, up 2.2% QoQ; PBT ₹27.31 Cr, up 174.8% YoY`
  - `Board approved acquisition of additional 50% stake in Astro-Vision for ₹8 Cr; completion in 3 months`
- **C1: local gemma4:26b-a4b, one-shot**: **4/10 wrong figures** — *Issue: Multiple key growth rates and EPS comparison are wrong*
  - `Q2 FY27 consolidated revenue ₹134.76 Cr, up 3.2% YoY and 3.5% QoQ; H1 FY27 revenue ₹265.27 Cr, up 17.1% YoY`
  - `Q2 FY27 consolidated PAT ₹20.73 Cr, up 8.3% YoY and 8.5% QoQ; EPS ₹10.03 vs ₹9.23 YoY`
  - `Matchmaking services drove Q2 revenue of ₹133.87 Cr; Marriage services & others contributed ₹0.89 Cr`
  - `Company approved acquisition of additional 50% stake in Astro-Vision Futuretech Pvt Ltd for ₹8.00 Cr`
  - `Management does not foresee material impact from new Labour Codes on financial results`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (11 figures verified)

#### DENTALKART: Presentation (Q2 FY27)
**PDF:** `data/companies/DENTALKART-SM/filings/20261110_presentation_VASADENTICITY_10112026162146_Presentation_Investor_Meet.pdf`  
**Judge Evaluation:** S2 is the best balance of completeness and accuracy, while S3 is more detailed but introduces a materially wrong guidance timeline.  
- **A: gpt-4.1, as the dashboard shows now**: **1/24 wrong figures** — *Issue: states inventory days below 100 by FY27, which the filing does not guide*
  - `Q2 FY27 consolidated revenue ₹87.10 Cr, up 19.4% YoY and 4.8% QoQ; H1 FY27 revenue ₹170.24 Cr, up 27.6% YoY`
  - `Operating EBITDA ₹7.24 Cr, up 23.9% YoY and 42.9% QoQ; margin 8.3%, up 30 bps YoY and 222 bps QoQ`
  - `PAT ₹5.20 Cr, up 8.8% YoY and 26.3% QoQ; EPS ₹2.97, up 4.9% YoY and 25.8% QoQ; H1 PAT ₹9.31 Cr, up 23.8% YoY`
  - `Inventory rose to ₹104.09 Cr (~151 days) as a deliberate buffer; operating cash flow for H1 was −₹16.75 Cr`
  - `Gross margin recovered to 27.2% (up 239 bps QoQ); management guides long-term EBITDA margin to 13–18% and inventory days below 100 by FY27`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (16 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (19 figures verified)

#### MATRIMONY: Press Release (Q2 FY27)
**PDF:** `data/tracker/filings/MATRIMONY/20261110_press_release_MATRIMONY_10112026164757_NSEFactsheet10Nov26.pdf`  
**Judge Evaluation:** S2 is the most complete and numerically accurate, while S1 contains incorrect YoY comparisons for EPS and margin expansion.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/15 wrong figures** — *Issue: EPS comparison and EBITDA margin bps change use wrong YoY references*
  - `Q2 FY27 consolidated revenue ₹134.8 Cr, up 17.6% YoY and 3.3% QoQ`
  - `EBITDA ₹30.3 Cr, up 144.7% YoY; EBITDA margin 22.5%, up 240 bps YoY`
  - `Net profit ₹20.7 Cr, up 167.3% YoY and 8.6% QoQ; Diluted EPS ₹10.0 vs ₹9.2 YoY`
  - `Paid subscriptions reached 0.30 mn in Q2 FY27, up 11.2% QoQ and 26.6% YoY`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (17 figures verified)

#### QUADFUTURE: Results (Q2 FY27)
**PDF:** `data/companies/QUADFUTURE/filings/20261110_results_QUADRANT_10112026173318_OutcomeOfBMNov2026ocr.pdf`  
**Judge Evaluation:** S2 is the most decision-useful with mostly correct unit conversions, while S1 severely misstates nearly all financial figures by treating ₹ million values as ₹ crore.  
- **A: gpt-4.1, as the dashboard shows now**: **3/9 wrong figures** — *Issue: Incorrect EBITDA margin trend and bps comparison*
  - `Q2 FY27 revenue ₹37.2 Cr, down 8.5% QoQ, up 8.2% YoY; standalone basis`
  - `Q2 FY27 PAT loss ₹7.7 Cr, EPS -1.91; loss narrowed YoY, improved QoQ`
  - `Q2 FY27 EBITDA margin -11.5%, down 320 bps YoY, up 320 bps QoQ`
  - `H1 FY27 net cash flow from operations ₹4.62 Cr, up from -₹86.2 Cr in FY26`
  - `KAVACH order book ₹805.4 Cr as of 2026-09-30; TCS division remains in pre-commercial phase`
- **C1: local gemma4:26b-a4b, one-shot**: **4/8 wrong figures** — *Issue: PAT trend described in the wrong direction*
  - `Q2 FY27 revenue ₹37.22 Cr, up 9.3% YoY and down 8.3% QoQ; H1 FY27 revenue ₹77.80 Cr, up 22.5% YoY`
  - `Q2 FY27 PAT loss ₹7.66 Cr, up 15.3% YoY; H1 FY27 PAT loss ₹16.79 Cr, up 25.1% YoY`
  - `H1 FY27 CFO was ₹4.62 Cr, compared to a loss of ₹86.23 Cr in H1 FY26`
  - `TCS division remains in pre-commercial phase with ₹805.40 Cr KAVACH order book`
  - `Losses driven by strategic R&D and upfront investments for KAVACH project execution`
- **D: local qwen3.8:27b, one-shot**: **8/10 wrong figures** — *Issue: Uses ₹ million figures as ₹ crore throughout*
  - `Q2 FY27 standalone revenue ₹372.15 Cr, up 8.2% YoY but down 8.1% QoQ; H1 FY27 revenue ₹778.02 Cr, up 23.2% YoY`
  - `Q2 FY27 standalone PAT loss ₹76.58 Cr, narrowed from ₹158.87 Cr YoY; H1 FY27 loss ₹167.91 Cr vs ₹293.84 Cr YoY`
  - `H1 FY27 net cash flow from operating activities was ₹46.17 Cr, a positive swing from ₹-862.31 Cr in FY26`
  - `KAVACH order book valued at ₹8,054 Cr; TCS division remains in pre-commercial investment phase with ongoing losses`
  - `Auditor emphasized cash losses of ₹79.37 Cr in H1 FY27, attributing them to strategic KAVACH project execution ahead of revenue`

#### WEBELSOLAR: Transcript (Q2 FY27)
**PDF:** `data/companies/WEBELSOLAR/filings/20261110_transcript_WEBELSOLAR_10112026173544_Reg_30_Transcript.pdf`  
**Judge Evaluation:** S3 covered the most operational, guidance, tailwind and headwind details accurately, while S1 missed order book and guidance details.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (24 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (15 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/18 wrong figures** — *Issue: misstates net operating cash flow as cash from operations*
  - `Q2 FY27 revenue ₹361 Cr, up 114.6% YoY; H1 FY27 revenue ₹734 Cr, up 89.6% YoY, a record half-year high`
  - `Q2 FY27 EBITDA ₹128 Cr, up 77.3% YoY; H1 FY27 EBITDA ₹254 Cr, up 44.4% YoY, with H1 margin at 35%`
  - `Q2 FY27 net profit ₹80 Cr, up 73.2% YoY; H1 FY27 net profit up 39.2% YoY, also a record high`
  - `H1 FY27 cash from operations ₹212 Cr vs ₹132 Cr in H1 FY26; company became debt-free after IREDA repayment in August`
  - `Order book ₹1,280 Cr as of Q2 FY27; 600 MW Mono PERC to 750 MW TOPCon upgrade targeted for Q4 FY27; 2 GW greenfield phase 1 trial runs by Q3 FY28`

#### IFBIND: Transcript (Q2 FY27)
**PDF:** `data/companies/IFBIND/filings/20261110_transcript_IFBIND1_10112026182334_Transcript_Cover.pdf`  
**Judge Evaluation:** S2 best captures operational guidance, capex and order-flow context from the call, while S3 weakens credibility by mixing in external quarterly financial figures without making that explicit.  
- **A: gpt-4.1, as the dashboard shows now**: **4/14 wrong figures** — *Issue: uses XBRL financial figures not stated in the transcript without attribution*
  - `Q2 FY27 revenue ₹1,575.8 Cr, OPM 5.8%, PAT ₹38.3 Cr, EPS ₹9.47; H1 PAT ₹77.62 Cr vs ₹75.11 Cr YoY`
  - `H1 FY27 revenue growth 14.5% YoY; Q2 appliances grew 10.5% YoY, Q1 appliances grew 18%`
  - `Engineering division achieved budgeted top-line and bottom-line; order booking at ₹220 Cr as of event date`
  - `Steel division furnace annealing capacity increased to 2,800 tons/month; capex of ₹103 Cr for Gujarat EV project underway`
  - `Management reiterates 20% annual growth aspiration, expects improvement in Q3 due to Diwali shift; no change in 1:1 debt-equity policy`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (9 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (18 figures verified)

#### HIRECT: Press Release (Q2 FY27)
**PDF:** `data/companies/HIRECT/filings/20261110_press_release_HIRECT_10112026184607_SE_Press_Release.pdf`  
**Judge Evaluation:** S2 covered the most decision-relevant operational and guidance details despite one margin-change error, while S3 introduced incorrect YoY PAT figures.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/18 wrong figures** — *Issue: fabricated/incorrect YoY PAT comparison*
  - `Q2 FY27 consolidated revenue ₹315.7 Cr, up 39.0% YoY; H1 FY27 revenue ₹574.1 Cr, up 29.9% YoY`
  - `Consolidated EBITDA ₹13.6 Cr, margin 4.3%; PAT ₹6.8 Cr, up 12.1% YoY (implied from Q2 FY26 PAT 6.07 Cr)`
  - `Standalone Q2 FY27 revenue ₹294.3 Cr, up 29.6% YoY; PAT ₹14.5 Cr including ₹2.7 Cr exceptional gain`
  - `Order book at ₹795.2 Cr as of 30 Sep 2026; management expects consolidated EBITDA margins to remain under pressure`
  - `Tailwinds include Indian Railways CTC/PICC approvals and RDSO UVAM recognition for propulsion systems`
- **D: local qwen3.8:27b, one-shot**: **1/14 wrong figures** — *Issue: incorrect EBITDA margin decline of 470 bps*
  - `Q2 FY27 consolidated revenue ₹315.7 Cr, up 39.0% YoY; H1 FY27 revenue ₹574.1 Cr, up 29.9% YoY`
  - `Consolidated EBITDA ₹13.6 Cr, margin 4.3%, down 470 bps YoY due to Elventive France integration and higher opex`
  - `Consolidated PAT ₹6.8 Cr, down 53.7% YoY, including ₹2.7 Cr exceptional gain from Dehradun plant sale`
  - `Order book ₹795.2 Cr as of Sep 2026; received CTC/PICC approvals and RDSO UVAM recognition for propulsion systems`
  - `Elventive France remains in scale-up phase; management expects consolidated EBITDA margins under pressure for next few quarters`

#### AVIENCE: Results (H1 FY27)
**PDF:** `data/companies/AVIENCE/filings/20261110_results_AVIENBIO_10112026211731_Consol_Stand_Result.pdf`  
**Judge Evaluation:** S2 is most useful because it covers revenue, profitability and expense trends, while S3 contains materially incorrect growth calculations.  
- **A: gpt-4.1, as the dashboard shows now**: **1/11 wrong figures** — *Issue: PAT YoY growth percentage slightly misstated*
  - `Consolidated revenue for H1 FY27 was ₹31.13 Cr, up 21.2% YoY from ₹25.69 Cr in H1 FY26`
  - `PAT for H1 FY27 rose 22.2% YoY to ₹5.54 Cr from ₹4.52 Cr; EPS for the period was ₹10.10`
  - `Finance cost for H1 FY27 was ₹0.61 Cr, down from ₹0.65 Cr YoY; depreciation was ₹0.79 Cr versus ₹0.56 Cr YoY`
  - `Subsidiary Dr; Meditech Surgical & Diagnostics (India) Pvt Ltd contributed ₹12.15 Cr revenue and ₹1.20 Cr net profit in H1 FY27`
- **C1: local gemma4:26b-a4b, one-shot**: **2/9 wrong figures** — *Issue: Incorrect revenue and PAT growth rates*
  - `H1 FY27 consolidated revenue ₹31.13 Cr, up 18.7% YoY; expenses ₹24.14 Cr`
  - `Consolidated PAT ₹5.54 Cr, up 31.7% YoY; EPS ₹10.10 vs ₹11.26 YoY`
  - `Subsidiary Dr; Meditech Surgical & Diagnostics (India) Pvt Ltd reported revenue of ₹12.15 Cr and PAT of ₹1.20 Cr for H1 FY27`
  - `Financial results for the specific quarter (Q2 FY27) are not provided in the document`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

### Mon 09 Nov 2026 (3 of 8 filings with errors)

#### TECHD: Press Release (Q3 FY27)
**PDF:** `data/tracker/filings/TECHD/20261109_press_release_TECHDEFENCE_09112026093947_TECHD_SEBI_LODR_Disclosure_ABC_ISec_Bundle_v3-signed.pdf`  
**Judge Evaluation:** S2 is the most decision-useful because it captures contract sizes, durations and governance details, while S3 is accurate but too sparse.  
- **A: gpt-4.1, as the dashboard shows now**: **1/10 wrong figures** — *Issue: States 39 engagements instead of 37 smaller engagements plus 2 named contracts*
  - `Aggregate new domestic orders of ₹1.71 crore (incl; GST) received between 2 Nov and 7 Nov 2026, covering 39 engagements`
  - `Key contracts: Aditya Birla Capital (₹0.88 crore excl; GST, 6–12 months) for cybersecurity staff augmentation; ICICI Securities (₹0.24 crore excl; GST, 6 months) for security audit`
  - `Thirty-seven smaller engagements total ₹0.33 crore (excl; GST), including one cross-border order (USD 1,296, ₹1.23 lakh)`
  - `All orders are in the ordinary course of business; no related party transactions or government contracts except one nil-value public-interest audit`
  - `no assessment versus management's earlier targets possible`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (1 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (4 figures verified)

#### AMANTA: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/AMANTA/20261109_transcript_AMANTA_09112026143736_Intimation_of_Transcript.pdf`  
**Judge Evaluation:** S1 is the most decision-useful because it includes operational drivers, guidance, tailwinds and headwinds, while S2 and S3 are more financial-only and contain unit errors on capacity.  
- **A: gpt-4.1, as the dashboard shows now**: **1/18 wrong figures** — *Issue: states debt reduced to ₹190 Cr though ₹190 Cr is current borrowing*
  - `Q2 FY27 revenue ₹83.1 Cr, up 17% YoY; EBITDA ₹18 Cr, margin 21.6%; PAT ₹4.86 Cr, up 26% YoY; H1 FY27 revenue ₹151.9 Cr, up 12% YoY`
  - `SteriPort Line 3 commissioned September 2026, ramping to full capacity by November 20; SteriPort capacity now 11.6 Cr bottles/year, up 75%`
  - `SVP expansion underway, capacity to rise 52% to 31 Cr units by Q1 FY28; 20 products in pipeline, 12 in SVP, focus on inhalation and ophthalmics`
  - `Guidance: FY27 revenue ₹420–430 Cr, 20%+ CAGR, EBITDA margin 25%+; SVP to contribute ₹16 Cr in FY28, ramp-up gradual due to tech transfer`
  - `Solar plant operational since Q1 FY27, expected annual power cost saving ₹9 Cr; debt reduced to ₹190 Cr, annual repayment ₹35 Cr; main tailwind is hospital expansion, headwind is raw material price volatility`
- **C1: local gemma4:26b-a4b, one-shot**: **1/15 wrong figures** — *Issue: uses ₹11.6 Cr/year as SteriPort capacity instead of unit capacity*
  - `Q2 FY27 revenue ₹83.1 Cr, up 17.0% YoY; H1 FY27 revenue ₹152.0 Cr, up 12.0% YoY`
  - `Q2 FY27 EBITDA ₹18.0 Cr, up 22.0% YoY; EBITDA margin 21.6%; H1 FY27 EBITDA ₹33.0 Cr`
  - `Q2 FY27 PAT ₹4.86 Cr, up 26.0% YoY; H1 FY27 PAT ₹8.17 Cr, up 12.0% YoY`
  - `SteriPort Line 3 commissioned in Sep 2026, increasing capacity to ₹11.6 Cr/year`
  - `Management guides FY27 revenue of ₹420-430 Cr and 2-year revenue CAGR of 20%+`
- **D: local qwen3.8:27b, one-shot**: **2/16 wrong figures** — *Issue: multiple capacity figures expressed incorrectly as ₹ amounts*
  - `Q2 FY27 revenue ₹83.1 Cr, up 17% YoY; EBITDA ₹18 Cr, up 22% YoY, margin 21.6%`
  - `PAT ₹4.86 Cr, up 26% YoY; H1 FY27 revenue ₹151.9 Cr, up 12% YoY; PAT ₹8.17 Cr, up 12% YoY`
  - `SteriPort Line 3 commissioned Sep 2026, capacity up 75% to ₹11.6 Cr; full ramp-up by Nov 20, 2026`
  - `SVP expansion to ₹31 Cr capacity delayed to Q1 FY28; FY27 revenue target ₹420-430 Cr maintained`
  - `2-year target: 20%+ revenue CAGR and 25%+ EBITDA margin; SVP FY28 contribution estimated at ₹16 Cr`

#### WHIRLPOOL: Results (Q2 FY27)
**PDF:** `data/tracker/filings/WHIRLPOOL/20261109_results_WHIRLPOOL_09112026164908_SEIntimation_signed.pdf`  
**Judge Evaluation:** S3 is the most complete because it adds expense-line and exceptional-item context without numerical errors, while S1 contains incorrect QoQ direction and confusing EPS framing.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (13 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/11 wrong figures** — *Issue: Incorrect QoQ revenue direction and mismatched EPS context*
  - `Q2 FY27 consolidated revenue ₹1,873.12 Cr, up 13.7% YoY and 31.3% QoQ`
  - `PAT ₹25.08 Cr, down 39.6% YoY and 75.3% QoQ`
  - `H1 FY27 consolidated PAT ₹127.96 Cr, down 31.9% YoY; EPS ₹1.98 vs ₹3.26 YoY`
  - `Standalone revenue ₹1,711.24 Cr, up 13.9% YoY; PAT ₹6.52 Cr, down 75.9% YoY`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (11 figures verified)

### Sun 08 Nov 2026 (1 of 1 filings with errors)

#### ANAWIL: Presentation (H1 FY27)
**PDF:** `data/tracker/filings/ANAWIL/20261108_presentation_ANAWIL_08112026131143_INVESTOR_PRESENTATION.pdf`  
- **A: gpt-4.1, as the dashboard shows now**: **1/16 wrong figures** — *Issue: Tower production stated as 108 units instead of 107 towers*
  - `H1 FY27 revenue ₹154.0 Cr, up 272% YoY; tower production rose 74% to 108 units, surpassing FY26 full-year revenue`
  - `EBITDA ₹36.1 Cr, margin 23.4% (down 108 bps YoY); PAT ₹14.4 Cr, up 539% YoY; EPS ₹6.7`
  - `Order book ₹395.6 Cr as of 2026-10-31, covering 320 towers; additional LOIs ₹44.1 Cr for 44 towers`
  - `FY27 guidance: revenue ₹450–500 Cr, PAT ₹55–60 Cr; execution targeted by Q1 FY28`
  - `Kutch capacity expansion and in-house kits manufacturing at Koppal to drive scale; promoter loan ₹21.68 Cr at 6% p.a. supports funding`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (13 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (16 figures verified)

### Sat 07 Nov 2026 (4 of 11 filings with errors)

#### VMARCIND: Presentation (Q2 FY27)
**PDF:** `data/companies/VMARCIND/filings/20261107_presentation_Ranjan_07112026123940_VIL.pdf`  
**Judge Evaluation:** S3 stood out by adding exports, capex and capacity expansion context, while S1 was hurt by a major cash-flow unit error.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (18 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/14 wrong figures** — *Issue: Operating cash flow misstated by 10x due to unit error*
  - `Q2 FY27 consolidated revenue ₹719.85 Cr, up 72.6% YoY and 29.6% QoQ; H1 FY27 revenue ₹1,275.36 Cr, up 84.4% YoY`
  - `EBITDA ₹87.89 Cr, up 77.5% YoY and 47.9% QoQ; EBITDA margin 12.2%, up 34 bps YoY`
  - `PAT ₹47.91 Cr, up 79.7% YoY and 68.0% QoQ; EPS ₹3.27 vs ₹1.82 YoY`
  - `H1 FY27 CFO was ₹(456.7) Cr due to working capital increase in inventory and receivables`
  - `Management revised FY27 revenue growth guidance upward to 60%+ from 40%+`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (18 figures verified)

#### BEWLTD: Results (H1 FY27)
**PDF:** `data/companies/BEWLTD-SM/filings/20261107_results_BEWENGINEERING_07112026143959_SignedIntimationReg30Financial_ResultsBEW.pdf`  
**Judge Evaluation:** S3 is the most precise and clearly scoped to standalone H1 FY27 figures, while S2 adds some unsupported interpretation and S1 contains a material comparison error.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (8 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/8 wrong figures** — *Issue: incorrect H1 FY26 PAT comparison figure*
  - `H1 FY27 standalone revenue ₹64.12 Cr, down 26.3% YoY; H1 FY26 revenue was ₹87.10 Cr`
  - `H1 FY27 standalone PAT ₹1.71 Cr, down 72.5% YoY; H1 FY26 PAT was ₹1.71 Cr`
  - `Standalone PBT for H1 FY27 was ₹2.34 Cr vs ₹8.23 Cr in H1 FY26`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (9 figures verified)

#### SHALBY: Transcript (Q2 FY27)
**PDF:** `data/companies/SHALBY/filings/20261107_transcript_SHALBYLTD_07112026172440_75ConcallTranscript.pdf`  
**Judge Evaluation:** S1 is the cleanest accurate investor-focused summary, S2 is similarly comprehensive but materially misstates MedTech EBITDA units, while S3 is thinner and includes an unsupported remark.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (11 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/20 wrong figures** — *Issue: states MedTech EBITDA as ₹3.6 Cr instead of ₹3.6 million*
  - `Q2 FY27 consolidated revenue ₹318 Cr, up 9.8% YoY; EBITDA ₹46.4 Cr, up 0.8% YoY with margin 14.6% vs 15.9%`
  - `Consolidated PAT ₹7.9 Cr, flat YoY; standalone PAT ₹23.5 Cr, up 18.7% YoY with margin 9.4% vs 8.6%`
  - `Gurugram hospital revenue ₹30 Cr, up 50% YoY; EBITDA positive for two consecutive quarters, targeting cash breakeven by Q4 FY27`
  - `MedTech EBITDA ₹3.6 Cr, double Q1; inventory days down 16% in H1 to 784 days; new supply chain benefits from Q4 FY27`
  - `FY27 capex guided at ~₹10 Cr per half-year; management targets double-digit revenue growth and higher EBITDA margins in H2`

#### QPOWER: Transcript (Q2 FY27)
**PDF:** `data/companies/QPOWER/filings/20261107_transcript_QPOWER1234_07112026175149_IntimationTranscriptOfEarningsConferenceCall07112026Sign.pdf`  
**Judge Evaluation:** S2 is the most complete on order book, QIP allocation and execution timelines, while S3 is the briefest and misses several operational and capital-allocation details.  
- **A: gpt-4.1, as the dashboard shows now**: **1/14 wrong figures** — *Issue: treats 25% margin guidance as EBITDA guidance*
  - `Q2 FY27 consolidated revenue was ₹285.45 Cr; PAT reached ₹63.33 Cr, up 80.1% YoY`
  - `Order book crossed ₹2,000 Cr (excluding Winwin Insulators); order inflow in Q2 was ₹350 Cr vs ₹770 Cr in Q1`
  - `EBITDA margin guidance remains at 25%; management targets 50% revenue growth for FY28`
  - `QIP of ₹700 Cr planned, with ₹175 Cr for debt repayment, ₹50–70 Cr for capacity, ₹300 Cr for working capital`
  - `New factories in India and Turkey operational; execution period for order book is 15–18 months`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (7 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/10 wrong figures** — *Issue: states 25% EBITDA margin target though filing discussed stable margins broadly, not explicit EBITDA target*
  - `Q2 FY27 consolidated revenue ₹285.45 Cr, up 14.6% YoY; PAT ₹63.33 Cr, up 80.1% YoY`
  - `Consolidated order book crossed ₹2,000 Cr, excluding Winwin Specialty Insulators`
  - `QIP of ₹700 Cr targeted for Nov 2026; ₹300 Cr for working capital, ₹175 Cr for debt/WS`
  - `FY28 revenue growth guided at 50%; stable EBITDA margin target 25%`
  - `New Sangli coil factory operational; Turkey PCS factory commenced manufacturing`

### Fri 06 Nov 2026 (33 of 49 filings with errors)

#### GODREJAGRO: Results (Q2 FY27)
**PDF:** `data/companies/GODREJAGRO/filings/20261106_results_GODREJAGRO_06112026112016_BSENSEOUTCOME06112026.pdf`  
**Judge Evaluation:** S3 is the most accurate on revenue and margins, while S1 heavily mixes standalone and consolidated numbers and gets multiple growth rates wrong.  
- **A: gpt-4.1, as the dashboard shows now**: **2/5 wrong figures** — *Issue: uses standalone PAT and wrong EPS for consolidated results*
  - `Q2 FY27 consolidated revenue ₹2,994.98 Cr, up 16.7% YoY and 4.9% QoQ; H1 FY27 revenue ₹5,850.20 Cr`
  - `PAT ₹128.31 Cr, up 52.2% YoY; EPS ₹6.99`
  - `Animal Nutrition and Vegetable Oil segments led growth; Crop Care posted a loss, Dairy segment in loss`
  - `Q2 FY27 results ahead of management's earlier targets for revenue growth and Animal Feed EBIT/ton`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **8/10 wrong figures** — *Issue: mixed up standalone and consolidated figures and growth rates*
  - `Q2 FY27 consolidated revenue ₹2,995.09 Cr, down 0.77% YoY and up 19.2% QoQ`
  - `Q2 FY27 consolidated PAT ₹128.31 Cr, down 43.4% YoY and up 52.5% QoQ`
  - `Q2 FY27 consolidated EPS ₹5.99 vs ₹4.81 YoY`
  - `Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27`
  - `Operating margin for Q2 FY27 was 9.48%, down from 10.32% YoY`
- **D: local qwen3.8:27b, one-shot**: **1/9 wrong figures** — *Issue: uses standalone PAT instead of consolidated PAT*
  - `Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ`
  - `PAT ₹128.3 Cr, up 52.4% YoY but down 15.4% QoQ; EPS ₹5.99 vs ₹4.81 YoY`
  - `Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ`
  - `Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable`

#### GODREJAGRO: Results (Q2 FY27)
**PDF:** `data/companies/GODREJAGRO/filings/20261106_results_GODREJAGRO_06112026112757_BSENSEOUTCOME06112026.pdf`  
**Judge Evaluation:** S1 is closest to the filing despite the PAT mistake, while S2 and S3 repeatedly mix up quarterly figures and margins from different periods.  
- **A: gpt-4.1, as the dashboard shows now**: **7/12 wrong figures** — *Issue: mixes Q1 and Q2 profitability and margin figures plus unsupported guidance claim*
  - `Q2 FY27 consolidated revenue ₹2,994.98 Cr, up 16.7% YoY and 4.9% QoQ; H1 FY27 revenue ₹5,850.20 Cr`
  - `PAT for Q2 FY27 at ₹128.31 Cr, up 52.2% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.06 Cr`
  - `EBITDA margin for Q2 FY27 at 8.41%, up 10 bps YoY; net profit margin at 4.49% vs 3.29% YoY`
  - `Animal Nutrition and Vegetable Oil segments led growth; Crop Care Business posted a loss in Q2 FY27`
  - `quarter ahead of management's earlier targets for growth and margin`
- **C1: local gemma4:26b-a4b, one-shot**: **7/11 wrong figures** — *Issue: most growth and margin figures are incorrect or mixed up*
  - `Q2 FY27 consolidated revenue ₹2,995.09 Cr, down 0.77% YoY and up 19.2% QoQ`
  - `Q2 FY27 consolidated PAT ₹128.31 Cr, down 43.4% YoY and up 52.5% QoQ`
  - `Q2 FY27 consolidated EPS ₹5.99 vs ₹4.81 YoY`
  - `Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27`
  - `Operating margin for Q2 FY27 was 9.48%, down from 10.32% YoY`
- **D: local qwen3.8:27b, one-shot**: **3/12 wrong figures** — *Issue: uses wrong consolidated PAT figure and growth rates*
  - `Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ`
  - `PAT ₹128.3 Cr, up 52.4% YoY but down 15.4% QoQ; EPS ₹5.99 vs ₹4.81 YoY`
  - `Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ`
  - `Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable`

#### GODREJAGRO: Press Release (Q2 FY27)
**PDF:** `data/companies/GODREJAGRO/filings/20261106_press_release_GODREJAGRO_06112026112828_BSENSEOUTCOME06112026.pdf`  
**Judge Evaluation:** S2 stays closest to the reported consolidated numbers, while S1 mixes standalone and consolidated metrics and S3 adds unsupported commentary.  
- **A: gpt-4.1, as the dashboard shows now**: **3/13 wrong figures** — *Issue: unsupported claim about results being ahead of management targets*
  - `Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 16.7% YoY and 5.0% QoQ; H1 FY27 revenue ₹5,850.2 Cr`
  - `PAT for Q2 FY27 at ₹128.3 Cr, up 52.3% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.1 Cr`
  - `Operating margin for Q2 FY27 at 6.67% (down 164 bps YoY); net profit margin 4.49% (up 120 bps YoY)`
  - `Astec LifeSciences rights issue participation noted`
  - `Q2 FY27 results ahead of management's earlier targets for growth and Animal Feed EBIT/ton; Astec LifeSciences breakeven not specifically confirmed`
- **C1: local gemma4:26b-a4b, one-shot**: **5/11 wrong figures** — *Issue: mixes standalone PAT/EPS with consolidated results and misstates margin*
  - `Q2 FY27 consolidated revenue ₹2,995.09 Cr, up 16.7% YoY and 4.9% QoQ`
  - `Consolidated EBITDA margin 7.52%, down 179 bps YoY; EBITDA ₹225.57 Cr`
  - `Consolidated PAT ₹132.59 Cr, up 56.1% YoY and 4.1% QoQ; EPS ₹6.89`
  - `Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27`
  - `Animal Nutrition remains largest segment with ₹1,386.83 Cr revenue in Q2 FY27`
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: incorrect QoQ PAT direction and change*
  - `Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ`
  - `PAT ₹128.3 Cr, up 52.4% YoY but down 19.7% QoQ; EPS ₹5.99 vs ₹4.81 YoY`
  - `Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ`
  - `Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable`

#### GODREJAGRO: Press Release (Q2 FY27)
**PDF:** `data/companies/GODREJAGRO/filings/20261106_press_release_GODREJAGRO_06112026112910_BSENSEOUTCOME06112026.pdf`  
**Judge Evaluation:** S3 is most decision-useful because it adds segment trends and margins despite basis errors, while S2 introduces unsupported guidance commentary not present in the filing.  
- **A: gpt-4.1, as the dashboard shows now**: **5/13 wrong figures** — *Issue: Adds unsupported claims about management targets and mixes PAT/EPS bases*
  - `Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 16.7% YoY and 5.0% QoQ; H1 FY27 revenue ₹5,850.2 Cr`
  - `PAT for Q2 FY27 at ₹128.3 Cr, up 52.3% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.1 Cr`
  - `Operating margin for Q2 FY27 at 6.67% (down 164 bps YoY); net profit margin 4.49% (up 120 bps YoY)`
  - `Astec LifeSciences rights issue participation noted`
  - `Q2 FY27 results ahead of management's earlier targets for growth and Animal Feed EBIT/ton; Astec LifeSciences breakeven not specifically confirmed`
- **C1: local gemma4:26b-a4b, one-shot**: **4/12 wrong figures** — *Issue: Uses standalone PAT and EPS while calling them consolidated*
  - `Q2 FY27 consolidated revenue ₹2,995.09 Cr, up 16.7% YoY and 4.9% QoQ`
  - `Consolidated EBITDA margin 7.52%, down 179 bps YoY; EBITDA ₹225.57 Cr`
  - `Consolidated PAT ₹132.59 Cr, up 56.1% YoY and 4.1% QoQ; EPS ₹6.89`
  - `Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27`
  - `Animal Nutrition remains largest segment with ₹1,386.83 Cr revenue in Q2 FY27`
- **D: local qwen3.8:27b, one-shot**: **4/12 wrong figures** — *Issue: Mixes consolidated PAT with EPS attributable basis*
  - `Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ`
  - `PAT ₹128.3 Cr, up 52.4% YoY but down 19.7% QoQ; EPS ₹5.99 vs ₹4.81 YoY`
  - `Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ`
  - `Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable`

#### SUPRIYA: Results (Q2 FY27)
**PDF:** `data/companies/SUPRIYA/filings/20261106_results_SUPRIYA_06112026125143_OutcomeofBM061126.pdf`  
**Judge Evaluation:** S3 is the most complete and numerically accurate, while S2 contains a material QoQ PAT error.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (9 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/7 wrong figures** — *Issue: incorrectly says PAT fell QoQ*
  - `Q2 FY27 standalone revenue ₹206.30 Cr, up 3.3% YoY and 8.8% QoQ`
  - `Q2 FY27 standalone PAT ₹29.25 Cr, down 42.1% YoY and 17.8% QoQ`
  - `Q2 FY27 standalone EPS ₹3.63 vs ₹6.27 in Q2 FY26`
  - `Material intended for export in Q1 FY27 was detained by Customs; released and exported on 2026-10-02`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (11 figures verified)

#### INFINIUM: Results (H1 FY27)
**PDF:** `data/companies/INFINIUM/filings/20261106_results_INFINIUM1_06112026132146_Outcome.pdf`  
**Judge Evaluation:** S2 is the most decision-useful because it adds the consolidation caveat and PBT context without misreporting PAT, while S1 materially overstates consolidated PAT.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/10 wrong figures** — *Issue: uses consolidated profit after tax before minority interest as PAT*
  - `H1 FY27 consolidated revenue ₹129.72 Cr, up 54.3% YoY; standalone revenue ₹112.01 Cr, up 54.3% YoY`
  - `Consolidated PAT ₹10.45 Cr, up 60.2% YoY; EPS ₹5.73 vs ₹3.59 a year ago`
  - `Standalone PAT ₹7.34 Cr, up 58.2% YoY; EPS ₹4.71 vs ₹2.98 a year ago`

#### SUPRIYA: Presentation (Q2 FY27)
**PDF:** `data/companies/SUPRIYA/filings/20261106_presentation_SUPRIYA_06112026132551_InvestorPresentation061126.pdf`  
**Judge Evaluation:** S1 covers most financial and operational details despite one EPS error, while S2 adds unsupported commentary and S3 omits most key metrics.  
- **A: gpt-4.1, as the dashboard shows now**: **1/14 wrong figures** — *Issue: Incorrect EPS figure*
  - `Q2 FY27 revenue ₹206.3 Cr, up 3.2% YoY and 8.7% QoQ; H1 FY27 revenue ₹396.0 Cr, up 14.8% YoY`
  - `EBITDA ₹45.4 Cr, margin 22.0% (down 1,435 bps YoY); PAT ₹29.2 Cr, down 42.0% YoY; EPS ₹5.04`
  - `Cost of goods sold up 27.5% YoY; other expenses up 35.6% YoY; depreciation up 42.5% YoY`
  - `Commercial manufacturing commenced at Ambernath facility; two new anesthetic liquid inhalation products launched`
  - `Management plans capacity expansion with new production block at Lote and new nasal line; regulatory filings and new product launches underway`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (2 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/14 wrong figures** — *Issue: Adds unsupported comments not in filing*
  - `Q2 FY27 consolidated revenue ₹2,063.0 Mn, up 3.2% YoY and 8.7% QoQ; H1 FY27 revenue ₹3,960.4 Mn, up 14.8% YoY`
  - `Q2 FY27 EBITDA ₹454.0 Mn, down 37.5% YoY; margin 22.0%, down 1,435 bps YoY due to higher COGS and other expenses`
  - `Q2 FY27 PAT ₹292.5 Mn, down 42.0% YoY; EPS ₹5.04 vs ₹6.30; H1 FY27 PAT ₹532.9 Mn, down 37.5% YoY`
  - `Ambernath facility commercial manufacturing commenced with exhibit batch orders; EU audit scheduled for November 2026`
  - `Ambernath EBITDA status unclear`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### ROSSTECH: Results (Q2 FY27)
**PDF:** `data/companies/ROSSTECH/filings/20261106_results_9886945009_06112026132534_BM_Outcome_SE.pdf`  
**Judge Evaluation:** S1 is the cleanest and most accurate, while S2 introduces a misleading margin-target interpretation and S3 has multiple incorrect growth calculations despite broader coverage.  
- **A: gpt-4.1, as the dashboard shows now**: **1/11 wrong figures** — *Issue: Incorrect claim that margin is ahead of earlier 17–22% target*
  - `Q2 FY27 consolidated revenue ₹185.70 Cr, up 48.4% YoY and 20.2% QoQ; standalone revenue ₹185.48 Cr`
  - `Q2 FY27 consolidated PAT ₹9.66 Cr, up 70.5% YoY; EPS ₹2.56 vs ₹1.50 YoY`
  - `Finance cost rose to ₹11.44 Cr (Q2 FY27) from ₹4.99 Cr YoY; inventories and receivables increased sharply`
  - `no mention of capex plans or execution period`
  - `Q2 FY27 is ahead of management's earlier targets for EBITDA margin normalization (17–22%) post-FAI conversion`
- **C1: local gemma4:26b-a4b, one-shot**: **4/15 wrong figures** — *Issue: Several growth-rate calculations are wrong*
  - `Q2 FY27 consolidated revenue ₹185.70 Cr, up 48.4% YoY and 19.9% QoQ`
  - `Consolidated PAT ₹9.66 Cr, up 69.1% YoY and 1.1% QoQ; EPS ₹2.56 vs ₹1.50 YoY`
  - `Standalone revenue ₹185.48 Cr, up 47.8% YoY and 19.9% QoQ; PAT ₹9.42 Cr, up 88.8% YoY`
  - `Management approved preferential issue of 25.73 lakh shares for ₹300.00 Cr`
- **D: local qwen3.8:27b, one-shot**: **1/13 wrong figures** — *Issue: Minor PAT QoQ growth miscalculation*
  - `Q2 FY27 consolidated revenue ₹185.7 Cr, up 48.4% YoY and 20.2% QoQ`
  - `PAT ₹9.7 Cr, up 70.4% YoY and 35.7% QoQ; EPS ₹2.56 vs ₹1.50 a year ago`
  - `Finance costs ₹11.4 Cr, up 129% YoY, driven by higher borrowings and lease liabilities`
  - `EBITDA margin not printed; OPM 13.8% vs 12.5% YoY, but no commitment status assessable`

#### KMEW: Results (Q2 FY27)
**PDF:** `data/companies/KMEW/filings/20261106_results_KMEW_06112026133015_Results-s.pdf`  
**Judge Evaluation:** S2 is the most complete because it adds cost-line detail and standalone context without major errors, while S3 contains incorrect growth calculations.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (18 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/9 wrong figures** — *Issue: incorrect YoY PAT growth figure*
  - `Q2 FY27 consolidated revenue ₹70.81 Cr, up 41.4% YoY; H1 FY27 revenue ₹186.22 Cr, up 89.8% YoY`
  - `Q2 FY27 consolidated PAT ₹21.53 Cr, up 116.5% YoY`
  - `Company completed a 5:1 stock split effective November 06, 2026; EPS adjusted retrospectively`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (12 figures verified)

#### ANAWIL: Results (H1 FY27)
**PDF:** `data/tracker/filings/ANAWIL/20261106_results_ANAWIL_06112026133339_Outcome_of_the_Board_Meeting_FINAL.pdf`  
**Judge Evaluation:** S1 is the most complete and accurate, while S3 introduces incorrect quarterly framing and unsupported QoQ comparisons.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (10 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (8 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/14 wrong figures** — *Issue: Incorrectly labels H1 revenue as Q2 revenue and gives unsupported QoQ growth*
  - `Standalone H1 FY27 revenue ₹154.0 Cr, up 272% YoY from ₹41.4 Cr; Q2 FY27 revenue ₹154.0 Cr, up 51% QoQ`
  - `Standalone H1 FY27 PAT ₹14.4 Cr, up 539% YoY; EPS ₹6.74 vs ₹1.21 a year ago`
  - `H1 FY27 finance costs ₹5.3 Cr vs ₹2.5 Cr YoY; depreciation ₹12.9 Cr vs ₹5.0 Cr YoY`
  - `IPO raised ₹142.7 Cr in Aug 2026; ₹115.0 Cr used to repay borrowings, reducing long-term debt to ₹27.0 Cr`

#### NUVAMA: Results (Q2 FY27)
**PDF:** `data/companies/NUVAMA/filings/20261106_results_NWML_06112026140112_SE_BMOutcome_30092026.pdf`  
**Judge Evaluation:** S1 is the least misleading despite some bad growth math, while S3 mixes up segment and consolidated metrics and materially misstates the one-time charge.  
- **A: gpt-4.1, as the dashboard shows now**: **6/15 wrong figures** — *Issue: claims one-time charge was ₹303 Cr instead of ₹16 Cr and repeats wrong profit metrics*
  - `Q2 FY27 consolidated revenue ₹1,366 Cr, up 20% YoY and flat QoQ; PAT ₹303.5 Cr, up 19% YoY; EPS ₹16.54`
  - `Operating profit after tax ₹319 Cr, up 1127% YoY; reported PAT includes one-time charge of ₹303 Cr for Venture Debt Fund pre-closure`
  - `Wealth Management Q2 revenue ₹1,366 Cr, up 20% YoY; PBT ₹410 Cr, up 21% YoY; client assets ₹3,71,129 Cr, up 16% YoY`
  - `PBT ₹410 Cr, up 21% YoY; Asset Services client assets ₹1,63,835 Cr, up 55% YoY`
  - `Management's earlier targets for Asset Services recovery and ROE normalization are on track; Q2 RoE ~29% and segment profits normalized`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **3/13 wrong figures** — *Issue: operating profit YoY wrongly stated as 1127.4%*
  - `Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹1,846.0 Cr, up 20.0% YoY`
  - `Operating profit after tax ₹319.0 Cr, up 1127.4% YoY; H1 FY27 operating profit ₹625.0 Cr, up 21.0% YoY`
  - `Consolidated PAT ₹304.0 Cr, up 19.0% YoY; H1 FY27 PAT ₹609.1 Cr, up 18.0% YoY`
  - `Client assets reached ₹5.5 trillion, up 25.0% YoY; Wealth Management PBT grew 21.0% YoY in Q2`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **4/13 wrong figures** — *Issue: multiple incorrect profit figures including absurd 1127% growth*
  - `Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹2,740.9 Cr, up 21.4% YoY`
  - `Q2 FY27 operating profit ₹319 Cr, up 1127% YoY; reported PAT ₹303.5 Cr, up 19.5% YoY, excluding ₹16 Cr one-time charge`
  - `Client assets reached ₹5.5 trillion, up 25% YoY; MPIS and ARR client assets up 27% YoY to nearly ₹1.1 trillion`
  - `Wealth Management PBT grew 21% YoY to ₹410 Cr; Asset Services and Capital Markets PBT grew 34% YoY to ₹259 Cr`
  - `RoE remained strong at ~29%; management cites structural shifts expanding addressable market as key tailwind`

#### NUVAMA: Press Release (Q2 FY27)
**PDF:** `data/companies/NUVAMA/filings/20261106_press_release_NWML_06112026140536_SE_BMOutcome_30092026.pdf`  
**Judge Evaluation:** S3 adds business context and tailwinds, while S1 and S2 contain more material mix-ups in segment profit and growth figures.  
- **A: gpt-4.1, as the dashboard shows now**: **4/13 wrong figures** — *Issue: claims operating PAT grew 1127% YoY*
  - `Q2 FY27 consolidated revenue ₹1,366 Cr, up 20% YoY; PAT ₹303.5 Cr, up 19% YoY; EPS ₹16.54`
  - `Operating PAT (ex-one-off) ₹319 Cr, up 1127% YoY; H1 PAT ₹609 Cr; Client assets reached ₹5.5 trillion, up 25% YoY`
  - `Wealth Management Q2 PBT ₹410 Cr, up 21% YoY; Asset Services & Capital Markets Q2 PBT ₹259 Cr, up 33% YoY`
  - `One-off charge of ₹16 Cr in Asset Management (Venture Debt Fund pre-closure) impacted reported PAT`
  - `ROE ~29% in Q2 FY27; Q2 results in line with management's earlier targets`
- **C1: local gemma4:26b-a4b, one-shot**: **3/12 wrong figures** — *Issue: mixes up Wealth Management PBT with total group PBT*
  - `Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹1,846.0 Cr, up 20.0% YoY`
  - `Q2 FY27 operating profit after tax ₹319.0 Cr, up 1127.4% YoY; reported PAT ₹304.0 Cr, up 19.0% YoY`
  - `Wealth Management PBT ₹410.3 Cr, up 21.0% YoY; Asset Services and Capital Markets PBT ₹259.0 Cr, up 33.0% YoY`
  - `Client assets reached ₹5.5 trillion, up 25.0% YoY; RoE remains strong at ~29%`
  - `Company announced acquisition of stakes in Nuvama Wealth Finance Limited and Nuvama Wealth and Investment Limited`
- **D: local qwen3.8:27b, one-shot**: **3/12 wrong figures** — *Issue: claims operating profit grew 1127% YoY*
  - `Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹2,740.9 Cr, up 21.4% YoY`
  - `Q2 FY27 operating profit ₹319 Cr, up 1127% YoY; reported PAT ₹303.5 Cr, up 19.5% YoY, excluding ₹16 Cr one-time charge`
  - `Client assets reached ₹5.5 trillion, up 25% YoY; MPIS and ARR client assets up 27% YoY to nearly ₹1.1 trillion`
  - `Wealth Management PBT grew 21% YoY to ₹410 Cr; Asset Services and Capital Markets PBT grew 34% YoY to ₹259 Cr`
  - `RoE remained strong at ~29%; management cites structural shifts expanding addressable market as key tailwind`

#### SUDARSCHEM: Results (Q2 FY27)
**PDF:** `data/tracker/filings/SUDARSCHEM/20261106_results_SUDARSCHEM_06112026140757_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
**Judge Evaluation:** S3 is the most complete and largely accurate, while S1 contains multiple material financial misstatements including EBITDA and PAT trend direction.  
- **A: gpt-4.1, as the dashboard shows now**: **1/13 wrong figures** — *Issue: YoY EBITDA margin expansion is overstated*
  - `Q2 FY27 consolidated revenue ₹2,742.6 cr, up 14.9% YoY and 3.8% QoQ; standalone revenue ₹777.2 cr, up 33.5% YoY`
  - `Consolidated EBITDA ₹267.1 cr, margin 9.7% (up 535 bps YoY); PAT ₹30.5 cr, up 58% YoY, EPS ₹3.5 (after exceptionals)`
  - `Exceptional items of ₹82.9 cr (subsidiary sale, German restructuring) impacted profit; net profit down QoQ due to these one-offs`
  - `Pigments segment contributed ₹2,695.1 cr revenue and ₹270.1 cr EBITDA; segment margin improved sharply YoY`
  - `main headwinds were restructuring costs and exceptional items`
- **C1: local gemma4:26b-a4b, one-shot**: **4/11 wrong figures** — *Issue: EBITDA and QoQ PAT direction are wrong*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY`
  - `Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ`
  - `Exceptional item of ₹82.9 Cr recorded in Q2 FY27; includes €7.58m disposal group expenses and €7.45cr restructuring costs`
  - `Acquired 15.89% stake in Sudarshan Colorants India Limited for ₹150.8 Cr; signed agreement to acquire Swiss manufacturing plant`
  - `Headwinds include restructuring costs from Heubach Group acquisition and German subsidiary employee restructuring`
- **D: local qwen3.8:27b, one-shot**: **3/12 wrong figures** — *Issue: exceptional expense and H1 PAT figures are wrong*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ`
  - `EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY but down 71.6% QoQ`
  - `PAT hit by ₹30.5 Cr exceptional expense from German restructuring and VP4 Frankfurt disposal`
  - `H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY`
  - `no prior commitments to assess`

#### SUDARSCHEM: Press Release (Q2 FY27)
**PDF:** `data/tracker/filings/SUDARSCHEM/20261106_press_release_SUDARSCHEM_06112026141622_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
**Judge Evaluation:** S3 is the most complete and numerically accurate, while S1 and especially S2 contain major profitability and exceptional-item errors.  
- **A: gpt-4.1, as the dashboard shows now**: **1/14 wrong figures** — *Issue: margin expansion figure is overstated*
  - `Q2 FY27 consolidated revenue rose 14.9% YoY to ₹2,742.6 Cr; QoQ growth was 3.8%`
  - `EBITDA doubled YoY to ₹267.1 Cr; margin expanded 490 bps to 9.7%`
  - `PAT after exceptional items was ₹30.5 Cr, up 58% YoY; EPS at ₹3.5 (vs ₹1.5 YoY)`
  - `Exceptional items of ₹82.9 Cr included disposal group sale and German restructuring costs`
  - `Acquisition of 15.89% in Sudarshan Colorants India for ₹150.8 Cr; sale of VP4 Frankfurt for EUR 75.8 mn`
- **C1: local gemma4:26b-a4b, one-shot**: **2/11 wrong figures** — *Issue: calls PBT as EBITDA and claims PAT grew QoQ despite a sharp decline*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY`
  - `Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ`
  - `Exceptional items of ₹82.9 Cr impacted results, including restructuring and disposal costs`
  - `Acquired global pigment business operations of Heubach Group; completed acquisition of 15.89% stake in Sudarshan Colorants India Limited`
  - `Management noted restructuring costs of ₹46.4 Cr for H1 FY27 related to Heubach acquisition`
- **D: local qwen3.8:27b, one-shot**: **3/13 wrong figures** — *Issue: multiple key profit and exceptional-item figures are incorrect*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ`
  - `EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY`
  - `PAT impacted by ₹30.5 Cr exceptional expense from German restructuring and VP4 disposal`
  - `H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY`

#### VMARCIND: Results (Q2 FY27)
**PDF:** `data/companies/VMARCIND/filings/20261106_results_Ranjan_06112026141703_VIL_.pdf`  
**Judge Evaluation:** S2 is the most complete and accurate with operational drivers and capex details, while S1 is hurt by incorrect growth math and a stray unsupported line.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/17 wrong figures** — *Issue: wrong QoQ PAT growth and unsupported placeholder line*
  - `Q2 FY27 consolidated revenue ₹719.85 Cr, up 72.6% YoY and 29.6% QoQ; H1 FY27 revenue ₹1,275.36 Cr, up 84.4% YoY`
  - `EBITDA margin 12.2%, up 30 bps YoY`
  - `Consolidated PAT ₹47.91 Cr, up 79.7% YoY and 43.4% QoQ; EPS ₹3.27 vs ₹1.82 YoY`
  - `Management revised FY27 revenue growth guidance upward to 60%+ from 40%+; maintains 11-12% EBITDA margin target`
  - `Installed capacity reached 260,000 km as of 30 Sep 2026`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (19 figures verified)

#### SUDARSCHEM: Press Release (Q2 FY27)
**PDF:** `data/tracker/filings/SUDARSCHEM/20261106_press_release_SUDARSCHEM_06112026141937_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
**Judge Evaluation:** S2 best captures the consolidated quarter with mostly correct figures and key exceptional items, while S1 and especially S3 contain material metric mix-ups and incorrect profitability trends.  
- **A: gpt-4.1, as the dashboard shows now**: **1/12 wrong figures** — *Issue: margin expansion figure overstated*
  - `Q2 FY27 consolidated revenue rose 14.9% YoY to ₹2,742.6 Cr; QoQ growth was 3.8%`
  - `EBITDA doubled YoY to ₹267.1 Cr; margin expanded 490 bps to 9.7%`
  - `PAT after exceptional items was ₹30.5 Cr, up 58% YoY; EPS at ₹3.5 (vs ₹1.5 YoY)`
  - `Exceptional items of ₹82.9 Cr included disposal group sale and German restructuring costs`
  - `Acquisition of 15.89% in Sudarshan Colorants India for ₹150.8 Cr; sale of VP4 Frankfurt for EUR 75.8 mn`
- **C1: local gemma4:26b-a4b, one-shot**: **3/10 wrong figures** — *Issue: reports PBT as EBITDA and incorrect QoQ PAT trend*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY`
  - `Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ`
  - `Exceptional items of ₹82.9 Cr impacted results, including restructuring and disposal costs`
  - `Acquired global pigment business operations of Heubach Group; completed acquisition of 15.89% stake in Sudarshan Colorants India Limited`
  - `Management noted restructuring costs of ₹46.4 Cr for H1 FY27 related to Heubach acquisition`
- **D: local qwen3.8:27b, one-shot**: **3/12 wrong figures** — *Issue: misstates exceptional impact and H1 PAT*
  - `Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ`
  - `EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY`
  - `PAT impacted by ₹30.5 Cr exceptional expense from German restructuring and VP4 disposal`
  - `H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY`

#### ROSSTECH: Presentation (Q2 FY27)
**PDF:** `data/companies/ROSSTECH/filings/20261106_presentation_9886945009_06112026143338_Investor_Presentation_SE.pdf`  
**Judge Evaluation:** S1 was the cleanest and most accurate, S2 was more comprehensive but introduced factual errors, while S3 added an unsupported claim and omitted more context.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (15 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/22 wrong figures** — *Issue: states H1 revenue was 60% of FY26 revenue instead of 70% and mixes inventory months as days*
  - `Q2 FY27 standalone revenue ₹185.5 Cr, up 48% YoY and 20% QoQ; EBITDA ₹29.0 Cr, margin 15.3% (+330 bps YoY)`
  - `PAT ₹9.4 Cr, up 88% YoY; EPS ₹2.50 vs ₹1.33 a year ago; PBT ₹12.7 Cr, first double-digit quarter`
  - `H1 FY27 revenue ₹340.2 Cr (+60% YoY), 60% of FY26 full-year ₹485.2 Cr; EBITDA margin 15.3% vs 12.0%`
  - `Order book ₹900 Cr as of 30 Sep 2026; Q2 order inflow ~₹190 Cr; H1 orders ~₹430 Cr; bid pipeline ~₹1,350 Cr`
  - `₹300 Cr capital raise via preferential allotment; new semiconductor OEM onboarded; inventory days cut to 6.67`

#### WSTCSTPAPR: Results (Q2 FY27)
**PDF:** `data/companies/WSTCSTPAPR/filings/20261106_results_WSTCSTPAPR_06112026144025_ResultsSeptemberTwentySix.pdf`  
**Judge Evaluation:** S3 was the most numerically accurate, S1 had one major QoQ PAT direction error, and S2 contained multiple incorrect growth and EPS figures.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (12 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **4/11 wrong figures** — *Issue: Several growth rates and EPS comparison are incorrect*
  - `Q2 FY27 consolidated revenue ₹1,276.77 Cr, up 22.2% YoY; H1 FY27 revenue ₹2,328.03 Cr, up 16.9% YoY`
  - `Consolidated PAT ₹111.94 Cr, up 157.3% YoY; EPS ₹16.77 vs ₹6.82 YoY`
  - `Board approved ₹290 Cr capacity expansion for Optical Fiber and Optical Fiber Cable to be completed by Q3 FY29`
  - `Subsidiary Andhra Paper Limited (APL) impacted by 12-day planned outage and ₹21.02 Cr environmental compensation order`
  - `Tailwinds include rising demand from hyperscale data centers, AI infrastructure, and telecom network expansion`
- **D: local qwen3.8:27b, one-shot**: **1/13 wrong figures** — *Issue: Claims QoQ PAT increased when it actually fell*
  - `Q2 FY27 consolidated revenue ₹1,276.77 Cr, up 22.4% YoY and 21.4% QoQ; H1 FY27 revenue ₹2,328.03 Cr, up 16.5% YoY`
  - `Consolidated PAT ₹111.94 Cr, up 167.1% YoY and 21.1% QoQ; EPS ₹16.77 vs ₹2.65 YoY`
  - `Board approved ₹290 Cr capex to double Optical Fiber/Cable capacity by Q3 FY29, targeting AI/telecom demand`
  - `Andhra Paper subsidiary incurred ₹21.02 Cr environmental compensation, currently under appeal at National Green Tribunal`

#### SUDARSCHEM: Presentation (Q2 FY27)
**PDF:** `data/tracker/filings/SUDARSCHEM/20261106_presentation_SUDARSCHEM_06112026145332_SUDARSHANInvestorPresentationSept2026SIGNED.pdf`  
**Judge Evaluation:** S1 is the most decision-useful because it combines accurate financials with guidance and operational headwinds, while S2 loses points for an incorrect QoQ figure.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/12 wrong figures** — *Issue: incorrect QoQ revenue growth*
  - `Q2 FY27 consolidated revenue ₹2,743.0 Cr, up 14.9% YoY and 4.3% QoQ`
  - `Reported EBITDA ₹261.0 Cr, up 125.4% YoY; Business EBITDA margin 8.7%, up 470 bps YoY`
  - `Consolidated PBT (excl; RPS impact) ₹148.0 Cr, up 875.8% YoY`
  - `H1 FY27 revenue ₹5,385.0 Cr, up 10.0% YoY; H1 FY27 reported EBITDA ₹527.0 Cr, up 87.1% YoY`
  - `Management cautiously navigating soft demand in US/Europe; expects demand uptake towards Q4 FY27`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (18 figures verified)

#### HMAAGRO: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/HMAAGRO/20261106_transcript_HMA_06112026160255_TranscriptofEarningCallofHMAAgroQ2andH1FY202526.pdf`  
**Judge Evaluation:** S1 is the most balanced and accurate, while S3 introduces multiple basis and growth-rate errors despite covering similar points.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (8 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (0 figures verified)
- **D: local qwen3.8:27b, one-shot**: **4/10 wrong figures** — *Issue: mixes up standalone and consolidated figures and includes incorrect H1 growth metrics*
  - `Q2 FY27 standalone sales ₹2,779.5 Cr, up 28.7% YoY; OPM 4.3%, PAT ₹104.2 Cr, EPS ₹2.08`
  - `H1 FY27 standalone sales ₹4,889.8 Cr, up 33.6% YoY; OPM 2.4%, PAT ₹154.9 Cr`
  - `Management cites Southeast Asia, South Africa, and GCC as key growth markets`
  - `Current capacity utilization at 65-70%, leaving headroom for volume scaling without major capex`
  - `No new capex planned; only working capital needed for incremental orders`

#### TECHD: Results (H1 FY27)
**PDF:** `data/tracker/filings/TECHD/20261106_results_TECHDEFENCE_06112026160201_outcome_TECHD_06112026_final_signed.pdf`  
**Judge Evaluation:** S1 is the most complete and numerically accurate, while S2 contains a wrong growth figure and S3 adds an unsupported statement.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/7 wrong figures** — *Issue: incorrect YoY revenue growth*
  - `H1 FY27 consolidated revenue ₹39.05 Cr, up 118.6% YoY; H1 FY27 PAT ₹9.67 Cr, up 51.8% YoY`
  - `H1 FY27 consolidated EBITDA not explicitly stated; standalone H1 FY27 PBT ₹12.64 Cr`
  - `Company incorporated four subsidiaries in H1 FY27 across India, Canada, and Mauritius`
  - `IPO proceeds of ₹38.99 Cr utilized ₹13.61 Cr as of 30 Sep 2026, with ₹25.38 Cr remaining unutilized`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (9 figures verified)

#### TECHD: Press Release (H1 FY27)
**PDF:** `data/tracker/filings/TECHD/20261106_press_release_TECHDEFENCE_06112026165032_TechD_H1FY27_Press_Release_Version3-signed.pdf`  
**Judge Evaluation:** S3 is the most complete and decision-useful because it separates standalone and consolidated figures, while S1 has the weakest clarity due to repeatedly mixing bases for YoY comparisons.  
- **A: gpt-4.1, as the dashboard shows now**: **3/10 wrong figures** — *Issue: uses unsupported YoY growth rates for consolidated numbers*
  - `H1 FY27 consolidated revenue ₹39.05 Cr, up 114% YoY; standalone revenue ₹38.90 Cr`
  - `PAT grew 51% YoY to ₹9.67 Cr (consolidated); EBITDA up 46% YoY to ₹13.21 Cr`
  - `Order book crossed ₹75 Cr as of November 2026; ₹38 Cr executed`
  - `TechD One platform adoption rising; 60,000 sq ft Cyber Valley campus near launch`
  - `Management says full-year tracking ahead of plan and on course to meet guidance`
- **C1: local gemma4:26b-a4b, one-shot**: **6/11 wrong figures** — *Issue: mixes consolidated FY27 figures with standalone YoY base figures*
  - `H1 FY27 consolidated revenue ₹39.05 Cr, up 114.0% YoY; H1 FY26 revenue was ₹18.18 Cr`
  - `H1 FY27 consolidated PAT ₹9.67 Cr, up 51.0% YoY; H1 FY26 PAT was ₹6.37 Cr`
  - `H1 FY27 consolidated EBITDA ₹13.21 Cr, up 46.0% YoY; H1 FY26 EBITDA was ₹8.99 Cr`
  - `Order book exceeds ₹75.0 Cr as of 2026-09-30; TechD One platform gaining enterprise traction`
  - `Management tracking ahead of plan to meet earlier guidance; Cyber Valley campus nearing completion`
- **D: local qwen3.8:27b, one-shot**: **3/16 wrong figures** — *Issue: attributes YoY growth rates to consolidated metrics despite filing only giving standalone comparisons*
  - `H1 FY27 consolidated revenue ₹39.05 Cr, up 114% YoY; standalone revenue ₹38.90 Cr, up 114% YoY`
  - `Consolidated EBITDA ₹13.21 Cr, up 46% YoY; standalone EBITDA ₹13.12 Cr, up 45.9% YoY`
  - `Consolidated PAT ₹9.67 Cr, up 51% YoY; standalone PAT ₹9.60 Cr, up 50.8% YoY; EPS ₹12.84`
  - `Order book exceeds ₹75 Cr as of Nov 2026, with ₹38 Cr already executed; Cyber Valley campus nearing launch`
  - `Management tracks ahead of plan for FY27`

#### DENTALKART: Results (Q2 FY27)
**PDF:** `data/companies/DENTALKART-SM/filings/20261106_results_VASADENTICITY_06112026181338_Outcome_of_Board_Meeting_Final.pdf`  
**Judge Evaluation:** S1 is largely accurate and decision-useful, while S2 has mixed-up EPS data and S3 contains multiple major numerical errors.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (9 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **4/5 wrong figures** — *Issue: revenue and expense figures are materially wrong*
  - `Q2 FY27 consolidated revenue ₹145.42 Cr, up 11.1% YoY and 7.5% QoQ`
  - `Q2 FY27 consolidated EBITDA not explicitly stated; total expenses ₹144.86 Cr`
  - `Management's earlier targets for EBITDA margin recovery to mid-teens and inventory days <100 days by FY27 remain relevant`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **2/7 wrong figures** — *Issue: EPS comparison is reversed/wrong*
  - `H1 FY27 revenue ₹170.24 Cr, up 27.2% YoY`
  - `EPS ₹2.36 vs ₹2.97 YoY`
  - `H1 FY27 EPS ₹5.33 vs ₹4.49 YoY`
  - `consolidated figures include one subsidiary with ₹0.51 Cr revenue`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### ARIS: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/ARIS/20261106_transcript_ARISINFRA2024_06112026183639_Earning.pdf`  
**Judge Evaluation:** S1 is the most decision-useful because it combines quarterly financial performance with operational and FY30 guidance details, while S2 and S3 focus mainly on operational updates and long-term targets.  
- **A: gpt-4.1, as the dashboard shows now**: **1/15 wrong figures** — *Issue: EBITDA margin expansion stated as 110 bps instead of about 210 bps*
  - `Q2 FY27 consolidated revenue ₹307.7 Cr, up 27.6% YoY and 5.8% QoQ; EBITDA margin 11.6%, up 110 bps YoY`
  - `PAT ₹20.8 Cr, up 45.3% YoY; EPS ₹2.53, up 26.5% YoY; business ahead of management's earlier targets for margin and profit`
  - `Contract manufacturing revenue in H1 FY27 ₹329 Cr, up 72% YoY; segment contributed 55% of total revenue`
  - `Partner manufacturing capacity expanded from 9.1 mn MT to 11.7 mn MT; DaaS GDV under execution grew to ₹2,750 Cr, 15 active projects`
  - `FY30 guidance: revenue CAGR 29%, EBITDA margin 12-13%, contract manufacturing to reach ₹2,000 Cr, DaaS revenue 10% of ₹3,000 Cr target`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (10 figures verified)

#### BLUSPRING: Results (Q2 FY27)
**PDF:** `data/tracker/filings/BLUSPRING/20261106_results_BLUSPRING_06112026185157_Outcome_Final.pdf`  
**Judge Evaluation:** S1 stays closest to the filing with only one material comparison error, while S2 and S3 contain multiple unit, period, and growth-calculation mistakes.  
- **A: gpt-4.1, as the dashboard shows now**: **1/10 wrong figures** — *Issue: calls prior-year PAT a loss instead of a profit*
  - `Q2 FY27 consolidated revenue ₹1,271.7 Cr, up 48.3% YoY and 34.0% QoQ; segment growth led by Smart Infra, Energy & Engineering and Facility Management`
  - `PAT ₹12.7 Cr vs ₹3.5 Cr YoY loss; EPS ₹0.93 vs ₹0.35 YoY; margin improvement from prior quarters`
  - `Acquisitions: LSG India (₹159.9 Cr, Aug 2026) and STEAG India (₹180.3 Cr, May 2026) consolidated, boosting segment revenues`
  - `no major exceptional items in Q2 FY27`
- **C1: local gemma4:26b-a4b, one-shot**: **4/8 wrong figures** — *Issue: revenue understated by 10x*
  - `Q2 FY27 consolidated revenue ₹127.17 Cr, up 48.2% YoY and 34.1% QoQ`
  - `Q2 FY27 consolidated PAT ₹12.73 Cr, up 263.1% YoY and 100.0% QoQ`
  - `Acquisitions of SESI and LSG India completed in Q1 and Q2 FY27 respectively`
  - `Labour code implementation recognized ₹23.06 Cr incremental expense in FY26`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **4/11 wrong figures** — *Issue: PAT and EPS compare against the wrong period and wrong units*
  - `Q2 FY27 consolidated revenue ₹1,271.72 Cr, up 48.1% YoY and 33.9% QoQ; H1 FY27 revenue ₹2,221.01 Cr, up 34.2% YoY`
  - `Q2 FY27 consolidated PAT ₹127.25 Cr vs loss of ₹15.81 Cr YoY; EPS ₹0.93 vs ₹(0.03) YoY`
  - `segment profit ₹488.83 Cr`
  - `Acquired LSG Sky Chefs (India) on 6 Aug 2026 for ₹159.88 Cr; STEAG acquired in Q1 FY27 for ₹180.30 Cr`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### BLUSPRING: Press Release (Q2 FY27)
**PDF:** `data/tracker/filings/BLUSPRING/20261106_press_release_BLUSPRING_06112026190533_PR.pdf`  
**Judge Evaluation:** S3 is the most complete and balanced with segment, contract and foundit loss details, while S1 is hurt by an incorrect interpretation of the EBITDA margin target.  
- **A: gpt-4.1, as the dashboard shows now**: **1/20 wrong figures** — *Issue: Claims results are ahead of the 6% EBITDA margin target even though margin is only 5.4%*
  - `Q2 FY27 revenue ₹1,250 Cr, up 49% YoY and 34% QoQ, consolidated, excluding foundit`
  - `EBITDA ₹67 Cr, up 130% YoY and 90% QoQ; margin 5.4%, up 188 bps YoY`
  - `PAT ₹32 Cr, up 95% YoY and 96% QoQ; EPS ₹2.1, up 88% YoY and 92% QoQ`
  - `Smart Infra, Energy & Engineering segment revenue ₹449 Cr, up 189% YoY; 16 new contracts, ACV ₹641 Cr`
  - `Quarter ahead of management's earlier EBITDA margin target; margin at 5.4% vs 6% target by FY30`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (15 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (20 figures verified)

#### BLUSPRING: Presentation (Q2 FY27)
**PDF:** `data/tracker/filings/BLUSPRING/20261106_presentation_BLUSPRING_06112026191239_IP.pdf`  
**Judge Evaluation:** S3 is the most complete and decision-useful with both consolidated and ex-foundit metrics plus guidance, while S1 loses accuracy by mislabeling an actual margin as a target.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (15 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/14 wrong figures** — *Issue: calls 4.7% EBITDA margin a management target though it is an H1 FY27 actual*
  - `Q2 FY27 consolidated revenue ₹1,272.0 Cr, up 48.0% YoY; H1 FY27 revenue ₹2,221.0 Cr, up 34.0% YoY`
  - `Q2 FY27 EBITDA ₹54.0 Cr, up 210.0% YoY; EBITDA margin 4.2%, up 220 bps YoY`
  - `Consolidated PAT ₹13.0 Cr, up 250.0% YoY; EPS ₹0.9 vs ₹0.2 YoY`
  - `Smart Infra, Energy & Engineering segment grew 189% YoY in Q2 FY27, contributing ₹449 Cr`
  - `Management targeting FY27 revenue of ₹4,700 Cr+ and EBITDA margin of 4.7% (H1 FY27 actual)`
- **D: local qwen3.8:27b, one-shot**: **1/18 wrong figures** — *Issue: incorrectly links LSG acquisition to Smart Infra segment growth*
  - `Q2 FY27 consolidated revenue ₹1,272 Cr, up 48% YoY and 34% QoQ; H1 FY27 revenue ₹2,221 Cr, up 34% YoY`
  - `Consolidated EBITDA ₹54 Cr, margin 4.2% (up 220 bps YoY); PAT ₹13 Cr, up 250% YoY; EPS ₹0.9`
  - `Ex-foundit Q2 revenue ₹1,250 Cr, EBITDA margin 5.4% (up 188 bps YoY); PAT ₹32 Cr, up 95% YoY`
  - `FY27 revenue guidance ₹4,700 Cr+; FY30 EBITDA margin target 6% (ex-foundit) remains on track`
  - `Smart Infra, Energy & Engineering revenue ₹449 Cr, up 189% YoY, driven by STEAG and LSG acquisitions`

#### TBI: Results (H1 FY27)
**PDF:** `data/companies/TBI-SM/filings/20261106_results_TBICORN_06112026193325_Outcome_NSE.pdf`  
**Judge Evaluation:** S3 is most useful because it adds expense and finance-cost context, while S1 and S2 focus mainly on revenue, PAT and IPO utilization.  
- **A: gpt-4.1, as the dashboard shows now**: **1/8 wrong figures** — *Issue: wrong PAT YoY growth*
  - `Consolidated revenue for H1 FY27 was ₹196.46 Cr, up 43.7% YoY from ₹136.70 Cr in H1 FY26`
  - `PAT for H1 FY27 rose 13.1% YoY to ₹11.70 Cr from ₹10.25 Cr; consolidated basis`
  - `Expenses increased to ₹181.34 Cr in H1 FY27 from ₹123.59 Cr in H1 FY26; finance cost at ₹4.62 Cr`
  - `No segment reporting; company completed IPO in June 2024 and fully utilized ₹44.94 Cr proceeds`
- **C1: local gemma4:26b-a4b, one-shot**: **1/10 wrong figures** — *Issue: incorrect standalone PAT growth*
  - `H1 FY27 consolidated revenue ₹196.46 Cr, up 43.7% YoY`
  - `H1 FY27 consolidated PAT ₹11.70 Cr, up 14.1% YoY`
  - `Standalone H1 FY27 revenue ₹165.17 Cr, up 20.8% YoY; PAT ₹11.59 Cr, up 13.5% YoY`
  - `IPO proceeds of ₹44.94 Cr fully utilized for expansion, working capital, and corporate purposes`
- **D: local qwen3.8:27b, one-shot**: **1/9 wrong figures** — *Issue: misses expenses or margin trends*
  - `H1 FY27 consolidated revenue ₹196.46 Cr, up 43.7% YoY; standalone revenue ₹165.17 Cr, up 21.0% YoY`
  - `Consolidated PAT ₹11.70 Cr, up 14.2% YoY; standalone PAT ₹11.59 Cr, up 13.1% YoY`
  - `All ₹44.94 Cr IPO proceeds fully utilized for expansion and working capital as of 30 Sep 2026`

#### BCONCEPTS: Presentation (Q2 FY27)
**PDF:** `data/companies/BCONCEPTS/filings/20261106_presentation_BCONCEPTS_06112026194704_InvestorpresentationFY27Q2.pdf`  
**Judge Evaluation:** S3 is the most complete and numerically precise, while S2 contains material factual errors on profit direction and H1 revenue units.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/10 wrong figures** — *Issue: claims net profit increased YoY when it fell*
  - `Q2 FY27 standalone revenue ₹96.21 Cr, down 1.4% YoY; H1 FY27 revenue ₹1,757.7 Cr`
  - `EBITDA ₹10.49 Cr, margin 10.91% vs 11.61% in Q2 FY26; PBT ₹1.35 Cr vs ₹2.64 Cr YoY`
  - `Net profit ₹1.00 Cr, up from ₹2.34 Cr in Q2 FY26; EPS ₹0.80 vs ₹1.88 YoY`
  - `H1 FY27 cash flow from operations turned positive at ₹1.12 Cr for the first time since Sep-24`
  - `Focus remains on monetizing new brands and scaling sales across premium international licenses`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (13 figures verified)

#### RAIN: Results (Q3 FY27)
**PDF:** `data/companies/RAIN/filings/20261106_results_RAIN_06112026200520_OutcomeOfBoardMeeting.pdf`  
**Judge Evaluation:** S2 is the most complete and balanced with both financials and risk disclosure, while S3 misstates the quarter and several figures.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (11 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **6/9 wrong figures** — *Issue: wrong quarter and unit mix-ups*
  - `Q2 FY27 consolidated revenue ₹5,485.90 Cr, up 23.8% YoY and 23.1% QoQ`
  - `Q2 FY27 consolidated PAT ₹2,432.82 Cr, up 87.3% YoY and 29.1% QoQ`
  - `Consolidated EPS ₹6.26 vs ₹3.15 a year ago`
  - `Segment results: Carbon ₹7,331.14 Cr and Advanced Materials ₹1,323.15 Cr for Q2 FY27`
  - `Geopolitical uncertainty and regulatory/sanction uncertainties in Cyprus affecting Severtar Holding Limited`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (10 figures verified)

#### KILITCH: Results (Q2 FY27)
**PDF:** `data/companies/KILITCH/filings/20261106_results_KILITCH_06112026204731_FinancialResults30092026.pdf`  
**Judge Evaluation:** S1 stays closest to the filing with clean figures and key red-flag context, while S2 mixes profit bases and S3 adds unsupported interpretation.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (12 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (13 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/13 wrong figures** — *Issue: Mixes attributable profit with consolidated PAT and EPS basis*
  - `Q2 FY27 consolidated revenue ₹50.22 Cr, up 2.6% YoY and 11.7% QoQ; H1 FY27 revenue ₹95.09 Cr, up 3.3% YoY`
  - `Consolidated PAT ₹2.23 Cr, down 72.6% YoY and 23.5% QoQ; EPS ₹0.64 vs ₹2.49 YoY`
  - `H1 FY27 net cash flow from operating activities ₹1.38 Cr vs negative ₹6.62 Cr in H1 FY26`
  - `Board approved divestment of Ethiopia subsidiary KEB to HarmeeCare for USD 14.00 million, including debt settlement`

#### RAIN: Results (Q3 FY27)
**PDF:** `data/companies/RAIN/filings/20261106_results_RAIN_06112026205930_Earnings_PresentationQ3_2026.pdf`  
**Judge Evaluation:** S1 is the most complete and mostly accurate, S3 is concise but omits key financials, while S2 includes several incorrect figures that reduce reliability.  
- **A: gpt-4.1, as the dashboard shows now**: **3/16 wrong figures** — *Issue: Multiple incorrect QoQ and capex figures*
  - `Q3 FY27 consolidated revenue ₹5,485.9 Cr, up 23% YoY and flat QoQ; adjusted EBITDA ₹856.6 Cr, margin 15.6%, up 110 bps YoY, down 360 bps QoQ`
  - `Adjusted PAT ₹203.5 Cr, EPS ₹6.05; PAT up 77% YoY, down 29% QoQ; Finance costs ₹266.2 Cr, depreciation ₹254.1 Cr`
  - `Carbon segment revenue up 22% YoY, Advanced Materials up 28% YoY, Cement up 12% YoY; cement EBITDA declined due to higher energy and freight costs`
  - `capex ₹404 Cr in 9M FY27; Telangana cement expansion on hold until pricing improves`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (3 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/15 wrong figures** — *Issue: Incorrect QoQ revenue growth*
  - `Q3 FY27 consolidated revenue ₹5,485.9 Cr, up 22.6% YoY and 5.5% QoQ; 9M FY27 revenue ₹16,945.8 Cr`
  - `Adjusted EBITDA ₹856.6 Cr, up 32.2% YoY; margin 15.6%, up 110 bps YoY but down 360 bps QoQ`
  - `Adjusted PAT ₹203.5 Cr, up 77.1% YoY; Adjusted EPS ₹6.05 vs ₹3.42 YoY`
  - `9M FY27 operating cash flow ₹1,492.7 Cr, up 55.5% YoY from ₹959.7 Cr`
  - `Telangana cement expansion on hold; management plans to evaluate refinancing of High Yield Bonds around March 2027`

#### RAIN: Results (Q3 FY27)
**PDF:** `data/companies/RAIN/filings/20261106_results_RAIN_06112026211103_Management_Presentation.pdf`  
**Judge Evaluation:** S2 is the most decision-useful and balanced despite one period error, while S3 mixes metrics and contains more materially confusing figures.  
- **A: gpt-4.1, as the dashboard shows now**: **1/10 wrong figures** — *Issue: Claims revenue was flat QoQ and includes an unsupported placeholder line*
  - `Q3 FY27 consolidated revenue ₹5,424 Cr, up 22% YoY and flat QoQ; driven by higher sales prices, partly offset by lower volumes`
  - `Adjusted EBITDA ₹857 Cr, up 32% YoY; margin 15.8%, up 40 bps QoQ, supported by lower-cost inventory and cost control`
  - `PAT ₹204 Cr, up 77% YoY; EPS ₹6.05; Cement segment EBITDA loss ₹11 Cr due to elevated energy and freight costs`
  - `cement expansion in Telangana deferred until pricing improves`
  - `Headwinds: high energy, logistics, and raw material costs from geopolitical conflicts; tailwinds: flexible logistics, cost management, and currency appreciation`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **2/13 wrong figures** — *Issue: Mixes consolidated revenue with revenue-from-operations and misstates Carbon EBITDA value*
  - `Q3 FY27 consolidated revenue ₹5,486.0 Cr, up 23.0% YoY`
  - `Adjusted EBITDA ₹857.0 Cr, up 32.0% YoY; Adjusted PAT ₹204.0 Cr, up 77.0% YoY; EPS ₹6.05`
  - `Carbon segment revenue ₹3,979.0 Cr (+21.8% YoY) and EBITDA ₹203.0 Cr (+38% YoY); Advanced Materials revenue ₹1,136.0 Cr (+27.5% YoY)`
  - `Cement segment EBITDA loss of ₹0.11 billion due to high energy and transport costs; expansion project in Telangana deferred`
  - `Geopolitical conflicts in Middle East and Ukraine, high energy/logistics costs, and volatile commodity prices remain key headwinds`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: Operating cash flow period incorrectly labelled as H1 FY27*
  - `Q3 FY27 consolidated revenue ₹5,424.0 Cr, up 22.0% YoY; Adjusted EBITDA ₹857.0 Cr, up 32.0% YoY`
  - `Adjusted PAT ₹204.0 Cr, up 77.0% YoY`
  - `Carbon segment EBITDA margin expanded to 18.7% from 16.5%; Cement segment posted EBITDA loss of ₹11.0 Cr`
  - `H1 FY27 operating cash inflows ₹1,490.0 Cr, driven by higher profitability offsetting working capital increases`
  - `Management deferred Telangana cement expansion; net debt-to-EBITDA improved to 2.53x; liquidity at $345 million`
  - `A line was left out: its figure isn't in the filing — check the PDF`

### Thu 05 Nov 2026 (37 of 52 filings with errors)

#### CARYSIL: Presentation (Q2 FY27)
**PDF:** `data/companies/CARYSIL/filings/20261105_presentation_ACRYSIL_05112026000531_Carysil_Q2_FY27_PPT_v1.pdf`  
**Judge Evaluation:** S3 covers the most operational and margin context despite an odd unsupported remark, while S1 is hurt most by the incorrect PAT YoY direction.  
- **A: gpt-4.1, as the dashboard shows now**: **1/17 wrong figures** — *Issue: includes unsupported note about missing line/PDF*
  - `Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ; PAT ₹29.0 Cr, up 5.8% YoY, down 9.5% QoQ`
  - `EBITDA ₹54.1 Cr, margin 19.4% (down 83 bps YoY); EPS ₹9.97, up 4.3% YoY; gross margin 53.9%, up 133 bps YoY`
  - `Quartz sink capacity utilization reached 92% in Q2 FY27; stainless-steel sink at 91%; Major expansions on track for end-FY27 commissioning`
  - `domestic business expected to triple in 3–4 years`
  - `PAT margin compressed due to higher operating costs and growth investments; business remains steady and in line with earlier targets`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **1/13 wrong figures** — *Issue: PAT YoY direction is wrong*
  - `Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ`
  - `Q2 FY27 consolidated EBITDA ₹54.1 Cr, up 9.3% YoY; EBITDA margin 19.4%, down 83 bps YoY`
  - `Q2 FY27 consolidated PAT after MI ₹29.0 Cr, down 5.8% YoY and 9.7% decline QoQ`
  - `Capacity expansions for Quartz sinks, Kitchen appliances, and Faucets remain on track for end-FY27 commissioning`
  - `Management targets domestic business growth of 3x in next 3-4 years`
- **D: local qwen3.8:27b, one-shot**: **2/18 wrong figures** — *Issue: FY28E target figures are incorrect*
  - `Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ; H1 FY27 revenue ₹537.9 Cr, up 15.0% YoY`
  - `Q2 FY27 EBITDA ₹54.1 Cr, margin 19.4% (down 83 bps YoY); PAT ₹29.0 Cr, up 5.8% YoY; EPS ₹9.97`
  - `Quartz sink capacity expansion to 2.5 lakh units p.a. on track for end-FY27 commissioning; kitchen appliances doubling to 100,000 units p.a. on schedule`
  - `Faucets facility expansion to 100,000 units p.a. progressing as planned; stainless-steel sink utilisation 91% in Q2 FY27`
  - `FY28E revenue target ₹816 Cr with EBITDA margin 19%; domestic business to grow 3x in next 3-4 years`

#### IEX: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/IEX/20261105_transcript_IEX_05112026110840_IEX_Intimation_EarningCall_Transcript_Q2_Sep26Signed.pdf`  
**Judge Evaluation:** S1 best balances operational metrics, demand/pricing drivers and risks with accurate figures, while S2 misses key context and includes an unsupported ICX revenue growth claim.  
- **A: gpt-4.1, as the dashboard shows now**: **1/13 wrong figures** — *Issue: calls 15% FY27 guidance revenue growth instead of volume growth*
  - `Q2 FY27 revenue for ICX stood at ₹2.3 crore, up 20.8% YoY; ICX issued 52 lakh I-RECs, up 38.4% YoY`
  - `Power demand in Q2 FY27 grew 11.5% YoY to 502 billion units; average DAM price rose 46% YoY to ₹5.72/unit`
  - `RTM market volume now 41% of total, DAM 35%; RTM volumes grew at 30%-35% CAGR, DAM at 2%-5%`
  - `IEX market share in DAM and RTM remains above 99% in Q2 FY27; treasury income is in the 15%-18% range`
  - `Management guides for 15% revenue growth for FY27, IGX volume growth 40%-50% YoY, ICX revenue growth 20%-25%`
- **C1: local gemma4:26b-a4b, one-shot**: **1/7 wrong figures** — *Issue: states ICX H1 revenue growth as 15% YoY without support*
  - `Q2 FY27 electricity demand grew 11.5% YoY to 502 billion units; peak demand reached 271 GW in summer`
  - `IEX maintains 99%+ market share in both DAM and RTM segments`
  - `ICX H1 FY27 revenue grew 15% YoY; H1 FY27 profit was ₹2.7 Cr`
  - `IGX H1 FY27 volume growth reached ~70% YoY; management expects 40-50% volume growth for FY27`
  - `Tailwinds include high demand for BESS and FDRE; headwinds include reduced REC volumes due to government buyback policy`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

#### IBULLSLTD: Results (Q2 FY27)
**PDF:** `data/companies/IBULLSLTD/filings/20261105_results_YAARI_05112026122902_IBL_BM_Outcome_05112026.pdf`  
**Judge Evaluation:** S2 is the most complete and numerically accurate, while S3 contains several incorrect growth calculations.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (15 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **4/10 wrong figures** — *Issue: multiple growth rates are incorrect*
  - `Q2 FY27 consolidated revenue ₹331.84 Cr, up 41.5% YoY and down 5.0% QoQ`
  - `Consolidated PAT ₹151.12 Cr, up 100.6% YoY and up 14.2% QoQ; EPS ₹0.66 vs ₹0.00 YoY`
  - `Real Estate segment revenue ₹167.60 Cr, up 62.3% QoQ; Asset Reconstruction revenue ₹13.61 Cr`
  - `Company received RBI registration as a Core Investment Company on 01 October 2026`
- **D: local qwen3.8:27b, one-shot**: **2/11 wrong figures** — *Issue: PAT YoY growth overstated at 200%*
  - `Q2 FY27 consolidated revenue ₹331.84 Cr, up 40.5% YoY but down 7.4% QoQ`
  - `PAT ₹151.12 Cr, up 200% YoY and 7.2% QoQ; EPS ₹0.66 vs ₹0.00 a year ago`
  - `Real estate segment PBT ₹91.30 Cr vs loss of ₹16.77 Cr YoY; asset reconstruction PBT swung to loss of ₹6.84 Cr from ₹125.31 Cr profit`
  - `Auditor flagged ₹18.10 Cr liability write-back in other income`
  - `Standalone PAT ₹1.31 Cr vs loss of ₹65.10 Cr YoY; finance costs ₹22.60 Cr`

#### IBULLSLTD: Press Release (Q2 FY27)
**PDF:** `data/companies/IBULLSLTD/filings/20261105_press_release_YAARI_05112026123239_EU_IB_Limited_05112026.pdf`  
**Judge Evaluation:** S2 is the most complete and balanced despite one major PAT error, while S1 misstates multiple core Q2 financial metrics.  
- **A: gpt-4.1, as the dashboard shows now**: **2/13 wrong figures** — *Issue: incorrect Q2 PAT figure and growth*
  - `Q2 FY27 revenue ₹336.4 Cr, up 100% YoY; H1 FY27 revenue ₹720.8 Cr, up 101% YoY`
  - `Q2 FY27 PAT ₹151.1 Cr, up 297% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY`
  - `Gross Development Value (GDV) expanded to ₹27,308 Cr across 133.2 lakh sqft after a ₹3,700 Cr project addition in Q2`
  - `₹1,000.07 Cr preferential capital raised in H1 FY27, with ₹709 Cr promoter commitment; zero net debt maintained`
  - `Proposed Fintech Cloud acquisition terminated by mutual consent; development pipeline may expand to ₹30,000 Cr GDV in Q3`
- **C1: local gemma4:26b-a4b, one-shot**: **4/9 wrong figures** — *Issue: incorrect Q2 revenue and PAT figures*
  - `Q2 FY27 revenue ₹359.8 Cr, up 100.0% YoY; Q2 FY27 PAT ₹151.1 Cr, up 100.0% YoY`
  - `H1 FY27 revenue ₹720.8 Cr; H1 FY27 PAT ₹292.1 Cr, up 297.0% YoY`
  - `GDV expanded to ₹27,308 Cr, including ₹3,700 Cr addition from Dwarka Expressway project`
  - `Management expects to expand development pipeline to approximately ₹30,000 Cr GDV during this quarter`
- **D: local qwen3.8:27b, one-shot**: **3/14 wrong figures** — *Issue: incorrect PAT and H1 revenue growth figures*
  - `Q2 FY27 consolidated revenue ₹336.4 Cr, up 100% YoY; H1 FY27 revenue ₹720.8 Cr, up 31% YoY`
  - `Q2 FY27 PAT ₹151.1 Cr, up 297% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY`
  - `Total GDV expanded to ₹27,308 Cr across 133.2 L sqft, including a new ₹3,700 Cr Dwarka Expressway project`
  - `Q2 FY27 bookings ₹3,060 Cr and collections ₹541 Cr; 1,018 units sold across 23.85 L sqft`
  - `Company maintains zero net debt; terminated proposed acquisition of Fintech Cloud Private Limited by mutual consent`

#### IBULLSLTD: Results (Q2 FY27)
**PDF:** `data/companies/IBULLSLTD/filings/20261105_results_YAARI_05112026123758_PR_IB_Limited_05112026.pdf`  
**Judge Evaluation:** S1 is the most complete operationally and financially, S2 adds forward GDV guidance, while S3 introduces an unsupported consolidated label and unnecessary commentary.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (14 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/15 wrong figures** — *Issue: states consolidated results though filing does not specify consolidated*
  - `Q2 FY27 consolidated revenue ₹336.4 Cr, up 31% YoY; H1 FY27 revenue ₹720.8 Cr, up 100% YoY`
  - `Q2 FY27 PAT ₹151.1 Cr, up 101% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY`
  - `Real estate GDV pipeline expanded to ₹27,308 Cr across 13 projects; Q2 bookings ₹3,060 Cr, collections ₹541 Cr`
  - `Company received ₹250 Cr equity funding, maintaining zero net debt; broking clients up 149% YoY to 9.8 lakh`
  - `Acquisition of Fintech Cloud Private Limited terminated; no specific financial guidance provided for FY27`

#### BCONCEPTS: Results (Q2 FY27)
**PDF:** `data/companies/BCONCEPTS/filings/20261105_results_BCONCEPTS_05112026133940_Outcome05112026.pdf`  
**Judge Evaluation:** S1 at least gets several core quarterly figures and the no-deviation disclosure right, while S2 and especially S3 contain multiple materially incorrect growth and profit numbers.  
- **A: gpt-4.1, as the dashboard shows now**: **4/10 wrong figures** — *Issue: Claims PAT rose YoY though it actually fell sharply*
  - `Q2 FY27 consolidated revenue ₹96.96 Cr, up 24% YoY and 20% QoQ; standalone revenue ₹96.96 Cr`
  - `PAT for Q2 FY27 at ₹4.08 Cr consolidated, up from ₹2.34 Cr YoY; EPS ₹0.86 vs ₹1.88 YoY`
  - `OPM (PBT/revenue) improved to 1.5% from 2.7% YoY; finance cost rose to ₹5.10 Cr`
  - `no deviations in use of preferential issue proceeds`
  - `Quarter in line with management's earlier targets on margin and revenue growth`
- **C1: local gemma4:26b-a4b, one-shot**: **8/9 wrong figures** — *Issue: Most financial figures are materially incorrect*
  - `Q2 FY27 consolidated revenue ₹80.70 Cr, up 1.5% YoY; H1 FY27 revenue ₹175.77 Cr, up 1.5% YoY`
  - `Consolidated PAT ₹4.09 Cr, down 88.7% YoY; EPS ₹0.04 vs ₹0.38 YoY`
  - `Standalone Q2 FY27 PAT ₹1.00 Cr, up 141.2% YoY from a loss of ₹(2.90) Cr`
  - `Group share of loss from associate 7E Wellness Private Limited was ₹19.94 Lakhs for Q2 FY27`
- **D: local qwen3.8:27b, one-shot**: **4/7 wrong figures** — *Issue: Invented YoY growth and PAT improvement figures*
  - `Q2 FY27 consolidated revenue ₹96.21 Cr, up 21.2% YoY and 20.7% QoQ; H1 FY27 ₹175.77 Cr, up 4.4% YoY`
  - `H1 FY27 consolidated PAT ₹1.41 Cr, up 135.5% YoY; Q2 FY27 OPM 1.5% vs 2.7% YoY`
  - `Q2 FY27 results are in line with management's earlier targets for margin improvement and revenue growth`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### GHCLTEXTIL: Results (Q2 FY27)
**PDF:** `data/companies/GHCLTEXTIL/filings/20261105_results_GHCLTEXTILES_05112026134111_GHCL_Textiles_outcome_31st_BM_05_11_2026_signed.pdf`  
**Judge Evaluation:** S1 is fully accurate and captures the key exceptional loss and expansion plans, while S2 has a minor calculation error and S3 materially misstates PAT trend.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/9 wrong figures** — *Issue: Claims PAT grew QoQ despite actual decline*
  - `Q2 FY27 standalone revenue ₹445.53 Cr, up 31.8% YoY and 9.3% QoQ`
  - `Q2 FY27 PAT ₹35.84 Cr, up 123.9% YoY and 9.4% QoQ due to ₹26.78 Cr fire loss`
  - `Management approved additional capex of ₹415.25 Cr for FY27 for a new spinning unit`
  - `New facility at Manaparai, Tamil Nadu to have 58,368 spindles`
  - `Fire incident at Tuticorin godown on 1 Aug 2026 caused ₹26.78 Cr exceptional loss`
- **D: local qwen3.8:27b, one-shot**: **1/14 wrong figures** — *Issue: Incorrect QoQ PAT decline percentage*
  - `Standalone Q2 FY27 revenue ₹445.5 Cr, up 31.8% YoY and 8.9% QoQ`
  - `PAT ₹35.8 Cr, up 123.8% YoY but down 9.2% QoQ; EPS ₹3.75 vs ₹1.68 YoY`
  - `Exceptional loss of ₹26.8 Cr from a fire incident at Tuticorin godown reduced PBT to ₹47.7 Cr`
  - `Board approved additional capex of ₹415.25 Cr for a new 58,368 spindle unit at Manaparai`
  - `Company allotted 56.12 acres under PM MITRA scheme in Virudhunagar for future expansion`

#### GHCLTEXTIL: Results (Q2 FY27)
**PDF:** `data/companies/GHCLTEXTIL/filings/20261105_results_GHCLTEXTILES_05112026135417_GHCL_Textiles_integrtaedresults_31st_BM_05_11_2026.pdf`  
**Judge Evaluation:** S2 is the most complete and accurate with expense details and risks, while S3 contains incorrect QoQ calculations and PAT direction.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/13 wrong figures** — *Issue: incorrect QoQ growth and PAT direction*
  - `Q2 FY27 revenue ₹445.53 Cr, up 31.8% YoY and 9.3% QoQ`
  - `Q2 FY27 PAT ₹35.84 Cr, up 123.9% YoY and 9.1% QoQ due to ₹26.78 Cr fire loss`
  - `H1 FY27 revenue ₹854.47 Cr, up 41.1% YoY; H1 FY27 PAT ₹75.19 Cr, up 154.6% YoY`
  - `Company acquired 56.12 acres in Tamil Nadu under PM MITRA scheme for new facility`
  - `Fire incident at Tuticorin godown on 1 Aug 2026 caused ₹26.78 Cr exceptional loss`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (12 figures verified)

#### GHCLTEXTIL: Presentation (Q2 FY27)
**PDF:** `data/companies/GHCLTEXTIL/filings/20261105_presentation_GHCLTEXTILES_05112026140152_Invester_meet_Presentation_Q2FY27_05_11_2026.pdf`  
**Judge Evaluation:** S3 best combines financial performance with operational and sector context without factual errors, while S1 and S2 both contain adjusted-PAT phrasing issues.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (18 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/18 wrong figures** — *Issue: Says adjusted PAT includes exceptional loss instead of excluding it*
  - `Q2 FY27 revenue ₹446.0 Cr, up 31.0% YoY and 9.0% QoQ; H1 FY27 revenue ₹856.0 Cr, up 40.0% YoY`
  - `Q2 FY27 EBITDA ₹92.0 Cr, up 141.0% YoY; EBITDA margin 20.6%, up 935 bps YoY`
  - `Q2 FY27 PAT ₹36.0 Cr, up 124.0% YoY; Adjusted PAT ₹56.0 Cr (includes ₹27 Cr exceptional loss from fire)`
  - `Management targets ₹2,500 Cr revenue and 15-18% EBITDA margin by FY30`
  - `Ongoing capex includes 19 knitting machines by Q3 FY27 and 11 MW solar capacity by Dec 2026`
- **D: local qwen3.8:27b, one-shot**: **1/18 wrong figures** — *Issue: Mixes reported PAT with adjusted PAT margin*
  - `Q2 FY27 consolidated revenue ₹446 Cr, up 31% YoY and 9% QoQ; H1 FY27 revenue ₹856 Cr, up 40% YoY`
  - `Q2 FY27 EBITDA ₹92 Cr (20.6% margin), up 141% YoY; PAT ₹36 Cr (12.5% adjusted margin), up 124% YoY`
  - `Exceptional loss of ₹27 Cr from a godown fire reduced reported PAT; adjusted PAT was ₹56 Cr`
  - `H1 FY27 capex ₹52 Cr; gross debt ₹60 Cr; net debt/equity 0.03x as of 30-Sep-26`
  - `FY30 target: ₹2,500 Cr revenue and 15-18% EBITDA margin via vertical integration and green energy`

#### SAFARI: Results (Q2 FY27)
**PDF:** `data/tracker/filings/SAFARI/20261105_results_SAFARIIND_05112026140552_BMOutcomev2.pdf`  
**Judge Evaluation:** S1 is the most complete and accurate with operating details and capex context, while S3 contains several material calculation and period-mix errors.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (13 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **5/10 wrong figures** — *Issue: Multiple incorrect growth rates and mixes Q2 with H1 PAT*
  - `Q2 FY27 consolidated revenue ₹582.2 Cr, down 0.6% YoY and 4.1% QoQ; H1 FY27 revenue ₹1,170.8 Cr, up 5.5% YoY`
  - `Consolidated PAT ₹84.7 Cr, up 14.5% YoY and 14.5% QoQ; EPS ₹7.54 vs ₹9.58 YoY`
  - `Approved capex of up to ₹170 Cr for Company and ₹60 Cr for subsidiary SML to enhance capacity to 16 Lacs pieces/month by June 2028`
  - `Declared interim dividend of ₹2 per share (100%) for FY27`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (10 figures verified)

#### TEGA: Results (Q2 FY27)
**PDF:** `data/tracker/filings/TEGA/20261105_results_TEGA_05112026145213_Intimation_Outcome_Board_Meeting_sd.pdf`  
**Judge Evaluation:** S1 is the most decision-useful because it captures acquisition impact and financing pressure despite minor errors, while S2 contains a major wrong revenue trend and S3 introduces an unsupported margin figure.  
- **A: gpt-4.1, as the dashboard shows now**: **2/12 wrong figures** — *Issue: misstates one-time acquisition expense as Q2 instead of H1*
  - `Q2 FY27 consolidated revenue ₹4,254.0 Cr, up 953% YoY from ₹405.4 Cr, driven by Molycop acquisition; standalone revenue ₹202.7 Cr`
  - `Q2 FY27 consolidated PAT loss ₹58.8 Cr vs profit ₹44.9 Cr YoY; EPS -6.32 vs 6.75; standalone PAT loss ₹2.3 Cr`
  - `Q2 saw one-time Molycop acquisition expenses of ₹257.6 Cr; finance costs surged to ₹291.9 Cr`
  - `Molycop added ₹5,063.2 Cr revenue in H1 FY27; assets rose ₹20,404 Cr, liabilities ₹16,789 Cr post-acquisition`
- **C1: local gemma4:26b-a4b, one-shot**: **2/8 wrong figures** — *Issue: incorrectly says revenue fell YoY*
  - `Q2 FY27 consolidated revenue ₹4,254.04 Cr, down 17.2% YoY; H1 FY27 revenue ₹5,977.48 Cr, up 15.1% YoY`
  - `Q2 FY27 consolidated PAT loss of ₹58.77 Cr, compared to profit of ₹44.94 Cr in Q2 FY26; H1 FY27 PAT loss of ₹167.03 Cr`
  - `Consolidated results impacted by Molycop Group acquisition; one-time expenses of ₹257.55 Cr recognized for H1 FY27`
  - `Molycop acquisition contributed ₹5,063.22 Cr to H1 FY27 revenue; Group now operates in three segments: Grinding Media, Consumables-Others, and Equipments`
- **D: local qwen3.8:27b, one-shot**: **2/10 wrong figures** — *Issue: states unsupported EBITDA margin*
  - `Q2 FY27 consolidated revenue ₹4,254.0 Cr, up 951% YoY and 147% QoQ, driven by Molycop acquisition`
  - `PAT loss ₹58.8 Cr vs profit ₹44.9 Cr YoY; EPS -₹6.32 vs ₹6.75; EBITDA margin 11.6%`
  - `One-time acquisition costs of ₹257.6 Cr (H1) and ₹66.6 Cr (Q2) impacted profitability`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### APOLLOPIPE: Results (Q2 FY27)
**PDF:** `data/companies/APOLLOPIPE/filings/20261105_results_APOLLOPIPE_05112026145418_OutcomeofBM05112026Signed.pdf`  
**Judge Evaluation:** S1 stayed closest to the filing with concise financials, while S2 added more detail but introduced incorrect margin data and S3 contained a materially wrong comparison on prior-year profitability.  
- **A: gpt-4.1, as the dashboard shows now**: **2/18 wrong figures** — *Issue: incorrect margin figures*
  - `Q2 FY27 consolidated revenue ₹309.6 Cr, up 31.4% YoY and 4.8% QoQ; standalone revenue ₹253.0 Cr, up 30.3% YoY`
  - `Q2 FY27 consolidated PAT ₹0.63 Cr (vs ₹1.39 Cr YoY, loss ₹11.1 Cr QoQ); standalone PAT ₹5.50 Cr (vs ₹2.07 Cr YoY, loss ₹4.40 Cr QoQ)`
  - `Q2 FY27 consolidated EBITDA margin 3.9% (vs 6.7% YoY, 1.0% QoQ); standalone OPM 4.9% (vs 6.7% YoY, 1.0% QoQ)`
  - `Major capex: ₹76.5 Cr spent H1 FY27 (standalone), ₹88.3 Cr (consolidated); ₹82.5 Cr received from warrants in Oct 2026`
  - `Quarter in line with management's earlier targets`
- **C1: local gemma4:26b-a4b, one-shot**: **1/6 wrong figures** — *Issue: claims Q2 FY26 was a loss*
  - `Q2 FY27 consolidated revenue ₹309.64 Cr, up 31.4% YoY and 4.8% QoQ`
  - `Consolidated PAT ₹63.09 Lakh, down 54.1% YoY and turned from loss in Q2 FY26`
  - `Consolidated EPS ₹0.14 vs ₹0.31 in Q2 FY26`
  - `Group incorporated Apollo Ceramics Limited and acquired 76% interest in Mazzinni Tiles LLP during the quarter`
  - `Management's earlier capacity target of 288,000 tons by FY28 remains in progress`
- **D: local qwen3.8:27b, one-shot**: **1/11 wrong figures** — *Issue: incorrect OPM figure*
  - `Q2 FY27 consolidated revenue ₹309.6 Cr, up 31.4% YoY and 4.8% QoQ`
  - `PAT ₹0.6 Cr vs ₹1.4 Cr YoY; EPS ₹0.14 vs ₹0.31; OPM 0.2% vs 1.7% YoY`
  - `H1 FY27 revenue ₹605.1 Cr, up 18.5% YoY; PAT loss ₹10.5 Cr vs profit ₹9.5 Cr`
  - `Acquired 76% stake in Mazzini Tiles LLP for ₹40.4 Cr; goodwill ₹14.4 Cr`
  - `no capacity expansion update`

#### APOLLOPIPE: Presentation (Q2 FY27)
**PDF:** `data/companies/APOLLOPIPE/filings/20261105_presentation_APOLLOPIPE_05112026145814_Merged_Intimation.pdf`  
**Judge Evaluation:** S2 is the most complete and balanced on financials, guidance and operating context, while S1 contains an incorrect PAT QoQ figure and an unsupported remark.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (19 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/15 wrong figures** — *Issue: Incorrect PAT QoQ figure and unsupported missing-line comment*
  - `Q2 FY27 consolidated revenue ₹310.0 Cr, up 31.0% YoY and 5.0% QoQ; H1 FY27 revenue ₹605.1 Cr, up 18.0% YoY`
  - `EBITDA ₹11.5 Cr, down 27.0% YoY and 278.0% QoQ; EBITDA margin 3.7%, down 297 bps YoY`
  - `Consolidated PAT ₹2.0 Cr, up 24.0% YoY and 184.0% QoQ`
  - `Management targets 25%+ revenue growth CAGR over next three years and capacity expansion to 288,000 MTPA`
  - `Tailwinds include government push for water management and housing; headwinds include geopolitical uncertainty affecting raw materials`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (14 figures verified)

#### AKUMS: Transcript (Q2 FY27)
**PDF:** `data/companies/AKUMS/filings/20261105_transcript_NSEAKUMS10_05112026150415_AKUMSEARNINGTRANSCRIPT.pdf`  
**Judge Evaluation:** S2 is the most complete and numerically accurate, while S3 includes multiple incorrect growth and margin calculations.  
- **A: gpt-4.1, as the dashboard shows now**: **3/14 wrong figures** — *Issue: Incorrect PAT growth and margin change figures*
  - `Q2 FY27 consolidated revenue grew over 30% YoY to ₹1,342.4 Cr; sequential growth was 15%`
  - `EBITDA more than doubled YoY; margin at 14.5% (down 50 bps YoY, down 50 bps QoQ); PAT rose 38% YoY to ₹112.8 Cr`
  - `CDMO business volume grew over 20% YoY for the fourth straight quarter; utilization above 50%`
  - `Baddi plant Phase 1 (6 bn units) to be operational by Q1 FY28; Zambia JV supplies to start Q4 FY27, revenue to be booked Q1 FY28`
  - `No specific revenue or margin guidance; management reiterates strong order book, healthy cash flow, and continued investment in capacity and R&D`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (14 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (15 figures verified)

#### TEGA: Presentation (Q2 FY27)
**PDF:** `data/tracker/filings/TEGA/20261105_presentation_TEGA_05112026160744_Intimation_of_Investor_ppt_sd.pdf`  
**Judge Evaluation:** S2 is the most balanced and mostly accurate, while S1 has major scale/unit mistakes and S3 packs in more detail but introduces several incorrect figures.  
- **A: gpt-4.1, as the dashboard shows now**: **1/15 wrong figures** — *Issue: unsupported claim about management targets being missed*
  - `Q2 FY27 consolidated revenue ₹4,254 Cr, up 5% YoY; adjusted EBITDA ₹608 Cr, margin 14%, up 10% YoY`
  - `Adjusted PAT loss ₹9.5 Cr, down from profit ₹44.9 Cr YoY; EPS (₹6.32) vs ₹6.75 YoY`
  - `Order book (excluding Grinding Media) ₹1,397.6 Cr as of 2026-09-30, up 21% YoY; executable within 1 year ₹1,157.6 Cr`
  - `Secured equipment order ₹126 Cr, execution expected in 14 months`
  - `Exceptional item ₹11.7 Cr relates to Molycop acquisition inventory amortization; management's earlier targets missed on PAT`
- **C1: local gemma4:26b-a4b, one-shot**: **2/8 wrong figures** — *Issue: major unit conversion errors on revenue and order book*
  - `H1 FY27 revenue ₹603.56 Cr, up 21.0% YoY`
  - `Consolidated Adjusted PAT ₹(9.5) Cr in Q2, down 65.0% YoY`
  - `Order book (ex-Molycop) ₹139.76 Cr, up 21.0% YoY as of 30 Sep 2026`
  - `Consumables segment revenue up 30.0% YoY with EBITDA margin of 22.4% in H1 FY27`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **3/21 wrong figures** — *Issue: incorrect revenue growth and H1 revenue figures*
  - `Q2 FY27 consolidated revenue ₹4,254 Cr, up 5% YoY; H1 FY27 revenue ₹5,978 Cr, up 21% YoY`
  - `Q2 FY27 adjusted EBITDA ₹608 Cr (14% margin), up 10% YoY; H1 FY27 adjusted EBITDA ₹872 Cr (14% margin), up 25% YoY`
  - `Q2 FY27 adjusted PAT ₹(95) Cr, down 65% YoY; H1 FY27 adjusted PAT ₹452 Cr, down 25% YoY`
  - `Order book (ex-Molycop) ₹1,398 Cr as of 30 Sep 2026, up 21% YoY; executable within 1 year ₹1,158 Cr`
  - `Molycop volume 415.6 KT in 4 months; consumable revenue up 30% YoY, EBITDA up 42% YoY`

#### KINGFA: Results (Q2 FY27)
**PDF:** `data/companies/KINGFA/filings/20261105_results_KINGFA_05112026164250_BM_Outcome_Final.pdf`  
**Judge Evaluation:** S3 best captures the profit slowdown and margin compression without unsupported claims, while S1 contains a materially wrong QoQ PAT direction.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (12 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/8 wrong figures** — *Issue: PAT QoQ change direction is wrong*
  - `Q2 FY27 standalone revenue ₹723.08 Cr, up 55.4% YoY and 5.0% QoQ`
  - `Q2 FY27 standalone PAT ₹47.03 Cr, up 14.3% YoY and 41.4% QoQ`
  - `Q2 FY27 EPS ₹34.71 vs ₹33.67 YoY`
  - `Standalone results reported; company has no subsidiaries or associates as of 30 Sep 2026`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (11 figures verified)

#### IVALUE: Results (Q2 FY27)
**PDF:** `data/companies/IVALUE/filings/20261105_results_IVALUE927_05112026170146_Board_Meeting-Outcome05112026.pdf`  
**Judge Evaluation:** S2 is the most decision-useful because it captures both consolidated and standalone context plus the gross-billing accounting nuance, while S1 has the most serious YoY comparison errors.  
- **A: gpt-4.1, as the dashboard shows now**: **4/10 wrong figures** — *Issue: claims unsupported PAT growth and 'ahead of targets' commentary*
  - `Q2 FY27 consolidated revenue ₹192.0 Cr, up 6.8% YoY and 20.1% QoQ; H1 FY27 revenue ₹329.4 Cr`
  - `PAT for Q2 FY27 at ₹25.8 Cr, up 7.2% YoY and 63.3% QoQ; EPS ₹4.72 (basic)`
  - `finance cost ₹2.06 Cr, depreciation ₹1.60 Cr for Q2 FY27`
  - `no explicit guidance for FY27`
  - `Q2 FY27 standalone and consolidated results are ahead of management's earlier targets for FY26`
- **C1: local gemma4:26b-a4b, one-shot**: **4/9 wrong figures** — *Issue: uses incorrect YoY comparisons for standalone revenue, PAT and EPS*
  - `Q2 FY27 standalone revenue ₹184.95 Cr, up 21.1% YoY and 21.9% QoQ`
  - `Q2 FY27 standalone PAT ₹25.81 Cr, up 43.4% YoY and 72.3% QoQ; EPS ₹4.72 vs ₹2.74 YoY`
  - `Standalone EBITDA not explicitly provided in the table`
  - `Management's earlier targets: FY26 growth guidance and annuity scale-up mentioned in context`
- **D: local qwen3.8:27b, one-shot**: **4/11 wrong figures** — *Issue: mixes standalone and consolidated PAT metrics and states incorrect growth rates*
  - `Q2 FY27 consolidated revenue ₹192.0 Cr, up 6.8% YoY and 7.4% QoQ; standalone revenue ₹185.0 Cr`
  - `Consolidated PAT ₹25.8 Cr, up 36.5% YoY and 63.3% QoQ`
  - `Standalone PAT ₹25.8 Cr, up 36.5% YoY`
  - `Gross sales billed ₹731.6 Cr in Q2 FY27, up 14.4% YoY; net revenue recognized on agent basis`
  - `New Labour Codes impact noted in FY26`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### IVALUE: Presentation (Q2 FY27)
**PDF:** `data/companies/IVALUE/filings/20261105_presentation_IVALUE927_05112026171112_Investor_Presentation_05112026.pdf`  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (17 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/12 wrong figures** — *Issue: states annuity business grew 17.8% QoQ instead of YoY*
  - `Q2 FY27 net revenue ₹192.0 Cr, down 41.7% YoY but up 6.8% QoQ; gross sales ₹731.6 Cr, down 17.6% YoY`
  - `Operating EBITDA ₹31.3 Cr, up 54.7% QoQ; margin 16.3% on net basis, up 278 bps YoY`
  - `PAT ₹23.4 Cr, up 48.7% QoQ but down 21.3% YoY`
  - `H1 FY27 net revenue ₹371.7 Cr, down 33.3% YoY; PAT ₹39.1 Cr, down 2.4% YoY`
  - `Annuity business grew 17.8% QoQ to ₹437.0 Cr; large public sector and BFSI deals highlighted`

#### PROTEAN: Results (Q2 FY27)
**PDF:** `data/companies/PROTEAN/filings/20261105_results_PROTEANCS_05112026170950_Intimation_BM_Outcome_Nov_5_2026.pdf`  
**Judge Evaluation:** S1 is the only summary with largely accurate operational detail, while S2 and S3 contain materially wrong profit trend statements.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **3/14 wrong figures** — *Issue: QoQ PAT direction stated incorrectly as decline*
  - `Q2 FY27 consolidated revenue ₹270.78 Cr, up 8.1% YoY and 8.1% QoQ`
  - `Q2 FY27 consolidated PAT ₹16.40 Cr, down 31.3% YoY and 179.6% QoQ`
  - `Q2 FY27 consolidated EPS ₹4.04 vs ₹5.88 YoY`
  - `Standalone Q2 FY27 revenue ₹270.46 Cr, up 8.4% YoY and 8.0% QoQ`
  - `Standalone Q2 FY27 PAT ₹16.33 Cr, down 37.7% YoY and 172.8% QoQ`
- **D: local qwen3.8:27b, one-shot**: **2/12 wrong figures** — *Issue: PAT YoY direction stated incorrectly as growth*
  - `Q2 FY27 consolidated revenue ₹270.78 Cr, up 8.2% YoY and 7.8% QoQ`
  - `PAT ₹16.40 Cr, up 31.3% YoY and 179.9% QoQ; EPS ₹4.04 vs ₹5.88 YoY`
  - `PBT ₹21.26 Cr, down 33.6% YoY; finance costs ₹3.07 Cr, down 49.6% YoY`
  - `No update on CERSAI CKYCRR 2.0 or Aadhaar Seva Kendras rollout status`

#### AJMERA: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/AJMERA/20261105_transcript_AJMERA_05112026171702_Intimation.pdf`  
**Judge Evaluation:** S3 is the most accurate and complete on launch pipeline and guidance, while S1 adds an unsupported margin guidance claim and S2 has a key period error on presales guidance.  
- **A: gpt-4.1, as the dashboard shows now**: **1/10 wrong figures** — *Issue: Claims EBITDA margin guidance above 30% though management only discussed historical margin sustainability*
  - `Revenue visibility exceeds ₹10,500 crore, with ₹1,550 crore from committed sales and ₹1,960 crore from inventory as of Q2 FY27`
  - `H1 FY27 presales at ₹370 crore; management confident of achieving FY27 presales guidance of ₹2,200 crore with 8 launches in H2`
  - `Leverage reduced to 0.44x; financial closure in place for major launches, including ₹1,000 crore boutique office in Wadala`
  - `EBITDA margin guidance remains above 30%, despite cost inflation; management expects margin sustainability as commodity prices normalize`
  - `Kanjurmarg land conversion delayed by regulatory/legal hurdles; management hopeful for completion before 2026-12-31, with launches 6-8 months post-conversion`
- **C1: local gemma4:26b-a4b, one-shot**: **1/6 wrong figures** — *Issue: States presales target for FY26 instead of FY27*
  - `Revenue visibility stands at ₹10,510 Cr, including ₹7,008 Cr from upcoming launch pipeline`
  - `Management targets ₹2,200 Cr presales for FY26, expressing confidence to surpass this via 8 upcoming launches`
  - `Revenue visibility from ongoing projects is ₹3,510 Cr, with ₹1,550 Cr from committed sales`
  - `Kanjurmarg land conversion remains pending due to regulatory and legal processes; management remains hopeful for near-term resolution`
  - `Leverage is low at 0.44x, providing headroom to fund upcoming launches and project execution`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (10 figures verified)

#### PROTEAN: Press Release (Q2 FY27)
**PDF:** `data/companies/PROTEAN/filings/20261105_press_release_PROTEANCS_05112026172437_Intimation_Press_Release_Q2__H1FY27.pdf`  
**Judge Evaluation:** S2 was the most complete and precise without introducing unsupported interpretations, while S1 contained a material attribution error on normalised PAT growth.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (16 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (17 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/18 wrong figures** — *Issue: Incorrectly attributes 180% QoQ growth to normalised PAT*
  - `Q2 FY27 consolidated revenue ₹271 Cr, up 8% YoY and 8% QoQ; H1 FY27 revenue ₹522 Cr, up 13% YoY`
  - `Reported EBITDA ₹43 Cr (15% margin) down 1% YoY; normalised EBITDA ₹53 Cr (18% margin) up 22% YoY excluding ₹10 Cr RFP investment`
  - `PAT ₹16 Cr down 31% YoY; normalised PAT ₹24 Cr (8% margin) up 180% QoQ excluding RFP project costs`
  - `CERSAI CKYCRR 2.0 and Aadhaar Seva Kendras near full rollout; 187 ASKs operational as of October 2026`
  - `Balance sheet remains debt-free with ~₹750 Cr cash and marketable securities as of 30 September 2026`

#### CPPLUS: Results (Q2 FY27)
**PDF:** `data/tracker/filings/CPPLUS/20261105_results_CPPLUS_05112026181501_seintimation.pdf`  
**Judge Evaluation:** S3 is the most complete and numerically accurate, while S2 contains multiple material errors on growth trends and QIP utilisation.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (14 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **4/13 wrong figures** — *Issue: PAT growth direction and QIP utilisation are wrong*
  - `Q2 FY27 consolidated revenue ₹1,745.99 Cr, up 25.3% YoY and 24.6% QoQ`
  - `Consolidated PAT ₹185.51 Cr, down 35.3% YoY and 33.3% QoQ; includes ₹34.37 Cr exceptional loss`
  - `Group acquired 30% stake in an AI-powered software company for ₹45.39 Cr`
  - `QIP proceeds of ₹1,500.00 Cr utilized for debt repayment and capex expansion`
  - `Headwinds include a fire incident at subsidiary AIL Dixon and ongoing customs duty litigation`
- **D: local qwen3.8:27b, one-shot**: **1/15 wrong figures** — *Issue: Revenue YoY growth overstated*
  - `Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 90.2% YoY and 24.5% QoQ`
  - `PAT ₹185.5 Cr, up 165.5% YoY and 30.5% QoQ; EPS ₹15.67 vs ₹6.24 a year ago`
  - `Exceptional loss of ₹34.4 Cr from a fire at AIL Dixon reduced PBT to ₹251.9 Cr`
  - `QIP of ₹1,500 Cr completed on 25 Sep 2026; proceeds pending for capex and debt repayment`
  - `Acquisition of 30% stake in AI software firm for ₹45.4 Cr announced`

#### BELLACASA: Results (Q2 FY27)
**PDF:** `data/companies/BELLACASA/filings/20261105_results_BELLACASA_05112026182519_Results051126.pdf`  
**Judge Evaluation:** S3 at least reports the balance-sheet size correctly, while S1 fabricates most operating metrics from older quarters and S2 misstates values by a factor of ten.  
- **A: gpt-4.1, as the dashboard shows now**: **6/6 wrong figures** — *Issue: uses prior-year quarter profit, EPS and margin figures as Q2 FY27*
  - `PAT for Q2 FY27 was ₹6.4 Cr, up 28.0% YoY and 156% QoQ; EPS at 4.79`
  - `EBITDA margin for Q2 FY27 was 8.3%, up 340 bps QoQ, flat YoY`
  - `Inventories and receivables increased sharply as of September 30, 2026`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **2/4 wrong figures** — *Issue: PAT figure is wildly incorrect*
  - `Q2 FY27 standalone PAT ₹115.42 Cr, up 12.9% YoY`
  - `Standalone assets as of 30 Sep 2026 stood at ₹327.88 Cr, up from ₹301.50 Cr in March 2026`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **3/3 wrong figures** — *Issue: cash flow and inventory figures are off by 10x due to lakh-to-crore conversion errors*
  - `Operating cash flow turned negative at ₹-134.7 Cr vs ₹410.8 Cr inflow a year ago`
  - `inventories at ₹1,117.5 Cr`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### IRMENERGY: Transcript (Q2 FY27)
**PDF:** `data/companies/IRMENERGY/filings/20261105_transcript_IRMENERGY_05112026185403_disclosureoftrascriptQ2FY27.pdf`  
**Judge Evaluation:** S2 is the most complete and balanced on growth, margins, capex and regulatory risks, while S3 is accurate but too abbreviated for investment decisions.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (24 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (17 figures verified)
- **D: local qwen3.8:27b, one-shot**: **2/18 wrong figures** — *Issue: Calls H1 numbers consolidated and gives conflicting PAT growth figures*
  - `H1 FY27 consolidated revenue ₹660 Cr (+26% YoY); EBITDA ₹109 Cr (+108% YoY), margin 16.5% (+646 bps)`
  - `H1 FY27 PAT ₹59-60 Cr (+111-124% YoY); Q2 standalone revenue ₹334 Cr (+29% YoY), EBITDA ₹47 Cr (+77% YoY)`
  - `Q2 volume 61.23 MMSCM (+12% YoY); H1 volume 120.16 MMSCM (+10% YoY); CNG share ~66% of value`
  - `FY27 capex ₹250-260 Cr on track (₹111 Cr spent H1); H2 EBITDA margin guided ~15% despite Q3 gas supply disruption`
  - `Namakkal-Trichy volume share rose to 11% from 6%; MoU with TNSTC converted 83 buses to CNG`

#### ARMANFIN: Presentation (Q2 FY27)
**PDF:** `data/companies/ARMANFIN/filings/20261105_presentation_ARMANFIN_05112026190053_PresentationQ2FY202627.pdf`  
**Judge Evaluation:** S3 is the most accurate and balanced, while S1 and S2 incorrectly swap GNPA and NNPA figures.  
- **A: gpt-4.1, as the dashboard shows now**: **2/19 wrong figures** — *Issue: GNPA and NNPA figures reversed*
  - `Q2 FY27 consolidated revenue ₹234.6 Cr, up 47% YoY and 16% QoQ; PAT ₹51.5 Cr, up 544% YoY and 14% QoQ`
  - `H1 FY27 consolidated AUM ₹3,209 Cr, up 50.6% YoY; disbursement ₹1,505 Cr, up 74.1% YoY; collection efficiency 96.6%`
  - `Asset quality improved: GNPA 0.92%, NNPA 2.73% as of Sep-26; cumulative provisions ₹80 Cr (2.5% of AUM)`
  - `ROAA 6.51%, ROE 19.66%, CRAR 36.26% (standalone) as of Sep-26; cost of funds declined to 11.3% in Q2 FY27`
  - `Disciplined growth, strong recovery in microfinance, and focus on asset quality and profitability; management targets sustainable improvement in ROA and ROE`
- **C1: local gemma4:26b-a4b, one-shot**: **2/15 wrong figures** — *Issue: GNPA and NNPA figures reversed*
  - `H1 FY27 consolidated revenue ₹436.4 Cr, up 41% YoY; H1 FY27 PAT ₹96.7 Cr vs ₹-6.6 Cr in H1 FY26`
  - `Q2 FY27 consolidated revenue ₹234.6 Cr, up 47% YoY and 16% QoQ; Q2 FY27 PAT ₹51.5 Cr, up 544% YoY and 14% QoQ`
  - `AUM reached ₹3,209 Cr as of Sep-26, up 50.6% YoY; disbursement for H1 FY27 was ₹1,505 Cr, up 74.1% YoY`
  - `Asset quality improved with GNPA at 0.92% and NNPA at 2.73% as of Sep-26`
  - `Management focus for FY27 is on diversifying the book, strengthening underwriting, and optimizing cost of funds`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (16 figures verified)

#### MOBIKWIK: Transcript (Q2 FY27)
**PDF:** `data/tracker/filings/MOBIKWIK/20261105_transcript_MOBIKWIK_05112026190539_Intimation_Transcript_of_the_Earnings_Call.pdf`  
**Judge Evaluation:** S2 is the most reliable despite being less detailed, while S1 and S3 include several incorrect growth calculations that reduce investor usefulness.  
- **A: gpt-4.1, as the dashboard shows now**: **3/15 wrong figures** — *Issue: incorrect YoY growth and margin calculations*
  - `Q2 FY27 consolidated sales ₹295.7 Cr, up 5.1% YoY and 5.1% QoQ; OPM 5.3% (+320 bps YoY, +240 bps QoQ); PAT ₹11.8 Cr, up 313% YoY`
  - `Merchant Payments GMV grew 76% YoY, revenue up 150% YoY; merchant revenue rose 29% QoQ, GMV up 18% QoQ; segment now 22% of total payment GMV`
  - `Lending disbursals reached ₹1,083 Cr in Q2; management expects to maintain strong double-digit growth in lending disbursal going forward`
  - `Guidance: FY28 PAT target raised to ₹100 Cr (from ₹75-80 Cr) if UPI MDR is implemented; UPI MDR expected to add at least ₹100 Cr to FY28 payments revenue`
  - `Tailwinds: UPI MDR implementation, device subscriptions, new lending partners; Headwinds: seasonal Q2 softness, high competition in consumer UPI`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (5 figures verified)
- **D: local qwen3.8:27b, one-shot**: **4/15 wrong figures** — *Issue: multiple incorrect YoY calculations for revenue, margins and PAT*
  - `Q2 FY27 consolidated revenue ₹295.7 Cr, up 9.1% YoY and 5.0% QoQ; OPM 5.3%, up 530 bps YoY`
  - `PAT ₹11.8 Cr, up 113% YoY; EPS ₹1.50, up 309% YoY; management flagged a typo in reported EPS`
  - `Merchant GMV grew 76% YoY and 18% QoQ; Merchant revenue grew 150% YoY and 29% QoQ`
  - `Lending disbursals reached ₹1,083 Cr in Q2; 11 active lending partners; NBFC CoR pending RBI approval`
  - `FY28 PAT guidance raised to ₹100 Cr from ₹75-80 Cr, contingent on UPI MDR implementation`

#### VIKRAN: Results (Q2 FY27)
**PDF:** `data/companies/VIKRAN/filings/20261105_results_VIKRAN123_05112026193054_Intimation_of_outcome_of_board_meeting.pdf`  
**Judge Evaluation:** S1 captures most key developments with limited errors, while S2 and S3 contain multiple incorrect calculations or units that materially distort performance.  
- **A: gpt-4.1, as the dashboard shows now**: **2/10 wrong figures** — *Issue: Claims revenue fell YoY when it actually rose about 20%*
  - `Q2 FY27 consolidated revenue ₹211.84 Cr, down 20% YoY and up 50% QoQ; standalone revenue ₹220.13 Cr, up 25% YoY`
  - `Q2 FY27 consolidated PAT ₹2.15 Cr, down 76% YoY; EPS ₹0.08 vs ₹0.44 YoY`
  - `Power generation segment launched in Q2 FY27, contributing ₹4.66 Cr revenue; EPC segment revenue ₹207.16 Cr`
  - `NOPL Solar acquired, ₹10 Cr investment and loan for solar project`
  - `Quarter behind management's earlier targets for revenue scale-up and EBITDA margin normalization`
- **C1: local gemma4:26b-a4b, one-shot**: **4/8 wrong figures** — *Issue: Revenue stated as ₹35.34 Cr instead of ₹353.43 Cr H1 revenue*
  - `H1 FY27 revenue ₹35.34 Cr, up 5.0% YoY`
  - `Consolidated PAT ₹2.15 Cr, down 75.9% YoY and 78.1% QoQ; EPS ₹0.15 vs ₹0.26 YoY`
  - `Group commenced power generation and supply business in Q2 FY27, contributing ₹4.66 Cr to H1 revenue`
  - `Acquired 100% stake in NOPL Solar Projects Private Limited in April/May 2026 to expand renewable energy presence`
  - `Ongoing litigation regarding ₹26.36 Cr receivable from a customer; management considers it good for recovery`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **5/11 wrong figures** — *Issue: Incorrect QoQ revenue direction and fabricated EBITDA margin*
  - `Q2 FY27 consolidated revenue ₹211.8 Cr, up 20% YoY but down 19% QoQ; H1 FY27 revenue ₹353.4 Cr, up 5% YoY`
  - `Q2 FY27 consolidated PAT ₹2.2 Cr, down 77% YoY and 48% QoQ; EPS ₹0.11 vs ₹0.44 a year ago`
  - `Q2 FY27 EBITDA margin ~1.3% (derived), down sharply from 20% YoY; H1 FY27 EBITDA margin ~1.3%`
  - `Acquired 100% stake in NOPL Solar Projects for ₹100 Cr to expand into new energy generation sector`
  - `litigation pending on ₹26.4 Cr receivable`

#### VIKRAN: Presentation (Q2 FY27)
**PDF:** `data/companies/VIKRAN/filings/20261105_presentation_VIKRAN123_05112026195500_Intimation_of_investor_presentation.pdf`  
**Judge Evaluation:** S2 is the most decision-useful because it covers both standalone and consolidated Q2 metrics, order-book mix, financing and target slippage without factual errors.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (17 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (9 figures verified)
- **D: local qwen3.8:27b, one-shot**: **1/13 wrong figures** — *Issue: wrong comparative EBITDA margin figure*
  - `H1 FY27 consolidated revenue ₹353.4 Cr, up 5.4% YoY; standalone revenue ₹424.1 Cr, up 26.5% YoY`
  - `Consolidated EBITDA ₹33.5 Cr (9.5% margin) vs ₹48.1 Cr (30.4%) YoY; standalone EBITDA ₹48.1 Cr (11.4% margin)`
  - `Consolidated PAT ₹6.7 Cr, down 54.4% YoY; standalone PAT ₹25.4 Cr, up 71.6% YoY`
  - `Order book ₹6,257 Cr as of Oct 31, 2026`
  - `NOPL Solar integration (969 MW) drives consolidation; FY28 projected revenue ₹525+ Cr, EBITDA margin 85-88%`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### RPTECH: Results (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_results_RASHI2024_05112026200643_Financial_Results_Q2_2026-27.pdf`  
**Judge Evaluation:** S3 was the most complete and closest to the filing despite unit mistakes, while S2 added several incorrect growth rates and unsupported commentary.  
- **A: gpt-4.1, as the dashboard shows now**: **5/13 wrong figures** — *Issue: multiple inflated YoY growth rates and unsupported management guidance*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr, up 41.9% YoY`
  - `Q2 FY27 consolidated PAT ₹130.7 Cr, up 120.8% YoY; standalone PAT ₹152.9 Cr, up 171.8% YoY; EPS (consolidated) ₹18.97`
  - `Exceptional gain of ₹41.43 Cr in standalone from embedded business transfer; VDA Infosolutions 67% acquired for ₹368.5 Cr`
  - `Q2 FY27 consolidated finance cost ₹48.0 Cr, depreciation ₹11.94 Cr, other income ₹14.42 Cr`
  - `Management's earlier targets: revenue growth and margin ahead; strong YoY growth, margin expansion, and inorganic expansion`
- **C1: local gemma4:26b-a4b, one-shot**: **3/12 wrong figures** — *Issue: PAT figures use wrong unit scale and EPS YoY comparison is incorrect*
  - `Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ`
  - `Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.0% QoQ; EPS ₹18.97 vs ₹8.88 YoY`
  - `Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.0% QoQ; PAT ₹152.90 Cr, up 170.1% YoY`
  - `Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter`
  - `Recognized ₹41.43 Cr exceptional gain from slump sale of embedded business to subsidiary`
- **D: local qwen3.8:27b, one-shot**: **2/7 wrong figures** — *Issue: PAT reported in millions as if crores and wrong EPS comparison period*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 18.4% QoQ`
  - `PAT ₹1,307.4 Cr, up 25.0% YoY; EPS ₹18.97 vs ₹15.59 a year ago`
  - `Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### GHCLTEXTIL: Press Release (Q2 FY27)
**PDF:** `data/companies/GHCLTEXTIL/filings/20261105_press_release_GHCLTEXTILES_05112026202617_GHCL_Textiles_Pressrelease_05_11_2026.pdf`  
**Judge Evaluation:** S2 is the most complete and precise without unsupported interpretation, while S3 adds unsupported commentary and S1 introduces a questionable solar expansion detail.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (15 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **2/14 wrong figures** — *Issue: states 11 MW solar expansion as current filing expansion plan*
  - `Q2 FY27 standalone revenue ₹446.0 Cr, up 31.0% YoY; H1 FY27 revenue ₹856.0 Cr, up 40.5% YoY`
  - `Q2 FY27 EBITDA ₹92.0 Cr, up 142.1% YoY; PAT ₹56.0 Cr, up 250.0% YoY vs ₹16.0 Cr YoY`
  - `Q2 FY27 PAT includes an exceptional loss of ₹27.0 Cr due to a fire incident at the Tuticorin Godown`
  - `Fabric revenue share increased to 16.4% in Q2 FY27 from 11.4% in Q2 FY26`
  - `Expansion underway: 25,000-spindle unit at full capacity, scaling knitting capacity, and developing 11 MW solar capacity`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (16 figures verified)

#### RPTECH: Press Release (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026202751_Financial_Results_Q2_2026-27.pdf`  
**Judge Evaluation:** S3 is the most numerically accurate and complete, while S1 materially misstates YoY growth and PAT figures.  
- **A: gpt-4.1, as the dashboard shows now**: **2/10 wrong figures** — *Issue: adds unsupported guidance/target commentary not present in filing*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr`
  - `PAT (consolidated) ₹130.7 Cr, up 120.8% YoY; EPS ₹18.97 vs ₹8.88 YoY; standalone PAT ₹152.9 Cr, EPS ₹23.13`
  - `standalone exceptional gain of ₹41.4 Cr from embedded business transfer`
  - `Acquired 67% of VDA Infosolutions for ₹368.5 Cr; new subsidiaries incorporated in India and overseas`
  - `Management's earlier 20% CAGR and 2.7–3.0% EBITDA margin targets exceeded; Q2 FY27 performance ahead of commitments`
- **C1: local gemma4:26b-a4b, one-shot**: **4/14 wrong figures** — *Issue: multiple growth rates are incorrect*
  - `Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ`
  - `Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY`
  - `Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY`
  - `Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter`
  - `Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary`
- **D: local qwen3.8:27b, one-shot**: **4/8 wrong figures** — *Issue: uses wrong YoY growth and misstates PAT*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 21.2% QoQ`
  - `PAT ₹1,254.7 Cr, up 21.2% YoY; EPS ₹18.97 vs ₹15.59 a year ago`
  - `Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### RPTECH: Press Release (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026203535_Financial_Results_Q2_2026-27.pdf`  
**Judge Evaluation:** S3 is the most numerically accurate and complete, while S1 materially misstates YoY growth and PAT figures.  
- **A: gpt-4.1, as the dashboard shows now**: **2/10 wrong figures** — *Issue: adds unsupported guidance/target commentary not present in filing*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr`
  - `PAT (consolidated) ₹130.7 Cr, up 120.8% YoY; EPS ₹18.97 vs ₹8.88 YoY; standalone PAT ₹152.9 Cr, EPS ₹23.13`
  - `standalone exceptional gain of ₹41.4 Cr from embedded business transfer`
  - `Acquired 67% of VDA Infosolutions for ₹368.5 Cr; new subsidiaries incorporated in India and overseas`
  - `Management's earlier 20% CAGR and 2.7–3.0% EBITDA margin targets exceeded; Q2 FY27 performance ahead of commitments`
- **C1: local gemma4:26b-a4b, one-shot**: **4/14 wrong figures** — *Issue: multiple growth rates are incorrect*
  - `Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ`
  - `Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY`
  - `Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY`
  - `Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter`
  - `Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary`
- **D: local qwen3.8:27b, one-shot**: **4/8 wrong figures** — *Issue: uses wrong YoY growth and misstates PAT*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 21.2% QoQ`
  - `PAT ₹1,254.7 Cr, up 21.2% YoY; EPS ₹18.97 vs ₹15.59 a year ago`
  - `Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### RPTECH: Press Release (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026203841_Financial_Results_Q2_2026-27.pdf`  
**Judge Evaluation:** S1 is the most accurate and balanced, while S2 contains multiple incorrect growth rates and unit errors; S3 has broader coverage but too many calculation mistakes.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (9 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **4/13 wrong figures** — *Issue: Several growth rates and PAT unit are incorrect*
  - `Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ`
  - `Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY`
  - `Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY`
  - `Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter`
  - `Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary`
- **D: local qwen3.8:27b, one-shot**: **5/7 wrong figures** — *Issue: Major growth rates and PAT unit are wrong*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 18.4% QoQ`
  - `PAT ₹1,307.4 Cr, up 25.0% YoY; EPS ₹18.97 vs ₹15.59 a year ago`
  - `Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries`
  - `A line was left out: its figure isn't in the filing — check the PDF`

#### KINGFA: Press Release (Q2 FY27)
**PDF:** `data/companies/KINGFA/filings/20261105_press_release_KINGFA_05112026205626_Performance_update_letter.pdf`  
**Judge Evaluation:** S3 best balances core financials with filing-supported industry demand context, while S2 contains major factual errors on EPS and export growth.  
- **A: gpt-4.1, as the dashboard shows now**: **1/8 wrong figures** — *Issue: Claims margins fell sharply QoQ without margin figures in the filing*
  - `Q2 FY27 revenue ₹723.1 Cr, up 55.3% YoY from ₹465.7 Cr`
  - `EPS ₹34.71`
  - `H1 FY27 revenue ₹1,411.7 Cr, up 52.2% YoY; domestic sales up 53.4%, exports up 37.2%`
  - `Auto industry volumes grew 20.4% YoY in H1 FY27, supporting demand; margins fell sharply QoQ`
  - `2 lines was left out: its figure isn't in the filing — check the PDF`
- **C1: local gemma4:26b-a4b, one-shot**: **2/7 wrong figures** — *Issue: EPS is wildly wrong at ₹0.25 and export growth figure is incorrect*
  - `Q2 FY27 revenue ₹723.08 Cr, up 55.27% YoY; H1 FY27 revenue ₹1,411.65 Cr, up 52.18% YoY`
  - `Q2 FY27 basic EPS ₹0.25 vs ₹59.19 in Q1 FY27`
  - `Domestic sales accounted for 94% of Q2 revenue; export sales grew 27.2% YoY in Q2`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: **2/11 wrong figures** — *Issue: Incorrect YoY PAT decline and unsupported claim about missing management targets*
  - `Q2 FY27 revenue ₹723.1 Cr, up 55.3% YoY and 5.0% QoQ; H1 FY27 revenue ₹1,411.7 Cr, up 52.2% YoY`
  - `Q2 FY27 PAT ₹47.0 Cr, down 41.6% YoY and 41.4% QoQ; EPS ₹34.71 vs ₹59.19 in Q1 FY27`
  - `H1 FY27 domestic sales ₹1,313.4 Cr (+53.4% YoY); export sales ₹98.3 Cr (+37.2% YoY)`
  - `Q2 FY27 results are behind management's earlier targets, with PAT and EPS declining sharply QoQ`

#### RPTECH: Press Release (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026211903_Press_Release.pdf`  
**Judge Evaluation:** S3 is the most complete and accurate on financials and strategy, while S2 contains a major EBITDA error and an unsupported statement.  
- **A: gpt-4.1, as the dashboard shows now**: 0 wrong figures (12 figures verified)
- **C1: local gemma4:26b-a4b, one-shot**: **1/5 wrong figures** — *Issue: EBITDA understated by 10x and fabricated omission comment*
  - `Q2 FY27 EBITDA ₹22.01 Cr, up 112.2% YoY; EBITDA margin 3.56%, up 106 bps YoY`
  - `Strategic expansion via 67% stake acquisition in VDA Infosolutions and JV with Restar Corporation for semiconductors`
  - `Growth driven by transition to integrated solutions across ICT, Enterprise, and Semiconductor segments`
  - `A line was left out: its figure isn't in the filing — check the PDF`
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (16 figures verified)

#### RPTECH: Presentation (Q2 FY27)
**PDF:** `data/companies/RPTECH/filings/20261105_presentation_RASHI2024_05112026212244_Investor_Presentation.pdf`  
**Judge Evaluation:** S1 stays tightly grounded in the filing with balanced positives and red flags, while S2 adds unsupported management-target commentary and S3 is incomplete.  
- **A: gpt-4.1, as the dashboard shows now**: **1/20 wrong figures** — *Issue: claims management margin targets not disclosed in filing*
  - `Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.8% YoY and 21.2% QoQ; EBITDA ₹220.1 Cr, margin 3.56% (+106 bps YoY)`
  - `PAT ₹130.7 Cr, up 120.8% YoY and 25.0% QoQ; EPS ₹18.63, up 111.5% YoY; Standalone revenue ₹5,707.5 Cr, PAT ₹152.9 Cr`
  - `H1 FY27 consolidated revenue ₹11,287.0 Cr, up 54.5% YoY; EBITDA ₹375.4 Cr, margin 3.33%; PAT ₹235.3 Cr, up 94.6% YoY`
  - `Exceptional item of ₹41.4 Cr in Q2 FY27 standalone results; Net debt to equity at 0.76x as of H1 FY27`
  - `Results ahead of management's earlier 20% CAGR and EBITDA margin targets; strong growth driven by distribution and managed services expansion`
- **C1: local gemma4:26b-a4b, one-shot**: 0 wrong figures (10 figures verified)
- **D: local qwen3.8:27b, one-shot**: 0 wrong figures (15 figures verified)

#### DBREALTY: Results (Q2 FY27)
**PDF:** `data/companies/DBREALTY/filings/20261105_results_DBR_05112026212051_Outcome_financial_results.pdf`  
**Judge Evaluation:** S3 is the most decision-useful because it includes half-year trends and legal/acquisition context, while S1 and S2 both misstate YoY PAT direction and provide less context.  
- **A: gpt-4.1, as the dashboard shows now**: **2/8 wrong figures** — *Issue: Claims PAT grew YoY when it actually fell*
  - `Q2 FY27 consolidated revenue ₹156.4 Cr, up 14.3% YoY and 41.2% QoQ; standalone revenue nil`
  - `Q2 FY27 consolidated PAT ₹8.38 Cr, up 0.8% YoY; EPS ₹0.13; Standalone PAT loss ₹23.8 Cr, EPS -₹0.44`
  - `finance cost ₹33.97 Cr, up 16.6% YoY`
  - `Impairment/credit loss reversal ₹0.30 Cr; major legal matters ongoing, no adverse impact expected`
- **C1: local gemma4:26b-a4b, one-shot**: **2/11 wrong figures** — *Issue: Incorrect YoY PAT growth calculation*
  - `Q2 FY27 consolidated revenue ₹156.42 Cr, up 14.4% YoY; H1 FY27 revenue ₹267.21 Cr, down 26.3% YoY`
  - `Consolidated PAT ₹8.38 Cr, up 11.1% YoY and up 1,171.7% QoQ from a loss of ₹1.33 Cr`
  - `Consolidated EPS ₹0.13 vs ₹0.19 YoY; H1 FY27 PAT ₹7.05 Cr vs ₹23.68 Cr YoY`
  - `Acquisition of Radius Estates and Developers by subsidiary expected to complete by December 2027; ₹66.00 Cr advance paid`
  - `Legal update: MHADA development charge demand of ₹60.45 Cr contested in Supreme Court; Salt Department land dispute pending Supreme Court admission`
- **D: local qwen3.8:27b, one-shot**: **2/8 wrong figures** — *Issue: Incorrectly states YoY PAT growth*
  - `Q2 FY27 consolidated revenue ₹156.4 Cr, up 14.7% YoY and 41.2% QoQ; H1 FY27 revenue ₹267.2 Cr`
  - `Q2 FY27 consolidated PAT ₹8.4 Cr, up 15.8% YoY; EPS ₹0.13 vs ₹0.19 a year ago`
  - `H1 FY27 consolidated PAT ₹7.1 Cr, down 70.2% YoY; H1 FY27 EPS ₹0.42 vs ₹0.42 a year ago`
  - `Acquisition of Radius Estates pending; BHGCPL share transfer awaiting lender consent`

