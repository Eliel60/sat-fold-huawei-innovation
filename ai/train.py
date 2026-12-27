"""Train a model from a CSV of measurements (standalone; the backend uses `train_model`).

    python -m ai.train --csv data.csv --out models

CSV columns: animal, ts, lat, lon, temp_c, activity, heart_rate[, simulated].
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from .registry import new_model, save_as_latest


def train(df: pd.DataFrame, model_dir: Path, model_name: str = "iforest",
          threshold_quantile: float = 0.995):
    model = new_model(model_name)
    model.fit(df, threshold_quantile=threshold_quantile)
    path = save_as_latest(model, model_dir)
    return model, path


def main() -> None:
    ap = argparse.ArgumentParser(description="Train an anomaly model from a CSV.")
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=Path("models"))
    ap.add_argument("--model", default="iforest")
    ap.add_argument("--quantile", type=float, default=0.995)
    args = ap.parse_args()
    df = pd.read_csv(args.csv, dtype={"animal": str})
    model, path = train(df, args.out, args.model, args.quantile)
    print(json.dumps(model.meta, indent=2))
    print(f"saved to {path}")


if __name__ == "__main__":
    main()
