"""Isolation Forest implementation of AnomalyModel (DATA_CONTRACT §5)."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .model import AnomalyModel, ScoreResult, training_meta

N_ESTIMATORS = 200
RANDOM_STATE = 42  # reproducible training


class IsolationForestModel(AnomalyModel):
    name = "iforest"

    def __init__(self):
        self.forest: IsolationForest | None = None
        self.baselines: dict = {}
        self.meta: dict = {}

    def fit(self, df: pd.DataFrame, threshold_quantile: float = 0.995) -> dict:
        X, self.baselines = self.training_matrix(df, threshold_quantile)
        self.forest = IsolationForest(
            n_estimators=N_ESTIMATORS, contamination="auto", random_state=RANDOM_STATE
        ).fit(X)
        self.meta = training_meta(self.name, df, X, self.baselines, self._raw(X),
                                  threshold_quantile)
        self.meta.update({"n_estimators": N_ESTIMATORS, "random_state": RANDOM_STATE})
        return self.meta

    def _raw(self, X: np.ndarray) -> np.ndarray:
        return -self.forest.score_samples(X)

    def score(self, df: pd.DataFrame) -> ScoreResult:
        if self.forest is None:
            raise RuntimeError("model is not trained")
        return self.score_with(df, self._raw)

    def save(self, directory: Path) -> None:
        if self.forest is None:
            raise RuntimeError("model is not trained")
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.forest, directory / "model.joblib")
        (directory / "baselines.json").write_text(json.dumps(self.baselines, indent=1), encoding="utf-8")
        (directory / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> "IsolationForestModel":
        directory = Path(directory)
        m = cls()
        m.forest = joblib.load(directory / "model.joblib")
        m.baselines = json.loads((directory / "baselines.json").read_text(encoding="utf-8"))
        m.meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
        return m
