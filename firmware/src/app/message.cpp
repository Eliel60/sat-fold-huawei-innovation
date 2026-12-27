#include "app/message.h"

#include <ArduinoJson.h>
#include <cmath>

#include "net/clock.h"

namespace message {
namespace {
template <typename T>
void put(JsonDocument &doc, const char *key, const Reading<T> &r, double lo, double hi) {
  double v = static_cast<double>(r.value);
  if (r.ok && std::isfinite(v) && v >= lo && v <= hi)
    doc[key] = r.value;
  else
    doc[key] = nullptr;
}
}  // namespace

String uuid4() {
  uint8_t b[16];
  esp_fill_random(b, sizeof(b));  // hardware RNG
  b[6] = (b[6] & 0x0F) | 0x40;   // version 4
  b[8] = (b[8] & 0x3F) | 0x80;   // RFC 4122 variant
  char s[37];
  snprintf(s, sizeof(s),
           "%02x%02x%02x%02x-%02x%02x-%02x%02x-%02x%02x-%02x%02x%02x%02x%02x%02x", b[0], b[1],
           b[2], b[3], b[4], b[5], b[6], b[7], b[8], b[9], b[10], b[11], b[12], b[13], b[14],
           b[15]);
  return String(s);
}

String toJson(const Measurement &m, const char *deviceId, const String &messageId,
              bool simulated) {
  JsonDocument doc;
  char ts[24];
  clock_utc::formatIso(m.ts, ts, sizeof(ts));
  doc["schema_version"] = 1;
  doc["message_id"] = messageId;
  doc["device_id"] = deviceId;
  doc["ts"] = ts;
  bool posValid = m.position.ok && std::isfinite(m.position.value.lat) &&
                  std::isfinite(m.position.value.lon) && m.position.value.lat >= -90.0 &&
                  m.position.value.lat <= 90.0 && m.position.value.lon >= -180.0 &&
                  m.position.value.lon <= 180.0;
  if (posValid) {
    doc["lat"] = serialized(String(m.position.value.lat, 6));
    doc["lon"] = serialized(String(m.position.value.lon, 6));
  } else {
    doc["lat"] = nullptr;
    doc["lon"] = nullptr;
  }
  put(doc, "temp_c", m.tempC, 30.0, 45.0);
  put(doc, "activity", m.activity, 0.0, 4.0);
  put(doc, "heart_rate", m.heartRate, 20, 250);
  put(doc, "battery_pct", m.batteryPct, 0, 100);
  doc["simulated"] = simulated;
  String out;
  serializeJson(doc, out);
  return out;
}

}  // namespace message
