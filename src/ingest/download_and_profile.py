"""Download and stage the 4 core Home Credit Default Risk CSVs into data/raw/."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import kagglehub

ROOT_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT_DIR / "data" / "raw"

REQUIRED_FILES = [
    "application_train.csv",
    "bureau.csv",
    "credit_card_balance.csv",
    "installments_payments.csv",
]


def missing_raw_files() -> list[str]:
    """Return required CSV filenames not yet present in data/raw/."""
    return [name for name in REQUIRED_FILES if not (RAW_DIR / name).exists()]


def stage_from_path(source_dir: Path) -> None:
    """Copy or extract required CSVs from a downloaded folder into data/raw/."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in REQUIRED_FILES:
        target = RAW_DIR / name
        if target.exists():
            continue
        matches = list(source_dir.rglob(name))
        if not matches:
            raise FileNotFoundError(f"Could not locate {name} under {source_dir}")
        shutil.copy2(matches[0], target)
        print(f"Staged {name} ({target.stat().st_size / (1024 ** 2):.1f} MB)")


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    missing = missing_raw_files()
    if not missing:
        print(f"All required raw CSVs already present in {RAW_DIR}")
        return 0

    print(f"Missing raw CSVs: {missing}")
    print("Attempting download from Kaggle competition 'home-credit-default-risk' via kagglehub...")
    try:
        downloaded_path = Path(kagglehub.competition_download("home-credit-default-risk"))
        print(f"Downloaded competition files to: {downloaded_path}")
        stage_from_path(downloaded_path)
    except Exception as exc:
        print("\n[BLOCKED] Could not automatically download 'home-credit-default-risk' from Kaggle.")
        print(f"Reason: {exc}\n")
        print("How to resolve (2 options):")
        print("  Option A (Kaggle API): Place your kaggle.json token in ~/.kaggle/kaggle.json")
        print("    (or set KAGGLE_USERNAME and KAGGLE_KEY env vars) AND accept the competition")
        print("    rules at https://www.kaggle.com/competitions/home-credit-default-risk/rules")
        print("  Option B (Manual Download): Download the competition ZIP from Kaggle and place")
        print(f"    these 4 CSVs in {RAW_DIR}:")
        for name in REQUIRED_FILES:
            print(f"      - {name}")
        return 1

    still_missing = missing_raw_files()
    if still_missing:
        print(f"[ERROR] Still missing files after staging: {still_missing}")
        return 1

    print("Milestone 1 dataset staging complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
