# Roadmap

Competition dates are to be confirmed against the official Huawei ICT Competition 2026-2027
calendar; phases below are ordered, not dated.

## Phase 0 — Specification ✅ (2026-12-24)
- README.md, DATA_CONTRACT.md, ROADMAP.md, sub-project READMEs.

## Phase 1 — Local MVP (current)
Runs on a Windows PC, no Huawei Cloud account, SQLite by default.
- [x] `ai/`: features, Isolation Forest training and scoring, sustained-inactivity check,
      autoencoder (scikit-learn), evaluation on simulated illnesses (`python -m ai.evaluate`,
      results in `ai/README.md`).
- [x] `backend/`: apps herd, telemetry, scoring, alerts, dashboard, viewer3d; local backends for
      IoTDA, ModelArts (scoring), SMN (console SMS); Huawei scoring/SMS raise
      `NotImplementedError`. Models are stored locally; OBS storage comes with Phase 3.
- [x] `simulator/`: fictional herd, 14 days of history, continuous stream, anomaly trigger.
- [x] `firmware/`: PlatformIO project for the T-Beam, one module per sensor, fake-data mode
      (compiles; not yet run on a board).
- [x] `infra/`: `docker-compose.yml` with MySQL 8 (written; untested until Docker is installed).
- [x] Lab follow-up on each alert (added 2026-12-24, removed 2026-12-30): the app became
      farmer-only, so the farmer now closes the alert with what the vet found.
- [x] Herd warning (3 animals with an alert within 24 h), AI feedback page and label export
      (added 2026-12-27).
- [x] Field features (added 2026-12-27): collar status (offline, battery low), geofence with
      fence alerts, roles (since 2026-12-30 only farmer), outbreak map, installable on a phone (PWA,
      offline reading of the last pages; the separate phone page `/m/` was removed on 2026-12-30).
- [x] First measurement on real cows (added 2026-12-29): public MmCows dataset, 10 dairy
      cows, 2 weeks. False alerts on real data 7.4 per 100 cow-days; illnesses added to real
      readings for detection; real sick animals still to be measured (`ai/README.md`).
- [x] 3D cow with the zones to examine (added 2026-12-29). A vet guide on it (checklist of
      signs, compatible diseases) was removed on 2026-12-30: the 3D cow now serves the farmer check.
- [x] Farmer check (added 2026-12-30): the farmer, without the vet, starts from what the
      collar's AI saw, answers plain questions on the 3D cow and gets when to call the vet
      (now / today / watch), what to do meanwhile and a message for the vet. Urgency rules
      beyond WOAH's "call now" signs are to be validated by a vet.
- [x] Example photos for the farmer questions (added 2026-12-30): 13 real cases (Wikimedia
      Commons, credited) for 9 signs.
- [x] Learning loop (added 2026-12-30): every checked alert is a case (collar, farmer answers,
      what the vet found, by disease); the AI feedback page and `learning_report` measure the
      rules against what the vet found; `ai/symptoms.py` trains a symptom model only on enough real cases
      (10 positive, 10 negative, 50 in all). Not trained yet: no real case.
- [x] Vet told automatically after a farmer check (added 2026-12-30): SMS (console; Huawei SMN
      in Phase 3) and e-mail (console or SMTP), once per alert and level.
- [x] Farmer-only app (2026-12-30): the vet and the lab have no account; lab follow-up and the
      `vet` and `lab` roles removed; the farmer closes alerts ("she is fine now", "false alarm",
      "the vet found an illness" with the vet's words).
- [x] Cow guide at `/3d/` (2026-12-30): the 3D cow with the parts to look at, signs and photos,
      and the cows to check now; the virus viewer moved to `/3d/virus/`.
- [x] Realistic 3D cow (2026-12-30): "Cow" by Stephengury (Sketchfab, CC BY 4.0, credited on
      the pages), simplified to 80 000 triangles and split into the exam zones (`import_cow.py`).
- [x] `/3d/` page showing the supplied virus illustration (FMDV infographic, added 2026-12-24; removed from the page 2026-12-27, kept only as the design reference).

**Done when:**
- backend, simulator and AI tests pass;
- end-to-end scenario runs: empty DB → 14 days history → training → stream → anomaly on one
  animal → **one** alert → SMS in console with animal number and position → vet changes status
  in dashboard;
- automated test: one isolated peak creates no alert;
- automated test: the same message received twice is stored once.

Status 2026-12-24: all met on simulated data. 77 tests pass (`backend/scoring/tests` holds
the end-to-end, single-peak and duplicate tests). The scenario also ran live on a fresh local
database: 14 days of history (40 340 measurements) → `train_model` → stream → fever on #0007 →
one alert after 3 consecutive anomalies → one console SMS with tag and position. Two other
animals had one isolated anomalous reading each and got no alert. Remaining in Phase 1:
`infra/` (docker-compose with MySQL).

## Phase 2 — Hardware prototype
- Assemble one collar on a T-Beam with candidate sensors (to be validated: DS18B20 or MLX90614
  for temperature, MPU6050 for activity, MAX30102 for heart rate — experimental on animals).
- Send real measurements over Wi-Fi (MQTTS via IoTDA, or local backend).
- Measure: battery life, GPS error, sensor agreement with reference thermometer. All figures
  "to be measured" until done.

## Phase 3 — Huawei Cloud integration
- IoTDA: device registration, MQTT from the collar, data forwarding to Django.
  MQTTS sending and HTTPS push reception are implemented in both the simulator and the firmware
  (`firmware/src/net/iotda_mqtt.cpp`); tested locally with the simulator, real IoTDA and
  on-board hardware tests pending (`infra/README.md`, `firmware/README.md`).
- ModelArts: deploy the scoring model as an online service.
- SMN: real SMS to the farmer.
- OBS: model artifacts and 3D assets.
- MySQL on Huawei Cloud (RDS) or ECS.

## Phase 4 — Field pilot
- A small number of animals on a partner farm (to be found), with a vet recording outcomes.
- Measure detection delay and false alerts per animal per month against the vet's records.

- Outcomes as labels: alerts closed as "The vet found an illness" or "False alarm" give the
  real false-alert rate and labelled examples to retrain the anomaly model.

## Phase 5 — MindSpore autoencoder
- A scikit-learn autoencoder exists (`ai/autoencoder.py`, CPU) and is compared with the
  Isolation Forest by `ai/evaluate.py` on simulated data. To do: a MindSpore version trained
  on ModelArts (Ascend), compared on pilot data with the same metrics. MindSpore has no build
  for this PC's Python 3.14 on Windows.

## Open questions
- Connectivity on farms without Wi-Fi: LoRa gateway vs cellular (NB-IoT) — to decide in Phase 2.
- Species beyond cattle (goats, sheep) — affects baselines and collar size.
