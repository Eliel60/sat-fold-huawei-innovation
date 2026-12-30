# backend/ — Django + Django REST Framework

> Status (2026-12-27): **implemented** — apps `herd`, `telemetry` (local ingestion, IoTDA push),
> `scoring` (Score, live scoring, `train_model`), `alerts` (consecutive-anomaly rule, herd
> warnings, console SMS, status changes; one open alert per animal; the farmer closes them), `geofence`,
> `accounts` (roles), `dashboard` (incl. phone/PWA, outbreak map, AI feedback), `viewer3d`,
> `exam` (farmer check on a 3D cow, vet told by SMS and e-mail, learning loop), admin. Huawei backends (ModelArts scoring, SMN SMS) raise `NotImplementedError` (Phase 3).

## Layout

```
backend/
  manage.py
  config/            settings (reads .env), urls, wsgi
  services/          cloud interfaces: iot, scoring, notify — local + huawei versions
                     (huawei scoring/notify raise NotImplementedError; models are stored
                     locally by ai/registry.py, OBS comes in Phase 3)
  herd/              Animal, Collar, Treatment (what the vet gave, written down by the farmer)
  telemetry/         Measurement, POST /api/telemetry/ (validation, dedup)
  scoring/           Score, scoring of each new measurement, `train_model` command
  alerts/            Alert, AlertEvent, Notification, consecutive-anomaly rule (rules.py)
  dashboard/         home "My cows" rows, plain words (plain.py), map, curves, help, status changes, treatments
  viewer3d/          /3d/ cow guide (view in exam), /3d/virus/ page reading assets/3d/catalog.json
  exam/              ClinicalExam (farmer check), VetNotification; questions and urgency rules (knowledge.py), learning loop (learning.py)
```

## Models (summary)

| Model | Key fields |
|---|---|
| `Animal` | `tag` (unique, shown as #0007), `name`, `species`, `simulated` |
| `Collar` | `device_id` (unique), `animal` (OneToOne, nullable) |
| `Measurement` | `message_id` (**unique**), `collar`, `animal`, `ts`, `lat`, `lon`, `temp_c`, `activity`, `heart_rate`, `battery_pct`, `simulated`, `received_at` |
| `Score` | `measurement` (1-1), `score`, `threshold`, `is_anomaly`, `model_version`, `features` (JSON), `simulated` |
| `Alert` | `animal`, `status` (new/examining/resolved/false_alarm/vet_found), `vet_finding` (what the vet found, written by the farmer), `opened_at`, `last_anomaly_at`, `anomaly_count`, `lat`, `lon`, `score`, `reasons`, `simulated` |
| `ClinicalExam` | `alert`, `examined_by`, `examined_at`, `signs`, `measured`, `notes`, `result` (the list the guide showed), `simulated`: DATA_CONTRACT §13 |
| `VetNotification` | SMS or e-mail sent to the vet after a farmer check: `alert`, `exam`, `channel`, `level`, `backend`, `recipients`, `subject`, `text`, `sent_at`, `error`, `simulated`; once per alert, channel and level |
| `AlertEvent` | `alert`, `from_status`, `to_status`, `user`, `at`, `note` |
| `HerdAlert` | several animals abnormal within 24 h: DATA_CONTRACT §9 |
| `Pasture`, `FenceBreach` | geofence (`geofence` app): DATA_CONTRACT §11 |

One role, `farmer`, is a Django group made by the `accounts` app after `migrate` (the old `vet`
and `lab` groups are removed): DATA_CONTRACT §12. Staff accounts also see the analysis pages. Collar status is computed, not stored: §10.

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
python backend\manage.py assign_role demo farmer  # the only role
python backend\manage.py create_demo_pasture      # 900 m square around the simulator farm (Omaheke, Namibia)
python backend\manage.py download_offline_map     # once, with internet: farm map for use without internet
python backend\manage.py move_simulated_farm --from-lat 46.0 --from-lon 2.0 --lat -22.380 --lon 18.688  # move old simulated data
python backend\manage.py export_labels --out labels.csv   # closed alerts = labels
python backend\manage.py learning_report                   # checked cases, readiness of the symptom AI
python backend\manage.py export_cases --out cases.csv      # examined alerts as cases (ai/symptoms.py)
pytest backend
```

## Maps without internet

The collars talk LoRa to a gateway on the farm, so the farm server may have no internet. Make the
farm map once, while internet is available:

1. Download `go-pmtiles_<version>_Windows_x86_64.zip` from
   https://github.com/protomaps/go-pmtiles/releases and put `pmtiles.exe` in `tools\bin\`
   (outside Git), or set `PMTILES_BIN` in `.env`.
2. `python backend\manage.py download_offline_map` (area: pastures and collar positions plus
   `--margin-km 40`; `--maxzoom 15`). It writes `data\maps\farm.pmtiles` (about 1.4 MB for the
   demo farm in Namibia, outside Git). Run it again when a pasture moves far.

The maps (`/map/`, `/outbreak/`) then always show this farm map, with the satellite photo on top
when there is internet.

## IoTDA push reception

`POST /api/iotda/push/`, active when `IOT_BACKEND=huawei`. Format, signature and status codes:
`docs/DATA_CONTRACT.md` §2.1. Setup with a public HTTPS tunnel: `infra/README.md`.
Each accepted push is logged as `IoTDA push COL-0007: {'stored': 1, 'duplicates': 0}`.
Measurements received this way have `source = iotda`.

## Settings from `.env`

See `.env.example`. Database: `DB_ENGINE=sqlite` (default, file `backend\db.sqlite3`) or
`DB_ENGINE=mysql` with `MYSQL_*` variables (see `infra/`).

Vet told automatically after a farmer check (DATA_CONTRACT §13): `VET_SMS_RECIPIENTS` (empty =
`VET_PHONE`), `VET_EMAIL_RECIPIENTS`, `VET_NOTIFY_LEVELS` (default `now,today`). The vet has no account, so the
e-mail carries everything (no link to the site). SMS go through `NOTIFY_BACKEND`; e-mails through `EMAIL_MODE=console` (printed in the
server window, nothing sent) or `EMAIL_MODE=smtp` with `EMAIL_HOST`, `EMAIL_PORT`,
`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (secret: `.env` only), `EMAIL_USE_TLS`,
`DEFAULT_FROM_EMAIL`. Every message is stored (`VetNotification`, visible in the admin and on the
alert page), with its error if it could not be sent.
