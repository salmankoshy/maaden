# How to run

These steps rebuild every result, table, figure, the Excel model and the slide deck from the committed inputs. Nothing is downloaded. Commands are for Windows PowerShell or Git Bash; on macOS or Linux replace `.venv/Scripts/python` with `.venv/bin/python`.

## 1. Get the code and a Python environment

Python 3.11 or newer is needed (the results were produced with Python 3.13.2). If plain `python` is older (check with `python --version`), create the environment with a newer one, for example `py -3.13 -m venv .venv` on Windows.

```
git clone https://github.com/salmankoshy/maaden.git
cd maaden
git switch final
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

## 2. Run the tests

```
.venv/Scripts/python -m pytest -q
```

All tests should pass in about four minutes. Tests write to a temporary folder, not to `results/`.

## 3. Rebuild the results

```
.venv/Scripts/python scripts/run_all.py
```

This runs the deterministic credit model, the Tier 2 Monte Carlo grid at pass-through 0.5, 0.75 and 1.0, the sensitivities, and merges the cached overnight items from `results/overnight/` into `results/credit.json`. It also writes `results/tables/`, `results/figures/` and `results/maaden_credit_model.xlsx`. Seed 42 is fixed, so a rerun gives the same numbers.

To recompute the heavy overnight items (Q2 to Q13, including two 1,000,000-path runs and the Q12 policy search at four pass-through cases) as well:

```
.venv/Scripts/python scripts/run_all.py --full
```

This takes much longer than the plain run. To write everything somewhere other than `results/`, add `--out-dir PATH`.

## 4. Rebuild the documents and the deck

```
.venv/Scripts/python scripts/build_readme.py
.venv/Scripts/python scripts/build_draft_report.py
.venv/Scripts/python scripts/build_final_docs.py
.venv/Scripts/python scripts/build_interview_qa.py
.venv/Scripts/python scripts/build_slides.py
```

These read `results/credit.json` and `inputs/assumptions.csv` and write `README.md`, the generated documents in `docs/` and `slides/presentation.pptx`. The submitted report, `docs/final_report.md`, is written by hand; its numbers come from `docs/final_report_generated.md`, which carries each number's `credit.json` key.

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
