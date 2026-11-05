"""Heavy overnight items. Each writes results/overnight/<item>.json, tables and a figure. Never fetches data."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ITEMS = []


def main():
    for name, fn in ITEMS:
        print(f"overnight {name}")
        fn()


if __name__ == "__main__":
    main()
