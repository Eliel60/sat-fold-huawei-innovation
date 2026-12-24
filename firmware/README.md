# firmware/ — LILYGO T-Beam collar (PlatformIO)

> Status: planned (Phase 1 skeleton, Phase 2 real sensors). Not yet implemented.
> PlatformIO is **not installed** on the development PC as of 2026-12-24, so nothing has been
> compiled yet.

## Target

- Board: LILYGO T-Beam (ESP32, GPS, LoRa, 18650 battery). Board revision to be confirmed
  (affects GPS pins and power chip: AXP192 vs AXP2101).
- Framework: Arduino on PlatformIO, env `tbeam`.

## Layout

```
firmware/
  platformio.ini
  include/config.h        pins, tick interval, FAKE_DATA flag
  src/main.cpp            tick loop: read sensors → build JSON (DATA_CONTRACT §1) → send
  src/sensors/gps.*       GPS position
  src/sensors/temperature.*
  src/sensors/imu.*       activity (mean dynamic acceleration)
  src/sensors/heart_rate.*  experimental
  src/sensors/battery.*
  src/transport/          Phase 1: serial print; Phase 2: Wi-Fi HTTP; Phase 3: MQTT to IoTDA
```

Each sensor module exposes `begin()` and `read()`; `read()` returns "no value" (→ JSON `null`)
when the sensor is absent.

## Fake-data mode

`-D FAKE_DATA=1` (env `tbeam_fake`): every module returns plausible generated values without any
sensor attached, and messages carry `"simulated": true`. Used to test the board alone.

## Commands (PowerShell)

```powershell
pip install platformio                 # once, ~300 MB with the ESP32 toolchain
cd firmware
pio run -e tbeam_fake                  # compile
pio run -e tbeam_fake -t upload        # flash (USB)
pio device monitor -b 115200
```

## No secrets

Wi-Fi and IoTDA credentials go in `include/secrets.h` (git-ignored), copied from
`include/secrets.example.h`.
