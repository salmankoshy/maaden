# Input verification against `source/` (Dec 1 run, item 1)

Checked 2026-11-30 against the PDFs in `source/`. "Page" is the page of the PDF file, not the printed folio. "IR" = `source/integrated_report_2025.pdf` (the audited FY25 consolidated financial statements are inside it).

Method:
- Text pages were read with `pdftotext -raw`. The `-layout` mode misplaces the columns of the two-column Note 35.11 table, so values were taken from raw mode, where each label and its two values are on one line.
- IR pages 128-131 (the primary statements) have no text layer. They are vector glyphs, not scanned images, which is why text extraction returns only the page header. They were rendered to PNG with PyMuPDF (installed in a scratch directory, not in the project) and read directly. The same pages are also image-only in `maaden-annual-report-2025.pdf` (pages 13-18).

## Checklist items

| Input (key, period) | Value in csv | Value in PDF | File, page | Quoted line | Match |
|---|---|---|---|---|---|
| `debt_ccy_usd_m`, pif | 1,422.15 | 1,422,152,147 USD | IR p.183, Note 35.11 | "PIF (USD) 1,422,152,147 1,499,784,554" | yes |
| `debt_ccy_usd_m`, gosi | 994.37 | 994,374,733 | IR p.183 | "GOSI (USD) 994,374,733 1,278,351,067" | yes |
| `debt_ccy_usd_m`, fi_commercial | 159.09 | 159,091,591 | IR p.183 | "Financial institutions - commercial (USD) 159,091,591 214,048,296" | yes |
| `debt_ccy_usd_m`, murabaha | 3,244.77 | 3,244,771,977 | IR p.183 | "Murabaha (SAR) 3,244,771,977 3,563,916,435" | yes |
| `debt_ccy_usd_m`, sidf | 1,061.33 | 1,061,333,333 | IR p.183 | "SIDF (SAR) 1,061,333,333 1,216,000,000" | yes |
| `debt_ccy_usd_m`, sukuk | 1,510.31 | 1,510,305,135 | IR p.183 | "Sukuk (SAR) 1,510,305,135 933,333,333" | yes (value). The label says "(SAR)", see note A |
| `debt_ccy_usd_m`, murabaha_wc | 253.33 | 253,333,333 | IR p.183 | "Murabaha working capital (SAR) 253,333,333 553,333,333" | yes |
| `debt_ccy_usd_m`, wakala | 28.99 | 28,993,067 | IR p.183 | "Wakala (SAR) 28,993,067 413,195,190" | yes |
| `debt_ccy_usd_m`, total | 8,674.36 | 8,674,355,316 | IR p.183 | "Total 8,674,355,316 9,671,962,208" | yes |
| `debt_ccy_currency`, sukuk | USD | label "(SAR)"; Note 35.6(b): USD | IR p.183, Note 35.6(b) | "aggregate face value of USD 1.5 billion, equivalent to SAR 5,664 million" | kept as USD (note A) |
| `sukuk_fixed_principal`, 31-Dec-25 | 5,663.64 | 5,663,644,257 | IR p.181, Note 35 | "Sukuk 35.6 5,663,644,257 (23,781,293) 5,639,862,964 ..." | yes |
| `fixed_rate_borrowings`, 31-Dec-25 | 9,643.64 | 9,643,644,257 | IR p.192, Note 46.1.2 | "Fixed interest rate borrowings 9,643,644,257 4,560,000,000" | yes |
| `variable_rate_borrowings`, 31-Dec-25 | 22,885.19 | 22,885,188,178 | IR p.192 | "6 months or less 22,885,188,178 31,709,858,280" | yes |
| `fixed_rate_borrowings`, 31-Dec-24 | 4,560.00 | 4,560,000,000 | IR p.192 | same line | yes |
| `variable_rate_borrowings`, 31-Dec-24 | 31,709.86 | 31,709,858,280 | IR p.192 | same line | yes |
| `debt_principal_total`, 31-Dec-25 | 32,528.83 | 32,528,832,435 | IR p.192 (also p.181, p.183) | "Total 35 32,528,832,435 36,269,858,280" | yes |
| `interest_rate_swaps_held` | none | none | IR p.192 | "As of 31 December 2025, no interest rate swaps contracts were held." | yes |
| `rate_sens_100bp_filing`, 31-Dec-25 / 31-Dec-24 | 333.83 / 480.81 | (333,830,896) / (480,811,812) | IR p.192 | "- increase by 100 basis points (333,830,896) (480,811,812)" | yes |
| `commodity_sens_10pct`, dap | 345.03 | 345,025,329 | IR p.192, Note 46.1.3 | "Increase of 10% in USD per ton 345,025,329 316,017,447" (under "phosphate prices") | yes |
| `commodity_sens_10pct`, aluminum | 1,006.14 | 1,006,143,905 | IR p.192 | "Increase of 10% in USD per ton 1,006,143,905 768,690,176" (under "aluminum LME prices") | yes |
| `commodity_sens_10pct`, gold | 628.62 | 628,624,683 | IR p.192 | "Increase of 10% in USD per oz 628,624,683 445,679,522" | yes |
| `profit_before_zakat_tax_severance`, FY25 | 10,030.11 | 10,030,111,809 | IR p.128 (rendered) | "Profit before zakat, income tax and severance fees 10,030,111,809 4,686,806,653" | yes |
| `income_tax_credit`, FY25 | 129.14 | 129,138,478 | IR p.128 (rendered) | "Income tax 22, 42 129,138,478 115,709,626" | yes |
| `zakat_expense`, FY25 | 373.24 | (373,242,718) | IR p.128 (rendered) | "Zakat expense 42 (373,242,718) (503,042,854)" | yes |
| `severance_fees`, FY25 | 1,258.03 | (1,258,027,213) | IR p.128 (rendered) | "Severance fees 22, 43 (1,258,027,213) (165,581,161)" | yes |
| `finance_cost`, FY25 | 2,172.48 | (2,172,477,983) | IR p.128 (rendered) | "Finance cost 13 (2,172,477,983) (2,548,613,137)" | yes |
| `finance_income`, FY25 | 636.01 | 636,012,592 | IR p.128 (rendered) | "Finance income 12 636,012,592 797,972,012" | yes |
| `da_mine_properties`, FY25 | 965.22 | 965,224,177 | IR p.131 (rendered) | "Depreciation of mine properties 16 965,224,177 784,120,434" | yes |
| `da_ppe`, FY25 | 3,161.59 | 3,161,592,857 | IR p.131 (rendered) | "Depreciation of property, plant and equipment 17 3,161,592,857 3,306,930,554" | yes |
| `da_rou`, FY25 | 341.30 | 341,301,048 | IR p.131 (rendered) | "Depreciation of right-of-use assets 18 341,301,048 374,067,804" | yes |
| `da_intangibles`, FY25 | 30.07 | 30,067,309 | IR p.131 (rendered) | "Amortization of intangible assets 20 30,067,309 38,108,383" | yes |
| `capex_mine_properties`, FY25 | 775.07 | (775,067,592) | IR p.131 (rendered), investing activities | "Additions to mine properties 16 (775,067,592) (834,060,338)" | yes |
| `capex_ppe`, FY25 | 595.72 | (595,718,077) | IR p.131 (rendered) | "Additions to property, plant and equipment 17 (595,718,077) (528,039,443)" | yes |
| `capex_cwip`, FY25 | 5,527.44 | (5,527,435,329) | IR p.131 (rendered) | "Additions to capital work-in-progress 19 (5,527,435,329) (2,950,262,176)" | yes |
| `capex_intangibles`, FY25 | 9.66 | (9,655,423) | IR p.131 (rendered) | "Additions to intangible assets 20 (9,655,423) (7,613,399)" | yes |
| `capex_total_fy25` (derived) | 6,907.88 | 6,907,876,421 (sum of the four lines) | IR p.131 | arithmetic | yes |
| `jv_investment_fy25`, FY25 | 3,666.49 | (3,666,488,741) | IR p.131 (rendered) | "Investment in joint ventures and an associate 21 (3,666,488,741) (4,972,500,000)" | yes |
| `dividends_to_nci_fy25`, FY25 | 716.25 | (716,250,000) | IR p.131 (rendered) | "Dividend paid to non-controlling interest 34 (716,250,000) (315,000,000)" | yes |
| `dividends_to_shareholders_fy25`, FY25 | 0 | no such line | IR p.131 (rendered) | financing activities list no dividend to parent shareholders | yes |
| `capex_guidance_2026`, FY26 | 15,500 | not in `source/`; Q1-26 release: about USD 4.2bn = 15,750 | `rel_q1_26_usd.pdf` p.3 | "Maaden's full-year CAPEX guidance for 2026 remains unchanged at approximately $4.2 billion, of which $3.4 billion is allocated to growth projects." | **no, cannot be confirmed** (note B) |

## Notes

**A. Sukuk currency label (Note 35.11).** The PDF does label the row "Sukuk (SAR)". The classification as USD stands, for three reasons:
- Note 35.6(b) on the same page says the group issued USD 1.5bn of international sukuk in February 2025 and redeemed the SAR 3,500m SAIBOR sukuk.
- The FY25 value, USD 1,510.3m, is the USD 1.5bn issue plus accrued items.
- The FY24 value, USD 933.33m, equals SAR 3,500m / 3.75 exactly.

The "(SAR)" label therefore looks carried over from the 2024 layout. No csv change.

**B. Capex guidance.** The csv row cites the Q4/FY25 release (5 Mar 2026), which is not in `source/`. The only in-repo source gives "approximately $4.2 billion" (15,750 at the peg). 15,500 / 3.75 = USD 4.13bn, which would usually be rounded to "$4.1 billion", so the two figures are slightly inconsistent. The growth note in the csv says 12,600; the Q1-26 release gives USD 3.4bn = 12,750.

Decision 57 is the conservative option: keep 15,500 as the base marker, so every existing number reproduces. The csv note now records the gap, and a new sourced row `capex_guidance_2026_usd` = 4,200 USD m is added. Item 4 reports 15,750 as a named case beside 15,500.

**C. Pages 128 and 131.** These citations were correct. The audit took them for the wrong pages because the pages have no text layer, while the same numbers appear as text in the notes on p.150-188. Each row's note now records that the page was rendered and verified on 2026-11-30.

## Csv changes from item 1

- Note appended to the 17 p.128 / p.131 rows: verified by rendering, with the exact printed figure.
- `capex_guidance_2026`: note appended (unverifiable from `source/`; Q1-26 figure; growth 12,750 not 12,600). The value is unchanged.
- New row `capex_guidance_2026_usd` = 4,200 USD m (Q1-26 release p.3).
- No value in the csv was wrong.

# Note 46.1.3 phosphate basis (Dec 1 run, item 2)

Searched for 30 minutes (the cap): the Integrated Report (FS notes and strategic report), the H1-26 interim report and both results releases. **No document in `source/` states the price or volume basis of the phosphate sensitivity.** What the numbers do show:

**1. The note is a revenue sensitivity with costs held constant, not a cost pass-through estimate.**
- The note says the analysis "is based on the assumption that phosphate, aluminum and gold prices move 10% with all other variables held constant" (IR p.192).
- Gold is exactly 10% of gold revenue in both years: 628,624,683 = 10% x 6,286,246,834 and 445,679,522 = 10% x 4,456,795,222 (revenue from Note 6.3, IR p.153).
- So the company multiplies 10% by a revenue base and holds costs fixed. On whatever base it covers, the note's own pass-through is 1. A low ratio to segment revenue means the base is smaller than segment revenue; it does not mean costs absorb the move.

**2. Phosphate's base is about a sixth of phosphate revenue, and it matches no disclosed line.** The implied base is the sensitivity x 10: 3,450.25 (FY25) and 3,160.17 (FY24) SAR m. Each candidate below, tested for both years, fails:

| Candidate base | FY25 | FY24 | Sensitivity / (10% x base), FY25 / FY24 | Source |
|---|---|---|---|---|
| Phosphate segment revenue | 20,772.57 | 17,766.06 | 0.166 / 0.178 | IR p.153 Note 6.3 |
| "Ammonia phosphate fertilizer and ammonia" | 20,339.51 | 17,225.37 | 0.170 / 0.183 | IR p.153 |
| Fertilizer sale of goods (ex transport) | 19,598.24 | 16,378.66 | 0.176 / 0.193 | IR p.154 Note 7 |
| DAP sales volume x realized price x 3.75 | 6,749 kmt x 695 = 17,590 | 6,233 x 583 = 13,627 | 0.196 / 0.232 | IR p.18 (CFO review) |
| Ammonia sales volume x realized price x 3.75 | 1,598 x 364 = 2,181 | 1,811 x 383 = 2,601 | 1.58 / 1.21 | IR p.18 |
| Sales of MPC + MWSPC through SABIC (marketing agreement) | 4,272.40 | 3,353.07 | 0.81 / 0.94 | IR p.190 Note 44.1 |
| Phosphate trade receivables | 2,425.39 | 3,228.77 | 1.42 / 0.98 | IR p.192 |

Aluminium is not a single line either: 1,006.14 is 0.916 of segment revenue in FY25 but 0.764 in FY24.

**3. Context points to provisional pricing, which the note does not confirm.**
- The sensitivity sits under the heading "Commodity price risk". That heading opens with "The Group makes sale of certain gold, by-products, phosphate and aluminum products on a provisional pricing basis" (p.192).
- The same note says "The Group policy is to manage these risks through the use of contract-base prices with customers".
- Provisional sales settle "30 to 180 days after the delivery ... based on the quoted market price stipulated in the contract" (accounting policy, IR p.137).
- Phosphate revenue carries a provisional-price movement of 40.01 against 19,598.24 of sale of goods (p.154). Some phosphate sales are therefore provisionally priced, but not all.
- Gold bullion is all priced at market, which fits the gold base being 100% of revenue.

The most plausible reading, unconfirmed: the phosphate figure covers only the share of phosphate sales priced off a quoted market price, about 17%. The rest is on contract-base prices.

**What this means for the model.**
- The filing-calibrated case's 0.17 for phosphate measures how much phosphate revenue the note covers. It does not measure how much of a sustained DAP move reaches EBITDA over five years.
- Contract prices for fertilizer reset with the market over months, not years, so over the 2026-2030 horizon most phosphate revenue would follow DAP whatever the note's basis.
- Reading 0.17 as cost pass-through therefore probably understates DAP exposure. The filing-calibrated case should be presented as a lower bound on phosphate exposure, not as evidence of low pass-through.
- One input-cost fact bears on true pass-through: purchases of raw material supplies from Saudi Aramco rose from 2,193.94 (FY24) to 4,050.55 (FY25) (IR p.190, Note 44.1). Feedstock costs are large and move, but the filings give no split by commodity.
- Base case unchanged, as instructed. To settle the question, ask Ma'aden investor relations what volume and price the phosphate line in Note 46.1.3 uses.
