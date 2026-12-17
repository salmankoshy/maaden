# Period check: spoken numbers

Every number in the presenter script (`slides/html/script_final.md`, copied to `docs/video_script.md`) was checked for a stated period. `python scripts/build_html_deck.py --check` lists, per section, the spoken numeric tokens that no slide of that section shows. Most are word forms of figures that the slide shows in digits ("ten thousand" = 10,000, "three times" = 3.0x, "half" = 50%, "one" = pass-through 1.00). Those are covered by `number_check.md`. The rows below are the numbers that are spoken but not on a slide, plus on-slide numbers whose spoken form needed a period.

| Section | Spoken | On slide? | Period as spoken | Source | Action |
|---|---|---|---|---|---|
| 2 | "In 2025, phosphate was more than half of segment earnings" | No | FY2025 | `inputs/segments.csv` lines 3, 10, 16: 9,683 of 17,599 = 55.0% (Q4/FY2025 release p.2) | Year added (your wording). Speaker note also gives Q2-26: 1,230 of 4,023 = 31% (lines 7, 13, 19) |
| 2 | "fertilizer prices have swung hard in the last five years" | No | none | no source row for "five years" | Changed to "in recent years" |
| 6 | "about 70 percent of the debt floated at the end of 2025" | Yes (70%, 31-Dec-25) | 31-Dec-25 | `metrics.floating_share` | Period kept after the time trim |
| 7 | "In the second quarter, Ma'aden's fertilizer output was 28 percent lower than a year earlier" | No | Q2-26 vs Q2-25 | `inputs/assumptions.csv` lines 106 and 108 (`dap_production_kmt`: 1,230 vs 1,705 kt = −27.9%; Q2-2026 release p.1); `inputs/disruption_events.csv` line 5 | Was "In 2026 ... fell by 28 percent", which reads as a full-year figure. Now quarter and year-on-year |
| 7 | "in that same quarter group earnings still rose" | No (no number) | Q2-26 | `docs/final_report.md`: group EBITDA +3% in Q2-26 | Was "in the real 2026 episode"; now the same quarter as the 28% |
| 8 | "If I start from October 2026 prices instead of 2025 averages" | Yes (25.1%) | Oct-2026 vs FY25 | `inputs/assumptions.csv` line 81 (`price_anchor_date` 2026-10-01); `passthrough.sensitivity.start_prices_2026.p0` | Month added; speaker note |
| 9 | "more than twice what Ma'aden actually spent in 2025, about 6.9 billion" | Yes (FY25 actual 6.9) | FY25 | `passthrough.named_capex...fy25_actual.capex` | No change |

Already dated, no change needed: 15.5 bn (2026 guidance), 16.2 bn (2025 EBITDA), 1.34x (end of 2025), 17.1 bn (flat 2025 level, first breach 2030), six quarters (Q1-25 to Q2-26 on the slide's source line), three events in 45 years (to 2026), 12.6 bn unfinished (in 2030). The remaining spoken figures are model outputs over the 2026-2030 horizon, and the slide labels state that horizon.
