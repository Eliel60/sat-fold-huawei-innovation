#pragma once

namespace wifi_link {

bool connect(unsigned long timeoutMs);  // uses WIFI_SSID / WIFI_PASSWORD from secrets.h
void off();
int rssi();

}  // namespace wifi_link
