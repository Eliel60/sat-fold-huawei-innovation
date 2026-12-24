# ai/ — features, training, scoring

> Status: planned (Phase 1). Not yet implemented.

Pure Python package `ai` (pandas, numpy, scikit-learn). It does **not** import Django: the
backend passes it pandas DataFrames, which keeps it testable alone and reusable on ModelArts.

## Layout

```
ai/
  features.py      rolling median (3), per-animal baseline (median, MAD), robust deviations,
                   distance to herd  — see DATA_CONTRACT §4
  model.py         AnomalyModel interface: fit(df), score(df), save(path), load(path)
  iforest.py       Isolation Forest implementation of AnomalyModel
  autoencoder.py   MindSpore autoencoder — raises NotImplementedError (Phase 5)
  train.py         train from a CSV/DataFrame, write model + metadata
  score.py         load a model and score features
  tests/
```

## Model artifact

`AI_MODEL_DIR\<model_version>\` contains `model.joblib`, `baselines.json` (per-animal
median/MAD) and `meta.json` (`model_version`, `threshold`, `threshold_quantile`, feature list,
training period, number of rows, `trained_on_simulated`). Through `StorageBackend` the
directory is local in Phase 1 and OBS in Phase 3.

## Threshold

`threshold` = quantile `AI_THRESHOLD_QUANTILE` (default 0.995) of the training scores. This is a
starting default, not a tuned value. The resulting false-alert rate is **to be measured**.

## Commands (PowerShell, from repository root)

```powershell
python -m ai.train --csv data.csv --out models\    # standalone; usually via backend train_model
pytest ai
```

## Autoencoder

`ai.autoencoder.AutoencoderModel` implements the same interface; every method raises
`NotImplementedError("MindSpore autoencoder is planned for Phase 5; use Isolation Forest (AI_MODEL=iforest)")`.
