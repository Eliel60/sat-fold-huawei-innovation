// UTC clock. Set by NTP when Wi-Fi is up, or by GPS time otherwise. The ESP32 keeps it running
// through deep sleep (RTC timer; drift of the internal RC oscillator: to be measured), so it is
// corrected again at every NTP or GPS opportunity.
#pragma once
#include <time.h>

namespace clock_utc {

bool valid();
time_t now();
bool syncNtp(unsigned long timeoutMs);  // requires Wi-Fi
void setFrom(time_t utc);               // e.g. GPS time
void formatIso(time_t t, char *out, size_t len);  // 2026-12-24T09:30:00Z
void formatIotdaHour(time_t t, char *out, size_t len);  // 2026122409 (YYYYMMDDHH)

}  // namespace clock_utc
