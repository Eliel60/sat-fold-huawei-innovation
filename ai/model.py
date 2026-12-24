"""AnomalyModel interface shared by every model (Isolation Forest now, autoencoder later)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd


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
    reasons: list = field(default_factory=list)  # per scored row: e.g. ["temp_c high"]


class AnomalyModel(ABC):
    name: str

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
