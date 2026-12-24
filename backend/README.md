# backend/ — Django + Django REST Framework

> Status (2026-12-24): **implemented** — settings, apps `herd` and `telemetry`, local ingestion
> `POST /api/telemetry/`, registration `POST /api/herd/animals/`, IoTDA push reception
> `POST /api/iotda/push/` (`services/iot/huawei.py`), admin. **Not yet implemented:** scoring,
> alerts, dashboard, viewer3d, `train_model`.

## Layout

```
backend/
  manage.py
  config/            settings (reads .env), urls, wsgi
  services/          cloud interfaces: iot, scoring, notify, storage
                     each with local.py and huawei.py (huawei raises NotImplementedError)
  herd/              Animal, Collar
  telemetry/         Measurement, POST /api/telemetry/ (validation, dedup)
  scoring/           Score, scoring of each new measurement, `train_model` command
  alerts/            Alert, AlertEvent, consecutive-anomaly rule, notification
  dashboard/         map, curves, list of animals to examine, status changes
  viewer3d/          /3d/ page reading assets/3d/catalog.json
```

## Models (summary)

| Model | Key fields |
|---|---|
| `Animal` | `tag` (unique, shown as #0007), `name`, `species`, `simulated` |
| `Collar` | `device_id` (unique), `animal` (FK, nullable) |
| `Measurement` | `message_id` (**unique**), `collar`, `animal`, `ts`, `lat`, `lon`, `temp_c`, `activity`, `heart_rate`, `battery_pct`, `simulated`, `received_at` |
| `Score` | `measurement` (1-1), `score`, `threshold`, `is_anomaly`, `model_version`, `features` (JSON), `simulated` |
| `Alert` | `animal`, `status` (new/examining/resolved/false_alarm), `opened_at`, `last_anomaly_at`, `anomaly_count`, `lat`, `lon`, `score`, `simulated` |
| `AlertEvent` | `alert`, `from_status`, `to_status`, `user`, `at`, `note` |

## Flow of one message

1. `POST /api/telemetry/` → validate (DATA_CONTRACT §1) → insert; a duplicate `message_id` hits
   the unique constraint and is counted as duplicate.
2. If a model is loaded: compute features → `ScoringBackend.score()` → store `Score`.
3. Alert rule (DATA_CONTRACT §6): N consecutive anomalies → create one `Alert` →
   `NotificationBackend.send_sms()`; the local backend prints the SMS to the console.

History uploads (timestamps in the past, sent before training) are stored without scoring.

## Dashboard

- Login required (Django auth). Any authenticated user can change an alert status; every change
  is recorded in `AlertEvent`.
- Map (Leaflet + OpenStreetMap tiles — needs Internet; without it the map shows positions on a
  blank background), curves per animal (Chart.js), list of animals to examine (open alerts).
- A **SIMULATED** banner appears when any displayed data is simulated.
- JS libraries are vendored in `static/` so the page does not depend on a CDN.

## Commands (PowerShell, from repository root)

```powershell
python backend\manage.py migrate
python backend\manage.py createsuperuser
python backend\manage.py runserver
python backend\manage.py train_model     # (not yet implemented)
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
