# How to run

These steps rebuild every result, table, figure, the Excel model and the slide deck from the committed inputs. Nothing is downloaded. Each step gives the Windows command (PowerShell or Git Bash) and the macOS or Linux command; the only differences are `python3` for creating the environment and `.venv/bin/python` instead of `.venv/Scripts/python`.

## 1. Get the code and a Python environment

Python 3.11 or newer is needed (the results were produced with Python 3.13.2). If plain `python` is older (check with `python --version`), create the environment with a newer one, for example `py -3.13 -m venv .venv` on Windows.

Windows:

```
git clone https://github.com/salmankoshy/maaden.git
cd maaden
git switch final
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

macOS or Linux:

```
git clone https://github.com/salmankoshy/maaden.git
cd maaden
git switch final
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 2. Run the tests

Windows:

```
.venv/Scripts/python -m pytest -q
```

macOS or Linux:

```
.venv/bin/python -m pytest -q
```

All tests should pass in about four minutes. Tests write to a temporary folder, not to `results/`.

## 3. Rebuild the results

Windows:

```
.venv/Scripts/python scripts/run_all.py
```

macOS or Linux:

```
.venv/bin/python scripts/run_all.py
```

This runs the deterministic credit model, the Tier 2 Monte Carlo grid at pass-through 0.5, 0.75 and 1.0, the sensitivities, and merges the cached overnight items from `results/overnight/` into `results/credit.json`. It also writes `results/tables/`, `results/figures/` and `results/maaden_credit_model.xlsx`. Seed 42 is fixed, so a rerun gives the same numbers.

To recompute the heavy overnight items (Q2 to Q13, including two 1,000,000-path runs and the Q12 policy search at four pass-through cases) as well:

```
.venv/Scripts/python scripts/run_all.py --full     # Windows
.venv/bin/python scripts/run_all.py --full         # macOS or Linux
```

This takes much longer than the plain run. To write everything somewhere other than `results/`, add `--out-dir PATH`.

## 4. Rebuild the documents and the deck

Windows:

```
.venv/Scripts/python scripts/build_readme.py
.venv/Scripts/python scripts/build_draft_report.py
.venv/Scripts/python scripts/build_final_docs.py
.venv/Scripts/python scripts/build_interview_qa.py
.venv/Scripts/python scripts/build_slides.py
```

macOS or Linux:

```
.venv/bin/python scripts/build_readme.py
.venv/bin/python scripts/build_draft_report.py
.venv/bin/python scripts/build_final_docs.py
.venv/bin/python scripts/build_interview_qa.py
.venv/bin/python scripts/build_slides.py
```

These read `results/credit.json` and `inputs/assumptions.csv` and write `README.md`, the generated documents in `docs/` and `slides/presentation.pptx`. The submitted report, `docs/final_report.md`, is written by hand; its numbers come from `docs/final_report_generated.md`, which carries each number's `credit.json` key.

## 5. Rebuild the report PDF

`scripts/build_report_pdf.py` turns `docs/final_report.md` into `docs/final_report.html` and prints it to `docs/final_report.pdf` with a headless Chromium-family browser. It needs the `markdown` package (`pip install markdown`, or pass `--pylib DIR` pointing at a folder that has it). Windows uses Microsoft Edge at its default path; elsewhere pass the browser with `--browser`.

```
.venv/Scripts/python scripts/build_report_pdf.py
.venv/bin/python scripts/build_report_pdf.py --browser "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"   # macOS
.venv/bin/python scripts/build_report_pdf.py --browser "$(command -v chromium || command -v google-chrome)"               # Linux
```

## Where things are

| Path | What it holds |
|---|---|
| `inputs/assumptions.csv` | Every input, with source, page and retrieval date |
| `inputs/*.csv` | Committed data snapshots (Pink Sheet prices, CPI, SOFR, disruption events) |
| `source/README.md` | Public download link, retrieval date and SHA-256 for each filing the inputs were read from; the PDFs themselves are not committed |
| `src/` | Model code (no financial numbers are typed in the code) |
| `scripts/` | Entry points (`run_all.py`) and document builders |
| `results/credit.json` | Every published number |
| `docs/decisions.md` | Each modeling choice with a plain-language reason |

## Tested

On 2026-12-07 I followed these steps on a fresh clone of `final` at commit 9959ccb in a temporary folder, with a new Python 3.13.2 venv: 212 tests passed, and `run_all.py` plus the five document builders reproduced every committed file byte for byte, except the `git_hash` field in `results/credit.json` and `results/results.json` and the matching line in `README.md`. The clone came from the local repository because `final` is not pushed yet, so the `git clone` URL works only after the branch is on GitHub.
