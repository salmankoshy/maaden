# Source documents (not committed)

The filings behind `inputs/assumptions.csv` are not redistributed in this repository. To check a page citation, download the document from its public link, confirm the SHA-256 below (`sha256sum <file>` or `Get-FileHash <file> -Algorithm SHA256`), save it here under the local name, and open the page given in the `page` column of `assumptions.csv`. Page numbers there are PDF page numbers, with the printed folio in brackets where they differ.

Dates are the retrieval dates recorded in `assumptions.csv` (`date_retrieved`). A link can change after retrieval; the hash identifies the exact file the inputs were read from.

## Filings in this folder (read by the inputs)

| Local name | Document | Public download link | Retrieved | SHA-256 |
|---|---|---|---|---|
| `integrated_report_2025.pdf` | Ma'aden Integrated Report 2025, including the audited FY2025 consolidated financial statements | https://axvpvthrjz64.compat.objectstorage.me-jeddah-1.oraclecloud.com/maaden-website-assets/reports/annual-reports/maaden-ar-updated-ver---mar-26-eng-ver_compressed.pdf | 2026-11-04 | `dae44e050e70e412049516a4caea688f9ff0cd918cab44b393ee86ecaf4b02a6` |
| `maaden-q2-2026-report.pdf` | Ma'aden condensed consolidated interim financial statements, six months to 30 June 2026 (unaudited) | https://axvpvthrjz64.compat.objectstorage.me-jeddah-1.oraclecloud.com/maaden-website-assets/reports/results-centre/2026/fr-maaden-q2-2026-en.pdf (Ma'aden investor relations, Financial Information, Results, 2026, 2nd Quarter Results, "Financial Statement"; link found 2026-12-07, download not yet hashed against the SHA-256 here) | 2026-11-30 | `6ae1825e71a2e262a3599aefb1ee449269c960f3eed87ccf0a22bd7b6d21e444` |
| `rel_q1_26_usd.pdf` | Ma'aden Q1 2026 results release (USD), 3 May 2026 | https://argaamplus.s3.amazonaws.com/6e91c5b9-6fb9-4f78-af76-f1906da46a9f.pdf | 2026-11-04 | `5b6caf5fe0e83a2dcb422aab85ca53288365bc6c4bdeca22e6ddc91186231655` |
| `rel_q2_26_sar.pdf` | Ma'aden Q2 2026 results release (SAR), 9 Aug 2026 | https://argaamplus.s3.amazonaws.com/bf5ee0d7-61f5-4e96-adf0-a40cfc1f6e94.pdf. Ma'aden's own Q2 2026 page, https://www.maaden.com/investor-relations?category=financial-information&innerCategory=results (2026, 2nd Quarter Results), also lists the earnings presentation, https://axvpvthrjz64.compat.objectstorage.me-jeddah-1.oraclecloud.com/maaden-website-assets/reports/results-centre/2026/maaden-q2-2026-results-presentation-vf.pdf | 2026-11-04 | `f84cdfc960a341b167e8090dc827430bc2fec1defa8495d24035fd091f4ff476` |
| `maaden-annual-report-2025.pdf` | A second copy of the 2025 annual report downloaded earlier; no input cites it | Same document family as the first row | 2026-10-24 (file date) | `d76aaa7c371da4a0c3a23edbfb0663339590bfa959e1c8396350bf27dcc6767e` |

## Cited but not in this folder

These releases returned HTTP 403 to the download script (decisions, "Input notes"), so the rows that cite them were entered from the documents read in a browser. Download them from the links to check.

| Document | Public download link | Retrieved |
|---|---|---|
| Ma'aden Q4/FY2025 results release (SAR), 5 Mar 2026 | https://www.saudiexchange.sa/Resources/fsPdf/31073_370_2026-03-05_15-41-48_en.pdf | 2026-11-04 |
| Ma'aden Q3 2025 earnings release (SAR), 6 Nov 2025 | https://www.saudiexchange.sa/Resources/fsPdf/28113_370_2025-11-06_09-21-45_en.pdf | 2026-11-04 |
| Arab News, SAMA statement on the riyal peg, 4 May 2020 | https://www.arabnews.com/node/1669476 | 2026-11-13 |
| Argaam, Moody's affirms Ma'aden's Baa1 rating, 6 Feb 2025 | https://www.argaam.com/en/article/articledetail/id/1787958 | 2026-11-13 |

## Extraction files (not filings)

`maaden_extracted_inputs.csv` (SHA-256 `3db1d6eb3829ae6a19e75700e10859b555e7a357114318f64d380bfd780ec325`) and `maaden_extracted_inputs_add1.csv` (SHA-256 `2ce01c8297a7096c145a42c937dddf6be1bede96066310e6b6726d06f7845d55`) are my hand extractions from the filings above. `scripts/ingest_extracted.py` and `scripts/ingest_add1.py` read them into `inputs/assumptions.csv`, which is committed and holds every value with its source and page, so the extraction files are not needed to run the model.

Market data (World Bank Pink Sheet, FRED CPI and SOFR) are committed snapshots in `inputs/`; their sources are in the `source` column of `assumptions.csv` and in `scripts/fetch_pink_sheet.py` and `scripts/fetch_fred.py`.
