# Summary comparison: Thu 05 Nov 2026

52 filings (results, press releases, presentations, transcripts), each read by every model below and graded blind by gpt-5.2-chat against the filing's pages. Wrong figures = wrong / figures stated; checklist covered = items covered / items the filing contains; usefulness, readability and clarity are 1-5 averages; misleading statements are a total; ranked best = filings where it came first.

| Model used | Wrong figures | Checklist covered | Usefulness | Readability | Clarity | Misleading statements | Ranked best |
|---|---|---|---|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 47 / 701 | 307 / 358 | 4.2 | 4.2 | 4.3 | 49 | 25 |
| C1: local gemma4:26b-a4b, one-shot | 77 / 576 | 259 / 358 | 3.3 | 4.4 | 4.0 | 61 | 7 |
| D: local qwen3.8:27b, one-shot | 63 / 659 | 283 / 358 | 4.0 | 4.3 | 4.1 | 49 | 19 |

| Model used | Filings | Avg seconds per filing | Slowest |
|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 52 | 18 | 130 |
| C1: local gemma4:26b-a4b, one-shot | 52 | 36 | 72 |
| D: local qwen3.8:27b, one-shot | 52 | 179 | 351 |

## Filings

### CARYSIL: presentation Q2 FY27

CARYSIL LIMITED has informed the Exchange about Investor Presentation   
PDF: `data/companies/CARYSIL/filings/20261105_presentation_ACRYSIL_05112026000531_Carysil_Q2_FY27_PPT_v1.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S3 covers the most operational and margin context despite an odd unsupported remark, while S1 is hurt most by the incorrect PAT YoY direction.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/17, checklist 7, usefulness 4, readability 4, clarity 4, misleading 2; worst: includes unsupported note about missing line/PDF
- Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ; PAT ₹29.0 Cr, up 5.8% YoY, down 9.5% QoQ
- EBITDA ₹54.1 Cr, margin 19.4% (down 83 bps YoY); EPS ₹9.97, up 4.3% YoY; gross margin 53.9%, up 133 bps YoY
- Quartz sink capacity utilization reached 92% in Q2 FY27; stainless-steel sink at 91%; Major expansions on track for end-FY27 commissioning
- domestic business expected to triple in 3–4 years
- PAT margin compressed due to higher operating costs and growth investments; business remains steady and in line with earlier targets
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/13, checklist 6, usefulness 3, readability 5, clarity 4, misleading 1; worst: PAT YoY direction is wrong
- Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ
- Q2 FY27 consolidated EBITDA ₹54.1 Cr, up 9.3% YoY; EBITDA margin 19.4%, down 83 bps YoY
- Q2 FY27 consolidated PAT after MI ₹29.0 Cr, down 5.8% YoY and 9.7% decline QoQ
- Capacity expansions for Quartz sinks, Kitchen appliances, and Faucets remain on track for end-FY27 commissioning
- Management targets domestic business growth of 3x in next 3-4 years

**D: local qwen3.8:27b, one-shot**: wrong 2/18, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: FY28E target figures are incorrect
- Q2 FY27 consolidated revenue ₹275.7 Cr, up 14.6% YoY and 5.2% QoQ; H1 FY27 revenue ₹537.9 Cr, up 15.0% YoY
- Q2 FY27 EBITDA ₹54.1 Cr, margin 19.4% (down 83 bps YoY); PAT ₹29.0 Cr, up 5.8% YoY; EPS ₹9.97
- Quartz sink capacity expansion to 2.5 lakh units p.a. on track for end-FY27 commissioning; kitchen appliances doubling to 100,000 units p.a. on schedule
- Faucets facility expansion to 100,000 units p.a. progressing as planned; stainless-steel sink utilisation 91% in Q2 FY27
- FY28E revenue target ₹816 Cr with EBITDA margin 19%; domestic business to grow 3x in next 3-4 years

### IEX: transcript Q2 FY27

Indian Energy Exchange Limited has informed the Exchange about Transcript   
PDF: `data/tracker/filings/IEX/20261105_transcript_IEX_05112026110840_IEX_Intimation_EarningCall_Transcript_Q2_Sep26Signed.pdf`  
Checklist items in the filing: 4, 6, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S1 best balances operational metrics, demand/pricing drivers and risks with accurate figures, while S2 misses key context and includes an unsupported ICX revenue growth claim.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/13, checklist 3, usefulness 4, readability 4, clarity 4, misleading 1; worst: calls 15% FY27 guidance revenue growth instead of volume growth
- Q2 FY27 revenue for ICX stood at ₹2.3 crore, up 20.8% YoY; ICX issued 52 lakh I-RECs, up 38.4% YoY
- Power demand in Q2 FY27 grew 11.5% YoY to 502 billion units; average DAM price rose 46% YoY to ₹5.72/unit
- RTM market volume now 41% of total, DAM 35%; RTM volumes grew at 30%-35% CAGR, DAM at 2%-5%
- IEX market share in DAM and RTM remains above 99% in Q2 FY27; treasury income is in the 15%-18% range
- Management guides for 15% revenue growth for FY27, IGX volume growth 40%-50% YoY, ICX revenue growth 20%-25%

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/7, checklist 4, usefulness 3, readability 5, clarity 4, misleading 1; worst: states ICX H1 revenue growth as 15% YoY without support
- Q2 FY27 electricity demand grew 11.5% YoY to 502 billion units; peak demand reached 271 GW in summer
- IEX maintains 99%+ market share in both DAM and RTM segments
- ICX H1 FY27 revenue grew 15% YoY; H1 FY27 profit was ₹2.7 Cr
- IGX H1 FY27 volume growth reached ~70% YoY; management expects 40-50% volume growth for FY27
- Tailwinds include high demand for BESS and FDRE; headwinds include reduced REC volumes due to government buyback policy

**D: local qwen3.8:27b, one-shot**: wrong 0/14, checklist 5, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 standalone sales ₹167.1 Cr, up 8.6% YoY and 5.8% QoQ; OPM 84.6%, PAT ₹139.2 Cr, EPS ₹1.56
- H1 FY27 power demand grew 10.2% YoY to 897 billion units; Q2 demand hit record 502 billion units (+11.5% YoY)
- Weak monsoon drove Q2 DAM prices up 46% YoY to ₹5.72/unit and RTM up 49% YoY to ₹5.24/unit
- IGX volume growth ~70% in H1 FY27; ICX H1 profit ₹2.7 Cr; IEX targets 15% volume growth for FY27
- REC volumes declined due to government buyout regulation; management expects 10-15% price correction to revive buying

### BLACKBUCK: transcript Q2 FY27

BLACKBUCK LIMITED has informed the Exchange about Transcript   
PDF: `data/tracker/filings/BLACKBUCK/20261105_transcript_ZINKA2015_05112026122557_Announcement_under_Regulation_30__LODR_-Earnings_Call_Transcript.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > D > C1  
Judge: S1 is the most decision-useful because it combines headline growth with capex, telematics drivers and MDR risk commentary, while S2 is cleaner but more surface-level.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/10, checklist 8, usefulness 5, readability 4, clarity 4, misleading 0
- Q2 FY27 total income ₹253 Cr, up 51% YoY; EBITDA ₹51 Cr, up 40% YoY; PAT ₹41.4 Cr, up 42% YoY
- Revenue from operations grew 56% YoY in Q2 FY27; H1 FY27 revenue growth was 49%
- Telematics device sales drove quarter-on-quarter growth; tolling GTV was flat QoQ at ₹7,070 Cr, with transactions down 2% QoQ
- Capex for the period was ₹77.1 Cr, mainly linked to telematics growth; depreciation expense roughly doubled YoY
- AIS tailwinds and strong distribution network supported business; MDR impact from UPI expected to be close to zero

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/11, checklist 5, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses capex and risk discussion
- Q2 FY27 total income ₹253.0 Cr, up 51.0% YoY; EBITDA ₹51.0 Cr, up 40.0% YoY
- Q2 FY27 PAT ₹41.4 Cr, up 42.0% YoY; revenue from operations grew 56.0% YoY
- Tolling GTV ₹7,070.0 Cr in Q2, up 17.0% YoY; transacting customers grew 13.0% YoY to 9 lakh
- Telematics growth driving revenue; management expects seasonal growth pick-up in H2 FY27
- Management expects business as usual for H2 with growth picking up in Q3 and Q4

**D: local qwen3.8:27b, one-shot**: wrong 0/13, checklist 6, usefulness 5, readability 4, clarity 4, misleading 0; worst: omits capex and profitability detail beyond headline EBITDA/PAT
- Q2 FY27 total income ₹253 Cr, up 51% YoY; EBITDA ₹51 Cr, up 40% YoY; PAT ₹41.4 Cr, up 42% YoY
- Revenue from operations grew 56% YoY; core revenue grew 31% YoY and 11% QoQ, driven by telematics
- Transacting customers reached 9 lakh, up 13% YoY; power users (4.8 lakh) grew 20% YoY
- Tolling GTV stood at ₹7,070 Cr, up 17% YoY; Q2 is seasonally weak with expected degrowth vs Q1
- Management expects Q3 FY27 to mark the start of industry growth

### IBULLSLTD: results Q2 FY27

Indiabulls Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/IBULLSLTD/filings/20261105_results_YAARI_05112026122902_IBL_BM_Outcome_05112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 9, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete and numerically accurate, while S3 contains several incorrect growth calculations.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/15, checklist 5, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹331.84 Cr, up 40.5% YoY from ₹236.27 Cr; QoQ down 7.7% from ₹359.45 Cr
- Total expenses ₹177.50 Cr, finance cost ₹9.66 Cr, impairment on financial assets ₹4.78 Cr; depreciation ₹7.97 Cr
- PAT ₹151.12 Cr, up 100.6% YoY from ₹75.31 Cr; EPS ₹0.66 vs ₹0.00 YoY; tax expense ₹7.77 Cr
- Other income includes reversal of liabilities ₹18.10 Cr; segment results led by real estate and financing activities

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/10, checklist 4, usefulness 3, readability 4, clarity 3, misleading 3; worst: multiple growth rates are incorrect
- Q2 FY27 consolidated revenue ₹331.84 Cr, up 41.5% YoY and down 5.0% QoQ
- Consolidated PAT ₹151.12 Cr, up 100.6% YoY and up 14.2% QoQ; EPS ₹0.66 vs ₹0.00 YoY
- Real Estate segment revenue ₹167.60 Cr, up 62.3% QoQ; Asset Reconstruction revenue ₹13.61 Cr
- Company received RBI registration as a Core Investment Company on 01 October 2026

**D: local qwen3.8:27b, one-shot**: wrong 2/11, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: PAT YoY growth overstated at 200%
- Q2 FY27 consolidated revenue ₹331.84 Cr, up 40.5% YoY but down 7.4% QoQ
- PAT ₹151.12 Cr, up 200% YoY and 7.2% QoQ; EPS ₹0.66 vs ₹0.00 a year ago
- Real estate segment PBT ₹91.30 Cr vs loss of ₹16.77 Cr YoY; asset reconstruction PBT swung to loss of ₹6.84 Cr from ₹125.31 Cr profit
- Auditor flagged ₹18.10 Cr liability write-back in other income
- Standalone PAT ₹1.31 Cr vs loss of ₹65.10 Cr YoY; finance costs ₹22.60 Cr

### IBULLSLTD: press_release Q2 FY27

Indiabulls Limited has informed the Exchange regarding 'Earning Update for the quarter and half year ended September 30, 2026'.   
PDF: `data/companies/IBULLSLTD/filings/20261105_press_release_YAARI_05112026123239_EU_IB_Limited_05112026.pdf`  
Checklist items in the filing: 1, 3, 4, 5, 6, 7, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete and balanced despite one major PAT error, while S1 misstates multiple core Q2 financial metrics.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/13, checklist 6, usefulness 5, readability 4, clarity 4, misleading 1; worst: incorrect Q2 PAT figure and growth
- Q2 FY27 revenue ₹336.4 Cr, up 100% YoY; H1 FY27 revenue ₹720.8 Cr, up 101% YoY
- Q2 FY27 PAT ₹151.1 Cr, up 297% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY
- Gross Development Value (GDV) expanded to ₹27,308 Cr across 133.2 lakh sqft after a ₹3,700 Cr project addition in Q2
- ₹1,000.07 Cr preferential capital raised in H1 FY27, with ₹709 Cr promoter commitment; zero net debt maintained
- Proposed Fintech Cloud acquisition terminated by mutual consent; development pipeline may expand to ₹30,000 Cr GDV in Q3

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/9, checklist 5, usefulness 3, readability 4, clarity 4, misleading 2; worst: incorrect Q2 revenue and PAT figures
- Q2 FY27 revenue ₹359.8 Cr, up 100.0% YoY; Q2 FY27 PAT ₹151.1 Cr, up 100.0% YoY
- H1 FY27 revenue ₹720.8 Cr; H1 FY27 PAT ₹292.1 Cr, up 297.0% YoY
- GDV expanded to ₹27,308 Cr, including ₹3,700 Cr addition from Dwarka Expressway project
- Management expects to expand development pipeline to approximately ₹30,000 Cr GDV during this quarter

**D: local qwen3.8:27b, one-shot**: wrong 3/14, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: incorrect PAT and H1 revenue growth figures
- Q2 FY27 consolidated revenue ₹336.4 Cr, up 100% YoY; H1 FY27 revenue ₹720.8 Cr, up 31% YoY
- Q2 FY27 PAT ₹151.1 Cr, up 297% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY
- Total GDV expanded to ₹27,308 Cr across 133.2 L sqft, including a new ₹3,700 Cr Dwarka Expressway project
- Q2 FY27 bookings ₹3,060 Cr and collections ₹541 Cr; 1,018 units sold across 23.85 L sqft
- Company maintains zero net debt; terminated proposed acquisition of Fintech Cloud Private Limited by mutual consent

### IBULLSLTD: results Q2 FY27

Indiabulls Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Press Release w.r.t the Financial Results of the Company for the quarter and half year ended Sep  
PDF: `data/companies/IBULLSLTD/filings/20261105_results_YAARI_05112026123758_PR_IB_Limited_05112026.pdf`  
Checklist items in the filing: 1, 3, 4, 5, 6, 7, 10  
Ranking: A > C1 > D  
Judge: S1 is the most complete operationally and financially, S2 adds forward GDV guidance, while S3 introduces an unsupported consolidated label and unnecessary commentary.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 revenue ₹336.4 Cr, up 31% YoY; PAT ₹151.1 Cr, up 101% YoY
- H1 FY27 revenue ₹720.8 Cr, up 100% YoY; PAT ₹292.1 Cr, up 297% YoY
- Company received ₹250 Cr equity, maintaining zero net debt position
- Real estate GDV pipeline expanded to ₹27,308 Cr across 13 projects; new Dwarka Expressway project added (GDV ₹3,700 Cr)
- Broking business added 19,034 new clients, up 149% YoY; client activation rate rose to 34.7% from 23.0% in Q2 FY26

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0; worst: omits equity raise and zero net debt
- Q2 FY27 revenue ₹336.4 Cr, up 31.0% YoY; H1 FY27 revenue ₹720.8 Cr, up 100.0% YoY
- Q2 FY27 PAT ₹151.1 Cr, up 101.0% YoY; H1 FY27 PAT ₹292.1 Cr, up 297.0% YoY
- Real estate GDV portfolio at ₹27,308 Cr across 13 projects; FY27 pipeline at ₹11,714 Cr
- Management expects real estate development pipeline to expand to approximately ₹30,000 Cr GDV during this quarter
- Broking business client base reached 9.8 lakh, with 19,034 new clients added in the period

**D: local qwen3.8:27b, one-shot**: wrong 1/15, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: states consolidated results though filing does not specify consolidated
- Q2 FY27 consolidated revenue ₹336.4 Cr, up 31% YoY; H1 FY27 revenue ₹720.8 Cr, up 100% YoY
- Q2 FY27 PAT ₹151.1 Cr, up 101% YoY; H1 FY27 PAT ₹292.1 Cr, up 297% YoY
- Real estate GDV pipeline expanded to ₹27,308 Cr across 13 projects; Q2 bookings ₹3,060 Cr, collections ₹541 Cr
- Company received ₹250 Cr equity funding, maintaining zero net debt; broking clients up 149% YoY to 9.8 lakh
- Acquisition of Fintech Cloud Private Limited terminated; no specific financial guidance provided for FY27

### ZTECH: press_release Q2FY27

Z-Tech (India) Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Work order from M/s. Afcons Infrastructure Limited".   
PDF: `data/companies/ZTECH-SM/filings/20261105_press_release_ZTECH_05112026133957_enhancement_of_work_order-afcons.pdf`  
Checklist items in the filing: 5, 8  
Ranking: C1 > D > A  
Judge: S3 is best because it clearly states the filing is an enhanced Afcons work order, while all summaries miss the key ₹5.10 crore figure.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/0, checklist 2, usefulness 2, readability 3, clarity 2, misleading 1; worst: omits the ₹5.10 crore revised order value
- Scope includes construction-supply, supervision, and installation of prefabricated vertical drains (PVD)
- Management expects the order to contribute positively to revenue and growth in coming quarters
- Successful execution may lead to further opportunities with Afcons and in the infrastructure sector
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/0, checklist 2, usefulness 3, readability 4, clarity 3, misleading 1; worst: omits the ₹5.10 crore revised order value
- Ztech India announced an enhancement of a work order from Afcons Infrastructure Limited
- The project involves EPC mode construction, supply, supervision, and installation of Prefabricated Vertical Drains (PVD)
- Management expects the order to contribute positively to revenue and growth in coming quarters
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/0, checklist 2, usefulness 2, readability 4, clarity 2, misleading 1; worst: omits the ₹5.10 crore revised order value and enhancement detail
- The order covers construction, supply, and installation of Prefabricated Vertical Drains at MTRN on EPC mode
- Management views the engagement as a significant opportunity to demonstrate technical capabilities and execution quality
- The order is expected to contribute positively to revenue and growth in coming quarters
- A line was left out: its figure isn't in the filing — check the PDF

### BCONCEPTS: results Q2 FY27

Brand Concepts Limited has submitted to the Exchange, the Unaudited Financial Results (Standalone & Consolidated) for the Quarter and Half Year ended 30.09.2026   
PDF: `data/companies/BCONCEPTS/filings/20261105_results_BCONCEPTS_05112026133940_Outcome05112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > D > C1  
Judge: S1 at least gets several core quarterly figures and the no-deviation disclosure right, while S2 and especially S3 contain multiple materially incorrect growth and profit numbers.

**A: gpt-4.1, as the dashboard shows now**: wrong 4/10, checklist 5, usefulness 3, readability 4, clarity 4, misleading 3; worst: Claims PAT rose YoY though it actually fell sharply
- Q2 FY27 consolidated revenue ₹96.96 Cr, up 24% YoY and 20% QoQ; standalone revenue ₹96.96 Cr
- PAT for Q2 FY27 at ₹4.08 Cr consolidated, up from ₹2.34 Cr YoY; EPS ₹0.86 vs ₹1.88 YoY
- OPM (PBT/revenue) improved to 1.5% from 2.7% YoY; finance cost rose to ₹5.10 Cr
- no deviations in use of preferential issue proceeds
- Quarter in line with management's earlier targets on margin and revenue growth

**C1: local gemma4:26b-a4b, one-shot**: wrong 8/9, checklist 4, usefulness 1, readability 4, clarity 3, misleading 5; worst: Most financial figures are materially incorrect
- Q2 FY27 consolidated revenue ₹80.70 Cr, up 1.5% YoY; H1 FY27 revenue ₹175.77 Cr, up 1.5% YoY
- Consolidated PAT ₹4.09 Cr, down 88.7% YoY; EPS ₹0.04 vs ₹0.38 YoY
- Standalone Q2 FY27 PAT ₹1.00 Cr, up 141.2% YoY from a loss of ₹(2.90) Cr
- Group share of loss from associate 7E Wellness Private Limited was ₹19.94 Lakhs for Q2 FY27

**D: local qwen3.8:27b, one-shot**: wrong 4/7, checklist 3, usefulness 2, readability 3, clarity 3, misleading 3; worst: Invented YoY growth and PAT improvement figures
- Q2 FY27 consolidated revenue ₹96.21 Cr, up 21.2% YoY and 20.7% QoQ; H1 FY27 ₹175.77 Cr, up 4.4% YoY
- H1 FY27 consolidated PAT ₹1.41 Cr, up 135.5% YoY; Q2 FY27 OPM 1.5% vs 2.7% YoY
- Q2 FY27 results are in line with management's earlier targets for margin improvement and revenue growth
- A line was left out: its figure isn't in the filing — check the PDF

### GHCLTEXTIL: results Q2 FY27

Ghcl Textiles Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/GHCLTEXTIL/filings/20261105_results_GHCLTEXTILES_05112026134111_GHCL_Textiles_outcome_31st_BM_05_11_2026_signed.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > D > C1  
Judge: S1 is fully accurate and captures the key exceptional loss and expansion plans, while S2 has a minor calculation error and S3 materially misstates PAT trend.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 standalone revenue ₹445.5 Cr, up 31.8% YoY and 8.9% QoQ; PAT ₹35.8 Cr, up 124% YoY, down 8.9% QoQ
- exceptional loss of ₹26.8 Cr due to fire at Tuticorin warehouse, insurance claim pending
- EPS for Q2 FY27 at ₹3.75 vs ₹1.68 YoY; H1 FY27 PAT ₹75.2 Cr vs ₹29.5 Cr YoY
- Board approved ₹415.25 Cr capex for new spinning unit (58,368 spindles) at Manaparai, Tamil Nadu
- Company allotted 56.12 acres under PM MITRA scheme for new textile facility; project to benefit from government incentives and integrated infra

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/9, checklist 6, usefulness 2, readability 4, clarity 3, misleading 2; worst: Claims PAT grew QoQ despite actual decline
- Q2 FY27 standalone revenue ₹445.53 Cr, up 31.8% YoY and 9.3% QoQ
- Q2 FY27 PAT ₹35.84 Cr, up 123.9% YoY and 9.4% QoQ due to ₹26.78 Cr fire loss
- Management approved additional capex of ₹415.25 Cr for FY27 for a new spinning unit
- New facility at Manaparai, Tamil Nadu to have 58,368 spindles
- Fire incident at Tuticorin godown on 1 Aug 2026 caused ₹26.78 Cr exceptional loss

**D: local qwen3.8:27b, one-shot**: wrong 1/14, checklist 7, usefulness 4, readability 5, clarity 4, misleading 1; worst: Incorrect QoQ PAT decline percentage
- Standalone Q2 FY27 revenue ₹445.5 Cr, up 31.8% YoY and 8.9% QoQ
- PAT ₹35.8 Cr, up 123.8% YoY but down 9.2% QoQ; EPS ₹3.75 vs ₹1.68 YoY
- Exceptional loss of ₹26.8 Cr from a fire incident at Tuticorin godown reduced PBT to ₹47.7 Cr
- Board approved additional capex of ₹415.25 Cr for a new 58,368 spindle unit at Manaparai
- Company allotted 56.12 acres under PM MITRA scheme in Virudhunagar for future expansion

### DANISH: presentation H1 FY27

Danish Power Limited has informed the Exchange about Investor Presentation   
PDF: `data/tracker/filings/DANISH/20261105_presentation_DANISH_05112026135342_Investor_Presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: D > A > C1  
Judge: S1 was the most complete and balanced on growth, margins, order book, capex and industry drivers, while S2 was concise but omitted key context on tailwinds and risks.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 9, usefulness 5, readability 4, clarity 4, misleading 1; worst: calls H1 performance a 'quarter' and adds unsupported comment about earlier targets
- H1 FY27 consolidated revenue ₹291.93 crore, up 38% YoY; EBITDA ₹55.73 crore, margin 19.09%, PAT ₹37.72 crore
- Exports rose to 13% of revenue in H1 FY27 from 8% in FY26; Europe and Middle East are now largest export markets
- Order book over ₹600 crore as of Sep 2026, to be executed in 6–9 months; FY27 topline guidance ₹700 crore+ with similar margins
- Announced ₹200 crore capex for 15,000 MVA expansion, taking total capacity to 26,000 MVA; site work begins Dec 2026
- Quarter in line with management's earlier targets; margin protected despite global challenges from West Asia war

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0; worst: omits tailwinds and risks
- H1 FY27 consolidated revenue ₹291.93 Cr, up 38.0% YoY; EBITDA ₹55.73 Cr at 19.09% margin
- H1 FY27 PAT ₹37.72 Cr, up 32.0% YoY; EPS ₹38.30 vs ₹28.94 YoY
- Confirmed order book exceeds ₹600 Cr for execution over next 6-9 months
- Management targets FY27 revenue of ₹700+ Cr with similar margins
- New ₹200 Cr capex announced for 400kV transformer capacity expansion

**D: local qwen3.8:27b, one-shot**: wrong 0/21, checklist 9, usefulness 5, readability 4, clarity 5, misleading 0
- H1 FY27 consolidated revenue ₹291.93 Cr, up 38% YoY; EBITDA ₹55.73 Cr at 19.1% margin, up 140 bps YoY
- PAT ₹37.72 Cr, up 32% YoY; EPS ₹38.30, up 30% YoY; PAT margin 12.9%, down 50 bps YoY
- Order book >₹600 Cr as of Sep 2026, execution over 6-9 months; FY27 topline guidance ₹700 Cr+
- Capex ₹200 Cr for 15,000 MVA 400 kV capacity, site work Dec 2026; exports rose to 13% of revenue
- Tailwinds: strong global demand, China+1 shift; headwinds: West Asia war, margin pressure

### GHCLTEXTIL: results Q2 FY27

integrated financial results for Q2FY27   
PDF: `data/companies/GHCLTEXTIL/filings/20261105_results_GHCLTEXTILES_05112026135417_GHCL_Textiles_integrtaedresults_31st_BM_05_11_2026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete and accurate with expense details and risks, while S3 contains incorrect QoQ calculations and PAT direction.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 6, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 standalone revenue ₹445.53 Cr, up 31.8% YoY and 8.9% QoQ; other income ₹0.43 Cr
- Expenses ₹371.48 Cr; finance cost ₹1.52 Cr, depreciation ₹15.72 Cr
- PAT ₹35.84 Cr, up 123.9% YoY; EPS ₹3.75 vs ₹1.68 YoY; exceptional loss ₹26.78 Cr from fire
- ₹31.05 Cr paid for PM MITRA Park land; project to support future capacity expansion
- Fire at Tuticorin godown led to ₹26.78 Cr exceptional loss; insurance claim pending assessment

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/13, checklist 5, usefulness 3, readability 5, clarity 4, misleading 2; worst: incorrect QoQ growth and PAT direction
- Q2 FY27 revenue ₹445.53 Cr, up 31.8% YoY and 9.3% QoQ
- Q2 FY27 PAT ₹35.84 Cr, up 123.9% YoY and 9.1% QoQ due to ₹26.78 Cr fire loss
- H1 FY27 revenue ₹854.47 Cr, up 41.1% YoY; H1 FY27 PAT ₹75.19 Cr, up 154.6% YoY
- Company acquired 56.12 acres in Tamil Nadu under PM MITRA scheme for new facility
- Fire incident at Tuticorin godown on 1 Aug 2026 caused ₹26.78 Cr exceptional loss

**D: local qwen3.8:27b, one-shot**: wrong 0/12, checklist 5, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 standalone revenue ₹445.5 Cr, up 31.8% YoY and 8.9% QoQ
- PAT ₹35.8 Cr, up 123.8% YoY but down 9.0% QoQ; EPS ₹3.75 vs ₹1.68 YoY
- Exceptional loss of ₹26.8 Cr from a fire incident at Tuticorin godown reduced PBT to ₹47.7 Cr
- PM MITRA Park land allotment of 56.12 acres in Virudhunagar; ₹31.1 Cr paid, lease deed pending

### GHCLTEXTIL: presentation Q2 FY27

Ghcl Textiles Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/GHCLTEXTIL/filings/20261105_presentation_GHCLTEXTILES_05112026140152_Invester_meet_Presentation_Q2FY27_05_11_2026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > C1 > D  
Judge: S3 best combines financial performance with operational and sector context without factual errors, while S1 and S2 both contain adjusted-PAT phrasing issues.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 revenue ₹446 Cr, up 31% YoY and 9% QoQ; EBITDA ₹92 Cr, margin 20.6% (+935 bps YoY)
- PAT ₹36 Cr, up 124% YoY; adjusted PAT ₹56 Cr (+249% YoY), adjusted for ₹27 Cr exceptional loss due to fire
- Fabric revenue share rose to 16.4%; capacity utilization at 99%; Domestic revenue ₹412 Cr, exports ₹34 Cr
- Board approved new spinning and solar expansion; PM MITRA Park land allotted, project cost ₹300 Cr
- FY30 guidance: ₹2,500 Cr revenue, 15–18% EBITDA margin; sector tailwinds from FTAs and duty waivers

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/18, checklist 7, usefulness 4, readability 5, clarity 4, misleading 1; worst: Says adjusted PAT includes exceptional loss instead of excluding it
- Q2 FY27 revenue ₹446.0 Cr, up 31.0% YoY and 9.0% QoQ; H1 FY27 revenue ₹856.0 Cr, up 40.0% YoY
- Q2 FY27 EBITDA ₹92.0 Cr, up 141.0% YoY; EBITDA margin 20.6%, up 935 bps YoY
- Q2 FY27 PAT ₹36.0 Cr, up 124.0% YoY; Adjusted PAT ₹56.0 Cr (includes ₹27 Cr exceptional loss from fire)
- Management targets ₹2,500 Cr revenue and 15-18% EBITDA margin by FY30
- Ongoing capex includes 19 knitting machines by Q3 FY27 and 11 MW solar capacity by Dec 2026

**D: local qwen3.8:27b, one-shot**: wrong 1/18, checklist 7, usefulness 4, readability 5, clarity 3, misleading 1; worst: Mixes reported PAT with adjusted PAT margin
- Q2 FY27 consolidated revenue ₹446 Cr, up 31% YoY and 9% QoQ; H1 FY27 revenue ₹856 Cr, up 40% YoY
- Q2 FY27 EBITDA ₹92 Cr (20.6% margin), up 141% YoY; PAT ₹36 Cr (12.5% adjusted margin), up 124% YoY
- Exceptional loss of ₹27 Cr from a godown fire reduced reported PAT; adjusted PAT was ₹56 Cr
- H1 FY27 capex ₹52 Cr; gross debt ₹60 Cr; net debt/equity 0.03x as of 30-Sep-26
- FY30 target: ₹2,500 Cr revenue and 15-18% EBITDA margin via vertical integration and green energy

### SAFARI: results Q2 FY27

Safari Industries (India) Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/tracker/filings/SAFARI/20261105_results_SAFARIIND_05112026140552_BMOutcomev2.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 10  
Ranking: A > D > C1  
Judge: S1 is the most complete and accurate with operating details and capex context, while S3 contains several material calculation and period-mix errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/13, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹582.22 Cr, up 9.1% YoY and down 1.1% QoQ; PAT ₹36.93 Cr, down 21.3% YoY, EPS ₹7.54
- Expenses rose to ₹543.78 Cr, up 13.5% YoY; finance cost ₹2.44 Cr, depreciation ₹18.84 Cr, other income ₹7.23 Cr
- Interim dividend of ₹2 per share declared for FY27; capex approved ₹170 Cr for parent, ₹60 Cr for subsidiary SML
- SML capacity to rise from 10 lakh to 16 lakh pieces/month by June 2028; rationale is increased demand and growth

**C1: local gemma4:26b-a4b, one-shot**: wrong 5/10, checklist 6, usefulness 1, readability 4, clarity 2, misleading 3; worst: Multiple incorrect growth rates and mixes Q2 with H1 PAT
- Q2 FY27 consolidated revenue ₹582.2 Cr, down 0.6% YoY and 4.1% QoQ; H1 FY27 revenue ₹1,170.8 Cr, up 5.5% YoY
- Consolidated PAT ₹84.7 Cr, up 14.5% YoY and 14.5% QoQ; EPS ₹7.54 vs ₹9.58 YoY
- Approved capex of up to ₹170 Cr for Company and ₹60 Cr for subsidiary SML to enhance capacity to 16 Lacs pieces/month by June 2028
- Declared interim dividend of ₹2 per share (100%) for FY27

**D: local qwen3.8:27b, one-shot**: wrong 0/10, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: No operating margin or expense commentary
- Q2 FY27 consolidated revenue ₹582.2 Cr, up 9.2% YoY but down 1.1% QoQ
- PAT ₹36.9 Cr, down 21.3% YoY and 22.7% QoQ; EPS ₹7.54 vs ₹9.58 YoY
- Board approved ₹170 Cr capex for parent and ₹60 Cr for SML subsidiary
- SML capacity to rise by 6 Lakh pieces/month by June 2028
- Interim dividend of ₹2 per share declared for FY27

### TEGA: results Q2 FY27

Tega Industries Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/tracker/filings/TEGA/20261105_results_TEGA_05112026145213_Intimation_Outcome_Board_Meeting_sd.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > D > C1  
Judge: S1 is the most decision-useful because it captures acquisition impact and financing pressure despite minor errors, while S2 contains a major wrong revenue trend and S3 introduces an unsupported margin figure.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/12, checklist 5, usefulness 5, readability 4, clarity 4, misleading 2; worst: misstates one-time acquisition expense as Q2 instead of H1
- Q2 FY27 consolidated revenue ₹4,254.0 Cr, up 953% YoY from ₹405.4 Cr, driven by Molycop acquisition; standalone revenue ₹202.7 Cr
- Q2 FY27 consolidated PAT loss ₹58.8 Cr vs profit ₹44.9 Cr YoY; EPS -6.32 vs 6.75; standalone PAT loss ₹2.3 Cr
- Q2 saw one-time Molycop acquisition expenses of ₹257.6 Cr; finance costs surged to ₹291.9 Cr
- Molycop added ₹5,063.2 Cr revenue in H1 FY27; assets rose ₹20,404 Cr, liabilities ₹16,789 Cr post-acquisition

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/8, checklist 4, usefulness 3, readability 4, clarity 4, misleading 2; worst: incorrectly says revenue fell YoY
- Q2 FY27 consolidated revenue ₹4,254.04 Cr, down 17.2% YoY; H1 FY27 revenue ₹5,977.48 Cr, up 15.1% YoY
- Q2 FY27 consolidated PAT loss of ₹58.77 Cr, compared to profit of ₹44.94 Cr in Q2 FY26; H1 FY27 PAT loss of ₹167.03 Cr
- Consolidated results impacted by Molycop Group acquisition; one-time expenses of ₹257.55 Cr recognized for H1 FY27
- Molycop acquisition contributed ₹5,063.22 Cr to H1 FY27 revenue; Group now operates in three segments: Grinding Media, Consumables-Others, and Equipments

**D: local qwen3.8:27b, one-shot**: wrong 2/10, checklist 5, usefulness 4, readability 3, clarity 3, misleading 2; worst: states unsupported EBITDA margin
- Q2 FY27 consolidated revenue ₹4,254.0 Cr, up 951% YoY and 147% QoQ, driven by Molycop acquisition
- PAT loss ₹58.8 Cr vs profit ₹44.9 Cr YoY; EPS -₹6.32 vs ₹6.75; EBITDA margin 11.6%
- One-time acquisition costs of ₹257.6 Cr (H1) and ₹66.6 Cr (Q2) impacted profitability
- A line was left out: its figure isn't in the filing — check the PDF

### APOLLOPIPE: results Q2 FY27

Apollo Pipes Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/APOLLOPIPE/filings/20261105_results_APOLLOPIPE_05112026145418_OutcomeofBM05112026Signed.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: D > A > C1  
Judge: S1 stayed closest to the filing with concise financials, while S2 added more detail but introduced incorrect margin data and S3 contained a materially wrong comparison on prior-year profitability.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/18, checklist 5, usefulness 4, readability 3, clarity 4, misleading 1; worst: incorrect margin figures
- Q2 FY27 consolidated revenue ₹309.6 Cr, up 31.4% YoY and 4.8% QoQ; standalone revenue ₹253.0 Cr, up 30.3% YoY
- Q2 FY27 consolidated PAT ₹0.63 Cr (vs ₹1.39 Cr YoY, loss ₹11.1 Cr QoQ); standalone PAT ₹5.50 Cr (vs ₹2.07 Cr YoY, loss ₹4.40 Cr QoQ)
- Q2 FY27 consolidated EBITDA margin 3.9% (vs 6.7% YoY, 1.0% QoQ); standalone OPM 4.9% (vs 6.7% YoY, 1.0% QoQ)
- Major capex: ₹76.5 Cr spent H1 FY27 (standalone), ₹88.3 Cr (consolidated); ₹82.5 Cr received from warrants in Oct 2026
- Quarter in line with management's earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/6, checklist 4, usefulness 3, readability 5, clarity 4, misleading 2; worst: claims Q2 FY26 was a loss
- Q2 FY27 consolidated revenue ₹309.64 Cr, up 31.4% YoY and 4.8% QoQ
- Consolidated PAT ₹63.09 Lakh, down 54.1% YoY and turned from loss in Q2 FY26
- Consolidated EPS ₹0.14 vs ₹0.31 in Q2 FY26
- Group incorporated Apollo Ceramics Limited and acquired 76% interest in Mazzinni Tiles LLP during the quarter
- Management's earlier capacity target of 288,000 tons by FY28 remains in progress

**D: local qwen3.8:27b, one-shot**: wrong 1/11, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: incorrect OPM figure
- Q2 FY27 consolidated revenue ₹309.6 Cr, up 31.4% YoY and 4.8% QoQ
- PAT ₹0.6 Cr vs ₹1.4 Cr YoY; EPS ₹0.14 vs ₹0.31; OPM 0.2% vs 1.7% YoY
- H1 FY27 revenue ₹605.1 Cr, up 18.5% YoY; PAT loss ₹10.5 Cr vs profit ₹9.5 Cr
- Acquired 76% stake in Mazzini Tiles LLP for ₹40.4 Cr; goodwill ₹14.4 Cr
- no capacity expansion update

### APOLLOPIPE: presentation Q2 FY27

Apollo Pipes Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/APOLLOPIPE/filings/20261105_presentation_APOLLOPIPE_05112026145814_Merged_Intimation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete and balanced on financials, guidance and operating context, while S1 contains an incorrect PAT QoQ figure and an unsupported remark.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/19, checklist 9, usefulness 5, readability 4, clarity 5, misleading 1; worst: Claims margin recovery met earlier targets without support from filing
- Q2 FY27 consolidated revenue ₹309.6 Cr, up 31% YoY and 5% QoQ; sales volume 24,501 tons, up 13% YoY, flat QoQ
- EBITDA ₹11.5 Cr, down 27% YoY, margin 3.7% (down 297 bps YoY, up 268 bps QoQ); PAT ₹2.0 Cr, up from ₹-8.6 Cr in Q1 FY27
- H1 FY27 revenue ₹605.1 Cr, up 18% YoY; EBITDA ₹14.5 Cr, down 60% YoY; H1 PAT loss ₹6.6 Cr vs profit ₹9.8 Cr YoY
- Capacity at 2,40,000 tons; on track to reach 2,88,000 tons in 2 years; Targeting 25%+ revenue CAGR over next 3 years
- Tailwinds: government MIP on PVC resin, infra/housing push; headwinds: raw material volatility, weak H1 margins; Q2 margin recovery meets management's earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/15, checklist 8, usefulness 4, readability 4, clarity 4, misleading 2; worst: Incorrect PAT QoQ figure and unsupported missing-line comment
- Q2 FY27 consolidated revenue ₹310.0 Cr, up 31.0% YoY and 5.0% QoQ; H1 FY27 revenue ₹605.1 Cr, up 18.0% YoY
- EBITDA ₹11.5 Cr, down 27.0% YoY and 278.0% QoQ; EBITDA margin 3.7%, down 297 bps YoY
- Consolidated PAT ₹2.0 Cr, up 24.0% YoY and 184.0% QoQ
- Management targets 25%+ revenue growth CAGR over next three years and capacity expansion to 288,000 MTPA
- Tailwinds include government push for water management and housing; headwinds include geopolitical uncertainty affecting raw materials
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/14, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0; worst: Misses industry tailwinds and management commentary on demand/pricing
- Q2 FY27 consolidated revenue ₹309.6 Cr, up 31% YoY and 5% QoQ; sales volume 24,501 MT, up 13% YoY
- EBITDA ₹11.5 Cr, down 27% YoY; margin 3.7%, up 268 bps QoQ but down 297 bps YoY
- PAT ₹2.0 Cr, up 24% YoY from a loss of ₹8.6 Cr in Q1 FY27
- H1 FY27 net debt ₹98 Cr vs ₹40 Cr in FY26; capex ₹45 Cr in H1 FY27
- Management targets 25%+ revenue CAGR over three years and 288,000 Ton capacity in two years

### AKUMS: transcript Q2 FY27

Akums Drugs and Pharmaceuticals Limited has informed the Exchange about Transcript   
PDF: `data/companies/AKUMS/filings/20261105_transcript_NSEAKUMS10_05112026150415_AKUMSEARNINGTRANSCRIPT.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10  
Ranking: D > C1 > A  
Judge: S2 is the most complete and numerically accurate, while S3 includes multiple incorrect growth and margin calculations.

**A: gpt-4.1, as the dashboard shows now**: wrong 3/14, checklist 8, usefulness 3, readability 4, clarity 4, misleading 2; worst: Incorrect PAT growth and margin change figures
- Q2 FY27 consolidated revenue grew over 30% YoY to ₹1,342.4 Cr; sequential growth was 15%
- EBITDA more than doubled YoY; margin at 14.5% (down 50 bps YoY, down 50 bps QoQ); PAT rose 38% YoY to ₹112.8 Cr
- CDMO business volume grew over 20% YoY for the fourth straight quarter; utilization above 50%
- Baddi plant Phase 1 (6 bn units) to be operational by Q1 FY28; Zambia JV supplies to start Q4 FY27, revenue to be booked Q1 FY28
- No specific revenue or margin guidance; management reiterates strong order book, healthy cash flow, and continued investment in capacity and R&D

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 6, usefulness 4, readability 5, clarity 4, misleading 0; worst: Misses PAT/EPS and margin details
- Q2 FY27 revenue grew >30% YoY and 15% QoQ; EBITDA more than doubled YoY and increased 11.5% QoQ
- CDMO volume growth exceeded 20% for the last 4 quarters; domestic branded revenue grew 8% YoY
- Zambia JV revenue of $25 million expected to be booked in Q1 FY28 following Q4 FY27 dispatch
- Baddi facility Phase 1 (6 billion units capacity) to be operational by Q1 FY28; expected to contribute 10-15% of CDMO revenue in 3 years
- API segment moving towards EBITDA breakeven; trade generics remained EBITDA positive for the third straight quarter

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 8, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹1,342.4 Cr, up 30% YoY and 15% QoQ; EBITDA margin 14.5%
- PAT ₹112.8 Cr, up 162% YoY; EPS ₹7.37 vs ₹2.59 a year ago
- CDMO volume growth >20% YoY; order book visibility 60 days; Baddi Phase 1 (6bn units) operational Q1 FY28
- Zambia JV commercial supplies dispatch Q4 FY27, revenue booking Q1 FY28; Europe CDMO supplies FY28
- H1 FY27 capex ₹210 Cr incl; Oriflame acquisition (₹56 Cr) and Baddi plant (₹43 Cr)

### MARINE: press_release Q2 FY27

Marine Electricals (India) Limited has informed the Exchange about General Updates   
PDF: `data/tracker/filings/MARINE/20261105_press_release_MARINE_05112026152829_Signed_Press_Release.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 8  
Ranking: D > C1 > A  
Judge: S2 best balances key financials, order visibility, segment growth and capacity expansion with concise readability, while S1 omits business tailwinds.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: Misses segment tailwinds and demand drivers
- Q2 FY27 consolidated revenue rose 82% YoY to ₹405 Cr; H1 FY27 revenue up 71% YoY to ₹664 Cr
- Q2 FY27 EBITDA grew 78% YoY to ₹53 Cr; PAT increased 93% YoY to ₹32 Cr
- Order inflow in Q2 FY27 was ₹2,059 Cr; order book as of 30 Sep 2026 reached ₹3,514 Cr, up 386% YoY
- Sixth manufacturing facility inaugurated in Goa, expected to triple overall capacity

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0; worst: More verbose and repetitive than necessary
- Q2 FY27 revenue ₹405.0 Cr, up 82.0% YoY; H1 FY27 revenue ₹664.0 Cr, up 71.0% YoY
- Q2 FY27 EBITDA ₹53.0 Cr, up 78.0% YoY; PAT ₹32.0 Cr, up 93.0% YoY
- Order book ₹3,514.0 Cr as of 30 Sep 2026, up 386.0% YoY; Q2 order inflow ₹2,059.0 Cr
- Inaugurated sixth manufacturing facility in Goa to triple overall manufacturing capacity
- Tailwinds include data centre demand and naval modernization; growth driven by industrial infrastructure

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹405 Cr, up 82% YoY; H1 FY27 revenue ₹664 Cr, up 71% YoY
- Q2 FY27 EBITDA ₹53 Cr (up 78% YoY) and PAT ₹32 Cr (up 93% YoY); H1 FY27 PAT ₹50 Cr
- New orders ₹2,059 Cr in Q2 FY27; order book ₹3,514 Cr as of 30 Sep 2026, up 386% YoY
- Industry segment revenue grew 164% YoY in Q2; Marine segment grew 16% YoY
- New Goa facility inaugurated to triple manufacturing capacity for data centre PTUs and Shore Conversion Systems

### AURIONPRO: transcript Q2 FY27

Aurionpro Solutions Limited has informed the Exchange about Transcript of Earnings call held on November 02, 2026.   
PDF: `data/companies/AURIONPRO/filings/20261105_transcript_AURIONPRO_05112026153420_ASL_Earnings_Call_Transcript_sd.pdf`  
Checklist items in the filing: 1, 2, 3, 5, 6, 7, 8, 9, 10  
Ranking: A > C1 > D  
Judge: S2 is the only summary that combines core Q2 financial metrics with order book and guidance details, while S3 is qualitative and misses revenue/PAT specifics.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹415.0 Cr, up 16% QoQ from ₹358.1 Cr in Q1 FY27
- EBITDA margin at 17.2%, flat QoQ; PAT ₹49.0 Cr, up from ₹45.9 Cr in Q1 FY27
- Order book exceeds ₹2,000 Cr as of 2026-11-05; 70–75% executable in next 4–6 quarters
- Data center business order book now over 30% of total; expected to grow 70–80% in FY27
- Management guides for 17–18% EBITDA margin band for FY27–FY28; H2 expected stronger than H1

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/4, checklist 5, usefulness 3, readability 5, clarity 4, misleading 0; worst: omits key financial performance figures
- H1 FY27 order book exceeds ₹2,000 Cr, with data center segment contributing over 30%
- Management expects H2 FY27 to be stronger than H1 FY27 with accelerating execution
- R&D intensity peaked in H1 FY27 and is expected to moderate in H2 FY27
- Data center business expected to grow 70-80% this year, impacting enterprise margin mix
- Management expects enterprise margins to stay at current levels despite mix changes

**D: local qwen3.8:27b, one-shot**: wrong 0/0, checklist 0, usefulness 1, readability 1, clarity 1, misleading 0; worst: empty summary
- (empty)

### TRACXN: transcript Q2 FY27

Tracxn Technologies Limited has informed the Exchange about Transcript   
PDF: `data/tracker/filings/TRACXN/20261105_transcript_TRACXN_05112026160528_TranscriptofEarningcall.pdf`  
Checklist items in the filing: 1, 2, 4, 6, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S2 best balances operational execution, financial metrics, and forward guidance, while S1 is much thinner and misses several important investment signals.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 5, usefulness 5, readability 4, clarity 5, misleading 0; worst: Omits sales team expansion and operational execution details
- Q2 FY27 revenue was ₹21.3 crore, up 0.9% YoY and 0.9% QoQ; H1 FY27 revenue from outside India was 48%
- Total expenses for H1 FY27 were ₹52.7 crore; FCF for H1 FY27 was negative ₹6.1 crore; cash and equivalents at ₹86 crore
- Customer accounts grew 13% YoY to 2,419; users up 16% YoY to 6,854; deferred revenue at Q2 end was ₹38.1 crore, up 9% YoY
- India revenue grew nearly 7% QoQ in Q2 FY27 (annualised 30%); investment banks vertical grew 11% QoQ (annualised 40%+)
- Management expects growth acceleration as more business units reach scale-up phase; cost growth to return to low single digits after one-time step-up

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/10, checklist 3, usefulness 3, readability 5, clarity 4, misleading 0; worst: Misses profitability context, cash position, and key risks/cost commentary
- H1 FY27 total expenses were ₹52.7 Cr; FCF for H1 FY27 was negative ₹6.1 Cr
- Customer accounts reached 2,419 at end of Sep 2026, up 13% YoY; users reached 6,854, up 16% YoY
- India revenue grew nearly 7% QoQ, representing an annualised run-rate of 30%
- Investment banks vertical revenue grew 11% QoQ, with an annualised run-rate over 40%
- Management expects FY27 to show impact of investments in growth and market share

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 6, usefulness 5, readability 4, clarity 5, misleading 0
- H1 FY27 total expenses ₹52.7 Cr; 86% team cost, no outsourced workforce; FCF -₹6.1 Cr, cash ₹86 Cr
- Q2 FY27 accounts 2,419 (+13% YoY), users 6,854 (+16% YoY); deferred revenue ₹38.1 Cr (+9% YoY)
- India revenue QoQ +7% (30% annualised run-rate); investment banks vertical QoQ +11% (>40% annualised)
- Closing-sales team reached 56 of 60 planned by Sep 2026; expansion to complete by Dec 2026
- One-time cost step-up for international data/sales; cost growth to return to low single digits in 1-2 quarters

### TEGA: presentation Q2 FY27

Tega Industries Limited has informed the Exchange about Investor Presentation   
PDF: `data/tracker/filings/TEGA/20261105_presentation_TEGA_05112026160744_Intimation_of_Investor_ppt_sd.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 10  
Ranking: A > D > C1  
Judge: S2 is the most balanced and mostly accurate, while S1 has major scale/unit mistakes and S3 packs in more detail but introduces several incorrect figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/15, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported claim about management targets being missed
- Q2 FY27 consolidated revenue ₹4,254 Cr, up 5% YoY; adjusted EBITDA ₹608 Cr, margin 14%, up 10% YoY
- Adjusted PAT loss ₹9.5 Cr, down from profit ₹44.9 Cr YoY; EPS (₹6.32) vs ₹6.75 YoY
- Order book (excluding Grinding Media) ₹1,397.6 Cr as of 2026-09-30, up 21% YoY; executable within 1 year ₹1,157.6 Cr
- Secured equipment order ₹126 Cr, execution expected in 14 months
- Exceptional item ₹11.7 Cr relates to Molycop acquisition inventory amortization; management's earlier targets missed on PAT

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/8, checklist 5, usefulness 3, readability 4, clarity 4, misleading 2; worst: major unit conversion errors on revenue and order book
- H1 FY27 revenue ₹603.56 Cr, up 21.0% YoY
- Consolidated Adjusted PAT ₹(9.5) Cr in Q2, down 65.0% YoY
- Order book (ex-Molycop) ₹139.76 Cr, up 21.0% YoY as of 30 Sep 2026
- Consumables segment revenue up 30.0% YoY with EBITDA margin of 22.4% in H1 FY27
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 3/21, checklist 5, usefulness 4, readability 3, clarity 3, misleading 1; worst: incorrect revenue growth and H1 revenue figures
- Q2 FY27 consolidated revenue ₹4,254 Cr, up 5% YoY; H1 FY27 revenue ₹5,978 Cr, up 21% YoY
- Q2 FY27 adjusted EBITDA ₹608 Cr (14% margin), up 10% YoY; H1 FY27 adjusted EBITDA ₹872 Cr (14% margin), up 25% YoY
- Q2 FY27 adjusted PAT ₹(95) Cr, down 65% YoY; H1 FY27 adjusted PAT ₹452 Cr, down 25% YoY
- Order book (ex-Molycop) ₹1,398 Cr as of 30 Sep 2026, up 21% YoY; executable within 1 year ₹1,158 Cr
- Molycop volume 415.6 KT in 4 months; consumable revenue up 30% YoY, EBITDA up 42% YoY

### KINGFA: results Q2 FY27

Kingfa Science & Technology (India) Limited has submitted to the Exchange, the financial results for the quarter and half year ended September 30, 2026.   
PDF: `data/companies/KINGFA/filings/20261105_results_KINGFA_05112026164250_BM_Outcome_Final.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: D > A > C1  
Judge: S3 best captures the profit slowdown and margin compression without unsupported claims, while S1 contains a materially wrong QoQ PAT direction.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/12, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported claim about management targets
- Q2 FY27 standalone revenue ₹723.08 Cr, up 55.2% YoY and 5.0% QoQ; expenses ₹673.70 Cr, up 63.0% YoY
- PBT ₹63.49 Cr, up 14.6% YoY; PAT ₹47.03 Cr, up 14.3% YoY; EPS ₹34.71, up 3.1% YoY
- Inventory and receivables rose sharply QoQ; cash flow from operations negative ₹0.06 Cr for H1 FY27
- only one segment reported
- Quarter in line with management's earlier targets; no reference to Phase II Factory Building commitment

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/8, checklist 3, usefulness 3, readability 4, clarity 4, misleading 1; worst: PAT QoQ change direction is wrong
- Q2 FY27 standalone revenue ₹723.08 Cr, up 55.4% YoY and 5.0% QoQ
- Q2 FY27 standalone PAT ₹47.03 Cr, up 14.3% YoY and 41.4% QoQ
- Q2 FY27 EPS ₹34.71 vs ₹33.67 YoY
- Standalone results reported; company has no subsidiaries or associates as of 30 Sep 2026

**D: local qwen3.8:27b, one-shot**: wrong 0/11, checklist 5, usefulness 5, readability 5, clarity 4, misleading 0
- Q2 FY27 standalone revenue ₹723.1 Cr, up 55.5% YoY and 5.0% QoQ
- PAT ₹47.0 Cr, up 14.3% YoY but down 41.4% QoQ; EPS ₹34.71 vs ₹33.67 YoY
- Operating margin compressed to 8.1% from 16.1% QoQ and 13.0% YoY
- No commitments from earlier quarters addressed in this document

### IVALUE: results Q2 FY27

Ivalue Infosolutions Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/IVALUE/filings/20261105_results_IVALUE927_05112026170146_Board_Meeting-Outcome05112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 10  
Ranking: D > A > C1  
Judge: S2 is the most decision-useful because it captures both consolidated and standalone context plus the gross-billing accounting nuance, while S1 has the most serious YoY comparison errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 4/10, checklist 4, usefulness 3, readability 4, clarity 3, misleading 3; worst: claims unsupported PAT growth and 'ahead of targets' commentary
- Q2 FY27 consolidated revenue ₹192.0 Cr, up 6.8% YoY and 20.1% QoQ; H1 FY27 revenue ₹329.4 Cr
- PAT for Q2 FY27 at ₹25.8 Cr, up 7.2% YoY and 63.3% QoQ; EPS ₹4.72 (basic)
- finance cost ₹2.06 Cr, depreciation ₹1.60 Cr for Q2 FY27
- no explicit guidance for FY27
- Q2 FY27 standalone and consolidated results are ahead of management's earlier targets for FY26

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/9, checklist 3, usefulness 2, readability 4, clarity 3, misleading 3; worst: uses incorrect YoY comparisons for standalone revenue, PAT and EPS
- Q2 FY27 standalone revenue ₹184.95 Cr, up 21.1% YoY and 21.9% QoQ
- Q2 FY27 standalone PAT ₹25.81 Cr, up 43.4% YoY and 72.3% QoQ; EPS ₹4.72 vs ₹2.74 YoY
- Standalone EBITDA not explicitly provided in the table
- Management's earlier targets: FY26 growth guidance and annuity scale-up mentioned in context

**D: local qwen3.8:27b, one-shot**: wrong 4/11, checklist 4, usefulness 4, readability 4, clarity 4, misleading 2; worst: mixes standalone and consolidated PAT metrics and states incorrect growth rates
- Q2 FY27 consolidated revenue ₹192.0 Cr, up 6.8% YoY and 7.4% QoQ; standalone revenue ₹185.0 Cr
- Consolidated PAT ₹25.8 Cr, up 36.5% YoY and 63.3% QoQ
- Standalone PAT ₹25.8 Cr, up 36.5% YoY
- Gross sales billed ₹731.6 Cr in Q2 FY27, up 14.4% YoY; net revenue recognized on agent basis
- New Labour Codes impact noted in FY26
- A line was left out: its figure isn't in the filing — check the PDF

### IVALUE: presentation Q2 FY27

Ivalue Infosolutions Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/IVALUE/filings/20261105_presentation_IVALUE927_05112026171112_Investor_Presentation_05112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 8, 10  
Ranking:   
Judge: 

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0; worst: does not mention steep YoY decline in Q2 revenue and PAT
- Q2 FY27 revenue from operations ₹192.0 crore, up 6.8% QoQ; gross sales ₹731.6 crore, up 14.1% QoQ; consolidated basis
- Operating EBITDA ₹31.3 crore, up 54.7% QoQ; EBITDA margin 16.3% (net basis), up 504 bps QoQ; PAT ₹23.4 crore, up 48.7% QoQ
- Gross sales for H1 FY27 ₹1,372.8 crore, down 8.1% YoY; PAT ₹39.1 crore, down 2.4% YoY; operating EBITDA ₹51.5 crore, down 14.7% YoY
- Cybersecurity segment contributed 52% of Q2 gross sales, down 18.2% YoY; annuity business grew 17.8% YoY in Q2
- Management highlights large public sector and BFSI wins, multi-year annuity revenue models, and continued expansion in AI and managed services

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/17, checklist 5, usefulness 4, readability 4, clarity 5, misleading 0; worst: misses deal wins and annuity growth details
- Q2 FY27 Gross Sales ₹731.6 Cr, down 17.6% YoY; H1 FY27 Gross Sales ₹1,372.8 Cr, down 8.1% YoY
- Q2 FY27 Net Revenue ₹192.0 Cr, down 41.7% YoY and up 6.8% QoQ; H1 FY27 Net Revenue ₹371.7 Cr, down 33.3% YoY
- Q2 FY27 Operating EBITDA ₹31.3 Cr (16.3% on net basis), up 54.7% QoQ; H1 FY27 Operating EBITDA ₹51.5 Cr, down 14.7% YoY
- Q2 FY27 PAT ₹23.4 Cr, up 48.7% QoQ and down 21.3% YoY; H1 FY27 PAT ₹39.1 Cr, down 2.4% YoY
- Strategic focus on AI ecosystem, cybersecurity, and expanding annuity business through multi-OEM stacks

**D: local qwen3.8:27b, one-shot**: wrong 1/12, checklist 5, usefulness 3, readability 4, clarity 4, misleading 1; worst: states annuity business grew 17.8% QoQ instead of YoY
- Q2 FY27 net revenue ₹192.0 Cr, down 41.7% YoY but up 6.8% QoQ; gross sales ₹731.6 Cr, down 17.6% YoY
- Operating EBITDA ₹31.3 Cr, up 54.7% QoQ; margin 16.3% on net basis, up 278 bps YoY
- PAT ₹23.4 Cr, up 48.7% QoQ but down 21.3% YoY
- H1 FY27 net revenue ₹371.7 Cr, down 33.3% YoY; PAT ₹39.1 Cr, down 2.4% YoY
- Annuity business grew 17.8% QoQ to ₹437.0 Cr; large public sector and BFSI deals highlighted

### PROTEAN: results Q2 FY27

Protean eGov Technologies Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/PROTEAN/filings/20261105_results_PROTEANCS_05112026170950_Intimation_BM_Outcome_Nov_5_2026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > D > C1  
Judge: S1 is the only summary with largely accurate operational detail, while S2 and S3 contain materially wrong profit trend statements.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: Unsupported claim about missing management targets
- Q2 FY27 consolidated revenue ₹270.78 crore, up 8.1% YoY and 7.9% QoQ; standalone revenue ₹270.46 crore, up 8.4% YoY
- Total expenses ₹268.62 crore; employee benefits expense ₹68.49 crore, up 14% YoY; depreciation ₹19.12 crore, up 84% YoY
- consolidated PAT ₹16.40 crore, down 31% YoY; EPS ₹4.04, down from ₹5.88 YoY
- business remains single segment, India-only
- Quarter's results behind management's earlier targets for margin expansion and new business revenue share

**C1: local gemma4:26b-a4b, one-shot**: wrong 3/14, checklist 3, usefulness 2, readability 4, clarity 2, misleading 2; worst: QoQ PAT direction stated incorrectly as decline
- Q2 FY27 consolidated revenue ₹270.78 Cr, up 8.1% YoY and 8.1% QoQ
- Q2 FY27 consolidated PAT ₹16.40 Cr, down 31.3% YoY and 179.6% QoQ
- Q2 FY27 consolidated EPS ₹4.04 vs ₹5.88 YoY
- Standalone Q2 FY27 revenue ₹270.46 Cr, up 8.4% YoY and 8.0% QoQ
- Standalone Q2 FY27 PAT ₹16.33 Cr, down 37.7% YoY and 172.8% QoQ

**D: local qwen3.8:27b, one-shot**: wrong 2/12, checklist 4, usefulness 2, readability 4, clarity 3, misleading 2; worst: PAT YoY direction stated incorrectly as growth
- Q2 FY27 consolidated revenue ₹270.78 Cr, up 8.2% YoY and 7.8% QoQ
- PAT ₹16.40 Cr, up 31.3% YoY and 179.9% QoQ; EPS ₹4.04 vs ₹5.88 YoY
- PBT ₹21.26 Cr, down 33.6% YoY; finance costs ₹3.07 Cr, down 49.6% YoY
- No update on CERSAI CKYCRR 2.0 or Aadhaar Seva Kendras rollout status

### IVALUE: press_release Q2 FY27

Ivalue Infosolutions Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "iValue Reports Q2FY27 Results".   
PDF: `data/companies/IVALUE/filings/20261105_press_release_IVALUE927_05112026171609_Press_Release_05112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 8, 9, 10  
Ranking: D > C1 > A  
Judge: S2 is the most balanced because it includes both growth metrics and management’s caution on lumpy deal timing, while S1 adds an unsupported claim about outperforming targets.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/13, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: Unsupported claim about beating earlier management targets
- Q2 FY27 gross sales ₹731.6 crore, up 14.1% QoQ; consolidated results
- Operating EBITDA ₹31.3 crore, up 54.7% QoQ; EBITDA margin 4.3% on gross sales, 16.3% on net basis
- PAT ₹23.4 crore, up 48.7% QoQ; PAT margin 3.2% on gross sales, 12.2% on net basis
- Annuity business ₹437.0 crore, up 47.0% QoQ; opportunity funnel expanded to ₹6,900 crore
- Quarter ahead of management's earlier targets for gross sales and PAT growth

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0; worst: Omits management caution on lumpiness and deal timing
- Q2 FY27 consolidated gross sales ₹731.6 Cr, up 14.1% QoQ; Annuity business ₹437.0 Cr, up 47.0% QoQ
- Operating EBITDA ₹31.3 Cr, up 54.7% QoQ; EBITDA margin 4.3% on gross sales and 16.3% on net basis
- PAT ₹23.4 Cr, up 48.7% QoQ; margin 3.2% on gross sales and 12.2% on net basis
- Opportunity funnel expanded to ₹6,900 Cr from ₹6,149 Cr in Q1FY27
- Tailwinds include growing demand for integrated cybersecurity, AI, data, and cloud solutions

**D: local qwen3.8:27b, one-shot**: wrong 0/14, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated gross sales ₹731.6 Cr, up 14.1% QoQ
- Operating EBITDA ₹31.3 Cr, up 54.7% QoQ; margin 4.3% on gross sales, 16.3% on net basis
- PAT ₹23.4 Cr, up 48.7% QoQ; margin 3.2% on gross sales, 12.2% on net basis
- Annuity business ₹437.0 Cr, up 47.0% QoQ; opportunity funnel expanded to ₹6,900 Cr from ₹6,149 Cr
- business described as lumpy due to deal timing

### AJMERA: transcript Q2 FY27

Transcript for Earnings Call held on November 03, 2026 for the quarter and half year ended September 30, 2026   
PDF: `data/tracker/filings/AJMERA/20261105_transcript_AJMERA_05112026171702_Intimation.pdf`  
Checklist items in the filing: 5, 6, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S3 is the most accurate and complete on launch pipeline and guidance, while S1 adds an unsupported margin guidance claim and S2 has a key period error on presales guidance.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/10, checklist 5, usefulness 5, readability 4, clarity 4, misleading 1; worst: Claims EBITDA margin guidance above 30% though management only discussed historical margin sustainability
- Revenue visibility exceeds ₹10,500 crore, with ₹1,550 crore from committed sales and ₹1,960 crore from inventory as of Q2 FY27
- H1 FY27 presales at ₹370 crore; management confident of achieving FY27 presales guidance of ₹2,200 crore with 8 launches in H2
- Leverage reduced to 0.44x; financial closure in place for major launches, including ₹1,000 crore boutique office in Wadala
- EBITDA margin guidance remains above 30%, despite cost inflation; management expects margin sustainability as commodity prices normalize
- Kanjurmarg land conversion delayed by regulatory/legal hurdles; management hopeful for completion before 2026-12-31, with launches 6-8 months post-conversion

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/6, checklist 3, usefulness 4, readability 5, clarity 4, misleading 1; worst: States presales target for FY26 instead of FY27
- Revenue visibility stands at ₹10,510 Cr, including ₹7,008 Cr from upcoming launch pipeline
- Management targets ₹2,200 Cr presales for FY26, expressing confidence to surpass this via 8 upcoming launches
- Revenue visibility from ongoing projects is ₹3,510 Cr, with ₹1,550 Cr from committed sales
- Kanjurmarg land conversion remains pending due to regulatory and legal processes; management remains hopeful for near-term resolution
- Leverage is low at 0.44x, providing headroom to fund upcoming launches and project execution

**D: local qwen3.8:27b, one-shot**: wrong 0/10, checklist 4, usefulness 5, readability 4, clarity 5, misleading 0
- Revenue visibility stands at ₹3,510 Cr, with ₹1,550 Cr from committed sales and ₹1,960 Cr from inventory to be recognized
- Upcoming launch pipeline of ₹7,008 Cr lifts total revenue visibility to over ₹10,500 Cr, supporting sustained financial growth
- Management targets ₹2,200 Cr in presales for FY27, with ₹370 Cr achieved in H1, and expects to surpass the target in H2
- Kanjurmarg land conversion remains pending government approvals, with management hoping for completion before 31 December 2026
- Eight project launches totaling 38 lakh sq ft and ₹7,000 Cr top line are planned for H2 FY27, with Solis launching in December

### PROTEAN: presentation Q2 FY27

Protean eGov Technologies Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/PROTEAN/filings/20261105_presentation_PROTEANCS_05112026172057_Intimation_Q2H1FY27__Investor_Presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > D > C1  
Judge: S2 balances headline financials, adjusted profitability, segment trends and execution updates most effectively, while S1 is more bare-bones.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0; worst: Does not mention margin headwinds from cost inflation/geopolitical factors
- Q2 FY27 consolidated revenue ₹271 crore, up 8% YoY; EBITDA ₹43 crore (-1% YoY, margin 15%); PAT ₹16 crore (-31% YoY)
- EBITDA margin impacted by ₹10 crore upfront investments; adjusted EBITDA ₹53 crore (18% margin), adjusted PAT ₹24 crore (8% margin)
- Tax Services revenue grew 13% YoY; Identity Services up 24% YoY; New Initiatives contributed 16% of revenue
- Aadhaar Seva Kendra rollout reached 187 centers; two key RFP mandates (CKYCRR 2.0, ASKs) near completion
- Management reiterates focus on margin expansion, AI-led solutions, and international growth; quarter in line with earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: Misses segment growth and strategic/tailwind context
- Q2 FY27 revenue ₹271.0 Cr, up 8.0% YoY and 8.0% QoQ; H1 FY27 revenue ₹522.0 Cr, up 13.0% YoY
- EBITDA ₹43.0 Cr, down 1.0% YoY; EBITDA margin 15.0%, down 158 bps YoY
- PAT ₹16.0 Cr, down 31.0% YoY; PAT margin 5.7%, down 334 bps YoY
- Management noted margins were impacted by ₹10 crore upfront investments for key RFP projects
- Key drivers include CKYCRR 2.0 and Aadhaar Seva Kendras nearing full rollout

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 6, usefulness 5, readability 4, clarity 5, misleading 0; worst: Omits broader strategic tailwinds and margin headwinds
- Q2 FY27 consolidated revenue ₹271 Cr, up 8% YoY; EBITDA ₹43 Cr, down 1% YoY, margin 15.0% (-158 bps)
- PAT ₹16 Cr, down 31% YoY; H1 FY27 revenue ₹522 Cr, up 13% YoY
- EBITDA and PAT impacted by ₹10 Cr one-time RFP investments; adjusted EBITDA ₹53 Cr (+22% YoY), PAT ₹24 Cr
- CERSAI CKYCRR 2.0 and Aadhaar Seva Kendras near full rollout; 187 ASKs deployed as of Oct 2026
- Tax Services revenue ₹121 Cr (+13% YoY); Identity Services ₹27 Cr (+24% YoY); New Initiatives ₹42 Cr (-2% YoY)

### PROTEAN: press_release Q2 FY27

Protean eGov Technologies Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Press Release on Company Operational & Financial Performance of the company for Q  
PDF: `data/companies/PROTEAN/filings/20261105_press_release_PROTEANCS_05112026172437_Intimation_Press_Release_Q2__H1FY27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 10  
Ranking: C1 > A > D  
Judge: S2 was the most complete and precise without introducing unsupported interpretations, while S1 contained a material attribution error on normalised PAT growth.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 7, usefulness 5, readability 4, clarity 4, misleading 0; worst: Adds broad qualitative claims without separating filing facts from interpretation
- Q2 FY27 consolidated revenue from operations ₹271 Cr, up 8% YoY and 8% QoQ; H1 FY27 revenue ₹522 Cr, up 13% YoY
- EBITDA ₹43 Cr, margin 15% in Q2 FY27; includes ₹10 Cr upfront RFP project investment; Normalised EBITDA ₹53 Cr, margin 18%, up 22% YoY
- PAT ₹16 Cr, down 31% YoY; normalised PAT ₹24 Cr, margin 8%; Zero debt, ₹750 Cr cash and marketable securities as of 2026-09-30
- CERSAI CKYCRR 2.0 and Aadhaar Seva Kendra rollouts almost complete, in line with management's earlier targets
- Tax, CRA, and Identity Services segments showed strong growth; new initiatives contributed 16% of Q2 revenue; Company enters H2 with improved operating leverage

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/17, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹271.0 Cr, up 8.0% YoY and 8.0% QoQ; H1 FY27 revenue ₹522.0 Cr, up 13.0% YoY
- Q2 FY27 EBITDA ₹43.0 Cr, down 1.0% YoY; EBITDA margin 15.0%; Normalised EBITDA excluding ₹10 Cr RFP investment was ₹53.0 Cr (18.0% margin)
- Q2 FY27 PAT ₹16.0 Cr, down 31.0% YoY; H1 FY27 PAT ₹22.0 Cr, down 53.0% YoY
- CERSAI CKYCRR 2.0 and Aadhaar Seva Kendras mandates are nearing full rollout; 187 Aadhaar Seva Kendras operational across 27 states/UTs
- Tailwinds include market share expansion in Tax and Identity services and momentum in digital documentation and eSign requirements

**D: local qwen3.8:27b, one-shot**: wrong 1/18, checklist 6, usefulness 5, readability 5, clarity 5, misleading 1; worst: Incorrectly attributes 180% QoQ growth to normalised PAT
- Q2 FY27 consolidated revenue ₹271 Cr, up 8% YoY and 8% QoQ; H1 FY27 revenue ₹522 Cr, up 13% YoY
- Reported EBITDA ₹43 Cr (15% margin) down 1% YoY; normalised EBITDA ₹53 Cr (18% margin) up 22% YoY excluding ₹10 Cr RFP investment
- PAT ₹16 Cr down 31% YoY; normalised PAT ₹24 Cr (8% margin) up 180% QoQ excluding RFP project costs
- CERSAI CKYCRR 2.0 and Aadhaar Seva Kendras near full rollout; 187 ASKs operational as of October 2026
- Balance sheet remains debt-free with ~₹750 Cr cash and marketable securities as of 30 September 2026

### IVALUE: press_release Q2FY27

iValue Infosolutions Limited has informed the Exchange about formation of a step-down subsidiary in Bangladesh.   
PDF: `data/companies/IVALUE/filings/20261105_press_release_IVALUE927_05112026174701_General_Updates.pdf`  
Checklist items in the filing: 6, 8  
Ranking: D > A > C1  
Judge: S2 is the most complete because it captures the incorporation structure, business purpose, timing, and pending capital details, while S1 is the briefest.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/1, checklist 2, usefulness 4, readability 5, clarity 5, misleading 0
- Board approved incorporation of a step-down subsidiary in Bangladesh under Asia iValue Pte; Ltd. on November 5, 2026
- The new entity will act as a Strategic Technology Advisor for enterprise digital assets, cybersecurity, data center infrastructure, and networking
- Incorporation is subject to regulatory approvals in Bangladesh; shareholding and capital details will be disclosed post-incorporation

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/0, checklist 2, usefulness 3, readability 5, clarity 5, misleading 0
- Company approved incorporation of a step-down subsidiary in Bangladesh
- The new entity, Asia iValue Bangladesh Ltd., will be a subsidiary of Asia iValue Pte; Ltd
- Business focus includes cybersecurity, data center infrastructure, and networking services
- Incorporation is subject to applicable governmental and regulatory approvals in Bangladesh

**D: local qwen3.8:27b, one-shot**: wrong 0/1, checklist 2, usefulness 5, readability 5, clarity 5, misleading 0
- Board approved formation of step-down subsidiary Asia iValue Bangladesh Ltd on 05 Nov 2026
- Subsidiary to be incorporated in Bangladesh under wholly owned subsidiary Asia iValue Pte; Ltd
- Entity will act as Strategic Technology Advisor for digital assets in hybrid-cloud environments
- Offerings to include cybersecurity, data center infrastructure, and networking services
- Incorporation subject to regulatory approvals; share capital and subscription details pending

### HCC: presentation Q2 FY27

Hindustan Construction Company Limited has informed the Exchange about Presentation   
PDF: `data/companies/HCC/filings/20261105_presentation_HCC_05112026175249_Analyst_Presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 7, 8, 10  
Ranking: C1 > D > A  
Judge: S1 stays tightly grounded in the filing with clear momentum-relevant metrics, while S3 introduces unsupported interpretation beyond the disclosed data.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/11, checklist 7, usefulness 3, readability 4, clarity 4, misleading 2; worst: adds unsupported claims about management targets and revenue growth
- Q2 FY27 consolidated revenue ₹896.8 Cr, down 6.7% YoY; PAT ₹22.6 Cr, down 52.8% YoY; EBITDA margin 11.5% vs 15.4% YoY
- Standalone revenue ₹895.8 Cr, PAT ₹36.8 Cr; standalone EBITDA margin 12.2% vs 16.1% YoY
- Order book at ₹12,901 Cr as of Q2 FY27; new order inflow ₹524 Cr in Q2 FY27
- ₹100 Cr debt prepaid in Q2 FY27; Supreme Court upheld ₹210 Cr award, funds to be released in Q3 FY27
- Q2 results behind management's earlier targets for order book rebuild and revenue growth; margins below prior guidance

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/12, checklist 8, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹896.8 Cr, down 6.7% YoY and 9.7% QoQ; PAT ₹22.6 Cr, down 52.8% YoY and 55.8% QoQ
- Consolidated EBITDA ₹102.8 Cr, down 30.4% YoY; EBITDA margin 11.5%, down 390 bps YoY
- Order book stands at ₹12,901 Cr; new orders of ₹524 Cr received during the quarter
- Management prepaid ₹100 Cr debt in Q2 FY27 and targets a further ₹108 Cr repayment by December 2026
- Tailwinds include a ₹210 Cr Supreme Court award to be released in Q3 FY27

**D: local qwen3.8:27b, one-shot**: wrong 0/13, checklist 8, usefulness 5, readability 5, clarity 4, misleading 0; worst: mixes standalone and consolidated metrics in the same bullets
- Consolidated revenue ₹896.8 Cr, down 6.7% YoY and 9.8% QoQ; standalone turnover ₹895.8 Cr
- Consolidated EBITDA margin 11.5%, down 390 bps YoY; standalone EBITDA margin 12.2%, down 390 bps YoY
- Consolidated PAT ₹22.6 Cr, down 52.8% YoY; standalone PAT ₹36.8 Cr, up 0.3% YoY
- New orders ₹524 Cr; order book ₹12,901 Cr; ₹100 Cr debt prepaid, ₹108 Cr targeted by Dec 2026
- Supreme Court upheld ₹210 Cr award in HCC's favour, release expected in Q3 FY27

### CPPLUS: results Q2 FY27

Aditya Infotech Limited has submitted to the Exchange, the financial results for the quarter and half year ended September 30, 2026.   
PDF: `data/tracker/filings/CPPLUS/20261105_results_CPPLUS_05112026181501_seintimation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 9, 10  
Ranking: A > D > C1  
Judge: S3 is the most complete and numerically accurate, while S2 contains multiple material errors on growth trends and QIP utilisation.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹1,745.99 Cr, up 89.8% YoY and 24.5% QoQ; standalone revenue ₹1,741.39 Cr, up 92.6% YoY
- Consolidated PAT ₹185.51 Cr, up 165.2% YoY; EPS ₹15.67 vs ₹6.24 YoY; EBITDA ₹307.37 Cr, margin 17.6%
- Exceptional loss of ₹34.37 Cr due to fire at subsidiary; insurance claim pending, no material disruption to operations
- QIP of ₹1,500 Cr completed in September 2026; proceeds unutilised as of Q2 FY27, earmarked for debt repayment, capex, and acquisitions

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/13, checklist 6, usefulness 1, readability 4, clarity 3, misleading 4; worst: PAT growth direction and QIP utilisation are wrong
- Q2 FY27 consolidated revenue ₹1,745.99 Cr, up 25.3% YoY and 24.6% QoQ
- Consolidated PAT ₹185.51 Cr, down 35.3% YoY and 33.3% QoQ; includes ₹34.37 Cr exceptional loss
- Group acquired 30% stake in an AI-powered software company for ₹45.39 Cr
- QIP proceeds of ₹1,500.00 Cr utilized for debt repayment and capex expansion
- Headwinds include a fire incident at subsidiary AIL Dixon and ongoing customs duty litigation

**D: local qwen3.8:27b, one-shot**: wrong 1/15, checklist 6, usefulness 4, readability 5, clarity 5, misleading 1; worst: Revenue YoY growth overstated
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 90.2% YoY and 24.5% QoQ
- PAT ₹185.5 Cr, up 165.5% YoY and 30.5% QoQ; EPS ₹15.67 vs ₹6.24 a year ago
- Exceptional loss of ₹34.4 Cr from a fire at AIL Dixon reduced PBT to ₹251.9 Cr
- QIP of ₹1,500 Cr completed on 25 Sep 2026; proceeds pending for capex and debt repayment
- Acquisition of 30% stake in AI software firm for ₹45.4 Cr announced

### CPPLUS: presentation Q2 FY27

Aditya Infotech Limited has informed the Exchange about Investor Presentation   
PDF: `data/tracker/filings/CPPLUS/20261105_presentation_CPPLUS_05112026182937_seintimation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S1 is the most complete because it combines financial performance with market-share and balance-sheet context, while S3 is the leanest and misses more strategic detail.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/19, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0; worst: Omits capex plans and operating headwinds
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr (+176.7% YoY), margin 17.6% (+552 bps YoY); PAT before exceptional ₹219.9 Cr (+214.2% YoY)
- Reported Q2 PAT ₹185.5 Cr after ₹34.4 Cr fire loss; H1 FY27 reported PAT ₹327.7 Cr
- FY27 revenue guidance raised to ₹6,500–6,800 Cr (+54–61% YoY); PAT margin guidance raised to 9–10%
- Net cash ₹1,071.2 Cr as of 30 Sep 2026 after QIP; market share rose to ~42% TTM Sep 2026

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/18, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: Less detail on one-offs, guidance context and growth drivers
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148.4 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr, up 176.7% YoY; EBITDA margin 17.6%, up 550 bps YoY
- Q2 FY27 reported PAT ₹185.5 Cr, up 165.1% YoY; PAT before exceptional item ₹219.9 Cr, up 214.2% YoY
- FY27 revenue guidance raised to ₹6,500–6,800 Cr (+54–61% growth); PAT margin guidance raised to 9–10%
- Market share increased to ~42% in TTM to Sep 2026; net cash stands at ₹1,071.2 Cr

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0; worst: Misses capex and margin headwind commentary
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148.4 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr (17.6% margin, +552 bps YoY); PAT before exceptional ₹219.9 Cr, up 214.2% YoY
- Reported Q2 FY27 PAT ₹185.5 Cr includes ₹34.4 Cr exceptional fire loss at AIL Dixon; H1 FY27 PAT ₹327.7 Cr
- FY27 revenue guidance raised to ₹6,500–6,800 Cr (+54–61% YoY); PAT margin guidance raised to 9–10%
- Company achieved ~42% market share in India video surveillance; net cash ₹1,071.2 Cr after debt repayment

### BELLACASA: results Q2 FY27

Bella Casa Fashion & Retail Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/BELLACASA/filings/20261105_results_BELLACASA_05112026182519_Results051126.pdf`  
Checklist items in the filing: 1, 2, 3, 4  
Ranking: C1 > D > A  
Judge: S3 at least reports the balance-sheet size correctly, while S1 fabricates most operating metrics from older quarters and S2 misstates values by a factor of ten.

**A: gpt-4.1, as the dashboard shows now**: wrong 6/6, checklist 3, usefulness 1, readability 4, clarity 3, misleading 3; worst: uses prior-year quarter profit, EPS and margin figures as Q2 FY27
- PAT for Q2 FY27 was ₹6.4 Cr, up 28.0% YoY and 156% QoQ; EPS at 4.79
- EBITDA margin for Q2 FY27 was 8.3%, up 340 bps QoQ, flat YoY
- Inventories and receivables increased sharply as of September 30, 2026
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/4, checklist 2, usefulness 2, readability 4, clarity 3, misleading 1; worst: PAT figure is wildly incorrect
- Q2 FY27 standalone PAT ₹115.42 Cr, up 12.9% YoY
- Standalone assets as of 30 Sep 2026 stood at ₹327.88 Cr, up from ₹301.50 Cr in March 2026
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 3/3, checklist 0, usefulness 2, readability 4, clarity 4, misleading 2; worst: cash flow and inventory figures are off by 10x due to lakh-to-crore conversion errors
- Operating cash flow turned negative at ₹-134.7 Cr vs ₹410.8 Cr inflow a year ago
- inventories at ₹1,117.5 Cr
- A line was left out: its figure isn't in the filing — check the PDF

### CPPLUS: press_release Q2 FY27

Aditya Infotech Limited has informed the Exchange about Earning Release for the quarter and half year ended September 30, 2026   
PDF: `data/tracker/filings/CPPLUS/20261105_press_release_CPPLUS_05112026183453_seintimationsigned.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 10  
Ranking: D > C1 > A  
Judge: S3 is the most complete because it adds QIP and debt repayment context, while S1 introduces an unsupported interpretation about beating earlier targets.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 6, usefulness 4, readability 5, clarity 5, misleading 1; worst: Unsupported claim that quarter is ahead of earlier FY27 targets
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148.4 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr, up 176.7% YoY; margin 17.6%, up 552 bps; PAT before exceptional ₹219.9 Cr, up 214.2% YoY
- Market share reached ~42% in India’s video-surveillance market (up from 30% at IPO); net cash ₹1,071.2 Cr as of Sep 30, 2026
- FY27 guidance revised: revenue ₹6,500–6,800 Cr, EBITDA margin 14.0–15.0%, PAT margin 9.0–10.0%
- Quarter is ahead of management’s earlier targets for FY27 revenue growth

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/16, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148.4 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr, up 176.7% YoY; EBITDA margin 17.6%, up 552 bps YoY
- Q2 FY27 PAT ₹219.9 Cr, up 214.2% YoY; H1 FY27 PAT ₹362.1 Cr, up 252.0% YoY
- Management revised FY27 revenue guidance to ₹6,500–6,800 Cr and EBITDA margin to 14.0–15.0%
- Company achieved ~42% market share in India's video-surveillance market; net cash of ₹1,071.2 Cr

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0; worst: Does not mention capacity expansion despite discussing QIP use
- Q2 FY27 consolidated revenue ₹1,746.0 Cr, up 89.9% YoY; H1 FY27 revenue ₹3,148.4 Cr, up 89.7% YoY
- Q2 FY27 EBITDA ₹307.4 Cr (17.6% margin, +552 bps YoY); PAT before exceptional item ₹219.9 Cr, up 214.2% YoY
- FY27 guidance revised upward to revenue ₹6,500–6,800 Cr, EBITDA margin 14.0–15.0%, and PAT margin 9.0–10.0%
- Company achieved ~42% market share in India’s video surveillance market, up from 30% at IPO
- Net cash position of ₹1,071.2 Cr as of Sep 30, 2026, following ₹1,500 Cr QIP; all borrowings repaid in Oct 2026

### IRMENERGY: transcript Q2 FY27

IRM Energy Limited has informed the Exchange about Transcript of Earnings Conference Call for the quarter and half year ended September 30, 2026   
PDF: `data/companies/IRMENERGY/filings/20261105_transcript_IRMENERGY_05112026185403_disclosureoftrascriptQ2FY27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete and balanced on growth, margins, capex and regulatory risks, while S3 is accurate but too abbreviated for investment decisions.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/24, checklist 9, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 standalone revenue rose 29% YoY to ₹334cr; H1 FY27 revenue up 26% YoY to ₹660cr; EBITDA for Q2 grew 77% YoY to ₹47cr; margin expanded 388bps to 14.2%
- Q2 FY27 PAT more than doubled YoY to ₹26cr; H1 FY27 PAT up 111% YoY to ₹60cr; Q2 sales volume hit all-time high at 61.23 MMSCM, up 12% YoY; H1 volume 120.16 MMSCM, up 10%
- CNG stations increased 34% YoY to 156; dispensing points up 36% to 576; Namakkal & Trichy contributed 11% of H1 volume, up from 6% in FY26
- Q3 FY27 expected to be impacted by temporary gas supply disruption and higher sourcing costs; management guides for H2 FY27 EBITDA margin around 15%
- Capex for FY27 guided at ₹250–260cr; ₹111cr spent in H1; Net debt at ₹45cr with ₹253cr cash/mutual funds; HPHT gas allocation policy change was a headwind, partly rectified in October

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/17, checklist 6, usefulness 3, readability 5, clarity 5, misleading 0; worst: Misses capex, balance sheet strength and operational expansion details
- H1 FY27 revenue ₹660.0 Cr, up 26% YoY; EBITDA ₹109.0 Cr, up 108% YoY; PAT ₹59.0 Cr, up 124% YoY
- Q2 FY27 standalone revenue ₹334.0 Cr, up 29% YoY; EBITDA ₹47.0 Cr, up 77% YoY; PAT ₹26.0 Cr, more than doubled YoY
- Q2 FY27 EBITDA margin 14.2%, up 388 bps; H1 FY27 EBITDA margin 16.5%, up 646 bps
- Q2 FY27 sales volume 61.23 MMSCM, up 12% YoY; H1 FY27 volume 120.16 MMSCM, up 10% YoY
- Management expects H2 FY27 EBITDA margin around 15%; Q3 FY27 may see impact from gas sourcing costs

**D: local qwen3.8:27b, one-shot**: wrong 2/18, checklist 8, usefulness 4, readability 4, clarity 3, misleading 1; worst: Calls H1 numbers consolidated and gives conflicting PAT growth figures
- H1 FY27 consolidated revenue ₹660 Cr (+26% YoY); EBITDA ₹109 Cr (+108% YoY), margin 16.5% (+646 bps)
- H1 FY27 PAT ₹59-60 Cr (+111-124% YoY); Q2 standalone revenue ₹334 Cr (+29% YoY), EBITDA ₹47 Cr (+77% YoY)
- Q2 volume 61.23 MMSCM (+12% YoY); H1 volume 120.16 MMSCM (+10% YoY); CNG share ~66% of value
- FY27 capex ₹250-260 Cr on track (₹111 Cr spent H1); H2 EBITDA margin guided ~15% despite Q3 gas supply disruption
- Namakkal-Trichy volume share rose to 11% from 6%; MoU with TNSTC converted 83 buses to CNG

### ARMANFIN: presentation Q2 FY27

Arman Financial Services Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/ARMANFIN/filings/20261105_presentation_ARMANFIN_05112026190053_PresentationQ2FY202627.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: D > A > C1  
Judge: S3 is the most accurate and balanced, while S1 and S2 incorrectly swap GNPA and NNPA figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/19, checklist 6, usefulness 5, readability 4, clarity 4, misleading 1; worst: GNPA and NNPA figures reversed
- Q2 FY27 consolidated revenue ₹234.6 Cr, up 47% YoY and 16% QoQ; PAT ₹51.5 Cr, up 544% YoY and 14% QoQ
- H1 FY27 consolidated AUM ₹3,209 Cr, up 50.6% YoY; disbursement ₹1,505 Cr, up 74.1% YoY; collection efficiency 96.6%
- Asset quality improved: GNPA 0.92%, NNPA 2.73% as of Sep-26; cumulative provisions ₹80 Cr (2.5% of AUM)
- ROAA 6.51%, ROE 19.66%, CRAR 36.26% (standalone) as of Sep-26; cost of funds declined to 11.3% in Q2 FY27
- Disciplined growth, strong recovery in microfinance, and focus on asset quality and profitability; management targets sustainable improvement in ROA and ROE

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/15, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: GNPA and NNPA figures reversed
- H1 FY27 consolidated revenue ₹436.4 Cr, up 41% YoY; H1 FY27 PAT ₹96.7 Cr vs ₹-6.6 Cr in H1 FY26
- Q2 FY27 consolidated revenue ₹234.6 Cr, up 47% YoY and 16% QoQ; Q2 FY27 PAT ₹51.5 Cr, up 544% YoY and 14% QoQ
- AUM reached ₹3,209 Cr as of Sep-26, up 50.6% YoY; disbursement for H1 FY27 was ₹1,505 Cr, up 74.1% YoY
- Asset quality improved with GNPA at 0.92% and NNPA at 2.73% as of Sep-26
- Management focus for FY27 is on diversifying the book, strengthening underwriting, and optimizing cost of funds

**D: local qwen3.8:27b, one-shot**: wrong 0/16, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹234.6 Cr, up 47% YoY and 16% QoQ; H1 FY27 revenue ₹436.4 Cr, up 41% YoY
- Q2 FY27 PAT ₹51.5 Cr, up 544% YoY; H1 FY27 PAT ₹96.7 Cr vs ₹-6.6 Cr in H1 FY26
- AUM reached ₹3,209 Cr as of Sep-26, up 50.6% YoY; disbursement ₹1,505 Cr, up 74.1% YoY
- GNPA improved to 2.73% from 3.69% a year ago; collection efficiency 96.3% as of Sep-26
- focus on disciplined growth, asset quality, and funding optimization

### MOBIKWIK: transcript Q2 FY27

One Mobikwik Systems Limited has informed the Exchange about Transcript   
PDF: `data/tracker/filings/MOBIKWIK/20261105_transcript_MOBIKWIK_05112026190539_Intimation_Transcript_of_the_Earnings_Call.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: C1 > A > D  
Judge: S2 is the most reliable despite being less detailed, while S1 and S3 include several incorrect growth calculations that reduce investor usefulness.

**A: gpt-4.1, as the dashboard shows now**: wrong 3/15, checklist 7, usefulness 4, readability 4, clarity 4, misleading 2; worst: incorrect YoY growth and margin calculations
- Q2 FY27 consolidated sales ₹295.7 Cr, up 5.1% YoY and 5.1% QoQ; OPM 5.3% (+320 bps YoY, +240 bps QoQ); PAT ₹11.8 Cr, up 313% YoY
- Merchant Payments GMV grew 76% YoY, revenue up 150% YoY; merchant revenue rose 29% QoQ, GMV up 18% QoQ; segment now 22% of total payment GMV
- Lending disbursals reached ₹1,083 Cr in Q2; management expects to maintain strong double-digit growth in lending disbursal going forward
- Guidance: FY28 PAT target raised to ₹100 Cr (from ₹75-80 Cr) if UPI MDR is implemented; UPI MDR expected to add at least ₹100 Cr to FY28 payments revenue
- Tailwinds: UPI MDR implementation, device subscriptions, new lending partners; Headwinds: seasonal Q2 softness, high competition in consumer UPI

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/5, checklist 5, usefulness 3, readability 5, clarity 4, misleading 0; worst: omits key financial metrics like revenue and PAT
- Merchant segment showed strong growth with Merchant GMV up 76% YoY and revenue up 150% YoY
- Lending disbursals reached ₹1,083 Cr in Q2 FY27, meeting previous guidance of >₹1,000 Cr
- Management targets ₹100 Cr PAT for FY28, contingent on UPI MDR implementation
- Consumer UPI GMV saw a seasonal slowdown; management expects recovery in Q3 due to festive season
- Company is awaiting RBI final go-ahead for NBFC operations following successful migration

**D: local qwen3.8:27b, one-shot**: wrong 4/15, checklist 7, usefulness 3, readability 4, clarity 4, misleading 3; worst: multiple incorrect YoY calculations for revenue, margins and PAT
- Q2 FY27 consolidated revenue ₹295.7 Cr, up 9.1% YoY and 5.0% QoQ; OPM 5.3%, up 530 bps YoY
- PAT ₹11.8 Cr, up 113% YoY; EPS ₹1.50, up 309% YoY; management flagged a typo in reported EPS
- Merchant GMV grew 76% YoY and 18% QoQ; Merchant revenue grew 150% YoY and 29% QoQ
- Lending disbursals reached ₹1,083 Cr in Q2; 11 active lending partners; NBFC CoR pending RBI approval
- FY28 PAT guidance raised to ₹100 Cr from ₹75-80 Cr, contingent on UPI MDR implementation

### VIKRAN: results Q2 FY27

Vikran Engineering Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/VIKRAN/filings/20261105_results_VIKRAN123_05112026193054_Intimation_of_outcome_of_board_meeting.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 9, 10  
Ranking: A > C1 > D  
Judge: S1 captures most key developments with limited errors, while S2 and S3 contain multiple incorrect calculations or units that materially distort performance.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/10, checklist 5, usefulness 4, readability 4, clarity 4, misleading 2; worst: Claims revenue fell YoY when it actually rose about 20%
- Q2 FY27 consolidated revenue ₹211.84 Cr, down 20% YoY and up 50% QoQ; standalone revenue ₹220.13 Cr, up 25% YoY
- Q2 FY27 consolidated PAT ₹2.15 Cr, down 76% YoY; EPS ₹0.08 vs ₹0.44 YoY
- Power generation segment launched in Q2 FY27, contributing ₹4.66 Cr revenue; EPC segment revenue ₹207.16 Cr
- NOPL Solar acquired, ₹10 Cr investment and loan for solar project
- Quarter behind management's earlier targets for revenue scale-up and EBITDA margin normalization

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/8, checklist 5, usefulness 2, readability 3, clarity 2, misleading 3; worst: Revenue stated as ₹35.34 Cr instead of ₹353.43 Cr H1 revenue
- H1 FY27 revenue ₹35.34 Cr, up 5.0% YoY
- Consolidated PAT ₹2.15 Cr, down 75.9% YoY and 78.1% QoQ; EPS ₹0.15 vs ₹0.26 YoY
- Group commenced power generation and supply business in Q2 FY27, contributing ₹4.66 Cr to H1 revenue
- Acquired 100% stake in NOPL Solar Projects Private Limited in April/May 2026 to expand renewable energy presence
- Ongoing litigation regarding ₹26.36 Cr receivable from a customer; management considers it good for recovery
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 5/11, checklist 6, usefulness 2, readability 4, clarity 3, misleading 4; worst: Incorrect QoQ revenue direction and fabricated EBITDA margin
- Q2 FY27 consolidated revenue ₹211.8 Cr, up 20% YoY but down 19% QoQ; H1 FY27 revenue ₹353.4 Cr, up 5% YoY
- Q2 FY27 consolidated PAT ₹2.2 Cr, down 77% YoY and 48% QoQ; EPS ₹0.11 vs ₹0.44 a year ago
- Q2 FY27 EBITDA margin ~1.3% (derived), down sharply from 20% YoY; H1 FY27 EBITDA margin ~1.3%
- Acquired 100% stake in NOPL Solar Projects for ₹100 Cr to expand into new energy generation sector
- litigation pending on ₹26.4 Cr receivable

### VIKRAN: press_release Q2 FY27

Vikran Engineering Limited has informed the Exchange regarding a press release dated 0 , , titled "Q2-H1-FY 27 Press Release".   
PDF: `data/companies/VIKRAN/filings/20261105_press_release_VIKRAN123_05112026194957_Intimation_of_Press_Release.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 8, 10  
Ranking: D > A > C1  
Judge: S2 is the most complete and filing-grounded summary, while S3 adds outside-target interpretation and S1 omits key financing and project details.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/15, checklist 7, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported comparison to earlier management targets
- Q2 FY27 standalone revenue ₹220.1 Cr, up 24.9% YoY; H1 FY27 revenue ₹424.1 Cr, up 26.5% YoY
- Q2 FY27 EBITDA ₹20.1 Cr, margin 9.1% (down 530 bps YoY); PAT ₹7.9 Cr, down 13.2% YoY
- Order book as of 2026-10-31 at ₹6,257.53 Cr; major new orders: ₹120.7 Cr and ₹153.76 Cr from POWERGRID
- Secured ₹2,941.19 Cr term loan from IREDA for 969 MW AC Solar EPC project at 9.15% interest
- Q2 FY27 results are behind management's earlier revenue and margin targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/13, checklist 5, usefulness 4, readability 4, clarity 5, misleading 1; worst: mentions a missing line not present in filing
- Q2 FY27 standalone revenue ₹220.1 Cr, up 24.9% YoY; H1 FY27 revenue ₹424.1 Cr, up 26.5% YoY
- Q2 FY27 EBITDA ₹20.1 Cr, down 20.8% YoY with 9.1% margin; H1 FY27 EBITDA ₹48.1 Cr
- Q2 FY27 PAT ₹7.9 Cr, down 13.2% YoY; H1 FY27 PAT ₹25.4 Cr, up 71.6% YoY
- Total order book ₹6,257.53 Cr as of 31 Oct 2026
- Management remains focused on improving operating margins and disciplined project execution
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 4, clarity 5, misleading 1; worst: mentions a missing line not present in filing
- Standalone Q2 FY27 revenue ₹220.1 Cr, up 24.9% YoY; H1 FY27 revenue ₹424.1 Cr, up 26.5% YoY
- Q2 FY27 EBITDA ₹20.1 Cr (9.1% margin) vs ₹25.4 Cr (14.4%) YoY; H1 FY27 EBITDA ₹48.1 Cr (14.3% margin)
- Q2 FY27 PAT ₹7.9 Cr, down 13.2% YoY; H1 FY27 PAT ₹25.4 Cr, up 71.6% YoY
- Order book ₹6,257.53 Cr as of 31 Oct 2026
- Secured ₹2,941.19 Cr IREDA term loan at 9.15% for 969 MW AC Solar EPC project
- A line was left out: its figure isn't in the filing — check the PDF

### VIKRAN: presentation Q2 FY27

Intimation of investor presentation   
PDF: `data/companies/VIKRAN/filings/20261105_presentation_VIKRAN123_05112026195500_Intimation_of_investor_presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10  
Ranking: A > C1 > D  
Judge: S2 is the most decision-useful because it covers both standalone and consolidated Q2 metrics, order-book mix, financing and target slippage without factual errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/17, checklist 10, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹211.8 Cr, up 20.2% YoY; EBITDA ₹22.3 Cr, margin 10.5% (down 390 bps YoY); PAT ₹2.7 Cr, down 69.8% YoY
- Standalone Q2 FY27 revenue ₹220.1 Cr (+24.9% YoY), EBITDA ₹20.1 Cr (margin 9.1%), PAT ₹7.9 Cr (-13.2% YoY)
- Order book at ₹6,257 Cr as of 2026-10-31; 61% Solar & Renewable EPC, 29% Power T&D, 9% Water, 1% Railways
- NOPL Solar Projects (969 MW) commissioned; IREDA loan facility of ₹2,941.19 Cr at 9.15% interest supports project execution
- Q2 FY27 results behind management's earlier targets for revenue scale-up and EBITDA margin normalization

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/9, checklist 8, usefulness 4, readability 5, clarity 4, misleading 0; worst: omits margin compression and financing details
- H1 FY27 consolidated revenue ₹353.4 Cr, up 5.4% YoY; standalone revenue grew 26.5% YoY to ₹424.1 Cr
- H1 FY27 consolidated PAT ₹6.7 Cr, down 54.4% YoY; standalone PAT grew 71.6% YoY to ₹25.4 Cr
- Consolidated EBITDA ₹33.5 Cr for H1 FY27, down 30.3% YoY; margin at 9.5%
- Order book stands at ₹6,257 Cr as of 31 Oct 2026, led by Solar & Renewable EPC at 61%
- Strategic transition to integrated renewable platform via NOPL acquisition; targeting ₹525+ Cr annual revenue from solar assets

**D: local qwen3.8:27b, one-shot**: wrong 1/13, checklist 9, usefulness 4, readability 4, clarity 3, misleading 1; worst: wrong comparative EBITDA margin figure
- H1 FY27 consolidated revenue ₹353.4 Cr, up 5.4% YoY; standalone revenue ₹424.1 Cr, up 26.5% YoY
- Consolidated EBITDA ₹33.5 Cr (9.5% margin) vs ₹48.1 Cr (30.4%) YoY; standalone EBITDA ₹48.1 Cr (11.4% margin)
- Consolidated PAT ₹6.7 Cr, down 54.4% YoY; standalone PAT ₹25.4 Cr, up 71.6% YoY
- Order book ₹6,257 Cr as of Oct 31, 2026
- NOPL Solar integration (969 MW) drives consolidation; FY28 projected revenue ₹525+ Cr, EBITDA margin 85-88%
- A line was left out: its figure isn't in the filing — check the PDF

### RPTECH: results Q2 FY27

Rashi Peripherals Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/RPTECH/filings/20261105_results_RASHI2024_05112026200643_Financial_Results_Q2_2026-27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: C1 > D > A  
Judge: S3 was the most complete and closest to the filing despite unit mistakes, while S2 added several incorrect growth rates and unsupported commentary.

**A: gpt-4.1, as the dashboard shows now**: wrong 5/13, checklist 5, usefulness 2, readability 3, clarity 2, misleading 4; worst: multiple inflated YoY growth rates and unsupported management guidance
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr, up 41.9% YoY
- Q2 FY27 consolidated PAT ₹130.7 Cr, up 120.8% YoY; standalone PAT ₹152.9 Cr, up 171.8% YoY; EPS (consolidated) ₹18.97
- Exceptional gain of ₹41.43 Cr in standalone from embedded business transfer; VDA Infosolutions 67% acquired for ₹368.5 Cr
- Q2 FY27 consolidated finance cost ₹48.0 Cr, depreciation ₹11.94 Cr, other income ₹14.42 Cr
- Management's earlier targets: revenue growth and margin ahead; strong YoY growth, margin expansion, and inorganic expansion

**C1: local gemma4:26b-a4b, one-shot**: wrong 3/12, checklist 4, usefulness 4, readability 4, clarity 3, misleading 2; worst: PAT figures use wrong unit scale and EPS YoY comparison is incorrect
- Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ
- Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.0% QoQ; EPS ₹18.97 vs ₹8.88 YoY
- Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.0% QoQ; PAT ₹152.90 Cr, up 170.1% YoY
- Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter
- Recognized ₹41.43 Cr exceptional gain from slump sale of embedded business to subsidiary

**D: local qwen3.8:27b, one-shot**: wrong 2/7, checklist 4, usefulness 3, readability 4, clarity 3, misleading 2; worst: PAT reported in millions as if crores and wrong EPS comparison period
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 18.4% QoQ
- PAT ₹1,307.4 Cr, up 25.0% YoY; EPS ₹18.97 vs ₹15.59 a year ago
- Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries
- A line was left out: its figure isn't in the filing — check the PDF

### GHCLTEXTIL: press_release Q2 FY27

Ghcl Textiles Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Press release to be released".   
PDF: `data/companies/GHCLTEXTIL/filings/20261105_press_release_GHCLTEXTILES_05112026202617_GHCL_Textiles_Pressrelease_05_11_2026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: D > C1 > A  
Judge: S2 is the most complete and precise without unsupported interpretation, while S3 adds unsupported commentary and S1 introduces a questionable solar expansion detail.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/15, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported claim about being ahead of earlier targets
- Q2 FY27 standalone revenue rose 31% YoY to ₹446 Cr; H1 FY27 revenue up 40% YoY to ₹856 Cr
- EBITDA for Q2 FY27 increased 141% YoY to ₹92 Cr; H1 FY27 EBITDA up 129% YoY to ₹162 Cr
- Q2 FY27 PAT grew 249% YoY to ₹56 Cr (adjusted for ₹27 Cr exceptional loss from fire); H1 FY27 PAT up 223% YoY to ₹95 Cr
- Fabric revenue share increased to 16.4% in Q2 FY27 from 11.4% YoY, driven by higher knitted and griege fabric sales
- Quarter ahead of management's earlier targets for revenue growth and margin improvement; strong green energy progress and capacity expansion underway

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/14, checklist 6, usefulness 4, readability 4, clarity 4, misleading 0; worst: states 11 MW solar expansion as current filing expansion plan
- Q2 FY27 standalone revenue ₹446.0 Cr, up 31.0% YoY; H1 FY27 revenue ₹856.0 Cr, up 40.5% YoY
- Q2 FY27 EBITDA ₹92.0 Cr, up 142.1% YoY; PAT ₹56.0 Cr, up 250.0% YoY vs ₹16.0 Cr YoY
- Q2 FY27 PAT includes an exceptional loss of ₹27.0 Cr due to a fire incident at the Tuticorin Godown
- Fabric revenue share increased to 16.4% in Q2 FY27 from 11.4% in Q2 FY26
- Expansion underway: 25,000-spindle unit at full capacity, scaling knitting capacity, and developing 11 MW solar capacity

**D: local qwen3.8:27b, one-shot**: wrong 0/16, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0
- Standalone Q2 FY27 revenue ₹446 Cr, up 31% YoY; H1 FY27 revenue ₹856 Cr, up 40% YoY
- Standalone Q2 FY27 EBITDA ₹92 Cr, up 141% YoY; H1 FY27 EBITDA ₹162 Cr, up 129% YoY
- Standalone Q2 FY27 adjusted PAT ₹56 Cr, up 249% YoY; H1 FY27 adjusted PAT ₹95 Cr, up 223% YoY
- Q2 FY27 figures adjusted for ₹27 Cr exceptional loss (₹20 Cr net of tax) from Tuticorin godown fire
- Fabric revenue share rose to 16.4% from 11.4% in Q2 FY26; 25,000-spindle unit at full capacity

### RPTECH: press_release Q2 FY27

Rashi Peripherals Limited has informed the Exchange about Agreements   
PDF: `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026202751_Financial_Results_Q2_2026-27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > C1 > D  
Judge: S3 is the most numerically accurate and complete, while S1 materially misstates YoY growth and PAT figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/10, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: adds unsupported guidance/target commentary not present in filing
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr
- PAT (consolidated) ₹130.7 Cr, up 120.8% YoY; EPS ₹18.97 vs ₹8.88 YoY; standalone PAT ₹152.9 Cr, EPS ₹23.13
- standalone exceptional gain of ₹41.4 Cr from embedded business transfer
- Acquired 67% of VDA Infosolutions for ₹368.5 Cr; new subsidiaries incorporated in India and overseas
- Management's earlier 20% CAGR and 2.7–3.0% EBITDA margin targets exceeded; Q2 FY27 performance ahead of commitments

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/14, checklist 4, usefulness 3, readability 4, clarity 4, misleading 2; worst: multiple growth rates are incorrect
- Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ
- Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY
- Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY
- Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter
- Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary

**D: local qwen3.8:27b, one-shot**: wrong 4/8, checklist 4, usefulness 2, readability 4, clarity 3, misleading 3; worst: uses wrong YoY growth and misstates PAT
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 21.2% QoQ
- PAT ₹1,254.7 Cr, up 21.2% YoY; EPS ₹18.97 vs ₹15.59 a year ago
- Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries
- A line was left out: its figure isn't in the filing — check the PDF

### RPTECH: press_release Q2 FY27

The Board of Directors of the Company ("the Board") at their Meeting held today has approved the proposal for raising of funds for an aggregate amount not exceeding Rs. 900 Crores, as per the details   
PDF: `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026203535_Financial_Results_Q2_2026-27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > C1 > D  
Judge: S3 is the most numerically accurate and complete, while S1 materially misstates YoY growth and PAT figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/10, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: adds unsupported guidance/target commentary not present in filing
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr
- PAT (consolidated) ₹130.7 Cr, up 120.8% YoY; EPS ₹18.97 vs ₹8.88 YoY; standalone PAT ₹152.9 Cr, EPS ₹23.13
- standalone exceptional gain of ₹41.4 Cr from embedded business transfer
- Acquired 67% of VDA Infosolutions for ₹368.5 Cr; new subsidiaries incorporated in India and overseas
- Management's earlier 20% CAGR and 2.7–3.0% EBITDA margin targets exceeded; Q2 FY27 performance ahead of commitments

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/14, checklist 4, usefulness 3, readability 4, clarity 4, misleading 2; worst: multiple growth rates are incorrect
- Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ
- Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY
- Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY
- Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter
- Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary

**D: local qwen3.8:27b, one-shot**: wrong 4/8, checklist 4, usefulness 2, readability 4, clarity 3, misleading 3; worst: uses wrong YoY growth and misstates PAT
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 21.2% QoQ
- PAT ₹1,254.7 Cr, up 21.2% YoY; EPS ₹18.97 vs ₹15.59 a year ago
- Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries
- A line was left out: its figure isn't in the filing — check the PDF

### RPTECH: press_release Q2 FY27

The Board of Directors of the Company ("the Board") at their Meeting held today has approved the Increase in Authorised Share Capital of the Company, as per the details attached herewith.   
PDF: `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026203841_Financial_Results_Q2_2026-27.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > C1 > D  
Judge: S1 is the most accurate and balanced, while S2 contains multiple incorrect growth rates and unit errors; S3 has broader coverage but too many calculation mistakes.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/9, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: Unsupported claim about beating management targets
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.9% YoY and 21.2% QoQ; standalone revenue ₹5,707.5 Cr
- Q2 FY27 consolidated PAT ₹130.7 Cr, up 120.8% YoY; EPS ₹18.97; Standalone PAT ₹152.9 Cr, includes ₹41.4 Cr exceptional gain
- standalone exceptional gain from embedded business transfer
- Acquired 67% of VDA Infosolutions for ₹368.5 Cr; new subsidiaries incorporated in India, Singapore, and UAE
- Q2 FY27 results ahead of management's earlier 20% CAGR and margin targets; strong revenue and profit growth

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/13, checklist 4, usefulness 3, readability 4, clarity 3, misleading 2; worst: Several growth rates and PAT unit are incorrect
- Q2 FY27 consolidated revenue ₹6,185.11 Cr, up 21.1% YoY and 21.0% QoQ
- Consolidated PAT ₹1,307.42 Cr, up 23.8% YoY and 24.1% QoQ; EPS ₹18.97 vs ₹8.88 YoY
- Standalone revenue ₹5,707.48 Cr, up 18.1% YoY and 18.1% QoQ; PAT ₹152.90 Cr, up 171.1% YoY
- Acquired 67% stake in VDA Infosolutions Private Limited for ₹368.50 Cr during the quarter
- Exceptional gain of ₹41.43 Cr recorded from transfer of embedded business to subsidiary

**D: local qwen3.8:27b, one-shot**: wrong 5/7, checklist 3, usefulness 2, readability 3, clarity 2, misleading 3; worst: Major growth rates and PAT unit are wrong
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 21.2% YoY and 18.4% QoQ
- PAT ₹1,307.4 Cr, up 25.0% YoY; EPS ₹18.97 vs ₹15.59 a year ago
- Acquired 67% stake in VDA Infosolutions for ₹368.5 Cr; incorporated semiconductor subsidiaries
- A line was left out: its figure isn't in the filing — check the PDF

### BELLACASA: results Q2 FY27

Bella Casa Fashion & Retail Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Press release on the unaudited financial results for the quarter and half year   
PDF: `data/companies/BELLACASA/filings/20261105_results_BELLACASA_05112026205010_Bella_Casa_-_Q2_H1_FY27_Press_Release_v1.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9  
Ranking: D > A > C1  
Judge: S1 and S3 are both comprehensive and accurate, but S1 captures the key festive-calendar headwind more clearly, while S2 is shorter and omits some operational context.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/13, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0; worst: does not clearly explain the Diwali timing impact
- Q2 FY27 revenue ₹139 crore, up 11% YoY and 16% QoQ; H1 FY27 revenue ₹259 crore, up 20% YoY
- Q2 FY27 EBITDA ₹8.2 crore, margin 5.9%, up ~100 bps QoQ; H1 FY27 EBITDA ₹14 crore, margin 5.4%
- Q2 FY27 PAT ₹4.0 crore; H1 FY27 PAT ₹6.5 crore; Margins recovered as input costs passed to customers
- Capex in H1 FY27 ₹13 crore, debottlenecking and vertical integration completed; capacity ramp-up on track
- Customer additions in Q2 FY27 expected to drive sales growth; working capital discipline maintained despite festive season phasing

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/10, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: omits headwinds and H1 profitability details
- Q2 FY27 revenue ₹139.0 Cr, up 11.0% YoY and 16.0% QoQ
- Q2 FY27 EBITDA ₹8.2 Cr, margin 5.9%, up 100 bps QoQ
- Q2 FY27 PAT ₹4.0 Cr; H1 FY27 revenue ₹259.0 Cr, up 20.0% YoY
- H1 FY27 capex ₹13.0 Cr; management expects margins to return to long-term business model levels
- Tailwinds include strong demand from fast-fashion brands and new customer additions in UAE

**D: local qwen3.8:27b, one-shot**: wrong 0/13, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 revenue ₹139 Cr, up 11% YoY and 16% QoQ; H1 FY27 revenue ₹259 Cr, up 20% YoY
- Q2 FY27 EBITDA ₹8.2 Cr, margin 5.9% (up ~100 bps QoQ); H1 FY27 EBITDA ₹14 Cr, margin 5.4%
- Q2 FY27 PAT ₹4.0 Cr; H1 FY27 PAT ₹6.5 Cr
- H1 FY27 capex ~₹13 Cr; debottlenecking and vertical integration completed; company exiting immediate capex cycle
- Tailwinds: new UAE fast-fashion and home-furnishing customers, rising capacity utilisation, input cost pass-through; headwind: Diwali calendar shift split festive sales across Q2 and Q3

### KINGFA: press_release Q2 FY27

Kingfa Science & Technology (India) Limited has informed the Exchange about  'Performance Update Q2-FY 2026-27'.   
PDF: `data/companies/KINGFA/filings/20261105_press_release_KINGFA_05112026205626_Performance_update_letter.pdf`  
Checklist items in the filing: 1, 3, 4, 8  
Ranking: A > D > C1  
Judge: S3 best balances core financials with filing-supported industry demand context, while S2 contains major factual errors on EPS and export growth.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/8, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: Claims margins fell sharply QoQ without margin figures in the filing
- Q2 FY27 revenue ₹723.1 Cr, up 55.3% YoY from ₹465.7 Cr
- EPS ₹34.71
- H1 FY27 revenue ₹1,411.7 Cr, up 52.2% YoY; domestic sales up 53.4%, exports up 37.2%
- Auto industry volumes grew 20.4% YoY in H1 FY27, supporting demand; margins fell sharply QoQ
- 2 lines was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/7, checklist 3, usefulness 2, readability 3, clarity 3, misleading 3; worst: EPS is wildly wrong at ₹0.25 and export growth figure is incorrect
- Q2 FY27 revenue ₹723.08 Cr, up 55.27% YoY; H1 FY27 revenue ₹1,411.65 Cr, up 52.18% YoY
- Q2 FY27 basic EPS ₹0.25 vs ₹59.19 in Q1 FY27
- Domestic sales accounted for 94% of Q2 revenue; export sales grew 27.2% YoY in Q2
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 2/11, checklist 3, usefulness 4, readability 5, clarity 4, misleading 2; worst: Incorrect YoY PAT decline and unsupported claim about missing management targets
- Q2 FY27 revenue ₹723.1 Cr, up 55.3% YoY and 5.0% QoQ; H1 FY27 revenue ₹1,411.7 Cr, up 52.2% YoY
- Q2 FY27 PAT ₹47.0 Cr, down 41.6% YoY and 41.4% QoQ; EPS ₹34.71 vs ₹59.19 in Q1 FY27
- H1 FY27 domestic sales ₹1,313.4 Cr (+53.4% YoY); export sales ₹98.3 Cr (+37.2% YoY)
- Q2 FY27 results are behind management's earlier targets, with PAT and EPS declining sharply QoQ

### RPTECH: press_release Q2 FY27

Rashi Peripherals Limited has informed the Exchange regarding a press release dated November 05, 2026, titled "Rashi Peripherals Delivers Highest-Ever PAT Q2-2027 with YOY Growth of 120% and YTD of 94  
PDF: `data/companies/RPTECH/filings/20261105_press_release_RASHI2024_05112026211903_Press_Release.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8  
Ranking: D > A > C1  
Judge: S3 is the most complete and accurate on financials and strategy, while S2 contains a major EBITDA error and an unsupported statement.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/12, checklist 6, usefulness 4, readability 4, clarity 4, misleading 2; worst: unsupported claim about being ahead of management targets
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.8% YoY; H1 FY27 revenue ₹11,287.0 Cr, up 54.5% YoY
- Q2 FY27 EBITDA ₹220.1 Cr, up 112.2% YoY; EBITDA margin 3.56%, up 106 bps YoY
- Q2 FY27 PAT ₹130.7 Cr, up 120.8% YoY; EPS ₹18.63, up 111.5% YoY
- Acquisition of 67% in VDA Infosolutions and JV with Restar Corporation to enter enterprise IT and semiconductor segments
- Branch expansion and IT systems progress; quarter ahead of management's earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/5, checklist 3, usefulness 2, readability 3, clarity 3, misleading 2; worst: EBITDA understated by 10x and fabricated omission comment
- Q2 FY27 EBITDA ₹22.01 Cr, up 112.2% YoY; EBITDA margin 3.56%, up 106 bps YoY
- Strategic expansion via 67% stake acquisition in VDA Infosolutions and JV with Restar Corporation for semiconductors
- Growth driven by transition to integrated solutions across ICT, Enterprise, and Semiconductor segments
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/16, checklist 6, usefulness 5, readability 4, clarity 4, misleading 1; worst: imprecise wording around 800+ districts expansion
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.8% YoY; H1 FY27 revenue ₹11,287.0 Cr, up 54.5% YoY
- Q2 FY27 EBITDA ₹220.1 Cr, margin 3.56% (+106 bps YoY); H1 FY27 EBITDA ₹375.4 Cr, margin 3.33% (+49 bps YoY)
- Q2 FY27 PAT ₹130.7 Cr, up 120.8% YoY; EPS ₹18.63, up 111.5% YoY; highest-ever quarterly and H1 profitability
- Acquired 67% stake in VDA Infosolutions for enterprise IT/cloud/cybersecurity; JV with Restar Corp for semiconductors
- Branch expansion to 800+ districts continues

### RPTECH: presentation Q2 FY27

Rashi Peripherals Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/RPTECH/filings/20261105_presentation_RASHI2024_05112026212244_Investor_Presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 8, 10  
Ranking: D > A > C1  
Judge: S1 stays tightly grounded in the filing with balanced positives and red flags, while S2 adds unsupported management-target commentary and S3 is incomplete.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/20, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: claims management margin targets not disclosed in filing
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.8% YoY and 21.2% QoQ; EBITDA ₹220.1 Cr, margin 3.56% (+106 bps YoY)
- PAT ₹130.7 Cr, up 120.8% YoY and 25.0% QoQ; EPS ₹18.63, up 111.5% YoY; Standalone revenue ₹5,707.5 Cr, PAT ₹152.9 Cr
- H1 FY27 consolidated revenue ₹11,287.0 Cr, up 54.5% YoY; EBITDA ₹375.4 Cr, margin 3.33%; PAT ₹235.3 Cr, up 94.6% YoY
- Exceptional item of ₹41.4 Cr in Q2 FY27 standalone results; Net debt to equity at 0.76x as of H1 FY27
- Results ahead of management's earlier 20% CAGR and EBITDA margin targets; strong growth driven by distribution and managed services expansion

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/10, checklist 4, usefulness 2, readability 3, clarity 3, misleading 1; worst: missing revenue and incomplete statement
- Consolidated EBITDA ₹220.1 Cr, up 112.2% YoY; EBITDA margin 3.56%, up 106 bps YoY
- Consolidated PAT ₹130.7 Cr, up 120.8% YoY; EPS ₹18.63 vs ₹8.81 YoY
- Standalone Q2 FY27 PAT ₹152.9 Cr, up 171.6% YoY; includes ₹41.4 Cr exceptional item
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹6,185.1 Cr, up 48.8% YoY and 21.2% QoQ; H1 FY27 revenue ₹11,287.0 Cr, up 54.5% YoY
- Q2 FY27 consolidated EBITDA ₹220.1 Cr, margin 3.56% (up 106 bps YoY); PAT ₹130.7 Cr, up 120.8% YoY; EPS ₹18.63
- Standalone Q2 FY27 PAT ₹152.9 Cr includes ₹41.4 Cr exceptional item; consolidated PAT excludes this one-off
- Net debt-to-equity rose to 0.76x in H1 FY27 from 0.43x in FY26; operating cash flow was negative ₹516.5 Cr
- management reiterates expansion into managed services and semiconductors

### DBREALTY: results Q2 FY27

Outcome of the Board meeting-  Submission of financial results for second quarter and half year ended 30th September, 2026   
PDF: `data/companies/DBREALTY/filings/20261105_results_DBR_05112026212051_Outcome_financial_results.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 9, 10  
Ranking: C1 > A > D  
Judge: S3 is the most decision-useful because it includes half-year trends and legal/acquisition context, while S1 and S2 both misstate YoY PAT direction and provide less context.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/8, checklist 6, usefulness 4, readability 5, clarity 4, misleading 2; worst: Claims PAT grew YoY when it actually fell
- Q2 FY27 consolidated revenue ₹156.4 Cr, up 14.3% YoY and 41.2% QoQ; standalone revenue nil
- Q2 FY27 consolidated PAT ₹8.38 Cr, up 0.8% YoY; EPS ₹0.13; Standalone PAT loss ₹23.8 Cr, EPS -₹0.44
- finance cost ₹33.97 Cr, up 16.6% YoY
- Impairment/credit loss reversal ₹0.30 Cr; major legal matters ongoing, no adverse impact expected

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/11, checklist 5, usefulness 5, readability 4, clarity 4, misleading 1; worst: Incorrect YoY PAT growth calculation
- Q2 FY27 consolidated revenue ₹156.42 Cr, up 14.4% YoY; H1 FY27 revenue ₹267.21 Cr, down 26.3% YoY
- Consolidated PAT ₹8.38 Cr, up 11.1% YoY and up 1,171.7% QoQ from a loss of ₹1.33 Cr
- Consolidated EPS ₹0.13 vs ₹0.19 YoY; H1 FY27 PAT ₹7.05 Cr vs ₹23.68 Cr YoY
- Acquisition of Radius Estates and Developers by subsidiary expected to complete by December 2027; ₹66.00 Cr advance paid
- Legal update: MHADA development charge demand of ₹60.45 Cr contested in Supreme Court; Salt Department land dispute pending Supreme Court admission

**D: local qwen3.8:27b, one-shot**: wrong 2/8, checklist 4, usefulness 3, readability 5, clarity 4, misleading 2; worst: Incorrectly states YoY PAT growth
- Q2 FY27 consolidated revenue ₹156.4 Cr, up 14.7% YoY and 41.2% QoQ; H1 FY27 revenue ₹267.2 Cr
- Q2 FY27 consolidated PAT ₹8.4 Cr, up 15.8% YoY; EPS ₹0.13 vs ₹0.19 a year ago
- H1 FY27 consolidated PAT ₹7.1 Cr, down 70.2% YoY; H1 FY27 EPS ₹0.42 vs ₹0.42 a year ago
- Acquisition of Radius Estates pending; BHGCPL share transfer awaiting lender consent

### ADVAIT: transcript Q2 FY27

Advait Energy Transitions Limited has informed the Exchange about Transcript   
PDF: `data/companies/ADVAIT/filings/20261105_transcript_ADVAITENERGY_05112026232429_AETL_Transcript_SE_s.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10  
Ranking: A > C1 > D  
Judge: S1 best balances financial performance, order book, capex and management outlook, while S2 is the shortest and least informative.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0; worst: Misses debt increase, funding plans and sector risks/headwinds
- Q2 FY27 consolidated revenue ₹221 Cr, up 40.8% YoY; H1 FY27 revenue ₹400 Cr, up 45.4% YoY
- Q2 EBITDA ₹32 Cr, up 84.4% YoY; margin 14.5% (+350 bps YoY); Q2 PAT ₹19 Cr, up 88.5% YoY
- Order book ₹1,575 Cr as of 2026-09-30, up 47% YoY; H1 executed orders ₹400 Cr; major new BESS and PTS orders
- Capex in H1 FY27 ₹101 Cr; full-year planned ₹300–350 Cr; Gangad facility and 2.5 GWh BESS plant to be operational by Q4 FY27
- Management guides for FY27 revenue >₹1,000 Cr, 14% EBITDA margin; business mix shifting to manufacturing, NRE segment to equal PTS in 2–3 years

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/17, checklist 7, usefulness 4, readability 4, clarity 5, misleading 0; worst: Misses operational guidance, project milestones and balance-sheet concerns
- Q2 FY27 consolidated revenue ₹221.0 Cr, up 40.8% YoY; H1 FY27 revenue ₹400.0 Cr, up 45.4% YoY
- Q2 FY27 EBITDA ₹32.0 Cr, up 84.4% YoY; EBITDA margin 14.5% vs 11.0% YoY; Q2 PAT ₹19.0 Cr, up 88.5% YoY
- H1 FY27 EBITDA ₹57.0 Cr, up 82.6% YoY; H1 FY27 PAT ₹34.0 Cr, up 77.9% YoY
- Order book ₹1,575.0 Cr as of 30 Sep 2026, up 47% YoY; management targets ₹5,000 Cr revenue target
- Capex of ₹101.0 Cr incurred in H1 FY27; ₹140.0 Cr planned for H2 FY27

**D: local qwen3.8:27b, one-shot**: wrong 0/14, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0; worst: Too brief; omits capex, margins outlook and balance-sheet risks
- Q2 FY27 consolidated revenue ₹221 Cr, up 40.8% YoY; H1 FY27 revenue ₹400 Cr, up 45.4% YoY
- Q2 FY27 EBITDA ₹32 Cr (14.5% margin, +350 bps YoY); PAT ₹19 Cr, up 88.5% YoY
- Order book ₹1,575 Cr as of 30 Sep 2026, up 47% YoY; H1 execution ₹400 Cr
- Gangad Phase 1 and 2.5 GWh BESS facilities targeted operational by Q4 FY27
- FY27 revenue target ₹1,100 Cr reaffirmed; 5-year target ₹5,000 Cr cited

