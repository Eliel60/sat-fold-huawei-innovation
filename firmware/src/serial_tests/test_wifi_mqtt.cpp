// Serial test 6 — Wi-Fi, clock and MQTTS to IoTDA. Needs include/secrets.h.
//   pio run -e test_wifi_mqtt -t upload; pio device monitor
// Sends ONE simulated message (generated values, "simulated": true).
// PASS: "published and acknowledged", and Django logs "IoTDA push COL-xxxx: stored 1"
// (backend + tunnel + forwarding rule set up as in infra/README.md).
#include <Arduino.h>

#include "app/message.h"
#include "config.h"
#include "fake/fake_data.h"
#include "net/clock.h"
#include "net/credentials.h"
#include "net/iotda_mqtt.h"
#include "net/wifi_link.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_wifi_mqtt ==");
  if (CREDENTIALS_ARE_PLACEHOLDERS) {
    Serial.println("FAIL: include/secrets.h is missing (copy secrets.example.h and fill it)");
    return;
  }
  Serial.printf("wifi '%s': ", WIFI_SSID);
  if (!wifi_link::connect(WIFI_TIMEOUT_MS)) {
    Serial.println("FAILED (name/password, 2.4 GHz network required)");
    return;
  }
  Serial.printf("connected, rssi %d dBm\n", wifi_link::rssi());
  Serial.printf("ntp: %s\n", clock_utc::syncNtp(NTP_TIMEOUT_MS) ? "ok" : "FAILED");

  time_t ts = clock_utc::valid() ? clock_utc::now() : CLOCK_VALID_AFTER;
  char hour[16];
  clock_utc::formatIotdaHour(ts, hour, sizeof(hour));
  Serial.printf("host:      %s:%d\n", IOTDA_HOST, MQTT_PORT);
  Serial.printf("client id: %s\n", iotda::clientId(IOTDA_DEVICE_ID, hour).c_str());
  Serial.printf("username:  %s\n", IOTDA_DEVICE_ID);
  Serial.printf("topic:     %s\n", iotda::messagesUpTopic(IOTDA_DEVICE_ID).c_str());
  // The password is derived from the secret: never printed.

  if (!iotda::connect()) {
    Serial.printf("iotda: FAILED %s\n", iotda::lastError());
    Serial.println("  return_code=5 -> wrong device id or secret; lwmqtt=-? -> TLS/host problem");
    return;
  }
  Serial.println("iotda: connected (TLS certificate verified)");

  Measurement m;
  m.ts = ts;
  m.position = Reading<Position>::of(fake::position());
  m.tempC = Reading<float>::of(fake::temperature());
  m.activity = Reading<float>::of(fake::activity());
  m.heartRate = Reading<int>::of(fake::heartRate());
  m.batteryPct = Reading<int>::of(90);
  String json = message::toJson(m, COLLAR_ID, message::uuid4(), true);
  Serial.printf("payload: %s\n", json.c_str());
  if (iotda::publish(json))
    Serial.println("PASS: published and acknowledged by IoTDA (QoS 1)");
  else
    Serial.printf("FAIL: %s\n", iotda::lastError());
  iotda::disconnect();
}

void loop() {}
