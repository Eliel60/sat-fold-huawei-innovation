# Roadmap

Competition dates are to be confirmed against the official Huawei ICT Competition 2026-2027
calendar; phases below are ordered, not dated.

## Phase 0 — Specification ✅ (2026-12-24)
- README.md, DATA_CONTRACT.md, ROADMAP.md, sub-project READMEs.

## Phase 1 — Local MVP (current)
Runs on a Windows PC, no Huawei Cloud account, SQLite by default.
- [ ] `ai/`: features, Isolation Forest training and scoring; MindSpore autoencoder interface
      (raises `NotImplementedError`).
- [ ] `backend/`: apps herd, telemetry, scoring, alerts, dashboard, viewer3d; local backends for
      IoTDA, ModelArts, SMN, OBS; Huawei backends raise `NotImplementedError`.
      Done: herd, telemetry, alerts (status workflow), dashboard, viewer3d, IoTDA push.
      To do: scoring, alert-creation rule + SMS, ModelArts/SMN/OBS interfaces.
- [ ] `simulator/`: fictional herd, 14 days of history, continuous stream, anomaly trigger.
- [ ] `firmware/`: PlatformIO skeleton for the T-Beam, one module per sensor, fake-data mode.
- [ ] `infra/`: docker-compose with MySQL 8.
- [x] `/3d/` page showing the supplied virus illustration (FMDV infographic, added 2026-12-24; credit to be filled).

**Done when:**
- backend, simulator and AI tests pass;
- end-to-end scenario runs: empty DB → 14 days history → training → stream → anomaly on one
  animal → **one** alert → SMS in console with animal number and position → vet changes status
  in dashboard;
- automated test: one isolated peak creates no alert;
- automated test: the same message received twice is stored once.

## Phase 2 — Hardware prototype
- Assemble one collar on a T-Beam with candidate sensors (to be validated: DS18B20 or MLX90614
  for temperature, MPU6050 for activity, MAX30102 for heart rate — experimental on animals).
- Send real measurements over Wi-Fi to the local backend.
- Measure: battery life, GPS error, sensor agreement with reference thermometer. All figures
  "to be measured" until done.

## Phase 3 — Huawei Cloud integration
- IoTDA: device registration, MQTT from the collar, data forwarding to Django.
  Done early (2026-12-24) for the simulator: MQTTS sending and HTTPS push reception, tested
  locally; real IoTDA test pending (`infra/README.md`). Firmware MQTT still to do.
- ModelArts: deploy the scoring model as an online service.
- SMN: real SMS to the farmer.
- OBS: model artifacts and 3D assets.
- MySQL on Huawei Cloud (RDS) or ECS.

## Phase 4 — Field pilot
- A small number of animals on a partner farm (to be found), with a vet recording outcomes.
- Measure detection delay and false alerts per animal per month against the vet's records.

## Phase 5 — MindSpore autoencoder
- Implement `ai/autoencoder.py` with MindSpore, compare with Isolation Forest on pilot data
  using the same metrics.

## Open questions
- Connectivity on farms without Wi-Fi: LoRa gateway vs cellular (NB-IoT) — to decide in Phase 2.
- Species beyond cattle (goats, sheep) — affects baselines and collar size.
