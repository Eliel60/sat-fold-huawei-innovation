# CLAUDE.md — rules for AI agents working in this repository

This repository is **Livestock Monitor**, our entry for the Huawei ICT Competition 2026-2027
(Innovation track). Read this file first, then `README.md`, `docs/DATA_CONTRACT.md`,
`docs/ROADMAP.md`, then the README of the sub-project you touch.

These documents are the specification. If two of them contradict each other, **stop and ask**
instead of silently choosing one.

## What the system is (and is not)

- An IoT collar measures an animal; the measurement reaches Django (via Huawei Cloud IoTDA in
  production, via local HTTP in development); an AI model returns an **anomaly score**; a rule
  decides whether to **alert** the farmer.
- The system **detects an anomaly. It never makes a diagnosis.** No text, label, variable or
  message may name a disease or suggest a treatment. Use "anomaly", "animal to examine".

## Non-negotiable rules

1. **Runs locally on Windows without a Huawei Cloud account.** Every cloud service goes through
   an interface with a `local` and a `huawei` implementation, selected in `.env`:
   | Service | Interface | `.env` variable | Local implementation |
   |---|---|---|---|
   | IoTDA (device ingestion) | `IngestionBackend` | `IOT_BACKEND` | HTTP POST to Django |
   | ModelArts (scoring) | `ScoringBackend` | `SCORING_BACKEND` | in-process Isolation Forest |
   | SMN (SMS) | `NotificationBackend` | `NOTIFY_BACKEND` | print SMS to console |
   | OBS (object storage) | `StorageBackend` | `STORAGE_BACKEND` | local filesystem |
   Huawei implementations raise `NotImplementedError` with a clear message until Phase 3.
2. **No secrets in code or Git.** Secrets live in `.env` (git-ignored). `.env.example` lists
   every variable with a safe placeholder. Add a variable there whenever you add one in code.
3. **Simulated data is always marked.** `simulated = true` in the database on animals,
   measurements, scores and alerts derived from them, and a visible "SIMULATED" marker on every
   screen and SMS that shows them.
4. **No invented performance figures.** Detection delay, false-alarm rate, battery life, accuracy,
   etc. are written as **"to be measured"** until they are actually measured, with the method
   and date of measurement next to the figure.
5. **English only** for code, comments, UI and docs.
6. **Commands are given for PowerShell** (Windows). Use `\` paths and `.\.venv\Scripts\Activate.ps1`.
7. **Do not claim something works unless you ran it.** If a tool is missing (Docker, PlatformIO),
   say so; do not claim it compiled or started.

## Working method

- Show a short plan (files, order, risks) and wait for approval before coding.
- One sub-project at a time: code → tests → run tests → Git commit.
- When reality differs from a README, update that README in the same commit.
- Do not push to GitHub unless asked.

## Repository layout

```
backend/     Django + DRF project (apps: herd, telemetry, scoring, alerts, dashboard, viewer3d)
simulator/   Fictional herd generator and message sender (Python package `simulator`)
ai/          Features, training, scoring (Python package `ai`)
firmware/    PlatformIO project for the LILYGO T-Beam collar
infra/       docker-compose (MySQL) and deployment notes
assets/3d/   Images and .glb models + catalog.json shown on /3d/
docs/        DATA_CONTRACT.md, ROADMAP.md
```

Python sub-projects share one virtual environment at the repository root and are run from the
repository root (`python -m simulator ...`, `python backend\manage.py ...`).
