# Summary comparison: Fri 06 Nov 2026

49 filings (results, press releases, presentations, transcripts), each read by every model below and graded blind by gpt-5.2-chat against the filing's pages. Wrong figures = wrong / figures stated; checklist covered = items covered / items the filing contains; usefulness, readability and clarity are 1-5 averages; misleading statements are a total; ranked best = filings where it came first.

| Model used | Wrong figures | Checklist covered | Usefulness | Readability | Clarity | Misleading statements | Ranked best |
|---|---|---|---|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 42 / 648 | 283 / 347 | 4.2 | 4.2 | 4.2 | 46 | 26 |
| C1: local gemma4:26b-a4b, one-shot | 81 / 520 | 246 / 347 | 3.3 | 4.4 | 3.9 | 54 | 10 |
| D: local qwen3.8:27b, one-shot | 42 / 414 | 180 / 231 | 3.9 | 4.2 | 3.9 | 33 | 13 |

| Model used | Filings | Avg seconds per filing | Slowest |
|---|---|---|---|
| A: gpt-4.1, as the dashboard shows now | 49 | 16 | 134 |
| C1: local gemma4:26b-a4b, one-shot | 49 | 41 | 81 |
| D: local qwen3.8:27b, one-shot | 34 | 239 | 486 |

## Filings

### RELTD: press_release Q2FY27

we write to inform you that the Company has executed a loan agreement with  Tata Capital Limited  (lender) for a Rupee Term Loan facility of Rs 100 crore.   
PDF: `data/tracker/filings/RELTD/20261106_press_release_RAVINDRA_06112026001605_REL_TCL_Disclosure_05-11-2026-.pdf`  
Checklist items in the filing: 10  
Ranking: A > D > C1  
Judge: S3 is the most complete because it captures both the promoter share pledge and the board nominee/default-trigger provisions, while S2 omits key risk-related details.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/3, checklist 1, usefulness 5, readability 5, clarity 5, misleading 0
- REL executed a loan agreement with Tata Capital Limited for a Rupee Term Loan facility of Rs 100 crore
- The loan will be used to infuse unsecured loans into Energy In Motion Limited or its subsidiaries
- Interest rate is 12.75% p.a., payable monthly, with security including asset charges, guarantees, and promoter share pledge
- Tata Capital may appoint a board nominee if an event of default occurs

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/3, checklist 1, usefulness 4, readability 5, clarity 4, misleading 0; worst: omits board nominee/default clause and promoter share pledge
- Company executed a Rupee Term Loan agreement with Tata Capital Limited for ₹100.0 Cr
- Facility will be used to infuse unsecured loans into Energy In Motion Limited or its subsidiaries
- Loan carries a floating interest rate of 12.75% p.a. payable monthly
- Security includes first pari passu charge on assets, cash flows from project SPVs, and promoter guarantees

**D: local qwen3.8:27b, one-shot**: wrong 0/3, checklist 1, usefulness 4, readability 5, clarity 5, misleading 0
- Ravindra Energy executed a ₹100 Cr term loan with Tata Capital on 5 Nov 2026
- Funds will be infused as unsecured loans into jointly controlled entity Energy In Motion Limited
- Loan carries 12.75% p.a. floating interest, secured by assets, cash flows, and promoter guarantees
- Tata Capital reserves the right to appoint a board nominee upon an event of default

### TECHD: press_release Q2FY27

TechD Cybersecurity Limited has informed the Exchange about Awarding of order(s)/contract(s)   
PDF: `data/tracker/filings/TECHD/20261106_press_release_TECHDEFENCE_06112026100202_TECHD_SEBI_LODR_Disclosure_Fluent_06Nov2026_v4-signed.pdf`  
Checklist items in the filing: 5, 10  
Ranking: A > D > C1  
Judge: S3 is the most complete with contract scope, duration and renewal terms, while S1 is the briefest and omits several commercially relevant details.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/4, checklist 1, usefulness 5, readability 4, clarity 5, misleading 0; worst: Does not mention pending MSA/PO execution disclosure
- TechD Cybersecurity Limited received a material international contract for End-to-End Managed Security Services worth USD 380,000 (₹3.61 Cr) over two years
- The customer is a global SaaS management platform provider headquartered in Sydney, Australia; contract is a cross-border export of services invoiced in USD
- Services include 24x7x365 SOC monitoring, administration of five security tools, incident response retainer, and security testing, delivered from Ahmedabad
- Execution period is a committed two-year term starting by 15 November 2026, with an optional third year at a capped +10% uplift

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/2, checklist 1, usefulness 3, readability 5, clarity 5, misleading 0; worst: Misses key scope details and optional third-year renewal terms
- TechD Cybersecurity received a material contract for End-to-End Managed Security Services (MSSP) from a large global enterprise SaaS company
- Total contract value is ₹3.61 Cr over a two-year committed term
- The engagement is a cross-border export of services to a customer in Australia
- Services are scheduled to commence on or before 15 November 2026

**D: local qwen3.8:27b, one-shot**: wrong 0/2, checklist 1, usefulness 4, readability 5, clarity 5, misleading 0; worst: Does not mention execution timeline or renewal uplift
- TechD Cybersecurity won a cross-border MSSP contract worth USD 380,000 (₹3.61 Cr) for a two-year term
- The order is from an international SaaS company in Australia, delivered from Ahmedabad SOC
- Services include 24x7x365 SOC monitoring, tool administration, incident response, and security testing
- The contract is an export of services, invoiced in USD, with no Indian GST applicable

### GODREJAGRO: results Q2 FY27

Godrej Agrovet Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/GODREJAGRO/filings/20261106_results_GODREJAGRO_06112026112016_BSENSEOUTCOME06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: D > A > C1  
Judge: S3 is the most accurate on revenue and margins, while S1 heavily mixes standalone and consolidated numbers and gets multiple growth rates wrong.

**A: gpt-4.1, as the dashboard shows now**: wrong 2/5, checklist 3, usefulness 3, readability 3, clarity 3, misleading 2; worst: uses standalone PAT and wrong EPS for consolidated results
- Q2 FY27 consolidated revenue ₹2,994.98 Cr, up 16.7% YoY and 4.9% QoQ; H1 FY27 revenue ₹5,850.20 Cr
- PAT ₹128.31 Cr, up 52.2% YoY; EPS ₹6.99
- Animal Nutrition and Vegetable Oil segments led growth; Crop Care posted a loss, Dairy segment in loss
- Q2 FY27 results ahead of management's earlier targets for revenue growth and Animal Feed EBIT/ton
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 8/10, checklist 4, usefulness 1, readability 4, clarity 2, misleading 4; worst: mixed up standalone and consolidated figures and growth rates
- Q2 FY27 consolidated revenue ₹2,995.09 Cr, down 0.77% YoY and up 19.2% QoQ
- Q2 FY27 consolidated PAT ₹128.31 Cr, down 43.4% YoY and up 52.5% QoQ
- Q2 FY27 consolidated EPS ₹5.99 vs ₹4.81 YoY
- Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27
- Operating margin for Q2 FY27 was 9.48%, down from 10.32% YoY

**D: local qwen3.8:27b, one-shot**: wrong 1/9, checklist 4, usefulness 4, readability 5, clarity 5, misleading 1; worst: uses standalone PAT instead of consolidated PAT
- Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ
- PAT ₹128.3 Cr, up 52.4% YoY but down 15.4% QoQ; EPS ₹5.99 vs ₹4.81 YoY
- Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ
- Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable

### GODREJAGRO: results Q2 FY27

Financial Results Updates   
PDF: `data/companies/GODREJAGRO/filings/20261106_results_GODREJAGRO_06112026112757_BSENSEOUTCOME06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 8, 9, 10  
Ranking: D > A > C1  
Judge: S1 is closest to the filing despite the PAT mistake, while S2 and S3 repeatedly mix up quarterly figures and margins from different periods.

**A: gpt-4.1, as the dashboard shows now**: wrong 7/12, checklist 6, usefulness 2, readability 4, clarity 3, misleading 3; worst: mixes Q1 and Q2 profitability and margin figures plus unsupported guidance claim
- Q2 FY27 consolidated revenue ₹2,994.98 Cr, up 16.7% YoY and 4.9% QoQ; H1 FY27 revenue ₹5,850.20 Cr
- PAT for Q2 FY27 at ₹128.31 Cr, up 52.2% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.06 Cr
- EBITDA margin for Q2 FY27 at 8.41%, up 10 bps YoY; net profit margin at 4.49% vs 3.29% YoY
- Animal Nutrition and Vegetable Oil segments led growth; Crop Care Business posted a loss in Q2 FY27
- quarter ahead of management's earlier targets for growth and margin

**C1: local gemma4:26b-a4b, one-shot**: wrong 7/11, checklist 5, usefulness 1, readability 4, clarity 2, misleading 4; worst: most growth and margin figures are incorrect or mixed up
- Q2 FY27 consolidated revenue ₹2,995.09 Cr, down 0.77% YoY and up 19.2% QoQ
- Q2 FY27 consolidated PAT ₹128.31 Cr, down 43.4% YoY and up 52.5% QoQ
- Q2 FY27 consolidated EPS ₹5.99 vs ₹4.81 YoY
- Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27
- Operating margin for Q2 FY27 was 9.48%, down from 10.32% YoY

**D: local qwen3.8:27b, one-shot**: wrong 3/12, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: uses wrong consolidated PAT figure and growth rates
- Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ
- PAT ₹128.3 Cr, up 52.4% YoY but down 15.4% QoQ; EPS ₹5.99 vs ₹4.81 YoY
- Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ
- Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable

### GODREJAGRO: press_release Q2 FY27

Limited Review Report   
PDF: `data/companies/GODREJAGRO/filings/20261106_press_release_GODREJAGRO_06112026112828_BSENSEOUTCOME06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: D > A > C1  
Judge: S2 stays closest to the reported consolidated numbers, while S1 mixes standalone and consolidated metrics and S3 adds unsupported commentary.

**A: gpt-4.1, as the dashboard shows now**: wrong 3/13, checklist 5, usefulness 3, readability 4, clarity 3, misleading 2; worst: unsupported claim about results being ahead of management targets
- Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 16.7% YoY and 5.0% QoQ; H1 FY27 revenue ₹5,850.2 Cr
- PAT for Q2 FY27 at ₹128.3 Cr, up 52.3% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.1 Cr
- Operating margin for Q2 FY27 at 6.67% (down 164 bps YoY); net profit margin 4.49% (up 120 bps YoY)
- Astec LifeSciences rights issue participation noted
- Q2 FY27 results ahead of management's earlier targets for growth and Animal Feed EBIT/ton; Astec LifeSciences breakeven not specifically confirmed

**C1: local gemma4:26b-a4b, one-shot**: wrong 5/11, checklist 4, usefulness 2, readability 4, clarity 3, misleading 3; worst: mixes standalone PAT/EPS with consolidated results and misstates margin
- Q2 FY27 consolidated revenue ₹2,995.09 Cr, up 16.7% YoY and 4.9% QoQ
- Consolidated EBITDA margin 7.52%, down 179 bps YoY; EBITDA ₹225.57 Cr
- Consolidated PAT ₹132.59 Cr, up 56.1% YoY and 4.1% QoQ; EPS ₹6.89
- Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27
- Animal Nutrition remains largest segment with ₹1,386.83 Cr revenue in Q2 FY27

**D: local qwen3.8:27b, one-shot**: wrong 1/12, checklist 4, usefulness 4, readability 5, clarity 4, misleading 1; worst: incorrect QoQ PAT direction and change
- Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ
- PAT ₹128.3 Cr, up 52.4% YoY but down 19.7% QoQ; EPS ₹5.99 vs ₹4.81 YoY
- Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ
- Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable

### GODREJAGRO: press_release Q2 FY27

Disclosure under Regulation 52(4)   
PDF: `data/companies/GODREJAGRO/filings/20261106_press_release_GODREJAGRO_06112026112910_BSENSEOUTCOME06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: C1 > D > A  
Judge: S3 is most decision-useful because it adds segment trends and margins despite basis errors, while S2 introduces unsupported guidance commentary not present in the filing.

**A: gpt-4.1, as the dashboard shows now**: wrong 5/13, checklist 5, usefulness 2, readability 4, clarity 2, misleading 2; worst: Adds unsupported claims about management targets and mixes PAT/EPS bases
- Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 16.7% YoY and 5.0% QoQ; H1 FY27 revenue ₹5,850.2 Cr
- PAT for Q2 FY27 at ₹128.3 Cr, up 52.3% YoY; EPS ₹6.99 vs ₹4.81 YoY; H1 FY27 PAT ₹231.1 Cr
- Operating margin for Q2 FY27 at 6.67% (down 164 bps YoY); net profit margin 4.49% (up 120 bps YoY)
- Astec LifeSciences rights issue participation noted
- Q2 FY27 results ahead of management's earlier targets for growth and Animal Feed EBIT/ton; Astec LifeSciences breakeven not specifically confirmed

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/12, checklist 4, usefulness 4, readability 4, clarity 3, misleading 1; worst: Uses standalone PAT and EPS while calling them consolidated
- Q2 FY27 consolidated revenue ₹2,995.09 Cr, up 16.7% YoY and 4.9% QoQ
- Consolidated EBITDA margin 7.52%, down 179 bps YoY; EBITDA ₹225.57 Cr
- Consolidated PAT ₹132.59 Cr, up 56.1% YoY and 4.1% QoQ; EPS ₹6.89
- Vegetable Oil segment revenue grew significantly to ₹809.32 Cr in Q2 FY27
- Animal Nutrition remains largest segment with ₹1,386.83 Cr revenue in Q2 FY27

**D: local qwen3.8:27b, one-shot**: wrong 4/12, checklist 4, usefulness 3, readability 4, clarity 3, misleading 1; worst: Mixes consolidated PAT with EPS attributable basis
- Q2 FY27 consolidated revenue ₹2,995.1 Cr, up 16.8% YoY and 5.0% QoQ
- PAT ₹128.3 Cr, up 52.4% YoY but down 19.7% QoQ; EPS ₹5.99 vs ₹4.81 YoY
- Operating margin 6.67%, down 164 bps YoY and 174 bps QoQ
- Crop Care and Dairy segments posted losses; Vegetable Oil and Animal Nutrition remained profitable

### GODREJAGRO: press_release Q2 FY27

Godrej Agrovet Limited has informed the Exchange regarding a press release dated November 06, 2026, titled "Media Release".   
PDF: `data/companies/GODREJAGRO/filings/20261106_press_release_GODREJAGRO_06112026114412_BSENSEMEDIARELEASE06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9  
Ranking: D > C1 > A  
Judge: S1 is the most balanced and fully grounded in the filing, while S3 adds extra operational detail but introduces an unsupported claim about management targets.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/16, checklist 6, usefulness 5, readability 4, clarity 4, misleading 1; worst: claims alignment with earlier management targets not stated in filing
- Q2 FY27 consolidated revenue ₹2,995 cr, up 17% YoY; H1 FY27 revenue ₹5,847 cr, up 13% YoY
- Q2 EBITDA ₹222 cr, flat YoY; EBITDA margin 7.4%, down 120 bps; PAT ₹103 cr, up 22% YoY
- Animal Nutrition and Oil Palm led growth; Crop Care revenue up 42% but margin declined; Astec revenue down 3%
- Working capital days improved to 21 (₹655 cr) from 32 (₹894 cr) YoY; input cost inflation and El Niño impacted margins
- Q2 results in line with management's earlier targets for volume-led growth; Astec turnaround remains a focus

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/9, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses expansion and strategic initiatives
- Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 17.0% YoY; H1 FY27 revenue ₹5,847.0 Cr, up 13.0% YoY
- Q2 FY27 EBITDA ₹222.0 Cr, flat YoY; EBITDA margin 7.4%, down 120 bps YoY
- Q2 FY27 PAT ₹103.0 Cr, up 22.0% YoY
- Animal Nutrition and Oil Palm drove growth; Crop Care profitability impacted by El Niño and poor cotton herbicide demand
- Management noted challenges from El Niño-related weather disruptions and input cost inflation

**D: local qwen3.8:27b, one-shot**: wrong 0/11, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹2,995 Cr, up 17% YoY; H1 FY27 revenue ₹5,847 Cr, up 13% YoY
- Q2 EBITDA flat at ₹222 Cr with margin down 120 bps to 7.4%; H1 EBITDA down 5% to ₹476 Cr
- Q2 PAT ₹103 Cr, up 22% YoY; H1 PAT ₹231 Cr, down 1% YoY
- Animal Nutrition and Oil Palm led growth; Crop Care and Astec faced headwinds from El Niño and weak demand
- strategic transformation in Animal Nutrition and Oil Palm progressing

### GODREJAGRO: presentation Q2 FY27

Godrej Agrovet Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/GODREJAGRO/filings/20261106_presentation_GODREJAGRO_06112026114951_BSENSEINVESTORSPRESENTATION06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: D > A > C1  
Judge: S2 stands out by adding expansion commissioning details and H1 non-recurring context, while the others mainly summarize headline financials and operating trends.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: Omits expansion/capacity progress and exceptional items
- Q2 FY27 consolidated revenue ₹2,995 Cr, up 17% YoY; H1 FY27 revenue ₹5,847 Cr, up 13% YoY
- Q2 FY27 EBITDA ₹222 Cr (flat YoY); EBITDA margin 7.4% (down 120 bps YoY)
- Q2 FY27 PAT ₹103 Cr, up 22% YoY; PAT margin 3.4% (up 10 bps YoY)
- Animal Nutrition revenue up 14% YoY, Oil Palm up 28% YoY, Crop Care up 42% YoY but EBIT down 23%
- El Niño, input cost inflation, and commodity volatility are key headwinds; premiumization and product innovation are tailwinds

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/12, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: Misses strategic expansion/capex updates and one-offs
- Q2 FY27 consolidated revenue ₹2,995.0 Cr, up 17.0% YoY; H1 FY27 revenue ₹5,847.0 Cr, up 13.0% YoY
- Q2 FY27 EBITDA ₹222.0 Cr, flat YoY; EBITDA margin 7.4%, down 120 bps YoY
- Q2 FY27 PAT ₹103.0 Cr, up 22.0% YoY; PBT ₹131.0 Cr, up 5.0% YoY
- Animal Nutrition and Oil Palm drove growth, while Crop Care and Astec faced margin pressure from El Niño
- Management noted high input cost volatility and El Niño impact on monsoon and crop damage

**D: local qwen3.8:27b, one-shot**: wrong 0/17, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹2,995 Cr, up 17% YoY; EBITDA ₹222 Cr flat YoY, margin 7.4% down 120 bps
- PAT ₹103 Cr, up 22% YoY; margin 3.4% up 10 bps
- Animal Nutrition revenue +14%, Oil Palm +28%, Crop Care +42%; Astec revenue -3% on weak demand
- El Niño and geopolitical inflation pressured margins; Khammam mill and CPKO refinery commissioned
- H1 FY27 revenue ₹5,847 Cr, up 13% YoY; PAT ₹229 Cr, down 2% YoY excluding non-recurring items

### FRACTAL: results Q2 FY27

Transcript of Earnings Conference Call pertaining to the Unaudited Consolidated and StandaloneFinancial Results for the quarter and six months ended September 30, 2026   
PDF: `data/tracker/filings/FRACTAL/20261106_results_FRACTAL_06112026123205_Earning_Call_Transcript.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S3 best captures both the financial metrics and management outlook/headwinds, while S2 includes an inferred EBITDA figure not explicitly disclosed in the filing.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/15, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue was ₹957 Cr, up 20% YoY and 5% QoQ; H1 FY27 revenue reached ₹1,869 Cr, up 20% YoY
- Adjusted EBITDA margin expanded 123 bps YoY to 16.2%; adjusted EBITDA grew 30% YoY; gross margin was 44%, down 225 bps YoY
- Net income for Q2 FY27 grew 139% YoY to ₹79 Cr; diluted EPS was ₹4.48, up 132% YoY; H1 FY27 PAT was ₹151 Cr, up 114% YoY
- Product revenue was ₹38 Cr (4% of revenue), up 39% YoY; RPO for products exceeded ₹200 Cr; Fractal Alpha revenue grew 40% YoY
- Management expects sequential margin and profitability improvement in H2 FY27, with gross margins to recover and Fractal Alpha to approach breakeven by year-end

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/12, checklist 5, usefulness 3, readability 4, clarity 4, misleading 1; worst: states EBITDA amount not disclosed in filing
- Q2 FY27 consolidated revenue ₹957.0 Cr, up 20.0% YoY and 5.0% QoQ; H1 FY27 revenue ₹1,869.0 Cr, up 20.0% YoY
- Adjusted EBITDA ₹155.0 Cr, up 30.0% YoY; EBITDA margin 16.2%, up 123 bps YoY
- Consolidated PAT ₹79.0 Cr, up 139.4% YoY
- Product revenue ₹38.0 Cr (4% of revenue); RPO for products exceeds ₹200 Cr
- Management targets EBITDA of 22% while maximizing revenue growth; expects TMT recovery in H2 FY27
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/11, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹957 Cr, up 20% YoY and 5% QoQ; constant currency growth 10% YoY
- Adjusted EBITDA margin 16.2%, up 123 bps YoY; net income ₹79 Cr, up 139% YoY, margin 8.3%
- Products revenue ₹38 Cr (4% of total); RPO >₹200 Cr; Fractal Alpha revenue ₹34 Cr, up 40% YoY
- Gross margin 44%, down 225 bps YoY due to AI talent investment; DSO rose to 76 days
- Management targets 22% EBITDA margin while maximizing growth; Qure.ai share of loss ₹23 Cr

### MEDIASSIST: transcript Q2 FY27

Medi Assist Healthcare Services Limited has informed the Exchange about Transcript of Q2 & H1 FY27 Earnings Conference Call   
PDF: `data/companies/MEDIASSIST/filings/20261106_transcript_MEDIASSIST_06112026124446_MAHSSEintimationTranscript06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 7, 8, 9, 10  
Ranking: C1 > D > A  
Judge: S3 best balances financial performance with business drivers and risks, while S1 is more numbers-focused and S2 adds a slightly unsupported interpretation.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/13, checklist 6, usefulness 4, readability 5, clarity 4, misleading 1; worst: states margin normalization without clear support or quantified guidance
- Q2 FY27 consolidated revenue ₹241.5 Cr, up 3.9% YoY; H1 FY27 revenue ₹478 Cr, up 13.0% YoY
- Q2 EBITDA ₹49.2 Cr, margin 20.4% (up 331 bps YoY); Q2 PAT ₹21.6 Cr, up 167.5% YoY
- Retention rate in H1 at 90.5%, expected to normalize to 93–94% in 3–4 quarters; group business market share 34.1%
- Tech/platform revenue up 94.8% YoY in Q2 to ₹11.2 Cr; international revenue up 7.7% YoY to ₹10.7 Cr
- Management reiterates guidance to grow at or above market; margin normalization and Paramount integration complete as per earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/11, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0; worst: omits buyback and capital allocation details
- Q2 FY27 consolidated revenue ₹245.4 Cr, up 4.5% YoY; H1 FY27 revenue ₹492.4 Cr, up 13.8% YoY
- Q2 FY27 EBITDA ₹49.2 Cr, up 23.9% YoY; EBITDA margin 20.4%, up 331 bps YoY
- Q2 FY27 reported PAT ₹21.6 Cr, up 167.5% YoY; H1 FY27 reported PAT ₹49.2 Cr, up 60.2% YoY
- Management expects retention rates to normalize to 93-94% within the next 3-4 quarters
- Tailwinds include expansion into manufacturing and consumer goods sectors; headwinds include IT-ITES headcount stagnation

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: omits operating tailwinds and headwinds
- Q2 FY27 consolidated revenue ₹241.5 Cr, up 3.9% YoY; H1 revenue ₹478 Cr, up 13.0% YoY
- Q2 EBITDA ₹49.2 Cr, margin 20.4% (+331 bps YoY); H1 EBITDA ₹97.2 Cr, margin 20.3% (+103 bps YoY)
- Q2 PAT ₹21.6 Cr, up 167.5% YoY; H1 PAT ₹49.2 Cr, up 60.2% YoY
- Group retention 90.5% in H1, expected to normalize to 93-94% in 3-4 quarters; same-store growth 7-8%
- Announced share buyback up to ₹49.3 Cr at ₹425/share; plans to return 50% of cumulative adjusted FCF

### SHAILY: transcript Q2 FY27

Shaily Engineering Plastics Limited has informed the Exchange about Transcript   
PDF: `data/companies/SHAILY/filings/20261106_transcript_Shailyengineering_06112026125240_Q2H1FY27_transcipt_CL_SIGNED.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S3 is the most decision-useful because it combines financial performance with guidance, utilization, tailwinds and headwinds, while S1 is mostly a bare financial recap.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/21, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0; worst: Does not mention one-off costs or subsidiary losses
- Q2 FY27 consolidated revenue ₹320 Cr, up 24% YoY and 14% QoQ; highest ever quarterly revenue
- EBITDA ₹102 Cr, up 25% YoY, margin 31.9%; PAT ₹61 Cr, up 20% YoY; gross margin 60%, up 70 bps YoY
- Healthcare segment revenue ₹175 Cr, up 78% YoY, now 55% of total; delivered 10.4m devices, on track to exceed 36m full-year guidance
- Consumer revenue ₹116 Cr, down 14% YoY, flat QoQ; Industrial revenue ₹29 Cr, up 23% YoY; capacity utilization 52.5%
- Management confident of exceeding device guidance, margin resilience; Abu Dhabi facility expansion ready by FY28; tailwinds from GLP-1 generics, headwinds from input cost volatility and subdued consumer demand

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/18, checklist 4, usefulness 3, readability 5, clarity 5, misleading 0; worst: Misses guidance, capex and risks
- Q2 FY27 consolidated revenue ₹320.0 Cr, up 24.0% YoY and 14.0% QoQ; highest ever quarterly revenue
- Q2 FY27 EBITDA ₹102.0 Cr, up 25.0% YoY; EBITDA margin 31.9% vs 31.8% YoY
- Q2 FY27 PAT ₹61.0 Cr, up 20.0% YoY; PAT margin 19.2% vs 20.0% YoY
- Healthcare revenue ₹175.0 Cr in Q2, up 78.0% YoY; 10.4m devices delivered in Q2
- Consumer revenue ₹116.0 Cr, down 14.0% YoY; Industrial revenue ₹29.0 Cr, up 23.0% YoY

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 6, usefulness 4, readability 5, clarity 4, misleading 0; worst: Omits consumer weakness and headwinds
- Q2 FY27 consolidated revenue ₹320 Cr, up 24% YoY and 14% QoQ; highest ever quarterly revenue
- EBITDA ₹102 Cr (31.9% margin), up 25% YoY; first quarter to cross ₹100 Cr EBITDA milestone
- PAT ₹61 Cr, up 20% YoY; Healthcare contributed 55% of revenue, growing 78% YoY
- Healthcare device volume 10.4 Mn in Q2; on track to exceed 36 Mn full-year guidance
- Abu Dhabi facility expansion confirmed ready by end of FY28; Consumer Electronics capex ~₹100 Cr

### SUPRIYA: results Q2 FY27

Supriya Lifescience Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/SUPRIYA/filings/20261106_results_SUPRIYA_06112026125143_OutcomeofBM061126.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 9, 10  
Ranking: D > A > C1  
Judge: S3 is the most complete and numerically accurate, while S2 contains a material QoQ PAT error.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/9, checklist 6, usefulness 4, readability 4, clarity 4, misleading 2; worst: adds unsupported comments about missed management targets and Ambernath
- Q2 FY27 standalone revenue ₹206.3 Cr, up 3.2% YoY, up 8.6% QoQ; expenses ₹170.8 Cr, up 27.3% YoY
- PAT ₹29.3 Cr, down 41.9% YoY, up 21.7% QoQ; EPS ₹3.63 vs ₹6.27 YoY
- Material detained by Customs in Q1 FY27 was exported after clearance on October 2, 2026
- Ambernath EBITDA positive target not addressed
- Quarter behind management's earlier targets for revenue and profit; headline: Revenue growth, but PAT sharply down YoY

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/7, checklist 5, usefulness 3, readability 5, clarity 4, misleading 1; worst: incorrectly says PAT fell QoQ
- Q2 FY27 standalone revenue ₹206.30 Cr, up 3.3% YoY and 8.8% QoQ
- Q2 FY27 standalone PAT ₹29.25 Cr, down 42.1% YoY and 17.8% QoQ
- Q2 FY27 standalone EPS ₹3.63 vs ₹6.27 in Q2 FY26
- Material intended for export in Q1 FY27 was detained by Customs; released and exported on 2026-10-02

**D: local qwen3.8:27b, one-shot**: wrong 0/11, checklist 6, usefulness 5, readability 3, clarity 4, misleading 1; worst: includes an unsupported note about a missing line in the PDF
- Standalone Q2 FY27 revenue ₹206.3 Cr, up 3.2% YoY and 8.7% QoQ; H1 FY27 revenue ₹396.0 Cr, up 14.8% YoY
- Standalone Q2 FY27 PAT ₹29.3 Cr, down 42.0% YoY but up 21.7% QoQ; EPS ₹3.63 vs ₹6.27 a year ago
- Standalone Q2 FY27 PBT ₹37.8 Cr, down 44.7% YoY; finance costs ₹0.5 Cr, depreciation ₹9.5 Cr
- Q1 FY27 export material detained by Customs, cleared and exported on 2 Oct 2026
- A line was left out: its figure isn't in the filing — check the PDF

### INFINIUM: results H1 FY27

Infinium Pharmachem Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/INFINIUM/filings/20261106_results_INFINIUM1_06112026132146_Outcome.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: C1 > A > D  
Judge: S2 is the most decision-useful because it adds the consolidation caveat and PBT context without misreporting PAT, while S1 materially overstates consolidated PAT.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 4, usefulness 4, readability 4, clarity 5, misleading 0; worst: omits consolidation caveat and other notable disclosures
- Consolidated revenue for H1 FY27 was ₹129.72 Cr, up 54.4% YoY from ₹84.05 Cr; standalone revenue was ₹112.01 Cr, up 54.3% YoY
- Consolidated expenses rose to ₹118.04 Cr from ₹76.72 Cr YoY; standalone expenses were ₹103.48 Cr, up from ₹66.70 Cr YoY
- Consolidated PAT for H1 FY27 was ₹8.93 Cr, up 59.4% YoY from ₹5.60 Cr; standalone PAT was ₹7.34 Cr, up 58.3% YoY
- Consolidated EPS for H1 FY27 was ₹5.73, up from ₹3.59 YoY; standalone EPS was ₹4.71, up from ₹2.98 YoY

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/10, checklist 5, usefulness 5, readability 4, clarity 5, misleading 0
- H1 FY27 consolidated revenue ₹129.72 Cr, up 54.3% YoY; H1 FY27 consolidated PAT ₹8.93 Cr, up 59.4% YoY
- H1 FY27 consolidated EBITDA not explicitly stated; H1 FY27 consolidated PBT ₹13.01 Cr
- Standalone H1 FY27 revenue ₹112.01 Cr, up 54.2% YoY; Standalone H1 FY27 PAT ₹7.34 Cr, up 58.1% YoY
- One unreviewed subsidiary included in consolidation, contributing ₹24.44 Cr revenue and ₹2.53 Cr PAT
- Company operates in a single segment: Intermediate Chemicals

**D: local qwen3.8:27b, one-shot**: wrong 1/10, checklist 3, usefulness 3, readability 5, clarity 4, misleading 1; worst: uses consolidated profit after tax before minority interest as PAT
- H1 FY27 consolidated revenue ₹129.72 Cr, up 54.3% YoY; standalone revenue ₹112.01 Cr, up 54.3% YoY
- Consolidated PAT ₹10.45 Cr, up 60.2% YoY; EPS ₹5.73 vs ₹3.59 a year ago
- Standalone PAT ₹7.34 Cr, up 58.2% YoY; EPS ₹4.71 vs ₹2.98 a year ago

### SUPRIYA: presentation Q2 FY27

Supriya Lifescience Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/SUPRIYA/filings/20261106_presentation_SUPRIYA_06112026132551_InvestorPresentation061126.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8  
Ranking: A > D > C1  
Judge: S1 covers most financial and operational details despite one EPS error, while S2 adds unsupported commentary and S3 omits most key metrics.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/14, checklist 7, usefulness 5, readability 4, clarity 4, misleading 1; worst: Incorrect EPS figure
- Q2 FY27 revenue ₹206.3 Cr, up 3.2% YoY and 8.7% QoQ; H1 FY27 revenue ₹396.0 Cr, up 14.8% YoY
- EBITDA ₹45.4 Cr, margin 22.0% (down 1,435 bps YoY); PAT ₹29.2 Cr, down 42.0% YoY; EPS ₹5.04
- Cost of goods sold up 27.5% YoY; other expenses up 35.6% YoY; depreciation up 42.5% YoY
- Commercial manufacturing commenced at Ambernath facility; two new anesthetic liquid inhalation products launched
- Management plans capacity expansion with new production block at Lote and new nasal line; regulatory filings and new product launches underway

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/2, checklist 2, usefulness 2, readability 4, clarity 4, misleading 1; worst: Too incomplete for investment decision
- EBITDA margin 22.0%, down 1,435 bps YoY
- Management focusing on capacity enhancement via debottlenecking and adding a new F block
- Expansion plans include a new production block at Lote and a new nasal line for finished dosage
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 1/14, checklist 6, usefulness 3, readability 3, clarity 3, misleading 2; worst: Adds unsupported comments not in filing
- Q2 FY27 consolidated revenue ₹2,063.0 Mn, up 3.2% YoY and 8.7% QoQ; H1 FY27 revenue ₹3,960.4 Mn, up 14.8% YoY
- Q2 FY27 EBITDA ₹454.0 Mn, down 37.5% YoY; margin 22.0%, down 1,435 bps YoY due to higher COGS and other expenses
- Q2 FY27 PAT ₹292.5 Mn, down 42.0% YoY; EPS ₹5.04 vs ₹6.30; H1 FY27 PAT ₹532.9 Mn, down 37.5% YoY
- Ambernath facility commercial manufacturing commenced with exhibit batch orders; EU audit scheduled for November 2026
- Ambernath EBITDA status unclear
- A line was left out: its figure isn't in the filing — check the PDF

### ROSSTECH: results Q2 FY27

Rossell Techsys Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/ROSSTECH/filings/20261106_results_9886945009_06112026132534_BM_Outcome_SE.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: D > C1 > A  
Judge: S1 is the cleanest and most accurate, while S2 introduces a misleading margin-target interpretation and S3 has multiple incorrect growth calculations despite broader coverage.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/11, checklist 4, usefulness 3, readability 4, clarity 4, misleading 1; worst: Incorrect claim that margin is ahead of earlier 17–22% target
- Q2 FY27 consolidated revenue ₹185.70 Cr, up 48.4% YoY and 20.2% QoQ; standalone revenue ₹185.48 Cr
- Q2 FY27 consolidated PAT ₹9.66 Cr, up 70.5% YoY; EPS ₹2.56 vs ₹1.50 YoY
- Finance cost rose to ₹11.44 Cr (Q2 FY27) from ₹4.99 Cr YoY; inventories and receivables increased sharply
- no mention of capex plans or execution period
- Q2 FY27 is ahead of management's earlier targets for EBITDA margin normalization (17–22%) post-FAI conversion

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/15, checklist 4, usefulness 4, readability 4, clarity 4, misleading 2; worst: Several growth-rate calculations are wrong
- Q2 FY27 consolidated revenue ₹185.70 Cr, up 48.4% YoY and 19.9% QoQ
- Consolidated PAT ₹9.66 Cr, up 69.1% YoY and 1.1% QoQ; EPS ₹2.56 vs ₹1.50 YoY
- Standalone revenue ₹185.48 Cr, up 47.8% YoY and 19.9% QoQ; PAT ₹9.42 Cr, up 88.8% YoY
- Management approved preferential issue of 25.73 lakh shares for ₹300.00 Cr

**D: local qwen3.8:27b, one-shot**: wrong 1/13, checklist 4, usefulness 5, readability 5, clarity 5, misleading 0; worst: Minor PAT QoQ growth miscalculation
- Q2 FY27 consolidated revenue ₹185.7 Cr, up 48.4% YoY and 20.2% QoQ
- PAT ₹9.7 Cr, up 70.4% YoY and 35.7% QoQ; EPS ₹2.56 vs ₹1.50 a year ago
- Finance costs ₹11.4 Cr, up 129% YoY, driven by higher borrowings and lease liabilities
- EBITDA margin not printed; OPM 13.8% vs 12.5% YoY, but no commitment status assessable

### KMEW: results Q2 FY27

Knowledge Marine & Engineering Works Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/KMEW/filings/20261106_results_KMEW_06112026133015_Results-s.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > D > C1  
Judge: S2 is the most complete because it adds cost-line detail and standalone context without major errors, while S3 contains incorrect growth calculations.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 5, usefulness 5, readability 4, clarity 4, misleading 1; worst: unsupported claim about management targets
- Q2 FY27 consolidated revenue ₹70.81 Cr, up 41% YoY, down 39% QoQ
- Q2 FY27 consolidated PAT ₹21.53 Cr, up 81% YoY, EPS ₹1.55; standalone PAT ₹17.03 Cr, up 70% YoY, EPS ₹1.38
- Q2 FY27 finance cost ₹3.17 Cr, depreciation ₹6.22 Cr, other income ₹10.45 Cr
- Share split approved, effective November 6, 2026; EPS figures restated for all periods
- Quarter in line with management's earlier targets
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/9, checklist 4, usefulness 3, readability 4, clarity 4, misleading 2; worst: incorrect YoY PAT growth figure
- Q2 FY27 consolidated revenue ₹70.81 Cr, up 41.4% YoY; H1 FY27 revenue ₹186.22 Cr, up 89.8% YoY
- Q2 FY27 consolidated PAT ₹21.53 Cr, up 116.5% YoY
- Company completed a 5:1 stock split effective November 06, 2026; EPS adjusted retrospectively
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/12, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: irrelevant placeholder line about missing figure
- Q2 FY27 consolidated revenue ₹70.8 Cr, up 41.1% YoY but down 38.7% QoQ from ₹115.4 Cr
- Consolidated PAT ₹21.5 Cr, up 81.0% YoY but down 65.5% QoQ; EPS ₹1.55 vs ₹1.04 YoY
- Share split from ₹5 to ₹1 effective Nov 06, 2026; EPS adjusted retrospectively
- A line was left out: its figure isn't in the filing — check the PDF

### ANAWIL: results H1 FY27

Anawil Wire and Engineering Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/tracker/filings/ANAWIL/20261106_results_ANAWIL_06112026133339_Outcome_of_the_Board_Meeting_FINAL.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > C1 > D  
Judge: S1 is the most complete and accurate, while S3 introduces incorrect quarterly framing and unsupported QoQ comparisons.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/10, checklist 5, usefulness 5, readability 4, clarity 4, misleading 0; worst: No operating margin or expense trend interpretation
- Revenue for H1 FY27 was ₹153.97 Cr, up 272% YoY from ₹41.37 Cr in H1 FY26 (standalone)
- PAT for H1 FY27 was ₹14.39 Cr, up 539% YoY from ₹2.25 Cr in H1 FY26; EPS at ₹6.74
- finance cost for H1 FY27 was ₹5.28 Cr, depreciation ₹12.87 Cr
- IPO raised ₹142.69 Cr in August 2026; ₹142.56 Cr utilised as of 30-Sep-2026

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/8, checklist 4, usefulness 4, readability 5, clarity 5, misleading 0; worst: Does not cover operating expenses or EBITDA trends
- H1 FY27 standalone revenue ₹153.97 Cr, up 272.2% YoY; H1 FY27 PAT ₹14.39 Cr, up 539.3% YoY
- H1 FY27 EBITDA not explicitly stated; H1 FY27 PAT margin 9.35%
- Company successfully completed IPO in August 2026, raising ₹142.69 Cr
- IPO proceeds utilized for debt repayment (₹115.00 Cr) and general corporate purposes

**D: local qwen3.8:27b, one-shot**: wrong 2/14, checklist 5, usefulness 3, readability 4, clarity 3, misleading 1; worst: Incorrectly labels H1 revenue as Q2 revenue and gives unsupported QoQ growth
- Standalone H1 FY27 revenue ₹154.0 Cr, up 272% YoY from ₹41.4 Cr; Q2 FY27 revenue ₹154.0 Cr, up 51% QoQ
- Standalone H1 FY27 PAT ₹14.4 Cr, up 539% YoY; EPS ₹6.74 vs ₹1.21 a year ago
- H1 FY27 finance costs ₹5.3 Cr vs ₹2.5 Cr YoY; depreciation ₹12.9 Cr vs ₹5.0 Cr YoY
- IPO raised ₹142.7 Cr in Aug 2026; ₹115.0 Cr used to repay borrowings, reducing long-term debt to ₹27.0 Cr

### KMEW: presentation H1 FY27

Knowledge Marine & Engineering Works Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/KMEW/filings/20261106_presentation_KMEW_06112026140201_Investor_Presentation-s.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8  
Ranking: D > A > C1  
Judge: S2 is the most decision-useful because it adds order pipeline and shipyard completion guidance, while S1 and S3 stay more focused on headline financials and orders.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/11, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: omits shipyard expansion and guidance details
- H1 FY27 revenue rose 89% YoY to ₹186.2 Cr; EBITDA margin 55%, PAT margin 45%
- EBITDA for H1 FY27 was ₹101.7 Cr (up 155% YoY); PAT reached ₹84.3 Cr (up 267% YoY)
- Order book as of Nov 2026 stands at ₹1,732.6 Cr, with major wins in dredging, green tugs, and electric ferries
- Secured ₹256.9 Cr New Mangalore Port dredging contract and ₹236.7 Cr Mumbai Port green tug contract
- Strong policy tailwinds from Maritime Amrit Kaal Vision 2047, Sagarmala, and Harit Nauka initiatives

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/12, checklist 6, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses expansion targets and shipyard timeline
- H1 FY27 revenue ₹186.22 Cr, up 88.9% YoY; EBITDA ₹101.71 Cr, up 154.7% YoY
- H1 FY27 PAT ₹84.28 Cr, up 267.1% YoY; EPS ₹6.54 vs ₹2.08 YoY
- Order book stands at ₹1,732.55 Cr, with ₹3,500 Cr in the pipeline
- New contract wins include ₹256.92 Cr dredging and ₹62 Cr shipbuilding orders
- Tailwinds include government initiatives like Harit Nauka and Green Tug Transition Program

**D: local qwen3.8:27b, one-shot**: wrong 0/14, checklist 8, usefulness 5, readability 4, clarity 4, misleading 1; worst: implies green tug operational status confirmation not stated in filing
- H1 FY27 revenue ₹186.2 Cr, up 89% YoY; EBITDA ₹101.7 Cr, margin 55% vs 40% in H1 FY26
- PAT ₹84.3 Cr, up 267% YoY; EPS ₹6.54 vs ₹2.08 a year ago
- Order book ₹1,732.6 Cr as of filing; new wins include ₹256.9 Cr New Mangalore dredging and ₹236.7 Cr Mumbai green tug
- Pipeline ₹3,500+ Cr; shipyard Phase 1 completion targeted by Feb 2027
- Green Tug fleet operational status confirmed via third contract win; no explicit 'operational' declaration for H1 FY27 target

### NUVAMA: results Q2 FY27

Nuvama Wealth Management Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/NUVAMA/filings/20261106_results_NWML_06112026140112_SE_BMOutcome_30092026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: C1 > D > A  
Judge: S1 is the least misleading despite some bad growth math, while S3 mixes up segment and consolidated metrics and materially misstates the one-time charge.

**A: gpt-4.1, as the dashboard shows now**: wrong 6/15, checklist 7, usefulness 2, readability 3, clarity 2, misleading 5; worst: claims one-time charge was ₹303 Cr instead of ₹16 Cr and repeats wrong profit metrics
- Q2 FY27 consolidated revenue ₹1,366 Cr, up 20% YoY and flat QoQ; PAT ₹303.5 Cr, up 19% YoY; EPS ₹16.54
- Operating profit after tax ₹319 Cr, up 1127% YoY; reported PAT includes one-time charge of ₹303 Cr for Venture Debt Fund pre-closure
- Wealth Management Q2 revenue ₹1,366 Cr, up 20% YoY; PBT ₹410 Cr, up 21% YoY; client assets ₹3,71,129 Cr, up 16% YoY
- PBT ₹410 Cr, up 21% YoY; Asset Services client assets ₹1,63,835 Cr, up 55% YoY
- Management's earlier targets for Asset Services recovery and ROE normalization are on track; Q2 RoE ~29% and segment profits normalized
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 3/13, checklist 6, usefulness 3, readability 4, clarity 4, misleading 2; worst: operating profit YoY wrongly stated as 1127.4%
- Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹1,846.0 Cr, up 20.0% YoY
- Operating profit after tax ₹319.0 Cr, up 1127.4% YoY; H1 FY27 operating profit ₹625.0 Cr, up 21.0% YoY
- Consolidated PAT ₹304.0 Cr, up 19.0% YoY; H1 FY27 PAT ₹609.1 Cr, up 18.0% YoY
- Client assets reached ₹5.5 trillion, up 25.0% YoY; Wealth Management PBT grew 21.0% YoY in Q2
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 4/13, checklist 5, usefulness 3, readability 4, clarity 4, misleading 3; worst: multiple incorrect profit figures including absurd 1127% growth
- Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹2,740.9 Cr, up 21.4% YoY
- Q2 FY27 operating profit ₹319 Cr, up 1127% YoY; reported PAT ₹303.5 Cr, up 19.5% YoY, excluding ₹16 Cr one-time charge
- Client assets reached ₹5.5 trillion, up 25% YoY; MPIS and ARR client assets up 27% YoY to nearly ₹1.1 trillion
- Wealth Management PBT grew 21% YoY to ₹410 Cr; Asset Services and Capital Markets PBT grew 34% YoY to ₹259 Cr
- RoE remained strong at ~29%; management cites structural shifts expanding addressable market as key tailwind

### NUVAMA: press_release Q2 FY27

Nuvama Wealth Management Limited has informed the Exchange about General Updates   
PDF: `data/companies/NUVAMA/filings/20261106_press_release_NWML_06112026140536_SE_BMOutcome_30092026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 8, 9, 10  
Ranking: D > C1 > A  
Judge: S3 adds business context and tailwinds, while S1 and S2 contain more material mix-ups in segment profit and growth figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 4/13, checklist 5, usefulness 3, readability 4, clarity 3, misleading 3; worst: claims operating PAT grew 1127% YoY
- Q2 FY27 consolidated revenue ₹1,366 Cr, up 20% YoY; PAT ₹303.5 Cr, up 19% YoY; EPS ₹16.54
- Operating PAT (ex-one-off) ₹319 Cr, up 1127% YoY; H1 PAT ₹609 Cr; Client assets reached ₹5.5 trillion, up 25% YoY
- Wealth Management Q2 PBT ₹410 Cr, up 21% YoY; Asset Services & Capital Markets Q2 PBT ₹259 Cr, up 33% YoY
- One-off charge of ₹16 Cr in Asset Management (Venture Debt Fund pre-closure) impacted reported PAT
- ROE ~29% in Q2 FY27; Q2 results in line with management's earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 3/12, checklist 5, usefulness 3, readability 4, clarity 4, misleading 2; worst: mixes up Wealth Management PBT with total group PBT
- Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹1,846.0 Cr, up 20.0% YoY
- Q2 FY27 operating profit after tax ₹319.0 Cr, up 1127.4% YoY; reported PAT ₹304.0 Cr, up 19.0% YoY
- Wealth Management PBT ₹410.3 Cr, up 21.0% YoY; Asset Services and Capital Markets PBT ₹259.0 Cr, up 33.0% YoY
- Client assets reached ₹5.5 trillion, up 25.0% YoY; RoE remains strong at ~29%
- Company announced acquisition of stakes in Nuvama Wealth Finance Limited and Nuvama Wealth and Investment Limited

**D: local qwen3.8:27b, one-shot**: wrong 3/12, checklist 6, usefulness 4, readability 4, clarity 4, misleading 2; worst: claims operating profit grew 1127% YoY
- Q2 FY27 consolidated revenue ₹1,366.1 Cr, up 20.4% YoY; H1 FY27 revenue ₹2,740.9 Cr, up 21.4% YoY
- Q2 FY27 operating profit ₹319 Cr, up 1127% YoY; reported PAT ₹303.5 Cr, up 19.5% YoY, excluding ₹16 Cr one-time charge
- Client assets reached ₹5.5 trillion, up 25% YoY; MPIS and ARR client assets up 27% YoY to nearly ₹1.1 trillion
- Wealth Management PBT grew 21% YoY to ₹410 Cr; Asset Services and Capital Markets PBT grew 34% YoY to ₹259 Cr
- RoE remained strong at ~29%; management cites structural shifts expanding addressable market as key tailwind

### SUDARSCHEM: results Q2 FY27

Sudarshan Chemical Industries Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/tracker/filings/SUDARSCHEM/20261106_results_SUDARSCHEM_06112026140757_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 9, 10  
Ranking: A > D > C1  
Judge: S3 is the most complete and largely accurate, while S1 contains multiple material financial misstatements including EBITDA and PAT trend direction.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/13, checklist 6, usefulness 5, readability 4, clarity 4, misleading 0; worst: YoY EBITDA margin expansion is overstated
- Q2 FY27 consolidated revenue ₹2,742.6 cr, up 14.9% YoY and 3.8% QoQ; standalone revenue ₹777.2 cr, up 33.5% YoY
- Consolidated EBITDA ₹267.1 cr, margin 9.7% (up 535 bps YoY); PAT ₹30.5 cr, up 58% YoY, EPS ₹3.5 (after exceptionals)
- Exceptional items of ₹82.9 cr (subsidiary sale, German restructuring) impacted profit; net profit down QoQ due to these one-offs
- Pigments segment contributed ₹2,695.1 cr revenue and ₹270.1 cr EBITDA; segment margin improved sharply YoY
- main headwinds were restructuring costs and exceptional items

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/11, checklist 7, usefulness 2, readability 4, clarity 3, misleading 3; worst: EBITDA and QoQ PAT direction are wrong
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY
- Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ
- Exceptional item of ₹82.9 Cr recorded in Q2 FY27; includes €7.58m disposal group expenses and €7.45cr restructuring costs
- Acquired 15.89% stake in Sudarshan Colorants India Limited for ₹150.8 Cr; signed agreement to acquire Swiss manufacturing plant
- Headwinds include restructuring costs from Heubach Group acquisition and German subsidiary employee restructuring

**D: local qwen3.8:27b, one-shot**: wrong 3/12, checklist 5, usefulness 3, readability 4, clarity 4, misleading 2; worst: exceptional expense and H1 PAT figures are wrong
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ
- EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY but down 71.6% QoQ
- PAT hit by ₹30.5 Cr exceptional expense from German restructuring and VP4 Frankfurt disposal
- H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY
- no prior commitments to assess

### SUDARSCHEM: press_release Q2 FY27

Sudarshan Chemical Industries Limited has informed the Exchange about Change in Company Secretary/Compliance Officer   
PDF: `data/tracker/filings/SUDARSCHEM/20261106_press_release_SUDARSCHEM_06112026141622_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 10  
Ranking: A > C1 > D  
Judge: S3 is the most complete and numerically accurate, while S1 and especially S2 contain major profitability and exceptional-item errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/14, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: margin expansion figure is overstated
- Q2 FY27 consolidated revenue rose 14.9% YoY to ₹2,742.6 Cr; QoQ growth was 3.8%
- EBITDA doubled YoY to ₹267.1 Cr; margin expanded 490 bps to 9.7%
- PAT after exceptional items was ₹30.5 Cr, up 58% YoY; EPS at ₹3.5 (vs ₹1.5 YoY)
- Exceptional items of ₹82.9 Cr included disposal group sale and German restructuring costs
- Acquisition of 15.89% in Sudarshan Colorants India for ₹150.8 Cr; sale of VP4 Frankfurt for EUR 75.8 mn

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/11, checklist 6, usefulness 3, readability 4, clarity 3, misleading 2; worst: calls PBT as EBITDA and claims PAT grew QoQ despite a sharp decline
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY
- Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ
- Exceptional items of ₹82.9 Cr impacted results, including restructuring and disposal costs
- Acquired global pigment business operations of Heubach Group; completed acquisition of 15.89% stake in Sudarshan Colorants India Limited
- Management noted restructuring costs of ₹46.4 Cr for H1 FY27 related to Heubach acquisition

**D: local qwen3.8:27b, one-shot**: wrong 3/13, checklist 5, usefulness 3, readability 4, clarity 2, misleading 3; worst: multiple key profit and exceptional-item figures are incorrect
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ
- EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY
- PAT impacted by ₹30.5 Cr exceptional expense from German restructuring and VP4 disposal
- H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY

### VMARCIND: results Q2 FY27

V Marc India Limited has submitted to the Exchange, the Un-audited financial results (Standalone and Consolidated) for the period ended September 30, 2026.   
PDF: `data/companies/VMARCIND/filings/20261106_results_Ranjan_06112026141703_VIL_.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S2 is the most complete and accurate with operational drivers and capex details, while S1 is hurt by incorrect growth math and a stray unsupported line.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 5, usefulness 4, readability 4, clarity 5, misleading 1; worst: unsupported placeholder line
- Q2 FY27 consolidated revenue rose 72.6% YoY to ₹719.85 Cr and 29.6% QoQ; H1 FY27 revenue grew 84.4% YoY to ₹1,275.36 Cr
- EBITDA margin improved 34 bps YoY to 12.2%
- PAT for Q2 FY27 increased 79.7% YoY to ₹47.91 Cr; EPS was ₹3.27, up from ₹1.82 in Q2 FY26
- Management raised FY27 revenue growth guidance to 60%+ (from 40%+), maintaining 11-12% EBITDA margin target
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/17, checklist 6, usefulness 3, readability 4, clarity 4, misleading 3; worst: wrong QoQ PAT growth and unsupported placeholder line
- Q2 FY27 consolidated revenue ₹719.85 Cr, up 72.6% YoY and 29.6% QoQ; H1 FY27 revenue ₹1,275.36 Cr, up 84.4% YoY
- EBITDA margin 12.2%, up 30 bps YoY
- Consolidated PAT ₹47.91 Cr, up 79.7% YoY and 43.4% QoQ; EPS ₹3.27 vs ₹1.82 YoY
- Management revised FY27 revenue growth guidance upward to 60%+ from 40%+; maintains 11-12% EBITDA margin target
- Installed capacity reached 260,000 km as of 30 Sep 2026
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 0/19, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹719.8 Cr, up 72.6% YoY and 29.6% QoQ; H1 FY27 revenue ₹1,275.4 Cr, up 84.4% YoY
- Q2 FY27 EBITDA ₹87.9 Cr, margin 12.2% (+34 bps YoY); PAT ₹47.9 Cr, up 79.7% YoY; EPS ₹3.27 vs ₹1.82
- Management revised FY27 revenue growth guidance to 60%+ from 40%+, maintaining EBITDA margin target of 11-12%
- H1 FY27 capex ₹106.4 Cr added 47,400 km capacity; total installed capacity reached 260,000 km as of 30 Sep 2026
- Growth driven by strong demand for building wires, industrial cables, government/EPC channels, and exports

### SUDARSCHEM: press_release Q2 FY27

Sudarshan Chemical Industries Limited has informed the Exchange about Authorized Officials to Determine Materiality of an Event or Information   
PDF: `data/tracker/filings/SUDARSCHEM/20261106_press_release_SUDARSCHEM_06112026141937_SUDARSHANOutcomeofBM06112026_v1SIGNED.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 8, 9, 10  
Ranking: A > D > C1  
Judge: S2 best captures the consolidated quarter with mostly correct figures and key exceptional items, while S1 and especially S3 contain material metric mix-ups and incorrect profitability trends.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/12, checklist 5, usefulness 5, readability 5, clarity 5, misleading 1; worst: margin expansion figure overstated
- Q2 FY27 consolidated revenue rose 14.9% YoY to ₹2,742.6 Cr; QoQ growth was 3.8%
- EBITDA doubled YoY to ₹267.1 Cr; margin expanded 490 bps to 9.7%
- PAT after exceptional items was ₹30.5 Cr, up 58% YoY; EPS at ₹3.5 (vs ₹1.5 YoY)
- Exceptional items of ₹82.9 Cr included disposal group sale and German restructuring costs
- Acquisition of 15.89% in Sudarshan Colorants India for ₹150.8 Cr; sale of VP4 Frankfurt for EUR 75.8 mn

**C1: local gemma4:26b-a4b, one-shot**: wrong 3/10, checklist 5, usefulness 2, readability 4, clarity 3, misleading 2; worst: reports PBT as EBITDA and incorrect QoQ PAT trend
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,384.7 Cr, up 9.9% YoY
- Consolidated EBITDA ₹154.3 Cr; PAT ₹30.5 Cr, up 58.0% YoY and 70.5% QoQ
- Exceptional items of ₹82.9 Cr impacted results, including restructuring and disposal costs
- Acquired global pigment business operations of Heubach Group; completed acquisition of 15.89% stake in Sudarshan Colorants India Limited
- Management noted restructuring costs of ₹46.4 Cr for H1 FY27 related to Heubach acquisition

**D: local qwen3.8:27b, one-shot**: wrong 3/12, checklist 6, usefulness 3, readability 4, clarity 3, misleading 2; worst: misstates exceptional impact and H1 PAT
- Q2 FY27 consolidated revenue ₹2,742.6 Cr, up 14.9% YoY and 3.8% QoQ
- EBITDA ₹267.1 Cr, margin 9.7%, up 1,000 bps YoY; PAT ₹27.6 Cr, up 135% YoY
- PAT impacted by ₹30.5 Cr exceptional expense from German restructuring and VP4 disposal
- H1 FY27 revenue ₹5,384.7 Cr, up 10.0% YoY; PAT ₹30.5 Cr, up 58% YoY

### NUVAMA: presentation Q2 FY27

Nuvama Wealth Management Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/NUVAMA/filings/20261106_presentation_NWML_06112026143102_SE_InvestorPPT.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: D > C1 > A  
Judge: S1 is the most complete and decision-useful because it captures profitability, balance-sheet scale and efficiency metrics while the others omit key operating details or add unsupported commentary.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/13, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported claim that Asset Services fully recovered
- Q2 FY27 consolidated revenue ₹937 Cr, up 21% YoY; H1 FY27 revenue ₹1,846 Cr, up 20% YoY
- Operating PAT for Q2 FY27 ₹319 Cr, up 26% YoY; reported PAT ₹304 Cr, up 19% YoY after ₹16 Cr one-off
- Wealth Management Q2 revenue ₹501 Cr (+14% YoY), PBT ₹184 Cr (+22% YoY); Asset Services Q2 revenue ₹245 Cr (+53% YoY)
- Client assets at Q2 FY27 end ₹5,46,964 Cr, up 25% YoY; ROE at 28.9%
- Asset Services segment fully recovered; management's earlier targets for normalization and ROE are on track

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/13, checklist 4, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses costs, margins and ROE trends
- Q2 FY27 consolidated revenue ₹937.0 Cr, up 21.0% YoY; H1 FY27 revenue ₹1,846.0 Cr, up 20.0% YoY
- Operating PAT ₹319.0 Cr, up 26.0% YoY; H1 FY27 Operating PAT ₹625.0 Cr, up 21.0% YoY
- Reported Q2 FY27 PAT ₹304.0 Cr, up 19.0% YoY, impacted by ₹16.0 Cr one-time charge
- Client assets reached ₹5.5 trillion, up 25.0% YoY; Wealth Management PBT grew 22.0% YoY in Q2
- Management continues execution of long-term growth strategies across Wealth, Asset Management, and Asset Services

**D: local qwen3.8:27b, one-shot**: wrong 0/15, checklist 5, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹937 Cr, up 21% YoY; H1 FY27 revenue ₹1,846 Cr, up 20% YoY
- Operating PAT ₹319 Cr in Q2, up 26% YoY; H1 FY27 operating PAT ₹625 Cr, up 21% YoY
- Reported PAT ₹304 Cr in Q2, up 19% YoY, impacted by ₹16 Cr one-time charge on Venture Debt Fund
- Client assets reached ₹5.5 trillion, up 25% YoY; MPIS and ARR assets grew 27% YoY to ~₹1.1 trillion
- ROE stood at 29.2% in H1 FY27, up 30 bps YoY; cost-to-income ratio improved to 55% in H1

### ROSSTECH: presentation Q2 FY27

Rossell Techsys Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/ROSSTECH/filings/20261106_presentation_9886945009_06112026143338_Investor_Presentation_SE.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 8, 10  
Ranking: C1 > D > A  
Judge: S1 was the cleanest and most accurate, S2 was more comprehensive but introduced factual errors, while S3 added an unsupported claim and omitted more context.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 7, usefulness 3, readability 5, clarity 4, misleading 1; worst: unsupported claim that quarter was ahead of earlier targets
- Q2 FY27 revenue ₹185.5 Cr, up 48% YoY and 20% QoQ; standalone, highest-ever quarterly revenue
- EBITDA ₹29.0 Cr, up 92% YoY and 25% QoQ; margin 15.3%, up 330 bps YoY
- PAT ₹9.4 Cr, up 88% YoY; EPS ₹2.50 vs ₹1.33 in Q2 FY26
- Order inflow in Q2 FY27 ~₹190 Cr; order book ₹900 Cr as of 2026-09-30
- ₹300 Cr capital raised; new facility inaugurated; management confident, quarter ahead of earlier targets

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/15, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 standalone revenue ₹185.5 Cr, up 48% YoY and 20% QoQ; H1 FY27 revenue ₹340.2 Cr, up 60% YoY
- Q2 FY27 EBITDA ₹29.0 Cr, up 92% YoY and 25% QoQ; EBITDA margin 15.3%, up 330 bps YoY
- Q2 FY27 PBT ₹12.7 Cr, up 89% YoY and 32% QoQ; PAT ₹9.4 Cr (implied from H1/Q2 data) vs ₹5.0 Cr YoY
- Order book stands at ₹900.0 Cr as of 30 September 2026; bid pipeline at ~₹1,350 Cr
- Management highlighted semiconductor segment growth and successful ₹300 Cr capital raise

**D: local qwen3.8:27b, one-shot**: wrong 2/22, checklist 8, usefulness 4, readability 4, clarity 3, misleading 2; worst: states H1 revenue was 60% of FY26 revenue instead of 70% and mixes inventory months as days
- Q2 FY27 standalone revenue ₹185.5 Cr, up 48% YoY and 20% QoQ; EBITDA ₹29.0 Cr, margin 15.3% (+330 bps YoY)
- PAT ₹9.4 Cr, up 88% YoY; EPS ₹2.50 vs ₹1.33 a year ago; PBT ₹12.7 Cr, first double-digit quarter
- H1 FY27 revenue ₹340.2 Cr (+60% YoY), 60% of FY26 full-year ₹485.2 Cr; EBITDA margin 15.3% vs 12.0%
- Order book ₹900 Cr as of 30 Sep 2026; Q2 order inflow ~₹190 Cr; H1 orders ~₹430 Cr; bid pipeline ~₹1,350 Cr
- ₹300 Cr capital raise via preferential allotment; new semiconductor OEM onboarded; inventory days cut to 6.67

### WSTCSTPAPR: results Q2 FY27

West Coast Paper Mills Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/WSTCSTPAPR/filings/20261106_results_WSTCSTPAPR_06112026144025_ResultsSeptemberTwentySix.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > D > C1  
Judge: S3 was the most numerically accurate, S1 had one major QoQ PAT direction error, and S2 contained multiple incorrect growth and EPS figures.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/12, checklist 6, usefulness 4, readability 4, clarity 4, misleading 1; worst: Includes an unsupported editorial line not based on the filing
- Q2 FY27 consolidated revenue ₹1,276.8 Cr, up 22.5% YoY and 21.4% QoQ
- PAT ₹111.9 Cr, up 167% YoY and down 21% QoQ; EPS ₹16.77 vs ₹2.65 YoY
- Board approved ₹290 Cr capex to double Optical Fiber and Cable capacity by Q3 FY29; funded by internal accruals and/or debt
- Andhra Paper subsidiary faced 12-day outage and ₹21.02 Cr environmental compensation (appealed, not provided)
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/11, checklist 7, usefulness 3, readability 5, clarity 3, misleading 3; worst: Several growth rates and EPS comparison are incorrect
- Q2 FY27 consolidated revenue ₹1,276.77 Cr, up 22.2% YoY; H1 FY27 revenue ₹2,328.03 Cr, up 16.9% YoY
- Consolidated PAT ₹111.94 Cr, up 157.3% YoY; EPS ₹16.77 vs ₹6.82 YoY
- Board approved ₹290 Cr capacity expansion for Optical Fiber and Optical Fiber Cable to be completed by Q3 FY29
- Subsidiary Andhra Paper Limited (APL) impacted by 12-day planned outage and ₹21.02 Cr environmental compensation order
- Tailwinds include rising demand from hyperscale data centers, AI infrastructure, and telecom network expansion

**D: local qwen3.8:27b, one-shot**: wrong 1/13, checklist 5, usefulness 4, readability 5, clarity 4, misleading 1; worst: Claims QoQ PAT increased when it actually fell
- Q2 FY27 consolidated revenue ₹1,276.77 Cr, up 22.4% YoY and 21.4% QoQ; H1 FY27 revenue ₹2,328.03 Cr, up 16.5% YoY
- Consolidated PAT ₹111.94 Cr, up 167.1% YoY and 21.1% QoQ; EPS ₹16.77 vs ₹2.65 YoY
- Board approved ₹290 Cr capex to double Optical Fiber/Cable capacity by Q3 FY29, targeting AI/telecom demand
- Andhra Paper subsidiary incurred ₹21.02 Cr environmental compensation, currently under appeal at National Green Tribunal

### SUDARSCHEM: presentation Q2 FY27

Sudarshan Chemical Industries Limited has informed the Exchange about Investor Presentation   
PDF: `data/tracker/filings/SUDARSCHEM/20261106_presentation_SUDARSCHEM_06112026145332_SUDARSHANInvestorPresentationSept2026SIGNED.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 7, 8, 9, 10  
Ranking: D > A > C1  
Judge: S1 is the most decision-useful because it combines accurate financials with guidance and operational headwinds, while S2 loses points for an incorrect QoQ figure.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/14, checklist 6, usefulness 4, readability 5, clarity 4, misleading 0; worst: omits RIECO execution issues and inventory-overhead caveat
- Q2 FY27 consolidated revenue ₹2,743 Cr, up 14.9% YoY; H1 FY27 revenue ₹5,385 Cr, up 10.0% YoY
- Q2 FY27 consolidated reported EBITDA ₹261 Cr, up 125.4% YoY; business EBITDA margin 8.7%, up 4.7pp YoY
- Q2 FY27 PBT (excl; RPS impact) ₹148 Cr, up 875.8% YoY; EPS (H1 FY27) ₹26.2 vs ₹6.6 in FY26
- Management reaffirms FY27 guidance for Acquired Group: sales ~€700 Mn, EBITDA ~€35 Mn
- Demand remains muted in Q2 FY27; margin pressure persists due to high raw material costs, with recovery expected towards Q4

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/12, checklist 4, usefulness 4, readability 5, clarity 4, misleading 1; worst: incorrect QoQ revenue growth
- Q2 FY27 consolidated revenue ₹2,743.0 Cr, up 14.9% YoY and 4.3% QoQ
- Reported EBITDA ₹261.0 Cr, up 125.4% YoY; Business EBITDA margin 8.7%, up 470 bps YoY
- Consolidated PBT (excl; RPS impact) ₹148.0 Cr, up 875.8% YoY
- H1 FY27 revenue ₹5,385.0 Cr, up 10.0% YoY; H1 FY27 reported EBITDA ₹527.0 Cr, up 87.1% YoY
- Management cautiously navigating soft demand in US/Europe; expects demand uptake towards Q4 FY27

**D: local qwen3.8:27b, one-shot**: wrong 0/18, checklist 7, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹2,743 Cr, up 14.9% YoY and 3.8% QoQ; H1 FY27 revenue ₹5,385 Cr, up 10.0% YoY
- Q2 FY27 Business EBITDA ₹239 Cr, up 149.5% YoY; margin 8.7%, up 470 bps YoY; H1 FY27 EBITDA ₹487 Cr, up 96.2% YoY
- Q2 FY27 PBT excl; RPS ₹148 Cr, up 875.8% YoY; H1 FY27 PBT ₹313 Cr, up 357.0% YoY
- Management reaffirms FY27 Acquired Group guidance: Sales ~€700 Mn, EBITDA ~€35 Mn; cautious on H2 demand recovery
- RIECO faces execution challenges with cost overruns; European manufacturing PMI at 52 signals early demand recovery

### HMAAGRO: transcript Q2 FY27

Hma Agro Industries Limited has informed the Exchange about Transcript   
PDF: `data/tracker/filings/HMAAGRO/20261106_transcript_HMA_06112026160255_TranscriptofEarningCallofHMAAgroQ2andH1FY202526.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8  
Ranking: A > D > C1  
Judge: S1 is the most balanced and accurate, while S3 introduces multiple basis and growth-rate errors despite covering similar points.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/8, checklist 6, usefulness 5, readability 4, clarity 4, misleading 1; worst: unsupported claim about being ahead of management targets
- Q2 FY27 consolidated revenue ₹2,779.5 Cr, up 29% YoY; OPM 4.3% vs 4.4% YoY; PAT ₹104.2 Cr, up 16% YoY; EPS ₹2.08
- H1 FY27 consolidated revenue and profit growth driven by strong export demand from Southeast Asia, South Africa, and GCC regions
- Capacity utilization at 65-70%, with no major capex planned; only routine maintenance and working capital needs
- Management expects growth momentum to continue, supported by India's cost advantage and new FTAs improving market access
- Quarter ahead of management's earlier targets for business expansion and profitability improvement

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/0, checklist 0, usefulness 1, readability 1, clarity 1, misleading 0; worst: empty summary
- (empty)

**D: local qwen3.8:27b, one-shot**: wrong 4/10, checklist 6, usefulness 3, readability 4, clarity 2, misleading 2; worst: mixes up standalone and consolidated figures and includes incorrect H1 growth metrics
- Q2 FY27 standalone sales ₹2,779.5 Cr, up 28.7% YoY; OPM 4.3%, PAT ₹104.2 Cr, EPS ₹2.08
- H1 FY27 standalone sales ₹4,889.8 Cr, up 33.6% YoY; OPM 2.4%, PAT ₹154.9 Cr
- Management cites Southeast Asia, South Africa, and GCC as key growth markets
- Current capacity utilization at 65-70%, leaving headroom for volume scaling without major capex
- No new capex planned; only working capital needed for incremental orders

### TECHD: results H1 FY27

TechD Cybersecurity Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/tracker/filings/TECHD/20261106_results_TECHDEFENCE_06112026160201_outcome_TECHD_06112026_final_signed.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 10  
Ranking: A > D > C1  
Judge: S1 is the most complete and numerically accurate, while S2 contains a wrong growth figure and S3 adds an unsupported statement.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/11, checklist 6, usefulness 5, readability 5, clarity 5, misleading 0
- Consolidated revenue for H1 FY27 was ₹39.05 crore, up 114.8% YoY from ₹18.18 crore (H1 FY26 standalone)
- PAT for H1 FY27 was ₹9.67 crore, up 51.9% YoY from ₹6.37 crore (H1 FY26 standalone); EPS at ₹12.89
- finance cost ₹0.03 crore, depreciation ₹0.45 crore, other income ₹0.52 crore
- IPO proceeds of ₹38.99 crore: ₹13.61 crore utilized, ₹25.38 crore unutilized as of 2026-09-30

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/7, checklist 5, usefulness 4, readability 5, clarity 4, misleading 1; worst: incorrect YoY revenue growth
- H1 FY27 consolidated revenue ₹39.05 Cr, up 118.6% YoY; H1 FY27 PAT ₹9.67 Cr, up 51.8% YoY
- H1 FY27 consolidated EBITDA not explicitly stated; standalone H1 FY27 PBT ₹12.64 Cr
- Company incorporated four subsidiaries in H1 FY27 across India, Canada, and Mauritius
- IPO proceeds of ₹38.99 Cr utilized ₹13.61 Cr as of 30 Sep 2026, with ₹25.38 Cr remaining unutilized

**D: local qwen3.8:27b, one-shot**: wrong 0/9, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: includes unsupported comment about commitments
- H1 FY27 consolidated revenue ₹39.05 Cr, up 114.8% YoY; standalone revenue ₹38.91 Cr, up 114.0% YoY
- Consolidated PAT ₹9.67 Cr, up 51.9% YoY; EPS ₹12.89 vs ₹11.46 YoY
- Board approved refund of ₹0.25 Cr GSOC capex and ₹0.0012 Cr IPO expenses due to scope changes
- Four subsidiaries incorporated in H1 FY27; two foreign subs (Canada, Mauritius) not yet operational
- no prior commitments to assess

### RKFORGE: transcript Q2 FY27

Ramkrishna Forgings Limited has informed the Exchange about Q2 & H1 FY27 Earnings Call Transcript held on 30 October, 2026   
PDF: `data/tracker/filings/RKFORGE/20261106_transcript_RKFORGE_06112026161508_STExchQ2FY27EarningsCallTranscript.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10  
Ranking: A > D > C1  
Judge: S3 is the most complete and balanced on operational performance, orders, capex and guidance, while S1 is concise but misses several important forward-looking and risk items.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/17, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0; worst: omits key headwinds like freight and steel cost pressure
- Q2 FY27 consolidated revenue ₹1,405 Cr, up 54.9% YoY and 15.5% QoQ; EBITDA ₹256 Cr, margin 18.2%, up 470 bps YoY
- PAT ₹70.6 Cr, up 47% QoQ; debt reduced by ₹126 Cr in H1 FY27, with ₹500 Cr reduction targeted for FY27
- Order inflow ₹673 Cr in Q2 FY27, 48% domestic, 52% export; major wins in CV, LV, EV, farm equipment, and casting (₹447 Cr)
- Capex guidance revised to ₹550 Cr for FY27, up from ₹350 Cr; JV investment pending ₹50-55 Cr, with phased infusion
- Management guides for 30-40 bps EBITDA margin improvement QoQ, 12-15% ROCE in FY27, 20% ROCE aspiration for FY28; business outlook confident, tailwinds from strong domestic demand and new product launches

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/12, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses debt, guidance and headwinds
- Q2 FY27 consolidated revenue ₹1,405.4 Cr, up 54.9% YoY and 15.5% QoQ
- Q2 FY27 EBITDA ₹256.0 Cr, up 109.8% YoY; EBITDA margin 18.23%, up 473 bps YoY
- Q2 FY27 PAT ₹71.0 Cr, up 47.0% QoQ; PBT ₹95.0 Cr vs loss of ₹10.0 Cr in Q2 FY26
- New order wins of ₹673.0 Cr in Q2; management targets ₹550.0 Cr capex for FY27
- Tailwinds include strong domestic automotive demand and expansion in casting and railway segments

**D: local qwen3.8:27b, one-shot**: wrong 0/16, checklist 8, usefulness 5, readability 4, clarity 4, misleading 1; worst: includes unsupported note about missing PDF line
- Q2 FY27 consolidated revenue ₹1,405 Cr, up 54.9% YoY and 15.5% QoQ
- EBITDA ₹256 Cr, margin 18.23% (up 473 bps YoY, 27 bps QoQ); PAT ₹71 Cr, up 47% QoQ
- New order inflow ₹673 Cr in Q2 FY27; 52% export, 48% domestic; 4-year program life
- Debt reduced by ₹126 Cr in H1 FY27; FY27 target to reduce total debt by ₹500 Cr maintained
- ROCE target 12-15% for FY27 and 20% for FY28 reaffirmed; FY27 capex revised to ~₹550 Cr
- A line was left out: its figure isn't in the filing — check the PDF

### SYRMA: transcript Q2 FY27

Syrma Sgs Technology Limited has informed the Exchange about Transcript   
PDF: `data/companies/SYRMA/filings/20261106_transcript_SYRMASGS_06112026164904_EarningsCallTranscriptReg30September3026Signed.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: A > C1 > D  
Judge: S2 is the most decision-useful because it includes order book, margin guidance and PCB project milestones, while S3 is more concise but omits key execution and visibility details.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹2,000 Cr, up 73% YoY and 25% QoQ; H1 FY27 revenue ₹3,603 Cr, up 71% YoY
- Q2 EBITDA ₹193 Cr, up 68% YoY; H1 EBITDA ₹355 Cr, up 68% YoY; H1 EBITDA margin 9.9% vs 10.1% YoY
- Q2 PAT ₹124 Cr, up 87% YoY; H1 PAT ₹230 Cr, up 98% YoY; H1 PAT margin 6.4% vs 5.5% YoY
- Order book as of Sep 2026 at ₹7,420 Cr; management raises FY27 revenue growth guidance to 40–45% (₹7,000 Cr), EBITDA margin 10–10.5%
- PCB project on track for trial production by Mar 2027, commercial production by Sep 2027; supply chain constraints remain a headwind for 6–9 months

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/15, checklist 7, usefulness 4, readability 4, clarity 5, misleading 0; worst: misses order book and capex/project execution details
- Q2 FY27 consolidated revenue ₹2,000.0 Cr, up 73.0% YoY and 25.0% QoQ; H1 FY27 revenue ₹3,603.0 Cr, up 71.0% YoY
- Q2 FY27 operating EBITDA ₹193.0 Cr, up 68.0% YoY; H1 FY27 EBITDA margin 9.9% vs 10.1% YoY
- Q2 FY27 PAT ₹124.0 Cr, up 87.0% YoY; H1 FY27 PAT ₹230.0 Cr, up 98.0% YoY
- Management revised FY27 revenue guidance up to 40-45% growth (target ₹7,000 Cr) and expects FY28 revenue to cross $1 billion
- Key tailwinds include strong demand in automotive and exports; headwinds include supply chain constraints expected to last 6-9 months

**D: local qwen3.8:27b, one-shot**: wrong 0/0, checklist 0, usefulness 1, readability 1, clarity 1, misleading 0; worst: empty summary
- (empty)

### TECHD: press_release H1 FY27

TechD Cybersecurity Limited has informed the Exchange regarding a press release dated November 06, 2026, titled "TechD Cybersecurity Delivers Record First Half: Revenue Up 114%, PAT Up 51%, EBITDA Up   
PDF: `data/tracker/filings/TECHD/20261106_press_release_TECHDEFENCE_06112026165032_TechD_H1FY27_Press_Release_Version3-signed.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: D > A > C1  
Judge: S3 is the most complete and decision-useful because it separates standalone and consolidated figures, while S1 has the weakest clarity due to repeatedly mixing bases for YoY comparisons.

**A: gpt-4.1, as the dashboard shows now**: wrong 3/10, checklist 8, usefulness 4, readability 5, clarity 4, misleading 2; worst: uses unsupported YoY growth rates for consolidated numbers
- H1 FY27 consolidated revenue ₹39.05 Cr, up 114% YoY; standalone revenue ₹38.90 Cr
- PAT grew 51% YoY to ₹9.67 Cr (consolidated); EBITDA up 46% YoY to ₹13.21 Cr
- Order book crossed ₹75 Cr as of November 2026; ₹38 Cr executed
- TechD One platform adoption rising; 60,000 sq ft Cyber Valley campus near launch
- Management says full-year tracking ahead of plan and on course to meet guidance

**C1: local gemma4:26b-a4b, one-shot**: wrong 6/11, checklist 8, usefulness 3, readability 4, clarity 2, misleading 3; worst: mixes consolidated FY27 figures with standalone YoY base figures
- H1 FY27 consolidated revenue ₹39.05 Cr, up 114.0% YoY; H1 FY26 revenue was ₹18.18 Cr
- H1 FY27 consolidated PAT ₹9.67 Cr, up 51.0% YoY; H1 FY26 PAT was ₹6.37 Cr
- H1 FY27 consolidated EBITDA ₹13.21 Cr, up 46.0% YoY; H1 FY26 EBITDA was ₹8.99 Cr
- Order book exceeds ₹75.0 Cr as of 2026-09-30; TechD One platform gaining enterprise traction
- Management tracking ahead of plan to meet earlier guidance; Cyber Valley campus nearing completion

**D: local qwen3.8:27b, one-shot**: wrong 3/16, checklist 8, usefulness 5, readability 4, clarity 4, misleading 2; worst: attributes YoY growth rates to consolidated metrics despite filing only giving standalone comparisons
- H1 FY27 consolidated revenue ₹39.05 Cr, up 114% YoY; standalone revenue ₹38.90 Cr, up 114% YoY
- Consolidated EBITDA ₹13.21 Cr, up 46% YoY; standalone EBITDA ₹13.12 Cr, up 45.9% YoY
- Consolidated PAT ₹9.67 Cr, up 51% YoY; standalone PAT ₹9.60 Cr, up 50.8% YoY; EPS ₹12.84
- Order book exceeds ₹75 Cr as of Nov 2026, with ₹38 Cr already executed; Cyber Valley campus nearing launch
- Management tracks ahead of plan for FY27

### DENTALKART: results Q2 FY27

Vasa Denticity Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/DENTALKART-SM/filings/20261106_results_VASADENTICITY_06112026181338_Outcome_of_Board_Meeting_Final.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > D > C1  
Judge: S1 is largely accurate and decision-useful, while S2 has mixed-up EPS data and S3 contains multiple major numerical errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/9, checklist 4, usefulness 4, readability 4, clarity 4, misleading 1; worst: unsupported claim about management targets
- Total expenses ₹78.89 Cr, up 17.0% YoY; profit before tax ₹6.95 Cr, up 33.2% YoY
- PAT ₹5.20 Cr, up 23.9% YoY from ₹4.19 Cr; EPS ₹2.97, up from ₹2.41 YoY
- auditor's review unmodified
- Quarter in line with management's earlier targets
- 2 lines was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/5, checklist 3, usefulness 1, readability 3, clarity 2, misleading 2; worst: revenue and expense figures are materially wrong
- Q2 FY27 consolidated revenue ₹145.42 Cr, up 11.1% YoY and 7.5% QoQ
- Q2 FY27 consolidated EBITDA not explicitly stated; total expenses ₹144.86 Cr
- Management's earlier targets for EBITDA margin recovery to mid-teens and inventory days <100 days by FY27 remain relevant
- A line was left out: its figure isn't in the filing — check the PDF

**D: local qwen3.8:27b, one-shot**: wrong 2/7, checklist 4, usefulness 2, readability 4, clarity 2, misleading 1; worst: EPS comparison is reversed/wrong
- H1 FY27 revenue ₹170.24 Cr, up 27.2% YoY
- EPS ₹2.36 vs ₹2.97 YoY
- H1 FY27 EPS ₹5.33 vs ₹4.49 YoY
- consolidated figures include one subsidiary with ₹0.51 Cr revenue
- A line was left out: its figure isn't in the filing — check the PDF

### UDS: transcript Q2 FY27

Updater Services Limited has informed the exchanges regarding transcript of Earnings call meeting held on November 02, 2026   
PDF: `data/companies/UDS/filings/20261106_transcript_COMPLIANCEOFFICERUDS_06112026182725_Earnings_Call_Transcripts_Intimation_Sd.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 7, 8, 9, 10  
Ranking: A > C1  
Judge: S1 is more useful because it includes operational momentum indicators such as new logo additions and Denave performance alongside the consolidated numbers.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 8, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue grew 11% YoY to ₹812 Cr; IFM ₹560 Cr (+11%), BSS ₹267 Cr (+11%)
- EBITDA ₹43.2 Cr (+37% YoY), margin 5.3% (+100 bps); PAT ₹32.1 Cr (+62% YoY); EPS ₹4.8 (+61% YoY)
- H1 FY27 EBITDA ₹85 Cr, margin 5.4%; PAT ₹62 Cr; Management expects these margins to be sustainable
- 13 new IFM logos added in H1; BSS margin improved to 7.7% in Q2; Denave revenue up 17% YoY, PAT up 160%
- Headwinds: aviation (global), Denave demand gen; tailwinds: GCC expansion, labor code compliance, technology adoption

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/16, checklist 7, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses new logo additions and other operational details
- Q2 FY27 consolidated revenue ₹812.2 Cr, up 11.0% YoY; EBITDA ₹43.2 Cr, up 37.0% YoY with 5.3% margin vs 4.3% YoY
- Q2 FY27 PAT ₹32.1 Cr, up 62.0% YoY; EPS ₹4.8 vs ₹3.0 YoY
- IFM revenue ₹560.0 Cr (up 11% YoY) with 4.2% EBITDA margin; BSS revenue ₹267.0 Cr (up 11% YoY) with 7.7% EBITDA margin
- Management expects H2 FY27 to see steadiness in aviation and growth in BSS, targeting 10-15 bps YoY margin improvement via productivity
- Headwinds include aviation uncertainty due to West Asian airspace and Denave margin pressures; tailwinds include GCC growth and office absorption

### DEEPINDS: transcript Q2 FY27

Deep Industries Limited has informed the Exchange about Transcript   
PDF: `data/companies/DEEPINDS/filings/20261106_transcript_DEEPINDS_06112026183732_Intimation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: A > C1  
Judge: S2 is more complete because it adds PAT guidance, free cash flow growth and EBITDA margin guidance while maintaining accuracy and clarity.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/22, checklist 6, usefulness 5, readability 4, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹295.4 Cr, up 33.7% YoY; H1 FY27 revenue ₹574.3 Cr, up 36.6% YoY
- Q2 EBITDA ₹124 Cr (39.6% margin, +10% YoY); H1 EBITDA ₹255.8 Cr (41.6% margin, +23% YoY)
- Q2 PAT ₹81.2 Cr (+14% YoY); H1 PAT ₹170.4 Cr (+28% YoY); free cash flow H1 ₹155 Cr (+35% YoY)
- Order book as of Nov 2026 at ₹3,089 Cr; 90%+ of FY28 growth secured by order book
- Guidance: FY27 revenue growth 30–35%, PAT ₹350–370 Cr; FY28 revenue growth 30–35%, PAT ₹470–500 Cr; EBITDA margin 42–43%

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/16, checklist 6, usefulness 4, readability 5, clarity 4, misleading 0; worst: Misses cash flow, margin guidance and capex commentary
- Q2 FY27 consolidated revenue ₹295.43 Cr, up 33.7% YoY; H1 FY27 revenue ₹574.34 Cr, up 36.6% YoY
- Q2 FY27 EBITDA ₹124.0 Cr (39.6% margin); H1 FY27 EBITDA ₹255.83 Cr (41.6% margin)
- Q2 FY27 PAT ₹81.22 Cr; H1 FY27 PAT ₹170.37 Cr, up 28% YoY
- FY27 revenue guidance 30-35% growth; FY28 revenue growth 30-35% and PAT ₹470-500 Cr
- Order book ₹3,089 Cr provides strong visibility; 90% secured by existing orders

### ARIS: transcript Q2 FY27

Arisinfra Solutions Limited has informed the Exchange about Transcript of Analyst call   
PDF: `data/tracker/filings/ARIS/20261106_transcript_ARISINFRA2024_06112026183639_Earning.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: A > C1  
Judge: S1 is far more decision-useful because it includes core Q2 financial performance and profitability, while S2 focuses mainly on operational/guidance commentary.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/18, checklist 7, usefulness 5, readability 4, clarity 5, misleading 1; worst: EBITDA margin expansion stated as 110 bps instead of 210 bps
- Q2 FY27 consolidated revenue ₹307.7 Cr, up 27.6% YoY and 5.8% QoQ; EBITDA margin 11.6%, up 110 bps YoY
- PAT ₹20.8 Cr, up 45.3% YoY; EPS ₹2.53, up 26.5% YoY; business ahead of management's earlier targets for margin and profit
- Contract manufacturing revenue in H1 FY27 ₹329 Cr, up 72% YoY; segment contributed 55% of total revenue
- Partner manufacturing capacity expanded from 9.1 mn MT to 11.7 mn MT; DaaS GDV under execution grew to ₹2,750 Cr, 15 active projects
- FY30 guidance: revenue CAGR 29%, EBITDA margin 12-13%, contract manufacturing to reach ₹2,000 Cr, DaaS revenue 10% of ₹3,000 Cr target

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/10, checklist 4, usefulness 3, readability 5, clarity 5, misleading 0; worst: omits key Q2 revenue, margin and PAT metrics
- H1 FY27 contract manufacturing revenue ₹329.0 Cr, up 72% YoY; segment contribution 55% of total revenue
- DaaS GDV under execution ₹2,750.0 Cr+ as of 04-11-2026, up from ₹1,839.0 Cr in Q1 FY27
- Management guides for 30-35% revenue growth in FY27 and 29% CAGR through FY30
- Contract manufacturing capacity increased to 11.7 million MT in H1 FY27 from 9.1 million MT
- Company expects to reach ₹2,000 Cr contract manufacturing revenue and ₹300 Cr DaaS revenue by FY30

### ANAWIL: press_release H1 FY27

Anawil Wire and Engineering Limited has informed the Exchange regarding a press release dated November 06, 2026, titled "Anawil Wire & Engineering Ltd Strong Revenue Growth Drives Robust EBITDA and PA  
PDF: `data/tracker/filings/ANAWIL/20261106_press_release_ANAWIL_06112026184523_ANAWIL_PRESS_RELEASE_FINAL.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: A > C1  
Judge: S2 is more decision-useful because it adds business-mix, profitability-per-tower and margin-headwind context while remaining accurate.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/18, checklist 9, usefulness 5, readability 4, clarity 5, misleading 0
- H1 FY27 revenue ₹153.97 Cr, up 272.2% YoY; tower production grew 72.6% YoY to 107 units
- EBITDA ₹36.08 Cr, up 255.8% YoY; margin 23.4%; PAT ₹14.39 Cr, up 539.3% YoY; margin 9.3%
- Model 3 contracts contributed 64.3% of revenue; absolute EBITDA per tower rose 104.7% YoY to ₹32.82 lakh
- Order book ₹395.58 Cr as of 2026-09-30, targeted for execution by Q1 FY28; capacity expansion at Kutch nearing completion
- FY27 guidance: revenue ₹450–500 Cr, PAT ₹55–60 Cr; H2 expected to see stronger execution and improved profitability

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/11, checklist 8, usefulness 4, readability 5, clarity 5, misleading 0; worst: Omits key headwinds and operational detail behind margins
- H1 FY27 revenue ₹153.97 Cr, up 272.2% YoY; H1 revenue surpassed full-year FY26 revenue of ₹143.27 Cr
- H1 FY27 EBITDA ₹36.08 Cr (255.8% YoY growth) with 23.4% margin; PAT ₹14.39 Cr, up 539.3% YoY
- Confirmed order book ₹395.58 Cr (excluding ₹44.05 Cr LOIs) to be executed by Q1 FY28
- FY27 guidance: revenue ₹450-500 Cr and PAT ₹55-60 Cr
- Tailwinds: capacity expansion at Kutch nearing completion and backward integration via Koppal kits manufacturing

### BLUSPRING: results Q2 FY27

Bluspring Enterprises Limited has submitted to the Exchange, the financial results for the quarter and half year ended September 30, 2026.   
PDF: `data/tracker/filings/BLUSPRING/20261106_results_BLUSPRING_06112026185157_Outcome_Final.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: A > C1  
Judge: S1 is mostly accurate and concise, while S2 contains major unit and growth-rate errors that materially distort performance.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/9, checklist 4, usefulness 4, readability 5, clarity 4, misleading 1; worst: Calls prior-year PAT a loss when it was a profit
- Q2 FY27 consolidated revenue ₹1,271.7 Cr, up 48.3% YoY and 34.0% QoQ; segment growth led by Smart Infra, Energy & Engineering and Facility Management
- PAT ₹12.7 Cr vs ₹3.5 Cr YoY loss; EPS ₹0.93 vs ₹0.35 YoY; margin improvement from prior quarters
- Acquisitions: LSG India (₹159.9 Cr, Aug 2026) and STEAG India (₹180.3 Cr, May 2026) consolidated, boosting segment revenues
- no major exceptional items in Q2 FY27

**C1: local gemma4:26b-a4b, one-shot**: wrong 4/8, checklist 4, usefulness 2, readability 3, clarity 1, misleading 3; worst: Revenue understated by 10x and growth calculations are wrong
- Q2 FY27 consolidated revenue ₹127.17 Cr, up 48.2% YoY and 34.1% QoQ
- Q2 FY27 consolidated PAT ₹12.73 Cr, up 263.1% YoY and 100.0% QoQ
- Acquisitions of SESI and LSG India completed in Q1 and Q2 FY27 respectively
- Labour code implementation recognized ₹23.06 Cr incremental expense in FY26
- A line was left out: its figure isn't in the filing — check the PDF

### BLUSPRING: press_release Q2 FY27

Bluspring Enterprises Limited has informed the Exchange regarding a press release dated November 06, 2026, titled "Bluspring Shifts Gear in Q2 FY27: EBITDA Up 130% and PAT Up 95% YoY, Outpacing 49% Re  
PDF: `data/tracker/filings/BLUSPRING/20261106_press_release_BLUSPRING_06112026190533_PR.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 8, 10  
Ranking: C1 > A  
Judge: S2 is cleaner and fully accurate, while S1 adds a misleading interpretation about beating the EBITDA margin target.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/21, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: Claims EBITDA margin is ahead of the 6% FY30 target even though current margin is 5.4%
- Q2 FY27 revenue ₹1,250 Cr, up 49% YoY and 34% QoQ, consolidated, excluding foundit
- EBITDA ₹67 Cr, up 130% YoY and 90% QoQ; margin 5.4%, up 188 bps YoY
- PAT ₹32 Cr, up 95% YoY and 96% QoQ; EPS ₹2.1, up 88% YoY and 92% QoQ
- Smart Infra, Energy & Engineering segment revenue ₹449 Cr, up 189% YoY; 16 new contracts, ACV ₹641 Cr
- Quarter ahead of management's earlier EBITDA margin target; margin at 5.4% vs 6% target by FY30

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/14, checklist 5, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹1,250.0 Cr, up 49.0% YoY and 34.0% QoQ
- EBITDA ₹67.0 Cr, up 130.0% YoY; EBITDA margin 5.4%, up 188 bps YoY
- PAT ₹32.0 Cr, up 95.0% YoY and 96.0% QoQ; Diluted EPS ₹2.1 vs ₹1.1 YoY
- Smart Infra, Energy and Engineering revenue grew 189% YoY to ₹449.0 Cr
- Tailwinds: growing power demand and high-margin aviation catering via LSG Sky Chefs acquisition

### SUPRIYA: press_release Q2 FY27

Supriya Lifescience Limited has informed the Exchange regarding a press release dated November 06, 2026, titled "Press Release".   
PDF: `data/companies/SUPRIYA/filings/20261106_press_release_SUPRIYA_06112026190730_PressRelease061126.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 5, 6, 7, 8, 9  
Ranking: C1 > A  
Judge: S2 stays closer to the filing and avoids unsupported claims, while S1 adds an unverified statement about management targets.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/11, checklist 7, usefulness 4, readability 4, clarity 4, misleading 1; worst: Claims figures are in line with management targets despite no such confirmation in filing
- Q2 FY27 consolidated revenue ₹206.3 Cr, up 3.2% YoY from ₹199.8 Cr; H1 FY27 revenue ₹396.0 Cr, up 14.8% YoY
- EBITDA for Q2 FY27 ₹45.4 Cr, margin 22.0% (down from 36.4% YoY); PAT ₹29.3 Cr, margin 14.2% (down from 25.2% YoY)
- Margins impacted by LATAM regulatory changes, Ambernath ramp-up costs, and high raw material prices
- Two new anaesthetic liquid inhalation products launched from Ambernath; ADHD segment launches planned for FY27
- Quarter's figures are in line with management's earlier targets; no revenue or EBITDA commitment missed

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/8, checklist 7, usefulness 5, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹206.30 Cr, up 3.2% YoY; H1 FY27 revenue ₹396.04 Cr, up 14.8% YoY
- Q2 FY27 EBITDA ₹45.40 Cr, margin 22.0% vs 36.4% YoY; PAT ₹29.25 Cr, down 42.0% YoY
- Ambernath facility in ramp-up phase; launched two new anaesthetic liquid inhalation products
- Management expects better absorption of Ambernath costs and improved operating leverage in coming quarters
- Headwinds include LATAM regulatory changes and high raw material/solvent prices due to geopolitical tensions

### BLUSPRING: presentation Q2 FY27

Bluspring Enterprises Limited has informed the Exchange about Investor Presentation   
PDF: `data/tracker/filings/BLUSPRING/20261106_presentation_BLUSPRING_06112026191239_IP.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: C1 > A  
Judge: S1 is more complete on profitability and EPS, while S2 adds guidance context and tailwinds but omits PAT/EPS and includes an unsupported remark.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/15, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: includes unsupported claim about missing PDF lines
- Q2 FY27 consolidated revenue ₹1,271.7 Cr, up 48% YoY and 34% QoQ; EBITDA ₹54 Cr, margin 4.2% (+220 bps YoY)
- H1 FY27 revenue ₹2,221 Cr, up 34% YoY; EBITDA ₹74 Cr, up 156% YoY
- Smart Infra, Energy & Engineering segment revenue grew 189% YoY in Q2 FY27 to ₹449 Cr; segment EBITDA up 283% YoY
- Management reiterates FY27 revenue guidance of ₹4,700 Cr+ and targets 6% EBITDA margin by FY30 (excl. foundit)
- Tailwinds: strong capex in power, metals, mining; business model shift to higher-margin integrated services
- 2 lines was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/13, checklist 5, usefulness 4, readability 5, clarity 4, misleading 1; worst: implies 4.7% EBITDA margin is a management target rather than H1 FY27 actual
- Q2 FY27 consolidated revenue ₹1,272.0 Cr, up 48.0% YoY; H1 FY27 revenue ₹2,221.0 Cr, up 34.0% YoY
- Q2 FY27 EBITDA ₹54.0 Cr, up 210.0% YoY; EBITDA margin 4.2%, up 220 bps YoY
- Consolidated PAT ₹13.0 Cr, up 250.0% YoY; EPS ₹0.9 vs ₹0.2 YoY
- Smart Infra, Energy & Engineering segment grew 189% YoY in Q2 FY27, contributing ₹449 Cr
- Management targeting FY27 revenue of ₹4,700 Cr+ and EBITDA margin of 4.7% (H1 FY27 actual)

### TBI: results H1 FY27

TBI Corn Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/TBI-SM/filings/20261106_results_TBICORN_06112026193325_Outcome_NSE.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 10  
Ranking: A > C1  
Judge: S2 is more useful because it includes expense and finance-cost trends, while S1 is more concise but misses operating cost context.

**A: gpt-4.1, as the dashboard shows now**: wrong 1/10, checklist 6, usefulness 5, readability 4, clarity 5, misleading 0; worst: Consolidated PAT growth percentage is incorrect
- Consolidated revenue for H1 FY27 was ₹196.46 Cr, up 43.7% YoY from ₹136.70 Cr in H1 FY26
- PAT for H1 FY27 rose 13.1% YoY to ₹11.70 Cr from ₹10.25 Cr; consolidated basis
- Expenses increased to ₹181.34 Cr in H1 FY27 from ₹123.59 Cr in H1 FY26; finance cost at ₹4.62 Cr
- No segment reporting; company completed IPO in June 2024 and fully utilized ₹44.94 Cr proceeds

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/9, checklist 5, usefulness 4, readability 5, clarity 4, misleading 0; worst: Standalone PAT growth percentage is incorrect
- H1 FY27 consolidated revenue ₹196.46 Cr, up 43.7% YoY
- H1 FY27 consolidated PAT ₹11.70 Cr, up 14.1% YoY
- Standalone H1 FY27 revenue ₹165.17 Cr, up 20.8% YoY; PAT ₹11.59 Cr, up 13.5% YoY
- IPO proceeds of ₹44.94 Cr fully utilized for expansion, working capital, and corporate purposes

### BCONCEPTS: presentation Q2 FY27

Brand Concepts Limited has informed the Exchange about Investor Presentation   
PDF: `data/companies/BCONCEPTS/filings/20261106_presentation_BCONCEPTS_06112026194704_InvestorpresentationFY27Q2.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > C1  
Judge: S1 is more reliable and balanced on cash flow, debt and operational updates, while S2 contains a materially wrong profit direction statement and a unit error.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/11, checklist 7, usefulness 5, readability 5, clarity 4, misleading 0; worst: omits standalone basis and EPS
- Q2 FY27 revenue ₹96.21 Cr, down 1.4% YoY; festive demand shifted to Q3
- EBITDA ₹10.49 Cr, margin 10.91% vs 11.61% YoY; PAT ₹1.00 Cr, margin 1.0%
- Gross margin stable at 53.93%; finance cost rose to ₹5.10 Cr due to inventory funding and new stores
- Positive cash flow from operations in H1 FY27 at ₹1.12 Cr; debt rose to ₹142.36 Cr, short-term debt reduced
- New Off-White stores opened; hard luggage plant started production; CSD approval for UCB Luggage, sales expected Q4

**C1: local gemma4:26b-a4b, one-shot**: wrong 1/13, checklist 5, usefulness 3, readability 5, clarity 4, misleading 1; worst: claims net profit increased YoY and misstates H1 revenue unit
- Q2 FY27 standalone revenue ₹96.21 Cr, down 1.4% YoY; H1 FY27 revenue ₹1,757.7 Cr
- EBITDA ₹10.49 Cr, margin 10.91% vs 11.61% in Q2 FY26; PBT ₹1.35 Cr vs ₹2.64 Cr YoY
- Net profit ₹1.00 Cr, up from ₹2.34 Cr in Q2 FY26; EPS ₹0.80 vs ₹1.88 YoY
- H1 FY27 cash flow from operations turned positive at ₹1.12 Cr for the first time since Sep-24
- Focus remains on monetizing new brands and scaling sales across premium international licenses

### RAIN: results Q3 FY27

Rain Industries Limited has submitted to the Exchange, Un-Audited Financial Results (Standalone, Consolidated and Segment) for the Third Quarter ended September 30, 2026.   
PDF: `data/companies/RAIN/filings/20261106_results_RAIN_06112026200520_OutcomeOfBoardMeeting.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 9, 10  
Ranking: A > C1  
Judge: S1 is largely accurate and decision-useful, while S2 mixes up the quarter and misstates several key figures and units.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/11, checklist 5, usefulness 4, readability 4, clarity 4, misleading 1; worst: includes an unsupported note about omitted lines
- Q3 FY27 consolidated revenue ₹5,485.9 Cr, up 22.6% YoY and 6.2% QoQ; standalone revenue ₹23.3 Cr
- consolidated PAT ₹243.3 Cr, up 86.7% YoY, EPS ₹6.26; standalone PAT ₹34.8 Cr, EPS ₹1.03
- Management declared interim dividend of ₹0.50/share (₹168.18 Cr total); geopolitical and regulatory uncertainties persist for Severtar Holding
- 3 lines was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 8/10, checklist 5, usefulness 1, readability 3, clarity 1, misleading 4; worst: uses the wrong quarter and multiple incorrect figures/units
- Q2 FY27 consolidated revenue ₹5,485.90 Cr, up 23.8% YoY and 23.1% QoQ
- Q2 FY27 consolidated PAT ₹2,432.82 Cr, up 87.3% YoY and 29.1% QoQ
- Consolidated EPS ₹6.26 vs ₹3.15 a year ago
- Segment results: Carbon ₹7,331.14 Cr and Advanced Materials ₹1,323.15 Cr for Q2 FY27
- Geopolitical uncertainty and regulatory/sanction uncertainties in Cyprus affecting Severtar Holding Limited

### KILITCH: results Q2 FY27

Kilitch Drugs (India) Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.   
PDF: `data/companies/KILITCH/filings/20261106_results_KILITCH_06112026204731_FinancialResults30092026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 10  
Ranking: C1 > A  
Judge: S1 stays close to the filing with accurate key numbers and material subsidiary actions, while S2 adds unsupported commentary not stated in the filing.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/12, checklist 4, usefulness 3, readability 3, clarity 4, misleading 2; worst: unsupported claim about missing targets and omitted line
- Q2 FY27 consolidated revenue ₹50.22 Cr, up 2.6% YoY, up 11.9% QoQ; standalone revenue ₹43.49 Cr, up 15.0% YoY
- Q2 FY27 consolidated PAT ₹1.41 Cr, down 82.4% YoY, down 28.2% QoQ; EPS ₹0.64 vs ₹2.49 YoY
- Q2 FY27 consolidated EBITDA and margin not disclosed; finance cost ₹1.69 Cr, depreciation ₹3.82 Cr
- Q2 FY27 results are behind management's earlier targets for revenue and margin
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/13, checklist 4, usefulness 4, readability 5, clarity 5, misleading 0
- Q2 FY27 consolidated revenue ₹50.22 Cr, up 2.6% YoY and 12.0% QoQ
- Consolidated PAT ₹1.41 Cr, down 82.5% YoY and 28.5% QoQ; EPS ₹0.64 vs ₹2.49 YoY
- Management approved conversion of ₹57.00 Cr debt of Ethiopian subsidiary KEB into equity
- Management approved divestment of 100% stake in KEB to HarmeeCare Pharmaceuticals for USD 14.00 million
- Standalone Q2 FY27 PAT ₹4.10 Cr, down 52.9% YoY and 18.8% QoQ

### RAIN: results Q3 FY27

Rain Industries Limited has informed the Exchange about Earnings Presentation on Un-Audited Financial Results (Standalone, Consolidated and Segment) for the Third Quarter ended September 31, 2026   
PDF: `data/companies/RAIN/filings/20261106_results_RAIN_06112026205930_Earnings_PresentationQ3_2026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: C1 > A  
Judge: S2 is concise but accurate, while S1 is broader and more useful yet contains multiple material numerical errors.

**A: gpt-4.1, as the dashboard shows now**: wrong 3/15, checklist 6, usefulness 4, readability 4, clarity 4, misleading 3; worst: Uses wrong Q3 revenue figure and incorrectly implies flat QoQ revenue
- Q3 FY27 consolidated revenue ₹5,485.9 Cr, up 23% YoY and flat QoQ; adjusted EBITDA ₹856.6 Cr, margin 15.6%, up 110 bps YoY, down 360 bps QoQ
- Adjusted PAT ₹203.5 Cr, EPS ₹6.05; PAT up 77% YoY, down 29% QoQ; Finance costs ₹266.2 Cr, depreciation ₹254.1 Cr
- Carbon segment revenue up 22% YoY, Advanced Materials up 28% YoY, Cement up 12% YoY; cement EBITDA declined due to higher energy and freight costs
- capex ₹404 Cr in 9M FY27; Telangana cement expansion on hold until pricing improves
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/4, checklist 5, usefulness 3, readability 5, clarity 4, misleading 0; worst: Too incomplete; omits revenue, PAT and period context
- EBITDA margin 15.6%, up 110 bps YoY
- EPS ₹6.05 vs ₹3.42 YoY
- Cement segment EBITDA declined due to high energy and freight costs; Telangana expansion on hold
- Tailwinds include USD and Euro appreciation; headwinds include geopolitical risks and high energy costs
- A line was left out: its figure isn't in the filing — check the PDF

### RAIN: results Q3 FY27

Rain Industries Limited has informed the Exchange about Management Presentation on Un-Audited Financial Results of the Company (Standalone, Consolidated and Segment) for the third quarter ended Septem  
PDF: `data/companies/RAIN/filings/20261106_results_RAIN_06112026211103_Management_Presentation.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 8, 9, 10  
Ranking: A > C1  
Judge: S1 is more balanced and operationally useful, while S2 contains more numerical inaccuracies despite being concise.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/10, checklist 8, usefulness 5, readability 4, clarity 4, misleading 1; worst: ends with an unsupported note about a missing figure
- Q3 FY27 consolidated revenue ₹5,424 Cr, up 22% YoY and flat QoQ; driven by higher sales prices, partly offset by lower volumes
- Adjusted EBITDA ₹857 Cr, up 32% YoY; margin 15.8%, up 40 bps QoQ, supported by lower-cost inventory and cost control
- PAT ₹204 Cr, up 77% YoY; EPS ₹6.05; Cement segment EBITDA loss ₹11 Cr due to elevated energy and freight costs
- cement expansion in Telangana deferred until pricing improves
- Headwinds: high energy, logistics, and raw material costs from geopolitical conflicts; tailwinds: flexible logistics, cost management, and currency appreciation
- A line was left out: its figure isn't in the filing — check the PDF

**C1: local gemma4:26b-a4b, one-shot**: wrong 2/11, checklist 7, usefulness 4, readability 5, clarity 4, misleading 2; worst: uses incorrect consolidated revenue and misstates Carbon EBITDA
- Q3 FY27 consolidated revenue ₹5,486.0 Cr, up 23.0% YoY
- Adjusted EBITDA ₹857.0 Cr, up 32.0% YoY; Adjusted PAT ₹204.0 Cr, up 77.0% YoY; EPS ₹6.05
- Carbon segment revenue ₹3,979.0 Cr (+21.8% YoY) and EBITDA ₹203.0 Cr (+38% YoY); Advanced Materials revenue ₹1,136.0 Cr (+27.5% YoY)
- Cement segment EBITDA loss of ₹0.11 billion due to high energy and transport costs; expansion project in Telangana deferred
- Geopolitical conflicts in Middle East and Ukraine, high energy/logistics costs, and volatile commodity prices remain key headwinds
- A line was left out: its figure isn't in the filing — check the PDF

### MOBIKWIK: press_release Q2 FY27

One Mobikwik Systems Limited has informed the Exchange about Shareholders  Letter for the quarter ended September 30, 2026   
PDF: `data/tracker/filings/MOBIKWIK/20261106_press_release_MOBIKWIK_06112026213933_Shareholders_Letter_06112026.pdf`  
Checklist items in the filing: 1, 2, 3, 4, 6, 7, 8, 9, 10  
Ranking: A > C1  
Judge: S2 is more decision-useful because it adds policy tailwinds, finance-cost context and guidance tracking, while S1 is a cleaner but narrower financial snapshot.

**A: gpt-4.1, as the dashboard shows now**: wrong 0/24, checklist 8, usefulness 5, readability 4, clarity 5, misleading 0; worst: omits EPS correction and NBFC launch details
- Q2 FY27 consolidated revenue ₹302.8 Cr, up 8% YoY and 5% QoQ; PAT ₹11.8 Cr, up 55% QoQ and a ₹40.4 Cr YoY swing
- EBITDA ₹22.7 Cr (7.5% margin), up ₹29.1 Cr YoY and 44% QoQ; contribution margin 47.5%
- Payments GMV ₹59,700 Cr (+35% YoY); Lending disbursals ₹1,082.6 Cr (+34% YoY, +47% QoQ); merchant payments revenue up 150% YoY
- H1 FY27 PAT ₹19.5 Cr, EBITDA ₹38.5 Cr; management reiterates FY27 guidance: PAT ₹40 Cr, EBITDA ₹75 Cr
- UPI MDR policy to add ₹100 Cr+ revenue in FY28; Q2 finance costs rose due to working capital, expected to ease as receivables normalize

**C1: local gemma4:26b-a4b, one-shot**: wrong 0/15, checklist 5, usefulness 4, readability 5, clarity 5, misleading 0; worst: misses key risks and tailwinds
- Q2 FY27 consolidated revenue ₹302.8 Cr, up 8.0% YoY and 5.0% QoQ
- EBITDA ₹22.7 Cr (7.5% margin), up 44% QoQ; PAT ₹11.8 Cr, up 55% QoQ and a 40.4 Cr YoY swing from loss
- Lending disbursals ₹1082.6 Cr, up 34% YoY and 47% QoQ, meeting management's earlier commitment
- Management reiterates FY27 guidance of ₹400 Mn PAT and ₹750 Mn EBITDA; H1 FY27 achieved ~50% of targets

