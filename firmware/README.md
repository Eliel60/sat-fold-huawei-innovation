# firmware/ — LILYGO T-Beam collar (PlatformIO)

> Status (2026-12-24): **code complete for Phase 2 (Wi-Fi)**, every environment **compiles**
> (PlatformIO 6.2.0, espressif32 6.x, Arduino core). **Nothing has run on a board yet**: the
> serial tests below are how you check each part on your hardware.
> LoRaWAN: later (radio pins are reserved, its power rail is switched off).

## Supported board

**T-Beam V1.0 / V1.1 / V1.2** (ESP32). The power chip is detected at start-up: AXP192 or
AXP2101. Pins from LILYGO's official sources, listed with URLs in
[include/board_pins.h](include/board_pins.h):

| Function | ESP32 pin |
|---|---|
| I2C SDA / SCL (PMU 0x34, OLED 0x3C, sensors) | 21 / 22 |
| GPS RX / TX (u-blox NEO-6M / M8N, 9600 baud) | 34 / 12 |
| PMU interrupt, user button, LED (active low) | 35, 38, 4 |
| LoRa (reserved) | 5, 18, 19, 23, 26, 27, 32, 33 |
| **DS18B20 data (our choice)** | **13** |

| Power chip | GPS rail | LoRa rail |
|---|---|---|
| AXP192 | LDO3 3.3 V | LDO2 (off) |
| AXP2101 | ALDO3 3.3 V + backup cell charge | ALDO2 (off) |

**Not supported:** T-Beam **V0.7** (no power chip, other GPS pins) and **T-Beam Supreme**
(ESP32-S3, all pins different). `test_power` prints `pmu: NOT FOUND` on those boards.

**To check on your board:** LILYGO publishes no list of free header pins. GPIO 13 is used by no
on-board function, but check that it is broken out on your header before wiring the DS18B20
(otherwise choose another one and build with `-DPIN_ONEWIRE=<pin>`).

## Wiring

All sensors on the **3.3 V** and **GND** header pins.

| Sensor | Wiring | Address |
|---|---|---|
| DS18B20 (temperature probe) | data → GPIO 13, **4.7 kΩ pull-up** between data and 3.3 V | 1-Wire |
| MLX90614 (infrared temperature, alternative) | SDA 21, SCL 22 | 0x5A |
| MPU6050 (activity) | SDA 21, SCL 22 | 0x68 |
| MAX30102 (heart rate, experimental) | SDA 21, SCL 22 | 0x57 |

A sensor that does not answer at start-up is reported as `null` in the messages; the collar
keeps working without it.

## Layout

```
platformio.ini              environments: tbeam, tbeam_fake, test_* (one per module)
include/
  board_pins.h              T-Beam V1.x pins, with sources
  config.h                  tick, timeouts, sensor choice, queue size (all overridable with -D)
  iotda_ca.h                IoTDA root certificate (public, GlobalSign Root R3)
  secrets.example.h         copy to secrets.h (git-ignored) and fill in on your PC
src/
  main.cpp                  collar application (measure → queue → send → deep sleep)
  board/power.*             AXP192 / AXP2101: GPS and LoRa rails, battery
  sensors/gps.*             position + UTC time (TinyGPSPlus)
  sensors/temperature.*     DS18B20 or MLX90614
  sensors/imu.*             MPU6050 → activity (mean dynamic acceleration, g)
  sensors/heart_rate.*      MAX30102 → bpm (experimental)
  net/wifi_link.*           Wi-Fi station
  net/clock.*               UTC clock: NTP, GPS time, kept through deep sleep
  net/iotda_mqtt.*          MQTTS to IoTDA, QoS 1
  storage/queue.*           offline queue in flash (LittleFS)
  app/message.*             DATA_CONTRACT §1 JSON, UUID v4
  fake/fake_data.*          generated values for FAKE_DATA mode
  serial_tests/test_*.cpp   one small serial test per module
```

## Commands (PowerShell)

PlatformIO is installed in the project virtual environment:

```powershell
cd firmware
..\.venv\Scripts\Activate.ps1          # gives the `pio` command
pio run -e tbeam_fake                  # compile only
pio run -e test_gps -t upload          # compile + flash over USB
pio device monitor                     # serial output, 115200 baud (Ctrl+C to quit)
```

If upload cannot find the board: install the USB driver of your T-Beam's USB chip (CP210x or
CH9102, the chip next to the USB connector), then `pio device list` shows the COM port; add
`--upload-port COM5` if several are present.

## Bring-up, one step at a time

Do the steps in order; each one only needs what the previous ones proved.

| # | Command | What you need | PASS when |
|---|---|---|---|
| 1 | `pio run -e test_power -t upload; pio device monitor` | board, USB | `pmu: AXP192` or `AXP2101`; I2C scan shows `0x34` (+ your I2C sensors); battery voltage if a cell is in |
| 2 | `pio run -e test_gps -t upload; pio device monitor` | GPS antenna, sky view | `chars` increases at once; `FIX lat=… lon=…` (cold start: up to several minutes) |
| 3 | `pio run -e test_temperature -t upload; pio device monitor` | DS18B20 + 4.7 kΩ | ~20–25 °C, rises in your hand |
| 4 | `pio run -e test_imu -t upload; pio device monitor` | MPU6050 | flat: z ≈ 1.00 g; activity ≈ 0 still, higher when shaken |
| 5 | `pio run -e test_heart_rate -t upload; pio device monitor` | MAX30102 | IR > 50000 with a fingertip; bpm near your pulse |
| 6 | `pio run -e test_wifi_mqtt -t upload; pio device monitor` | `include/secrets.h`, IoTDA device, backend + tunnel + rule (`infra/README.md`) | `PASS: published and acknowledged`; Django logs `IoTDA push COL-0007: {'stored': 1 …}` |
| 7 | `pio run -e test_storage -t upload; pio device monitor` | board only | two boots (10 s deep sleep in between), last line `ALL PASS` |
| 8 | `pio run -e tbeam -t upload; pio device monitor` | everything | one cycle per tick, see below |

For an MLX90614 instead of a DS18B20, add `-DTEMP_SENSOR=2` to the env's `build_flags`.

### Step 6 — secrets

```powershell
Copy-Item include\secrets.example.h include\secrets.h
code include\secrets.h     # fill in on your PC; the file is git-ignored
```
`COLLAR_ID` must be the IoTDA **node ID** of the device and a collar registered in Django
(`python -m simulator init-herd` registers COL-0001…COL-0020). The ESP32 only joins
**2.4 GHz** Wi-Fi. The device secret stays in the board's flash: treat a lost collar as a
leaked secret (reset it in the IoTDA console).

## The collar application (`tbeam`, `tbeam_fake`)

Each wake-up (every `TICK_S`, default 600 s; 60 s in `tbeam_fake`):

1. Measure: GPS (up to 30 s for a fix), activity (5 s at 50 Hz), heart rate (15 s),
   temperature, battery.
2. Set the clock from GPS time if available; otherwise from NTP once Wi-Fi is up.
3. Build the DATA_CONTRACT message with a new `message_id` (UUID v4) and **append it to the
   queue in flash**. Values outside the contract's valid ranges are sent as `null`.
4. If Wi-Fi connects: NTP (at most every 6 h), MQTTS to IoTDA, send the queue oldest first,
   each message removed only after IoTDA's acknowledgement (QoS 1), at most 200 per wake-up.
5. Deep sleep until the next tick.

`tbeam_fake` sends generated values with `"simulated": true`; `tbeam` sends `"simulated": false`.

### Offline behaviour

- The queue is a file in flash: it survives **deep sleep, reset and power loss**.
- Capacity 512 KB (≈ 1 500 messages, ≈ 10 days at one per 10 min; to be measured). When full,
  the oldest ~10 % are dropped.
- A message acknowledged but not yet removed (power cut at that instant) is sent again with
  the **same `message_id`**: the backend stores it once.
- If the clock has never been set (first boot with no network and no GPS fix), the measurement
  is dropped, because a message without a time is unusable.

**Test the offline behaviour** with `tbeam_fake` (one tick per minute):
1. Flash it with Wi-Fi switched off (or a wrong SSID): the log shows `wifi: not available` and
   `queue: N message(s)` growing each minute, across deep sleeps.
2. Switch Wi-Fi on: the next wake-up shows `iotda: N message(s) sent and acknowledged, 0 still
   queued`, and Django stores N messages with their original timestamps.

## Not measured / not verified

- Nothing has been flashed on a board yet; every step above is to be run.
- Battery life, awake time per cycle, GPS fix time, clock drift in deep sleep: **to be measured**.
- Heart rate through fur: **to be validated** (experimental).
- Which free header pins your board exposes: to be checked (see above).
