"""Autoencoder implementation of AnomalyModel (scikit-learn, CPU).

A small neural network learns to rebuild a normal reading's features through a 2-value
bottleneck; a reading it rebuilds badly is unusual. Score = mean squared rebuild error on
standardised features. Same features, threshold, range checks and reasons as the Isolation
Forest, so the two can be compared with ai/evaluate.py and swapped with AI_MODEL.

scikit-learn's MLP runs on the CPU. A MindSpore version (GPU/Ascend, ModelArts) can replace it
later behind the same interface.
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

from .model import AnomalyModel, ScoreResult, training_meta

HIDDEN_LAYERS = (8, 2, 8)  # 4 features -> 8 -> 2 (bottleneck) -> 8 -> 4
MAX_ITER = 300
RANDOM_STATE = 42


class AutoencoderModel(AnomalyModel):
    name = "autoencoder"

    def __init__(self):
        self.net: MLPRegressor | None = None
        self.scaler: StandardScaler | None = None
        self.baselines: dict = {}
        self.meta: dict = {}

    def fit(self, df: pd.DataFrame, threshold_quantile: float = 0.995) -> dict:
        X, self.baselines = self.training_matrix(df, threshold_quantile)
        self.scaler = StandardScaler().fit(X)
        Z = self.scaler.transform(X)
        self.net = MLPRegressor(hidden_layer_sizes=HIDDEN_LAYERS, activation="tanh",
                                max_iter=MAX_ITER, early_stopping=True, random_state=RANDOM_STATE)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            self.net.fit(Z, Z)
        self.meta = training_meta(self.name, df, X, self.baselines, self._raw(X),
                                  threshold_quantile)
        self.meta.update({"hidden_layers": list(HIDDEN_LAYERS), "max_iter": MAX_ITER,
                          "iterations": int(self.net.n_iter_), "random_state": RANDOM_STATE})
        return self.meta

    def _raw(self, X: np.ndarray) -> np.ndarray:
        Z = self.scaler.transform(X)
        if hasattr(self.scaler, "var_"):
            Z = np.where(self.scaler.var_ == 0, 0.0, Z)
        return np.mean((self.net.predict(Z) - Z) ** 2, axis=1)

    def score(self, df: pd.DataFrame) -> ScoreResult:
        if self.net is None:
            raise RuntimeError("model is not trained")
        return self.score_with(df, self._raw)

    def save(self, directory: Path) -> None:
        if self.net is None or self.scaler is None:
            raise RuntimeError("model is not trained")
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        joblib.dump({"net": self.net, "scaler": self.scaler}, directory / "model.joblib")
        (directory / "baselines.json").write_text(json.dumps(self.baselines, indent=1), encoding="utf-8")
        (directory / "meta.json").write_text(json.dumps(self.meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> "AutoencoderModel":
        directory = Path(directory)
        m = cls()
        parts = joblib.load(directory / "model.joblib")
        m.net, m.scaler = parts["net"], parts["scaler"]
        m.baselines = json.loads((directory / "baselines.json").read_text(encoding="utf-8"))
        m.meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
        return m
