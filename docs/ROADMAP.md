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
- [x] Lab follow-up on each alert (added 2026-12-24): samples, results entered by the vet,
      private upload of lab images and PDF reports, "Confirmed by lab" only after a positive
      result. No automatic reading of lab images (no labelled data; see below).
- [x] Herd warning (3 animals with an alert within 24 h), AI feedback page and label export
      (added 2026-12-27).
- [x] Field features (added 2026-12-27): collar status (offline, battery low), geofence with
      fence alerts, roles (farmer, vet, lab), outbreak map, installable phone view (PWA,
      offline reading of the last pages).
- [x] First measurement on real cows (added 2026-12-29): public MmCows dataset, 10 dairy
      cows, 2 weeks. False alerts on real data 7.4 per 100 cow-days; illnesses added to real
      readings for detection; real sick animals still to be measured (`ai/README.md`).
- [x] Clinical examination guide (added 2026-12-29): 3D cow with the zones to examine,
      checklist of signs, compatible diseases (decision support, not probabilities), WOAH
      steps when a blister is seen, exam saved on the alert. The signs of the diseases other
      than foot-and-mouth disease and the order of the list are to be validated by a vet.
- [x] Farmer check (added 2026-12-30): the farmer, without the vet, starts from what the
      collar's AI saw, answers plain questions on the 3D cow and gets when to call the vet
      (now / today / watch), what to do meanwhile and a message for the vet. Urgency rules
      beyond WOAH's "call now" signs are to be validated by a vet.
- [x] Example photos for the farmer questions (added 2026-12-30): 13 real cases (Wikimedia
      Commons, credited) for 9 signs.
- [x] Learning loop (added 2026-12-30): every examined alert is a case (collar, farmer answers,
      vet ticks, lab result by disease); the AI feedback page and `learning_report` measure the
      rules against the lab; `ai/symptoms.py` trains a symptom model only on enough real cases
      (10 positive, 10 negative, 50 in all). Not trained yet: no real case.
- [x] Vet told automatically after a farmer check (added 2026-12-30): SMS (console; Huawei SMN
      in Phase 3) and e-mail (console or SMTP), once per alert and level.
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

- Lab outcomes as labels: alerts closed as "Confirmed by lab", "False alarm" or after a negative
  result give the real false-alert rate and labelled examples to retrain the anomaly model.
- Model reading lab images: only if real lab images with lab-confirmed results are collected
  (with the lab's and owners' consent). Without such data no image model is trained, and any
  such model would assist the vet, not replace the lab.

## Phase 5 — MindSpore autoencoder
- A scikit-learn autoencoder exists (`ai/autoencoder.py`, CPU) and is compared with the
  Isolation Forest by `ai/evaluate.py` on simulated data. To do: a MindSpore version trained
  on ModelArts (Ascend), compared on pilot data with the same metrics. MindSpore has no build
  for this PC's Python 3.14 on Windows.

## Open questions
- Connectivity on farms without Wi-Fi: LoRa gateway vs cellular (NB-IoT) — to decide in Phase 2.
- Species beyond cattle (goats, sheep) — affects baselines and collar size.
