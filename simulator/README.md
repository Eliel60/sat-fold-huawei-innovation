# simulator/ — fictional herd and message sender

> Status: planned (Phase 1). Not yet implemented.

Creates a fictional herd, generates history, streams measurements and injects anomalies.
It talks to the backend **only through the HTTP API** in `docs/DATA_CONTRACT.md`, exactly like a
real collar would after IoTDA. Every message it sends has `"simulated": true`.

## Commands (PowerShell, from repository root, backend running)

```powershell
python -m simulator init-herd [--size 20] [--seed 42]
python -m simulator history --days 14            # ends at "now"; uploaded in batches of 500
python -m simulator stream [--interval 10]       # one message per animal every N real seconds
python -m simulator trigger --animal 7 --type fever
python -m simulator clear --animal 7             # stop the anomaly
python -m simulator status                       # active anomalies
pytest simulator
```

`stream` and `trigger` run in separate windows: `trigger` writes
`simulator\state\anomalies.json`, which `stream` re-reads at every tick (git-ignored).

## Herd

- Default 20 animals, tags `0001`–`0020`, collars `COL-0001`–`COL-0020`, fictional names,
  species `cattle`. Saved in `simulator\state\herd.json`.
- Farm centre from `SIM_FARM_LAT` / `SIM_FARM_LON`; animals graze within ~300 m and move as a
  loose group.
- Each animal has its own normal values (e.g. temperature around 38.0–39.0 °C, small daily
  activity cycle). These are plausible illustrative values, not a veterinary reference.

## Anomaly types

| `--type` | Effect (ramps up over ~3 ticks, then sustained until `clear`) |
|---|---|
| `fever` | temperature +1.5 to +2.5 °C, activity −40 %, heart rate +20 % |
| `inactivity` | activity −60 % |
| `isolation` | animal walks away from the herd (> 500 m) |
| `spike` | one single abnormal temperature reading, then normal (used to test "no alert") |

Same `--seed` → same herd and same history.

## Settings from `.env`

`SIM_API_URL`, `INGEST_TOKEN`, `SIM_FARM_LAT`, `SIM_FARM_LON`, `SIM_SEED`.
