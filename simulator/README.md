# simulator/ — fictional herd and message sender

> Status (2026-12-24): **implemented** — all commands below. MQTTS to IoTDA is implemented and
> unit-tested (ClientId, password, topic, CA file) but **not yet tested against a real IoTDA
> instance**.

Creates a fictional herd, generates history, streams measurements and injects anomalies.
It sends DATA_CONTRACT messages either to the local backend over HTTP, or — like a real collar —
to Huawei Cloud IoTDA over MQTT/TLS (`--via iotda`). Every message has `"simulated": true`.

## Commands (PowerShell, from repository root, backend running)

```powershell
python -m simulator init-herd [--size 20] [--seed 42]
python -m simulator history --days 14            # ends at "now"; uploaded in batches of 500
python -m simulator stream [--interval 10] [--via http|iotda] [--ticks N]
python -m simulator iotda-check                  # one MQTTS message per IOTDA_DEVICES collar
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
- Farm centre from `SIM_FARM_LAT` / `SIM_FARM_LON` (default -22.380, 18.688: a cattle farm in
  Omaheke, about 35 km west of Gobabis, Namibia); animals graze within ~300 m and move as a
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
| `low-battery` | collar fault: battery reported at 12 % or less (dashboard "battery low") |
| `offline` | collar fault: the collar sends nothing (dashboard "offline" after `COLLAR_OFFLINE_MINUTES`) |

Same `--seed` → same herd and same history.

History always goes over local HTTP (14 days × 20 animals ≈ 40 000 messages would be pointless
IoTDA traffic). With `stream --via iotda`, the collars listed in `IOTDA_DEVICES` publish through
IoTDA (one MQTTS connection each) and the others keep using local HTTP.

## IoTDA (MQTTS)

`simulator/iotda.py` — sources cited in the file header.
- ClientId `{device_id}_0_0_{YYYYMMDDHH}` (UTC), Username = IoTDA device ID,
  Password = hex HMAC-SHA256(key = timestamp, message = device secret), port 8883, QoS 1.
- Topic `$oc/devices/{device_id}/sys/messages/up`, payload = the DATA_CONTRACT §1 message.
- TLS server check with `simulator\certs\GlobalSign-Root-R3.pem`, the device CA published by
  Huawei for CN-Hong Kong, AP-Singapore, AP-Bangkok, AP-Jakarta, AF-Johannesburg, LA-Santiago,
  LA-Sao Paulo1, LA-Mexico City2, ME-Riyadh
  (https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_1004.html, downloaded
  2026-12-24, SHA-256 `FE802BB5752EB8E08D9E9E2642EB538F29837A37EDA1251DC44CB151AB89D64D`,
  expires 2029-03-18). For another region, download the certificate from that page and set
  `IOTDA_CA_CERT`.

## Settings from `.env`

`SIM_API_URL`, `INGEST_TOKEN`, `SIM_FARM_LAT`, `SIM_FARM_LON`, `SIM_SEED`;
for IoTDA: `IOTDA_MQTT_HOST`, `IOTDA_MQTT_PORT`, `IOTDA_CA_CERT`, `IOTDA_PRODUCT_ID`,
`IOTDA_DEVICES`, and per collar `IOTDA_DEVICE_ID_COL_xxxx`, `IOTDA_SECRET_COL_xxxx`.
