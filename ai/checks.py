"""Checks shared by every model: normal ranges, "far outside" flags and plain-word reasons.

A model scores how unusual a reading is; these checks catch what a model cannot rank well
(one feature far beyond anything seen in training, sustained low activity) and say which
features differ from normal. A description, never a diagnosis.
"""
from __future__ import annotations

import numpy as np

from . import features as F

# Normal range of each feature = training quantiles 0.1 % .. 99.9 %.
RANGE_QUANTILES = (0.001, 0.999)
# A model cannot score a value beyond the training range much higher than the training
# extremes, so one feature far outside (e.g. 900 m from the herd) could go unnoticed. A feature
# beyond the normal range by more than RANGE_MARGIN x the range width is flagged directly.
RANGE_MARGIN = 0.5
# Sustained low activity (an animal that stops moving) is the one change scored weakly: activity
# alone drops while temperature and heart rate stay normal. Activity below its normal range by
# more than INACTIVITY_MARGIN x the range width is flagged directly. The rolling median already
# needs several low readings, and the alert rule 3 flagged readings in a row.
# Chosen with ai/evaluate.py on simulated seeds 1-3, checked on seeds 4-8 (see ai/README.md).
INACTIVITY_MARGIN = 0.1
REASON_TEXT = {
    "dev_temp_c": "temperature", "dev_activity": "activity", "dev_heart_rate": "heart rate",
    "distance_to_herd_m": "distance to herd",
}


def normal_ranges(X: np.ndarray) -> dict:
    lo, hi = np.quantile(X, RANGE_QUANTILES, axis=0)
    return {f: [float(a), float(b)] for f, a, b in zip(F.FEATURES, lo, hi)}


def check_meta() -> dict:
    """Values stored in a model's meta.json, so a saved model keeps its own settings."""
    return {"range_margin": RANGE_MARGIN, "inactivity_margin": INACTIVITY_MARGIN}


def outside_range(X: np.ndarray, meta: dict, missing: np.ndarray | None = None) -> tuple[np.ndarray, list[list[str]]]:
    """Per row: is a feature far outside its normal range (or activity well below it), and which
    features are outside it, in words (e.g. "temperature high"). Missing signals and zero-width
    training ranges are ignored."""
    ranges = meta["ranges"]
    lo = np.array([ranges[f][0] for f in F.FEATURES], dtype=float)
    hi = np.array([ranges[f][1] for f in F.FEATURES], dtype=float)
    width = hi - lo
    has_spread = width > 0
    margin = meta.get("range_margin", RANGE_MARGIN) * width
    observed = np.ones_like(X, dtype=bool) if missing is None else ~np.asarray(missing, dtype=bool)
    far = (observed & has_spread & ((X < lo - margin) | (X > hi + margin))).any(axis=1)
    inactivity = meta.get("inactivity_margin")  # absent in models trained before it existed
    if inactivity is not None:
        j = F.FEATURES.index("dev_activity")
        if has_spread[j]:
            far |= observed[:, j] & (X[:, j] < lo[j] - inactivity * width[j])
    reasons = [
        [f"{REASON_TEXT[f]} {'high' if v > h else 'low'}"
         for f, v, l, h, obs, sp in zip(F.FEATURES, row, lo, hi, obs_row, has_spread)
         if obs and sp and (v > h or v < l)]
        for row, obs_row in zip(X, observed)
    ]
    return far, reasons
