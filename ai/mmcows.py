"""Adapter for the public MmCows dataset (real dairy cows): turns its sensor files into the
project's measurement table (``features.INPUT_COLUMNS``), one row per cow every 10 minutes.

MmCows: H. Vu, O. Prabhune, U. Raskar, D. Panditharatne, H. Chung, C. Choi, Y. Kim,
"MmCows: A Multimodal Dataset for Dairy Cattle Monitoring", NeurIPS 2024 Datasets and
Benchmarks. https://huggingface.co/datasets/neis-lab/mmcows - licence CC BY-NC-SA 4.0
(non-commercial, credit the authors). The data is NOT stored in this repository.

What is used (folder ``sensor_data`` of ``sensor_data.zip``, see ai/README.md):
- ``main_data/cbt/Cnn.csv``  core body temperature (vaginal logger), every 60 s -> ``temp_c``
- ``main_data/uwb/Tnn/*.csv`` 3D neck position in the pen (cm), every 15 s -> ``lat``/``lon``
  and ``activity`` = metres walked in the 10 minutes (the collar has no accelerometer value here)
- heart rate: not in the dataset -> ``heart_rate`` empty.
Cow ``Cnn`` wears neck tag ``Tnn`` (n = 01..10; T13/T14 are fixed reference tags, not cows).

Mapping notes: positions are pen coordinates, placed around an arbitrary origin so that
distances in metres are right (only relative positions matter for distance to herd). The
timestamps are Unix time (UTC).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

STEP = "10min"
COWS = tuple(f"{i:02d}" for i in range(1, 11))
ORIGIN = (40.42, -86.92)          # arbitrary origin for the pen coordinates
METERS_PER_DEG_LAT = 111_320.0
POSITION_SMOOTHING = "1min"       # median position per minute, so UWB jitter is not counted as walking
MAX_STEP_M = 5.0                  # a jump > 5 m within one minute is a UWB glitch, not a walk


def _read(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["timestamp"], unit="s", utc=True)
    return df.drop(columns=["timestamp"]).set_index("ts").sort_index()


def temperature(root: Path, cow: str) -> pd.Series:
    """Median core body temperature per 10 minutes (degC)."""
    df = _read(Path(root) / "main_data" / "cbt" / f"C{cow}.csv")
    t = df["temperature_C"].where(df["temperature_C"].between(30, 45))
    return t.resample(STEP, label="right", closed="right").median()


def positions(root: Path, cow: str) -> pd.DataFrame:
    """Neck position per minute (median, metres, x/y in the pen plane)."""
    files = sorted((Path(root) / "main_data" / "uwb" / f"T{cow}").glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"no UWB files for T{cow} under {root}")
    df = pd.concat(_read(f) for f in files)
    xy = df[["coord_x_cm", "coord_y_cm"]] / 100.0
    xy.columns = ["x", "y"]
    return xy.resample(POSITION_SMOOTHING).median()


def walked(xy: pd.DataFrame) -> pd.Series:
    """Metres walked per 10 minutes, from the per-minute positions (glitches dropped)."""
    step = np.hypot(xy["x"].diff(), xy["y"].diff())
    step = step.where(step <= MAX_STEP_M)
    counted = step.resample(STEP, label="right", closed="right").count()
    total = step.resample(STEP, label="right", closed="right").sum(min_count=1)
    return total.where(counted >= 5)  # at least half of the minutes seen


def to_latlon(x: pd.Series, y: pd.Series) -> tuple[pd.Series, pd.Series]:
    lat = ORIGIN[0] + y / METERS_PER_DEG_LAT
    lon = ORIGIN[1] + x / (METERS_PER_DEG_LAT * math.cos(math.radians(ORIGIN[0])))
    return lat, lon


def load(root: str | Path, cows=COWS) -> pd.DataFrame:
    """The measurement table of the listed cows (``animal`` = "C01" ...), sorted by time."""
    root = Path(root)
    if (root / "sensor_data").is_dir():
        root = root / "sensor_data"
    frames = []
    for cow in cows:
        temp = temperature(root, cow)
        xy = positions(root, cow)
        pos = xy.resample(STEP, label="right", closed="right").median()
        act = walked(xy)
        df = pd.concat({"temp_c": temp, "x": pos["x"], "y": pos["y"], "activity": act}, axis=1)
        df["lat"], df["lon"] = to_latlon(df["x"], df["y"])
        df["animal"] = f"C{cow}"
        df["heart_rate"] = np.nan
        df = df.dropna(subset=["temp_c", "activity", "lat"], how="all")
        frames.append(df.reset_index(names="ts"))
    out = pd.concat(frames, ignore_index=True)
    out["simulated"] = False
    return out[["animal", "ts", "lat", "lon", "temp_c", "activity", "heart_rate", "simulated"]] \
        .sort_values(["ts", "animal"], kind="stable").reset_index(drop=True)
