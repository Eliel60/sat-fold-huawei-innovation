# ai/ — features, training, scoring

> Status (2026-12-24): **implemented** — features, Isolation Forest, model registry, training
> CLI, tests. The MindSpore autoencoder is an interface only (Phase 5).

Pure Python package `ai` (pandas, numpy, scikit-learn, joblib). It does **not** import Django:
the backend passes it pandas DataFrames, which keeps it testable alone and reusable on ModelArts.

The model detects measurements that differ from an animal's own normal behaviour. **It never
makes a diagnosis.**

## Layout

```
ai/
  features.py      rolling median (3), per-animal and per-day-block baseline (median, MAD),
                   robust deviations, distance to herd — DATA_CONTRACT §4
  model.py         AnomalyModel interface (fit, score, save, load) and ScoreResult
  iforest.py       Isolation Forest + range check + reasons — DATA_CONTRACT §5
  autoencoder.py   MindSpore autoencoder — raises NotImplementedError (Phase 5)
  registry.py      <model_dir>/<model_version>/ and the LATEST pointer
  train.py         train from a CSV (standalone; the backend uses `train_model`)
  tests/           11 tests on simulated data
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
- `reasons` lists the features outside their normal range in words ("temperature high").

## What was checked (simulated data only)

Trained on 7–14 days of simulator history, then continued with injected anomalies:

| Simulator anomaly | Flagged? |
|---|---|
| none (normal readings) | rarely (a few isolated readings; the 3-in-a-row rule filters them) |
| `fever` (+1.5 to +2.5 °C, less activity, faster heart) | yes, from the 2nd–3rd reading |
| `spike` (one reading +3 °C) | no (rolling median) |
| `isolation` (walks away from the herd) | yes, beyond about 400 m |
| `inactivity` (−60 % activity alone) | **no**: deviation about −4.5, inside the normal spread |

These are behaviour checks on simulated data, not performance figures. Detection and false-alert
rates on real animals are **to be measured**.

## Commands (PowerShell, from repository root)

```powershell
python backend\manage.py train_model             # usual way: trains on the database (14 days)
python -m ai.train --csv data.csv --out models   # standalone
pytest ai
```

## Autoencoder

`ai.autoencoder.AutoencoderModel` implements the same interface; every method raises
`NotImplementedError("MindSpore autoencoder is planned for Phase 5; use Isolation Forest (AI_MODEL=iforest)")`.
