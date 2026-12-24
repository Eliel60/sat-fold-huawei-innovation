// Collar application. One cycle per wake-up, then deep sleep:
//   1. measure (GPS, activity, heart rate, temperature, battery)
//   2. append the message to the offline queue in flash
//   3. if Wi-Fi is available: sync the clock, connect to IoTDA, send the queue (oldest first)
//   4. deep sleep until the next tick
// Every message goes through the queue, so online and offline cases follow the same path.
#include <Arduino.h>
#include <esp_sleep.h>

#include "app/message.h"
#include "board/power.h"
#include "config.h"
#include "net/clock.h"
#include "net/credentials.h"
#include "net/iotda_mqtt.h"
#include "net/wifi_link.h"
#include "sensors/gps.h"
#include "sensors/heart_rate.h"
#include "sensors/imu.h"
#include "sensors/temperature.h"
#include "storage/queue.h"

RTC_DATA_ATTR uint32_t bootCount = 0;  // RTC memory: kept during deep sleep
RTC_DATA_ATTR time_t lastNtpSync = 0;
constexpr time_t NTP_RESYNC_S = 6 * 3600;

static void log(const char *fmt, ...) {
  char buf[200];
  va_list args;
  va_start(args, fmt);
  vsnprintf(buf, sizeof(buf), fmt, args);
  va_end(args);
  Serial.printf("[%7lu ms] %s\n", millis(), buf);
}

static Measurement measure(unsigned long &measuredAtMs) {
  Measurement m;
  gps::Fix fix = gps::read(GPS_FIX_TIMEOUT_MS);
  measuredAtMs = millis();
  m.position = fix.position;
  if (fix.utc.ok) clock_utc::setFrom(fix.utc.value);
  log("gps: %s, %d satellites, %lu chars", fix.position.ok ? "fix" : "NO FIX", fix.satellites,
      fix.charsProcessed);
  m.activity = imu::activity(ACTIVITY_WINDOW_MS);
  m.heartRate = heart_rate::read(HEART_RATE_WINDOW_MS);
  m.tempC = temperature::read();
  m.batteryPct = power::batteryPercent();
  log("temp=%s%.2f activity=%s%.4f hr=%s%d battery=%s%d", m.tempC.ok ? "" : "null/",
      m.tempC.value, m.activity.ok ? "" : "null/", m.activity.value,
      m.heartRate.ok ? "" : "null/", m.heartRate.value, m.batteryPct.ok ? "" : "null/",
      m.batteryPct.value);
  return m;
}

static bool networkUp() {
  if (CREDENTIALS_ARE_PLACEHOLDERS) {
    log("no include/secrets.h: staying offline");
    return false;
  }
  if (!wifi_link::connect(WIFI_TIMEOUT_MS)) {
    log("wifi: not available, measurement kept offline");
    return false;
  }
  log("wifi: connected, rssi %d dBm", wifi_link::rssi());
  if (!clock_utc::valid() || clock_utc::now() - lastNtpSync > NTP_RESYNC_S) {
    if (clock_utc::syncNtp(NTP_TIMEOUT_MS)) {
      lastNtpSync = clock_utc::now();
      log("ntp: clock synchronised");
    } else {
      log("ntp: failed");
    }
  }
  return true;
}

static void sendQueue() {
  if (!iotda::connect()) {
    log("iotda: %s", iotda::lastError());
    return;
  }
  size_t sent = queue::flush([](const String &line) { return iotda::publish(line); },
                             FLUSH_MAX_PER_WAKE);
  log("iotda: %u message(s) sent and acknowledged, %u still queued", (unsigned)sent,
      (unsigned)queue::count());
  if (*iotda::lastError()) log("iotda: %s", iotda::lastError());
  iotda::disconnect();
}

static void goToSleep(unsigned long awakeMs) {
  imu::sleep();
  heart_rate::sleep();
  wifi_link::off();
  power::prepareSleep();
  uint64_t sleepS = TICK_S > awakeMs / 1000 + 10 ? TICK_S - awakeMs / 1000 : 10;
  log("deep sleep %llu s (awake %lu ms)", sleepS, awakeMs);
  Serial.flush();
  esp_sleep_enable_timer_wakeup(sleepS * 1000000ULL);
  esp_deep_sleep_start();
}

void setup() {
  Serial.begin(115200);
  delay(200);
  bootCount++;
  log("=== collar %s, boot %u, wake cause %d, %s ===", COLLAR_ID, bootCount,
      (int)esp_sleep_get_wakeup_cause(), FAKE_DATA ? "FAKE DATA (simulated)" : "real sensors");

  if (!power::begin()) log("pmu: NOT FOUND (check board revision)");
  else log("pmu: %s", power::chipName());
  if (!queue::begin()) log("storage: LittleFS mount FAILED");
  gps::begin();
  log("temperature (%s): %s", temperature::sensorName(), temperature::begin() ? "ok" : "absent");
  log("imu: %s", imu::begin() ? "ok" : "absent");
  log("heart rate: %s", heart_rate::begin() ? "ok" : "absent");

  unsigned long measuredAtMs = 0;
  Measurement m = measure(measuredAtMs);
  bool online = networkUp();

  if (clock_utc::valid()) {
    m.ts = clock_utc::now() - (millis() - measuredAtMs) / 1000;
    String json = message::toJson(m, COLLAR_ID, message::uuid4(), FAKE_DATA);
    bool stored = queue::push(json);
    log("queued (%s): %s", stored ? "ok" : "FAILED", json.c_str());
  } else {
    log("clock unknown (no NTP, no GPS time yet): measurement dropped");
  }
  log("queue: %u message(s), %u bytes", (unsigned)queue::count(), (unsigned)queue::bytes());

  if (online) sendQueue();
  goToSleep(millis());
}

void loop() {}  // never reached: setup() ends in deep sleep
