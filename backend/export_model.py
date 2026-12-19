"""Export safe non-pickle LightGBM booster + JSON metadata from champion_bundle.pkl.

Run whenever the model is retrained:
    python backend/export_model.py
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.train_and_calibrate import REASON_LABELS

BUNDLE_PATH = ROOT_DIR / "data" / "processed" / "champion_bundle.pkl"
OUT_DIR = Path(__file__).resolve().parent / "model"


def main() -> None:
    if not BUNDLE_PATH.exists():
        raise FileNotFoundError(f"Missing bundle: {BUNDLE_PATH}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(BUNDLE_PATH, "rb") as f:
        bundle = pickle.load(f)

    lgb_model = bundle["lgb_model"]
    cal_kind, cal_model = bundle["lgb_calibrator"]
    if cal_kind != "platt":
        raise ValueError(f"Expected Platt calibrator for JSON export, got {cal_kind!r}")

    model_txt_path = OUT_DIR / "model.txt"
    lgb_model.booster_.save_model(str(model_txt_path))

    metadata = {
        "model_type": "lightgbm_binary",
        "calibrator": {
            "kind": "platt",
            "coef": float(cal_model.coef_[0][0]),
            "intercept": float(cal_model.intercept_[0]),
        },
        "lgb_features": list(bundle["lgb_features"]),
        "cat_categories": {k: list(v) for k, v in bundle["cat_categories"].items()},
        "reason_labels": dict(REASON_LABELS),
    }

    meta_path = OUT_DIR / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print(f"Saved {model_txt_path} ({model_txt_path.stat().st_size / 1024:.1f} KB)")
    print(f"Saved {meta_path} ({meta_path.stat().st_size / 1024:.1f} KB)")
    print(f"Features: {len(metadata['lgb_features'])}, Categories: {len(metadata['cat_categories'])}, Labels: {len(metadata['reason_labels'])}")


if __name__ == "__main__":
    main()
