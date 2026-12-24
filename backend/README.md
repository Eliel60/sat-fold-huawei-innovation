# backend/ — Django + Django REST Framework

> Status (2026-12-24): **implemented** — apps `herd`, `telemetry` (local ingestion, IoTDA push),
> `alerts` (model, status changes; one open alert per animal), `dashboard`, `viewer3d`, admin.
> **Not yet implemented:** `scoring`, the alert-creation rule, `train_model`. Until then alerts
> are only created by hand (admin) or by tests, so "Animals to examine" stays empty in normal use.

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

## Front-end

Server-rendered Django templates + small plain-JavaScript files; no build step, no npm at run
time. Libraries are vendored in `static/vendor/` (versions, licences, checksums in
[static/vendor/README.md](static/vendor/README.md)).

| URL | Page | Login |
|---|---|---|
| `/` | **Dashboard**: animals to examine (open alerts, status buttons, note), herd map, herd table with latest values | yes |
| `/animals/<tag>/?days=1\|3\|14` | **Animal**: temperature, activity, heart-rate curves (Chart.js), alert openings as dashed lines, alert history with who changed what | yes |
| `/alerts/<id>/status/` | POST only: status change (new → examining → resolved / false alarm), recorded in `AlertEvent` | yes |
| `/api/dashboard/animals/`, `/api/dashboard/animals/<tag>/series/` | JSON for the map (refreshed every 30 s) and the curves | yes |
| `/3d/` | **Illustrations and 3D models** from `assets/3d/catalog.json`: images zoom (wheel, pinch, double-tap, + / −, drag), `.glb` rotate with mouse or finger (`<model-viewer>`) | no |
| `/3d/files/<file>` | serves only files listed in the catalog (SVG with a sandbox policy) | no |
| `/accounts/login/` | login (accounts created by an admin) | — |

- Any logged-in user can change an alert status; every change records user, time and note.
- A **SIMULATED** banner (and SIM chips) appear whenever displayed data is simulated.
- Every page ends with: "This system detects anomalies… It does not make a diagnosis".
- Map tiles: CARTO Voyager basemap (OpenStreetMap data; free for non-commercial use), internet needed.
  The volunteer-run tile.openstreetmap.org servers returned "Access blocked" in the browser. Offline, the markers show on a blank background.
- Checked: pages, APIs and static files return 200 with real simulator data (2026-12-24);
  JavaScript syntax checked with Node. **Not checked in a real browser yet** (look, map tiles,
  touch gestures on a phone).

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
