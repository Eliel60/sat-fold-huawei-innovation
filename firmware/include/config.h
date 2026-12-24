// Collar behaviour. Every value can be overridden with -D in platformio.ini.
#pragma once

// 1 = every module returns generated values, messages carry "simulated": true.
#ifndef FAKE_DATA
#define FAKE_DATA 0
#endif

// Seconds between two measurements (deep sleep in between). DATA_CONTRACT: 10 minutes.
#ifndef TICK_S
#define TICK_S 600
#endif

// ---- Sensors (a sensor that does not answer at start-up is reported as null) ----
#define TEMP_SENSOR_NONE 0
#define TEMP_SENSOR_DS18B20 1
#define TEMP_SENSOR_MLX90614 2
#ifndef TEMP_SENSOR
#define TEMP_SENSOR TEMP_SENSOR_DS18B20
#endif

#ifndef ENABLE_IMU
#define ENABLE_IMU 1  // MPU6050
#endif
#ifndef ENABLE_HEART_RATE
#define ENABLE_HEART_RATE 1  // MAX30102, experimental on animals
#endif

#define ACTIVITY_WINDOW_MS 5000  // IMU sampling window at each wake-up, 50 Hz
#define HEART_RATE_WINDOW_MS 15000
#define GPS_FIX_TIMEOUT_MS 30000  // give up and send lat/lon = null after this
// Keep the GPS powered during deep sleep: much faster fix (hot start), more consumption.
// Battery impact: to be measured.
#ifndef GPS_KEEP_POWERED
#define GPS_KEEP_POWERED 1
#endif

// ---- Network ----
#define WIFI_TIMEOUT_MS 10000
#define NTP_TIMEOUT_MS 5000
#define MQTT_PORT 8883
#define MQTT_KEEPALIVE_S 120     // IoTDA: 30-1200 s, 120 recommended
#define MQTT_TIMEOUT_MS 10000
#define FLUSH_MAX_PER_WAKE 200   // bounds the time awake when a large backlog is sent

// ---- Offline storage (LittleFS) ----
#define QUEUE_MAX_BYTES (512 * 1024)  // when full, the oldest measurements are dropped

// Clock considered valid after 2025-01-01 (before that, no NTP/GPS time has been received).
#define CLOCK_VALID_AFTER 1735689600L
