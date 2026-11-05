"""Shared helpers for result files."""
import json
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def git_hash():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return "unknown"


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return "inf" if np.isinf(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


OVERNIGHT = ROOT / "results" / "overnight"


def save_item(name, data):
    """Write one overnight item's results; run_credit merges them into credit.json under 'overnight'."""
    OVERNIGHT.mkdir(parents=True, exist_ok=True)
    with open(OVERNIGHT / f"{name}.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(clean(data), indent=2, sort_keys=True) + "\n")


def load_items():
    if not OVERNIGHT.exists():
        return {}
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(OVERNIGHT.glob("*.json"))}
