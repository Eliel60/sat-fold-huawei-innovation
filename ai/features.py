"""Features for anomaly scoring (DATA_CONTRACT §4). Pure pandas/numpy, no Django.

Input: a DataFrame with one row per measurement and the columns of ``INPUT_COLUMNS``
(``animal`` is the animal's tag, ``ts`` an aware UTC timestamp). The same functions are used for
training and for live scoring, so a measurement gets the same features in both cases.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

SIGNALS = ("temp_c", "activity", "heart_rate")
INPUT_COLUMNS = ("animal", "ts", "lat", "lon", *SIGNALS)
FEATURES = ("dev_temp_c", "dev_activity", "dev_heart_rate", "distance_to_herd_m")

ROLLING_WINDOW = 3          # rolling median of the last 3 measurements (ignores one isolated peak)
MAD_TO_SIGMA = 1.4826       # makes the MAD comparable to a standard deviation
# Smallest MAD used, so an animal with an unusually flat history does not get huge deviations.
# Chosen from sensor resolution, not tuned: 0.05 degC, 0.03 log-units, 1 bpm.
MAD_FLOOR = {"temp_c": 0.05, "activity": 0.03, "heart_rate": 1.0}  # activity: log units
# Activity varies multiplicatively (twice as active, not +0.1 g): deviations are computed on
# log(activity + ACTIVITY_LOG_OFFSET). The offset keeps a lying-still animal (0 g) finite.
ACTIVITY_LOG_OFFSET = 0.01
MIN_BASELINE_ROWS = 50      # values needed for one animal, signal and day block
# Baselines are per block of the day (UTC hours 0-5, 6-11, 12-17, 18-23): cattle are more active
# by day, so "60 % less active at noon" must be compared with other noons, not with nights.
DAY_BLOCK_HOURS = 6
HERD_WINDOW = pd.Timedelta(minutes=15)  # an animal's position counts for the herd this long
EARTH_RADIUS_M = 6_371_000.0


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    missing = set(INPUT_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    out = df.copy()
    out["ts"] = pd.to_datetime(out["ts"], utc=True)
    for c in ("lat", "lon", *SIGNALS):
        out[c] = pd.to_numeric(out[c], errors="coerce").astype(float)
    out["animal"] = out["animal"].astype(str)
    return out.sort_values(["animal", "ts"], kind="stable")


def rolling_medians(df: pd.DataFrame) -> pd.DataFrame:
    """Per animal, median of the last ROLLING_WINDOW rows for each signal (missing values skipped).
    ``med_activity`` is on the log scale (see ACTIVITY_LOG_OFFSET)."""
    df = _prepare(df)
    df["_activity_log"] = np.log(df["activity"].clip(lower=0) + ACTIVITY_LOG_OFFSET)
    g = df.groupby("animal", sort=False)
    for s in SIGNALS:
        col = "_activity_log" if s == "activity" else s
        med = g[col].transform(lambda x: x.rolling(ROLLING_WINDOW, min_periods=1).median())
        df[f"med_{s}"] = med.where(df[col].notna())
    return df.drop(columns="_activity_log")


def day_block(ts: pd.Series) -> pd.Series:
    return (ts.dt.hour // DAY_BLOCK_HOURS).astype(str)


def compute_baselines(df: pd.DataFrame) -> dict:
    """Per animal, day block and signal: median and MAD over the training period (computed on
    the rolling medians). Shape: {animal: {block: {signal: {median, mad, n}}}}."""
    df = rolling_medians(df)
    df["block"] = day_block(df["ts"])
    baselines: dict = {}
    for (animal, block), rows in df.groupby(["animal", "block"]):
        b = {}
        for s in SIGNALS:
            v = rows[f"med_{s}"].dropna().to_numpy()
            if len(v) < MIN_BASELINE_ROWS:
                continue
            med = float(np.median(v))
            mad = float(np.median(np.abs(v - med)))
            b[s] = {"median": med, "mad": max(mad, MAD_FLOOR[s]), "n": int(len(v))}
        if b:
            baselines.setdefault(str(animal), {})[str(block)] = b
    return baselines


def _haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def _distance_to_herd_prepared(df: pd.DataFrame) -> pd.Series:
    orig_index = df.index
    work = df.reset_index(drop=True)
    pos = work.dropna(subset=["lat", "lon"])
    if pos.empty:
        return pd.Series(np.nan, index=orig_index)
    times = work[["ts"]].sort_values("ts", kind="stable")
    lat_cols, lon_cols = [], []
    for _animal, rows in pos.groupby("animal"):
        m = pd.merge_asof(
            times, rows[["ts", "lat", "lon"]].sort_values("ts", kind="stable"), on="ts",
            direction="backward", tolerance=HERD_WINDOW,
        )
        lat_cols.append(m["lat"].to_numpy())
        lon_cols.append(m["lon"].to_numpy())
    herd_lat = np.nanmedian(np.vstack(lat_cols), axis=0) if lat_cols else np.nan
    herd_lon = np.nanmedian(np.vstack(lon_cols), axis=0) if lon_cols else np.nan
    herd = pd.DataFrame({"herd_lat": herd_lat, "herd_lon": herd_lon}, index=times.index)
    joined = work.join(herd)
    d = _haversine_m(joined["lat"], joined["lon"], joined["herd_lat"], joined["herd_lon"])
    return pd.Series(d.to_numpy(), index=orig_index)


def distance_to_herd(df: pd.DataFrame) -> pd.Series:
    """Distance (m) from each row's position to the herd's median position at that time.

    The herd position at time t = median of every animal's latest position in (t - HERD_WINDOW, t].
    """
    return _distance_to_herd_prepared(_prepare(df))


def build_features(df: pd.DataFrame, baselines: dict) -> pd.DataFrame:
    """Features of every row. Columns: animal, ts, the FEATURES (NaN when a signal is missing),
    and ``has_baseline`` (False -> the row must not be scored)."""
    import warnings

    df = rolling_medians(df)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN herd slices -> NaN, expected
        df["distance_to_herd_m"] = _distance_to_herd_prepared(df)
    keys = list(zip(df["animal"], day_block(df["ts"])))
    df["has_baseline"] = [bool(baselines.get(a, {}).get(b)) for a, b in keys]
    for s in SIGNALS:
        ref = [baselines.get(a, {}).get(b, {}).get(s) for a, b in keys]
        med = np.array([r["median"] if r else math.nan for r in ref])
        mad = np.array([r["mad"] if r else math.nan for r in ref])
        df[f"dev_{s}"] = (df[f"med_{s}"].to_numpy() - med) / (MAD_TO_SIGMA * mad)
    return df[["animal", "ts", *FEATURES, "has_baseline"]]


def model_input(features: pd.DataFrame) -> np.ndarray:
    """Matrix given to the model. A missing signal counts as normal (deviation 0, distance 0)."""
    return features[list(FEATURES)].fillna(0.0).to_numpy(dtype=float)
