"""AnomalyModel interface shared by every model (Isolation Forest, autoencoder).

A model only has to turn the feature matrix into raw scores (higher = more unusual); the
features, threshold, range checks and reasons are the same for every model.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import checks
from . import features as F


@dataclass
class ScoreResult:
    """Scores of the rows that could be scored (``index`` = their index in the input)."""

    index: pd.Index
    score: np.ndarray          # higher = more anomalous
    is_anomaly: np.ndarray     # score >= threshold, or a feature far outside the training range
    features: pd.DataFrame     # feature values of the scored rows
    threshold: float
    model_version: str
    skipped: pd.Index = field(default_factory=lambda: pd.Index([]))  # no baseline -> not scored
    reasons: list = field(default_factory=list)  # per scored row: e.g. ["temperature high"]


def training_meta(name: str, df: pd.DataFrame, X: np.ndarray, baselines: dict,
                  train_scores: np.ndarray, threshold_quantile: float) -> dict:
    now = datetime.now(timezone.utc)
    ts = pd.to_datetime(df["ts"], utc=True)
    return {
        "model": name,
        "model_version": f"{name}-{now:%Y%m%dT%H%M%SZ}",
        "trained_at": now.isoformat(),
        "threshold": float(np.quantile(train_scores, threshold_quantile)),
        "threshold_quantile": threshold_quantile,
        "features": list(F.FEATURES),
        "rows": int(len(X)),
        "animals": len(baselines),
        "training_period": [ts.min().isoformat(), ts.max().isoformat()],
        "trained_on_simulated": bool(df["simulated"].any()) if "simulated" in df else None,
        "rolling_window": F.ROLLING_WINDOW,
        "day_block_hours": F.DAY_BLOCK_HOURS,
        "ranges": checks.normal_ranges(X),
        **checks.check_meta(),
    }


class AnomalyModel(ABC):
    name: str
    meta: dict
    baselines: dict

    @property
    def threshold(self) -> float:
        return float(self.meta["threshold"])

    @property
    def version(self) -> str:
        return str(self.meta["model_version"])

    @staticmethod
    def training_matrix(df: pd.DataFrame, threshold_quantile: float) -> tuple[np.ndarray, dict]:
        """Baselines and feature matrix of the training rows (rows with a baseline only)."""
        if not 0.5 < threshold_quantile < 1:
            raise ValueError("threshold_quantile must be between 0.5 and 1")
        baselines = F.compute_baselines(df)
        if not baselines:
            raise ValueError(
                f"no animal has {F.MIN_BASELINE_ROWS} measurements: not enough data to train"
            )
        feats = F.build_features(df, baselines)
        return F.model_input(feats[feats["has_baseline"]]), baselines

    def score_with(self, df: pd.DataFrame, raw_scores) -> ScoreResult:
        feats = F.build_features(df, self.baselines)
        skipped = feats.index[~feats["has_baseline"]]
        feats = feats[feats["has_baseline"]]
        if feats.empty:
            s, far, reasons = np.array([]), np.array([], dtype=bool), []
        else:
            raw = feats[list(F.FEATURES)].to_numpy(dtype=float)
            missing = np.isnan(raw)
            X = np.where(missing, 0.0, raw)
            s = raw_scores(X)
            far, reasons = checks.outside_range(X, self.meta, missing=missing)
        return ScoreResult(
            index=feats.index, score=s, is_anomaly=(s >= self.threshold) | far,
            features=feats[list(F.FEATURES)], threshold=self.threshold,
            model_version=self.version, skipped=skipped, reasons=reasons,
        )

    @abstractmethod
    def fit(self, df: pd.DataFrame, threshold_quantile: float) -> dict:
        """Train on raw measurements (columns of ai.features.INPUT_COLUMNS). Returns metadata."""

    @abstractmethod
    def score(self, df: pd.DataFrame) -> ScoreResult:
        """Score raw measurements. Context rows (earlier measurements) may be included."""

    @abstractmethod
    def save(self, directory: Path) -> None: ...

    @classmethod
    @abstractmethod
    def load(cls, directory: Path) -> "AnomalyModel": ...
