#include "net/wifi_link.h"

#include <WiFi.h>

#include "net/credentials.h"

namespace wifi_link {

bool connect(unsigned long timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) delay(100);
  return WiFi.status() == WL_CONNECTED;
}

void off() {
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

int rssi() { return WiFi.RSSI(); }

}  // namespace wifi_link
