"""Isolation Forest implementation of AnomalyModel (DATA_CONTRACT §5)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from . import features as F
from .model import AnomalyModel, ScoreResult

N_ESTIMATORS = 200
RANDOM_STATE = 42  # reproducible training
# Normal range of each feature = training quantiles 0.1 % .. 99.9 %.
RANGE_QUANTILES = (0.001, 0.999)
# Isolation Forest cannot score a value beyond the training range higher than the training
# extremes, so one feature far outside (e.g. 900 m from the herd) would go unnoticed. A feature
# beyond the normal range by more than RANGE_MARGIN x the range width is flagged directly.
RANGE_MARGIN = 0.5
REASON_TEXT = {
    "dev_temp_c": "temperature", "dev_activity": "activity", "dev_heart_rate": "heart rate",
    "distance_to_herd_m": "distance to herd",
}


class IsolationForestModel(AnomalyModel):
    name = "iforest"

    def __init__(self):
        self.forest: IsolationForest | None = None
        self.baselines: dict = {}
        self.meta: dict = {}

    @property
    def threshold(self) -> float:
        return float(self.meta["threshold"])

    @property
    def version(self) -> str:
        return str(self.meta["model_version"])

    def fit(self, df: pd.DataFrame, threshold_quantile: float = 0.995) -> dict:
        if not 0.5 < threshold_quantile < 1:
            raise ValueError("threshold_quantile must be between 0.5 and 1")
        self.baselines = F.compute_baselines(df)
        if not self.baselines:
            raise ValueError(
                f"no animal has {F.MIN_BASELINE_ROWS} measurements: not enough data to train"
            )
        feats = F.build_features(df, self.baselines)
        feats = feats[feats["has_baseline"]]
        X = F.model_input(feats)
        self.forest = IsolationForest(
            n_estimators=N_ESTIMATORS, contamination="auto", random_state=RANDOM_STATE
        ).fit(X)
        train_scores = -self.forest.score_samples(X)
        threshold = float(np.quantile(train_scores, threshold_quantile))
        lo, hi = np.quantile(X, RANGE_QUANTILES, axis=0)
        ranges = {f: [float(a), float(b)] for f, a, b in zip(F.FEATURES, lo, hi)}
        now = datetime.now(timezone.utc)
        ts = pd.to_datetime(df["ts"], utc=True)
        self.meta = {
            "model": self.name,
            "model_version": f"{self.name}-{now:%Y%m%dT%H%M%SZ}",
            "trained_at": now.isoformat(),
            "threshold": threshold,
            "threshold_quantile": threshold_quantile,
            "features": list(F.FEATURES),
            "rows": int(len(X)),
            "animals": len(self.baselines),
            "training_period": [ts.min().isoformat(), ts.max().isoformat()],
            "trained_on_simulated": bool(df["simulated"].any()) if "simulated" in df else None,
            "n_estimators": N_ESTIMATORS,
            "random_state": RANDOM_STATE,
            "rolling_window": F.ROLLING_WINDOW,
            "day_block_hours": F.DAY_BLOCK_HOURS,
            "ranges": ranges,
            "range_margin": RANGE_MARGIN,
        }
        return self.meta

    def score(self, df: pd.DataFrame) -> ScoreResult:
        if self.forest is None:
            raise RuntimeError("model is not trained")
        feats = F.build_features(df, self.baselines)
        skipped = feats.index[~feats["has_baseline"]]
        feats = feats[feats["has_baseline"]]
        if feats.empty:
            s, far, reasons = np.array([]), np.array([], dtype=bool), []
        else:
            X = F.model_input(feats)
            s = -self.forest.score_samples(X)
            far, reasons = self._outside_range(X)
        return ScoreResult(
            index=feats.index, score=s, is_anomaly=(s >= self.threshold) | far,
            features=feats[list(F.FEATURES)], threshold=self.threshold,
            model_version=self.version, skipped=skipped, reasons=reasons,
        )

    def _outside_range(self, X: np.ndarray) -> tuple[np.ndarray, list[list[str]]]:
        """Per row: is a feature far outside its normal range, and which features are outside it
        (as plain words, e.g. "temperature high") - a description, never a diagnosis."""
        ranges = self.meta["ranges"]
        lo = np.array([ranges[f][0] for f in F.FEATURES])
        hi = np.array([ranges[f][1] for f in F.FEATURES])
        margin = self.meta.get("range_margin", RANGE_MARGIN) * (hi - lo)
        far = ((X < lo - margin) | (X > hi + margin)).any(axis=1)
        reasons = []
        for row in X:
            r = [f"{REASON_TEXT[f]} {'high' if v > h else 'low'}"
                 for f, v, l, h in zip(F.FEATURES, row, lo, hi) if v > h or v < l]
            reasons.append(r)
        return far, reasons

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.forest, directory / "model.joblib")
        (directory / "baselines.json").write_text(json.dumps(self.baselines, indent=1))
        (directory / "meta.json").write_text(json.dumps(self.meta, indent=2))

    @classmethod
    def load(cls, directory: Path) -> "IsolationForestModel":
        directory = Path(directory)
        m = cls()
        m.forest = joblib.load(directory / "model.joblib")
        m.baselines = json.loads((directory / "baselines.json").read_text())
        m.meta = json.loads((directory / "meta.json").read_text())
        return m
