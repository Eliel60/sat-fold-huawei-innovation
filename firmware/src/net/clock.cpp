#include "net/clock.h"

#include <Arduino.h>
#include <esp_sntp.h>
#include <sys/time.h>

#include "config.h"

namespace clock_utc {
namespace {
volatile bool ntpSynced = false;

void onNtpSync(struct timeval *) { ntpSynced = true; }
}  // namespace

bool valid() { return time(nullptr) > CLOCK_VALID_AFTER; }

time_t now() { return time(nullptr); }

bool syncNtp(unsigned long timeoutMs) {
  ntpSynced = false;
  sntp_set_time_sync_notification_cb(onNtpSync);
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  unsigned long start = millis();
  while (millis() - start < timeoutMs) {
    if (ntpSynced && valid()) return true;
    delay(50);
  }
  return false;
}

void setFrom(time_t utc) {
  struct timeval tv = {utc, 0};
  settimeofday(&tv, nullptr);
}

void formatIso(time_t t, char *out, size_t len) {
  struct tm tm;
  gmtime_r(&t, &tm);
  strftime(out, len, "%Y-%m-%dT%H:%M:%SZ", &tm);
}

void formatIotdaHour(time_t t, char *out, size_t len) {
  struct tm tm;
  gmtime_r(&t, &tm);
  strftime(out, len, "%Y%m%d%H", &tm);
}

}  // namespace clock_utc
