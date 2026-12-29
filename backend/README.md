# backend/ — Django + Django REST Framework

> Status (2026-12-27): **implemented** — apps `herd`, `telemetry` (local ingestion, IoTDA push),
> `scoring` (Score, live scoring, `train_model`), `alerts` (consecutive-anomaly rule, herd
> warnings, console SMS, status changes; one open alert per animal), `lab`, `geofence`,
> `accounts` (roles), `dashboard` (incl. phone/PWA, outbreak map, AI feedback), `viewer3d`,
> `exam` (clinical examination guide), admin. Huawei backends (ModelArts scoring, SMN SMS) raise `NotImplementedError` (Phase 3).

## Layout

```
backend/
  manage.py
  config/            settings (reads .env), urls, wsgi
  services/          cloud interfaces: iot, scoring, notify — local + huawei versions
                     (huawei scoring/notify raise NotImplementedError; models are stored
                     locally by ai/registry.py, OBS comes in Phase 3)
  herd/              Animal, Collar
  telemetry/         Measurement, POST /api/telemetry/ (validation, dedup)
  scoring/           Score, scoring of each new measurement, `train_model` command
  alerts/            Alert, AlertEvent, Notification, consecutive-anomaly rule (rules.py)
  lab/               LabSample, LabFile: lab follow-up of an alert, private file uploads
  dashboard/         "What to do now" list and plain words (plain.py), map, curves, help, status changes
  viewer3d/          /3d/ page reading assets/3d/catalog.json
  exam/              ClinicalExam; examination guide: signs by zone and compatible diseases (knowledge.py)
```

## Models (summary)

| Model | Key fields |
|---|---|
| `Animal` | `tag` (unique, shown as #0007), `name`, `species`, `simulated` |
| `Collar` | `device_id` (unique), `animal` (OneToOne, nullable) |
| `Measurement` | `message_id` (**unique**), `collar`, `animal`, `ts`, `lat`, `lon`, `temp_c`, `activity`, `heart_rate`, `battery_pct`, `simulated`, `received_at` |
| `Score` | `measurement` (1-1), `score`, `threshold`, `is_anomaly`, `model_version`, `features` (JSON), `simulated` |
| `Alert` | `animal`, `status` (new/examining/resolved/false_alarm/lab_confirmed), `opened_at`, `last_anomaly_at`, `anomaly_count`, `lat`, `lon`, `score`, `reasons`, `simulated` |
| `LabSample`, `LabFile` | lab follow-up: see DATA_CONTRACT §8 |
| `ClinicalExam` | `alert`, `examined_by`, `examined_at`, `signs`, `measured`, `notes`, `result` (the list the guide showed), `simulated`: DATA_CONTRACT §13 |
| `AlertEvent` | `alert`, `from_status`, `to_status`, `user`, `at`, `note` |
| `HerdAlert` | several animals abnormal within 24 h: DATA_CONTRACT §9 |
| `Pasture`, `FenceBreach` | geofence (`geofence` app): DATA_CONTRACT §11 |

Roles (farmer, vet, lab) are Django groups made by the `accounts` app after `migrate`:
DATA_CONTRACT §12. Collar status is computed, not stored: §10.

## Flow of one message

1. `POST /api/telemetry/` → validate (DATA_CONTRACT §1) → insert; a duplicate `message_id` hits
   the unique constraint and is counted as duplicate.
2. After the commit, if a model is trained (`AI_MODEL_DIR\LATEST`): `scoring/pipeline.py` loads
   the context (the animal's 2 previous readings, the herd's positions in the last 15 min),
   computes the features with the `ai` package and stores one `Score` per new measurement.
   A scoring error is logged and never loses the measurement.
3. Alert rule (`alerts/rules.py`, DATA_CONTRACT §6): `ALERT_CONSECUTIVE` anomalies in a row →
   one `Alert` → after commit, one SMS through `NOTIFY_BACKEND` (console: printed in the server
   window as `[SMS -> +1...] [SIMULATED] Livestock alert: ...`), recorded in `Notification`.
   Then the herd rule (`alerts/herd.py`): 3 animals with an alert within 24 h → one herd
   warning and one SMS.
4. Fence rule (`geofence/rules.py`): 2 readings in a row outside every pasture → one fence
   alert and one SMS; closed automatically when back inside.

Only measurements newer than the model's training period are scored, so history uploaded
before (or after) training is stored without score.

## Front-end

The pages are rendered by the `dashboard` and `viewer3d` apps here, but their templates, CSS,
JavaScript and vendored libraries live in [../frontend/](../frontend/README.md)
(`FRONTEND_DIR` in `config/settings.py`).

## Commands (PowerShell, from repository root)

```powershell
python backend\manage.py migrate
python backend\manage.py createsuperuser
python backend\manage.py runserver
python backend\manage.py train_model     # last 14 days; the running server picks it up
python backend\manage.py assign_role demo vet     # roles: farmer | vet | lab
python backend\manage.py create_demo_pasture      # 900 m square around the simulator farm
python backend\manage.py export_labels --out labels.csv   # closed alerts = labels
pytest backend
```

## IoTDA push reception

`POST /api/iotda/push/`, active when `IOT_BACKEND=huawei`. Format, signature and status codes:
`docs/DATA_CONTRACT.md` §2.1. Setup with a public HTTPS tunnel: `infra/README.md`.
Each accepted push is logged as `IoTDA push COL-0007: {'stored': 1, 'duplicates': 0}`.
Measurements received this way have `source = iotda`.

## Settings from `.env`

See `.env.example`. Database: `DB_ENGINE=sqlite` (default, file `backend\db.sqlite3`) or
`DB_ENGINE=mysql` with `MYSQL_*` variables (see `infra/`).
