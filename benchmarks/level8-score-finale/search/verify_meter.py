"""Retry the 45 meter-saving controls from the same pre-Orochi checkpoint."""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import optimize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search-dir", type=Path, required=True)
    folder = parser.parse_args().search_dir.resolve()
    if not (folder / "w22.sta").is_file() or not (folder / "moves.lua").is_file():
        parser.error("Run optimize.py first; the stage 22 exit and moves.lua are required")
    os.environ["KOF_CAPTURE_COUNTS"] = "1"
    optimize.OUT = folder
    reference = json.loads((optimize.HERE.parent / "boss-meter-trials.json").read_text())
    with ThreadPoolExecutor(4) as ex:
        rows = list(
            ex.map(lambda row: optimize.trial(folder / "w22.sta", row["cfg"], 3100), reference)
        )
    if rows != reference:
        raise RuntimeError("Boss outcomes differ from the published 45 trials")
    print(f"PASS {len(rows)} boss trials, {sum(r['status'] == 'WIN' for r in rows)} wins")


if __name__ == "__main__":
    main()
