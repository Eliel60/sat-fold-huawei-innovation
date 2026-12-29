"""Measure a model on REAL cows: the public MmCows dataset (10 dairy cows, 14 days, see
ai/mmcows.py for the data and its licence).

    python -m ai.evaluate_mmcows --data C:\\path\\to\\mmcows
    python -m ai.evaluate_mmcows --data ... --model autoencoder --json report.json

1. The model is trained on the first TRAIN_DAYS days, exactly as `train_model` does.
2. False alerts: the rest of the recording is scored unchanged and the alert rule
   (3 anomalies in a row) is replayed. The 10 cows had no illness recorded in that period
   (health records: pregnancy checks only), so every alert there counts as a false alert.
3. Detection: illnesses are ADDED to the real readings of one cow at a time, with the same
   shapes as the simulator (ai/evaluate.py): fever (+1.5 degC and 40 % less activity), mild
   fever (+1.0 degC only) and inactivity (60 % less activity), each EPISODE_TICKS long, several
   times per cow at different hours. The detection results are therefore "real data with
   added illnesses", not real illnesses.
Isolation is not tested: the cows live in one pen of about 12 x 11 m, so walking away from
the herd cannot happen in this data.
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter

import numpy as np
import pandas as pd

from . import mmcows
from .evaluate import CONSECUTIVE, EPISODE_TICKS, GRACE_TICKS, _alerts
from .registry import new_model

TRAIN_DAYS = 7
TICKS_PER_DAY = 144
CONTEXT_TICKS = 6
RAMP_TICKS = 3                    # as the simulator
EPISODE_STARTS = range(30, 10_000, 150)  # every 25 h: each episode starts at another hour
KINDS = {
    "fever": {"temp": 1.5, "activity": 0.4},
    "mild_fever": {"temp": 1.0, "activity": 0.0},
    "inactivity": {"temp": 0.0, "activity": 0.6},
}


def split(df: pd.DataFrame):
    start = df["ts"].min()
    cut = start + pd.Timedelta(days=TRAIN_DAYS)
    train = df[df["ts"] < cut]
    context_from = cut - pd.Timedelta(minutes=10 * CONTEXT_TICKS)
    test = df[df["ts"] >= context_from].reset_index(drop=True)
    return train, test, cut


def add_illness(test: pd.DataFrame, cow: str, kind: str, cut) -> tuple[pd.DataFrame, list[tuple]]:
    """Copy of `test` with episodes of `kind` added on `cow`. Returns (frame, [(start_ts, end_ts)])."""
    df = test.copy()
    p = KINDS[kind]
    times = sorted(df.loc[(df["animal"] == cow) & (df["ts"] >= cut), "ts"].unique())
    episodes = []
    for s in EPISODE_STARTS:
        if s + EPISODE_TICKS + GRACE_TICKS >= len(times):
            break
        span = times[s:s + EPISODE_TICKS]
        for i, t in enumerate(span):
            k = min(1.0, (i + 1) / RAMP_TICKS)
            row = (df["animal"] == cow) & (df["ts"] == t)
            df.loc[row, "temp_c"] += k * p["temp"]
            df.loc[row, "activity"] *= 1 - k * p["activity"]
        episodes.append((span[0], times[s + EPISODE_TICKS + GRACE_TICKS - 1], s))
    return df, episodes


def _flags(model, df: pd.DataFrame) -> pd.DataFrame:
    res = model.score(df)
    out = df[["animal", "ts"]].copy()
    out["flag"] = False
    out.loc[res.index, "flag"] = res.is_anomaly
    out["reasons"] = [[] for _ in range(len(out))]
    for i, r in zip(res.index, res.reasons):
        out.at[i, "reasons"] = r
    return out


def run(data_dir, model_name="iforest", quantile=0.995, kinds=tuple(KINDS)) -> dict:
    df = mmcows.load(data_dir)
    train, test, cut = split(df)
    model = new_model(model_name)
    model.fit(train, threshold_quantile=quantile)

    # 1. real data, unchanged -> false alerts
    base = _flags(model, test)
    base = base[base["ts"] >= cut]
    false_alerts, reasons, cow_days = [], Counter(), 0.0
    for cow, rows in base.groupby("animal"):
        rows = rows.sort_values("ts")
        cow_days += len(rows) / TICKS_PER_DAY
        for t in _alerts(rows["flag"].tolist(), CONSECUTIVE):
            r = rows.iloc[t]
            false_alerts.append({"cow": cow, "ts": r["ts"].isoformat()})
            reasons.update(r["reasons"] or ["(score only)"])

    # 2. added illnesses -> detection rate and delay
    per_kind = {}
    for kind in kinds:
        delays = []
        for cow in sorted(test["animal"].unique()):
            sick, episodes = add_illness(test, cow, kind, cut)
            flags = _flags(model, sick)
            rows = flags[(flags["animal"] == cow) & (flags["ts"] >= cut)].sort_values("ts")
            times = rows["ts"].tolist()
            alert_times = [times[t] for t in _alerts(rows["flag"].tolist(), CONSECUTIVE)]
            for start, last, _s in episodes:
                hits = [t for t in alert_times if start <= t <= last]
                delays.append((hits[0] - start).total_seconds() / 60 if hits else None)
        found = [d for d in delays if d is not None]
        per_kind[kind] = {
            "episodes": len(delays), "detected": len(found),
            "detection_rate": round(len(found) / len(delays), 3) if delays else None,
            "median_delay_min": statistics.median(found) if found else None,
        }

    return {
        "data": "MmCows (real dairy cows, 2023); illnesses ADDED to real readings for detection",
        "model": model_name,
        "setup": {"cows": int(df["animal"].nunique()), "train_days": TRAIN_DAYS,
                  "test_cow_days": round(cow_days, 1), "step_min": 10,
                  "episode_hours": EPISODE_TICKS / 6, "consecutive": CONSECUTIVE,
                  "threshold_quantile": quantile},
        "false_alerts": len(false_alerts),
        "false_alerts_per_100_cow_days": round(100 * len(false_alerts) / cow_days, 2),
        "normal_reading_anomaly_rate": round(float(base["flag"].mean()), 4),
        "false_alert_reasons": dict(reasons.most_common()),
        "false_alert_list": false_alerts,
        "per_kind": per_kind,
        "threshold": round(model.threshold, 4),
    }


def to_markdown(s: dict) -> str:
    lines = [f"Model `{s['model']}` on MmCows ({s['setup']['cows']} real cows, "
             f"{s['setup']['test_cow_days']} test cow-days)", "",
             "| Added illness (on real readings) | Detected | Median delay |", "|---|---|---|"]
    for kind, v in s["per_kind"].items():
        delay = f"{v['median_delay_min']:.0f} min" if v["median_delay_min"] is not None else "-"
        lines.append(f"| {kind} | {v['detected']}/{v['episodes']} | {delay} |")
    lines += ["", f"- False alerts on real, unchanged data: {s['false_alerts']} "
              f"({s['false_alerts_per_100_cow_days']} per 100 cow-days)",
              f"- Real readings flagged anomalous: {100 * s['normal_reading_anomaly_rate']:.2f} %",
              f"- Reasons given in the false alerts: {s['false_alert_reasons']}"]
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Evaluate a model on the real MmCows cows.")
    ap.add_argument("--data", required=True, help="folder that contains sensor_data/ (or is it)")
    ap.add_argument("--model", default="iforest")
    ap.add_argument("--quantile", type=float, default=0.995)
    ap.add_argument("--json", help="also write the summary to this JSON file")
    args = ap.parse_args(argv)
    summary = run(args.data, args.model, args.quantile)
    print(to_markdown(summary))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2)


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings("ignore", category=RuntimeWarning)
    main()
