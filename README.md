# Livestock Monitor

Early livestock anomaly monitoring — Huawei ICT Competition 2026-2027, Innovation track.

> **Status (2026-12-27):** implemented and tested — backend ingestion (herd, telemetry, IoTDA
> push), AI (Isolation Forest + autoencoder) and live scoring, alert & herd-warning rules with
> console SMS, farmer check with the vet told by SMS and e-mail, geofence, roles, dashboard (incl. phone/PWA, outbreak map, AI
> feedback), `/3d/` cow guide for farmers, `/3d/virus/` viewer, simulator. The end-to-end scenario ran locally on simulated data;
> the AI was also measured on real cows from the public MmCows dataset (see `ai/README.md`).
> Firmware compiles (not yet run on a board). `infra/docker-compose.yml` is written (untested
> until Docker is installed; see `docs/ROADMAP.md`).

## The idea

A collar on each animal measures body temperature, activity, heart rate and GPS position.
The measurements reach a Django backend, an AI model compares each animal with its own normal
behaviour and returns an anomaly score, and when an anomaly persists the farmer receives an SMS
with the animal's number and position. **The app is for the farmer**: the vet and the lab do not
use it. At the cow, the **farmer check** (a 3D cow with the zones to
examine) helps the farmer even without the vet: it starts from what the collar's AI saw, the
farmer answers simple questions part by part (with example photos), and the page says **when to
call the vet** (now, today, or watch her) and what to do meanwhile. For "now" and "today" the
vet is **told automatically by SMS and e-mail**. The check is saved on the alert. The farmer
closes the alert: "she is fine now", "false alarm", or "the vet found an illness" with what the
vet said. Every checked cow closed that way becomes a case for a **learning loop**: the rules are
measured against what the vet found, and a symptom AI (`ai/symptoms.py`) is trained only once
there are enough real cases.

**The system helps the farmer spot a sick animal and tell the vet; it never makes a diagnosis.**
An alert is not a diagnosis, the farmer check says when to call the vet (never a disease), and
the vet decides what she has.

## Architecture

![System architecture](docs/architecture.png)

Full diagram: [docs/architecture.svg](docs/architecture.svg) (solid = built and tested, dashed =
planned). Regenerate it with `python docs/tools/make_architecture.py`.

```
 Collar (LILYGO T-Beam)          Huawei Cloud (Phase 3)          Backend (Django)
 ┌──────────────────┐  MQTT   ┌───────────┐  HTTP push   ┌───────────────────────────┐
 │ GPS, temp, IMU,  │ ──────► │  IoTDA    │ ───────────► │ telemetry  (ingest, dedup) │
 │ heart rate       │         └───────────┘              │ scoring ──► ModelArts / IF │
 └──────────────────┘                                    │ alerts  ──► SMN (SMS)      │
 Simulator (Phase 1) ─────────── HTTP POST ────────────► │ dashboard, viewer3d        │
                                                         └───────────────────────────┘
                                                           MySQL (prod) / SQLite (dev)
```

Each cloud service has a `local` and a `huawei` implementation chosen in `.env`.
Phase 1 runs entirely on a Windows PC with no cloud account. IoTDA reception is implemented
(MQTTS from the simulator, HTTPS push to Django — setup in `infra/README.md`); the other
`huawei` implementations raise `NotImplementedError` until Phase 3.

| Service | `.env` variable | Local implementation |
|---|---|---|
| IoTDA (device ingestion) | `IOT_BACKEND` | HTTP POST to Django |
| ModelArts (scoring) | `SCORING_BACKEND` | in-process Isolation Forest |
| SMN (SMS) | `NOTIFY_BACKEND` | print SMS to console |
| OBS (object storage) | none yet (planned) | local filesystem |

## Sub-projects

| Folder | What it is | README |
|---|---|---|
| `backend/` | Django + Django REST Framework | [backend/README.md](backend/README.md) |
| `frontend/` | Templates, CSS, JavaScript, vendored libraries (served by the backend) | [frontend/README.md](frontend/README.md) |
| `simulator/` | Fictional herd and message sender | [simulator/README.md](simulator/README.md) |
| `ai/` | Features, Isolation Forest, autoencoder interface | [ai/README.md](ai/README.md) |
| `firmware/` | PlatformIO project for the T-Beam collar | [firmware/README.md](firmware/README.md) |
| `infra/` | docker-compose (MySQL) | [infra/README.md](infra/README.md) |
| `assets/3d/` | The 3D cow (`/3d/` cow guide, farmer check) and the models of `/3d/virus/` | [assets/3d/README.md](assets/3d/README.md) |

The message format between all of them is defined in [docs/DATA_CONTRACT.md](docs/DATA_CONTRACT.md).

## Quick start (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env          # then edit .env

python backend\manage.py migrate
python backend\manage.py createsuperuser
python backend\manage.py runserver   # keep this window open

# in a second PowerShell window (venv activated)
python -m simulator init-herd
python -m simulator history --days 14
python backend\manage.py train_model
python -m simulator stream           # keep open

# in a third window
python -m simulator trigger --animal 7 --type fever
```

About a minute later the server window prints the alert SMS (with the `[SIMULATED]` prefix,
the animal number and its position) and on the home page her row shows
"Needs a check". `ALERT_SMS_RECIPIENTS` in `.env` must hold at least one (fictional)
number for the console SMS to be printed.

Home: http://127.0.0.1:8000/ — help: http://127.0.0.1:8000/help/ — cow guide: http://127.0.0.1:8000/3d/

Tests: `pytest`

## Performance

No figure has been measured on real animals yet. Nothing in this repository should be read as
a claim.

| Metric | Value |
|---|---|
| Detection delay (anomaly onset → SMS) | to be measured |
| False alerts per animal per month | to be measured |
| Collar battery life | to be measured |
| GPS position error | to be measured |
| Message loss rate | to be measured |

On **simulated** illnesses from the project's own simulator, `python -m ai.evaluate` measures
how the method behaves (detection, delay, false alerts): see [ai/README.md](ai/README.md#evaluation-on-simulated-illnesses).
These numbers describe the simulator, not real cattle.

## Data and privacy

- Simulated data is always flagged `simulated` and shown as **SIMULATED**.
- Phone numbers and credentials live only in `.env` / the database, never in Git.
