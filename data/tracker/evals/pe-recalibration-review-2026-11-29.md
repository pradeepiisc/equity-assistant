# Recalibrated bear / base / bull — review before go-live (29 Nov 2026)

Built and checked in a separate worktree; the live tracker is unchanged. Back-test write-up: [pe-backtest-2026-11-29.md](pe-backtest-2026-11-29.md).

## What changes

- **Base P/E:** today's valuation (the multiple of the next twelve months' EPS, applied when the valued year is reported) drifting 30% of the way to the scorecard. No caps at the scorecard's bull, no kept discount, no forced de-rating.
- **Bear / bull:** 0.70× / 1.60× the base price (0.60× bear for commodity businesses), the bear never above 0.85× today's price; their P/E follows from their earnings (growth halved / 1.5×, margin −3 / +2 pts).
- **Triggers** (inflow below revenue, commitments missed, margin falling) are shown as *Watch* and alerted, not priced.
- **Segments:** gpt-4.1 re-tagged all 251 companies with up to three segments and their profit share in ~3 years (126 have two or more); bands are blended. New types: battery / energy-transition materials (30 · 55 · 95) and semiconductor / electronic chemicals (35 · 60 · 100).
- **Cyclicals:** commodity businesses' estimates use a margin halfway between the trailing one and the five-year median.
- **Daily story test** (watch.py): after the evening prices every held / watched company's bear / base / bull is saved; alerts when a trigger appears, the price crosses the bear (held: pushed) or bull set with the current estimate, or the estimate moves 10%+.

## Back-test (202 cases from Aug 2024, Nov 2024, Feb 2025; FY26 valued; judged 30 Jun 2026)

| | old (until 28 Nov) | live now | recalibrated |
|---|---|---|---|
| actual inside bear–bull | 51% | 57% | 60% |
| below the bear / above the bull | 27% / 22% | 4% / 39% | 16% / 24% |
| median actual ÷ base − 1 | −15% | +35% | +11% |
| typical miss | 39% | 44% | 34% |
| rank correlation, base upside vs return | 0.16 | 0.06 | 0.22 |
| top vs bottom fifth by predicted upside | +31% / −4% | +6% / +6% | +31% / −5% |
| one year from 28 Nov 2025: rank correlation | −0.15 | +0.03 | +0.07 |

In-sample caveat: the 30% drift and the 0.70 / 1.60 spread were fitted on the three FY26 dates; the Nov 2025 row is the out-of-sample check. Commodity stocks are still the weak spot (typical miss 39% vs the old method's 30%).

## Today

- 220 companies with cases. Median base upside: live +12% → recalibrated +23%.
- Held with base ≥ +25%: 32 → 69; held with base below today's price: 36 → 31.
- Bear above today's price: 0. Companies with a *Watch* trigger now: 54.

| Company (● held) | Type (segments in ~3 years) | Live now: bear / base / bull | Recalibrated: bear / base / bull | P/E bear / base / bull | Watch |
|---|---|---|---|---|---|
| ● Tanfac Industries Ltd (506854) | specialty_chem (specialty_chem 55% · specialty_chem 45%) | -33% / -4% / +39% | -15% / +21% / +94% | 45.0 / 43.6 / 52.6 | margin -6.1 pts on a year ago |
| ● SIMPLEX CASTINGS LTD. (513472) | capital_goods | -23% / +34% / +217% | -15% / +109% / +235% | 12.2 / 20.5 / 24.9 |  |
| ● ASM Technologies Ltd (526433) | ems (ems 70% · energy_materials 30%) | -40% / +22% / +53% | -15% / +26% / +101% | 71.7 / 87.4 / 123.1 |  |
| ● Sanjivani Paranteral Ltd (531569) | pharma | -30% / +1% / +27% | -30% / +0% / +61% | 20.2 / 23.5 / 33.3 |  |
| ● Concord Control Systems Lt (543619) | defence_niche (defence_niche 70% · ems 30%) | -14% / +30% / +166% | -15% / +64% / +163% | 29.6 / 48.1 / 67.7 |  |
| ● Cosmic CRF Ltd (543928) | capital_goods (capital_goods 80% · capital_goods 20%) | -29% / +7% / +58% | -19% / +15% / +84% | 15.9 / 17.7 / 24.2 |  |
| ● Qualitek Labs Ltd (544091) | services | -53% / -1% / +30% | -32% / -3% / +55% | 31.0 / 35.2 / 47.5 |  |
| ● DINDIGUL FARM PRODUCT LIMI (544201) | manufacturing | -45% / +25% / +79% | -15% / +24% / +99% | 23.6 / 25.2 / 30.9 |  |
| ● Aelea Commodities Limited (544213) | commodity (commodity 80% · commodity 20%) | -24% / +29% / +212% | -15% / +75% / +180% | 6.4 / 9.1 / 10.8 |  |
| ● Afcom Holdings Limited (544224) | services | -4% / +28% / +161% | -15% / +52% / +144% | 15.7 / 23.6 / 32.9 |  |
| ● UNIFIED DATA TECH SOLUTION (544406) | services | -24% / +23% / +172% | -15% / +53% / +144% | 14.0 / 18.4 / 23.9 |  |
| ● Patel Chem Specialities Lt (544460) | specialty_chem | -24% / +18% / +86% | -15% / +24% / +99% | 22.4 / 23.8 / 29.8 | margin -2.0 pts on a year ago |
| ● True Colors Limited (544531) | manufacturing (manufacturing 60% · manufacturing 40%) | -23% / +12% / +140% | -15% / +55% / +148% | 7.8 / 10.9 / 14.6 | margin -2.4 pts on a year ago |
| ● Exato Technologies Ltd (544626) | services (services 65% · ip_platform 35%) | -36% / +28% / +192% | -15% / +65% / +164% | 16.0 / 22.1 / 27.8 |  |
| ● Indo SMC Ltd (544681) | capital_goods (capital_goods 80% · capital_goods 20%) | -13% / +50% / +253% | -15% / +122% / +255% | 12.5 / 22.3 / 27.4 |  |
| ● Novus Loyalty Limited (544735) | ip_platform | -26% / +14% / +84% | -17% / +18% / +89% | 22.5 / 23.8 / 29.5 |  |
| ● Safety Controls & Devices  (544746) | epc | -18% / +31% / +193% | -15% / +105% / +228% | 4.7 / 8.3 / 10.6 | margin -2.4 pts on a year ago |
| ● Aarti Pharmalabs Limited (AARTIPHARM) | specialty_chem (specialty_chem 60% · cdmo 40%) | -41% / +8% / +49% | -23% / +10% / +76% | 26.0 / 30.7 / 43.1 |  |
| ● Acutaas Chemicals Ltd (ACUTAAS) | specialty_chem (specialty_chem 45% · cdmo 40% · electronic_chemicals 15%) | -47% / -11% / +9% | -16% / +20% / +92% | 53.5 / 67.0 / 97.1 |  |
| ● Advait Energy Transitions  (ADVAIT) | capital_goods (capital_goods 55% · energy_materials 45%) | -24% / +24% / +177% | -15% / +84% / +194% | 19.3 / 30.2 / 38.9 |  |
| ● Aeroflex Enterprises Limit (AEROENTER) | manufacturing (manufacturing 85% · manufacturing 15%) | -26% / +19% / +137% | -15% / +44% / +130% | 16.0 / 19.9 / 25.9 |  |
| ● Aeroflex Industries Ltd (AEROFLEX) | manufacturing (manufacturing 80% · manufacturing 20%) | -50% / -10% / +19% | -17% / +18% / +89% | 49.3 / 54.9 / 73.1 |  |
| ● Affordable Robotic & Autom (AFFORDABLE) | capital_goods (capital_goods 60% · ip_platform 40%) | -21% / +19% / +105% | -15% / +42% / +128% | 14.6 / 17.7 / 22.6 |  |
| ● Agarwal Industrial Corpora (AGARIND) | commodity | -63% / -30% / +16% | -52% / -21% / +27% | 8.9 / 10.6 / 13.4 |  |
| ● Akums Drugs & Pharmaceutic (AKUMS) | cdmo (cdmo 80% · specialty_chem 10% · consumer 10%) | -29% / +10% / +82% | -23% / +10% / +75% | 26.6 / 29.0 / 38.7 |  |
| ● Alivus Life Sciences Limit (ALIVUS) | specialty_chem (specialty_chem 70% · cdmo 30%) | -21% / +5% / +42% | -16% / +20% / +93% | 22.3 / 28.2 / 41.4 |  |
| ● Amanta Healthcare Limited (AMANTA) | pharma (pharma 85% · pharma 15%) | -12% / +28% / +140% | -15% / +49% / +138% | 24.2 / 32.4 / 42.5 |  |
| ● Apex Frozen Foods Ltd (APEX) | commodity (commodity 80% · consumer 20%) | -49% / +17% / +68% | -26% / +23% / +96% | 13.3 / 16.1 / 19.7 |  |
| ● Apollo Micro Systems Limit (APOLLO) | defence_niche | -53% / -5% / +29% | -37% / -10% / +45% | 61.0 / 71.3 / 99.0 | margin -2.1 pts on a year ago |
| ● Arisinfra Solutions Limite (ARIS) | manufacturing (manufacturing 80% · services 20%) | -16% / +32% / +105% | -15% / +45% / +132% | 17.6 / 22.6 / 29.0 |  |
| ● Arman Financial Services L (ARMANFIN) | lender | -16% / +15% / +90% | -15% / +36% / +117% | 6.3 / 8.7 / 12.3 |  |
| ● Asian Energy Services Ltd (ASIANENE) | epc | -52% / -23% / +38% | -38% / -11% / +43% | 11.6 / 11.9 / 14.7 | order inflow 0.7× revenue (the book is not being refilled); only 58% of 6 checked commitme |
| ● Aurionpro Solutions Ltd (AURIONPRO) | ip_platform | -26% / +15% / +149% | -15% / +52% / +142% | 12.2 / 16.6 / 22.1 |  |
| ● Avalon Technologies Ltd (AVALON) | ems | -47% / +16% / +55% | -20% / +14% / +82% | 70.5 / 77.1 / 101.4 |  |
| ● AYM Syntex Ltd (AYMSYNTEX) | commodity (commodity 80% · manufacturing 20%) | -94% / -88% / -74% | -69% / -48% / -17% | 35.2 / 46.8 / 62.2 |  |
| ● Balu Forge Industries Ltd (BALUFORGE) | manufacturing | -16% / +21% / +153% | -15% / +53% / +145% | 16.2 / 24.0 / 33.1 |  |
| ● Beta Drugs Ltd (BETA) | pharma (pharma 80% · cdmo 20%) | -17% / +23% / +135% | -15% / +46% / +134% | 24.8 / 33.0 / 43.7 | only 56% of 8 checked commitments kept |
| ● Bharat Heavy Electricals L (BHEL) | capital_goods (capital_goods 85% · defence_niche 15%) | -50% / +16% / +76% | -16% / +20% / +93% | 44.0 / 44.9 / 54.2 |  |
| ● Brandman Retail Limited (BRANDMAN) | consumer | -50% / +8% / +38% | -32% / -2% / +56% | 20.9 / 23.3 / 32.0 |  |
| ● C2C Advanced Systems Ltd (C2C) | defence_niche | -22% / +33% / +148% | -15% / +36% / +117% | 32.5 / 40.5 / 55.3 | margin -42.4 pts on a year ago |
| ● City Union Bank Limited (CUB) | lender | -37% / +14% / +34% | -23% / +10% / +75% | 10.0 / 13.3 / 19.8 |  |
| ● Cyient DLM Ltd (CYIENTDLM) | ems (ems 80% · defence_niche 20%) | -48% / +20% / +81% | -15% / +30% / +108% | 63.1 / 69.7 / 87.1 |  |
| ● Danish Power Limited (DANISH) | capital_goods | -21% / +26% / +179% | -15% / +95% / +213% | 8.0 / 13.7 / 17.7 |  |
| ● DCB Bank Limited (DCBBANK) | lender | -21% / +7% / +43% | -26% / +6% / +69% | 6.2 / 8.5 / 13.1 |  |
| ● Deepak Fertilisers and Pet (DEEPAKFERT) | manufacturing (manufacturing 80% · specialty_chem 20%) | -28% / +6% / +121% | -15% / +33% / +113% | 9.6 / 12.0 / 16.5 |  |
| ● Deep Industries Ltd (DEEPINDS) | services | -6% / +26% / +164% | -15% / +81% / +189% | 9.0 / 15.8 / 21.7 | only 50% of 10 checked commitments kept; margin -2.0 pts on a year ago |
| ● Delta Corp Limited (DELTACORP) | hospitality_media | -73% / -51% / +4% | -50% / -28% / +15% | 22.2 / 23.3 / 31.6 | margin -3.5 pts on a year ago |
| ● Dentalkart Ltd (DENTALKART) | distribution (distribution 80% · consumer 20%) | -77% / -45% / +36% | -42% / -17% / +33% | 31.5 / 31.0 / 36.3 | only 58% of 6 checked commitments kept; margin -4.1 pts on a year ago |
| ● DU Digital Global Ltd (DUGLOBAL) | services | -54% / -1% / +36% | -32% / -3% / +55% | 20.2 / 22.2 / 30.0 | margin -3.2 pts on a year ago |
| ● E to E Transportation Infr (E2ERAIL) | epc (epc 80% · capital_goods 20%) | -18% / +37% / +156% | -15% / +67% / +167% | 9.3 / 12.5 / 14.9 | margin -2.8 pts on a year ago |
| ● Effwa Infra & Research Ltd (EFFWA) | epc (epc 90% · services 10%) | -46% / +19% / +111% | -15% / +26% / +102% | 16.2 / 18.1 / 23.9 |  |
| ● Eimco Elecon (India) Ltd (EIMCOELECO) | capital_goods | -45% / +16% / +57% | -16% / +19% / +91% | 27.7 / 31.0 / 42.0 |  |
| ● Emkay Global Financial Ser (EMKAY) | financial_platform | -19% / +14% / +75% | -18% / +17% / +88% | 10.9 / 12.3 / 17.0 |  |
| ● Exide Industries Limited (EXIDEIND) | manufacturing | -59% / -12% / +32% | -37% / -10% / +44% | 26.0 / 28.8 / 37.7 |  |
| ● Faze Three Ltd (FAZE3Q) | commodity | -75% / -44% / +16% | -48% / -14% / +38% | 15.0 / 18.7 / 23.7 |  |
| ● Finbud Financial Services  (FINBUD) | distribution (distribution 80% · lender 20%) | -33% / +25% / +185% | -15% / +42% / +128% | 19.0 / 22.4 / 26.7 | margin -3.0 pts on a year ago |
| ● Fractal Analytics Limited (FRACTAL) | ip_platform | -55% / -25% / +23% | -35% / -7% / +49% | 28.9 / 32.7 / 45.1 |  |
| ● Fredun Pharmaceuticals Ltd (FREDUN) | pharma (pharma 70% · consumer 30%) | -26% / +17% / +147% | -15% / +40% / +123% | 18.0 / 22.0 / 28.9 |  |
| ● FUSION CX LIMITED (FUSIONCX) | services (services 90% · ip_platform 10%) | -30% / +6% / +73% | -16% / +20% / +92% | 11.3 / 12.7 / 17.5 |  |
| ● Ganesh Consumer Products L (GANESHCP) | consumer | -40% / -2% / +46% | -28% / +3% / +65% | 14.7 / 15.1 / 19.4 |  |
| ● GHCL Textiles Ltd (GHCLTEXTIL) | commodity (commodity 84% · manufacturing 16%) | -16% / +25% / +172% | -15% / +51% / +142% | 9.9 / 13.2 / 17.4 |  |
| ● Greaves Cotton Ltd (GREAVESCOT) | manufacturing (manufacturing 65% · manufacturing 35%) | -59% / -9% / +27% | -42% / -18% / +31% | 35.4 / 38.0 / 47.8 |  |
| ● Gujarat Apollo Industries  (GUJAPOLLO) | capital_goods | -67% / -54% / -14% | -40% / -14% / +37% | 32.9 / 44.7 / 68.1 |  |
| ● Hariom Pipe Industries Ltd (HARIOMPIPE) | manufacturing (manufacturing 80% · energy_materials 20%) | -30% / +7% / +83% | -15% / +28% / +106% | 11.8 / 13.7 / 18.1 |  |
| ● HFCL Ltd (HFCL) | capital_goods (capital_goods 60% · defence_niche 40%) | -8% / +40% / +204% | -15% / +104% / +227% | 19.1 / 35.6 / 47.2 |  |
| ● HMA Agro Industries Limite (HMAAGRO) | commodity (commodity 95% · manufacturing 5%) | -32% / +23% / +123% | -19% / +35% / +115% | 9.5 / 11.2 / 13.4 |  |
| ● Indo Count Industries Ltd (ICIL) | manufacturing (manufacturing 70% · consumer 30%) | -46% / +21% / +66% | -15% / +26% / +101% | 26.7 / 28.7 / 36.8 |  |
| ● IIFL Finance Limited (IIFL) | lender | -10% / +22% / +100% | -15% / +36% / +118% | 8.9 / 12.2 / 17.1 |  |
| ● Infinium Pharmachem Ltd (INFINIUM) | specialty_chem (specialty_chem 70% · specialty_chem 30%) | -30% / +28% / +92% | -15% / +33% / +113% | 24.2 / 26.4 / 31.2 |  |
| ● INOX India Limited (INOXINDIA) | capital_goods (capital_goods 85% · manufacturing 15%) | -50% / +2% / +30% | -34% / -5% / +52% | 41.1 / 47.7 / 66.0 |  |
| ● IRM Energy Ltd (IRMENERGY) | distribution | -29% / +10% / +140% | -15% / +42% / +126% | 11.7 / 14.7 / 19.3 |  |
| ● Ivalue Infosolutions Ltd (IVALUE) | distribution (distribution 65% · services 35%) | -29% / +11% / +143% | -15% / +57% / +151% | 8.3 / 11.4 / 15.1 |  |
| ● Iware Supplychain Services (IWARE) | distribution | -13% / +28% / +192% | -15% / +52% / +144% | 15.4 / 20.8 / 26.2 | margin -4.3 pts on a year ago |
| ● Jammu & Kashmir Bank Ltd (J&KBANK) | lender | -22% / +4% / +40% | -29% / +2% / +63% | 5.6 / 7.8 / 12.2 |  |
| ● J Kumar Infraprojects Ltd (JKIL) | epc | -28% / +12% / +141% | -15% / +61% / +158% | 6.9 / 9.8 / 13.0 |  |
| ● Jana Small Finance Bank Lt (JSFB) | lender | -5% / +12% / +114% | -15% / +30% / +108% | 5.7 / 8.2 / 12.3 | margin -6.5 pts on a year ago |
| ● Jyoti Structures Ltd (JYOTISTRUC) | epc (epc 85% · epc 15%) | -75% / -49% / -19% | -60% / -42% / -8% | 10.1 / 10.0 / 11.7 |  |
| ● Kilitch Drugs (India) Ltd (KILITCH) | pharma | -14% / +31% / +162% | -15% / +70% / +172% | 13.1 / 20.3 / 27.1 |  |
| ● Knowledge Marine & Enginee (KMEW) | services (services 80% · capital_goods 20%) | -77% / -60% / -47% | -42% / -18% / +32% | 63.8 / 73.4 / 99.0 |  |
| ● KRN Heat Exchanger and Ref (KRN) | capital_goods | -34% / +25% / +58% | -15% / +22% / +95% | 38.7 / 44.9 / 62.5 |  |
| ● The Karnataka Bank Limited (KTKBANK) | lender | -35% / +2% / +14% | -34% / -5% / +52% | 6.1 / 8.6 / 13.5 |  |
| ● La Opala RG Limited (LAOPALA) | consumer | -20% / -0% / +62% | -30% / +0% / +61% | 13.1 / 17.2 / 26.1 |  |
| ● Sri Lotus Developers & Rea (LOTUSDEV) | real_estate | -13% / +28% / +95% | -15% / +41% / +125% | 21.9 / 29.2 / 39.5 | margin -8.0 pts on a year ago |
| ● Macpower CNC Machines Limi (MACPOWER) | capital_goods | -43% / +22% / +110% | -15% / +30% / +108% | 32.0 / 37.9 / 50.6 |  |
| ● Man Industries (India) Ltd (MANINDS) | capital_goods (capital_goods 80% · capital_goods 20%) | -45% / -10% / +80% | -44% / -20% / +28% | 17.7 / 17.1 / 22.5 | order inflow 0.8× revenue (the book is not being refilled) |
| ● Marine Electricals (India) (MARINE) | capital_goods (capital_goods 60% · defence_niche 40%) | -48% / +26% / +87% | -15% / +27% / +104% | 54.0 / 55.5 / 65.9 |  |
| ● M & B Engineering Ltd (MBEL) | capital_goods | -28% / +16% / +160% | -15% / +70% / +173% | 11.0 / 16.2 / 20.7 |  |
| ● Megatherm Induction Ltd (MEGATHERM) | capital_goods (capital_goods 80% · services 10% · capital_goods 10%) | -5% / +56% / +217% | -15% / +141% / +285% | 7.9 / 15.3 / 18.4 | only 40% of 5 checked commitments kept; margin -2.2 pts on a year ago |
| ● Naman Industries Proxima L (NAMAN) | manufacturing | -17% / +16% / +152% | -15% / +59% / +154% | 7.0 / 10.3 / 13.6 | margin -2.5 pts on a year ago |
| ● Neochem Bio Solutions Ltd (NEOCHEM) | specialty_chem | -19% / +31% / +194% | -15% / +131% / +270% | 6.9 / 13.8 / 17.6 |  |
| ● Nephro Care India Limited (NEPHROCARE) | healthcare_svc | -31% / +16% / +179% | -15% / +46% / +134% | 13.2 / 15.9 / 18.9 |  |
| ● Northern Arc Capital Ltd (NORTHARC) | lender | -14% / +18% / +95% | -15% / +37% / +119% | 7.1 / 9.9 / 14.1 |  |
| ● N R Agarwal Industries Ltd (NRAIL) | commodity | -37% / +20% / +154% | -18% / +37% / +119% | 9.2 / 11.0 / 13.4 |  |
| ● Nuvama Wealth Management L (NUVAMA) | financial_platform (financial_platform 75% · financial_platform 15% · financial_ | -41% / +14% / +44% | -18% / +17% / +87% | 20.6 / 25.5 / 36.4 |  |
| ● Onward Technologies Limite (ONWARDTEC) | services | -28% / +13% / +99% | -15% / +31% / +110% | 11.5 / 13.3 / 17.6 |  |
| ● Parag Milk Foods Limited (PARAGMILK) | consumer (consumer 80% · consumer 20%) | -49% / +9% / +50% | -32% / -2% / +56% | 21.6 / 23.8 / 30.6 |  |
| ● Party Cruisers Ltd (PARTYCRUS) | hospitality_media | -21% / +28% / +193% | -15% / +100% / +220% | 5.5 / 9.4 / 11.8 |  |
| ● Pine Labs Limited (PINELABS) | ip_platform | -74% / -46% / -31% | -47% / -25% / +20% | 66.8 / 76.7 / 105.8 |  |
| ● Pratham EPC Projects Ltd (PRATHAM) | epc | -55% / -30% / +53% | -27% / +5% / +68% | 14.8 / 15.4 / 18.9 | margin -4.2 pts on a year ago |
| ● PVR Inox Ltd (PVRINOX) | hospitality_media | -54% / -12% / +7% | -40% / -14% / +37% | 27.5 / 34.1 / 49.1 |  |
| ● Radiowalla Network Ltd (RADIOWALLA) | services (services 80% · services 20%) | -23% / +18% / +168% | -15% / +56% / +149% | 7.5 / 9.9 / 12.6 | margin -4.6 pts on a year ago |
| ● Ratnaveer Precision Engine (RATNAVEER) | manufacturing (manufacturing 35% · manufacturing 65%) | -1% / +84% / +179% | -15% / +121% / +254% | 22.9 / 36.5 / 41.4 |  |
| ● RBZ Jewellers Limited (RBZJEWEL) | consumer (consumer 85% · distribution 10% · manufacturing 5%) | -23% / +22% / +174% | -15% / +77% / +183% | 8.9 / 13.6 / 17.4 |  |
| ● Ramkrishna Forgings Limite (RKFORGE) | manufacturing (manufacturing 80% · manufacturing 20%) | -65% / -24% / -2% | -47% / -24% / +21% | 37.7 / 42.0 / 57.0 |  |
| ● Safari Industries (India)  (SAFARI) | manufacturing | -70% / -34% / +21% | -43% / -19% / +29% | 31.1 / 34.1 / 44.7 | margin -2.0 pts on a year ago |
| ● SAGILITY LIMITED (SAGILITY) | services (services 80% · services 20%) | -18% / +7% / +106% | -21% / +12% / +80% | 15.8 / 19.1 / 27.3 |  |
| ● Sahasra Electronics Soluti (SAHASRA) | ems (ems 70% · ems 30%) | -52% / -17% / +76% | -15% / +23% / +97% | 43.8 / 42.5 / 50.6 | only 38% of 4 checked commitments kept |
| ● Samhi Hotels Ltd (SAMHI) | hospitality_media (hospitality_media 90% · services 10%) | -43% / +6% / +26% | -33% / -5% / +52% | 14.4 / 18.5 / 27.5 | margin -2.4 pts on a year ago |
| ● Sejal Glass Limited (SEJALLTD) | manufacturing (manufacturing 80% · manufacturing 20%) | -17% / +19% / +134% | -15% / +39% / +122% | 18.3 / 23.1 / 30.9 |  |
| ● SG Finserve Ltd (SGFIN) | lender (lender 70% · lender 30%) | -38% / +9% / +31% | -16% / +20% / +92% | 14.1 / 18.1 / 26.7 |  |
| ● Shaily Engineering Plastic (SHAILY) | manufacturing (manufacturing 85% · manufacturing 15%) | -49% / -15% / +9% | -23% / +11% / +77% | 46.3 / 54.1 / 74.3 |  |
| ● Shree OSFM E-Mobility Ltd (SHREEOSFM) | services (services 60% · services 40%) | -39% / +5% / +43% | -28% / +3% / +64% | 14.1 / 15.6 / 20.2 | margin -5.3 pts on a year ago |
| ● Star Health & Allied Insur (STARHEALTH) | lender | -91% / -78% / -54% | -53% / -32% / +8% | 37.2 / 36.4 / 42.4 |  |
| ● Suba Hotels Ltd (SUBAHOTELS) | hospitality_media | -15% / +28% / +185% | -15% / +53% / +145% | 7.2 / 9.6 / 12.4 | margin -5.8 pts on a year ago |
| ● Sudeep Pharma Ltd (SUDEEPPHRM) | specialty_chem (specialty_chem 60% · energy_materials 40%) | -51% / -8% / +16% | -18% / +18% / +88% | 52.8 / 63.6 / 89.2 |  |
| ● Supreme Power Equipment Li (SUPREMEPWR) | capital_goods | -23% / +30% / +180% | -15% / +63% / +160% | 15.7 / 21.0 / 26.1 | margin -2.2 pts on a year ago |
| ● Suryoday Small Finance Ban (SURYODAY) | lender | -2% / +20% / +138% | -15% / +44% / +131% | 5.9 / 9.0 / 13.1 | margin -3.7 pts on a year ago |
| ● Syrma SGS Technology Ltd (SYRMA) | ems (ems 70% · ems 30%) | -44% / +20% / +136% | -16% / +21% / +93% | 51.2 / 54.1 / 67.9 |  |
| ● Transformers & Rectifiers  (TARIL) | capital_goods | -17% / +25% / +174% | -15% / +38% / +120% | 20.0 / 24.2 / 31.7 |  |
| ● Tatva Chintan Pharma Chem  (TATVA) | specialty_chem (specialty_chem 80% · specialty_chem 20%) | -63% / -21% / +28% | -28% / +2% / +64% | 41.9 / 47.3 / 64.0 |  |
| ● Techera Engineering Ltd (TECHERA) | defence_niche | -34% / +3% / +58% | -20% / +15% / +84% | 36.3 / 38.5 / 49.8 | margin -12.2 pts on a year ago |
| ● Tega Industries Limited (TEGA) | capital_goods | -25% / +28% / +166% | -15% / +45% / +132% | 23.7 / 28.1 / 33.2 | margin -12.0 pts on a year ago |
| ● Thejo Engineering Ltd (THEJO) | capital_goods (capital_goods 90% · services 10%) | -46% / +15% / +71% | -18% / +17% / +87% | 31.0 / 33.0 / 43.1 |  |
| ● Thomas Scott (India) Ltd (THOMASCOTT) | consumer | -23% / +14% / +149% | -19% / +16% / +86% | 15.8 / 17.0 / 22.3 |  |
| ● Tips Music Ltd (TIPSMUSIC) | ip_platform | -18% / +15% / +81% | -15% / +26% / +102% | 30.9 / 41.0 / 59.8 |  |
| ● Updater Services Ltd (UDS) | services (services 72% · services 28%) | -26% / +7% / +92% | -22% / +11% / +78% | 12.2 / 13.4 / 17.2 | only 57% of 7 checked commitments kept |
| ● Ugro Capital Ltd (UGROCAP) | lender | -14% / +16% / +136% | -15% / +26% / +102% | 4.0 / 5.1 / 7.3 |  |
| ● Unicommerce eSolutions Ltd (UNIECOM) | ip_platform | -54% / -14% / +41% | -39% / -13% / +39% | 26.3 / 27.7 / 36.1 | margin -4.9 pts on a year ago |
| ● Vinyas Innovative Technolo (VINYAS) | defence_niche (defence_niche 85% · ems 15%) | -26% / +36% / +189% | -15% / +50% / +140% | 34.5 / 41.7 / 51.0 |  |
| ● V Marc India Ltd (VMARCIND) | manufacturing | -21% / +30% / +180% | -15% / +52% / +143% | 21.7 / 28.2 / 35.1 |  |
| ● Websol Energy System Ltd (WEBELSOLAR) | manufacturing (manufacturing 70% · epc 30%) | -12% / +22% / +162% | -15% / +59% / +155% | 7.5 / 11.1 / 14.9 | margin -9.2 pts on a year ago |
| ● Welspun Living Limited (WELSPUNLIV) | commodity | -76% / -47% / -29% | -61% / -35% / +4% | 19.8 / 24.7 / 32.4 |  |
| ● Wendt India Ltd (WENDT) | manufacturing | -81% / -71% / -9% | -58% / -40% / -4% | 30.2 / 32.9 / 44.2 | margin -3.6 pts on a year ago |
| ● XPRO India Ltd (XPROINDIA) | manufacturing (manufacturing 90% · manufacturing 10%) | -82% / -68% / -30% | -58% / -40% / -3% | 33.6 / 36.6 / 47.6 |  |
| ● Yasho Industries Ltd (YASHO) | specialty_chem | -74% / -46% / -29% | -34% / -6% / +51% | 71.4 / 80.2 / 108.5 |  |
| ● Yatharth Hospital & Trauma (YATHARTH) | healthcare_svc | -36% / +18% / +46% | -19% / +16% / +85% | 37.1 / 44.5 / 63.2 |  |
| ● Zaggle Prepaid Ocean Servi (ZAGGLE) | ip_platform (ip_platform 85% · financial_platform 15%) | -25% / +24% / +158% | -15% / +48% / +137% | 14.5 / 17.8 / 21.3 |  |
| ● Ztech India Ltd (ZTECH) | hospitality_media | -16% / +30% / +201% | -15% / +77% / +184% | 13.6 / 20.4 / 25.4 |  |
| Texel Industries Ltd (526638) | manufacturing (manufacturing 90% · real_estate 10%) | -38% / -4% / +56% | -32% / -2% / +56% | 14.2 / 14.5 / 18.5 |  |
| Siyaram Recycling Industri (544047) | commodity | -28% / +25% / +38% | -21% / +31% / +110% | 7.8 / 9.0 / 10.6 |  |
| Yash Highvoltage Limited (544310) | capital_goods | -39% / +30% / +86% | -15% / +40% / +123% | 37.9 / 48.6 / 64.5 |  |
| Solarium Green Energy Limi (544354) | epc (epc 80% · distribution 20%) | -22% / +17% / +171% | -15% / +56% / +150% | 4.7 / 6.4 / 8.0 | margin -2.9 pts on a year ago |
| AdCounty Media Ltd (544435) | services | -15% / +19% / +155% | -15% / +84% / +194% | 5.3 / 9.1 / 12.3 | margin -2.6 pts on a year ago |
| Shree Refrigerations Ltd (544458) | capital_goods (capital_goods 75% · capital_goods 25%) | -78% / -65% / +6% | -58% / -40% / -4% | 33.9 / 35.1 / 47.7 | order inflow 0.3× revenue (the book is not being refilled) |
| Mahamaya Lifesciences Ltd (544611) | specialty_chem (specialty_chem 80% · specialty_chem 20%) | -27% / +18% / +152% | -15% / +46% / +133% | 13.9 / 17.2 / 21.2 |  |
| Merritonix Ltd (544773) | ems | -29% / +6% / +49% | -20% / +14% / +83% | 22.7 / 25.6 / 35.3 |  |
| POOJAA PRECISION ENGG. LIM (544844) | manufacturing | -42% / +26% / +69% | -15% / +30% / +108% | 33.3 / 38.7 / 51.1 |  |
| Advent Hotels Internationa (ADVENTHTL) | hospitality_media | -38% / -8% / +9% | -34% / -5% / +51% | 12.8 / 16.4 / 24.5 |  |
| Ajmera Realty & Infra Indi (AJMERA) | real_estate (real_estate 80% · real_estate 20%) | -16% / +28% / +175% | -15% / +62% / +159% | 11.1 / 16.4 / 21.6 | margin -2.6 pts on a year ago |
| Allcargo Logistics Ltd (ALLCARGO) | services | -90% / -84% / -67% | -65% / -50% / -21% | 43.9 / 50.0 / 67.8 |  |
| Atul Auto Ltd (ATULAUTO) | manufacturing | -48% / +16% / +75% | -23% / +10% / +76% | 21.5 / 23.1 / 29.1 |  |
| Avience Biomedicals Ltd (AVIENCE) | manufacturing (manufacturing 90% · distribution 10%) | -15% / +31% / +154% | -15% / +133% / +273% | 5.9 / 12.3 / 16.0 |  |
| Brand Concepts Ltd (BCONCEPTS) | consumer | -60% / -40% / +37% | -35% / -7% / +49% | 24.5 / 26.6 / 33.8 | only 56% of 9 checked commitments kept |
| BEW Engineering Ltd (BEWLTD) | capital_goods | -20% / +31% / +212% | -15% / +158% / +313% | 3.2 / 6.5 / 7.8 | only 29% of 7 checked commitments kept; margin -10.6 pts on a year ago |
| BLS International Services (BLS) | services (services 45% · services 55%) | -21% / +12% / +129% | -15% / +48% / +137% | 10.4 / 15.0 / 21.0 |  |
| Capacite Infraprojects Ltd (CAPACITE) | epc | -21% / +21% / +171% | -15% / +78% / +184% | 5.4 / 8.2 / 10.6 | order inflow 0.9× revenue (the book is not being refilled) |
| Carysil Limited (CARYSIL) | manufacturing | -54% / -2% / +28% | -38% / -11% / +42% | 19.1 / 20.6 / 28.4 |  |
| Chennai Petroleum Corporat (CHENNPETRO) | commodity (commodity 70% · specialty_chem 30%) | -26% / +17% / +167% | -15% / +113% / +241% | 3.2 / 6.0 / 7.5 |  |
| Connplex Cinemas Limited (CONNPLEX) | hospitality_media | -22% / +6% / +59% | -22% / +12% / +79% | 10.9 / 12.8 / 18.0 |  |
| Aditya Infotech Limited (CPPLUS) | manufacturing (manufacturing 90% · manufacturing 10%) | -82% / -59% / -44% | -40% / -14% / +38% | 85.2 / 88.5 / 114.1 |  |
| Cyient Limited (CYIENT) | services | -51% / +6% / +40% | -34% / -5% / +52% | 20.7 / 22.8 / 30.5 |  |
| Valor Estate Limited (DBREALTY) | real_estate | -96% / -91% / -84% | -72% / -61% / -37% | 62.7 / 58.8 / 67.5 |  |
| Dishman Carbogen Amcis Ltd (DCAL) | cdmo (cdmo 90% · specialty_chem 10%) | -40% / -18% / +70% | -27% / +4% / +67% | 24.7 / 28.6 / 39.7 | only 14% of 11 checked commitments kept; margin -7.2 pts on a year ago |
| Dhabriya Polywood Ltd (DHABRIYA) | manufacturing (manufacturing 65% · manufacturing 35%) | -35% / +8% / +124% | -15% / +26% / +101% | 18.4 / 20.9 / 29.0 |  |
| E2E Networks Limited (E2E) | ip_platform | -44% / +4% / +27% | -30% / -0% / +59% | 27.1 / 34.5 / 50.2 |  |
| Energy-Mission Machineries (EMMIL) | capital_goods | -25% / +11% / +143% | -15% / +65% / +163% | 6.3 / 9.2 / 12.1 | margin -2.0 pts on a year ago |
| Fineotex Chemical Ltd (FCL) | specialty_chem (specialty_chem 75% · specialty_chem 15% · specialty_chem 10%) | -18% / +18% / +154% | -15% / +54% / +146% | 14.0 / 19.6 / 26.1 | margin -5.8 pts on a year ago |
| Gaudium IVF and Women Heal (GAUDIUMIVF) | healthcare_svc (healthcare_svc 95% · services 5%) | -16% / +20% / +151% | -15% / +64% / +163% | 18.0 / 28.7 / 39.5 |  |
| Gravita India Ltd (GRAVITA) | commodity (commodity 80% · manufacturing 20%) | -62% / -18% / +31% | -39% / +1% / +62% | 15.1 / 19.3 / 24.8 |  |
| Hindustan Construction Com (HCC) | epc | -75% / -60% / +19% | -47% / -25% / +20% | 18.9 / 19.1 / 25.3 | order inflow 0.9× revenue (the book is not being refilled); only 40% of 5 checked commitme |
| Hind Rectifiers Ltd (HIRECT) | capital_goods (capital_goods 85% · capital_goods 10% · capital_goods 5%) | -84% / -74% / -12% | -48% / -26% / +19% | 58.5 / 59.2 / 74.7 | order inflow 0.7× revenue (the book is not being refilled); margin -5.6 pts on a year ago |
| IDBI Bank Limited (IDBI) | lender | -32% / +5% / +24% | -31% / -1% / +58% | 6.2 / 8.6 / 13.4 |  |
| Indian Energy Exchange Lim (IEX) | financial_platform (financial_platform 80% · financial_platform 20%) | -10% / +9% / +111% | -17% / +19% / +90% | 13.9 / 18.2 / 27.1 |  |
| IFB Industries Limited (IFBIND) | consumer (consumer 80% · manufacturing 20%) | -30% / +26% / +149% | -15% / +41% / +125% | 18.6 / 23.3 / 29.5 | only 36% of 7 checked commitments kept |
| IIFL Capital Services Limi (IIFLCAPS) | financial_platform (financial_platform 85% · financial_platform 15%) | -24% / +7% / +79% | -25% / +7% / +71% | 11.8 / 14.9 / 21.8 |  |
| Ind-Swift Laboratories Lim (INDSWFTLAB) | pharma (pharma 50% · cdmo 50%) | -74% / -40% / -12% | -23% / +10% / +76% | 86.1 / 88.8 / 107.8 |  |
| Jain Resource Recycling Lt (JAINREC) | commodity (commodity 80% · commodity 20%) | -47% / +14% / +56% | -25% / +25% / +100% | 17.1 / 21.9 / 28.2 |  |
| Khadim India Ltd (KHADIM) | consumer | -84% / -71% / -35% | -58% / -40% / -4% | 39.7 / 40.7 / 53.1 | only 10% of 5 checked commitments kept; margin -3.0 pts on a year ago |
| KING FA Science and Techno (KINGFA) | manufacturing | -42% / +21% / +85% | -15% / +26% / +101% | 31.9 / 35.1 / 45.3 |  |
| Kirloskar Ferrous Industri (KIRLFER) | manufacturing (manufacturing 80% · manufacturing 20%) | -28% / +3% / +108% | -25% / +7% / +71% | 13.6 / 15.3 / 21.2 |  |
| Laxmi India Finance Ltd (LAXMIINDIA) | lender | -8% / +17% / +133% | -15% / +38% / +120% | 6.2 / 8.7 / 12.4 | only 58% of 6 checked commitments kept |
| Lux Industries Ltd (LUXIND) | consumer | -61% / -35% / +25% | -40% / -14% / +38% | 23.3 / 26.2 / 34.4 |  |
| Mahindra Logistics Ltd (MAHLOG) | services (services 75% · services 20% · services 5%) | -92% / -83% / -64% | -59% / -41% / -6% | 70.6 / 75.6 / 94.9 |  |
| Matrimony.Com Limited (MATRIMONY) | ip_platform (ip_platform 98% · services 2%) | -24% / +7% / +106% | -15% / +27% / +103% | 13.0 / 16.1 / 22.7 |  |
| Medi Assist Healthcare Ser (MEDIASSIST) | services (services 85% · ip_platform 15%) | -24% / +12% / +86% | -15% / +29% / +106% | 16.8 / 20.2 / 27.5 |  |
| Mahindra Holidays & Resort (MHRIL) | hospitality_media | -78% / -55% / -15% | -49% / -28% / +16% | 28.6 / 33.8 / 47.9 |  |
| MPS Ltd (MPSLTD) | ip_platform | -15% / +22% / +158% | -15% / +82% / +190% | 13.0 / 22.7 / 31.0 |  |
| Namo e-Waste Management Lt (NAMOEWASTE) | commodity (commodity 50% · commodity 45% · services 5%) | -32% / -11% / +40% | -32% / +13% / +80% | 14.2 / 14.4 / 16.3 |  |
| Nazara Technologies Ltd (NAZARA) | ip_platform (ip_platform 95% · hospitality_media 5%) | -91% / -85% / -84% | -90% / -86% / -78% | 47.3 / 51.6 / 71.4 |  |
| Network People Services Te (NPST) | ip_platform (ip_platform 80% · ip_platform 20%) | -40% / +28% / +71% | -15% / +30% / +107% | 40.0 / 47.3 / 62.5 |  |
| Panacea Biotec Limited (PANACEABIO) | pharma | -90% / -79% / -58% | -56% / -37% / +1% | 86.1 / 93.7 / 119.2 |  |
| Prakash Industries Ltd (PRAKASH) | commodity | -32% / +2% / +83% | -31% / +15% / +84% | 4.7 / 6.2 / 8.6 |  |
| Quality Power Electrical E (QPOWER) | capital_goods | -26% / +30% / +93% | -15% / +41% / +126% | 38.3 / 48.3 / 63.0 |  |
| Rain Industries Ltd (RAIN) | commodity (commodity 75% · commodity 15% · manufacturing 10%) | -50% / +12% / +50% | -39% / +2% / +62% | 11.7 / 14.6 / 18.8 |  |
| Raymond Lifestyle Limited (RAYMONDLSL) | consumer (consumer 75% · manufacturing 25%) | -88% / -79% / -54% | -57% / -38% / -1% | 52.3 / 58.4 / 76.2 |  |
| Ravindra Energy Limited (RELTD) | energy_materials (energy_materials 65% · manufacturing 35%) | -52% / -6% / +15% | -15% / +29% / +107% | 33.3 / 43.3 / 62.1 |  |
| Saakshi Medtech & Panels L (SAAKSHI) | manufacturing (manufacturing 70% · defence_niche 20% · manufacturing 10%) | -49% / +15% / +54% | -23% / +10% / +76% | 35.4 / 37.3 / 48.8 |  |
| Sakar Healthcare Limited (SAKAR) | pharma (pharma 100% · specialty_chem 0%) | -9% / +34% / +91% | -15% / +45% / +132% | 33.6 / 45.4 / 60.7 |  |
| Sarda Energy & Minerals Li (SARDAEN) | commodity | -60% / -17% / +10% | -51% / -19% / +30% | 9.2 / 12.5 / 17.9 |  |
| Satia Industries Limited (SATIA) | commodity (commodity 90% · energy_materials 10%) | -66% / -46% / +23% | -47% / -12% / +42% | 11.0 / 13.2 / 16.7 | margin -5.1 pts on a year ago |
| Shalby Limited (SHALBY) | healthcare_svc (healthcare_svc 90% · manufacturing 10%) | -38% / +6% / +38% | -22% / +12% / +79% | 27.6 / 30.5 / 41.3 |  |
| Sheel Biotech Limited (SHEEL) | epc | -31% / +28% / +125% | -15% / +36% / +118% | 11.0 / 13.3 / 16.7 |  |
| Siyaram Silk Mills Limited (SIYSIL) | consumer (consumer 90% · distribution 10%) | -30% / +9% / +134% | -15% / +48% / +136% | 9.2 / 12.1 / 16.1 |  |
| SMC Global Securities Limi (SMCGLOBAL) | financial_platform (financial_platform 70% · lender 30%) | -20% / +10% / +66% | -24% / +8% / +73% | 11.3 / 13.0 / 18.1 |  |
| SPML Infra Ltd (SPMLINFRA) | epc (epc 60% · epc 40%) | -14% / +30% / +191% | -15% / +61% / +157% | 8.5 / 11.7 / 14.6 |  |
| Steel Strips Wheels Limite (SSWL) | manufacturing (manufacturing 80% · manufacturing 20%) | -44% / +12% / +79% | -19% / +15% / +85% | 22.8 / 24.4 / 30.9 |  |
| Strides Pharma Science Ltd (STAR) | pharma | -22% / +7% / +119% | -17% / +19% / +90% | 16.2 / 18.8 / 26.3 | only 50% of 4 checked commitments kept |
| Stove Kraft Ltd (STOVEKRAFT) | consumer | -50% / +9% / +45% | -28% / +4% / +66% | 25.5 / 27.7 / 36.7 |  |
| Sunlite Recycling Industri (SUNLITE) | commodity (commodity 70% · commodity 30%) | -23% / +27% / +133% | -16% / +40% / +123% | 7.6 / 9.1 / 11.0 |  |
| Supriya Lifescience Ltd (SUPRIYA) | specialty_chem (specialty_chem 70% · cdmo 30%) | -26% / +23% / +126% | -15% / +54% / +146% | 29.8 / 41.4 / 54.4 | margin -6.2 pts on a year ago |
| TAC Infosec Limited (TAC) | ip_platform (ip_platform 80% · services 20%) | -14% / +11% / +126% | -15% / +35% / +116% | 13.0 / 17.8 / 25.3 | margin -11.1 pts on a year ago |
| Tata Elxsi Limited (TATAELXSI) | services | -47% / +6% / +31% | -37% / -10% / +43% | 21.9 / 26.2 / 37.2 |  |
| TBI Corn Ltd (TBI) | commodity (commodity 85% · consumer 15%) | -35% / +10% / +167% | -15% / +51% / +141% | 4.5 / 5.5 / 6.5 |  |
| TechD Cybersecurity Limite (TECHD) | ip_platform (ip_platform 50% · ip_platform 50%) | -5% / +48% / +231% | -15% / +98% / +216% | 13.8 / 24.2 / 31.2 |  |
| Vaibhav Global Ltd (VAIBHAVGBL) | consumer | -30% / +8% / +138% | -15% / +38% / +120% | 9.5 / 11.8 / 15.4 |  |
| Vikran Engineering Ltd (VIKRAN) | epc (epc 80% · epc 10% · energy_materials 10%) | -64% / -39% / +44% | -38% / -12% / +41% | 7.5 / 7.3 / 9.0 |  |
| Vivid Electromech Limited (VIVIDEL) | capital_goods | -18% / +28% / +184% | -15% / +98% / +217% | 11.9 / 20.9 / 27.1 |  |
| WPIL Ltd (WPIL) | capital_goods (capital_goods 95% · epc 5%) | -22% / +28% / +189% | -15% / +84% / +195% | 10.9 / 17.0 / 21.6 |  |
| West Coast Paper Mills Ltd (WSTCSTPAPR) | commodity | -42% / +9% / +67% | -34% / +10% / +76% | 9.3 / 11.9 / 15.9 |  |
| Yaap Digital Limited (YAAP) | services | -32% / +10% / +70% | -18% / +16% / +86% | 14.4 / 15.5 / 19.5 |  |
