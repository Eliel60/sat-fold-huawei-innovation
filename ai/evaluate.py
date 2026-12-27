"""Measure a model on SIMULATED illness episodes (no Django).

    python -m ai.evaluate                     # iforest, seeds 1 2 3
    python -m ai.evaluate --model autoencoder --seeds 1 2 3 4 5 --json report.json

For each seed:
1. the simulator generates a fictional herd and 14 days of normal history (10-minute steps);
2. the model is trained on that history, exactly as `train_model` does;
3. the simulator continues for TEST_DAYS, and injects episodes on chosen animals:
   fever, inactivity, isolation (each EPISODE_TICKS long) and single-reading spikes;
4. every test reading is scored and the alert rule (ALERT_CONSECUTIVE anomalies in a row)
   is replayed per animal.

Results (all on simulated data, so they show how the method behaves on the simulator's
illnesses, NOT how it performs on real animals):
- detection rate and delay per illness type;
- false alerts per animal-day on normal data, and alerts caused by single spikes
  (expected: none).
"""
from __future__ import annotations

import argparse
import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from simulator.generator import HerdGenerator
from simulator.herd import generate_herd

from .registry import new_model

STEP = timedelta(minutes=10)
TICKS_PER_DAY = 144
HISTORY_DAYS = 14
TEST_DAYS = 4
EPISODE_TICKS = 36          # 6 hours of illness
GRACE_TICKS = 6             # an alert up to 1 h after the episode still counts as a detection
MERGE_GAP_TICKS = 36        # anomalies within 6 h of an open alert belong to that alert
SPIKES_PER_ANIMAL = 3
EPISODE_TYPES = ("fever", "inactivity", "isolation")
ANIMALS_PER_TYPE = 5
HERD_SIZE = 20
FARM = (46.0, 2.0)
CONSECUTIVE = 3


@dataclass
class Episode:
    tag: str
    kind: str
    start: int   # test tick index
    end: int     # exclusive

    def window(self):
        return self.start, self.end + (0 if self.kind == "spike" else GRACE_TICKS)


@dataclass
class SeedResult:
    seed: int
    threshold: float
    detections: dict = field(default_factory=dict)   # kind -> list of delays in ticks (None = missed)
    false_alerts: int = 0
    spike_alerts: int = 0
    normal_animal_days: float = 0.0
    normal_row_anomaly_rate: float = 0.0


def _schedule(animals) -> list[Episode]:
    """Each illness on its own animal, start times spread over the four day blocks."""
    tags = [a["tag"] for a in animals]
    episodes, k = [], 0
    for i, kind in enumerate(EPISODE_TYPES):
        for j in range(ANIMALS_PER_TYPE):
            start = 36 + j * 100 + i * 20
            episodes.append(Episode(tags[k], kind, start, start + EPISODE_TICKS))
            k += 1
    for tag in tags[k:]:
        for s in range(SPIKES_PER_ANIMAL):
            start = 60 + s * 170 + k * 7
            episodes.append(Episode(tag, "spike", start, start + 1))
        k += 1
    return episodes


def _frame(ticks, device_to_tag) -> pd.DataFrame:
    rows = [m for tick in ticks for m in tick]
    df = pd.DataFrame(rows)
    df["animal"] = df["device_id"].map(device_to_tag)
    return df[["animal", "ts", "lat", "lon", "temp_c", "activity", "heart_rate", "simulated"]]


def _alerts(flags: list[bool], n: int = CONSECUTIVE) -> list[int]:
    """Replay the alert rule on one animal's anomaly flags. Returns the tick of each alert."""
    alerts, run = [], 0
    open_until = -1
    for t, flag in enumerate(flags):
        if not flag:
            run = 0
            continue
        run += 1
        if t <= open_until:            # absorbed by the open alert
            open_until = t + MERGE_GAP_TICKS
            continue
        if run >= n:
            alerts.append(t)
            open_until = t + MERGE_GAP_TICKS
    return alerts


def run_seed(seed: int, model_name: str = "iforest", quantile: float = 0.995) -> SeedResult:
    animals = generate_herd(HERD_SIZE, seed)
    device_to_tag = {a["device_id"]: a["tag"] for a in animals}
    gen = HerdGenerator(animals, *FARM, seed=seed)
    end = datetime(2026, 1, 15, tzinfo=timezone.utc)
    history = list(gen.history(end, days=HISTORY_DAYS, step=STEP))
    model = new_model(model_name)
    model.fit(_frame(history, device_to_tag), threshold_quantile=quantile)

    episodes = _schedule(animals)
    test_ticks = []
    for t in range(TEST_DAYS * TICKS_PER_DAY):
        active = {e.tag: e.kind for e in episodes if e.start <= t < e.end}
        test_ticks.append(gen.tick(end + STEP * (t + 1), active))
    context = history[-6:]  # previous readings for the rolling median and the herd position
    df = _frame(context + test_ticks, device_to_tag).reset_index(drop=True)
    n_context = sum(len(t) for t in context)
    result = model.score(df)

    flags = pd.Series(False, index=df.index)
    flags.loc[result.index] = result.is_anomaly
    test = df.iloc[n_context:].copy()
    test["flag"] = flags.iloc[n_context:].to_numpy()
    test["tick"] = np.repeat(np.arange(len(test_ticks)), HERD_SIZE)

    res = SeedResult(seed=seed, threshold=model.threshold,
                     detections={k: [] for k in EPISODE_TYPES})
    by_tag = {e.tag: [] for e in episodes}
    for e in episodes:
        by_tag[e.tag].append(e)
    normal_rows = normal_flags = 0
    for tag, rows in test.groupby("animal"):
        rows = rows.sort_values("tick")
        alert_ticks = _alerts(rows["flag"].tolist())
        eps = by_tag.get(tag, [])
        windows = [e.window() for e in eps]
        in_episode = np.zeros(len(rows), dtype=bool)
        for a, b in windows:
            in_episode[a:b] = True
        normal_rows += int((~in_episode).sum())
        normal_flags += int(rows["flag"].to_numpy()[~in_episode].sum())
        for e in eps:
            if e.kind == "spike":
                continue
            a, b = e.window()
            hits = [t for t in alert_ticks if a <= t < b]
            res.detections[e.kind].append(hits[0] - e.start if hits else None)
        for t in alert_ticks:
            covering = [e for e in eps if e.window()[0] <= t < e.window()[1]]
            if not covering:
                res.false_alerts += 1
            elif all(e.kind == "spike" for e in covering):
                res.spike_alerts += 1
    res.normal_animal_days = normal_rows / TICKS_PER_DAY
    res.normal_row_anomaly_rate = normal_flags / max(normal_rows, 1)
    return res


def summarize(results: list[SeedResult], model_name: str) -> dict:
    per_type = {}
    for kind in EPISODE_TYPES:
        delays = [d for r in results for d in r.detections[kind]]
        found = [d for d in delays if d is not None]
        per_type[kind] = {
            "episodes": len(delays),
            "detected": len(found),
            "detection_rate": round(len(found) / len(delays), 3) if delays else None,
            "median_delay_min": (statistics.median(found) * STEP.total_seconds() / 60) if found else None,
        }
    days = sum(r.normal_animal_days for r in results)
    false_alerts = sum(r.false_alerts for r in results)
    return {
        "simulated": True,
        "note": "Simulated illnesses from the project's simulator; not a measure of real-world performance.",
        "model": model_name,
        "seeds": [r.seed for r in results],
        "setup": {"herd": HERD_SIZE, "history_days": HISTORY_DAYS, "test_days": TEST_DAYS,
                  "step_min": STEP.total_seconds() / 60, "episode_hours": EPISODE_TICKS / 6,
                  "consecutive": CONSECUTIVE},
        "per_type": per_type,
        "false_alerts": false_alerts,
        "normal_animal_days": round(days, 1),
        "false_alerts_per_100_animal_days": round(100 * false_alerts / days, 2) if days else None,
        "spike_alerts": sum(r.spike_alerts for r in results),
        "normal_reading_anomaly_rate": round(
            statistics.mean(r.normal_row_anomaly_rate for r in results), 4),
        "thresholds": [round(r.threshold, 4) for r in results],
    }


def to_markdown(s: dict) -> str:
    lines = [f"Model `{s['model']}`, seeds {s['seeds']} - SIMULATED data", "",
             "| Simulated illness | Detected | Median delay |", "|---|---|---|"]
    for kind, v in s["per_type"].items():
        delay = f"{v['median_delay_min']:.0f} min" if v["median_delay_min"] is not None else "-"
        lines.append(f"| {kind} | {v['detected']}/{v['episodes']} | {delay} |")
    lines += ["", f"- False alerts on normal data: {s['false_alerts']} in {s['normal_animal_days']} "
              f"animal-days ({s['false_alerts_per_100_animal_days']} per 100 animal-days)",
              f"- Alerts caused by a single spike: {s['spike_alerts']} (expected 0)",
              f"- Normal readings flagged anomalous: {100 * s['normal_reading_anomaly_rate']:.2f} %"]
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Evaluate a model on simulated illnesses.")
    ap.add_argument("--model", default="iforest")
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--quantile", type=float, default=0.995)
    ap.add_argument("--json", help="also write the summary to this JSON file")
    args = ap.parse_args(argv)
    results = []
    for seed in args.seeds:
        print(f"seed {seed} ...", flush=True)
        results.append(run_seed(seed, args.model, args.quantile))
    summary = summarize(results, args.model)
    print(to_markdown(summary))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2)


if __name__ == "__main__":
    main()
