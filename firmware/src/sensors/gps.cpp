#include "sensors/gps.h"

#include <Arduino.h>
#include <TinyGPSPlus.h>

#include "board_pins.h"
#include "config.h"
#include "fake/fake_data.h"

namespace gps {
namespace {
HardwareSerial gpsSerial(1);
TinyGPSPlus parser;

[[maybe_unused]] void feed(unsigned long durationMs) {
  unsigned long start = millis();
  while (millis() - start < durationMs) {
    while (gpsSerial.available()) parser.encode(gpsSerial.read());
    delay(5);
  }
}

time_t gpsUtc() {
  if (!parser.date.isValid() || !parser.time.isValid() || parser.date.age() >= 2000 ||
      parser.time.age() >= 2000 || parser.date.year() < 2025)
    return 0;
  struct tm t = {};
  t.tm_year = parser.date.year() - 1900;
  t.tm_mon = parser.date.month() - 1;
  t.tm_mday = parser.date.day();
  t.tm_hour = parser.time.hour();
  t.tm_min = parser.time.minute();
  t.tm_sec = parser.time.second();
  // The ESP32 runs in UTC (no TZ set), so mktime() interprets t as UTC.
  return mktime(&t);
}

[[maybe_unused]] Fix current() {
  Fix f;
  f.charsProcessed = parser.charsProcessed();
  f.satellites = parser.satellites.isValid() ? parser.satellites.value() : 0;
  if (parser.location.isValid() && parser.location.age() < 2000)
    f.position = Reading<Position>::of({parser.location.lat(), parser.location.lng()});
  time_t utc = gpsUtc();
  if (utc) f.utc = Reading<time_t>::of(utc);
  return f;
}
}  // namespace

void begin() {
#if !FAKE_DATA
  gpsSerial.begin(GPS_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
#endif
}

Fix read(unsigned long timeoutMs) {
#if FAKE_DATA
  Fix f;
  f.position = Reading<Position>::of(fake::position());
  f.satellites = 8;
  return f;
#else
  unsigned long start = millis();
  uint32_t fixesBefore = parser.sentencesWithFix();
  while (millis() - start < timeoutMs) {
    feed(200);
    if (parser.sentencesWithFix() > fixesBefore && parser.location.isUpdated() &&
        parser.location.isValid())
      break;
  }
  return current();
#endif
}

Fix poll(unsigned long durationMs) {
#if FAKE_DATA
  delay(durationMs);
  return read(0);
#else
  feed(durationMs);
  return current();
#endif
}

}  // namespace gps
