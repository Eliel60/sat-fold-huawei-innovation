# ai/ — features, training, scoring

> Status (2026-12-29): **implemented** — features, Isolation Forest (default), autoencoder
> (scikit-learn), shared range and inactivity checks, model registry, training CLI, evaluation
> on simulated illnesses and on real cows (public MmCows dataset), tests. A MindSpore
> autoencoder for ModelArts is Phase 5.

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
  mmcows.py        adapter for the public MmCows dataset (real cows) -> the input table
  mmcows_download.py  downloads only the MmCows files needed (about 80 MB, not the 18 GB zip)
  evaluate_mmcows.py  false alerts on real cows, detection of illnesses added to real readings
  symptoms.py      symptom AI (learning loop): which signs point to a disease, learned from real
                   checked cases the vet named; refuses to train while there are too few
  tests/           tests on simulated data and on small made-up MmCows files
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
`manage.py export_labels`). A first measurement on real cows is below.

## Evaluation on real cows (MmCows)

**Dataset.** MmCows (Vu et al., NeurIPS 2024 Datasets and Benchmarks): 10 Holstein dairy cows in
one free-stall pen in the USA, 21 July – 4 August 2023, wearing a neck tag (position in the
pen every 15 s) and a vaginal temperature logger (every 60 s). Licence **CC BY-NC-SA 4.0**
(non-commercial, credit the authors). The data is **not** in this repository.

**Why this dataset.** No public dataset was found with collar data labelled sick / healthy.
MmCows is the closest to the collar: body temperature, position of every cow at the same time
(so distance to herd) and movement, for two weeks. It has no heart rate.

**Processing** (`ai/mmcows.py`), into the project's input table, one row per cow every 10 min:
- `temp_c`: median core body temperature of the 10 minutes (values outside 30–45 °C dropped);
- `activity`: metres walked in the 10 minutes, from the per-minute median position
  (jumps > 5 m in a minute are UWB glitches and are not counted). This replaces the collar's
  accelerometer value: the model compares each cow with her own normal, so units differ
  without harm, but it is a different measure;
- `lat`/`lon`: pen coordinates placed around a fixed point, so distances in metres are right;
- `heart_rate`: empty (not in the dataset; the model treats a missing signal as normal).

**Method** (`ai/evaluate_mmcows.py`): train on the first 7 days, exactly as `train_model`
does; score the remaining 6.8 days.
- *False alerts*: the remaining days are scored **unchanged**. The farm's health records show
  no illness for these 10 cows during the recording (pregnancy checks only), so every alert is
  counted as false.
- *Detection*: illnesses are **added** to the real readings of one cow at a time, 7 episodes per
  cow (6 h each, each starting at another hour): fever (+1.5 °C and 40 % less activity, as the
  simulator), mild fever (+1.0 °C only) and inactivity (60 % less activity).
- Isolation is not tested: the pen is about 12 × 11 m, so a cow cannot walk away from the herd.

Results, 2026-12-29 (`python -m ai.evaluate_mmcows --data <folder>`):

| | Isolation Forest (default) | Autoencoder |
|---|---|---|
| fever added (+1.5 °C, less activity) | 58/70 (83 %), median 95 min | 67/70 (96 %), 50 min |
| mild fever added (+1.0 °C) | 35/70 (50 %), 160 min | 42/70 (60 %), 55 min |
| inactivity added (−60 % activity) | 15/70 (21 %), 230 min | 19/70 (27 %), 220 min |
| false alerts on real, unchanged data (67.8 cow-days) | 5 → **7.4 per 100 cow-days** | 7 → 10.3 per 100 cow-days |
| real readings flagged unusual | 0.84 % | 1.10 % |

**What the real data shows.**
- False alerts are more than 5 times higher than on the simulator (7.4 against 1.3 per 100
  animal-days): about one false alert per cow every 2 weeks. Real cows vary more.
- A clear fever is found most of the time. A mild fever is found half the time, and the
  autoencoder finds fevers faster but gives more false alerts.
- Inactivity is found poorly here: in a pen, the distance walked varies a lot from one
  10-minute period to the next, so a 60 % drop often stays within the normal spread. A collar
  accelerometer (the planned sensor) measures movement more directly; to be measured.
- Nothing was tuned on this data: the settings are those chosen on the simulator.
- Limits: 10 cows, 2 weeks, one indoor pen, temperature measured inside the body (a collar
  measures less precisely), illnesses added and not real ones. Detection on real sick
  animals remains **to be measured**.

Reproduce (PowerShell, from the repository root; about 80 MB downloaded):

```powershell
python -m ai.mmcows_download get C:\datasets\mmcows
python -m ai.evaluate_mmcows --data C:\datasets\mmcows
python -m ai.evaluate_mmcows --data C:\datasets\mmcows --model autoencoder
```

Citation: H. Vu, O. Prabhune, U. Raskar, D. Panditharatne, H. Chung, C. Choi, Y. Kim,
"MmCows: A Multimodal Dataset for Dairy Cattle Monitoring", Advances in Neural Information
Processing Systems 37 (Datasets and Benchmarks), 2024, pp. 59451–59467.
https://huggingface.co/datasets/neis-lab/mmcows

## Commands (PowerShell, from repository root)

```powershell
python backend\manage.py train_model             # usual way: trains on the database (14 days)
python -m ai.train --csv data.csv --out models   # standalone
pytest ai
```

## Symptom AI (learning loop)

The farmer check (backend `exam` app) uses rules today. Every checked alert is kept as a
case: what the collar measured, the farmer's answers (yes / not sure / no, unanswered kept
apart), and what the vet found (written by the farmer when closing the alert "the vet found an
illness"), sorted by disease. `symptoms.py` learns from those cases
which signs point to a disease: logistic regression (its weights can be read sign by sign),
classes balanced, measured by stratified cross-validation (AUC, sensitivity, specificity) and
compared with the farmer rule "Call the vet now" for foot-and-mouth disease.

- **It trains only on real cases**, and only with at least 10 positive and 10 negative cases
  for the disease (positive: the vet named it; negative: the vet named another illness, or a
  false alarm) and 50 labelled cases (a rule of thumb for a small model). Below that it
  refuses ("Not trained: …") and the guide keeps its rules. Simulated cases are left out unless
  `--allow-simulated` (pipeline test only: the numbers then mean nothing).
- **Status (2026-12-30): not trained.** No real checked case with what the vet found yet. No
  performance figure exists: to be measured on real cases.
- A trained model is a report for a person to read (`models/symptoms/symptoms-<label>-<time>/report.json`
  and `model.joblib`); it does not replace the guide's rules automatically.

```powershell
python backend\manage.py learning_report                    # cases, readiness, rules vs what the vet found
python backend\manage.py export_cases --out cases.csv       # one row per checked alert
python -m ai.symptoms cases.csv --label fmd                  # trains only when there are enough
```

## Autoencoder

`AI_MODEL=autoencoder`. A small neural network (`MLPRegressor`, tanh, 4 → 8 → 2 → 8 → 4,
early stopping, `random_state` 42) learns to rebuild normal standardised features through a
2-value bottleneck; the score is the mean squared rebuild error. Same features, threshold rule,
range and inactivity checks and reasons as the Isolation Forest. Runs on the CPU (scikit-learn
has no GPU support; the data is small). A MindSpore version for GPU / Ascend on ModelArts can
replace it behind the same interface (Phase 5); MindSpore has no build for Python 3.14 on
Windows.
