"""Fetch FRED series into committed snapshots in inputs/. Run by hand; run_all.py never fetches."""
import io
import sys
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
SERIES = {"CPIAUCSL": "cpi_monthly.csv", "SOFR": "sofr_daily.csv", "DFF": "dff_daily.csv"}


def fetch(series_id):
    r = requests.get(URL.format(series_id), timeout=120)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")  # FRED marks gaps with "." ; kept as blank, not repaired
    return df


def main():
    for sid in (sys.argv[1:] or SERIES):
        df = fetch(sid)
        df.to_csv(ROOT / "inputs" / SERIES[sid], index=False, lineterminator="\n")
        print(sid, len(df), df.date.iloc[0], df.date.iloc[-1], "missing", int(df.value.isna().sum()))


if __name__ == "__main__":
    main()
