# ai/ — features, training, scoring

> Status (2026-12-27): **implemented** — features, Isolation Forest (default), autoencoder
> (scikit-learn), shared range and inactivity checks, model registry, training CLI, evaluation
> on simulated illnesses, tests. A MindSpore autoencoder for ModelArts is Phase 5.

Pure Python package `ai` (pandas, numpy, scikit-learn, joblib). It does **not** import Django:
the backend passes it pandas DataFrames, which keeps it testable alone and reusable on ModelArts.

The model detects measurements that differ from an animal's own normal behaviour. **It never
makes a diagnosis.**

## Layout

```
ai/
  features.py      rolling median (3), per-animal and per-day-block baseline (median, MAD),
                   robust deviations, distance to herd — DATA_CONTRACT §4
  model.py         AnomalyModel interface (fit, score, save, load), ScoreResult, shared
                   training metadata and scoring
  checks.py        normal ranges, "far outside" and sustained-inactivity checks, reasons
  iforest.py       Isolation Forest (default) — DATA_CONTRACT §5
  autoencoder.py   autoencoder: scikit-learn neural network 4 → 8 → 2 → 8 → 4, CPU
  registry.py      <model_dir>/<model_version>/ and the LATEST pointer
  train.py         train from a CSV (standalone; the backend uses `train_model`)
  evaluate.py      detection and false alerts on simulated illnesses
  tests/           24 tests on simulated data (behaviour tests run on both models)
```

Input columns: `animal` (tag), `ts`, `lat`, `lon`, `temp_c`, `activity`, `heart_rate`
(+ `simulated`). Context rows (an animal's previous readings, the herd's positions) can be
passed with the rows to score; the backend does this.

## Model artifact

`AI_MODEL_DIR\<model_version>\` contains `model.joblib`, `baselines.json`
(`{animal: {day_block: {signal: {median, mad, n}}}}`) and `meta.json` (`model_version`,
`threshold`, `threshold_quantile`, feature list, normal `ranges`, training period, number of
rows, `trained_on_simulated`). `AI_MODEL_DIR\LATEST` names the current version; it is replaced
atomically, so a running server switches to a new model at its next measurement. Local folder
in Phase 1; OBS in Phase 3.

## Threshold and range check

- `threshold` = quantile `AI_THRESHOLD_QUANTILE` (default 0.995) of the training scores. A
  starting default, not a tuned value.
- An Isolation Forest cannot rank a value beyond the training range above the training extremes,
  so one feature far out on its own (900 m from the herd) would be missed. A reading with a
  feature beyond its normal range (training quantiles 0.1 %–99.9 %) by more than 0.5 × the
  range width is also flagged.
- **Sustained inactivity**: an animal that only stops moving was the weakest case (activity
  drops, everything else normal). Activity below its normal range by more than 0.1 × the range
  width is also flagged (`INACTIVITY_MARGIN`); the rolling median and the 3-in-a-row alert
  rule still filter short rests. Chosen on simulated seeds 1–3, checked on seeds 4–8 (below).
  Models trained before this check keep working without it until retrained.
- `reasons` lists the features outside their normal range in words ("temperature high").

## Evaluation on simulated illnesses

`python -m ai.evaluate [--model iforest|autoencoder] [--seeds 4 5 6 7 8] [--json out.json]`

Per seed: a fictional herd of 20, 14 days of normal history (10-minute steps), training, then
4 more days in which the simulator injects 5 fevers, 5 inactivity episodes and 5 isolations
(6 hours each, each on its own animal) and 3 single spikes on each of the 5 other animals. The
alert rule (3 flagged readings in a row) is replayed per animal. A detection is an alert during
the episode or up to 1 h after it; any other alert is a false alert.

Results on **seeds 4–8** (not used to choose the inactivity margin), 2026-12-27:

| Simulated illness | Isolation Forest before the inactivity check | Isolation Forest (default) | Autoencoder |
|---|---|---|---|
| fever | 25/25, median 30 min | 25/25, 30 min | 25/25, 30 min |
| inactivity | **21/25, 140 min** | **25/25, 50 min** | 25/25, 50 min |
| isolation | 25/25, 90 min | 25/25, 90 min | 24/25, 75 min |
| false alerts per 100 animal-days (377.6 animal-days) | 1.32 | 1.32 | 2.38 |
| alerts from a single spike | 0 | 0 | 0 |

The Isolation Forest stays the default: same detections, fewer false alerts.

**What these numbers are not.** The illnesses come from the project's own simulator, whose
normal behaviour is regular and whose illnesses are clear. They show the method works as
designed on that data; they say nothing about real cattle, where behaviour varies more and
illnesses are less clear. Real detection delay and false-alert rate are **to be measured** in
the field pilot (ROADMAP Phase 4), against the vets' decisions (`/feedback/`,
`manage.py export_labels`).

## Commands (PowerShell, from repository root)

```powershell
python backend\manage.py train_model             # usual way: trains on the database (14 days)
python -m ai.train --csv data.csv --out models   # standalone
pytest ai
```

## Autoencoder

`AI_MODEL=autoencoder`. A small neural network (`MLPRegressor`, tanh, 4 → 8 → 2 → 8 → 4,
early stopping, `random_state` 42) learns to rebuild normal standardised features through a
2-value bottleneck; the score is the mean squared rebuild error. Same features, threshold rule,
range and inactivity checks and reasons as the Isolation Forest. Runs on the CPU (scikit-learn
has no GPU support; the data is small). A MindSpore version for GPU / Ascend on ModelArts can
replace it behind the same interface (Phase 5); MindSpore has no build for Python 3.14 on
Windows.
