"""Shared helpers for result files."""
import json
import os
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


OUT_ENV = "MAADEN_OUT_DIR"
REPO_RESULTS = ROOT / "results"


def out_root():
    """Where outputs are written. Default results/; tests point MAADEN_OUT_DIR at a temp dir."""
    return Path(os.environ.get(OUT_ENV, REPO_RESULTS))


def set_out_dir_from_argv(argv):
    """Handle --out-dir PATH before scripts import modules that read out_root()."""
    if "--out-dir" in argv:
        os.environ[OUT_ENV] = str(Path(argv[argv.index("--out-dir") + 1]).resolve())


def _overnight_dir():
    """Overnight cache: the output dir's copy if it has one, else the committed results/overnight (read only)."""
    own = out_root() / "overnight"
    return own if own.exists() else REPO_RESULTS / "overnight"


def save_item(name, data):
    """Write one overnight item's results; run_credit merges them into credit.json under 'overnight'."""
    d = out_root() / "overnight"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / f"{name}.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(clean(data), indent=2, sort_keys=True) + "\n")


def load_items():
    d = _overnight_dir()
    if not d.exists():
        return {}
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))}
