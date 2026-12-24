// MQTT over TLS to Huawei Cloud IoTDA (same scheme as simulator/iotda.py).
// Sources (Huawei Cloud documentation, read 2026-12-24):
//   Secret authentication: https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_0203.html
//   Topics:                https://support.huaweicloud.com/intl/en-us/api-iothub/iot_06_v5_3004.html
//   ClientId = <device_id>_0_0_<YYYYMMDDHH UTC>, Username = device_id,
//   Password = hex HMAC-SHA256(key = timestamp, message = device secret), port 8883.
#pragma once
#include <Arduino.h>

namespace iotda {

// Pure functions (also used by the serial test to print what is sent).
String clientId(const char *deviceId, const char *hourTimestamp);
String password(const char *secret, const char *hourTimestamp);
String messagesUpTopic(const char *deviceId);

bool connect();        // Wi-Fi must be up. Uses IOTDA_HOST / IOTDA_DEVICE_ID / IOTDA_DEVICE_SECRET
bool publish(const String &payload);  // QoS 1: true only once IoTDA has acknowledged (PUBACK)
const char *lastError();
void disconnect();

}  // namespace iotda
